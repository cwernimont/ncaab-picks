"""Write the model's view into a day's snapshot (the hand-off to the Betting desk)."""
from datetime import date, timedelta

from quant import config as C
from quant.data import gamelog, snapshots as slate
from quant.data.ratings import League, Rating, league, ratings_from_profiles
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


def annotate(snap: dict, fallback: dict | None = None) -> None:
    """Add `proj` to any game that lacks one (projections are frozen once made)."""
    lg = League(**snap["league"])
    todo = [rec for rec in snap["games"].values() if not rec.get("proj")]
    rows = _season_rows(snap) if todo else []
    ed = _edge_inputs(snap, rows) if todo else None
    day, late = snap["date"], edge.is_late(snap["date"])
    minor_teams = edge.minor_post_teams(rows, snap["season"], day) if todo and late else set()
    plain = edge.rule_ratings(rows, snap["season"], day) if ed else {}
    plain_lg = league(plain) if plain else lg
    for rec in todo:
        h, a = Rating(**rec["ratings"]["home"]), Rating(**rec["ratings"]["away"])
        minor = edge.minor_postseason(snap["season"], day, h.team, a.team, rec["neutral"], minor_teams)

        def numbers(h, a, lg, prior_games):
            p = eff = project(h, a, lg, rec["neutral"])
            if ed:
                factors, lgf, sday = ed
                fh = factors.get(h.team) or edge.league_team(lgf)
                fa = factors.get(a.team) or edge.league_team(lgf)
                margin, total = edge.project(h, a, lg, rec["neutral"], fh, fa, lgf, sday, h.conf == a.conf,
                                             late=late, minor_post=minor, prior_games=prior_games)
                p = Projection((total + margin) / 2, (total - margin) / 2, p.poss)
            return {"home_pts": round(p.home_pts, 2), "away_pts": round(p.away_pts, 2),
                    "poss": round(p.poss, 2), "margin": round(p.margin, 2), "total": round(p.total, 2),
                    "eff_margin": round(eff.margin, 2), "eff_total": round(eff.total, 2)}
        rec["proj"] = {**numbers(h, a, lg, C.HISTORY_PRIOR_GAMES), "minor_post": minor}
        if h.team in plain and a.team in plain:
            rec["proj"]["rules"] = numbers(plain[h.team], plain[a.team], plain_lg, C.PRIOR_GAMES)
    snap["calibration"] = _scales(snap, fallback)
    if any((g.get("proj") or {}).get("rules") for g in snap["games"].values()):
        snap["calibration"]["rules"] = _scales(rules_view(snap), (fallback or {}).get("rules") or fallback)


def _scales(snap: dict, fallback: dict | None) -> dict:
    cal = slate_calibration(snap)
    if fallback:  # openers trickle in: until a market has a slate's worth, use the last slate's scale
        for n, keys in (("n_spread", ("spread_scale", "eff_spread_scale")), ("n_total", ("total_scale", "eff_total_scale"))):
            if cal[n] < C.CALIBRATE_MIN_GAMES:
                cal.update({k: fallback[k] for k in keys if k in fallback})
    return cal


def rules_view(snap: dict) -> dict:
    """The day as the betting rules read it: each game's `proj.rules` (the projection on the ratings the rules were tested
    on) in place of `proj`, and the scales fit to those. A day from before 2026-12-23 has neither and comes back as it is."""
    cal = snap.get("calibration") or {}
    return {**snap, "calibration": cal.get("rules") or cal,
            "games": {k: {**g, "proj": {**g["proj"], **g["proj"]["rules"]}} if (g.get("proj") or {}).get("rules") else g
                      for k, g in snap["games"].items()}}


def first_look(pend: dict, profiles: dict[str, dict]) -> dict:
    """A day its first full run hasn't reached (`snapshots.load_pending`), projected with the ratings we already
    have (`profiles`: ratings.json `teams`). Never saved: the full run projects the day again."""
    snap, d = slate.evening_snapshot(pend, ratings_from_profiles(profiles)), date.fromisoformat(pend["date"])
    last = next((s for s in (slate.load(d - timedelta(days=n)) for n in range(1, 8)) if s and s.get("calibration")), {})
    annotate(snap, fallback=last.get("calibration"))
    return snap


def slate_calibration(snap: dict) -> dict:
    """The day's scales for the projection, and (`eff_*`) for the efficiency model beside it."""
    cal, eff = _fit(snap, "margin", "total"), _fit(snap, "eff_margin", "eff_total")
    return {**cal, "eff_spread_scale": eff["spread_scale"], "eff_total_scale": eff["total_scale"]}


def _fit(snap: dict, margin: str, total: str) -> dict:
    sp, tot = [], []
    for rec in snap["games"].values():
        lt = (rec.get("lines") or {}).get("latest") or {}
        if (rec.get("proj") or {}).get(margin) is None:
            continue
        if lt.get("home_spread") is not None:
            sp.append((rec["proj"][margin], -lt["home_spread"]))
        if lt.get("total") is not None:
            tot.append((rec["proj"][total], lt["total"]))
    return calibrate(sp, tot)


def calibrated(rec: dict, cal: dict) -> Projection:
    p = rec["proj"]
    raw = Projection(p["home_pts"], p["away_pts"], p["poss"])
    return scaled(raw, cal["spread_scale"], cal["total_scale"])
