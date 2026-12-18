"""The season game log: every finished D1-vs-D1 game with both box scores, from ESPN.

Raw material for our own ratings (quant/data/ratings.py). Stored on the store
branch as data/games/<season>.csv, one row per game, plus <season>.days listing
the dates already collected in full. Each run fetches only what is missing, in
parallel, so the first run of a season backfills it and later runs add a day.
"""
import csv
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

from quant import config as C
from quant.data import espn

BOX = ("fgm", "fga", "tpm", "tpa", "ftm", "fta", "orb", "drb", "to", "ast")
FIELDS = (["date", "game_id", "neutral", "conf_game", "periods", "home", "away",
           "home_conf", "away_conf", "h_pts", "a_pts"]
          + [f"{s}_{k}" for s in ("h", "a") for k in BOX])
INT = {f for f in FIELDS if f.startswith(("h_", "a_"))} | {"periods"}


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
        r["neutral"] = r["neutral"] == "1"
        r["conf_game"] = r["conf_game"] == "1"
    return rows


def _done_path(season: int) -> Path:
    return C.GAMES / f"{season}.days"


def _row(g: espn.Game, d: date, cross: dict[str, str], box: dict) -> dict | None:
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
    return r


def update(season: int, through: date, cross: dict[str, str], log=print) -> int:
    """Collect every missing final game of `season` up to and including `through`."""
    first, last = season_days(season)
    last = min(last, through)
    C.GAMES.mkdir(parents=True, exist_ok=True)
    done_p = _done_path(season)
    done = set(done_p.read_text().split()) if done_p.exists() else set()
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

        def box(item):
            try:
                return espn.fetch_box(item[1].id)
            except RuntimeError:
                return {}
        boxes = list(pool.map(box, todo))

    rows, missed = [], set()
    for (d, g), b in zip(todo, boxes):
        r = _row(g, d, cross, b)
        if r:
            rows.append(r)
        else:
            missed.add(d)
    unknown = {(g.home_id if g.home_id not in cross else g.away_id,
                g.home_name if g.home_id not in cross else g.away_name)
               for games in boards.values() for g in games
               if g.final and (g.home_id not in cross) != (g.away_id not in cross)
               and (g.home_conf if g.home_id not in cross else g.away_conf) in C.D1_CONFERENCES}
    for tid, name in sorted(unknown):
        log(f"ESPN team {tid} ({name}) plays in a D1 conference but is not in teams.csv")

    p = path(season)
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
