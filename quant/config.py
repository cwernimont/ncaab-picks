"""Every tunable number, grouped by the division that owns it.

Change a number in a PR that names the evidence (usually a Research tab study
or a lab/ write-up). Defaults are deliberately conservative: public efficiency
ratings are already priced into lines, so the model is shrunk hard toward the
market and only bets when the remaining edge clears the vig.

This is the NCAAB desk of The Quant (QUANT.md). The NBA desk (cwernimont/nba-picks)
has the same layout and the same names for the same things.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TIMEZONE = "America/New_York"  # the betting day, and ESPN's scoreboard dates

# === The Quant (umbrella; QUANT.md) ============================================
# This repository's sport, and every sport desk the dashboard's sport switcher links to.
# Keep the list identical in every desk's config (QUANT.md, "Sports").
SPORT = "ncaab"
SPORTS = [
    {"id": "ncaab", "label": "NCAAB", "name": "College basketball", "repo": "cwernimont/ncaab-picks",
     "url": "https://cwernimont.github.io/ncaab-picks/"},
    {"id": "nba", "label": "NBA", "name": "NBA", "repo": "cwernimont/nba-picks",
     "url": "https://cwernimont.github.io/nba-picks/"},
]

# === Data & Platform (quant/data, quant/pipeline.py) ==========================
TEAMS = ROOT / "quant" / "data" / "teams.csv"  # our team names <-> ESPN ids (D1 only)
PRIORS = ROOT / "quant" / "data" / "priors"   # preseason ratings, one CSV per season
# Bot output. On GitHub this directory is a worktree of the `store` branch, so
# main's history stays code-only and `store` is the audit trail.
DATA = ROOT / "data"
LEDGER = DATA / "picks.csv"
RATINGS = DATA / "ratings.json"  # today's team profiles (our ratings + four factors)
GAMES = DATA / "games"            # season game logs: ESPN box scores, the ratings' input
SNAPSHOTS = DATA / "snapshots"
PENDING = DATA / "pending"        # lines seen before a day's snapshot exists (quant lines; docs/CONTRACTS.md)
LINES_AHEAD_DAYS = 2              # record lines for this many days past today (`quant lines`, and each run)
EARLY = DATA / "early"            # quotes seen before a day is LINES_AHEAD_DAYS away (each full run); research only
EARLY_DAYS = 7                    # how far ahead they are looked for
WAREHOUSE = ROOT / "warehouse" / "quant.db"  # SQL warehouse, rebuilt every run (never committed)
PREGAME_MINUTES = 60              # "pregame" line = the one on the board this long before tip
STALE_RATINGS_DAYS = 3            # if today's ratings fail, keep using saved ones this long
FETCH_WORKERS = 8                 # parallel ESPN requests when backfilling box scores
# Refetching a whole season's lines (check_lines, `quant history`): gentler, and gives up instead
# of grinding through a throttled feed. Misses are listed in games/<season>.unchecked and retried
# by the next `quant history` run.
REFETCH_WORKERS = 4
REFETCH_TIMEOUT = 10              # seconds per request (2 tries)
REFETCH_GIVE_UP = 40              # consecutive failures that end a season's refetch
SEASON_FIRST_DAY = (10, 28)       # (month, day) the game log starts scanning, year before the season
SEASON_LAST_DAY = (4, 15)
# The desk (`quant desk`, .github/workflows/pipeline.yml): one long job that keeps the pipeline
# going, because GitHub drops most scheduled runs (5 of ~18 pipeline and 8 of ~35 lines runs
# fired 2026-12-19 12:00 to 2026-12-20 16:20 UTC). Times are ET.
PARTIAL = 3  # exit code of a step that saved its work though part of it broke (quant/pipeline.py)
DESK_MINUTES = 340                # one desk job's loop; GitHub ends a job at 6 hours
DESK_FULL_HOURS = (10, 23)        # full `quant run` once an hour, 10 AM through the 11 PM hour
SITE_DAY_STARTS = 4               # the page shows last night until 4 AM, then the new day (pipeline.site_today)
DESK_FULL_MINUTE = 7              # ... at :07, as the old cron did
DESK_LINES_EVERY = 15             # minutes between `quant lines` passes
DESK_LINES_EVERY_EVENING = 3      # ... inside DESK_EVENING, when openers post: a phone alert is only as fast as our next look
DESK_EVENING = (15, 26)           # 3 PM to 2 AM ET (hours past 24 are the next morning)
# ESPN conference id -> short label. Membership in one of these marks a D1 team.
D1_CONFERENCES = {
    "1": "AE", "2": "ACC", "3": "A10", "4": "BE", "5": "BSky", "6": "BSth", "7": "B10",
    "8": "B12", "9": "BW", "10": "CAA", "11": "CUSA", "12": "Ivy", "13": "Metro",
    "14": "MAC", "16": "MEAC", "18": "MVC", "19": "NEC", "20": "OVC", "21": "P12",
    "22": "Pat", "23": "SEC", "24": "SC", "25": "Slnd", "26": "SWAC", "27": "SB",
    "29": "WCC", "30": "UAC", "44": "MWC", "45": "Horz", "46": "ASun", "49": "Sum",
    "62": "Amer",
}
# Ratings (quant/data/ratings.py). Tune with evidence from lab/ like any model number.
RECENCY = (40, 80, 0.6)   # full weight to 40 days old, sliding to 60% at 80 days and older
RECENCY_TEMPO = (40, 80, 0.6)  # the same curve, for tempo only
# The live ratings start from four seasons and the conference (quant/data/history.py; lab/findings/2026-12-23-team-history.md).
HISTORY_PRIORS = PRIORS / "history"
HISTORY_PRIOR_GAMES = 7.0  # that prior counts as this many games
# The plain prior (PRIORS), live until 2026-12-23: last season alone. The betting rules were tested on ratings made with it and
# still read them (`proj.rules`); lab replays read it too. Don't tune it.
PRIOR_GAMES = 5.0         # it counts as this many games (lab/findings/2026-12-18-own-ratings.md)
PRIOR_REGRESS = 0.3       # last season's final rating is pulled 30% of the way to average
WAB_SIGMA = 11.0          # spread of game results around the projection, for wins above bubble

# === Model (quant/model) =======================================================
# Which projection annotate writes: "edge" (efficiency + 3P% luck regression, four-factor
# gaps, totals model; quant/model/edge.py) or "efficiency" (core.project alone). Edge beat
# efficiency walk-forward on margin MAE (8.80 vs 8.84 explore, 9.16 vs 9.24 holdout), total
# MAE (13.28 vs 13.29, 13.54 vs 13.61) and gap share vs the close and the DraftKings open.
# lab/findings/2026-12-19-model-edge.md
PROJECTION = "edge"
HCA_EFF = 0.012  # home court: each side's offense/defense nudged by this (~3.4 pts/game; lab/findings/2026-12-18-model-review.md)
# Each run fits one scale for margins and one for totals so the model matches the
# market's typical size across the day's slate, leaving game-specific
# disagreements. Clamped, and skipped on thin slates. Over full seasons the raw
# projection is not compressed (actual margin = 0.99x model, 2016-2025); the
# scale mostly corrects early-season shrinkage from the prior, where it helps a
# little (holdout margin MAE 9.15 vs 9.19 raw). lab/findings/2026-12-18-model-review.md
CALIBRATE_MIN_GAMES = 10
CALIBRATE_BOUNDS = {"spread": (0.85, 1.35), "total": (0.92, 1.08)}
# Weight on the model's number vs the market's when forming a probability.
# 0.05 means "the market is right about 95% of any disagreement". Measured share
# of a model-vs-close gap that turns out real: +0.06 ±0.03 (2016-2023 consensus
# lines), -0.07 ±0.06 (2026-27 DraftKings); totals ~0. At 0.05 no bet clears
# MIN_EV. lab/findings/2026-12-18-model-review.md
MODEL_WEIGHT = 0.05
SPREAD_SIGMA = 11.0  # residual SD of results around the line (points)
TOTAL_SIGMA = 15.0

# === Betting desk (quant/betting) ==============================================
# Master switch. Paused: the model still projects every game and the dashboard shows
# its numbers, but no picks are locked. Paused 2026-12-18 because the two-season
# backtest found no edge vs the closing line (lab/findings/2026-12-18-betting-backtest.md, #11).
PICKS_PAUSED = True
MIN_EV = 0.03  # expected return per unit risked
# A raw model-vs-market gap bigger than this almost always means missing info
# (injury, mismatched team, stale rating), not value. Skip those games.
MAX_RAW_EDGE = {"spread": 8.0, "total": 12.0}
MAX_ABS_SPREAD = 20.0  # efficiency models under-project blowouts; no spread bets past this
# The card: the few bets one bankroll would follow (shadow.card). The page's headline record, Today's picks and
# phone alerts are these; every other rule keeps testing on paper. At half the edge measured, 3 a day is about 14 bets
# a week, and a bad season (1 in 20) falls 28 units from its peak against 118 for one bet on everything
# the rules like. lab/findings/2026-12-23-card.md. One unit is 1% of the bankroll: $100 bets need $10,000.
CARD_RULES = ["edge-luck-spread-open", "edge-luck-total-open"]
MAX_PLAYS_PER_DAY = 3  # the card's limit, and real picks'
DEFAULT_PRICE = -110  # used when the feed has a line but no price
BANKROLL_UNITS = 100.0
KELLY_FRACTION = 0.25
MIN_UNITS = 0.5
# Flat 1u until the model's probability is calibrated: Kelly on today's MODEL_WEIGHT
# sizes up the worst bets (lab/findings/2026-12-18-betting-strategy.md, section 6).
MAX_UNITS = 1.0
VOID_AFTER_DAYS = 3  # a pending pick whose game never went final gets voided
# Real picks from shadow rules (quant/betting/picker.rule_picks): ids from shadow.RULES whose
# picks go to picks.csv at flat MAX_UNITS, at the rule's entry line. Non-empty = these rules
# replace the EV picker (kept for the lab). Order is priority when two rules take the same game
# and market. Empty until the owner's PR adds ids that clear the go-live checklist
# (lab/findings/2026-12-19-edge-rules.md, "Go-live checklist"); PICKS_PAUSED still gates it.
LIVE_RULES: list[str] = []
# Shadow book (quant/betting/shadow.py): 1u paper trades on every R&D lead, posted even while
# PICKS_PAUSED, so each rule builds a forward record before any real money follows it.
SHADOW_LEDGER = DATA / "shadow.csv"                               # append-only, store branch
SHADOW_REPLAY = ROOT / "quant" / "betting" / "shadow_replay.json"  # python -m lab.studies.shadow_replay --publish
# A bet at the opener is written in the pass that sees the quote (`quant lines`, every 10-15
# minutes), and only while the quote is this fresh and has not moved, price included. Until
# 2026-12-22 the 10:07 AM run wrote them at a number posted the night before; half of those openers
# were gone within one to three hours (lab/findings/2026-12-22-honest-opener.md).
OPEN_POST_MINUTES = 45
# Issue #5 guard: flag a pick when the line moved this many points against its side between the
# book's open and our entry. Flagged picks are still posted so the guard is measured, not assumed.
SHADOW_VETO_MOVE = {"spread": 2.0, "total": 3.0}
# Promotion bar, forward shadow bets only (lab/findings/2026-12-19-shadow-book.md): candidate when
# the CLV 99% interval clears 0 on clv_n+ bets, and so does what those moves are worth after the cut
# (lab/findings/2026-12-22-clv-value.md), or ROI > 0 on roi_n+ bets at real prices
# while the closing line doesn't disagree (shadow.sharpness).
SHADOW_PROMOTE = {"clv_n": 60, "roi_n": 200}
# 99%, not 95%: read after every slate, a break-even rule got past the 95% range 9.4% of the time and gets
# past this 3.4%; a true +3% rule passes as often, 94% (NCAAB replay, lab/findings/2026-12-22-bar-race.md).
SHADOW_PROMOTE_Z = 2.576
# History can block a rule, never promote it (lab/findings/2026-12-22-history-gate.md). A rule whose
# replay covers this many seasons must be profitable over all of them and over those after it was found; one with fewer faces
# double the forward bar, which passes 30% of coin flips on ROI instead of 47%, and still 98% of 55% winners.
SHADOW_HISTORY_SEASONS = 3
SHADOW_PROMOTE_SHORT = {"clv_n": 120, "roi_n": 400}
# Rules that bet the close are judged on profit alone, so it must beat break-even by this many
# standard errors: passes 13% of coin flips instead of 49%, and 95% of 55% winners
# (python -m lab.studies.promotion_bar; lab/findings/2026-12-22-ft-weight.md).
SHADOW_CLOSE_SE = 1.0
# Higher confidence: a bet from these rules that we expected to return more than this after the cut when it was made. Its record
# starts at 0-0 on CONFIDENT_SINCE (lab/findings/2026-12-29-confidence.md). It is a record, not the card.
CONFIDENT_RULES, CONFIDENT_CUT, CONFIDENT_SINCE = ["repeat-move-spread-open", "repeat-move-total-open"], .02, "2026-12-29"
CONFIDENT_PAST = ROOT / "quant" / "betting" / "confidence_past.json"  # python -m lab.studies.confidence --publish
# The evaluator (quant/betting/evaluator.py): keep, watch or drop for every rule. Written before it was tested (lab/IDEAS.md, 2026-12-29).
# Change a number here only with a new version and its reason on the line below, never to flatter the bets it then grades.
# version 1, 2026-12-29: first thresholds. Never went live: it dropped good rules that bet the close, on its starting point alone.
# version 2, 2026-12-29: a drop also needs the rule's own bets to average below zero by drop_z standard errors.
# version 3, 2026-12-29: rules that bet in the last hour are judged on results, and results are never read as if they were as steady as lines.
EVALUATOR = {
    "version": 3, "keep": .95, "drop": .05, "drop_z": 2.58,  # chance that the rule's true return after the cut is above zero
    "min": 30, "alone": 60,                   # bets needed at all; bets needed this season without past seasons
    "noise": .104,                             # SD of one bet's return against the close (lab.studies.evaluator fit)
    "prior": {"open": {"mean": -.0456, "spread": .0148, "drift": .0079}, "close": {"mean": -.0452, "spread": .0159, "drift": .005}},  # random rules, 2025-26 only
    "no_edge": -.045, "real_edge": .03,       # the made-up rules it must get right, and how often it may be wrong:
    "max_fooled": .05, "max_missed": .05,
}
EVALUATOR_LOG = DATA / "evaluator_log.csv"          # every verdict with its date, store branch
EVALUATOR_CONTROL = DATA / "evaluator_control.csv"  # what dropped rules would have bet: never shown as picks, only checks the verdicts
EVALUATOR_REPORT = DATA / "evaluator.json"
EVALUATOR_PAST = ROOT / "quant" / "betting" / "evaluator_past.json"    # python -m lab.studies.evaluator --publish
EVALUATOR_TESTS = ROOT / "quant" / "betting" / "evaluator_tests.json"  # the same
# Fewer bets with a close than this and nobody can be called sharp or not (shadow.sharpness).
SHARP_MIN = 20
# Spread of results around the closing line before 2026, in points: turns closing-line value into the
# profit it is worth (markets.value_at_close). The closing-line half of the bar
# asks that this clears zero too: a small move is real and still does not pay the cut.
# WORTH_FAIR: the markets whose close is fair enough after a move to take that number at face value
# (lab/findings/2026-12-22-clv-value.md). In the others it is a rough guide.
RESULT_SD = {"spread": 11.0, "total": 16.6}
WORTH_FAIR = ("spread",)

# === Site (quant/site, web/) ===================================================
SITE = ROOT / "site"  # build output, deployed to GitHub Pages
WEB = ROOT / "web"    # dashboard source
