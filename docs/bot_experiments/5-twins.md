# The twins for experiment 5, and a first look at the networks

30 December 2026. **Looked at beforehand, not planned:** these are the networks of experiment 1, and experiment 5 itself hasn't begun.

## The test

- **Twins:** two positions that differ only in whether the opponent's lands are untapped. With a possible trick, staying home is right;
  without one, attacking is. `solve` computes what each attack is worth.
- **Controls** are new: similar positions in which attacking is right even into untapped lands. Without them, somebody who is afraid
  of every untapped land would pass. The outline asked only for twins, so this makes the test harder.
- A pair is solved if both answers are right in more than half of 100 trials. There are 10 different twins (the tables below have the first 8) and 10 controls, all
  in `crates/bot/data/twins.json`. In all of them green attacks and white may have
  Rebuke. The other way round, nothing was found in some ten hours of searching, on two slow threads.

## The first look

| Player | Twins, of 8 | Controls, of 10 |
|---|---|---|
| `heuristic` | 0 | 9 |
| **`search:80,list,mixed,late,thrifty`** | **7** | **9** |
| Experiment 1, networks 1 to 6 | 8, 1, 5, 8, 7, 0 | 4, 2, 1, 1, 1, 2 |
| Experiment 1, network 5 again | 6 | 4 |
| 2-hour runs, networks 11, 12, and 13 | 8, 8, 6 | 3, 3, 3 |

Network 11 during its training, with the first five controls:

| Round | 0 | 25 | 50 | 75 | 100 | 150 | 200 | 300 | 400 |
|---|---|---|---|---|---|---|---|---|---|
| Twins | 0 | 0 | 0 | 0 | 2 | 6 | 7 | 8 | 8 |
| Controls | 0 | 4 | 4 | 5 | 4 | 2 | 2 | 0 | 0 |

## What this suggests

- **Self-play teaches respect for untapped lands.** The networks begin as copies of `Heuristic`, which has none.
- **It teaches too much of it.** With untapped lands against them they stay home, even where that loses for certain. That is a habit, not yet
  a judgment. The fair search weighs both, and does so without any training.
- **Equal runs learn different things.** Networks 2 and 6 hardly attack in the twins even when the lands are tapped.

## What to keep in mind

- **The positions are strange for a network:** 1 to 3 cards in the libraries, or else nobody could solve them. A game in training rarely
  gets there. Perhaps the networks know well enough when to take a risk, but not that time is running out.
- In 8 of the 10 controls, staying home loses for certain. A control in which it is only somewhat worse would be a finer test.
- 8 twins and 10 controls are few, and most of them are neighbors of the first one found.
- The outline's limit, eight twins of ten, would call networks 11 and 12 successful. **For experiment 5, eight of ten controls are asked
  for as well.** This was decided before its first night.
