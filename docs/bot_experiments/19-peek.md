# Experiment 19: would it help to see the hand?

2 January 2027, morning. Rung 2. Written before the runs began.

**Why:** [the memory](17-memory.md) and [guessing the hand](18-guess.md) brought nothing, although the second one made the networks know the hand much better. Is perfect knowledge worth anything to them?

**Method:** a network that **cheats**: the part `peek` shows it the true answers to the six questions of experiment 18 (does the opponent hold a trick, a counterspell, fast or slow removal, a creature, a land?).
Everything else is as for `plain` of experiment 17: from the champion, 120 minutes, seeds 171 and 172, two threads each. It begins with weights of 0 for what it sees, and so plays like the champion at first. It is only
for this measurement, and the referee's check for leaks has to reject it.

**What it would mean,** decided beforehand, from 4,800 games for each seed against `plain` of the same seed, on average over both:

- **53% or more:** the information is worth something and training can use it. Then the trouble is that forecasts aren't good enough, or that the network doesn't connect them with its choices.
- **Under 51%:** even the truth doesn't help. Then this training can't improve these networks any more, whatever they know, and the learning itself has to change before anything about hidden cards can be measured with it.
- Between: worth little to this kind of player. For comparison, [the search](4-hidden-hand.md) gained 5.3 points from seeing the hand on rung 1.

## Results

Running.
