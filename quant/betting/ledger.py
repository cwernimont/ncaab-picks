"""The permanent record of every pick: data/picks.csv on the `store` branch. Owned by the Betting desk.

Append-only; a pick is locked once and only its result fields change. Schema: docs/CONTRACTS.md.
"""
import csv
from dataclasses import asdict, dataclass, fields
from pathlib import Path

from quant.betting.markets import payout


@dataclass
class Pick:
    pick_id: str        # "<espn game id>-<market>"
    date: str           # betting day (ET), also the snapshot file name
    made_at: str        # UTC timestamp the pick was locked
    tipoff: str
    game_id: str
    away: str
    home: str
    neutral: bool
    market: str         # spread / total
    side: str           # home / away / over / under
    line: float         # bettor's perspective
    price: int
    book: str
    model_line: float   # model's fair line, same perspective as `line`
    raw_edge: float
    prob: float
    ev: float
    units: float
    result: str = "pending"  # pending / W / L / P / void
    away_score: int | None = None
    home_score: int | None = None
    profit: float | None = None
    close_line: float | None = None  # last pre-tip line, bettor's perspective
    rule: str = ""  # the shadow rule that made it (LIVE_RULES); "" = the EV picker

    @property
    def selection(self) -> str:
        if self.market == "total":
            return f"{self.side.title()} {self.line:g}"
        team = self.home if self.side == "home" else self.away
        return f"{team} {'PK' if self.line == 0 else f'{self.line:+g}'}"

    @property
    def clv(self) -> float | None:
        """Points of closing-line value (positive = beat the close)."""
        if self.close_line is None:
            return None
        if self.market == "spread":
            return self.line - self.close_line
        return (self.close_line - self.line) if self.side == "over" else (self.line - self.close_line)

    def settle(self, result: str, home_score=None, away_score=None) -> None:
        self.result = result
        self.home_score, self.away_score = home_score, away_score
        self.profit = {"W": round(self.units * payout(self.price), 2), "L": -self.units}.get(result, 0.0)


FIELDS = [f.name for f in fields(Pick)]
_CAST = {
    "neutral": lambda s: s == "True",
    "line": float, "price": int, "model_line": float, "raw_edge": float,
    "prob": float, "ev": float, "units": float,
    "away_score": int, "home_score": int, "profit": float, "close_line": float,
}


def load(path: Path) -> list[Pick]:
    if not path.exists():
        return []
    picks = []
    with path.open() as f:
        for row in csv.DictReader(f):
            kw = {}
            for k in FIELDS:
                v = row.get(k, "")
                kw[k] = None if v == "" and k in _CAST and k != "neutral" else _CAST.get(k, str)(v)
            picks.append(Pick(**kw))
    return picks


def save(picks: list[Pick], path: Path) -> None:
    picks = sorted(picks, key=lambda p: (p.date, p.tipoff, p.pick_id))
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        for p in picks:
            row = asdict(p)
            for k in ("prob", "ev"):
                row[k] = round(row[k], 4)
            for k in ("model_line", "raw_edge"):
                row[k] = round(row[k], 2)
            w.writerow({k: ("" if v is None else v) for k, v in row.items()})


def summarize(picks: list[Pick]) -> dict:
    graded = [p for p in picks if p.result in ("W", "L", "P")]
    w = sum(p.result == "W" for p in graded)
    l = sum(p.result == "L" for p in graded)
    pu = sum(p.result == "P" for p in graded)
    risked = sum(p.units for p in graded if p.result != "P")
    profit = sum(p.profit or 0 for p in graded)
    clvs = [p.clv for p in graded if p.clv is not None]
    return {
        "w": w, "l": l, "p": pu, "n": len(graded),
        "win_pct": w / (w + l) if w + l else None,
        "profit": profit, "risked": risked,
        "roi": profit / risked if risked else None,
        "clv": sum(clvs) / len(clvs) if clvs else None,
        "clv_n": len(clvs),
    }
