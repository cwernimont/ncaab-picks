"""Write the model's view into a day's snapshot (the hand-off to the Betting desk)."""
from quant import config as C
from quant.data import gamelog
from quant.data.ratings import League, Rating
from quant.model import edge
from quant.model.core import Projection, calibrate, project, scaled


def _season_rows(snap: dict) -> list[dict]:
    """The season game log (finished games), or [] when there is none."""
    if not gamelog.path(snap["season"]).exists():
        return []
    return gamelog.load(snap["season"])


def _edge_inputs(snap: dict, rows: list[dict]):
    """Team factors as of the snapshot's morning, from the season game log; None if there is none."""
    if C.PROJECTION != "edge" or not rows:
        return None
    factors, lgf = edge.team_factors(rows, snap["date"])
    return factors, lgf, edge.season_day(rows, snap["date"])


def annotate(snap: dict) -> None:
    """Add `proj` to any game that lacks one (projections are frozen once made)."""
    lg = League(**snap["league"])
    todo = [rec for rec in snap["games"].values() if not rec.get("proj")]
    rows = _season_rows(snap) if todo else []
    ed = _edge_inputs(snap, rows) if todo else None
    day, late = snap["date"], edge.is_late(snap["date"])
    minor_teams = edge.minor_post_teams(rows, snap["season"], day) if todo and late else set()
    for rec in todo:
        h, a = Rating(**rec["ratings"]["home"]), Rating(**rec["ratings"]["away"])
        minor = edge.minor_postseason(snap["season"], day, h.team, a.team, rec["neutral"], minor_teams)
        p = project(h, a, lg, rec["neutral"])
        if ed:
            factors, lgf, sday = ed
            fh = factors.get(h.team) or edge.league_team(lgf)
            fa = factors.get(a.team) or edge.league_team(lgf)
            margin, total = edge.project(h, a, lg, rec["neutral"], fh, fa, lgf, sday, h.conf == a.conf,
                                         late=late, minor_post=minor)
            p = Projection((total + margin) / 2, (total - margin) / 2, p.poss)
        rec["proj"] = {"home_pts": round(p.home_pts, 2), "away_pts": round(p.away_pts, 2),
                       "poss": round(p.poss, 2), "margin": round(p.margin, 2), "total": round(p.total, 2),
                       "minor_post": minor}
    snap["calibration"] = slate_calibration(snap)


def slate_calibration(snap: dict) -> dict:
    sp, tot = [], []
    for rec in snap["games"].values():
        lt = (rec.get("lines") or {}).get("latest") or {}
        if not rec.get("proj"):
            continue
        if lt.get("home_spread") is not None:
            sp.append((rec["proj"]["margin"], -lt["home_spread"]))
        if lt.get("total") is not None:
            tot.append((rec["proj"]["total"], lt["total"]))
    return calibrate(sp, tot)


def calibrated(rec: dict, cal: dict) -> Projection:
    p = rec["proj"]
    raw = Projection(p["home_pts"], p["away_pts"], p["poss"])
    return scaled(raw, cal["spread_scale"], cal["total_scale"])
