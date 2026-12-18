"""The pipeline: runs every division in order. Owned by Data & Platform.

Entry point: `python -m quant [run|export|prior|warehouse|sql] [--date YYYY-MM-DD]`.

`run` is idempotent and safe to call as often as you like: it collects final
scores for recent days, adds yesterday's box scores to the season game log,
rates every team (once a day), refreshes today's slate and lines, locks any new
picks, grades what has finished, and rebuilds the site.

A failed fetch never stops the run: it is reported as a GitHub warning and the
rest still happens, because ESPN drops lines once games finish and a skipped run
loses them for good.
"""
import argparse
import json
import sys
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from quant import config as C
from quant import model
from quant.betting import ledger, picker, shadow
from quant.data import espn, gamelog, ratings as rt, snapshots as slate, teams, warehouse
from quant.site import export


def et_today() -> date:
    return datetime.now(ZoneInfo(C.TIMEZONE)).date()


def log(msg: str) -> None:
    print(msg, flush=True)


def warn(msg: str) -> None:
    print(f"::warning::{msg}", flush=True)  # shows on the GitHub run page


def attempt(label: str, fn, *args):
    """Run one fetch-dependent step; on failure warn and carry on."""
    try:
        return fn(*args)
    except Exception as e:
        warn(f"{label} failed: {e}")
        return None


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


def team_profiles(today: date, cross: dict[str, str]) -> dict[str, dict]:
    """Our ratings, computed once per betting day from the season's box scores.

    If today's can't be computed, fall back to the last saved ratings for a few
    days rather than stop collecting lines.
    """
    cached = json.loads(C.RATINGS.read_text()) if C.RATINGS.exists() else None
    if cached and cached.get("date") == today.isoformat():
        return cached["teams"]
    season = gamelog.season_for(today)
    try:
        added = gamelog.update(season, today - timedelta(days=1), cross, log=warn)
        prior = rt.load_prior(season)
        if not prior:
            warn(f"no preseason prior for {season}: early-season ratings will be noisy "
                 f"(python -m quant prior --season {season})")
        profiles = rt.compute(gamelog.load(season), today, prior)
        rt.ratings_from_profiles(profiles)  # validates
    except Exception as e:
        if cached and (today - date.fromisoformat(cached["date"])).days <= C.STALE_RATINGS_DAYS:
            warn(f"ratings not refreshed ({e}); using those from {cached['date']}")
            return cached["teams"]
        raise
    C.RATINGS.write_text(json.dumps(
        {"date": today.isoformat(), "season": season, "teams": profiles}, indent=1, sort_keys=True))
    played = sum(p["games"] for p in profiles.values()) // 2
    log(f"ratings: {len(profiles)} teams from {played} games (+{added} new)")
    return profiles


def run(today: date) -> None:
    C.DATA.mkdir(parents=True, exist_ok=True)
    cross = teams.load(C.TEAMS)
    book = ledger.load(C.LEDGER)

    attempt("collecting results", collect_results, today, cross)
    snap = None

    games = attempt("today's scoreboard", espn.fetch_scoreboard, today)
    profiles = attempt("ratings", team_profiles, today, cross)
    if games and profiles:
        ratings = rt.ratings_from_profiles(profiles)
        snap, warns = slate.update(slate.load(today), today, ratings, games, cross)  # Data
        for w in warns:
            warn(w)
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
    elif games == []:
        log(f"no games on {today}")

    pending_dates = {p.date for p in book if p.result == "pending"}
    snaps = {d: slate.load(date.fromisoformat(d)) for d in pending_dates}
    n = picker.settle(book, snaps, today)
    if n:
        log(f"settled {n} picks")
    ledger.save(book, C.LEDGER)
    posted = attempt("shadow book", shadow.update, snap, today)  # Betting: paper trades, even while paused
    if posted and any(posted):
        log(f"shadow book: {posted[0]} paper picks posted, {posted[1]} graded")
    warehouse.build()             # Data: SQL warehouse for R&D / Model / anyone
    tomorrow = today + timedelta(days=1)
    upcoming = attempt("tomorrow's market preview", espn.fetch_scoreboard, tomorrow) or []
    export.write(book, today, export.preview_rows(tomorrow, upcoming, cross))
    s = ledger.summarize(book)
    log(f"season: {s['w']}-{s['l']}-{s['p']}, {s['profit']:+.1f}u")


def collect_history(first: int, last: int) -> None:
    """Fill the game log for past seasons (box scores + the book's lines) for research."""
    cross = teams.load(C.TEAMS)
    for season in range(last, first - 1, -1):
        n = gamelog.update(season, gamelog.season_days(season)[1], cross)
        log(f"{season}: +{n} games ({len(gamelog.load(season))} in the log)")


def build_prior(season: int) -> None:
    """Preseason prior for `season` from the previous season's box scores."""
    last = season - 1
    cross = teams.load(C.TEAMS)
    end = gamelog.season_days(last)[1]
    log(f"collecting the {last} season (first time takes a few minutes)...")
    gamelog.update(last, end, cross)
    # A data-only final: last season's own prior left out, so it isn't counted twice
    # (lab/findings/2026-12-18-model-review.md; 2027 check in lab/findings/2026-12-19-ratings-recency.md).
    final = rt.compute(gamelog.load(last), end + timedelta(days=1), {})
    log(f"wrote {rt.write_prior(rt.make_prior(final), season)} ({len(final)} teams)")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="quant")
    ap.add_argument("command", nargs="?", default="run", choices=["run", "export", "prior", "history", "warehouse", "sql"])
    ap.add_argument("query", nargs="?", help="for `sql`: a SQL string or a path to a .sql file")
    ap.add_argument("--date", type=date.fromisoformat, help="betting day (default: today, ET)")
    ap.add_argument("--season", type=int, help="for `prior`: the season to build a prior for (default: this one)")
    ap.add_argument("--seasons", help="for `history`: a range like 2015-2026")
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
    elif a.command == "history":
        first, _, last = (a.seasons or "").partition("-")
        if not first:
            ap.error("history needs --seasons FIRST-LAST, e.g. 2015-2026")
        collect_history(int(first), int(last or first))
    else:
        build_prior(a.season or gamelog.season_for(today))
    return 0
