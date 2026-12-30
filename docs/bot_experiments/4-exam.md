# Entrance exam for experiment 4

30 December 2026. `mtg-bot exam search:80,hand,mixed,late,thrifty 20`, ten pairs of positions, each answered 20 times. The positions
are in `crates/bot/data/exam.json`, and `solve.rs` proves which answer is right. *Hand* has to get nine pairs right, or the match
between *Hand* and *List* says nothing about what a hidden hand is worth. *List* sees the same thing in both positions of a
pair, so it has to answer both alike.

| Bot (80 imagined games) | Pairs right, of 10 | Same answer to both |
|---|---|---|
| `hand` | 7.8 | 2.1 |
| `hand,late` | 8.0 | 2.0 |
| `hand,mixed,late` | 8.5 | 1.5 |
| `hand,thrifty` | 8.8 | 1.1 |
| `hand,late,thrifty` | 9.0 | 1.0 |
| **`hand,mixed,late,thrifty`** | **9.5** | 0.5 |
| `all,mixed,late,thrifty` | 9.0 | 1.0 |
| `list,mixed,late,thrifty` | 0.0 | 10.0 |

## What was repaired

The player inside, which goes on for both sides in the imagined games. The exam wasn't changed.

- **`thrifty`:** `Heuristic` judges a trick at the end of combat, while the creature is still big. So any Giant Growth looks like a
  gain of three points, even on a tapped creature that doesn't fight. Because the player inside threw the card away, holding it
  back never paid in the imagined games. Now it casts one only if that still pays when the turn is over.
- **`late`:** where the player inside loses after every answer, all of them were worth 0, and the first one stayed. Now a loss
  counts for 0.01 more with each turn that it comes later.
- **`mixed`:** from world to world, the players inside are careless, keep mana for a trick, or don't attack into open mana.

## What to keep in mind

- These ten positions were used to find the faults, so 9.5 is **not** independent evidence that the bot is good. Whether the
  repairs help has to be measured in matches (experiment 3).
- `late` has a price: in "nobody can block, against Assault Griffin" the bot now stays home, in 20 of 20 cases with `late,thrifty`
  and in 10 of 20 with `mixed` as well. Without `late` it attacks, which is right.
- `Heuristic` itself keeps its fault. It is the yardstick for all earlier measurements.
