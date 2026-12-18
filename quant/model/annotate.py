"""Write the model's view into a day's snapshot (the hand-off to the Betting desk)."""
from quant import config as C
from quant.data import gamelog
from quant.data.ratings import League, Rating
from quant.model import edge
from quant.model.core import Projection, calibrate, project, scaled


def _edge_inputs(snap: dict):
    """Team factors as of the snapshot's morning, from the season game log; None if there is none."""
    if C.PROJECTION != "edge" or not gamelog.path(snap["season"]).exists():
        return None
    rows = gamelog.load(snap["season"])
    if not rows:
        return None
    factors, lgf = edge.team_factors(rows, snap["date"])
    return factors, lgf, edge.season_day(rows, snap["date"])


def annotate(snap: dict) -> None:
    """Add `proj` to any game that lacks one (projections are frozen once made)."""
    lg = League(**snap["league"])
    todo = [rec for rec in snap["games"].values() if not rec.get("proj")]
    ed = _edge_inputs(snap) if todo else None
    for rec in todo:
        h, a = Rating(**rec["ratings"]["home"]), Rating(**rec["ratings"]["away"])
        p = project(h, a, lg, rec["neutral"])
        if ed:
            factors, lgf, day = ed
            fh = factors.get(h.team) or edge.league_team(lgf)
            fa = factors.get(a.team) or edge.league_team(lgf)
            margin, total = edge.project(h, a, lg, rec["neutral"], fh, fa, lgf, day, h.conf == a.conf)
            p = Projection((total + margin) / 2, (total - margin) / 2, p.poss)
        rec["proj"] = {"home_pts": round(p.home_pts, 2), "away_pts": round(p.away_pts, 2),
                       "poss": round(p.poss, 2), "margin": round(p.margin, 2), "total": round(p.total, 2)}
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
