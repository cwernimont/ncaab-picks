"""Do the opener rules still win with only what was known when the opener posted?

DraftKings posts a game's opener the evening before (about 5 PM to midnight ET) and moves half of
them within one to three hours. The replay, and the shadow book until 2026-12-22, bet that opener
with the *next morning's* ratings, team context and slate calibration, which include the previous
evening's games and the whole slate's lines. Nobody could have placed those bets (issue #30).

This study replays the opener rules four ways. The model's coefficients are the same
walk-forward fit throughout; only the information date changes.

  morning        what the replay did: ratings/context through yesterday, scale fit to all openers
  evening        ratings, factors and team context through the day before yesterday (the evening
                 before the game, tonight's games not in yet); scale fit to the slate's openers
  evening-prev   the same, scaled with the previous slate's scale (known before any opener posts)
  evening-raw    the same, unscaled

and splits every rule by whether a team in the game played the evening the opener posted.

    python -m lab.studies.honest_opener
"""
import pickle
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

from lab.studies import shadow_replay as SR
from quant import config as C
from quant.betting import markets, shadow
from quant.data import gamelog
from quant.model.core import calibrate

OUT = Path(__file__).resolve().parents[1] / "out" / "honest"
VARIANTS = ("morning", "evening", "evening-prev", "evening-raw")


def eve(day: str) -> str:
    return (date.fromisoformat(day) - timedelta(days=1)).isoformat()


def lagged_frame(rows: list[dict], seasons) -> list[dict]:
    """model_edge.frame rows of `seasons` with ratings and factors as they stood the morning
    before game day. A day with no games the evening before is unchanged."""
    from lab.studies import model_daily, model_edge as ME
    rated, facs = model_daily.many(seasons), ME.all_factors(seasons)
    out = []
    for g in rows:
        if g["season"] not in seasons:
            continue
        d, R, F = eve(g["date"]), rated[g["season"]], facs[g["season"]]
        if d not in R or d not in F["days"]:
            out.append(g)
            continue
        h, a, day = R[d].get(g["home"]), R[d].get(g["away"]), F["days"][d]
        if not h or not a:
            continue
        n = len(R[d])
        g = {**g, "h_o": h[0], "h_d": h[1], "h_t": h[2], "a_o": a[0], "a_d": a[1], "a_t": a[2],
             "lg_eff": sum(v[0] for v in R[d].values()) / n, "lg_tempo": sum(v[2] for v in R[d].values()) / n,
             "lgf": day["lg"]}
        for side, i in (("h", F["teams"][g["home"]]), ("a", F["teams"][g["away"]])):
            for f in ME.FACTORS:
                g[f"{side}_o_{f}"], g[f"{side}_d_{f}"] = float(day["o"][f][i]), float(day["d"][f][i])
            g[f"{side}_fg"] = float(day["g"][i])
            for k in ("tpa_d_pp", "tpa_o_pp"):
                g[f"{side}_{k}"] = float(day[k][i])
            g[f"{side}_raw_d_tp"], g[f"{side}_raw_o_tp"] = float(day["raw_d_tp"][i]), float(day["raw_o_tp"][i])
        out.append(g)
    return out


def projections(seasons=SR.SEASONS) -> dict[str, dict[str, dict]]:
    """{"morning"|"evening": {game_id: {"edge": (m, t), "base": (m, t)}}}, fit on earlier seasons only."""
    OUT.mkdir(parents=True, exist_ok=True)
    f = OUT / "proj.pkl"
    if f.exists() and all(f.stat().st_mtime >= gamelog.path(s).stat().st_mtime for s in seasons):
        return pickle.loads(f.read_bytes())
    from lab.studies import model_edge as ME
    rows = ME.frame()
    late = lagged_frame(rows, list(seasons))
    out = {"morning": {}, "evening": {}}
    for s in seasons:
        params = ME.fit_predict([g for g in rows if g["season"] < s], [g for g in rows if g["season"] == s][:1])["_edge_params"]
        for name, src in (("morning", rows), ("evening", late)):
            for g in src:
                if g["season"] == s:
                    out[name][g["game_id"]] = {"edge": tuple(map(float, ME.edge_project(g, params))),
                                               "base": tuple(map(float, ME.base(g)))}
    f.write_bytes(pickle.dumps(out))
    return out


def scales(everything, proj, model) -> dict[str, dict]:
    """{date: scale fit to that slate's openers}."""
    by = defaultdict(list)
    for g in everything:
        if g["game_id"] in proj:
            by[g["date"]].append(g)
    return {d: calibrate([(proj[g["game_id"]][model][0], -g["open_spread"]) for g in gs if g["open_spread"] is not None],
                         [(proj[g["game_id"]][model][1], g["open_total"]) for g in gs if g["open_total"] is not None])
            for d, gs in sorted(by.items())}


def views(variant: str, seasons=SR.SEASONS):
    """(game, shadow view at DraftKings' opener) for every replay game, as `variant` sees it."""
    from lab.studies.strategy_replay import load
    from quant.model import edge
    proj = projections(seasons)["morning" if variant == "morning" else "evening"]
    everything = load(seasons, clean=False)
    cal = {m: scales(everything, proj, m) for m in ("edge", "base")}
    one = {"spread_scale": 1.0, "total_scale": 1.0}

    def scale(model, day):
        if variant == "evening-raw":
            return one
        if variant == "evening-prev":
            prev = [d for d in cal[model] if d < day and (date.fromisoformat(day) - date.fromisoformat(d)).days < 30
                    and cal[model][d]["n_spread"] >= C.CALIBRATE_MIN_GAMES]
            return cal[model][prev[-1]] if prev else one
        return cal[model][day]
    rows = defaultdict(list)
    for g in SR.rows(seasons):
        rows[(g["season"], g["date"])].append(g)
    for season in seasons:
        log = sorted(gamelog.load(season), key=lambda r: (r["date"], r["game_id"]))
        conf = {r["game_id"]: (C.D1_CONFERENCES.get(r["home_conf"], ""), C.D1_CONFERENCES.get(r["away_conf"], "")) for r in log}
        played = defaultdict(set)
        for r in log:
            played[r["date"]] |= {r["home"], r["away"]}
        T, i = shadow.Teams(), 0
        for day in sorted({r["date"] for r in log}):
            cut = day if variant == "morning" else eve(day)
            while i < len(log) and log[i]["date"] < cut:
                T.add(log[i])
                i += 1
            minor = edge.minor_post_teams(log[:i], season, day) if edge.is_late(day) else set()
            ks = {}
            for g in rows.get((season, day), []):
                p = proj.get(g["game_id"])
                if not ks:
                    ks = {m: scale(m, day) for m in ("edge", "base")} if any(x["game_id"] in proj for x in rows[(season, day)]) else {}
                line = SR._line(g, "open")
                get = lambda m, j, k: None if p is None else p[m][j] * ks[m][k]  # noqa: E731
                hc, ac = conf[g["game_id"]]
                v = shadow.view(day=day, game_id=g["game_id"], home=g["home"], away=g["away"], neutral=g["neutral"],
                                entry=line, opened=line, m=get("edge", 0, "spread_scale"), t=get("edge", 1, "total_scale"),
                                h=T.context(g["home"]), a=T.context(g["away"]), h_conf=hc, a_conf=ac,
                                minor_post=edge.minor_postseason(season, day, g["home"], g["away"], g["neutral"], minor))
                v["m_eff"], v["t_eff"] = get("base", 0, "spread_scale"), get("base", 1, "total_scale")
                v["eve_game"] = bool({g["home"], g["away"]} & played[eve(day)])
                yield g, v


def grade(g: dict, v: dict, rule) -> dict | None:
    side = shadow.fire(rule, v)
    if side is None:
        return None
    line = shadow.side_line(v["line"], rule.market, side)
    price = shadow.side_price(v["line"], side) or C.DEFAULT_PRICE
    res = markets.grade(rule.market, side, line, g["h_pts"], g["a_pts"])
    close = shadow.side_line(SR._line(g, "close"), rule.market, side)
    clv = None if close is None else close - line if side == "over" else line - close
    return {"rule": rule.id, "season": g["season"], "date": g["date"], "game_id": g["game_id"], "market": rule.market,
            "side": side, "line": line, "price": price, "result": res, "clv": clv,
            "worth": None if close is None else markets.value_at_close(rule.market, side, line, price, close, shadow.side_price(SR._line(g, "close"), side)), "eve_game": v["eve_game"],
            "profit": markets.payout(price) if res == "W" else -1.0 if res == "L" else 0.0}


def rules():
    return [r for r in shadow.RULES if r.entry == "open"]


def open_bets(rules, seasons=SR.SEASONS, projection: str = "edge", minor: bool = True) -> list[dict]:
    """The replay's bets for the open rules (shadow_replay.replay): `evening` information.
    projection "base" bets the efficiency model's numbers; `minor` as in replay."""
    out = []
    for g, v in views("evening", seasons):
        if projection == "base":
            v["m"], v["t"] = v["m_eff"], v["t_eff"]
        mp = v["minor_post"]
        v["minor_post"] = mp and minor
        out += [{**b, "move": 0.0, "minor_post": mp} for b in (grade(g, v, r) for r in rules) if b]
    return out


def main() -> None:
    R = rules()
    bets = {}
    for variant in VARIANTS:
        b = defaultdict(list)
        for g, v in views(variant):
            for r in R:
                x = grade(g, v, r)
                if x:
                    b[r.id].append(x)
        bets[variant] = b
    cell = lambda bs: SR._cell(shadow.stats(bs))  # noqa: E731
    print(f"{'rule':<26}{'info':<14}{'2026':>26} {'2027':>26} {'both':>26}  CLV 95%")
    for r in R:
        for variant in VARIANTS:
            bs = bets[variant][r.id]
            s = shadow.stats(bs)
            print(f"{r.id:<26}{variant:<14}{cell([b for b in bs if b['season'] == 2026])} "
                  f"{cell([b for b in bs if b['season'] == 2027])} {cell(bs)}  [{s['clv_lo']}, {s['clv_hi']}]")
    print("\nevening information, split by whether either team played the evening the opener posted:")
    for r in R:
        bs = bets["evening"][r.id]
        print(f"  {r.id:<26} played {cell([b for b in bs if b['eve_game']])}   idle {cell([b for b in bs if not b['eve_game']])}")
    print("\nluck rules at other cuts (1.5 was set before the first look), evening information, win rate 95%:")
    probes = [shadow.Rule(f"luck-{m}-gap{g}-part{c}", "", m, "open", shadow._edge_luck(m, g, c), "", "2026")
              for m, g in (("spread", 3), ("total", 4)) for c in (0.5, 1.0, 1.5, 2.0, 2.5)]
    by = defaultdict(list)
    for g, v in views("evening"):
        for r in probes:
            x = grade(g, v, r)
            if x:
                by[r.id].append(x)
    for r in probes:
        s = shadow.stats(by[r.id])
        h = 1.96 * (s["win"] * (1 - s["win"]) / (s["w"] + s["l"])) ** 0.5
        print(f"  {r.id:<26} {cell([b for b in by[r.id] if b['season'] == 2026])} {cell([b for b in by[r.id] if b['season'] == 2027])} "
              f"{cell(by[r.id])}  win [{s['win'] - h:.1%}, {s['win'] + h:.1%}]")
    print("\na card a person can place (evening information, at most MAX_PLAYS_PER_DAY a day, in this priority):")
    luck = ["edge-luck-total-open", "edge-luck-spread-open"]
    for label, ids in (("two luck rules", luck), ("luck, then the six", luck + SR.OPENER_SIX), ("the six, edge rules first", SR.OPENER_SIX)):
        pf = SR.capped(SR.portfolio([b for r in ids for b in bets["evening"][r]], ids), ids, C.MAX_PLAYS_PER_DAY)
        for season in (2026, 2027):
            print(SR.port_line(f"{label} {season}", [b for b in pf if b["season"] == season]))
        print(SR.port_line(f"{label} both", pf))

    order = SR.OPENER_SIX
    print("\nopener portfolio (one bet per game and market, conflicts skipped):")
    for variant in VARIANTS:
        allb = [b for r in order for b in bets[variant][r]]
        print(SR.port_line(variant, SR.portfolio(allb, order)))


if __name__ == "__main__":
    main()
