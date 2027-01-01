# Experiment 7: can the search teach the network?

31 December 2026, rung 1. Running.

**Idea:** the network with a search plays against itself, and the network learns to do what the search chose, and to expect what came of it. So the gain of the
[search](m4.md) would cost no time in games. **Method:** two hours, 4 threads, from the network of round 1950 of night 1, with
`--copy both:80,attacks,blocks,casts,2+0`, 200 games a round. Every five rounds 800 pairs each against the network it began with, two older ones, and `holds`.

**Before it began:** it counts as a success with at least 53% against the network it began with *and* no loss against the others. The long run
gained 2.6 points (±1.8) from round 1400 to 1950, in about 100 minutes with 5 threads. That is what this has to beat.

**Doubts:** a search takes over 4 seconds of computing for a game, so there are only some 6,000 games, and the search is strongest
against the network's own twin.
