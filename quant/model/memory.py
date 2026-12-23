"""The market number: a spread for any game, read only from past closing spreads.

Ridge ratings of every team from this season's closing lines (no scores, no box scores), recent games
counting more, each season starting from most of last season's final numbers. The closing line knows who
plays; our box-score ratings don't. Settings from lab/findings/2026-12-23-market-memory.md, frozen: the
paper rule `market-move-spread-open` was tested on exactly these. Standard library only; the lab's numpy
version is lab/studies/market_memory.py.
"""
from datetime import date, timedelta

from quant.data import gamelog

HALF_LIFE, SHRINK, CARRY, MIN_GAMES = 20, .5, .8, 3


def _lined(season: int, through: str) -> list[dict]:
    if not gamelog.path(season).exists():
        return []
    return [r for r in gamelog.load(season) if r["date"] <= through and r["close_spread"] is not None
            and "close_" not in (r["line_flag"] or "")]


def _solve(rows: list[dict], asof: date, prior: dict[str, float]) -> tuple[dict[str, float], float]:
    """(team strengths, home court) by conjugate gradients on the weighted ridge equations."""
    games = [(r["home"], r["away"], 0.0 if r["neutral"] else 1.0, -r["close_spread"],
              .5 ** ((asof - date.fromisoformat(r["date"])).days / HALF_LIFE)) for r in rows]
    ridge = dict.fromkeys({t for g in games for t in g[:2]}, SHRINK) | {None: 1e-3}  # None: home court, all but free

    def gather(resid) -> dict:
        out = dict.fromkeys(ridge, 0.0)
        for (h, a, court, _, w), e in zip(games, resid):
            out[h] += w * e
            out[a] -= w * e
            out[None] += w * e * court
        return out

    def predict(x) -> list[float]:
        return [x[h] - x[a] + court * x[None] for h, a, court, _, _ in games]
    x = {t: CARRY * prior.get(t, 0.0) for t in ridge}
    r = gather(y - p for (_, _, _, y, _), p in zip(games, predict(x)))  # x is the prior, so its penalty is zero here
    p, rr = dict(r), sum(v * v for v in r.values())
    for _ in range(1000):
        if rr < 1e-14:
            break
        fit = gather(predict(p))
        Ap = {t: fit[t] + ridge[t] * p[t] for t in ridge}
        step = rr / sum(p[t] * Ap[t] for t in ridge)
        x = {t: x[t] + step * p[t] for t in ridge}
        r = {t: r[t] - step * Ap[t] for t in ridge}
        rr, old = sum(v * v for v in r.values()), rr
        p = {t: r[t] + rr / old * p[t] for t in ridge}
    return x, x.pop(None)


def _final(season: int) -> dict[str, float]:
    """A finished season's last numbers; empty when it had no lines."""
    rows = _lined(season, "9999")
    if len(rows) < 200:
        return {}
    return _solve(rows, date.fromisoformat(max(r["date"] for r in rows)) + timedelta(days=1), _final(season - 1))[0]


def market_margins(day: str):
    """A function (home, away, neutral) -> home margin the market's own past says, for games on `day`; None for a team
    with under MIN_GAMES lined games. Uses closes dated before the evening its opener posts."""
    d = date.fromisoformat(day)
    season = gamelog.season_for(d)
    rows = _lined(season, (d - timedelta(days=2)).isoformat())
    count: dict[str, int] = {}
    for r in rows:
        for t in (r["home"], r["away"]):
            count[t] = count.get(t, 0) + 1
    rating, court = _solve(rows, d, _final(season - 1)) if len(rows) >= 20 else ({}, 0.0)

    def margin(home: str, away: str, neutral: bool) -> float | None:
        if min(count.get(home, 0), count.get(away, 0)) < MIN_GAMES or not rating:
            return None
        return rating[home] - rating[away] + (0.0 if neutral else court)
    return margin
