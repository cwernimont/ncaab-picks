"""Phone alerts: tell the owner the moment a candidate rule bets an opener. Owned by the Betting desk.

The luck rules' edge is about gone after a quarter of the line move (lab/findings/2026-12-22-clv-value.md
in the NCAAB desk), so the alert leaves right after the bet is saved. Two halves, run in different jobs:

  `quant alerts --since T`   the desk, after a step is saved: message() over the paper bets posted since
                             T, handed to the `alerts` workflow. Standard library only, no secrets.
  `quant alerts --speed`     how long past alerts took, from that workflow's runs.
  `quant alerts --send`      that workflow (.github/workflows/alerts.yml): encrypts the message for each
                             phone in the PHONE_ALERTS secret and hands it to the phone's push service.

Kept apart so the long-running desk never holds the phone's key or needs `pywebpush`, and so a failed
alert can never cost a bet: the bet is on the store branch before either half starts.

PHONE_ALERTS is one code per phone, separated by spaces or new lines. A code is made on the phone
(web/js/alerts.js) and lets its holder send to that phone, so it is never printed, not even in an error.
"""
import base64
import json
import os
import re
import statistics
import time
from datetime import datetime, timezone
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

from quant import config as C
from quant.betting import shadow

ET = ZoneInfo(C.TIMEZONE)
SHOWN = 4      # bets spelled out in one alert; the rest are counted
STRONG = 0.04  # replay worth a bet at the opener that earns the word "Strong"
GOAL = 120     # seconds from us seeing a price to the alert leaving (issue #44 in the NCAAB desk); ESPN's price can itself be 15 minutes old (lab/findings/2026-12-30-number-life.md)
TTL = 60 * 60  # seconds a push service may hold an alert for a phone that is off: later, the price is gone


def _when(iso: str, fmt: str) -> str:
    return datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(ET).strftime(fmt).replace(" 0", " ").lstrip("0")


def _line(market: str, side: str, line: float) -> str:
    return f"{line:g}" if market == "total" else "PK" if line == 0 else f"{line:+g}"


def dearer(price: int, cents: int) -> int:
    """`price` made `cents` worse: 5 cents worse than -105 is -110, 10 worse than +102 is -108."""
    p = (price if price > 0 else price + 200) - cents
    return p if p >= 100 else p - 200


def _bet(p: shadow.Paper) -> str:
    who = p.side.title() if p.market == "total" else p.home if p.side == "home" else p.away
    return f"{who} {_line(p.market, p.side, p.line)} ({p.price:+d})"


def _game(p: shadow.Paper) -> str:
    if p.market == "total":
        return p.matchup
    return f"vs {p.away}" if p.side == "home" else f"{'vs' if p.neutral else 'at'} {p.home}"


def _ours(p: shadow.Paper) -> str:
    """Our own number for the bet's side, on the same scale as the book's."""
    if p.model_edge is None:
        return ""
    n = round(p.line + (p.model_edge if p.side == "over" else -p.model_edge), 1)
    return f", ours is {_line(p.market, p.side, n + 0.0)}"


def _slipped(p: shadow.Paper, points: float) -> str:
    return _line(p.market, p.side, p.line + (points if p.side == "over" else -points))


def _target(p: shadow.Paper, slip: tuple[float, int]) -> str:
    """The worst number and price still worth taking (shadow.Rule.slip)."""
    points, cents = slip
    if not points:
        return f"Only at {_line(p.market, p.side, p.line)} ({p.price:+d}) or better."
    return f"Good to {_slipped(p, points)} at {p.price:+d}, or {_line(p.market, p.side, p.line)} at {dearer(p.price, cents):+d}."


def message(book: list[shadow.Paper], since: str, rules: dict[str, dict], now: float | None = None) -> dict | None:
    """One alert for every opener bet a candidate rule posted at or after `since`, or None.
    `rules`: {candidate rule id: {"worth": replay worth or None, "slip": (points, cents)}}.

    Only prices that could still be there: a late bet or a game already under way is left out. Two
    rules on the same side of one game are one bet, told by the stronger rule. A lock screen shows
    about four lines, so the team and its number come first, then the worst price still worth taking.
    `at` is when the desk first saw the price and `stood` when it last found it unmoved, in the step that
    made the bet: the phone turns them into "seen 40 seconds ago" (web/sw.js)."""
    now = time.time() if now is None else now
    worth = lambda p: rules[p.rule].get("worth") or 0.0  # noqa: E731
    fresh = [p for p in book if p.rule in rules and p.entry == "open" and p.result == "pending" and not p.late
             and shadow._ts(p.posted_at) >= shadow._ts(since) and shadow._ts(p.tipoff) > now]
    bets: dict[tuple, shadow.Paper] = {}
    for p in sorted(fresh, key=lambda p: (-worth(p), p.tipoff, p.game_id, p.market)):
        bets.setdefault((p.game_id, p.market, p.side), p)
    if not bets:
        return None
    first, *rest = ps = list(bets.values())
    url = f"#paper?sport={C.SPORT}"
    if not rest:
        title = _bet(first) + (f", {first.matchup}" if first.market == "total" else "")
        kind = "Strong paper bet" if worth(first) >= STRONG else "Paper bet"
        body = "\n".join([_target(first, rules[first.rule]["slip"]),
                          f"{_game(first)}, {_when(first.tipoff, '%a %I:%M %p')} ET{_ours(first)}",
                          f"{kind} at {first.book}."])
        url = "#matchup?" + urlencode({"game": first.game_id, "away": first.away, "home": first.home, "neutral": int(first.neutral), "sport": C.SPORT})
    else:
        title = f"{_bet(first)} and {len(rest)} more"
        good = lambda p: f", good to {_slipped(p, rules[p.rule]['slip'][0])}" if rules[p.rule]["slip"][0] else ""  # noqa: E731
        lines = [f"{_bet(p)}{',' if p.market == 'total' else ''} {_game(p)}{good(p)}" for p in ps[:SHOWN]]
        more = [f"and {len(ps) - SHOWN} more"] if len(ps) > SHOWN else []
        body = "\n".join([*lines, *more, f"Paper bets at {first.book}, strongest first. Pass on worse numbers."])
    return {"title": title, "body": body, "url": url, "tag": f"{C.SPORT}-{first.posted_at}", "at": min(p.entry_at for p in ps), "stood": min(p.posted_at for p in ps)}


def new_bets(since: str) -> dict | None:
    """The alert for what the ledger gained since `since`: the card's bets (shadow.card), or every candidate
    rule's where the desk has no card. "Candidate" is what the site calls one."""
    slip = {r.id: r.slip for r in shadow.RULES}
    rules = {r["id"]: {"worth": (r["replay"] or {}).get("worth"), "slip": slip[r["id"]]}
             for r in shadow.report()["rules"] if r["status"] in ("candidate", "live")}
    book = shadow.load()
    return message(shadow.card(book) if C.CARD_RULES else book, since, rules) if rules else None


def speed(runs: list[dict]) -> str:
    """How long each alert took from the desk seeing the price to the push service taking it, read from
    the alerts workflow's own runs: their titles carry `at`, and a run ends within seconds of sending. Without a phone set up
    a run still counts, though it sent nothing.

    The wait has two parts, told apart because only the second is the sending. The first ends when the desk starts the
    run. It is long when the bet came after its price: every new opener moves the slate's scale (`calibrate`), so a game
    whose price still stands can reach a rule's gap up to OPEN_POST_MINUTES later."""
    took = []
    for r in runs:
        seen = re.search(r"price seen (\S+Z)", r.get("display_title") or "")
        if seen and r.get("conclusion") == "success" and r.get("head_branch") == "main":  # a branch only rehearses
            took.append((seen[1], *(shadow._ts(r[k]) - shadow._ts(seen[1]) for k in ("updated_at", "created_at"))))
    if not took:
        return "No bet has set off an alert yet."
    took.sort()
    quick = sum(s <= GOAL for _, s, _ in took)
    return "\n".join([*(f"{at}  {s:.0f} seconds: {first:.0f} until the desk sent it, {s - first:.0f} to leave" for at, s, first in took[-20:]),
                      f"{quick} of {len(took)} left within {GOAL} seconds ({quick / len(took):.0%}, the goal is 95%); the typical one took {statistics.median(s for _, s, _ in took):.0f}."])


# --- sending: only in the alerts workflow -----------------------------------------------------

def devices(secret: str) -> list[dict]:
    """The phones in PHONE_ALERTS. A code that can't be read stops the job, without showing it."""
    out = []
    for n, code in enumerate(secret.split(), 1):
        try:
            d = json.loads(base64.urlsafe_b64decode(code + "=" * (-len(code) % 4)))
            ok = all(isinstance(d[k], str) and d[k] for k in ("endpoint", "p256dh", "auth", "key")) and d["endpoint"].startswith("https://")
        except (ValueError, KeyError, TypeError):
            ok = False
        if not ok:
            raise SystemExit(f"::error::Code {n} in PHONE_ALERTS isn't complete. Make a new one in the app: More, Phone alerts.")
        out.append(d)
    return out


def send(msg: dict, secret: str, push=None) -> int:
    """Send `msg` to every phone; returns how many could not be reached. Never prints a code or address."""
    phones = devices(secret)
    if not phones:
        print("::notice::No phone is set up (the PHONE_ALERTS secret is empty), so nothing was sent.")
        return 0
    if push is None:
        from pywebpush import webpush as push
    # Push services want a contact for the sender: the site's host, never a person's email. The library
    # refuses an https address with a path.
    owner = os.environ.get("GITHUB_REPOSITORY_OWNER")
    contact = f"https://{owner.lower()}.github.io" if owner else "https://github.com"
    failed = 0
    for n, d in enumerate(phones, 1):
        for wait in (3, 10, None):
            try:
                push({"endpoint": d["endpoint"], "keys": {"p256dh": d["p256dh"], "auth": d["auth"]}}, json.dumps(msg),
                     vapid_private_key=d["key"], vapid_claims={"sub": contact}, ttl=TTL, timeout=15, headers={"Urgency": "high"})
                print(f"Phone {n}: sent.")
                break
            except Exception as e:  # its text can hold the phone's address: say only the kind and status
                status, kind = getattr(e, "status_code", None), type(e).__name__
            if status in (404, 410):
                print(f"::error::Phone {n} no longer accepts alerts. Make a new code in the app: More, Phone alerts.")
            elif wait and (status is None or status == 429 or status >= 500):
                time.sleep(wait)
                continue
            else:
                print(f"::error::Phone {n}: the alert was not sent ({kind}, status {status}).")
            failed += 1
            break
    return failed


def test_message() -> dict:
    """What a real one looks like, with teams that don't exist."""
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {"title": "Test: Road St. +4.5 (-108)", "body": "Good to +4 at -108, or +4.5 at -118.\nThis is how a new "
            f"{C.SPORT.upper()} paper bet will reach you.", "url": f"#paper?sport={C.SPORT}", "tag": "test",
            "at": now, "stood": now}


def send_from_env() -> int:
    raw = os.environ.get("ALERT_MESSAGE", "").strip()
    return 1 if send(json.loads(raw) if raw else test_message(), os.environ.get("PHONE_ALERTS", "")) else 0
