import json

from lab.studies.schedule import timing
from quant import config as C


def test_timing_does_not_borrow_a_later_price(tmp_path, monkeypatch):
    monkeypatch.setattr(C, "SNAPSHOTS", tmp_path)
    quote = {"at": "2026-12-18T19:01:00Z", "home_spread": -3, "total": 150}
    game = {"tipoff": "2026-12-18T20:00:00Z",
            "result": {"home_score": 77, "away_score": 68},
            "proj": {"margin": 5, "total": 148},
            "lines": {"history": [quote], "latest": quote, "open": quote}}
    path = tmp_path / "2026-12-18.json"
    data = {"season": 2027, "games": {"1": game}}
    path.write_text(json.dumps(data))
    assert not list(timing(2027))
    quote["at"] = "2026-12-18T19:00:00Z"
    path.write_text(json.dumps(data))
    outcomes = dict(timing(2027))
    assert len(outcomes) == 8
    assert outcomes["home_spread pregame"] == 6
    assert outcomes["total pregame"] == 5
