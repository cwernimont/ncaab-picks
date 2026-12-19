# Line hygiene: why old neutral-site spreads flip, and one flag for bad lines (issue #24)

**Hypothesis:** the pre-2026 neutral-site sign flips (12-33% of 6+ point consensus closes fit the
result far better flipped, vs ~10% elsewhere) come from our parser reading ESPN's home/away
order wrongly, and a flipped first quote could give the live desk a phantom edge.

**Data:** ESPN `summary?event=<id>` refetched for every pre-2026 neutral-site game with a line
(5,613), a 10% sample of home/away games 2015-23 (4,158), and every 2026-27 game with a line
(6,733). Game log 2015-2027. Refetch script: the `pickcenter` of each summary, kept in
`lab/out/pickcenter/` (gitignored).

**Result.**

1. **Not a parser bug: the feed itself is wrong.** Our logged close equals the feed's `spread` in
   every refetched game. In the flipped games ESPN's consensus record is internally consistent:
   `spread`, `details` ("CAL -19") and `homeTeamOdds.favorite` all name the same (wrong) team,
   so neither `details` nor `favorite` can fix the sign. What gives it away is the same record's
   **moneyline**, which (from 2018 on) still names the real favourite, and the other providers
   in the same `pickcenter` (TeamRankings, numberFire), which usually disagree with consensus.
   Example: Cal v Duke, 2019-11-21, neutral: consensus "CAL -19", moneyline Cal +1242 / Duke
   -3529, TeamRankings "DUKE -18.5"; Duke won by 35. It happens almost only at neutral sites
   (580 of the 595 flagged games; home/away games were sampled at 10% here, the backfill checks all), where ESPN's home/away label is arbitrary, consistent with
   the consensus source pinning its number by its own home/away order. Home/away games: the
   other providers disagree with consensus in 3 of ~2,000 sampled.
2. **DraftKings openers have the same failure, closes don't.** 64 of 5,372 DK opening spreads
   (2026-27) contradict DK's own opening moneyline; 54 of them are also what the betting desk's
   bad-open rule catches. DK closing spreads contradict the closing moneyline in **0 of 5,435**.
3. **The flag** (`quant/data/linecheck.py`, column `line_flag` in the game log and box_scores,
   `close_ok`/`open_ok` in `v_box_scores`, `line_ok` in `v_games`):

   | Code | Rule | Flagged |
   |---|---|---|
   | close_side | close favours the same book's moneyline underdog, or (no moneyline) most other providers' underdog; spreads 2+ | 595 (2015-23) |
   | close_model | non-DK **neutral-site** close 10+ from our pre-game ratings projection, both teams rated (strategy_replay's SUSPECT_GAP), judged after re-signing | 70 |
   | open_side | DK opener contradicts DK's opening moneyline | 64 |
   | open_flip | open moved 7+ to the close, or mirrors it through 3+ | 79 |
   | open_total | open total 8+ from the close | 71 |

   `close_side` games behave like flipped lines: the line misses the margin by 15.3 points on
   average, our model by 9.2; our model's favourite is the flipped favourite in 460 of 564; the
   flipped favourite won 417 of 595. Clean non-DK closes: line 8.67, model 8.89.

   The model check first flagged 522 games (1.2%, line miss 16.1 vs model 10.7, the betting
   study's "1% wrong" lines). Once the `close_side` spreads are re-signed (point 6) most of those
   are fixed, and what remains splits by venue: at home/away sites the line beats the model even
   at 10+ point gaps (170 games, line 9.5 vs model 12.6), so flagging them would only throw away
   the model's worst calls; at neutral sites the line is still the worse one (line 15.3 vs model
   10.1, 70 games): flips no feed check can see. So the model check is neutral-site only.
4. **What's left.** Share of 6+ point closes that fit far better flipped:

   | | 2015 | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2026 | 2027 |
   |---|---|---|---|---|---|---|---|---|---|---|---|
   | home/away | 10% | 10% | 11% | 10% | 11% | 9% | 11% | 9% | 10% | 10% | 8% |
   | neutral, as ESPN sent | 12% | 17% | 15% | 21% | 13% | 33% | 19% | 26% | 24% | 10% | 12% |
   | neutral, as logged (re-signed) | 8% | 12% | 11% | 14% | 13% | 20% | 13% | 15% | 16% | 10% | 12% |
   | neutral, `close_ok` only | 8% | 11% | 9% | 12% | 12% | 19% | 14% | 13% | 14% | 10% | 12% |

   Most of the excess is gone; 2020-23 neutral closes still run a few points high (some flips
   have every provider and the moneyline wrong together, which no feed check can see).
5. **Live guard.** In snapshots, a quote whose spread contradicts the same book's moneyline is
   never stored (its spread is blanked, the total kept, `lines.rejected` notes it); the same for
   the opener. Without a moneyline, a quote that mirrors an earlier quote or the opener is
   settled by our projection, which can blank the first observation after the fact. Regression
   test: `tests/test_lines.py`.

6. **Re-signing.** For the older books the log stores a `close_side` spread re-signed from the
   feed (R&D's March study reached the same fix independently: `lab/studies/march_data.py`).
   Re-signed from the moneyline (475 games) they miss the margin by 9.1 points (15.0 as sent)
   and 21% of 6+ point ones still fit far better flipped; re-signed from the other providers
   when there's no moneyline (120 games, 2015-17), 8.5 points and 10%. Clean consensus closes
   miss by 8.67. Usable as a best guess, not as clean: the flag stays on them.

**Verdict:** promoted (data hygiene). Numbers are kept as sent except the re-signed `close_side`
closes (older books only); consumers filter on the flag.

**For the lab (not done here):** studies still filter with `spots.spread_ok` (drops every pre-2026
neutral game) and `strategy_replay.suspect/bad_open`. They can switch to `line_flag`
(`close_ok`/`open_ok`), which keeps ~85% of those neutral games (or use them as logged: the
re-signed row of the table is
nearly as clean); for 2020-23 neutral spreads keep
some caution (row 4). `close_side` lines are re-signed (our model agrees with the flip 82% of the
time), but they stay flagged: drop them for clean work, keep them where a best guess will do.

**Hand-off:** issue #24. Seasons before 2027 get the flag once `python -m quant history --seasons
2015-2026` runs (Actions → history), which refetches every game's lines (~3.5 min a season, ~40 min in all).
