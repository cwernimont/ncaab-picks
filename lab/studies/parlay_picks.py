"""Moneyline parlays, test B: can we pick legs worth more than their price? (NCAAB)

    python -m lab.studies.parlay_picks explore    # stops before the holdout
    python -m lab.studies.parlay_picks            # explore, then the holdout for the settings explore chose
    python -m lab.studies.parlay_picks after      # checks made after the first run (not part of the test)
    python -m lab.studies.parlay_picks fake       # debugging: results replaced by coin flips at the fair chance

RULES, written 2026-12-23 before any return was computed (the registration is "Moneyline parlays" in lab/IDEAS.md).

Games. Closing moneylines from parlay_data.games(): ESPN's consensus 2018-2023, DraftKings 2026-27. Dropped for every rule, on facts known
before tip: games whose closing spread the log flags (`lab/lines.py`), games where the moneyline and the spread (3+ points) name different
favorites, and games where another provider's fair chance is 10+ points from the consensus (one of them is on the wrong team).
An opener must also not be flagged, agree with its own spread the same way, and be a pair adding to 100% to 115%.
Explore 2018-2021, holdout 2022, 2023, 2026, 2027. Rule 4 needs openers: explore 2026, holdout 2027.

Projection. The desk's edge model (`quant/model/edge.py`), refit for each season on earlier seasons only (2016 on), with that morning's ratings,
in raw points (no same-day scaling). Starts 14 days into a season. Its form was designed on 2017-2023 and 2026 results, so 2022-23 is not fully
unseen for rules 1 and 2. Win chance: a logistic curve on the margin m and m x |m|, no constant, fit on the walk-forward projections of earlier seasons
(2017 to the season before). Rules 1, 2 and 4 skip NIT/CBI/CIT games, spreads past 20 and gaps past 8 points, as the desk does.
Openers get the projection as it stood the evening before.

1. MODEL WORTH. Either side, any price, when our win chance x decimal odds - 1 is at least 0%, 2% or 5% (three settings). Entry: the close.
2. FAVORITES WE LIKE MORE. Closing price -150 to -500, and our margin for the favorite beats the closing spread by at least 2, 3 or 4 points
   (three settings). Entry: the close.
3. SHOPPING. Either side, any price, when the other providers' average fair closing chance (teamrankings, numberfire; cut taken out by the power method)
   x the consensus decimal odds - 1 is at least 2%, 3% or 5% (three settings). Entry: the consensus close. DraftKings seasons carry no second
   provider, so this rule can be a lead at best, never a pass.
4. EXPECTED TO SHORTEN. DraftKings' opening moneyline. A ridge regression (predicted_move.ridge, same strength, 400 games before the first bet) is refit
   for each day on games finished at least two days before it. Target: the change in the home side's fair chance from open to close, as a z-score. Inputs: the efficiency gap
   to the opening spread, the edge model's own part, both again from January on, the opening spread, the opening fair chance (z-score). Settings:
   our side's chance is expected to rise by at least 1 point; by at least 2 points; or its expected closing chance x opening odds - 1 is above 0.
   Entry: the open. Also valued at a price halfway (in chance) from open to close, since openers go fast.
5. SITUATIONS. Entry: the close. Each is one setting of this rule:
   a. Conference home favorites, January on, -150 to -500, not neutral. Why: league road trips are hard and the crowd judges teams by rank.
   b. November home favorites -1000 or shorter, not neutral, not conference (bought games). Why: the visitor is paid to lose, and buyers of
      longshots pay most of the cut.
   c. Favorites -200 to -1000 that lost their last game outright when the closing spread favored them. Why: people overreact to the last upset.
   d. Favorites -200 to -1000 on neutral floors from March 1. Why: in tournaments the public buys underdog moneylines.

Choosing. The setting with the best real single-leg return on explore among those with 300+ legs (if none has 300, the one with the most legs).
Rule 4 is chosen on worth at the close instead: it has one explore season, and worth is many times steadier than results. The chosen setting is looked at once.
Openers of rules 1, 2 and 5 (2026-27, same setting, evening-before projection, the opening spread for the gap) are shown beside the close version, not instead of it.

Shown for each: legs, days, hit rate against the fair closing chance (power method), real single-leg return, worth at the close for opener entries,
tickets of 2, 3, 4 and 6 legs (parlay_kit.stack). 95% ranges resample whole days. Wide ranges are for 8 looks (5 rules + 3 opener versions): 99.375%.
PASS: holdout single-leg return above zero over its whole wide range, and above zero on average at DraftKings alone. Under 300 holdout legs is noise.
PRICE BAND IN DISGUISE: the rule's return minus the return of every leg at the same prices (same 12 bands, same book, same seasons, weighted as the
rule's legs are), whole days resampled. If that range includes zero, the rule has shown nothing beyond its prices.
Expected: all five fail.
"""
import json
import math
import multiprocessing
import pickle
import random
import sys
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
from statistics import NormalDist

import numpy as np

from lab import lines
from lab.studies import parlay_data as D, parlay_kit as K
from quant import config as C
from quant.betting import markets
from quant.data import gamelog

OUT = Path(__file__).resolve().parents[1] / "out" / "parlay_picks"
N = NormalDist()
DK, HOLD = (2026, 2027), K.HOLDOUT
TICKETS = (1, 2, 3, 4, 6)
LOOKS, MIN_LEGS, REPS = 8, 300, 10000
WIDE = 100 * 0.05 / LOOKS / 2
MODEL_SEASONS = (2017, 2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025, 2026, 2027)


# --- the model, walk-forward --------------------------------------------------------------------

def _two(module) -> None:
    pool = multiprocessing.Pool
    module.Pool = lambda n=None: pool(2)  # the machine is shared


def _fit(season: int):
    from lab.studies import model_edge as ME
    train = [g for g in _FRAME if g["season"] < season]
    return season, ME.fit_predict(train, [g for g in _FRAME if g["season"] == season][:1])["_edge_params"]


def projections() -> dict[str, dict]:
    """{"morning"|"evening": {game_id: {m, base, skip}}}; evening = as known when the opener posted (2026-27 only)."""
    f = OUT / "proj.pkl"
    if f.exists() and all(f.stat().st_mtime >= gamelog.path(s).stat().st_mtime for s in MODEL_SEASONS):
        return pickle.loads(f.read_bytes())
    global _FRAME
    from lab.studies import honest_opener as HO, model_daily, model_edge as ME
    _two(model_daily), _two(ME)
    _FRAME = ME.frame()
    with multiprocessing.Pool(2) as pool:
        params = dict(pool.map(_fit, MODEL_SEASONS, chunksize=1))
    out = {}
    for name, rows in (("morning", _FRAME), ("evening", HO.lagged_frame(_FRAME, list(DK)))):
        out[name] = {g["game_id"]: {"season": g["season"], "m": float(ME.edge_project(g, params[g["season"]])[0]), "base": float(ME.base(g)[0]),
                                    "skip": bool(g["post_live"]), "home_won": g["margin"] > 0} for g in rows if g["season"] in params}
    OUT.mkdir(parents=True, exist_ok=True)
    f.write_bytes(pickle.dumps(out))
    return out


def feats(m):
    m = np.asarray(m, float) / 10
    return np.stack([m, m * np.abs(m)], -1)


def curves(proj: dict) -> dict[int, np.ndarray]:
    """{season: win-chance curve}, fit on the walk-forward projections of seasons before it."""
    out = {}
    for s in MODEL_SEASONS[1:]:
        R = [p for p in proj.values() if p["season"] < s]
        X, y, b = feats([p["m"] for p in R]), np.array([p["home_won"] for p in R], float), np.zeros(2)
        for _ in range(25):
            q = 1 / (1 + np.exp(-X @ b))
            b = b + np.linalg.solve((X * (q * (1 - q))[:, None]).T @ X, X.T @ (y - q))
        out[s] = b
    return out


# --- the games ----------------------------------------------------------------------------------

def agree(spread, pair) -> bool:
    """The spread and the moneyline name the same favorite (any answer is fine inside 3 points)."""
    return spread is None or abs(spread) < 3 or (spread < 0) == (markets.implied(pair["home"]) > markets.implied(pair["away"]))


def games(fake: bool = False) -> list[dict]:
    logged, other = D.games(), json.loads(D.CACHE.read_text())
    proj = projections()
    curve, last, hist, out, dropped = curves(proj["morning"]), {}, defaultdict(list), [], 0
    for s in K.EXPLORE + HOLD:       # what each team did last, from the whole log
        for r in gamelog.load(s):
            for me, sign in (("home", 1), ("away", -1)):
                fav = r["close_spread"] is not None and lines.close_ok(r) and sign * r["close_spread"] < 0
                hist[(s, r[me])].append((r["date"], fav and sign * (r["h_pts"] - r["a_pts"]) < 0))
    for (s, t), v in hist.items():
        v.sort()
        for (_, upset), (d, _) in zip(v, v[1:]):
            last[(s, t, d)] = upset
    rng = random.Random(3)
    for g in logged:
        if g["season"] not in K.EXPLORE + HOLD:
            continue
        c = g["close"]
        g["p"] = {"home": K.fair(c["home"], c["away"]), "away": K.fair(c["away"], c["home"])}
        a = markets.implied(c["home"]) / (markets.implied(c["home"]) + markets.implied(c["away"]))
        g["even"] = {"home": a, "away": 1 - a}
        o = [K.fair(v[2], v[3]) for b, v in other[g["game_id"]].items() if b != g["book_ml"] and v[2] and v[3]
             and 1 <= markets.implied(v[2]) + markets.implied(v[3]) <= 1.15]
        g["other"] = sum(o) / len(o) if o else None
        if not lines.close_ok(g) or not agree(g["close_spread"], c) or any(abs(x - g["p"]["home"]) >= .10 for x in o):
            dropped += 1
            continue
        if g["open"] and not (lines.open_ok(g) and agree(g["open_spread"], g["open"])
                              and 1 <= markets.implied(g["open"]["home"]) + markets.implied(g["open"]["away"]) <= 1.15):
            g["open"] = None
        if g["open"]:
            g["p0"] = K.fair(g["open"]["home"], g["open"]["away"])
        for when, name in (("close", "morning"), ("open", "evening")):
            q = proj[name].get(g["game_id"])
            if q:
                q["win"] = float(1 / (1 + np.exp(-feats(q["m"]) @ curve[g["season"]])))
            g[name] = q
        g["upset"] = {x: last.get((g["season"], g[x], g["date"]), False) for x in ("home", "away")}
        if fake:
            g["won"] = "home" if rng.random() < g["p"]["home"] else "away"
        out.append(g)
    print(f"{len(out)} games kept, {dropped} dropped by the line checks; openers on {sum(bool(g['open']) for g in out)}")
    return out


# --- the rules: each returns the side(s) of one game it bets --------------------------------------

def _model(g: dict, when: str):
    """(projection, spread) if the desk's guards allow a model bet."""
    q, sp = g["morning" if when == "close" else "evening"], g[f"{when}_spread"]
    ok = q and sp is not None and not q["skip"] and abs(sp) <= C.MAX_ABS_SPREAD and abs(q["m"] + sp) <= C.MAX_RAW_EDGE["spread"]
    return (q, sp) if ok else (None, None)


def worth_rule(cut):
    def f(g, when):
        q, _ = _model(g, when)
        return q and next((s for s, p in (("home", q["win"]), ("away", 1 - q["win"])) if p * K.decimal(g[when][s]) - 1 >= cut), None)
    return f


def liked(points):
    def f(g, when):
        q, sp = _model(g, when)
        s = "home" if g[when]["home"] < g[when]["away"] else "away"
        return s if q and -500 <= g[when][s] <= -150 and (1 if s == "home" else -1) * (q["m"] + sp) >= points else None
    return f


def shop(cut):
    def f(g, when):
        o = g["other"]
        if o is None or g["season"] in DK:
            return None
        return next((s for s, p in (("home", o), ("away", 1 - o)) if p * K.decimal(g[when][s]) - 1 >= cut), None)
    return f


def shorten(kind, cut):
    def f(g, when):
        if g.get("p1hat") is None:
            return None
        for s, p, p0 in (("home", g["p1hat"], g["p0"]), ("away", 1 - g["p1hat"], 1 - g["p0"])):
            if (p - p0 if kind == "chance" else p * K.decimal(g["open"][s]) - 1) >= cut:
                return s
    return f


def spot(name):
    def f(g, when):
        s = "home" if g[when]["home"] < g[when]["away"] else "away"
        x, mon = g[when][s], int(g["date"][5:7])
        ok = {"conference home favorite": s == "home" and g["conf_game"] and not g["neutral"] and mon <= 6 and -500 <= x <= -150,
              "bought game": s == "home" and not g["conf_game"] and not g["neutral"] and mon == 11 and x <= -1000,
              "favorite after an upset": g["upset"][s] and -1000 <= x <= -200,
              "March neutral favorite": g["neutral"] and mon in (3, 4) and -1000 <= x <= -200}[name]
        return s if ok else None
    return f


RULES = (
    ("1 model worth", "close", {f"worth {c:.0%}+": worth_rule(c) for c in (0, .02, .05)}),
    ("2 favorites we like more", "close", {f"{p}+ points": liked(p) for p in (2, 3, 4)}),
    ("3 shopping", "close", {f"worth {c:.0%}+": shop(c) for c in (.02, .03, .05)}),
    ("4 expected to shorten", "open", {"chance up 1+ point": shorten("chance", .01), "chance up 2+ points": shorten("chance", .02),
                                       "worth above 0": shorten("worth", 1e-9)}),
    ("5 situations", "close", {n: spot(n) for n in ("conference home favorite", "bought game", "favorite after an upset", "March neutral favorite")}),
)


def predict_close(G: list[dict]) -> None:
    """Rule 4: sets g["p1hat"], the home side's expected fair closing chance, on DraftKings games past the burn-in."""
    from lab.studies.predicted_move import BURN, ridge
    days, X, y, hat, move = defaultdict(list), [], [], [], []
    z = lambda p: N.inv_cdf(min(.999, max(.001, p)))  # noqa: E731
    for g in G:
        q, sp = _model(g, "open") if g["open"] else (None, None)
        if q:
            late = float(int(g["date"][5:7]) <= 6)
            a, b = q["base"] + sp, q["m"] - q["base"]
            days[g["date"]].append((g, np.array([a, b, late * a, late * b, sp, z(g["p0"])]), z(g["p"]["home"]) - z(g["p0"])))
    past, i = sorted(days), 0
    for d in past:
        while past[i] < (date.fromisoformat(d) - timedelta(days=1)).isoformat():
            for _, x, m in days[past[i]]:
                X.append(x), y.append(m)
            i += 1
        if len(y) >= BURN:
            f, _ = ridge(np.array(X), np.array(y))
            for g, x, m in days[d]:
                g["p1hat"] = N.cdf(z(g["p0"]) + f(x))
                if g["season"] == 2026:
                    hat.append(f(x)), move.append(m)
    print(f"rule 4: predicted against real move of the opening chance in 2026, correlation {np.corrcoef(hat, move)[0, 1]:+.2f} on {len(hat)} games")


# --- scoring --------------------------------------------------------------------------------------

def leg(g: dict, s: str, when: str) -> dict:
    x, won = g[when][s], g["won"] == s
    half = (markets.implied(g["open"][s]) + markets.implied(g["close"][s])) / 2 if g["open"] else None
    return {"date": g["date"], "season": g["season"], "game_id": g["game_id"], "side": s, "price": x, "won": won, "p": g["p"][s], "band": K.band(max(x, -99999)),
            "book": "DK" if g["season"] in DK else "consensus", "real": K.decimal(x) * won - 1, "worth": g["p"][s] * K.decimal(x) - 1,
            "worth_even": g["even"][s] * K.decimal(x) - 1, "worth_half": g["p"][s] / half - 1 if half else None}


def pick(G, f, when, seasons) -> list[dict]:
    return [leg(g, s, when) for g in G if g["season"] in seasons and g[when] and (s := f(g, when))]


def everything(G, when, seasons) -> list[dict]:
    return [leg(g, s, when) for g in G if g["season"] in seasons and g[when] for s in ("home", "away")]


def span(num: np.ndarray, den: np.ndarray, seed: int = 7) -> tuple:
    """Ratio of sums over days: (value, 95% low, high, wide low, high)."""
    if len(num) < 2:
        return (float("nan"),) * 5
    s = []
    rng = np.random.default_rng(seed)
    for _ in range(10):
        i = rng.integers(0, len(num), (REPS // 10, len(num)))
        s.append(num[i].sum(1) / np.maximum(den[i].sum(1), 1e-9))
    q = np.percentile(np.concatenate(s), [2.5, 97.5, WIDE, 100 - WIDE])
    return (num.sum() / den.sum(), *map(float, q))


def mean(rows, f) -> tuple:
    d = [(sum(map(f, x)), len(x)) for x in K.by_day(rows)]
    return span(*np.array(d, float).T) if d else (float("nan"),) * 5


def same_prices(rows, pool) -> tuple:
    """The rule's return minus every leg's at the same prices (band x book), whole days resampled together."""
    cells = sorted({(r["book"], r["band"]) for r in rows})
    days = {d: i for i, d in enumerate(sorted({r["date"] for r in pool}))}
    a = np.zeros((len(days), len(cells), 4))  # rule: sum, n; pool: sum, n
    ix = {c: i for i, c in enumerate(cells)}
    for k, R in ((0, rows), (2, pool)):
        for r in R:
            j = ix.get((r["book"], r["band"]))
            if j is not None:
                a[days[r["date"]], j, k:k + 2] += (r["real"], 1)
    def diff(t):
        base = np.where(t[..., 3] > 0, t[..., 2] / np.maximum(t[..., 3], 1), 0)
        return (t[..., 0].sum(-1) - (base * t[..., 1]).sum(-1)) / np.maximum(t[..., 1].sum(-1), 1), (base * t[..., 1]).sum(-1) / np.maximum(t[..., 1].sum(-1), 1)
    rng, out = np.random.default_rng(7), []
    for _ in range(REPS // 2):
        w = np.bincount(rng.integers(0, len(days), len(days)), minlength=len(days))
        out.append(diff(np.tensordot(w, a, 1))[0])
    v, base = diff(a.sum(0))
    q = np.percentile(out, [2.5, 97.5, WIDE, 100 - WIDE])
    return (float(v), *map(float, q)), float(base)


def pct(t, wide=False) -> str:
    return "n/a" if math.isnan(t[0]) else f"{t[0]:+.1%} [{t[1]:+.1%}, {t[2]:+.1%}]" + (f" wide [{t[3]:+.1%}, {t[4]:+.1%}]" if wide else "")


def tickets(rows) -> None:
    for n in TICKETS:
        s = K.stack(rows, n)
        e = K.stack(rows, n, value=lambda r: r["p"] * K.decimal(r["price"]))
        if len(s) < 2:
            print(f"      {n} legs: too few days")
            continue
        v, w = np.array(s, float).T
        x, _ = np.array(e, float).T
        print(f"      {n} leg{'s' if n > 1 else ' '}: {len(s):>4} days {int(w.sum()):>5} tickets   real {pct(span(v * w, w), True):<62} at the fair chance {(x * w).sum() / w.sum():+.1%}")


def show(label, rows, pool=None) -> tuple:
    r = mean(rows, lambda r: r["real"])
    print(f"  {label}: {len(rows)} legs, {len({x['date'] for x in rows})} days, median price {int(np.median([x['price'] for x in rows])) if rows else '-'}")
    if len(rows) < 2:
        return r
    print(f"      won {np.mean([x['won'] for x in rows]):.1%}, fair chance {np.mean([x['p'] for x in rows]):.1%}, difference {pct(mean(rows, lambda r: r['won'] - r['p']))}")
    print(f"      single legs, real {pct(r, True)}")
    print(f"      worth at the close {pct(mean(rows, lambda r: r['worth']), True)}; cut split evenly {pct(mean(rows, lambda r: r['worth_even']))}")
    if pool:
        d, base = same_prices(rows, pool)
        print(f"      every leg at the same prices {base:+.1%}; the rule minus that {pct(d, True)}")
    return r


def after(G) -> None:
    """Made after the first run, to size up the two best-looking rules. Nothing here can turn a fail into a pass."""
    kept = {"4 expected to shorten": "chance up 2+ points", "5 situations": "March neutral favorite", "2 favorites we like more": "2+ points"}
    f = {n: s[kept[n]] for n, _, s in RULES if n in kept}
    print("\nMADE AFTER THE FIRST RUN\nRule 4: worth at the close if you get the price some way from the open to the close (chance, cut included)")
    by = {g["game_id"]: g for g in G}
    for season in ((2026,), (2027,), DK):
        R = pick(G, f["4 expected to shorten"], "open", season)
        def late(share):
            def w(r):
                g, s = by[r["game_id"]], r["side"]
                q = (1 - share) * markets.implied(g["open"][s]) + share * markets.implied(g["close"][s])
                return r["p"] / q - 1
            return w
        print(f"  {season}: {len(R)} legs  " + "  ".join(f"{x:.0%} {pct(mean(R, late(x)))}" for x in (0, .1, .25, .5, 1)))
        spreads = [(r, markets.value_at_close("spread", r["side"], (1 if r["side"] == "home" else -1) * g["open_spread"], int(g[f"open_{r['side']}_price"] or -110),
                                              (1 if r["side"] == "home" else -1) * g["close_spread"], g[f"close_{r['side']}_price"]))
                   for r in R if (g := by[r["game_id"]])["close_spread"] is not None]
        v = {r["game_id"]: x for r, x in spreads}
        same = [r for r, _ in spreads]
        print(f"      the same sides, same games ({len(same)}): opening moneyline {pct(mean(same, lambda r: r['worth']))}, opening spread {pct(mean(same, lambda r: v[r['game_id']]))}")
        print(f"      real return {pct(mean(R, lambda r: r['real']))}; won minus fair {pct(mean(R, lambda r: r['won'] - r['p']))}; shortened {np.mean([by[r['game_id']]['p'][r['side']] > (by[r['game_id']]['p0'] if r['side'] == 'home' else 1 - by[r['game_id']]['p0']) for r in R]):.0%}")
    for n, when in (("5 situations", "close"), ("2 favorites we like more", "close")):
        R = pick(G, f[n], when, HOLD)
        p, w = np.array([r["p"] for r in R]), np.array([K.decimal(r["price"]) for r in R])
        sims = ((np.random.default_rng(1).random((20000, len(R))) < p) * w).mean(1) - 1
        got = np.mean([r["real"] for r in R])
        print(f"{n}, {kept[n]}: holdout {got:+.1%}. If every price were fair, coin flips do this well {np.mean(sims >= got):.1%} of the time, and show a profit {np.mean(sims > 0):.1%}")
    R = pick(G, f["5 situations"], "close", K.EXPLORE + HOLD)
    print("March neutral favorites, every season: " + ", ".join(f"{s} {len(x)} legs {np.mean([r['real'] for r in x]):+.1%}" for s in K.EXPLORE + HOLD if (x := [r for r in R if r["season"] == s])))
    print(f"   all {len(R)}: {pct(mean(R, lambda r: r['real']))}, DraftKings' cut there {-np.mean([r['worth'] for r in R if r['book'] == 'DK']):.1%}")


def main() -> None:
    mode = (sys.argv[1:] or [""])[0]
    G = games(fake=mode == "fake")
    predict_close(G)
    if mode == "after":
        return after(G)
    chosen = {}
    print("\nEXPLORE")
    for name, when, settings in RULES:
        seasons = (2026,) if when == "open" else K.EXPLORE
        print(f" {name} ({seasons[0]}-{seasons[-1]}, entry: the {when})")
        got = {}
        for k, f in settings.items():
            rows = pick(G, f, when, seasons)
            show(k, rows)
            got[k] = (len(rows), np.mean([r["worth" if when == "open" else "real"] for r in rows]) if rows else -9)
        ok = {k: v for k, v in got.items() if v[0] >= MIN_LEGS}
        chosen[name] = max(ok, key=lambda k: ok[k][1]) if ok else max(got, key=lambda k: got[k][0])
        print(f"   kept: {chosen[name]}")
        rows = pick(G, settings[chosen[name]], when, seasons)
        d, base = same_prices(rows, everything(G, when, seasons))
        print(f"      every leg at the same prices {base:+.1%}; the rule minus that {pct(d)}")
        tickets(rows)
    if mode == "explore":
        return
    print("\nHOLDOUT, one look")
    for name, when, settings in RULES:
        f, seasons = settings[chosen[name]], (2027,) if when == "open" else HOLD
        rows = pick(G, f, when, seasons)
        print(f"\n {name}: {chosen[name]} (entry: the {when})")
        r = show("holdout", rows, everything(G, when, seasons))
        tickets(rows)
        for s in seasons:
            x = [y for y in rows if y["season"] == s]
            print(f"      {s}: {len(x)} legs, real {pct(mean(x, lambda r: r['real']))}")
        dk = [y for y in rows if y["book"] == "DK"]
        if len(dk) > 1:
            print(f"      DraftKings alone: {len(dk)} legs, real {pct(mean(dk, lambda r: r['real']))}")
        good = len(rows) >= MIN_LEGS and r[3] > 0 and len(dk) > 1 and np.mean([y["real"] for y in dk]) > 0
        print(f"      {'PASS' if good else 'FAIL'}{'' if len(rows) >= MIN_LEGS else ' (under 300 legs: noise)'}")
        if when == "open":
            print(f"      worth halfway to the close {pct(mean(rows, lambda r: r['worth_half']))}")
        elif not name.startswith("3"):
            rows = pick(G, f, "open", DK)
            show("the same at DraftKings' open, 2026-27", rows, everything(G, "open", DK))
            print(f"      worth halfway to the close {pct(mean(rows, lambda r: r['worth_half']))}")
            tickets(rows)


if __name__ == "__main__":
    main()
