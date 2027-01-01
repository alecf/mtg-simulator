# Experiment 9: do facts help a network that has levelled off?

1 January 2027, rung 1. **Done: facts get 5 points past night 1.**

**Why:** experiment E8 in [BOT.md](../BOT.md) (29 December) found that a network that is told worked-out facts (`--parts facts`: clocks, odds, who dies in combat)
wins 55.1% ±1.3 against one that isn't, after equal self-play, and concluded that this is the way to go on. Night 1 of experiment 5 ran without them: an
oversight of the lead, not a decision.

**Method:** two new networks learn to play like round 2800 of night 1, one with facts, one without: 120 rounds of 400 pairs, in which round 2800 plays itself and tells
how likely it finds each option and to win (`--copy FILE`). Then both train in self-play for the same time side by side, with the settings of night 1 or whatever
experiment 8 finds better. Snapshots play each other and round 2800.

**Before it began:** the copies should be within 3 points of round 2800. Facts count as a gain with at least 53% against the network without them *and* against round
2800, 2,400 games each. Then it is repeated with another seed.

## The copies

After 46 minutes each: with facts 48.9% ±1.3 against round 2800, without them 45.8% ±1.2, which is a point more behind than it should be. Against each other they are equal:
50.3% ±1.2. So facts and no facts start from the same strength, and that is what the comparison needs.

## The training

Since no setting passed in [experiment 8](8-flat.md), both train with those of night 1. Two seeds each at once, 120 minutes, two threads for each run. Facts have
passed if both seeds win at least 53% against the plain run with the same seed, and together at least 53% against round 2800.

## Result after 120 minutes

2,400 games each, ±1.5:

| | After 60 minutes, seed 92 | Seed 93 | After 120 minutes, seed 92 | Seed 93 |
|---|---|---|---|---|
| Facts against plain | 55.5% | 53.2% | **54.4%** | **54.2%** |
| Facts against round 2800 | 51.0% | 50.4% | 52.8% | 52.7% |
| Plain against round 2800 | 44.5% | 45.6% | 45.8% | 48.0% |
| Facts against itself an hour earlier | | | 54.8% | 53.3% |

- **Facts help:** 4 points with both seeds, which agrees with the 5 points of 29 December. The first condition is met.
- **The second is missed by a hair:** 52.75% against round 2800 instead of 53%. By the rule this isn't a pass.
- **They still improve,** by 3 to 5 points in the last hour, while night 1 gained nothing measurable in its last two.
- Trick positions: 7 and 8 of 10 twins, 4 of 10 controls each. So facts don't cure the fear of untapped lands there.

**Next:** both facts runs go on for 300 minutes from 2:57 on 1 January, four threads each. A run is over early if two hours bring less than 2 points.

## The long runs

| Minutes since 2:57 | Seed 92 against round 2800 | Against itself about two hours earlier | Seed 93 against round 2800 | Against itself |
|---|---|---|---|---|
| 115 | 55.3% ±1.6 | 53.3% ±1.5 | 55.0% ±1.6 | 52.5% ±1.5 |
| 226 | 55.0% ±1.5 | **50.1% ±1.5** | 55.9% ±1.6 | 52.6% ±1.4 |

Seed 92 was stopped after 230 minutes, by the rule. Both are above 53% against round 2800 now, so facts do get past where night 1 levelled off, by about 5 points.

Seed 93 ended after its 300 minutes, with 55.2% ±1.5 against round 2800. So both have levelled off at about 55%, and the next gain has to come from something else:
the search on top ([M4](m4.md)), more varied opponents, or a larger network.
