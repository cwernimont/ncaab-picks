"""Spreads pinned to the wrong team must never reach the betting desk (issue #24).

ESPN's feed has attached spreads to the wrong team: pre-2026 consensus closes at neutral
sites, ~1% of DraftKings openers. A flipped 2.5 is a 5-point phantom edge, under MAX_RAW_EDGE.
"""
from quant.data import espn, linecheck, snapshots

RATING = {"team": "", "conf": "", "record": "0-0", "rank": 1, "adjoe": 112.0, "adjde": 98.0,
          "adjt": 68.0, "barthag": 0.8}
WEAK = {**RATING, "adjoe": 101.0, "adjde": 104.0, "barthag": 0.4}


def game(spread, home_ml=None, away_ml=None, open_spread=None, open_ml=(None, None)):
    ln = espn.Lines(book="DraftKings", home_spread=spread, home_price=-110, away_price=-110, total=140.5,
                    home_spread_open=open_spread, home_ml=home_ml, away_ml=away_ml,
                    home_ml_open=open_ml[0], away_ml_open=open_ml[1])
    return espn.Game(id="1", tipoff="2026-12-20T00:00:00Z", state="pre", status="STATUS_SCHEDULED",
                     neutral=True, home_id="h", home_name="H", away_id="a", away_name="A", lines=ln)


def snap():
    return {"date": "2026-12-19", "league": {"eff": 105.0, "tempo": 68.0}, "games": {"1": {
        "id": "1", "tipoff": "2026-12-20T00:00:00Z", "neutral": True, "home": "H", "away": "A",
        "ratings": {"home": RATING, "away": WEAK}, "lines": {}, "result": None}}}


def run(s, g, at, monkeypatch):
    monkeypatch.setattr(snapshots, "now", lambda: at)
    return snapshots.update(s, None, None, [g], {"h": "H", "a": "A"})


def test_flipped_spread_is_never_stored(monkeypatch):
    # The home side is the moneyline favourite, but the spread says it gets 2.5: flipped.
    s, warns = run(snap(), game(2.5, -150, 125, open_spread=3.5, open_ml=(-160, 135)),
                   "2026-12-19T15:00:00Z", monkeypatch)
    L = s["games"]["1"]["lines"]
    assert L["first"]["home_spread"] is None and L["latest"]["home_spread"] is None
    assert L["first"]["total"] == 140.5  # the total is still good
    assert L["open"]["home_spread"] is None
    assert {r["why"] for r in L["rejected"]} == {"quote_side", "open_side"} and warns
    # The honest quote that follows is kept.
    s, _ = run(s, game(-2.5, -150, 125), "2026-12-19T16:00:00Z", monkeypatch)
    assert s["games"]["1"]["lines"]["latest"]["home_spread"] == -2.5

    # No moneyline: a first observation mirrored by the next quote is dropped when our
    # ratings (home ~ +11) back the new one.
    s, _ = run(snap(), game(4.5), "2026-12-19T15:00:00Z", monkeypatch)
    assert s["games"]["1"]["lines"]["first"]["home_spread"] is None  # mirrors our projection
    s = snap()
    s["games"]["1"]["ratings"]["away"] = RATING  # even teams: no projection to judge by
    s, _ = run(s, game(3.5), "2026-12-19T15:00:00Z", monkeypatch)
    assert s["games"]["1"]["lines"]["first"]["home_spread"] == 3.5
    s["games"]["1"]["ratings"]["home"] = {**RATING, "adjoe": 118.0}  # (ratings are frozen; test only)
    s, _ = run(s, game(-3.5), "2026-12-19T16:00:00Z", monkeypatch)
    L = s["games"]["1"]["lines"]
    assert L["first"]["home_spread"] is None and L["latest"]["home_spread"] == -3.5


def test_consensus_flip_is_flagged_in_the_game_log():
    # Cal v Duke, 2019-11-21, neutral: ESPN's consensus said "CAL -19" while its own
    # moneyline (and both other providers) had Duke. Duke won by 35.
    odds = [{"provider": {"name": "consensus", "priority": 0}, "details": "CAL -19", "spread": -19.0,
             "overUnder": 136.5, "homeTeamOdds": {"favorite": True, "moneyLine": 1242},
             "awayTeamOdds": {"favorite": False, "moneyLine": -3529}},
            {"provider": {"name": "teamrankings", "priority": 0}, "spread": 18.5}]
    ln = espn.parse_lines(odds)
    assert ln.home_spread == -19.0 and ln.close_side_suspect
    row = {"book": "consensus", "close_spread": -19.0, "open_spread": None, "open_total": None, "close_total": 136.5}
    assert linecheck.flags(row, ln) == "close_side"
    assert linecheck.resign(row, ln) and row["close_spread"] == 19.0  # Duke -19, from the moneyline
    assert linecheck.resign(row, ln) and row["close_spread"] == 19.0  # idempotent
    del odds[0]["homeTeamOdds"]["moneyLine"], odds[0]["awayTeamOdds"]["moneyLine"]
    assert espn.parse_lines(odds).close_side_suspect  # no moneyline: the other provider decides


def test_the_book_has_one_name():
    """ESPN wrote "Draft Kings" on some days from 2026-12-18; studies that ask for DraftKings skipped those games."""
    assert espn.parse_lines([{"provider": {"name": "Draft Kings"}}]).book == "DraftKings"


def test_teams_swapped_by_espn_keep_our_order(sandbox, monkeypatch):
    # Neutral site, 2026-12-19: ESPN listed Kentucky as home in the morning and North Carolina by tip-off. The final and
    # any later line must land on the team they belong to, or a losing bet is graded a win.
    from dataclasses import replace
    cross = {"h": "H", "a": "A"}
    s, _ = run(snap(), game(-3.5, -160, 140), "2026-12-19T15:00:00Z", monkeypatch)
    later = replace(game(4.5, 170, -200), home_id="a", away_id="h", home_name="A", away_name="H")
    s, warns = run(s, later, "2026-12-19T16:00:00Z", monkeypatch)
    rec = s["games"]["1"]
    assert not warns and rec["home"] == "H" and rec["lines"]["latest"]["home_spread"] == -4.5
    final = replace(later, state="post", status="STATUS_FINAL", home_score=74, away_score=105, lines=None)
    s, _ = run(s, final, "2026-12-20T03:00:00Z", monkeypatch)
    assert rec["result"] == {"home_score": 105, "away_score": 74}

    # A day saved before the fix is put right from the game log, and so is the bet graded on it.
    from datetime import date
    from quant.betting import ledger, shadow
    rec["result"] = {"home_score": 74, "away_score": 105}
    rec["lines"]["latest"]["home_spread"] = 4.5
    snapshots.save(s)
    row = {"home": "A", "away": "H", "h_pts": 74, "a_pts": 105, "book": "DraftKings", "line_flag": "", "close_spread": 5.5,
           "close_home_price": -108, "close_away_price": -112, "close_total": 220.5, "close_over_price": -110, "close_under_price": -110}
    assert len(snapshots.recheck(date(2026, 12, 20), {"1": row})) == 3  # the score, and the line where it is kept twice
    good = snapshots.load(date(2026, 12, 19))["games"]["1"]
    assert good["result"] == {"home_score": 105, "away_score": 74} and good["lines"]["latest"]["home_spread"] == -4.5
    assert snapshots.recheck(date(2026, 12, 20), {"1": row}) == []
    bet = shadow.Paper("1-x", "x", "2026-12-19", "", "", "", "1", "A", "H", True, "spread", "home", "open", -3.5, -110, "DraftKings", None, None, False)
    bet.settle("L", 74, 105)
    assert len(ledger.recheck([bet], {"1": row})) == 1
    assert (bet.result, bet.home_score, bet.profit, bet.close_line, bet.close_price) == ("W", 105, 0.9091, -5.5, -112)
