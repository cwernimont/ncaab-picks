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
from quant import model, research
from quant.betting.ledger import Pick
from quant.data import gamelog, ratings as rt, snapshots as slate

WEB = C.WEB
# R&D's curated positive-outlier board, committed on main and refreshed by
# `python -m lab.studies.outlier_board --publish`; CI never runs the lab, so read the file.
OUTLIERS = C.ROOT / "quant" / "research" / "outliers.json"


def games_rows(look: dict | None = None) -> list[dict]:
    """Every saved game, then today's `first_look` games when its first full run hasn't happened."""
    out = []
    for snap in [*(slate.read(f) for f in sorted(C.SNAPSHOTS.glob("*.json"))), *([look] if look else [])]:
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
                "proj": g["proj"], "proj_source": proj_source(snap, g), "book": L.get("book"),
                # the numbers picks are actually made from (after slate calibration)
                "model": {"home_line": round(-g["proj"]["margin"] * cal["spread_scale"], 1),
                          "total": round(g["proj"]["total"] * cal["total_scale"], 1)},
                "open": L.get("open"), "first": L.get("first"), "close": L.get("latest"),
                "result": g.get("result"), **({"first_look": True} if snap is look else {}),
            })
    return out


def moves_doc() -> dict:
    """How each game's line moved: {game id: [[minutes since 1970, home spread, total], ...]}, one row where either
    number changed. Prices are left out. Waiting games come from the pending files; a saved day's record wins."""
    out = {}
    for f in [*sorted(C.PENDING.glob("*.json")), *sorted(C.SNAPSHOTS.glob("*.json"))]:
        for i, g in slate.read(f)["games"].items():
            path = []
            for q in (g.get("lines") or {}).get("history") or []:
                now = [q.get("home_spread"), q.get("total")]
                if now != [None, None] and (not path or path[-1][1:] != now):
                    path.append([int(datetime.fromisoformat(q["at"].replace("Z", "+00:00")).timestamp() // 60), *now])
            if path:
                out[i] = path
    return out


def first_look(today: date, listed: list[dict] | None = None) -> dict | None:
    """Today before its first full run: the games whose lines the desk already holds, plus the rest of the
    schedule (`listed`, as `preview_rows`), projected with the ratings we have. None once the day is saved.
    A failure is a warning on the run page: the page then has no games yet, as it would without this."""
    if slate.load(today) or not C.RATINGS.exists():
        return None
    try:
        saved = json.loads(C.RATINGS.read_text())
        if (today - date.fromisoformat(saved["date"])).days > C.LINES_AHEAD_DAYS + C.STALE_RATINGS_DAYS:
            return None
        pend = slate.load_pending(today) or {"date": today.isoformat(), "season": gamelog.season_for(today), "games": {}}
        for r in listed or []:
            pend["games"].setdefault(r["id"], {**{k: r[k] for k in ("id", "tipoff", "neutral", "home", "away")}, "lines": {}, "result": None})
        return model.first_look(pend, saved["teams"]) if pend["games"] else None
    except Exception as e:  # noqa: BLE001
        print(f"::warning::first look at {today} failed: {e}", flush=True)
        return None


def proj_source(snap: dict, g: dict) -> str:
    """Which model froze this game's `proj`: "edge" or "efficiency".

    Snapshots don't record the projection yet, so re-run the efficiency model on the
    snapshot's own ratings and home court (core.project's formula, but with the HCA the
    snapshot was made with): a match means the efficiency model wrote it.
    """
    named = (snap.get("params") or {}).get("projection")
    if named:
        return named
    from quant.data.ratings import Rating
    try:
        r = g["ratings"]
        hca = (snap.get("params") or {}).get("hca_eff", C.HCA_EFF)
        h, a = Rating(**r["home"]), Rating(**r["away"])
        poss = h.adjt * a.adjt / snap["league"]["tempo"]
        k = 0.0 if g["neutral"] else hca
        eff = snap["league"]["eff"]
        hp = h.adjoe * (1 + k) * a.adjde * (1 + k) / eff * poss / 100
        ap = a.adjoe * (1 - k) * h.adjde * (1 - k) / eff * poss / 100
    except (KeyError, TypeError, ZeroDivisionError):
        return "unknown"
    p = g["proj"]
    same = abs(p["margin"] - (hp - ap)) < 0.02 and abs(p["total"] - (hp + ap)) < 0.02
    return "efficiency" if same else "edge"


def model_doc(today: date) -> dict:
    """The live projection's inputs, so the Matchup tab can project any two teams.

    Team factors are season-to-date as of this morning (games before `today`), exactly what
    `quant.model.annotate` feeds `edge.project` for today's slate. `teams` is empty when the
    projection isn't "edge" or there's no game log yet; the tab then falls back to the
    efficiency model and says so.
    """
    doc = {"sport": C.SPORT, "projection": C.PROJECTION, "asof": today.isoformat(), "season_start": None,
           "hca_eff": C.HCA_EFF, "prior_games": C.HISTORY_PRIOR_GAMES, "early_days": None,
           "coef": None, "league": {}, "teams": {}}
    if C.PROJECTION != "edge":
        return doc
    try:
        from quant.model import edge
        rows = gamelog.load(gamelog.season_for(today))
        factors, lgf = edge.team_factors(rows, today.isoformat()) if rows else ({}, {})
    except Exception as e:  # noqa: BLE001 - the Matchup tab degrades to the efficiency model
        print(f"::warning::edge team factors failed: {e}", flush=True)
        return doc
    if not factors:
        return doc

    def r5(d):
        return {k: round(v, 5) for k, v in d.items()}

    plain = edge.rule_ratings(rows, gamelog.season_for(today), today.isoformat())  # what the paper-rule panel reads
    doc.update(
        old={"league": asdict(rt.league(plain)), "prior_games": C.PRIOR_GAMES,
             "teams": {t: {k: getattr(r, k) for k in ("adjoe", "adjde", "adjt")} for t, r in plain.items()}},
        season_start=min(r["date"] for r in rows), early_days=edge.EARLY_DAYS,
        coef={k: (dict(v) if isinstance(v, dict) else list(v)) for k, v in edge.PARAMS.items()},
        league=r5(lgf),
        teams={t: {"g": f["g"], "o": r5(f["o"]), "d": r5(f["d"]),
                   "tpa_o_pp": round(f["tpa_o_pp"], 5), "tpa_d_pp": round(f["tpa_d_pp"], 5)}
               for t, f in factors.items()})
    return doc


def picks_rows(ledger: list[Pick]) -> list[dict]:
    return [{**asdict(p), "selection": p.selection, "clv": p.clv} for p in ledger]


PREVIEW_LINE = ("home_spread", "home_price", "away_price", "total", "over_price", "under_price")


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
            "first": {k: getattr(L, k) for k in PREVIEW_LINE} if lined else None,
        })
    return rows


EMPTY_SHADOW = {"updated": None, "rules": [], "picks": []}


def shadow_doc() -> dict:
    """The Betting desk's paper-trade board, or an empty one when it isn't there yet.

    Paper trades never stake money; a broken report must not stop the real deploy, so the tab shows its
    empty state. The full run checks for that (`check_shadow`), so an empty record can't go unnoticed.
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
    return {**EMPTY_SHADOW, "replay_projection": replay_projection(), **doc}


def check_shadow() -> None:
    """Raise when the page just built shows no bet though the ledger holds some."""
    if C.SHADOW_LEDGER.exists() and len(C.SHADOW_LEDGER.read_text().splitlines()) > 1:
        if not json.loads((C.SITE / "data" / "shadow.json").read_text())["pick_table"]["rows"]:
            raise RuntimeError("the page has no paper bets, but the ledger does")


def replay_projection() -> str | None:
    """Which projection the shadow replay's main numbers use (`base` is the efficiency model)."""
    try:
        return json.loads(C.SHADOW_REPLAY.read_text()).get("projection")
    except (OSError, ValueError, AttributeError):
        return None


def outliers_doc() -> dict:
    """The published board, or an empty one (the Research tab shows its empty state)."""
    try:
        doc = json.loads(OUTLIERS.read_text())
    except (OSError, ValueError):
        return {"updated": None, "noise": [], "rows": []}
    rows = doc.get("rows") if isinstance(doc, dict) else None
    return doc if isinstance(rows, list) else {"updated": None, "noise": [], "rows": []}


def as_table(rows: list[dict]) -> dict:
    """{cols, rows}: the key names once instead of in every row, which is most of a big file. A nested
    dict is a column [name, its cols] holding a list (null when the dict is missing). `web/js/util.js`
    `untable` reads it back."""
    def columns(ds):
        out = []
        for k in dict.fromkeys(k for d in ds for k in d):
            inner = [d[k] for d in ds if isinstance(d.get(k), dict)]
            out.append([k, columns(inner)] if inner else k)
        return out

    def cells(cols, d):
        return [(None if d.get(c[0]) is None else cells(c[1], d[c[0]])) if isinstance(c, list) else d.get(c) for c in cols]
    cols = columns(rows)
    return {"cols": cols, "rows": [cells(cols, r) for r in rows]}


def write(ledger: list[Pick], today: date, preview=None, todays=None) -> None:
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
    dump("games_table.json", as_table(games_rows(first_look(today, todays))))
    dump("moves.json", moves_doc())
    dump("picks.json", picks_rows(ledger))
    dump("research.json", research.report())
    dump("outliers.json", outliers_doc())
    shadow = shadow_doc()
    shadow["pick_table"] = as_table(shadow.pop("picks"))
    dump("shadow.json", shadow)
    dump("model.json", model_doc(today))
    with C.TEAMS.open(encoding="utf-8") as source:
        listed = list(csv.DictReader(source))
    names = {r["team"]: r["espn_name"] for r in listed if r["espn_name"] and r["team"] != r["espn_name"]}
    looks = {r["team"]: [r["abbr"], r["color"], r["alt"]] for r in listed}
    sport = next(x for x in C.SPORTS if x["id"] == C.SPORT)
    dump("meta.json", {
        "sport": {"id": C.SPORT, "label": sport["label"], "name": sport["name"]},
        "sports": C.SPORTS,
        "display_names": names, "looks": looks, "preview": preview or [],
        "generated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "today": today.isoformat(),
        "picks_paused": C.PICKS_PAUSED,
        "params": {
            "hca_eff": C.HCA_EFF, "model_weight": C.MODEL_WEIGHT,
            "spread_sigma": C.SPREAD_SIGMA, "total_sigma": C.TOTAL_SIGMA,
            "min_ev": C.MIN_EV, "kelly_fraction": C.KELLY_FRACTION,
            "max_units": C.MAX_UNITS, "max_plays_per_day": C.MAX_PLAYS_PER_DAY, "max_raw_edge": C.MAX_RAW_EDGE,
        },
    })
    (out / ".nojekyll").write_text("")
