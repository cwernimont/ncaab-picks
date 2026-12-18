# Defense-first rubric against the spread

> Follow-up: [2026-12-19-rubric-walkforward.md](2026-12-19-rubric-walkforward.md) grades this preset on 11 seasons (50.0% / 50.9%) and sweeps 873 weightings walk-forward.

The existing defense-first preset tests whether giving defense 55% and offense
45% identifies stronger teams than the power ranking suggests. The comparison
uses the current in-house power rank, since the project no longer uses Torvik.

Run the command in docs/CONTRACTS.md with the exported Defense first preset.
On the 2027 log through December 17 (store fbc47a1), the study rebuilds each
day's profiles from earlier games and the preseason prior. It takes the rubric's
higher-ranked team when the rankings disagree. Ties, missing scores and games
without a closing spread are excluded. The final 30% of distinct game dates,
starting December 3, are held out.

| Sample | W-L-P at close | Cover rate | Mean opening CLV |
| --- | --- | --- | --- |
| Explore | 120-106-0 | 53.1% | -0.15 points |
| Holdout | 46-39-0 | 54.1% | -0.38 points |

The holdout has only 85 games and opening lines moved against the selection
on average. This is insufficient evidence to change picks. CLV describes
opening-to-closing movement only. Morning ratings may post after the opener.
Repeated changes to the weights require a new holdout.
