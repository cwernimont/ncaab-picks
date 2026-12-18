"""Shared replay for the Betting desk's strategy studies (lab/studies/strategy_*.py).

Every season, every day: rate all teams from earlier games only (as production
would), project each game with the live model, and fit the day's slate calibration
twice, once against the opening lines and once against the closing lines. One row
per game with lines, prices, result, the raw model and both calibrations is cached
in lab/out/strategy/<season>.pkl, so the strategy sweeps run in seconds.

    python -m lab.studies.strategy_replay             # build / refresh every season's cache
    python -m lab.studies.strategy_replay 2026 2027   # just these

Also the desk's yardsticks: grading at a given line and price, ROI, intervals.
Lines: DraftKings open + close with prices for 2026-2027; 2015-2023 have a
consensus closing number only (no open, no prices: graded at -110).

Data quality: about 1% of the 2015-2023 consensus spreads are wrong (stale, or for
the other side): in games where that number and the model differ by 10+ points
the consensus line misses the final margin by 15-18 points on average and the
model by 9-10, while in the DraftKings seasons the line still beats the model
there. Left in, they show up as a fake 87% "edge" for the model's biggest gaps.
`load()` drops them by default (clean=True); the live desk would never bet them
(MAX_RAW_EDGE).

DraftKings' recorded opening number has its own problem: in about 1% of games
(mostly neutral-site November events) the open spread is for the other side
(+7.5 at the open, -7.5 at the close; the open misses the final margin by 15
points, the close by 8), and some opening totals are 8-13 points off the close.
Left in, they fake a huge "bet the open" edge and CLV. clean=True blanks those
opens (spread moved 7+ or flipped sign through 3+, total moved 8+).
"""
import math
import pickle
import sys
from datetime import date, timedelta
from multiprocessing import Pool
from pathlib import Path

from quant.data import gamelog, ratings as rt
from quant.model import project
from quant.model.core import Projection, calibrate, scaled

OUT = Path(__file__).resolve().parents[1] / "out" / "strategy"
SEASONS = [s for s in range(2015, 2028) if s not in (2024, 2025)]  # seasons with lines
EXPLORE = [s for s in SEASONS if s <= 2023]
HOLDOUT = [2026, 2027]
SUSPECT_GAP = 10.0  # model-vs-closing-spread gap that marks a consensus line as suspect
_ROWS: dict[int, list[dict]] = {}
_PRIOR: dict[int, dict] = {}


def prior(season: int) -> dict:
    """The committed prior if there is one, else last season's final ratings regressed (as `quant prior`)."""
    p = rt.load_prior(season)
    if p:
        return p
    last = gamelog.load(season - 1)
    if not last:
        return {}
    final = rt.compute(last, gamelog.season_days(season - 1)[1] + timedelta(days=1), rt.load_prior(season - 1))
    return {r["team"]: r for r in rt.make_prior(final)}


def _rate(job: tuple[int, str]) -> tuple[str, dict]:
    season, day = job
    if season not in _ROWS:
        _ROWS[season] = gamelog.load(season)
    prof = rt.compute(_ROWS[season], date.fromisoformat(day), _PRIOR[season])
    keys = rt.Rating.__dataclass_fields__
    return day, {t: {k: p[k] for k in keys} for t, p in prof.items()}


def build(season: int) -> list[dict]:
    rows = gamelog.load(season)
    if not rows:
        return []
    _PRIOR[season] = prior(season)
    days = sorted({r["date"] for r in rows})
    days = days[min(len(days) - 1, 14):]  # two weeks in, as the live backtest
    with Pool() as pool:
        rated = dict(pool.map(_rate, [(season, d) for d in days], chunksize=4))
    out = []
    for d in days:
        R = {t: rt.Rating(**v) for t, v in rated[d].items()}
        if not R:
            continue
        lg = rt.league(R)
        todays = [r for r in rows if r["date"] == d and r["home"] in R and r["away"] in R]
        games = []
        for r in todays:
            h, a = R[r["home"]], R[r["away"]]
            p = project(h, a, lg, r["neutral"])
            g = {k: r[k] for k in ("date", "game_id", "home", "away", "neutral", "conf_game", "h_pts", "a_pts",
                                   "book", *gamelog.LINES)}
            g.update(season=season, margin=r["h_pts"] - r["a_pts"], total=r["h_pts"] + r["a_pts"],
                     raw_margin=p.margin, raw_total=p.total, poss=p.poss,
                     h_rank=h.rank, a_rank=a.rank, h_em=h.adjem, a_em=a.adjem, n_slate=len(todays))
            games.append(g)
        for when in ("open", "close"):
            cal = calibrate([(g["raw_margin"], -g[f"{when}_spread"]) for g in games if g[f"{when}_spread"] is not None],
                            [(g["raw_total"], g[f"{when}_total"]) for g in games if g[f"{when}_total"] is not None])
            for g in games:
                c = scaled(Projection((g["raw_total"] + g["raw_margin"]) / 2, (g["raw_total"] - g["raw_margin"]) / 2,
                                      g["poss"]), cal["spread_scale"], cal["total_scale"])
                g[f"m_{when}"], g[f"t_{when}"] = c.margin, c.total
        out += games
    return out


def suspect(g: dict) -> bool:
    return g["close_spread"] is not None and abs(g["m_close"] + g["close_spread"]) >= SUSPECT_GAP


def bad_open(g: dict) -> bool:
    o, c = g["open_spread"], g["close_spread"]
    if o is not None and c is not None:
        if abs(c - o) >= 7 or (o * c < 0 and abs(o + c) <= 2 and abs(o) >= 3):
            return True
    ot, ct = g["open_total"], g["close_total"]
    return ot is not None and ct is not None and abs(ct - ot) >= 8


def _blank_open(g: dict) -> dict:
    for k in ("spread", "home_price", "away_price", "total", "over_price", "under_price"):
        g[f"open_{k}"] = None
    return g


def load(seasons=SEASONS, refresh: bool = False, clean: bool = True) -> list[dict]:
    """Cached replay rows for these seasons (built when missing or older than the game log).
    clean drops games whose closing spread looks wrong (see the module note)."""
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    for s in seasons:
        f, log = OUT / f"{s}.pkl", gamelog.path(s)
        if not log.exists():
            continue
        if refresh or not f.exists() or f.stat().st_mtime < log.stat().st_mtime:
            f.write_bytes(pickle.dumps(build(s)))
        rows += pickle.loads(f.read_bytes())
    if not clean:
        return rows
    return [_blank_open(g) if bad_open(g) else g for g in rows if not suspect(g)]


# --- the desk's yardsticks ---------------------------------------------------------

def payout(price: float | None) -> float:
    price = price or -110
    return price / 100 if price > 0 else 100 / -price


def side_line(g: dict, market: str, side: str, when: str) -> float | None:
    """The number from the bettor's side: home -3.5 / away +3.5 / total 141.5."""
    if market == "total":
        return g[f"{when}_total"]
    hs = g[f"{when}_spread"]
    return None if hs is None else hs if side == "home" else -hs


def side_price(g: dict, market: str, side: str, when: str) -> float:
    k = {"home": "home", "away": "away", "over": "over", "under": "under"}[side]
    return g.get(f"{when}_{k}_price") or -110


def result(g: dict, market: str, side: str, line: float) -> float:
    """Signed cover margin: >0 win, <0 loss, 0 push."""
    if market == "spread":
        return (g["margin"] if side == "home" else -g["margin"]) + line
    return (g["total"] - line) if side == "over" else (line - g["total"])


def clv(g: dict, market: str, side: str, line: float) -> float | None:
    """Points gained vs the closing number (positive = we got the better number)."""
    c = side_line(g, market, side, "close")
    if c is None:
        return None
    if market == "spread":
        return line - c
    return (c - line) if side == "over" else (line - c)


def bet(g: dict, market: str, side: str, when: str, units: float = 1.0) -> dict | None:
    """One graded bet at `when`'s line and price; None if that line is missing."""
    line = side_line(g, market, side, when)
    if line is None:
        return None
    price = side_price(g, market, side, when)
    v = result(g, market, side, line)
    profit = units * payout(price) if v > 0 else -units if v < 0 else 0.0
    return {"g": g, "season": g["season"], "date": g["date"], "market": market, "side": side, "when": when,
            "line": line, "price": price, "units": units, "res": v, "profit": profit,
            "clv": clv(g, market, side, line) if when == "open" else None}


def summary(bets: list[dict]) -> dict:
    w = sum(b["res"] > 0 for b in bets)
    l = sum(b["res"] < 0 for b in bets)
    risked = sum(b["units"] for b in bets) or 1
    profit = sum(b["profit"] for b in bets)
    n = w + l
    p = w / n if n else float("nan")
    # ROI interval from the per-bet profit spread (works for any prices / stakes)
    pr = [b["profit"] / b["units"] for b in bets if b["units"]]
    m = sum(pr) / len(pr) if pr else 0
    sd = math.sqrt(sum((x - m) ** 2 for x in pr) / max(len(pr) - 1, 1)) if pr else 0
    c = [b["clv"] for b in bets if b.get("clv") is not None]
    be = sum(1 / (1 + payout(b["price"])) for b in bets) / len(bets) if bets else float("nan")
    return {"n": len(bets), "w": w, "l": l, "win": p, "ci": 1.96 * math.sqrt(p * (1 - p) / n) if n else float("nan"),
            "units": profit, "roi": profit / risked, "roi_ci": 1.96 * sd / math.sqrt(len(pr)) if pr else float("nan"),
            "be": be, "clv": sum(c) / len(c) if c else None, "beat": sum(x > 0 for x in c) / len(c) if c else None}


def fmt(label: str, bets: list[dict], width: int = 34) -> str:
    if not bets:
        return f"  {label:<{width}} n=0"
    s = summary(bets)
    line = (f"  {label:<{width}} n={s['n']:<5} {s['w']}-{s['l']}  win {s['win']:.1%} ±{s['ci']:.1%} "
            f"(be {s['be']:.1%})  ROI {s['roi']:+.1%} ±{s['roi_ci']:.1%}  {s['units']:+.1f}u")
    if s["clv"] is not None:
        line += f"  CLV {s['clv']:+.2f} beat {s['beat']:.0%}"
    return line


def verdict(explore: list[dict], holdout: list[dict], min_hold: int = 200) -> str:
    """HOLDS / FADES / THIN for a rule found on explore, judged once on holdout."""
    if len(holdout) < min_hold:
        return "THIN"
    e, h = summary(explore), summary(holdout)
    if e["roi"] > 0 and h["roi"] > 0 and h["win"] > h["be"]:
        return "HOLDS"
    return "FADES"


def main() -> None:
    seasons = [int(x) for x in sys.argv[1:]] or SEASONS
    for s in seasons:
        rows = load([s], refresh=True)
        print(f"{s}: {len(rows)} games replayed")


if __name__ == "__main__":
    main()
