# Step 5: the hard part, hidden information

29 December 2026. **[F]** fact: read in our code or notes, arithmetic, or run on the engine for this step. **[E]** estimate.
**[G]** guess. "3, section 7" means section 7 of `docs/bot_outline/3-hidden-games.md`. No new outside source was opened for this
step: results from other games come from notes 2 and 3, which have the links.

**Times** are for the MacBook Air, taken as twice the time on this M2 Max [E].

---

# Condensed version for the outline

## Where to start

If all cards lay open, choosing a play would only be a matter of looking ahead. Hidden cards add three questions:

1. **What could they have?** Deal the unseen cards at random many times. Each deal is a **world**.
2. **What do they probably have?** Some worlds fit their behavior better than others. Those probabilities are a **belief**.
3. **What do I do, without knowing which world is real?** You need *one* play for all worlds that look alike to you.

The third question is the hard one, and more or better guesses don't answer it. So we begin there.

## What is hidden

| Hidden | Matters | When it enters the ladder |
|---|---|---|
| **Library order** | Much luck, but nobody can know it. Dealing it at random is right | from goldfishing on; never needs a model |
| **Their hand** | Most: is this attack or spell safe? | hidden hands with known lists; fully with tricks and removal |
| **Their intentions** (why did they attack, or leave mana open?) | The best evidence about the hand | tricks and removal |
| **Their decklist** | Which hands are possible at all. Can wait while both lists are known | unknown deck from a known pool |

## The flaw of the sampler

`sample` shuffles the opponent's *real* unseen cards and calls all hands equally likely.

- **Knowing the list is fine** where the rules of the test say that both lists are known. It is cheating against an unknown deck.
- **Equal hands are fine** only if the opponent hasn't had a chance to act on them. Say the opponent keeps one card, didn't play a land, and left four lands untapped. Unseen are 12 lands, 12 creatures, and 6
  instants. Counting says 20% for an instant. If they would have played a land 95% of the time and a creature 90%, it is
  **77%** [F, arithmetic on assumed habits].

What replaces it, from cheap to expensive:

| Step | Engine change? |
|---|---|
| 1. Weigh hands by simple habits, as above | no |
| 2. Weigh hands by asking a model of the player, "would you have done this with that hand?" | yes: put a chosen hand into a world |
| 3. Draw the decklist from a pool of decks that fit the cards seen | yes: give the sampler a list |
| 4. A network that proposes likely hands, trained on our own games | as 2 and 3 |

## Why searching sampled worlds misleads

**The position.** Your turn, first main phase. All of it can be set up with `Position`, and I solved it on the engine [F].

| | You | Opponent |
|---|---|---|
| Life | 4 | 5 |
| Battlefield | 1 Swamp, 5 Mountains, all untapped | 6 untapped Islands, Air Elemental (4/4, flying) |
| Hand | Duress, Cabal Therapy, Lava Axe | 1 unknown card |

- **Lava Axe** (five mana) deals 5 damage: exactly lethal.
- **Duress** (one black mana): they reveal their hand, and you discard a card from it that is neither a creature nor a land.
- **Cabal Therapy** (one black mana): you *name* a nonland card, then they reveal their hand and discard all cards with that name.

Next turn Air Elemental kills you. Six lands pay for Lava Axe and *one* of the other two. Ten cards are unseen, all of
them cards that one keeps for the other player's turn, so holding one says nothing:

| Card | Copies | Stops Lava Axe? | Duress takes it? |
|---|---|---|---|
| Cancel | 2 | yes | yes |
| Negate | 2 | yes | yes |
| Draining Whelk (a creature with flash that counters a spell) | 1 | yes | **no** |
| Essence Scatter (counters only creature spells) | 3 | no | |
| Unsummon | 2 | no | |

| Play | Really wins | A search that solves each world with open cards believes |
|---|---|---|
| Lava Axe at once | 5 of 10: 50% | 50% |
| **Duress, then Lava Axe** | all but the Whelk: **90%** | 90% |
| Cabal Therapy, then Lava Axe | name Cancel or Negate: 5 + 2 of 10: **70%** | **100%** |
| Give up the turn | 0% | 0% |

The search picks Cabal Therapy and throws away 20 points. In each world it sees their card, so there it names the right one.
In the real game it has to name *one* card for all worlds. It confuses "in each world some name wins" with "some name wins in
each world". This is called **strategy fusion**. More worlds or better probabilities don't help.

The mistake is about *later* choices: Lava Axe at once gets its honest 50%. For the same reason the
search sees no value in finding something out, since it thinks that it knows already. And it never bluffs, since in its worlds the
opponent sees its cards.

**The cheap repair:** let each world be played on by a **fair player**, who sees only its own hand. With `Heuristic` in that role, 200 worlds rated Cabal Therapy 56.5% and Duress 100%: the right choice [F]. (Not 90%, because
the imagined opponent wasted its Whelk on Duress.)

**Our `MonteCarlo` fails earlier.** Nobody in its playouts ever casts a counterspell. It cast Lava Axe in all 100 trials, even when all ten unseen cards were
Cancel, so that it could be *certain* to fail [F].

## The options

| Option | Solves | Ignores | Cost on the Air | One person, one laptop? |
|---|---|---|---|---|
| **Sampled worlds, solved with open cards** | what they could have | later ignorance, bluffs, evidence | no training; solving whole games is out of reach | only as a comparison |
| **Sampled worlds, played on by a fair player** | also most later ignorance | own bluffs | no training; about 1.6 hours for 1,000 games between two such bots | **yes, first** |
| **Information-set MCTS** (one search tree for all worlds that look alike) | one play for all worlds | the opponent seems to know your hand; suffers from many actions | 68 hours for 1,000 games at the 10,000 playouts of the original paper | no |
| **Belief model** | what they probably have | decides nothing by itself | a million games and training: 5 to 10 hours | **yes, but late** |
| **Policy and value networks by self-play** | all of it in principle, bluffs too | whatever its opponents never punish | one to two days per billion decisions | **yes, on small decks first** |
| **Regret minimization** (the method of poker) | everything, with the right rate of bluffs | size | seconds for tiny games; impossible for Magic | **only for exam questions** |
| **Copying an all-seeing teacher** | slow learning | waiting, scouting, playing around | cheap | no |
| **All-seeing critic** (sees all, only grades moves in training) | luck in the lessons | nothing in play | 1.3 to 2 times the learning time | **yes, with self-play** |

**Order:** fair player inside the search, then the cheating bot, then hand weights by simple habits, then self-play with an
all-seeing critic, whose network becomes the fair player inside the search. A learned belief model comes last, and only if the
cheating bot says that it pays. [E]

## The cheating bot

**One search, three levels of knowledge.** The player inside the worlds is always fair, on both sides, so
the imagined opponent never sees our hand.

| Bot | Knows | The step to it prices |
|---|---|---|
| **List** | their list; hand and libraries dealt at random | (the fair bot) |
| **Hand** | also their true hand | the hand |
| **All** | also both libraries | luck of the draw: **no fair bot can ever earn this** |

A fourth, **Pool**, doesn't know the list. It needs the change of the sampler, so it joins at the rung with unknown decks.

- **First an entrance exam.** Ten positions in which knowing the hand changes the right play. If Hand doesn't solve nine, a match
  would show a falsely small gap. Today's `MonteCarlo` would fail.
- **Matches:** Hand against List and All against List, in four matchups: creatures only (as a control), creatures with tricks,
  removal against creatures, counterspells against creatures.
- **Size:** 500 pairs of games each, with the same cards and exchanged seats: ±2.6 points [E]. With two controls about 17 hours: two nights.

| Hand beats List by | Then |
|---|---|
| 5 points or more | build beliefs, simple habits first |
| 2 to 5 | simple habits only |
| under 2, exam passed | leave the hand alone; improve the player and its judgment of positions |
| All gains much, Hand little | the matchup is decided by draws |

**The gap is a price, not a ceiling.** In the position above, knowing the card is worth 30 points to the naive search (70 to 100%). But 20 of
them come from merely searching properly, and the other 10 no fair bot can get. Bluffing isn't in the gap at all.
So the gap decides one thing only: whether to work on *guessing* the hand.

---

# Details

## 1. What is hidden, and in which order to care

### 1.1 Four problems, not one

| | Library order | Hand | Decklist | Intentions |
|---|---|---|---|---|
| Can it be known? | no | partly, from play | partly, more with each card seen | only as habits |
| Right model if nothing is known | all orders equally likely, exactly right after a shuffle | all hands equally likely, only at first | decks from a pool, by how common they are | none |
| Who gives evidence? | effects that look at the library | what they do *and don't do* | cards seen, colors | many games against the same kind of player |
| Error today | none | ignores the evidence | knows too much | ignored |

**Library order can be postponed forever as a guess, but not as a trap.** The deal is right. A search with open cards still *believes*
that it knows its next draw in each world, and holds back a spell for a land that "comes next turn". That is the same mistake as in the
position above. The fair player inside cures it, since it doesn't look at its library.

**How much is it worth?** The only numbers for Magic [F, from 2, section 9.1]:

- The true hand inside a search: about 5 points against MagicLP's own network, 1 to 3 points against another bot. In manabot 1 to 5 points, growing
  with the number of worlds.
- The decklist only, in ByteRL's game: 5.5 points.

Both Magic numbers are from decks of creatures and from bots that may not have used the knowledge well. My position: **expect 2 to 5 points for
the hand in ordinary Limited games, and more with counterspells [G].** That is less than what good search or good training brought there (11 to 17 points). It is
the center of the *explanation*, and perhaps not of the *gains*. The cheating bot decides.

### 1.2 Which rung needs what

| Rung | Hidden | What is needed |
|---|---|---|
| Goldfishing | own library | random deals; no second sight in the search |
| Open cards | both libraries | the same. A good check: here Hand and List are the same bot |
| Hidden hands, known lists | + hand | a fair player inside; equal hands will do, since creature decks have little to hide |
| Tricks and removal | + intentions | hand weights; opponents who hold cards back; the first real test |
| Unknown deck from a known pool | + list | a sampler that draws lists |
| Unfamiliar cards | + a list outside the pool | guesses by color and mana, not by name [G] |

## 2. The sampler

### 2.1 When each simplification is acceptable

**The exact list.** Acceptable: if both players are told the lists; late in a game when nearly all cards were seen; for tests of other
things, *if both bots have it*. Not acceptable: for an unknown deck; for comparing a bot that samples with a network that doesn't (4, section 6);
as a teacher for a fair pupil. It also gives away the exact sideboard (1, section 2.3), which matters only in games with sideboards.

**Equal hands.** Acceptable: opening hands, before anything was decided; cards drawn since their last chance to act; opponents who really act without
regard to their hand. **It isn't harmless against `Heuristic`, although that bot holds nothing back.** On the contrary: a card
that it *didn't* play is one that it couldn't use, so its play says a lot [E].

### 2.2 The example with the unplayed card

One card has been in their hand since before their last main phase. They had four lands to spend and spent nothing.

| Kind | Unseen | Would still be in hand | Weight | Belief | Equal hands |
|---|---|---|---|---|---|
| Land | 12 | 5% | 0.6 | 8% | 40% |
| Creature they could cast | 12 | 10% | 1.2 | 15% | 40% |
| Instant | 6 | 100% | 6.0 | **77%** | 20% |

This is Bayes' rule: count times "how likely would they have acted like this". The habits are assumed. With more careless ones (20% and
40%), the instant still has 45%, and with 30% and 50% it has 38% [F]. So **the direction is safe and the size isn't**. Mix such weights with
equal hands, for example half and half, until they were measured [E].

### 2.3 The replacement, step by step

| # | Step | How | Engine | Cost [E] |
|---|---|---|---|---|
| 0 | Possible worlds only | foretold cards have to have foretell | small change | nothing |
| 1 | Simple habits | draw 64 samples, read their hand in each, weigh by a small table of habits counted from our own games, then draw worlds by weight | **none** if the list is known | 64 × 12 µs = 0.8 ms per decision, against 40 × 3.6 = 144 ms for the playouts: under 1% |
| 2 | Model of the player | for each hand, replay their last few decisions: how likely would the bot itself have done the same? | **change:** put a chosen hand into a world, also into a saved earlier one | 64 hands × 5 decisions × 50 µs = 16 ms, about 11% |
| 3 | Lists from a pool | keep the decks that contain all cards seen, weigh them by how common they are, draw one per world | **change:** a sampler that takes a list | as cheap as today |
| 4 | Learned proposals | a network names likely cards one by one, trained on games in which the true hand is known | as 2 and 3 | section 4.2 |

**Why step 4 has to *propose* hands, not just weigh them.** With 33 unseen cards and 4 in hand there are 40,920 hands. The true one is among
16 samples with a chance of 0.04%, and a random hand shares no card at all with the true one 58% of the time [F, all cards counted as different]. MagicLP
failed exactly there: its samples contained 3.3% of the true nonland cards, and reweighting gained nothing (2, section 5.1). Steps 1 and 2 have the same limit.
They still help because hands of the same *kind* matter ("holds an instant"), not the exact one. A check for each version: if a few samples get
nearly all the weight, draw more.

**Order:** 1 right after the cheating bot, 3 before the rung with unknown decks, 2 or 4 only if 1 gains something and the
gap says that more is left. In step 1, the test is the probability given to the true kind of hand in games held back, and then a match.

## 3. The position

### 3.1 Set it up

```python
me = Side(["Swamp"] + ["Mountain"] * 5, hand=["Duress", "Cabal Therapy", "Lava Axe"], library={"Mountain": 10}, life=4)
you = Side(["Island"] * 6 + ["Air Elemental"], random_hand=1, life=5,
           library={"Cancel": 2, "Negate": 2, "Draining Whelk": 1, "Essence Scatter": 3, "Unsummon": 2})
Position([me, you], turn=15)
```

As a puzzle: **right is Duress, now or in the second main phase.** The list is known. `random_hand=1` deals any of the ten.

### 3.2 How it was checked

I solved it with a short script outside the repository. For each of the five possible cards it tried all plays of ours and all answers of a perfect opponent
to the end of the game, 7,307 positions in all. Left out: mana made in advance, and other ways to pay than the engine advises. Names that aren't in their list were represented by one (Shock). [F]

| Play | Cancel (2) | Negate (2) | Whelk (1) | Scatter (3) | Unsummon (2) | Together |
|---|---|---|---|---|---|---|
| Lava Axe | lose | lose | lose | win | win | 50% |
| Duress | win | win | lose | win | win | **90%** |
| Therapy, naming Cancel | win | lose | lose | win | win | 70% |
| Therapy, naming Negate | lose | win | lose | win | win | 70% |
| Therapy, naming Whelk | lose | lose | win | win | win | 60% |
| Therapy, naming anything else | lose | lose | lose | win | win | 50% |
| Therapy, best name in each world | win | win | win | win | win | "100%" |
| End the turn without a play | | | | | | 0%, whatever they hold |

One line of the script's output needs explaining: passing priority in the main phase also gets 100% with open cards. With an empty stack that only leads to the
second main phase, where the same plays are there. A naive search is indifferent between the two, and wrong either way.

### 3.3 Attempts to spoil it

| Objection | Answer |
|---|---|
| Cast both, Duress and Therapy | There is only one Swamp. And together with Lava Axe it would take seven lands |
| Therapy again from the graveyard | Flashback costs a creature, and we have none |
| They counter Duress or Therapy | Then their only card is gone, and Lava Axe wins. A perfect opponent doesn't. So 90% is a lower limit |
| They respond by gaining life or blocking | No such card in the list, and Lava Axe isn't an attack |
| Therapy misses, but now we know their card. Wait? | Air Elemental deals 4 in the air, we have 4 life and no blocker |
| After Duress shows the Whelk, is something better left? | No. The solver knew the card and still lost |
| Why would they hold just these cards? | All ten are instants or have flash, and none had a good use so far. That is an assumption of the example. If all counterspells were likelier than that, Duress would lead by more over naming Cancel |
| How likely must the Whelk be to turn the choice around? | With one copy each of Cancel and Negate and three Whelks among ten: Duress 70%, Therapy naming Whelk 80%. So a right bot must really count, and this is the **second puzzle**: same position, other list, other answer [F, arithmetic] |

### 3.4 What our bots do

[F, run on the release build of 1]

| Test | Result |
|---|---|
| `Heuristic`, `MonteCarlo(40)`, `MonteCarlo(400)`, 100 trials each | Lava Axe, always |
| The same if all ten unseen cards are Cancel | **Lava Axe, always**, and it lost all 400 and 60 games against themselves |
| Lava Axe at once, both sides `Heuristic`, 3 × 4,000 games | 50.1, 50.4, 50.0% (±1.5), as calculated |
| Repaired search (200 worlds, `Heuristic` plays on for both) | Lava Axe 49.5%, Therapy 56.5%, waiting for the second main phase 56.5%, **Duress 100%** |

- The second line is the proof that the cheating bot can't be built on today's playouts: *certain* knowledge of the hand changes nothing.
- The opponent `Heuristic` does counter Lava Axe in the real game. So the bots are better than the rules of thumb with which `MonteCarlo` imagines them.
- Duress got 100% instead of 90% because the imagined opponent answered it with Draining Whelk. The repaired search is as good as its player inside.
- The repair needs few worlds. Only Negate separates Duress from naming Cancel. The chance that 40 worlds contain no Negate is 0.8^40, about 1 in 7,500.

### 3.5 Second small example: a bluff, and what an attack reveals

**Situation.** The opponent has a 2/2, you have an untapped 3/3. They have one green mana open and one card. In 30% of cases it is Giant Growth
(+3/+3). They may attack, you may block. **The payoffs are assumed**, to keep it small; they stand for the rest of the game:

| | They win |
|---|---|
| no attack | 40% |
| attack, no block | 60% |
| attack, block, Giant Growth (your creature dies) | 100% |
| attack, block, no trick (theirs dies) | 0% |

**Three ways to play it** [F, computed]:

| | They win |
|---|---|
| Both play perfectly: they always attack with the trick, and **bluff in 29%** of the other cases; you block **a third** of the time | **50%** |
| They never bluff, and you know it: you never block | 46% |
| You take all hands as equally likely after the attack (30% trick), so you always block; they attack only with the trick | **58%** |

- **An attack is evidence.** Before it, the trick has 30%. If they bluff rarely, it has 60% after it: 0.3 / (0.3 + 0.7 × 0.286).
  A sampler that stays at 30% always blocks and loses 8 points.
- **Hiding is worth 4 points to them.** A search that solves open worlds never finds the bluff: there you see that they have nothing, and block.
- **Formula, for those who want it.** You must be indifferent between blocking and not, or they could exploit you:
  P(trick | attack) × 100% = 60%. They must be indifferent between bluffing and staying home: (1 − block) × 60% = 40%, so you block 1/3.
- Such games have an exact answer, and regret minimization finds it in moments for richer versions. They belong into the exam, scored by how much a perfect opponent
  would win against the bot (0 is best).
- To turn it into a `Position`, the assumed payoffs have to be replaced by a real end of a game. That is still to be done.

## 4. The options

### 4.1 Where the costs come from

Real Limited decks, today's speeds from 1, section 3. All [E].

| | Arithmetic |
|---|---|
| One searching bot, 40 playouts | 0.24 games per second and core × 8.5 = 2.0 a second here, 1.0 on the Air |
| Two searching bots | 1.0 here, 0.5 on the Air |
| `Heuristic` as the player inside | a whole game takes it 1/47 s = 21 ms for 18 turns, so 7 ms for six turns, against 2.3 ms for the rules of thumb (3.6 on the slower build, divided by 1.6): **3 times slower** |
| So two repaired bots | 0.34 a second here, 0.17 on the Air: **1,000 games in 49 minutes here, 1.6 hours on the Air** |
| Information-set MCTS with 10,000 playouts | 250 times as many as 40: 1,000 games against a fast bot take 34 hours here, 68 on the Air |
| A million games for a belief model | 1.4 to 1.9 hours at 150 to 200 a second here, twice that on the Air, plus 1 to 3 hours of training, also doubled. The speeds with a network weren't checked on this computer |
| A billion decisions of self-play | about a day (3, section 9), up to two on the Air. MagicLP's first version needed 15 million per run (2, section 5.1), so a small fixed pair of decks is far cheaper |

### 4.2 Judgment on each

**Sampled worlds, solved with open cards.** Reached expert level in bridge card play and Skat (3, section 4), where solving a world exactly is cheap and
no new cards arrive. A game of Magic can't be solved: my little position took 7,307 steps for one turn, and an ordinary turn has far more. Keep it as the *example* of the flaw.

**The same with a fair player inside.** First choice. In Skat this beat the expert bot (3, section 4). It needs no training, works from the first rung with
two players, and any better player can be put inside later. What stays wrong: it doesn't see the worth of its own secrets, and it believes that the
opponent plays like the player inside. Guard: leave the simple player's choice only for a clear gain. Without such a brake, Ataraxos lost 480 Elo points (3, section 9).
Its cost grows with the player inside, and that is the main risk.

**Information-set MCTS.** Cures the same flaw with a tree that we can't afford, and does badly with many actions (3, section 5). Look at it again
when a network narrows each choice to three or four plays.

**Belief model.** Strong in Skat and Stratego (3, section 7), worth nothing in the only Magic bot that tried (2, section 5.1). It needs three things we lack: a player
that uses the knowledge, opponents whose play says something, and proposals. So it is late, and simple habits come first.

**Self-play networks.** The main road to a strong bot in most sources. A network can't cheat with what it doesn't get, so the flaw above doesn't
arise. But it learns only what its opponents punish: ours ignored open mana, since nobody held a trick (4, section 5). Steps 2 and 3 disagree on whether
to begin with training or with search. **For this part I side with search:** it gives a measuring instrument within days, and training needs opponents that use tricks anyway.
It doesn't follow that search should be the main engine later; step 7 decides that.

**Regret minimization.** Needs a value for each possible hidden hand: 1,326 in poker, 40,920 here even with a known list, and new cards arrive each turn. Not for
Magic. Best for three to five tiny games, whose exact answers are the only honest exam for bluffing.

**All-seeing teacher.** In the position of section 3, a teacher that sees the hand casts Therapy with the right name, or Duress, or Lava Axe at once, all of them always winning.
The pupil who copies it learns "any of these", and that is worse than Duress. Not for play decisions.

**All-seeing critic.** Different: it never proposes a move, it only says how good a position was. Take it along when self-play starts. It must also get the
player's own view (3, section 8.3), and the leak test must prove that the player's inputs don't change with the hidden cards.

## 5. The cheating bot in detail

### 5.1 The bots

| Bot | Their list | Their hand | Libraries | How | Change |
|---|---|---|---|---|---|
| Pool | drawn from a pool | random | random | new sampler | engine, step 3 of 2.3 |
| **List** | true | random | random | `sample` | none |
| **Hand** | true | **true** | random | sample with their hand marked as known | small, in the engine or beside it |
| **All** | true | true | **true** | `copy` | none for the cards; new random numbers for coins and shuffles need a small change, or the report says that these were known too |

- **The player inside is the same in all four, and fair for both sides.** It sees its own hand in the imagined world, and nothing else that is hidden.
- **The imagined opponent doesn't see our cards.** Otherwise two effects are mixed: we know theirs, and we believe that they know ours. The second makes a
  bot timid. A cheater in Skat lost points in some games, perhaps for that reason (3, section 10).
- **The knowledge works at the real decision,** by choosing the worlds, and again at the next one. Inside a world even "our" side doesn't look at their hand. That is deliberate: an all-seeing player inside would
  bring the flaw of section 3 back.
- **All bots get the same number of playouts,** not the same time.

**The player inside, first version: `Heuristic`.** It answers spells and keeps growth effects until blocks are known, and it exists. Before use: does it
use removal and tricks in the exam positions at all? If not, write a small player that does. Speed is the second question.

### 5.2 The entrance exam

Ten positions, each in two versions with the same view for us and another card in their hand, so that the right play differs. For example the position of section 3 with
Cancel (Duress, or Therapy with the right name) and with Unsummon (everything wins, so use a version in which Duress has a cost); an attack into open mana with and
without Giant Growth; a large creature into two open Islands with and without Essence Scatter.

- **Hand** must choose right in at least 9 of 10 pairs. Otherwise repair the player inside; don't play the match.
- **List** must give the same answer in both versions of a pair. If it doesn't, something leaks. This is a strong test and costs nothing.

### 5.3 Matchups

| | Decks | Expected gap for Hand [G] |
|---|---|---|
| A. Control | vanilla creatures against themselves | 0 to 2: there is little to hide |
| B. Tricks | two creature decks with six to eight tricks each, to be built from old sets | 3 to 6 |
| C. Removal | red-green against white-black, in `crates/bot/decks/limited` | 2 to 4 |
| D. Counterspells | a blue deck with six or more against red-green. The blue-black deck in the repository has only three | 4 to 10, mostly for the creature deck |

Report each deck of a pair separately: knowing their hand should help the creature deck against counterspells more than the other way round. Decks
from FRA, HOB, and MSH aren't used.

### 5.4 Games and time

The spread of a pair's average was 0.24 to 0.37 in our matches (4, section 3.2). I assume 0.30 [E]; the first control measures it.

| Pairs | Margin (95%) at a spread of 0.24 / 0.30 / 0.36 |
|---|---|
| 250 | ±3.0 / 3.7 / 4.5 |
| **500** | ±2.1 / **2.6** / 3.2 |
| 1,000 | ±1.5 / 1.9 / 2.2 |
| 2,000 | ±1.1 / 1.3 / 1.6 |

To find a true gain of 5 points with 80% chance takes 280 pairs, for 2 points 1,760 [F, from the assumed spread].

| Match, 500 pairs (1,000 games) each | Games | Air | This computer |
|---|---|---|---|
| Hand against List, and All against List, four matchups | 8,000 | 13.1 h | 6.5 h |
| **Control 1:** List against List with other random numbers | 1,000 | 1.6 h | 0.8 h |
| **Control 2:** List with 80 playouts against List with 40, matchup B | 1,000 | 2.4 h | 1.2 h |
| **Together** | 10,000 | **17.2 h** | 8.6 h |

- Control 1 has to include 50% in its margin, or the program is wrong. It also gives the spread.
- Control 2 is the yardstick: what does the same bot gain from thinking twice as long? If that is more than knowing the hand, knowledge isn't the bottleneck.
- **A second round is fixed in advance:** each matchup where the margin of Hand contains 2 or 5 points is played again with 1,000 *new* pairs (±1.9, 3.3 hours on the Air),
  and only that result counts.
- If time allows, Hand and List each against `Heuristic`. MagicLP's gap was 5 points against its own network and 1 to 3 against another bot, so the opponent matters.

### 5.5 What the results mean

| Result | Meaning | Next |
|---|---|---|
| Hand gains 5 or more in B, C, or D | guessing the hand can pay | simple habits (step 1 of 2.3). They should recover at least a quarter of the gap [G]; if less than a tenth, look at better proposals |
| Hand gains 2 to 5 | it can pay a little. A belief recovers only a part, so expect 1 or 2 points | simple habits, nothing learned |
| Hand gains under 2, exam passed | at this level of play the hand hardly matters | the player and its judgment of positions. Measure again on the next rung or after 100 Elo points of progress |
| Hand gains under 2, exam failed | nothing learned | repair the player inside |
| All gains much more than Hand | draws decide | nothing. Nobody can know them |
| Hand *loses* | an error, or knowledge misused | look at the decisions in which the two differ |
| A shows more than 3 | suspicious: little is hidden there | look for a leak or a difference in effort |

**Look at decisions, not only at wins.** For each decision of List, store what Hand would have done. The share where they differ, and the games
lost there, give the puzzles for the loop. In dou dizhu, knowledge changed the result in 28% of the deals (3, section 10).

### 5.6 What can make the gap misleading

**Too small:**

| Cause | Guard |
|---|---|
| Nobody inside uses tricks (true today) | a better player inside, then the entrance exam |
| The opponent never holds back | both sides are the searching bot; decks with tricks |
| `MonteCarlo` leaves lands and passing to `Heuristic`: where that one passes, nothing else is considered | widen the candidates first: always include passing and each castable spell |
| It changes the simple player's mind only for a clear gain, so small advantages of knowledge vanish | the same for all bots; repeat one matchup with 160 playouts |
| The opponent inside doesn't act on its hand as a real one would | exam positions with counterspells and blocks |

**Too large:**

| Cause | Guard |
|---|---|
| All sees coming draws, and perhaps coin flips | never read All as a goal; report it apart |
| With fewer unknowns, all playouts go into fewer worlds, so the cheater also *thinks more precisely* | control 2; one matchup with four times the playouts for both |
| List suffers from the flaw of section 3, the cheater doesn't | a fair player inside reduces it; what remains can be won by better search, not by guessing |
| Decks built full of tricks | say so, and weigh C, the ordinary matchup, most |
| A real leak into List's opponent, or a difference in time | the test in 5.2, and equal playouts |

### 5.7 Why the gap isn't a ceiling, in numbers

The position of section 3, with a perfect opponent [F]:

| Player | Wins | |
|---|---|---|
| Fair, naive search | 70% | |
| Fair, best possible | 90% | **+20 for better search, with no knowledge at all** |
| Knows the card | 100% | +10 that no fair player can get |

The gap says 30. A belief model would have won nothing here, since the hands *are* equally likely. And in the example of the bluff, the 4 points
for hiding show up in no gap at all, since a cheater learns nothing about using its own secrets.

So the gap has three parts: what better search recovers, what good guesses recover, and what nobody can have. A match can't separate them. Two things can:
**puzzles with exact answers** (fair best, naive, and all-knowing, as above), and **trying the cheap repair of the search first**, so that the first part is small
before the gap is measured. That is why the order is: repair, exam, match.

## 6. Weakest points, and what would settle them

| Doubt | Cheapest test |
|---|---|
| Is `Heuristic` good enough, and fast enough, as the player inside? The factor of 3 is an estimate, and it may misuse tricks | ten exam positions and 100 games: an hour of computing, plus writing it |
| Does the repair win games, or only puzzles? | repaired against today's `MonteCarlo`, matchup B, 500 pairs, first with the same playouts, then with the same time |
| The position is an extreme one: such choices of a name are rare in Limited | count in stored games how often two worlds with the same view get different *later* plays; the puzzles come from there |
| The spread of 0.30, and all expected gaps | control 1, and the match itself |
| Do simple habits describe any opponent but our own bots? | not testable without foreign opponents. Until then, mix with equal hands |

**Not checked:** whether the cards of the example also appear in one of the three closed sets. The position is an exercise on rules and trains nothing.

The scripts are outside the repository and will be lost: a solver for the position, the trials of 3.4, and the arithmetic of 3.5 and 5.4. Section 3.1 and the
tables are enough to repeat them.
