# Our own ratings from ESPN box scores (replacing Torvik)

**Hypothesis:** Torvik blocks GitHub's servers (403), so the service needs its own ratings.
Standard tempo-free adjusted efficiency, computed from ESPN box scores, should match Torvik
closely and predict games about as well as good public systems.

**Data:** every D1-vs-D1 game with a box score: 5,723 in 2025-26 (31.4 per team), 1,953 in
2026-27 through Dec 17. Study: `lab/studies/ratings_backtest.py`.

**Result:**

| Check | Number |
|---|---|
| 2026 final vs Torvik's 2026 final (364 teams) | AdjEM r = 0.996 (mean gap 1.9 pts/100), rank r = 0.994, tempo r = 0.997 |
| 2027 to date, no prior, vs Torvik's current numbers | AdjEM r = 0.979, tempo r = 0.998, conferences 365/365 |
| 2026 out of sample (weekly, from Nov 17, no prior) | margin MAE 9.67, total MAE 14.33, winner 70.1% (5,114 games) |
| 2027 out of sample, no prior | margin MAE 11.22, total MAE 15.55 (1,313 games) |
| 2027 out of sample, prior 5 games, 30% regression | margin MAE 9.76, total MAE 13.72 (1,315 games) |

Prior grid for 2027 (margin MAE): 1.5 games ≈ 10.04-10.07; 3 games 9.81-9.88; 5 games
9.73-9.85; 8 games 9.75-9.93. Regression 20% is best on margins, 30-45% on totals; differences
between 20% and 30% are under 0.05 points. Yardsticks: closing lines miss by ~8.5-9 points,
good public ratings by ~9-9.5. One validation against Torvik was run by hand from a cloud
session; the system never calls Torvik.

**Verdict:** promote. `PRIOR_GAMES = 5`, `PRIOR_REGRESS = 0.3`, `RECENCY = (40, 80, 0.6)`.

**Not yet tested:** blowout damping, recency curve variants, home-court size (`HCA_EFF`, shared
with the model), possession formula weight on free throws (0.475).

**Hand-off:** cwernimont/ncaab-picks#10
