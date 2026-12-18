"""Our own team ratings, computed from the ESPN game log. Owned by the Data division.

The method is the standard tempo-free one (KenPom / T-Rank style):

1. Possessions per team-game = FGA - ORB + TO + 0.475*FTA, averaged over both
   teams; efficiency = points per 100 possessions; pace = possessions per 40 min.
2. Adjusted offense (AdjO) is the weighted mean, over a team's games, of its raw
   offense scaled by how good each opponent's defense is (league / opp AdjD),
   with home court removed. AdjD and tempo work the same way. Solved by
   iterating until nothing moves.
3. Recent games count more: full weight for 40 days, sliding to 60% at 80 days.
4. Early season, each team starts from a prior (last season's final rating,
   pulled toward average) worth a few games; it fades as real games pile up.
5. Barthag = chance of beating an average team = AdjO^11.5 / (AdjO^11.5 + AdjD^11.5).

Profiles also carry the four factors and shooting splits (raw season totals),
strength of schedule, and wins above bubble.
"""
import csv
import math
from collections import defaultdict
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path

from quant import config as C


@dataclass(frozen=True)
class Rating:
    team: str
    conf: str
    record: str
    rank: int
    adjoe: float  # points scored per 100 possessions vs an average D1 defense
    adjde: float  # points allowed per 100 possessions (lower is better)
    adjt: float   # possessions per 40 minutes vs an average D1 opponent
    barthag: float

    @property
    def adjem(self) -> float:
        return self.adjoe - self.adjde

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class League:
    eff: float    # average efficiency (mean AdjO)
    tempo: float  # average tempo


def league(ratings: dict[str, Rating]) -> League:
    n = len(ratings)
    return League(eff=sum(r.adjoe for r in ratings.values()) / n,
                  tempo=sum(r.adjt for r in ratings.values()) / n)


def validate(ratings: dict[str, Rating]) -> None:
    """Fail loudly rather than pick off garbage."""
    if len(ratings) < 300:
        raise ValueError(f"only {len(ratings)} teams rated")
    for r in ratings.values():
        if not (70 < r.adjoe < 150 and 70 < r.adjde < 150 and 55 < r.adjt < 85):
            raise ValueError(f"rating out of range for {r.team}: {r}")


def ratings_from_profiles(profiles: dict[str, dict]) -> dict[str, Rating]:
    keys = Rating.__dataclass_fields__.keys()
    out = {n: Rating(**{k: p[k] for k in keys}) for n, p in profiles.items()}
    validate(out)
    return out


# --- Priors ---------------------------------------------------------------

PRIOR_FIELDS = ["team", "conf", "adjoe", "adjde", "adjt"]


def load_prior(season: int, folder: Path | None = None) -> dict[str, dict]:
    p = (folder or C.PRIORS) / f"{season}.csv"
    if not p.exists():
        return {}
    with p.open() as f:
        return {r["team"]: {"conf": r["conf"], **{k: float(r[k]) for k in ("adjoe", "adjde", "adjt")}}
                for r in csv.DictReader(f)}


def make_prior(final: dict[str, dict]) -> list[dict]:
    """Next season's starting point: this season's final ratings pulled toward average."""
    k = 1 - C.PRIOR_REGRESS
    lo = sum(p["adjoe"] for p in final.values()) / len(final)
    lt = sum(p["adjt"] for p in final.values()) / len(final)
    return [{"team": n, "conf": p["conf"],
             "adjoe": round(lo + k * (p["adjoe"] - lo), 2),
             "adjde": round(lo + k * (p["adjde"] - lo), 2),
             "adjt": round(lt + k * (p["adjt"] - lt), 2)} for n, p in sorted(final.items())]


def write_prior(rows: list[dict], season: int) -> Path:
    C.PRIORS.mkdir(parents=True, exist_ok=True)
    p = C.PRIORS / f"{season}.csv"
    with p.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=PRIOR_FIELDS)
        w.writeheader()
        w.writerows(rows)
    return p


# --- The ratings ------------------------------------------------------------

def possessions(r: dict, s: str) -> float:
    return r[f"{s}_fga"] - r[f"{s}_orb"] + r[f"{s}_to"] + 0.475 * r[f"{s}_fta"]


def recency(age_days: int) -> float:
    full, floor_at, floor = C.RECENCY
    if age_days <= full:
        return 1.0
    return max(floor, 1 - (1 - floor) * (age_days - full) / (floor_at - full))


def barthag(o: float, d: float) -> float:
    return o ** 11.5 / (o ** 11.5 + d ** 11.5)


def _phi(x: float) -> float:
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def compute(rows: list[dict], asof: date, prior: dict[str, dict] | None = None,
            conf_labels: dict[str, str] | None = None) -> dict[str, dict]:
    """Team profiles from every game in `rows` played before `asof`."""
    prior = prior or {}
    labels = conf_labels if conf_labels is not None else C.D1_CONFERENCES
    k = C.HCA_EFF
    games = [r for r in rows if r["date"] < asof.isoformat()]

    # One observation per team per game, from that team's point of view.
    obs = defaultdict(list)
    tot_pts = tot_poss = 0.0
    paces = []
    conf_of: dict[str, str] = {}
    for r in games:
        poss = (possessions(r, "h") + possessions(r, "a")) / 2
        pace = poss * 40 / (40 + 5 * (r["periods"] - 2))
        w = recency((asof - date.fromisoformat(r["date"])).days)
        tot_pts += r["h_pts"] + r["a_pts"]
        tot_poss += 2 * poss
        paces.append(pace)
        for s, o, venue in (("h", "a", 0 if r["neutral"] else 1), ("a", "h", 0 if r["neutral"] else -1)):
            team, opp = (r["home"], r["away"]) if s == "h" else (r["away"], r["home"])
            obs[team].append({"opp": opp, "venue": venue, "w": w, "poss": poss, "pace": pace,
                              "oe": 100 * r[f"{s}_pts"] / poss, "de": 100 * r[f"{o}_pts"] / poss,
                              "won": r[f"{s}_pts"] > r[f"{o}_pts"], "conf_game": r["conf_game"],
                              "me": {b: r[f"{s}_{b}"] for b in ("pts", "fgm", "fga", "tpm", "tpa", "ftm", "fta", "orb", "drb", "to", "ast")},
                              "them": {b: r[f"{o}_{b}"] for b in ("pts", "fgm", "fga", "tpm", "tpa", "ftm", "fta", "orb", "drb", "to", "ast")}})
            conf_of[team] = labels.get(r[f"{'home' if s == 'h' else 'away'}_conf"], conf_of.get(team, ""))

    if prior:
        lg_e = sum(p["adjoe"] for p in prior.values()) / len(prior)
        lg_t = sum(p["adjt"] for p in prior.values()) / len(prior)
    if tot_poss:
        lg_e, lg_t = 100 * tot_pts / tot_poss, sum(paces) / len(paces)
    elif not prior:
        return {}

    teams = set(obs) | set(prior)
    pw = C.PRIOR_GAMES
    start = {t: prior.get(t, {"adjoe": lg_e, "adjde": lg_e, "adjt": lg_t}) for t in teams}
    o = {t: start[t]["adjoe"] for t in teams}
    d = {t: start[t]["adjde"] for t in teams}
    tp = {t: start[t]["adjt"] for t in teams}
    hf = {1: (1 + k) ** 2, 0: 1.0, -1: (1 - k) ** 2}  # matches the model's home-court treatment
    for _ in range(200):
        no, nd, nt = {}, {}, {}
        for t in teams:
            pr = prior.get(t)
            sw = pw if pr else 0.0
            so = sw * pr["adjoe"] if pr else 0.0
            sd = sw * pr["adjde"] if pr else 0.0
            st = sw * pr["adjt"] if pr else 0.0
            for g in obs.get(t, ()):
                w = g["w"]
                so += w * g["oe"] / hf[g["venue"]] * lg_e / d[g["opp"]]
                sd += w * g["de"] / hf[-g["venue"]] * lg_e / o[g["opp"]]
                st += w * g["pace"] * lg_t / tp[g["opp"]]
                sw += w
            no[t], nd[t], nt[t] = so / sw, sd / sw, st / sw
        moved = max(max(abs(no[t] - o[t]), abs(nd[t] - d[t]), abs(nt[t] - tp[t])) for t in teams)
        o, d, tp = no, nd, nt
        if moved < 1e-4:
            break

    bart = {t: barthag(o[t], d[t]) for t in teams}
    order = sorted(teams, key=lambda t: -bart[t])
    rank = {t: i + 1 for i, t in enumerate(order)}
    # Wins above bubble: wins minus what a bubble team (ranks 41-50) would expect
    # against the same schedule, at the same venues.
    bub = order[40:50] or order
    bo = sum(o[t] for t in bub) / len(bub)
    bd = sum(d[t] for t in bub) / len(bub)

    def p_bubble(g) -> float:
        kk = k * g["venue"]
        poss = tp[g["opp"]] * lg_t / lg_t  # bubble tempo ~ average
        mine = bo * (1 + kk) * d[g["opp"]] * (1 + kk) / lg_e * poss / 100
        theirs = o[g["opp"]] * (1 - kk) * bd * (1 - kk) / lg_e * poss / 100
        return _phi((mine - theirs) / C.WAB_SIGMA)

    out = {}
    for t in teams:
        gs = obs.get(t, [])
        prof = {"team": t, "conf": conf_of.get(t) or prior.get(t, {}).get("conf", ""),
                "rank": rank[t], "adjoe": round(o[t], 2), "adjde": round(d[t], 2),
                "adjt": round(tp[t], 2), "barthag": round(bart[t], 4), "games": len(gs)}
        w = sum(g["won"] for g in gs)
        prof["record"] = f"{w}-{len(gs) - w}"
        cg = [g for g in gs if g["conf_game"]]
        cw = sum(g["won"] for g in cg)
        prof["conf_record"] = f"{cw}-{len(cg) - cw}"
        if gs:
            prof["sos"] = round(sum(bart[g["opp"]] for g in gs) / len(gs), 4)
            nc = [g for g in gs if not g["conf_game"]]
            if nc:
                prof["ncsos"] = round(sum(bart[g["opp"]] for g in nc) / len(nc), 4)
            prof["wab"] = round(sum(g["won"] - p_bubble(g) for g in gs), 2)
            prof.update(four_factors(gs))
        out[t] = prof
    return out


def four_factors(gs: list[dict]) -> dict[str, float]:
    m = defaultdict(float)
    t = defaultdict(float)
    poss = sum(g["poss"] for g in gs)
    for g in gs:
        for kk, v in g["me"].items():
            m[kk] += v
        for kk, v in g["them"].items():
            t[kk] += v

    def pct(a, b):
        return round(100 * a / b, 1) if b else None

    ff = {
        "efg_o": pct(m["fgm"] + 0.5 * m["tpm"], m["fga"]), "efg_d": pct(t["fgm"] + 0.5 * t["tpm"], t["fga"]),
        "to_o": pct(m["to"], poss), "to_d": pct(t["to"], poss),
        "orb_o": pct(m["orb"], m["orb"] + t["drb"]), "orb_d": pct(t["orb"], t["orb"] + m["drb"]),
        "ftr_o": pct(m["fta"], m["fga"]), "ftr_d": pct(t["fta"], t["fga"]),
        "tp_o": pct(m["tpm"], m["tpa"]), "tp_d": pct(t["tpm"], t["tpa"]),
        "twp_o": pct(m["fgm"] - m["tpm"], m["fga"] - m["tpa"]), "twp_d": pct(t["fgm"] - t["tpm"], t["fga"] - t["tpa"]),
        "ft_o": pct(m["ftm"], m["fta"]), "ft_d": pct(t["ftm"], t["fta"]),
        "tpr_o": pct(m["tpa"], m["fga"]), "tpr_d": pct(t["tpa"], t["fga"]),
        "ast_o": pct(m["ast"], m["fgm"]), "ast_d": pct(t["ast"], t["fgm"]),
    }
    return {kk: v for kk, v in ff.items() if v is not None}
