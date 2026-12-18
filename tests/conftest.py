from pathlib import Path

import pytest

FIX = Path(__file__).parent / "fixtures"


@pytest.fixture
def fixture_text():
    return lambda name: (FIX / name).read_text()


@pytest.fixture
def sandbox(tmp_path, monkeypatch):
    """Point every data/site path at a temp dir and serve HTTP from fixtures."""
    from quant import config as C
    from quant import net

    data = tmp_path / "data"
    data.mkdir()
    (data / "teams.csv").write_text((C.ROOT / "data" / "teams.csv").read_text())
    monkeypatch.setattr(C, "DATA", data)
    monkeypatch.setattr(C, "LEDGER", data / "picks.csv")
    monkeypatch.setattr(C, "TEAMS", data / "teams.csv")
    monkeypatch.setattr(C, "RATINGS", data / "ratings.json")
    monkeypatch.setattr(C, "SNAPSHOTS", data / "snapshots")
    monkeypatch.setattr(C, "SITE", tmp_path / "site")

    routes = {
        "_team_results.csv": "team_results.csv",
        "_fffinal.csv": "fffinal.csv",
    }
    state = {"scoreboard": "scoreboard_pre.json"}

    def fake_get(url, **_):
        for suffix, name in routes.items():
            if url.endswith(suffix):
                return (FIX / name).read_bytes()
        if "scoreboard" in url:
            return (FIX / state["scoreboard"]).read_bytes()
        raise AssertionError(f"unexpected URL {url}")

    monkeypatch.setattr(net, "get", fake_get)
    return state
