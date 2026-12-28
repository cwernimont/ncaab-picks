"""Run python -m lab.studies.rubric rubric.json --season 2027 with store in data/.

Export weights from Rubric. Replay the daily ranking using games strictly before
each date. When the two rankings disagree, grade the rubric's higher-ranked
team against the closing spread. Opening-to-close movement is descriptive only.
"""
import argparse
import json
from collections import defaultdict
from datetime import date
from itertools import groupby
from pathlib import Path
from statistics import mean

from lab import lines
from quant.data import gamelog, ratings

LOW = {"to_o", "efg_d", "orb_d", "ftr_d", "tp_d", "twp_d"}
KEYS = LOW | {"efg_o", "orb_o", "ftr_o", "to_d", "tp_o", "twp_o", "ft_o", "sos", "wab"}


def validate(payload):
    cats = payload["cats"]
    if payload["version"] != 1 or not isinstance(cats, list):
        raise ValueError("Expected a version 1 Rubric export")
    active = False
    for cat in cats:
        factors = cat["factors"]
        if not isinstance(factors, dict) or not factors.keys() <= KEYS:
            raise ValueError("Unknown factor")
        if any(type(w) is not int or not 0 <= w <= 100 for w in [cat["weight"], *factors.values()]):
            raise ValueError("Weights must be integers between 0 and 100")
        active |= bool(cat["weight"] and any(factors.values()))
    if not active:
        raise ValueError("Enable at least one category and factor")
    return cats


def weighted(pairs):
    total = count = 0
    for weight, value in pairs:
        if weight and value is not None:
            total += weight * value
            count += weight
    return total / count if count else None


def scores(teams, cats):
    # Mirror web/js/stats.js and views/rubric.js, including ties and missing stats.
    pct = defaultdict(dict)
    for key in {k for c in cats for k, w in c["factors"].items() if w and c["weight"]}:
        values = sorted((t[key], name) for name, t in teams.items() if t.get(key) is not None)
        n = len(values)
        lo = 0
        for _, group in groupby(values, key=lambda x: x[0]):
            tied = list(group)
            hi = lo + len(tied)
            p = .5 if n == 1 else (lo + hi - 1) / (2 * (n - 1))
            for _, team in tied:
                pct[team][key] = 1 - p if key in LOW else p
            lo = hi
    return {
        t: weighted((c["weight"], weighted((w, pct[t].get(k)) for k, w in c["factors"].items()))
                    for c in cats)
        for t in teams
    }


def grade(row, teams, points):
    h, a = row["home"], row["away"]
    close = row["close_spread"]
    if close is None or points.get(h) is None or points.get(a) is None:
        return None
    gap = points[h] - points[a]
    if gap * (teams[h]["rank"] - teams[a]["rank"]) <= 0:
        return None
    side = 1 if gap > 0 else -1
    ats = side * (row["h_pts"] - row["a_pts"] + close)
    opening = row["open_spread"]
    return ats, None if opening is None else side * (opening - close)


def replay(rows, prior, cats):
    by_day = defaultdict(list)
    for row in rows:
        by_day[row["date"]].append(row)
    days = sorted(by_day)
    if len(days) < 2:
        raise ValueError("Need at least two game dates in the season log")
    split = days[int(.7 * len(days))]
    samples = {"explore": [], "holdout": []}
    for day in days:
        teams = ratings.compute(rows, date.fromisoformat(day), prior)
        points = scores(teams, cats)
        for row in by_day[day]:
            result = grade(row, teams, points)
            if result is not None:
                samples["explore" if day < split else "holdout"].append(result)
    return split, samples


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("weights", type=Path)
    parser.add_argument("--season", required=True, type=int)
    args = parser.parse_args()
    try:
        cats = validate(json.loads(args.weights.read_text(encoding="utf-8")))
        split, samples = replay([lines.clean(r) for r in gamelog.load(args.season)], ratings.load_prior(args.season), cats)
    except (ValueError, OSError, KeyError, TypeError) as exc:
        parser.error(str(exc))
    print(f"Rubric vs power rank, closing ATS. Holdout starts {split}.")
    for label, sample in samples.items():
        wins = sum(x > 0 for x, _ in sample)
        losses = sum(x < 0 for x, _ in sample)
        rate = f"{wins / (wins + losses):.1%}" if wins + losses else "n/a"
        moves = [m for _, m in sample if m is not None]
        movement = f"{mean(moves):+.2f}" if moves else "n/a"
        print(f"{label} n={len(sample)} W-L-P {wins}-{losses}-{len(sample)-wins-losses} "
              f"ATS {rate}, opening CLV {movement} pts (n={len(moves)})")
    if len(samples["holdout"]) < 200:
        print("Thin holdout. Treat as exploratory only.")


if __name__ == "__main__":
    main()
