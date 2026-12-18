"""Print the outlier board (lab/out/outliers.json, from `python -m lab.scan --board`) as
markdown for the findings write-up, plus the noise calibration from the placebos.

    python -m lab.studies.outlier_board [--top 40] [--all]
"""
import argparse
import json
from collections import Counter

from lab.features import OUT
from lab.scan import BREAK_EVEN


def pct(x):
    return "-" if x is None else f"{x:.1%}"


def era(r):
    if "era_label" not in r:
        return "n/a (no open lines before 2024)" if r["target"].endswith("_open") else "-"
    same = "same side" if r["era_same_direction"] else "flipped"
    return f"{r['era_label']} {pct(r['era_explore_win'])}->{pct(r['era_holdout_win'])} n={r['era_holdout_n']} ({same})"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--top", type=int, default=40)
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args()
    rows = json.loads((OUT / "outliers.json").read_text())
    print(f"{len(rows)} positive outliers (explore win > {BREAK_EVEN:.2%})")
    for t in sorted({r["target"] for r in rows}):
        sub = [r for r in rows if r["target"] == t]
        c = Counter(r["label"] for r in sub)
        pl = [r for r in sub if r["feature"].startswith("pl_")]
        print(f"  {t}: {len(sub)} outliers, {dict(c)}; holds rate {c['HOLDS'] / len(sub):.0%}; "
              f"placebos {sum(r['label'] == 'HOLDS' for r in pl)}/{len(pl)} hold; "
              f"both splits {sum(bool(r.get('both_hold')) for r in sub)}")
    key = lambda r: (-(r["label"] == "HOLDS"), -(r.get("both_hold") or 0), -(r["holdout_roi"] or -9))
    show = sorted(rows, key=key) if a.all else sorted(rows, key=key)[:a.top]
    print("\n| # | Rule | Target | Explore win / n | Holdout win / n | Holdout ROI | q | Label | Era split (2015-20 -> 2021-23) |")
    print("|---|---|---|---|---|---|---|---|---|")
    for i, r in enumerate(show, 1):
        print(f"| {i} | `{r['rule']}` | {r['target']} | {pct(r['explore_win'])} / {r['explore_n']} | "
              f"{pct(r['holdout_win'])} / {r['holdout_n']} | {(r['holdout_roi'] or 0):+.1%} | {r['q']:.2f} | "
              f"{r['label']} | {era(r)} |")


if __name__ == "__main__":
    main()
