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


### NCAA tournament (#6)

Test 2022 and 2023 first, reserve 2026 as holdout. The 2024 and 2025
summaries lack consistent lines. Neutral floors may depress first-round
scoring. Short turnaround may amplify overreaction to round-of-64 games
in round-of-32 spreads. Test whether the market underprices remaining
favorites in the Elite Eight (seeds 2 through 4), semifinals and final.
Use seeds for retrospective grouping only.
