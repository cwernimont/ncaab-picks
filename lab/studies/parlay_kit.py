"""Arithmetic shared by the parlay studies (registered in lab/IDEAS.md, 2026-12-23). No study of its own.

A leg is a dict with at least {date, game_id, price, won, p}: American odds, bool, and the fair chance (the cut taken out).
A parlay of independent legs returns the product of their decimal odds, so its expected return is the product of the legs'
own: (1 + e1)(1 + e2)... - 1. `stack` measures what really happened, over every n-leg ticket each day allowed.
"""
from collections import defaultdict

import numpy as np

from quant.betting import markets

# American-odds bands, favorites to longshots: (low, high, name), both ends included, on the `ladder` scale.
BANDS = ((-9999999, -1000, "-1000 or shorter"), (-999, -500, "-999 to -500"), (-499, -300, "-499 to -300"), (-299, -200, "-299 to -200"),
         (-199, -150, "-199 to -150"), (-149, -110, "-149 to -110"), (-109, 109, "-109 to +109"), (110, 149, "+110 to +149"),
         (150, 199, "+150 to +199"), (200, 299, "+200 to +299"), (300, 499, "+300 to +499"), (500, 9999999, "+500 or longer"))
LEGS = (1, 2, 3, 4, 5, 6, 8, 10)
EXPLORE, HOLDOUT = (2018, 2019, 2020, 2021), (2022, 2023, 2026, 2027)  # 2024-25: ESPN has no lines


def band(price: int) -> str:
    return next(name for lo, hi, name in BANDS if lo <= price <= hi)


def decimal(price: int) -> float:
    return 1 + markets.payout(price)


def fair(price: int, other: int, even: bool = False) -> float:
    """The chance a price implies once the cut is out: the power method (more off the longshot), or an even split."""
    a, b = markets.implied(price), markets.implied(other)
    if even:
        return a / (a + b)
    lo, hi = 0.5, 3.0
    for _ in range(50):
        k = (lo + hi) / 2
        lo, hi = (k, hi) if a ** k + b ** k > 1 else (lo, k)
    return a ** lo


def legs(games: list[dict], when: str = "close") -> list[dict]:
    """Both sides of every game at its `when` price. `p` always comes from the closing pair."""
    out = []
    for g in games:
        if not g[when]:
            continue
        for s, o in (("home", "away"), ("away", "home")):
            out.append({"date": g["date"], "season": g["season"], "game_id": g["game_id"], "side": s, "price": g[when][s],
                        "won": g["won"] == s, "p": fair(g["close"][s], g["close"][o]), "book": g["book_ml"], "game": g})
    return out


def by_day(rows: list[dict]) -> list[list[dict]]:
    d = defaultdict(list)
    for r in rows:
        d[r["date"]].append(r)
    return [d[k] for k in sorted(d)]


def _mean_ticket(x: list[float], n: int) -> float:
    """Average product over every n-element subset of x."""
    e = [1.0] + [0.0] * n     # e[k] = mean product over the k-subsets of what has been read so far
    for m, v in enumerate(x, 1):
        for k in range(min(n, m), 0, -1):
            e[k] = e[k] * (m - k) / m + e[k - 1] * v * k / m
    return e[n]


def stack(rows: list[dict], n: int, value=None) -> list[tuple[float, int]]:
    """One (average return of an n-leg ticket, tickets) pair per day with n+ legs. A day counts for the number of tickets that share
    no leg, len // n. Pass one side per game: two sides of one game can't both win. `value(leg)` replaces the real decimal return,
    e.g. lambda r: r["p"] * decimal(r["price"]) for the expected one."""
    f = value or (lambda r: decimal(r["price"]) if r["won"] else 0.0)
    out = []
    for day in by_day(rows):
        if len({r["game_id"] for r in day}) != len(day):
            raise ValueError("two legs from one game")
        if len(day) >= n:
            out.append((_mean_ticket([f(r) for r in day], n) - 1, len(day) // n))
    return out


def boot(days: list[tuple[float, int]], reps: int = 4000, seed: int = 7) -> dict:
    """Return per unit staked, with a 95% range from resampling whole days. `tickets` = tickets sharing no leg."""
    if len(days) < 2:
        return {"days": len(days), "tickets": sum(w for _, w in days), "roi": None, "lo": None, "hi": None}
    v, w = np.array(days, float).T
    i = np.random.default_rng(seed).integers(0, len(v), (reps, len(v)))
    s = (v * w)[i].sum(1) / w[i].sum(1)
    lo, hi = np.percentile(s, [2.5, 97.5])
    return {"days": len(v), "tickets": int(w.sum()), "roi": float((v * w).sum() / w.sum()), "lo": float(lo), "hi": float(hi)}
