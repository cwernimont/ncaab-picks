"""Check that web/js/stats.js `edgeProject` matches quant/model/edge.py on a real slate.

    python -m quant export                       # writes site/data/model.json
    python -m quant.site.parity [YYYY-MM-DD]     # needs node; default: the newest snapshot

Projects every game in the day's snapshot the way `quant.model.annotate` does (snapshot
ratings and league, team factors as of the exported model.json at full precision), runs the JS port on the same
inputs with the exported (rounded) model.json, and fails if any margin or total differs by
0.01 points or more. Run it whenever edge.py or stats.js changes.
"""
import json
import subprocess
import sys
import tempfile
from dataclasses import replace
from pathlib import Path

from quant import config as C
from quant.data import gamelog
from quant.data.ratings import League, Rating
from quant.model import edge

TOL = 0.01
JS = """
import { readFileSync } from "node:fs";
const [stats, modelPath, casesPath] = process.argv.slice(1);
const { edgeProject } = await import(stats);
const M = JSON.parse(readFileSync(modelPath)), cases = JSON.parse(readFileSync(casesPath));
console.log(JSON.stringify(cases.map((c) => {
  const p = edgeProject(c.home, c.away, c.league, c.neutral, M, c.date, c.minor_post);
  return p ? [p.margin, p.total, p.oldMargin, p.oldTotal].filter((x) => x != null) : null;
})));
"""


def cases(snap: dict, old: dict, asof: str) -> list[dict]:
    rows = gamelog.load(snap["season"])
    factors, lgf = edge.team_factors(rows, asof)  # the page's factors; the slate can be days older
    day = edge.season_day(rows, snap["date"])
    lg = League(**snap["league"])
    out = []
    for rec in snap["games"].values():
        h, a = Rating(**rec["ratings"]["home"]), Rating(**rec["ratings"]["away"])
        fh = factors.get(h.team) or edge.league_team(lgf)
        fa = factors.get(a.team) or edge.league_team(lgf)
        minor = bool((rec.get("proj") or {}).get("minor_post"))
        m, t = edge.project(h, a, lg, rec["neutral"], fh, fa, lgf, day, h.conf == a.conf,
                            late=edge.is_late(snap["date"]), minor_post=minor, prior_games=C.HISTORY_PRIOR_GAMES)
        ho, ao = (replace(r, **old["teams"][r.team]) if r.team in old["teams"] else r for r in (h, a))
        both = h.team in old["teams"] and a.team in old["teams"]
        rm, rt = edge.project(ho, ao, League(**old["league"]), rec["neutral"], fh, fa, lgf, day, h.conf == a.conf,
                              late=edge.is_late(snap["date"]), minor_post=minor, prior_games=old["prior_games"]) if both else (None, None)
        out.append({"game": f"{a.team} at {h.team}", "home": rec["ratings"]["home"], "away": rec["ratings"]["away"],
                    "neutral": rec["neutral"], "date": snap["date"], "league": snap["league"],
                    "minor_post": minor, "py": [m, t] + ([rm, rt] if both else [])})
    return out


def main(argv: list[str]) -> int:
    snaps = sorted(C.SNAPSHOTS.glob("*.json"))
    path = C.SNAPSHOTS / f"{argv[0]}.json" if argv else (snaps[-1] if snaps else None)
    model = C.SITE / "data" / "model.json"
    if not path or not path.exists() or not model.exists():
        print("need a snapshot and site/data/model.json (run `python -m quant export`)")
        return 2
    M = json.loads(model.read_text())
    cs = cases(json.loads(path.read_text()), M.get("old") or {"teams": {}}, M["asof"])
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(cs, f)
    stats = (C.WEB / "js" / "stats.js").resolve().as_uri()
    res = subprocess.run(["node", "--input-type=module", "-e", JS, stats, str(model), f.name],
                         capture_output=True, text=True, check=True)
    Path(f.name).unlink()
    js = json.loads(res.stdout)
    if any(p is None for p in js):
        print("model.json has no edge team factors")
        return 1
    diffs = [(max(abs(j[0] - c["py"][0]), abs(j[1] - c["py"][1])), c["game"]) for j, c in zip(js, cs)]
    worst = max(diffs, default=(0.0, "-"))
    print(f"{path.stem}: {len(cs)} games, max |JS - Python| = {worst[0]:.5f} points ({worst[1]})")
    return 0 if worst[0] < TOL else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
