"""Publish the data as JSON next to the static dashboard in web/. Owned by the Site division.

The dashboard is plain HTML/JS that reads these files; nothing is rendered
server-side, so the UI can be changed without touching the pipeline.
"""
import csv
import json
import shutil
from dataclasses import asdict
from datetime import date, datetime, timezone

from quant import config as C
from quant import research
from quant.betting.ledger import Pick

WEB = C.WEB
# R&D's curated positive-outlier board, committed on main and refreshed by
# `python -m lab.studies.outlier_board --publish`; CI never runs the lab, so read the file.
OUTLIERS = C.ROOT / "quant" / "research" / "outliers.json"


def games_rows() -> list[dict]:
    out = []
    for f in sorted(C.SNAPSHOTS.glob("*.json")):
        snap = json.loads(f.read_text())
        cal = snap.get("calibration") or {"spread_scale": 1.0, "total_scale": 1.0}
        for g in snap["games"].values():
            if not g.get("proj"):
                continue
            L = g.get("lines") or {}
            r = g["ratings"]
            keep = ("rank", "record", "conf", "adjoe", "adjde", "adjt", "barthag")
            out.append({
                "id": g["id"], "date": snap["date"], "season": snap["season"],
                "tipoff": g["tipoff"], "neutral": g["neutral"], "status": g.get("status", ""),
                "home": g["home"], "away": g["away"],
                "hr": {k: r["home"][k] for k in keep}, "ar": {k: r["away"][k] for k in keep},
                "proj": g["proj"], "book": L.get("book"),
                # the numbers picks are actually made from (after slate calibration)
                "model": {"home_line": round(-g["proj"]["margin"] * cal["spread_scale"], 1),
                          "total": round(g["proj"]["total"] * cal["total_scale"], 1)},
                "open": L.get("open"), "first": L.get("first"), "close": L.get("latest"),
                "result": g.get("result"),
            })
    return out


def picks_rows(ledger: list[Pick]) -> list[dict]:
    return [{**asdict(p), "selection": p.selection, "clv": p.clv} for p in ledger]


def preview_rows(day, games, cross):
    """Tomorrow's D1 slate, read-only, for the Matchup game picker and its market line.

    Every scheduled game between two known teams is listed so the picker can offer it;
    `first` is null until the book posts a spread or total. Never promoted to snapshots.
    """
    rows = []
    for g in games:
        if g.state != "pre" or g.home_id not in cross or g.away_id not in cross:
            continue
        L = g.lines
        lined = L is not None and (L.home_spread is not None or L.total is not None)
        rows.append({
            "id": g.id, "date": day.isoformat(), "tipoff": g.tipoff,
            "home": cross[g.home_id], "away": cross[g.away_id], "neutral": g.neutral,
            "first": {"home_spread": L.home_spread, "total": L.total} if lined else None,
        })
    return rows


EMPTY_SHADOW = {"updated": None, "rules": [], "picks": []}


def shadow_doc() -> dict:
    """The Betting desk's paper-trade board, or an empty one when it isn't there yet.

    Paper trades never stake money; a broken report must not stop the real deploy, so
    any failure is a warning on the run page and the tab shows its empty state.
    """
    try:
        from quant.betting import shadow
    except ImportError:
        return dict(EMPTY_SHADOW)
    try:
        doc = shadow.report()
    except Exception as e:  # noqa: BLE001 - keep the dashboard up; say what broke
        print(f"::warning::shadow book report failed: {e}", flush=True)
        return dict(EMPTY_SHADOW)
    if not isinstance(doc, dict):
        return dict(EMPTY_SHADOW)
    return {**EMPTY_SHADOW, **doc}


def outliers_doc() -> dict:
    """The published board, or an empty one (the Research tab shows its empty state)."""
    try:
        doc = json.loads(OUTLIERS.read_text())
    except (OSError, ValueError):
        return {"updated": None, "noise": [], "rows": []}
    rows = doc.get("rows") if isinstance(doc, dict) else None
    return doc if isinstance(rows, list) else {"updated": None, "noise": [], "rows": []}


def write(ledger: list[Pick], today: date, preview=None) -> None:
    out = C.SITE
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(WEB, out)
    data = out / "data"
    data.mkdir(exist_ok=True)

    def dump(name, obj):
        (data / name).write_text(json.dumps(obj, separators=(",", ":")))

    if C.RATINGS.exists():
        (data / "teams.json").write_text(C.RATINGS.read_text())
    if C.WAREHOUSE.exists():
        shutil.copy(C.WAREHOUSE, data / "quant.db")  # downloadable SQL warehouse
    dump("games.json", games_rows())
    dump("picks.json", picks_rows(ledger))
    dump("research.json", research.report())
    dump("outliers.json", outliers_doc())
    dump("shadow.json", shadow_doc())
    with C.TEAMS.open(encoding="utf-8") as source:
        names = {r["team"]: r["espn_name"] for r in csv.DictReader(source)
                 if r["espn_name"] and r["team"] != r["espn_name"]}
    dump("meta.json", {
        "display_names": names, "preview": preview or [],
        "generated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "today": today.isoformat(),
        "picks_paused": C.PICKS_PAUSED,
        "params": {
            "hca_eff": C.HCA_EFF, "model_weight": C.MODEL_WEIGHT,
            "spread_sigma": C.SPREAD_SIGMA, "total_sigma": C.TOTAL_SIGMA,
            "min_ev": C.MIN_EV, "kelly_fraction": C.KELLY_FRACTION,
            "max_units": C.MAX_UNITS, "max_raw_edge": C.MAX_RAW_EDGE,
        },
    })
    (out / ".nojekyll").write_text("")
