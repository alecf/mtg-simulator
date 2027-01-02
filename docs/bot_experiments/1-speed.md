# Experiment 1: how fast do we learn, and how equal are equal runs?

30 December 2026, on the M2 Max, by day, with 5 threads and low priority. Rung 1 (`crates/bot/decks/tricks`). Six runs of 240
rounds (192,000 games) with the seeds 1 to 6, then all matches between them, 1,000 pairs each. ± is 95%. The script is
`1-speed.sh`. Limits and what each result means were fixed beforehand in section 7 of the [outline](../BOT_OUTLINE.md).

**Conclusion: equal runs are not equal.** They differ by 2 to 3 points (standard deviation), not by 1. By the outline's rule, short
runs settle nothing, and the experiment is repeated with 2-hour runs before M3.

## The runs

| Run | Decisions, millions | Minutes | Decisions a second | Against `Heuristic` | Strength among the networks, points |
|---|---|---|---|---|---|
| 1 | 40.6 | 41 | 16,500 | 65.2% ±1.8 | −1.6 |
| 2 | 44.6 | 39 | 19,000 | 66.0% ±1.8 | −2.4 |
| 3 | 51.7 | 45 | 19,100 | 68.0% ±1.7 | −0.8 |
| 4 | 64.4 | 52 | 20,800 | 64.6% ±1.9 | +2.6 |
| 5, stopped after 226 rounds | 73.9 | 58 | 21,200 | 66.4% ±1.9 | **+5.8** |
| 6 | 50.6 | 53 | 15,800 | 66.7% ±1.8 | −2.0 |
| 5 again, complete | 43.7 | 40 | 18,400 | 68.2% ±1.7 | −1.4 |

Strength is fitted to all 21 matches: a difference of 3 means about 53% in a match between the two.

- **Speed: 15,800 to 21,200 decisions a second**, playing and learning together. The hypothesis was 8,000: the plan stands. These
  are averages over whole runs of 40 to 60 minutes; the separate speed test from the plan (cold, then after load) has no result here.
- **Spread, as planned** (run 5 replaced by its complete repeat): 1.9 points. With six runs the 90% interval is 1.3 to 4.1.
- **Spread with the first run 5** instead: 3.3 points. **All seven:** 3.1, interval 2.1 to 5.9.
- The planned number alone falls in the row "1 to 2", close to its edge. In doubt the worse row counts, and the other two
  numbers are over 2. So: **over 2**.

## Run 5

It was limited to 58 minutes and stopped 14 rounds early. We first blamed other jobs on the computer. **That was wrong:** it was
the fastest run of all. Its games were longer, so it had 74 million decisions to learn from, against 44 million in the repeat.

The repeat had the same seed and the same program, and was a different run from the first round on: the weights already differ there,
presumably because the graphics processor doesn't always add in the same order. **A seed doesn't repeat a run here.** The first one
beats the second by 56.5% ±1.9.

## Looked at afterwards, not planned

These were found in the data, so they are leads and not results.

- **More decisions, more strength:** the correlation over the seven runs is 0.95. It needn't be the cause: a network that plays
  longer, more careful games may be better for that reason, and also produce more decisions.
- **Equal decisions don't make the runs equal.** Snapshots of runs 4 and 5 with about as many decisions as the others had at the
  end (39.6 and 46.1 million, rounds 175 and 150) win only 43.0% and 42.7% on average against the finished runs 1, 2, 6, and 5 again.
- **The networks still get much better at the end.** Run 5 went from 42.7% to 57.3% on average against those four between
  rounds 150 and 226. Against `Heuristic` it rose only from about 62% to 66%.
- **`Heuristic` doesn't tell good networks apart.** The two strongest among the networks, 4 and 5, are in the lower half against it.

## What follows

1. Six 2-hour runs, before the nights of experiment 5. They get an equal number of **decisions**, not rounds, since the length of
   games changes a run by almost a factor of two.
2. Until then, no idea for training is judged by one short run against another.
3. Networks are compared with **each other**, not only with `Heuristic`. In experiment 5 the hourly networks also play each other.
4. The first condition of experiment 5, 60% against `Heuristic`, was reached here within 40 minutes. What counts there are the twins
   and the scripts.
