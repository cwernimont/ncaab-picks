import pytest

from quant import config as C
from quant import model
from quant.torvik import League, Rating


def R(name, o, d, t=68.0):
    return Rating(name, "X", "0-0", 1, o, d, t, 0.5)


LG = League(eff=105.0, tempo=68.0)


def test_neutral_mirror():
    a, b = R("A", 115, 95), R("B", 105, 105)
    p1, p2 = model.project(a, b, LG, True), model.project(b, a, LG, True)
    assert p1.margin == pytest.approx(-p2.margin)
    assert p1.total == pytest.approx(p2.total)


def test_home_court_is_worth_about_three():
    a = R("A", 105, 105)
    p = model.project(a, a, LG, neutral=False)
    assert 2.5 < p.margin < 4.0


def test_equal_average_teams_score_average():
    a = R("A", 105, 105)
    p = model.project(a, a, LG, neutral=True)
    assert p.poss == pytest.approx(68.0) and p.home_pts == pytest.approx(105 * 0.68)


def test_spread_signs():
    # Model: home by 6. Market: home -2.5. Edge is on the home side by 3.5 points.
    p = model.Projection(76.0, 70.0, 68.0)
    home, away = model.spread_options(p, -2.5, -110, -110)
    assert home.raw_edge == pytest.approx(3.5) and away.raw_edge == pytest.approx(-3.5)
    assert home.prob > 0.5 > away.prob
    assert home.line == -2.5 and away.line == 2.5


def test_total_signs():
    p = model.Projection(75.0, 75.0, 70.0)
    over, under = model.total_options(p, 145.5, -110, -110)
    assert over.raw_edge == pytest.approx(4.5) and over.prob > 0.5


def test_no_bet_on_small_or_absurd_edges():
    p = model.Projection(71.0, 70.0, 68.0)
    home, _ = model.spread_options(p, 0.0, -110, -110)  # 1-pt edge
    assert not model.is_bet(home)
    big = model.Projection(90.0, 70.0, 68.0)
    home, _ = model.spread_options(big, -2.0, -110, -110)  # 18-pt "edge" = bad data
    assert home.raw_edge > C.MAX_RAW_EDGE["spread"] and not model.is_bet(home)


def test_reasonable_edge_bets_with_sane_stake():
    p = model.Projection(76.0, 70.0, 68.0)
    home, _ = model.spread_options(p, -1.0, -110, -110)  # 5-pt edge
    assert model.is_bet(home)
    assert C.MIN_UNITS <= home.units <= C.MAX_UNITS
    assert 0.5 < home.prob < 0.62  # shrunk hard toward the market


@pytest.mark.parametrize("market,side,line,h,a,res", [
    ("spread", "home", -3.5, 80, 75, "W"),
    ("spread", "home", -5.5, 80, 75, "L"),
    ("spread", "away", 5.0, 80, 75, "P"),
    ("spread", "away", 3.5, 80, 75, "L"),
    ("total", "over", 150.5, 80, 75, "W"),
    ("total", "under", 150.5, 80, 75, "L"),
])
def test_grade(market, side, line, h, a, res):
    assert model.grade(market, side, line, h, a) == res


def test_payout():
    assert model.payout(-110) == pytest.approx(0.90909, rel=1e-4)
    assert model.payout(150) == 1.5
