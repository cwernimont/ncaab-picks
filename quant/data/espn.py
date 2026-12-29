"""Schedule, betting lines (DraftKings via ESPN) and final scores.

This is ESPN's public-but-undocumented site API. Parsing is defensive: any game
whose shape we don't recognise is skipped, never guessed at.
"""
import json
from dataclasses import dataclass, field, replace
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
    # Same book's moneylines and the other providers' spreads (home side), kept only
    # to check which team the spread belongs to (see side_conflict); not stored.
    home_ml: int | None = None
    away_ml: int | None = None
    home_ml_open: int | None = None
    away_ml_open: int | None = None
    alt_spreads: tuple = ()

    @property
    def close_side_suspect(self) -> bool:
        """The spread is probably pinned to the wrong team: the book's own moneyline names
        the other favourite or, with no moneyline, most other providers in the feed do."""
        if self.home_ml is not None and self.away_ml is not None:
            return side_conflict(self.home_spread, self.home_ml, self.away_ml)
        s, alt = self.home_spread, [a for a in self.alt_spreads if a]
        if s is None or abs(s) < SIDE_MIN or not alt:
            return False
        return sum((a < 0) != (s < 0) for a in alt) > len(alt) / 2

    @property
    def open_side_suspect(self) -> bool:
        return side_conflict(self.home_spread_open, self.home_ml_open, self.away_ml_open)

    def swapped(self) -> "Lines":
        """The same quote with the teams the other way round."""
        neg = lambda x: None if x is None else 0.0 - x  # noqa: E731
        return replace(self, home_spread=neg(self.home_spread), home_spread_open=neg(self.home_spread_open),
                       home_price=self.away_price, away_price=self.home_price,
                       home_price_open=self.away_price_open, away_price_open=self.home_price_open,
                       home_ml=self.away_ml, away_ml=self.home_ml, home_ml_open=self.away_ml_open, away_ml_open=self.home_ml_open,
                       alt_spreads=tuple(-x for x in self.alt_spreads))


# A spread under this many points can legitimately disagree with the moneyline on who is
# favoured (juice on a near pick'em), so only bigger ones are checked.
SIDE_MIN = 2.0


def side_conflict(spread: float | None, home_ml: int | None, away_ml: int | None) -> bool:
    """True when a spread of SIDE_MIN+ favours one team and the same book's moneyline the other.

    This is how ESPN's feed goes wrong: before 2026 its consensus spread at neutral sites was
    often attached to the wrong team (spread, `details` and `favorite` all agreeing with each
    other) while the consensus moneyline still named the real favourite; and about 1% of
    DraftKings opening spreads are for the other side while the opening moneyline is right.
    lab/findings/2026-12-19-line-hygiene.md.
    """
    if spread is None or abs(spread) < SIDE_MIN or home_ml is None or away_ml is None or home_ml == away_ml:
        return False
    return (home_ml < away_ml) != (spread < 0)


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
    event: str = ""            # the competition's notes headline: a tournament, "NIT - First Round", ...

    @property
    def final(self) -> bool:
        return self.status == "STATUS_FINAL"

    def swapped(self) -> "Game":
        """The same game with home and away the other way round. At a neutral site ESPN sometimes changes its mind about
        which team is home between the evening before and tip-off; our record keeps the order it first saw."""
        return replace(self, home_id=self.away_id, home_name=self.away_name, home_score=self.away_score, home_conf=self.away_conf,
                       away_id=self.home_id, away_name=self.home_name, away_score=self.home_score, away_conf=self.home_conf,
                       lines=self.lines and self.lines.swapped())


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


# ESPN switches between spellings from day to day (first seen 2026-12-18).
BOOK_NAMES = {"Draft Kings": "DraftKings"}


def book_name(name: str | None) -> str | None:
    return BOOK_NAMES.get(name, name)


def parse_lines(odds: list) -> Lines | None:
    if not odds:
        return None
    o = sorted(odds, key=lambda x: (x.get("provider") or {}).get("priority", 99))[0]
    ln = Lines(book=book_name((o.get("provider") or {}).get("name", "unknown")))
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

    ml = o.get("moneyline")
    ln.home_ml = _ml(_side(ml, "home", "close").get("odds"), o.get("homeTeamOdds"))
    ln.away_ml = _ml(_side(ml, "away", "close").get("odds"), o.get("awayTeamOdds"))
    ln.home_ml_open = _ml(_side(ml, "home", "open").get("odds"))
    ln.away_ml_open = _ml(_side(ml, "away", "open").get("odds"))
    ln.alt_spreads = tuple(float(x["spread"]) for x in odds
                           if x is not o and isinstance(x.get("spread"), (int, float)))
    return ln


def _ml(s, team_odds: dict | None = None) -> int | None:
    """A moneyline from the current shape, else the older `homeTeamOdds.moneyLine` (0 = none)."""
    v = parse_price(s)
    if v is None and isinstance((team_odds or {}).get("moneyLine"), (int, float)):
        v = int(team_odds["moneyLine"])
    return v or None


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
                event=headline(c.get("notes")),
            ))
        except (KeyError, IndexError, TypeError):
            continue
    return games


def headline(notes) -> str:
    """The first event headline in a competition's `notes` ("" for none). A note of another
    shape is ignored rather than allowed to drop the game: the headline is a label, and a
    skipped game loses its lines for good."""
    for n in notes if isinstance(notes, list) else []:
        h = n.get("headline") if isinstance(n, dict) else None
        if isinstance(h, str) and h.strip():
            return h.strip()
    return ""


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
