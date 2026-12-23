"""Which bets would one bankroll make, and what bankroll do they need? Pre-registered in lab/IDEAS.md.

    python -m lab.studies.card            # everything; the first run refits the model (about 5 minutes), later ones reuse its bets
"""
import pickle
from collections import defaultdict

import numpy as np

from lab.studies import honest_opener as HO, shadow_replay as SR
from quant.betting import shadow
from quant.data import gamelog

LUCK = ["edge-luck-spread-open", "edge-luck-total-open"]
CANDIDATES = LUCK + ["edge-spread-open", "edge-total-open", "model-under-open-3", "shade-agree-total-open"]
SEASONS, PATHS, DRAWS = (2026, 2027), 10_000, 200
SEASON_DAYS = 150  # days with games, November to early April
CUT = -0.045       # what a bet with no edge returns
CACHE = SR.OUT / "card.pkl"
rng = np.random.default_rng(11)


def load() -> tuple[list[dict], dict[int, list[str]]]:
    """Every opener rule's replay bets, and each season's days with games."""
    if CACHE.exists() and all(CACHE.stat().st_mtime >= gamelog.path(s).stat().st_mtime for s in SEASONS):
        return pickle.loads(CACHE.read_bytes())
    bets = HO.open_bets(HO.rules(), SEASONS)
    days = {s: sorted({g["date"] for g in SR.rows(SEASONS) if g["season"] == s}) for s in SEASONS}
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    CACHE.write_bytes(pickle.dumps((bets, days)))
    return bets, days


def one_a_game(bets: list[dict]) -> list[dict]:
    """The spread first (its moves pay for the cut in a market whose close is fair), else the total."""
    by = {}
    for b in sorted(bets, key=lambda b: b["market"] != "spread"):
        by.setdefault(b["game_id"], b)
    return list(by.values())


def limited(bets: list[dict], n: int) -> list[dict]:
    """At most `n` a day, in a random order: the night's later openers are unknown when the first post."""
    by = defaultdict(list)
    for b in bets:
        by[b["date"]].append(b)
    return [bs[i] for bs in by.values() for i in rng.permutation(len(bs))[:n]]


def mean_range(draws: list[list[dict]], key: str) -> tuple[float, float, float]:
    """Mean and 95% range of `key` a bet, whole days resampled (and a random draw of the limit each time)."""
    sums = []
    for bets in draws:
        by = defaultdict(list)
        for b in bets:
            if b[key] is not None:
                by[b["date"]].append(b[key])
        sums.append((np.array([sum(v) for v in by.values()]), np.array([len(v) for v in by.values()])))
    m = []
    for s, n in sums:
        i = rng.integers(0, len(s), (max(4000 // len(sums), 1), len(s)))
        m.append(s[i].sum(1) / n[i].sum(1))
    return np.mean([s.sum() / n.sum() for s, n in sums]), *np.percentile(np.concatenate(m), [2.5, 97.5])


def grid(bets: list[dict], days: dict) -> np.ndarray:
    """One row a day with games, one column a bet, its profit; 0 = no bet or a push."""
    by = defaultdict(list)
    for b in bets:
        by[b["date"]].append(b["profit"])
    rows = [by.get(d, []) for s in SEASONS for d in days[s]]
    P = np.zeros((len(rows), max(map(len, rows))), dtype=np.float32)
    for i, r in enumerate(rows):
        P[i, :len(r)] = r
    return P


def flips(grids: list[np.ndarray], n: float, target: float | None) -> float:
    """Share of wins to turn into losses so the average return is `target`."""
    if target is None:
        return 0.0
    real, gain = np.mean([P.sum() for P in grids]), np.mean([(P[P > 0] + 1).sum() for P in grids])
    return max(0.0, float((real - target * n) / gain))


def swings(grids: list[np.ndarray], flip: float) -> dict:
    """PATHS seasons of SEASON_DAYS days resampled whole, each on one draw of the limit."""
    dd, end, run = [], [], []
    each = max(PATHS // len(grids), 1)
    for P in grids:
        left = each
        while left:
            k = min(left, max(1, 20_000_000 // (SEASON_DAYS * P.shape[1])))
            left -= k
            x = P[rng.integers(0, len(P), (k, SEASON_DAYS))].reshape(k, -1)
            if flip:
                x = np.where((x > 0) & (rng.random(x.shape, dtype=np.float32) < flip), -1.0, x)
            c = np.cumsum(x, axis=1)
            dd.append((np.maximum.accumulate(np.maximum(c, 0), axis=1) - c).max(1))
            end.append(c[:, -1])
            lost = np.cumsum(x < 0, axis=1)
            run.append((lost - np.maximum.accumulate(np.where(x > 0, lost, 0), axis=1)).max(1))
    dd, end, run = map(np.concatenate, (dd, end, run))
    return {"dd50": np.median(dd), "dd95": np.percentile(dd, 95), "run50": np.median(run), "run95": np.percentile(run, 95),
            "down": (end < 0).mean(), "end50": np.median(end), "end5": np.percentile(end, 5)}


def quality(label: str, draws: list[list[dict]]) -> bool:
    out, ok = [f"{label:<30}"], True
    for s in SEASONS:
        ds = [[b for b in d if b["season"] == s] for d in draws]
        r, w = mean_range(ds, "profit"), mean_range(ds, "worth")
        win = np.mean([shadow.stats(d)["win"] for d in ds])
        ok &= r[0] > 0 and w[1] > 0
        out.append(f"{s}: {len(ds[0]):>5} bets {win:.1%} ROI {r[0]:+6.1%} [{r[1]:+.1%}, {r[2]:+.1%}] worth {w[0]:+.1%} [{w[1]:+.1%}, {w[2]:+.1%}]")
    print("  ".join(out) + ("  PASS" if ok else "  fail"))
    return ok


def risk(label: str, draws: list[list[dict]], days: dict) -> float:
    grids, n = [grid(d, days) for d in draws], len(draws[0])
    roi, per = np.mean([P.sum() for P in grids]) / n, n / sum(len(v) for v in days.values())
    print(f"{label:<30} {per * 7:5.1f} a week, {per * SEASON_DAYS:.0f} a season, busiest day {grids[0].shape[1]}")
    for name, target in (("measured", None), ("half", roi / 2), ("none", CUT)):
        x = swings(grids, flips(grids, n, target))
        print(f"    edge {name:<9} ends {x['end50']:+7.1f}u (5th pct {x['end5']:+7.1f})  losing season {x['down']:4.0%}  drawdown {x['dd50']:5.1f} / {x['dd95']:5.1f}u"
              f"  losing run {x['run50']:.0f} / {x['run95']:.0f}" + (f"  bankroll for 25%: {x['dd95'] / .25:.0f}u" if name == "half" else ""))
        if name == "half":
            half = x["dd95"]
    return half


def streaks(label: str, bets: list[dict]) -> None:
    """Return the day after a winning day minus the day after a losing one, against shuffled day orders."""
    for s in SEASONS:
        by = defaultdict(list)
        for b in bets:
            if b["season"] == s:
                by[b["date"]].append(b["profit"])
        t, n = np.array([sum(by[d]) for d in sorted(by)]), np.array([len(by[d]) for d in sorted(by)])

        def gap(i):
            good, bad = t[i][:-1] > 0, t[i][:-1] < 0
            u, k = t[i][1:], n[i][1:]
            return u[good].sum() / k[good].sum() - u[bad].sum() / k[bad].sum()
        real, luck = gap(np.arange(len(t))), np.array([gap(rng.permutation(len(t))) for _ in range(4000)])
        print(f"{label:<30} {s}: good day before minus bad day before {real:+.1%}, chance of a gap this big by luck {np.mean(np.abs(luck) >= abs(real)):.0%}")


def staking(label: str, draws: list[list[dict]], days: dict, paths: int = 10_000) -> None:
    """Flat units against a share of the current bankroll. A day's bets are all sized on that morning's bankroll."""
    grids, n = [grid(d, days) for d in draws], len(draws[0])
    roi, width = np.mean([P.sum() for P in grids]) / n, max(P.shape[1] for P in grids)
    G = np.stack([np.pad(P, ((0, 0), (0, width - P.shape[1]))) for P in grids])
    for edge, target in (("measured", None), ("half", roi / 2), ("none", CUT)):
        flip = flips(grids, n, target)
        which = rng.integers(0, len(G), paths)
        X = [G[which, rng.integers(0, G.shape[1], paths)] for _ in range(SEASON_DAYS)]
        X = [np.where((x > 0) & (rng.random(x.shape) < flip), -1.0, x).sum(1) for x in X]
        for pct in (1, 2, 3, 5):
            for kind in ("flat", "share"):
                bank = np.full(paths, 100.0)
                peak, worst = bank.copy(), np.zeros(paths)
                for x in X:
                    stake = np.minimum(pct, np.maximum(bank, 0)) if kind == "flat" else pct / 100 * bank
                    bank = np.maximum(bank + stake * x, 0)
                    peak = np.maximum(peak, bank)
                    worst = np.maximum(worst, 1 - bank / peak)
                name = f"flat {pct}u" if kind == "flat" else f"{pct}% of bankroll"
                print(f"{label:<26} edge {edge:<9} {name:<15} 100u becomes {np.median(bank):6.1f} (5th pct {np.percentile(bank, 5):6.1f})"
                      f"  drawdown {np.median(worst):4.0%} / {np.percentile(worst, 95):4.0%}  half gone {np.mean(worst >= .5):5.1%}")


def main() -> None:
    bets, days = load()
    order = CANDIDATES + [r.id for r in HO.rules() if r.id not in CANDIDATES]
    six, luck = SR.portfolio(bets, CANDIDATES), SR.portfolio(bets, LUCK)
    cards = {"1 every rule, every row": [bets], "2 every rule, one each": [SR.portfolio(bets, order)],
             "3 six candidates": [six], "4 two luck rules": [luck], "5 two luck rules, one a game": [one_a_game(luck)]}
    for k, bs in (("3 six candidates", six), ("4 two luck rules", luck)):
        for n in (1, 2, 3, 5, 8):
            cards[f"{k}, {n} a day"] = [limited(bs, n) for _ in range(DRAWS)]
    print("== Cards (pass = return above zero and worth range above zero, both seasons) ==")
    ok = {k: quality(k, d) for k, d in cards.items()}
    print("\n== A season's swings in units (median / 95th percentile) ==")
    dd = {k: risk(k, d, days) for k, d in cards.items()}
    base = dd["2 every rule, one each"]
    print("\n== Passing cards: drawdown (95th percentile, half edge) at most half of card 2's, 90+ bets a season ==")
    for k in cards:
        per = len(cards[k][0]) / sum(len(v) for v in days.values()) * SEASON_DAYS
        if ok[k] and dd[k] <= base / 2 and per >= 90:
            print(f"  {k:<30} {dd[k]:5.1f}u  {per:.0f} bets")
    print("\n== Streaks ==")
    for k in list(cards)[1:4]:
        streaks(k, cards[k][0])
    print("\n== Stakes, 100u bankroll ==")
    for n in (1, 2, 3):
        staking(f"luck rules, {n} a day", cards[f"4 two luck rules, {n} a day"], days)


if __name__ == "__main__":
    main()
