"""The SQL warehouse: everything on the store branch as tables and views. Owned by Data.

Rebuilt from scratch on every pipeline run (it's derived, never committed) and
published with the site as data/quant.db, so R, Python, DuckDB or any SQL
client can query it. Schema: docs/CONTRACTS.md and the CREATE statements below.

    python -m quant warehouse          # build ./warehouse/quant.db
    python -m quant sql "select ..."   # or a path to a .sql file
"""
import json
import sqlite3
from pathlib import Path

from quant import config as C
from quant.betting import ledger

RATING = ("rank", "adjoe", "adjde", "adjt", "barthag")
LINE = ("home_spread", "home_price", "away_price", "total", "over_price", "under_price", "at")

SCHEMA = f"""
CREATE TABLE games (
  date TEXT, game_id TEXT, season INT, tipoff TEXT, neutral INT, status TEXT,
  home TEXT, away TEXT,
  {", ".join(f"{s}_{k} {'TEXT' if k == 'record' else 'REAL'}" for s in ("home", "away") for k in RATING)},
  proj_home_pts REAL, proj_away_pts REAL, proj_poss REAL, proj_margin REAL, proj_total REAL,
  model_home_line REAL, model_total REAL,
  book TEXT, open_home_spread REAL, open_total REAL,
  {", ".join(f"{w}_{k} {'TEXT' if k == 'at' else 'REAL'}" for w in ("first", "close") for k in LINE)},
  home_score INT, away_score INT,
  PRIMARY KEY (date, game_id)
);
CREATE TABLE calibration (date TEXT PRIMARY KEY, spread_scale REAL, total_scale REAL, n_spread INT, n_total INT);
CREATE TABLE team_ratings_daily (date TEXT, team TEXT, {", ".join(f"{k} REAL" for k in RATING)},
  PRIMARY KEY (date, team));
CREATE TABLE picks ({", ".join(f"{f} {'REAL' if f in ('line','model_line','raw_edge','prob','ev','units','profit','close_line') else 'INT' if f in ('price','away_score','home_score','neutral') else 'TEXT'}" for f in ledger.FIELDS)},
  selection TEXT, clv REAL, PRIMARY KEY (pick_id));

-- Every game with its outcome against the market. "model side" = the side the
-- calibrated model preferred at the first line we saw.
CREATE VIEW v_games AS
SELECT g.*,
  home_score - away_score                       AS actual_margin,
  home_score + away_score                       AS actual_total,
  -model_home_line + first_home_spread          AS spread_edge_home,   -- >0: model likes home
  model_total - first_total                     AS total_edge_over,    -- >0: model likes over
  (home_score - away_score) + close_home_spread AS home_vs_close,      -- >0: home covered the close
  (home_score + away_score) - close_total       AS total_vs_close,
  close_home_spread - first_home_spread         AS spread_move,        -- <0: moved toward home
  close_total - first_total                     AS total_move,
  CASE WHEN home_score IS NULL OR first_home_spread IS NULL THEN NULL
       WHEN (home_score - away_score) + first_home_spread = 0 THEN NULL
       WHEN (-model_home_line + first_home_spread > 0) = ((home_score - away_score) + first_home_spread > 0) THEN 1
       ELSE 0 END                               AS spread_model_side_won,
  CASE WHEN home_score IS NULL OR first_total IS NULL THEN NULL
       WHEN home_score + away_score = first_total THEN NULL
       WHEN (model_total > first_total) = (home_score + away_score > first_total) THEN 1
       ELSE 0 END                               AS total_model_side_won
FROM games g;

CREATE VIEW v_picks AS
SELECT p.*, CASE result WHEN 'W' THEN 1 WHEN 'L' THEN 0 END AS won
FROM picks p;
"""


def build(path: Path | None = None) -> Path:
    path = path or C.WAREHOUSE
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.unlink(missing_ok=True)
    db = sqlite3.connect(tmp)
    db.executescript(SCHEMA)

    games, cals, ratings = [], [], {}
    for f in sorted(C.SNAPSHOTS.glob("*.json")) if C.SNAPSHOTS.exists() else []:
        snap = json.loads(f.read_text())
        d = snap["date"]
        cal = snap.get("calibration") or {"spread_scale": 1.0, "total_scale": 1.0, "n_spread": 0, "n_total": 0}
        cals.append((d, cal["spread_scale"], cal["total_scale"], cal["n_spread"], cal["n_total"]))
        for g in snap["games"].values():
            p, L, res = g.get("proj") or {}, g.get("lines") or {}, g.get("result") or {}
            r = g["ratings"]
            for side in ("home", "away"):
                ratings[(d, r[side]["team"])] = tuple(r[side][k] for k in RATING)
            first, close, opn = L.get("first") or {}, L.get("latest") or {}, L.get("open") or {}
            games.append((
                d, g["id"], snap["season"], g["tipoff"], int(g["neutral"]), g.get("status"), g["home"], g["away"],
                *(r[s][k] for s in ("home", "away") for k in RATING),
                p.get("home_pts"), p.get("away_pts"), p.get("poss"), p.get("margin"), p.get("total"),
                None if "margin" not in p else round(-p["margin"] * cal["spread_scale"], 2),
                None if "total" not in p else round(p["total"] * cal["total_scale"], 2),
                L.get("book"), opn.get("home_spread"), opn.get("total"),
                *(first.get(k) for k in LINE), *(close.get(k) for k in LINE),
                res.get("home_score"), res.get("away_score"),
            ))
    db.executemany(f"INSERT INTO games VALUES ({','.join('?' * len(games[0]))})" if games else "SELECT 1", games if games else [])
    db.executemany("INSERT INTO calibration VALUES (?,?,?,?,?)", cals)
    db.executemany("INSERT INTO team_ratings_daily VALUES (?,?,?,?,?,?,?)", [(d, t, *v) for (d, t), v in ratings.items()])

    picks = ledger.load(C.LEDGER)
    rows = [tuple(getattr(p, f) for f in ledger.FIELDS) + (p.selection, p.clv) for p in picks]
    if rows:
        db.executemany(f"INSERT INTO picks VALUES ({','.join('?' * len(rows[0]))})", rows)

    # Latest full team profiles (four factors etc.), columns taken from the data.
    if C.RATINGS.exists():
        prof = json.loads(C.RATINGS.read_text())
        cols = sorted({k for t in prof["teams"].values() for k in t})
        db.execute(f"CREATE TABLE teams (as_of TEXT, {', '.join(f'{c} ' + ('TEXT' if c in ('team', 'conf', 'record', 'conf_record') else 'REAL') for c in cols)}, PRIMARY KEY (team))")
        db.executemany(f"INSERT INTO teams VALUES ({','.join('?' * (len(cols) + 1))})",
                       [(prof["date"], *(t.get(c) for c in cols)) for t in prof["teams"].values()])
    else:
        db.execute("CREATE TABLE teams (as_of TEXT, team TEXT PRIMARY KEY)")
    db.commit()
    db.close()
    tmp.replace(path)
    return path


def query(sql: str, path: Path | None = None) -> tuple[list[str], list[tuple]]:
    db = sqlite3.connect(path or C.WAREHOUSE)
    try:
        cur = db.execute(sql)
        return [c[0] for c in cur.description or []], cur.fetchall()
    finally:
        db.close()


def print_table(cols: list[str], rows: list[tuple], limit: int = 200) -> None:
    def fmt(v):
        return "" if v is None else f"{v:.3f}".rstrip("0").rstrip(".") if isinstance(v, float) else str(v)
    cells = [[fmt(v) for v in r] for r in rows[:limit]]
    widths = [max([len(c)] + [len(r[i]) for r in cells]) for i, c in enumerate(cols)]
    print("  ".join(c.ljust(w) for c, w in zip(cols, widths)))
    print("  ".join("-" * w for w in widths))
    for r in cells:
        print("  ".join(v.ljust(w) for v, w in zip(r, widths)))
    if len(rows) > limit:
        print(f"... {len(rows) - limit} more rows")
