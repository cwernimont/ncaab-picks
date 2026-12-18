"""Market inefficiency hunting from the desk's chair: rules that need no model at all.

Every rule below was written down before looking at results: a side to take in a
kind of game (favourite size, rating rank as a stand-in for "ranked", total size,
line move, price shading, calendar, implied team totals). Each is scored at the
close on the explore seasons (2015-2023, consensus closing number, graded at -110)
and then once on the holdout (2026-2027, DraftKings' close at its real price, and
at the open with closing-line value).

Labels: HOLDS (explore and holdout both profitable and the holdout beats its
break-even, 200+ holdout bets), FADES (doesn't), THIN (under 200 holdout bets).
About 60 rules are tested, so 3 or so will look "significant" by chance alone.

Then the structural tables: margin landing frequencies (key numbers and what a
half point is worth), how spread and total results correlate within a game (for
same-game doubles), systematic open-to-close drift (betting into early lines), and
whether DraftKings' price shading predicts the cover.

    python -m lab.studies.strategy_market
"""
import math
import statistics as st
from collections import defaultdict

from lab.studies.strategy_replay import EXPLORE, HOLDOUT, bet, fmt, load, payout, summary, verdict


def fav(g, when="close"):
    hs = g[f"{when}_spread"]
    return None if hs is None else ("home" if hs < 0 else "away")


def dog(g, when="close"):
    f = fav(g, when)
    return None if f is None else "away" if f == "home" else "home"


def spr(g, when="close"):
    hs = g[f"{when}_spread"]
    return None if hs is None else abs(hs)


def ranked(g, side, top=25):
    return (g["h_rank"] if side == "home" else g["a_rank"]) <= top


def team_totals(g):
    """Implied points for favourite and underdog from the closing spread and total."""
    if g["close_total"] is None or g["close_spread"] is None:
        return None, None
    s = abs(g["close_spread"])
    return (g["close_total"] + s) / 2, (g["close_total"] - s) / 2


def month(g):
    return int(g["date"][5:7])


def weekday(g):
    from datetime import date
    return date.fromisoformat(g["date"]).weekday()


S = lambda side: ("spread", side)
T = lambda side: ("total", side)

# name -> function(game) returning (market, side) or None. Pre-registered.
RULES = {
    # favourite size
    "fav 0.5-3": lambda g: S(fav(g)) if spr(g) and spr(g) <= 3 else None,
    "dog 0.5-3": lambda g: S(dog(g)) if spr(g) and spr(g) <= 3 else None,
    "dog 3.5-7": lambda g: S(dog(g)) if spr(g) and 3 < spr(g) <= 7 else None,
    "dog 7.5-12": lambda g: S(dog(g)) if spr(g) and 7 < spr(g) <= 12 else None,
    "dog 12.5-20": lambda g: S(dog(g)) if spr(g) and 12 < spr(g) <= 20 else None,
    "dog 20.5+": lambda g: S(dog(g)) if spr(g) and spr(g) > 20 else None,
    "fav 20.5+": lambda g: S(fav(g)) if spr(g) and spr(g) > 20 else None,
    "home dog": lambda g: S("home") if dog(g) == "home" and not g["neutral"] else None,
    "road dog 7+": lambda g: S("away") if dog(g) == "away" and spr(g) > 7 and not g["neutral"] else None,
    "home fav 10+": lambda g: S("home") if fav(g) == "home" and spr(g) >= 10 and not g["neutral"] else None,
    "neutral dog": lambda g: S(dog(g)) if g["neutral"] and dog(g) else None,
    "home side, all": lambda g: S("home") if g["close_spread"] is not None and not g["neutral"] else None,
    "away side, all": lambda g: S("away") if g["close_spread"] is not None and not g["neutral"] else None,
    # "public" teams, approximated by our rating rank
    "fade top-25 fav vs unranked": lambda g: S(dog(g)) if dog(g) and ranked(g, fav(g)) and not ranked(g, dog(g)) else None,
    "fade top-10 road fav": lambda g: S("home") if fav(g) == "away" and ranked(g, "away", 10) and not g["neutral"] else None,
    "fade top-25 fav 10+": lambda g: S(dog(g)) if dog(g) and ranked(g, fav(g)) and spr(g) >= 10 else None,
    "unranked dog vs top-25 at home": lambda g: S("home") if dog(g) == "home" and ranked(g, "away") and not ranked(g, "home") and not g["neutral"] else None,
    "ranked vs ranked: dog": lambda g: S(dog(g)) if dog(g) and ranked(g, "home") and ranked(g, "away") else None,
    "rank gap 200+: dog": lambda g: S(dog(g)) if dog(g) and abs(g["h_rank"] - g["a_rank"]) >= 200 else None,
    # totals
    "under, total <130": lambda g: T("under") if g["close_total"] and g["close_total"] < 130 else None,
    "over, total <130": lambda g: T("over") if g["close_total"] and g["close_total"] < 130 else None,
    "under, total 130-140": lambda g: T("under") if g["close_total"] and 130 <= g["close_total"] < 140 else None,
    "under, total 140-150": lambda g: T("under") if g["close_total"] and 140 <= g["close_total"] < 150 else None,
    "under, total 150+": lambda g: T("under") if g["close_total"] and g["close_total"] >= 150 else None,
    "over, total 150+": lambda g: T("over") if g["close_total"] and g["close_total"] >= 150 else None,
    "under, all": lambda g: T("under") if g["close_total"] else None,
    "over, all": lambda g: T("over") if g["close_total"] else None,
    "under, spread 15+": lambda g: T("under") if g["close_total"] and spr(g) and spr(g) >= 15 else None,
    "over, spread 15+": lambda g: T("over") if g["close_total"] and spr(g) and spr(g) >= 15 else None,
    "under, top-25 vs top-25": lambda g: T("under") if g["close_total"] and ranked(g, "home") and ranked(g, "away") else None,
    "under, neutral site": lambda g: T("under") if g["close_total"] and g["neutral"] else None,
    "under, conference game": lambda g: T("under") if g["close_total"] and g["conf_game"] else None,
    "over, non-conference": lambda g: T("over") if g["close_total"] and not g["conf_game"] else None,
    # implied team totals
    "dog team total <60: dog": lambda g: S(dog(g)) if team_totals(g)[1] and team_totals(g)[1] < 60 else None,
    "dog team total <60: under": lambda g: T("under") if team_totals(g)[1] and team_totals(g)[1] < 60 else None,
    "fav team total 85+: over": lambda g: T("over") if team_totals(g)[0] and team_totals(g)[0] >= 85 else None,
    "fav team total 85+: fav": lambda g: S(fav(g)) if team_totals(g)[0] and team_totals(g)[0] >= 85 else None,
    # calendar
    "Nov-Dec dogs": lambda g: S(dog(g)) if dog(g) and month(g) in (11, 12) else None,
    "Jan-Feb dogs": lambda g: S(dog(g)) if dog(g) and month(g) in (1, 2) else None,
    "March dogs": lambda g: S(dog(g)) if dog(g) and month(g) in (3, 4) else None,
    "March unders": lambda g: T("under") if g["close_total"] and month(g) in (3, 4) else None,
    "Nov-Dec overs": lambda g: T("over") if g["close_total"] and month(g) in (11, 12) else None,
    "Saturday dogs": lambda g: S(dog(g)) if dog(g) and weekday(g) == 5 else None,
    "Saturday unders": lambda g: T("under") if g["close_total"] and weekday(g) == 5 else None,
    "big slate (60+ games) dogs": lambda g: S(dog(g)) if dog(g) and g["n_slate"] >= 60 else None,
    "small slate (<15 games) dogs": lambda g: S(dog(g)) if dog(g) and g["n_slate"] < 15 else None,
    "big slate unders": lambda g: T("under") if g["close_total"] and g["n_slate"] >= 60 else None,
    "small slate unders": lambda g: T("under") if g["close_total"] and g["n_slate"] < 15 else None,
}

# Rules that need the open (DraftKings seasons only): explore 2026, holdout 2027.
MOVE_RULES = {
    "follow spread move 2+ (close)": lambda g: S("home" if g["close_spread"] < g["open_spread"] else "away")
    if abs(g["close_spread"] - g["open_spread"]) >= 2 else None,
    "fade spread move 2+ (close)": lambda g: S("away" if g["close_spread"] < g["open_spread"] else "home")
    if abs(g["close_spread"] - g["open_spread"]) >= 2 else None,
    "follow total move 3+ (close)": lambda g: T("over" if g["close_total"] > g["open_total"] else "under")
    if g["close_total"] and abs(g["close_total"] - g["open_total"]) >= 3 else None,
    "fade total move 3+ (close)": lambda g: T("under" if g["close_total"] > g["open_total"] else "over")
    if g["close_total"] and abs(g["close_total"] - g["open_total"]) >= 3 else None,
    "fav moved through to dog (close)": lambda g: S(dog(g)) if fav(g) != fav(g, "open") else None,
    "steamed dog (line shrank 2+)": lambda g: S(dog(g)) if spr(g, "open") - spr(g) >= 2 and fav(g) == fav(g, "open") else None,
    "steamed fav (line grew 2+)": lambda g: S(fav(g)) if spr(g) - spr(g, "open") >= 2 and fav(g) == fav(g, "open") else None,
}

# Price shading: DraftKings leaves the number and moves the juice. Does the side it
# charges more for (the side it's protecting) cover more?
PRICE_RULES = {
    "spread side priced -115 or worse": lambda g: [S(s) for s in ("home", "away")
                                                   if (g[f"close_{s}_price"] or -110) <= -115],
    "spread side priced -105 or better": lambda g: [S(s) for s in ("home", "away")
                                                    if (g[f"close_{s}_price"] or -110) >= -105],
    "total side priced -115 or worse": lambda g: [T(s) for s in ("over", "under")
                                                  if (g[f"close_{s}_price"] or -110) <= -115],
    "total side priced -105 or better": lambda g: [T(s) for s in ("over", "under")
                                                   if (g[f"close_{s}_price"] or -110) >= -105],
    "plus-money spread side": lambda g: [S(s) for s in ("home", "away") if (g[f"close_{s}_price"] or -110) > 0],
    "dog priced -105 or better": lambda g: [S(dog(g))] if dog(g) and (g[f"close_{dog(g)}_price"] or -110) >= -105 else [],
    "fav priced -105 or better": lambda g: [S(fav(g))] if fav(g) and (g[f"close_{fav(g)}_price"] or -110) >= -105 else [],
}


def bets_for(rows, rule, when, many=False):
    out = []
    for g in rows:
        try:
            picks = rule(g)
        except TypeError:  # a line the rule needs is missing
            continue
        for ms in (picks if many else [picks] if picks else []):
            if ms and ms[1]:
                b = bet(g, ms[0], ms[1], when)
                if b:
                    out.append(b)
    return out


def score_rules(rules, explore, holdout, label_e, label_h, many=False, both_opens=True):
    found = []
    for name, rule in rules.items():
        e = bets_for(explore, rule, "close", many)
        h = bets_for(holdout, rule, "close", many)
        ho = bets_for(holdout, rule, "open", many) if both_opens else []
        v = verdict(e, h)
        se = summary(e) if e else None
        print(f"\n {name}  [{v if se and se['roi'] > 0 else 'no edge in explore'}]")
        print(fmt(f"{label_e} close", e))
        print(fmt(f"{label_h} close", h))
        if ho and not any("close)" in name for _ in [0]):
            print(fmt(f"{label_h} open", ho))
        if se and se["roi"] > 0:
            found.append((name, v, se, summary(h) if h else None))
    return found


def key_numbers(rows):
    print("\n=== Key numbers: how often the favourite wins by exactly k (explore, consensus close) ===")
    print("  k   all games   games with |spread| within 2 of k   fair cents for a half point onto/off k")
    for k in range(1, 16):
        allg = [g for g in rows if g["close_spread"]]
        near = [g for g in allg if abs(abs(g["close_spread"]) - k) <= 2]
        pa = sum(abs(g["margin"]) == k and (g["margin"] > 0) == (g["close_spread"] < 0) for g in allg) / len(allg)
        pn = sum(abs(g["margin"]) == k and (g["margin"] > 0) == (g["close_spread"] < 0) for g in near) / max(len(near), 1)
        # Half point through k turns a loss into a push (or a push into a win): worth p_land units.
        # At -110 a bet that wins ~50% gives up 0.5 * (0.909 - payout(new)) per 1u; solve for new price.
        lo = 0.5 * (100 / 110) - pn
        cents = (100 / (lo / 0.5) - 110) if lo > 0 else float("inf")
        print(f"  {k:>2}  {pa:6.1%}      {pn:6.1%} (n={len(near)})                     -110 -> -{110 + cents:.0f}")


def correlation(rows, label):
    print(f"\n=== Same game: does the favourite covering go with the over? ({label}) ===")
    for lo, hi in ((0, 5), (5, 10), (10, 15), (15, 99)):
        x = [g for g in rows if g["close_spread"] and g["close_total"] and lo <= abs(g["close_spread"]) < hi]
        pairs = []
        for g in x:
            fc = (g["margin"] if g["close_spread"] < 0 else -g["margin"]) - abs(g["close_spread"])
            ov = g["total"] - g["close_total"]
            if fc and ov:
                pairs.append((fc > 0, ov > 0))
        if not pairs:
            continue
        ff = sum(a and b for a, b in pairs) / len(pairs)
        pf, po = sum(a for a, _ in pairs) / len(pairs), sum(b for _, b in pairs) / len(pairs)
        dd = sum((not a) and (not b) for a, b in pairs) / len(pairs)
        n = len(pairs)
        print(f"  |spread| {lo}-{hi if hi < 99 else '+'}: n={n}  fav+over {ff:.1%} (independent {pf * po:.1%})"
              f"  dog+under {dd:.1%} (independent {(1 - pf) * (1 - po):.1%})  2-team parlay +264 needs 27.5%")


def drift(rows, label):
    print(f"\n=== Open -> close drift by kind of side ({label}): betting into the early line ===")
    kinds = {
        "favourite": lambda g: [("spread", fav(g, "open"))],
        "underdog": lambda g: [("spread", dog(g, "open"))],
        "home": lambda g: [("spread", "home")],
        "away": lambda g: [("spread", "away")],
        "over": lambda g: [("total", "over")],
        "under": lambda g: [("total", "under")],
        "fav 10+": lambda g: [("spread", fav(g, "open"))] if spr(g, "open") >= 10 else [],
        "dog 10+": lambda g: [("spread", dog(g, "open"))] if spr(g, "open") >= 10 else [],
        "over, open total 150+": lambda g: [("total", "over")] if (g["open_total"] or 0) >= 150 else [],
        "under, open total <135": lambda g: [("total", "under")] if g["open_total"] and g["open_total"] < 135 else [],
        "top-25 fav": lambda g: [("spread", fav(g, "open"))] if ranked(g, fav(g, "open")) else [],
    }
    for name, f in kinds.items():
        b = [x for x in bets_for([g for g in rows if g["open_spread"] is not None], f, "open", many=True)]
        print(fmt(name, b, 26))


def main() -> None:
    ex = [g for g in load(EXPLORE) if g["close_spread"] is not None]
    ho = [g for g in load(HOLDOUT) if g["close_spread"] is not None]
    print(f"Explore: {len(ex)} games ({min(g['date'] for g in ex)} to {max(g['date'] for g in ex)}), "
          f"holdout: {len(ho)} games. Break-even at -110 is 52.4%.")
    print("\n=== Pre-registered rules (explore 2015-2023 at -110 / holdout 2026-2027 at DraftKings' price) ===")
    found = score_rules(RULES, ex, ho, "2015-23", "2026-27")

    dk = [g for g in ho if g["open_spread"] is not None]
    e26, h27 = [g for g in dk if g["season"] == 2026], [g for g in dk if g["season"] == 2027]
    print("\n=== Line-move rules (need the open: explore 2026, holdout 2027) ===")
    found += score_rules(MOVE_RULES, e26, h27, "2026", "2027", both_opens=False)
    print("\n=== Price-shading rules (explore 2026, holdout 2027) ===")
    found += score_rules(PRICE_RULES, e26, h27, "2026", "2027", many=True)

    key_numbers(ex)
    correlation(ex, "explore 2015-2023")
    correlation(ho, "holdout 2026-2027")
    drift(e26, "2026")
    drift(h27, "2027")

    print("\n=== Positive outliers (profitable in explore) ===")
    for name, v, se, sh in sorted(found, key=lambda x: -x[2]["roi"]):
        hs = f"holdout {sh['n']} bets ROI {sh['roi']:+.1%}" if sh else "holdout n=0"
        print(f"  {v:<6} {name:<36} explore {se['n']} bets ROI {se['roi']:+.1%} (win {se['win']:.1%})  {hs}")


if __name__ == "__main__":
    main()
