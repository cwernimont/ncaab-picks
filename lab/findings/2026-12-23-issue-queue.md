# Four studies from the issue queue
Pre-registered in `lab/IDEAS.md`, each run as written (`python -m lab.studies.issue_queue pace | threes | close | spots`). One session ran eight studies, four here and four on the NBA desk.
**None of the four here passes.**

**Data:** games to 2026-12-22. Old closes are ESPN's consensus at -110, 2026-2027 is DraftKings at real prices. Flagged lines and other sites' model numbers are left out. Ranges are 95%,
whole days resampled.

| Question | Explore | Holdout | Verdict |
|---|---|---|---|
| Under when a fast team meets a slow one (#74) | 49.9% of 2,762, return -4.7% [-8.3%, -1.1%] | closed | dead |
| Underdogs of 10+ that live on threes (#75) | 52.7% of 2,369, +0.6% [-3.4%, +4.5%]; the other big underdogs 51.4% of 4,921 | closed | dead |
| The luck totals at the closing line (#76) | check only | 47.6% of 286, -9.5% [-20.9%, +1.7%] | dead |
| A higher bar for the card's later spots (#77) | +1.65% a bet more than the live card [+0.07%, +3.19%] | -0.31% [-2.96%, +2.14%] | fails, the card stays |

- **Pace (#74).** Games with a gap of 5+ possessions do finish lower against their line than others (+0.2 points against +1.1), so the slow team may drag the pace a little. It is nowhere near enough to
  bet: every under loses at these closes, this one included.
- **Threes (#75).** The gap to the other underdogs is +1.3 points of win rate [-1.2, +3.8]. The right direction, as expected, and too small to pay.
- **Luck totals (#76).** By the close the edge is gone: 50.5% in 2026 and 41.3% in 2027. **Take the opener or pass.** The 54.3% of 1,326 old closes that prompted this test included 232 bets against
  other sites' projections, which won 58.2%. Against real closing lines it is 53.9% of 1,070 (p 0.16), so there was no lead (`2026-12-23-site-lines.md`).
- **The card (#77).** Of ten higher bars, the best on 2026 asked spots two and three for a gap 2 points above the rule's own. In 2027 it bet 62 times instead of 89 for slightly less a bet.
  More than three bets qualified on 45 days of 2026 and 21 of 2027. First come, first served is as good as anything we can name.

**Verdict:** all four dead. No setting, rule or card change.
