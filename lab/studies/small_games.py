"""Are line moves in games without a power-conference team worth more? Pre-registered in lab/IDEAS.md.

    python -m lab.studies.small_games
"""
import random
from collections import defaultdict

from lab import lines
from lab.studies.clv_value import SIDES, boot, pct, value
from lab.studies.line_movement import POWER
from lab.studies.shadow_replay import _line
from quant import config as C
from quant.betting import shadow
from quant.data import gamelog

EXPLORE, HOLDOUT, LAST = 2026, 2027, "2026-12-27"


def moved(season: int, market: str) -> list[dict]:
    """One row a game whose line moved, on the side it moved toward."""
    out = []
    for r in map(lines.clean, gamelog.load(season)):
        if r["date"] > LAST:
            continue
        g = {**r, "season": season, "open": _line(r, "open"), "close": _line(r, "close")}
        for side in SIDES[market]:
            o, c = (shadow.side_line(g[w], market, side) for w in ("open", "close"))
            if o is not None and c is not None and (c - o if side == "over" else o - c) > 0:
                b = value(g, market, side, o, shadow.side_price(g["open"], side))
                conf = {C.D1_CONFERENCES.get(r[k], "") for k in ("home_conf", "away_conf")}
                out.append({**b, "small": not conf & POWER, "beat": None if b["close_win"] is None else b["close_win"] - b["close_p"]})
    return out


def gap(rows: list[dict], sims: int = 4000) -> tuple[float, float, float, float]:
    """(small minus big, its 95% range, one-sided p), whole days resampled."""
    days = defaultdict(lambda: [0.0, 0, 0.0, 0])
    for r in rows:
        if r["beat"] is not None:
            i = 0 if r["small"] else 2
            days[r["date"]][i] += r["beat"]
            days[r["date"]][i + 1] += 1

    def diff(ds):
        a, n, b, m = map(sum, zip(*ds))
        return a / n - b / m
    d, rng = list(days.values()), random.Random(1228)
    out = sorted(diff(rng.choices(d, k=len(d))) for _ in range(sims))
    return diff(d), out[int(.025 * sims)], out[int(.975 * sims)], sum(x <= 0 for x in out) / sims


def show(season: int, market: str) -> tuple[float, float, list[dict]]:
    rows = moved(season, market)
    d, lo, hi, p = gap(rows)
    print(f"{season} {market}: small minus big {d:+.1%} [{lo:+.1%}, {hi:+.1%}], one-sided p {p:.3f}")
    for name, small in (("small", True), ("big", False)):
        b = [r for r in rows if r["small"] is small]
        print(f"  {name:<6}{len(b):>5} games   won minus odds at the close {pct(boot(b, lambda r: r['beat']))}   return at the close {pct(boot(b, lambda r: r['close_real']))}"
              f"   opener, real minus expected {pct(boot(b, lambda r: r['real'] - r['exp']))}")
    return d, p, [r for r in rows if r["small"]]


def main() -> None:
    for market in SIDES:
        d, p, _ = show(EXPLORE, market)
        if not (d > 0 and p < .05):
            print("  FAILS explore, holdout not opened")
            continue
        d, _, small = show(HOLDOUT, market)
        pays = len(small) >= 200 and boot(small, lambda r: r["close_real"])[0] > 0
        print("  FAILS" if d <= 0 else "  PASSES, and pays at the close" if pays else "  PASSES as a note, no bet")


if __name__ == "__main__":
    main()
