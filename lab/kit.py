"""Shared tools for lab studies: load the dataset, split by date, score a betting rule."""
import math

from quant.research import load_rows

__all__ = ["load_rows", "split", "score", "show", "model_side", "frame", "sql"]


def split(rows: list[dict], explore_frac: float = 0.7) -> tuple[list[dict], list[dict]]:
    """Explore = earlier dates, holdout = later dates. Never shuffle: markets learn over time."""
    dates = sorted({r["date"] for r in rows})
    if len(dates) < 2:
        return rows, []
    cut = dates[max(1, int(len(dates) * explore_frac)) - 1]
    return [r for r in rows if r["date"] <= cut], [r for r in rows if r["date"] > cut]


def model_side(r: dict, market: str, line_key: str = "first") -> dict | None:
    """The side the raw model prefers at a given line, and how it did. None for pushes/missing."""
    L = r[line_key]
    if market == "spread":
        if L.get("home_spread") is None:
            return None
        edge = r["proj_margin"] + L["home_spread"]
        home = edge > 0
        v = (r["margin"] if home else -r["margin"]) + (L["home_spread"] if home else -L["home_spread"])
    else:
        if L.get("total") is None:
            return None
        edge = r["proj_total"] - L["total"]
        over = edge > 0
        v = (r["total"] - L["total"]) if over else (L["total"] - r["total"])
    if v == 0:
        return None
    return {"edge": abs(edge), "win": v > 0}


def score(bets: list[dict]) -> dict:
    """Win rate with a 95% interval and ROI at -110."""
    n = len(bets)
    if not n:
        return {"n": 0, "win_pct": None, "ci": None, "roi": None}
    w = sum(b["win"] for b in bets)
    p = w / n
    return {"n": n, "win_pct": p, "ci": 1.96 * math.sqrt(p * (1 - p) / n),
            "roi": (w * (100 / 110) - (n - w)) / n}


def show(label: str, s: dict) -> None:
    if not s["n"]:
        print(f"  {label:<28} n=0")
        return
    print(f"  {label:<28} n={s['n']:<5} win {s['win_pct']:.1%} ±{s['ci']:.1%}  ROI {s['roi']:+.1%}")


def sql(query: str) -> tuple[list[str], list[tuple]]:
    """Run SQL against the warehouse (built on demand). Stdlib only."""
    from quant import config as C
    from quant.data import warehouse
    if not C.WAREHOUSE.exists():
        warehouse.build()
    return warehouse.query(query)


def frame(query: str):
    """Run SQL against the warehouse and get a pandas DataFrame (needs `pip install -e .[lab]`)."""
    import pandas as pd
    cols, rows = sql(query)
    return pd.DataFrame(rows, columns=cols)
