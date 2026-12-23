"""What the market's own past says about a game, read only from past lines. For any game it gives two things:

the market number   a spread or total from ridge ratings of every team's closing lines this season (no scores, no
                    box scores), recent games counting more, each season starting from most of last season's final
                    numbers. The closing line knows who plays; our box-score ratings don't.
the recent move     how far each team's last few openers were bet, both teams together: DraftKings keeps opening
                    some teams wrong the same way.

Settings from lab/findings/2026-12-23-market-memory.md and 2026-12-23-repeat-moves.md, frozen: the paper rules
that read these were tested on exactly them. Standard library only; the lab's versions are
lab/studies/market_memory.py and repeat_moves.py.
"""
from datetime import date, timedelta

from quant.data import gamelog

HALF_LIFE = {"spread": 20, "total": 10}  # days
SHRINK, CARRY, MIN_GAMES = .5, .8, 3
LAST_MOVES, MIN_MOVES = 5, 3
SIGN = {"spread": -1, "total": 1}  # what the visitor adds to a home margin / a total


def _lined(season: int, through: str, market: str) -> list[dict]:
    if not gamelog.path(season).exists():
        return []
    return [r for r in gamelog.load(season) if r["date"] <= through and r[f"close_{market}"] is not None
            and not (market == "spread" and "close_" in (r["line_flag"] or ""))]


def _solve(rows: list[dict], asof: date, prior: dict[str, float], market: str) -> tuple[dict[str, float], float]:
    """(each team's part, home court or the league's level) by conjugate gradients on the weighted ridge equations."""
    sign = SIGN[market]
    games = [(r["home"], r["away"], 0.0 if market == "spread" and r["neutral"] else 1.0, sign * r[f"close_{market}"],
              .5 ** ((asof - date.fromisoformat(r["date"])).days / HALF_LIFE[market])) for r in rows]
    ridge = dict.fromkeys({t for g in games for t in g[:2]}, SHRINK) | {None: 1e-3}  # None: home court / level, all but free

    def gather(resid) -> dict:
        out = dict.fromkeys(ridge, 0.0)
        for (h, a, court, _, w), e in zip(games, resid):
            out[h] += w * e
            out[a] += sign * w * e
            out[None] += w * e * court
        return out

    def predict(x) -> list[float]:
        return [x[h] + sign * x[a] + court * x[None] for h, a, court, _, _ in games]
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


def _final(season: int, market: str) -> dict[str, float]:
    """A finished season's last numbers; empty when it had no lines."""
    rows = _lined(season, "9999", market)
    if len(rows) < 200:
        return {}
    return _solve(rows, date.fromisoformat(max(r["date"] for r in rows)) + timedelta(days=1), _final(season - 1, market), market)[0]


def _moves(season: int, through: str, market: str) -> dict[str, float]:
    """Each team's average open-to-close move over its last few games: toward the team, or toward the over."""
    bad = ("open_side", "open_flip", "close_") if market == "spread" else ("open_total",)
    past: dict[str, list[float]] = {}
    for r in sorted(gamelog.load(season) if gamelog.path(season).exists() else [], key=lambda r: (r["date"], r["game_id"])):
        o, c = r[f"open_{market}"], r[f"close_{market}"]
        if r["date"] > through or o is None or c is None or any(f in (r["line_flag"] or "") for f in bad):
            continue
        home = SIGN[market] * (c - o)  # toward home / the over
        past.setdefault(r["home"], []).append(home)
        past.setdefault(r["away"], []).append(SIGN[market] * home)
    return {t: sum(v[-LAST_MOVES:]) / len(v[-LAST_MOVES:]) for t, v in past.items() if len(v) >= MIN_MOVES}


def market_memory(day: str, market: str):
    """A function (home, away, neutral) -> (market number, recent move), both toward home / the over, for games on `day`;
    None where a team has too few lined games. Uses only games dated before the evening `day`'s openers post."""
    d, sign = date.fromisoformat(day), SIGN[market]
    season, through = gamelog.season_for(d), (d - timedelta(days=2)).isoformat()
    rows = _lined(season, through, market)
    count: dict[str, int] = {}
    for r in rows:
        for t in (r["home"], r["away"]):
            count[t] = count.get(t, 0) + 1
    rating, free = _solve(rows, d, _final(season - 1, market), market) if len(rows) >= 20 else ({}, 0.0)
    moves = _moves(season, through, market)

    def look(home: str, away: str, neutral: bool) -> tuple[float | None, float | None]:
        known = rating and min(count.get(home, 0), count.get(away, 0)) >= MIN_GAMES
        number = rating[home] + sign * rating[away] + (0.0 if market == "spread" and neutral else free) if known else None
        return number, moves[home] + sign * moves[away] if home in moves and away in moves else None
    return look
