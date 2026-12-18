"""The money math across Model and Betting. Guards the sign bug that sank the previous version."""
import pytest

from quant import config as C
from quant import model
from quant.betting import markets


def test_spread_and_total_signs():
    # Model: home by 6, total 146. Market: home -2.5, total 141.5.
    p = model.Projection(76.0, 70.0, 68.0)
    home, away = markets.spread_options(p, -2.5, -110, -110)
    assert (home.raw_edge, away.raw_edge) == (pytest.approx(3.5), pytest.approx(-3.5))
    assert home.prob > 0.5 > away.prob and away.line == 2.5
    over, under = markets.total_options(p, 141.5, -110, -110)
    assert over.raw_edge == pytest.approx(4.5) and over.prob > 0.5 > under.prob


def test_guardrails(monkeypatch):
    monkeypatch.setattr(C, "MODEL_WEIGHT", 0.35)  # the guardrail mechanics, not today's (near-zero) weight
    small = markets.spread_options(model.Projection(71, 70, 68), 0.0, -110, -110)[0]
    absurd = markets.spread_options(model.Projection(90, 70, 68), -2.0, -110, -110)[0]
    good = markets.spread_options(model.Projection(76, 70, 68), -1.0, -110, -110)[0]
    assert not markets.is_bet(small) and not markets.is_bet(absurd)
    assert markets.is_bet(good) and C.MIN_UNITS <= good.units <= C.MAX_UNITS and good.prob < 0.62


def test_grading():
    cases = [("spread", "home", -3.5, "W"), ("spread", "home", -5.5, "L"), ("spread", "away", 5.0, "P"),
             ("total", "over", 150.5, "W"), ("total", "under", 150.5, "L")]
    for market, side, line, want in cases:
        assert markets.grade(market, side, line, 80, 75) == want, (market, side, line)
