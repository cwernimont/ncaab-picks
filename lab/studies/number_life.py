"""How long does an ordinary opening number last? (pre-registered in lab/IDEAS.md; the same file on both desks)

A count from our own quotes. No bet, result or closing line is read, and games with a higher-confidence
bet are left out: another registered test reads those once.

    python -m lab.studies.number_life

Write-up: lab/findings/2026-12-30-number-life.md. Standard library only.
"""
import json
import random
from collections import defaultdict
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from quant import config as C
from quant.betting import shadow

START = datetime(2026, 12, 23, 15, tzinfo=ZoneInfo("America/New_York"))  # 3-minute looks from here
MINUTES = (5, 10, 15, 30, 60, 120)
FIELDS = {"spread": ("home_spread", "home_price", "away_price"), "total": ("total", "over_price", "under_price")}


def when(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def evening(t: datetime) -> bool:
    lo, hi = C.DESK_EVENING
    return (t.astimezone(START.tzinfo).hour - lo) % 24 < hi - lo


def numbers() -> tuple[list[dict], int]:
    """Every opening number: its day, market and, for each wait, (number still there, price too); and how many games were left out."""
    sure, out, skipped = {(p.date, p.game_id) for p in shadow.load() if p.confident}, [], 0
    for path in sorted((C.DATA / "snapshots").glob("2026-12-*.json")) + sorted((C.DATA / "snapshots").glob("2027-*.json")):
        day = json.loads(path.read_text())
        for gid, g in day["games"].items():
            hist = [q for q in g["lines"].get("history") or [] if q.get("at")]
            for market, (num, *prices) in FIELDS.items():
                seen = [q for q in hist if q.get(num) is not None]
                if not seen or (t0 := when(seen[0]["at"])) < START or not evening(t0):
                    continue
                if (day["date"], gid) in sure:
                    skipped += market == "spread"
                    continue
                tip, still = when(g["tipoff"]), {}
                for m in MINUTES:
                    if t0 + timedelta(minutes=m) < tip:
                        q = [q for q in seen if when(q["at"]) <= t0 + timedelta(minutes=m)]
                        still[m] = (all(x[num] == seen[0][num] for x in q), all(x[k] == seen[0][k] for x in q for k in (num, *prices)))
                out.append({"posted": t0.astimezone(START.tzinfo).date().isoformat(), "market": market, "still": still})
    return out, skipped


def share(xs: list[dict], m: int, which: int = 0) -> str:
    days = defaultdict(lambda: [0, 0])
    for x in xs:
        if m in x["still"]:
            days[x["posted"]][0] += x["still"][m][which]
            days[x["posted"]][1] += 1
    v, rng, sims = list(days.values()), random.Random(1230), []
    if not v:
        return "-"
    for _ in range(4000):
        k, n = map(sum, zip(*rng.choices(v, k=len(v))))
        sims.append(k / n)
    sims.sort()
    k, n = map(sum, zip(*v))
    return f"{k / n:6.1%} [{sims[100]:.0%}, {sims[3899]:.0%}] {n:>4}"


def main() -> None:
    xs, skipped = numbers()
    print(f"{len(xs)} opening numbers on {len({x['posted'] for x in xs})} evenings; {skipped} games with a higher-confidence bet left out\n")
    print(f"{'minutes':<9}{'both':<26}{'spreads':<26}{'totals':<26}{'number and price':<26}")
    for m in MINUTES:
        cells = [share(xs, m), *(share([x for x in xs if x["market"] == k], m) for k in FIELDS), share(xs, m, 1)]
        print(f"{m:<9}" + "".join(f"{c:<26}" for c in cells))


if __name__ == "__main__":
    main()
