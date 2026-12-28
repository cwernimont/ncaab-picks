# Some old closing lines were never betting lines
For some games before 2024 ESPN kept no market line, only numberFire's or TeamRankings' own projection. Our game log saves it as the close (`book` says whose it is), and most studies
graded bets against it. Nobody could have bet those numbers. Issue #88, found because study #76's first check came out 1,070 bets instead of 1,326.

**How many:** 5,039 of 41,580 college closes from 2015 to 2023, 3,395 of them in 2019. From 2026 on every line is DraftKings', so **no opener rule, no card number and no live bet is affected.**
The model's own tests already left these lines out.

**Fixed in one place:** `lab/lines.py` (`market`), which every study reads its lines through, and `close_ok` in the warehouse. The game log keeps the numbers. The NBA desk has the same fix.

**What changed in the published replay** (`quant/betting/shadow_replay.json`, closing-line rules, every season; a few 2027 bets are new since 2026-12-22):

| Rule | Before | Now |
|---|---|---|
| nec-road-under | 57.0% of 624, +8.8% | 56.0% of 515, +6.8% |
| nec-home-under | 54.5% of 476, +4.0% | 54.3% of 386, +3.7% |
| maac-conf-under | 55.1% of 824, +5.3% | 54.9% of 729, +4.8% |
| maac-road-under | 54.0% of 1,120, +3.1% | 53.9% of 1,009, +2.9% |
| maac-home-under | 54.7% of 1,003, +4.4% | 54.9% of 884, +4.8% |
| summit-home-over | 56.3% of 766, +7.4% | 56.9% of 662, +8.6% |
| bigsouth-home-over | 54.6% of 795, +4.2% | 55.2% of 655, +5.4% |
| home-dog-12 | 55.4% of 850, +5.7% | 56.1% of 762, +7.2% |
| ivy-road-away | 54.1% of 865, +3.3% | 54.8% of 778, +4.7% |
| conf-totals-dk | 53.4% of 11,511, +2.0% | 53.7% of 9,851, +2.5% |
| ats-skid-dog | 52.8% of 2,281, +0.8% | 52.8% of 2,037, +0.7% |
| rubric-no-shoot-disagree | 51.6% of 11,088, -1.4% | 51.8% of 9,860, -1.0% |

- **No rule changes status.** The three that history blocks are still blocked: `ats-skid-dog`, `nec-home-under`, `rubric-no-shoot-disagree`.
- The opener rules that need no model still all lose at old closes (`2026-12-22-clv-value.md`, part 3): `dk-dog-10-open` 51.7% of 7,957, `neutral-dog-open` 50.5% of 1,090.
- The model's totals at old closes were the one lead that rested on these lines, and it is gone (`2026-12-23-issue-queue.md`).

- `quant/model/memory.py` (the market-memory paper rules) still reads these lines as closes. They only helped choose its settings from 2015-2023, and its fit is frozen for the
  forward test, so it is left alone. Anyone refitting it should drop them. *Checked 2026-12-28: without them the study picks a 40-day half-life for spreads, not 20, and still passes.*

**Verdict:** promoted (plumbing).
