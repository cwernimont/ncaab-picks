"""One full day end to end against captured ESPN responses."""
import json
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
    for f in ("index.html", "data/games.json", "data/picks.json", "data/research.json",
              "data/teams.json", "data/meta.json"):
        assert (site / f).exists(), f



def test_overnight_opener_survives_the_full_run(sandbox, monkeypatch):
    """`quant lines` records the opener before the day's snapshot exists; the 10:07 run must
    keep it as `first` / `history[0]`, so open entries (shadow book) bet the true open."""
    from quant.betting import shadow
    from quant.data import espn, snapshots
    day = date(2026, 12, 18)
    probe = shadow.Rule("probe-away-open", "probe", "spread", "open", lambda g: "away", "tests", "2026")
    monkeypatch.setattr(shadow, "RULES", [probe])

    monkeypatch.setattr(snapshots, "now", lambda: "2026-12-18T02:00:00Z")  # 9 PM ET the night before
    cli.lines_only(date(2026, 12, 17), 1)
    first = snapshots.load_pending(day)["games"]["401925825"]["lines"]["first"]
    assert first["home_spread"] == -1.5 and first["at"] == "2026-12-18T02:00:00Z"
    assert not (C.SNAPSHOTS / "2026-12-18.json").exists()
    assert not C.RATINGS.exists() and not C.LEDGER.exists() and not C.SITE.exists()  # lines only
    before = snapshots.pending_path(day).read_text()
    cli.lines_only(date(2026, 12, 17), 1)
    assert snapshots.pending_path(day).read_text() == before  # idempotent

    real = espn.fetch_scoreboard

    def moved(d):  # by morning the line has moved two points
        games = real(d)
        next(g for g in games if g.id == "401925825").lines.home_spread = -3.5
        return games
    monkeypatch.setattr(espn, "fetch_scoreboard", moved)
    monkeypatch.setattr(snapshots, "now", lambda: "2026-12-18T15:07:00Z")
    cli.run(day)
    L = json.loads((C.SNAPSHOTS / "2026-12-18.json").read_text())["games"]["401925825"]["lines"]
    assert L["first"] == first and L["history"][0] == first
    assert L["latest"]["home_spread"] == -3.5 and len(L["history"]) == 2
    assert snapshots.load_pending(day) is None  # merged, then dropped
    paper = next(p for p in shadow.load() if p.game_id == "401925825")
    assert paper.line == 1.5  # the opener, not the 10:07 line
