# Betting backtest: two seasons through the live model and betting desk

**Hypothesis:** with our own ratings, the live settings (MODEL_WEIGHT 0.35, MIN_EV 3%,
guardrails, quarter Kelly) find bets that beat DraftKings' lines.

**Data:** ESPN keeps DraftKings' opening and closing spread and total, with prices, for past
games (summary `pickcenter`). Coverage: every game from December 2025 on; November 2025 is
thin. 2026 season (explore): 4,742 games with a closing spread. 2027 through Dec 17
(holdout): 1,952. Ratings rebuilt every day from earlier games only; the real
`model.annotate` and `picker.make_picks` pick each day. Study: `lab/studies/betting_backtest.py`.

**Which line:** the closing number stands in for "an hour or two before tip" (most movement
happens between the overnight open and early afternoon). Intraday history doesn't exist for
past games; from 2026-12-18 the hourly runs keep it (snapshot `lines.history`, warehouse
`pregame_*` and `held_*` columns).

**Result:**

| Season | Line bet | Bets | Record | Win % (±95%) | Units | ROI | CLV |
|---|---|---|---|---|---|---|---|
| 2026 | close | 826 | 437-389 | 52.9% ±3.4 | +0.9 | +0.0% | n/a |
| 2027 | close | 250 | 106-144 | 42.4% ±6.2 | −101.7 | −18.9% | n/a |
| 2026 | open | 734 | 370-364 | 50.4% ±3.6 | −2.7 | −0.2% | −0.20 pts |
| 2027 | open | 241 | 117-124 | 48.5% ±6.3 | −28.0 | −5.9% | +0.36 pts |

Model vs closing line vs the final score, every game:

| Season | Market | Close misses by | Model misses by | Avg model-vs-close gap | Best blend weight on model |
|---|---|---|---|---|---|
| 2026 | spread | 8.86 | 9.11 | 2.31 (model +0.52 toward home) | 7% |
| 2026 | total | 13.32 | 13.90 | 3.85 | −2% |
| 2027 | spread | 9.36 | 9.74 | 2.45 (+0.32 toward home) | −6% |
| 2027 | total | 13.05 | 13.61 | 3.11 | −13% |

The model's side covers the close ~50% at every edge size (2026 6+ pts: 54.6%, n=280;
2027 6+ pts: 43.5%, n=69). In 2027 the biggest gaps are the worst: early-season ratings
lean on last season's rosters and the market knows about transfers and injuries.

**Verdict:** dead as configured. `MODEL_WEIGHT = 0.35` is not supported: the measured share of
a gap that's real is 0-7%. At that weight no bet clears MIN_EV, so the honest setting means
no picks until something adds information the market doesn't price.

**Leads worth testing (each its own study):**
1. Home court: the model leans ~0.3-0.5 pts more to the home side than the market; fit `HCA_EFF`.
2. Early season: weight the prior by roster continuity, or don't bet before ~January.
3. Timing: which line to bet (open, pregame, held-longest) once `lines.history` has a few weeks.
4. Line shopping across books (#4), injury and lineup news (#5).
5. Situations the ratings ignore: rest, travel, conference tournaments, March (#6).

**Hand-off:** see the issue linked in the commit that added this file.
