"""Schedule, betting lines (DraftKings via ESPN) and final scores.

This is ESPN's public-but-undocumented site API. Parsing is defensive: any game
whose shape we don't recognise is skipped, never guessed at.
"""
import json
from dataclasses import dataclass, field
from datetime import date

from quant.data import net

SCOREBOARD = (
    "https://site.api.espn.com/apis/site/v2/sports/basketball/"
    "mens-college-basketball/scoreboard?dates={d}&groups=50&limit=500"
)
SUMMARY = (
    "https://site.api.espn.com/apis/site/v2/sports/basketball/"
    "mens-college-basketball/summary?event={id}"
)


@dataclass
class Lines:
    book: str
    home_spread: float | None = None  # negative = home favoured
    home_price: int | None = None
    away_price: int | None = None
    home_spread_open: float | None = None
    total: float | None = None
    over_price: int | None = None
    under_price: int | None = None
    total_open: float | None = None
    home_price_open: int | None = None
    away_price_open: int | None = None
    over_price_open: int | None = None
    under_price_open: int | None = None


@dataclass
class Game:
    id: str
    tipoff: str  # ISO UTC
    state: str   # pre / in / post
    status: str  # STATUS_SCHEDULED, STATUS_FINAL, STATUS_POSTPONED, ...
    neutral: bool
    home_id: str
    home_name: str
    away_id: str
    away_name: str
    home_score: int | None = None
    away_score: int | None = None
    lines: Lines | None = field(default=None)
    periods: int = 0           # 2 = regulation, 3 = one overtime, ...
    conference_game: bool = False
    home_conf: str = ""        # ESPN conference id
    away_conf: str = ""

    @property
    def final(self) -> bool:
        return self.status == "STATUS_FINAL"


def parse_price(s) -> int | None:
    if s is None:
        return None
    s = str(s).strip().upper()
    if s in ("EVEN", "EV"):
        return 100
    try:
        return int(float(s.replace("+", "")))
    except ValueError:
        return None


def parse_line(s) -> float | None:
    if s is None:
        return None
    s = str(s).strip().lower().lstrip("ou")
    if s in ("pk", "pick", "even"):
        return 0.0
    try:
        return float(s)
    except ValueError:
        return None


def _side(market: dict, side: str, when: str) -> dict:
    return ((market or {}).get(side) or {}).get(when) or {}


def parse_lines(odds: list) -> Lines | None:
    if not odds:
        return None
    o = sorted(odds, key=lambda x: (x.get("provider") or {}).get("priority", 99))[0]
    ln = Lines(book=(o.get("provider") or {}).get("name", "unknown"))
    ps, tot = o.get("pointSpread"), o.get("total")

    ln.home_spread = parse_line(_side(ps, "home", "close").get("line"))
    if ln.home_spread is None and isinstance(o.get("spread"), (int, float)):
        ln.home_spread = float(o["spread"])  # older shape: home-perspective number
    ln.home_price = parse_price(_side(ps, "home", "close").get("odds"))
    ln.away_price = parse_price(_side(ps, "away", "close").get("odds"))
    ln.home_spread_open = parse_line(_side(ps, "home", "open").get("line"))
    ln.home_price_open = parse_price(_side(ps, "home", "open").get("odds"))
    ln.away_price_open = parse_price(_side(ps, "away", "open").get("odds"))

    ln.total = parse_line(_side(tot, "over", "close").get("line"))
    if ln.total is None and isinstance(o.get("overUnder"), (int, float)):
        ln.total = float(o["overUnder"])
    ln.over_price = parse_price(_side(tot, "over", "close").get("odds"))
    ln.under_price = parse_price(_side(tot, "under", "close").get("odds"))
    ln.total_open = parse_line(_side(tot, "over", "open").get("line"))
    ln.over_price_open = parse_price(_side(tot, "over", "open").get("odds"))
    ln.under_price_open = parse_price(_side(tot, "under", "open").get("odds"))
    return ln


def parse_scoreboard(payload: dict) -> list[Game]:
    games = []
    for ev in payload.get("events", []):
        try:
            c = ev["competitions"][0]
            teams = {t["homeAway"]: t for t in c["competitors"]}
            h, a = teams["home"], teams["away"]
            st = c.get("status") or ev.get("status") or {}
            stype = st.get("type", {})

            def score(t):
                try:
                    return int(t.get("score"))
                except (TypeError, ValueError):
                    return None

            games.append(Game(
                id=str(ev["id"]),
                tipoff=ev.get("date", ""),
                state=stype.get("state", ""),
                status=stype.get("name", ""),
                neutral=bool(c.get("neutralSite")),
                home_id=str(h["team"]["id"]),
                home_name=h["team"].get("location") or h["team"].get("displayName", ""),
                away_id=str(a["team"]["id"]),
                away_name=a["team"].get("location") or a["team"].get("displayName", ""),
                home_score=score(h),
                away_score=score(a),
                lines=parse_lines(c.get("odds")),
                periods=int(st.get("period") or 0),
                conference_game=bool(c.get("conferenceCompetition")),
                home_conf=str(h["team"].get("conferenceId", "")),
                away_conf=str(a["team"].get("conferenceId", "")),
            ))
        except (KeyError, IndexError, TypeError):
            continue
    return games


def fetch_scoreboard(d: date) -> list[Game]:
    raw = net.get(SCOREBOARD.format(d=d.strftime("%Y%m%d")))
    return parse_scoreboard(json.loads(raw))


# Box score: the stats possessions and the four factors are built from.
BOX_STATS = {
    "fieldGoalsMade-fieldGoalsAttempted": ("fgm", "fga"),
    "threePointFieldGoalsMade-threePointFieldGoalsAttempted": ("tpm", "tpa"),
    "freeThrowsMade-freeThrowsAttempted": ("ftm", "fta"),
    "offensiveRebounds": ("orb",),
    "defensiveRebounds": ("drb",),
    "totalTurnovers": ("to",),
    "assists": ("ast",),
}
# Extras: kept when ESPN has them, never required.
BOX_EXTRAS = {
    "steals": "stl", "blocks": "blk", "fouls": "pf", "totalTechnicalFouls": "tech",
    "fastBreakPoints": "fbp", "pointsInPaint": "paint", "turnoverPoints": "pts_off_to",
    "largestLead": "lead",
}


def parse_box(payload: dict) -> dict[str, dict[str, int]]:
    """ESPN team id -> box-score totals. Empty if any team's box is incomplete."""
    out = {}
    for t in (payload.get("boxscore") or {}).get("teams", []):
        row = {}
        for s in t.get("statistics", []):
            extra = BOX_EXTRAS.get(s.get("name"))
            if extra:
                try:
                    row[extra] = int(s.get("displayValue"))
                except (TypeError, ValueError):
                    pass
                continue
            keys = BOX_STATS.get(s.get("name"))
            if not keys:
                continue
            try:
                vals = [int(v) for v in str(s.get("displayValue", "")).split("-")]
            except ValueError:
                return {}
            if len(vals) != len(keys):
                return {}
            row.update(zip(keys, vals))
        if sum(k in row for keys in BOX_STATS.values() for k in keys) != sum(len(k) for k in BOX_STATS.values()):
            return {}
        out[str(t["team"]["id"])] = row
    return out if len(out) == 2 else {}


def fetch_game(game_id: str) -> tuple[dict[str, dict[str, int]], Lines | None]:
    """Box score plus the book's opening and closing lines, which ESPN keeps here
    (in `pickcenter`) after the game even though the scoreboard drops them."""
    payload = json.loads(net.get(SUMMARY.format(id=game_id)))
    return parse_box(payload), parse_lines(payload.get("pickcenter"))
