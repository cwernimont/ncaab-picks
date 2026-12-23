"""How far can the number slip before an opener bet stops being worth it? Sets the "skip at" line in the
phone alerts (#44). Not a search for an edge: it reprices the replay's own candidate bets.

    python -m lab.studies.alert_limits
"""
from collections import defaultdict

from lab.studies import honest_opener as HO
from lab.studies import shadow_replay as SR
from lab.studies.clv_value import boot, pct
from quant.betting import markets, shadow
from quant.betting.alerts import dearer

SLIPS = (0.0, 0.5, 1.0, 1.5)
DEARER = (0, 5, 10, 15)  # cents worse on the price, the number unchanged


def main() -> None:
    rules = [r for r in HO.rules() if r.status in ("candidate", "live")]
    games, by = {g["game_id"]: g for g in SR.rows()}, defaultdict(list)
    for b in HO.open_bets(rules):
        if b["worth"] is None:
            continue
        c = SR._line(games[b["game_id"]], "close")
        close, cp = shadow.side_line(c, b["market"], b["side"]), shadow.side_price(c, b["side"])
        worse = 1 if b["side"] == "over" else -1
        for s in SLIPS:
            b[f"n{s}"] = markets.value_at_close(b["market"], b["side"], b["line"] + worse * s, b["price"], close, cp)
        for d in DEARER:
            b[f"p{d}"] = markets.value_at_close(b["market"], b["side"], b["line"], dearer(b["price"], d), close, cp)
        by[b["rule"]].append(b)
    for r in rules:
        R = by[r.id]
        if not R:
            continue
        print(f"\n{r.id}  {len(R)} bets, worth at the close if the bet is placed at ...")
        for key, name in [(f"n{s}", f"{s:g} worse number") for s in SLIPS] + [(f"p{d}", f"{d} cents dearer") for d in DEARER[1:]]:
            print(f"  {name:<18}" + "  ".join(f"{label} {pct(boot(X, lambda b, key=key: b[key]))}" for label, X in
                                              (("2026", [b for b in R if b["season"] == 2026]), ("2027", [b for b in R if b["season"] == 2027]), ("both", R)) if len(X) > 1))


if __name__ == "__main__":
    main()
