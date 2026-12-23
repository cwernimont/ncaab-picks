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
    say = lambda *book: alerts.message(list(book), since, {"good", "also"}, now)
    silent = [bet(rule="watch"), bet(entry="pregame"), bet(posted_at="2026-12-23T01:30:00Z"),  # another rule, not an opener, an earlier step
              bet(entry_at="2026-12-23T00:30:00Z"), bet(tipoff="2026-12-23T01:00Z")]           # a stale quote, a game under way
    assert say(*silent) is None

    one = say(*silent, bet(), bet(rule="also"))  # two rules on one side are one bet
    assert one["title"] == "Paper bet: Road St. +4.5 (-108)"
    assert "Road St. @ Home U, Wed 8:00 PM ET" in one["body"] and "8:40 PM ET" in one["body"]
    many = say(*(bet(game=str(i)) for i in range(6)))
    assert many["title"].startswith("6 new") and "and 2 more" in many["body"]
