# Experiment 15: smaller steps at the end, and the search on five decks

1 January 2027, night. Rung 2. The criteria were written before any result.

`champion` of [experiment 14](14-rung2-night.md) had levelled off after four hours (51.1% ±0.8 against its snapshot of two hours before; the limit was 52%) and was stopped at round 1375.

**A. Smaller steps.** On rung 1 a third of the learning rate brought about 2 points at the end of a long run ([experiment 8](8-flat.md)). The same here: 120 minutes from round 1375
with `--top-rate 0.0001`, seed 151, everything else as before. **It is kept if** it wins 51% or more against round 1375 in 4,800 games and the lower end is above 50%.

**B. Does the search of bot 4 gain here, too?** `both:80,attacks,blocks,casts,2+0` on round 1375, against its twin, round 1300 of `new`, the champion of rung 1, and `heuristic`; 600 games each, and
the network alone against the same with 2,400. **The search counts as a gain if** it adds 3 points or more on average against the three that aren't its twin.

## Results

Running.
