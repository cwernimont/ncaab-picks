"""The desk: one long-running job that keeps the pipeline going. Owned by Data & Platform.

GitHub drops or delays most scheduled runs: from 2026-12-19 12:00 to 2026-12-20 16:20 UTC
it fired 5 of about 18 hourly pipeline runs and 8 of about 35 lines runs, and the opener,
where the edge is (lab/findings/2026-12-19-edge-rules.md), posts whenever it likes. So
instead of one cron tick per run, `python -m quant desk` loops for DESK_MINUTES:

  - a full `quant run` at :07 of every hour from 10 AM through the 11 PM hour ET, and right
    away when a desk starts inside those hours (`run` is idempotent);
  - `quant lines` every DESK_LINES_EVERY minutes in between (DESK_LINES_EVERY_EVENING in the
    busy hours, 3 PM to 2 AM ET, when openers post: polling ESPN on Fri 2026-12-18, 56 of Saturday's
    83 D1 games had lines by 8:18 PM ET, 44 already off the open, 16 more appeared by 8:38 and
    the last 11 by 8:58, 5 of those moving within 20 minutes);
  - after each step, commits data/ and pushes it to `store` (pull --rebase first);
  - after each full run, any step that wrote a bet, and the first step after 4 AM ET (when the page
    turns to the new day, `pipeline.site_today`), dispatches the deploy workflow: an opener
    is worth most in its first minutes, so its bet can't wait for the hourly run;
  - after each saved step, hands any new opener bet by a candidate rule to the `alerts` workflow
    (`quant alerts`, quant/betting/alerts.py), which reaches the owner's phone;
  - at the end, in season, dispatches its own successor (`--handoff`).

Each step runs in its own process, so a crash is a ::warning:: and the loop goes on; a step
that crashes has its unsaved data/ changes thrown away, as a failed job's were. With `--pull`
(GitHub only) the code is reset to origin/main before each step, so a merge reaches the
data within one step. Out of season the desk makes one full pass and stops.

`--dry-run` prints the plan on a simulated clock and touches nothing, e.g.
`python -m quant desk --dry-run --start 2026-12-21T00:00 --minutes 1440` for a whole day.
"""
import argparse
import json
import os
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from quant import config as C
from quant.data import gamelog

ET = ZoneInfo(C.TIMEZONE)
ALERT_TIMEOUT = 60  # seconds
TIMEOUT = {"run": 15 * 60, "lines": 5 * 60}  # seconds; a step is not started without this much time left
DRY_SECONDS = {"run": 150, "lines": 40}       # what a step takes on GitHub, for --dry-run
RUN_SOON = timedelta(minutes=2)                # skip a lines pass this close before a full run
ALARM_LABEL = "desk-alarm"
ALARM_AFTER = {"run": 2, "lines": 3}           # failed steps in a row, of one kind, before an issue is opened ...
ALARM_MINUTES = 20                             # ... once they have been failing this long
MIN_HANDOFF_MINUTES = 30                       # a desk that ends sooner (a crash loop) hands off nothing


def log(msg: str) -> None:
    print(msg, flush=True)


def warn(msg: str) -> None:
    print(f"::warning::{msg}", flush=True)


def in_season(d) -> bool:
    first, last = gamelog.season_days(gamelog.season_for(d))
    return first <= d <= last


def full_slot(now: datetime):
    """The (day, hour) whose full run is due at `now`, or None outside the full-run window."""
    t = now.astimezone(ET)
    lo, hi = C.DESK_FULL_HOURS
    return (t.date(), t.hour) if lo <= t.hour <= hi and t.minute >= C.DESK_FULL_MINUTE else None


def next_full(now: datetime) -> datetime:
    """The next :07 inside the full-run window, strictly after `now` (UTC arithmetic: DST-safe)."""
    t = now.astimezone(timezone.utc).replace(minute=C.DESK_FULL_MINUTE, second=0, microsecond=0)
    if t <= now:
        t += timedelta(hours=1)
    lo, hi = C.DESK_FULL_HOURS
    while not lo <= t.astimezone(ET).hour <= hi:
        t += timedelta(hours=1)
    return t


def lines_every(now: datetime) -> int:
    lo, hi = C.DESK_EVENING
    return C.DESK_LINES_EVERY_EVENING if (now.astimezone(ET).hour - lo) % 24 < hi - lo else C.DESK_LINES_EVERY


def loop(deadline: datetime, do, now, sleep, every: int | None = None) -> None:
    """Call do("run") / do("lines") on the desk's schedule until `deadline`."""
    done, last = set(), None
    while True:
        t = now()
        left = (deadline - t).total_seconds()
        if left < TIMEOUT["lines"]:
            return
        slot = full_slot(t)
        if slot and slot not in done and left >= TIMEOUT["run"]:
            done.add(slot)
            last = t  # a full run records lines too
            do("run")
            continue
        gap = timedelta(minutes=every or lines_every(t))
        soon = next_full(t)
        run_soon = soon - t <= RUN_SOON and (deadline - soon).total_seconds() >= TIMEOUT["run"]
        if (last is None or t - last >= gap) and not run_soon:  # a full run records lines too
            last = t
            do("lines")
            continue
        wake = min(soon, last + gap if last else soon, deadline - timedelta(seconds=TIMEOUT["lines"]))
        sleep(max(1.0, (wake - t).total_seconds()))


# --- the real steps ------------------------------------------------------------------------

def git(where, *args, check=True):
    return subprocess.run(["git", "-C", str(where), *args], capture_output=True, text=True, check=check)


def refresh_code() -> None:
    """Reset the code checkout to origin/main (data/, site/, warehouse/ are ignored, so kept)."""
    fetch = git(C.ROOT, "fetch", "-q", "--depth=1", "origin", "main", check=False)
    if fetch.returncode:
        warn(f"desk: could not fetch main ({fetch.stderr.strip()}); keeping the current code")
        return
    head, new = (git(C.ROOT, "rev-parse", ref).stdout.strip() for ref in ("HEAD", "FETCH_HEAD"))
    if head != new:
        git(C.ROOT, "reset", "-q", "--hard", "FETCH_HEAD")
        log(f"desk: code updated to {new[:7]}")


class Store:
    """data/, a worktree of the store branch: commit after every step, push when we can."""

    def __init__(self):
        self.unpushed = False

    def discard(self) -> None:
        git(C.DATA, "reset", "-q", "--hard", check=False)
        git(C.DATA, "clean", "-q", "-fd", check=False)

    def save(self, message: str) -> bool:
        """Commit and push. True when a bet or its grade changed (either ledger)."""
        git(C.DATA, "add", "-A")
        names = git(C.DATA, "diff", "--cached", "--name-only", check=False).stdout.split()
        bets = bool({C.LEDGER.name, C.SHADOW_LEDGER.name} & set(names))
        if git(C.DATA, "diff", "--cached", "--quiet", check=False).returncode:
            git(C.DATA, "commit", "-q", "-m", message)
            self.unpushed = True
        else:
            log("desk: no data changes")
        if not self.unpushed:
            return bets
        for attempt in range(3):  # history.yml may push past seasons meanwhile
            # A new desk's first push creates store: there is nothing to pull yet.
            remote = git(C.DATA, "ls-remote", "--exit-code", "--heads", "origin", "store", check=False).returncode != 2
            pull = git(C.DATA, "pull", "-q", "--rebase", "origin", "store", check=False) if remote else None
            if pull is not None and pull.returncode:
                git(C.DATA, "rebase", "--abort", check=False)
                warn(f"desk: pull --rebase failed: {pull.stderr.strip()}")
            elif git(C.DATA, "push", "-q", "origin", "HEAD:store", check=False).returncode == 0:
                self.unpushed = False
                return bets
            time.sleep(5 * (attempt + 1))
        warn("desk: could not push to store; the commit stays here for the next step")
        return False


def github(method: str, path: str, body: dict | None = None):
    """One GitHub API call on this repository; None (and a log line) without a token or on failure."""
    token, repo = os.environ.get("GITHUB_TOKEN"), os.environ.get("GITHUB_REPOSITORY")
    if not (token and repo):
        log(f"desk: no GITHUB_TOKEN/GITHUB_REPOSITORY; skipping {method} {path}")
        return None
    api = os.environ.get("GITHUB_API_URL", "https://api.github.com")
    req = urllib.request.Request(
        f"{api}/repos/{repo}/{path}", method=method, data=None if body is None else json.dumps(body).encode(),
        headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                 "X-GitHub-Api-Version": "2022-11-28"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read() or b"{}")
    except Exception as e:
        warn(f"desk: {method} {path} failed: {e}")
        return None


def dispatch(workflow: str, inputs: dict | None = None) -> bool:
    """Start a workflow on main (GITHUB_TOKEN with actions: write may dispatch new runs)."""
    return github("POST", f"actions/workflows/{workflow}/dispatches", {"ref": "main", "inputs": inputs or {}}) is not None


class Alarm:
    """One open issue while the desk is failing: opener quotes can't be collected later, and a
    warning in a job log reaches nobody. Full runs and lines passes are counted apart: a lines pass works every few minutes
    while the hourly run, which grades the bets, stays broken. Opened after ALARM_AFTER failed steps of one kind in a row
    over ALARM_MINUTES; closed once both kinds have worked since (also by a new desk, for what the last one left)."""

    def __init__(self):
        self.failed, self.good, self.clear, self.since = dict.fromkeys(ALARM_AFTER, 0), set(), False, {}

    def step(self, ok: bool, what: str, cmd: str = "lines") -> None:
        if ok:
            self.failed[cmd] = 0
            self.good.add(cmd)
            if not self.clear and self.good == set(ALARM_AFTER):
                for i in self.open() or []:
                    github("PATCH", f"issues/{i['number']}", {"state": "closed"})
                self.clear = True
            return
        self.failed[cmd] += 1
        self.good.discard(cmd)
        if self.failed[cmd] == 1:
            self.since[cmd] = time.time()
        if self.failed[cmd] >= ALARM_AFTER[cmd] and time.time() - self.since[cmd] >= ALARM_MINUTES * 60 and self.open() == []:
            github("POST", "issues", {"title": "Desk alarm: steps are failing, and quotes are being missed", "labels": [ALARM_LABEL, "div:data"],
                                      "body": f"{self.failed[cmd]} steps in a row failed, in full or in part, or could not be saved, the last one {what} ET. The reason is in the "
                                              "newest `pipeline` run under Actions. This issue closes itself when the steps work again."})
        self.clear = False

    def open(self):
        return github("GET", f"issues?state=open&labels={ALARM_LABEL}")


def evaluator_issue() -> None:
    """One open issue while the evaluator says its own verdicts can't be trusted (quant/betting/evaluator.py `slipping`). A person closes it."""
    try:
        wrong = json.loads(C.EVALUATOR_REPORT.read_text())["slipping"] if C.EVALUATOR_REPORT.exists() else []
    except Exception as e:
        return warn(f"desk: evaluator report unreadable: {e}")
    if wrong and github("GET", "issues?state=open&labels=evaluator") == []:
        github("POST", "issues", {"title": "The evaluator is slipping: check it before trusting its verdicts", "labels": ["evaluator", "div:betting"],
                                  "body": "\n".join(f"- {w}" for w in wrong) + "\n\nHow it is checked: `lab/findings/2026-12-29-evaluator.md`. A new threshold is a new version, with its "
                                          "reason, tested on made-up rules, not on the bets it then grades."})


def alert(since: datetime) -> None:
    """Hand the bets this step made to the alerts workflow. They are saved by now, and nothing here can stop the desk."""
    try:
        r = subprocess.run([sys.executable, "-m", "quant", "alerts", "--since", since.strftime("%Y-%m-%dT%H:%M:%SZ")], cwd=C.ROOT, timeout=ALERT_TIMEOUT)
        if r.returncode:
            warn(f"desk: quant alerts exited {r.returncode}; the bets are saved, but no phone alert went out")
    except Exception as e:
        warn(f"desk: phone alert failed: {e}")


def real_step(store: Store, pull: bool):
    alarm, turned = Alarm(), None  # turned: the day the page was last turned over to

    def do(cmd: str) -> None:
        nonlocal turned
        began = datetime.now(timezone.utc)
        stamp = began.astimezone(ET).strftime("%Y-%m-%d %H:%M")
        print(f"::group::{stamp} ET  quant {cmd}", flush=True)
        ok = bets = whole = False
        try:
            if pull:
                refresh_code()
            try:
                r = subprocess.run([sys.executable, "-m", "quant", cmd], cwd=C.ROOT, timeout=TIMEOUT[cmd])
                ok, whole = r.returncode in (0, C.PARTIAL), r.returncode == 0  # a partial step still saves what worked
                if ok and not whole:
                    warn(f"desk: part of quant {cmd} at {stamp} ET failed; the rest is saved")
                if not ok:
                    warn(f"desk: quant {cmd} at {stamp} ET exited {r.returncode}; its unsaved data is dropped")
            except subprocess.TimeoutExpired:
                warn(f"desk: quant {cmd} at {stamp} ET took over {TIMEOUT[cmd] // 60} minutes; stopped")
            if ok:
                bets = store.save(f"{'data' if cmd == 'run' else 'lines'}: {stamp} ET")
            else:
                store.discard()
                store.save("")  # still push anything an earlier step left unpushed
            if ok:
                alert(began)
            if ok and cmd == "run":
                evaluator_issue()
            et = began.astimezone(ET)  # the page moves on to the new day early that morning (pipeline.site_today)
            new_day = C.SITE_DAY_STARTS <= et.hour < C.DESK_FULL_HOURS[0] and turned != et.date()
            if ok and (cmd == "run" or bets or new_day) and dispatch("deploy.yml") and new_day:
                turned = et.date()
        except Exception as e:  # never let one step end the desk
            warn(f"desk: {cmd} step at {stamp} ET failed: {e}")
        finally:
            alarm.step(whole and not store.unpushed, f"`quant {cmd}` at {stamp}", cmd)
            print("::endgroup::", flush=True)
    return do


# --- entry point ---------------------------------------------------------------------------

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="quant desk", description=__doc__.split("\n")[0])
    ap.add_argument("--minutes", type=int, default=C.DESK_MINUTES, help="loop this long (default %(default)s)")
    ap.add_argument("--once", action="store_true", help="one full run (save, deploy) and stop")
    ap.add_argument("--every", type=int, help="minutes between lines passes, overriding the schedule (testing)")
    ap.add_argument("--pull", action="store_true", help="reset the code to origin/main before each step (GitHub only)")
    ap.add_argument("--handoff", action="store_true", help="in season, dispatch the next desk when done")
    ap.add_argument("--dry-run", action="store_true", help="print the plan on a simulated clock; run nothing")
    ap.add_argument("--start", type=datetime.fromisoformat, help="for --dry-run: simulated start, ET")
    a = ap.parse_args(argv)
    if a.pull and os.environ.get("GITHUB_ACTIONS") != "true":
        ap.error("--pull resets the checkout to origin/main; it is for the GitHub job only")

    if a.dry_run:
        clock = [(a.start.replace(tzinfo=ET) if a.start else datetime.now(ET)).astimezone(timezone.utc)]
        counts = {"run": 0, "lines": 0}

        def do(cmd):
            counts[cmd] += 1
            log(f"{clock[0].astimezone(ET):%a %H:%M} ET  quant {cmd}")
            clock[0] += timedelta(seconds=DRY_SECONDS[cmd])

        def sleep(s):
            clock[0] += timedelta(seconds=s)
        now = lambda: clock[0]
    else:
        store = Store()
        do, now, sleep = real_step(store, a.pull), (lambda: datetime.now(timezone.utc)), time.sleep

    start = now()
    if a.once or not in_season(start.astimezone(ET).date()):
        log("desk: one full pass" + ("" if a.once else " (out of season)"))
        do("run")
        return 0
    deadline = start + timedelta(minutes=a.minutes)
    log(f"desk: until {deadline.astimezone(ET):%Y-%m-%d %H:%M} ET")
    loop(deadline, do, now, sleep, a.every)
    if a.dry_run:
        log(f"desk: {counts['run']} full runs, {counts['lines']} lines passes in {a.minutes} minutes")
        return 0
    if a.handoff:
        ran = (now() - start).total_seconds() / 60
        if ran < MIN_HANDOFF_MINUTES:
            warn(f"desk: ended after {ran:.0f} minutes; not handing off (the backup crons restart it)")
        elif in_season(now().astimezone(ET).date()):
            dispatch("pipeline.yml", {"mode": "desk", "handoff": "true"})
    return 0
