"""Hypothesis: when a fast team meets a slow one, the market sets the total off the
average pace, but the slow team controls tempo more often, so unders hit.

Rule tested: in games with a large tempo gap, bet the under at the first line we saw.
Compared against the same rule in games with a small tempo gap. Answered on six seasons in
lab/findings/2026-12-23-issue-queue.md (dead); kept as the shortest example of a study.
"""
from lab.kit import load_rows, score, show, split

GAP = 5.0  # possessions per 40 minutes


def bets(rows):
    out = {"big gap": [], "small gap": []}
    for r in rows:
        t = r["first"].get("total")
        if t is None or r["total"] == t:
            continue
        gap = abs(r["ratings"]["home"]["adjt"] - r["ratings"]["away"]["adjt"])
        out["big gap" if gap >= GAP else "small gap"].append({"win": r["total"] < t})
    return out


def main():
    rows = load_rows()
    explore, holdout = split(rows)
    print(f"Tempo mismatch → unders  ({len(rows)} games; explore {len(explore)}, holdout {len(holdout)})")
    for name, part in (("explore", explore), ("holdout", holdout)):
        print(name)
        for label, b in bets(part).items():
            show(f"under, {label}", score(b))


if __name__ == "__main__":
    main()
