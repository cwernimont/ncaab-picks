"""Daily snapshot of every D1 game: frozen ratings, projections, line history, result.

data/snapshots/<date>.json is the raw material for research. It is written by
every run, so a game's `latest` line ends up as (roughly) its closing line.
"""
import json
from dataclasses import asdict
from datetime import date, datetime, timezone
from pathlib import Path

from quant import config as C
from quant import espn, model, torvik


def path_for(d: date) -> Path:
    return C.SNAPSHOTS / f"{d.isoformat()}.json"


def load(d: date) -> dict | None:
    p = path_for(d)
    return json.loads(p.read_text()) if p.exists() else None


def save(snap: dict) -> None:
    C.SNAPSHOTS.mkdir(parents=True, exist_ok=True)
    path_for(date.fromisoformat(snap["date"])).write_text(json.dumps(snap, indent=1, sort_keys=True))


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _line_state(ln: espn.Lines) -> dict:
    return {
        "home_spread": ln.home_spread, "home_price": ln.home_price, "away_price": ln.away_price,
        "total": ln.total, "over_price": ln.over_price, "under_price": ln.under_price,
        "at": now(),
    }


def update(
    snap: dict | None,
    d: date,
    ratings: dict[str, torvik.Rating] | None,
    games: list[espn.Game],
    crosswalk: dict[str, str],
) -> tuple[dict, list[str]]:
    """Merge a fresh scoreboard into the day's snapshot. Returns (snapshot, warnings).

    With ratings=None only games already in the snapshot are updated (used when
    collecting final scores for past days).
    """
    warnings = []
    if snap is None:
        if ratings is None:
            raise ValueError("need ratings to start a new snapshot")
        lg = torvik.league(ratings)
        snap = {
            "date": d.isoformat(),
            "season": torvik.season_for(d),
            "created": now(),
            "league": asdict(lg),
            "params": {"hca_eff": C.HCA_EFF, "model_weight": C.MODEL_WEIGHT,
                       "spread_sigma": C.SPREAD_SIGMA, "total_sigma": C.TOTAL_SIGMA},
            "games": {},
        }
    lg = torvik.League(**snap["league"])

    for g in games:
        hn, an = crosswalk.get(g.home_id), crosswalk.get(g.away_id)
        if not hn or not an:
            continue  # non-D1 opponent
        rec = snap["games"].get(g.id)
        if rec is None:
            if ratings is None:
                continue
            if hn not in ratings or an not in ratings:
                warnings.append(f"no Torvik rating for {hn if hn not in ratings else an}")
                continue
            h, a = ratings[hn], ratings[an]
            p = model.project(h, a, lg, g.neutral)
            rec = snap["games"][g.id] = {
                "id": g.id, "tipoff": g.tipoff, "neutral": g.neutral,
                "home": hn, "away": an,
                "ratings": {"home": h.to_dict(), "away": a.to_dict()},
                "proj": {"home_pts": round(p.home_pts, 2), "away_pts": round(p.away_pts, 2),
                         "poss": round(p.poss, 2), "margin": round(p.margin, 2),
                         "total": round(p.total, 2)},
                "lines": {}, "result": None,
            }
        rec["tipoff"], rec["status"] = g.tipoff, g.status
        ln = g.lines
        if ln and g.state == "pre" and (ln.home_spread is not None or ln.total is not None):
            L = rec["lines"]
            L["book"] = ln.book
            L["open"] = {"home_spread": ln.home_spread_open, "total": ln.total_open}
            cur = _line_state(ln)
            L.setdefault("first", cur)
            old = {k: v for k, v in L.get("latest", {}).items() if k != "at"}
            if old != {k: v for k, v in cur.items() if k != "at"}:
                L["latest"] = cur  # only touch the file when the number moves
        if g.final and g.home_score is not None:
            rec["result"] = {"home_score": g.home_score, "away_score": g.away_score}
    return snap, sorted(set(warnings))


def projection(rec: dict) -> model.Projection:
    p = rec["proj"]
    return model.Projection(p["home_pts"], p["away_pts"], p["poss"])
