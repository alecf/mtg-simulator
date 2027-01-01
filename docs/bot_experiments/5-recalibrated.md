# Experiment 5, looked at after three hours

31 December 2026, 17:30. The owner asked whether the plan still makes sense. Night 1, seed 51, two threads for the matches beside it.
Each snapshot plays three finished 2-hour networks (11, 12, 14), 1,200 games each.

| Round | Minutes, about | Mean against the three networks | Against `heuristic` | Twins, of 10 | Controls, of 10 |
|---|---|---|---|---|---|
| 100 | 14 | 26.3% | 64.6% | 2 | 9 |
| 200 | 33 | 37.1% | 71.1% | 8 | 6 |
| 300 | 54 | 41.0% | 71.8% | 7 | 4 |
| 400 | 80 | 44.4% | 70.5% | 7 | 4 |
| 500 | 101 | 48.8% | 72.5% | 9 | 4 |
| 600 | 120 | 52.1% | 72.6% | 7 | 3 |
| 700 | 140 | 53.5% | 74.0% | 8 | 3 |

(Each mean ±1.3, each number against `heuristic` ±2.3.)

- **It learns steadily,** but `heuristic` hardly shows it: 3 points since round 200, where the networks show 16.
- **The fear of untapped lands is there after an hour and doesn't go away.** With more training it stays home in the controls as often as before.
  Ten hours of the same may make it stronger, but two more such nights would mostly confirm this.

## What changes

1. **Nights 2 and 3 don't start by themselves.** Night 1 goes on while it gains: it is stopped if two hours bring less than 2 points against fixed networks.
2. **The fear is looked into first,** in ordinary positions too: the controls are endgames that hardly occur in training, so they may
   exaggerate. Then one change to the training at a time, in runs of an hour or two, since the fear shows by then. A full night only for what helped.
3. **Strength is measured against earlier networks,** every 200 rounds during the run, with twins and controls. `heuristic` and the scripts only at the end.
4. **Slow matches of search bots go in batches of 100 pairs** and stop once the answer is clear (2.6 standard errors, after 300 pairs at the
   earliest). The match for the habits is the first; its rule was written before it began.

What this gives up: how far two equal 10-hour runs are apart, and the run from random weights. Both can be made up for later.
