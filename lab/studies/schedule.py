"""Audit rest spots and compare historical lines on the same graded games."""
import argparse
from collections import defaultdict
from datetime import date, datetime, timedelta

from quant import config as C
from quant.data import gamelog, snapshots


def rest(rows):
    last = {}
    for row in sorted(rows, key=lambda r: r["date"]):
        day = date.fromisoformat(row["date"])
        h, a = row["home"], row["away"]
        if h in last and a in last and row["close_spread"] is not None:
            hd, ad = (day - last[h]).days, (day - last[a]).days
            if hd != ad and min(hd, ad) > 0:
                result = row["h_pts"] - row["a_pts"] + row["close_spread"]
                group = "back-to-back" if min(hd, ad) == 1 else "other unequal rest"
                yield group, result if hd > ad else -result
        last[h] = last[a] = day


def timing(season):
    for path in sorted(C.SNAPSHOTS.glob("*.json")):
        snap = snapshots.load(date.fromisoformat(path.stem))
        if snap["season"] != season:
            continue
        for game in snap["games"].values():
            lines, result = game["lines"], game.get("result")
            if not result or not lines.get("history") or not game.get("proj"):
                continue
            cutoff = datetime.fromisoformat(game["tipoff"]) - timedelta(minutes=C.PREGAME_MINUTES)
            pre = snapshots.pregame_line(game)
            if not pre or datetime.fromisoformat(pre["at"]) > cutoff:
                continue  # no quote yet, never backfill from a later observation
            quotes = {"open": lines.get("open") or {}, "pregame": pre,
                      "held (retrospective)": snapshots.held_line(game), "close": lines["latest"]}
            margin = result["home_score"] - result["away_score"]
            total = result["home_score"] + result["away_score"]
            for key, actual, model in (("home_spread", margin, game["proj"]["margin"]),
                                       ("total", -total, -game["proj"]["total"])):
                if any(q.get(key) is None for q in quotes.values()):
                    continue
                for label, q in quotes.items():
                    edge = model + q[key]
                    if edge:
                        yield f"{key} {label}", (actual + q[key]) * (1 if edge > 0 else -1)


def report(results):
    groups = defaultdict(list)
    for key, result in results:
        groups[key].append(result)
    if not groups:
        print("No eligible games")
    for key, values in sorted(groups.items()):
        print(key, "W/L/P", sum(v > 0 for v in values), sum(v < 0 for v in values), values.count(0))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("season", type=int)
    season = parser.parse_args().season
    print("Longer-rested side against closing spread")
    report(rest(gamelog.load(season)))
    print("Raw projection side by observed quote, excluding exact model ties")
    report(timing(season))
