"""Read-only preseason audit. Run python -m lab.season_check 2028 before resuming."""
import argparse
import csv
import math
from collections import Counter

from quant import config as C
from quant.data import ratings


def audit(season):
    with C.TEAMS.open(encoding="utf-8") as src:
        rows = list(csv.DictReader(src))
    prior = ratings.load_prior(season)
    names = {row["team"] for row in rows}
    errors = []
    for key in ("team", "espn_id"):
        counts = Counter(row[key].strip() for row in rows)
        errors.extend(f"Invalid or duplicate {key} {v!r}" for v, n in counts.items() if not v or n > 1)
    if not prior:
        errors.append(f"Missing prior. Run python -m quant prior --season {season}")
    else:
        for team, stats in prior.items():
            if not all(math.isfinite(stats[k]) and stats[k] > 0 for k in ("adjoe", "adjde", "adjt")):
                errors.append(f"Invalid prior for {team}")
        for name in sorted(names - prior.keys()):
            print(f"Review entrant or rename (no prior)  {name}")
        for name in sorted(prior.keys() - names):
            print(f"Review exit or rename (prior only)  {name}")
    print(f"{season}   {len(names)} teams   {len(prior)} priors")
    return errors


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("season", type=int)
    problems = audit(parser.parse_args().season)
    for problem in problems:
        print(problem)
    raise SystemExit(int(bool(problems)))
