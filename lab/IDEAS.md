# Ideas backlog

Hypotheses waiting for data. Add new ones at the bottom; move each to `findings/`
when it's been studied. Each needs a reason the market might misprice it.

| Idea | Why the market might miss it | Market | Status |
|---|---|---|---|
| Tempo mismatch → under | Lines use average pace; the slow team may control tempo | total | study written (`tempo_mismatch_totals`) |
| Line moved toward the model → bet it | Sharp money agreeing with us is confirmation | both | studied: `findings/2026-12-18-betting-strategy.md` (2027 +7.4%, n=115; keep watching) |
| Line moved against the model → skip | Likely injury/news we don't have | both | studied: same file (−5.1% / −12.3%; ~75% of close picks; bet early instead) |
| Early season (Nov–Dec) vs conference play | Preseason priors in ratings vs market adjusting faster | both | needs a full season |
| Rest / back-to-backs / long road trips | Ratings ignore fatigue and travel | spread | needs rest data (Data hand-off) |
| After a big upset win / blowout loss | Public overreacts to the last result | spread | needs data |
| 3-point reliance for underdogs | High 3PA rate = high variance; helps dogs cover big numbers | spread | needs data |
| Defense-first weighting (55/45) | Defense may travel better (neutral sites, March) | spread | test via Rubric weights |
| Free-throw rate vs foul-prone defense | Late-game fouling inflates totals | total | needs data |
| Conference tournaments and March rounds | Round-specific ATS tendencies (see the March issue) | both | see #6 study below |
| Mid-major totals | Books may set less-watched games less precisely | total | needs data |
| Schedule spots: rest edge, back-to-back, 3-in-5, layoffs, road trips, homestands | Ratings average over the season; fatigue, rust and travel are game-specific | spread, total | `lab/studies/situations.py` |
| Letdown / bounce-back: after upset wins, blowouts, OT, blown leads, comebacks, technicals | Public and books overweight the last result | spread | `situations.py` |
| Last-game shooting luck (3P and FT makes vs norm) | Margins driven by luck move power ratings and lines | spread, total | `situations.py` |
| Lookahead / sandwich games (strong opponent next) | Teams overlook weak opponents; ratings don't know the schedule | spread | `situations.py` |
| Revenge and rematches (2nd/3rd meeting) | Market anchors on the first meeting | spread, total | `situations.py` |
| Pairs of spots on the same team (e.g. ATS skid AND a dog) | Fatigue/overreaction may only bite in combination | spread | `situations.py --pairs` |
| Line shapes: big favs, home dogs, key numbers, neutral favs, extreme totals | Public money on favorites and overs; books shade, not fix | spread, total | `lab/studies/market_behavior.py` |
| Open-to-close moves overshoot; moves toward the dog; juice shading | Books move on money, not only information | spread, total | `market_behavior.py` (DraftKings seasons only) |

| Outlier hunt: every box-score oddity as a rule (`lab/scan.py`) | Books price ratings, injuries and money; nobody prices technical fouls, collapse habits, paint-vs-blocks matchups or vig skew. If any oddity carries information the line lacks, a blind scan finds it; placebos say how often noise looks the same | both | studied: `findings/2026-12-18-outlier-hunt.md` |
| Opponent FT% / 3P% luck (`luck_pts_d`) | Points a defense "earned" from opponents missing free throws are luck; records and power ratings soak it up, the line may too | both | in the outlier hunt |
| Collapse index (largest lead minus final margin) | Teams that build leads and give them back look worse in margin than in control of games; or they're soft late | spread | in the outlier hunt |
| Paint share x opponent block rate | Paint-heavy offense into a shot-blocking defense; ratings average both away | both | in the outlier hunt |
| Vig skew (price shading at the close) | Books shade the price toward where sharp money is before they move the number | both | in the outlier hunt (2026+ only) |
| Revenge / rematch (`prev_margin`, `prev_cover`) | Public remembers the first meeting's score; the line may overreact to it | spread | in the outlier hunt |
| Wild weights: random heavy-weight blends of top features | Owner's ask: find combinations nobody else would try; graded out of sample to see how fast luck fades | both | in the outlier hunt |

### NCAA tournament (#6)

Test 2022 and 2023 first, reserve 2026 as holdout. The 2024 and 2025
summaries lack consistent lines. Neutral floors may depress first-round
scoring. Short turnaround may amplify overreaction to round-of-64 games
in round-of-32 spreads. Test whether the market underprices remaining
favorites in the Elite Eight (seeds 2 through 4), semifinals and final.
Use seeds for retrospective grouping only.
