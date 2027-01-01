# Experiment 11: do more varied opponents help?

1 January 2027, rung 1. Running.

**Why:** self-play has levelled off in every form so far: longer, calmer, with facts, and wider. And the search gains least against those who play least like the network. Whoever only
ever meets itself may learn answers to itself.

**Method:** two runs from the last network with facts, seed 93 (round 1575), side by side for 120 minutes, two threads each:

- `alone`: as before, 20% of the rounds against its own older snapshots
- `others`: the same, and 40% of the rounds against one of six: night 1 (round 2800), the network with facts of seed 92, the wide one, 2-hour network 14, `heuristic`, and `holds`

**The exam** has opponents that neither has met: the 2-hour networks 11, 12, and 13, `always`, `never`, and `search:30,attacks,blocks`. 2,400 games each, 300 against the search.

**Before it began:** `others` passes if it does at least 2 points better than `alone` on average over the six, and doesn't lose more than 3 points against `alone` itself. Then it
is repeated with another seed.

A caveat: `always` and `never` are `Heuristic` with one thing changed, and `others` trains against `heuristic` and `holds`. So these two are only partly strangers.
