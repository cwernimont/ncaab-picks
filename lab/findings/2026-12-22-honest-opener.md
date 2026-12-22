# The opener edge with only what was known when the opener posted

**Hypothesis:** every rule that wins does so at DraftKings' opener. The replay and the paper book
bet that opener with the *next morning's* ratings, team context and slate scale, at 10:07 AM ET.
If the edge came from that extra information, or if the opener was gone by then, it was never
bettable (issue #30).

**Data:** `python -m lab.studies.honest_opener`. 2026 and 2027 to 2026-12-21, 6,660 replay games,
DraftKings openers and prices, flagged lines blanked, model fit walk-forward. Opener lifetimes from
the `store` snapshots of 2026-12-21 and 22, the first two days recorded from the evening before.

**Result**

1. **The paper book's price was not there.** Of 234 opening numbers seen before the morning, 28%
   had moved within an hour. At 10:07 AM 30% still showed the opening number, and 5% (12)
   the opening number and price. 527 of the 886 paper bets so far were written that way.
2. **The edge does not need the extra information.** Same rules, evening-before information:

| Rule at the opener | Morning information | Evening information | CLV [95%], evening |
|---|---|---|---|
| **edge-luck-total-open** (#29) | 487 · 57.5% · +9.6% | **488 · 58.2% · +11.0%** | +2.19 [+1.97, +2.41] |
| **edge-luck-spread-open** (#29) | 121 · 64.5% · +22.6% | **120 · 62.5% · +18.9%** | +1.42 [+1.12, +1.71] |
| edge-total-open | 917 · 55.2% · +5.2% | 929 · 55.1% · +5.0% | +1.59 [+1.42, +1.75] |
| edge-spread-open | 636 · 56.6% · +7.4% | 643 · 56.3% · +6.8% | +0.96 [+0.83, +1.09] |
| shade-agree-total-open | 599 · 57.8% · +8.5% | 590 · 56.9% · +6.9% | +1.62 [+1.43, +1.81] |
| model-under-open-3 | 843 · 55.6% · +6.2% | 851 · 55.1% · +5.2% | +1.28 [+1.12, +1.45] |
| neutral-dog-open | 460 · 55.4% · +5.6% | the same (no model) | +0.31 [+0.17, +0.46] |
| dk-dog-10-open | 1,737 · 53.5% · +2.0% | the same (no model) | +0.19 [+0.11, +0.26] |
| Opener six, one bet per game and market | 54.8% · +4.4% | 54.5% · +3.9% (n=3,861) | +0.76 |

   The scale matters little: the last slate's scale gives the six +4.0%, no scale +4.3%.
3. **Waiting until morning loses.** The six at a line half-way to the close: 51.4%, -1.8% (n=3,624).
4. **The luck part is the edge.** The rules in #29 ask that 1.5+ points of the gap come from the
   3-point-luck, four-factor and totals terms. The cut was set before the first look. Under evening
   information every cut from 0.5 to 2.5 points wins in both seasons, in both markets (20 of 20
   season cells). Win-rate intervals at 1.5: totals [53.8%, 62.6%], spreads [53.8%, 71.2%]; break-even
   at -110 is 52.4%.
5. **A card a person can place** (at most 8 a day, one bet per game and market):

| Priority | 2026 | 2027 | Both | Bets a week |
|---|---|---|---|---|
| Two luck rules | 56.0% · +6.8% | 61.0% · +16.4% | 310-231 (57.3%) · **+9.3%** · max drawdown 19.9u | 23 |
| Luck rules, then the six | 54.7% · +4.1% | 55.8% · +6.3% | 614-503 (55.0%) · +4.7% | 47 |
| The six, edge rules first | 53.8% · +2.4% | 54.1% · +2.9% | 602-515 (53.9%) · +2.5% | 47 |

**What this does not show:** the luck mechanism was found on these same two seasons, so its size is
probably flattered. DraftKings takes smaller bets on openers, and nothing here measures how much.
Forward bets decide.

**Verdict:** the opener edge holds. Changed with this write-up:
- Opener bets are written by `quant lines` in the pass that first sees the quote, with the ratings
  already published, and only while number and price stand (`OPEN_POST_MINUTES`).
- `shadow.csv` gains `entry_at`. Rows written long after their quote stay in the ledger but no
  longer count toward promotion.
- `first` rules bet the 10:07 AM board again, as their replay does.
- The replay uses evening information for every open rule.
- `edge-luck-spread-open` and `edge-luck-total-open` join as candidates: walk-forward, both seasons
  positive at every cut, CLV interval above zero. That is the standard the edge rules met.

**Hand-off:** closes the asks in #29 and #30. When the forward bar is met, list the luck rules first
in `LIVE_RULES`.
