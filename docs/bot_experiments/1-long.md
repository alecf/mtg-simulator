# Experiment 1 again, with 2-hour runs

Night of 30 to 31 December 2026, 5 threads. Six runs (seeds 11 to 16) with an equal number of decisions, 130 million, instead of an equal
number of rounds; then all matches, 1,000 pairs each. ± is 95%. The script is `1-long.sh`. Why: [experiment 1](1-speed.md).

**Conclusion: longer runs are stronger, but not more equal.** They differ by 3.1 points (standard deviation; 90% interval 2.1 to 6.4),
as much as the 40-minute runs did.

| Run | Minutes | Rounds | Against `Heuristic` | Strength among the six, points | Twins, of 8 | Controls, of 10 |
|---|---|---|---|---|---|---|
| 11 | 124 | 474 | 69.7% ±1.9 | **−5.4** | 8 | 3 |
| 12 | 107 | 736 | 73.3% ±1.8 | +3.2 | 8 | 3 |
| 13 | 110 | 563 | 72.5% ±1.8 | +0.8 | 6 | 3 |
| 14 | 106 | 591 | 69.0% ±1.9 | +1.5 | 6 | 1 |
| 15 | 106 | 575 | 70.4% ±1.9 | +1.6 | 7 | 1 |
| 16 | 106 | 481 | 67.9% ±1.9 | −1.8 | 4 | 0 |

- The largest gap between two equal runs is 58.1% (run 12 against run 11).
- Against `Heuristic` they win 70.5% on average, the 40-minute runs 66.4%.
- **An equal number of decisions doesn't make runs equal.** Now the runs with more rounds, so with more and shorter games, tend to be the
  stronger ones (correlation 0.84 over six runs, so a lead at most). In experiment 1, with equal rounds, it was the ones with more decisions.

## Looked at afterwards, not planned

- **Two hours beat 40 minutes by 64.9%** on average (six matches between runs of the two experiments, 62.0% to 67.8%, each ±1.9). Against
  `Heuristic` the same progress looks like only 4 points. That yardstick hides most of what the networks learn now.
- **The runs don't swing, they lag.** The last five snapshots of runs 11, 12, and 16, each against three of the finished networks:

| Run | 5 back | 4 back | 3 back | 2 back | last | end |
|---|---|---|---|---|---|---|
| 11 | 38.9% | 41.8% | 42.2% | 42.7% | 43.5% | 43.5% |
| 12 | 53.3% | 52.6% | 55.1% | 55.1% | 55.1% | 54.2% |
| 16 | 44.0% | 46.2% | 47.3% | 47.9% | 49.8% | 49.2% |

  A weak run stays weak, so averaging its last networks wouldn't make runs more equal. Snapshots are 25 rounds apart, and runs 11 and 16
  still gained about 5 points in the last 100: they aren't done learning after two hours.

## What follows

**One run of a new idea against one of the old says nearly nothing.** With 3.1 points between equal runs, the difference between two of
them has a standard deviation of 4.4. To see a gain of 5 points at two standard errors takes about three runs of each, for 3 points about nine.

- **Night runs of experiment 5 go ahead**, since the networks are still improving. The outline says that equal runs over 5 points apart
  speak for its alternative. Runs 11 and 12 are 8 apart after two hours; what counts is the gap after a night.
- Progress is measured against earlier networks, no longer mainly against `Heuristic`.

## Against bot 1

Two of these networks against `search:95,attacks,blocks`, rung 1, 31 December 2026:

| Network | Games | Wins | Thinking time for a decision, network and search |
|---|---|---|---|
| seed 12 | 900, in two matches (62.8% and 59.7%) | **61.8% ±2.8** | 0.04 and 41 to 47 ms, on a busy computer |
| seed 14 | 300 | **61.7% ±5.6** | 0.04 and 36 ms |

So two hours of self-play beat bot 1 with about a thousandth of its time. Only two of the six were tried.
