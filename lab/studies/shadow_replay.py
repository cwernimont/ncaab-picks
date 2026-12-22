"""Replay every shadow-book rule (quant/betting/shadow.py) over every season its line exists in.

Rules that bet the opener or the morning line: 2026 and 2027 to date (no older openers). Rules
that bet the close also get HISTORY, the 2015-2023 consensus closes (no prices: graded at -110;
lab/findings/2026-12-22-history-gate.md). A rule that needs a price or the model fires only in
2026-2027.

Same code path as the live book: shadow.Teams builds each team's context from earlier
games only, shadow.view / shadow.fire decide the bet, quant.betting.markets grades it at
DraftKings' real price. Lines are strategy_replay's cleaned rows (each line the game log
flags is blanked, lab/lines.py). Replay entry points: open = DraftKings' open, with only what
was known the evening before (ratings, context: lab/studies/honest_opener.py); pregame and close
= the close (the game log has no pregame line), so a pregame rule's replay CLV is 0.
`first` (the line on the board at our 10:07 ET run) has no history before
2026-12-18, so it is modelled: the line FIRST_SHARE of the way from the open to the
close, rounded to the half point, at the open's or close's price when it equals one of
them and -110 otherwise (lab/findings/2026-12-19-edge-rules.md, section 3).

The model: rules that use it see the live projection (`config.PROJECTION`, "edge"),
replayed walk-forward: each season's coefficients are fit by lab/studies/model_edge.py
on earlier seasons' results only (2026 on 2016-2025, 2027 on 2016-2026), never on the
season being graded. Calibrated to each slate's opening lines for open/first entries and
to the closing lines for pregame/close entries, as strategy_replay does for the base
(efficiency) model, whose numbers are kept alongside under `base`.

Holdout: a rule found on 2026 data only is judged on 2027; one found on 2015-23 is judged
on both. The #5 guard is measured at several thresholds on every rule.

    python -m lab.studies.shadow_replay            # print the table
    python -m lab.studies.shadow_replay --publish  # also write quant/betting/shadow_replay.json
    python -m lab.studies.shadow_replay timing portfolio   # entry-timing and staking sections
    python -m lab.studies.shadow_replay minor              # every rule on NIT/CBI/CIT games
"""
import hashlib
import json
import pickle
import sys
from collections import defaultdict
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path

from lab.studies.strategy_replay import load
from quant import config as C
from quant.betting import markets, shadow
from quant.data import gamelog
from quant.model.core import Projection, calibrate, scaled

SEASONS = [2026, 2027]
# Older seasons where ESPN's consensus close covers 70%+ of the game log, by market.
HISTORY = {"spread": list(range(2015, 2024)), "total": list(range(2018, 2024))}
VETO_STEPS = {"spread": (1.0, 1.5, 2.0, 3.0), "total": (1.5, 2.0, 3.0, 4.0)}
OUT = Path(__file__).resolve().parents[1] / "out" / "shadow"
# Share of the open->close move already on the board at our first look. 2026-12-18 (the one day
# with line history): 0.46 of the spread move and 0.49 of the total move by 10:07 ET, n = 32.
FIRST_SHARE = 0.5
MODEL_RULES = {"model-under-open-3", "shade-agree-spread", "shade-agree-total-open", "edge-spread-open",
               "edge-total-open", "edge-luck-spread-open", "edge-luck-total-open", "edge-spread-first", "edge-total-first"}
KEYS = (("home_spread", "spread"), ("home_price", "home_price"), ("away_price", "away_price"),
        ("total", "total"), ("over_price", "over_price"), ("under_price", "under_price"))


def _line(g: dict, when: str) -> dict:
    return {k: g[f"{when}_{k2}"] for k, k2 in KEYS}


def first_line(g: dict, share: float = FIRST_SHARE, mode: str = "mid") -> dict:
    """Our modelled first look: `mid` = `share` of the way from the open to the close (half-point
    grid); `coin` = the open or the close, the close with probability `share` (fixed per game)."""
    o, c = _line(g, "open"), _line(g, "close")
    out = {}
    for k, prices in (("home_spread", ("home_price", "away_price")), ("total", ("over_price", "under_price"))):
        if o[k] is None or c[k] is None:
            src = c if o[k] is None else o
            out[k] = src[k]
            out.update({p: src[p] for p in prices})
            continue
        if mode == "coin":
            u = int(hashlib.md5(f"{g['game_id']}-{k}".encode()).hexdigest()[:8], 16) / 0xFFFFFFFF
            src = c if u < share else o
            out[k] = src[k]
            out.update({p: src[p] for p in prices})
            continue
        x = round(2 * (o[k] + share * (c[k] - o[k]))) / 2
        src = o if x == o[k] else c if x == c[k] else None
        out[k] = x
        out.update({p: (src[p] if src else None) for p in prices})
    return out


# --- the edge projection, walk-forward -------------------------------------------------------

def edge_projections(seasons=SEASONS) -> dict[str, tuple[float, float]]:
    """{game_id: (raw margin, raw total)} from the edge model fit on seasons before each one."""
    OUT.mkdir(parents=True, exist_ok=True)
    out, todo = {}, []
    for s in seasons:
        f = OUT / f"edge-wf-{s}.pkl"
        if f.exists() and f.stat().st_mtime >= gamelog.path(s).stat().st_mtime:
            out.update(pickle.loads(f.read_bytes()))
        else:
            todo.append(s)
    if todo:
        from lab.studies import model_edge  # numpy; only needed to (re)build the cache
        rows = model_edge.frame()
        for s in todo:
            train = [g for g in rows if g["season"] < s]
            test = [g for g in rows if g["season"] == s]
            pm, pt = model_edge.fit_predict(train, test)["edge"]
            proj = {g["game_id"]: (float(m), float(t)) for g, m, t in zip(test, pm, pt)}
            (OUT / f"edge-wf-{s}.pkl").write_bytes(pickle.dumps(proj))
            out.update(proj)
    return out


def add_edge(rows: list[dict], everything: list[dict], proj: dict) -> int:
    """Calibrate the edge projection to each slate (open and close lines, as strategy_replay)
    and set em_/et_ on `rows`. Returns how many rows have it."""
    slate = defaultdict(list)
    for g in everything:
        if g["game_id"] in proj:
            slate[g["date"]].append(g)
    cal = {}
    for d, gs in slate.items():
        for when in ("open", "close"):
            cal[(d, when)] = calibrate(
                [(proj[g["game_id"]][0], -g[f"{when}_spread"]) for g in gs if g[f"{when}_spread"] is not None],
                [(proj[g["game_id"]][1], g[f"{when}_total"]) for g in gs if g[f"{when}_total"] is not None])
    n = 0
    for g in rows:
        p = proj.get(g["game_id"])
        for when in ("open", "close"):
            if p is None:
                g[f"em_{when}"] = g[f"et_{when}"] = None
                continue
            k = cal[(g["date"], when)]
            c = scaled(Projection((p[1] + p[0]) / 2, (p[1] - p[0]) / 2, 0.0), k["spread_scale"], k["total_scale"])
            g[f"em_{when}"], g[f"et_{when}"] = c.margin, c.total
        n += p is not None
    return n


_CACHE: dict = {}


def rows(seasons=SEASONS) -> list[dict]:
    key = tuple(seasons)
    if key not in _CACHE:
        everything = load(seasons, clean=False)
        clean = load(seasons)
        n = add_edge(clean, everything, edge_projections(seasons))
        print(f"edge projection on {n} of {len(clean)} replay games (walk-forward)")
        _CACHE[key] = clean
    return _CACHE[key]


def rubric_days(season: int) -> dict[str, tuple[dict, dict]]:
    """{date: (profiles, rubric scores)} from lab/studies/rubric_grid's morning profiles."""
    from lab.studies.rubric_grid import day_profiles
    return {d: (p, shadow.rubric_scores(p)) for d, p in day_profiles(season).items()}


# --- the replay ---------------------------------------------------------------------------------

def history(rules=None) -> list[dict]:
    """The closing-line rules' bets on HISTORY. No projection there, so model rules stay silent."""
    out = []
    for market, seasons in HISTORY.items():
        rs = [r for r in rules or shadow.RULES if r.entry in ("pregame", "close") and r.market == market]
        out += replay(seasons, rs, projection=None) if rs else []
    return out


def replay(seasons=SEASONS, rules=None, projection: str | None = "edge", share: float = FIRST_SHARE,
           mode: str = "mid", minor: bool = True) -> list[dict]:
    """Every bet each rule makes. `minor`: honour the live minor-postseason skip (edge.minor_postseason,
    the flag a snapshot carries as proj.minor_post); False bets those games too, to measure them.
    Each bet records `minor_post` either way."""
    from quant.model import edge
    rules = rules or shadow.RULES
    from lab.studies import honest_opener  # it builds on this module
    opens = [r for r in rules if r.entry == "open"]
    bets = honest_opener.open_bets(opens, seasons, projection, minor) if opens else []
    rules = [r for r in rules if r.entry != "open"]
    if not rules:
        return bets
    by_day = defaultdict(list)
    for g in rows(seasons) if projection else load(seasons):
        by_day[g["date"]].append(g)
    mk = ("em", "et") if projection == "edge" else ("m", "t") if projection else ("no", "no")
    for season in seasons:
        log = sorted(gamelog.load(season), key=lambda r: (r["date"], r["game_id"]))
        conf = {r["game_id"]: (C.D1_CONFERENCES.get(r["home_conf"], ""), C.D1_CONFERENCES.get(r["away_conf"], ""))
                for r in log}
        rub = rubric_days(season) if any(r.id.startswith("rubric") for r in rules) else {}
        T = shadow.Teams()
        i = 0
        for day in sorted({r["date"] for r in log}):
            while i < len(log) and log[i]["date"] < day:
                T.add(log[i])
                i += 1
            prof, scores = rub.get(day, ({}, {}))
            # as annotate does: the season's games before today
            mteams = edge.minor_post_teams(log[:i], season, day) if edge.is_late(day) else set()
            for g in by_day.get(day, []):
                mp = edge.minor_postseason(season, day, g["home"], g["away"], g["neutral"], mteams)
                hc, ac = conf.get(g["game_id"], ("", ""))
                h, a = T.context(g["home"]), T.context(g["away"])
                rv = shadow.rubric_view(prof, scores, g["home"], g["away"]) if prof else None
                first = None
                for rule in rules:
                    if rule.entry == "first":
                        first = first or first_line(g, share, mode)
                        entry, when = first, "open"
                    else:
                        entry, when = _line(g, "close"), "close"
                    v = shadow.view(day=day, game_id=g["game_id"], home=g["home"], away=g["away"],
                                    neutral=g["neutral"], entry=entry, opened=_line(g, "open"),
                                    m=g.get(f"{mk[0]}_{when}"), t=g.get(f"{mk[1]}_{when}"), h=h, a=a, h_conf=hc,
                                    a_conf=ac, rubric=rv, minor_post=mp and minor)
                    side = shadow.fire(rule, v)
                    if side is None:
                        continue
                    line = shadow.side_line(v["line"], rule.market, side)
                    price = shadow.side_price(v["line"], side) or C.DEFAULT_PRICE
                    res = markets.grade(rule.market, side, line, g["h_pts"], g["a_pts"])
                    close = shadow.side_line(_line(g, "close"), rule.market, side)
                    clv = None
                    if close is not None:
                        clv = close - line if rule.market == "total" and side == "over" else line - close
                    bets.append({"rule": rule.id, "season": season, "date": day, "game_id": g["game_id"],
                                 "side": side, "result": res, "line": line, "price": price,
                                 "profit": markets.payout(price) if res == "W" else -1.0 if res == "L" else 0.0,
                                 "clv": clv, "worth": None if close is None or rule.entry != "first" else
                                 markets.value_at_close(rule.market, side, line, price, close, shadow.side_price(_line(g, "close"), side)), "move": shadow.move_against(v, rule.market, side), "market": rule.market,
                                 "minor_post": mp})
    return bets


def holdout_seasons(rule, seasons=SEASONS) -> list[int]:
    last = int(rule.explore.split("-")[-1])
    return [s for s in seasons if s > last]


def month_weeks(seasons=SEASONS) -> dict[int, float]:
    """Weeks of each calendar month the replay covers (each season's first to last replay game)."""
    out = defaultdict(float)
    for s in seasons:
        ds = sorted(g["date"] for g in rows(seasons) if g["season"] == s)
        d, last = date.fromisoformat(ds[0]), date.fromisoformat(ds[-1])
        while d <= last:
            out[d.month] += 1 / 7
            d += timedelta(days=1)
    return out


def summarize(bets: list[dict], seasons=SEASONS, rules=None) -> dict:
    mw = month_weeks(seasons)
    by = defaultdict(list)
    for b in bets:
        by[b["rule"]].append(b)
    out = {}
    for rule in rules or shadow.RULES:
        bs = by[rule.id]
        now = [b for b in bs if b["season"] in seasons]  # the DraftKings seasons, which set the live pace
        ran = sorted({b["season"] for b in bs} | set(seasons))
        ho = holdout_seasons(rule, ran)
        th = C.SHADOW_VETO_MOVE[rule.market]
        out[rule.id] = {
            "seasons": ran, **shadow.stats(bs), "per_week": round(len(now) / _weeks(now), 1) if now else 0.0,
            "per_week_by_month": {str(m): round(sum(int(b["date"][5:7]) == m for b in now) / w, 2) for m, w in sorted(mw.items())},
            "by_season": {str(s): shadow.stats([b for b in bs if b["season"] == s]) for s in ran},
            "holdout": {"seasons": ho, **shadow.stats([b for b in bs if b["season"] in ho])} if ho else None,
            "veto": {"move": th,
                     "kept": shadow.stats([b for b in bs if not shadow.vetoed(b["move"], rule.market)]),
                     "vetoed": shadow.stats([b for b in bs if shadow.vetoed(b["move"], rule.market)])},
        }
    return out


def _cell(s: dict | None) -> str:
    if not s or not s["n"]:
        return f"{'-':>26}"
    clv = f"{s['clv_mean']:+.2f}" if s["clv_mean"] is not None else "  - "
    return f"{s['n']:>4} {s['win']:.1%} {s['roi']:+6.1%} {clv:>5}"


def parity(seasons=(2027,)) -> None:
    """Check shadow.Teams against lab/features.py on the same games (should match to rounding)."""
    from lab.features import table
    keys = ["ats_rate", "ats_streak", "cover_avg", "over_avg", "ou_rate", "home_stand", "form5_em", "tpr_o",
            "tp_o", "ft_o", "ast_o", "ftr_d", "ppg", "opp_tech", "chaos"]
    feats = {f["game_id"]: f for f in table(range(2026, 2028)) if f["season"] in seasons}
    worst = defaultdict(float)
    for season in seasons:
        log = sorted(gamelog.load(season), key=lambda r: (r["date"], r["game_id"]))
        T = shadow.Teams()
        for r in log:
            f = feats.get(r["game_id"])
            if f:
                for s, team in (("h", r["home"]), ("a", r["away"])):
                    c = T.context(team)
                    for k in keys:
                        x, y = c.get(k), f.get(f"{s}_{k}")
                        if (x is None) != (y is None):
                            worst[k] = float("inf")
                        elif x is not None:
                            worst[k] = max(worst[k], abs(x - y))
            T.add(r)
    bad = {k: v for k, v in worst.items() if v > 1e-6}
    print(f"context parity vs lab/features.py ({len(feats)} games): " + ("all match" if not bad else f"MISMATCH {bad}"))


def table(out: dict, base: dict | None = None) -> None:
    print(f"{'rule':<28}{'entry':<8}{'found on':<11}{'2026':>26}{'2027':>27}{'holdout':>27}  veto kept / vetoed")
    for rule in shadow.RULES:
        r = out[rule.id]
        print(f"{rule.id:<28}{rule.entry:<8}{rule.explore:<11}{_cell(r['by_season']['2026'])} "
              f"{_cell(r['by_season']['2027'])} {_cell(r['holdout'])}  "
              f"{_cell(r['veto']['kept'])} / {_cell(r['veto']['vetoed'])}")
        if base and rule.id in base:
            b = base[rule.id]
            print(f"{'  (base model)':<47}{_cell(b['by_season']['2026'])} {_cell(b['by_season']['2027'])} "
                  f"{_cell(b['holdout'])}")


def by_history(out: dict) -> None:
    """Closing-line rules, every season with a close."""
    print("\n== Closing-line rules, every season ==")
    for rule in shadow.RULES:
        r = out[rule.id]
        if rule.entry in ("pregame", "close"):
            old = {s: x for s, x in r["by_season"].items() if int(s) < min(SEASONS)}
            n, u = sum(x["n"] for x in old.values()), sum(x["units"] for x in old.values())
            print(f"{rule.id:<28}{rule.explore:<11} all {r['n']:>5} {r['win'] or 0:.1%} {r['roi'] or 0:+.1%} | before 2026 {n:>5} {u:+.1f}u | "
                  + "  ".join(f"{s[2:]}:{x['w']}-{x['l']}" for s, x in r["by_season"].items() if x["n"]))


def guard(bets: list[dict]) -> None:
    print("\n#5 guard by threshold (close / pregame rules; open rules never move before entry):")
    by = defaultdict(list)
    for b in bets:
        by[b["rule"]].append(b)
    for rule in shadow.RULES:
        if rule.entry in ("open", "first"):
            continue
        cells = []
        for th in VETO_STEPS[rule.market]:
            v = [b for b in by[rule.id] if b["move"] is not None and b["move"] >= th]
            k = [b for b in by[rule.id] if not (b["move"] is not None and b["move"] >= th)]
            sv, sk = shadow.stats(v), shadow.stats(k)
            cells.append(f">={th:g}: veto {sv['n']} ROI {sv['roi'] if sv['roi'] is not None else 0:+.1%}"
                         f" | kept ROI {sk['roi'] if sk['roi'] is not None else 0:+.1%}")
        print(f"  {rule.id:<26} " + "   ".join(cells))


# --- entry timing (section 3 of the edge-rules write-up) ---------------------------------------

def timing() -> None:
    """Edge rules (and the other model/open candidates) at modelled first-look lines."""
    ids = ("edge-spread-first", "edge-total-first")
    print(f"\n== Entry timing: edge rules at a line SHARE of the way from DraftKings' open to the close ==")
    for share in (0.0, 0.25, 0.5, 0.75, 1.0):
        for mode in (("mid", "coin") if share not in (0.0, 1.0) else ("mid",)):
            bets = replay(rules=[shadow.BY_ID[i] for i in ids], share=share, mode=mode)
            out = summarize(bets, rules=[shadow.BY_ID[i] for i in ids])
            print(f"  share {share:<4} {mode:<4} " + "   ".join(
                f"{i}: {_cell(out[i]['by_season']['2026'])} |{_cell(out[i]['by_season']['2027'])}" for i in ids))
    # thresholds pre-set in the model-edge study (2/3/4 spreads, 3/4/6 totals), at the open
    print("\n== Edge model side at DraftKings' open, every pre-set gap (both seasons positive?) ==")
    probes = [shadow.Rule(f"edge-{m}-open-{k}", "", m, "open", shadow._edge(m, k), "", "2026-2027")
              for m, ks in (("spread", (2, 3, 4)), ("total", (3, 4, 6))) for k in ks]
    out = summarize(replay(rules=probes), rules=probes)
    for p in probes:
        r = out[p.id]
        print(f"  {p.id:<22} 2026 {_cell(r['by_season']['2026'])}  2027 {_cell(r['by_season']['2027'])}  "
              f"both {_cell(r)} CLV [{r['clv_lo']}, {r['clv_hi']}]")


# --- staking: a flat-1u portfolio of the candidates --------------------------------------------

def _drawdown(bets: list[dict]) -> float:
    peak = cum = dd = 0.0
    for b in sorted(bets, key=lambda b: (b["date"], b["game_id"], b["market"])):
        cum += b["profit"]
        peak = max(peak, cum)
        dd = max(dd, peak - cum)
    return dd


def _weeks(bets: list[dict]) -> float:
    """Weeks with games on the calendar, per season: first to last bet date."""
    w = 0.0
    for s in {b["season"] for b in bets}:
        ds = sorted(b["date"] for b in bets if b["season"] == s)
        w += ((date.fromisoformat(ds[-1]) - date.fromisoformat(ds[0])).days + 1) / 7
    return w


def portfolio(bets: list[dict], order: list[str], conflicts: str = "skip") -> list[dict]:
    """One bet per game and market. Several rules agreeing on a side = one bet (the first rule in
    `order`, its line); rules on opposite sides: skip the game-market ("skip") or keep the first rule."""
    rank = {r: i for i, r in enumerate(order)}
    by = defaultdict(list)
    for b in bets:
        if b["rule"] in rank:
            by[(b["game_id"], b["market"])].append(b)
    out = []
    for bs in by.values():
        bs.sort(key=lambda b: rank[b["rule"]])
        if conflicts == "skip" and len({b["side"] for b in bs}) > 1:
            continue
        out.append(bs[0])
    return out


def port_line(label: str, bets: list[dict]) -> str:
    s = shadow.stats(bets)
    if not s["n"]:
        return f"  {label:<44} -"
    wk = _weeks(bets)
    return (f"  {label:<44} {s['w']}-{s['l']}-{s['p']} {s['win']:.1%}  ROI {s['roi']:+.1%}  units {s['units']:+.1f}  "
            f"maxDD {_drawdown(bets):.1f}  bets/wk {s['n'] / wk:.0f}  u/wk {s['units'] / wk:+.2f}  CLV {s['clv_mean']:+.2f}")


CANDS = ["neutral-dog-open", "dk-dog-10-open", "model-under-open-3", "shade-agree-total-open"]
EDGE_OPEN = ["edge-spread-open", "edge-total-open"]
OPENER_SIX = EDGE_OPEN + CANDS  # the opener portfolio, priority order (edge rules first)


def capped(bets: list[dict], order: list[str], per_day: int) -> list[dict]:
    """At most `per_day` bets a day (MAX_PLAYS_PER_DAY), taken in rule priority, as picker.rule_picks does."""
    rank = {r: i for i, r in enumerate(order)}
    by = defaultdict(list)
    for b in bets:
        by[b["date"]].append(b)
    return [b for d in by for b in sorted(by[d], key=lambda b: (rank[b["rule"]], b["game_id"]))[:per_day]]


def minor_games() -> None:
    """Every rule on NIT/CBI/CIT-type games (edge.minor_postseason): skip them, or not?"""
    bets = [b for b in replay(minor=False) if b["minor_post"]]
    print(f"\n== Minor postseason games (proj.minor_post), every rule, bets if not skipped: {len(bets)} ==")
    by = defaultdict(list)
    for b in bets:
        by[b["rule"]].append(b)
    for rule in shadow.RULES:
        if by[rule.id]:
            print(f"  {rule.id:<28}{rule.entry:<8}{_cell(shadow.stats(by[rule.id]))}")
    print(port_line("all rules", bets))
    print(port_line("opener six (portfolio)", portfolio(bets, OPENER_SIX)))
    print(port_line("candidates (status)", [b for b in bets if shadow.BY_ID[b["rule"]].status == "candidate"]))


def staking() -> None:
    cands, edge_open = CANDS, EDGE_OPEN
    print("\n== Portfolio, flat 1u, one bet per game and market (DraftKings prices) ==")
    base = replay(rules=[shadow.BY_ID[i] for i in cands], projection="base")
    print("Cross-check, R&D Portfolio A (base model, first rule wins):")
    a = portfolio(base, cands, conflicts="first")
    for s in SEASONS:
        print(port_line(f"A base {s}", [b for b in a if b["season"] == s]))
    print(port_line("A base both", a))
    allr = cands + edge_open
    ed = replay(rules=[shadow.BY_ID[i] for i in allr])
    # edge rules first: they carry the largest edge per bet; conflicts skip
    order = edge_open + cands
    for label, rules_ in (("candidates (edge model)", cands), ("edge rules only", edge_open),
                          ("candidates + edge rules", order)):
        p = portfolio(ed, rules_ if rules_ is not order else order)
        print(f"{label}, at DraftKings' open:")
        for s in SEASONS:
            print(port_line(f"{s}", [b for b in p if b["season"] == s]))
        print(port_line("both", p))
        # spreads vs totals
        for m in ("spread", "total"):
            print(port_line(f"  {m}s", [b for b in p if b["market"] == m]))
        if rules_ is order:
            print(port_line(f"  capped at MAX_PLAYS_PER_DAY={C.MAX_PLAYS_PER_DAY}", capped(p, order, C.MAX_PLAYS_PER_DAY)))
            for s_ in SEASONS:
                print(port_line(f"    {s_}", [b for b in capped(p, order, C.MAX_PLAYS_PER_DAY) if b["season"] == s_]))
            last = max(b["date"] for b in p)
            for lbl, lo in (("last 4 weeks", "2026-11-19"), ("last week", "2026-12-11")):
                print(port_line(f"  {lbl} (from {lo})", [b for b in p if b["date"] >= lo]))
            print(f"  (last replay date {last})")
    # what we can actually get: every rule at our modelled first look
    fr = [replace(shadow.BY_ID[i], id=i, entry="first", open_only=False) for i in allr]
    fb = replay(rules=fr)
    p = portfolio(fb, order)
    print(f"candidates + edge rules, at the modelled first look (share {FIRST_SHARE}):")
    for s in SEASONS:
        print(port_line(f"{s}", [b for b in p if b["season"] == s]))
    print(port_line("both", p))
    conflicts = len(portfolio(ed, order, "first")) - len(portfolio(ed, order))
    print(f"  (same game-market conflicts skipped at the open: {conflicts})")


def main() -> None:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    publish = "--publish" in sys.argv
    if not args:
        parity()
        bets = replay()
        bets += history()
        out = summarize(bets)
        # (the luck rules need both models at once, so they have no efficiency-model version)
        model_rules = [r for r in shadow.RULES if r.id in MODEL_RULES and "luck" not in r.id]
        base = summarize(replay(rules=model_rules, projection="base"), rules=model_rules)
        print(f"\n{len(bets)} replay bets. Cells: n  win  ROI  CLV (at DraftKings' prices)\n")
        table(out, base)
        by_history(out)
        guard([b for b in bets if b["season"] in SEASONS])
        if publish:
            for rid, b in base.items():
                out[rid]["base"] = b
            doc = {"made": date.today().isoformat(), "made_by": "python -m lab.studies.shadow_replay --publish",
                   "projection": C.PROJECTION,
                   "note": ("open = DraftKings open, bet with only what was known the evening before; first = modelled first look (half-way from the open to the "
                            "close); pregame and close = the close, back to 2015 (spreads) and 2018 (totals) on consensus lines at -110. Lines the game log flags are blanked (lab/lines.py). Model rules use "
                            "the edge projection fit walk-forward (earlier seasons only); `base` = the efficiency model."),
                   "rules": out}
            C.SHADOW_REPLAY.write_text(json.dumps(doc, indent=1, sort_keys=True) + "\n")
            print(f"\nwrote {C.SHADOW_REPLAY.relative_to(C.ROOT)}")
    if "timing" in args:
        timing()
    if "portfolio" in args:
        staking()
    if "minor" in args:
        minor_games()


if __name__ == "__main__":
    main()
