"""Market behavior: where the book's own numbers are biased.

Three parts:
  A. Closing-line shapes, every season with a close (2015-2023, 2026-2027): big favorites,
     home dogs, road favorites, key numbers, neutral sites, extreme totals, month.
     Explore 2015-2022 picks the side, 2023 shown apart, holdout 2026-2027.
  B. Moves and prices, DraftKings seasons only (opens and prices exist from 2026 on):
     does the close overshoot the move? reverse moves toward the dog? juice shading?
     Explore 2026, holdout 2027 (season to date, so mostly Nov-Dec: early-season market).
     Rules that need the close are graded at the close; rules a bettor can see at the
     open are graded at the open, with closing-line value.
  C. Descriptive tables: how sharp the close is by month, cover rate of the side the line
     moved to, by move size, and no-vig price vs result.

    python -m lab.studies.market_behavior
Writes lab/out/market_*.csv. Break-even at -110: 52.38%.
"""
import statistics as st
from collections import defaultdict

from lab.studies.spots import Spot, Split, bet, evaluate, games, report, summarize

CLOSE_SPLIT = Split(explore=set(range(2015, 2023)), extra={2023}, holdout={2026, 2027})
DK_SPLIT = Split(explore={2026}, extra=set(), holdout={2027})
DK_OPEN_SPLIT = Split(explore={2026}, extra=set(), holdout={2027}, line="open")


def side_of(cond_h, cond_a):
    def pick(g):
        h, a = cond_h(g), cond_a(g)
        return "h" if h and not a else "a" if a and not h else None
    return pick


def team(cond):
    """cond(own_spread, venue, g) evaluated for each team; spot on the one that meets it."""
    return side_of(lambda g: cond(g["close_spread"], 0 if g["neutral"] else 1, g),
                   lambda g: cond(-g["close_spread"], 0 if g["neutral"] else -1, g))


def team_open(cond):
    return side_of(lambda g: g["open_spread"] is not None and cond(g["open_spread"], 0 if g["neutral"] else 1, g, "h"),
                   lambda g: g["open_spread"] is not None and cond(-g["open_spread"], 0 if g["neutral"] else -1, g, "a"))


def S(name, cond, idea="", group="shape"):
    return Spot(name, "spread", team(cond), group, idea)


def T(name, cond, idea="", group="total"):
    return Spot(name, "total", cond, group, idea)


CLOSE_SPOTS = [
    S("home fav 20+", lambda s, v, g: v == 1 and s <= -20, "public lays big home numbers"),
    S("fav 10 to 19.5", lambda s, v, g: -19.5 <= s <= -10, ""),
    S("fav 25+ (any site)", lambda s, v, g: s <= -25, "garbage time / backdoor"),
    S("road fav 7+", lambda s, v, g: v == -1 and s <= -7, ""),
    S("home dog (any)", lambda s, v, g: v == 1 and s > 0, "classic home-dog edge"),
    S("home dog +1 to +5", lambda s, v, g: v == 1 and 1 <= s <= 5, ""),
    S("home dog +5.5 to +10", lambda s, v, g: v == 1 and 5.5 <= s <= 10, ""),
    S("home dog +10.5+", lambda s, v, g: v == 1 and s >= 10.5, ""),
    S("home dog in conference play", lambda s, v, g: v == 1 and s > 0 and g["conf_game"], "familiarity"),
    S("pick'em home (|s|<=1)", lambda s, v, g: v == 1 and abs(s) <= 1, ""),
    S("fav -2.5 to -3.5 (around 3)", lambda s, v, g: -3.5 <= s <= -2.5, "key number"),
    S("fav exactly -3", lambda s, v, g: s == -3, "key number"),
    S("fav -3.5", lambda s, v, g: s == -3.5, "hook past 3"),
    S("fav -4 to -4.5", lambda s, v, g: -4.5 <= s <= -4, "late-foul number"),
    S("fav -6.5 to -7.5 (around 7)", lambda s, v, g: -7.5 <= s <= -6.5, "key number"),
    S("fav laying a half-point hook (x.5)", lambda s, v, g: s < 0 and s % 1 == 0.5, ""),
    S("neutral fav", lambda s, v, g: v == 0 and s < 0, "no home court to price"),
    S("neutral fav 10+", lambda s, v, g: v == 0 and s <= -10, ""),
    S("Nov home fav", lambda s, v, g: g["month"] == 11 and v == 1 and s < 0, "early-season buy games"),
    S("Nov dog", lambda s, v, g: g["month"] == 11 and s > 0, ""),
    S("Feb-Mar home fav in conf", lambda s, v, g: g["month"] in (2, 3) and v == 1 and s < 0 and g["conf_game"], ""),
    S("March dog", lambda s, v, g: g["month"] == 3 and s > 0, ""),
    S("Saturday road fav", lambda s, v, g: g["weekday"] == 5 and v == -1 and s < 0, "public Saturday"),
    S("dog 8+ in a low total (<=130)", lambda s, v, g: s >= 8 and g["close_total"] is not None and g["close_total"] <= 130,
      "fewer possessions = fewer points to cover"),
    S("fav 8+ in a high total (>=155)", lambda s, v, g: s <= -8 and g["close_total"] is not None and g["close_total"] >= 155,
      "more possessions = favorite's edge grows"),
    T("total <= 125", lambda g: g["close_total"] <= 125, "extreme low"),
    T("total 125.5-130", lambda g: 125.5 <= g["close_total"] <= 130, ""),
    T("total >= 155", lambda g: g["close_total"] >= 155, "extreme high"),
    T("total >= 160", lambda g: g["close_total"] >= 160, ""),
    T("big spread 20+", lambda g: abs(g["close_spread"]) >= 20, "garbage time"),
    T("pick'em games (|s|<=2)", lambda g: abs(g["close_spread"]) <= 2, "late fouling"),
    T("neutral site", lambda g: g["neutral"], "shooting background"),
    T("conf game Feb-Mar", lambda g: g["conf_game"] and g["month"] in (2, 3), ""),
    T("November", lambda g: g["month"] == 11, "early totals"),
    T("total ends .0 (whole number)", lambda g: g["close_total"] % 1 == 0, ""),
]


def moved(g, k="spread"):
    o, c = g[f"open_{k}"], g[f"close_{k}"]
    return None if o is None or c is None else c - o


def move_spot(name, lo, hi, idea=""):
    """Spot on the team the spread moved TOWARD (its number got worse), move size in [lo, hi]."""
    def pick(g):
        m = moved(g)
        if m is None or not (lo <= abs(m) <= hi):
            return None
        return "h" if m < 0 else "a"
    return Spot(name, "spread", pick, "move", idea)


def tmove_spot(name, lo, hi, direction):
    def pick(g):
        m = moved(g, "total")
        return m is not None and lo <= m * direction <= hi
    return Spot(name, "total", pick, "move", "")


def _juice(g, s, when="close"):
    k = {"h": "home", "a": "away"}[s]
    return g[f"{when}_{k}_price"]


def juiced(when, thresh):
    """Spot on the side the book charges more for (price <= thresh, other side >= -105)."""
    def pick(g):
        ph, pa = _juice(g, "h", when), _juice(g, "a", when)
        if ph is None or pa is None:
            return None
        if ph <= thresh and pa >= -105:
            return "h"
        if pa <= thresh and ph >= -105:
            return "a"
        return None
    return pick


def juice_shift(g):
    """Spread unchanged open->close, but one side's price got 10+ cents dearer: spot on it."""
    if moved(g) != 0 or g["open_home_price"] is None or g["close_home_price"] is None:
        return None
    dh = g["close_home_price"] - g["open_home_price"]
    da = g["close_away_price"] - g["open_away_price"]
    if dh <= -10 and da >= 0:
        return "h"
    if da <= -10 and dh >= 0:
        return "a"
    return None


def flipped(g):
    o, c = g["open_spread"], g["close_spread"]
    if o is None or o * c >= 0:
        return None
    return "h" if c < 0 else "a"  # spot on the new favorite


def toward_dog(g):
    """Line moved toward the dog (fav number shrank) by 1+, fav unchanged: spot on the dog."""
    m, c = moved(g), g["close_spread"]
    if m is None or abs(m) < 1 or g["open_spread"] * c <= 0:
        return None
    if c < 0 and m > 0:   # home fav, home number shrank
        return "a"
    if c > 0 and m < 0:   # away fav, away number shrank
        return "h"
    return None


def both_moves(spread_dir, total_dir):
    """Spread moved 1+ toward home (spread_dir=1) or away (-1) AND total moved 1+ up/down."""
    def pick(g):
        m, t = moved(g), moved(g, "total")
        if m is None or t is None or abs(m) < 1 or abs(t) < 1:
            return None
        if (m < 0) == (spread_dir == 1) and (t > 0) == (total_dir == 1):
            return "h" if m < 0 else "a"
        return None
    return pick


MOVE_SPOTS = [
    move_spot("spread moved 0.5-1 toward team", 0.5, 1),
    move_spot("spread moved 1.5-2 toward team", 1.5, 2),
    move_spot("spread moved 2.5-3.5 toward team", 2.5, 3.5),
    move_spot("spread moved 4+ toward team", 4, 99, "steam / injury news"),
    Spot("favorite flipped (spot on new fav)", "spread", flipped, "move", "big news"),
    Spot("line moved toward the dog 1+ (spot on dog)", "spread", toward_dog, "move", "reverse move / sharp dog"),
    Spot("spread toward home & total up", "spread", both_moves(1, 1), "move", "team news?"),
    Spot("spread toward home & total down", "spread", both_moves(1, -1), "move", ""),
    Spot("spread toward away & total up", "spread", both_moves(-1, 1), "move", ""),
    Spot("spread toward away & total down", "spread", both_moves(-1, -1), "move", "away star out?"),
    Spot("no spread move, juice shifted 10c+ (spot on dear side)", "spread", juice_shift, "price", "book shading"),
    Spot("close juice -120 or worse vs -105+", "spread", juiced("close", -120), "price", "book wants the other side?"),
    tmove_spot("total up 1-2", 1, 2, 1), tmove_spot("total up 2.5-4", 2.5, 4, 1), tmove_spot("total up 4.5+", 4.5, 99, 1),
    tmove_spot("total down 1-2", 1, 2, -1), tmove_spot("total down 2.5-4", 2.5, 4, -1),
    tmove_spot("total down 4.5+", 4.5, 99, -1),
    Spot("total juice: over priced -120+", "total",
         lambda g: g["close_over_price"] is not None and g["close_over_price"] <= -120, "price"),
    Spot("total juice: under priced -120+", "total",
         lambda g: g["close_under_price"] is not None and g["close_under_price"] <= -120, "price"),
]

# Rules a bettor can see at the open (no close info): graded at the open with CLV.
OPEN_SPOTS = [
    Spot("open: juice -120 or worse vs -105+", "spread", juiced("open", -120), "price", "book shading at open"),
    Spot("open: home dog", "spread", team_open(lambda s, v, g, k: v == 1 and s > 0), "open", ""),
    Spot("open: home fav 10+", "spread", team_open(lambda s, v, g, k: v == 1 and s <= -10), "open", ""),
    Spot("open: big fav 20+", "spread", team_open(lambda s, v, g, k: s <= -20), "open", ""),
    Spot("open: neutral fav", "spread", team_open(lambda s, v, g, k: v == 0 and s < 0), "open", ""),
    Spot("open: total <= 130", "total", lambda g: g["open_total"] is not None and g["open_total"] <= 130, "open"),
    Spot("open: total >= 155", "total", lambda g: g["open_total"] is not None and g["open_total"] >= 155, "open"),
    Spot("open: over juiced -120+", "total",
         lambda g: g["open_over_price"] is not None and g["open_over_price"] <= -120, "price"),
    Spot("open: under juiced -120+", "total",
         lambda g: g["open_under_price"] is not None and g["open_under_price"] <= -120, "price"),
]


def describe(rows):
    """C: descriptive tables (not bet rules)."""
    print("\n--- Data check: closing spreads that fit the result far better with the sign flipped ---")
    print("  (|margin - spread| + 6 < |margin + spread|, spreads 6+; ~10% happens by chance)")
    for s in sorted({g["season"] for g in rows}):
        line = f"  {s}:"
        for neu in (False, True):
            gs = [g for g in rows if g["season"] == s and g["neutral"] == neu and abs(g["close_spread"]) >= 6]
            flip = sum(abs(g["margin"] - g["close_spread"]) + 6 < abs(g["margin"] + g["close_spread"]) for g in gs)
            line += f"  {'neutral' if neu else 'home/away'} {flip / max(1, len(gs)):.0%} of {len(gs):<5}"
        print(line, "", {g["book"] for g in rows if g["season"] == s} - {""})
    print("\n--- How sharp is the close, by month (all seasons with a close) ---")
    print(f"  {'month':>5} {'games':>6} {'|miss| spread':>13} {'|miss| total':>12} {'home cover':>10} "
          f"{'fav cover':>9} {'over':>6}")
    by = defaultdict(list)
    for g in rows:
        by[g["month"]].append(g)
    for m in (11, 12, 1, 2, 3, 4):
        gs = by.get(m, [])
        if not gs:
            continue
        ms = [abs(g["margin"] + g["close_spread"]) for g in gs]
        mt = [abs(g["points"] - g["close_total"]) for g in gs if g["close_total"] is not None]
        hc = summarize([b for g in gs if not g["neutral"] for b in [bet(g, "spread", "h")] if b])
        fc = summarize([b for g in gs if g["close_spread"] != 0
                        for b in [bet(g, "spread", "h" if g["close_spread"] < 0 else "a")] if b])
        ov = summarize([b for g in gs for b in [bet(g, "total", "o")] if b])
        print(f"  {m:>5} {len(gs):>6} {st.mean(ms):>13.2f} {st.mean(mt):>12.2f} {hc['win']:>10.1%} "
              f"{fc['win']:>9.1%} {ov['win']:>6.1%}")

    dk = [g for g in rows if g["open_spread"] is not None]
    if not dk:
        return
    print(f"\n--- DraftKings open vs close ({len(dk)} games, seasons {sorted({g['season'] for g in dk})}) ---")
    ms = [abs(g["margin"] + g["open_spread"]) for g in dk]
    mc = [abs(g["margin"] + g["close_spread"]) for g in dk]
    ts = [abs(g["points"] - g["open_total"]) for g in dk if g["open_total"] is not None]
    tc = [abs(g["points"] - g["close_total"]) for g in dk if g["open_total"] is not None]
    print(f"  spread |miss|: open {st.mean(ms):.2f}  close {st.mean(mc):.2f};  total |miss|: open {st.mean(ts):.2f}"
          f"  close {st.mean(tc):.2f}")
    print("  by month: mean |spread move|, share of games that moved, open/close |miss|")
    for m in (11, 12, 1, 2, 3, 4):
        gs = [g for g in dk if g["month"] == m]
        if not gs:
            continue
        mv = [abs(moved(g)) for g in gs]
        print(f"    {m:>2}: n={len(gs):<5} |move| {st.mean(mv):.2f}  moved {sum(x > 0 for x in mv) / len(gs):.0%}  "
              f"open {st.mean(abs(g['margin'] + g['open_spread']) for g in gs):.2f}  "
              f"close {st.mean(abs(g['margin'] + g['close_spread']) for g in gs):.2f}")
    print("  cover rate of the side the spread moved TOWARD, by move size (season by season)")
    for lo, hi in ((0.5, 1), (1.5, 2), (2.5, 3.5), (4, 99)):
        for s in sorted({g["season"] for g in dk}):
            gs = [g for g in dk if g["season"] == s and lo <= abs(moved(g)) <= hi]
            at_close = summarize([b for g in gs for b in [bet(g, "spread", "h" if moved(g) < 0 else "a")] if b])
            at_open = summarize([b for g in gs for b in [bet(g, "spread", "h" if moved(g) < 0 else "a", "open")] if b])
            if at_close["n"]:
                print(f"    move {lo}-{hi if hi < 99 else '+'} {s}: at close {at_close['win']:.1%} n={at_close['n']:<4}"
                      f"  at open {at_open['win']:.1%} (hindsight: needs the move known)")
    print("  over rate when the total moved up / down (at the close)")
    for s in sorted({g["season"] for g in dk}):
        for d, nm in ((1, "up"), (-1, "down")):
            gs = [g for g in dk if g["season"] == s and moved(g, "total") is not None and moved(g, "total") * d >= 2]
            r = summarize([b for g in gs for b in [bet(g, "total", "o" if d == 1 else "u")] if b])
            if r["n"]:
                print(f"    {s} total {nm} 2+: bet the move at close {r['win']:.1%} n={r['n']}")
    print("  no-vig closing price vs result (spread): does the dearer side cover more than its price says?")
    buckets = defaultdict(lambda: [0, 0, 0.0])
    for g in dk:
        ph, pa = g["close_home_price"], g["close_away_price"]
        if ph is None or pa is None:
            continue
        imp = lambda p: -p / (-p + 100) if p < 0 else 100 / (p + 100)
        qh = imp(ph) / (imp(ph) + imp(pa))
        b = bet(g, "spread", "h")
        if not b:
            continue
        k = "home dearer (nv>=52%)" if qh >= 0.52 else "away dearer (nv<=48%)" if qh <= 0.48 else "near even"
        buckets[k][0] += 1
        buckets[k][1] += b["win"]
        buckets[k][2] += qh
    for k, (n, w, q) in sorted(buckets.items()):
        print(f"    {k:<24} n={n:<5} home covers {w / n:.1%}  price says {q / n:.1%}")


def main():
    rows = [g for g in games() if g["close_spread"] is not None]
    seasons = sorted({g["season"] for g in rows})
    print(f"{len(rows)} games with a closing line, seasons {seasons}. Break-even 52.38%.")
    shapes = evaluate(CLOSE_SPOTS, [g for g in rows if g["close_total"] is not None], CLOSE_SPLIT)
    report(shapes, "A. closing-line shapes (explore 2015-22, 2023 apart, holdout 2026-27)", "market_shapes.csv")
    dk = [g for g in rows if g["open_spread"] is not None and g["close_total"] is not None and g["open_total"] is not None]
    print(f"\nDraftKings games with open+close: {len(dk)}; by season "
          f"{ {s: sum(g['season'] == s for g in dk) for s in sorted({g['season'] for g in dk})} }")
    neutral = [sp for sp in CLOSE_SPOTS if sp.market == "spread" and "neutral" in sp.name]
    nres = evaluate(neutral, dk, DK_SPLIT, min_n=40)
    report(nres, "A2. neutral-site spreads, DraftKings only (explore 2026, holdout 2027)", "market_neutral.csv")
    moves = evaluate(MOVE_SPOTS, dk, DK_SPLIT, min_n=40)
    report(moves, "B1. moves and prices, bet at the close (explore 2026, holdout 2027)", "market_moves.csv")
    opens = evaluate(OPEN_SPOTS, dk, DK_OPEN_SPLIT, min_n=40)
    report(opens, "B2. open-visible rules, bet at the open (explore 2026, holdout 2027)", "market_open.csv")
    describe(rows)


if __name__ == "__main__":
    main()
