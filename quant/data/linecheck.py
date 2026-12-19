"""Line quality: one flag per game-log row saying which of its logged lines not to trust.

`line_flag` in data/games/<season>.csv (and the warehouse's box_scores) is "" when every
check passed, else `;`-joined codes. The numbers are kept as ESPN sent them, with one
exception (close_side, below).

  close_side   the closing spread favours the team the same book's moneyline makes the
               underdog (or, with no moneyline, the team most other providers in the feed
               make the underdog). ESPN's pre-2026 consensus spread at neutral sites is
               often attached to the wrong team this way. For those older books the log
               stores the spread re-signed (and its prices swapped): ESPN's number is
               -close_spread. Re-signed, these lines miss the margin by ~9 points instead
               of ~15, but they are still noisier than clean closes, so the flag stays.
               DraftKings closes are never re-signed (none has failed this check).
  close_model  a non-DraftKings neutral-site closing spread 10+ points from our own
               pre-game ratings projection (the betting study's SUSPECT_GAP,
               lab/studies/strategy_replay.py). After re-signing, these still miss the
               margin by ~15 points to the model's ~11: flips the feed checks can't see.
               Not applied at home/away sites, where the line beats the model even at
               10+ point gaps (9.5 vs 12.6), nor to DraftKings.
  open_side    the opening spread contradicts the book's opening moneyline (DraftKings
               openers recorded for the other side).
  open_flip    the opening spread moved 7+ points to the close, or is the close's mirror
               image (sign flipped, 3+ points): the betting desk's bad-open rule.
  open_total   the opening total sits 8+ points from the close.

Close-based work drops `close_*`; open-based work drops `open_*` as well. Evidence:
lab/findings/2026-12-19-line-hygiene.md.
"""
from datetime import date

from quant import config as C
from quant.data import espn, ratings as rt

MODEL_GAP = 10.0
MODEL_MIN_GAMES = 5  # without a prior, a team's rating means little before this many games
OPEN_MOVE = 7.0
OPEN_MIRROR = 3.0
OPEN_TOTAL_MOVE = 8.0


def resign(row: dict, ln: espn.Lines | None) -> bool:
    """Put a non-DraftKings closing spread pinned to the wrong team on the right one (see
    close_side). Sets it from the feed, so running it twice changes nothing."""
    if ln is None or ln.book == "DraftKings" or ln.home_spread is None or not ln.close_side_suspect:
        return False
    row["close_spread"] = -ln.home_spread
    row["close_home_price"], row["close_away_price"] = ln.away_price, ln.home_price
    return True


def flags(row: dict, ln: espn.Lines | None, model_margin: float | None = None) -> str:
    """Codes for one game-log row. `ln`: the book's lines as parsed from the feed (None when
    unavailable: the feed checks are skipped). `model_margin`: home minus away, pre-game."""
    out = []
    o, c = row.get("open_spread"), row.get("close_spread")
    if ln is not None and ln.close_side_suspect:
        out.append("close_side")
    if model_suspect(row, model_margin):
        out.append("close_model")
    if ln is not None and ln.open_side_suspect:
        out.append("open_side")
    if o is not None and c is not None and (
            abs(c - o) >= OPEN_MOVE or (o * c < 0 and abs(o + c) <= 2 and abs(o) >= OPEN_MIRROR)):
        out.append("open_flip")
    ot, ct = row.get("open_total"), row.get("close_total")
    if ot is not None and ct is not None and abs(ct - ot) >= OPEN_TOTAL_MOVE:
        out.append("open_total")
    return ";".join(out)


def model_suspect(row: dict, model_margin: float | None) -> bool:
    c = row.get("close_spread")
    return (c is not None and model_margin is not None and row.get("book") != "DraftKings"
            and row.get("neutral") and abs(model_margin + c) >= MODEL_GAP)


def add(flag: str | None, code: str) -> str:
    """`flag` with `code` added, codes kept in the order of the list above."""
    have = set(filter(None, (flag or "").split(";"))) | {code}
    return ";".join(c for c in CODES if c in have)


CODES = ("close_side", "close_model", "open_side", "open_flip", "open_total")


def margin(h: dict, a: dict, lg_eff: float, lg_tempo: float, neutral: bool) -> float:
    """Raw projected margin (home minus away) from two rating profiles: the same
    multiplicative formula as quant.model.project, which Data may not import."""
    hca = 0.0 if neutral else C.HCA_EFF
    poss = h["adjt"] * a["adjt"] / lg_tempo
    home = h["adjoe"] * (1 + hca) * a["adjde"] * (1 + hca) / lg_eff * poss / 100
    away = a["adjoe"] * (1 - hca) * h["adjde"] * (1 - hca) / lg_eff * poss / 100
    return home - away


def model_margins(season_rows: list[dict], targets: list[dict], prior: dict) -> dict[str, float]:
    """Pre-game projected margins for the `targets` that the model check applies to
    (non-DraftKings closing spreads), rating each game day from the games before it.
    Games involving a team with no prior and under MODEL_MIN_GAMES games are left out."""
    need = [r for r in targets if r.get("close_spread") is not None and r.get("book") != "DraftKings"]
    out, warm = {}, None
    for d in sorted({r["date"] for r in need}):
        prof = rt.compute(season_rows, date.fromisoformat(d), prior, warm=warm)
        warm = prof
        if not prof:
            continue
        lg_eff = sum(p["adjoe"] for p in prof.values()) / len(prof)
        lg_tempo = sum(p["adjt"] for p in prof.values()) / len(prof)
        known = {t for t, p in prof.items() if t in prior or p["games"] >= MODEL_MIN_GAMES}
        for r in need:
            if r["date"] == d and r["home"] in known and r["away"] in known:
                out[r["game_id"]] = margin(prof[r["home"]], prof[r["away"]], lg_eff, lg_tempo, r["neutral"])
    return out
