"""How often does the promotion bar pass a rule with no edge, and a rule with one?

The bar is read after every slate, so a rule passes the first time it is over the line, not at
one fixed count. Each simulated rule makes `CAP` bets at -110, wins with probability `win`, and has
closing-line value with mean `clv` SDs per bet (independent of the result). It passes when, at the
same moment, ROI > 0 on roi_n+ bets and the CLV 95% interval is above 0 on clv_n+ bets.

    python -m lab.studies.promotion_bar

Write-up: lab/findings/2026-12-22-history-gate.md. The arithmetic is the same in every sport.
"""
import numpy as np

CAP, SIMS = 800, 20_000
BARS = [(60, 200), (90, 300), (120, 400), (180, 600)]
RULES = [("coin flip, no CLV", 0.50, 0.0), ("coin flip, small CLV (0.1 SD)", 0.50, 0.1),
         ("break-even, small CLV", 0.524, 0.1), ("55% winner", 0.55, 0.3), ("58% winner", 0.58, 0.5)]


def passes(win: float, clv: float, rng) -> tuple[np.ndarray, np.ndarray]:
    """(roi ok, clv ok) after each bet, one row per simulated rule."""
    n = np.arange(1, CAP + 1)
    units = np.where(rng.random((SIMS, CAP)) < win, 100 / 110, -1.0).cumsum(1)
    x = rng.normal(clv, 1, (SIMS, CAP))
    mean = x.cumsum(1) / n
    sd = np.sqrt(np.maximum((x ** 2).cumsum(1) / n - mean ** 2, 0) * n / np.maximum(n - 1, 1))
    return units > 0, mean - 1.96 * sd / np.sqrt(n) > 0


def main() -> None:
    rng, n = np.random.default_rng(1222), np.arange(1, CAP + 1)
    print(f"Share of rules that ever pass within {CAP} bets (ROI bar alone / both bars):\n")
    print(f"{'true rule':<32}" + "".join(f"{f'CLV {c} + ROI {r}':>22}" for c, r in BARS))
    for name, win, clv in RULES:
        roi, ok = passes(win, clv, rng)
        cells = [(roi[:, r - 1:].any(1).mean(), ((roi & (n >= r)) & (ok & (n >= c))).any(1).mean()) for c, r in BARS]
        print(f"{name:<32}" + "".join(f"{f'{a:.0%} / {b:.0%}':>22}" for a, b in cells))


def close_bars() -> None:
    """Closing-line rules have no CLV check. What would asking for a margin above zero do?
    Pass = units above z standard errors (of a break-even bettor) on roi_n+ bets, read every slate."""
    rng, n = np.random.default_rng(1223), np.arange(1, 1501)
    bars = [(200, 0.0), (400, 0.0), (200, 1.0), (200, 1.645), (200, 2.0)]
    print("\nClosing-line rules, up to 1,500 bets: share that ever pass (median bets when they do)\n")
    print(f"{'true rule':<24}" + "".join(f"{f'{k}+, z {z}':>18}" for k, z in bars))
    for name, win in (("coin flip", 0.50), ("break-even", 0.524), ("54% winner", 0.54), ("55% winner", 0.55), ("57% winner", 0.57)):
        units = np.where(rng.random((SIMS, 1500)) < win, 100 / 110, -1.0).cumsum(1)
        cells = []
        for k, z in bars:
            ok = (units > z * 0.954 * np.sqrt(n)) & (n >= k)  # 0.954 = SD of one -110 bet at break-even
            hit = ok.any(1)
            cells.append(f"{hit.mean():.0%} ({np.median(ok[hit].argmax(1) + 1):.0f})")
        print(f"{name:<24}" + "".join(f"{c:>18}" for c in cells))


if __name__ == "__main__":
    main()
    close_bars()
