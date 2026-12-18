"""Publish the data as JSON next to the static dashboard in web/. Owned by the Site division.

The dashboard is plain HTML/JS that reads these files; nothing is rendered
server-side, so the UI can be changed without touching the pipeline.
"""
import json
import shutil
from dataclasses import asdict
from datetime import date, datetime, timezone

from quant import config as C
from quant import research
from quant.betting.ledger import Pick

WEB = C.WEB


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


def write(ledger: list[Pick], today: date) -> None:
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
    dump("meta.json", {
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
