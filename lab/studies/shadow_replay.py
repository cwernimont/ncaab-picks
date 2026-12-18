"""Replay every shadow-book rule (quant/betting/shadow.py) over 2026 and 2027 to date.

Same code path as the live book: shadow.Teams builds each team's context from earlier
games only, shadow.view / shadow.fire decide the bet, quant.betting.markets grades it at
DraftKings' real price. Lines are strategy_replay's cleaned rows (flipped opens blanked,
suspect closes dropped). Replay entry points: open = DraftKings' open, pregame and close
= the close (the game log has no pregame line), so a pregame rule's replay CLV is 0.

Holdout: a rule found on 2026 data only is judged on 2027; one found on 2015-23 is judged
on both. The #5 guard is measured at several thresholds on every rule.

    python -m lab.studies.shadow_replay            # print the table
    python -m lab.studies.shadow_replay --publish  # also write quant/betting/shadow_replay.json
"""
import json
import sys
from collections import defaultdict
from datetime import date

from lab.studies.strategy_replay import load
from quant import config as C
from quant.betting import markets, shadow
from quant.data import gamelog

SEASONS = [2026, 2027]
VETO_STEPS = {"spread": (1.0, 1.5, 2.0, 3.0), "total": (1.5, 2.0, 3.0, 4.0)}


def _line(g: dict, when: str) -> dict:
    return {k: g[f"{when}_{k2}"] for k, k2 in (("home_spread", "spread"), ("home_price", "home_price"),
                                              ("away_price", "away_price"), ("total", "total"),
                                              ("over_price", "over_price"), ("under_price", "under_price"))}


def replay(seasons=SEASONS) -> list[dict]:
    rows = load(seasons)
    by_day = defaultdict(list)
    for g in rows:
        by_day[g["date"]].append(g)
    bets = []
    for season in seasons:
        log = sorted(gamelog.load(season), key=lambda r: (r["date"], r["game_id"]))
        conf = {r["game_id"]: (C.D1_CONFERENCES.get(r["home_conf"], ""), C.D1_CONFERENCES.get(r["away_conf"], ""))
                for r in log}
        T = shadow.Teams()
        i = 0
        for day in sorted({r["date"] for r in log}):
            while i < len(log) and log[i]["date"] < day:
                T.add(log[i])
                i += 1
            for g in by_day.get(day, []):
                hc, ac = conf.get(g["game_id"], ("", ""))
                h, a = T.context(g["home"]), T.context(g["away"])
                for rule in shadow.RULES:
                    when = "open" if rule.entry == "open" else "close"
                    v = shadow.view(day=day, game_id=g["game_id"], home=g["home"], away=g["away"],
                                    neutral=g["neutral"], entry=_line(g, when), opened=_line(g, "open"),
                                    m=g[f"m_{when}"], t=g[f"t_{when}"], h=h, a=a, h_conf=hc, a_conf=ac)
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
                    bets.append({"rule": rule.id, "season": season, "date": day, "side": side, "result": res,
                                 "profit": markets.payout(price) if res == "W" else -1.0 if res == "L" else 0.0,
                                 "clv": clv, "move": shadow.move_against(v, rule.market, side), "market": rule.market})
    return bets


def holdout_seasons(rule, seasons=SEASONS) -> list[int]:
    last = int(rule.explore.split("-")[-1])
    return [s for s in seasons if s > last]


def summarize(bets: list[dict], seasons=SEASONS) -> dict:
    by = defaultdict(list)
    for b in bets:
        by[b["rule"]].append(b)
    out = {}
    for rule in shadow.RULES:
        bs = by[rule.id]
        ho = holdout_seasons(rule, seasons)
        th = C.SHADOW_VETO_MOVE[rule.market]
        out[rule.id] = {
            "seasons": seasons, **shadow.stats(bs),
            "by_season": {str(s): shadow.stats([b for b in bs if b["season"] == s]) for s in seasons},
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


def main() -> None:
    publish = "--publish" in sys.argv
    parity()
    bets = replay()
    out = summarize(bets)
    print(f"\n{len(bets)} replay bets, 2026-2027 to date. Cells: n  win  ROI  CLV (at DraftKings' prices)\n")
    print(f"{'rule':<24}{'entry':<8}{'found on':<11}{'2026':>26}{'2027':>27}{'holdout':>27}  veto kept / vetoed")
    for rule in shadow.RULES:
        r = out[rule.id]
        print(f"{rule.id:<24}{rule.entry:<8}{rule.explore:<11}{_cell(r['by_season']['2026'])} "
              f"{_cell(r['by_season']['2027'])} {_cell(r['holdout'])}  "
              f"{_cell(r['veto']['kept'])} / {_cell(r['veto']['vetoed'])}")
    print("\n#5 guard by threshold (close / pregame rules; open rules never move before entry):")
    by = defaultdict(list)
    for b in bets:
        by[b["rule"]].append(b)
    for rule in shadow.RULES:
        if rule.entry == "open":
            continue
        cells = []
        for th in VETO_STEPS[rule.market]:
            v = [b for b in by[rule.id] if b["move"] is not None and b["move"] >= th]
            k = [b for b in by[rule.id] if not (b["move"] is not None and b["move"] >= th)]
            sv, sk = shadow.stats(v), shadow.stats(k)
            cells.append(f">={th:g}: veto {sv['n']} ROI {sv['roi'] if sv['roi'] is not None else 0:+.1%}"
                         f" | kept ROI {sk['roi'] if sk['roi'] is not None else 0:+.1%}")
        print(f"  {rule.id:<22} " + "   ".join(cells))
    if publish:
        doc = {"made": date.today().isoformat(), "made_by": "python -m lab.studies.shadow_replay --publish",
               "note": "open = DraftKings open; pregame and close = the close. Lines cleaned as strategy_replay.",
               "rules": out}
        C.SHADOW_REPLAY.write_text(json.dumps(doc, indent=1, sort_keys=True) + "\n")
        print(f"\nwrote {C.SHADOW_REPLAY.relative_to(C.ROOT)}")


if __name__ == "__main__":
    main()
