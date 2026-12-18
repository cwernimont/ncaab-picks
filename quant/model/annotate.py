"""Write the model's view into a day's snapshot (the hand-off to the Betting desk)."""
from quant.data.ratings import League, Rating
from quant.model.core import Projection, calibrate, project, scaled


def annotate(snap: dict) -> None:
    """Add `proj` to any game that lacks one (projections are frozen once made)."""
    lg = League(**snap["league"])
    for rec in snap["games"].values():
        if rec.get("proj"):
            continue
        h, a = Rating(**rec["ratings"]["home"]), Rating(**rec["ratings"]["away"])
        p = project(h, a, lg, rec["neutral"])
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
