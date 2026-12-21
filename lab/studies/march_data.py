"""March games with a trustworthy spread sign, for lab/studies/march.py.

ESPN's pre-2026 "consensus" closes at neutral sites are often pinned to the wrong team
(lab/findings/2026-12-18-situations-and-market.md). This module used to re-derive the sign
from each game's ESPN summary (`consensus`, kept for reference); since issue #24 the game log
does that itself (quant/data/linecheck.py) and flags the line, and the spread here is the
log's close when it passes lab/lines.py. Every March game is tagged with its event
(conference tournament, NCAA round, NIT and other postseason) from the scoreboard `notes`
headline.

    python -m lab.studies.march_data          # fetch and cache (lab/out/march), print the audit

Scoreboards and summaries are cached in lab/out/march, one JSON file per day or game.
"""
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

from lab import lines
from quant.data import espn, gamelog, net

CACHE = Path(__file__).resolve().parent.parent / "out" / "march"
SEASONS = (2015, 2016, 2017, 2018, 2019, 2021, 2022, 2023, 2026)  # 2020: no postseason; 2024-25: no lines
NCAA_ROUNDS = {"first four": "F4x", "1st round": "R64", "first round": "R64", "2nd round": "R32",
               "second round": "R32", "sweet 16": "S16", "regional semifinal": "S16", "elite 8": "E8",
               "elite eight": "E8", "regional final": "E8", "final four": "F4", "national semifinal": "F4",
               "national championship": "Final", "championship": "Final"}
OTHER_POST = re.compile(r"\bNIT\b|National Invitation|\bCBI\b|College Basketball Invitational|\bCIT\b|"
                        r"CollegeInsider|Vegas 16|Basketball Classic|Crown", re.I)


def _cached(name: str, url: str) -> dict:
    p = CACHE / f"{name}.json"
    if p.exists():
        return json.loads(p.read_bytes())
    raw = net.get(url)
    p.write_bytes(raw)
    return json.loads(raw)


def scoreboard(day: str) -> dict:
    return _cached(f"sb-{day}", espn.SCOREBOARD.format(d=day))


def summary(game_id: str) -> dict:
    return _cached(str(game_id), espn.SUMMARY.format(id=game_id))


def classify(c: dict) -> tuple[str, str, str] | None:
    """(kind, round, headline) from a competition's notes; None for a regular-season game."""
    for note in c.get("notes", []):
        head = (note.get("headline") or "").strip()
        if not head:
            continue
        bare = head.upper().removeprefix("NCAA ")
        if bare.startswith("MEN'S BASKETBALL CHAMPIONSHIP"):
            rnd = NCAA_ROUNDS.get(bare.split(" - ")[-1].strip().lower(), "unknown")
            return ("first_four" if rnd == "F4x" else "ncaa"), rnd, head
        if OTHER_POST.search(head):
            return "post_other", head.split(" - ")[-1].strip(), head
        if c.get("conferenceCompetition") or re.search(r"tournament|championship|classic", head, re.I):
            return "conf", head.split(" - ")[-1].strip(), head
    return None


def season_days(season: int) -> list[str]:
    start, end = date(season, 2, 24), date(season, 4, 10)
    return [(start + timedelta(k)).strftime("%Y%m%d") for k in range((end - start).days + 1)]


def tags(season: int) -> dict[str, dict]:
    """{game_id: {kind, round, headline, h_abbr, a_abbr, h_seed, a_seed, espn_neutral}} for tournament games."""
    out = {}
    with ThreadPoolExecutor(8) as pool:
        boards = list(pool.map(scoreboard, season_days(season)))
    for b in boards:
        for ev in b.get("events", []):
            c = ev["competitions"][0]
            k = classify(c)
            if not k:
                continue
            if season <= 2015 and k[0] in ("ncaa", "first_four"):  # 2011-15 called R64 the 2nd round
                last = k[2].upper().split(" - ")[-1].strip()
                rnd = {"1ST ROUND": "F4x", "2ND ROUND": "R64", "3RD ROUND": "R32"}.get(last, k[1])
                k = ("first_four" if rnd == "F4x" else "ncaa", rnd, k[2])
            t = {x["homeAway"]: x for x in c["competitors"]}
            out[str(ev["id"])] = {
                "kind": k[0], "round": k[1], "headline": k[2], "espn_neutral": bool(c.get("neutralSite")),
                "h_abbr": t["home"]["team"].get("abbreviation"), "a_abbr": t["away"]["team"].get("abbreviation"),
                "h_seed": (t["home"].get("curatedRank") or {}).get("current"),
                "a_seed": (t["away"].get("curatedRank") or {}).get("current")}
    return out


def consensus(summ: dict) -> dict | None:
    """The summary's consensus line with the sign re-derived from who it names as favorite.

    Returns {home_spread, total, how, raw_spread, details} or None when nothing usable."""
    pc = summ.get("pickcenter") or []
    if not pc:
        return None
    o = sorted(pc, key=lambda x: ((x.get("provider") or {}).get("name") != "consensus",
                                  (x.get("provider") or {}).get("priority", 99)))[0]
    comp = summ["header"]["competitions"][0]
    ab = {x["homeAway"]: (x["team"].get("abbreviation") or "").upper() for x in comp["competitors"]}
    raw = o.get("spread")
    details = (o.get("details") or "").strip()
    out = {"raw_spread": raw, "details": details, "total": o.get("overUnder"), "home_spread": None, "how": None}
    if details.upper() in ("EVEN", "PK", "PICK", "PICK'EM"):
        out.update(home_spread=0.0, how="pick")
        return out
    m = re.match(r"^(.+?)\s+([-+]?\d+(?:\.\d+)?)$", details)
    size = abs(float(m.group(2))) if m else (abs(raw) if isinstance(raw, (int, float)) else None)
    if size is None:
        return out
    fav = None
    if m:
        name = m.group(1).upper()
        if name == ab.get("home") and name != ab.get("away"):
            fav = "home"
        elif name == ab.get("away"):
            fav = "away"
    flags = {s: (o.get(f"{s}TeamOdds") or {}).get("favorite") for s in ("home", "away")}
    flag_fav = "home" if flags["home"] is True and flags["away"] is not True else \
        "away" if flags["away"] is True and flags["home"] is not True else None
    ml = {s: (o.get(f"{s}TeamOdds") or {}).get("moneyLine") for s in ("home", "away")}
    ml_fav = None
    if all(isinstance(v, (int, float)) for v in ml.values()) and ml["home"] != ml["away"]:
        ml_fav = "home" if ml["home"] < ml["away"] else "away"
    # The moneylines are priced to the right teams even when `spread`, `details` and the
    # favorite flags are pinned to the wrong one (checked on Nov 2021 MTE games: "CCSU -26.5"
    # with CCSU +1388 vs N.C. State, who won by 14). So the moneyline decides when present.
    out["agree"] = {"details": fav in (None, ml_fav) if ml_fav else None,
                    "flag": flag_fav in (None, ml_fav) if ml_fav else None}
    if ml_fav:
        fav, out["how"] = ml_fav, "moneyline"
    elif fav:
        out["how"] = "details"
    elif flag_fav:
        fav, out["how"] = flag_fav, "favorite flag"
    else:
        return out
    out["home_spread"] = -size if fav == "home" else size
    return out


def season_rows(season: int) -> list[dict]:
    """Every game-log game in late Feb-Apr with its tournament tag and checked spread.

    `spread` is the log's close when it passes the line checks (lab/lines.py), else None. The
    log re-signs pre-2026 consensus closes pinned to the wrong team from the moneyline (the
    same rule as `consensus` below) and flags them, so flagged closes are left out here.
    `spread_src` is the book, or "flagged"."""
    tg = tags(season)
    out = []
    for r in gamelog.load(season):
        if r["date"] < f"{season}-02-24":
            continue
        g = dict(r, season=season, **(tg.get(r["game_id"]) or {"kind": "regular", "round": "", "headline": ""}))
        ok = lines.close_ok(r)
        g["spread"] = r["close_spread"] if ok else None
        g["spread_src"] = (r["book"] or None) if ok else "flagged"
        out.append(g)
    return out


def load(seasons=SEASONS) -> list[dict]:
    CACHE.mkdir(parents=True, exist_ok=True)
    return [g for s in seasons for g in season_rows(s)]


def audit(rows: list[dict]) -> None:
    """How many neutral-site tournament closes the game log flags, by season and kind."""
    print("season  kind        n  neutral  flagged")
    for s in sorted({g["season"] for g in rows}):
        for kind in ("conf", "ncaa", "post_other"):
            gs = [g for g in rows if g["season"] == s and g["kind"] == kind and g["close_spread"] is not None]
            if not gs:
                continue
            neu = [g for g in gs if g["neutral"]]
            bad = [g for g in neu if g["spread_src"] == "flagged"]
            print(f"{s}  {kind:<10} {len(gs):>4} {len(neu):>8} {len(bad):>8}  {len(bad) / max(1, len(neu)):>6.1%}")


if __name__ == "__main__":
    seasons = [int(x) for x in sys.argv[1:]] or SEASONS
    audit(load(seasons))
