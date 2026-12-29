import json
import re
from pathlib import Path

import pytest

FIX = Path(__file__).parent / "fixtures"


def fake_box(event_id: str) -> bytes:
    """A plausible ESPN summary for a game in scoreboard_final.json."""
    board = json.loads((FIX / "scoreboard_final.json").read_text())
    ev = next(e for e in board["events"] if e["id"] == event_id)
    teams = []
    for t in ev["competitions"][0]["competitors"]:
        pts = int(t["score"])
        fgm = (pts - 15) // 2
        stats = {"fieldGoalsMade-fieldGoalsAttempted": f"{fgm}-{fgm * 2 + 5}",
                 "threePointFieldGoalsMade-threePointFieldGoalsAttempted": "7-21",
                 "freeThrowsMade-freeThrowsAttempted": f"{pts - 2 * fgm - 7}-20",
                 "offensiveRebounds": "10", "defensiveRebounds": "25",
                 "totalTurnovers": "12", "assists": "14"}
        teams.append({"team": {"id": t["team"]["id"]},
                      "statistics": [{"name": k, "displayValue": v} for k, v in stats.items()]})
    return json.dumps({"boxscore": {"teams": teams}}).encode()


@pytest.fixture
def sandbox(tmp_path, monkeypatch):
    """Point every data/site path at a temp dir and serve ESPN from fixtures."""
    from quant import config as C
    from quant.data import net

    data = tmp_path / "data"
    data.mkdir()
    monkeypatch.setattr(C, "DATA", data)
    monkeypatch.setattr(C, "LEDGER", data / "picks.csv")
    monkeypatch.setattr(C, "SHADOW_LEDGER", data / "shadow.csv")
    monkeypatch.setattr(C, "EVALUATOR_LOG", data / "evaluator_log.csv")
    monkeypatch.setattr(C, "EVALUATOR_CONTROL", data / "evaluator_control.csv")
    monkeypatch.setattr(C, "EVALUATOR_REPORT", data / "evaluator.json")
    monkeypatch.setattr(C, "RATINGS", data / "ratings.json")
    monkeypatch.setattr(C, "SNAPSHOTS", data / "snapshots")
    monkeypatch.setattr(C, "PENDING", data / "pending")
    monkeypatch.setattr(C, "EARLY", data / "early")
    monkeypatch.setattr(C, "GAMES", data / "games")
    monkeypatch.setattr(C, "SITE", tmp_path / "site")
    monkeypatch.setattr(C, "WAREHOUSE", tmp_path / "warehouse" / "quant.db")

    state = {"scoreboard": "scoreboard_pre.json"}

    def fake_get(url, **_):
        if "summary?event=" in url:
            return fake_box(re.search(r"event=(\d+)", url).group(1))
        if "scoreboard" in url:
            return (FIX / state["scoreboard"]).read_bytes()
        raise AssertionError(f"unexpected URL {url}")

    monkeypatch.setattr(net, "get", fake_get)
    return state
