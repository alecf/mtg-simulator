# Experiment 7: can the search teach the network?

31 December 2026, rung 1. **Failed: it makes the network worse.**

**Idea:** the network with a search plays against itself, and the network learns to do what the search chose, and to expect what came of it. So the gain of the
[search](m4.md) would cost no time in games. **Method:** two hours, 4 threads, from the network of round 1950 of night 1, with
`--copy both:80,attacks,blocks,casts,2+0`, 200 games a round. Every five rounds 800 pairs each against the network it began with, two older ones, and `holds`.

**Before it began:** it counts as a success with at least 53% against the network it began with *and* no loss against the others. The long run
gained 2.6 points (±1.8) from round 1400 to 1950, in about 100 minutes with 5 threads. That is what this has to beat.

**Doubts:** a search takes over 4 seconds of computing for a game, so there are only some 6,000 games, and the search is strongest
against the network's own twin.

## Result

Share of games won by the network alone, without a search (1,600 games each, ±2):

| Round | Against the network it began with | Control: it copies itself |
|---|---|---|
| 5 | 44.3% | 49.2% |
| 10 | 37.9% | |
| 15 | 36.8% | |
| 20 | 34.1% | 47.5% |

Against the others, from the beginning to the end: network 12 62.3% to 39.7%, network 14 63.9% to 41.6%, `holds` 83.4% to 72.5%.

## Why

Four explanations were tested, each in a few minutes:

1. **Moves get lost when they are written down: no.** All were kept. With the search switched off, the same way of writing down gives as many steps
   per game as the network's own, and ten rounds of copying leave it at 48.0% ±1.8.
2. **The search's corrections are luck: no.** In 32 games it overruled the network 7.2 times a game. Judged again with 200 new imagined games each, 89% were
   clearly better (over two standard errors) and 1% clearly worse. That is by the same imagined players and the same forecast, so a mistake
   that these share wouldn't show. It is a warning that the promised gains, 7.7 points each, add up to far more than the search gains in real games.
3. **It learns *that* one deviates, but not *when*: yes, but it isn't all.** On the same 40,000 positions:

   | Where the first network was sure to | and now does otherwise | Before | Round 5 | Round 20 |
   |---|---|---|---|---|
   | cast | passes | 0.6% | 7.4% | 13.1% |
   | pass | casts | 0.01% | 0.5% | 2.3% |
   | hold a creature back | attacks | 0.3% | 10.4% | 18.7% |

4. **Only these slips cost the games: no.** If both networks always take their likeliest move, it is still 44.1% ±2.1, 42.7% ±2.3, and 39.0% ±2.4 after 5, 10, and 20
   rounds. So its first choices got worse as well.

**What is left, as a guess:** only the best answer is written down, not how much better it was, nor how often the usual one was better in positions that look alike to the
network. Self-play does learn from the average of what came of it, from over 100 times as many games in the same time. Learning from the
sizes of the gains could repair this, but it would have to make up for that factor too.

**Decision:** the search doesn't teach. It stays what helps during the game ([M4](m4.md)).
