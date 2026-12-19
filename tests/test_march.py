"""Protect the closing-line sign convention, the moneyline re-signing, and tournament tagging."""
from lab.studies.march import bet
from lab.studies.march_data import classify, consensus


def _summary(details, spread, ml_home, ml_away):
    return {"header": {"competitions": [{"competitors": [
                {"homeAway": "home", "team": {"abbreviation": "CCSU"}},
                {"homeAway": "away", "team": {"abbreviation": "NCST"}}]}]},
            "pickcenter": [{"provider": {"name": "consensus", "priority": 0}, "details": details,
                            "spread": spread, "overUnder": 140.5,
                            "homeTeamOdds": {"moneyLine": ml_home, "favorite": True},
                            "awayTeamOdds": {"moneyLine": ml_away, "favorite": False}}]}


def test_march():
    # NCAA rounds, other postseason, conference tournaments, regular season.
    assert classify({"notes": [{"headline": "NCAA Men's Basketball Championship - West Region - Elite 8"}]})[:2] == ("ncaa", "E8")
    assert classify({"notes": [{"headline": "MEN'S BASKETBALL CHAMPIONSHIP - SOUTH REGION - 1st ROUND"}]})[:2] == ("ncaa", "R64")
    assert classify({"notes": [{"headline": "NIT - 1st Round"}]})[0] == "post_other"
    assert classify({"conferenceCompetition": True, "notes": [{"headline": "SEC Tournament - Final"}]})[0] == "conf"
    assert classify({"notes": []}) is None
    # Nov 2021: ESPN's details and favorite flag named CCSU, the moneylines priced N.C. State.
    assert consensus(_summary("CCSU -26.5", -26.5, 1388, -3535))["home_spread"] == 26.5
    assert consensus(_summary("CCSU -6.5", -6.5, -285, 229))["home_spread"] == -6.5
    assert consensus(_summary("EVEN", 0, -110, -110))["home_spread"] == 0.0
    # Home covers when margin + home spread > 0; pushes are 0; a 0 total is no line.
    g = {"spread": -4.0, "h_pts": 70, "a_pts": 65, "close_total": 140.0, "book": "consensus"}
    assert bet(g, "h")[0] == 1 and bet(g, "a")[0] == -1
    assert bet(dict(g, h_pts=69), "h")[0] == 0
    assert bet(g, "u")[0] == 1 and bet(dict(g, close_total=0.0), "u") is None
