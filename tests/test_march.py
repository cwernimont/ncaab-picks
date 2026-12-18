"""Protect the closing-line sign convention and tournament-only scope."""
from lab.studies.march import score, stage
from quant.data.espn import Lines


def test_march():
    assert stage({"notes": [{"headline": "NIT - 1st Round"}]}) is None
    assert stage({"notes": [{"headline": "NCAA Men's Basketball Championship - West Region - Elite 8"}]}) == "E8"
    line = Lines("book", home_spread=-4, home_spread_open=-2, total=140)
    assert score("R64", 2, 140, line, {}) == 0
    assert score("R32", 2, 140, line, {}) == 2
    assert score("F4", 2, 140, line, {}) == -2
    line.home_spread = 2
    assert score("R32", 2, 140, line, {}) == 4
    assert score("E8", -4, 140, line, {"away": 1}) is None
    assert score("E8", -4, 140, line, {"away": 3}) == 2
    line.home_spread_open = None
    assert score("R32", 2, 140, line, {}) is None
    line.home_spread = 0
    assert score("Final", 2, 140, line, {}) is None
