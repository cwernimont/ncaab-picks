"""The D1 team list (quant/data/teams.csv): our team name <-> ESPN team id.

Only games between two teams on this list are rated, projected and bet. The run
logs a warning when a team in a D1 conference is missing; add a row for it.
"""
import csv
from pathlib import Path


def load(path: Path) -> dict[str, str]:
    """ESPN team id -> our team name."""
    with path.open() as f:
        return {r["espn_id"]: r["team"] for r in csv.DictReader(f)}
