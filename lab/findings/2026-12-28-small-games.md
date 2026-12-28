# Are line moves in small games worth more than in big ones?
**Hypothesis (#102):** with no power-conference team in a game, fewer casual bettors are in it, so a line move is more likely to be real information ([Krieger and Fodor 2013](https://ideas.repec.org/a/eee/jebusi/v68y2013icp70-82.html)). Then beating the close would be worth more in small games than in big ones.

**Data:** `python -m lab.studies.small_games`, DraftKings opens and closes, explore 2026. The 2027 holdout stayed closed. Pre-registered in `lab/IDEAS.md`. Ranges are 95%, whole days resampled.

**Result:** how much more often the side a line moved toward won than the close's odds said.

| 2026 | Small games | Big games | Small minus big |
|---|---|---|---|
| Spreads | -1.4% [-3.7%, +0.8%] (2,219) | +0.6% [-2.3%, +3.8%] (893) | -1.9% [-5.9%, +2.0%] |
| Totals | +1.4% [-0.8%, +3.5%] (2,819) | +0.5% [-2.5%, +3.5%] (1,079) | +0.9% [-2.6%, +4.4%] |

- Neither market shows small games worth more. Spreads lean the other way.
- Following a move at the close lost in all four groups, from -1.9% to -7.2%.
- One season can't rule out a gap under about 4 points. It gives no reason to weigh line value by who is playing.

**Verdict:** dead. Beating the close stays one yardstick for every game.
