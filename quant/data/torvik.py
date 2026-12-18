"""Team efficiency ratings from barttorvik.com (T-Rank). Owned by the Data division."""
import csv
import io
from dataclasses import asdict, dataclass
from datetime import date

from quant.data import net


@dataclass(frozen=True)
class Rating:
    team: str
    conf: str
    record: str
    rank: int
    adjoe: float  # points scored per 100 possessions, opponent-adjusted
    adjde: float  # points allowed per 100 possessions (lower is better)
    adjt: float   # possessions per 40 minutes
    barthag: float

    @property
    def adjem(self) -> float:
        return self.adjoe - self.adjde

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class League:
    eff: float    # average efficiency (mean AdjO == mean AdjD)
    tempo: float  # average tempo


def season_for(d: date) -> int:
    """Torvik labels a season by the year it ends (Dec 2026 -> 2027)."""
    return d.year + 1 if d.month >= 7 else d.year


def url_for(season: int) -> str:
    return f"https://barttorvik.com/{season}_team_results.csv"


def parse(text: str) -> dict[str, Rating]:
    rows = list(csv.reader(io.StringIO(text)))
    if not rows:
        raise ValueError("Torvik CSV is empty")
    header = [h.strip().lower() for h in rows[0]]

    def col(name: str) -> int:
        try:
            return header.index(name)  # first occurrence ("rank" appears twice)
        except ValueError:
            raise ValueError(f"Torvik CSV missing column {name!r}; header={header}")

    i = {k: col(k) for k in ("rank", "team", "conf", "record", "adjoe", "adjde", "barthag", "adjt")}
    out: dict[str, Rating] = {}
    for r in rows[1:]:
        if len(r) < len(header):
            continue
        rt = Rating(
            team=r[i["team"]].strip(),
            conf=r[i["conf"]].strip(),
            record=r[i["record"]].strip(),
            rank=int(float(r[i["rank"]])),
            adjoe=float(r[i["adjoe"]]),
            adjde=float(r[i["adjde"]]),
            adjt=float(r[i["adjt"]]),
            barthag=float(r[i["barthag"]]),
        )
        out[rt.team] = rt
    validate(out)
    return out


def validate(ratings: dict[str, Rating]) -> None:
    """Fail loudly rather than pick off garbage if the format shifts."""
    if len(ratings) < 300:
        raise ValueError(f"Torvik returned only {len(ratings)} teams")
    for r in ratings.values():
        if not (75 < r.adjoe < 145 and 75 < r.adjde < 145 and 55 < r.adjt < 85):
            raise ValueError(f"Torvik values out of range for {r.team}: {r}")


def league(ratings: dict[str, Rating]) -> League:
    n = len(ratings)
    return League(
        eff=sum(r.adjoe for r in ratings.values()) / n,
        tempo=sum(r.adjt for r in ratings.values()) / n,
    )


def fetch(season: int) -> dict[str, Rating]:
    return parse(net.get(url_for(season)).decode("utf-8"))


# --- Full team profiles (for the Matchup and Rubric tabs) --------------------

FF_URL = "https://barttorvik.com/{season}_fffinal.csv"

# Torvik header -> our key. Each stat column is followed by a rank column we ignore.
FF_COLS = {
    "efg%": "efg_o", "efg% def": "efg_d", "ftr": "ftr_o", "ftr def": "ftr_d",
    "or%": "orb_o", "dr%": "orb_d", "to%": "to_o", "to% def.": "to_d",
    "3p%": "tp_o", "3pd%": "tp_d", "2p%": "twp_o", "2p%d": "twp_d",
    "ft%": "ft_o", "ft%d": "ft_d", "3p rate": "tpr_o", "3p rate d": "tpr_d",
    "arate": "ast_o", "arated": "ast_d",
}
EXTRA_COLS = {"sos": "sos", "ncsos": "ncsos", "wab": "wab", "con rec.": "conf_record"}


def parse_four_factors(text: str) -> dict[str, dict]:
    rows = list(csv.reader(io.StringIO(text)))
    header = [h.strip().lower() for h in rows[0]]
    idx = {key: header.index(col) for col, key in FF_COLS.items() if col in header}
    out = {}
    for r in rows[1:]:
        if len(r) < len(header):
            continue
        rec = {}
        for key, i in idx.items():
            try:
                rec[key] = round(float(r[i]), 2)
            except ValueError:
                pass
        out[r[0].strip()] = rec
    return out


def parse_extras(text: str) -> dict[str, dict]:
    rows = list(csv.reader(io.StringIO(text)))
    header = [h.strip().lower() for h in rows[0]]
    idx = {key: header.index(col) for col, key in EXTRA_COLS.items() if col in header}
    ti = header.index("team")
    out = {}
    for r in rows[1:]:
        if len(r) < len(header):
            continue
        rec = {}
        for key, i in idx.items():
            try:
                rec[key] = round(float(r[i]), 4)
            except ValueError:
                rec[key] = r[i].strip()
        out[r[ti].strip()] = rec
    return out


def build_profiles(results_csv: str, ff_csv: str | None) -> dict[str, dict]:
    ratings = parse(results_csv)
    extras = parse_extras(results_csv)
    ff = parse_four_factors(ff_csv) if ff_csv else {}
    return {
        name: {**r.to_dict(), **extras.get(name, {}), **ff.get(name, {})}
        for name, r in ratings.items()
    }


def fetch_profiles(season: int) -> dict[str, dict]:
    results = net.get(url_for(season)).decode("utf-8")
    try:
        ff = net.get(FF_URL.format(season=season)).decode("utf-8")
    except RuntimeError:
        ff = None  # four factors are nice-to-have; ratings are required
    return build_profiles(results, ff)


def ratings_from_profiles(profiles: dict[str, dict]) -> dict[str, Rating]:
    keys = Rating.__dataclass_fields__.keys()
    return {n: Rating(**{k: p[k] for k in keys}) for n, p in profiles.items()}
