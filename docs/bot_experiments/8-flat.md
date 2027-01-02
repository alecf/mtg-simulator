# Experiment 8: why did night 1 level off?

31 December 2026, rung 1. **Done: no setting passed.**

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

## Result

Against round 2800, and against `same` (2,400 games each, ±1.4; "again" 4,800 games with new cards, ±1.0):

| Run | Rounds | After 9 minutes | After 62 | After 90 | Again | Against `same`, after 90 |
|---|---|---|---|---|---|---|
| `same` | 222 | 49.6% | 48.4% | 49.2% | 50.7% | |
| `slow` | 246 | 50.1% | 52.2% | 51.6% | **52.3%** | 51.9% |
| `sharp` | 233 | 50.2% | 50.9% | 50.5% | 50.6% | 51.1% |
| `big` | 86 | 50.0% | 52.3% | 51.7% | 50.5% | 51.6% |

- **Night 1 really had levelled off:** 90 more minutes of the same bring nothing.
- **Smaller steps bring about 2 points,** less than the 3 that were asked for, and equal runs differ by as much. Worth doing at the end of a long
  run, but not what holds it back.
- **So the limit isn't in these settings.** Next are [the facts](9-facts.md), then a larger network and more varied opponents.

(During the first hour, the two copies of experiment 9 were being made on the same computer. That slowed all four alike.)
