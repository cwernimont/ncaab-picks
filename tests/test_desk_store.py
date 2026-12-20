"""A new desk's first save must create the store branch (2026-12-20: a new desk, nba-picks, had no store, and
the desk's pull-before-push meant it could never push one)."""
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
