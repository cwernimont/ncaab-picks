"""The money math. These guard the sign bug that sank the previous version."""
import pytest

from quant import config as C
from quant import model


def test_spread_and_total_signs():
    # Model: home by 6, total 146. Market: home -2.5, total 141.5.
    p = model.Projection(76.0, 70.0, 68.0)
    home, away = model.spread_options(p, -2.5, -110, -110)
    assert (home.raw_edge, away.raw_edge) == (pytest.approx(3.5), pytest.approx(-3.5))
    assert home.prob > 0.5 > away.prob and away.line == 2.5
    over, under = model.total_options(p, 141.5, -110, -110)
    assert over.raw_edge == pytest.approx(4.5) and over.prob > 0.5 > under.prob


def test_guardrails():
    small = model.spread_options(model.Projection(71, 70, 68), 0.0, -110, -110)[0]
    absurd = model.spread_options(model.Projection(90, 70, 68), -2.0, -110, -110)[0]
    good = model.spread_options(model.Projection(76, 70, 68), -1.0, -110, -110)[0]
    assert not model.is_bet(small) and not model.is_bet(absurd)
    assert model.is_bet(good) and C.MIN_UNITS <= good.units <= C.MAX_UNITS and good.prob < 0.62


def test_grading():
    cases = [("spread", "home", -3.5, "W"), ("spread", "home", -5.5, "L"), ("spread", "away", 5.0, "P"),
             ("total", "over", 150.5, "W"), ("total", "under", 150.5, "L")]
    for market, side, line, want in cases:
        assert model.grade(market, side, line, 80, 75) == want, (market, side, line)
