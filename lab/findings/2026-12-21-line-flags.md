# Lab studies on the game log's line flags (#24)

**Hypothesis:** none. This is plumbing with a check attached. Each lab study had its own line filter:

- `spots.spread_ok` and `features.py` skipped every pre-2026 neutral-site spread.
- `strategy_replay` dropped any game whose close sat 10+ points from our model, DraftKings included, and had its own bad-open rule.
- `edge_portfolio` repeated both.
- `model_edge` dropped DraftKings openers 5+ points off the close.
- `march_data` re-derived neutral tournament signs from ESPN summaries.

Since the 2026-12-20 history backfill, every season from 2015 on carries the game log's `line_flag` (quant/data/linecheck.py, lab/findings/2026-12-19-line-hygiene.md). Old consensus closes pinned to the wrong team are re-signed from the moneyline and flagged. Do the lab's results change when every study reads that one flag instead?

**Data:** game logs 2015–2027 from `store` on 2026-12-21 (2027 through 2026-12-20).

| | Games |
|---|---|
| Flagged pre-2026 closes | 737 |
| Flagged DraftKings openers, 2026 and 2027 | 161 |
| `games/2016.unchecked` | 1 |

## What changed in the code

**New `lab/lines.py`.** It has `close_ok`, `open_ok`, `open_total_ok` and `clean`, read exactly like the warehouse's `v_box_scores` views.

**Every study now filters through it:**

- features
- spots
- rubric_grid
- strategy_replay, and through it shadow_replay, strategy_*, edge_portfolio and line_movement
- model_daily, model_review, model_residual, model_ratings_grid and model_edge
- march_data, which no longer fetches summaries

**A flagged line is blanked with its prices, and the game stays.** Its other lines still count, and totals are never dropped because of a bad spread. Before, `strategy_replay` dropped the whole game.

**Pre-2026 neutral-site closes that pass the checks are back in.** There are 4,853 of them across 2015–2023.

**`model_edge` gained back DraftKings openers 5–7 points from the close.** The flags cut at 7.

## Result

**The flags clear most of the flip problem.**

Share of 6+ point closes that fit the result far better with the sign flipped. About 10% is chance.

| | 2015 | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2026 | 2027 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| home/away | 10% | 10% | 11% | 10% | 11% | 9% | 11% | 9% | 10% | 10% | 8% |
| neutral, raw ESPN feed (#24) | 12% | 17% | 15% | 21% | 13% | 33% | 19% | 26% | 24% | 10% | 12% |
| neutral, as logged (re-signed) | 8% | 12% | 12% | 14% | 13% | 20% | 13% | 15% | 16% | 10% | 11% |
| neutral, flags pass | 8% | 11% | 9% | 12% | 12% | 19% | 14% | 13% | 14% | 10% | 11% |

**A small excess remains in 2020–2023 neutral games.** It is worst in 2020, with 26 games against about 14 by chance out of 136.

- Spot checks of the rest are real upsets: FDU over Purdue, Princeton over Arizona, Purdue over Gonzaga by 18, Colorado over Texas A&M by 28.
- With no stored moneyline, the log can't test those games further.
- Close-based studies on 2020–23 neutral spreads should treat them as slightly noisy. They are not contaminated the way they were.

**Shadow book replay, 2026–27 at DraftKings prices:**

| Candidate | Before | After |
|---|---|---|
| edge-spread-open | 635, 57.0%, +8.2%, CLV +1.06 | 630, 56.8%, +7.8%, CLV +1.00 |
| edge-total-open | 889, 55.0%, +4.8% | 902, 55.1%, +5.0% |
| model-under-open-3 | 814, 55.8%, +6.5% | 829, 55.7%, +6.4% |
| shade-agree-total-open | 588, 57.7%, +8.3% | 593, 57.7%, +8.3% |
| neutral-dog-open | 455, 55.8%, +6.3% | 449, 55.5%, +5.6% |
| dk-dog-10-open | 1,676, 53.6%, +2.2% | 1,699, 53.5%, +2.0% |

- **The edge-spread-open CLV interval** is [+0.88, +1.13], against [+0.92, +1.19] before.
- **Everything else in the replay** moved by 1 point of ROI or less: 9 of 32 rules are identical, and no rule changed sign.
- **The opener portfolio** went from 1,757–1,443 (54.9%, +4.5%, +145.2u) to 1,772–1,463 (54.8%, +4.3%, +138.9u).
- **The "before" column** is main at 90796c6 on the same data, so the change is the filter alone.

**Edge portfolio, walk-forward (#12):**

- **Survivors:** the same set, with each moving by a few tenths of a point.
- **Close-line spread rules:** they gain 10–15% more bets from the returned neutral games and win at the same rate. The seven mechanism families stay dead.
- **Portfolio:**
  - A (shadow candidates plus dk-dog-10) is 53.7%, +2.3%; it was 53.8%, +2.4%.
  - B is 54.6%, +4.1%; it was 54.7%, +4.2%.

**Not rerun:**

- **rubric_grid:** its holdout is DraftKings 2026–27, whose closes are never flagged. Only the explore seasons gain neutral games.
- **march:** the moneyline re-sign is the same rule `march_data` used. The difference is that re-signed closes are now left out as flagged.

Both can be rerun at the next update.

## Verdict

**Promoted (plumbing).** Every lab study reads `line_flag` through `lab/lines.py`, and `quant/betting/shadow_replay.json` was republished on it.

No edge depended on the old filters. The candidates' evidence for going live is unchanged, apart from neutral-dog-open, which lost 0.7 points of ROI.

The old `strategy_replay` rule dropped DraftKings games where the model and the close disagreed by 10+ points. It is gone and made no difference.

**Hand-off:** none. Closes #24.
