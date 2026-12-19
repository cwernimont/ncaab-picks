"""Print the outlier board (lab/out/outliers.json, from `python -m lab.scan --board`) as
markdown for the findings write-up, plus the noise calibration from the placebos.

    python -m lab.studies.outlier_board [--top 40] [--all]
    python -m lab.studies.outlier_board --publish [--top 10]

--publish writes the curated board the dashboard shows (quant/research/outliers.json,
committed, read by quant/site/export.py; shape in docs/CONTRACTS.md): the top scan
survivors, every rule that held on both splits, the ones the write-up says to watch, and
the hand-entered rules that held in the situations and strategy studies (CURATED below).
Production CI never runs the lab, so the site only ever sees that committed file.
"""
import argparse
import json
import math
import re
from collections import Counter
from datetime import date
from pathlib import Path

from lab.features import OUT
from lab.scan import BREAK_EVEN
from quant import config as C


def pct(x):
    return "-" if x is None else f"{x:.1%}"


def era(r):
    if "era_label" not in r:
        return "n/a (no openers before 2026)" if r["target"].endswith("_open") else "-"
    same = "same side" if r["era_same_direction"] else "flipped"
    return f"{r['era_label']} {pct(r['era_explore_win'])}->{pct(r['era_holdout_win'])} n={r['era_holdout_n']} ({same})"


def null_hold(r):
    """Chance a no-skill rule (true win rate = the side's holdout base rate) still labels HOLDS."""
    b, n = r.get("holdout_base"), r["holdout_n"]
    if b is None or n < 100:
        return 0.0
    z = (max(BREAK_EVEN, b) - b) / math.sqrt(b * (1 - b) / n)
    return 0.5 * math.erfc(z / math.sqrt(2))


# ---- publishing the dashboard's board ------------------------------------------------
PUBLISHED = Path(C.ROOT) / "quant" / "research" / "outliers.json"
HUNT = "lab/findings/2026-12-18-outlier-hunt.md"
SITUATIONS = "lab/findings/2026-12-18-situations-and-market.md"
STRATEGY = "lab/findings/2026-12-18-betting-strategy.md"
MARCH = "lab/findings/2026-12-19-march.md"
RUBRIC = "lab/findings/2026-12-19-rubric-walkforward.md"
LINE_MOVE = "lab/findings/2026-12-19-line-movement.md"

# Scan rows the write-up's verdict says to keep watching, published even outside the top N.
# (target, feature, categorical level or None). Numbers always come fresh from outliers.json.
FEATURED = [
    ("cover_open", "a_ats_rate", None),       # ATS-contrarian family (verdict 2)
    ("over_open", "d_tpr_o", None),           # one-season totals at the open (verdict 4)
    ("over_open", "s_ppg*d_tpr_o", None),
    ("over_open", "a_ast_o", None),
    ("over_open", "s_ft_o*d_opp_tech", None),
    ("cover", "c_away_conf", "Ivy"),          # era result HOLDS on the write-up's board
    ("cover_open", "wild_blend", None),       # the owner's "outrageous weights", both ways:
    ("cover", "wild_blend", None),            # held at the 2027 opener, faded vs the close
    ("over", "wild_blend", None),
]
NOTES = {
    ("cover", "c_spread_bucket"): "Home dogs of 12+ in true home games cover 55.0% over 11 seasons (773 games), "
                                  "above 50% in 8 of them. Road dogs of 12+ don't (51.4%). About 70 games a season.",
    ("cover_open", "a_ats_rate"): "ATS-contrarian family: above 50% in 10 of 11 seasons, about 52-53% overall, "
                                  "under the -110 break-even by itself. Faded on 2021-23 (51%).",
    ("cover_open", "wild_blend"): "The outrageous weights: best of 4,000 random weight vectors on the top-10 features. "
                                  "Built from ATS-form features and rides 2027's away-team tilt at the open.",
    ("cover", "wild_blend"): "The outrageous weights against the closing line: fit noise on explore, faded on the holdout.",
    ("over", "wild_blend"): "The outrageous weights against the closing total: fit noise on explore, faded on the holdout.",
    ("over_open", "s_ft_o*d_opp_tech"): "Free-throw shooting times the technical-foul gap. One season only.",
}
CONF = {"AE": "America East", "BSky": "Big Sky", "BSth": "Big South", "B10": "Big Ten", "B12": "Big 12",
        "BE": "Big East", "BW": "Big West", "Ivy": "Ivy League", "Metro": "MAAC", "Pat": "Patriot",
        "SC": "SoCon", "Slnd": "Southland", "SB": "Sun Belt", "UAC": "WAC", "MWC": "Mountain West",
        "Horz": "Horizon", "ASun": "ASUN", "Sum": "Summit League", "Amer": "American", "P12": "Pac-12"}
SIDE = {"h_": "home team's {}", "a_": "road team's {}", "d_": "{} gap (home − road)", "s_": "combined {}"}
STAT = {"ats_rate": "cover rate", "ats_streak": "ATS streak", "over_avg": "average points past the total",
        "cover_avg": "average cover margin", "cover3": "covers in the last 3", "form5_em": "last-5 efficiency margin",
        "form": "recent form", "home_stand": "homestand length", "ftr_d": "opponents' free-throw rate",
        "ftr_o": "free-throw rate", "tpr_o": "3-point attempt rate", "tp_o": "3-point %", "tp_d": "opponents' 3-point %",
        "ast_o": "assist rate", "ast_d": "opponents' assist rate", "ppg": "points per game", "ft_o": "free-throw %",
        "opp_tech": "opponents' technical fouls", "lead_ratio": "lead ratio", "chaos": "chaos index", "pf": "fouls",
        "tp_hot": "3-point heat last game", "ou_rate": "over rate", "x_orb": "offensive-rebound matchup",
        "open_skew_spread": "opener's price skew", "prev_margin": "first-meeting margin", "pace": "pace"}
WEEKDAY = dict(zip("MTWRFSU", ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]))


def describe(feature: str) -> str:
    """Plain words for a scanner feature name (h_/a_/d_/s_ prefix plus a stat)."""
    if "*" in feature:
        return " × ".join(describe(f) for f in feature.split("*")) + " (z-scores)"
    pre = feature[:2]
    if pre in SIDE and feature[2:] in STAT:
        return SIDE[pre].format(STAT[feature[2:]])
    return STAT.get(feature, feature)


def plain(r: dict) -> str:
    """'MAAC home team -> bet under' from 'c_home_conf = Metro -> bet under'."""
    rule, _, side = r["rule"].rpartition(" -> bet ")
    f = r["feature"]
    m = re.fullmatch(r"(c_\w+) = (.+)", rule)
    if m:
        lvl = m.group(2)
        name = CONF.get(lvl, lvl)
        text = {"c_home_conf": f"{name} home team", "c_away_conf": f"{name} road team",
                "c_conf_pair": f"{name} conference game", "c_weekday": f"{WEEKDAY.get(lvl, lvl)} games"}.get(m.group(1))
        if m.group(1) == "c_spread_bucket" and lvl == "[12,inf)":
            text = "Home underdog of 12+"
        text = text or rule
    elif f in ("wild_blend", "wild_top5_avg"):
        text = "Outrageous-weight blend of 10 features" + (" (5-blend average)" if f == "wild_top5_avg" else "")
    elif f in ("ridge_all", "ols_blend"):
        text = "Kitchen-sink ridge on every feature" if f == "ridge_all" else "Fitted blend of the top 10 features"
    else:
        m = re.fullmatch(r"(\S+) (<=|>=) (\S+)", rule)
        text = f"{describe(f)} {'≤' if m.group(2) == '<=' else '≥'} {m.group(3).replace('-', '−')}" if m else rule
        text = text[0].upper() + text[1:]
    return f"{text} → bet {side}"


def _slug(*parts) -> str:
    return re.sub(r"[^a-z0-9]+", "-", "-".join(str(p) for p in parts).lower()).strip("-")[:80]


def _r(x, d=4):
    return None if x is None else round(float(x), d)


def published_row(r: dict) -> dict:
    t, f = r["target"], r["feature"]
    split_c = r["split"].startswith("C")
    era = None
    if "era_label" in r:
        era = {"what": "2015-20 → 2021-23", "explore": _r(r["era_explore_win"]), "holdout": _r(r["era_holdout_win"]),
               "n": r["era_holdout_n"], "label": r["era_label"], "same_side": bool(r["era_same_direction"])}
    note = NOTES.get((t, f))
    if not note and split_c:
        note = "Found on 2026, graded once on 2027: one season, under the ~300-game line. Treat as noise until more of 2027 is in."
    if not note and r.get("both_hold"):
        note = "Held on both splits: 2015-23 → 2026-27 and, chosen independently, 2015-20 → 2021-23."
    return {
        "id": _slug("scan", t, r["rule"].split(" -> ")[0] if f.startswith("c_") else f, r["rule"].rpartition(" ")[2]),
        "rule": plain(r), "code": r["rule"], "family": "scan",
        "market": "total" if t.startswith("over") else "spread", "line": "open" if t.endswith("_open") else "close",
        "split": r["split"].split(": ", 1)[-1].replace("->", "→"),
        "explore": {"win": _r(r["explore_win"]), "n": r["explore_n"]},
        "holdout": {"win": _r(r["holdout_win"]), "n": r["holdout_n"]},
        "roi": _r(r["holdout_roi"]), "q": _r(r["q"], 2), "label": r["label"],
        "both_splits": bool(r.get("both_hold")), "era": era,
        "era_note": None if era else ("No openers before 2026" if t.endswith("_open") or split_c else None),
        "source": HUNT, "note": note,
    }


# Rules that held in the hand-built studies; numbers copied from the write-ups (re-enter
# them when a study is re-run). Same shape as published_row().
def _hand(id, rule, market, line, split, ew, en, hw, hn, roi, label, source, note, q=None, era=None, era_note=None):
    return {"id": id, "rule": rule, "code": None, "family": "situation" if id.startswith("sit-") else "strategy",
            "market": market, "line": line, "split": split, "explore": {"win": ew, "n": en},
            "holdout": {"win": hw, "n": hn}, "roi": roi, "q": q, "label": label, "both_splits": False,
            "era": era, "era_note": era_note, "source": source, "note": note}


CURATED = [
    _hand("sit-neutral-fav-fade-open", "Neutral-site favorite at the DraftKings opener → bet the underdog",
          "spread", "open", "2026 → 2027", 0.556, 522, 0.562, 249, 0.067, "HOLDS", STRATEGY,
          "Numbers with flipped openers blanked (betting strategy, section 9). The situations study had 56.3% (554) → "
          "56.0% (318), q 0.02, CLV +1.59; after cleaning the CLV is +0.09 / +0.53, so the 'line moves our way' part "
          "was mostly the data error. Mostly a Nov-Dec holiday-tournament effect; needs March 2027.",
          era_note="No openers before 2026"),
    _hand("sit-ats-skid-4", "Team on an ATS skid of 4+ straight non-covers → back it",
          "spread", "close", "2015-22 → 2026-27", 0.531, 2482, 0.531, 561, 0.015, "HOLDS", SITUATIONS,
          "Above 50% in all 11 seasons, only twice clearly above break-even. Strongest as an underdog: "
          "54.2% (1,370) → 54.5% (288). About a point of value: beats -110 only at reduced juice or stacked.",
          q=0.13, era={"what": "2023 alone", "explore": None, "holdout": 0.517, "n": 458, "label": "FADES", "same_side": True}),
    _hand("sit-lopsided-open-juice", "DraftKings opens one side at -120 or worse, the other -105 or better → bet the dear side",
          "spread", "open", "2026 → 2027", 0.533, 270, 0.594, 143, 0.079, "HOLDS", SITUATIONS,
          "Thin: 143 holdout bets. Agrees with the strategy study: on spreads, DraftKings' price shade points the right way.",
          q=0.38, era_note="No openers before 2026"),
    _hand("strat-model-under-open-3", "Model's under at the opener, gap 3+ points → bet under",
          "total", "open", "2026 → 2027", 0.550, 462, 0.536, 239, 0.021, "HOLDS", STRATEGY,
          "Explore ROI +5.0% (CLV +0.50), holdout +2.1% (CLV +0.69). The interval is about ±12% of ROI: not proven.",
          era_note="No openers before 2026"),
    _hand("strat-shade-agree-spread", "Model's spread side when DraftKings already charges -115 or more for it, gap 2+ → bet it at the close",
          "spread", "close", "2026 → 2027", 0.547, 583, 0.595, 148, 0.104, "THIN", STRATEGY,
          "The 2027 number was printed before the rule was written down, so it is really explore data. Needs Jan-Mar 2027.",
          era_note="DraftKings prices only from 2026"),
    _hand("strat-shade-agree-total-open", "Model's total side when DraftKings shades it (-112 or worse), gap 3+ → bet it at the opener",
          "total", "open", "2026 → 2027", 0.553, 338, 0.568, 146, 0.065, "THIN", STRATEGY,
          "Holdout CLV +1.16. Under 200 holdout bets.", era_note="No openers before 2026"),
    _hand("strat-dk-dog-10-open", "Underdog of 10+ at the DraftKings opener → bet the dog",
          "spread", "open", "2026 → 2027", 0.535, 1139, 0.540, 507, 0.031, "HOLDS", STRATEGY,
          "Holdout CLV +0.66. A 2026-27 DraftKings pattern: 2015-23 consensus closes don't show it (big dogs 50.4-52.8%). Walk-forward by block (lab/findings/2026-12-19-edge-portfolio.md): 649-529 (55.1%), +5.1%, above break-even in 3 of 3 test blocks, CLV +0.31; the strongest rule in that study.",
          era_note="No openers before 2026"),
    _hand("sit-conf-tourney-under-both-b2b", "Conference tournament, both teams played yesterday → bet under",
          "total", "close", "2015-23 → 2026", 0.552, 319, 0.660, 53, 0.258, "THIN", MARCH,
          "In the rule list before the first run (fatigue idea in IDEAS.md). Every consensus season 52-57% (totals exist 2018-23); "
          "2026 DraftKings 35-18, also 66% at the opener. Mostly semifinals and finals. Holdout is 53 games: noise until "
          "March 2027 adds about 50 more.", era_note="Consensus closes before 2026 carry no prices"),
    _hand("strat-rubric-no-shoot-disagree", "Rubric of turnovers, rebounding and FT rate (defense 60%) ranks a team above "
          "the power rank → back it at the close", "spread", "close", "2015-23 → 2026-27", 0.517, 8433, 0.534, 1607,
          0.020, "HOLDS", RUBRIC,
          "Chosen walk-forward from 873 weightings on earlier seasons only (the same pick every year since 2021). "
          "Above 50% in all 11 seasons, but under break-even on 2015-23 (walk-forward 51.0%, n=6,484). "
          "No line movement toward it (+0.05 pts): if real, it is a closing-line edge worth about 1 point of cover rate.",
          era_note="Walk-forward by season, not an era split"),
    _hand("strat-edge-luck-spread-open", "Edge spread side at the DraftKings opener, gap 3+, 1.5+ of it from the "
          "3P-luck / four-factor terms (not the efficiency model)", "spread", "open", "2026 → 2027", 0.642, 81, 0.658, 38,
          0.251, "THIN", LINE_MOVE,
          "The opener carries an efficiency number like ours; the line and the result move 2-5x more per point of the "
          "edge model's extra part than of the efficiency part, in every block. 77-42 (64.7%), +23.0%, CLV +1.43 over "
          "2026-27; 38-game holdout is noise. Needs the efficiency projection in the shadow view.",
          era_note="No openers before 2026"),
    _hand("strat-edge-luck-total-open", "Edge total side at the DraftKings opener, gap 4+, 1.5+ of it from the "
          "3P-luck / four-factor / totals terms", "total", "open", "2026 → 2027", 0.558, 380, 0.606, 94, 0.156, "THIN",
          LINE_MOVE,
          "Same mechanism as the spread row. 269-205 (56.8%), +8.2%, CLV +2.20 over 2026-27; Nov-Dec 2026 was 37-36. "
          "Beats the rest of the gap-4 games in every block.", era_note="No openers before 2026"),
]


def publish(rows: list[dict], top: int) -> dict:
    real = [r for r in rows if not r["feature"].startswith("pl_")]
    key = lambda r: (-(r["label"] == "HOLDS"), -(r.get("both_hold") or 0), -(r["holdout_roi"] or -9))
    pick = sorted(real, key=key)[:top] + [r for r in real if r.get("both_hold")]
    for t, f, lvl in FEATURED:
        pick += [r for r in real if r["target"] == t and r["feature"] == f
                 and (lvl is None or r["rule"].startswith(f"{f} = {lvl} "))]
    seen, out = set(), []
    for r in pick:
        row = published_row(r)
        if row["id"] not in seen:
            seen.add(row["id"])
            out.append(row)
    noise = []
    for t in sorted({r["target"] for r in rows}):
        sub = [r for r in rows if r["target"] == t]
        noise.append({"target": t, "market": "total" if t.startswith("over") else "spread",
                      "line": "open" if t.endswith("_open") else "close", "outliers": len(sub),
                      "holds": sum(r["label"] == "HOLDS" for r in sub),
                      "expected": round(sum(null_hold(r) for r in sub), 1),
                      "placebos_held": sum(r["label"] == "HOLDS" for r in sub if r["feature"].startswith("pl_"))})
    doc = {"updated": date.today().isoformat(), "break_even": round(BREAK_EVEN, 4),
           "made_by": "python -m lab.studies.outlier_board --publish", "noise": noise, "rows": out + CURATED}
    PUBLISHED.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n")
    print(f"{len(doc['rows'])} rows ({len(out)} from the scan, {len(CURATED)} hand-entered) -> {PUBLISHED}")
    return doc


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--top", type=int, default=40)
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--publish", action="store_true", help="write quant/research/outliers.json for the dashboard")
    a = ap.parse_args()
    rows = json.loads((OUT / "outliers.json").read_text())
    if a.publish:
        publish(rows, 10 if a.top == 40 else a.top)
        return
    print(f"{len(rows)} positive outliers (explore win > {BREAK_EVEN:.2%})")
    for t in sorted({r["target"] for r in rows}):
        sub = [r for r in rows if r["target"] == t]
        c = Counter(r["label"] for r in sub)
        pl = [r for r in sub if r["feature"].startswith("pl_")]
        print(f"  {t}: {len(sub)} outliers, {dict(c)}; holds rate {c['HOLDS'] / len(sub):.0%}; "
              f"placebos {sum(r['label'] == 'HOLDS' for r in pl)}/{len(pl)} hold; "
              f"both splits {sum(bool(r.get('both_hold')) for r in sub)}; "
              f"no-skill expectation {sum(null_hold(r) for r in sub):.0f} HOLDS")
    key = lambda r: (-(r["label"] == "HOLDS"), -(r.get("both_hold") or 0), -(r["holdout_roi"] or -9))
    show = sorted(rows, key=key) if a.all else sorted(rows, key=key)[:a.top]
    print("\n| # | Rule | Target | Split | Explore win / n | Holdout win / n | Lift vs side's base | Holdout ROI | q | Label | Era split (2015-20 -> 2021-23) |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    for i, r in enumerate(show, 1):
        lift = "-" if r.get("holdout_lift") is None else f"{r['holdout_lift']:+.1%}"
        print(f"| {i} | `{r['rule']}` | {r['target']} | {r['split'][0]} | {pct(r['explore_win'])} / {r['explore_n']} | "
              f"{pct(r['holdout_win'])} / {r['holdout_n']} | {lift} | {(r['holdout_roi'] or 0):+.1%} | {r['q']:.2f} | "
              f"{r['label']} | {era(r)} |")


if __name__ == "__main__":
    main()
