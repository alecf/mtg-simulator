# Experiment 10: is the network too small?

1 January 2027, rung 1. Running.

**Why:** the networks of [experiment 9](9-facts.md) levelled off at about 55% against night 1, with both seeds. Either they can't hold more, or playing themselves teaches
them no more.

**Method:** a network twice as wide (`--wide 2`), with facts, learns to play like the last network with facts, seed 93 (round 1575): 120 rounds of 400 pairs.
Then it trains by itself for 120 minutes, four threads, with the same settings. That network gained 1.0 points (±1.4) in its last two hours or so, which is the comparison.
A wider network plays fewer games in the same time; that counts against it, as it should.

**Before it began:** the copy should be within 3 points of its teacher. Width counts as a candidate with at least 53% against its teacher after the 120 minutes, in
4,800 games. Then it is repeated with another seed. If not, more varied opponents come next.
