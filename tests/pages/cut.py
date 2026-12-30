"""Cut a desk's real export down to the small saved set tests/test_pages.py opens the site with.

    python -m quant export --preview && python tests/pages/cut.py site/data      # writes tests/pages/<sport>.json

Redo it when the export gains something a page reads (docs/CONTRACTS.md), and copy the file to the other desk: both
desks keep both sports. Choose a day with six games or more still to tip. It keeps that day, tomorrow and the last
nights before it, the teams that play in them, and the paper bets on those games.
"""
import json
import sys
from pathlib import Path

NIGHTS, GAMES, TODAY = 3, 40, 14


def cut(data: Path) -> dict:
    d = {f.stem: json.loads(f.read_text()) for f in sorted(data.glob("*.json"))}
    meta, table = d["meta"], d["games_table"]
    at = {c if isinstance(c, str) else c[0]: i for i, c in enumerate(table["cols"])}
    get = lambda r, k: r[at[k]]  # noqa: E731
    bets = d["shadow"]["pick_table"]
    b = {c: i for i, c in enumerate(bets["cols"])}
    bet_on = {str(r[b["game_id"]]) for r in bets["rows"]}
    slate = [r for r in table["rows"] if get(r, "date") == meta["today"] and get(r, "status") == "STATUS_SCHEDULED"]
    slate = sorted(slate, key=lambda r: (str(get(r, "id")) not in bet_on, get(r, "tipoff")))[:TODAY]
    if len(slate) < 6:
        raise SystemExit(f"only {len(slate)} games still to tip on {meta['today']}: cut it on a busier day")
    nights = sorted({get(r, "date") for r in table["rows"] if get(r, "date") < meta["today"]})[-NIGHTS:]
    past = [r for r in table["rows"] if get(r, "date") in nights]
    past = sorted(past, key=lambda r: (get(r, "date"), str(get(r, "id")) in bet_on), reverse=True)[:GAMES]
    table["rows"] = sorted(slate + past, key=lambda r: (get(r, "date"), get(r, "tipoff"), str(get(r, "id"))))
    meta["preview"] = meta["preview"][:6]
    ids = {str(get(r, "id")) for r in table["rows"]} | {str(g["id"]) for g in meta["preview"]}
    teams = {t for r in table["rows"] for t in (get(r, "home"), get(r, "away"))} | {g[k] for g in meta["preview"] for k in ("home", "away")}

    def only(x: dict) -> dict:
        return {k: v for k, v in x.items() if k in teams}
    bets["rows"] = [r for r in bets["rows"] if str(r[b["game_id"]]) in ids]
    d["moves"] = {k: v for k, v in d["moves"].items() if k in ids}
    d["teams"]["teams"] = only(d["teams"]["teams"])
    meta["looks"], meta["display_names"] = only(meta["looks"]), only(meta["display_names"])
    for m in (d["model"], d["model"].get("old")):
        if m and "teams" in m:
            m["teams"] = only(m["teams"])
    d.pop("games", None)
    return d


if __name__ == "__main__":
    doc = cut(Path(sys.argv[1]))
    out = Path(__file__).parent / f"{doc['meta']['sport']['id']}.json"
    # One line a file of the export, so a diff says which part changed.
    out.write_text("{\n" + ",\n".join(f"{json.dumps(k)}: {json.dumps(v, separators=(',', ':'), ensure_ascii=False)}" for k, v in doc.items()) + "\n}\n")
    print(f"{out}: {out.stat().st_size / 1000:.0f} KB, {len(doc['games_table']['rows'])} games, {len(doc['teams']['teams'])} teams, {len(doc['shadow']['pick_table']['rows'])} bets")
