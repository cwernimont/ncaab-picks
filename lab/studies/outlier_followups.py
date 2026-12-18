"""Follow-ups on the outlier board's survivors (lab/findings/2026-12-18-outlier-hunt.md).

1. Big underdogs: the board's sturdiest spread rule was "home dog of 12+ covers". Is it
   home dogs, or big dogs in general? Record by season, both sides. (Descriptive: these
   seasons were already seen by the scan, so this is explore-grade evidence.)
2. ATS contrarian: fade the side that has been beating the number (d_cover_avg), and
   back road teams that keep failing to cover (a_ats_rate), by season.
3. Conference totals that held on both splits (MAAC/NEC unders, Summit overs), by season.
4. The kitchen-sink ridge on the spread: which games does it pick, and does it win
   beyond the big-dog effect? Same fit as lab.scan (leave-one-season-out on explore).

    python -m lab.studies.outlier_followups
"""
from collections import defaultdict

import numpy as np

from lab.features import FEATURES, table
from lab.scan import BREAK_EVEN, Data, _col, _standardize


def rec(w, n):
    return f"{w}-{n - w} {w / n:.1%}" if n else "-"


def big_dogs(rows):
    print("Underdog covers by season (close spread), pushes excluded")
    print(f"{'season':<8}{'home dog 12+':>18}{'away dog 12+':>18}{'any dog 12+':>18}{'any dog 7-11.5':>18}")
    tot = defaultdict(lambda: [0, 0])
    for s in sorted({r["season"] for r in rows}):
        c = defaultdict(lambda: [0, 0])
        for r in rows:
            if r["season"] != s or not r["cover"]:
                continue
            sp, home_cov = r["spread"], r["cover"] > 0
            if sp >= 12:
                keys, dog_cov = ("home", "any"), home_cov
            elif sp <= -12:
                keys, dog_cov = ("away", "any"), not home_cov
            elif 7 <= abs(sp) < 12:
                keys, dog_cov = ("mid",), home_cov if sp > 0 else not home_cov
            else:
                continue
            for k in keys:
                c[k][0] += dog_cov
                c[k][1] += 1
                tot[k][0] += dog_cov
                tot[k][1] += 1
        print(f"{s:<8}" + "".join(f"{rec(*c[k]):>18}" for k in ("home", "away", "any", "mid")))
    print(f"{'all':<8}" + "".join(f"{rec(*tot[k]):>18}" for k in ("home", "away", "any", "mid")))


def ats_contrarian(rows):
    print("\nATS contrarian by season: bet against the side whose average cover margin is higher")
    print(f"{'season':<8}{'|d_cover_avg|>=3.7':>20}{'|d_cover_avg|>=6':>20}{'away ats_rate<=.381 -> away':>30}")
    tot = defaultdict(lambda: [0, 0])
    for s in sorted({r["season"] for r in rows}):
        c = defaultdict(lambda: [0, 0])
        for r in rows:
            if r["season"] != s or not r["cover"] or r["d_cover_avg"] is None:
                continue
            home_cov = r["cover"] > 0
            for k, cut in (("a", 3.7), ("b", 6)):
                if abs(r["d_cover_avg"]) >= cut:
                    won = home_cov if r["d_cover_avg"] < 0 else not home_cov
                    c[k][0] += won
                    c[k][1] += 1
            if r["a_ats_rate"] is not None and r["a_ats_rate"] <= 0.381:
                c["c"][0] += not home_cov
                c["c"][1] += 1
        for k in c:
            tot[k][0] += c[k][0]
            tot[k][1] += c[k][1]
        print(f"{s:<8}{rec(*c['a']):>20}{rec(*c['b']):>20}{rec(*c['c']):>30}")
    print(f"{'all':<8}{rec(*tot['a']):>20}{rec(*tot['b']):>20}{rec(*tot['c']):>30}")


def conference_totals(rows):
    print("\nConference totals by season (home team's conference)")
    rules = (("Metro", False, "MAAC under"), ("NEC", False, "NEC under"), ("Sum", True, "Summit over"))
    print(f"{'season':<8}" + "".join(f"{name:>18}" for *_, name in rules))
    tot = defaultdict(lambda: [0, 0])
    for s in sorted({r["season"] for r in rows}):
        c = defaultdict(lambda: [0, 0])
        for r in rows:
            if r["season"] != s or not r["over"]:
                continue
            for conf, over, name in rules:
                if r["c_home_conf"] == conf:
                    c[name][0] += (r["over"] > 0) == over
                    c[name][1] += 1
        for k in c:
            tot[k][0] += c[k][0]
            tot[k][1] += c[k][1]
        print(f"{s:<8}" + "".join(f"{rec(*c[name]):>18}" for *_, name in rules))
    print(f"{'all':<8}" + "".join(f"{rec(*tot[name]):>18}" for *_, name in rules))


def ridge_picks(rows, explore, holdout):
    d = Data(rows, "cover", explore, holdout)
    X = {f: _col(rows, f) for f in FEATURES}
    ex = d.ex
    names = [f for f in X if (~np.isnan(X[f][ex])).mean() > 0.8]
    A = np.column_stack([_standardize(X[f], ex) for f in names])
    y = np.clip(np.nan_to_num(_col(rows, "cover")), -30, 30)
    season = d.season

    def ridge(A, t):
        lam = 50.0 * len(A) / 1000
        return np.linalg.solve(A.T @ A + lam * np.eye(A.shape[1]), A.T @ (t - t.mean()))

    s = np.zeros(len(y))
    for yr in np.unique(season[ex]):
        tr, te = ex & (season != yr), season == yr
        s[te] = A[te] @ ridge(A[tr], y[tr])
    rest = ~np.isin(season, list(explore))
    s[rest] = A[rest] @ ridge(A[ex], y[ex])
    hi, lo = np.quantile(s[ex], 0.8), np.quantile(s[ex], 0.2)
    spread = _col(rows, "spread")
    print(f"\nRidge on the spread, explore {min(explore)}-{max(explore)}, holdout {sorted(holdout)}")
    for band, mask, home in (("top 20% -> home", s >= hi, True), ("bottom 20% -> away", s <= lo, False)):
        for part, name in ((ex, "explore"), (d.ho, "holdout")):
            m = mask & part
            won = d.first[m] if home else ~d.first[m]
            dog = (spread[m] > 0) if home else (spread[m] < 0)
            big = np.abs(spread[m]) >= 12
            nb = ~(big & dog)
            print(f"  {band:<20} {name:<8} {rec(int(won.sum()), int(m.sum())):<16} picks a dog {dog.mean():.0%}, "
                  f"a 12+ dog {(big & dog).mean():.0%};  excluding 12+ dogs {rec(int(won[nb].sum()), int(nb.sum()))}")


def main():
    rows = table()
    big_dogs(rows)
    ats_contrarian(rows)
    conference_totals(rows)
    ridge_picks(rows, set(range(2015, 2024)), {2026, 2027})
    ridge_picks([r for r in rows if r["season"] <= 2023], set(range(2015, 2021)), {2021, 2022, 2023})
    print(f"\nbreak-even {BREAK_EVEN:.2%}")


if __name__ == "__main__":
    main()
