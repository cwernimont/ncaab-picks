"""How often does ESPN refresh DraftKings' prices? Written after `number_life` ran, to check what it can see.
The same file on both desks. No bet or result is read.

    python -m lab.studies.feed_clock

Write-up: lab/findings/2026-12-30-number-life.md. Standard library only.
"""
import json
from collections import Counter

from lab.studies.number_life import FIELDS, START, evening, when
from quant import config as C


def main() -> None:
    gaps, first, games = Counter(), {k: Counter() for k in FIELDS}, 0
    for path in sorted((C.DATA / "snapshots").glob("202[67]-*.json")):
        for g in json.loads(path.read_text())["games"].values():
            hist = [q for q in g["lines"].get("history") or [] if q.get("at")]
            if not hist or when(hist[0]["at"]) < START:
                continue
            games += 1
            for a, b in zip(hist, hist[1:]):
                if evening(when(a["at"])) and evening(when(b["at"])):
                    gaps[round((when(b["at"]) - when(a["at"])).total_seconds() / 60)] += 1
            for market, (num, *_) in FIELDS.items():
                o = (g["lines"].get("open") or {}).get(num)
                if o is not None and hist[0].get(num) is not None and evening(when(hist[0]["at"])):
                    first[market]["same" if o == hist[0][num] else "moved"] += 1
    n = sum(gaps.values())
    on = sum(v for k, v in gaps.items() if k and min(k % 15, -k % 15) <= 1)
    print(f"{games} games, {n} price changes seen between 3 PM and 2 AM ET")
    print(f"within a minute of a multiple of 15 minutes after the change before: {on / n:.1%} (20% if ESPN refreshed all the time)")
    print(f"sooner than 14 minutes after the change before: {sum(v for k, v in gaps.items() if k < 14)}")
    for m, c in first.items():
        print(f"{m}s: the first number we saw was not DraftKings' opening number in {c['moved']} of {sum(c.values())}")


if __name__ == "__main__":
    main()
