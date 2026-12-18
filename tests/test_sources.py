import json
from datetime import date

import pytest

from quant import espn, teams, torvik


def test_torvik_parses_by_header(fixture_text):
    r = torvik.parse(fixture_text("team_results.csv"))
    assert len(r) >= 360
    il = r["Illinois"]
    assert il.rank == 1 and 120 < il.adjoe < 140 and 85 < il.adjde < 110 and 60 < il.adjt < 80
    lg = torvik.league(r)
    assert 100 < lg.eff < 110 and 64 < lg.tempo < 72


def test_torvik_rejects_garbage():
    with pytest.raises(ValueError):
        torvik.parse("rank,team\n1,Foo\n")


def test_four_factors_merge(fixture_text):
    p = torvik.build_profiles(fixture_text("team_results.csv"), fixture_text("fffinal.csv"))
    assert p["Houston"]["efg_o"] == 55.5 and p["Houston"]["to_d"] == 22.5
    assert "wab" in p["Houston"] and "adjoe" in p["Houston"]


def test_season_label():
    assert torvik.season_for(date(2026, 12, 18)) == 2027
    assert torvik.season_for(date(2027, 3, 18)) == 2027


def test_espn_lines(fixture_text):
    games = espn.parse_scoreboard(json.loads(fixture_text("scoreboard_pre.json")))
    uic = next(g for g in games if g.home_name == "UIC")
    assert uic.state == "pre" and not uic.neutral
    ln = uic.lines
    assert ln.book == "DraftKings"
    assert ln.home_spread == -1.5 and ln.total == 140.5
    assert ln.home_price == -118 and ln.away_price == -103
    assert ln.over_price == -114 and ln.total_open == 141.5
    assert any(g.lines is None for g in games)


def test_espn_finals(fixture_text):
    games = espn.parse_scoreboard(json.loads(fixture_text("scoreboard_final.json")))
    duke = next(g for g in games if g.home_name == "Duke")
    assert duke.final and duke.home_score == 80 and duke.away_score == 69


@pytest.mark.parametrize("s,v", [("-118", -118), ("+105", 105), ("EVEN", 100), (None, None), ("x", None)])
def test_price(s, v):
    assert espn.parse_price(s) == v


@pytest.mark.parametrize("s,v", [("o140.5", 140.5), ("u99", 99.0), ("-1.5", -1.5), ("PK", 0.0)])
def test_line(s, v):
    assert espn.parse_line(s) == v


def test_crosswalk_is_complete(fixture_text):
    from quant import config as C
    cross = teams.load(C.ROOT / "data" / "teams.csv")
    names = set(torvik.parse(fixture_text("team_results.csv")))
    assert names <= set(cross.values()), names - set(cross.values())
    assert len(cross) == len(set(cross.values()))
