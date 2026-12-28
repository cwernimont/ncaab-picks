"""A phone alert is what real money will one day follow: only candidate rules, only openers still worth a look."""
from datetime import datetime, timezone

from quant.betting import alerts, shadow


def bet(rule="good", game="1", side="away", **kw):
    row = dict(shadow_id=f"{game}-{rule}", rule=rule, date="2026-12-23", posted_at="2026-12-23T01:40:05Z", entry_at="2026-12-23T01:40:00Z",
               tipoff="2026-12-24T01:00Z", game_id=game, away="Road St.", home="Home U", neutral=False, market="spread", side=side,
               entry="open", line=4.5, price=-108, book="DraftKings", open_line=4.5, move=0.0, vetoed=False)
    return shadow.Paper(**{**row, **kw})


def test_alert_only_for_a_fresh_candidate_opener():
    now, since = datetime(2026, 12, 23, 1, 41, tzinfo=timezone.utc).timestamp(), "2026-12-23T01:39:58Z"
    rules = {"good": {"worth": 0.045, "slip": (0.5, 10)}, "also": {"worth": 0.01, "slip": (0.0, 0)}}
    say = lambda *book: alerts.message(list(book), since, rules, now)
    silent = [bet(rule="watch"), bet(entry="pregame"), bet(posted_at="2026-12-23T01:30:00Z"),  # another rule, not an opener, an earlier step
              bet(entry_at="2026-12-23T00:30:00Z"), bet(tipoff="2026-12-23T01:00Z")]           # a stale quote, a game under way
    assert say(*silent) is None

    one = say(*silent, bet(rule="also"), bet(model_edge=4.2))  # two rules on one side are one bet, told by the stronger
    assert one["title"] == "Road St. +4.5 (-108)" and (one["at"], one["stood"]) == ("2026-12-23T01:40:00Z", "2026-12-23T01:40:05Z")
    assert one["body"] == "Good to +4 at -108, or +4.5 at -118.\nat Home U, Wed 8:00 PM ET, ours is +0.3\nStrong paper bet at DraftKings."
    many = say(*(bet(rule="also", game=str(i)) for i in range(5)), bet(game="9"))
    assert many["title"] == "Road St. +4.5 (-108) and 5 more" and many["body"].startswith("Road St. +4.5 (-108) at Home U, good to +4\n") and "and 2 more" in many["body"]


def test_the_worst_price_worth_taking_is_never_a_better_one():
    """Read off a lock screen and bet: a sign slip here would tell the owner to take a losing number."""
    target = lambda slip, **kw: alerts._target(bet(**kw), slip)
    assert target((0.5, 10), line=-2.5, price=102) == "Good to -3 at +102, or -2.5 at -108."
    assert target((0.5, 10), market="total", side="over", line=147.5) == "Good to 148 at -108, or 147.5 at -118."
    assert target((0.5, 10), market="total", side="under", line=147.5) == "Good to 147 at -108, or 147.5 at -118."
    assert target((0.0, 0)) == "Only at +4.5 (-108) or better."
    under, over = (alerts._ours(bet(market="total", side=s, line=147.5, model_edge=5.0)) for s in ("under", "over"))
    assert under == ", ours is 142.5" and over == ", ours is 152.5"
