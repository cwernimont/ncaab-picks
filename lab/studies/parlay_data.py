"""Moneylines for the parlay studies: every provider ESPN kept, 2016 on.

    python -m lab.studies.parlay_data fetch    # the games no one has fetched yet (lab/fetched.py; safe to stop and rerun)
    python -m lab.studies.parlay_data          # coverage by season

Books: DraftKings (2026-, open and close, real prices) and ESPN's `consensus` (2018-2023, close only). numberfire and
teamrankings are other sites' numbers, not a counter you could bet at: use them to check a price, never to claim a profit.
"""
import json
import sys
import threading
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from lab import fetched
from quant.betting import markets
from quant.data import espn, gamelog, net

SEASONS = (2027, 2026, 2023, 2022, 2021, 2020, 2019, 2018, 2017, 2016)


def lines(payload: dict) -> dict:
    """{provider: [home open, away open, home close, away close]}; blanks are None."""
    out = {}
    for o in payload.get("pickcenter") or []:
        name = espn.book_name((o.get("provider") or {}).get("name"))
        ln = espn.parse_lines([o])
        if name and ln and name not in out:
            v = [ln.home_ml_open, ln.away_ml_open, ln.home_ml, ln.away_ml]
            if any(v):
                out[name] = [x or None for x in v]
    return out


def fetch(workers: int = 16) -> None:
    net.UA = "Python-urllib/3"
    have = fetched.load("parlay_lines")
    todo = [r["game_id"] for s in SEASONS for r in gamelog.load(s)
            if (r["close_spread"] is not None or r["book"] == "DraftKings") and r["game_id"] not in have]
    failed, lock = 0, threading.Lock()

    def one(gid):
        nonlocal failed
        try:
            v = lines(json.loads(net.get(espn.SUMMARY.format(id=gid), retries=3, timeout=20)))
        except (RuntimeError, ValueError):
            with lock:
                failed += 1
            return
        with lock:
            have[gid] = v
    with ThreadPoolExecutor(workers) as pool:
        for i, _ in enumerate(pool.map(one, todo), 1):
            if i % 1000 == 0 or i == len(todo):
                with lock:
                    fetched.save("parlay_lines", have)
                print(f"{i} of {len(todo)}, {failed} failed", flush=True)


def games(book: str | None = None) -> list[dict]:
    """Finished games with a closing spread and moneyline pair, oldest first. `book` None = DraftKings from 2026, consensus before.

    `open`/`close` = {home, away} American odds (`open` None unless DraftKings), `won` = home|away, plus the log's row."""
    ml, out = fetched.load("parlay_lines"), []
    for s in sorted(SEASONS):
        want = book or ("DraftKings" if s >= 2026 else "consensus")
        for r in gamelog.load(s):
            v = (ml.get(r["game_id"]) or {}).get(want)
            if not v or not v[2] or not v[3] or r["close_spread"] is None:
                continue
            both = markets.implied(v[2]) + markets.implied(v[3])
            if not 1.0 <= both <= 1.15:  # a pair no book would post: a feed error
                continue
            out.append({**r, "season": s, "book_ml": want, "won": "home" if r["h_pts"] > r["a_pts"] else "away",
                        "open": {"home": v[0], "away": v[1]} if v[0] and v[1] else None,
                        "close": {"home": v[2], "away": v[3]}})
    todo = sum(r["game_id"] not in ml and r["close_spread"] is not None and r["date"] > max((g["date"] for g in out), default="") for r in gamelog.load(max(SEASONS)))
    if todo:
        print(f"{todo} newer games have no moneylines yet: python -m lab.studies.parlay_data fetch", file=sys.stderr)
    return sorted(out, key=lambda g: (g["date"], g["game_id"]))


def main() -> None:
    ml = fetched.load("parlay_lines")
    kept = Counter(g["season"] for g in games())
    for s in sorted(SEASONS):
        R = [r for r in gamelog.load(s) if r["game_id"] in ml]
        c = Counter(b for r in R for b, v in ml[r["game_id"]].items() if v[2] and v[3])
        print(s, f"{len(R)} fetched, {kept[s]} usable |", ", ".join(f"{b} {n}" for b, n in c.most_common()))


if __name__ == "__main__":
    fetch() if sys.argv[1:] == ["fetch"] else main()
