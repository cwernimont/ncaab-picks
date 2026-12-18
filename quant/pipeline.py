"""The pipeline: runs every division in order. Owned by Data & Platform.

Entry point: `python -m quant [run|export|teams|warehouse|sql] [--date YYYY-MM-DD]`.

`run` is idempotent and safe to call as often as you like: it collects final
scores for recent days, refreshes today's slate and lines, locks any new picks,
grades what has finished, and rebuilds the site.
"""
import argparse
import json
import sys
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from quant import config as C
from quant import model
from quant.betting import ledger, picker
from quant.data import espn, snapshots as slate, teams, torvik, warehouse
from quant.site import export


def et_today() -> date:
    return datetime.now(ZoneInfo(C.TIMEZONE)).date()


def log(msg: str) -> None:
    print(msg, flush=True)


def collect_results(today: date, cross: dict[str, str]) -> None:
    for k in range(1, C.VOID_AFTER_DAYS + 2):
        d = today - timedelta(days=k)
        snap = slate.load(d)
        if not snap or all(g.get("result") for g in snap["games"].values()):
            continue
        snap, _ = slate.update(snap, d, None, espn.fetch_scoreboard(d), cross)
        slate.save(snap)
        done = sum(1 for g in snap["games"].values() if g.get("result"))
        log(f"results {d}: {done}/{len(snap['games'])} final")


def team_profiles(today: date) -> dict[str, dict]:
    """Torvik profiles, fetched at most once per betting day."""
    if C.RATINGS.exists():
        cached = json.loads(C.RATINGS.read_text())
        if cached.get("date") == today.isoformat():
            return cached["teams"]
    season = torvik.season_for(today)
    profiles = torvik.fetch_profiles(season)
    C.RATINGS.write_text(json.dumps(
        {"date": today.isoformat(), "season": season, "teams": profiles}, indent=1, sort_keys=True))
    log(f"ratings: refreshed {len(profiles)} Torvik team profiles")
    return profiles


def run(today: date) -> None:
    C.DATA.mkdir(parents=True, exist_ok=True)
    cross = teams.load(C.TEAMS)
    book = ledger.load(C.LEDGER)

    collect_results(today, cross)

    games = espn.fetch_scoreboard(today)
    if games:
        ratings = torvik.ratings_from_profiles(team_profiles(today))  # required on game days
        snap, warns = slate.update(slate.load(today), today, ratings, games, cross)  # Data
        for w in warns:
            log(f"warning: {w}")
        if snap["games"]:
            model.annotate(snap)                   # Model: projections + slate calibration
            new = picker.make_picks(snap, book)    # Betting desk: lock picks
            slate.save(snap)
            lined = sum(1 for g in snap["games"].values() if g["lines"].get("latest"))
            cal = snap["calibration"]
            log(f"slate {today}: {len(snap['games'])} D1 games, {lined} with lines; "
                f"calibration spread x{cal['spread_scale']}, total x{cal['total_scale']}")
            book += new
            for p in new:
                log(f"PICK {p.selection} {p.price:+d} ({p.units:g}u, EV {p.ev:.1%})")
    else:
        log(f"no games on {today}")
        try:  # keep the Matchup/Rubric tabs fresh, but an off-season 404 is fine
            team_profiles(today)
        except Exception as e:
            log(f"ratings not refreshed: {e}")

    pending_dates = {p.date for p in book if p.result == "pending"}
    snaps = {d: slate.load(date.fromisoformat(d)) for d in pending_dates}
    n = picker.settle(book, snaps, today)
    if n:
        log(f"settled {n} picks")
    ledger.save(book, C.LEDGER)
    warehouse.build()             # Data: SQL warehouse for R&D / Model / anyone
    export.write(book, today)     # Site: JSON + dashboard (+ a copy of the warehouse)
    s = ledger.summarize(book)
    log(f"season: {s['w']}-{s['l']}-{s['p']}, {s['profit']:+.1f}u")


def rebuild_teams(today: date) -> None:
    ratings = torvik.fetch(torvik.season_for(today))
    rows, missing = teams.build(list(ratings), espn.fetch_teams())
    teams.write(rows, C.TEAMS)
    log(f"wrote {len(rows)} teams to {C.TEAMS}")
    if missing:
        log(f"UNMATCHED (add to teams.OVERRIDES): {missing}")
        sys.exit(1)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="quant")
    ap.add_argument("command", nargs="?", default="run", choices=["run", "export", "teams", "warehouse", "sql"])
    ap.add_argument("query", nargs="?", help="for `sql`: a SQL string or a path to a .sql file")
    ap.add_argument("--date", type=date.fromisoformat, help="betting day (default: today, ET)")
    a = ap.parse_args(argv)
    today = a.date or et_today()
    if a.command == "run":
        run(today)
    elif a.command == "export":
        warehouse.build()
        export.write(ledger.load(C.LEDGER), today)
    elif a.command == "warehouse":
        log(f"built {warehouse.build()}")
    elif a.command == "sql":
        if not a.query:
            ap.error("sql needs a query or a .sql file")
        if not C.WAREHOUSE.exists():
            warehouse.build()
        from pathlib import Path
        q = Path(a.query).read_text() if a.query.endswith(".sql") else a.query
        warehouse.print_table(*warehouse.query(q))
    else:
        rebuild_teams(today)
    return 0
