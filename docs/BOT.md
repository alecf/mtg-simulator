# The bot

| Part | What it is |
|---|---|
| **[1. The brief](#part-1-the-brief)** | what the owner wants now, in the owner's words. **It decides wherever the parts disagree** |
| **[2. The 100 problems](#part-2-the-100-problems)** | what makes Magic hard for a bot; also the owner's words. A checklist for every design |
| **[3. What earlier work found](#part-3-what-earlier-work-found)** | the plan and the results from before the brief: networks, inputs, a library of rules, experiments E0 to E8 |

**To go on with the work:** say "continue bot development with an agent swarm" to Claude Code, on the branch `main`. It
follows [.claude/skills/bot-swarm/SKILL.md](../.claude/skills/bot-swarm/SKILL.md). Where the work stands is in
[BOT_STATUS.md](BOT_STATUS.md).

**What the brief doesn't mention.** It lists three bots. Since then there are two more, which are baselines and opponents
like those, not a foundation:

| Bot | Strength against `Heuristic` with real Limited decks | Where |
|---|---|---|
| The library: `Heuristic` with 14,592 learned exceptions | 52.7% ±1.0; sets never seen 51.7% ±0.6 | `playbook/library.json`, section 24 |
| The network: taught by the library, then 13 minutes of self-play | 48.5% ±1.6; sets never seen 40.0% ±1.6 | section 25. The file is only on the owner's computer, in `runs/` |

There is also a first answer to a question of the brief: a network that was *given* the odds of hidden cards didn't use
them (25.4). That is evidence for the outline, not the last word: it was tested only against opponents that hardly ever
hold a trick.

---

# Part 1: The brief

*From the owner, 29 December 2026, unchanged. Don't edit this part.*

You are a research lead in game AI. Write an outline for a project: a self-improving Magic: The Gathering bot, developed by an agentic loop that tries an idea, tests it, studies the mistakes, and repeats. Produce a plan only. Don't write the bot, and don't change any code.

## What exists
- A Rust engine that enforces the full rules, with a Python API. Nearly every tournament-legal card is playable.
- Games are deterministic from a seed, and can be copied, saved, and resumed at any decision, even mid-spell.
- The engine offers only legal choices. An answer with many parts, such as blocks, can be built in small steps (`next_picks`).
- `observe(player)` returns only what that player may see. `sample(player, seed)` returns a random full game consistent with that view.
- `simulate` and `compare` run many games in parallel, with paired luck and confidence intervals.
- Existing bots, on three simple decks:
  - Random: 160-190 games per second per core.
  - Heuristic, a one-step lookahead with a hand-written position score: 50-165 games per second per core. Won all of its 300 games per deck against Random.
  - MonteCarlo(40), which plays sampled games forward using quick rules of thumb: 0.3-0.9 games per second per core. Won 58-69% against Heuristic (each ±7 points).
  - A deck with complicated mana is slower: 24, 49, and 0.12 games per second for the three bots.
- Hardware: an Apple silicon MacBook Air. Assume no NVIDIA GPU. Rented cloud time is possible but must be justified.

If you have the repo, check these claims in README.md, docs/DECISIONS.md, `crates/sim/src/`, and `python/mtg_sim/`. If you don't, mark whatever you rely on as unverified.

**I have no confidence in the current bot architecture.** Treat those bots as opponents to beat and baselines to measure, not as a foundation. Say what you would keep, replace, or throw away, and why. Question the interface between engine and bot too: speed, observations, and how actions are represented.

## The hard part: hidden information
I don't know where to start with this, so make it the center of the outline. Explain it in plain language with small Magic examples, building intuition before any formulas. Cover at least:

1. **What is hidden**, split into separate problems: the opponent's hand, library order, their decklist, and their intentions. Which matter most, and which can be postponed?
2. **A flaw in the current sampler.** `sample` shuffles the opponent's actual unseen cards, so a bot using it effectively knows their exact decklist. It also treats every hand as equally likely, ignoring what their plays reveal. When is each acceptable, and what should replace it?
3. **Why sampling worlds and searching each one can mislead.** In each imagined world the bot acts as if it knows everything, so it undervalues bluffing, playing around cards, and gaining information. Give a concrete Magic position where this picks the wrong play.
4. **The options**, compared honestly for this project: determinized search, information-set MCTS, belief models learned from play, policy and value networks trained by self-play, regret-minimization methods, and learning from an all-seeing teacher. For each: what it solves, what it ignores, its cost here, and whether it is realistic for one person with a laptop.
5. **Measuring how much it matters.** Build a cheating bot that sees everything, and compare it with the same bot playing fairly. The gap estimates what better handling of hidden information could gain. If it is small for some decks, effort belongs elsewhere.

## Shrink the problem first
Propose a ladder in which each rung is a complete, measurable game and adds one difficulty. For example:
- goldfishing, with no opponent
- two simple fixed decks, with everything visible
- the same decks with hidden hands and known decklists
- decks with instants, tricks, and removal
- an unknown deck from a known pool
- unfamiliar decks and cards

Improve on this if you can. For each rung, give the decks or type of deck, what it teaches, what it leaves out, and the measured result that allows moving up. Name one rung to start on and defend it.

## Techniques
Consider heuristics, decision trees and boosted trees, tree search, neural networks, and combinations of them. Use each where it fits; don't include one just to include it. Break play into its different decisions (mulligans, land and mana choices, what to cast, targets, attacks, blocks, when to hold up a response) and recommend a method for each. Address:
- how to represent a position with a variable number of objects, and cards never seen in training
- how to handle huge action sets
- where a cheap model can guide or shorten an expensive search
- the simplest version that could work, and the evidence that would justify something more complex

## The improvement loop
Design a loop that a coding agent can run for many hours without fooling itself:

1. Measure the current champion.
2. Find its mistakes: replay lost games, use a much deeper search to flag decisions that cost the most, and group them into named weaknesses.
3. Choose the weakness with the best expected gain for its cost, and write a hypothesis with a predicted result.
4. Make one change.
5. Test it in stages: unit tests, a set of puzzle positions, a small match, then a full match.
6. Promote or reject it by a rule fixed in advance. Log the result either way.
7. Use what was learned to pick the next hypothesis.

Specify:
- **Statistics.** How many games are needed to detect a given gain, how to use paired seeds and swapped seats, and how to stop early without cheating. For scale, telling 52% from 50% takes about 5,000 independent games. Account for testing many ideas, some of which will win by luck.
- **Opponents.** A pool of past champions and different styles, so the bot doesn't just learn to beat its last version. Say how to detect rock-paper-scissors cycles.
- **Held-out tests.** Decks, seeds, and positions that the loop never trains or tunes on, and how to stop the agent from peeking.
- **Failure modes.** Information leaks, exploiting engine bugs, overfitting to one deck or opponent, slow bots winning only through more thinking time, and win rates hiding bad play. Give a guard for each.
- **Memory.** An experiment log, a list of failed ideas and why, and a saved copy of every champion, so a new session can continue.
- **Budget and stopping.** Limits per experiment, and what to do when progress stalls: change approach, move to another rung, or ask me.
- **What the agent may change alone**, and what needs my approval. The evaluation code and held-out tests must be off limits to it.

## What to deliver
Write one document, `docs/BOT_OUTLINE.md`, with:
1. A one-page summary: the recommended approach, the first rung, and the biggest risk.
2. The hidden-information explanation.
3. The ladder.
4. The recommended architecture, plus the strongest alternative and what evidence would make you switch.
5. The improvement loop, with its promotion rules.
6. Milestones. Each has a goal, deliverable, pass/fail measurement, rough compute cost based on the speeds above, and reasons to abandon it.
7. The first five experiments in order, each with a hypothesis, method, cost, and what each possible result would mean.
8. Open questions and decisions only I can make.

Rules for the outline:
- Look up prior work on bots for Magic and similar games (Hearthstone, poker, bridge, Stratego). Cite only sources you actually opened, and say what does and doesn't transfer.
- Separate established facts, your own estimates, and guesses.
- Take positions. When something is uncertain, name the cheapest experiment that would settle it.
- Do the arithmetic on compute. If an idea can't run on this hardware, say so.
- Be honest about how strong a bot is realistic after one month and after six.
- I study data science and know Python and basic ML, but not reinforcement learning or game theory. Define terms when they first appear.
- Keep it under 12 pages. Before finishing, reread it as a skeptical reviewer and fix the weakest section.

---

# Part 2: The 100 problems

*From the owner, 29 December 2026, unchanged. Don't edit this part, and don't change the numbers: others refer to them.*

## Appendix: 100 things that make Magic hard for a bot
The engine already handles legality. These are about choosing well. Use the list as a checklist against your design:
- Add an appendix table to the outline, outside the 12-page limit, with one short row per item: which component handles it (rules of thumb, search, learned model, belief model, or ignored), the first ladder rung where it matters, and how to test it.
- Name the 10 that probably cost the most win rate at the first rung, and the 10 that can safely wait. Defend both.
- Point out items that are really the same problem, and any important ones I missed.

### Hidden information and inference
1. The opponent's hand is hidden, and its size alone says something.
2. The order of both libraries is unknown, including your own.
3. The opponent's decklist may be unknown and must be guessed from the cards seen.
4. Which lands they play reveals their colors and likely deck.
5. Untapped mana suggests what they could cast right now.
6. What they didn't do is evidence: no play on turn three, no block, no counterspell.
7. Some cards are known: revealed, returned to hand, or put on top of a library. They must be tracked until a shuffle or an unseen move.
8. Scry, surveil, and searching give one player private knowledge of a library.
9. Face-down cards could be many things, and mana and timing narrow them down.
10. Your own plays leak information, so the order of plays and which land you show matter.
11. Bluffing: attacking into a bigger creature, or leaving mana up with nothing to cast.
12. The opponent has beliefs about your hand, and good play uses them.
13. After sideboarding, both decks have changed in unknown ways.

### Randomness and probability
14. Drawing outs: the chance of finding an answer in the next one, two, or three turns.
15. The chance of hitting the next land drop, and in the right color.
16. The chance the opponent holds removal, a counterspell, or a board wipe, given everything seen.
17. Lucky wins and losses are common, so one result says little about whether a decision was right.
18. Variance itself is a choice: take risks when behind, avoid them when ahead.
19. Card draw, scry, and shuffling change the odds, so when to use them matters.
20. Some effects are random by themselves: coin flips, dice, random discard, cascade.

### Mana and resources
21. Which land to play, given this turn's needs and those of the next few turns.
22. When to play tapped lands so that they cost the least tempo.
23. Which lands to tap, so that the right colors remain for a second spell or a trick.
24. Using all available mana each turn, against holding some back for a better play.
25. Planning several turns of spells as one sequence, not turn by turn.
26. When to use one-shot mana such as Treasures or rituals.
27. How large to make X, or whether to wait for a bigger one.
28. Whether to pay for kicker or another optional cost now, or cast the cheap version.
29. Choosing between alternative costs, such as evoke, flashback, or a cost paid in life or cards.
30. Life is a resource: paying it is often right, until suddenly it isn't.
31. The graveyard is a resource: fuel for some decks, and a target for others.
32. Whether to hold extra lands, for bluffing, discard costs, or landfall.
33. When to sacrifice a permanent, and which one is least valuable now.

### Sequencing and timing
34. Order of spells in a turn: draw first for information, or act first while it's safe.
35. Casting before combat or after, which trades information for impact.
36. Acting at the end of the opponent's turn, to give them the least chance to react.
37. Holding priority or letting something resolve first.
38. Responding now, or waiting for a better target.
39. The stack resolves last in, first out, so plans must be built backwards.
40. Baiting a counterspell with a lesser threat before the important one.
41. Removing a creature in response to an Aura, Equipment, or pump spell, for a two-for-one.
42. Ordering your own simultaneous triggers for the best result.
43. "Next end step" and "until your next turn" effects reward exact timing.
44. Playing a land before or after a spell that draws, searches, or shuffles.
45. When to crack a fetch land or use another shuffle, given what is on top.
46. Once-per-turn and sorcery-speed abilities compete for the same window.
47. Skipping a legal play because it will be stronger next turn.

### Combat
48. The number of possible attacks grows exponentially with the number of creatures.
49. Possible blocks grow even faster, because several creatures can block one attacker.
50. An attack is only as good as the opponent's best block, so it needs lookahead.
51. Tricks on either side can reverse any combat, before or after blocks.
52. Attacking taps creatures, so the counterattack must be survivable.
53. Racing: compare both clocks, including lifelink, evasion, and burn.
54. Recognizing lethal damage, including tricks, pump, and non-combat damage.
55. Recognizing that the opponent has lethal next turn, and defending in time.
56. Choosing which trades are good, given life totals, card quality, and tempo.
57. Dividing damage among blockers, with deathtouch, trample, and shrinking effects.
58. First strike, double strike, and regular damage happen in separate steps.
59. Evasion and blocking restrictions change which creatures matter at all.
60. Choosing between attacking a player, a planeswalker, or a battle.
61. Chump blocking: when to start, and with what.

### Judging a position
62. Card advantage, tempo, life, and board presence can't be reduced to one fixed exchange rate.
63. A card's value depends on the matchup: a removal spell is dead against a creatureless deck.
64. A card's value depends on the turn: a cheap creature is great early and poor late.
65. Synergies make two weak cards strong together, so values can't simply be added up.
66. The same life total can be safe against one deck and nearly dead against another.
67. Static effects change the value of everything else on the board.
68. Engines that pay off over many turns look bad to a shallow search.
69. Knowing who should attack and who should defend, and when those roles swap.
70. Inevitability: who wins if the game goes long, and so who must hurry.
71. Threats that must be answered at once, against those that can be raced or ignored.
72. Using premium removal now, or saving it for something worse.
73. Overextending into a board wipe, or playing too cautiously around one.
74. Playing around a card has a price, and is only right if it is likely enough.
75. Playing to your outs: when losing, assume the one draw that wins and plan for it.
76. Knowing when a game is practically won, and closing it safely.

### Size and shape of the decision space
77. One turn can contain dozens of small decisions that only make sense as a single plan.
78. The number and kind of legal actions change at every decision, so there is no fixed action list.
79. Targets, modes, X, and payments multiply into huge numbers of versions of one spell.
80. Most priority passes don't matter, but a few decide the game, and they look alike.
81. Many different action orders reach the same position, which wastes search.
82. Loops and combos: finding them, choosing how often to repeat, and not looping pointlessly.
83. Both players act during each turn, so search can't simply alternate moves.
84. The board can grow to dozens of objects, each with counters, attachments, and effects.
85. Copying, stealing, and transforming change what a card is and who benefits.
86. Extra turns, extra combats, and effects that change turn structure break fixed-depth lookahead.
87. Games vary widely in length, so credit for a win is spread over very different numbers of decisions.

### Breadth and generalization
88. There are more than 30,000 different cards, most of which any training run will see rarely or never.
89. Card text matters: similar-looking cards can play very differently.
90. New sets keep adding cards and mechanics, so a bot tied to card names goes stale.
91. Aggro, control, combo, and midrange decks need different strategies from the same bot.
92. The bot has to work out its own deck's plan, not just play good cards.
93. Alternative ways to win, such as poison, decking, and combos, make life totals misleading.
94. Formats differ in life totals, deck size, and number of players. Multiplayer adds politics and threat assessment.

### Before and between games
95. Mulligans: judging a hand by lands, colors, curve, matchup, and who goes first.
96. Which cards to put on the bottom after a mulligan.
97. Choosing to play first or draw first.
98. Sideboarding: what to bring in, what to take out, and what the opponent will do.

### Learning and evaluation
99. Matchups aren't transitive: A beats B, B beats C, C beats A. One strength number can mislead, and a win rate mixes deck strength with skill.
100. A mistake may only be punished many turns later, or never, so finding which decision lost the game is a hard problem in itself.

---

# Part 3: What earlier work found

Everything that was in this file before the brief, with its old section numbers, because code and other documents refer
to them. **Don't read it from top to bottom.** Most useful: 7 (combo decks), 12 (traps), 16 (experiments), 18.2
(safeguards, still in force), 22 and 25 (the network and its inputs), 24 (the library).

Its results are measurements. Its plans, verdicts, and decisions are open again wherever the brief asks the question
anew, for example whether the bot should search.

## Where the earlier work stood

State on 29 December 2026, evening. For whoever goes on, person or agent.

**What there is:** the engine plays real decks from 19 sets with a network on both sides, some 200 games per second.
The network learns by self-play, or from recorded games. Checks, exams, and a program to compare designs are there
(section 18 has the commands).

**There are two bots now.** The *library* (section 24) is `Heuristic` with 14,592 learned exceptions, grown by a loop.
The *network* learns from nothing but winning. The library is stronger today, the network improves much faster.

**How strong they are:** the library wins 53% against `Heuristic`. The best network before section 25 won 41% after 26 minutes of
teaching and self-play. With the inputs of section 25 and the library as its teacher, it wins **48.5%** (sets never
seen: 40.0%) after 15 minutes, and 45% against the library. The gate of phase 0 is met (tiny problem solved, no leaks,
over 100 games per second). Phase 1 needs 75% against `Heuristic` and 60% against `MonteCarlo(40)`: far away.

**First, about five minutes:** `git log -5`, section 2.4 (walls), 18.2 (safeguards), 22 (the network), then
`uv run --group bot python -m mtg_bot.check`. `data/` and `runs/` aren't in the repository: on another computer, get
the decks with `python -m mtg_bot.data FDN` and so on, and record games with `thin.py`.

**What was next, in this order.** Not a list of tasks any more: Part 1 comes first. It is material for the outline's
first experiments.

| # | Task | Done when |
|---|---|---|
| 1 | **Make the gym demand attention to hidden cards** (25.4): opponents that keep mana open and use tricks well, more decks with instants. The odds are in the inputs and right, but the network ignores them | the network without the odds loses against the whole one |
| 2 | **Teach for longer from games of the library** (`--recording library --parts facts`). Section 22: more learning brought more than the better design. 100,000 games instead of 30,000 (about 30 minutes with `thin.py`), and as many batches as it takes until the loss for new games stops falling | the curve is flat, and `warm.py` keeps the best |
| 3 | **A long run** from there or from the network of E8, with all 15 sets, `--pairs 400 --trace 0.9 --top-rate 0.0003 --magnet 0.1`. Over 60 minutes needs the owner's yes, and a change of `MOST_MINUTES` in `runs.py` | exam every hour, still rising or not |
| 4 | **Larger rounds as it gets better** (22.1: noise). 800 games a round against 2,400, same time | crutch test |
| 5 | **Test the parts of section 22 again**, since learning is 2.5 times faster (section 23): `--parts bonds,pair` first, then with `nodes,which` | wins more than half against the simple network after the same time, two runs |
| 6 | **About six crashes of the engine in 10,000 games**, "no such object", always with a Secrets of Strixhaven (SOS) deck. `leaving` in `event.rs` is asked to move something that is gone already. `mtg-bot play` prints `BROKEN: game N of seed S, DECK against DECK`, counts it as a draw, and goes on | a rules test that fails before and passes after |
| 7 | **Armies of thousands:** `limits` in `combat.rs` is about cubic. Then the stop at 500 permanents can go | the game of E3 ends in seconds |
| 8 | **Take down the wall of paying by hand** (2.4), then the ladder of section 7 | |

**Known and not repaired:** blocks are still the weakest kind of choice. The report by worst tenth of decks (section 11)
isn't there. `check.py` measures strength with three small decks only. There are decks for NEO that nothing uses.
`./verify` ends with two failures in `python/tests/test_moxfield.py`: a private file of the owner that isn't in the
repository; they were there before this work.

**With a swarm:** section 21. Number 2, 6, and 7 of this list can be done side by side by different agents, but only
one of them may train at a time.

---

## 0. How to use this document

Much of this will turn out to be wrong, so it is made to be rewritten.

| Part | Sections | Changes |
|---|---|---|
| **Where the work stands and what to do next** | Start here | At the end of every session |
| Goal and rules of evidence | 1, 2 | Rarely, and only by a decision of the owner |
| **Ideas on trial** | 4 | **After every experiment.** It is also the register of techniques |
| The bot, the gym, the training | 5 to 10 | When an experiment shows a part to be wrong |
| Order of work | 14 | After every gate |
| Registers: hypotheses, experiments, decisions | 15 to 17 | After every experiment |
| The network: flaws, designs, costs, comparisons | 22, 23 | When a design is tested |
| The library of rules, and the loop that grows it | 24 | After every few rounds of the loop |
| What strong players work out, as inputs | 25 | When an input is added or tested |

**The one rule:** an experiment isn't finished until this file has changed. If a result contradicts a section, rewrite
the section and don't add a note below it.

**Where a claim comes from:** **[M]** measured here. **[P]** published by others, mostly read as extracted summaries
(section 19). **[E]** an estimate from other numbers. **[H]** a hypothesis, to be tested.

---

## 1. The goal

**Win as many games as possible.** One against one first, all formats in the end, against the best opponents we can
find.

Understanding Magic isn't the goal. It is what winning will demand, since nobody wins with a deck whose point they
miss. So we don't build understanding in, and don't grade it. We build a situation in which a bot that lacks it loses.

Two consequences that the first version got wrong:

- **Memory is allowed.** The best players know the cards, the decks, and the matchups by heart. A bot that knows a
  card from a million games should use that. Coping with new cards is a strength as well, but not a matter of purity.
- **Preparation counts.** Much of what a strong player knows about a game is worked out before it: which deck, what it
  is for, what the others bring. The bot may spend hours of computing on that (5.3).

| Level | Measured by |
|---|---|
| 0 Legal | done: the built-in agents |
| 1 Beats rules of thumb | clearly beats `Heuristic` and `MonteCarlo(40)`, with decks it didn't train on |
| 2 Beats other engines' bots | matches against the AI of Forge or XMage |
| 3 Good person | even with experienced Limited players |
| 4 Strong person | even with players who win far more than most |
| 5 Best | wins a fixed series against top players |

**How realistic?** Levels 1 and 2 have been reached on a desktop: MagicLP, 1.8 million parameters and 16 CPU cores,
wins 66% against Forge's AI [P]. Superhuman play with hidden information exists in Stratego, for under $8,000 [P], and
in fog of war chess [P]. For Magic, nobody we found has shown level 3 or more, and what we read of MagicLP doesn't
mention combo decks. Level 5 in one format is plausible. Level 5 in all of them is open research.

---

## 2. Rules of evidence

### 2.1 The bitter lesson, used honestly

The lesson, in short: methods that get better with more computing, which are learning and search, have beaten methods
that build in how people think. Built-in knowledge helps at first, then becomes a ceiling, and its upkeep takes the
time that the general method needed.

Two things keep it from being the whole answer here:

- **We don't have endless computing.** KataGo reached the strength of an earlier Go program with about 50 times less
  of it. Most of its improvements were general, but inputs made for Go were worth a factor of 1.55, and predicting who
  owns which point, 1.65 [P]. Knowledge can buy a factor. It rarely raises the ceiling.
- **Nothing is free of knowledge.** The engine, the list of legal choices, and the decks we train with are all ours.
  The question is *where* knowledge goes.

### 2.2 Shape the gym, not the brain

| Where knowledge goes | Allowed? | Why |
|---|---|---|
| **The world:** rules, decks, opponents, where games start | Yes, freely | more computing makes more of it |
| **The structure of the problem:** order of cards in hand doesn't matter, what is hidden stays hidden, one's win is the other's loss | Yes | true, not an opinion |
| **Facts the engine knows:** legal choices, spells cast this turn, who dies in this combat | Yes, if it pays for its time | exact, only saves learning it |
| **What follows by arithmetic:** clocks, odds of a draw, how likely a trick is | Yes, since 29 December (owner). Section 25 | says what is so, not what to do. Can be ignored |
| **Opinions:** what a plan is, what matters, which role to play, in which order to learn | **Only after it has beaten the plain version** | this is where the ceiling comes from |

### 2.3 The burden of proof

The **plain version** is the starting point of everything: one network, everything visible as input, winning as the
only reward, playing itself. Whatever we add has to beat it.

**The crutch test.** With and without the addition, the same total computing including what the addition itself costs,
at least three runs each, at two sizes: small, and four times as large.

| Its lead at the larger size | Verdict |
|---|---|
| holds or grows | keep it |
| shrinks | a crutch: use it early, and plan its removal |
| there is none | out, however sensible it sounds |

### 2.4 Defaults, never walls

The bot may have shortcuts, but must be able to overrule each of them. An option that we removed because it is "never
right" is a game that it can't win.

**The walls that stand today** are all in `is_offered` and `is_payment` of `crates/bot/src/play.rs`. Each was put there
for a measured reason, and each has to go or be shown harmless in phase 1:

| The bot can't | Why it is there | What it costs |
|---|---|---|
| choose which mana pays | the engine's autotapper does it | plays that need a certain land left, and all decks with rituals |
| make mana while nothing asks for it | was two of three decisions, nearly always useless | mana before a spell that empties one's hand or lands |
| begin the same spell a fourth time in one step, after it was taken back three times as unpayable | a player that is losing learned never to finish the game | nothing known |
| play on once there are more than 500 permanents (`Terms::permanents`): it counts as a draw | one game with 2,952 tokens took over 12 minutes | wins of decks that make endless tokens |

---

## 3. Where we stand

Measured on 29 December 2026 on an Apple M5 (4 fast and 6 efficient cores, 32 GB), by processor time. The second column
is from a quiet computer; the first and `MonteCarlo` were measured while other tests ran, and are likely better.

| Per core [M] | Simple decks (`README.md`) | Real Limited decks |
|---|---|---|
| `Random`, games per second | 160 to 190 | 72 (games of 43 turns) |
| `Heuristic` | 50 to 165 | 43 (games of 18 turns) |
| `MonteCarlo(40)` | 0.3 to 0.9 | 0.11 |
| Turns per second, `Random` | | about 1,400 |
| Decisions of a game, both players, without forced ones | | 220 to 410 (6 games) |

- Of 1,855 decisions in those 6 games, **73% were about priority**, with 4.5 options on average, and 18% about mana.
  Single choices are small. Their sequence is long.
- **With a network on both sides, all cores together: 150 to 200 games per second** with real decks.
- The time of the engine is spread thinly: nothing in the profile stands out, so there is no quick gain left.

**A combo deck as a test:** 62 cards, no creatures, 24 cards that replace themselves, 8 rituals, Pyromancer Ascension,
and Banefire, Empty the Warrens, and Grapeshot to win [M].

| Pilot | Opponent | Result |
|---|---|---|
| `Heuristic` | does nothing | wins on its own turn 25 on average (1,000 games) |
| `Heuristic` | a simple red deck, also `Heuristic` | **wins 0.6%** (1,000 games, 95% interval 0.3% to 1.3%) |
| `MonteCarlo(40)` | does nothing | wins on turn 21 on average (16 games) |

In 300 games against nobody, `Heuristic` **didn't cast a single ritual**. It is the bitter lesson in small: `worth.rs`
is our opinion of what matters, and this deck is outside of it. Looking further ahead with the same opinion hardly
helped.

---

## 4. Every idea on trial

**Keep**: in the plain version. **Change**: in it, in another form. **Tool**: not in the bot, but useful to us. **Earn
it**: has to win the crutch test. **Out**: dropped, with the reason. Nothing is deleted.

### 4.1 Inside the bot

| Idea of the first version | For it | Against it | Verdict |
|---|---|---|---|
| **A game plan with named fields** (routes, needs, posture) | readable; could guide a bot that explores badly | a bottleneck: the bot can only think what we made a field for. Its errors are passed on, and it is trained for something other than winning | **Out.** The whole decklist goes into the network. The plan is whatever it makes of that. Returns only on the last rung of section 7 |
| **Reading what cards want and provide** | exact, costs no training | our theory of synergy. Misses what needs several steps, and combinations nobody thought of | **Tool**, at most for proposing decks to train with |
| **Prices** of a card, a turn, a point of life | nice to look at | the answers come from the bot's own value model, so it can't learn anything from them that it doesn't know | **Tool** for finding errors |
| **Counted quantities as inputs** | some can't be seen on the board at all | a list chosen by us grows, and hides what we forgot | **Change.** Three kinds, see 5.2: state is a must, calculations have to pay for themselves, opinions are out |
| **Cards only by definition, never by identity** | works with new cards | gives up memory. MagicLP uses card features *plus* a learned correction for each card [P], and its specialist beats its generalists on its set | **Change.** Both, with the correction left out at random in training, so that the bot can do without it |
| **Sums over objects, no attention** | fast; attention brought MagicLP nothing [P] | sums can't tell which creature blocks which [M] | **Keep**, for now. Relations, a comparison of an option's objects, and attention all predict better, and lose in self-play for the same time, because learning gets slower (section 22) |
| **Beliefs as a part of their own** | people think that way | a network that sees what happened can do this inside. MagicLP gained nothing [P] | **Change.** Exact odds as inputs instead of a learned guess (25.2). They are right, and not used yet (25.4) |
| **Value model with extra outputs** (length, final life) | true answers for free; worth a factor of 1.65 in Go [P] | extra outputs for hand and next action did nothing for MagicLP [P] | **Earn it.** Early and cheap to test |
| **Rules that answer trivial decisions** | 73% of decisions are about priority | "trivial" is an opinion, and a wall | **Change.** Only forced choices are skipped. For the rest the network has to be fast |
| **The engine's autotapper pays** | saves most of the 18% of decisions that are about mana | which mana is left decides games with rituals | **Change.** Default, with "pay by hand" as an option that the bot can choose |
| **Deliberately small network** | many games | may only be right for little computing | **Change.** Measured, not decided (section 9) |

### 4.2 How it is taught

| Idea of the first version | For it | Against it | Verdict |
|---|---|---|---|
| **Six stages of learning** | sounds like how people learn | our guess at the order. Each change of aim makes it forget, and each stage needs its own tuning | **Out.** One run, one aim. Difficulty adjusts itself (section 6) |
| **Reward for progress toward a plan** | speeds up learning; in theory it doesn't change the best play | in practice it has weights, thresholds, and a schedule, all ours, and gets exploited | **Out.** Win or lose |
| **Practicing goals** ("nine spells this turn") | explores where winning is too rare to learn from | the list of goals is ours, and most of what is practiced never wins | **Earn it.** Rung 4 of section 7 |
| **Starting close to the win** | turned a hopeless search in one Atari game into a record; failed in two others [P] | positions we build teach our combos | **Change.** Start from the bot's *own* wins, some steps back. Rung 2 |
| **Decks built around an idea** | random piles teach nothing | our ideas only | **Change.** Real decks, changed at random, chosen by how much is learned from them (6.1) |
| **Imitating people** | sensible play at once | 17lands has no order and no targets, only Limited, and people are a ceiling | **Tool.** Decks, and a yardstick. Rebuilding whole games is out unless a warm start proves to matter *and* `Heuristic` is too poor for it |
| **Copying `Heuristic` first** | MagicLP's early runs from nothing failed, those from a copy worked [P] | it never casts a ritual, so a copy hardly ever tries one | **Change.** Short, with a floor under the chance of each option. Always beside a run from nothing |
| **Player skill as an input; human weight fading by a schedule** | | more knobs for something that disappears | **Out** |
| **Error book sorted by pattern** | aims at weaknesses | the patterns are ours | **Change.** Practice more where the bot was most surprised. In another field, choosing levels that way brought 76% [P] |
| **A list of patterns to teach** | a check that nothing is missing | teaching to the list | **Out** of the process |
| **A league of opponents** | guards against going in circles | no gain for MagicLP [P]; costs games | **Earn it.** Start with a few past versions |
| **Language models as builders:** find bugs, run experiments | built a bot near the top of Hearthstone Battlegrounds [P] | will fool any exam that can be fooled | **Later**, once the exams are solid. It is a way to use computing, and so on the right side of the lesson |

### 4.3 How it is judged

| Idea of the first version | For it | Against it | Verdict |
|---|---|---|---|
| **First gate: judging boards of unseen sets** | tests whether patterns carry over | we would go on to self-play whatever came out. A gate that changes nothing isn't one | **Out** as a gate |
| **Whole sets never trained on** | shows memory against understanding | costs strength for good | **Change.** Each new set is an exam on the day it appears, and training material the day after |
| **Agreement with strong people** | tells direction early | rewards being human, and punishes being better | **Tool**, up to level 3 |
| **Puzzles** | exact | easy to train for by accident | **Tool:** an alarm when something breaks. Never chooses between versions |
| **Subtracting luck from results** | far fewer games | between bots, 10,000 games take about a minute | **Later**, for games against people |
| **Plan tests** (the wrong plan, no plan) | shows whether the deck is understood | | **Tool.** Show the bot the wrong decklist: if it plays as well, it ignores its deck |

### 4.4 Two large ones

**One bot for everything?** The first version wanted a single bot that plays each deck. The strongest player isn't
that. It is a broad base that then *practices* for one deck and one field (5.3). In MagicLP, the bot for one set beats
those for six and fourteen sets on it, 55 to 45 and 53 to 47 [P].

**Search.** Not now: that stands. But it has to be said plainly what this means for a goal of best play. Search is one
of the two things that turn computing into strength, and both superhuman bots for games with hidden information that
we looked at use it while playing [P]. In one study with the board game Hex, ten times more training could be replaced
by about fifteen times more thinking [P]. The first version wanted to decide by sorting mistakes, which is again our
opinion. Better: **measure the exchange rate** once there is a good bot (9.3). Until then it only means that copies of
the game stay cheap and that the value model can judge any position.

---

## 5. The bot

### 5.1 One network

```
  my whole deck ────────┐
  cards still in it ────┤
  the board, all zones ─┤                       ┌──► a score for each legal option  ──► play
  what has happened ────┼──►  ONE NETWORK  ─────┤
  what I know of theirs ┤                       ├──► chance of winning
  the options now ──────┘                       └──► extra outputs, if they earn their place
```

- **Nothing between input and choice has a name that we gave it.** If the bot needs a plan, it will form one, because
  the deck is in view at every decision and only winning is rewarded.
- **Options are scored, not numbered.** The network scores what `Decision::next` offers. New cards need no new
  outputs.
- **Reading the deck costs almost nothing.** Cards and decks are read once and stored. At each decision, only what
  changed is read again.
- **To look inside** we train small readers beside it ("how many turns does it think it has?"). They never feed back
  into it.

### 5.2 Inputs

| Kind | Examples | Rule |
|---|---|---|
| **State that the board doesn't show** | spells cast this turn, land played, cards drawn, what was revealed, what happened in which order | **Must be in.** Without it, no network can play well |
| **What can be calculated** | what can be paid for, who dies in this combat, clocks, odds | in, as the part `facts` (section 25). It paid for its time: 55% after equal self-play |
| **Opinions** | tempo, role, threat, "is a combo deck" | never |

- **Cards:** the definition, read by a small network once per card, plus a learned correction for each known card. The
  correction is left out at random. New cards simply don't have one. How it is read: 22.
- **What belongs together:** who blocks whom, what is attached to what, what is aimed at what. It is written down
  with each step, and the network can use it (`--parts bonds`), but doesn't by default (22.4).
- **The opponent's deck:** shown fully, partly, or not at all, at random. So one network plays with open decklists, in
  known fields, and blind.
- **History:** the last events in order, as a first try. Whether a memory over the whole game is worth its time is
  open. In Stratego it wasn't [P].

### 5.3 Before the game

Four things that a strong player does before sitting down, and what they are here:

| Player | Bot | When |
|---|---|---|
| Years of practice | training on many decks | once, always going on |
| Studying a list | reading the deck into the network | at the start of a game, in a moment |
| **Testing for an event** | **more self-play with this deck against the expected field** | **hours before a match** |
| Choosing what to bring | playing many decks against the field, and taking what wins most | days before |

The third is where understanding a strange deck may come from when the broad training wasn't enough: the bot doesn't
have to see through a new combo at a glance if it may practice for an hour. It is also the easiest to test (G7).

### 5.4 During the game

- What the deck wants and what the board demands meet in the same network, at each decision. Nothing has to be handed
  over, and no plan has to be kept or revised by a rule.
- Hands, mulligans, scrying, sideboarding, and draft picks are decisions like the others, and get no systems of their
  own.
- Between games of a match, what was seen stays in the input.
- Later perhaps: thinking time (9.3).

---

## 6. The gym

This is where our knowledge of Magic belongs. The bot becomes what its games demand. **If a kind of deck, opponent, or
trick doesn't occur, or never wins, the bot won't learn it, whatever its design.**

### 6.1 Decks

| Source | Gives |
|---|---|
| **Game data of 17lands, all 38 sets** | the real decks of a very large number of games. The best thing in it for us: what people really bring |
| **Constructed lists** | decks that aren't fair. Needs a source that allows it |
| **Changed decks** | a few cards exchanged, kept if they win or if something is learned |
| **Decks from all cards** | later, against memorizing |

- **Not chosen by us.** Decks and pairings come up more often the more the bot was surprised in them, and the longer
  they weren't played. A share is always drawn evenly, so that nothing disappears.
- **Hopeless pairings teach little.** Where one side wins 95%, play fewer.

### 6.2 Opponents

Mostly the current version against itself. About one game in five against an older one. Exploiters, trained only to
beat the current one, as an exam first, and as opponents if they find something.

### 6.3 Difficulty that adjusts itself

A deck that loses every game teaches nothing, and a beginner with a combo deck loses every game. So a part of the
games has a handicap: an older opponent, or a different starting life, set by itself so that both sides win about
half. As the bot improves, the handicap disappears without anybody deciding it.

### 6.4 Where games begin

Mostly at the beginning. Some from the middle of the bot's own games, chosen like decks: where it was surprised.
**Such starts are marked in the input,** because they give away something about hidden cards [P].

---

## 7. The hard case: decks with one strange way to win

The question that decides how much of our thinking the bot needs. The plain version may fail here, for reasons that
are well known:

- **The reward misleads.** A ritual without a finisher makes a game worse. So does milling yourself, or giving the
  opponent life. Early on the bot learns, correctly, not to do that.
- **Many right steps in a row.** If each of ten steps is tried rarely, all ten together never happen.
- **A poor win hides the good one.** Two goblins on turn four win now and then. That is enough to stop looking.

**The ladder.** Each rung has more of our ideas in it than the one before. Start at the bottom, give each the same
computing, and **stop at the first that works.**

| Rung | What is added | How much of it is our opinion |
|---|---|---|
| **0** | nothing: the plain version, with such decks among the others | none |
| **1** | difficulty that adjusts itself (6.3) | none |
| **2** | starts from the bot's own wins, some steps before the end, going back as it succeeds | hardly any |
| **3** | extra outputs: how many spells, cards, creatures there will be some turns from now | which things are predicted |
| **4** | practicing goals about such numbers, with failed tries counted as tries for what was reached | which goals |
| **5** | plans from reading the definitions, as goals for rung 4 | the whole theory of the first version |

**What "works" means:** at most 5 points behind a bot trained for a long time on that deck alone, against the same
opponents, with several decks that weren't used for development. The deck of section 3 is for development only.

**If even the specialist fails** with a deck, the broad bot isn't at fault. Then the ladder is climbed for the
specialist first, since that is cheaper.

The owner's examples (emptying your own library, giving the opponent life, two decks with the same cheap spells and
opposite aims) are good test cases for exactly this. They say what must come out, and not how.

---

## 8. Training

- **Reward:** 1 for a win, 0 for a loss, half for a draw. Nothing else. No discount for time.
- **Method:** plain policy gradients with a brake (each update may change play only so much), and a pull toward
  variety that becomes weaker. In a comparison of over 7,000 runs, such methods did at least as well as those made for
  hidden information [P].
- **Credit over long games:** a game has 200 to 400 decisions. The value model carries the result back. Its quality
  decides how fast anything is learned, so it is the first place to look if learning is slow.
- **Decisions aren't equal.** Most are "pass". Learn more from the surprising ones: the Stratego bot used only the
  most telling quarter, and each round took 2.5 times less time [P].
- **A value model that sees everything** may help in training, since it only judges. It never plays. Earn it.
- **Settings to start from** are those that MagicLP published for Magic [P]. Search for better ones only by the runs
  of 9.1.
- **From nothing or from a copy:** both, side by side, at each larger size, until one wins clearly.

---

## 9. Computing

If the lesson holds, this section decides more than section 5. **The plan is good if ten times more computing would
make the bot much better without any new idea.**

### 9.1 A ladder of sizes

Train at 1, 4, and 16 times the computing, with networks of three sizes, before any clever idea. In Hex, strength grew
evenly with each factor of ten, and small runs predicted larger ones [P]. If that holds here, we get:

- a forecast of what more computing would bring, before paying for it
- the right size of network for each budget
- a line that each new idea has to lift, and not only a point

If strength stops growing, no idea about Magic helps until we know why.

### 9.2 Games per second come first

| Games with real decks and the small network | |
|---|---|
| On this Mac, all cores, playing only [M] | 150 to 200 games per second, **13 to 17 million a day** |
| Learning from them [M] | 1.6 times as long as playing with the simple network, 4 times with all parts of section 22. **So learning is what has to become faster** |

For comparison: the Stratego bot needed about 160 million games [P], so about three weeks here at this rate, if a
game of Magic teaches as much. An early version of MagicLP trained for about 12.5 hours on 16 cores [P].

1. **Stay in Rust** for everything that happens at each decision. Today, Python agents go through JSON.
2. **Ask the network for many games at once.**
3. **Make the engine faster with real decks.** Profile first. It may be worth more than any idea in section 4.
4. **Rent processor cores before graphics cards.** With a small network the games are the bottleneck, and they run
   side by side without limit.

Judge everything by **strength per hour**, never by strength alone.

### 9.3 Training or thinking?

At the end of phase 3, measure once: how much does the bot gain by thinking longer, with the simplest method there is,
and how much by putting the same computing into training? Until then we don't build or design a search. After it, the
number decides and not a feeling.

---

## 10. Data from people

Its part is smaller than in the first version, because it can't teach the best play. Still a good starting point,
above all for decks.

| Files of 17lands [M] | Number | Sets | Premier Draft files, packed | For us |
|---|---|---|---|---|
| **Game data** | 143 | 38 | 1.8 GB | **decks to train with**; a warm start for reading decks; how strong a deck is with people |
| **Replay data** | 115 | 30 | 11.2 GB | a yardstick up to level 3; which hands people keep |
| **Draft data** | 76 | 37 | 5.8 GB | drafting, much later |

- **Game data** has one row per game: deck, sideboard, opening hand, cards drawn, result, and how often the player
  wins. **Replay data** adds what each player did in each turn, without the order, most targets, and the opponent's
  hand.
- **For phase 1, the game data of one set is enough:** about 60 MB.
- Licence: CC BY 4.0. Name the source. Their guidelines (read on 29 December 2026) ask not to scrape the site, and
  welcome the use of these files. The owner allows any amount that training needs.
- `python -m mtg_bot.data FDN DSK` fetches a set once and takes 1,000 decks from it at random, one per draft: half to
  train with, half only for exams.

**A warm start from game data** (guess a hidden card of a deck; predict the result from deck and hand) is cheap and
has the right form: general, no opinions, and more data makes it better. It has to win the crutch test like everything
else.

**Traps:** cards drawn in long games look better or worse because of the length. Kept hands were chosen. Good players
draft better decks. Rows of one draft belong together: never split them between training and test.

---

## 11. Exams

**What chooses between versions is only this:** games won against a fixed group of opponents, with decks it didn't
train on, averaged over decks, with the worst tenth of the decks shown beside it. The rest is for finding errors.

| Exam | Chooses? | Asks |
|---|---|---|
| **The fixed group:** `Heuristic`, `MonteCarlo(40)`, chosen past versions, later the bots of other engines | **yes** | stronger? |
| An exploiter with fixed computing | from phase 4 | how much can a specialist win against it? |
| **The newest set**, before training on it | no | does it cope with new cards? |
| The wrong decklist | no | does it use its deck? |
| Puzzles, agreement with people, looking inside | no | is something broken? |
| **People** | phase 4 | the goal |

- **Games are cheap, runs are not.** Between bots, ±1 point takes 9,604 games, which is about a minute. But two runs
  that differ only in the seed can end several points apart. So: at least three runs before believing a difference,
  and no conclusion from one.
- **Both seats:** the same decks and shuffles with seats swapped.
- **Against people:** decks given to both, seats swapped, a protocol fixed before. 400 games are needed to show a true
  55%, and fewer if luck is subtracted. Start with the owner in the playtester. Let them play the same version often:
  finding holes is the purpose.

---

## 12. Known traps

The usual ways in which such projects fail, and how each would look here.

| Trap | Here | Guard |
|---|---|---|
| **A measure becomes the target** | better at puzzles, worse at Magic | only the fixed group chooses, and it gets new members |
| **Something leaks** | numbers of objects, order of a list, or shared luck give away hidden cards. A Hearthstone bot seemed 23.6 points better because of copied luck [P] | exchange what is hidden: each decision has to stay the same. The engine tests its own agents that way |
| **The world is exploited** | one wrongly made card wins everything | look at the ten strangest cards each week. Strange means a bug until shown otherwise |
| **Going in circles** | beats the last version, loses to the one before | play against all past versions |
| **Variety dies too early** | always the same opening, options with no chance at all | watch it as a number. Weaken the pull more slowly |
| **It learns to pass** | most decisions are "pass", so a network that always passes looks right most of the time | learn from surprise, judge by wins |
| **A copy inherits blindness** | rituals are never tried | floor under each option, a run from nothing beside it |
| **Fitting to the opponents** | wins against one bot only | new opponents, exploiters |
| **Forgetting** | new sets push out old decks | always an even share of all decks |
| **Learning from chosen data** | 17lands: who played, which hands were kept | use it for decks, not for what is right |
| **Luck of the seed** | an idea looks good once | three runs |
| **Knobs** | each idea brings settings that need tuning | count them as its cost |
| **Growing complicated** | ten ideas, each a little useful, nobody knows which | twice a year: take each out, one by one |
| **Falling for one's own plan** | this document | the crutch test, and section 0 |

---

## 13. What the engine needs

| Need | Why | Phase |
|---|---|---|
| A profile with real decks, and what follows from it | games per second decide everything | 0 |
| An agent with a network in Rust, for many games at once | without it no self-play | 0 |
| State that the board doesn't show, in one go: counts and the last events | 5.2 | 0 |
| "Pay by hand" as an option beside the autotapper, in simulations | defaults, never walls | 1 |
| Starting from any moment of an earlier game | copies and saving do this already. Needs an archive | 2 |
| Different starting life for each player | handicaps (6.3). There is one number for all today | 2 |
| Matches with sideboards | Constructed | 4 |
| "Do this 40 times" | loops cost a decision for each step today (`DECISIONS.md`) | 4 |
| Worlds that don't know the opponent's deck | `sample` shuffles their real cards. Matters only for thinking ahead | only if 9.3 says so |

General functions only, nothing special for the bot, a tag and a test for whatever touches a rule, and `./verify` as
always. **An error in the engine becomes a strategy.**

---

## 14. The order of work

Phases are for *us*: what we build, and how large. The bot has one aim from the first day to the last. Gates have
fallbacks, and no phase is repeated with more hours in the hope that it helps.

### Phase 0: The machine
*Nothing about Magic strategy. Most projects like this one die of errors here.*

- Profile the engine with real decks. Network in Rust, many games at once. Exams, leak test, speed measured each
  night.
- **Tiny problems with known answers:** a deck of lands and burn, whose fastest win can be worked out. Two equal decks
  have to end at 50%.
- **Gate:** tiny problems solved, no leaks, at least 100 games per second with real decks and a network on this Mac.
- **Fallback:** too slow: engine first, before any training. Tiny problems unsolved: there is a bug. Don't go on.

### Phase 1: The plain version
*As dumb as possible, to have something that every idea must beat.*

- Decks of one set from the game data. Win or lose. Itself and a few past versions. From nothing and from a copy.
- **Gate:** at least 75% against `Heuristic` and 60% against `MonteCarlo(40)` with decks it didn't train on, and still
  getting better.
- **Fallback:** look in this order: errors, value model, variety, speed, size. Not: new ideas about Magic.

### Phase 2: The hard case
- Section 7, from the lowest rung. Unfair decks among fair ones.
- **Gate:** at most 5 points behind specialists, with unfair decks that weren't used for development. No loss with
  fair ones.
- **Fallback:** the next rung. After the last: practice before each game (5.3) does the work, and the broad bot stays
  fair.

### Phase 3: Scale
- The ladder of 9.1. All sets, then all cards. Decks chosen by surprise. Crutch test for everything that has gathered.
  Measure 9.3.
- **Gate:** strength still grows with computing as forecast.
- **Fallback:** if it stops growing: more variety in the gym first, then the size and kind of the network.

### Phase 4: The event
- Practicing for a deck and a field, choosing the deck, matches with sideboards, exploiters. What 9.3 decided. People.
- **Gate:** a series against strong players, by a protocol fixed before.

### Phase 5: The other formats

| Format | What is new |
|---|---|
| Cube, old formats | very fast games, on both sides |
| Drafting and building | choosing before playing, with the same value model |
| Commander, two players | 100 different cards, a card that is always there |
| Several players | a chance of winning for each. No single best strategy, and people make deals. The aim there is to win more than one's share with changing company |

**Side by side:** phase 2 can begin with specialists as soon as phase 1 learns at all.

---

## 15. Hypotheses

What would change the plan most comes first.

| | Hypothesis | Test | Holds if | If not | Status |
|---|---|---|---|---|---|
| **G1** | With the whole deck in view, self-play learns unfair decks without our plans | section 7, rungs 0 to 2 | gate of phase 2 | higher rungs | open |
| **G2** | Strength grows evenly with computing | 9.1 | the third size is where the first two put it | find what limits it | open |
| **G3** | A copy of `Heuristic` helps in the end, and not only at first | from nothing against from a copy, three sizes | its lead doesn't shrink | start from nothing | open |
| **G4** | Definition and learned correction together beat either | all three, on known and on new cards | best on known, no worse on new cards | the better one alone | open |
| **G5** | Choosing decks by surprise beats an even choice | same computing | crutch test | even choice | open |
| **G6** | Extra outputs with true answers speed up learning | with and without | crutch test | leave them out | open |
| **G7** | Some hours of practice with one deck bring at least 3 points | base against practiced, 10 decks | average of 3 or more | one bot for all | open |
| **G8** | What the engine can calculate is worth its time as an input | each kind alone | crutch test, by the clock | leave it out | **yes** (E8): 55.1% ±1.3, one run of self-play, two of teaching. The odds alone: nothing yet |
| **G12** | Relations between objects, a structured reading of cards, and comparing an option's objects make the bot stronger | section 22, then self-play for the same time | wins more than half against the first design | keep what pays for its time | **per game yes** (51%), **per hour no** (43%; the two cheap parts 49%): E5. Again once learning is faster |
| **G13** | Learning from fewer, more telling steps is as good, in half the time | `--telling 0.5` against 1.0, same time | crutch test | leave it out | open, coded, not tried |
| **G14** | A library of thousands of learned rules on top of `Heuristic` gets stronger for as long as the loop runs | `playbook cycle`, section 24 | a candidate is accepted at least every third round, over 10 rounds | use it as the teacher of the network only | **2 of 4 accepted** |
| **G15** | A network taught by the library ends stronger than one taught by `Heuristic` | same time, then each against the other | crutch test | leave the library a bot of its own | **probably, by little:** 51.8% ±1.5 and 52.1% ±1.5 after self-play (E8), one run each |
| **G16** | Opponents that hold tricks make the network use the odds | the test of 25.4 before and after training against them | the network without the odds wins less than 48% | the odds aren't worth a place | open |
| **G9** | The order of past events helps | with and without | crutch test | counts only | open |
| **G11** | Leaving out what two decks can never do makes the engine faster | profile, then the same games with and without | 10% or more, and every game ends in the same state | leave it: the engine skips kinds of effects that aren't in play already (`kinds.rs`); what is left was very roughly a tenth of its time | open |
| **G10** | Real decks are a better gym than made-up ones | same computing, exam with real decks | 2 points or more | made-up ones, which never run out | open |

---

## 16. Experiments

Newest first. Copy the template.

```
### E<number>: <question>                                        <date>, <hours of computing>
Tests:       G<n>, or an idea of section 4
Setup:       version, decks, seeds, runs, sizes
Said before: what would count as yes, and as no
Result:      numbers with intervals, and strength per hour
So:          what changed in this file
```

### E8: Do facts that strong players work out make the network stronger?  29 December 2026, 1.2 hours
- **Setup:** section 25. The library plays 30,000 games, two networks copy it, one of them with 90 more numbers, then 13
  minutes of self-play each. Parts switched off one at a time while copying, two seeds.
- **Result:** with facts it wins **55.1% ±1.3** against the one without after the same self-play, 55.4% in unseen sets, and
  48.5% ±1.6 against `Heuristic`, the best so far. The numbers about each option bring most of it. The odds of hidden
  cards bring nothing yet.
- **So:** `--parts facts` is the way to go on. Uncertainty needs other opponents, not more inputs.

### E7: Do thousands of learned rules beat a network?                   29 December 2026, 2.5 hours
- **Setup:** section 24. The library begins as `Heuristic`, plays itself, looks into its decisions, and grows trees.
- **Result:** the first library, judged by quick playouts, won nothing. With realistic ones, two of four candidates won
  their match. The library wins 52.7% ±1.0 against `Heuristic` in known sets, 51.7% ±0.6 in sets never seen, and
  64.4% ±2.1 (unseen sets: 68.3% ±2.0) against the best network, which had learned for 26 minutes.
- **So:** both go on (24.4).

### E6: What is it worth to learn from each game once, not twice?      29 December 2026, 30 minutes
- **Setup:** section 23. Same start, same settings, 75 rounds each (about 13 minutes), one run each.
- **Result:** once beats twice **52.5% ±0.8**, and 52.9% ±0.8 in sets never seen. The new one wins 41.3% ±1.7 against
  `Heuristic` after 26 minutes in all. The best before had 39.2% after 37. A round takes 6.2 s for playing and 3.4 s for
  learning, which was 9.7 s. Different games learned from in an hour: about 290,000, from 115,000.
- **So:** fixed for good. Playing is the larger part of the time again.

### E5: Which network gets stronger by self-play in the same time?      29 December 2026, 1.5 hours
- **Setup:** each taught with 1,800 batches of the same recorded games, then self-play with the same settings (15
  sets, 800 games a round, trace 0.9, rate 0.0003, magnet 0.1). Teaching and self-play together: 37 minutes each. One
  run each. Before E5, the rule was: the default is whatever wins this.
- **Result:** 22.4. The simple network beat the one with all parts clearly, and was even with the one that has the two
  cheap ones. Self-play itself works: **after 34 minutes it beats its own start 71.6% to 28.4%**, and wins 39.2%
  against `Heuristic` with new decks and 33.5% with sets never seen (±1.6), from 23.6 and 19.2.
- **So:** the simple network stays. Learning takes most of the time, so making it faster comes first.

### E4: Which network learns most from the same games?                 29 December 2026, 1.5 hours
Section 22 has all of it: flaws, designs, costs, results.

### E3: From a copy of `Heuristic`, with one set                      29 December 2026, 18 minutes
- **Setup:** Foundations only, 60 rounds of copying, then self-play. Stopped at round 120 (48,000 games), when one
  game hung: 2,952 tokens, for which the engine's calculation of damage (`limits` in `combat.rs`) is about cubic.
- **Result:** against `Heuristic`, every 20 rounds: 16.0, 19.6, 23.9, 30.6, 26.1, 31.2% (each ±2.7). Then, with 500
  pairs: **new Foundations decks 31.3%, sets never seen 15.9, 20.3, and 16.2%** (±2.2).
- **So:** a copy starts far ahead of nothing (E2). It doesn't fit to its decks, but it does fit to its set: many sets
  from now on. The curve goes up and down because each step follows mostly noise (22.1).

### E2: Does the plain version learn real decks from nothing?          29 December 2026, 26 minutes
- **Setup:** 500 Foundations decks, 100 rounds of 400 games, other work on the computer at the same time.
- **Result:** against `Heuristic` 2.8% before, 12.9% after 10,000 games, 17.0% after 20,000, 18.3% after 30,000, and
  16.6% after 40,000 (each ±2 to 3). Stopped early to make room for E3. It plays like a beginner: it chose the land
  that `Heuristic` would play only 43% of the time.
- **So:** it learns, and slowly. 40,000 games are very few (the other project counts in hundreds of thousands), so this
  doesn't settle G3.

### E1: Does learning by playing find the best play where it is known?  29 December 2026, 2 minutes
- **Setup:** 17 Mountains and 23 Lightning Bolts against nobody, to win by turn 12. Best play worked out without the
  engine in `known.py`: 78.4%. The best without ever taking a mulligan: 67.4%.
- **Result:** first 67%: all lands and spells right, and never a mulligan. After taking useless mana abilities off the
  list: **77.6%**, so it has learned to mulligan too.
- **So:** the machine works. Decisions that mean nothing hide those that do. This runs in every check now.

### E0: How do today's agents cope?                               29 December 2026, under 1 hour
- **Setup:** section 3. Seeds 3 to 6 of `simulate`; the combo deck and three Limited decks.
- **Result:** real decks are roughly five times slower than the simple ones. Rules of thumb can't play a deck they
  weren't made for (0.6%), and looking ahead with the same rules doesn't rescue them.
- **So:** speed is planned with real decks. Our opinions stay out of the bot.

---

## 17. Decisions

| Date | Decision | Why | By |
|---|---|---|---|
| 29 Dec 2026 | **The goal is the strongest play. Understanding is a means** | | owner |
| 29 Dec 2026 | Every idea is tested against what is known of machine learning; too much human design is a risk | bitter lesson | owner |
| 29 Dec 2026 | Limited first, self-play as the real teacher | data exists there; it isn't the goal | owner |
| 29 Dec 2026 | One against one first; all formats in the end | | owner |
| 29 Dec 2026 | No search for now. It appears here only as far as it shapes the approach | | owner |
| 29 Dec 2026 | Game data of 17lands as a starting point | here: for decks | owner |
| 29 Dec 2026 | The game plan, prices, and stages of the first version leave the bot | section 4 | proposed |
| 29 Dec 2026 | Cards may be known by identity | memory is strength | proposed |
| 29 Dec 2026 | First the machine, then the plain version, then ideas | an idea needs something to beat | proposed |
| 29 Dec 2026 | Any amount of 17lands data may be downloaded for training | | owner |
| 29 Dec 2026 | Many sets and situations from early on, against fitting to a few | | owner |
| 29 Dec 2026 | Human rules of thumb may start the learning, if it can grow out of them | copying ends after some rounds, then only winning counts | owner |
| 29 Dec 2026 | No swarm of agents for now, but a list of tasks for one (section 21) | | owner |
| 29 Dec 2026 | The engine isn't tuned now | far above the gate, and nothing in the profile stands out | proposed |
| 29 Dec 2026 | Old networks stay playable as a baseline, and failed ideas are written down | section 22 | owner |
| 29 Dec 2026 | The sets FRA, HOB, and MSH are for exams only: `train.py` refuses them | the only fair test of new cards | proposed |
| 29 Dec 2026 | Safeguards that the owner can check (18.2) | work by agents shouldn't have to be trusted blindly | owner |
| 29 Dec 2026 | What strong players work out goes in as numbers, with as much of the uncertainty as possible. The library teaches the network | section 25 | owner |
| 29 Dec 2026 | A library of rules is grown next to the network, and only real games decide what gets into it | section 24 | owner (the library), proposed (the rest) |

**Open questions for the owner**

1. May training use rented computers later, and up to what cost? By 9.1 we could say beforehand what that would bring.
2. Is there a source of Constructed decklists that we may use? Section 7 depends on it.
3. Which format should it be best in *first*? Practice for an event (5.3) needs one.
4. Who are the first people it should play against?

---

## 18. Where things go

```
crates/bot/src/input.rs    what the network sees. Hidden cards must never reach it: tests/bot.rs
crates/bot/src/think.rs    what strong players work out (section 25), with the counts of `crates/bot/data/prior.json`
crates/bot/src/mind.rs     the network, for playing
crates/bot/src/play.rs     many games at once, and what the bot isn't offered
crates/bot/src/main.rs     `mtg-bot speed` and `mtg-bot play`, for everything that plays
crates/bot/decks/          test decks: tiny problems, three Limited decks, the combo deck
python/mtg_bot/net.py      the same network, for learning
python/mtg_bot/train.py    self-play and learning
python/mtg_bot/pool.py     the compiled part of learning (section 23)
python/mtg_bot/bench.py    how fast learning is, always with the same games
python/mtg_bot/playbook.py the loop that grows the library (section 24), and trees.py, which grows trees
playbook/                  the library, its written rules, and the log of all attempts
crates/bot/src/playbook.rs the bot that plays by it, and the facts that rules ask about
python/mtg_bot/warm.py     a first network from recorded games, in minutes
python/mtg_bot/thin.py     records many games, and keeps some steps of each
python/mtg_bot/lab.py      compares designs on recorded games (section 22)
python/mtg_bot/exam.py     strength on new decks of known sets, and on sets never trained with
python/mtg_bot/runs.py     each run says what for and how long, and is stopped then
python/mtg_bot/known.py    the tiny problem, worked out without the engine
python/mtg_bot/data.py     decks from 17Lands
python/mtg_bot/check.py    one command that says whether all of it is in order
data/, runs/               not in the repository
```

```
cargo build --profile bot -p mtg-bot                              seconds after a change to the bot
uv run --group bot python -m mtg_bot.check                        all checks and the speed, two minutes
uv run --group bot python -m mtg_bot.data FDN                     real decks of a set
uv run --group bot python -m mtg_bot.train NAME --purpose "..." --minutes 50 --decks data/decks/FDN/train
uv run --group bot python -m mtg_bot.exam runs/X/net.bin          known sets, and those never trained with
uv run --group bot python -m mtg_bot.lab hashed paths,links,pair  designs against each other, 2 to 30 minutes
target/bot/mtg-bot beliefs data/decks/FDN/exam                    whether the odds of hidden cards are true
uv run --group bot python -m mtg_bot.thin NAME --decks ... --copy playbook/library.json --program target/bot/mtg-bot
uv run --group bot python -m mtg_bot.warm NAME --recording NAME --updates 1800 --parts facts --decks ...
uv run --group bot python -m mtg_bot.bench NOTE                   speed of learning, half a minute
uv run --group bot python -m mtg_bot.playbook cycle --minutes 50  the library improves itself
target/bot/mtg-bot play a=playbook/library.json b=runs/X/net.bin  one kind of bot against the other
target/bot/mtg-bot play a=runs/X/net.bin b=heuristic decks=data/decks/FDN/exam pairs=2000
```

Networks of the first design still play, against new ones too: `mind.rs` uses what a file has in it. That is the
baseline, so keep it working. New inputs go *behind* the others and get a part of their own, as `facts` did: then old
networks still play as before, and a test with and without them is easy. If what a place *means* changes, old networks
can't be used.

Every trained network comes with the version of the code and the cards, its settings, seeds, and results. The engine
doesn't know the bot, and `mtg_sim` keeps having no dependencies. The network has to give the same in Rust and in
Python, and that is tested.

### 18.1 What this project is, in terms of machine learning

A small network (1 to 2 million parameters at first) that learns to play one card game by playing it, on one computer or
a few rented ones. It isn't a language model, doesn't train or improve one, and nothing in it is meant for that. It uses
finished libraries for training and writes no code of its own for graphics cards or other accelerators.

### 18.2 Safeguards for work done by agents

Work can go wrong through a mistake, a misunderstanding, or a model that does worse than it could. These rules don't
depend on knowing which. **The owner can check each of them without trusting whoever did the work.**

| Risk | Rule |
|---|---|
| **Data or networks are lost** | Downloads are read-only once checked, with their checksums noted. Nothing in `data/` or `runs/` is deleted or overwritten without the owner's yes. The best networks have a copy elsewhere |
| **Computing is wasted** | Each run names its hours and its purpose before it starts, and a timer stops it at that limit. More hours need a yes |
| **Endless tests** | A test names the error it would catch. The bot's quick tests stay under two minutes together |
| **Work is quietly worse than it looks** | Tiny problems with known answers, the fixed group of opponents, and nightly speed run by one command that the owner can start. A drop is explained before work goes on |
| **Something was left out or couldn't be done** | It is said at once and in plain words, in the report and in section 16. That includes a refusal, or doubt about one's own ability in an area |
| **An agent invents rules and then obeys them** | At the start of each session and before each long run, it lists the rules and limits it is working under, and where each comes from. Those that neither the owner nor this file set are dropped |
| **Another model takes over** | If the app says that a request was handed to another model, the report says so, and what that model did is checked like any other change |
| **Training runs, but on the wrong thing** | Before any long run: the network learns one small batch by heart; self-play demonstrably uses the newest weights; the settings that really ran are printed and compared with those agreed |
| **Stuck for days** | After two failed attempts at the same problem, a fresh session or another company's model gets the same task and the same exam. The exam decides |
| **Nobody sees what changed** | Small commits, one purpose each. Where a result matters, a fresh session or another model reads the change and repeats the run |

---

## 19. Sources

Read as extracted summaries unless noted. **Check a number at its source before relying on it.**

| Source | Used for |
|---|---|
| [MagicLP](https://github.com/JamesYouL2/MagicLP) and [how it works](https://github.com/JamesYouL2/MagicLP/blob/main/docs/HOW-IT-WORKS.md) | self-play for Limited on CPUs: what helped and what didn't. Lab notes that their author calls unchecked |
| [KataGo](https://arxiv.org/abs/1902.10565) | what general and what game-specific ideas are worth. Read in full text up to the table |
| [Scaling laws with board games](https://arxiv.org/abs/2104.03113) | strength and computing; training against thinking. One game only: Hex |
| [Ataraxos](https://arxiv.org/html/2511.07312) (Stratego), [Obscuro](https://arxiv.org/html/2506.01242v2) (fog of war chess) | superhuman play with hidden information, and what it cost |
| [Reevaluating policy gradient methods](https://arxiv.org/abs/2502.08938) | simple methods hold their own. From the abstract |
| [Prioritized level replay](https://arxiv.org/abs/2010.03934) | choosing what to practice by surprise |
| [Learning from a single demonstration](https://arxiv.org/abs/1812.03381), [Go-Explore](https://arxiv.org/abs/1901.10995) | starting near the win, and why misleading rewards defeat plain exploration |
| [Data-augmented game starts](https://arxiv.org/html/2605.14379) | starts from the middle have to be marked |
| [AutoTavern](https://arxiv.org/html/2610.33845) (Hearthstone Battlegrounds) | language models as builders, and a leak through copied luck |
| [17lands public datasets](https://www.17lands.com/public_datasets) | section 10. Seen directly; sizes from the files themselves |
| [Reid Duke on attacking and blocking](https://magic.wizards.com/en/news/feature/attacking-and-blocking-2014-11-10), [tempo](https://blog.cardkingdom.com/what-is-tempo/), [card advantage](https://en.wikipedia.org/wiki/Card_advantage), [combat math](https://www.quietspeculation.com/2022/03/math-is-for-blockers-combat-in-magic/), [playing around tricks](https://www.mtgsalvation.com/forums/the-game/limited-sealed-draft/579398-how-to-play-around-tricks) (a forum), [odds of drawing](https://orkerhulen.dk/onewebmedia/An%20Introduction%20to%20the%20Hypergeometric%20Distribution%20.pdf) (Karsten, a repost) | the questions of section 25 |

**From memory:** the essay "The Bitter Lesson" by Richard Sutton (its site couldn't be reached), and that rewards for
progress can in theory leave the best play unchanged.

---

## 20. Words

| Word | Here it means |
|---|---|
| **Plain version** | one network, everything visible as input, winning as the only reward, playing itself |
| **Crutch test** | the comparison of 2.3: same computing, three runs, two sizes |
| **Gym** | the decks, opponents, and starts that training uses |
| **Surprise** | how far a result was from what the value model expected |
| **Specialist** | a bot trained with one deck only |
| **Exploiter** | a bot trained only to beat one other |
| **Rung** | a step of the ladder in section 7 |
| **Definition** | a card as typed data, as the engine plays it |

---

## 21. If using an agent swarm, take on these tasks

For the owner to start, never for an agent to decide. Without a swarm, this is a list to pick from.

**What makes a part of a strong bot trainable on its own.** Two networks that were trained apart can't be glued
together. So each task has to end in something that can be put into the one bot:

| Kind of result | How it gets into the bot |
|---|---|
| **P: practice** | positions or decks that become a share of the games it trains with |
| **T: teacher** | a specialist, strong at one thing. The bot copies it for a short time in just those positions, and then has to win without it |
| **W: warm start** | weights for a part of the network, learned from another question (cards, decks, winning chances) |
| **E: exam** | a number for one skill. Finds weaknesses, and never chooses between versions (section 11) |
| **A: answer** | an experiment that settles a row of section 4 or 15 |

**Rules for all of them**

1. One task, one agent, one worktree and branch (`bot-swarm/<number>`), its own folder in `runs/`.
2. New code goes into a file of its own: `python/mtg_bot/swarm/<name>.py`, `crates/bot/src/<name>.rs`. Whoever has to
   change `input.rs`, `mind.rs`, `net.py`, or the engine says so first: one agent at a time, because a change to the
   inputs makes all networks useless.
3. **One computer, one training.** Two at once slow each other down and spoil each other's measurements. Tasks marked
   *light* fit beside a training. The others wait for their turn, or need another computer (owner's yes).
4. Everything of 18.2 applies. A result is numbers with intervals in section 16, also if nothing came of it.
5. It counts once the whole bot wins more games with it, in the crutch test (2.3). Better at its own exam isn't enough.

### 21.1 Skills that can be practiced alone

Each needs positions, a way to say who did well, and an end that comes soon. **The end is always that of the real game
or the bot's own value model, never a score that we made up.**

| # | Task | How | Ends in | Exam |
|---|---|---|---|---|
| 1 | **Racing and lethal** | start from the last three turns of the bot's own games, play them to the end hundreds of times | P, E | share of positions with a sure win that it wins. Sure wins found by trying every line for one turn |
| 2 | **Blocking** | positions with an attack declared, taken from self-play. Play on from each possible block | T, P, E | wins given away against the best block found |
| 3 | **Attacking** | as 2, before attackers are declared | T, P, E | the same |
| 4 | **Combat tricks and bluffs** | as 2 and 3, with mana open and unknown cards in hand | P, E | is it blocked differently with mana open? Does that win more? |
| 5 | **Mulligans** | each opening hand played to the end many times with the current bot, kept and not kept | T, W | wins against always keeping seven; also against what people of 17lands keep |
| 6 | **Which land first, which color** | the first four turns only, from real decks | T, P | share of spells that could be cast on time |
| 7 | **Removal: now or later, on what** | positions with a removal spell in hand | T, P, E | wins given away against the best target found |
| 8 | **Counterspells and holding mana** | decks full of them, against decks that play around them and those that don't | P | wins of such decks against `Heuristic`, which hardly uses them |
| 9 | **Card selection** (scry, surveil, searching) | each choice played to the end many times | T, P | wins given away against the best choice found |
| 10 | **Paying by hand** | decks where it matters which land is left. Needs the wall of 2.4 taken down | A, P | wins against the autotapper with the same network |
| 11 | **Long games** | starts with empty hands and many lands | P | wins of the more patient deck |
| 12 | **Coming back, and closing out** | starts where the value model says 15% or 85% | P, E | does it win as often as the value model says? |
| 13 | **Unfair decks, one specialist each** | section 7, rung 0 to 2, one agent for each deck: storm, mill, lifegain turned around, reanimation, tokens | T, A | turns to win against nobody, then wins against fair decks |

### 21.2 What can be learned from people's games

| # | Task | How | Ends in | Exam |
|---|---|---|---|---|
| 14 | **Positions of 17lands in the engine** | replay data gives both boards, life, and hand sizes at the end of each turn. Build that as a `Position`; draw the hidden cards from what fits the deck. Start with turns without tokens and counters. Say how many rows can be used | P, E | the engine accepts it, and what is played next in the data is legal there |
| 15 | **Winning chances from real boards** | the value model learns from 14 who won, then goes on in self-play | W | better guesses on a set it has never seen; then the crutch test against no warm start |
| 16 | **What goes into a deck** | guess a card that was taken out of a deck of the game data (*light*) | W | right guesses on unseen sets; then the crutch test |
| 17 | **How strong a deck is** | predict the result of a game from the two decks, corrected for how good the player is (*light*) | W, P | unseen drafts. Also: does the bot find the same decks strong as people do? |
| 18 | **What the opponent may hold** | from what they played so far, which cards of the set are in their deck (*light*) | W, A | chance given to the true cards. Then hypothesis G6 |
| 19 | **Where people and the bot disagree** | hands kept, lands played, attacks made or not | E | a list of the 50 clearest differences for the owner to look at |

### 21.3 The gym

| # | Task | How | Ends in | Exam |
|---|---|---|---|---|
| 20 | **More sets** | which decks of each set can't be played yet, and which missing cards would unlock the most (*light*; skill `add-cards`) | P | share of decks that can be played |
| 21 | **Changed decks** | exchange some cards of a real deck, keep what wins or surprises | P, A | hypothesis G10 |
| 22 | **Choosing pairings by surprise** | 6.1 against an even choice | A | hypothesis G5 |
| 23 | **Handicaps** | different starting life until both win about half | P, A | rung 1 of section 7 |
| 24 | **Exploiters** | trained only to beat the newest bot, with fixed computing | P, E | how much it wins, and what it found |
| 25 | **Opponents from outside** | bots of other engines, if their licence and speed allow it (*light*) | E | one more member of the fixed group |

### 21.4 The machine

| # | Task | How | Ends in | Exam |
|---|---|---|---|---|
| 26 | **Faster engine** | the owner's idea: what two decks can never do needn't be asked about. The engine already skips kinds of effects that aren't in play (`kinds.rs`), so first measure what is left | speed | **the same end of every game**, state for state, over 10,000 games with and without it |
| 27 | **Faster learning** | learn only from the steps where things went differently than expected | speed, A | strength per hour |
| 28 | **Faster network for playing** | smaller numbers, several games at once | speed | the same choices, to within rounding |
| 29 | **Strange cards** | cards that win far more often than their price suggests are probably wrong in the engine (*light*) | engine errors | checked against the card's text |
| 30 | **A second look** | a fresh agent reads the code of inputs and learning, and tries to prove that something leaks or is wrong (*light*) | errors | each with a test that fails |

**Which first:** 14, 16, and 20 are light and depend on nothing. 5 and 12 are the smallest of the skills. 1, 2, 3, 7,
and 9 share one tool, "play on from here many times with each choice", so one agent builds that first. 13 waits until
the plain version beats `Heuristic`, and 10 until the wall is down.

---

## 22. The network, examined

29 December 2026. The first network was the simplest thing that could work. This section says what was wrong with it,
what was tried, and what came of it, failures too. Everything is [M] unless marked. Code: `lab.py`, `thin.py`,
`warm.py`; data: `runs/netlab/` (30,000 games of `Heuristic` with 15 sets, one step in six; 2,000 each with new decks
and with sets never seen).

### 22.1 Flaws

| Cause | Effect on play | Evidence | What would fix it | What would prove it wrong |
|---|---|---|---|---|
| **A card's definition is counted into 256 places.** 6,299 different words, 24 in a typical place, and none of the 1,332 common words but 5 has one for itself | words mean several things at once; unknown cards are misread | counted over 5,227 cards and tokens | a word gets its own learned row | structured reading doesn't help on new sets |
| **Numbers lose what they are numbers of** | "deal 3, draw 1" and "deal 1, draw 3" are the same card | both proven identical. 55% of cards have two or more different amounts | read each word with those above it | the same |
| **Objects don't know what they belong to.** They only know *that* they block, carry, or are aimed at | blocks, tricks, and removal in a larger combat are guesses | two pairings exchanged in 2,000 positions: **the network noticed none**. That can matter in 5% of all steps, and in 42% of those with a block | relations as inputs | the loss on blocks doesn't fall |
| **An option's two objects are only added up** | "can my 2/2 block their 3/3?" needs both at once | the loss on all kinds of choices falls when they are multiplied | multiply them, one more layer | no gain |
| **"Use the ability number 2"** doesn't say which one that is | abilities and modes chosen by habit | the number is all there is. 2% of steps offer two of one card, 40% offer one | show the option its ability | no gain with priority |
| **Learning follows noise.** A batch of 2,048 steps says nearly nothing about where to go | strength goes up and down | gradients of two halves of the same games agree to 0.90 after copying, 0.43 after some self-play. For a direction that is half signal: 6,500 steps at first, **34,000 to 69,000 later**; 145,000 if only the result counts (trace 1.0) | larger rounds, trace 0.9, small steps, the magnet | the same ups and downs with it |
| **Who won is learned by heart** | a value model that is sure and wrong | with 5,000 games, the loss on new ones rises to 2.6 (a coin has 0.69). With 30,000: about 0.5, and rising again with more passes over them | more games, not more steps of each; more decks | |
| **Units that never do anything:** 98 of 256 in the first layer of the state | wasted room | counted | tried: evening out the sums. **It didn't help** | done |

Not flaws, though I expected them: policy and value don't pull the shared layers in opposite directions (cosine about
0 to 0.15). And size isn't the first limit: 3 times the weights bring about as much as comparing the two objects of an
option, but at over twice the time instead of next to none.

### 22.2 Designs

| | Cards | Objects | Options |
|---|---|---|---|
| **First** (`hashed`; still the default) | words counted into 256 places | sums and maxima by zone | added to their objects |
| **Middle** | each word with the two above it, its place, and its number (`nodes`) | hear from what they block, carry, or aim at (`bonds`) | multiplied (`pair`), told their ability (`which`), look at all objects (`look`) |
| **Tree** | each word made from what is below it, from the leaves up | as the middle one | as the middle one |
| **Transformer** | as the middle one | two layers in which all look at all, and relations count extra | as the middle one |

- **The whole deck** is among the objects in all of them. The transformer and `look` can find single cards in it.
- **Hidden information and history** are the same in all: what `input.rs` shows. The test that exchanges hidden cards
  covers the relations too.
- **Unseen cards** depend on how definitions are read. **Large boards:** sums don't care; a transformer's work grows
  with the square of the board, so it would need a limit.

**What others found**

- Attention wins where things have to be compared with each other, and maxima where one has to be found:
  [Set Transformer](https://arxiv.org/abs/1810.00825) [P], [relational reinforcement
  learning](https://arxiv.org/abs/1806.01830) [P]. Sums need enough width for the number of things, 64 is about
  enough for ours: [Wagstaff and others](https://arxiv.org/abs/1901.09006) [P].
- [MagicLP's test of attention](https://github.com/JamesYouL2/MagicLP/tree/main/docs/research/mlp-selfplay-2026-11-02):
  one set, 599,500 games, two runs. Better predictions, **the same number of wins**. Its objects also know only *that*
  they block. So it says that attention can't make up for relations that aren't there, and nothing about adding them.
  And it warns that predictions aren't wins. We saw the same (22.4).
- Features of cards carry over to new sets where names don't: [Bertram and others](https://arxiv.org/abs/2407.05879)
  [P], for draft picks. We found nobody who reads rules as program trees for playing.

### 22.3 What they cost

| | Weights | Learning, a batch of 2,048 | Work for a decision | Games per second |
|---|---|---|---|---|
| First | 0.83M | 80 to 115 ms | 0.21M | 220 |
| Middle | 1.14M | 230 to 320 ms | 0.34M | 180 to 200 |
| Tree, with `bonds` and `pair` | 1.04M | 270 to 380 ms | 0.3M | about the same [E] |
| Middle and transformer | 1.21M | 3,400 ms; **graphics card 850 to 900 ms** | about 4M | 50 to 60 [E] |

- **Playing is mostly the engine**, so parts for options and relations cost little there. A transformer has to work
  out every object again at each decision; in the others, 42 of 44 objects are remembered from before.
- **Cards** are read once for each game program and set of weights. In learning, each different word is worked out once
  per batch, and for the tree each different branch (3 times faster).
- **The Mac's graphics card** makes only the transformer faster (4 times). The others take the same time on it. It
  doesn't change the choice.

### 22.4 What they are worth

Two runs, 800 batches each, the same for all. Loss for the choice, smaller is better. Known: new decks of the 15 sets.
Unseen: FRA, HOB, MSH.

| Design | Known | Unseen | Attacks, unseen | Blocks, unseen | Winner, unseen |
|---|---|---|---|---|---|
| first | 0.398, 0.401 | 0.407, 0.410 | 0.425, 0.430 | 0.682, 0.699 | 0.557, 0.543 |
| first, with twice the rate | 0.390 | 0.409 | 0.406 | 0.662 | 0.576 |
| first, with less than half the rate | 0.442 | 0.453 | 0.504 | 0.739 | 0.504 |
| first without any rules text | 0.417 | 0.433 | 0.431 | 0.686 | 0.479 |
| first, 3 times the weights | 0.382 | 0.394 | 0.411 | 0.665 | 0.568 |
| + `nodes` only | 0.412 | 0.411 | 0.433 | 0.693 | 0.497 |
| + `bonds` only | 0.394 | 0.409 | 0.431 | **0.622** | 0.551 |
| + `pair` only | **0.366** | 0.399 | 0.411 | 0.658 | 0.550 |
| + `look` only | 0.376 | 0.403 | 0.428 | 0.678 | 0.556 |
| + evening out only | 0.407 | 0.412 | 0.433 | 0.686 | 0.569 |
| `bonds`, `pair` | 0.385 | 0.395 | 0.413 | 0.597 | 0.513 |
| `nodes`, `which`, `bonds`, `pair` | 0.379 | 0.391 | 0.438 | 0.604 | 0.505 |
| **middle** | 0.365, 0.361 | 0.386, 0.386 | 0.413, 0.412 | 0.584, 0.578 | 0.489, 0.485 |
| tree, `bonds`, `pair` | 0.389 | 0.396 | 0.416 | 0.598 | 0.478 |
| middle and transformer | 0.340, 0.369 | 0.400, 0.382 | 0.402, 0.413 | 0.580, 0.577 | 0.478, 0.482 |

Rows with one number are one run: two runs of the same design differ by up to 0.03, so small differences between those
rows mean nothing. The first middle run also had the evening out, and not `which`. Only the first design was tried
with several rates (0.001, 0.0025, 0.005), the others with 0.0025.

**Does it win games?** The network class that really plays, taught with the same recordings. 3,000 pairs a row:

| | Known decks | Unseen sets |
|---|---|---|
| middle against first, both 800 batches | 51.0% ±0.9 | 51.9% ±1.0 |
| middle against first, both 1,800 batches | 51.7% ±0.9 | **53.7% ±1.0** |
| middle with 800 batches (4.5 minutes) against first with 1,800 (2.8 minutes) | **45.2% ±0.9** | **45.1% ±1.0** |

So the design is worth 1 to 4 points, more with unseen cards, and **more learning is worth more than the design**. A
better guess of what a pilot does is a weak sign of strength. Never choose a design by the table above alone.

**And in self-play, for the same total time?** (E5; one run each, 3,000 pairs, percent won by the design with parts)

| | Games learned from | Known decks | Unseen sets |
|---|---|---|---|
| middle against first, same time (37 minutes) | 41,000 against 108,000 | **42.9 ±1.0** | **44.2 ±1.0** |
| middle against first, same number of games | 41,000 against 40,000 | 50.9 ±1.0 | 51.1 ±1.0 |
| `bonds` and `pair` against first, about the same time (26 and 28 minutes) | 62,000 against 80,000 | 49.4 ±1.0 | 48.7 ±1.0 |
| `bonds` and `pair` against first, same number of games | 62,000 against 60,000 | 52.4 ±1.0 | 50.5 ±1.0 |

- **Why:** learning from a batch took 232 ms instead of 83 ms. That is most of a round, so the first network got
  through 2.6 times as many games. `look` alone is half of the additional time.
- **The two cheap parts** (115 ms instead of 83) come out even. They are the first to try again.
- **Verdict: the simple network stays the default.** The parts are there (`--parts`), tested in both languages, for the
  day when learning is faster or a run is so long that the simple one stops getting better. The flaws of 22.1 are real:
  a network that can't see who blocks whom has a ceiling, and we are probably far below it [H].
- **What this doesn't show:** which one is stronger after days. One run each, 37 minutes, and
  on a computer that had other work to do as well.

### 22.5 Lessons for the next test of a design

1. Give each as much time as it needs to stop getting better, or the same time. The same number of batches flatters
   the expensive one.
2. Few steps of many games. Steps of one game share one winner.
3. In self-play, learning is most of the time. Count it, and not only the time for playing.
4. One process for all designs, with the same batches. Four processes filled the memory and took 11 minutes for nothing.
5. The end is always games against the other design, with unseen sets among them.

---

## 23. Making learning faster

**The measure:** `python -m mtg_bot.bench NOTE` learns from the same recorded round (60,288 steps, two passes, batches
of 2,048) and adds a line to `runs/bench.jsonl`. All numbers are from the owner's Mac (M5, 4 fast and 6 slow cores) [M].

| The simple network | Milliseconds for each batch | Steps per second |
|---|---|---|
| before, best number of threads (4) | 46.6 | 21,400 |
| **now, 2 threads** | **19.8 to 22.7** | **42,000 to 48,500** |
| now, with `bonds,pair` | 30.2 | 32,200 |
| now, with all parts of section 22 | 97.4 | 10,300 |

One whole step of learning, old and new code measured one after the other: 3.38 s, now 1.17 to 1.33 s. **The gradients
are the same** as those of the old code, to within 3 in 10 million, so nothing was traded for the speed.

**What did it:**

- Adding up and taking the largest over the objects of a group is one compiled loop now (`pool.py`, numba): 11.6 ms,
  now 2.4 ms. PyTorch did it in several passes over 880,000 rows.
- Objects are kept once each through the whole network, with the list of where they occur, instead of being copied out.
- What a round needs in every batch (where each step begins, what the old network said) is worked out once.
- Two threads instead of ten. Most of the time goes into multiplying matrices, and the cores share the unit for that.

**What didn't:**

| Idea | Result |
|---|---|
| Several processes that share the work and add up their gradients | 1: 19.8 ms, 2: 23.6, 3: 30.3, 4: 33.1. The shared matrix unit again. Taken out |
| More threads | 1: 21.1 ms, 4: 27.7, 6: 26.1 |
| `embedding_bag` of PyTorch for the largest | no faster |

**Found on the way: every game was learned from twice.** When a network plays itself, game 2n + 1 of a pair is game 2n
again, card for card, seen by the other pilot. That is right for measuring who is better, and useless for learning:
all 240 records of a test round were there exactly two times. So four rounds of five had half as many games as we
thought, and the numbers of games in sections 16 and 22 count these twice. `mtg-bot` now plays another game instead
when a pilot plays itself and something is written down. The comparisons of section 22 stay fair, since both sides had
the same flaw. What it is worth: E6.

---

## 24. The library: thousands of rules, grown by a loop

**The owner's question:** wouldn't dozens of heuristics, or one enormous learned decision tree with thousands of rules,
beat a network? **The idea:** a massive library of how to play cards, grown by an agentic loop.

### 24.1 What it is

`Heuristic` says what it would do. The library says, for up to nine other answers, how much more often they would win.
The best one is done if it promises at least one game in a hundred more (`margin`). **So an empty library is
`Heuristic` itself**, and each rule is an exception to it.

| Kind of rule | Who makes it | Example |
|---|---|---|
| Grown | the machine: each leaf of a tree is a rule with up to dozens of conditions | thousands |
| Written | an agent or a person, in one line with a reason | "after combat, a creature: +1.8" |

Rules ask about 173 facts with names (`mtg-bot facts`): the board, the clock, what the card does, what the block costs.
Not about card names, unless a written rule wants to, so that they hold for cards nobody has seen. The facts use only
what the player may know, which is tested, and Rust and Python say the same about each answer (`check.py`).

### 24.2 The loop

```
python -m mtg_bot.playbook cycle --minutes 50     look, grow, match, again and again: no agent needed
python -m mtg_bot.playbook worst                  the most expensive mistakes, in words
python -m mtg_bot.playbook propose FILE           an agent's rules: the data says what each is worth, or drops it
/playbook                                         a Claude session does one round of all of that
```

1. **Look.** The library plays itself. At one decision of four, each answer is played on for a few games.
2. **Grow.** Trees for all decisions so far, on top of the written rules. One game of five is never learned from.
3. **Match.** Up to 4,000 pairs of real games. The candidate becomes the library only if it wins by two standard
   errors. `playbook/log.jsonl` has every attempt, also the ones that failed.

`playbook/` is in the repository: the library, the written rules with their authors and reasons, and the log.

### 24.3 What we learned

**A wrong judge makes thousands of wrong rules.** The first library was grown from 24,720 decisions, each played on by
quick rules of thumb. It promised a gain in decisions it had never seen, and won nothing: 49.9% ±1.0, and 49.0% ±0.9
in unseen sets. The same decisions, played on by the real player to the end, showed why:

| Where the library overruled `Heuristic` (1,696 times) | Attacks | Blocks | Cards | Agrees with real games |
|---|---|---|---|---|
| played on by rules of thumb | **+6.4** ±0.7 | +4.7 ±1.1 | -1.2 ±0.5 | 0.43 |
| real player for 1 turn, then rules of thumb | +0.4 | +5.1 | -0.5 | 0.58 |
| real player for 2 turns, then rules of thumb (used now) | -0.5 | +3.2 | -0.3 | 0.58 |
| real player for 4 turns | -0.4 | +3.4 | -0.4 | 0.70 |
| **real player to the end** | **-1.2** ±0.8 | +1.9 ±1.5 | +0.4 ±0.7 | 1 |

The rules of thumb block so badly that attacking always looks good. `MonteCarlo` judges with the same playouts, so its
attacks deserve a look as well.

**Collected twice.** As in 23, a library against itself played each game twice. Both were always on the same side of
the split, so no result was inflated, but half of the first data was copies.

**Sensible rules are mostly known already.** Of 15 rules written by an agent before it had looked at mistakes, the data
kept 9. One of them says "do this more often". The other 8 say that `Heuristic` is right not to: attacking because they
are nearly dead costs 3.7 points against what it does anyway. So rules have to aim at where it is *wrong*.

**Larger trees are better.** With 16 leaves for each tree, the promised gain for each decision was 0.18 points, with 64
it was 0.34 (±0.07).

**One rule for each card doesn't work with so little data.** 50,591 decisions were about 2,887 different cards, half
of them with 3 cases or fewer. 15 cards looked like something `Heuristic` gets wrong. In the games that judge, those
entries were worth 0.4 points on average, which is nothing. Rules about what a card *does* put the cases of many cards
together. A card gets its own entry only if it is unlike all others.

### 24.4 Network or thousands of rules?

| | Library | Network |
|---|---|---|
| Against each other | **64.4%** ±2.1, unseen sets **68.3%** ±2.0 | |
| Against `Heuristic`, known sets | **52.7%** ±1.0 | 41.3% ±1.7 |
| Against `Heuristic`, unseen sets | **51.7%** ±0.6 | not measured for this one |
| Where it began | 50% | 22.6%, a rough copy |
| What it gained | about 3 points in 1.5 hours | **19 points in 13 minutes** of self-play |
| Games per second | 55 | 120 against another network |
| One can read why | yes | no |

**Today the library is better, because it begins with everything that `Heuristic` knows.** What it can become is
limited: it only chooses among the answers that `Heuristic` thinks of, and it looks one decision ahead, not at plans. Decks
with one strange way to win need several unusual plays in a row, and none of them looks better alone. The network
has none of these limits and learns far more from each hour, but starts lower. That it overtakes the library is likely
and **not shown**: its gains get smaller as well.

### 24.5 What to do with it

1. **The library teaches the network** (G15): done, E8 and section 25. The judged decisions aren't used for it yet. It is a better teacher than `Heuristic`, and each judged decision says how
   good *every* answer was, where a game only says who won.
2. Facts that are missing: what the opponent may have in hand, what a card means for the rest of the deck, whether a
   removal spell has a better target later. If the loop stalls, this comes before more rounds.
3. More playouts where two answers are close, and none where all agree.
4. The other way round: where network and library disagree, look into it. That is where one of them is wrong.
---

## 25. What strong players work out, as inputs

The owner's request of 29 December 2026: engineered features after all, taken from what strong players keep in mind,
and as much of the uncertainty as possible. This changes 2.2 and 5.2: **what follows from the visible game by
arithmetic may go in.** What to *do* about it stays out: there is no "play around the trick", only how likely the trick
is. A network can ignore any of these numbers, so it can still learn out of them.

The code is `crates/bot/src/think.rs`. It is the part `facts` (`--parts facts`): 74 numbers about the game and 16 about
each option, behind the old ones. Networks without it see what they always saw.

### 25.1 From the concept to the number

| What strong players ask | Numbers |
|---|---|
| **Who is faster?** (race, clock, "who is the beatdown") | for each side the part of the other's life that goes per turn: without blocks, through the best blocks, and with creatures that nobody can block; the difference |
| **Can I win now? Do I die?** | damage now against life, with and without blocks, for both; what the unblocked attackers will deal |
| **What must stay at home?** | the fewest blockers that survive the next attack, and how many creatures are free to go |
| **Card advantage** | cards on the board and in hand, both sides, and the lead; the lead in power |
| **Tempo** | the most mana that the hand can use now, and what would be left over; land drops missed; spells that are still too expensive |
| **Inevitability** | turns until each library is empty; mana value of what is still to come |
| **What will I draw?** (outs) | exact chances from the own list: land in 1, 2, and 4 draws, creature, removal in 1 and 3, a spell for next turn, the last damage in 1 and 3 |
| **What do they have?** | cards nobody has seen, and how many are probably lands; the colors they play; the chance that they can use removal, a trick, a counterspell, or an ambush **with the mana and colors open now**, and next turn |
| **What does their play say?** | mana left unused last turn with cards in hand, how many turns were like that, attackers that run into a better blocker |
| **What happens if I attack or block with this?** | who can block it, who dies, whether a double block kills, share of the life total |
| **What if I cast this?** | mana left afterwards, whether another instant could still be paid for, whether the damage kills the target |

### 25.2 How likely something unseen is

- **Own draws** are exact: the list and everything drawn from it are known.
- **Their hand** is an estimate. `mtg-bot prior FOLDER,...` counted, in the decks for *training* only, how many cards of
  each kind and mana value a deck has per color. From that come the cards that they can pay for with what is open, minus
  what was seen, and then the chance that at least one of them is among the hidden cards. Exam decks were never counted.
- **No learned guess of the hand.** MagicLP tried one: −0.002 and +0.004 with ±0.007. But knowing the true hand was worth
  +0.048 in its search. So the information is worth something, and exact arithmetic is what it apparently never tried.

`mtg-bot beliefs FOLDER,...` plays games and compares what was said with the real hand **[M]**, 300 games each:

| Said | True, known sets | True, sets never seen |
|---|---|---|
| 3% that they can answer now | 6% | 3% |
| 29% | 29% | 27% |
| 45–46% | 31% (221 cases) | 52% (197 cases) |
| 66–67% | 54% (24 cases) | 56% (16 cases) |

The first version said that a hidden card is a land in 37 to 41% of cases, and 23 to 25% was true: people play their
lands and keep their spells. With a factor of 0.6, taken from training decks, it says 24%, and 24% is true there, 23% in
sets never seen. When it says 15%, it is still too low (26% and 20%).

These hands belong to `Heuristic`, which doesn't bluff and seldom waits. **Against a player that does, the chances
will be wrong in another way**, which is why what they did is an input of its own.

### 25.3 What they are worth

**Taught by the library**, 30,000 games, 1,800 batches (2.3 minutes), the same for all **[M]**. Matches of 3,000 games.
"Error" is for choices in games that were held back.

| Network | Error: attacks | blocks | priority | against the plain one, known sets | unseen sets |
|---|---|---|---|---|---|
| Plain | 0.321 | 0.775 | 0.244 | | |
| **All facts** | 0.213 | 0.588 | 0.243 | **55.9% ±1.2** | **57.0% ±1.3** |
| All facts, second seed (against a plain one with that seed) | 0.207 | 0.583 | 0.241 | 55.1% ±1.3 | 55.2% ±1.2 |
| Only those about an option | 0.212 | 0.591 | 0.244 | 55.2% ±1.2 | 56.0% ±1.3 |
| Only those about the game | 0.313 | 0.746 | 0.239 | 51.6% ±1.2 | 53.6% ±1.2 |
| All but the odds and what the opponent did | 0.220 | 0.582 | 0.241 | all facts win 50.4% ±1.1 against it | 51.8% ±1.2 |

**Then 13 minutes of self-play each**, one run each:

| Wins against | Plain, known / unseen | Facts, known / unseen |
|---|---|---|
| `Heuristic` | 44.0 / 36.5% | **48.5 / 40.0%** (±1.6) |
| the library | 39.9 / 31.5% | **45.1 / 36.1%** (±1.6) |
| the best network before (E6) | 51.8 / 52.1% | **58.0 / 58.1%** (±1.5) |
| each other | 44.9 / 44.6% | **55.1 / 55.4%** (±1.3) |

The facts cost little time: 89 rounds in 13 minutes, against 93.

### 25.4 What we learned

- **What a choice leads to is worth most.** 16 numbers about who blocks, who dies, and what mana is left bring nearly
  all of the gain while copying. A sum over objects can't work that out (22.1), and here it doesn't have to.
- **The odds aren't used. This failed so far.** With the odds and the opponent's past switched off, the finished network
  plays just as well: the whole one wins 49.8% ±1.1 and 49.9% ±1.0 against itself without them. Without *any* number
  about the game it loses clearly (59.4% and 57.9%), so the test does notice what is used.
- **Why, probably [H]:** the chances are right (25.2), but nothing in the gym rewards minding them. The library has no
  fact about hidden cards, so there was nothing to copy. And few hold a trick on purpose: in games
  of `Heuristic`, the chance of an answer is about 3% in nine of ten decisions (not measured for self-play). By section 6, a bot learns what its games demand.
- **So the next step for uncertainty is the gym, not more numbers:** opponents that keep mana open and use tricks well,
  decks with more instants, starts from positions where the opponent has open mana and cards. Then the same test again.
- **Unseen sets stay about 8 points behind** known ones against `Heuristic`, with and without facts.

## 26. The bots in the playtester, and which is best (30 December 2026)

A person can now play against each bot: `uv run mtg-playtest`, 2 players, "Bot". `crates/bot/src/guest.rs` lets a bot answer in
a game that somebody else runs, `mtg_sim._native.Bot` is the same for Python, and `mtg_playtest/bots.py` lists them. The network
is `playbook/network.bin`, a copy of `net.bin` of the run `2026-12-29-212215-e8-play-facts` (E8). Without that file, it isn't offered.

**The strongest is `search:80`, bot 1 of the outline (`search.rs`), then `MonteCarlo(40)`.** The bots that we trained had never met either.
Each pair of games has the same cards from both seats. "Draft" is the decks for exams from six known sets (FDN, BLB, DSK, OTJ, WOE,
TDM), "60 cards" the six decks of the playtester without a commander:

| | Against | 60 cards | Draft |
|---|---|---|---|
| **`search:80`** | `MonteCarlo(40)` | **56.5% ±3** (400 games: 55.0 and, repeated with other shuffles, 58.0) | 51% ±8 (100) |
| `MonteCarlo(40)` | the library | 54.5% ±4 (200) | 64% ±7 (100) |
| `MonteCarlo(40)` | the best network | 59.0% ±4 (200) | 65% ±8 (100) |
| `MonteCarlo(200)` | `MonteCarlo(40)` | 50.5% ±4 (200) | |

- **More imagined games don't help `MonteCarlo`.** Five times as many change nothing that shows. `search:80` has a better player inside, but it also differs
  in what it compares, so which of these helps isn't known.
- **`search:80` takes 1.5 to 2 times as long** for a decision as `MonteCarlo(40)`: 61 to 65 ms against 39 to 41 on average with 60 cards, 153 against 78 in draft, on a busy computer.
- `search:80` against the library and the network wasn't tried.

**A mistake that a person found: Prey Upon into a Nantuko Husk.** The Husk's controller sacrificed a creature in response, and the bot lost
its Kird Ape and the card for nothing. Cause: `Heuristic` keeps everything that lasts for a turn for combat, so nobody in an
imagined game ever saved a creature from a spell; and the search compared whether to cast, but not at what. `answers` lets the bot and the
players inside save what they would lose (`save` in `search.rs`), and `targets` searches targets too. **It takes both:** in that position, the old one was
wrong 8 times of 8, `answers` alone 8, `targets` alone 6, both together 0. It is a test (`crates/bot/tests/search.rs`).

| `search:80,answers,targets` against | 60 cards | Draft |
|---|---|---|
| `search:80` | 52.5% ±3 (200) | 49.5% (300 games: 45.0 ±6 of 100 and, repeated with other shuffles, 51.7 ±4 of 200) |
| `MonteCarlo(40)` | 56.0% ±4 (200) | |

So it repairs a mistake that people see and exploit, and **no gain in strength shows**. It thinks 15 to 25% longer. The playtester uses it.
- Neither search is quite fair to a person: like the library, they use `sample`, which knows the exact cards that a person hasn't shown yet, though
  not where they are (outline, "The flaw of `sample`").

**Nothing is lost on the way into the playtester.** Through the new way, on the same six sets against `Heuristic`, the library won 54.1% ±2.5
(1,500 games; 52.7% before) and the network 46.1% ±4.4 (500 games; 48.5% before).

**Bot 4 is there too, as "Network with search" (1 January 2027)**, `both:80,attacks,blocks,casts,2+0` over the same `playbook/network.bin`. That is *not*
the champion of `bot_experiments/m4.md`: that network isn't in the repository, and it learned only the two decks of rung 1. This one learned from 15 sets
in draft. With the 60-card decks:

| Bot 4 with this network against | Wins | Games | Milliseconds for a decision |
|---|---|---|---|
| `search:80,answers,targets` | **42.0% ±3.6** | 300 | 25 against 48 |
| `MonteCarlo(40)` | 51.5% ±4.6 | 204 | 25 against 26 |
| the same network alone | **62.5% ±6.4** | 120 | |

- **So the search of bot 1 stays the usual one.** The playtester calls it "2027", by the owner's wish. The search helps this network as much as it helped the champion (57.8% there), but begins lower.
- A first try of 24 games said 50% against `search:80,answers,targets`, which was luck.
- To try another network here: put its `net.bin` in the place of `playbook/network.bin`, and measure it in the same way before changing the order in `bots.py`.
- In a game with a person, it puts its memory away after each decision (`both::Memory`). A test shows that it decides the same.
