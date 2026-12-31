# Before experiment 3: do the repairs from the entrance exam help in games?

30 December 2026. Rung 1 (`crates/bot/decks/tricks`), ± is 95%. The script is `3-inside.sh`. What the repairs do is in
[the entrance exam](4-exam.md).

| Bot | Against | Pairs | Wins |
|---|---|---|---|
| `thrifty` (no search) | `doubles` (no search) | 1,300 | **53.6% ±0.8** |
| `search:80,thrifty` | `search:80` | 300 | 52.7% ±3.0 |
| `search:80,late` | `search:80` | 300 | 47.2% ±2.7 |
| `search:80,mixed` | `search:80` | 300 | 49.5% ±3.2 |
| `search:80,mixed,late,thrifty` | `search:80` | 300 | 49.8% ±2.9 |

- **Not wasting tricks helps the simple player.** Inside the search no repair has a proven gain, and 300 pairs can't show one under
  about 3 points.
- **`late` may do harm.** Its interval just leaves out 50%, but it is one of four such matches, so this may be chance. Its price was
  already visible in the exam: the bot stays home where it should attack.
- Better answers in ten chosen positions didn't mean more wins. The exam shows whether a bot *can* use what it knows, not how strong it is.

**Decision:** experiment 4 uses `mixed,late,thrifty` for all its players. The exam asks for nine pairs of ten, which it passes with 9.5
(`late,thrifty` just reaches it with 9.0), and it isn't measurably weaker. It was chosen before any match of experiment 4.
Experiment 3 keeps the plain search, as planned.

A match of 300 pairs between two searching bots takes 43 to 47 minutes with 5 threads.
