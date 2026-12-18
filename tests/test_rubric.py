from lab.studies.rubric import grade, scores


def test_rubric_midrank_and_missing_factors():
    teams = {"a": {"efg_o": 1, "to_o": 2}, "b": {"efg_o": 1, "to_o": 1}, "c": {"efg_o": 2}}
    cats = [{"weight": 45, "factors": {"efg_o": 40, "to_o": 25}}]
    assert scores(teams, cats) == {"a": 10/65, "b": 35/65, "c": 1}


def test_rubric_disagreement_signs():
    row = dict(home="A", away="B", h_pts=72, a_pts=70, close_spread=-3, open_spread=-4)
    teams = {"A": {"rank": 1}, "B": {"rank": 2}}
    assert grade(row, teams, {"A": .1, "B": .8}) == (1, 1)
    assert grade(row, teams, {"A": .9, "B": .8}) is None
    assert grade(row, teams, {"A": .8, "B": .8}) is None
    assert grade(row, teams, {"A": None, "B": .8}) is None
