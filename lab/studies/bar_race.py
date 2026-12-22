"""Can luck pass the promotion bar? Pre-registered in lab/IDEAS.md ("Can luck pass the promotion bar?").

Whole replay days of one opener rule are resampled and shifted to a chosen true worth, results are drawn
from the chance each worth implies, and the bar is read after every day, as the site does.

    python -m lab.studies.bar_race
"""
from collections import defaultdict

import numpy as np

from lab.studies import honest_opener as HO
from quant import config as C
from quant.betting import markets, shadow

RULE, CAP, SIMS, BOOK = "edge-luck-total-open", 1000, 4000, 28
TRUE = (-.03, 0.0, .015, .03, .05)


def race(days: list[list[tuple[float, float, float]]], true: float, rng, z: float = 1.96, holds: int = 1) -> np.ndarray:
    """Bets each simulated rule had made when it was first ready on `holds` straight days (inf = never). A day = [(clv, worth, payout)]."""
    need, mean = C.SHADOW_PROMOTE_SHORT, np.mean([w for d in days for _, w, _ in d])
    size = np.array([len(d) for d in days])
    clv, worth, pay = (np.array([b[i] for d in days for b in d]) for i in range(3))
    start = np.concatenate([[0], size.cumsum()[:-1]])
    out = np.full(SIMS, np.inf)
    for s in range(SIMS):
        pick = rng.integers(0, len(days), int(CAP / size.mean() * 1.3) + 5)
        ends = size[pick].cumsum()
        pick, ends = pick[:np.searchsorted(ends, CAP) + 1], ends[:np.searchsorted(ends, CAP) + 1]
        ix = np.concatenate([np.arange(start[p], start[p] + size[p]) for p in pick])
        w, c, b = worth[ix] - mean + true, clv[ix], pay[ix]
        units = np.where(rng.random(len(ix)) < (1 + w) / (1 + b), b, -1.0).cumsum()[ends - 1]

        def low(x):
            m, sq = x.cumsum()[ends - 1] / ends, (x * x).cumsum()[ends - 1] / ends
            return m - z * np.sqrt(np.maximum(sq - m * m, 0) / np.maximum(ends - 1, 1))
        ok = (ends >= need["roi_n"]) & (units > 0) & (low(c) > 0) & (low(w) > 0)
        run = np.convolve(ok, np.ones(holds), "full")[:len(ok)] >= holds
        if run.any():
            out[s] = ends[run.argmax()]
    return out


def main() -> None:
    [rule] = [r for r in shadow.RULES if r.id == RULE]
    by = defaultdict(list)
    for g, v in HO.views("evening"):
        b = HO.grade(g, v, rule)
        if b and b["worth"] is not None:
            by[b["date"]].append((b["clv"], b["worth"], markets.payout(b["price"])))
    days = list(by.values())
    w = np.array([x[1] for d in days for x in d])
    # how much wider the real spread of the average is than the independent-bets formula says
    m = np.array([sum(x[1] - w.mean() for x in d) for d in days])
    print(f"{RULE}: {len(w)} bets on {len(days)} days, worth {w.mean():+.1%}, SD {w.std():.1%} a bet; "
          f"day clustering makes the true standard error {np.sqrt((m ** 2).sum()) / (w.std() * np.sqrt(len(w))):.2f}x the bar's")
    print(f"\nEver ready within {CAP} bets, read daily (median bets when it is); last column: at least one of {BOOK} such rules")
    for label, z, holds in (("95% range (the bar until 2026-12-22)", 1.96, 1), ("99% range", 2.58, 1), ("99.5% range", 2.81, 1)):
        print(f"\n{label}")
        for t in TRUE:
            r = race(days, t, np.random.default_rng(1222), z, holds)
            p = np.isfinite(r).mean()
            print(f"  true worth {t:+.1%}   {p:>6.1%}  {f'({np.median(r[np.isfinite(r)]):.0f} bets)' if p else '':<12} by 500 bets {np.mean(r <= 500):>6.1%}   any of {BOOK}: {1 - (1 - p) ** BOOK:.0%}")


if __name__ == "__main__":
    main()
