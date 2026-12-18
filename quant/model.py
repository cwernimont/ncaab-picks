"""Projections, probabilities, and staking.

Sign conventions (used everywhere):
  margin      = home points - away points
  home_spread = the market's line for the home side (negative = home favoured)
  home covers when  margin + home_spread > 0
"""
import math
from dataclasses import dataclass

from quant import config as C
from quant.torvik import League, Rating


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
    """Torvik-style multiplicative efficiency model."""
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


def payout(price: int) -> float:
    """Profit per unit staked at American odds."""
    return price / 100 if price > 0 else 100 / -price


def implied(price: int) -> float:
    return 1 / (1 + payout(price))


@dataclass(frozen=True)
class Option:
    market: str        # spread / total
    side: str          # home / away / over / under
    line: float        # from the bettor's perspective (away +3.5, over 141.5 ...)
    price: int
    raw_edge: float    # model minus market, in points, toward this side
    prob: float
    ev: float
    units: float


def _stake(prob: float, price: int) -> float:
    b = payout(price)
    kelly = (b * prob - (1 - prob)) / b
    u = kelly * C.KELLY_FRACTION * C.BANKROLL_UNITS
    u = math.floor(u * 2) / 2  # round down to 0.5u
    return min(u, C.MAX_UNITS)


def _option(market, side, line, price, raw_edge, sigma) -> Option:
    price = price if price is not None else C.DEFAULT_PRICE
    prob = norm_cdf(C.MODEL_WEIGHT * raw_edge / sigma)
    ev = prob * payout(price) - (1 - prob)
    return Option(market, side, line, price, raw_edge, prob, ev, _stake(prob, price))


def spread_options(p: Projection, home_spread: float, home_price, away_price) -> list[Option]:
    edge_home = p.margin + home_spread
    return [
        _option("spread", "home", home_spread, home_price, edge_home, C.SPREAD_SIGMA),
        _option("spread", "away", -home_spread, away_price, -edge_home, C.SPREAD_SIGMA),
    ]


def total_options(p: Projection, total: float, over_price, under_price) -> list[Option]:
    edge_over = p.total - total
    return [
        _option("total", "over", total, over_price, edge_over, C.TOTAL_SIGMA),
        _option("total", "under", total, under_price, -edge_over, C.TOTAL_SIGMA),
    ]


def is_bet(o: Option) -> bool:
    return (
        o.ev >= C.MIN_EV
        and not (o.market == "spread" and abs(o.line) > C.MAX_ABS_SPREAD)
        and o.raw_edge <= C.MAX_RAW_EDGE[o.market]
        and o.units >= C.MIN_UNITS
    )


def grade(market: str, side: str, line: float, home_score: int, away_score: int) -> str:
    """W / L / P for one bet."""
    if market == "spread":
        margin = home_score - away_score
        v = (margin if side == "home" else -margin) + line
    else:
        tot = home_score + away_score
        v = (tot - line) if side == "over" else (line - tot)
    return "W" if v > 0 else "L" if v < 0 else "P"
