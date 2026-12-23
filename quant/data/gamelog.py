"""The season game log: every finished D1-vs-D1 game with both box scores, from ESPN.

Raw material for our own ratings (quant/data/ratings.py). Stored on the store
branch as data/games/<season>.csv, one row per game, plus <season>.days listing
the dates already collected in full. Each run fetches only what is missing, in
parallel, so the first run of a season backfills it and later runs add a day.
"""
import csv
import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

from quant import config as C
from quant.data import espn, linecheck, net, ratings as rt

BOX = ("fgm", "fga", "tpm", "tpa", "ftm", "fta", "orb", "drb", "to", "ast")
EXTRA = tuple(espn.BOX_EXTRAS.values())  # steals, blocks, fouls, ... (blank when ESPN lacks them)
# The book's opening and closing numbers, from the home side / the over.
LINES = ("open_spread", "open_home_price", "open_away_price", "close_spread", "close_home_price",
         "close_away_price", "open_total", "open_over_price", "open_under_price", "close_total",
         "close_over_price", "close_under_price")
FIELDS = (["date", "game_id", "neutral", "conf_game", "periods", "home", "away",
           "home_conf", "away_conf", "h_pts", "a_pts"]
          + [f"{s}_{k}" for s in ("h", "a") for k in BOX] + ["book", *LINES]
          + [f"{s}_{k}" for s in ("h", "a") for k in EXTRA] + ["line_flag"])
OPTIONAL = {f"{s}_{k}" for s in ("h", "a") for k in EXTRA}
INT = {f for f in FIELDS if f.startswith(("h_", "a_"))} - OPTIONAL | {"periods"}


def season_for(d: date) -> int:
    """Seasons are named by the year they end (Dec 2026 -> 2027)."""
    return d.year + 1 if d.month >= 7 else d.year


def season_days(season: int) -> tuple[date, date]:
    return date(season - 1, *C.SEASON_FIRST_DAY), date(season, *C.SEASON_LAST_DAY)


def path(season: int) -> Path:
    return C.GAMES / f"{season}.csv"


def load(season: int) -> list[dict]:
    p = path(season)
    if not p.exists():
        return []
    with p.open() as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        for k in INT:
            r[k] = int(r[k])
        for k in LINES:
            r[k] = float(r[k]) if r.get(k) not in (None, "") else None
        for k in OPTIONAL:
            r[k] = int(r[k]) if r.get(k) not in (None, "") else None
        r["book"] = espn.book_name(r.get("book", ""))
        r["line_flag"] = r.get("line_flag")  # None: logged before the line checks existed
        r["neutral"] = r["neutral"] == "1"
        r["conf_game"] = r["conf_game"] == "1"
    return rows


def _done_path(season: int) -> Path:
    return C.GAMES / f"{season}.days"


def _lines(ln: espn.Lines | None) -> dict:
    if ln is None:
        return {"book": "", **{k: None for k in LINES}}
    return {"book": ln.book, "open_spread": ln.home_spread_open, "open_home_price": ln.home_price_open,
            "open_away_price": ln.away_price_open, "close_spread": ln.home_spread,
            "close_home_price": ln.home_price, "close_away_price": ln.away_price,
            "open_total": ln.total_open, "open_over_price": ln.over_price_open,
            "open_under_price": ln.under_price_open, "close_total": ln.total,
            "close_over_price": ln.over_price, "close_under_price": ln.under_price}


def _row(g: espn.Game, d: date, cross: dict[str, str], box: dict, ln: espn.Lines | None) -> dict | None:
    h, a = box.get(g.home_id), box.get(g.away_id)
    if not h or not a or g.home_score is None or g.away_score is None:
        return None
    if min(h["fga"], a["fga"]) < 20:  # a stub box score, not a real game record
        return None
    r = {"date": d.isoformat(), "game_id": g.id, "neutral": int(g.neutral),
         "conf_game": int(g.conference_game), "periods": max(g.periods, 2),
         "home": cross[g.home_id], "away": cross[g.away_id],
         "home_conf": g.home_conf, "away_conf": g.away_conf,
         "h_pts": g.home_score, "a_pts": g.away_score}
    r.update({f"h_{k}": h[k] for k in BOX})
    r.update({f"a_{k}": a[k] for k in BOX})
    r.update(_lines(ln))
    r.update({f"h_{k}": h.get(k) for k in EXTRA})
    r.update({f"a_{k}": a.get(k) for k in EXTRA})
    linecheck.resign(r, ln)
    r["line_flag"] = linecheck.flags(r, ln)  # the model check is added in update()
    return r


def _write(season: int, rows: list[dict]) -> None:
    with path(season).open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows({k: (int(v) if isinstance(v, bool) else v) for k, v in r.items()} for r in rows)


def _add_model_flags(season: int, season_rows: list[dict], targets: list[dict]) -> None:
    margins = linecheck.model_margins(season_rows, targets, rt.load_prior(season))
    for r in targets:
        if linecheck.model_suspect(r, margins.get(r["game_id"])):
            r["line_flag"] = linecheck.add(r["line_flag"], "close_model")


def _unchecked_path(season: int) -> Path:
    return C.GAMES / f"{season}.unchecked"


def unchecked(season: int) -> set[str]:
    """Games whose lines couldn't be refetched for the feed checks (number checks only so far)."""
    p = _unchecked_path(season)
    return set(p.read_text().split()) if p.exists() else set()


def _refetch(rows: list[dict], log=print) -> list:
    """Each row's lines from ESPN's summary, None where the fetch failed. Backs off as failures
    run on, and once REFETCH_GIVE_UP fail in a row stops asking (ESPN throttling a runner
    otherwise costs ~25 s a game); the rest come back None."""
    lock = threading.Lock()
    state = {"streak": 0, "stopped": False}

    def fetch(r):
        if state["stopped"]:
            return None
        try:
            raw = net.get(espn.SUMMARY.format(id=r["game_id"]), retries=2, timeout=C.REFETCH_TIMEOUT)
            ln = espn.parse_lines(json.loads(raw).get("pickcenter"))
        except (RuntimeError, ValueError):
            with lock:
                state["streak"] += 1
                if state["streak"] >= C.REFETCH_GIVE_UP and not state["stopped"]:
                    state["stopped"] = True
                    log(f"ESPN refused {state['streak']} summaries in a row; skipping the rest of the refetch")
                wait = min(30, state["streak"])
            time.sleep(wait)
            return None
        with lock:
            state["streak"] = 0
        return ln
    with ThreadPoolExecutor(C.REFETCH_WORKERS) as pool:
        return list(pool.map(fetch, rows))


def check_lines(season: int, log=print, only: set[str] | None = None) -> int:
    """Set `line_flag` on every row of a season, refetching each game's lines from ESPN
    (the feed checks need the moneylines and other providers, which the log doesn't keep).
    Run when the column is new to a season's file; safe to re-run. With `only`, recheck just
    those games (the `.unchecked` list) and leave every other flag as it is. Games whose
    refetch fails keep the number checks and are listed in `<season>.unchecked`.
    Returns rows flagged."""
    rows = load(season)
    lined = [r for r in rows if r["book"] and (only is None or r["game_id"] in only)]
    feeds = _refetch(lined, log)
    if only is None:
        for r in rows:
            resigned = "close_side" in (r["line_flag"] or "")  # keep it if the refetch fails
            r["line_flag"] = linecheck.flags(r, None)
            if resigned:
                r["line_flag"] = linecheck.add(r["line_flag"], "close_side")
    missed = set()
    for r, ln in zip(lined, feeds):
        if ln is None:
            missed.add(r["game_id"])
            continue
        linecheck.resign(r, ln)
        r["line_flag"] = linecheck.flags(r, ln)
    _add_model_flags(season, rows, rows if only is None else [r for r in lined if r["game_id"] not in missed])
    _write(season, rows)
    still = missed if only is None else (unchecked(season) - only) | missed
    p = _unchecked_path(season)
    if still:
        p.write_text("\n".join(sorted(still)) + "\n")
    else:
        p.unlink(missing_ok=True)
    if missed:
        log(f"{season}: {len(missed)} of {len(lined)} games' lines could not be refetched; only the number "
            f"checks ran on them (listed in {p.name}; `quant history` retries them)")
    return sum(1 for r in rows if r["line_flag"])


def update(season: int, through: date, cross: dict[str, str], log=print, recheck: bool = False) -> int:
    """Collect every missing final game of `season` up to and including `through`. With
    `recheck`, first retry the feed checks on games listed in `<season>.unchecked`."""
    first, last = season_days(season)
    last = min(last, through)
    C.GAMES.mkdir(parents=True, exist_ok=True)
    done_p = _done_path(season)
    done = set(done_p.read_text().split()) if done_p.exists() else set()
    p = path(season)
    if p.exists() and p.open().readline().strip().split(",") != FIELDS:
        old = load(season)  # columns were added: rewrite under the new header (new fields blank)
        if any(r["line_flag"] is None for r in old):  # check_lines rewrites it, only once it is done
            log(f"{season}: checked the logged lines, {check_lines(season, log)} flagged")
        else:
            _write(season, old)
    elif recheck and unchecked(season):
        n = len(unchecked(season))
        log(f"{season}: rechecked {n} games' lines, {check_lines(season, log, only=unchecked(season))} flagged in all")
    have = {r["game_id"] for r in load(season)}
    days = [first + timedelta(n) for n in range((last - first).days + 1)]
    days = [d for d in days if d.isoformat() not in done]
    if not days:
        return 0

    with ThreadPoolExecutor(C.FETCH_WORKERS) as pool:
        boards = dict(zip(days, pool.map(espn.fetch_scoreboard, days)))
        todo = {}
        for d, games in boards.items():
            for g in games:
                if g.final and g.id not in have and g.home_id in cross and g.away_id in cross:
                    todo.setdefault(g.id, (d, g))
        todo = list(todo.values())

        def fetch(item):
            try:
                return espn.fetch_game(item[1].id)
            except RuntimeError:
                return {}, None
        boxes = list(pool.map(fetch, todo))

    rows, missed = [], set()
    for (d, g), (b, ln) in zip(todo, boxes):
        r = _row(g, d, cross, b, ln)
        if r:
            rows.append(r)
        else:
            missed.add(d)
    if any(r["book"] and r["book"] != "DraftKings" for r in rows):  # only older books get the model check
        _add_model_flags(season, load(season) + rows, rows)
    unknown = {(g.home_id if g.home_id not in cross else g.away_id,
                g.home_name if g.home_id not in cross else g.away_name)
               for games in boards.values() for g in games
               if g.final and (g.home_id not in cross) != (g.away_id not in cross)
               and (g.home_conf if g.home_id not in cross else g.away_conf) in C.D1_CONFERENCES}
    for tid, name in sorted(unknown):
        log(f"ESPN team {tid} ({name}) plays in a D1 conference but is not in teams.csv")

    new_file = not p.exists()
    with p.open("a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new_file:
            w.writeheader()
        w.writerows(sorted(rows, key=lambda r: (r["date"], r["game_id"])))
    # A day is complete once every game on it is over (final, postponed or
    # cancelled) and every box score loaded. A box ESPN still lacks after a
    # week is given up on.
    for d, games in boards.items():
        if all(g.state == "post" for g in games) and (d not in missed or (through - d).days > 7):
            done.add(d.isoformat())
    done_p.write_text("\n".join(sorted(done)) + "\n")
    if missed:
        log(f"{sum(1 for (d, g), b in zip(todo, boxes) if d in missed)} box scores incomplete; retrying next run")
    return len(rows)
