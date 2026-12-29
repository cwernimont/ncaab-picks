"""The pipeline: runs every division in order. Owned by Data & Platform.

Entry point: `python -m quant [run|lines|desk|alerts|export|prior|history|warehouse|sql] [--date YYYY-MM-DD]`.

`run` is idempotent and safe to call as often as you like: it collects final
scores for recent days, adds yesterday's box scores to the season game log,
rates every team (once a day), refreshes today's slate and lines, locks any new
picks, grades what has finished, and rebuilds the site. It also records the lines
already posted for the next `LINES_AHEAD_DAYS` days.

`lines` is the cheap overnight mode: it records quotes for today and the days ahead, so
DraftKings' opener is caught whenever it posts (`snapshots.record_lines`), and bets the
opener rules on it right then, with the ratings already saved (`post_openers`). It never
computes ratings, grades, or builds the warehouse or site.

`desk` is how production calls the two: one long job that runs `lines` every 10-15 minutes
and `run` hourly, saving to store after each (quant/data/desk.py).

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
from quant.betting import alerts, evaluator, ledger, picker, shadow
from quant.data import espn, gamelog, history, ratings as rt, snapshots as slate, teams, warehouse
from quant.site import export


def et_today() -> date:
    return datetime.now(ZoneInfo(C.TIMEZONE)).date()


def site_today() -> date:
    """The day the page shows: tonight's games stay up until SITE_DAY_STARTS, so a late West Coast game isn't lost at midnight."""
    return (datetime.now(ZoneInfo(C.TIMEZONE)) - timedelta(hours=C.SITE_DAY_STARTS)).date()


def log(msg: str) -> None:
    print(msg, flush=True)


def warn(msg: str) -> None:
    print(f"::warning::{msg}", flush=True)  # shows on the GitHub run page


FAILED = []  # the steps of this run that broke and must not stay broken unseen


def attempt(label: str, fn, *args):
    """Run one fetch-dependent step; on failure warn and carry on. A failure in ours, not a slow ESPN, also makes `quant`
    exit with C.PARTIAL: what was done is still saved, and the desk's alarm counts it."""
    try:
        return fn(*args)
    except Exception as e:
        warn(f"{label} failed: {type(e).__name__}: {e}")
        if label in MUST_WORK:
            FAILED.append(label)
        return None


MUST_WORK = {"collecting results", "ratings", "openers", "checking results", "the game log", "shadow book", "late games", "evaluator", "warehouse", "site", "the bets on the page"}


def collect_results(today: date, cross: dict[str, str], days: int = C.VOID_AFTER_DAYS + 1) -> None:
    for k in range(1, days + 1):
        d = today - timedelta(days=k)
        snap = slate.load(d)
        if not snap or all(g.get("result") for g in snap["games"].values()):
            continue
        games = attempt(f"scoreboard {d}", espn.fetch_scoreboard, d)  # one day that won't load must not cost the others
        if games is None:
            continue
        snap, _ = slate.update(snap, d, None, games, cross)
        slate.save(snap)
        done = sum(1 for g in snap["games"].values() if g.get("result"))
        log(f"results {d}: {done}/{len(snap['games'])} final")


def finish_night(today: date, cross: dict[str, str]) -> None:
    """Grade the bets of games that end after the last full run (11:07 PM ET). Until 2026-12-29 West Coast games waited
    for 10:07 the next morning, so last night's record was short at breakfast. Asks ESPN only while a bet is waiting."""
    if slate.load(today):
        return  # the morning's full run has been, and grades from here on
    night, book = (today - timedelta(days=1)).isoformat(), ledger.load(C.LEDGER)
    if not any(p.result == "pending" and p.date == night for p in [*book, *shadow.load()]):
        return
    collect_results(today, cross, days=1)
    if picker.settle(book, {night: slate.load(date.fromisoformat(night))}, today):
        ledger.save(book, C.LEDGER)
    n = shadow.update(None, today)[1]
    if n:
        log(f"{night}: {n} late paper bets graded")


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
        prior = rt.load_prior(season, C.HISTORY_PRIORS)
        if not prior:
            prior = {r["team"]: r for r in new_prior(season)}
            log(f"no history/{season}.csv prior committed; using one built from the game logs")
        profiles = rt.compute(gamelog.load(season), today, prior, prior_games=C.HISTORY_PRIOR_GAMES)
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

    ahead = attempt("lines for the days ahead", lambda: record_ahead(
        today, cross, rt.ratings_from_profiles(profiles) if profiles else None)) or {}

    if profiles:
        book += attempt("openers", post_openers, today, book) or []
    attempt("early lines", record_early, today, cross)

    # Every score and closing line is checked against the game log, a second reading of ESPN a day later.
    logged = {r["game_id"]: r for r in attempt("the game log", gamelog.load, gamelog.season_for(today)) or []}
    for note in attempt("checking results", slate.recheck, today, logged) or []:
        warn(f"corrected: {note}")
    pending_dates = {p.date for p in book if p.result == "pending"}
    snaps = {d: slate.load(date.fromisoformat(d)) for d in pending_dates}
    n = picker.settle(book, snaps, today)
    if n:
        log(f"settled {n} picks")
    for note in ledger.recheck(book, logged):
        warn(f"corrected pick: {note}")
    ledger.save(book, C.LEDGER)
    posted = attempt("shadow book", shadow.update, snap, today, logged)  # Betting: paper trades, even while paused
    if posted and any(posted):
        log(f"shadow book: {posted[0]} paper picks posted, {posted[1]} graded")
        for note in posted[2]:
            warn(f"corrected paper bet: {note}")
    for problem in attempt("evaluator", evaluator.update, today) or []:  # Betting: keep, watch or drop, and whether that can be trusted
        warn(f"evaluator: {problem}")
    attempt("warehouse", warehouse.build)  # Data: SQL warehouse for R&D / Model / anyone. A page that won't build must not cost the day's lines
    tomorrow = today + timedelta(days=1)
    upcoming = ahead.get(tomorrow)
    if upcoming is None:
        upcoming = attempt("tomorrow's market preview", espn.fetch_scoreboard, tomorrow) or []
    attempt("site", lambda: export.write(book, today, export.preview_rows(tomorrow, upcoming, cross)))
    attempt("the bets on the page", export.check_shadow)
    s = ledger.summarize(book)
    log(f"season: {s['w']}-{s['l']}-{s['p']}, {s['profit']:+.1f}u")


def saved_ratings() -> dict | None:
    """Yesterday's (or today's) ratings from ratings.json, for the spread guard only."""
    try:
        return rt.ratings_from_profiles(json.loads(C.RATINGS.read_text())["teams"])
    except Exception as e:
        warn(f"no saved ratings for the spread guard ({e}); guarding on the moneyline alone")
        return None


def record_ahead(today: date, cross: dict[str, str], ratings, days: int | None = None,
                 first: int = 1) -> dict[date, list]:
    """Record the posted lines for days `first`..`days` after today (snapshots.record_lines).
    Each scoreboard fetch may fail on its own. Returns the fetched scoreboards by day."""
    days = C.LINES_AHEAD_DAYS if days is None else days
    if ratings is None and first > 0:
        ratings = saved_ratings()
    fetched = {}
    for k in range(first, days + 1):
        d = today + timedelta(days=k)
        games = attempt(f"scoreboard {d}", espn.fetch_scoreboard, d)
        if games is None:
            continue
        fetched[d] = games
        held, warns = slate.record_lines(d, games, cross, ratings)
        for w in warns:
            warn(w)
        log(f"lines {d}: {held} D1 games with a line ({len(games)} on the scoreboard)")
    slate.prune_pending(today)
    return fetched


def record_early(today: date, cross: dict[str, str]) -> None:
    """Log the quotes already up for the days past `LINES_AHEAD_DAYS` (snapshots.record_early). Nothing bets them."""
    for k in range(C.LINES_AHEAD_DAYS + 1, C.EARLY_DAYS + 1):
        d = today + timedelta(days=k)
        n = slate.record_early(d, espn.fetch_scoreboard(d), cross)
        if n:
            log(f"early lines {d}: {n} games")


def post_openers(today: date, book: list) -> list:
    """Betting on openers the moment they post (usually the evening before): project each pending
    day that has a fresh quote with the ratings we already have, post the shadow book's opener bets,
    and return any real picks from LIVE_RULES (none while PICKS_PAUSED)."""
    now, picks, saved = shadow._ts(slate.now()), [], None
    for k in range(C.LINES_AHEAD_DAYS + 1):
        d = today + timedelta(days=k)
        pend = slate.load_pending(d)
        if not pend or not any(shadow.standing(g["lines"], m, now) for g in pend["games"].values() for m in ("spread", "total")):
            continue
        if saved is None:
            if not C.RATINGS.exists():
                return picks
            saved = json.loads(C.RATINGS.read_text())
        if (d - date.fromisoformat(saved["date"])).days > C.LINES_AHEAD_DAYS + C.STALE_RATINGS_DAYS:
            warn(f"openers for {d}: ratings are from {saved['date']}; not betting")
            continue
        snap = model.first_look(pend, saved["teams"])
        n = shadow.post_openers(snap)
        real = picker.make_picks(snap, book + picks) if C.LIVE_RULES else []  # the EV picker waits for the full run
        picks += real
        if n or real:
            log(f"openers {d}: {n} paper picks" + (f", {len(real)} real" if real else ""))
    return picks


def lines_only(today: date, days: int) -> None:
    """`quant lines`: record quotes for today and the next `days` days, and bet the openers among
    them (post_openers). No ratings, grading, warehouse or site."""
    cross = teams.load(C.TEAMS)
    fetched = record_ahead(today, cross, saved_ratings(), days, first=0)
    book = ledger.load(C.LEDGER)
    new = attempt("openers", post_openers, today, book)
    if new:
        ledger.save(book + new, C.LEDGER)
    attempt("late games", finish_night, today, cross)
    if not fetched:  # every scoreboard failed: a failed step, so the desk's alarm can count it
        raise SystemExit("no scoreboard answered; no quotes recorded")


def collect_history(first: int, last: int) -> None:
    """Fill the game log for past seasons (box scores + the book's lines) for research."""
    cross = teams.load(C.TEAMS)
    for season in range(last, first - 1, -1):
        n = gamelog.update(season, gamelog.season_days(season)[1], cross, log=log, recheck=True)
        log(f"{season}: +{n} games ({len(gamelog.load(season))} in the log)")


def new_prior(season: int) -> list[dict]:
    """The preseason ratings of `season` (quant/data/history.py); without enough logged seasons, last season's alone."""
    rows = history.make_prior(season, coming_conferences(season))
    if not rows:
        warn("too few logged seasons for the full preseason rating; using last season's alone")
        rows = rt.make_prior(history.plain_final(season))
    return rows


def coming_conferences(season: int) -> dict[str, str]:
    """{team: the conference it plays in this season}, from its games so far or, before the season, from the first
    weeks of the schedule. A team found in neither keeps last season's."""
    played = history.conferences(gamelog.load(season))
    if len(played) >= 300:
        return played
    cross, out = teams.load(C.TEAMS), {}
    first = gamelog.season_days(season)[0]
    for k in range(SCHEDULE_DAYS):
        for g in attempt("the coming schedule", espn.fetch_scoreboard, first + timedelta(days=k)) or []:
            for team_id, conf in ((g.home_id, g.home_conf), (g.away_id, g.away_conf)):
                if team_id in cross and conf in C.D1_CONFERENCES:
                    out[cross[team_id]] = C.D1_CONFERENCES[conf]
    return {**out, **played}


SCHEDULE_DAYS = 14  # by then nearly every team has a game on the schedule


def build_prior(season: int) -> None:
    """Both preseason priors for `season`: the live one from every earlier season, and the betting rules' plain one."""
    last = season - 1
    cross = teams.load(C.TEAMS)
    end = gamelog.season_days(last)[1]
    log(f"collecting the {last} season (first time takes a few minutes)...")
    gamelog.update(last, end, cross)
    rows = new_prior(season)
    log(f"wrote {rt.write_prior(rows, season, C.HISTORY_PRIORS)} ({len(rows)} teams)")
    log(f"wrote {rt.write_prior(rt.make_prior(history.plain_final(season)), season)}")


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["desk"]:  # its own options: python -m quant desk --help
        from quant.data import desk
        return desk.main(argv[1:])
    ap = argparse.ArgumentParser(prog="quant")
    ap.add_argument("command", nargs="?", default="run", choices=["run", "lines", "desk", "alerts", "export", "prior", "history", "warehouse", "sql"])
    ap.add_argument("query", nargs="?", help="for `sql`: a SQL string or a path to a .sql file")
    ap.add_argument("--date", type=date.fromisoformat, help="betting day (default: today, ET)")
    ap.add_argument("--season", type=int, help="for `prior`: the season to build a prior for (default: this one)")
    ap.add_argument("--seasons", help="for `history`: a range like 2015-2026")
    ap.add_argument("--days", type=int, default=C.LINES_AHEAD_DAYS,
                    help="for `lines`: days past today to record (default %(default)s)")
    ap.add_argument("--preview", action="store_true",
                    help="for `export`: fetch tomorrow's scoreboard, and today's before its first full run (the deploy job)")
    ap.add_argument("--since", help="for `alerts`: alert on opener bets posted since this UTC time")
    ap.add_argument("--speed", action="store_true", help="for `alerts`: how long past alerts took to leave")
    ap.add_argument("--send", action="store_true", help="for `alerts`: send ALERT_MESSAGE, or a test (the alerts workflow)")
    a = ap.parse_args(argv)
    today = a.date or (site_today() if a.command == "export" else et_today())
    if a.command == "run":
        run(today)
    elif a.command == "lines":
        lines_only(today, a.days)
    elif a.command == "alerts":
        if a.send:
            return alerts.send_from_env()
        from quant.data import desk
        if a.speed:
            runs = desk.github("GET", "actions/workflows/alerts.yml/runs?per_page=100")
            log("GitHub didn't answer, so there is nothing to measure." if runs is None else alerts.speed(runs["workflow_runs"]))
            return int(runs is None)
        if not a.since:
            ap.error("alerts needs --since, --send or --speed")
        msg = alerts.new_bets(a.since)
        if msg:
            log(f"alert: {msg['title']}")
            return 0 if desk.dispatch("alerts.yml", {"message": json.dumps(msg), "at": msg["at"]}) else 1
    elif a.command == "export":
        warehouse.build()
        preview = todays = None
        if a.preview:
            cross, tomorrow = teams.load(C.TEAMS), today + timedelta(days=1)
            if not slate.load(today):  # before the day's first full run
                todays = export.preview_rows(today, attempt("today's scoreboard", espn.fetch_scoreboard, today) or [], cross)
            games = attempt("tomorrow's market preview", espn.fetch_scoreboard, tomorrow) or []
            preview = export.preview_rows(tomorrow, games, cross)
        export.write(ledger.load(C.LEDGER), today, preview, todays)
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
    return C.PARTIAL if FAILED else 0
