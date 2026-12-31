# Experiment 3: where does the search gain its points?

30 December 2026. Rung 1 (`crates/bot/decks/tricks`), `search:80` with 400 pairs in each row against `doubles`, the player from
[experiment 2](2-rules.md), which is also the player inside. ± is 95%. The script is `3-search.sh`. Limits and what each result means were
fixed beforehand in section 7 of the [outline](../BOT_OUTLINE.md).

| It searches | Wins | Gain in points | Seconds for the match |
|---|---|---|---|
| **only attacks** | **71.2% ±2.5** | **21.2** | 177 |
| only blocks | 57.0% ±1.9 | 7.0 | 72 |
| only when to cast | 55.6% ±2.2 | 5.6 | 244 |
| attacks and blocks | 76.5% ±2.5 | 26.5 | 265 |
| all three | 78.4% ±2.5 | 28.4 | 481 |

- **Attacks bring more than half: right.** They reach 75% of the full gain by themselves, over the limit of two thirds. So
  the work on bot 1 goes into proposing better complete attacks.
- **Casting adds at least 3 points: not shown.** Alone it gains 5.6, but on top of attacks and blocks only 1.9 ±3.5, for
  nearly twice the time. By the plan, casting is then not searched before bot 4, wherever thinking time counts.
- The gains don't add up (21.2 + 7.0 + 5.6 is more than 28.4): each part repairs some of the same mistakes.

Experiment 4 still searches all three. It asks what seeing the hand is worth, and when to cast is one of the things for which one would
want to see it.
