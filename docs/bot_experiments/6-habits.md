# Guessing the hand from what they did

31 December 2026, rung 1. ± is 95%. No match has been played yet.

[Experiment 4](4-hidden-hand.md): a bot that sees the hand gains 5.3 points. How much of that can be had without cheating? So far all hands
were as likely as they are dealt. But who leaves a land in hand and four lands untapped usually had no choice.

**How:** `crates/bot/src/guess.rs`. The search looks at 64 dealt hands anyway. Now each gets a weight from 16 facts about the hand and the opponent's last turn, and worlds
are drawn by weight. Only what everybody has seen is used. The 16 numbers make the true hands likeliest in 4,000 games between
`doubles` players (`python -m mtg_bot.guess`).

**"Do they hold a trick that they have the mana for?"** What the forecasts cost, the less the better, in games that weren't learned from:

| Games between | By counting cards | By habits | The true hand got likelier |
|---|---|---|---|
| `doubles` | 0.435 | **0.259** | 3.7 times |
| `holds`, which keeps its tricks for the other's turn | 0.492 | **0.255** | 4.1 times |
| `thrifty` | 0.465 | **0.244** | 4.2 times |
| `always`, which attacks with everything | 0.330 | **0.230** | 3.1 times |
| `search:24,attacks,blocks` (only 624 decisions) | 0.448 | **0.255** | 4.4 times |

- What it learned, for the attacker's question after a turn in which mana was left: compared with a trick, a land that they could have played counts about 65 times
  less, and a creature that they had the mana for about 45 times less.
- That they attack into something bigger, or let chances for a trick pass, says very little about these players. They hardly plan with their tricks.
- The magnet that pulls the numbers toward 0 is much stronger than the data asks for. Without it, one opponent who keeps a land would leave no hand that
  fits. It costs nothing in the forecasts: 0.262 with a weak one.
- Between 35 and 75% it isn't sure enough with `holds` and `thrifty`: a trick is there more often than it says, by 10 to 25 points. They keep tricks longer
  than the players it learned from.
- All five players decide what to cast like `Heuristic`. **So this isn't tested on anybody who really plays differently**, a trained network for example.

**The match** planned for bots 1 and 2 was called off before it began, with that of [milestone 2](m2.md). The habits are to be tried with [bot 4](m4.md) instead; they
have to be learned again from games of the network for that.
