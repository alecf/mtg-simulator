# Experiment 8: why did night 1 level off?

31 December 2026, rung 1. Running.

Night 1 (seed 51) was stopped after 551 minutes, by the rule in [5-recalibrated.md](5-recalibrated.md): round 2800 wins 50.6% ±1.4 against round 2100, which is 115 minutes
older, 51.5% ±1.4 against round 2200, and 50.0% ±1.4 against round 2500 (2,400 games each).

**Idea:** its settings never changed. A step size that is right at the beginning can be too large at the end: it then jitters around a good place.
**Method:** four runs from round 2800, side by side for 90 minutes, each with two threads, seed 81:

| Run | Different from night 1 |
|---|---|
| `same` | nothing |
| `slow` | a third of the learning rate: 0.0001 |
| `sharp` | a fifth of the reward for variety: 0.002 |
| `big` | three times the games for each step: 1,200 pairs, batches of 6,144 |

**Before it began:** a change counts as a candidate if it wins at least 53% against round 2800 *and* beats `same`, with 2,400 games each. Then it is repeated with another
seed, since equal runs differ by about 3 points. If none does, the limit isn't in these settings, and the next things to try are a larger network
and more varied opponents.
