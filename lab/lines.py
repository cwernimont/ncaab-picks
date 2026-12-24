"""Which logged lines a study may trust: the game log's `line_flag` (quant/data/linecheck.py),
read the same way as the warehouse views v_box_scores.close_ok / open_ok / open_total_ok.

Every lab study filters lines through these functions, so a change to the line checks
reaches every backtest at once (issues #24 and #88). Each takes a game-log row, or any row that
carries its `line_flag` and lines.

    market(r)         a betting market's numbers. For some games before 2024 ESPN kept only numberFire's or
                      TeamRankings' projections: other sites' models, which nobody could bet
    close_ok(r)       the closing spread: a market's, with no close_* code
    open_ok(r)        the opening spread: no open_side / open_flip
    open_total_ok(r)  the opening total: no open_total
    clean(r)          a copy with every flagged or non-market line (and its prices) blanked

Closing totals have no other check, and none has been needed. A row whose season was never
checked (`line_flag` None) fails nothing here. Since the 2026-12-20 backfill, every season
from 2015 on is checked.
"""

from quant.data import gamelog

MODEL_SITES = ("numberfire", "teamrankings")


def _codes(r: dict) -> set[str]:
    return set(filter(None, (r.get("line_flag") or "").split(";")))


def market(r: dict) -> bool:
    return r.get("book") not in MODEL_SITES


def close_ok(r: dict) -> bool:
    return market(r) and not any(c.startswith("close_") for c in _codes(r))


def open_ok(r: dict) -> bool:
    return not _codes(r) & {"open_side", "open_flip"}


def open_total_ok(r: dict) -> bool:
    return "open_total" not in _codes(r)


BLANK = {
    close_ok: ("close_spread", "close_home_price", "close_away_price"),
    open_ok: ("open_spread", "open_home_price", "open_away_price"),
    open_total_ok: ("open_total", "open_over_price", "open_under_price"),
}


def clean(r: dict) -> dict:
    """`r` with each flagged line and its prices set to None (a new dict when anything changes)."""
    drop = [k for ok, keys in BLANK.items() if not ok(r) for k in keys] if market(r) else [k for k in gamelog.LINES if k in r]
    return {**r, **dict.fromkeys(drop)} if drop else r
