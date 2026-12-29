"""One full day end to end against captured ESPN responses."""
import json
from dataclasses import replace
from datetime import date

from quant import pipeline as cli, research
from quant.betting import ledger
from quant import config as C
from quant.data import gamelog


def test_full_day_cycle(sandbox, monkeypatch):
    # Loosen the bar so the three fixture games produce picks we can grade.
    monkeypatch.setattr(C, "MIN_EV", -1.0)
    monkeypatch.setattr(C, "PICKS_PAUSED", False)  # exercise the betting desk even while live picks are paused
    monkeypatch.setattr(C, "MIN_UNITS", 0.0)
    monkeypatch.setattr(C, "MODEL_WEIGHT", 0.35)  # enough trust in the model for fixture picks to stake
    monkeypatch.setattr(C, "LINES_AHEAD_DAYS", 0)  # the fixture serves the same games on every date
    day = date(2026, 12, 18)
    # Shadow book: a paper rule that backs every road team at the first line we see.
    from quant.betting import shadow
    probe = shadow.Rule("probe-away-open", "probe", "spread", "open", lambda g: "away", "tests", "2026")
    monkeypatch.setattr(shadow, "RULES", shadow.RULES + [probe])

    monkeypatch.setattr("quant.data.snapshots.now", lambda: "2026-12-18T10:00:00Z")
    cli.run(day)
    snap = json.loads((C.SNAPSHOTS / "2026-12-18.json").read_text())
    assert len(snap["games"]) == 3  # the non-D1 game is dropped
    g = snap["games"]["401925825"]
    assert g["home"] == "Illinois Chicago" and g["lines"]["latest"]["home_spread"] == -1.5
    from quant.betting import picker
    with monkeypatch.context() as paused:
        paused.setattr(C, "PICKS_PAUSED", True)
        assert picker.make_picks(snap, []) == []
        assert picker.select(snap, [])
        assert C.PICKS_PAUSED
    meta = json.loads((C.SITE / "data/meta.json").read_text())
    assert meta["display_names"]["Illinois Chicago"] == "UIC"
    assert meta["preview"] and all(g["date"] == "2026-12-19" for g in meta["preview"])
    assert not (C.SNAPSHOTS / "2026-12-19.json").exists()
    picks = ledger.load(C.LEDGER)
    assert picks and all(p.result == "pending" for p in picks)
    assert {p.pick_id for p in picks} == {f"{p.game_id}-{p.market}" for p in picks}

    # A stale "pre" response after tip must not replace the close.
    from quant.data import snapshots, espn, teams
    games = espn.fetch_scoreboard(day)
    next(x for x in games if x.id == g["id"]).lines.home_spread = -9
    monkeypatch.setattr(snapshots, "now", lambda: "2026-12-19T12:00:00Z")
    snapshots.update(snap, day, None, games, teams.load(C.TEAMS))
    assert g["lines"]["latest"]["home_spread"] == -1.5

    # Paper picks post even while real picks are paused, at the line and price we saw.
    paper = [p for p in shadow.load() if p.rule == "probe-away-open"]
    assert len(paper) == 3 and all(p.result == "pending" and p.price for p in paper)
    uic = next(p for p in paper if p.game_id == "401925825")
    assert uic.side == "away" and uic.line == 1.5 and uic.posted_at == "2026-12-18T10:00:00Z"

    # Running again must not duplicate picks, real or paper, or move a locked paper pick.
    monkeypatch.setattr("quant.data.snapshots.now", lambda: "2026-12-18T11:00:00Z")
    cli.run(day)
    assert len(ledger.load(C.LEDGER)) == len(picks)
    again = [p for p in shadow.load() if p.rule == "probe-away-open"]
    assert [(p.shadow_id, p.line, p.price, p.posted_at) for p in again] == \
        [(p.shadow_id, p.line, p.price, p.posted_at) for p in paper]

    # Fake the games going final, then settle the next day.
    for rec in snap["games"].values():
        rec["result"] = {"home_score": 75, "away_score": 70}
    (C.SNAPSHOTS / "2026-12-18.json").write_text(json.dumps(snap))
    sandbox["scoreboard"] = "scoreboard_final.json"
    cli.run(date(2026, 12, 19))
    assert len(gamelog.load(2027)) == 3  # finished games land in the game log once
    settled = ledger.load(C.LEDGER)
    assert all(p.result in ("W", "L", "P") for p in settled)
    assert all(p.close_line is not None for p in settled)
    graded = [p for p in shadow.load() if p.rule == "probe-away-open"]
    assert all(p.result == "L" and p.profit == -1.0 and p.close_line is not None for p in graded)  # home won by 5
    rule = next(r for r in shadow.report()["rules"] if r["id"] == "probe-away-open")
    assert rule["live"]["n"] == 3 and rule["live"]["units"] == -3.0

    rep = research.report()
    assert rep["games"] == 3
    site = C.SITE
    for f in ("index.html", "data/games_table.json", "data/moves.json", "data/picks.json", "data/research.json",
              "data/teams.json", "data/meta.json"):
        assert (site / f).exists(), f



def test_opener_is_bet_when_it_posts_or_not_at_all(sandbox, monkeypatch):
    """`quant lines` sees the opener the evening before and bets it then, with the ratings already
    saved. The morning run keeps it as `first`, never re-bets it, and never writes a bet at an
    overnight number that has moved (issue #30: the paper book did, until 2026-12-22)."""
    from quant.betting import shadow
    from quant.data import espn, snapshots, teams
    day, eve = date(2026, 12, 18), date(2026, 12, 17)
    probe = shadow.Rule("probe-away-open", "probe", "spread", "open", lambda g: "away", "tests", "2026")
    monkeypatch.setattr(shadow, "RULES", [probe])
    monkeypatch.setattr(C, "LINES_AHEAD_DAYS", 1)
    real = espn.fetch_scoreboard
    monkeypatch.setattr(espn, "fetch_scoreboard", lambda d: real(d) if d == day else [])

    monkeypatch.setattr(snapshots, "now", lambda: "2026-12-18T02:00:00Z")  # 9 PM ET the night before
    cli.lines_only(eve, 1)
    first = snapshots.load_pending(day)["games"]["401925825"]["lines"]["first"]
    assert first["home_spread"] == -1.5 and first["at"] == "2026-12-18T02:00:00Z"
    assert not shadow.load()  # no ratings yet: nothing to bet with
    assert not (C.SNAPSHOTS / "2026-12-18.json").exists() and not C.LEDGER.exists() and not C.SITE.exists()

    cli.team_profiles(eve, teams.load(C.TEAMS))  # what that morning's full run saved
    monkeypatch.setattr(snapshots, "now", lambda: "2026-12-18T02:10:00Z")
    cli.lines_only(eve, 1)
    bet = next(p for p in shadow.load() if p.game_id == "401925825")
    assert (bet.date, bet.line, bet.entry_at, bet.posted_at, bet.late) == \
        ("2026-12-18", 1.5, "2026-12-18T02:00:00Z", "2026-12-18T02:10:00Z", False)
    before = snapshots.pending_path(day).read_text(), C.SHADOW_LEDGER.read_text()
    # A page published before the morning's full run shows the day's games as a first look, and saves nothing
    # (until 2026-12-23 it said there were no games).
    cli.main(["export", "--date", "2026-12-18"])
    table = json.loads((C.SITE / "data/games_table.json").read_text())
    k = [c if isinstance(c, str) else c[0] for c in table["cols"]].index
    [look] = [g for g in table["rows"] if g[k("id")] == "401925825"]
    assert look[k("first_look")] is True and look[k("proj")] and look[k("result")] is None
    assert not (C.SNAPSHOTS / "2026-12-18.json").exists()
    cli.lines_only(eve, 1)
    assert (snapshots.pending_path(day).read_text(), C.SHADOW_LEDGER.read_text()) == before  # idempotent
    others = [p for p in shadow.load() if p.game_id != "401925825"]
    shadow.save(others)  # as if the bet had been missed that evening

    def moved(d):  # by morning the line has moved two points
        games = real(d) if d == day else []
        for g in games:
            if g.id == "401925825":
                g.lines.home_spread = -3.5
        return games
    monkeypatch.setattr(espn, "fetch_scoreboard", moved)
    monkeypatch.setattr(snapshots, "now", lambda: "2026-12-18T15:07:00Z")
    cli.run(day)
    L = json.loads((C.SNAPSHOTS / "2026-12-18.json").read_text())["games"]["401925825"]["lines"]
    assert L["first"] == first and L["history"][0] == first
    assert L["latest"]["home_spread"] == -3.5 and len(L["history"]) == 2
    assert snapshots.load_pending(day) is None  # merged, then dropped
    assert [p.shadow_id for p in shadow.load()] == [p.shadow_id for p in others]  # the opener is gone: no bet


def test_late_games_are_graded_before_morning(sandbox, monkeypatch):
    # Two of the NBA's four games on 2026-12-28 ended after the 11:07 PM run and stood ungraded at breakfast.
    from quant.betting import shadow
    from quant.data import espn
    monkeypatch.setattr(C, "LINES_AHEAD_DAYS", 0)
    probe = shadow.Rule("probe-away-open", "probe", "spread", "open", lambda g: "away", "tests", "2026")
    monkeypatch.setattr(shadow, "RULES", [probe])
    monkeypatch.setattr("quant.data.snapshots.now", lambda: "2026-12-18T10:00:00Z")
    cli.run(date(2026, 12, 18))
    assert {p.result for p in shadow.load()} == {"pending"}

    # Next pass, after midnight: the games are over. Once they are graded, ESPN isn't asked about last night again.
    asked, fetch = [], espn.fetch_scoreboard

    def over(d):
        asked.append(d)
        return [replace(g, state="post", status="STATUS_FINAL", home_score=80, away_score=70) for g in fetch(d)] if d == date(2026, 12, 18) else []
    monkeypatch.setattr(espn, "fetch_scoreboard", over)
    monkeypatch.setattr("quant.data.snapshots.now", lambda: "2026-12-19T06:00:00Z")
    cli.lines_only(date(2026, 12, 19), 0)
    assert {p.result for p in shadow.load()} <= {"W", "L", "P"} and asked == [date(2026, 12, 19), date(2026, 12, 18)]
    cli.lines_only(date(2026, 12, 19), 0)
    assert asked[2:] == [date(2026, 12, 19)]


def test_one_day_that_fails_to_load_costs_no_other(sandbox, monkeypatch):
    from quant.data import espn
    day = {"date": "", "league": {}, "games": {"1": {"result": None}}}
    seen = []
    monkeypatch.setattr(cli.slate, "load", lambda d: day)
    monkeypatch.setattr(cli.slate, "save", lambda s: None)
    monkeypatch.setattr(cli.slate, "update", lambda s, d, *a: (seen.append(d) or s, []))

    def fetch(d):
        if d == date(2026, 12, 18):
            raise RuntimeError("ESPN timed out")
        return []
    monkeypatch.setattr(espn, "fetch_scoreboard", fetch)
    cli.collect_results(date(2026, 12, 19), {})
    assert seen == [date(2026, 12, 17), date(2026, 12, 16), date(2026, 12, 15)]
