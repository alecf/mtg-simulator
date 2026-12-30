# Experiment 2: is the player inside wasting its tricks?

30 December 2026. Rung 1 (`crates/bot/decks/tricks`), against plain `Heuristic`, ± is 95%. The script is `2-rules.py.txt`.
Method and limits were fixed beforehand in section 7 of the [outline](../BOT_OUTLINE.md).

| Rule | 650 pairs | 1,300 fresh pairs | Holds? |
|---|---|---|---|
| Creatures only after combat | 46.0% ±1.3 | | no, it loses |
| Rebuke only on power 3 or more, unless life is 8 or less | 48.4% ±0.9 | | no, it loses |
| Rebuke only after blocks | 50.5% ±0.6 | 50.3% ±0.3 | too small: the first round didn't reach +1.4 |
| **A second blocker, if the pair kills the attacker and at most one of them dies** | 56.3% ±1.5 | **55.7% ±1.1** | **yes** |
| The last two together | 56.4% ±1.5 | | no more than double blocks alone |

**Hypothesis** (two or more rules gain at least 2 points): **wrong**, only one does.

**What follows:**
- Double blocks go into the player inside before experiment 4, as a new player. `Heuristic` stays as it is, as the yardstick.
- `Heuristic`'s timing is better than its code looks. The problems about timing on our list of costly ones (35 and 38) are
  worth less than we thought, at least on this rung.
- A guess why creatures after combat lose: `Heuristic` counts the creatures that stay at home before it attacks, so one
  cast earlier lets more of the others attack. Not tested.

Rebuke after blocks was repeated although it hadn't reached the limit; this changes nothing in the conclusion.
