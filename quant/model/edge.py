"""The edge projection: the efficiency model plus what the opening line under-prices.

Three additions to `core.project`, each tested walk-forward over 2017-2023 and 2026-27
(lab/findings/2026-12-19-model-edge.md):

1. **3P% luck regressed out of the ratings.** A team's season 3P% (offense, and opponents'
   3P% allowed on defense) is mostly noise. Half of its distance from the league mean,
   times the team's 3PA per possession, is taken out of AdjO / AdjD, weighted by how much of
   the rating is this season's games rather than the prior.
2. **Four-factor gaps** (eFG%, turnovers, offensive rebounding, FT rate; each side's
   opponent-adjusted offense against the other's defense) nudge the margin.
3. **Totals:** a pace model with a tempo interaction, the 3P-luck total, 3PA and FT rates,
   FT%, each conference's scoring tendency, an early-season term, a neutral-site term for
   March-April (conference tournaments and the NCAA run ~2.5 points under) and a minor-postseason
   term (NIT/CBI/CIT run ~4.5 over; lab/findings/2026-12-19-neutral-totals.md).

Team factors are season-to-date as of the morning (games before the date only), shrunk
3 games toward the league and opponent-adjusted additively. Standard library only.
Coefficients were fit on 2016-2026 results (never on lines); 2027 is left out so the rest
of the season grades them.
"""
import math
from collections import defaultdict
from datetime import date, timedelta

from quant import config as C
from quant.data import history, ratings as rt
from quant.data.ratings import League, Rating

FACTORS = ("efg", "tov", "orb", "ftr", "tpar", "tp", "ft")
FF = ("efg", "tov", "orb", "ftr")
SHRINK_GAMES = 3.0
ADJUST_SWEEPS = 8
BOX = ("pts", "fgm", "fga", "tpm", "tpa", "ftm", "fta", "orb", "drb", "to")
EARLY_DAYS = 45

# Fit by `python -m lab.studies.model_edge fit` on 2016-2026 (see the findings file).
PARAMS = {
    "luck": (0.5, 0.5),  # (defense, offense): share of 3P% deviation treated as luck
    "pace": (-0.0129, 0.9839, 0.9688, 0.9224, 0.0057),  # log poss / league: 1, lh, la, lh*la, |lh-la|
    "margin": (0.9068, 0.1438, -0.1831, 0.1306, 0.0245),  # luck margin; eFG, TO, ORB, FTr gaps (pct pts)
    # 1, pace total, luck total - pace total, 3PAr, 3PAr gap, FTr, FT%, conference, early season,
    # neutral site in March-April, minor postseason (lab/findings/2026-12-19-neutral-totals.md)
    "total": (6.3389, 0.9521, 1.333, 0.0152, -0.0053, -0.0756, -0.0093, 1.2733, -0.0621, -2.541, 4.5176),
    # conference -> mean (actual - efficiency model) total in its conference games, shrunk n/(n+300)
    "conf": {"A10": 0.556, "ACC": 0.998, "AE": -0.178, "ASun": 1.621, "Amer": 1.614, "B10": 0.960,
             "B12": 1.305, "BE": 0.465, "BSky": 1.689, "BSth": 0.759, "BW": 1.703, "CAA": 0.586,
             "CUSA": 1.317, "Horz": 1.895, "Ivy": 0.846, "MAC": 0.516, "MEAC": 1.245, "MVC": 0.723,
             "MWC": 1.411, "Metro": 0.205, "NEC": -0.004, "OVC": 0.652, "P12": 0.497, "Pat": 0.624,
             "SB": 1.149, "SC": 1.243, "SEC": 1.536, "SWAC": -0.233, "Slnd": 1.365, "Sum": 1.411,
             "UAC": 0.307, "WCC": 1.197},
}


def _poss(r: dict, s: str) -> float:
    return r[f"{s}_fga"] - r[f"{s}_orb"] + r[f"{s}_to"] + 0.475 * r[f"{s}_fta"]


def _rate(me: dict, them: dict, poss: float, f: str) -> tuple[float, float]:
    if f == "efg":
        return me["fgm"] + 0.5 * me["tpm"], me["fga"]
    if f == "tov":
        return me["to"], poss
    if f == "orb":
        return me["orb"], me["orb"] + them["drb"]
    if f == "ftr":
        return me["fta"], me["fga"]
    if f == "tpar":
        return me["tpa"], me["fga"]
    if f == "tp":
        return me["tpm"], me["tpa"]
    if f == "ft":
        return me["ftm"], me["fta"]
    raise KeyError(f)


def team_factors(rows: list[dict], asof: str) -> tuple[dict[str, dict], dict[str, float]]:
    """Each team's opponent-adjusted factors from games before `asof`, and the league's.

    Returns ({team: {"g", "o": {f: rate}, "d": {f: rate}, "tpa_o_pp", "tpa_d_pp"}}, {f: league rate}).
    """
    me = defaultdict(lambda: dict.fromkeys(BOX, 0.0))
    them = defaultdict(lambda: dict.fromkeys(BOX, 0.0))
    poss, games = defaultdict(float), defaultdict(float)
    opps = defaultdict(list)
    for r in rows:
        if r["date"] >= asof:
            continue
        ps = (_poss(r, "h") + _poss(r, "a")) / 2
        for t, o, s, so in ((r["home"], r["away"], "h", "a"), (r["away"], r["home"], "a", "h")):
            for b in BOX:
                me[t][b] += r[f"{s}_{b}"] or 0
                them[t][b] += r[f"{so}_{b}"] or 0
            poss[t] += ps
            games[t] += 1
            opps[t].append(o)
    teams = list(games)
    if not teams:
        return {}, {}
    lg, adj_o, adj_d = {}, {}, {}
    for f in FACTORS:
        ro = {t: _rate(me[t], them[t], poss[t], f) for t in teams}
        rd = {t: _rate(them[t], me[t], poss[t], f) for t in teams}
        num = sum(v[0] for v in ro.values())
        den = sum(v[1] for v in ro.values())
        lg[f] = lgf = num / den if den else 0.0
        per_g_o = {t: ro[t][1] / games[t] for t in teams}
        per_g_d = {t: rd[t][1] / games[t] for t in teams}
        sh_o = {t: (ro[t][0] + SHRINK_GAMES * lgf * per_g_o[t]) / (ro[t][1] + SHRINK_GAMES * per_g_o[t])
                if ro[t][1] + per_g_o[t] else lgf for t in teams}
        sh_d = {t: (rd[t][0] + SHRINK_GAMES * lgf * per_g_d[t]) / (rd[t][1] + SHRINK_GAMES * per_g_d[t])
                if rd[t][1] + per_g_d[t] else lgf for t in teams}
        o, d = dict(sh_o), dict(sh_d)
        for _ in range(ADJUST_SWEEPS):
            o, d = ({t: sh_o[t] - (sum(d[x] for x in opps[t]) / len(opps[t]) - lgf) for t in teams},
                    {t: sh_d[t] - (sum(o[x] for x in opps[t]) / len(opps[t]) - lgf) for t in teams})
        adj_o[f], adj_d[f] = o, d
    out = {t: {"g": games[t], "o": {f: adj_o[f][t] for f in FACTORS}, "d": {f: adj_d[f][t] for f in FACTORS},
               "tpa_o_pp": me[t]["tpa"] / poss[t] if poss[t] else 0.0,
               "tpa_d_pp": them[t]["tpa"] / poss[t] if poss[t] else 0.0} for t in teams}
    return out, lg


def league_team(lg: dict[str, float]) -> dict:
    """A team with no games yet: league-average factors, no luck to remove."""
    return {"g": 0.0, "o": dict(lg), "d": dict(lg), "tpa_o_pp": 0.0, "tpa_d_pp": 0.0}


def _pts(o_h, d_h, o_a, d_a, poss, lg: League, neutral: bool) -> tuple[float, float]:
    k = 0.0 if neutral else C.HCA_EFF
    hp = o_h * (1 + k) * d_a * (1 + k) / lg.eff * poss / 100
    ap = o_a * (1 - k) * d_h * (1 - k) / lg.eff * poss / 100
    return hp, ap


def luck(f: dict, lg: dict, alpha_d: float, alpha_o: float, prior_games: float | None = None) -> tuple[float, float]:
    """Points per 100 possessions of 3P% luck in a team's (AdjO, AdjD). `prior_games`: what the ratings' prior counts
    as (default `C.PRIOR_GAMES`, the plain prior's), so only this season's share of the rating is corrected."""
    w = f["g"] / (f["g"] + (C.PRIOR_GAMES if prior_games is None else prior_games))
    lo = (f["o"]["tp"] - lg["tp"]) * f["tpa_o_pp"] * 300 * w
    ld = (f["d"]["tp"] - lg["tp"]) * f["tpa_d_pp"] * 300 * w
    return alpha_o * lo, alpha_d * ld


def expected(off: dict, dfn: dict, lg: dict, f: str) -> float:
    """`off`'s expected rate in this matchup: its adjusted offense + the defense's adjusted rate - league."""
    return off["o"][f] + dfn["d"][f] - lg[f]


def pace_features(home: Rating, away: Rating, lg: League) -> list[float]:
    lh, la = math.log(home.adjt / lg.tempo), math.log(away.adjt / lg.tempo)
    return [1.0, lh, la, lh * la, abs(lh - la)]


def conf_feature(home: Rating, away: Rating, conf_game: bool, table: dict) -> float:
    if conf_game and home.conf == away.conf:
        return table.get(home.conf, 0.0)
    return 0.25 * (table.get(home.conf, 0.0) + table.get(away.conf, 0.0))


def features(home: Rating, away: Rating, lg: League, neutral: bool, fh: dict, fa: dict, lgf: dict,
             season_day: int, conf_game: bool, params: dict, late: bool = False,
             minor_post: bool = False, prior_games: float | None = None) -> tuple[list[float], list[float], tuple]:
    """(margin features, total features, (luck margin, luck total)) for one game.

    `late`: the game is in March or April (`is_late`); `minor_post`: an NIT/CBI/CIT-type game
    (`minor_postseason`)."""
    ad, ao = params["luck"]
    lo_h, ld_h = luck(fh, lgf, ad, ao, prior_games)
    lo_a, ld_a = luck(fa, lgf, ad, ao, prior_games)
    poss = home.adjt * away.adjt / lg.tempo
    hp, ap = _pts(home.adjoe - lo_h, home.adjde - ld_h, away.adjoe - lo_a, away.adjde - ld_a, poss, lg, neutral)
    luck_m, luck_t = hp - ap, hp + ap
    m_feats = [luck_m] + [100 * (expected(fh, fa, lgf, f) - expected(fa, fh, lgf, f)) for f in FF]
    pb = params["pace"]
    poss_hat = lg.tempo * math.exp(sum(b * x for b, x in zip(pb, pace_features(home, away, lg))))
    php, pap = _pts(home.adjoe, home.adjde, away.adjoe, away.adjde, poss_hat, lg, neutral)
    pace_t = php + pap
    tpar = expected(fh, fa, lgf, "tpar") + expected(fa, fh, lgf, "tpar") - 2 * lgf["tpar"]
    tpar_gap = expected(fa, fh, lgf, "tpar") - expected(fh, fa, lgf, "tpar")
    ftr = expected(fh, fa, lgf, "ftr") + expected(fa, fh, lgf, "ftr") - 2 * lgf["ftr"]
    ft = fh["o"]["ft"] + fa["o"]["ft"] - 2 * lgf["ft"]
    t_feats = [1.0, pace_t, luck_t - pace_t, 100 * tpar, 100 * tpar_gap, 100 * ftr, 100 * ft,
               conf_feature(home, away, conf_game, params["conf"]), 1.0 if season_day < EARLY_DAYS else 0.0,
               1.0 if neutral and late else 0.0, 1.0 if minor_post else 0.0]
    return m_feats, t_feats, (luck_m, luck_t)


def project(home: Rating, away: Rating, lg: League, neutral: bool, fh: dict, fa: dict, lgf: dict,
            season_day: int, conf_game: bool, params: dict | None = None, late: bool = False,
            minor_post: bool = False, prior_games: float | None = None) -> tuple[float, float]:
    """(margin, total) from the edge model."""
    params = params or PARAMS
    m, t, _ = features(home, away, lg, neutral, fh, fa, lgf, season_day, conf_game, params, late, minor_post, prior_games)
    return (sum(b * x for b, x in zip(params["margin"], m)), sum(b * x for b, x in zip(params["total"], t)))


def rule_ratings(rows: list[dict], season: int, asof: str) -> dict[str, Rating]:
    """The ratings the betting rules were tested on: the live ones, but started from last season alone (`history.plain_prior`).
    On the live ones the opener rules' bets were worth less (lab/findings/2026-12-23-team-history.md)."""
    prof = rt.compute(rows, date.fromisoformat(asof), history.plain_prior(season))
    return {t: Rating(**{k: p[k] for k in Rating.__dataclass_fields__}) for t, p in prof.items()}


def is_late(day: str) -> bool:
    """March or April: conference tournaments and the postseason. Neutral-site totals then run
    about 3 points under the regular-season model (lab/findings/2026-12-19-neutral-totals.md)."""
    return day[5:7] in ("03", "04")


def selection_sunday(season: int) -> str:
    """The NCAA field is announced on the Sunday between March 11 and 17 of the season's year."""
    d = date(season, 3, 11)
    return (d + timedelta((6 - d.weekday()) % 7)).isoformat()


def minor_post_teams(rows: list[dict], season: int, day: str) -> set[str]:
    """Teams that played a campus game after Selection Sunday and before `day`.

    Every campus game after Selection Sunday is NIT/CBI/CIT (NCAA games are all at neutral
    sites), so these teams are in a minor postseason event."""
    sel = selection_sunday(season)
    return {t for r in rows if sel < r["date"] < day and not r["neutral"] for t in (r["home"], r["away"])}


def minor_postseason(season: int, day: str, home: str, away: str, neutral: bool, teams: set[str]) -> bool:
    """True for an NIT/CBI/CIT-type game, as far as the snapshot can tell: after Selection Sunday,
    a campus game, or a neutral game with a team already in a minor event (`minor_post_teams`).
    Finds 448 of 557 such games 2016-2026 with no NCAA game flagged; the misses are neutral-site
    first games (the CBI in Daytona). lab/findings/2026-12-19-neutral-totals.md"""
    if day <= selection_sunday(season) or not is_late(day):
        return False
    return not neutral or home in teams or away in teams


def season_day(rows: list[dict], day: str) -> int:
    """Days since the season's first game (the study's `season_day`)."""
    first = min((r["date"] for r in rows), default=day)
    return (date.fromisoformat(day) - date.fromisoformat(first)).days
