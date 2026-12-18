"""Projection, slate calibration and cover probability. Owned by the Model division.

Sign conventions (shared by every division, see docs/CONTRACTS.md):
  margin      = home points - away points
  home_spread = the market's line for the home side (negative = home favoured)
  home covers when  margin + home_spread > 0
"""
import math
from dataclasses import dataclass

from quant import config as C
from quant.data.ratings import League, Rating


@dataclass(frozen=True)
class Projection:
    home_pts: float
    away_pts: float
    poss: float

    @property
    def margin(self) -> float:
        return self.home_pts - self.away_pts

    @property
    def total(self) -> float:
        return self.home_pts + self.away_pts


def project(home: Rating, away: Rating, lg: League, neutral: bool) -> Projection:
    """Multiplicative efficiency model (the standard tempo-free projection)."""
    poss = home.adjt * away.adjt / lg.tempo
    hca = 0.0 if neutral else C.HCA_EFF
    h_off, h_def = home.adjoe * (1 + hca), home.adjde * (1 - hca)
    a_off, a_def = away.adjoe * (1 - hca), away.adjde * (1 + hca)
    home_pts = h_off * a_def / lg.eff * poss / 100
    away_pts = a_off * h_def / lg.eff * poss / 100
    return Projection(home_pts, away_pts, poss)


def scaled(p: Projection, margin_scale: float, total_scale: float) -> Projection:
    margin, total = p.margin * margin_scale, p.total * total_scale
    return Projection((total + margin) / 2, (total - margin) / 2, p.poss)


def calibrate(pairs_spread: list[tuple[float, float]], pairs_total: list[tuple[float, float]]) -> dict:
    """Least-squares scale through the origin: market ~ k * model.

    pairs_spread: (model margin, market-implied margin = -home_spread)
    pairs_total:  (model total, market total)
    """
    def fit(pairs, bounds):
        if len(pairs) < C.CALIBRATE_MIN_GAMES:
            return 1.0
        den = sum(m * m for m, _ in pairs)
        k = sum(m * x for m, x in pairs) / den if den else 1.0
        return round(min(max(k, bounds[0]), bounds[1]), 4)

    return {
        "spread_scale": fit(pairs_spread, C.CALIBRATE_BOUNDS["spread"]),
        "total_scale": fit(pairs_total, C.CALIBRATE_BOUNDS["total"]),
        "n_spread": len(pairs_spread), "n_total": len(pairs_total),
    }


def norm_cdf(x: float) -> float:
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def cover_prob(raw_edge: float, market: str) -> float:
    """P(this side wins) given the model-minus-market gap toward it, in points.

    Only MODEL_WEIGHT of the gap is trusted; the rest is assumed the market knows better.
    """
    sigma = C.SPREAD_SIGMA if market == "spread" else C.TOTAL_SIGMA
    return norm_cdf(C.MODEL_WEIGHT * raw_edge / sigma)
