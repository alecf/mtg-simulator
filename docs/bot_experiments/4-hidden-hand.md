# Experiment 4: what is the hidden hand worth?

31 December 2026. `search:80,…,mixed,late,thrifty` with three levels of knowledge, each against the same search with *List*, the fair bot.
± is 95%. The script is `4-hidden-hand.sh`. Limits and what each result means were fixed beforehand in sections 2 and 7 of the
[outline](../BOT_OUTLINE.md). The [entrance exam](4-exam.md) was passed with 9.5 of 10.

## First round, 500 pairs each

| It knows | Rung 1, with tricks | Comparison decks, no tricks |
|---|---|---|
| *List* (control) | 49.6% ±2.1 | |
| *Hand* | 53.4% ±2.3 | 49.1% ±1.8 |
| *All*: both hands and both libraries | 50.4% ±2.2 | **45.7% ±2.0** |

The control is fine. *Hand* and *All* with tricks have 2 or 5 points in their margin, so a second round decides.

## Second round, 1,000 fresh pairs

| It knows | Rung 1, with tricks |
|---|---|
| ***Hand*** | **55.3% ±1.6** |
| *All* | still running |

## Result

- **With tricks, the hand is worth 5.3 points (3.7 to 6.9).** The hypothesis, 4 to 8 points, holds. By the outline only the second round counts,
  and it says "5 points or more": first habits, then learned beliefs.
- **It is a close call.** The margin still contains 5, and both rounds together give 4.7. "Habits only" would be the answer just below
  5. Habits come first in either case, so nothing is lost if this is looked at again before beliefs are begun.
- **Without tricks it is worth nothing:** 49.1% ±1.8, under 2 as predicted, and no sign of a leak.
- This is what *this* search gets out of the hand, no ceiling: bluffing isn't in it, and a better search may get more.

## Why does *All* lose?

More knowledge can't hurt a perfect player. So this says something about our search. Tried, always `search:80,…,thrifty` against `thrifty`,
which is exactly the player that it imagines, 500 pairs with the same seed:

| It knows | With tricks | No tricks |
|---|---|---|
| *List* | 73.5% ±2.3 | 77.2% ±2.2 |
| *Hand* | **78.0% ±2.2** | 76.2% ±2.2 |
| *Hand* and the next two draws of both | 73.5% ±2.3 | 74.0% ±2.2 |
| *Hand* and the next five | 73.1% ±2.3 | 73.9% ±2.2 |
| *All* | 73.1% ±2.3 | 73.9% ±2.2 |

- **It isn't told anything wrong.** Checked card by card, now a test (`cheats_are_told_the_truth`).
- **It isn't rasher.** Asked about the same decisions, it overrules the player inside in 20.1% of cases with tricks, *List* in 18.9%.
- **It isn't that it misjudges the opponent.** It does no better against the very player that it imagines.
- **Five draws are the same as all,** since an imagined game goes on for six turns.
- **Open, a guess:** with the draws known, the imagined games are nearly the same game again and again, with the same mistakes of the simple
  players in it. In many different worlds such mistakes average out. Two known draws take away most of the variety already, so
  this table neither shows nor refutes it.

**What this means for the plan:** *All* can't tell how much luck of the draw is worth, as the outline wanted. And a search with
these simple players inside may not profit from better knowledge as it should; bot 2's learned judge is meant to help there.
