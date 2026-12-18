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

    # Running again must not duplicate picks.
    cli.run(day)
    assert len(ledger.load(C.LEDGER)) == len(picks)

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

    rep = research.report()
    assert rep["games"] == 3
    site = C.SITE
    for f in ("index.html", "data/games.json", "data/picks.json", "data/research.json",
              "data/teams.json", "data/meta.json"):
        assert (site / f).exists(), f

