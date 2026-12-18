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

