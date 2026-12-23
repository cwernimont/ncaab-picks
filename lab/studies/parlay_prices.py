"""Test A of the parlay study (registered in lab/IDEAS.md, 2026-12-23): does any price band pay, alone or stacked?

    python -m lab.studies.parlay_prices check     # is the data fit to use? No look at the holdout's results
    python -m lab.studies.parlay_prices           # explore 2018-2021: every band and leg count, and the two bands picked
    python -m lab.studies.parlay_prices holdout   # the two picked bands on 2022, 2023, 2026, 2027, DraftKings apart
    python -m lab.studies.parlay_prices context   # not a test: all 12 bands on the holdout, and what luck alone would show
    python -m lab.studies.parlay_prices after     # added after the NBA's first run, before NCAAB's: is the fair chance fair, and which cells won twice

One side a game: when both sides of a game sit in one band (near pick'em), a fixed coin keyed on the game id (crc32 parity)
keeps one. Set before any run, blind to price, side and result.
"""
import sys
import zlib
from collections import Counter, defaultdict

import numpy as np

from lab.studies import parlay_data
from lab.studies.parlay_kit import BANDS, EXPLORE, HOLDOUT, LEGS, band, boot, decimal, fair, legs, stack
from quant.betting import markets
from quant.data import gamelog

NAMES = [b[2] for b in BANDS]


def one_side(rows: list[dict]) -> list[dict]:
    """At most one leg a game."""
    n = Counter(r["game_id"] for r in rows)
    keep = lambda r: ("home", "away")[zlib.crc32(r["game_id"].encode()) % 2]
    return [r for r in rows if n[r["game_id"]] == 1 or r["side"] == keep(r)]


def bands(games: list[dict]) -> dict:
    d = {n: [] for n in NAMES}
    for r in legs(games):
        d[band(max(-99999, min(99999, r["price"])))].append(r)  # college has -100000 and shorter, past the end of BANDS
    return {n: one_side(v) for n, v in d.items()}


def cell(rows: list[dict], n: int) -> dict:
    s = boot(stack(rows, n))
    s["n"] = len(rows)
    if s["roi"] is not None:
        s["hit"] = boot(stack(rows, n, lambda r: float(r["won"])), reps=1)["roi"] + 1
        s["exp"] = boot(stack(rows, n, lambda r: r["p"] * decimal(r["price"])), reps=1)["roi"]
    return s


def table(d: dict, names=NAMES, counts=LEGS) -> dict:
    print(f"{'band':<18}{'legs':>5}{'tickets':>9}{'days':>6}{'hit':>8}{'return':>9}   95% range            expected")
    out = {}
    for b in names:
        for n in counts:
            s = out[b, n] = cell(d[b], n)
            if s["roi"] is None:
                print(f"{b:<18}{n:>5}{s['tickets']:>9}{s['days']:>6}   too few days")
                continue
            print(f"{b:<18}{n:>5}{s['tickets']:>9}{s['days']:>6}{s['hit']:>8.2%}{s['roi']:>+9.1%}   "
                  f"[{s['lo']:+8.1%}, {s['hi']:+8.1%}]  {s['exp']:>+8.1%}")
    return out


def pick(games: list[dict]) -> list[str]:
    """The registered rule: the two bands with the best explore return on single legs."""
    d = bands(games)
    roi = {b: s["roi"] for b in NAMES if (s := boot(stack(d[b], 1), reps=1))["roi"] is not None}
    return sorted(roi, key=roi.get, reverse=True)[:2]


def calibration(games: list[dict]) -> None:
    """Fair chance against wins, by the favorite's fair chance (one row a game)."""
    rows = [r for r in legs(games) if r["p"] > 0.50001]  # a dead-even pair has no favorite
    print("  favorite's chance   games  said    won     gap (standard error)")
    for lo, hi in ((.5, .55), (.55, .6), (.6, .65), (.65, .7), (.7, .75), (.75, .8), (.8, .85), (.85, .9), (.9, .95), (.95, 1.01), (.5, 1.01)):
        x = [r for r in rows if lo <= r["p"] < hi]
        if x:
            p, w = np.array([r["p"] for r in x]), np.array([r["won"] for r in x])
            print(f"  {lo:.0%} to {min(hi, 1):<9.0%}{len(x):>10}  {p.mean():.1%}  {w.mean():.1%}  {w.mean() - p.mean():+.1%} ({np.sqrt((p * (1 - p)).sum()) / len(x):.1%})")


def check(games: list[dict]) -> None:
    import json
    ml = json.loads(parlay_data.CACHE.read_text())
    kept = {g["game_id"]: g for g in games}
    print("season  logged  with a spread  fetched  pair  thrown out  used | cut  | favorite blind, underdog blind (expected)")
    for s in EXPLORE + HOLDOUT:
        want, R = "DraftKings" if s >= 2026 else "consensus", gamelog.load(s)
        L = [r for r in R if r["close_spread"] is not None]
        F = [r for r in L if r["game_id"] in ml]
        P = [v for r in F if (v := ml[r["game_id"]].get(want)) and v[2] and v[3]]
        G = [g for g in games if g["season"] == s]
        cut = np.mean([markets.implied(g["close"]["home"]) + markets.implied(g["close"]["away"]) - 1 for g in G])
        lg = legs(G)
        e = [np.mean([r["p"] * decimal(r["price"]) - 1 for r in lg if (r["p"] > .5) == f]) for f in (True, False)]
        print(f"{s}  {len(R):>6}{len(L):>10}{len(F):>13}{len(P):>8}{len(P) - len(G):>8}{len(G):>10} | {cut:.1%} | {e[0]:+.1%}, {e[1]:+.1%}")
    print("\npairs thrown out (home, away):", Counter(
        (s, "sum < 1" if markets.implied(v[2]) + markets.implied(v[3]) < 1 else "sum > 1.15") for s in EXPLORE + HOLDOUT for r in gamelog.load(s)
        if r["game_id"] not in kept and (v := (ml.get(r["game_id"]) or {}).get("DraftKings" if s >= 2026 else "consensus")) and v[2] and v[3]))

    print("\nimpossible things: ties", sum(g["h_pts"] == g["a_pts"] for g in games), "| a team under 20 points", sum(min(g["h_pts"], g["a_pts"]) < 20 for g in games),
          "| game id twice", len(games) - len(kept), "| same teams, same day", len(games) - len({(g["date"], g["home"], g["away"]) for g in games}),
          "| price between -100 and +100", sum(abs(x) < 100 for g in games for x in g["close"].values()),
          "| both sides plus money", sum(min(g["close"].values()) > 0 for g in games))

    # the favorite by moneyline against the favorite by spread, and moneylines far from what their spread implies
    x = np.array([-g["close_spread"] for g in games])
    y = np.array([r["p"] for r in legs(games)[::2]])
    from statistics import NormalDist
    z = np.array([NormalDist().inv_cdf(min(max(p, .001), .999)) for p in y])
    k = np.abs(x) > 0
    sd = 1 / np.median(z[k] / x[k])
    imp = np.array([NormalDist().cdf(v / sd) for v in x])
    print(f"\nspread to win chance: one standard deviation is about {sd:.1f} points")
    print("season  flagged close  other team favored (|spread| 1.5+)  chance 10+ points from the spread's")
    ex = []
    for s in EXPLORE + HOLDOUT:
        i = [j for j, g in enumerate(games) if g["season"] == s]
        opp = [j for j in i if abs(x[j]) >= 1.5 and (y[j] - .5) * x[j] < 0]
        far = [j for j in i if abs(y[j] - imp[j]) >= .10]
        print(f"{s}  {sum('close_' in (games[j]['line_flag'] or '') for j in i):>8}{len(opp):>22}{len(far):>32}")
        if s in EXPLORE:
            ex += far
    if ex:
        won = np.array([games[j]["won"] == "home" for j in ex])
        for nm, q in (("moneyline", y[ex]), ("spread", imp[ex])):
            print(f"  explore only, those {len(ex)} far-off games: squared error of the {nm}'s chance {np.mean((q - won) ** 2):.3f}")
    print("\ncalibration, explore only")
    calibration([g for g in games if g["season"] in EXPLORE])


def redraw(games: list[dict], sims: int, even: bool = False, seed: int = 11) -> np.ndarray:
    """Returns by [simulation, band, leg count] when every winner is redrawn from the fair chances at the real prices."""
    d, rng = bands(games), np.random.default_rng(seed)
    ids = {g["game_id"]: i for i, g in enumerate(games)}
    ph = np.array([fair(g["close"]["home"], g["close"]["away"], even) for g in games])
    home = rng.random((sims, len(games))) < ph
    every = np.full((sims, len(BANDS), len(LEGS)), -1.0)
    for bi, b in enumerate(NAMES):
        days = defaultdict(list)
        for r in d[b]:
            days[r["date"]].append(r)
        num, den = np.zeros((sims, len(LEGS))), np.zeros(len(LEGS))
        for day in days.values():
            e = np.zeros((max(LEGS) + 1, sims))  # e[k] = mean product over the k-leg tickets so far, one column a simulation
            e[0] = 1
            for m, r in enumerate(day, 1):
                h = home[:, ids[r["game_id"]]]
                v = (h if r["side"] == "home" else ~h) * decimal(r["price"])
                for k in range(min(m, max(LEGS)), 0, -1):
                    e[k] = e[k] * ((m - k) / m) + e[k - 1] * v * (k / m)
            for j, n in enumerate(LEGS):
                w = len(day) // n
                num[:, j] += w * e[n]
                den[j] += w
        with np.errstate(invalid="ignore"):
            every[:, bi] = np.where(den > 0, num / den, 0) - 1
    return every


def luck(games: list[dict], observed: dict, sims: int = 2000) -> None:
    """How much of a table like the real one looks good by chance."""
    every = redraw(games, sims)
    single = every[:, :, 0]
    pos = (single > 0).sum(1)
    real = [observed[b, 1]["roi"] for b in NAMES if observed[b, 1]["roi"] is not None]
    best = max(real)
    cells = [s["roi"] for s in observed.values() if s["roi"] is not None]
    print(f"\nby luck alone ({sims} redraws of the winners from the fair chances, at the real prices):")
    print(f"  bands of 12 with a positive single-leg return: {pos.mean():.1f} on average, 95% of redraws {np.percentile(pos, 2.5):.0f} to {np.percentile(pos, 97.5):.0f}; really {sum(v > 0 for v in real)}")
    print(f"  best single-leg band: {np.median(single.max(1)):+.1%} in the middle redraw; the real best was {best:+.1%}, matched or beaten in {np.mean(single.max(1) >= best):.0%}")
    n = (every > 0).sum((1, 2))
    print(f"  cells of 96 (bands x leg counts) above zero: {n.mean():.0f} on average, 95% {np.percentile(n, 2.5):.0f} to {np.percentile(n, 97.5):.0f}; really {sum(v > 0 for v in cells)}")
    print(f"  best cell: {np.median(every.max((1, 2))):+.0%} in the middle redraw; the real best was {max(cells):+.0%}, matched or beaten in {np.mean(every.max((1, 2)) >= max(cells)):.0%}")
    for bi, b in enumerate(NAMES):
        r = observed[b, 1]["roi"]
        if r is not None:
            print(f"    {b:<18} real {r:+7.1%}, expected {observed[b, 1]['exp']:+7.1%}, a redraw does as well {np.mean(single[:, bi] >= r):.0%} of the time")


def after(ex: list[dict], ho: list[dict]) -> None:
    """Made after the NBA's first run. The table showed underdogs beating their 'expected' return, so the expected return itself is checked."""
    G, d = ex + ho, bands(ex + ho)
    both = {b: (np.mean([r["p"] for r in v]), np.mean([fair(r["price"], r["game"]["close"]["away" if r["side"] == "home" else "home"], True) for r in v]),
                np.mean([r["won"] for r in v])) for b, v in d.items()}
    ev = redraw(G, 2000, even=True)[:, :, 0]
    pw = redraw(G, 2000)[:, :, 0]
    print("all seasons, single legs. Said to win: the registered way (more of the cut off the underdog), and the cut split evenly")
    print(f"{'band':<18}{'legs':>6}{'registered':>12}{'even':>8}{'won':>8}{'return':>9}   95% range          expected: registered, even | a redraw does as well")
    for i, b in enumerate(NAMES):
        s = cell(d[b], 1)
        e2 = np.mean([fair(r["price"], r["game"]["close"]["away" if r["side"] == "home" else "home"], True) * decimal(r["price"]) - 1 for r in d[b]])
        print(f"{b:<18}{s['n']:>6}{both[b][0]:>12.1%}{both[b][1]:>8.1%}{both[b][2]:>8.1%}{s['roi']:>+9.1%}   [{s['lo']:+7.1%}, {s['hi']:+7.1%}]   "
              f"{s['exp']:>+8.1%}, {e2:+.1%} | {np.mean(pw[:, i] >= s['roi']):.0%}, {np.mean(ev[:, i] >= s['roi']):.0%}")
    top = max(boot(stack(v, 1), reps=1)["roi"] for v in d.values())
    print(f"best of 12 over all seasons, cut split evenly: {np.median(ev.max(1)):+.1%} in the middle redraw; the real best {top:+.1%} matched or beaten in {np.mean(ev.max(1) >= top):.0%}")
    dk = [g for g in ho if g["season"] >= 2026]
    for nm, sel in (("every underdog +110 or longer", lambda p: p >= 110), ("every favorite -110 or shorter", lambda p: p <= -110),
                    ("+200 to +499", lambda p: 200 <= p <= 499)):
        for w, x in (("all", G), ("explore", ex), ("holdout", ho), ("DraftKings", dk)):
            s = cell(one_side([r for r in legs(x) if sel(r["price"])]), 1)
            print(f"{nm}, {w}: {s['n']} legs, {s['roi']:+.1%} [{s['lo']:+.1%}, {s['hi']:+.1%}]")
    for w, x in (("explore", ex), ("holdout", ho), ("DraftKings", dk)):  # which way of taking the cut out predicts winners better
        q = np.array([[fair(g["close"]["home"], g["close"]["away"], e) for e in (False, True)] for g in x])
        won = np.array([g["won"] == "home" for g in x])[:, None]
        ll = np.log(np.where(won, q, 1 - q))
        v = ll[:, 1] - ll[:, 0]
        print(f"even split against the registered way, log score per 1,000 games, {w}: {1000 * v.mean():+.1f} (standard error {1000 * v.std() / len(v) ** .5:.1f}); above zero = even split is better")
    # cells ahead in both halves, against what independent luck would give
    de, dh = bands(ex), bands(ho)
    pe, ph = (redraw(ex, 1000, seed=1) > 0).mean(0), (redraw(ho, 1000, seed=2) > 0).mean(0)
    print(f"\ncells ahead in both explore and holdout (luck alone: {(pe * ph).sum():.1f}):")
    for b in NAMES:
        for n in LEGS:
            a, z = cell(de[b], n), cell(dh[b], n)
            if a["roi"] and z["roi"] and a["roi"] > 0 and z["roi"] > 0:
                print(f"  {b:<18}{n:>3} legs: explore {a['roi']:+.1%} ({a['tickets']} tickets), holdout {z['roi']:+.1%} ({z['tickets']}) [{z['lo']:+.0%}, {z['hi']:+.0%}]")


def main(mode: str) -> None:
    G = [g for g in parlay_data.games() if g["season"] in EXPLORE + HOLDOUT]
    ex, ho = [g for g in G if g["season"] in EXPLORE], [g for g in G if g["season"] in HOLDOUT]
    dk = [g for g in ho if g["season"] >= 2026]
    if mode == "check":
        return check(G)
    if mode == "after":
        return after(ex, ho)
    if mode == "explore":
        print(f"EXPLORE 2018-2021: {len(ex)} games, {ex[0]['date']} to {ex[-1]['date']}")
        o = table(bands(ex))
        print("\npicked for the holdout:", pick(ex))
        return luck(ex, o)
    names = pick(ex) if mode == "holdout" else NAMES
    for nm, x in ((f"HOLDOUT {HOLDOUT}", ho), ("DraftKings only, 2026-27", dk), ("consensus only, 2022-23", [g for g in ho if g["season"] < 2026])):
        print(f"\n{nm}: {len(x)} games, {x[0]['date']} to {x[-1]['date']}" + ("" if mode == "holdout" else "  (NOT selected in advance)"))
        o = table(bands(x), names)
        if mode == "context" and x is ho:
            luck(ho, o)
        if mode == "holdout":
            for b in names:
                print("  ", b, "by season:", ", ".join(f"{s} {boot(stack(bands([g for g in x if g['season'] == s])[b], 1), reps=1)['roi'] or 0:+.1%}" for s in HOLDOUT if any(g["season"] == s for g in x)))
    if mode == "context":
        print("\ncalibration, holdout")
        calibration(ho)
        print("calibration, DraftKings")
        calibration(dk)


if __name__ == "__main__":
    main(sys.argv[1] if sys.argv[1:] else "explore")
