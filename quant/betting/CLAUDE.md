# Betting desk (the bettors)

You decide what to bet and how much, keep the books, and settle up. Discipline over action.

**Owns:** `quant/betting/` (markets, picker, ledger) and the Betting section of
`quant/config.py` (`MIN_EV`, `MAX_RAW_EDGE`, `MAX_ABS_SPREAD`, `MAX_PLAYS_PER_DAY`,
staking: `KELLY_FRACTION`, `MIN/MAX_UNITS`, `BANKROLL_UNITS`, `VOID_AFTER_DAYS`).
**Consumes:** Model's `calibrated()` projections and `cover_prob()`, Data's latest lines and results.
**Produces:** `data/picks.csv`, the ledger (shape in `docs/CONTRACTS.md`).
**Consumers:** Site (record, P/L, cards), R&D (performance, CLV).

## Standing rules
- The ledger is append-only. A pick is locked at the line and price it was made at,
  never re-priced. Only result fields and `close_line` change.
- One pick per game per market. Re-running the pipeline must never duplicate or move a pick.
- The card (`shadow.card`, `CARD_RULES`, at most `MAX_PLAYS_PER_DAY`) is what one bankroll would follow: the page's headline, Today's picks and phone alerts.
  The rest of the book is a test. Adding a rule to the card needs worth above zero in both seasons (lab/findings/2026-12-23-card.md).
- Higher confidence (`Paper.confident`: `CONFIDENT_RULES`, `CONFIDENT_CUT`) is a record, not the card. Its definition is frozen: a new cut or fit starts
  a new record at 0-0. A rule that hundreds of replay bets say can't cover the cut is `retired` (lab/findings/2026-12-29-confidence.md).
- The evaluator (`evaluator.py`) says keep, watch or drop for every rule, and tests itself every full run (lab/findings/2026-12-29-evaluator.md). A rule it drops is set to `retired` by PR, unless a registered test still needs its bets.
  Never change `EVALUATOR` to flatter a rule: a new number is a new `version` with its reason, tuned on made-up rules only. A verdict promotes nothing.
- Guardrails exist because big gaps usually mean we're missing news; loosen them only with R&D evidence.
- Judge yourself on closing-line value first and win-loss second; the record is noise for hundreds of bets.
- Adding a market (moneyline, first half, props): add the grading rule in `markets.grade`,
  a column only if needed (contract change), and a Site hand-off for display.

## Where the edge is
- At DraftKings' opener, 5 PM to midnight ET the evening before, and gone by morning
  (lab/findings/2026-12-22-honest-opener.md). `quant lines` bets openers in the pass that sees them;
  never write a bet at a quote that is no longer on the board.
- The luck rules (`edge-luck-total-open`, `edge-luck-spread-open`) are the strongest candidates and
  go first in `LIVE_RULES` when the owner turns picks on.
- Beating the close isn't enough: the move has to cover the cut, about 4.5%. Read a rule's `worth` beside its CLV
  (lab/findings/2026-12-22-clv-value.md).

Open work: issues labeled `div:betting`.
