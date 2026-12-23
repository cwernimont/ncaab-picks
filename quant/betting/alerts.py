"""Phone alerts: tell the owner the moment a candidate rule bets an opener. Owned by the Betting desk.

The luck rules' edge is about gone after a quarter of the line move (lab/findings/2026-12-22-clv-value.md
in the NCAAB desk), so the alert leaves right after the bet is saved. Two halves, run in different jobs:

  `quant alerts --since T`   the desk, after a step is saved: message() over the paper bets posted since
                             T, handed to the `alerts` workflow. Standard library only, no secrets.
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
import time
from datetime import datetime
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

from quant import config as C
from quant.betting import shadow

ET = ZoneInfo(C.TIMEZONE)
SHOWN = 4      # bets spelled out in one alert; the rest are counted
TTL = 60 * 60  # seconds a push service may hold an alert for a phone that is off: later, the price is gone


def _when(iso: str, fmt: str) -> str:
    return datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(ET).strftime(fmt).replace(" 0", " ").lstrip("0")


def _bet(p: shadow.Paper) -> str:
    if p.market == "total":
        what = f"{p.side.title()} {p.line:g}"
    else:
        what = f"{p.home if p.side == 'home' else p.away} {'PK' if p.line == 0 else f'{p.line:+g}'}"
    return f"{what} ({p.price:+d})"


def message(book: list[shadow.Paper], since: str, candidates: set[str], now: float | None = None) -> dict | None:
    """One alert for every opener bet a candidate rule posted at or after `since`, or None.

    Only prices that could still be there: a late bet or a game already under way is left out.
    Two rules on the same side of one game are one bet."""
    now = time.time() if now is None else now
    bets: dict[tuple, shadow.Paper] = {}
    for p in book:
        if (p.rule in candidates and p.entry == "open" and p.result == "pending" and not p.late
                and shadow._ts(p.posted_at) >= shadow._ts(since) and shadow._ts(p.tipoff) > now):
            bets.setdefault((p.game_id, p.market, p.side), p)
    if not bets:
        return None
    first, *rest = ps = sorted(bets.values(), key=lambda p: (p.tipoff, p.game_id, p.market))
    seen = f"{first.book} opener{'s' if rest else ''} seen {_when(max(p.entry_at for p in ps), '%I:%M %p')} ET. Check {'they' if rest else 'it'}'{'re' if rest else 's'} still there."
    url = f"#paper?sport={C.SPORT}"
    if not rest:
        title = f"Paper bet: {_bet(first)}"
        body = f"{first.matchup}, {_when(first.tipoff, '%a %I:%M %p')} ET\n{seen}"
        url = "#matchup?" + urlencode({"game": first.game_id, "away": first.away, "home": first.home, "neutral": int(first.neutral), "sport": C.SPORT})
    else:
        title = f"{len(ps)} new {C.SPORT.upper()} paper bets"
        lines = [f"{_bet(p)}, {p.matchup}" if p.market == "total" else _bet(p) for p in ps[:SHOWN]]
        more = [f"and {len(ps) - SHOWN} more"] if len(ps) > SHOWN else []
        body = "\n".join([*lines, *more, seen])
    return {"title": title, "body": body, "url": url, "tag": f"{C.SPORT}-{first.posted_at}"}


def new_bets(since: str) -> dict | None:
    """The alert for what the ledger gained since `since`. "Candidate" is what the site calls one."""
    candidates = {r["id"] for r in shadow.report()["rules"] if r["status"] in ("candidate", "live")}
    return message(shadow.load(), since, candidates) if candidates else None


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


TEST = {"title": "The Quant: test alert", "body": f"This is how a new {C.SPORT.upper()} paper bet will reach you.",
        "url": f"#paper?sport={C.SPORT}", "tag": "test"}


def send_from_env() -> int:
    raw = os.environ.get("ALERT_MESSAGE", "").strip()
    return 1 if send(json.loads(raw) if raw else TEST, os.environ.get("PHONE_ALERTS", "")) else 0
