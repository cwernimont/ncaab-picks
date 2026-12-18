"""NCAA men's tournament audit. Run python -m lab.studies.march."""
import json
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

from quant.data import espn, net

CACHE = Path("lab/out/march")
STARTS = ("2022-03-17", "2023-03-16", "2026-03-19")
ROUNDS = {"1st Round": "R64", "2nd Round": "R32", "Sweet 16": "S16",
          "Elite 8": "E8", "Final Four": "F4", "National Championship": "Final"}
RULES = {"R64": "Under", "R32": "Fade spread movement", "E8": "Favorite seeded 2–4",
         "F4": "Favorite", "Final": "Favorite"}


def cached(key, url):
    p = CACHE / f"{key}.json"
    if not p.exists():
        p.write_bytes(net.get(url))
    return json.loads(p.read_bytes())


def stage(c):
    for note in c.get("notes", []):
        title = note.get("headline", "")
        if title.removeprefix("NCAA ").startswith("Men's Basketball Championship - "):
            return ROUNDS.get(title.split(" - ")[-1], "unknown")


def board(day):
    events = cached(day, espn.SCOREBOARD.format(d=day))["events"]
    return [ev for ev in events if stage(ev["competitions"][0])]


def score(round_id, margin, total, line, seeds):
    """Signed cover margin at the closing line. None means ineligible."""
    if not line:
        return None
    if round_id == "R64":
        return None if line.total is None else line.total - total
    close = line.home_spread
    if close is None:
        return None
    if round_id == "R32":
        if line.home_spread_open is None or close == line.home_spread_open:
            return None
        # A more negative home spread means the market backed home. Fade by taking away.
        home = close > line.home_spread_open
    elif round_id in ("E8", "F4", "Final") and close:
        home = close < 0
        if round_id == "E8" and seeds["home" if home else "away"] not in (2, 3, 4):
            return None
    else:
        return None
    return (margin + close) * (1 if home else -1)


def evaluate(ev):
    c = ev["competitions"][0]
    rnd = stage(c)
    g, = espn.parse_scoreboard({"events": [ev]})
    seeds = {t["homeAway"]: t.get("curatedRank", {}).get("current") for t in c["competitors"]}
    if rnd == "R64" and sum(seeds.values()) != 17:
        raise ValueError(f"Check seed encoding for {g.id}")
    if rnd not in RULES or not g.final or not g.neutral:
        return rnd, None
    summary = cached(g.id, espn.SUMMARY.format(id=g.id))
    line = espn.parse_lines(summary.get("pickcenter"))
    return rnd, score(rnd, g.home_score - g.away_score, g.home_score + g.away_score, line, seeds)


def study(starts):
    with ThreadPoolExecutor(4) as pool:
        dates = [(date.fromisoformat(start) + timedelta(days=k)).strftime("%Y%m%d")
                 for start in starts for k in (0, 1, 2, 3, 7, 8, 9, 10, 16, 18)]
        events = [ev for batch in pool.map(board, dates) for ev in batch]
        rounds = Counter(stage(e["competitions"][0]) for e in events)
        if len({e['id'] for e in events}) != len(events):
            raise ValueError('Duplicate event')
        if rounds != {r: n * len(starts) for r, n in zip(ROUNDS.values(), (32, 16, 8, 4, 2, 1))}:
            raise ValueError(f"Incomplete bracket: {rounds}")
        scores = list(pool.map(evaluate, events))
    out = {"seasons": [int(s[:4]) for s in starts], "games": len(events),
           "flagged": [e["id"] for e in events if e["competitions"][0].get("neutralSite") is not True],
           "rules": []}
    for rnd, rule in RULES.items():
        xs = [x for r, x in scores if r == rnd and x is not None]
        out["rules"].append(dict(round=rnd, rule=rule, n=len(xs), wins=sum(x > 0 for x in xs),
                                 losses=sum(x < 0 for x in xs), pushes=xs.count(0)))
    return out


if __name__ == "__main__":
    CACHE.mkdir(exist_ok=True, parents=True)
    print(json.dumps({"explore": study(STARTS[:-1]), "holdout": study(STARTS[-1:])}, indent=2))
