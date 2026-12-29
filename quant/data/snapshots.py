"""Daily snapshot of every D1 game. Owned by the Data division.

data/snapshots/<date>.json (on the `store` branch) holds, per game: frozen
morning ratings, line history (open / first seen / latest pre-tip) and the
final score. The Model division adds `proj` and the day's `calibration`.
Schema: docs/CONTRACTS.md. Every run rewrites it, so `latest` ends up as the
closing line. Lines seen before the day's snapshot exists wait in
data/pending/<date>.json (`record_lines`) and seed the snapshot's line history.
"""
import copy
import json
from dataclasses import asdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from quant import config as C
from quant.data import espn, gamelog, linecheck, ratings as rt


def path_for(d: date) -> Path:
    return C.SNAPSHOTS / f"{d.isoformat()}.json"


def load(d: date) -> dict | None:
    p = path_for(d)
    return read(p) if p.exists() else None


def read(p: Path) -> dict:
    """One saved day, with the book under its one name (espn.book_name). Every reader comes through here."""
    snap = json.loads(p.read_text())
    for rec in snap["games"].values():
        if (rec.get("lines") or {}).get("book"):
            rec["lines"]["book"] = espn.book_name(rec["lines"]["book"])
    return snap


def save(snap: dict) -> None:
    C.SNAPSHOTS.mkdir(parents=True, exist_ok=True)
    path_for(date.fromisoformat(snap["date"])).write_text(json.dumps(snap, indent=1, sort_keys=True))


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _line_state(ln: espn.Lines, at: str) -> dict:
    return {
        "home_spread": ln.home_spread, "home_price": ln.home_price, "away_price": ln.away_price,
        "total": ln.total, "over_price": ln.over_price, "under_price": ln.under_price,
        "at": at,
    }


def update(
    snap: dict | None,
    d: date,
    ratings: dict[str, rt.Rating] | None,
    games: list[espn.Game],
    crosswalk: dict[str, str],
) -> tuple[dict, list[str]]:
    """Merge a fresh scoreboard into the day's snapshot. Returns (snapshot, warnings).

    With ratings=None only games already in the snapshot are updated (used when
    collecting final scores for past days). A game the lines-only mode saw before the
    snapshot existed starts from its pending line history (`load_pending`), so the first
    quote ever seen stays `history[0]` and `first`.
    """
    warnings = []
    if snap is None:
        if ratings is None:
            raise ValueError("need ratings to start a new snapshot")
        lg = rt.league(ratings)
        snap = {
            "date": d.isoformat(),
            "season": gamelog.season_for(d),
            "created": now(),
            "league": asdict(lg),
            "params": {"hca_eff": C.HCA_EFF, "model_weight": C.MODEL_WEIGHT,
                       "spread_sigma": C.SPREAD_SIGMA, "total_sigma": C.TOTAL_SIGMA,
                       "projection": C.PROJECTION},
            "games": {},
        }
    pending = (load_pending(d) or {}).get("games", {}) if ratings is not None else {}

    for g in games:
        hn, an = crosswalk.get(g.home_id), crosswalk.get(g.away_id)
        if not hn or not an:
            continue  # non-D1 opponent
        rec = snap["games"].get(g.id)
        if rec is None:
            if ratings is None:
                continue
            if hn not in ratings or an not in ratings:
                warnings.append(f"no rating for {hn if hn not in ratings else an}")
                continue
            early = pending.get(g.id)
            if early and early["home"] == an:  # ESPN swapped the teams overnight: keep the order the lines were stored in
                hn, an = an, hn
            rec = snap["games"][g.id] = {
                "id": g.id, "tipoff": g.tipoff, "neutral": g.neutral,
                "home": hn, "away": an,
                "ratings": {"home": ratings[hn].to_dict(), "away": ratings[an].to_dict()},
                "lines": copy.deepcopy(early["lines"]) if early and early.get("lines") else {},
                "result": None,
            }
        warnings += merge(rec, facing(rec, g, crosswalk), rough_margin(rec, snap["league"]), f"{rec['away']} @ {rec['home']}")
    return snap, sorted(set(warnings))


def facing(rec: dict, g: espn.Game, crosswalk: dict[str, str]) -> espn.Game:
    """`g` with home and away the way `rec` stored them (espn.Game.swapped). Every merge goes through here: without it a
    neutral-site game took the other team's score and spread (19 wrong grades, 2026-12-19 to 12-21)."""
    return g.swapped() if rec["home"] == crosswalk.get(g.away_id) != rec["away"] else g


def merge(rec: dict, g: espn.Game, proj: float | None, label: str) -> list[str]:
    """Fold one scoreboard entry into a game record: tipoff, status, event headline, the line
    (guarded) and the final score. A line is recorded only before tip; `history` grows only when the
    number moves, so re-running with the same feed changes nothing."""
    warnings = []
    rec["tipoff"], rec["status"] = g.tipoff, g.status
    rec["event"] = g.event or None
    ln = g.lines
    at = now()
    try:
        before_tip = _ts(at) < _ts(g.tipoff)
    except (ValueError, TypeError, AttributeError):
        before_tip = False
    if (ln and g.state == "pre" and before_tip
            and (ln.home_spread is not None or ln.total is not None)):
        L = rec["lines"]
        L["book"] = ln.book
        L["open"] = {"home_spread": ln.home_spread_open, "total": ln.total_open}
        cur = _line_state(ln, at)
        warnings += guard(L, ln, cur, proj, label)
        L.setdefault("first", cur)
        if "history" not in L:  # snapshots from before history was kept
            L["history"] = [L["first"]] + ([L["latest"]] if L.get("latest") and L["latest"] != L["first"] else [])

        def same(x, y):
            return {k: v for k, v in x.items() if k != "at"} == {k: v for k, v in y.items() if k != "at"}
        if not same(L.get("latest", {}), cur):
            L["latest"] = cur  # only touch the file when the number moves
        if not same(L["history"][-1], cur):
            L["history"].append(cur)
    if g.final and g.home_score is not None:
        rec["result"] = {"home_score": g.home_score, "away_score": g.away_score}
    return warnings


def recheck(today: date, log: dict[str, dict], days: int = 21) -> list[str]:
    """Hold the last `days` snapshots against the game log ({game id: row}), which gets each score with its box score a day
    later. Corrects a score that differs and, where the teams are stored the other way round, a spread that was too.
    Returns what changed."""
    notes = []
    for k in range(1, days + 1):
        snap, dirty = load(today - timedelta(days=k)), False
        for i, rec in ((snap or {}).get("games") or {}).items():
            row = log.get(i)
            if not row or {row["home"], row["away"]} != {rec["home"], rec["away"]}:
                continue
            same = row["home"] == rec["home"]
            right = {"home_score": row["h_pts" if same else "a_pts"], "away_score": row["a_pts" if same else "h_pts"]}
            if rec.get("result") and rec["result"] != right:
                notes.append(f"{snap['date']} {rec['away']} @ {rec['home']}: score was {rec['result']['away_score']}-{rec['result']['home_score']}, "
                             f"is {right['away_score']}-{right['home_score']}")
                rec["result"], dirty = right, True
            if same or row.get("close_spread") is None:
                continue
            L, close = rec.get("lines") or {}, -row["close_spread"]
            for s in filter(None, (L.get("open"), L.get("first"), L.get("latest"), *(L.get("history") or ()))):
                x = s.get("home_spread")
                if x is not None and x * close < 0 and min(abs(x), abs(close)) >= MIRROR_MIN:
                    s["home_spread"], dirty = -x, True
                    if "home_price" in s:
                        s["home_price"], s["away_price"] = s["away_price"], s["home_price"]
                    notes.append(f"{snap['date']} {rec['away']} @ {rec['home']}: home spread {x:+g} was the other team's")
        if dirty:
            save(snap)
    return notes


# --- Lines before the snapshot: the opener ------------------------------------
# DraftKings posts a day's college lines the evening before (quant/data/desk.py
# has the measurements), long before the day's snapshot is created at
# 10:07 ET, and they move. `quant lines` (and every full run, for the days ahead)
# records each quote as soon as it exists: into the day's snapshot when the game is in
# it, else into data/pending/<day>.json. When the full run creates the game's record
# it starts from that history, so `first` / `history[0]` is the true first quote.

def pending_path(d: date) -> Path:
    return C.PENDING / f"{d.isoformat()}.json"


def load_pending(d: date) -> dict | None:
    p = pending_path(d)
    return json.loads(p.read_text()) if p.exists() else None


def _save_pending(doc: dict) -> None:
    p = pending_path(date.fromisoformat(doc["date"]))
    if not doc["games"]:
        p.unlink(missing_ok=True)
        return
    C.PENDING.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(doc, indent=1, sort_keys=True))


def record_lines(d: date, games: list[espn.Game], crosswalk: dict[str, str],
                 ratings: dict[str, rt.Rating] | None = None) -> tuple[int, list[str]]:
    """Record the quotes on `d`'s scoreboard, without ratings, model or picks. Games already
    in the day's snapshot are updated there; the rest go to the pending file (only once
    they have a line). `ratings` (yesterday's, from ratings.json) only feed the spread
    guard's projection and are not stored. Returns (games with a line, warnings)."""
    snap = load(d)
    pend = load_pending(d) or {"date": d.isoformat(), "season": gamelog.season_for(d), "games": {}}
    lg = rt.league(ratings) if ratings else None
    warnings, touched_snap = [], False
    for g in games:
        hn, an = crosswalk.get(g.home_id), crosswalk.get(g.away_id)
        if not hn or not an:
            continue  # non-D1 opponent
        rec = (snap or {}).get("games", {}).get(g.id)
        if rec is not None:
            warnings += merge(rec, facing(rec, g, crosswalk), rough_margin(rec, snap["league"]), f"{rec['away']} @ {rec['home']}")
            touched_snap = True
            continue
        rec = pend["games"].get(g.id)
        if rec is None:
            if not (g.lines and (g.lines.home_spread is not None or g.lines.total is not None)):
                continue  # nothing to record yet
            rec = {"id": g.id, "tipoff": g.tipoff, "neutral": g.neutral, "home": hn, "away": an,
                   "lines": {}, "result": None}
        hn, an = rec["home"], rec["away"]
        proj = None
        if lg and hn in ratings and an in ratings:
            proj = linecheck.margin(ratings[hn].to_dict(), ratings[an].to_dict(), lg.eff, lg.tempo, g.neutral)
        warnings += merge(rec, facing(rec, g, crosswalk), proj, f"{an} @ {hn}")
        if rec["lines"]:
            pend["games"][g.id] = rec
    if touched_snap:
        save(snap)
    _save_pending(pend)
    held = [r for r in ((snap or {}).get("games", {}) | pend["games"]).values() if r["lines"].get("first")]
    return len(held), sorted(set(warnings))


def record_early(d: date, games: list[espn.Game], crosswalk: dict[str, str]) -> int:
    """Log the quotes of a day further out than `LINES_AHEAD_DAYS` in data/early/<day>.json, and return how
    many games have one. DraftKings opens some big games long before the desk's window: on 2026-12-25 all five
    NBA games had left their opening number by our first look. Research only and kept apart on purpose: no rule
    bets a quote from here, and `first` in the pending file and the snapshot is still the first quote inside
    the window, so the forward tests keep making the bets they were registered to make."""
    p = C.EARLY / f"{d.isoformat()}.json"
    doc = json.loads(p.read_text()) if p.exists() else {"date": d.isoformat(), "season": gamelog.season_for(d), "games": {}}
    for g in games:
        hn, an = crosswalk.get(g.home_id), crosswalk.get(g.away_id)
        if not hn or not an:
            continue
        rec = doc["games"].get(g.id) or {"id": g.id, "tipoff": g.tipoff, "neutral": g.neutral, "home": hn, "away": an, "lines": {}}
        merge(rec, facing(rec, g, crosswalk), None, f"{an} @ {hn}")
        if rec["lines"]:
            doc["games"][g.id] = rec
    if doc["games"]:
        C.EARLY.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(doc, indent=1, sort_keys=True))
    return len(doc["games"])


def evening_snapshot(pend: dict, ratings: dict[str, rt.Rating]) -> dict:
    """A pending day in the snapshot's shape, rated with the ratings we already have, so the Model
    and the Betting desk can act on an opener the moment it posts. Never saved: the day's real
    snapshot is made by its first full run, with that morning's ratings."""
    return {"date": pend["date"], "season": pend["season"], "league": asdict(rt.league(ratings)),
            "games": {k: {**copy.deepcopy(g), "ratings": {"home": ratings[g["home"]].to_dict(),
                                                          "away": ratings[g["away"]].to_dict()}}
                      for k, g in pend["games"].items() if g["home"] in ratings and g["away"] in ratings}}


def scheduled(d: date, days: int = 3) -> dict[str, str]:
    """{team: its last date on the schedule in the `days` before `d`}, played or not. The evening
    before a game, tonight's games aren't in the game log yet, but the schedule is known."""
    out = {}
    for k in range(days, 0, -1):
        day = d - timedelta(days=k)
        for doc in (load_pending(day), load(day)):
            for g in ((doc or {}).get("games") or {}).values():
                if g.get("status") not in ("STATUS_POSTPONED", "STATUS_CANCELED"):
                    out[g["home"]] = out[g["away"]] = day.isoformat()
    return out


def prune_pending(today: date) -> None:
    """Drop pending files for days already past, and pending games a snapshot now holds."""
    if not C.PENDING.exists():
        return
    for p in C.PENDING.glob("*.json"):
        d = date.fromisoformat(p.stem)
        if d < today:
            p.unlink()
            continue
        snap = load(d)
        if snap:
            doc = json.loads(p.read_text())
            doc["games"] = {k: v for k, v in doc["games"].items() if k not in snap["games"]}
            _save_pending(doc)


# --- Spreads pinned to the wrong team -----------------------------------------
# ESPN's feed sometimes attaches a spread to the wrong team (lab/findings/
# 2026-12-19-line-hygiene.md). A flipped 2.5 looks like a 5-point edge, under
# MAX_RAW_EDGE, so such a quote must never reach the betting desk. Its spread is
# blanked before it is stored (totals are kept) and noted under lines.rejected;
# lines.flag lists why. Checks, strongest first:
#   quote_side   the quote's favourite is the same book's moneyline underdog
#   open_side    the same for the opener (lines.open.home_spread is blanked)
#   quote_mirror no moneyline to check, and the quote is the mirror image of an
#                earlier quote or the opener: whichever side our ratings' projection
#                backs survives (an earlier quote, such as the first observation, can be
#                the one rejected), and with no clear projection both go. With nothing
#                to compare against, a quote whose favourite is our projection's
#                underdog (both by 2.5+) is dropped.

MIRROR_MIN = 2.5  # both numbers at least this big and of opposite sign, within 2 points of each other


def mirror(a: float | None, b: float | None) -> bool:
    return (a is not None and b is not None and a * b < 0 and min(abs(a), abs(b)) >= MIRROR_MIN
            and abs(a + b) <= 2)


def rough_margin(rec: dict, league: dict) -> float | None:
    """Our raw projected margin (home minus away) from the frozen ratings."""
    try:
        h, a = rec["ratings"]["home"], rec["ratings"]["away"]
        return linecheck.margin(h, a, league["eff"], league["tempo"], rec["neutral"])
    except (KeyError, TypeError, ZeroDivisionError):
        return None


def _reject(L: dict, state: dict, why: str) -> None:
    if state.get("home_spread") is None:
        return
    note = {"home_spread": state["home_spread"], "at": state["at"], "why": why}
    if note not in L.setdefault("rejected", []):
        L["rejected"].append(note)
    state.update(home_spread=None, home_price=None, away_price=None)
    L["flag"] = ";".join(sorted(set(filter(None, (L.get("flag") or "").split(";"))) | {why}))


def guard(L: dict, ln: espn.Lines, cur: dict, proj: float | None, label: str) -> list[str]:
    """Blank `cur`'s spread (or an earlier stored one) when it is pinned to the wrong team."""
    warns = []
    opener = L["open"]
    if ln.open_side_suspect and opener.get("home_spread") is not None:
        _reject(L, {"home_spread": opener["home_spread"], "at": cur["at"]}, "open_side")
        opener["home_spread"] = None
        warns.append(f"{label}: opening spread {ln.home_spread_open:+g} contradicts the opening moneyline; dropped")
    s = cur["home_spread"]
    if s is None:
        return warns
    if ln.home_ml is not None and ln.away_ml is not None:
        if espn.side_conflict(s, ln.home_ml, ln.away_ml):
            _reject(L, cur, "quote_side")
            warns.append(f"{label}: spread {s:+g} contradicts the moneyline "
                         f"({ln.home_ml:+d}/{ln.away_ml:+d}); dropped")
        return warns
    # No moneyline: compare with what we already hold, then with our own projection.
    earlier = [x for x in (L.get("first"), L.get("latest"), *L.get("history", ()))
               if x and mirror(s, x.get("home_spread"))]
    open_mirrors = mirror(s, opener.get("home_spread"))
    clear = proj is not None and abs(proj) >= 1
    if earlier or open_mirrors:
        if clear and (proj > 0) == (s < 0):  # our ratings back the new quote: the old one was flipped
            for x in earlier:
                _reject(L, x, "quote_mirror")
            if open_mirrors:
                _reject(L, {"home_spread": opener["home_spread"], "at": cur["at"]}, "open_side")
                opener["home_spread"] = None
            warns.append(f"{label}: earlier spread mirrors {s:+g} and our ratings back {s:+g}; dropped the earlier")
            return warns
        if not clear:  # no way to tell which is right: trust neither
            for x in earlier:
                _reject(L, x, "quote_mirror")
    elif not (proj is not None and s * proj > 0 and min(abs(s), abs(proj)) >= MIRROR_MIN):
        return warns  # (s * proj > 0: the spread's favourite is our projection's underdog)
    _reject(L, cur, "quote_mirror")
    warns.append(f"{label}: spread {s:+g} mirrors an earlier quote or our projection, with no moneyline "
                 "to say which is right; dropped")
    return warns


# --- Which line to judge a game by -------------------------------------------
# `history` holds every distinct line the desk's runs saw, oldest first. Two
# readings of it matter more than the last-second close:
#   pregame: the line on the board PREGAME_MINUTES before tip, i.e. what you'd see
#            making picks an hour or two out (lines every 10-15 minutes catch this window)
#   held:    the line that stood for the longest time before tip

def _ts(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def pregame_line(rec: dict) -> dict:
    hist = (rec.get("lines") or {}).get("history") or []
    if not hist or not rec.get("tipoff"):
        return {}
    cutoff = _ts(rec["tipoff"]).timestamp() - C.PREGAME_MINUTES * 60
    before = [h for h in hist if _ts(h["at"]).timestamp() <= cutoff]
    return (before or hist[:1])[-1]


def held_line(rec: dict) -> dict:
    hist = (rec.get("lines") or {}).get("history") or []
    if not hist or not rec.get("tipoff"):
        return {}
    tip = _ts(rec["tipoff"]).timestamp()
    best, best_t = hist[-1], -1.0
    for i, h in enumerate(hist):
        end = _ts(hist[i + 1]["at"]).timestamp() if i + 1 < len(hist) else tip
        held = max(0.0, min(end, tip) - _ts(h["at"]).timestamp())
        if held > best_t:
            best, best_t = h, held
    return best

