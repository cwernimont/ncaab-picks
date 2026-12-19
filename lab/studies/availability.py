"""Who played: player availability and the #5 "phantom edge" (lab/IDEAS.md, availability).

Our ratings are built from team box scores and don't know who is playing. ESPN's summary
(`summary?event=<id>`, the call the game log already makes) keeps per-player minutes for
finished games in `boxscore.players`. This study fetches them for 2026 and 2027 (cached
under lab/out/players/, 8 workers), builds availability per team-game from earlier games
only, and asks whether an absence in a team's PREVIOUS game (known before the open)
explains model-vs-opener gaps that the market then closes against us.

    python -m lab.studies.availability fetch      # fetch / top up the player boxes
    python -m lab.studies.availability            # the study (fetches first if needed)

Definitions (pre-set in lab/IDEAS.md, not tuned):
- usual minutes: a player's mean minutes over the team's earlier games this season (0 when
  he didn't play), and his share = usual / sum of the team's usual minutes;
- missing minutes in a game: sum of the shares of players who sat (DNP or not listed) or
  played under half their usual minutes, weighted by the shortfall (a player at 40% of his
  usual minutes counts 0.6 of his share);
- key out: a top-2 player by usual minutes, with 3+ team games behind him, sat the game.
"""
import json
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from quant import config as C
from quant.data import espn, gamelog, net

OUT = Path(__file__).resolve().parents[1] / "out" / "players"
SEASONS = [2026, 2027]
MISS_BIG = 0.25   # "big" missing-minutes share
MIN_GAMES = 3     # team games before a player can be "key"


# --- fetch ----------------------------------------------------------------------------------

def parse_players(payload: dict) -> dict | None:
    """{"home": [[athlete id, name, starter, minutes], ...], "away": [...]} from a finished game's
    summary, or None when the shape isn't what we expect (never guessed). Minutes 0 = DNP."""
    comp = ((payload.get("header") or {}).get("competitions") or [{}])[0]
    side = {str(c.get("id")): c.get("homeAway") for c in comp.get("competitors", [])}
    out = {}
    for t in (payload.get("boxscore") or {}).get("players", []):
        ha = side.get(str((t.get("team") or {}).get("id")))
        st = (t.get("statistics") or [{}])[0]
        keys = st.get("keys") or []
        if ha not in ("home", "away") or "minutes" not in keys:
            return None
        k = keys.index("minutes")
        rows = []
        for a in st.get("athletes", []):
            s = a.get("stats") or []
            if a.get("didNotPlay") or not s:
                m = 0
            else:
                try:
                    m = int(s[k])
                except (ValueError, IndexError):
                    return None
            ath = a.get("athlete") or {}
            rows.append([str(ath.get("id")), ath.get("displayName", ""), bool(a.get("starter")), m])
        out[ha] = rows
    if set(out) != {"home", "away"} or not all(sum(r[3] for r in v) >= 150 for v in out.values()):
        return None  # a box without real minutes (some small-school games) is no evidence
    return out


def _fetch(gid: str):
    try:
        return gid, parse_players(json.loads(net.get(espn.SUMMARY.format(id=gid))))
    except Exception as e:  # a failed fetch is logged and retried next time
        return gid, {"error": str(e)[:200]}


def fetch(seasons=SEASONS, workers: int = 8) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for s in seasons:
        f = OUT / f"{s}.jsonl"
        have = {}
        if f.exists():
            for line in f.read_text().splitlines():
                r = json.loads(line)
                have[r["game_id"]] = r
        todo = [r["game_id"] for r in gamelog.load(s)
                if r["game_id"] not in have or (have[r["game_id"]].get("players") or {}).get("error")]
        print(f"{s}: {len(have)} cached, fetching {len(todo)}")
        with ThreadPoolExecutor(workers) as ex:
            for i, (gid, p) in enumerate(ex.map(_fetch, todo), 1):
                have[gid] = {"game_id": gid, "players": p}
                if i % 500 == 0:
                    print(f"  {i}/{len(todo)}", flush=True)
        f.write_text("".join(json.dumps(r) + "\n" for r in have.values()))
        bad = sum(1 for r in have.values() if not r["players"] or "error" in r["players"])
        print(f"{s}: {len(have)} games, {bad} without a usable player box")


def load_players(season: int) -> dict[str, dict]:
    f = OUT / f"{season}.jsonl"
    if not f.exists():
        return {}
    out = {}
    for line in f.read_text().splitlines():
        r = json.loads(line)
        if r["players"] and "error" not in r["players"]:
            out[r["game_id"]] = r["players"]
    return out


# --- availability per team-game ---------------------------------------------------------------

def availability(season: int) -> dict[tuple[str, str], dict]:
    """{(game_id, team): {games, miss, key_out, prev_miss, prev_key_out, key_names}} from earlier
    games only (the current game's own minutes are used only for miss/key_out, which are ex post).
    prev_* = the same team's previous game with a usable box (known before this game's open)."""
    log = sorted(gamelog.load(season), key=lambda r: (r["date"], r["game_id"]))
    boxes = load_players(season)
    mins = defaultdict(lambda: defaultdict(float))  # team -> athlete -> minutes so far
    names = {}
    games = defaultdict(int)                         # team games with a usable box
    last = {}
    out = {}
    for r in log:
        box = boxes.get(r["game_id"])
        for side, team in (("home", r["home"]), ("away", r["away"])):
            n = games[team]
            rec = {"games": n, "miss": None, "key_out": None, "key_names": None,
                   "prev_miss": None, "prev_key_out": None}
            if team in last:
                rec["prev_miss"], rec["prev_key_out"] = last[team]
            if box and n >= MIN_GAMES:
                usual = {a: m / n for a, m in mins[team].items()}
                tot = sum(usual.values()) or 1.0
                played = defaultdict(int)
                for a, _, _, m in box[side]:
                    played[a] += m
                miss = sum((u / tot) * max(0.0, 1 - played.get(a, 0) / u)
                           for a, u in usual.items() if u > 0 and played.get(a, 0) < 0.5 * u)
                top2 = sorted(usual, key=usual.get, reverse=True)[:2]
                out_ = [a for a in top2 if played.get(a, 0) == 0]
                rec.update(miss=miss, key_out=bool(out_), key_names=[names.get(a) for a in out_])
                last[team] = (miss, bool(out_))
            elif box:
                last[team] = (None, None)
            out[(r["game_id"], team)] = rec
        if box:
            for side, team in (("home", r["home"]), ("away", r["away"])):
                for a, nm, _, m in box[side]:
                    mins[team][a] += m
                    names[a] = nm
                games[team] += 1
    return out


# --- the tests --------------------------------------------------------------------------------

def _stat(bets):
    from quant.betting import shadow
    return shadow.stats(bets)


def _cell(s):
    if not s["n"]:
        return f"{'-':>28}"
    clv = f"{s['clv_mean']:+.2f}" if s["clv_mean"] is not None else "  - "
    return f"{s['n']:>5} {s['win']:.1%} ROI {s['roi']:+6.1%} CLV {clv}"


def _sides(g: dict, market: str, side: str) -> tuple[str, str]:
    """(team the bet backs, the other team) for spreads; for totals both teams, in home/away order."""
    if market == "total":
        return g["home"], g["away"]
    return (g["home"], g["away"]) if side == "home" else (g["away"], g["home"])


def moves(av: dict, rows: list[dict]) -> None:
    """Test 1: model side at DraftKings' open, does the open->close move go against it more often
    when the backed team (or the opponent) had a key player out in its previous game?"""
    print("\n== 1. Open->close move against the model's side at the open, by previous-game availability ==")
    print("   (model = edge projection, walk-forward, calibrated to the slate's opening lines; every game"
          " with an open and a close; move > 0 = against the model)")
    for market in ("spread", "total"):
        buckets = defaultdict(list)
        for g in rows:
            m, t = g.get("em_open"), g.get("et_open")
            if market == "spread":
                o, c = g["open_spread"], g["close_spread"]
                if m is None or o is None or c is None:
                    continue
                gap = m + o  # model margin minus the market's (home) margin
                if abs(gap) < 1:
                    continue
                side = "home" if gap > 0 else "away"
                mv = (c - o) if side == "home" else (o - c)  # home spread rising = home less favoured
            else:
                o, c = g["open_total"], g["close_total"]
                if t is None or o is None or c is None:
                    continue
                gap = t - o
                if abs(gap) < 1:
                    continue
                side = "over" if gap > 0 else "under"
                mv = (o - c) if side == "over" else (c - o)
            us, them = _sides(g, market, side)
            a_us, a_them = av.get((g["game_id"], us), {}), av.get((g["game_id"], them), {})
            if market == "spread":
                ko_us, ko_them = a_us.get("prev_key_out"), a_them.get("prev_key_out")
                mm_us = a_us.get("prev_miss")
                if ko_us is None or ko_them is None:
                    continue
                key = ("our side key out" if ko_us and not ko_them else "opponent key out" if ko_them and not ko_us
                       else "both" if ko_us else "neither")
                big = "our side missing 25%+" if (mm_us or 0) >= MISS_BIG else None
            else:
                if a_us.get("prev_key_out") is None or a_them.get("prev_key_out") is None:
                    continue
                ko = a_us["prev_key_out"] or a_them["prev_key_out"]
                key = f"{side}, a key player out" if ko else f"{side}, none out"
                big = None
            for k in filter(None, (key, big, "all")):
                buckets[k].append((mv, abs(gap)))
        print(f"  {market}:")
        for k in sorted(buckets, key=lambda k: (k != "all", k)):
            v = buckets[k]
            n = len(v)
            mean = sum(x for x, _ in v) / n
            sd = (sum((x - mean) ** 2 for x, _ in v) / max(1, n - 1)) ** 0.5
            against = sum(x > 0 for x, _ in v) / n
            toward = sum(x < 0 for x, _ in v) / n
            gap = sum(g for _, g in v) / n
            print(f"    {k:<28} n {n:>5}  move {mean:+.2f} ±{1.96 * sd / n ** 0.5:.2f}  against {against:.1%}"
                  f"  toward {toward:.1%}  mean gap {gap:.1f}")


def rules(av: dict, bets: list[dict], rowsby: dict) -> None:
    """Test 2: edge rules at the open, kept vs dropped when the backed team had a key player out
    (or 25%+ missing minutes) in its previous game; plus the opponent and the oracle splits."""
    print("\n== 2. Edge rules at DraftKings' open (shadow_replay, walk-forward edge model), by availability ==")
    for rid in sorted({b["rule"] for b in bets}):
        bs = [b for b in bets if b["rule"] == rid]
        market = bs[0]["market"]
        print(f"  {rid}:  all {_cell(_stat(bs))}")
        splits = defaultdict(list)
        for b in bs:
            g = rowsby[b["game_id"]]
            us, them = _sides(g, market, b["side"])
            a_us, a_them = av.get((g["game_id"], us), {}), av.get((g["game_id"], them), {})
            if a_us.get("prev_key_out") is None or a_them.get("prev_key_out") is None:
                splits["(no availability: early season / no box)"].append(b)
                continue
            if market == "spread":
                pk = "prev game: our side key out" if a_us["prev_key_out"] else "prev game: our side none out"
                splits[pk].append(b)
                splits["prev game: opponent key out" if a_them["prev_key_out"] else
                       "prev game: opponent none out"].append(b)
                splits["prev game: our side miss 25%+" if (a_us["prev_miss"] or 0) >= MISS_BIG else
                       "prev game: our side miss <25%"].append(b)
                if a_us.get("key_out") is not None:
                    splits["ORACLE this game: our side key out" if a_us["key_out"] else
                           "ORACLE this game: our side none out"].append(b)
                    splits["ORACLE this game: opp key out" if a_them["key_out"] else
                           "ORACLE this game: opp none out"].append(b)
            else:
                ko = a_us["prev_key_out"] or a_them["prev_key_out"]
                splits[f"prev game: a key player out ({b['side']})" if ko else
                       f"prev game: none out ({b['side']})"].append(b)
                splits["prev game: a key player out" if ko else "prev game: none out"].append(b)
                if a_us.get("key_out") is not None and a_them.get("key_out") is not None:
                    o = a_us["key_out"] or a_them["key_out"]
                    splits[f"ORACLE this game: a key out ({b['side']})" if o else
                           f"ORACLE this game: none out ({b['side']})"].append(b)
        for k in sorted(splits):
            s = splits[k]
            by = " | ".join(f"{yr} {_cell(_stat([b for b in s if b['season'] == yr]))}" for yr in SEASONS)
            print(f"    {k:<44} {_cell(_stat(s))}   [{by}]")


def market(av: dict, rows: list[dict]) -> None:
    """Test 3, no model: does the market price absences? Bet on the team with a key player out
    (prev game = known before the open; ORACLE = out this game, ex post) and under when anyone is,
    at DraftKings' open and close and their prices."""
    from quant.betting import markets
    print("\n== 3. Market only: ATS / totals when a key player is out, at DraftKings' open and close ==")
    for label, k in (("prev game", "prev_key_out"), ("ORACLE this game", "key_out")):
        for when in ("open", "close"):
            sp, un, un_none = [], [], []
            for g in rows:
                h, a = av.get((g["game_id"], g["home"]), {}), av.get((g["game_id"], g["away"]), {})
                if h.get(k) is None or a.get(k) is None:
                    continue
                line = g[f"{when}_spread"]
                if line is not None and h[k] != a[k]:
                    side = "home" if h[k] else "away"
                    ln = line if side == "home" else -line
                    price = g[f"{when}_{side}_price"] or C.DEFAULT_PRICE
                    res = markets.grade("spread", side, ln, g["h_pts"], g["a_pts"])
                    sp.append({"result": res, "clv": None, "season": g["season"],
                               "profit": markets.payout(price) if res == "W" else -1.0 if res == "L" else 0.0})
                tot = g[f"{when}_total"]
                if tot is not None:
                    price = g[f"{when}_under_price"] or C.DEFAULT_PRICE
                    res = markets.grade("total", "under", tot, g["h_pts"], g["a_pts"])
                    b = {"result": res, "clv": None, "season": g["season"],
                         "profit": markets.payout(price) if res == "W" else -1.0 if res == "L" else 0.0}
                    (un if (h[k] or a[k]) else un_none).append(b)
            for name, bs in ((f"back the team with a key out ({when})", sp),
                             (f"under, a key player out ({when})", un), (f"under, none out ({when})", un_none)):
                by = " | ".join(f"{yr} {_cell(_stat([b for b in bs if b['season'] == yr]))}" for yr in SEASONS)
                print(f"  {label + ': ' + name:<58} {_cell(_stat(bs))}   [{by}]")


def fade(av: dict, rows: list[dict]) -> None:
    """Found in test 3 (not pre-registered): fade the team whose top-2 player sat its previous game,
    at DraftKings' open and close and prices, with the splits used to judge it."""
    from quant.betting import markets
    print("\n== 4. Post hoc: fade the team with a key player out in its previous game ==")
    for name, cond in (("key out", lambda r: bool(r["prev_key_out"])),
                       ("missing 25%+", lambda r: (r["prev_miss"] or 0) >= MISS_BIG)):
        for when in ("open", "close"):
            out = defaultdict(list)
            for g in rows:
                h, a = av.get((g["game_id"], g["home"]), {}), av.get((g["game_id"], g["away"]), {})
                if h.get("prev_key_out") is None or a.get("prev_key_out") is None or g[f"{when}_spread"] is None:
                    continue
                ch, ca = cond(h), cond(a)
                if ch == ca:
                    continue
                side = "away" if ch else "home"
                ln = g[f"{when}_spread"] if side == "home" else -g[f"{when}_spread"]
                price = g[f"{when}_{side}_price"] or C.DEFAULT_PRICE
                res = markets.grade("spread", side, ln, g["h_pts"], g["a_pts"])
                o, c = g["open_spread"], g["close_spread"]
                clv = None if when != "open" or o is None or c is None else (o - c) if side == "home" else (c - o)
                b = {"result": res, "clv": clv, "profit": markets.payout(price) if res == "W" else -1.0 if res == "L" else 0.0}
                m = g["date"][5:7]
                per = "2027 (Nov-Dec)" if g["season"] == 2027 else (
                    "2026 Nov-Dec" if m in ("11", "12") else "2026 Jan-Feb" if m in ("01", "02") else "2026 Mar+")
                flagged = h if ch else a
                for k in ("all", per, "flagged team at home" if side == "away" else "flagged team away",
                          None if flagged.get("key_out") is None else
                          "...player out again (ex post)" if flagged["key_out"] else "...player back (ex post)"):
                    if k:
                        out[k].append(b)
            print(f"  fade {name} @ {when}:")
            for k in sorted(out, key=lambda k: (k != "all", k)):
                print(f"    {k:<32} {_cell(_stat(out[k]))}")


def persistence(av: dict) -> None:
    """How often a key player out last game is out again (and vice versa): what the previous game
    tells us about this one."""
    n = both = was = now = 0
    for (gid, team), r in av.items():
        if r["prev_key_out"] is None or r["key_out"] is None:
            continue
        n += 1
        was += r["prev_key_out"]
        now += r["key_out"]
        both += r["prev_key_out"] and r["key_out"]
    print(f"  team-games with both {n}: key out last game {was} ({was / n:.1%}), this game {now} ({now / n:.1%}); "
          f"out again given out last game {both / max(1, was):.1%}; out now given in last game "
          f"{(now - both) / max(1, n - was):.1%}")


def main() -> None:
    args = sys.argv[1:]
    if "fetch" in args or not all((OUT / f"{s}.jsonl").exists() for s in SEASONS):
        fetch()
        if "fetch" in args:
            return
    from lab.studies import shadow_replay
    from quant.betting import shadow

    av = {}
    for s in SEASONS:
        a = availability(s)
        av.update(a)
        print(f"\n{s}: availability for {sum(r['key_out'] is not None for r in a.values())} of {len(a)} team-games")
        persistence(a)
        miss = [r["miss"] for r in a.values() if r["miss"] is not None]
        print(f"  missing minutes: mean {sum(miss) / len(miss):.1%}, 25%+ in {sum(m >= MISS_BIG for m in miss) / len(miss):.1%}")
    rows = shadow_replay.rows()
    rowsby = {g["game_id"]: g for g in rows}
    moves(av, rows)
    market(av, rows)
    fade(av, rows)
    ids = ["edge-spread-open", "edge-total-open", "edge-spread-first", "edge-total-first"]
    bets = shadow_replay.replay(rules=[shadow.BY_ID[i] for i in ids])
    rules(av, bets, rowsby)


if __name__ == "__main__":
    main()
