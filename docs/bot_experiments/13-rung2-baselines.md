# Baselines for rung 2, and experiment 13: does rung 1 help there?

1 January 2027. Measured before any development, as the [ladder](../bot_outline/6-ladder.md) asks. The five decks are in `crates/bot/decks/answers`: those of rung 1, and blue with
counterspells, black with removal, red with burn.

## Baselines

1,200 games each (±1.3 to 2.9), 200 with the search against `heuristic`, 150 with it against the champion.

| | Wins | black | blue | green | red | white |
|---|---|---|---|---|---|---|
| `holds` against `heuristic` | 46.8% | 36% | 59% | 41% | 54% | 46% |
| `never` against `heuristic` | 43.2% | 36% | 52% | 40% | 45% | 44% |
| `always` against `heuristic` | 42.4% | 40% | 38% | 52% | 48% | 34% |
| `search:30,attacks,blocks` against `heuristic` | 70.0% ±4.8 | 65% | 67% | 91% | 60% | 77% |
| champion of rung 1 against `heuristic` | **35.1%** | 15% | 15% | 77% | 14% | 54% |
| champion of rung 1 against `holds` | 41.9% | 21% | 21% | 80% | 15% | 66% |
| champion of rung 1 against `search:30,attacks,blocks` | 30.7% ±7.6 | 15% | 13% | 89% | 0% | 40% |

- **What the champion learned doesn't carry over to cards it has never played.** With its own two decks it still wins 77% and 54% against `heuristic`, with the three new ones about 15%.
  It can read a card's definition, but with only two decks in training it never had a reason to.
- **The search carries over:** 70% against `heuristic`, as on rung 1 (there 71 to 78% for the searches of experiment 3).

## Experiment 13: does it at least learn faster?

Running since 1 January, 15:25. Two runs of 120 minutes on the five decks, two threads each, with the settings of night 1 and facts: `champion` begins as the champion of rung 1, `new` as a copy of
`heuristic` (20 rounds). Both are tested at 30, 60, 90, and 120 minutes against `heuristic` and each other, 2,400 games each.

**Before it began:** `champion` starts far behind. If it leads at 120 minutes by 2 points or more, rung 1 taught something general. If it is behind by as much, later rungs should begin afresh.
