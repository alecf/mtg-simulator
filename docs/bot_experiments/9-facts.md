# Experiment 9: do facts help a network that has levelled off?

31 December 2026, rung 1. Being prepared.

**Why:** experiment E8 in [BOT.md](../BOT.md) (29 December) found that a network that is told worked-out facts (`--parts facts`: clocks, odds, who dies in combat)
wins 55.1% ±1.3 against one that isn't, after equal self-play, and concluded that this is the way to go on. Night 1 of experiment 5 ran without them: an
oversight of the lead, not a decision.

**Method:** two new networks learn to play like round 2800 of night 1, one with facts, one without: 120 rounds of 400 pairs, in which round 2800 plays itself and tells
how likely it finds each option and to win (`--copy FILE`). Then both train in self-play for the same time side by side, with the settings of night 1 or whatever
experiment 8 finds better. Snapshots play each other and round 2800.

**Before it began:** the copies should be within 3 points of round 2800. Facts count as a gain with at least 53% against the network without them *and* against round
2800, 2,400 games each. Then it is repeated with another seed.
