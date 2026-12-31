"""Does ESPN's odds service show DraftKings' numbers sooner than its scoreboard? (pre-registered in lab/IDEAS.md, #170)

Watches both, both sports, and reads a game's odds page only when its copy says it has expired, as the desk would.
Nothing here is a bet or a result.

    python -m lab.studies.price_lag [MINUTES]        # default: until 11:30 PM ET, five hours at most
    python -m lab.studies.price_lag --read FILE      # read a saved watch again

Standard library only.
"""
import json
import random
import re
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")
LEAGUES = {"nba": "limit=100", "mens-college-basketball": "groups=50&limit=500"}
BOARD = "https://site.api.espn.com/apis/site/v2/sports/basketball/{league}/scoreboard?dates={day}&{more}"
ODDS = "https://sports.core.api.espn.com/v2/sports/basketball/leagues/{league}/events/{id}/competitions/{id}/odds"
COPY = 16  # minutes: one life of ESPN's copy, and a look
OUT = Path(__file__).parents[1] / "out"


def ask(url: str) -> tuple[dict, str]:
    with urllib.request.urlopen(url, timeout=20) as r:
        return json.load(r), r.headers.get("cache-control") or ""


def number(x) -> float | None:
    m = re.search(r"[-+]?\d+(\.\d+)?", str(x if x is not None else ""))
    return float(m[0]) if m else 0.0 if str(x).upper() in ("PK", "EVEN") else None


def board(league: str, day: str) -> dict:
    """{game id: (home spread, total)} for games still to tip; None where there is no number yet."""
    out = {}
    for e in ask(BOARD.format(league=league, day=day, more=LEAGUES[league]))[0].get("events", []):
        if e["status"]["type"]["state"] == "pre":
            o = ((e["competitions"][0].get("odds") or [None])[0]) or {}
            at = lambda k, side: number((((o.get(k) or {}).get(side) or {}).get("close") or {}).get("line"))  # noqa: E731, B023
            out[e["id"]] = (at("pointSpread", "home"), at("total", "over"))
    return out


def odds(league: str, gid: str) -> tuple[tuple, float]:
    """((home spread, total), seconds until this copy expires)."""
    d, cache = ask(ODDS.format(league=league, id=gid))
    o = next((i for i in d.get("items", []) if i.get("provider", {}).get("id") == "100"), {})
    m = re.search(r"max-age=(\d+)", cache)
    return (number(((((o.get("homeTeamOdds") or {}).get("current") or {}).get("pointSpread")) or {}).get("american")), number(o.get("overUnder"))), float(m[1]) if m else 300.0


def watch(minutes: float) -> dict:
    """{"league:id:market": {"board": [[minute, number], ...], "odds": [...], "end": minute}}, an entry each time a number changes."""
    t0, seen, due, asked, failed = time.time(), {}, {}, 0, 0

    def note(key, page, values):
        for market, v in zip(("spread", "total"), values):
            s = seen.setdefault(f"{key[0]}:{key[1]}:{market}", {"board": [], "odds": [], "end": 0})
            s["end"] = round((time.time() - t0) / 60, 1)
            if v is not None and (not s[page] or s[page][-1][1] != v):
                s[page].append([s["end"], v])

    def one(key):
        try:
            return key, *odds(*key)
        except Exception:  # a game with no odds yet answers 404
            return key, None, 300.0

    with ThreadPoolExecutor(6) as pool:
        while time.time() - t0 < minutes * 60:
            t, now = time.time(), datetime.now(ET)
            for league in LEAGUES:
                for ahead in range(3):
                    try:
                        for gid, v in board(league, f"{now + timedelta(days=ahead):%Y%m%d}").items():
                            due.setdefault((league, gid), 0)
                            note((league, gid), "board", v)
                    except Exception as e:
                        failed += 1
                        print(f"scoreboard: {e}", file=sys.stderr)
            for key, v, left in pool.map(one, [k for k, at in due.items() if at <= t]):
                asked += 1
                due[key] = t + min(left, 900) + 2
                if v:
                    note(key, "odds", v)
            time.sleep(max(0.0, min(60 - (time.time() - t), t0 + minutes * 60 - time.time())))
    print(f"{len(due)} games, {asked} odds pages read in {minutes:.0f} minutes, {failed} scoreboard failures")
    return seen


def gains(s: dict) -> list[tuple[str, float]]:
    """For each number new on the scoreboard, the minutes the odds service was ahead (0 if it wasn't). Only an odds copy that
    came after the scoreboard's last number counts: an older one can show the new number by chance."""
    out = []
    for i, (t, v) in enumerate(s["board"]):
        if i == 0:
            if t > 1.5:  # an opener that posted while we watched
                out.append(("first", max(0.0, t - s["odds"][0][0]) if s["odds"] else 0.0))
            continue
        since, old = s["board"][i - 1]
        ahead = [u for u, x in s["odds"] if since <= u < t and (x - v) * (1 if v > old else -1) >= 0]
        out.append(("move", t - ahead[0] if ahead else 0.0))
    return out


def settled(s: dict) -> tuple[int, int]:
    """(minutes both agreed, minutes looked at), well inside a stretch where the scoreboard's number stood still."""
    good = n = 0
    ends = [t for t, _ in s["board"][1:]] + [s["end"]]
    for (t, v), end in zip(s["board"], ends):
        for m in range(int(t + COPY) + 1, int(end - COPY)):
            now = [x for u, x in s["odds"] if u <= m]
            if now:
                n, good = n + 1, good + (now[-1] == v)
    return good, n


def read(seen: dict) -> None:
    by = {k: gains(s) for k, s in seen.items()}
    games = {}
    for k, g in by.items():
        games.setdefault(k.rsplit(":", 1)[0], []).extend(g)
    games = [g for g in games.values() if g]
    all_ = [x for g in games for _, x in g]
    if not all_:
        return print("No number changed.")
    rng, sims = random.Random(1230), []
    for _ in range(4000):
        xs = [x for g in rng.choices(games, k=len(games)) for _, x in g]
        sims.append(sum(xs) / len(xs))
    sims.sort()
    print(f"\n{len(all_)} new numbers on the scoreboard, {len(games)} games")
    print(f"minutes sooner with both pages: {sum(all_) / len(all_):.2f} [{sims[100]:.2f}, {sims[3899]:.2f}]; the odds service was ahead for {sum(x > 0 for x in all_) / len(all_):.0%}")
    for kind, name in (("first", "opening numbers"), ("move", "moves")):
        xs = [x for g in games for k, x in g if k == kind]
        if xs:
            print(f"  {name}: {len(xs)}, {sum(xs) / len(xs):.2f} minutes sooner, ahead for {sum(x > 0 for x in xs) / len(xs):.0%}")
    good, n = map(sum, zip(*(settled(s) for s in seen.values())))
    print(f"settled minutes where both pages agree: {good / n:.2%} of {n}" if n else "no settled minutes")
    passed = len(all_) >= 60 and sum(all_) / len(all_) >= 3 and n and good / n >= .99
    print("PASSES" if passed else "no answer: under 60 new numbers" if len(all_) < 60 else "fails")


def main() -> None:
    args = sys.argv[1:]
    if args[:1] == ["--read"]:
        return read(json.loads(Path(args[1]).read_text()))
    now = datetime.now(ET)
    tonight = (now.replace(hour=23, minute=30, second=0) - now).total_seconds() / 60
    seen = watch(float(args[0]) if args else max(5.0, min(300.0, tonight)))
    OUT.mkdir(exist_ok=True)
    (OUT / "price_lag.json").write_text(json.dumps(seen))
    read(seen)


if __name__ == "__main__":
    main()
