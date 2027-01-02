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
2. (Overtaken, see below.) **The fear is looked into first,** in ordinary positions too: the controls are endgames that hardly occur in training, so they may
   exaggerate. Then one change to the training at a time, in runs of an hour or two, since the fear shows by then. A full night only for what helped.
3. **Strength is measured against earlier networks,** every 200 rounds during the run, with twins and controls. `heuristic` and the scripts only at the end.
4. **Slow matches of search bots go in batches of 100 pairs** and stop once the answer is clear (2.6 standard errors, after 300 pairs at the
   earliest). The match for the habits is the first; its rule was written before it began.

What this gives up: how far two equal 10-hour runs are apart, and the run from random weights. Both can be made up for later.

## Is it really afraid? (17:50)

`mtg-bot nerve`: one attack from each of 425 games of the network of round 900 against itself. Four attacks (its own, none, that of `doubles`, everything) are each
played on to the end 40 times, the network on both sides. In points of winning chance, compared with its own attack:

| The opponent could have a trick | Cases | `doubles`' attack | Everything | The best of the four |
|---|---|---|---|---|
| yes | 184 | +0.1 ±1.2 | −1.4 ±1.6 | **+1.7 ±1.0** |
| no | 241 | −1.9 ±1.1 | −3.8 ±1.4 | +0.2 ±0.7 |

(The best is picked in half of the games and measured in the other half.)

**In ordinary games it isn't too timid on average.** It stays home in 144 of the 184 cases, and attacking like `doubles` there wins no more.
But it can't tell which are the right moments: choosing well would gain nearly 2 points each time. The controls measure something real, but rare.
All of this is against itself; another opponent may punish it differently.

**So no runs against fear.** What fits is a search on top of the network for attacks and blocks: M4, which now comes before more nights of training.
It is `crates/bot/src/both.rs`, and takes 7 ms per decision with 80 imagined games of two turns.

## The end of night 1 (23:18)

| Round | 800 | 1000 | 1200 | 1400 | 1600 | 1800 | 2400 | 2600 |
|---|---|---|---|---|---|---|---|---|
| Mean against the three networks | 56.9% | 58.2% | 59.4% | 62.9% | 64.0% | 63.5% | 63.7% | 63.5% |

Fixed opponents can hide progress, so it also played its own past: 1400 against 1000 55.7%, 1600 against 1200 56.1%, 1950 against 1400 52.6% ±1.8, but
2800 against 2100, nearly two hours, only 50.6% ±1.4. So it was stopped after 551 of 600 minutes. Most of the gain came in the first five hours.
Twins stayed at 7 to 10 of 10 (the last network: 9), controls mostly at 2 to 4 (3). The last network wins 76.8% against `heuristic`, 77.9% against `always`,
81.4% against `never`, and 82.6% against `holds` (800 games each, ±2.7). What may hold it back is [experiment 8](8-flat.md).
