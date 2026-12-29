"""The evaluator: right about rules we made up, and never quietly changed."""
from quant import config as C
from quant.betting import evaluator as EV


def test_made_up_rules_are_judged_right():
    for entry in ("open", "close"):  # version 1 dropped every good rule that bet the close
        for past in (0, 500):
            k = EV.check(sims=400, past=past, entry=entry)
            assert k["ok"] and (entry == "close" or k["found"] > .9)


def test_a_hot_start_is_not_an_edge_and_one_night_is_not_many_bets():
    assert EV.verdict(None, (25, .20, .02))["verdict"] == "early"
    many = [(f"2027-01-{d:02d}", .03) for d in range(1, 29) for _ in range(20)]
    one = [("2027-01-01", .10)] * 60 + [("2027-01-02", -.04)] * 60  # two nights that went opposite ways
    assert EV.verdict(None, EV.evidence(many))["verdict"] == "keep"
    assert EV.evidence(one)[2] > 4 * C.EVALUATOR["noise"] / 120 ** .5


def test_log_keeps_changes_only_and_outcomes_start_the_day_after():
    v = lambda name: {"r": {"verdict": name, "n": 100, "likely": 0.0, "chance": .5}}  # noqa: E731
    log = EV.add_to_log([], "2027-01-01", v("keep"))
    log = EV.add_to_log(log, "2027-01-02", v("keep"))
    log = EV.add_to_log(log, "2027-01-05", v("drop"))
    assert [(r["date"], r["verdict"]) for r in log] == [("2027-01-01", "keep"), ("2027-01-05", "drop")]

    class Bet:
        rule, late, result, entry, open_line, line, profit = "r", False, "W", "open", None, 1.0, 1.0

        def __init__(self, day, worth):
            self.date, self.posted_at, self.worth = day, f"{day}T20:00:00Z", worth
    seen = EV.outcomes(log, [Bet("2027-01-01", 9), Bet("2027-01-03", .1), Bet("2027-01-07", -.1)])
    assert (seen["keep"]["n"], seen["keep"]["worth"], seen["drop"]["n"], seen["drop"]["worth"]) == (1, .1, 1, -.1)


def test_one_loss_does_not_undo_a_season():
    past, loss = (199, .209, .071), EV.evidence([("2027-01-01", -1.0)], "close")
    assert EV.verdict(past, loss, "close")["verdict"] == "watch"
    assert abs(EV.verdict(past, loss, "close")["likely"] - EV.verdict(past, None, "close")["likely"]) < .005
