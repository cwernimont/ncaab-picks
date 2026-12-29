"""A new desk's first save must create the store branch (2026-12-20: a new desk, nba-picks, had no store, and
the desk's pull-before-push meant it could never push one)."""
import json
import subprocess

from quant import config as C
from quant.data import desk


def sh(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout


def test_first_save_creates_store(tmp_path, monkeypatch):
    sh(tmp_path, "init", "-q", "--bare", "remote.git")
    sh(tmp_path, "clone", "-q", "remote.git", "repo")
    repo = tmp_path / "repo"
    for k, v in (("user.name", "t"), ("user.email", "t@example.com")):
        sh(repo, "config", k, v)
    sh(repo, "commit", "-q", "--allow-empty", "-m", "main")
    sh(repo, "push", "-q", "origin", "HEAD:main")
    sh(repo, "worktree", "add", "-q", "--orphan", "-b", "store", "data")
    (repo / "data" / "picks.csv").write_text("pick_id\n")
    monkeypatch.setattr(C, "DATA", repo / "data")

    store = desk.Store()
    store.save("data: first")
    assert not store.unpushed
    assert "data: first" in sh(tmp_path / "remote.git", "log", "--oneline", "store")


def test_alarm_hears_a_broken_run_between_good_lines_passes(monkeypatch):
    # The hourly run grades the bets. The lines passes around it kept working, so its failures never came "in a row".
    from quant.data import desk
    calls, now = [], [0.0]
    issues = []

    def github(method, path, body=None):
        calls.append(method)
        if method == "POST":
            issues.append({"number": 1})
        elif method == "PATCH":
            issues.clear()
        return list(issues)
    monkeypatch.setattr(desk, "github", github)
    monkeypatch.setattr(desk.time, "time", lambda: now[0])
    a = desk.Alarm()
    a.step(True, "x", "run")
    a.step(True, "x", "lines")
    for hour in (1, 2):
        now[0] = hour * 3600
        a.step(False, "x", "run")
        a.step(True, "x", "lines")
    assert len(issues) == 1  # opened, and the good lines pass after it doesn't close it
    a.step(True, "x", "run")
    assert issues == []


def test_a_page_that_fails_to_build_costs_no_data(sandbox, monkeypatch):
    from datetime import date
    from quant import config as C, pipeline
    from quant.data import espn
    monkeypatch.setattr(pipeline, "FAILED", [])
    monkeypatch.setattr(espn, "fetch_scoreboard", lambda d: [])
    monkeypatch.setattr(pipeline, "team_profiles", lambda *a: None)
    monkeypatch.setattr(pipeline.warehouse, "build", lambda: None)
    monkeypatch.setattr(pipeline.export, "write", lambda *a: 1 / 0)
    assert pipeline.main(["run", "--date", "2026-12-18"]) == C.PARTIAL and C.SHADOW_LEDGER.exists()


def test_an_empty_bet_record_on_the_page_is_a_failure(sandbox, monkeypatch):
    # shadow_doc() keeps the page up when the report breaks, which would blank the record without a word.
    import pytest
    from quant import config as C
    from quant.betting import shadow
    from quant.site import export
    monkeypatch.setattr(shadow, "report", lambda: 1 / 0)
    (C.SITE / "data").mkdir(parents=True)

    def build():
        doc = export.shadow_doc()
        (C.SITE / "data" / "shadow.json").write_text(json.dumps({"pick_table": export.as_table(doc["picks"])}))
    build()
    export.check_shadow()  # no ledger yet: an empty page is right
    C.SHADOW_LEDGER.write_text("shadow_id\n1-rule\n")
    with pytest.raises(RuntimeError):
        export.check_shadow()
