# Where can we get the book's side of the market?
**Question:** the owner wants us to see what the books see and to bet against the public (2026-12-29). Which sources can we really have for college and the NBA, at what price, and are we allowed to use them?

**Data:** web searches on 2026-12-29, then the MGM file's own page and Polymarket US's documentation, read once the owner allowed those sites. The other sites are blocked here, so their prices and terms come from search extracts. Read the page itself before relying on a row marked *check*.

**What nobody sells:** a book's own customer-level bets, its limits, or who its sharp customers are. Everything below is a stand-in: percentages a book or data seller chooses to publish, or prices from places where sharper money trades.

| Source | What it shows | Covers | History | Cost | May we use it? |
|---|---|---|---|---|---|
| [Playbook API](https://docs.playbook-api.com/betting-splits-history-45451466e0) | % of bets and % of money, final pregame; bet counts and dollars on two exchanges | college; NBA option in its docs | games from late 2025 on | $39.99 a month | sold for this; full terms and which books *check* |
| [MGM file on Kaggle](https://www.kaggle.com/datasets/caseydurfee/mgm-grand-nba-betting-data) | % of bets and % of money, closing lines and prices (BetMGM) | NBA only, 6,081 games | October 2021 to 2026-02-12 | free, no account | **yes for our own tests:** CC BY-SA 4.0. Its author collected it from Yahoo's pages, so we never republish it |
| [Polymarket US](https://docs.polymarket.us/api-reference/introduction) | prices, order book, price history; trades need an account | sports markets | price history | free, no key | **no:** its [site terms](https://www.polymarketexchange.com/files/legal/Website%20Terms%20of%20Use%20(2026.05.27).pdf) allow personal, non-commercial use and bar using its prices to develop your own content |
| [The Odds API](https://the-odds-api.com/historical-odds-data/) | many books' prices (Pinnacle *check*). No bet percentages | NBA; college *check* | June 2020 on, paid plans | free: 500 credits a month, no history. Paid from about $30; its pages disagree | sold for this; needs a key |
| [SportsDataIO](https://sportsdata.io/help/historical-data-integration-guide) | % of bets and money, odds archive | both | through their sales team | no public price | by contract |
| [Kalshi](https://docs.kalshi.com/getting_started/historical_data) | prices and trades | NBA sides, spreads and totals; college sides | archive | free, no key | **no:** its [developer agreement](https://assets.kalshi.com/Kalshi-Developer-Agreement.pdf) forbids storing the data except for your own trading there |
| [DraftKings splits page](https://dknetwork.draftkings.com/draftkings-sportsbook-betting-splits/) | DraftKings' own % of bets and % of money | today's games | none | free to read | **no:** its [terms](https://dknetwork.draftkings.com/terms-of-use/) forbid automated collection |
| [Pinnacle](https://github.com/pinnacleapi/pinnacleapi-documentation) | the sharpest book's prices | both | none | closed to the public since July 2025 | by application; they name handicapping projects |

ESPN's own feed, which we already use, carries DraftKings' prices but no percentages of bets or money (checked in both sports on 2026-12-28's games).

**What others found**
- An older study of 3,625 NBA games, 2004-05 to 2006-07, found betting against the popular side didn't clear -110 (search extract).
- [Karl Whelan, October 2026](https://finemarginskarlwhelan.substack.com/p/does-shading-the-public-on-point): books do shade against strong favorites in 24,672 college and 22,118 NBA games, but by less than the cut. The strongest NBA favorites covered 48.9%; fading them needs 52.4%.
- Big winning records for "money against tickets" come from sites selling splits. We found none tested on games picked in advance.

**Verdict:** the MGM file is free, licensed and big enough to test, NBA only. Tested the same day (NBA #77, #79): the percentages find no NBA bet that pays at the close, so no feed is worth buying for that. College has no free past record (NCAAB #135).
**Hand-off:** NBA #77, NCAAB #135.
