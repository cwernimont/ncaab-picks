"""Bet selection, timing and the guardrails, with the live model as the signal.

The desk is emulated exactly as quant.betting.picker would run it (Model's
calibrated projection, markets.cover_prob, EV, quarter-Kelly stakes, MIN_EV,
MAX_RAW_EDGE, MAX_ABS_SPREAD, MAX_PLAYS_PER_DAY ranked by EV), with PICKS_PAUSED
ignored, then one knob is turned at a time:

  1. timing        the same rule against the open vs the close (and CLV)
  2. price         skip heavy juice; does price-shading agree with the model?
  3. markets       spread only / total only / both; one market per game
  4. volume        max plays per day (is the EV ranking worth anything?)
  5. correlation   spread and total bets in the same game
  6. guardrails    model-side cover rate by raw edge, by spread size, by month;
                   MIN_EV, MAX_RAW_EDGE, MAX_ABS_SPREAD, MAX_PLAYS_PER_DAY sweeps
  7. filters       odd ones: bet only when the line moved toward the model, fade
                   the model's biggest gaps, no bets before January

Seasons: model-at-the-close questions use explore 2015-2023 (consensus close,
-110) and holdout 2026-2027 (DraftKings close at its price). Open-vs-close
questions need DraftKings: explore 2026, holdout 2027.

    python -m lab.studies.strategy_selection
"""
from collections import defaultdict

from lab.studies.strategy_replay import EXPLORE, HOLDOUT, bet, fmt, load, summary, verdict
from quant import config as C
from quant.betting import markets
from quant.model import cover_prob

LIVE = {"min_ev": C.MIN_EV, "max_raw": C.MAX_RAW_EDGE, "max_abs": C.MAX_ABS_SPREAD,
        "max_plays": C.MAX_PLAYS_PER_DAY, "markets": ("spread", "total"), "worst_price": -1000,
        "one_per_game": False, "stake": "desk", "filter": None}


def options(g: dict, when: str) -> list[dict]:
    """The model's side in each market at `when`'s line, priced as the live desk would."""
    out = []
    hs, tot = g[f"{when}_spread"], g[f"{when}_total"]
    if hs is not None:
        e = g[f"m_{when}"] + hs
        side = "home" if e > 0 else "away"
        out.append({"market": "spread", "side": side, "raw": abs(e), "line": hs if side == "home" else -hs,
                    "price": g.get(f"{when}_{side}_price") or C.DEFAULT_PRICE})
    if tot is not None:
        e = g[f"t_{when}"] - tot
        side = "over" if e > 0 else "under"
        out.append({"market": "total", "side": side, "raw": abs(e), "line": tot,
                    "price": g.get(f"{when}_{side}_price") or C.DEFAULT_PRICE})
    for o in out:
        o["prob"] = cover_prob(o["raw"], o["market"])
        o["ev"] = o["prob"] * markets.payout(o["price"]) - (1 - o["prob"])
        o["units"] = markets.stake(o["prob"], o["price"])
    return out


def desk(rows: list[dict], when: str, **kw) -> list[dict]:
    s = {**LIVE, **kw}
    by_day = defaultdict(list)
    for g in rows:
        for o in options(g, when):
            if o["market"] not in s["markets"] or o["price"] < s["worst_price"]:
                continue
            if o["ev"] < s["min_ev"] or o["raw"] > s["max_raw"][o["market"]]:
                continue
            if o["market"] == "spread" and abs(o["line"]) > s["max_abs"]:
                continue
            if o["units"] < C.MIN_UNITS:  # same selection as the live desk; stake="flat" only changes the size
                continue
            if s["filter"] and not s["filter"](g, o):
                continue
            by_day[g["date"]].append((o, g))
    bets = []
    for d, pool in by_day.items():
        pool.sort(key=lambda x: x[0]["ev"], reverse=True)
        seen = set()
        for o, g in pool[: s["max_plays"] * 2]:
            if len([b for b in bets if b["date"] == d]) >= s["max_plays"]:
                break
            if s["one_per_game"] and g["game_id"] in seen:
                continue
            seen.add(g["game_id"])
            b = bet(g, o["market"], o["side"], when, o["units"] if s["stake"] == "desk" else 1.0)
            b.update(raw=o["raw"], ev=o["ev"])
            bets.append(b)
    return bets


def fidelity(rows: list[dict], when: str) -> tuple[int, int]:
    """Check desk() against the real quant.betting.picker.select on the same days: (matching, total)."""
    from quant.betting import picker
    ours = {(b["date"], b["g"]["game_id"], b["market"], b["side"]) for b in desk(rows, when)}
    theirs = set()
    by_day = defaultdict(list)
    for g in rows:
        by_day[g["date"]].append(g)
    for d, gs in by_day.items():
        snap = {"date": d, "calibration": {"spread_scale": 1.0, "total_scale": 1.0}, "games": {}}
        for g in gs:
            lt = {"home_spread": g[f"{when}_spread"], "home_price": g[f"{when}_home_price"],
                  "away_price": g[f"{when}_away_price"], "total": g[f"{when}_total"],
                  "over_price": g[f"{when}_over_price"], "under_price": g[f"{when}_under_price"]}
            m, t = g[f"m_{when}"], g[f"t_{when}"]  # already calibrated: pass through at scale 1
            snap["games"][g["game_id"]] = {
                "id": g["game_id"], "tipoff": d, "neutral": g["neutral"], "home": g["home"], "away": g["away"],
                "status": "STATUS_SCHEDULED", "lines": {"book": g["book"], "latest": lt},
                "proj": {"home_pts": (t + m) / 2, "away_pts": (t - m) / 2, "poss": g["poss"], "margin": m, "total": t}}
        theirs |= {(d, p.game_id, p.market, p.side) for p in picker.select(snap, [])}
    return len(ours & theirs), len(ours | theirs)


def model_side(rows, when, market, lo=0, hi=99, filt=None):
    """Every game, no guardrails: bet the model's side at 1u if its raw edge is in [lo, hi)."""
    out = []
    for g in rows:
        for o in options(g, when):
            if o["market"] == market and lo <= o["raw"] < hi and (filt is None or filt(g, o)):
                b = bet(g, o["market"], o["side"], when)
                b.update(raw=o["raw"])
                out.append(b)
    return out


def section(t):
    print(f"\n=== {t} ===")


def moved_toward(g, o):
    """Did the line move from open to close in the direction the model wanted? None: no move or no open."""
    if o["market"] == "spread":
        if g["open_spread"] is None:
            return None
        mv = g["close_spread"] - g["open_spread"]  # + = moved toward away (home spread grew)
        if mv == 0:
            return None
        return mv < 0 if o["side"] == "home" else mv > 0
    if g["open_total"] is None or g["close_total"] is None:
        return None
    mv = g["close_total"] - g["open_total"]
    if mv == 0:
        return None
    return mv > 0 if o["side"] == "over" else mv < 0


def main() -> None:
    ex = [g for g in load(EXPLORE) if g["close_spread"] is not None]
    ho = [g for g in load(HOLDOUT) if g["close_spread"] is not None]
    dk = [g for g in ho if g["open_spread"] is not None]
    e26, h27 = [g for g in dk if g["season"] == 2026], [g for g in dk if g["season"] == 2027]
    print(f"Replay rows: explore {len(ex)}, holdout {len(ho)} (DraftKings open+close: 2026 {len(e26)}, 2027 {len(h27)})")
    print(f"Live settings: MIN_EV {C.MIN_EV}, MAX_RAW_EDGE {C.MAX_RAW_EDGE}, MAX_ABS_SPREAD {C.MAX_ABS_SPREAD}, "
          f"MAX_PLAYS_PER_DAY {C.MAX_PLAYS_PER_DAY}, MODEL_WEIGHT {C.MODEL_WEIGHT} (PICKS_PAUSED ignored)")

    same, total = fidelity(h27, "close")
    print(f"Emulation check vs quant.betting.picker.select on 2027 at the close: {same}/{total} picks identical")

    section("1. Timing: the live desk against the open vs the close")
    for lab_, rows in (("2026", e26), ("2027", h27)):
        for when in ("open", "close"):
            for stake in ("desk", "flat"):
                print(fmt(f"{lab_} {when:<5} {stake} stakes", desk(rows, when, stake=stake)))
    for lab_, rows in (("2015-23", ex), ("2026-27", ho)):
        print(fmt(f"{lab_} close desk stakes", desk(rows, "close")))
    print("  Same model side, every game, raw edge 3+ (no other guardrails), open vs close:")
    for lab_, rows in (("2026", e26), ("2027", h27)):
        for m in ("spread", "total"):
            for when in ("open", "close"):
                print(fmt(f"{lab_} {m} {when}", model_side(rows, when, m, 3)))

    section("2. Price: skip heavy juice (desk at the close)")
    for lab_, rows in (("2026", e26), ("2027", h27)):
        b = desk(rows, "close", stake="flat")
        for name, f in (("priced -115 or worse", lambda x: x["price"] <= -115),
                        ("-114 to -106", lambda x: -115 < x["price"] < -105),
                        ("-105 or better", lambda x: x["price"] >= -105)):
            print(fmt(f"{lab_} {name}", [x for x in b if f(x)]))
    print("  Model side vs DraftKings' price shading, every game, close (does the book's lean agree?):")
    for lab_, rows in (("2026", e26), ("2027", h27)):
        for m in ("spread", "total"):
            b = model_side(rows, "close", m, 2)
            cheap = [x for x in b if x["price"] >= -105]
            dear = [x for x in b if x["price"] <= -115]
            print(fmt(f"{lab_} {m} model side priced -105+", cheap))
            print(fmt(f"{lab_} {m} model side priced -115-", dear))

    section("3. Markets: spread only / total only / both / one per game (close, flat 1u)")
    for lab_, rows in (("2015-23", ex), ("2026-27", ho)):
        for name, kw in (("spread only", {"markets": ("spread",)}), ("total only", {"markets": ("total",)}),
                         ("both", {}), ("one per game", {"one_per_game": True})):
            print(fmt(f"{lab_} {name}", desk(rows, "close", stake="flat", **kw)))

    section("4. Volume: max plays per day, ranked by EV (close, flat 1u)")
    for lab_, rows in (("2015-23", ex), ("2026-27", ho)):
        for k in (1, 2, 4, 8, 16, 999):
            print(fmt(f"{lab_} top {k}/day", desk(rows, "close", stake="flat", max_plays=k)))

    section("5. Correlation: games where the desk bets both the spread and the total (close)")
    for lab_, rows in (("2015-23", ex), ("2026-27", ho)):
        b = desk(rows, "close", stake="flat", max_plays=999)
        by_game = defaultdict(list)
        for x in b:
            by_game[x["g"]["game_id"]].append(x)
        pairs = [v for v in by_game.values() if len(v) == 2 and all(y["res"] != 0 for y in v)]
        if pairs:
            both = sum(all(y["res"] > 0 for y in v) for v in pairs) / len(pairs)
            none = sum(all(y["res"] < 0 for y in v) for v in pairs) / len(pairs)
            p = sum(y["res"] > 0 for v in pairs for y in v) / (2 * len(pairs))
            print(f"  {lab_}: {len(pairs)} games with both bets; both win {both:.1%}, both lose {none:.1%}, "
                  f"split {1 - both - none:.1%} (independent at {p:.1%} a bet: {p * p:.1%} / {(1 - p) ** 2:.1%})")
            for combo in (("home", "over"), ("home", "under"), ("away", "over"), ("away", "under")):
                v = [x for x in pairs if {y["side"] for y in x} == set(combo)]
                if v:
                    print(f"    {combo[0]}+{combo[1]}: {len(v)} games, both win {sum(all(y['res'] > 0 for y in x) for x in v) / len(v):.1%}")

    section("6. Guardrails: model side, every game at the close, by raw edge (no guardrails)")
    raw_ex = [g for g in load(EXPLORE, clean=False) if g["close_spread"] is not None]
    print("  Uncleaned 2015-23 (suspect consensus spreads left in): the 'edge' at 8+ is bad lines, not the model")
    for lo, hi in ((8, 12), (12, 99)):
        print(fmt(f"spread raw {lo}-{hi if hi < 99 else '+'} 2015-23 raw data", model_side(raw_ex, "close", "spread", lo, hi)))
    print("  Cleaned (the rest of this study):")
    for m in ("spread", "total"):
        for lo, hi in ((0, 2), (2, 4), (4, 6), (6, 8), (8, 12), (12, 99)):
            e, h = model_side(ex, "close", m, lo, hi), model_side(ho, "close", m, lo, hi)
            print(fmt(f"{m} raw {lo}-{hi if hi < 99 else '+'} 2015-23", e) + "\n" + fmt(f"{m} raw {lo}-{hi if hi < 99 else '+'} 2026-27", h))
    print("\n  Model spread side (raw 3+) by size of the closing spread:")
    for lo, hi in ((0, 5), (5, 10), (10, 15), (15, 20), (20, 99)):
        f = lambda g, o, lo=lo, hi=hi: lo <= abs(g["close_spread"]) < hi
        print(fmt(f"|spread| {lo}-{hi if hi < 99 else '+'} 2015-23", model_side(ex, "close", "spread", 3, filt=f)))
        print(fmt(f"|spread| {lo}-{hi if hi < 99 else '+'} 2026-27", model_side(ho, "close", "spread", 3, filt=f)))
    print("\n  Model side (raw 3+) by month:")
    for mo in (11, 12, 1, 2, 3):
        f = lambda g, o, mo=mo: int(g["date"][5:7]) == mo
        for m in ("spread", "total"):
            print(fmt(f"month {mo:>2} {m} 2015-23", model_side(ex, "close", m, 3, filt=f)) + "\n"
                  + fmt(f"month {mo:>2} {m} 2026-27", model_side(ho, "close", m, 3, filt=f)))
    print("\n  Sweeps of one setting at a time (desk at the close, flat 1u):")
    for v in (0.0, 0.01, 0.03, 0.05, 0.08):
        print(fmt(f"MIN_EV {v} 2015-23", desk(ex, "close", stake="flat", min_ev=v)) + "\n"
              + fmt(f"MIN_EV {v} 2026-27", desk(ho, "close", stake="flat", min_ev=v)))
    for v in ({"spread": 4, "total": 6}, {"spread": 6, "total": 9}, {"spread": 8, "total": 12},
              {"spread": 12, "total": 18}, {"spread": 99, "total": 99}):
        print(fmt(f"MAX_RAW_EDGE {v['spread']}/{v['total']} 2015-23", desk(ex, "close", stake="flat", max_raw=v)) + "\n"
              + fmt(f"MAX_RAW_EDGE {v['spread']}/{v['total']} 2026-27", desk(ho, "close", stake="flat", max_raw=v)))
    for v in (10, 15, 20, 99):
        print(fmt(f"MAX_ABS_SPREAD {v} 2015-23", desk(ex, "close", stake="flat", max_abs=v, markets=("spread",))) + "\n"
              + fmt(f"MAX_ABS_SPREAD {v} 2026-27", desk(ho, "close", stake="flat", max_abs=v, markets=("spread",))))

    section("7. Filters, odd ones included (desk at the close, flat 1u; explore 2026 / holdout 2027 when the open is needed)")
    tests = {
        "line moved toward the model": (lambda g, o: moved_toward(g, o) is True, True),
        "line moved against the model": (lambda g, o: moved_toward(g, o) is False, True),
        "line didn't move": (lambda g, o: moved_toward(g, o) is None or (
            g["open_spread"] == g["close_spread"] if o["market"] == "spread" else g["open_total"] == g["close_total"]), True),
        "January on only": (lambda g, o: int(g["date"][5:7]) in (1, 2, 3, 4), False),
        "Nov-Dec only": (lambda g, o: int(g["date"][5:7]) in (11, 12), False),
        "model on the underdog": (lambda g, o: o["market"] == "spread" and o["line"] > 0, False),
        "model on the favourite": (lambda g, o: o["market"] == "spread" and o["line"] < 0, False),
        "model on the under": (lambda g, o: o["side"] == "under", False),
        "model on the over": (lambda g, o: o["side"] == "over", False),
    }
    found = []
    for name, (f, needs_open) in tests.items():
        e_rows, h_rows, le, lh = (e26, h27, "2026", "2027") if needs_open else (ex, ho, "2015-23", "2026-27")
        e = desk(e_rows, "close", stake="flat", filter=f, max_plays=999)
        h = desk(h_rows, "close", stake="flat", filter=f, max_plays=999)
        print(fmt(f"{name} {le}", e) + "\n" + fmt(f"{name} {lh}", h))
        if e and summary(e)["roi"] > 0:
            found.append((name, verdict(e, h), summary(e), summary(h) if h else None))
    print("\n  Fade the model's biggest gaps (bet the other side at the close, every game):")
    for m, lo in (("spread", 6), ("spread", 8), ("total", 9), ("total", 12)):
        for lab_, rows in (("2015-23", ex), ("2026-27", ho)):
            b = model_side(rows, "close", m, lo)
            other = {"home": "away", "away": "home", "over": "under", "under": "over"}
            faded = [bet(x["g"], m, other[x["side"]], "close") for x in b]
            print(fmt(f"fade {m} raw {lo}+ {lab_}", faded))

    section("8. Candidates picked on 2026 at the open (after cleaning flipped opens), tested once on 2027")
    cands = {
        "spread, model side, raw 2+": ("open", "spread", 2, None),
        "total, model side, raw 2+": ("open", "total", 2, None),
        "total, model under, raw 3+": ("open", "total", 3, lambda g, o: o["side"] == "under"),
        "spread, model side DK shades (-112 or worse), raw 3+": ("open", "spread", 3, lambda g, o: o["price"] <= -112),
        "total, model side DK shades (-112 or worse), raw 3+": ("open", "total", 3, lambda g, o: o["price"] <= -112),
        "spread, model side DK shades (-115 or worse), raw 2+, close": ("close", "spread", 2, lambda g, o: o["price"] <= -115),
    }
    for name, (when, m, lo, f) in cands.items():
        e, h = model_side(e26, when, m, lo, filt=f), model_side(h27, when, m, lo, filt=f)
        print(f"\n {name}  [{verdict(e, h) if summary(e)['roi'] > 0 else 'no edge in explore'}]")
        print(fmt("2026 (explore)", e) + "\n" + fmt("2027 (holdout)", h))
        if summary(e)["roi"] > 0:
            found.append((name, verdict(e, h), summary(e), summary(h) if h else None))

    print("\n=== Positive outliers among the filters ===")
    for name, v, se, sh in found:
        hs = f"holdout {sh['n']} ROI {sh['roi']:+.1%}" if sh else "holdout n=0"
        print(f"  {v:<6} {name:<32} explore {se['n']} ROI {se['roi']:+.1%}  {hs}")


if __name__ == "__main__":
    main()
