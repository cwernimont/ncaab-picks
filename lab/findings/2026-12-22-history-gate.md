# 2026-12-22 · How much should past seasons count when a rule is judged?

**Question (owner):** do paper-traded rules account for our historical data highly enough?

**Before this change:** no. The college replay stopped at 2026-27 even for rules that bet the
close, whose lines go back to 2015, and the promotion bar read forward bets only.

**Data:** `python -m lab.studies.shadow_replay` (closing-line rules on 2015-2023 consensus closes at
-110, totals from 2018, plus 2026-27 DraftKings; flagged lines blanked) and
`python -m lab.studies.promotion_bar` (simulation). No NBA evidence is used here.

## 1. Closing-line rules, every season

| Rule | Found on | Before 2026 | 2026-27 | All seasons |
|---|---|---|---|---|
| NEC road under | 2015-23 | 456 bets, +29.3u | 168 bets, +14.8% | 57.0%, +8.8% (624) |
| Summit home over | 2015-23 | 631, +51.8u | 135, +3.4% | 56.3%, +7.4% (766) |
| Home dog 12+ | 2015-23 | 740, +35.8u | 110, +10.8% | 55.4%, +5.7% (850) |
| MAAC conference under | 2015-23 | 672, +9.8u | 152, +21.9% | 55.1%, +5.3% (824) |
| MAAC home under | 2015-23 | 804, +1.9u | 199, +20.9% | 54.7%, +4.4% (1,003) |
| Big South home over | 2015-23 | 657, +10.5u | 138, +16.2% | 54.6%, +4.2% (795) |
| MAAC road under | 2015-23 | 878, +18.7u | 242, +6.6% | 54.0%, +3.1% (1,120) |
| ATS skid dog | 2015-22 | 1,970, +16.2u | 311, +0.4% | 52.8%, +0.8% (2,281) |
| No-eFG rubric disagreement | 2015-23 | 9,444, −170.8u | 1,644, +0.8% | 51.6%, **−1.4%** (11,088) |

- 2026-27 flatters the conference rules. MAAC home made 1.9 units on 804 bets before 2026.
- **Over the whole history one rule fails:** the rubric disagreement rule.
- **This is a weak filter, by construction.** Most of these rules were picked because they won in
  2015-23, so being profitable with those seasons included proves little. It can only block.
- **So the seasons after a rule was found must be profitable too.** That blocks two more: ATS skid
  dog (−2.9% on 620 bets, 2023 and 2026-27) and NEC home under (−0.9% on 110 bets, 2026-27). The second is
  a hair below zero on a small sample; it unblocks itself if its next bets win and the replay is republished.
- These records are for each rule as written. The walk-forward tables in
  `2026-12-19-edge-portfolio.md` re-chose the side each year, so their "all test units" records
  (MAAC home 448-399, Big South home 337-302) are for a different bet and must not be read as these rules'.

## 2. How big should the forward bar be?

The bar is read after every slate, so a rule passes the first time it is over the line. 20,000
simulated rules, up to 800 bets at -110. Cells: ROI bar alone / ROI and CLV bars together.

| True rule | 60 CLV, 200 ROI (now) | 120 CLV, 400 ROI |
|---|---|---|
| Coin flip, no CLV | 47% / 4% | 30% / 2% |
| Coin flip, small CLV (0.1 SD) | 47% / 33% | 30% / 24% |
| Break-even, small CLV | 83% / 69% | 74% / 63% |
| 55% winner | 98% / 98% | 98% / 98% |

- Doubling the counts cuts false passes by about a third and costs a real 55% rule nothing but time.
- The ROI bar is loose on its own: nearly half of coin flips clear it at some point. That matters
  most for closing-line rules, which have no CLV check.

## Verdict

- **Implemented** (`shadow.history`, `SHADOW_HISTORY_SEASONS`, `SHADOW_PROMOTE_SHORT`): 3+ replay
  seasons must be profitable together, and since the rule was found, or it can't be promoted; fewer means 120 CLV and 400 ROI bets.
- Every opener rule, so every current candidate, has a short history and faces the higher bar.
- The since-found check was the owner's call (2026-12-22), made after seeing which rules it blocks.
- **Not done:** tightening the ROI bar for closing-line rules, which would make the bar more honest.

**Later (2026-12-23):** the records before 2026 include other sites' projections as closes. `2026-12-23-site-lines.md` has them rebuilt; the same three rules are blocked.
