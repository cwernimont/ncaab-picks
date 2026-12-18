"""Crosswalk between Torvik team names and ESPN team ids (quant/data/teams.csv).

Rebuild with `python -m quant teams` when a team joins D1 or is renamed;
add anything the normaliser can't match to OVERRIDES.
"""
import csv
import re
from pathlib import Path

# Torvik name -> ESPN team id, for names that don't normalise to a match.
OVERRIDES = {
    "Miami FL": "2390", "Connecticut": "41", "Mississippi": "145", "Seattle": "2547",
    "McNeese St.": "2377", "Sam Houston St.": "2534", "Illinois Chicago": "82",
    "Appalachian St.": "2026", "San Jose St.": "23", "Texas A&M Corpus Chris": "357",
    "Tennessee Martin": "2630", "UMKC": "140", "Southeastern Louisiana": "2545",
    "Nebraska Omaha": "2437", "LIU": "112358", "Cal Baptist": "2856",
    "Grambling St.": "2755", "New Orleans": "2443", "Louisiana Monroe": "2433",
    "Nicholls St.": "2447", "Albany": "399", "USC Upstate": "2908",
}


def norm(s: str) -> str:
    s = s.lower().replace("&", "and").replace("'", "").replace(".", "")
    s = re.sub(r"\bst\b", "state", s)
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    return " ".join(s.split())


def build(torvik_names: list[str], espn_teams: list[dict]) -> tuple[list[dict], list[str]]:
    by_id = {str(t["id"]): t for t in espn_teams}
    idx: dict[str, dict] = {}
    for t in espn_teams:
        for k in (t.get("location"), t.get("shortDisplayName"), t.get("displayName")):
            if k:
                idx.setdefault(norm(k), t)
    rows, missing = [], []
    for name in sorted(torvik_names):
        t = by_id.get(OVERRIDES.get(name, "")) or idx.get(norm(name))
        if t is None:
            missing.append(name)
            continue
        rows.append({"torvik": name, "espn_id": str(t["id"]), "espn_name": t.get("location", "")})
    ids = [r["espn_id"] for r in rows]
    dupes = {i for i in ids if ids.count(i) > 1}
    if dupes:
        raise ValueError(f"Several Torvik teams map to the same ESPN id: {dupes}")
    return rows, missing


def write(rows: list[dict], path: Path) -> None:
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["torvik", "espn_id", "espn_name"])
        w.writeheader()
        w.writerows(rows)


def load(path: Path) -> dict[str, str]:
    """ESPN team id -> Torvik name."""
    with path.open() as f:
        return {r["espn_id"]: r["torvik"] for r in csv.DictReader(f)}
