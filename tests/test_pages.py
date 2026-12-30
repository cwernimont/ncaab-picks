"""Open every page in a real browser, phone and desktop, both sports, before a merge reaches the owner's phone (#108).

    pip install playwright && python -m pytest tests/test_pages.py      # needs Chrome or Chromium on the machine
    SHOTS=shots python -m pytest tests/test_pages.py -k every_page      # also saves a picture of every tab, to look at

`web/` is served with a small saved set of data (tests/pages/, how to refresh it: tests/pages/cut.py), at a fixed time and with
ESPN's scoreboard played by this file: one game in overtime, one that ended in overtime, one called off. A page fails on a
script error, anything wider than the screen, or an "undefined" on it. CI runs it; the production jobs that also run
the tests have no browser and skip it, so it can never hold up the desk. This file is the same in both desks.
"""
import json
import os
import re
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

if not os.environ.get("PAGES"):  # CI sets it, so there a missing browser fails instead of skipping
    pytest.importorskip("playwright")
from playwright.sync_api import sync_playwright  # noqa: E402

from quant import config as C  # noqa: E402

WEB, SAVED = Path(__file__).parents[1] / "web", Path(__file__).parent / "pages"
REPO = {"ncaab": "ncaab-picks", "nba": "nba-picks"}
SHOTS = os.environ.get("SHOTS")
HOME, ROOT = C.SPORT, f"http://quant.test/{REPO[C.SPORT]}/"
AWAY = next(s for s in REPO if s != HOME)
SCREENS = {"phone": dict(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, color_scheme="dark"),
           "desktop": dict(viewport={"width": 1440, "height": 900}, color_scheme="light")}
TABS = ["today", "paper", "matchup", "teams", "sharp", "games", "callit", "performance", "picks", "rubric", "research"]
DATA = {s: json.loads((SAVED / f"{s}.json").read_text()) for s in REPO}
BAD = re.compile(r"undefined|(?<![a-z])(nan|infinity)(?![a-z])|invalid date|\[object |something went wrong", re.I)  # "undefined106" counts, "Buchanan" doesn't

# What is wrong with the page right now, as a list of sentences. A thing that scrolls or clips inside its own box is fine.
CHECK = """(W) => {
  const out = [], root = document.querySelector('dialog[open]') || document.body;
  const seen = (el) => el.checkVisibility({ opacityProperty: true, visibilityProperty: true });
  const held = (el) => { for (let p = el.parentElement; p && p !== document.body; p = p.parentElement) if (getComputedStyle(p).overflowX !== 'visible') return true; return false; };
  if (document.documentElement.scrollWidth > W + 1) out.push(`the page scrolls sideways: ${document.documentElement.scrollWidth}px wide on a ${W}px screen`);
  for (const el of root.querySelectorAll('*')) {
    if (el.closest('.wing, .sr') || !seen(el)) continue;
    const r = el.getBoundingClientRect();
    if (r.width && (r.right > W + 1 || r.left < -1) && !held(el)) { out.push(`<${el.tagName.toLowerCase()} class="${el.getAttribute('class') || ''}"> runs from ${Math.round(r.left)} to ${Math.round(r.right)}px on a ${W}px screen: ${(el.textContent || '').slice(0, 60)}`); break; }
  }
  return { out, text: root.innerText + ' ' + [...root.querySelectorAll('[title], [aria-label]')].map((e) => `${e.getAttribute('title') || ''} ${e.getAttribute('aria-label') || ''}`).join(' ') };
}"""


def today(sport: str) -> list[dict]:
    """The games still to tip in the saved day, in order. The first four are the ones ESPN's stand-in below plays."""
    d = DATA[sport]
    cols = [c if isinstance(c, str) else c[0] for c in d["games_table"]["cols"]]
    rows = [dict(zip(cols, r)) for r in d["games_table"]["rows"]]
    return sorted((g for g in rows if g["date"] == d["meta"]["today"]), key=lambda g: (g["tipoff"], str(g["id"])))


def clock(sport: str) -> datetime:
    """Half an hour after the fourth game tips."""
    return datetime.fromisoformat(today(sport)[3]["tipoff"].replace("Z", "+00:00")).astimezone(timezone.utc) + timedelta(minutes=30)


def scoreboard(sport: str) -> dict:
    g, looks, ot = today(sport), DATA[sport]["meta"]["looks"], 5 if sport == "nba" else 3
    plays = [("post", "STATUS_FINAL", 118, 113, ot, 0, "Final/OT"), ("in", "STATUS_IN_PROGRESS", 101, 101, ot, 192, "3:12 - OT"),
             ("post", "STATUS_POSTPONED", None, None, 0, 0, "Postponed"), ("in", "STATUS_IN_PROGRESS", 41, 36, 2, 300, "5:00 - 2nd")]

    def team(where, name, score):
        t = {"homeAway": where, "team": {"abbreviation": looks[name][0]}}
        return t if score is None else {**t, "score": str(score)}
    return {"events": [{"id": str(x["id"]), "status": {"period": period, "clock": left, "type": {"state": state, "name": name, "shortDetail": text}},
                        "competitions": [{"competitors": [team("home", x["home"], h), team("away", x["away"], a)]}]}
                       for x, (state, name, h, a, period, left, text) in zip(g, plays)]}


@pytest.fixture(scope="module")
def chrome():
    here = Path("/opt/pw-browsers/chromium")  # a cloud session's; GitHub's machines come with Chrome
    with sync_playwright() as p:
        browser = p.chromium.launch(**({"executable_path": str(here)} if here.exists() else {"channel": "chrome"}))
        yield browser
        browser.close()


class Phone:
    """One open page and everything that has gone wrong on it. `lose`: {file: "gone" | "missing"} by export file name, or "*"."""

    def __init__(self, page, width):
        self.page, self.width, self.lose, self.espn, self.errors, self.visits = page, width, {}, True, [], 0
        page.on("pageerror", lambda e: self.errors.append(f"script error: {e}"))
        page.on("console", lambda m: self.errors.append(f"console: {m.text}") if m.type == "error" and "Failed to load resource" not in m.text else None)
        page.route("**/*", self.answer)

    def answer(self, route):
        url = route.request.url.split("?")[0]
        if "site.api.espn.com" in url:
            sport = "nba" if "/nba/" in url else "ncaab"
            return route.fulfill(json=scoreboard(sport), headers={"access-control-allow-origin": "*"}) if self.espn else route.abort()
        for sport, repo in REPO.items():
            if m := re.fullmatch(rf"http://quant\.test/{repo}/data/(\w+)\.json", url):
                how = self.lose.get(m[1]) or self.lose.get("*") or self.lose.get(sport)
                if how == "gone":
                    return route.abort()
                doc = DATA[sport].get(m[1])
                return route.fulfill(status=404, body="") if how == "missing" or doc is None else route.fulfill(json=doc)
        f = WEB / (url.removeprefix(ROOT) or "index.html")
        if not url.startswith(ROOT) or not f.is_file():
            self.errors.append(f"asked for {url}, which isn't there")
            return route.fulfill(status=404, body="")
        route.fulfill(path=f)

    def open(self, tab, sport=HOME, **params):
        q = "&".join(f"{k}={v}" for k, v in {**({} if sport == HOME else {"sport": sport}), **params}.items())
        self.visits += 1  # a new address each time, so it is a fresh load and not a jump on the page already open
        self.page.goto(f"{ROOT}?{self.visits}#{tab}" + (f"?{q}" if q else ""))
        self.page.wait_for_function("document.querySelector('#view') && !document.querySelector('#view .loading') && document.querySelector('#view').children.length")

    def scroll(self):
        """Down the page a screen at a time, since charts draw when they are first seen."""
        self.page.evaluate("""async () => { for (let y = 0; y < document.documentElement.scrollHeight; y += innerHeight * .8) {
            scrollTo({ top: y, behavior: 'instant' }); await new Promise((r) => setTimeout(r, 60)); } scrollTo({ top: 0, behavior: 'instant' }); }""")

    def shot(self, name):
        """Save a picture of the page at rest, when SHOTS names a folder. No test reads it: it is for a person to look at."""
        if SHOTS:
            self.page.wait_for_timeout(1500)
            Path(SHOTS).mkdir(parents=True, exist_ok=True)
            self.page.screenshot(path=Path(SHOTS) / f"{name}.png", full_page=True)

    def unfold(self):
        """Open every section that waits behind a line: it is only built then."""
        for _ in range(3):
            if not self.page.evaluate("() => { const shut = [...(document.querySelector('dialog[open]') || document).querySelectorAll('details:not([open])')]; for (const d of shut) d.open = true; return shut.length; }"):
                return
            self.page.wait_for_timeout(120)

    def well(self, where) -> str:
        """Fails unless the page is clean. What moves gets three seconds to come to rest. Returns the words on it."""
        for _ in range(15):
            r = self.page.evaluate(CHECK, self.width)
            bad = r["out"] + [f"the page says {r['text'][max(0, m.start() - 60):m.end() + 40]!r}" for m in [BAD.search(r["text"])] if m]
            if not bad:
                break
            self.page.wait_for_timeout(200)
        assert not bad + self.errors, f"{where}:\n  " + "\n  ".join((bad + self.errors)[:8])
        return r["text"]


@pytest.fixture
def phone(chrome):
    @contextmanager
    def make(sport=HOME, screen="phone"):
        ctx = chrome.new_context(**SCREENS[screen], service_workers="block", timezone_id="America/Chicago", locale="en-US")
        page = ctx.new_page()
        page.set_default_timeout(15_000)
        page.clock.set_fixed_time(clock(sport))  # timers still run, so what moves still moves
        try:
            yield Phone(page, SCREENS[screen]["viewport"]["width"])
        finally:
            ctx.close()
    return make


@pytest.mark.parametrize("screen", SCREENS)
@pytest.mark.parametrize("sport", REPO)
def test_every_page(phone, sport, screen):
    with phone(sport, screen) as p:
        for tab in TABS:
            p.open(tab, sport)
            p.scroll()
            p.shot(f"{sport}-{screen}-{tab}")
            p.unfold()
            text = p.well(f"{tab}, {sport}, {screen}")
            assert len(text) > 200, f"{tab}, {sport}, {screen}: the page is all but empty: {text!r}"


@pytest.mark.parametrize("screen", SCREENS)
@pytest.mark.parametrize("sport", REPO)
def test_what_opens_over_a_page(phone, sport, screen):
    """The game sheet over Today, stepping through games that ended in overtime, are in it, and were called off; then the finder and the alerts sheet."""
    with phone(sport, screen) as p:
        page = p.page
        p.open("today", sport)
        page.wait_for_function("['Called off', '3:12 - OT'].every((t) => document.querySelector('#view').textContent.includes(t))")
        p.unfold()
        p.well(f"today with live scores, {sport}, {screen}")
        page.evaluate("document.querySelector('.game').click()")
        page.wait_for_selector("dialog.peek[open]")
        for n in range(6):
            p.unfold()
            p.well(f"game sheet {n + 1}, {sport}, {screen}")
            if page.locator("[aria-label='Next game']").is_disabled():
                break
            page.locator("[aria-label='Next game']").click()
        assert n >= 4, f"stepped through only {n + 1} games"
        page.keyboard.press("Escape")
        page.wait_for_selector("dialog.peek", state="detached")
        page.locator("#find").click()
        page.locator(".jump-in").fill("a")
        p.well(f"finder, {sport}, {screen}")
        page.keyboard.press("Escape")
        page.locator(".jump").wait_for(state="detached")
        page.evaluate("[...document.querySelectorAll('.more-menu button')].find((b) => b.textContent === 'Phone alerts').click()")
        page.wait_for_selector("dialog.setup[open]")
        p.well(f"phone alerts, {sport}, {screen}")


def test_no_signal(phone):
    with phone() as p:
        p.lose = {"*": "gone"}
        p.espn = False
        p.open("today")
        assert "No connection" in p.well("no signal")
        p.lose = {}
        p.page.get_by_role("button", name="Try again").click()
        p.page.wait_for_selector(".game")
        p.well("signal back")


def test_the_other_desk_is_not_there(phone):
    with phone(AWAY) as p:
        p.lose = {AWAY: "missing"}
        p.open("today", AWAY)
        assert "isn't published" in p.well("the other desk missing")


@pytest.mark.parametrize("sport", REPO)
def test_a_season_with_nothing_in_it_yet(phone, sport):
    with phone(sport) as p:
        p.lose = {name: "missing" for name in DATA[sport] if name != "meta"}
        for tab in TABS:
            p.open(tab, sport)
            p.unfold()
            p.well(f"{tab} on an empty season, {sport}")


@pytest.mark.parametrize("sport", REPO)
@pytest.mark.parametrize("name", ["games_table", "picks", "teams", "research", "outliers", "shadow", "model", "moves"])
def test_part_of_the_data_missing(phone, name, sport):
    """A file that couldn't be read is said so; one that was never published leaves the rest standing. No page breaks on either."""
    with phone(sport) as p:
        for how in ("gone", "missing"):
            p.lose = {name: how}
            for tab in TABS if how == "gone" else ("today", "paper", "matchup"):
                p.open(tab, sport)
                text = p.well(f"{tab} with {name} {how}, {sport}")
                if how == "gone" and name != "moves":  # moves loads when a game opens
                    assert "Some numbers didn't load" in text, f"{tab} doesn't say that {name} is missing"
