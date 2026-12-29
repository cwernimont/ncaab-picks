# Is the evaluator right?
**Hypothesis:** one plain test can say which rules are worth keeping, and be right often enough to act on. `quant/betting/evaluator.py`, tests in `lab/studies/evaluator.py`, registered in `lab/IDEAS.md` before each run.
**Data:** made-up rules; 2,000 random rules judged on 2025-26 and followed in 2026-27; every opener bet of both seasons.

**How it judges.** Every rule starts out assumed to be no better than an idea picked at random, which loses about 4.5% a bet. Its bets, read against the closing line, have to prove otherwise. **Keep** = at least 95% likely to
return more than zero after the cut. **Drop** = at most 5% likely, and its own bets average clearly below zero. **Watch** = anything else. Rules that bet in the last hour have no line move left to read, so wins and losses judge them.

**Result (version 3)**
1. **Made-up rules, read every 20 bets for 400: passes.** A worthless rule (-4.5%) is ever called keep 0.0% of the time, a break-even one 1.0%. A good one (+3%) is ever dropped 0.0%, and called keep 100%, typically after 140
   bets. For rules that bet late: never wrongly kept, a good one dropped 1.0% of the time, but **never kept either**: 400 results can't show a 3% edge, so they stay on watch.
2. **Random real rules.** 1,949 of 2,000 dropped, and they lost 4.7% a bet the next season. 51 stayed on watch: expected -0.9%, then really -1.5%. **None was called keep**, so this test has no answer about keeps, as registered.
3. **Does beating the close go with profit? Yes, in both markets.** Spreads: 83% of each expected dollar shows up [60%, 106%]. Totals: 127% [107%, 148%]. The range is above zero in each.
4. **Our own rules, shown only** (some were found on these seasons): 1 keep (+1.7% a bet on 113 the next season), 5 on watch (+0.4% on 990), 22 dropped (-2.4% on 5,094). That is version 1, which was too quick to drop the rules that bet the close.

**Today's verdicts.** **Keep:** the opener total with luck taken out (98% likely to pay), and so the card and the higher-confidence bets. All three rest on past seasons: 1 live bet and 0. **Watch:** 23. **Drop:** 12, all of which had already stopped betting. **Too early:** 2.

**What went wrong on the way, before anything was live.** Version 1 dropped 100% of the *good* made-up rules that bet the close, on its starting assumption alone. Version 2 fixed that. Its first run on the real book then showed one live
loss outweighing 199 past bets, and rules that bet minutes before tip judged on a line move they can't get. Version 3 fixed both. No threshold was loosened to keep a rule: a rule moved from drop to watch gains nothing.

**How it is kept up**
- **Every full run** (hourly, 10:07 AM to 11:07 PM ET in season) re-judges every rule and repeats test 1. A change of verdict is a dated row in `data/evaluator_log.csv`, with its version.
- **What happened next** is followed from 2026-12-29, for dropped rules too: what they would have bet goes to `data/evaluator_control.csv` and is never shown as a pick.
- **An issue opens by itself** if made-up rules are misjudged more than 5% of the time, kept rules clearly lose, dropped rules clearly pay, or dropped ones beat kept ones.
- **Tests 2 to 4** are repeated on new games through the standing issue #155, monthly from 2027-02-01. A new threshold is a new version, with its reason, tuned on made-up rules only.

**What it can't say.** Whether a keep holds up on new games: no random rule ever earned one, so only live bets will tell. It also trusts the closing line; test 3 says that is fair here, on two seasons.
**A correction, found by the bug sweep.** The 269 on-time bets behind the "144-125, +5.7 units" in `2026-12-29-confidence.md` are really 143-126, +3.9 units: 12 were graded on the wrong team's score.
**Verdict:** promoted as the desk's judge. It places no bet and promotes no rule; the promotion bar stays the owner's.
