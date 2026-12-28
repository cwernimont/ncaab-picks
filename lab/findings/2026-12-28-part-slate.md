# Does a half-posted slate make bets the full slate wouldn't?

**Question:** a rule reads our number after it is scaled to the day's lines. The replay scales to the whole slate. Live, openers trickle in and the scale moves with each one, so a game can cross a rule's
gap late, or on a scale the full slate wouldn't have had. A check of the live code (#106), not a search for a bet.

**Data:** `python -m lab.studies.part_slate`. 2026 and 2027 through 2026-12-27, evening information, DraftKings' opener. The real posting order isn't saved, so openers arrive in random order, 5 draws.
*While up* fires if any scale from first sight to the end of the slate would, the most the live code could bet. Pre-registered in `lab/IDEAS.md`.

**Result: the card's two luck rules together, expected return after the cut**

| How our number is scaled | Bets | All of them | Extra: bets the whole slate wouldn't make | Shared with the whole slate |
|---|---|---|---|---|
| Whole slate (the replay) | 612 | +5.0% [+4.0%, +5.8%] | | |
| Openers up at first sight | 611 | +4.8% [+3.9%, +5.6%] | 14%, +2.1% [+0.8%, +3.7%] | +5.2% |
| **While up (live is at most this)** | 764 | **+4.5% [+3.6%, +5.2%]** | **20%, +2.3% [+1.0%, +3.6%]** | +5.0% |
| Last slate's scale | 688 | +4.3% [+3.5%, +5.2%] | 28%, +1.9% [+0.6%, +3.0%] | +5.3% |

- **Leave it.** A fifth of the bets are extra, double what was expected, but they still pay. The bar needed them to lose over their whole range.
- **Always using the last slate's scale would be worse**, not cleaner: more extra bets, and it misses 19% of the whole slate's, which were worth +3.5%.
- **About a fifth of the card's bets can come after the price was first seen** (20%), up to 45 minutes later. That is how the rule works, not a slow desk, and it counts against the alert goal in #44.
- The other candidate rules' extra bets under *while up*: `edge-total-open` +1.0% [+0.0%, +2.1%], `model-under-open-3` -0.8% [-2.3%, +0.9%], `edge-spread-open` -1.3% [-2.6%, -0.1%],
  `shade-agree-total-open` -2.8% [-4.4%, -1.2%]. The bar was set on the card's rules, so nothing changes. For the last one, the last slate's scale adds worse bets still (-3.6%).

**What to doubt:** random order isn't the real order, and *while up* assumes no price moved while it stood. Expected return is read from where the line went, not from results. `edge-luck-spread-open` alone is 145 bets.

**Verdict:** the live code stays as it is. Expect the card to earn about half a point a bet less than the replay for this reason alone, which matters when #92 and #78 are read.
