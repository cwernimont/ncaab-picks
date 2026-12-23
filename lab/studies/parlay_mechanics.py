"""Do legs win together (test C), and the arithmetic of parlays (registered in lab/IDEAS.md, 2026-12-23). Same file on both desks.

    python -m lab.studies.parlay_mechanics together            # test C, explore seasons
    python -m lab.studies.parlay_mechanics together holdout    # the holdout, looked at once
    python -m lab.studies.parlay_mechanics cost | boosts | swings

Test C. The leg is a game's favorite at the closing moneyline, x = 1 if it won, p = its fair chance, e = x - p. For pairs in one day:
  real - independent = mean(xi xj - pi pj)      moves if favorites are simply mispriced, even when no two games are linked
  together           = mean(ei ej) in one day - mean(ei ej) for pairs on different days of the same season    linkage alone
  needed             = mean(qi qj - pi pj), q = the chance the price charges: two legs' cut, in the same unit (win rate of the pair)
Days weigh len // 2 (tickets sharing no leg, as registered); weighing by pairs is the check. Ranges resample whole days.
Narrower pairs, named before the first run and beyond the registration: both favorites at home (both desks); both opponents on the second
night of a back-to-back (NBA); both games inside one conference, and both favorites from one conference in non-conference games (NCAAB).
A narrower pair is compared with all of its kind of leg on other days, so a conference mispriced all season counts as winning together.
"""
import sys
from collections import defaultdict
from datetime import date

import numpy as np

from lab.studies import parlay_data, parlay_kit as K
from quant import config as C
from quant.data import gamelog

# --- Test C -------------------------------------------------------------------------------------------------------------------------


def favorites(games: list[dict]) -> list[dict]:
    return [r for r in K.legs(games) if r["price"] < r["game"]["close"]["away" if r["side"] == "home" else "home"]]


def tired_teams(seasons) -> set:
    """(date, team) for every team that also played the day before."""
    out = set()
    for s in seasons:
        days = defaultdict(set)
        for r in gamelog.load(s):
            days[r["home"]].add(date.fromisoformat(r["date"]))
            days[r["away"]].add(date.fromisoformat(r["date"]))
        out |= {(d.isoformat(), t) for t, ds in days.items() for d in ds if any((d - x).days == 1 for x in ds)}
    return out


def groups(rows: list[dict]) -> list[tuple[str, list[dict]]]:
    """(name, legs with a `key`): two legs of a day are a pair when their keys match."""
    def pick(f):
        return [{**r, "key": k} for r in rows if (k := f(r)) is not None]
    out = [("all favorites", pick(lambda r: 0)),
           ("both favorites at home", pick(lambda r: 0 if r["side"] == "home" and not r["game"]["neutral"] else None))]
    if C.SPORT == "nba":
        tired = tired_teams({r["season"] for r in rows})
        out.append(("both opponents on a back-to-back",
                    pick(lambda r: 0 if (r["date"], r["game"]["away" if r["side"] == "home" else "home"]) in tired else None)))
    else:
        out.append(("both games in one conference",
                    pick(lambda r: r["game"]["home_conf"] if r["game"]["home_conf"] == r["game"]["away_conf"] else None)))
        out.append(("both favorites from one conference, non-conference games",
                    pick(lambda r: r["game"][r["side"] + "_conf"] if r["game"]["home_conf"] != r["game"]["away_conf"] else None)))
    return [(n, [r for r in rs if r["key"] != ""]) for n, rs in out]


def cells(rows: list[dict], by_pairs: bool = False) -> np.ndarray:
    """One row a day: season, pairs, W, and W-weighted real - independent, needed, ei ej, si sj, mean e."""
    c = defaultdict(list)
    for r in rows:
        c[r["season"], r["date"], r["key"]].append((r["won"], r["p"], 1 / K.decimal(r["price"])))
    days = defaultdict(lambda: np.zeros(7))
    for (s, d, _), v in c.items():
        x, p, q = np.array(v, float).T
        m = len(x)
        if m < 2:
            continue
        def pair(a):
            return (a.sum() ** 2 - (a ** 2).sum()) / (m * (m - 1))
        n = m * (m - 1) / 2
        w = n if by_pairs else m // 2
        e, sd = x - p, np.sqrt(p * (1 - p))
        days[s, d] += np.array([n, w, w * (pair(x) - pair(p)), w * (pair(q) - pair(p)), w * pair(e), w * pair(sd), w * e.mean()])
    return np.array([[s, *v] for (s, _), v in sorted(days.items())])


def measure(D: np.ndarray, reps: int = 4000, conf: float = 95, seed: int = 7) -> dict:
    """Point estimates and ranges (whole days resampled inside each season)."""
    rng = np.random.default_rng(seed)
    n = len(D)
    counts = np.vstack([np.ones(n), np.zeros((reps, n))])
    for s in np.unique(D[:, 0]):
        i = np.flatnonzero(D[:, 0] == s)
        counts[1:, i] = rng.multinomial(len(i), np.full(len(i), 1 / len(i)), reps)
    W = counts @ D[:, 2]
    raw, need, near, sd = ((counts @ D[:, k]) / W for k in (3, 4, 5, 6))
    apart = np.zeros(reps + 1)
    for s in np.unique(D[:, 0]):  # pairs on two different days of one season
        i = D[:, 0] == s
        ct, cw = counts[:, i] * D[i, 7], counts[:, i] * D[i, 2]
        apart += cw.sum(1) * (ct.sum(1) ** 2 - (ct ** 2).sum(1)) / (cw.sum(1) ** 2 - (cw ** 2).sum(1))
    apart /= W
    q = [(100 - conf) / 2, (100 + conf) / 2]
    return {"days": n, "pairs": int(D[:, 1].sum()), "tickets": int(D[:, 2].sum()),
            **{k: (v[0], *np.percentile(v[1:], q)) for k, v in (("raw", raw), ("together", near - apart), ("need", need), ("corr", (near - apart) / sd))}}


def together(holdout: bool) -> None:
    G = parlay_data.games()
    sets = [("explore 2018-21", K.EXPLORE)]
    if holdout:
        sets = [("holdout", K.HOLDOUT), ("holdout, DraftKings only", (2026, 2027)), ("holdout, consensus only", (2022, 2023))]
    for label, seasons in sets:
        rows = favorites([g for g in G if g["season"] in seasons])
        print(f"\n{C.SPORT} {label}: {len(rows)} favorites, won {np.mean([r['won'] for r in rows]):.2%}, fair chance {np.mean([r['p'] for r in rows]):.2%}")
        named = groups(rows)
        for name, rs in named:
            for by_pairs in (False, True) if name == "all favorites" else (False,):
                D = cells(rs, by_pairs)
                extra = 1 if name == "all favorites" else len(named) - 1
                m = measure(D, conf=100 - 5 / extra)
                f = lambda k: "{:+.2%} [{:+.2%}, {:+.2%}]".format(*m[k])  # noqa: E731
                print(f"  {name + (' (weighed by pairs)' if by_pairs else ''):<57} {m['days']} days, {m['pairs']} pairs, {m['tickets']} tickets"
                      + (f" ({100 - 5 / extra:.1f}% ranges)" if extra > 1 else ""))
                print(f"     real - independent {f('raw')} | together {f('together')} | needed {m['need'][0]:+.2%} | correlation {m['corr'][0]:+.4f} [{m['corr'][1]:+.4f}, {m['corr'][2]:+.4f}]")


# --- Cost ---------------------------------------------------------------------------------------------------------------------------


def typical(even: bool = False) -> dict:
    """{band: (legs, mean fair chance p, mean value r = p x decimal odds)} at DraftKings' closing prices. No result is used."""
    v = defaultdict(list)
    for g in parlay_data.games():
        if g["book_ml"] == "DraftKings":
            for s, o in (("home", "away"), ("away", "home")):
                p = K.fair(g["close"][s], g["close"][o], even)
                v[K.band(g["close"][s])].append((p, p * K.decimal(g["close"][s])))
    return {name: (len(v[name]), *np.mean(v[name], 0)) for _, _, name in K.BANDS if v[name]}


def cost() -> None:
    power, even = typical(), typical(True)
    print(f"\n{C.SPORT}: expected return of a ticket at DraftKings' close, by band and legs (cut taken out by the power method; last column = one leg, even split)")
    print(f"{'band':<18}{'legs':>6}{'chance':>8}" + "".join(f"{n:>8}" for n in range(1, 11)) + "    even split, 1 leg")
    for b, (n, p, r) in power.items():
        print(f"{b:<18}{n:>6}{p:>8.1%}" + "".join(f"{r ** k - 1:>8.1%}" for k in range(1, 11)) + f"{even[b][2] - 1:>10.1%}")
    # Added after the first run: explore favorites won less often than the power method says, so which way of taking out the cut is nearer?
    print("\nExplore 2018-21, favorites by price: how often they won, against the two fair chances")
    fav = favorites([g for g in parlay_data.games() if g["season"] in K.EXPLORE])
    for _, _, b in ((0, 0, "all"), *K.BANDS):
        v = [(r["won"], r["p"], K.fair(r["price"], r["game"]["close"]["away" if r["side"] == "home" else "home"], True)) for r in fav if b in ("all", K.band(r["price"]))]
        if len(v) >= 100:
            x, p, q = np.array(v, float).T
            loss = lambda f: -np.mean(x * np.log(f) + (1 - x) * np.log(1 - f))  # noqa: E731
            print(f"  {b:<18}{len(v):>6} won {x.mean():.1%} (+/- {1.96 * x.std() / len(x) ** .5:.1%}) | power {p.mean():.1%} | even split {q.mean():.1%} | log loss {loss(p):.4f} / {loss(q):.4f}")


# --- Boosts -------------------------------------------------------------------------------------------------------------------------
# A ticket: win chance P, value R = P x decimal odds D, both products over the legs. A profit boost b pays 1 + (D - 1)(1 + b).


ANY = float("-inf")  # no limit on how short a leg may be


def boosted(P, R, b):
    return R - 1 + b * (R - P)


def allowed(T: dict, legs=(1, 10), total: float = 0, leg_min: float = ANY):
    """(band, n, P, R) for every same-band ticket within the terms. `total` = lowest decimal odds of the ticket before the boost."""
    for (lo, hi, b) in K.BANDS:
        if b in T and lo >= leg_min:
            _, p, r = T[b]
            for n in range(legs[0], legs[1] + 1):
                if (r / p) ** n >= total - 1e-9:
                    yield b, n, p ** n, r ** n


def american(d: float) -> str:
    return f"+{100 * (d - 1):.0f}" if d >= 2 else f"-{100 / (d - 1):.0f}"


def kelly(P, D):
    """Best stake as a share of the bankroll: win chance P, decimal payout D."""
    return max(0.0, (P * D - 1) / (D - 1))


OFFERS = (  # name, legs, lowest decimal odds, shortest leg, boost by number of legs
    ("20%, 3+ legs, +300 or longer", 3, 4, ANY, lambda n: .20),
    ("20%, 3+ legs, +400 or longer", 3, 5, ANY, lambda n: .20),
    ("30%, 3+ legs, +100 or longer", 3, 2, ANY, lambda n: .30),
    ("30%, 4+ legs, +300 or longer", 4, 4, ANY, lambda n: .30),
    ("30%, 4+ legs, +400 or longer", 4, 5, ANY, lambda n: .30),
    ("33%, 3+ legs, +400 or longer", 3, 5, ANY, lambda n: .33),
    ("50%, 3+ legs, +400 or longer", 3, 5, ANY, lambda n: .50),
    ("30/40/50% for 3/4/5+ legs, +300", 3, 4, ANY, lambda n: .30 if n == 3 else .40 if n == 4 else .50),
    ("15% at 3 legs, +10% a leg", 3, 0, ANY, lambda n: .15 + .10 * (n - 3)),
    ("2.5% x (legs - 1), up to 100% at 20", 2, 0, ANY, lambda n: float(np.interp(n, (2, 6, 8, 10, 12, 20), (.025, .125, .20, .30, .40, 1.0)))),
    ("30%, any single bet", 1, 0, -200, lambda n: .30),
    ("50%, any single bet, -200 or longer", 1, 0, -200, lambda n: .50),
    ("100%, any single bet", 1, 0, -500, lambda n: 1.0),
)


def boosts() -> None:
    power, even = typical(), typical(True)
    both = lambda f: min(f(power), f(even))  # noqa: E731  # the worse of the two ways to take the cut out

    def cell(T, b, n):
        return T[b][1] ** n, T[b][2] ** n
    print(f"\n{C.SPORT}: profit boost needed to break even, the cut taken out by the power method / by an even split")
    print(f"{'band':<18}" + "".join(f"{n:>13}" for n in (1, 2, 3, 4, 5, 6, 8, 10)))
    for b in power:
        need = lambda T, n: (1 - cell(T, b, n)[1]) / (cell(T, b, n)[1] - cell(T, b, n)[0])  # noqa: E731
        print(f"{b:<18}" + "".join(f"{f'{need(power, n):.0%} / {need(even, n):.0%}':>13}" for n in (1, 2, 3, 4, 5, 6, 8, 10)))

    print("\nExpected profit per unit staked under a flat boost, 3 legs / 4 legs / 6 legs (worse method)")
    for b in power:
        print(f"{b:<18}" + " | ".join(f"{x:.0%}: " + " ".join(f"{both(lambda T: boosted(*cell(T, b, n), x)):>+7.1%}" for n in (3, 4, 6)) for x in (.2, .3, .5, 1.0)))

    print("\nBest same-band tickets inside each offer's terms, by expected profit (worse method), at most 6 legs (12 and 20 for the two ladders), and the best that wins 10%+ of the time")
    print("(worth = the worse method, then power / even split)")
    for name, lo, total, leg_min, f in OFFERS:
        top = 1 if lo == 1 else 20 if "at 20" in name else 12 if "a leg" in name else 6
        rows = []
        for b, n, P, R in allowed(power, (lo, top), total, leg_min):
            Pe, Re = cell(even, b, n)
            evs = boosted(P, R, f(n)), boosted(Pe, Re, f(n))
            ev = min(evs)
            pay = 1 + (R / P - 1) * (1 + f(n))
            rows.append((ev, b, n, P, american(R / P), kelly(min(P, (1 + ev) / pay), pay), evs))
        rows.sort(reverse=True)
        plus = sum(r[0] > 0 for r in rows)
        likely = next((r for r in rows if r[3] >= .10), None)
        print(f"  {name:<38} {plus} of {len(rows)} tickets above zero")
        for tag, r in (("best", rows[0]), ("wins 10%+", likely)):
            if r:
                print(f"      {tag:<10} {r[2]} x {r[1]:<17} pays {r[4]:>6} before the boost, wins {r[3]:.1%}, worth {r[0]:+.1%} ({r[6][0]:+.1%} / {r[6][1]:+.1%}), best stake {r[5]:.2%} of bankroll")

    # A bonus bet pays the profit only: worth p(d - 1) = r - p of its size, as one leg inside its own terms.
    c = max((min(power[b][2] - power[b][1], even[b][2] - even[b][1]), b) for b in power if b not in ("+300 to +499", "+500 or longer"))
    print(f"\nA bonus bet is worth {c[0]:.0%} of its size on one {c[1]} side (longshots past +300 left out). By band: "
          + ", ".join(f"{b} {min(power[b][2] - power[b][1], even[b][2] - even[b][1]):.0%}" for b in power))
    print("Stake back as a bonus bet: expected profit per unit staked, before any boost (worse method). any = back on any loss, one = only when exactly one leg loses")
    print(f"{'band':<18}" + "".join(f"{f'{n}: any / one':>18}" for n in (1, 3, 4, 5, 6)))
    for b in power:
        def back(T, n, one):
            _, p, r = T[b]
            return r ** n - 1 + c[0] * (n * p ** (n - 1) * (1 - p) if one else 1 - p ** n)
        print(f"{b:<18}" + "".join(f"{both(lambda T: back(T, n, False)):>+10.1%}{both(lambda T: back(T, n, True)):>+8.1%}" for n in (1, 3, 4, 5, 6)))


# --- Swings and stakes --------------------------------------------------------------------------------------------------------------


def losing_run(P: float, n: int) -> int:
    """Median longest losing run in n tickets."""
    for k in range(n + 1):  # chance that no run of k + 1 losses occurs
        f = [1.0] * (n + 1)
        for i in range(1, n + 1):  # f[i]: no such run in the first i
            f[i] = f[i - 1] if i < k + 1 else f[i - 1] - (f[i - k - 2] * P if i > k + 1 else 1.0) * (1 - P) ** (k + 1)
        if f[n] >= .5:
            return k
    return n


def growth(p: float, d: float, n: int, k: int = 1) -> tuple[float, float]:
    """(best share per bet, growth of log bankroll) for n equal bets settled at once."""
    from math import comb
    w = np.array([comb(n, j) * p ** j * (1 - p) ** (n - j) for j in range(n + 1)])
    f = np.linspace(0, 1 / n, 20001)[:-1]
    g = sum(wj * np.log1p(f * (j * d - n)) for j, wj in enumerate(w))
    i = int(g.argmax())
    return float(f[i]), float(g[i])


def swings(L: int = 480) -> None:
    from math import comb
    print(f"\nA season of {L} legs, one unit on each. Parlays: the same legs in tickets of n, n units a ticket (the same money).")
    for d in (1.5, 2.0):
        for e in (-.03, 0, .02, .05):
            p = (1 + e) / d
            print(f"  leg pays {american(d)}, worth {e:+.0%} (wins {p:.1%})")
            g1 = growth(p, d, 1)[1]
            for n in (1, 2, 3, 4, 6, 8):
                T, P, D = L // n, p ** n, d ** n
                pr = np.array([comb(T, j) * (P ** j) * (1 - P) ** (T - j) for j in range(T + 1)], float)
                net = n * (np.arange(T + 1) * D - T)
                mean, ahead = pr @ net, pr[net > 1e-9].sum()
                line = f"    {n} leg{'s' if n > 1 else ' '}: expected {mean:+7.1f}u, typical swing {np.sqrt(pr @ (net - mean) ** 2):6.0f}u, ahead {ahead:4.0%}, longest losing run {losing_run(P, T):>3} of {T}"
                if e > 0:
                    f, g = growth(P, D, 1)
                    fs, gs = growth(p, d, n)
                    line += (f" | best stake {f:.2%}, season's growth {np.expm1(g * T):+.1%} against {np.expm1(gs * T):+.1%} for the same {n} legs bet at once as singles ({fs:.2%} each)"
                             f", {np.expm1(g1 * L):+.1%} one after another")
                print(line)
    print("\nMost you may stake is 1 unit a bet: expected profit from n legs worth +2% / +5% each, as n singles, as one ticket, and as both")
    for n in (2, 3, 4, 6):
        print(f"    {n} legs: " + ", ".join(f"{e:+.0%} a leg: singles {n * e:+.3f}u on {n}u, ticket {(1 + e) ** n - 1:+.3f}u on 1u, both {n * e + (1 + e) ** n - 1:+.3f}u" for e in (.02, .05)))
    print("\nA 30% boost good for one ticket: a leg worth -3% that pays -200 / +100, expected profit per unit by legs")
    for d in (1.5, 2.0):
        p = .97 / d
        print(f"    {american(d)}: " + ", ".join(f"{n}: {boosted(p ** n, .97 ** n, .3):+.1%}" for n in (1, 2, 3, 4, 5, 6, 8, 10)))


if __name__ == "__main__":
    a = sys.argv[1:] or ["together"]
    {"together": lambda: together("holdout" in a), "cost": cost, "boosts": boosts, "swings": swings}[a[0]]()
