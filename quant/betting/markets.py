"""Prices, bet options, staking and grading. Owned by the Betting desk."""
import math
from dataclasses import dataclass

from quant import config as C
from quant.model import Projection, cover_prob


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


def stake(prob: float, price: int) -> float:
    b = payout(price)
    kelly = (b * prob - (1 - prob)) / b
    u = kelly * C.KELLY_FRACTION * C.BANKROLL_UNITS
    u = math.floor(u * 2) / 2  # round down to 0.5u
    return min(u, C.MAX_UNITS)


def _option(market, side, line, price, raw_edge) -> Option:
    price = price if price is not None else C.DEFAULT_PRICE
    prob = cover_prob(raw_edge, market)
    ev = prob * payout(price) - (1 - prob)
    return Option(market, side, line, price, raw_edge, prob, ev, stake(prob, price))


def spread_options(p: Projection, home_spread: float, home_price, away_price) -> list[Option]:
    edge_home = p.margin + home_spread
    return [
        _option("spread", "home", home_spread, home_price, edge_home),
        _option("spread", "away", -home_spread, away_price, -edge_home),
    ]


def total_options(p: Projection, total: float, over_price, under_price) -> list[Option]:
    edge_over = p.total - total
    return [
        _option("total", "over", total, over_price, edge_over),
        _option("total", "under", total, under_price, -edge_over),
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
