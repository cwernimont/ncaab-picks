"""The preseason rating: what a team's last four seasons and its conference say about the coming one.

Owned by the Data division. The recipe and its test are lab/findings/2026-12-23-team-history.md: on 2024-2027 it cut
the margin's squared error in every season, all of it before about day 60, against last season's rating alone.

Every rating here is against its own season's average team, more is better, from that season's games alone (no prior).
Offense, defense and pace are three separate fits, on every earlier season in the game log:

1. Last season's rating, with fitted weights (offense and defense each see both; pace sees pace).
2. Its ratings two, three and four years back, and last season's average rating of the other teams in the conference it
   plays in THIS season. Each is first stripped of what last season's rating already says about it, then shrunk (RIDGE), so
   an unknown one means "nothing new" and counts zero.
3. A team missing last season starts from its latest earlier one; a Division I newcomer from the average newcomer.

Standard library only. `python -m quant prior --season <season>` writes the result to `C.HISTORY_PRIORS`; it counts as
`C.HISTORY_PRIOR_GAMES` games. The betting rules keep the plain prior they were tested on (`plain_prior`).
"""
from collections import defaultdict
from datetime import timedelta

from quant import config as C
from quant.data import gamelog, ratings as rt

FIRST = 2015        # the first season in the game log
YEARS_BACK = 4
MIN_GAMES = 10      # a season with fewer games counts as missing
MIN_ROWS = 100      # an item known for fewer earlier team-seasons is left out of the fit
MIN_MATES = 3       # a conference average needs this many other teams
MIN_SEASONS = 3     # finished seasons needed before `season` to fit anything
RIDGE = 50.0


def final(season: int) -> dict:
    """{lo, lt, teams: {team: (offense, defense, pace) against average}, conf, all}: `teams` holds those with MIN_GAMES+."""
    rows = gamelog.load(season)
    if not rows:
        return {"teams": {}, "conf": {}, "all": {}}
    prof = rt.compute(rows, gamelog.season_days(season)[1] + timedelta(days=1), {})
    lo = sum(p["adjoe"] for p in prof.values()) / len(prof)
    lt = sum(p["adjt"] for p in prof.values()) / len(prof)
    every = {t: (p["adjoe"] - lo, lo - p["adjde"], p["adjt"] - lt) for t, p in prof.items()}
    return {"lo": lo, "lt": lt, "all": every, "conf": conferences(rows),
            "teams": {t: v for t, v in every.items() if prof[t]["games"] >= MIN_GAMES}}


def plain_final(season: int) -> dict[str, dict]:
    """The final ratings of the season before `season`, from its box scores alone: its own prior is
    left out, so it isn't counted twice (lab/findings/2026-12-18-model-review.md)."""
    return rt.compute(gamelog.load(season - 1), gamelog.season_days(season - 1)[1] + timedelta(days=1), {})


def plain_prior(season: int) -> dict[str, dict]:
    """Last season alone, pulled toward average: the committed file, or built on the spot."""
    return rt.load_prior(season) or {r["team"]: r for r in rt.make_prior(plain_final(season))}


def conferences(rows: list[dict]) -> dict[str, str]:
    """{team: conference} from the season's own games."""
    return {r[s]: C.D1_CONFERENCES.get(r[f"{s}_conf"], "") for r in rows for s in ("home", "away")}


def _solve(A: list[list[float]], b: list[float]) -> list[float]:
    """Gaussian elimination with pivoting."""
    n = len(b)
    M = [row[:] + [y] for row, y in zip(A, b)]
    for i in range(n):
        p = max(range(i, n), key=lambda k: abs(M[k][i]))
        M[i], M[p] = M[p], M[i]
        for k in range(i + 1, n):
            f = M[k][i] / M[i][i]
            for j in range(i, n + 1):
                M[k][j] -= f * M[i][j]
    x = [0.0] * n
    for i in reversed(range(n)):
        x[i] = (M[i][n] - sum(M[i][j] * x[j] for j in range(i + 1, n))) / M[i][i]
    return x


def _least_squares(X: list[list[float]], y: list[float], ridge: list[float] | None = None) -> list[float]:
    k = len(X[0])
    A = [[sum(r[i] * r[j] for r in X) for j in range(k)] for i in range(k)]
    for i, v in enumerate(ridge or ()):
        A[i][i] += v
    return _solve(A, [sum(r[i] * v for r, v in zip(X, y)) for i in range(k)])


def _base(r: tuple, c: int) -> list[float]:
    return [r[0], r[1]] if c < 2 else [r[2]]


def _items(finals: dict[int, dict], season: int, conf: dict[str, str]) -> dict[str, list[list]]:
    """{team known last season: per column [2 back, 3 back, 4 back, conference], None = unknown}."""
    last = finals[season - 1]["teams"]
    members = defaultdict(list)
    for t, c in conf.items():
        if c and t in last:
            members[c].append(t)
    out = {}
    for t in last:
        back = [finals.get(season - k, {"teams": {}})["teams"].get(t) for k in range(2, YEARS_BACK + 1)]
        mates = [x for x in members.get(conf.get(t, ""), ()) if x != t]
        out[t] = [[b and b[c] for b in back]
                  + [sum(last[x][c] for x in mates) / len(mates) if len(mates) >= MIN_MATES else None] for c in range(3)]
    return out


def _fit(finals: dict[int, dict], season: int) -> list[dict]:
    """One model a column (offense, defense, pace), learned from the team-seasons before `season`."""
    past = [(q, _items(finals, q, finals[q]["conf"])) for q in range(FIRST + 1, season) if finals[q]["teams"] and finals[q - 1]["teams"]]
    models = []
    for c in range(3):
        B, F, y = [], [], []
        for q, items in past:
            for t, it in items.items():
                if t in finals[q]["teams"]:
                    B.append(_base(finals[q - 1]["teams"][t], c))
                    F.append(it[c])
                    y.append(finals[q]["teams"][t][c])
        X, strip = [b[:] for b in B], []
        for k in range(YEARS_BACK):
            ok = [i for i, f in enumerate(F) if f[k] is not None]
            if len(ok) < MIN_ROWS:
                strip.append(None)
                continue
            q = _least_squares([[1.0] + B[i] for i in ok], [F[i][k] for i in ok])
            left = {i: F[i][k] - q[0] - sum(a * b for a, b in zip(q[1:], B[i])) for i in ok}
            mean = sum(left.values()) / len(ok)
            sd = (sum((v - mean) ** 2 for v in left.values()) / len(ok)) ** 0.5
            strip.append((q, sd))
            for i, row in enumerate(X):
                row.append(left.get(i, 0.0) / sd)
        nb = len(B[0])
        models.append({"beta": _least_squares(X, y, [0.0] * nb + [RIDGE] * (len(X[0]) - nb)), "strip": strip, "nb": nb})
    return models


def _predict(models: list[dict], r: tuple, items: list[list] | None) -> tuple:
    out = []
    for c, m in enumerate(models):
        b, j = _base(r, c), m["nb"]
        v = sum(a * x for a, x in zip(m["beta"], b))
        for k, st in enumerate(m["strip"]):
            if st is None:
                continue
            if items and items[c][k] is not None:
                v += m["beta"][j] * (items[c][k] - st[0][0] - sum(a * x for a, x in zip(st[0][1:], b))) / st[1]
            j += 1
        out.append(v)
    return tuple(out)


def make_prior(season: int, conf: dict[str, str] | None = None, finals: dict[int, dict] | None = None) -> list[dict]:
    """The preseason ratings of `season`, in the prior file's shape; [] without enough logged seasons.

    `conf`: this season's {team: conference}; a team it leaves out keeps last season's."""
    finals = finals or {s: final(s) for s in range(FIRST, season)}
    last = finals.get(season - 1) or {"teams": {}}
    if not last["teams"] or sum(bool(finals[s]["teams"]) for s in finals if s < season) < MIN_SEASONS:
        return []
    here = set(conf or last["conf"])
    conf = {**last["conf"], **(conf or {})}
    models, items = _fit(finals, season), _items(finals, season, conf)
    pred = {t: _predict(models, last["teams"][t], it) for t, it in items.items()}
    for t, v in last["all"].items():  # a handful of games last season: the plain recipe
        pred.setdefault(t, tuple((1 - C.PRIOR_REGRESS) * x for x in v))
    seen, new = set(finals[FIRST]["teams"]), []
    for s in range(FIRST + 1, season):
        new += [v for t, v in finals[s]["teams"].items() if t not in seen]
        seen |= set(finals[s]["teams"])
    for t in here - set(items):
        old = next((finals[season - k]["teams"][t] for k in range(2, YEARS_BACK + 1)
                    if t in finals.get(season - k, {"teams": {}})["teams"]), None)
        if old:
            pred[t] = _predict(models, old, None)
        elif t not in seen and len(new) >= 2:
            pred[t] = tuple(sum(v[c] for v in new) / len(new) for c in range(3))
    return [{"team": t, "conf": conf.get(t, ""), "adjoe": round(last["lo"] + v[0], 2), "adjde": round(last["lo"] - v[1], 2),
             "adjt": round(last["lt"] + v[2], 2)} for t, v in sorted(pred.items())]
