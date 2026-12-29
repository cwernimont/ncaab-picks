"""Real money from shadow rules: a rule posts a real pick only when it is in LIVE_RULES and picks aren't paused."""
import json
from datetime import date

from quant import config as C
from quant.betting import picker, shadow


def _snap():
    line = {"home_spread": -4.5, "home_price": -110, "away_price": -110, "total": 140.5,
            "over_price": -105, "under_price": -115, "at": "2026-12-18T14:50:00Z"}
    game = {"id": "1", "home": "Home U", "away": "Road St.", "neutral": False, "status": "STATUS_SCHEDULED",
            "tipoff": "2026-12-19T00:00Z", "ratings": {"home": {}, "away": {}},
            "proj": {"home_pts": 72.0, "away_pts": 68.0, "poss": 68.0, "margin": 4.0, "total": 140.0,
                     "minor_post": False},
            "lines": {"book": "DraftKings", "first": dict(line), "latest": {**line, "at": "2026-12-18T14:50:00Z"},
                      "open": {"home_spread": -4.5, "total": 140.5}}}
    return {"date": "2026-12-18", "season": 2027, "games": {"1": game},
            "calibration": {"spread_scale": 1.0, "total_scale": 1.0}}


def test_live_rule_needs_listing_and_unpause(sandbox, monkeypatch):
    road = shadow.Rule("probe-road", "probe", "spread", "open", lambda g: "away", "tests", "2026", open_only=True)
    home = shadow.Rule("probe-home", "probe", "spread", "open", lambda g: "home", "tests", "2026")
    monkeypatch.setattr(shadow, "BY_ID", {**shadow.BY_ID, road.id: road, home.id: home})
    monkeypatch.setattr("quant.data.snapshots.now", lambda: "2026-12-18T15:00:00Z")
    snap = _snap()
    assert all(r in shadow.BY_ID for r in C.LIVE_RULES)  # a typo'd live id would bet nothing, silently

    monkeypatch.setattr(C, "LIVE_RULES", ["probe-road"])
    assert picker.make_picks(snap, []) == []  # paused: nothing, even for a listed rule
    monkeypatch.setattr(C, "PICKS_PAUSED", False)
    monkeypatch.setattr(C, "LIVE_RULES", [])
    assert picker.make_picks(snap, []) == []  # unlisted: the rule never bets (the EV picker finds nothing here)

    monkeypatch.setattr(C, "LIVE_RULES", ["probe-road"])
    [p] = picker.make_picks(snap, [])  # listed and unpaused: one flat pick at the opener, the EV picker idle
    assert (p.pick_id, p.rule, p.side, p.line, p.price, p.units) == ("1-spread", "probe-road", "away", 4.5, -110, C.MAX_UNITS)
    assert picker.make_picks(snap, [p]) == []  # never twice for the same game and market

    monkeypatch.setattr(C, "LIVE_RULES", ["probe-road", "probe-home"])
    assert picker.make_picks(snap, []) == []  # rules on opposite sides: no bet
    for k in ("first", "latest"):
        snap["games"]["1"]["lines"][k]["home_spread"] = -5.0  # first look is off the opener
    [p] = picker.make_picks(snap, [])
    assert p.rule == "probe-home" and p.line == -5.0  # open_only rule sits out; the other bets the line we saw

    # A quote nobody can take any more is never bet: it moved, its price moved, or we saw it long ago.
    L = snap["games"]["1"]["lines"]
    L["latest"]["home_spread"] = -6.0
    assert picker.make_picks(snap, []) == []
    L["latest"].update(home_spread=-5.0, away_price=-120)
    assert picker.make_picks(snap, []) == []
    L["latest"]["away_price"] = -110
    assert len(picker.make_picks(snap, [])) == 1
    monkeypatch.setattr("quant.data.snapshots.now", lambda: "2026-12-18T16:00:00Z")
    assert picker.make_picks(snap, []) == []


def test_expected_bets_are_the_ones_posted_near_tip(sandbox, monkeypatch):
    close = shadow.Rule("probe-close", "probe", "total", "close", lambda g: "under", "tests", "2026")
    opener = shadow.Rule("probe-open", "probe", "spread", "open", lambda g: "away", "tests", "2026")
    monkeypatch.setattr(shadow, "RULES", [close, opener])
    monkeypatch.setattr("quant.data.snapshots.now", lambda: "2026-12-18T17:00:00Z")  # seven hours before tip
    snap, book = _snap(), []
    assert shadow.post(snap, book) == []
    [e] = shadow.expected(snap, book)  # only the rule that waits for the close; its opener is long gone
    monkeypatch.setattr("quant.data.snapshots.now", lambda: "2026-12-18T23:30:00Z")
    [p] = shadow.post(snap, book)
    assert (e["rule"], e["side"], e["line"], e["price"]) == (p.rule, p.side, p.line, p.price) == ("probe-close", "under", _snap()["games"]["1"]["lines"]["latest"]["total"], -115)
    assert p.model_edge == 0.5  # the model sits half a point under the number
    assert shadow.expected(snap, [p]) == []  # once placed, it's no longer expected


def test_higher_confidence_is_set_when_the_bet_is_made(sandbox, monkeypatch):
    def pick(g):
        return "away"
    pick.best = lambda g: ("away", .031)
    sure = shadow.Rule("probe-sure", "probe", "spread", "open", pick, "tests", "2026")
    gone = shadow.Rule("probe-gone", "probe", "spread", "open", pick, "tests", "2026", status="retired")
    monkeypatch.setattr(shadow, "RULES", [sure, gone])
    monkeypatch.setattr(C, "CONFIDENT_RULES", ["probe-sure"])
    monkeypatch.setattr("quant.data.snapshots.now", lambda: "2026-12-18T15:00:00Z")
    [p] = shadow.post(_snap(), [])  # a retired rule posts nothing
    assert (p.rule, p.predicted, p.confident) == ("probe-sure", .031, True)
    p.predicted = C.CONFIDENT_CUT
    assert not p.confident  # above the cut, not at it
    p.predicted = None
    assert not p.confident  # bets from before the record began never join it


def test_history_blocks_but_never_promotes():
    past = lambda *rois: {"roi": sum(rois) / len(rois), "by_season": {str(i): {"n": 50} for i, _ in enumerate(rois)}}  # noqa: E731
    fwd = lambda n: {"n": n, "roi": 0.05, "clv_n": n, "clv_mean": 0.5, "clv_lo": 0.2, "worth": 0.03, "worth_lo": 0.01}  # noqa: E731
    ready = lambda n, h: shadow.promotion(fwd(n), "open", shadow.history(h))["ready"]  # noqa: E731
    held, failed, short = past(0.1, 0.1, -0.1), past(0.1, -0.1, -0.1), past(0.2, 0.2)
    assert ready(200, held) and not ready(199, held)
    assert not ready(5000, failed)  # no forward record outweighs years of losing
    since = lambda roi: {**held, "holdout": {"n": 90, "roi": roi}}  # noqa: E731
    assert ready(200, since(0.02)) and not ready(5000, since(-0.02))  # won only on the seasons that found it
    assert not shadow.promotion({**fwd(5000), "worth_lo": -0.02}, "open", "held")["ready"]  # beats the close, not the cut
    assert not shadow.promotion({**fwd(5000), "worth_lo": 0.004}, "open", "held")["ready"]  # clears 95%, not 99%
    assert not ready(399, short) and ready(400, short)
    assert not ready(399, None)  # no replay at all is a short history
    close = lambda n, units: shadow.promotion({**fwd(n), "units": units}, "close", "held")["ready"]  # noqa: E731
    assert close(200, 13.6) and not close(200, 13.4)  # no CLV check, so a lucky small profit isn't enough
    assert not close(800, 13.6)  # the same profit means less over more bets
    published = json.loads(C.SHADOW_REPLAY.read_text())["rules"]
    assert not [r for r in C.LIVE_RULES if shadow.history(published.get(r)) == "failed"]


def test_a_lucky_profit_the_closing_line_disputes_earns_nothing():
    def bar(clv, worth, n=300, entry="open"):
        s = {"n": n, "roi": 0.05, "units": 20.0, "clv_n": n, "clv_mean": clv, "clv_lo": clv - 0.1, "worth": worth, "worth_lo": worth - 0.005}
        return shadow.promotion(s, entry, "held")
    assert (bar(0.8, 0.03)["sharp"], bar(0.8, 0.002)["sharp"], bar(0.2, -0.03)["sharp"], bar(-0.1, -0.05)["sharp"]) == ("sharp", "leaning", "short", "against")
    assert bar(0.8, 0.03, n=C.SHARP_MIN - 1)["sharp"] == "few" and bar(0.0, -0.045, entry="close")["sharp"] == "na"
    lucky = bar(0.2, -0.03)
    assert lucky["roi"] and not shadow.earned(lucky)  # made money, but its numbers don't pay the cut
    assert shadow.earned(bar(0.8, 0.002)) and shadow.earned(bar(0.8, 0.03)) and shadow.earned(bar(0.0, -0.045, entry="close"))


def _paper(rule, posted, game, side="over", market="total", entry_at=None):
    return shadow.Paper(shadow_id=f"{game}-{rule}", rule=rule, date="2026-12-18", posted_at=posted, entry_at=entry_at or posted, tipoff="2026-12-19T00:00Z",
                        game_id=game, away="A", home="B", neutral=False, market=market, side=side, entry="open", line=140.5, price=-110,
                        book="DraftKings", open_line=140.5, move=0.0, vetoed=False)


def test_card_is_the_first_few_bets_and_counts_each_once(monkeypatch):
    monkeypatch.setattr(C, "CARD_RULES", ["a", "b"])
    monkeypatch.setattr(C, "MAX_PLAYS_PER_DAY", 2)
    book = [_paper("other", "2026-12-17T22:00:00Z", "g0"),                                       # not a card rule
            _paper("a", "2026-12-17T22:30:00Z", "g1", entry_at="2026-12-17T20:00:00Z"),           # its price was long gone
            _paper("b", "2026-12-17T23:00:00Z", "g2"), _paper("a", "2026-12-17T23:00:00Z", "g2"),  # one bet, two rules
            _paper("b", "2026-12-18T01:00:00Z", "g4"), _paper("a", "2026-12-18T00:00:00Z", "g3")]  # g4 posts third: over the limit
    assert [p.shadow_id for p in shadow.card(book)] == ["g2-a", "g3-a"]
    monkeypatch.setattr(C, "CARD_RULES", [])
    assert shadow.card(book) == []


def test_card_rules_exist_and_are_candidates():
    assert all(shadow.BY_ID[r].status in ("candidate", "live") for r in C.CARD_RULES)  # a typo'd id would empty the card, silently


def test_a_postponed_game_can_be_bet_on_its_new_day(monkeypatch):
    # ESPN keeps a game's id when it moves. The first bet ends void; it must not keep the rule off the game that is played.
    monkeypatch.setattr(shadow, "RULES", [shadow.Rule("probe-away", "probe", "spread", "pregame", lambda g: "away", "tests", "2026")])
    first, moved = _snap(), _snap()
    moved["date"] = "2026-12-26"
    moved["games"]["1"]["tipoff"] = "2026-12-27T00:00Z"
    book = shadow.post(first, [], at="2026-12-18T23:40:00Z")
    assert len(book) == 1 and not shadow.post(first, book, at="2026-12-18T23:45:00Z")
    shadow.settle(book, {"2026-12-18": first}, date(2026, 12, 23))
    assert book[0].result == "void"
    again = shadow.post(moved, book, at="2026-12-26T23:40:00Z")
    assert [p.date for p in again] == ["2026-12-26"] and again[0].shadow_id != book[0].shadow_id
    assert not shadow.post(moved, book + again, at="2026-12-26T23:45:00Z")
