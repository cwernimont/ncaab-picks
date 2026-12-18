"""Every tunable number lives here. Change these, not the code.

Defaults are deliberately conservative: public efficiency ratings are already
priced into lines, so the model is shrunk hard toward the market and only bets
when the remaining edge clears the vig.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEAMS = ROOT / "quant" / "teams.csv"  # Torvik name <-> ESPN id crosswalk (config, lives with the code)

# Bot output. On GitHub this directory is a worktree of the `data` branch, so
# main's history stays code-only and the data branch is the audit trail.
DATA = ROOT / "data"
LEDGER = DATA / "picks.csv"
RATINGS = DATA / "ratings.json"  # latest full Torvik team profiles (git history = time machine)
SNAPSHOTS = DATA / "snapshots"
SITE = ROOT / "site"

TIMEZONE = "America/New_York"  # the "betting day" and ESPN's scoreboard dates

# --- Projection -------------------------------------------------------------
# Home-court: each side's offense/defense nudged by this fraction (~3 pts/game).
HCA_EFF = 0.014

# --- Probability ------------------------------------------------------------
# Weight on the model's number vs. the market's when forming a probability.
# 0.35 means "the market is right about 65% of any disagreement".
MODEL_WEIGHT = 0.35
# Residual standard deviation of actual results around the line (points).
SPREAD_SIGMA = 11.0
TOTAL_SIGMA = 15.0

# --- Selection --------------------------------------------------------------
MIN_EV = 0.03  # expected return per unit risked
# A raw model-vs-market gap bigger than this almost always means missing info
# (injury, mismatched team, stale rating), not value. Skip those games.
MAX_RAW_EDGE = {"spread": 8.0, "total": 12.0}
MAX_ABS_SPREAD = 20.0  # efficiency models under-project blowouts; no spread bets past this
MAX_PLAYS_PER_DAY = 8

# --- Slate calibration ------------------------------------------------------
# Efficiency projections compress big spreads and drift on scoring level. Each
# run we fit one scale for margins and one for totals so the model matches the
# market's typical size across the day's slate, leaving game-specific
# disagreements to bet. Clamped, and skipped on thin slates.
CALIBRATE_MIN_GAMES = 10
CALIBRATE_BOUNDS = {"spread": (0.85, 1.35), "total": (0.92, 1.08)}
DEFAULT_PRICE = -110  # used when the feed has a line but no price

# --- Staking ----------------------------------------------------------------
BANKROLL_UNITS = 100.0
KELLY_FRACTION = 0.25
MIN_UNITS = 0.5
MAX_UNITS = 3.0

# --- Grading ----------------------------------------------------------------
VOID_AFTER_DAYS = 3  # a pending pick whose game never went final gets voided
