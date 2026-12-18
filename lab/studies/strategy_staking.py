"""Staking: how much to bet, what a real edge looks like in a bankroll, and how long until we know.

Bankroll simulation on DraftKings' real price mix (every side's closing price,
spreads and totals, 2026-2027) and real push rates. A bettor with a true edge
of 53 / 54 / 55% at -110 (the same margin over break-even at any price) bets
under each staking plan; 20,000 paths. Plans:

  flat 1u / flat 2u        fixed stake, 100u starting bankroll
  desk 3u                  quant.betting.markets.stake: 1/4 Kelly on a fixed 100u, floor
                           to 0.5u, skip under 0.5u, MIN_EV; cap 3u (the rules before this study)
  desk 3u overconfident    the same, but our probability is 5 points too high (the live
                           model's MODEL_WEIGHT problem: it believes edges that aren't there)
  desk 1u overconfident    the same with the 1u cap (MAX_UNITS = 1.0 since this study)
  1/4, 1/2, full Kelly     compounding on the current bankroll, no cap

Then: bets to tell skill from luck (by win-loss and by closing-line value), and
what a point of CLV is worth, measured on the 2026-2027 open-to-close moves.

    python -m lab.studies.strategy_staking
"""
import math

import numpy as np

from lab.studies.strategy_replay import load, payout, result, side_line
from quant import config as C

BE110 = 110 / 210
PATHS = 20_000
HORIZON = 2000  # bets (about 3-4 seasons at 4-5 plays a day)
rng = np.random.default_rng(7)


def price_mix() -> tuple[np.ndarray, float]:
    rows = [g for g in load([2026, 2027]) if g["close_spread"] is not None]
    prices, pushes, n = [], 0, 0
    for g in rows:
        for m, sides in (("spread", ("home", "away")), ("total", ("over", "under"))):
            for s in sides:
                line = side_line(g, m, s, "close")
                if line is None:
                    continue
                prices.append(g.get(f"close_{s}_price") or -110)
                pushes += result(g, m, s, line) == 0
                n += 1
    return np.array(prices, float), pushes / n


def kelly(p, b):
    return (b * p - (1 - p)) / b


def simulate(edge: float, plan: str, prices: np.ndarray, push: float) -> dict:
    pr = rng.choice(prices, size=(PATHS, HORIZON))
    b = np.where(pr > 0, pr / 100, 100 / -pr)
    be = 1 / (1 + b)
    p = be + (edge - BE110)  # same margin over break-even at every price
    u = rng.random((PATHS, HORIZON))
    win = u < p * (1 - push)
    lose = (u >= p * (1 - push)) & (u < 1 - push)
    bank = np.full(PATHS, 100.0)
    low = bank.copy()
    peak = bank.copy()
    mdd = np.zeros(PATHS)
    ruin = np.zeros(PATHS, bool)
    half = np.zeros(PATHS, bool)
    staked = np.zeros(PATHS)
    marks = {}
    for t in range(HORIZON):
        bt, pt = b[:, t], p[:, t]
        if plan.startswith("flat"):
            stake = np.full(PATHS, float(plan.split()[1][0]))
        elif plan.startswith("desk"):
            pe = pt + (0.05 if "over" in plan else 0)
            ev = pe * bt - (1 - pe)
            k = kelly(pe, bt) * C.KELLY_FRACTION * C.BANKROLL_UNITS
            stake = np.minimum(np.floor(k * 2) / 2, 1.0 if "1u" in plan else 3.0)
            stake = np.where((ev >= C.MIN_EV) & (stake >= C.MIN_UNITS), stake, 0.0)
        else:
            frac = {"1/4": 0.25, "1/2": 0.5, "full": 1.0}[plan.split()[0]]
            stake = np.clip(kelly(pt, bt), 0, None) * frac * np.clip(bank, 0, None)
        stake = np.where(ruin, 0, stake)
        staked += stake
        bank = bank + np.where(win[:, t], stake * bt, 0) - np.where(lose[:, t], stake, 0)
        peak = np.maximum(peak, bank)
        mdd = np.maximum(mdd, (peak - bank) / peak)
        low = np.minimum(low, bank)
        ruin |= bank <= (1 if not plan.startswith(("1/", "full")) else 5)
        half |= bank <= 50
        if t + 1 in (250, 500, 1000, 2000):
            marks[t + 1] = (np.median(bank - 100), np.percentile(bank - 100, 5), np.mean(bank < 100))
    return {"marks": marks, "mdd50": np.median(mdd), "mdd95": np.percentile(mdd, 95), "ruin": ruin.mean(),
            "half": half.mean(), "turnover": np.median(staked), "roi": np.median((bank - 100) / np.maximum(staked, 1e-9))}


def bets_to_significance(p: float, be: float = BE110, alpha_z: float = 1.645, power_z: float = 0.842) -> int:
    """Bets so a true win rate p beats break-even at one-sided 95% with 80% power."""
    return math.ceil(((alpha_z * math.sqrt(be * (1 - be)) + power_z * math.sqrt(p * (1 - p))) / (p - be)) ** 2)


def luck_tables():
    from scipy.stats import binom
    print("\nLuck vs skill (win-loss only, -110):")
    print("  true win%   bets for 95%/80% power   P(below break-even after 250 / 500 / 1000 bets)")
    for p in (0.53, 0.54, 0.55, 0.56):
        n = bets_to_significance(p)
        below = [binom.cdf(math.ceil(BE110 * k) - 1, k, p) for k in (250, 500, 1000)]
        print(f"  {p:.0%}        {n:>6}                   " + "  ".join(f"{x:.0%}" for x in below))
    print("  A coin-flipper (50%) shows >=55% after 250 / 500 / 1000 bets with probability "
          + " / ".join(f"{binom.sf(math.ceil(0.55 * k) - 1, k, 0.5):.1%}" for k in (250, 500, 1000)))


def clv_tables():
    """What a point of closing-line value is worth, and how fast CLV reveals skill."""
    rows = [g for g in load([2026, 2027]) if g["open_spread"] is not None and g["close_spread"] is not None]
    print("\nWhat a point of CLV is worth (2026-2027, bet the open on the side the line then moved toward):")
    for m, sides in (("spread", ("home", "away")), ("total", ("over", "under"))):
        moves, cells = [], {}
        for g in rows:
            for s in sides:
                o, c = side_line(g, m, s, "open"), side_line(g, m, s, "close")
                if o is None or c is None:
                    continue
                gain = (o - c) if m == "spread" else (c - o) if s == "over" else (o - c)
                if s in ("home", "over"):
                    moves.append(abs(gain))
                v = result(g, m, s, o)
                if gain > 0 and v != 0:
                    key = min(gain, 3.0)
                    cells.setdefault(key, []).append(v > 0)
        print(f"  {m}: |open-close| mean {np.mean(moves):.2f} pts, sd of a side's CLV ~{math.sqrt(np.mean(np.square(moves))):.2f}")
        for k in sorted(cells):
            c = cells[k]
            print(f"    CLV +{k:<4} win {np.mean(c):.1%} (n={len(c)})")
        rms = math.sqrt(np.mean(np.square(moves)))
        for target in (0.25, 0.5, 1.0):
            n = math.ceil(((1.645 + 0.842) * rms / target) ** 2)
            print(f"    bets to prove mean CLV of +{target} pts (95%/80%): {n}")


def main() -> None:
    prices, push = price_mix()
    b = np.where(prices > 0, prices / 100, 100 / -prices)
    print(f"Price mix: {len(prices)} closing sides, mean break-even {np.mean(1 / (1 + b)):.2%}, "
          f"push rate {push:.1%}, share at -105 or better {np.mean(prices >= -105):.0%}, "
          f"at -115 or worse {np.mean(prices <= -115):.0%}")
    plans = ["flat 1u", "flat 2u", "desk 3u", "desk 3u overconfident", "desk 1u overconfident",
             "1/4 Kelly", "1/2 Kelly", "full Kelly"]
    for edge in (0.50, 0.53, 0.54, 0.55):
        print(f"\nTrue win rate {edge:.0%} at -110 ({PATHS} paths, {HORIZON} bets, units of a 100u bankroll)")
        print(f"  {'plan':<20} {'median P/L @500':>15} {'5th pct @500':>12} {'P(down) @500/1000/2000':>24}"
              f" {'med maxDD%':>12} {'95% maxDD%':>10} {'P(-50u)':>8} {'P(ruin)':>8} {'turnover':>9}")
        for plan in plans:
            r = simulate(edge, plan, prices, push)
            mk = r["marks"]
            print(f"  {plan:<20} {mk[500][0]:>+15.1f} {mk[500][1]:>+12.1f} "
                  f"{mk[500][2]:>8.0%}/{mk[1000][2]:.0%}/{mk[2000][2]:.0%}      "
                  f"{r['mdd50']:>12.0%} {r['mdd95']:>10.0%} {r['half']:>8.1%} {r['ruin']:>8.1%} {r['turnover']:>9.0f}")
    luck_tables()
    clv_tables()


if __name__ == "__main__":
    main()
