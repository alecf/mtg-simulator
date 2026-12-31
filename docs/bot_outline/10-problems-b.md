# Step 10, second half: problems 48 to 100

29 December 2026. **[F]** fact: read in our code or notes, or arithmetic. **[E]** estimate. **[G]** guess. "7, section 6.1" means that section of
`7-architecture.md`. No program was run for this step, and no outside source was opened.

## Table for the appendix

**Handled by:** *rules*, *search*, *network* (the learned model that proposes moves), *judge* (the learned model that says who is winning), *worlds* (the
source of imagined hands and lists, our belief model), *ignored*. **First rung:** 1 to 6; "outside" means on no rung.

**Three kinds of test.** *Twin:* two positions that differ in one thing, and the right answer differs too. *Loss:* points given away against the
best answer, each answer played on 512 times in fresh worlds, averaged over many positions. *Match:* the same bot with and without this
one part, 500 pairs.

| # | Problem | Handled by | First rung | Test |
|---|---|---|---|---|
| 48 | Many possible attacks | search over 10 complete attacks; network creature by creature | 1 | 100 boards with up to 6 attackers: play out all 64 attacks. In 90, the candidates must include one within 2 points of the best |
| 49 | Even more possible blocks | search: all if up to 32, else proposals | 1 | Vastwood Gorger (5/6) attacks two Centaur Coursers (3/3), no mana open: the double block, which kills it, must be a candidate and be rated by playouts |
| 50 | An attack is as good as the best block | search with a fair player inside | 1 | Where the bot leaves `Heuristic`'s attack: play both to the end with real bots, 1,000 cases. Gain above 0 by 2 standard errors |
| 51 | Tricks reverse combat | worlds, search; player inside must use tricks | 1 | Ten twins: opponent holds Giant Growth or a land. The bot told the hand must solve 9; the fair one must answer both alike |
| 52 | Surviving the counterattack | search; clock as an input | 1 | Twin: attacking with everything leaves us facing a lone Gorger (power 5), at 5 life or at 6. Hold back only at 5 |
| 53 | Racing | search and judge | 1 | 20 races without blocks, libraries of lands only, solved exactly. The right side of "race or defend" in 18 |
| 54 | Seeing our lethal | search; exact damage facts | 1 | A program tries every line of one turn in 5,000 stored positions. Where a win is certain, the bot must win at least 98% |
| 55 | Seeing their lethal | the same, sides exchanged | 1 | In lost games, go back one turn: the share where another play survived the visible attack must stay under 2% |
| 56 | Which trades are good | search and judge | 1 | 300 offered trades from stored games, taken and refused. Average loss under 1 point, also separately for low life |
| 57 | Dividing damage | rules (`divide`), not searched | 1, fully 3 | 200 multiple blocks: try all divisions. The rule must kill the most valuable possible set in 99%. Include deathtouch with trample |
| 58 | First strike, double strike | engine facts, search | 3 | Twin: Inspiring Paladin (3/3, first strike on its own turn) or a plain 3/3 attacks into a 3/3. Only the Paladin is free to go |
| 59 | Evasion | engine facts ("who can block") | 1 | Twin: at 3 life the opponent has a Baloth or a Griffin untapped, no tricks. Our Assault Griffin wins at once only against the Baloth |
| 60 | Player, planeswalker, or battle | rules first, search moves single attackers | 3, if a list has one | Twin: the opponent is within reach of a lethal attack, or 1 life above it with a planeswalker about to win. The target must change |
| 61 | Chump blocks | search, judge | 1 | Twin: a Baloth (4/4) attacks, we have one Bear, at 4 life or at 18. Block only at 4 |
| 62 | No fixed exchange rate | judge, then network | 1 | On fresh games, stated chances in ten groups must be within 3 points of real results. Agreement with real games at least 0.65 |
| 63 | Value depends on matchup | network with their known list | 2 | Discard at the end of turn, their list with or without creatures: Murder must be kept against the first, thrown away against the second |
| 64 | Value depends on the turn | judge, network | 1 | Exchange Siege Mastodon for Savannah Lions in hand on turn 1 and on turn 12. The judge's change must have the sign that 5,000 games show |
| 65 | Synergies | network (sums and maxima) | 3 | Healer's Hawk and Ajani's Pridemate: neither, each, both. The judge must find at least half of the extra value that 5,000 games each show |
| 66 | Same life, different danger | judge with their list | 2 | We are at 3 life, same board, their list red or black. The judge's gap must be within 3 points of the gap in real games |
| 67 | Static effects | engine works them out; network | 3 | Removal on a creature that enlarges three others, or on a larger plain one: 50 boards, loss under 2 points |
| 68 | Slow engines | judge; **weak**, search is too short | 3, fully 6 | Rate the same play after 16 decisions, after 48, and at the real end. More than 3 points of difference on average fails |
| 69 | Who attacks, who defends | network; clocks as inputs | 1 | Same board, other remaining libraries (many Gorgers or many Bears): how often it attacks must move the way playouts say |
| 70 | Inevitability | judge; **weak** | 2 | Stalled board, Air Elementals left in only one library. The other side must break the stall if playouts to the end say so |
| 71 | Must-answer threats | search, network | 2 | One Murder: Air Elemental that we can't block, or Zombie Goliath that we can. Twin with our own flying blocker. Loss under 2 points |
| 72 | Premium removal now or later | search, their list | 1 | Rebuke in hand, a Bear attacks. Twin: four Baloths and two Gorgers are unseen, or all are in the graveyard. Hold only in the first |
| 73 | Overextending into a wipe | worlds, if the player inside casts wipes; until then ignored | 3 | Their list has 0 or 4 wipes: creatures cast into five open lands must drop. In a match the careful version must win more |
| 74 | Price of playing around | worlds and search | 1 | One solved position, 0 to 6 Rebukes unseen: the attack must stop once, at most one copy away from the exact point |
| 75 | Playing to your outs | search with random libraries | 1 | 20 solved positions, lost except for one draw. Only one play keeps that chance: found in 18 |
| 76 | Closing a won game | judge; **weak** | 1 | Start 2,000 games where the judge says 95% or more. Real wins at most 2 points below that, and no cut-off games |
| 77 | A turn is one plan | network; search looks at one decision | 1 | Boards with up to 4 castable cards: list all whole turns. Loss of the bot's turn under 1.5 points |
| 78 | No fixed action list | `next_picks`, each step scored | 1 | 100,000 decisions of random games: every offered step gets a finite score, probabilities add up to 1, every answer is accepted |
| 79 | Versions of one spell | network in small steps; up to 12 answers in search | 3 | Burst Lightning, all targets, with and without kicker: list all. The candidates hold one within 2 points of the best in 90% |
| 80 | Few passes matter | network's certainty decides what is searched | 1 | Search 2,000 random decisions that were *skipped* as certain. Fewer than 1% may cost over 3 points |
| 81 | Orders with the same result | merging equal options; no tree | 1 | Compare candidates by the position after they resolve. Under 5% duplicates; MagicLP had 20% |
| 82 | Loops and combos | rules stop repetition; finding combos: ignored | 3, fully 6 | A deck with a free repeatable ability: 1,000 games, none cut off. Apart from that: 20 solved combo turns, found in 15 |
| 83 | Both act in one turn | search follows whoever the engine asks | 1 | Forbid the bot to act in the other's turn, except blocks. It must lose at least 5 points in a match, else it doesn't use the skill |
| 84 | Large boards | network adds up objects by zone | 3 | Over 30 permanents against under 15: time per decision at most 3 times as long, loss at most 2 points higher |
| 85 | Copying, stealing | engine's current characteristics as inputs | 5 | 100 positions with a creature stolen by an Aura: give the Aura to the other player. The judge must move the right way in 98 |
| 86 | Extra turns and combats | ignored; the engine plays them right | 6 | 20 solved positions where only the extra turn wins. Cast in 18 |
| 87 | Games of different length | learning setting λ; result as the only reward | 1 | Games under 15, 15 to 30, and over 30 turns: the judge's stated chances within 3 points of results in each group |
| 88 | 30,000 cards | definitions and engine facts; learned correction left out at random | 5 | Leave out two learning sets: at most 5 points worse there than in known sets |
| 89 | Text matters | reading the definition; **fails today** | 3, needed by 5 | "Deal 3, draw 1" and "deal 1, draw 3" must get different inputs, and the first be chosen against a 3/3 |
| 90 | New sets | as 88 | 5 | Same cards under new names: at most 3 points lost. Then a set released after the bot was frozen |
| 91 | Different kinds of deck | one network for all | 2 | For each deck, a network trained on it alone: at most 5 points better than the general one |
| 92 | Knowing one's own plan | network with the own list | 3, fully 6 | Same hand and board, two different own libraries: the chosen play must differ where 2,000 playouts say so |
| 93 | Other ways to win | judge, only if trained on it | 6 | 20 solved positions: tenth poison counter or an empty library wins, damage doesn't. Found in 18 |
| 94 | Formats, many players | ignored | outside | 1,000 games of two players with 40 life: stated chances within 3 points. Politics: no test, no promise |
| 95 | Mulligans | boosted trees on played-out hands | 1 | 2,000 fresh hands, kept and not kept, 500 games each: loss under 0.5 points for each hand, and less than the simple rule's |
| 96 | What to bottom | the same trees | 1 | 500 mulligans to six: try all 7 cards. Loss under 1 point |
| 97 | Play or draw | rule: play first | 1 | 10,000 `Heuristic` games for each pairing with the first player fixed (±1.0). If drawing wins over 51%, the rule must change |
| 98 | Sideboarding | ignored | outside | Later: exchange up to 4 cards by simulation. The chosen deck must win more than the original on fresh seeds |
| 99 | Circles between matchups | referee: circle index, results for each deck | 1 | Plant three bots that beat each other in a circle: found with 1,000 pairs each. Three equal copies: no alarm |
| 100 | Which decision lost? | tool for mistakes; judge in training | 1 | Plant one known mistake in 5% of its chances. The tool must rank it among the three costliest groups |

---

## 1. What is really the same problem

The 53 rows need about nine mechanisms. The numbers under 48 are my view of the other half.

| One problem | Rows | One mechanism | One test |
|---|---|---|---|
| **A. Combat is one calculation** | 48, 49, 50, 52, 55, 56, 57, 58, 59, 61 | a list of complete attacks and blocks, with the engine working out who dies | small boards where all answers can be listed: loss of the bot's answer |
| **B. The price of what they may hold** | 51, 72, 73, 74; also 5, 6, 11, 12, 16, 38, 40 | weighted worlds, and a player inside who uses *and fears* tricks | the sweep of row 74: change the number of copies, find the point where the answer turns |
| **C. The end lies beyond the search** | 53, 68, 70, 75, 76, 86, 87; also 25, 32 | the judge at the end of a playout | rate after 16 decisions, after 48, at the real end |
| **D. The worth of a thing depends on the rest** | 62 to 67, 69, 71, 91, 92, 93; also 30, 31 | the same judge, with both lists as inputs | stated chances against results, *separately* by deck, turn, and life |
| **E. A turn is one plan** | 77, 81; also 34, 35, 39, 42, 44, 46 | the network carries the plan; the search checks single steps | whole turns listed on small boards |
| **F. Where to spend the thinking** | 80, 83; also 36, 37, 47 | the network's certainty | search a random sample of what was skipped |
| **G. Anything can turn up** | 78, 79, 84, 85, 88, 89, 90; also 9, 27, 28, 29 | steps scored by description, definitions, engine facts | leave cards out |
| **H. Before the game** | 95, 96, 97, 98; also 13 | simulate each choice with a fast bot | the same, on fresh deals |
| **I. Who or what was to blame?** | 99, 100; also 17 | the referee and the tool for mistakes | plant the fault |

54 and 55 are one calculation with the sides exchanged, and 75 is 54 with one unknown card. 95 and 96 are one question.

**What follows for the design**

1. **C and D are one part: the judge.** It carries 18 of 53 rows, and in bot 1 it is a hand-written sum. So bot 2 isn't a
   three-day extra but the most widely used repair. Its exam should be split by group (deck, turn, life, length). A good average can
   hide that it knows nothing about stalls.
2. **A deserves a common tool for bot, puzzles, and mistakes:** list complete blocks, ask the engine who dies. It is needed three times,
   so build it once, before bot 1.
3. **B isn't solved by better guesses alone.** It also needs an imagined opponent who reacts to *our* open mana (section 5, hole 2).
4. **F is a blind spot by construction.** Whatever the network is wrongly sure of is never looked at. A random 2% of the
   skipped decisions, searched after the game, finds that cheaply.

## 2. What the design handles badly

| Rows | How badly | Acceptable? |
|---|---|---|
| **49** Double blocks | `Heuristic` plans at most one blocker for each attacker, and attacks as if the opponent did the same (`quick.rs`, `block`, `attack`) [F]. `MonteCarlo` gets there only by adding a blocker to an existing block, or with "everything blocks" (`search.rs`, `other_ways`) [F]. The prototype of step 6 couldn't put two blockers on an unblocked attacker at all (`scripts/6-h.py.txt`, `ways`) [F] | **No.** Repair before bot 1 |
| **74, 51** Making *them* respect *our* mana | Neither `attack` nor `block` in `quick.rs` looks at open mana [F] | Until bot 3, if said openly. Then no |
| **68, 70, 76** Slow plans | 16 decisions are about 1.5 turns (190 a game / 18 turns = 10.6 a turn) [F, arithmetic on 7's estimate]. The rest is the judge's word | Until rung 3. On rung 2 blue is the test |
| **77** Whole turns | The search changes one step, then the player inside goes on. A plan whose first step looks bad alone is never found | Yes, until rung 6. MagicLP's plans for whole attacks gained nothing in 20 pairs (7, section 3), too few to say much |
| **80** Wrongly certain | see F above | Yes, *with* the random sample |
| **89** Text | Two different cards look identical [F, BOT.md 22.1] | On rungs 1 and 2, where each card has its own correction. Repair before rung 5's training, because changing the inputs makes old networks useless |
| **82, 86, 93** Strange ways to win | Nobody finds them. `Heuristic` won 0.6% with the combo deck | Until rung 6, with the honest statement that the bot plays creature decks |
| **94, 98** Many players, sideboards | Nothing | Yes, for the whole project as planned |

## 3. What the list of 100 misses

1. **The opponent isn't you.** Every search here imagines an opponent with our own habits. How far should one exploit a weak opponent, and
   how much does that expose? Row 12 is only about their beliefs. *Test:* the same search with four different players inside; if its
   choices change often, it depends on a guess. This matters on rung 1.
2. **Mixing on purpose.** Row 11 names the bluff, not the *rate*. If the right answer is "in 29% of cases", every bot that always picks the best
   answer is wrong. *Test:* the solved puzzles, asked 200 times. Rung 1.
3. **Rare but decisive positions.** A sure win that needs an unusual play may appear once in 500 games, so self-play hardly learns it. *Test:* results by
   how often a kind of position occurred in training. *Remedy:* start some training games from such positions. Rung 1.
4. **Dividing thinking time.** Row 80 asks *which* decision matters, not how long to think, or how to play under a clock. Fixed work
   is enough until people play against it.
5. **Stalls.** When nobody can attack, somebody must find a plan or lose slowly. In white against white, 5% of games last over 43 turns (6, section 1.2) [F]. It
   lies between 69 and 70, and is the commonest place for useless passing.
6. **Building the deck,** and drafting. Outside this project, but whoever reports "strength" should say that decks were given.

## 4. The two lists of ten

**What the estimates mean:** points that a bot loses on rung 1 if it handles the problem as `Heuristic` does, with everything else done well. They overlap, so **they
must not be added up**. The firm ground is three measurements of step 6 [F]: searching *only attacks and blocks* won 71.9% against
`Heuristic`, 22 points above even; knowing the hand added 7.0 ±2.8; never casting a trick cost 28.6 points.

### 4.1 Probably the most expensive on rung 1

| Rank | # | Why | Points | Cheapest experiment (Air) |
|---|---|---|---|---|
| 1 | **50** Best block against an attack | Most of the 22 points must lie here or in 49, since nothing else was searched | 8 to 14 [E] | the prototype with search only for attacks, then only for blocks, 240 pairs each: 10 minutes |
| 2 | **51** Tricks | 4 to 5 tricks a game, all in combat. Of the peeker's 7 points a fair bot can get a part | 3 to 5 [E] | the prototype with hands weighted by simple habits, 300 pairs: under half an hour |
| 3 | **49** Double blocks | Here nobody makes them on purpose, and the sizes invite them: two 3/3 stop a 5/6 | 3 to 6 [E] | `Heuristic` plus one rule: "add a second blocker if the pair kills the attacker and at most one dies", 600 pairs: minutes |
| 4 | **62** Judging the position | Each playout ends in a judgment. Ours agrees with real games at 0.43 to 0.58. For MagicLP a good value model was worth 5 points against playing to the end | 3 to 5 [E] | the exam of 7, section 6.2, on rung 1's decks: an hour |
| 5 | **74** The price of playing around | The Waiter lost 3.8 points by always waiting, so caution without counting is expensive. So is ignoring Rebuke | 2 to 4 [E] | the sweep over 0 to 6 copies: an hour of computing, and a small solver to write |
| 6 | **80** The passes that matter | Using a trick at all is worth 28.6 points, but `Heuristic` already does. What is left is the better moment. `MonteCarlo` never searches where `Heuristic` passes | 2 to 4 [E] | add priority decisions with a trick in hand to the prototype, 240 pairs: about 15 minutes |
| 7 | **56** Which trades | Nearly every combat offers one, and the hand-written score uses the same values at any life total | 2 to 3 [E] | row 56, 300 trades played to the end: under an hour |
| 8 | **53** Racing | Turns the meaning of every attack around. `Heuristic` only holds back enough to survive the next turn | 2 to 3 [E] | let the prototype decide only when both sides could win within three turns, 240 pairs: 5 to 10 minutes |
| 9 | **72** Rebuke now or later | Six Rebukes, and targets from Bear to Gorger | 1 to 3 [G] | row 72 on 300 stored decisions: under an hour |
| 10 | **100** Which decision lost? | Loses no game directly, but steers all the work. A wrong judge once promised +6.4 for attacks that cost 1.2 (4, section 4.2) | not in points | plant one mistake and look for it: an hour |

**Nearly on the list**

- **54, own lethal:** `Heuristic` counts sure damage before attacking and tries tricks after blocks. What it misses is attacking *because* the trick would be enough. 1 point [G].
- **52 and 55:** it does hold blockers back, though it assumes that each stops one attacker and that there is no trick. 1 to 2 points [G].
- **95, mulligans:** with 17 lands in 40, seven cards have 2 to 5 lands in 88% of cases, 2 lands in 24.5%, 5 in 8.4% [F, arithmetic]. If a quarter of these borderline
  hands are judged wrongly, at 5 points each, that is 0.33 × 0.25 × 5 = 0.4 points [G]. Cheap to repair, but not urgent.

**If I had one hour,** I would do the experiments of ranks 1 and 3. They show whether attacks, blocks, or missing candidates are the
bottleneck, and all of bot 1 depends on that.

### 4.2 Safe to wait

"Safe" means: absent from rungs 1 and 2, *and* adding it later destroys nothing. The surest first.

| Rank | # | Why it can wait | Until |
|---|---|---|---|
| 1 | **94** Formats, many players | Every test here has two players and 20 life. Politics would be another project | never, unless the owner asks |
| 2 | **98** Sideboarding | No match with sideboards exists. It is a loop around the finished bot | best-of-three |
| 3 | **86** Extra turns and combats | On no list. The engine plays them correctly, and the search counts decisions, not turns | rung 6 |
| 4 | **60** Planeswalkers, battles | On no list of rungs 1 and 2, nor in the three decks here. A rule of thumb exists | the first list that has one |
| 5 | **93** Other ways to win | Decking is counted a little by the score; poison and combos don't occur | rung 6 |
| 6 | **82** Finding combos | Needs a specialist anyway. *Not* safe: the guard against pointless repetition, which must work from the first day | rung 6 |
| 7 | **85** Copying, stealing | The engine states what a permanent is *now*, and that is what the network reads | rung 5 |
| 8 | **73** Board wipes | None on rungs 1 and 2. Later the same mechanism as 74, which is practiced from the start | a list with a wipe |
| 9 | **58** First strike, double strike | Not on rungs 1 and 2. The engine works out who dies | rung 3 |
| 10 | **67** Static effects | The same: sizes arrive already worked out. Only the worth of the source must be learned | rung 3 |

**Deliberately not on it: 88, 89, 90.** New cards also appear late, on rung 5. But they decide what the network reads, and a change of
the inputs makes old networks useless. Building can wait, the decision about the format can't. **Also not: 97.** It looks unimportant,
but white against white is slow (24 turns in the middle), so drawing first may be right there. Finding out takes minutes.

## 5. Contradictions and holes in notes 5 to 8

**The important ones first.**

1. **The search removes the bluffs.** Bluffing is supposed to come from the network's randomness (7, section 10). But the search takes over exactly where the network is
   unsure, and then picks *one* answer by a fixed rule (7, section 6.1). A right mix such as "attack in 29% of cases" is by definition unsure.
   So bot 4 would replace it with always or never, and could be *worse* than bot 3 at the center of this project without a match showing it. The brake "only for a clear gain"
   helps only if the "first choice" is *drawn* from the network's probabilities, and 7 doesn't say so. **Repair:** (a) draw it; (b) override only for a gain
   clearly above noise; (c) ask bots 3 and 4 the same solved puzzles, and promote bot 4 only if it isn't worse there.
2. **Bots 1 and 2 can't see the worth of a bluff or of open mana.** The imagined opponent is `Heuristic`, which doesn't look at open mana when
   attacking or blocking [F]. In every imagined world our bluff is blocked and our open mana frightens nobody. So the first puzzle can't be solved,
   and rung 1 probably can't be passed before bot 3. The plan should say that, or give each world another player inside (`Heuristic`, Waiter, and one
   who respects open mana). The second is cheap and should be tried first.
3. **The referee would reject correct mixing.** Step 6 scores puzzles by winning chance lost. Step 8 calls a puzzle solved if "the right answer has at least
   half of the probability", and rejects any candidate that newly loses one. For a bluff of 29% there is no such answer. **Repair:** step 6's score everywhere; reject
   if the average loss grows by more than 1 point.
4. **Two different exploiters.** Step 6: a search with 8 times the thinking time, limit 55%. Step 8: a trained copy, alarm at 60%. And 6 warns against exploiters built like their target,
   while 8 insists on starting from a copy. Both are right: start from a copy (ByteRL), but with a better recipe or more computing (2, section 10). **Proposal:** the search
   for bots 1 and 2, the trained one from bot 3; one limit of 55% for leaving a rung, 60% as the alarm in between.
5. **Rung 1 has no "other decks".** Step 8 demands other decks for the confirmation and 400 for general claims; rung 1 has two decks and three pairings. Step 8
   sees that fixed decks *are* the question, but its rule doesn't. **Proposal:** on rungs 1 and 2 confirm on the same decks with new seeds, and add 6's test
   with exchanged tricks as a report that doesn't decide.

**Smaller ones**

6. **Bot 4 may break the time limit.** 7: 10 seconds for one side of a game on the Air. With 330 unforced decisions for both, 165 for one, that is 61 ms each [arithmetic].
   8 proposes at most 50 ms. Raise the limit to 100 ms, or search less.
7. **Eight worlds are few for a rare trick.** If the chance of a trick is 34%, 18%, or 9%, all eight worlds lack it in 3.6%, 20%, or 47% of cases [F, arithmetic]. Then
   the bot plays as if it didn't exist. **Repair without more computing:** draw some worlds with and some without the trick, and weigh them by the real chance.
8. **A playout of 16 decisions can end in the middle of combat,** since attackers and blockers are chosen one by one. Then the judge sees tapped creatures and no damage yet. Rule: go on until the
   stack is empty and combat is over. It costs a few decisions.
9. **"Blind to open mana" isn't defined** (6, section 2.1, condition 3). A network robbed of an input that it was trained with plays badly for the wrong reason. Either
   train the blind version just as long, or give both the same network and show the blind one a random but legal number of open lands.
10. **Three scripts, two lists.** 6: Never, Waiter, Bluffer. 8: always attacks, never attacks first, holds its tricks. Holder and Waiter are the same. Take all five; but "70%
    against each" was measured for none of the three that aren't built yet.
11. **When to work on guessing the hand:** 5 says simple habits from 2 points on, 7 says nothing under 3. Proposal: habits from 2, since they cost under 1% of the time; anything learned from 5.
12. **Nobody owns the solvers.** The puzzles, and many tests above, need one program that solves tiny games with hidden cards, and one that tries every line of a turn. Step 5 has a script for the second.
    Neither is in anybody's plan or time estimate. I guess three to five days, and it belongs before bot 1.
13. **A test of blocks needs a trick of its own.** `Position` can't start with attackers declared (1, section 2.4) [F]. So the opponent has to be a script that attacks as prescribed, or the
    position is a saved game.

## 6. Weakest points of this note

- The estimates of 4.1 rest on one evening's prototype. The split between attacks and blocks is a guess until experiment 1 has run.
- Many limits in the table (90%, 2 points) are first proposals. Before a test may reject anything, the strongest bot at hand and a deliberately bad one should
  both take it. If both pass or both fail, it measures nothing.
- Some twins assume that the right answer is obvious. Each has to be confirmed by a solver or by many games before use. The likeliest to surprise are rows 60, 63, and 72.
- "Loss" is judged by playouts, so it inherits their mistakes: no worth of hiding or of finding out. For problem group B only solved positions count.
