"""What studies fetched from ESPN game by game, kept so that each old game is asked for once.

    from lab import fetched
    crews = fetched.load("crews")      # {game_id: ...}: the kept copy (store branch) plus what this machine fetched since
    fetched.save("crews", crews)       # this machine only, lab/out/crews.json

    python -m lab.fetched              # fetch what's missing in every set and write the kept copies, data/lab/<name>.json.gz

Only the lab-data workflow (Actions -> lab-data -> Run workflow) pushes the kept copies. A game with an empty answer is
left out of them, so it is asked for again. Another set: give it a line in SETS, the only part that differs
between the desks.
"""
import gzip
import importlib
import json
from pathlib import Path

from quant import config as C

OUT, KEPT = Path(__file__).parent / "out", C.DATA / "lab"
SETS = {"parlay_lines": ("parlay_data", "fetch"),     # {game_id: {book: [home open, away open, home close, away close]}}, moneylines, 2016 on
        "ranks": ("new_ranked", "ranks"),             # {day: {game_id: {"home": AP rank, "away": rank}}}, 99 = unranked, 2016 on
        # {game_id: {"home": [[athlete id, name, starter, minutes], ...], "away": ...}}, a season to a file: a finished one is saved once
        **{f"players_{s}": ("availability", "fetch") for s in (2026, 2027)}}


def load(name: str) -> dict:
    kept, local = KEPT / f"{name}.json.gz", OUT / f"{name}.json"
    return {**(json.loads(gzip.decompress(kept.read_bytes())) if kept.exists() else {}),
            **(json.loads(local.read_text()) if local.exists() else {})}


def save(name: str, got: dict) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{name}.json").write_text(json.dumps(got))


def keep(name: str) -> int:
    """Write the copy for the store branch: the same games always make the same bytes, so an unchanged set is no commit."""
    got = {k: v for k, v in sorted(load(name).items()) if v}
    KEPT.mkdir(parents=True, exist_ok=True)
    (KEPT / f"{name}.json.gz").write_bytes(gzip.compress(json.dumps(got, separators=(",", ":")).encode(), mtime=0))
    return len(got)


if __name__ == "__main__":
    for name, (study, fetch) in SETS.items():
        before = len(load(name))
        getattr(importlib.import_module(f"lab.studies.{study}"), fetch)()
        print(f"{name}: {before} games kept before, {keep(name)} now")
