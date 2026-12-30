# Step 3: What other games with hidden information teach

*29 December 2026. Research only: no code was changed and no program of the repository was run. Bots for Magic and
Hearthstone are in another step. Every source is in section 13, with how much of it I read.*

**Marks:** **[F]** fact: a source says so, or it is plain arithmetic on such numbers. **[E]** my estimate, with the
reasoning. **[G]** my guess. **[M]** measured earlier in this project ([BOT.md](../BOT.md)); I didn't repeat it.

## Contents

1. [Summary](#1-summary)
2. [The words needed](#2-the-words-needed)
3. [What this computer can do](#3-what-this-computer-can-do)
4. [Sampling worlds and searching each one](#4-sampling-worlds-and-searching-each-one-determinization)
5. [Information-set tree search](#5-information-set-tree-search-ismcts)
6. [Regret minimization](#6-regret-minimization-cfr)
7. [Belief models](#7-belief-models-learned-from-play)
8. [All-seeing teachers and critics](#8-all-seeing-teachers-and-critics)
9. [Self-play with policy and value networks](#9-self-play-with-policy-and-value-networks)
10. [What seeing everything is worth](#10-what-seeing-everything-is-worth-the-cheating-bot)
11. [Comparison table](#11-comparison-table)
12. [Lessons for the outline](#12-lessons-for-the-outline)
13. [Sources, and what I couldn't open](#13-sources-and-what-i-couldnt-open)

---

## 1. Summary

1. **The best recent recipe is simple, and it isn't poker's.** A bot named Ataraxos beat the most decorated Stratego
   player 15 to 1 with 4 draws. It has three parts: a network trained by self-play, a second network that guesses the
   hidden pieces, and a short search over those guesses. The same recipe set records in Hanabi and in the card game
   dou dizhu [F]. Each part is useful without the others, so it can be built one step at a time [E].
2. **Its training doesn't fit on a laptop, the recipe does.** Stratego took about 3,000 hours of a data-center graphics
   card (H100). At equal efficiency that is over 6 years on a MacBook Air. Smaller card games took 48 to 224 card hours
   [F for the hours, E for the conversion]. We need smaller networks, smaller games, and good inputs.
3. **Sampling worlds and searching each works better than its reputation, above all when cards are revealed quickly.**
   It reached expert level in bridge card play and in Skat [F]. It has two real flaws (section 4), and more samples cure
   neither: in Skat, gains stopped at about 160 worlds [F].
4. **There is a cheap repair.** In each sampled world, continue with a player that *doesn't* know the world. In Skat this
   beat the expert-level bot, at about 8 times the cost [F]. `MonteCarlo(40)` already has this shape, but **the player inside never casts anything outside its own main
   phase** [F, read in the code]. So in its imagination nobody ever uses a trick or an answer at the right moment, and no
   knowledge about hidden cards can teach it to play around one. That comes before any belief model (section 4).
5. **Guessing the hidden cards well pays in some games.** In Skat, each better guesser won more points. In Stratego, a
   learned guess instead of a know-nothing one was worth about 70 Elo, or 60% wins [F].
6. **An all-seeing critic is cheap and safe if built correctly. An all-seeing teacher to be copied is risky.** The
   critic only grades moves during training. Its measured value ranges from 2 to 4 points of win rate (dou dizhu) to a
   very large effect (StarCraft) [F].
7. **Poker's method, regret minimization, doesn't fit full Magic.** It needs a small set of possible hidden hands (1,326
   in poker). It is the right tool for tiny Magic puzzles with an exact answer, such as "how often should I bluff the
   trick?" [E].
8. **The cheating bot measures less than the brief hopes.** In Skat, a fair bot with better search gained *more* as
   soloist than a cheating bot with ordinary search. In another Skat study, cheating even lost [F]. The gap between a
   cheater and the same bot playing fairly is a hint, not an upper limit.

**Biggest open question for us:** nobody has shown what any of this is worth in *our* games. Published gains differ by a
factor of ten between games. Section 12 names the cheapest tests.

---

## 2. The words needed

| Word | Meaning |
|---|---|
| **World** | one complete way the hidden cards could lie. "They hold a removal spell and two lands" is part of one world |
| **Information set** | all worlds that look the same to a player. You must choose *one* action for all of them, since you can't tell them apart |
| **Perfect / imperfect information** | everything visible (chess) / something hidden (poker, Magic) |
| **Policy** | a rule that gives the probability of each action in each situation. A *policy network* computes it |
| **Value** | the chance of winning, or expected points, from here. A *value network* estimates it |
| **Mixed strategy** | choosing by chance on purpose, such as bluffing 30% of the time |
| **Nash equilibrium** | a pair of strategies where neither player gains by changing alone. In a two-player game where one wins what the other loses, playing it means that no opponent beats you on average (over both seats) |
| **Exploitability** | how much a perfect opponent, who knows your strategy, would win against you. Zero at an equilibrium |
| **Rollout / playout** | playing a position to the end (or some steps on) with a quick player, to see who wins |
| **Tree search** | looking at moves, answers, answers to those, and so on. **MCTS** (Monte Carlo tree search) grows this tree by many playouts and spends more of them on moves that look good |
| **Reinforcement learning** | learning from the results of one's own games instead of from correct answers |
| **Policy gradient** | the commonest way to do it: make actions more likely if they did better than expected, less likely if worse. **PPO** is a popular version that limits each step |
| **Critic** | a value network used only in training, to say what "expected" was |
| **Self-play** | the opponent is a copy of the bot, or an older version |
| **Entropy, regularization** | entropy measures how random a policy is. Regularization here: a reward for staying somewhat random, so that learning doesn't lock in or run in circles |
| **Belief** | a probability for each world, given what was seen |
| **Elo** | a rating scale. 70 points more means about 60% wins, 120 points about 67% |
| **Ablation** | removing one part of a system to see what it was worth |

**Why hidden information changes the problem.** In chess a position has a value, whatever happened before. In Magic,
"opponent attacks a 2/2 into my 3/3 with two mana open" has no value of its own: it depends on how often this opponent does that
*without* a trick. That depends on how often I would block. And so on, in a circle. Poker research states it plainly:
in such games, states have no well-defined values ([Modicum](https://arxiv.org/abs/1805.08195)) [F].

---

## 3. What this computer can do

| | Number | Mark |
|---|---|---|
| Fast bots | 50 to 190 games per second and core | brief |
| `MonteCarlo(40)` | 0.3 to 0.9 games per second and core | brief |
| Real decks with a small network on both sides, whole computer | 150 to 200 games per second, 13 to 17 million a day | [M] 9.2 |
| Learning, simple network | 42,000 to 48,500 decisions per second | [M] 23 |
| Learning takes, compared with playing | 1.6 times as long | [M] 9.2 |
| Peak speed of the graphics unit of an M2 | about 3.6 trillion operations a second (13.6 for the 38 cores of an M2 Max, times 10/38) | [E] from [Wikipedia](https://en.wikipedia.org/wiki/Apple_M2) |
| The same for an H100 | 67 trillion at the same precision, 989 at the lower precision used for training | [F] [NVIDIA](https://www.nvidia.com/en-us/data-center/h100/) |

So an H100 is worth **at least 19 MacBook Airs**, and probably far more in practice [E].

**The sources disagree about the hardware.** The brief says MacBook Air. BOT.md, section 23, says M5 with 4 fast and 6
slow cores. The computer on which I wrote this reports an M2 Max with 8 fast and 4 slow cores and 32 GB. The outline
should state which one the budgets are for. Below I count **8 useful cores** where I need a number [E].

**What typical jobs cost here** [E]:

| Job | Arithmetic | Time |
|---|---|---|
| 5,000 games of a bot like `MonteCarlo(40)` against a fast one | 5,000 / (0.3 to 0.9 × 8) | 12 to 35 minutes |
| The same with a search 8 times as expensive | × 8 | 1.5 to 4.6 hours |
| 100,000 games by a searching bot, to teach a network | 100,000 / (0.3 to 0.9 × 8) | 4 to 12 hours |
| 1 million games of the network, with the true hidden cards written down (for a belief model) | 1,000,000 / 200 | 1.4 hours |
| Learning once from 1 billion decisions | 1,000,000,000 / 48,500 | 5.7 hours |
| 163 million games, as many as the Stratego bot used | / 150 to 200 per second | 9 to 13 days, **3 to 5 weeks** with learning |

The last line is reachable in *games*, but not in *network size*: the Stratego bot's network for moves had about 12.6
million parameters and took 208 billion steps, some 1,300 per game [F].

---

## 4. Sampling worlds and searching each one (determinization)

**The idea.** You don't know their hand, so deal them 40 random hands that fit what you saw. Solve each one as if all
cards lay open. Play what does best on average. Other names: *perfect information Monte Carlo* (PIMC), "averaging over
clairvoyance". `sample` plus a search is this method.

### The two flaws

**Strategy fusion: "I'll know when the time comes."** In each world, the search picks the best later move *for that world*.
In reality you must choose one move for all worlds that look alike. The author of the bridge program GIB gives the
clearest example ([GIB, section 3](https://arxiv.org/abs/1106.0669)) [F]:

| Line of play | Really works | The search believes |
|---|---|---|
| A: play West for the queen | half the time | half |
| B: play East for the queen | half the time | half |
| C: decide later | half the time (nothing new is learned) | **always**, since each world shows where the queen is |
| D: a line that works either way | **always** | always |

GIB picks between C and D *at random*. The same in Magic (my example, not run on the engine) [E]: the opponent has two
face-down creatures. One of them kills you next turn, and nothing tells them apart. You have one removal spell, or a
sweeper that costs you your own small creature.

- **Wait and kill the right one next turn:** wins in every sampled world, since there the bot sees which one it is. Really 50%.
- **Sweep now:** really wins always, but it costs a creature.

The search prefers waiting. The mistake isn't the sampling. A million worlds give the same answer.

**Non-locality: "they wouldn't have done that."** What a position is worth depends on moves the opponent *didn't* make. If
they attack a 2/2 into your 3/3 with two mana open, worlds where they hold a trick should count more. Uniform sampling
ignores that. A belief model (section 7) repairs much of it.

**What follows:** the method undervalues gaining information, since it thinks it will know anyway. It never bluffs, since
in each world the opponent sees its cards. And it is too pessimistic about its own secrets.

### When it works anyway

[Long and others](https://cdn.aaai.org/ojs/7562/7562-13-11092-1-2-20201228.pdf) built artificial games and compared the
method with the exact solution. Three properties decide [F]:

| Property | Good for sampling | Bad | Magic [G] |
|---|---|---|---|
| **How often the last moves still decide the game** | the result is mostly settled before the end | the last choice still flips it. This hurts most: the search always thinks that the real decision comes later | mixed: many games are settled early, tight races aren't |
| **How fast hidden cards become known** | quickly, a card with each trick (Skat, bridge) | never until the end (poker). Against the exact solution, a middling speed was worst | middling: cards are revealed as they are played, but new ones are drawn |
| **How one-sided positions are** | one-sided | balanced (a small effect) | mixed |

In a tiny poker game, the method broke even against perfect play, but someone who had learned its habits took far more from it than
from a perfect player [F]. **So it can look fine against fixed bots, and be easy prey for one that adapts.** The authors propose
measuring the three properties with random playouts. That is possible here, for each deck, in minutes [E].

### How strong it got

| Game | Result | Cost |
|---|---|---|
| Bridge card play, [GIB](https://arxiv.org/abs/1106.0669) | card play "approximately at the level of a human expert"; all competing programs then switched to the method [F] | a desktop computer, about 2000 |
| Skat, [Kermit](https://www.ijcai.org/Proceedings/09/Papers/236.pdf) | expert level: held its own in 2,300 and 408 hands against two members of a world champion team. The authors note that some of the differences aren't significant [F] | 60 processor seconds per *game* |
| Bridge with a repair, [αμ](https://arxiv.org/abs/1911.07960) | plays the *same* move in all worlds for the next 2 or 3 own moves. As declarer 62.0% instead of 60.2% (20 worlds), 63.2% instead of 62.4% (40 worlds), 500 deals chosen for being close [F]. No margin of error is given, so weak evidence [E] | 1.2 seconds a move instead of 0.1 |
| Bridge, [NooK](https://singularityhub.com/2022/04/03/a-hybrid-ai-just-beat-eight-world-champions-at-bridge-and-explained-how-it-did-it/) (press only) | did better than 8 world champions in 67 of 80 sets. But only declarer play, no bidding, and against bots, not against the humans [F] | not published |

**More worlds soon stop helping** [F]: Kermit improved up to about 160 worlds. 3,200 worlds were no better
([Furtak and Buro](https://skatgame.net/mburo/ps/recmc13.pdf)).

### The cheap repair: a player without second sight

Furtak and Buro kept the sampling, but didn't solve each world with open cards. They *played it out* with a player who
sees only its own hand. The mistake "I'll know later" mostly goes away, since the player in the playout doesn't know [F]:

- With Kermit itself as that player (160 worlds, each with 10 inner worlds): about **7 points more per game** as soloist
  than Kermit, "roughly" 80 points in a tournament list of 36 deals. It is about 8 times slower.
- With a primitive rule-based program as that player, it clearly beat a tree search over information sets (section 5) that
  used the same program: 200 points per list, "roughly what separates World Championship calibre players from average club players".
  It was also about 35 times faster, though the authors say the other program could be made faster.

**For us:** this is the most attractive form of search. It needs no tree, handles any number of actions, and works with
any fair player: `Heuristic`, the library, or a network.

**`MonteCarlo(40)` already is the primitive version.** I read `crates/sim/src/search.rs` and `quick.rs` [F]:

- It samples a world, answers in up to ten ways, and lets rules of thumb play on for everybody, for six turns at most. Then it scores the position.
- "40" is the number of playouts for one *decision*, shared by all answers. Weak answers are dropped after each round.
- The rules of thumb hardly look at hidden cards. (The position score counts how many of the cards in a hand are lands, also in the opponent's.)
- **They cast spells only in their own main phase with nothing on the stack** (`play` in `quick.rs`). So in its playouts nobody uses a
  combat trick in combat, removal in response, or a counterspell, whatever the sampled hand holds.
- It departs from the choice of `Heuristic` only if the gain is at least one point of win rate and one standard error.

What this means [E]: the bot can't see any danger in open mana, even if it is told the exact hand. **A cheating version of it would show almost no
gain from knowing tricks, and the conclusion "hidden information hardly matters" would be wrong.** First the player inside must be able to hold and use an
instant. After that come likelier worlds. The same gap may explain in part why the odds of hidden cards brought nothing so far (BOT.md 25.4) [G].

**What the method needs:** no training, games that can be copied, a fast fair player. **We have all of that.**

---

## 5. Information-set tree search (ISMCTS)

**The idea.** Instead of one tree per world, grow a *single* tree whose nodes are "what I can see". Each playout uses a
new random world, but all share their statistics, so one move is chosen for all worlds that look alike.

From the original paper by [Cowling, Powley and Whitehouse](https://eprints.whiterose.ac.uk/75048/1/CowlingPowleyWhitehouse2012.pdf), 10,000 playouts for each move [F]:

| Game | Against one tree per world |
|---|---|
| Lord of the Rings: The Confrontation (hidden pieces, deep) | clearly better. The authors credit deeper search and less strategy fusion, and later call strategy fusion "not a major factor" here |
| Phantom (4,4,4): four in a row with hidden moves | only the version with one tree per player is better |
| Dou dizhu (many legal plays) | **no better: 42.3% against 43.6%** |

**Why it fails with many actions** [F]: the set of moves possible in *some* world is far larger than in one world, about
ten times in dou dizhu. Almost each playout meets moves never tried before, so nothing is learned about any of them.
Magic is worse: what the opponent might cast differs from world to world.

**What remains wrong** [F]: the bot's own cards are the same in every sampled world. So the opponents in the tree act as
if they knew its hand, and their ignorance can't be used. Bluffing stays invisible. A variant that deals the bot's cards anew when an
opponent moves ([Goodman](https://arxiv.org/abs/1902.06075)) repairs this leak. It won a Hanabi competition in 2018, with 40 ms per move.

**Costs:** 2 to 4 times slower per playout than separate trees [F]. 10,000 playouts for each decision are out of reach
here: `MonteCarlo(40)`, with some 40 short playouts per decision, already manages less than one game per second and core [E].

**Verdict [E]: not first.** Section 4's repair does most of the same without a tree. A tree becomes interesting when a
good policy network narrows the choices to a few.

---

## 6. Regret minimization (CFR)

**The idea.** Play against yourself many times. After each round ask in every situation: "how much better would I have
done with each other action?" That is the *regret*. Next time, choose actions in proportion to their regret. The
*average* of all these strategies approaches a Nash equilibrium, bluffs at the right frequency included. **CFR** stands
for counterfactual regret minimization ([2007](https://poker.cs.ualberta.ca/publications/NIPS07-cfr.pdf)).

This is the only family here with a guarantee, and only for two players where one wins what the other loses. Magic with two players is that.

### Versions and results [F]

| Version | What it adds | Computing | Result |
|---|---|---|---|
| CFR on a table | the basic form | under 14 days on 4 processors | solved simplified poker with 10^12 states |
| [Pluribus](https://noambrown.github.io/papers/19-Science-Superhuman.pdf) | a rough strategy beforehand, then search during play | **12,400 core hours (about $144)**, no graphics cards | beat elite professionals with six players |
| [Modicum](https://arxiv.org/abs/1805.08195) | stops searching early; the opponent may pick among several ways to continue | **700 core hours**, plays with 4 cores and 16 GB | beat two former champion programs narrowly (6 ±5, 11 ±9) |
| [DeepStack](https://arxiv.org/abs/1701.01724) | a value network at the end of a short search | 10 million solved positions as training data | beat 10 of 11 professionals clearly |
| [ReBeL](https://arxiv.org/abs/2007.13544) | self-play plus search over public beliefs | up to 720 V100 cards for data | superhuman in two-player poker |
| [Student of Games](https://arxiv.org/abs/2112.03178) | one program for chess, Go, poker, and Scotland Yard | an amount like 3,500 TPUs working at once | beat the best open poker bot; in chess and Go weaker than specialists |
| [Deep CFR](https://arxiv.org/abs/1811.00164) | networks instead of tables | (not noted) | a poker variant with 10^12 nodes, better than NFSP |
| [ESCHER](https://arxiv.org/abs/2206.04122) | less noise in learning | (not noted) | beat its predecessors over 90% in dark chess. But see section 9: "uniformly noncompetitive" in a later test |
| [Obscuro](https://arxiv.org/abs/2506.01242) | search without listing everything both could know | **no training, ordinary computer, 3 threads** | beat the best human in fog of war chess 16 to 4 |

### Why poker is a special case

- **Few hidden hands.** Two cards out of 52: 1,326 possibilities. Search over *public beliefs* needs a value for *each* of them.
  A Magic opening hand from a known 40-card deck: 18.6 million choices of 7 cards. Even with 33 unseen cards and 4 in hand: 40,920 [F].
  Copies of the same card make it fewer, an unknown deck makes it many more [E].
- **Everything done is seen.** That holds in Magic for most actions, which is lucky. Exceptions: searching the library, face-down cards, scry.
- The authors of ReBeL say themselves that it is intractable where there is much depth and little common knowledge.
  Student of Games must also list all hidden states [F].

### Obscuro: the exception worth knowing

Fog of war chess has information sets of up to a million positions and more. Obscuro keeps *all* of them, samples a few hundred, builds
a small game from them, solves it with CFR, extends it where it matters, and repeats for some 5 seconds [F]. Two lessons:

- **The quality of the position score matters as much as the search.** With a hand-made score instead of the chess program
  Stockfish, it lost 18% to 82% against itself. Still, with the simple score it beat the previous best bot, 55% [F].
- **It had what we lack:** a superhuman score for open positions, and a fast game [F for the first, E for the comparison].

### Is it realistic here?

- **For full Magic: no** [E]. The game is too large for tables, a search needs values per hand, and our engine makes dozens to hundreds of games per second, not millions of positions.
- **For tiny Magic: yes** [E]. "They attack with one creature and two open mana; they have the trick with probability p; I
  may block or not" is a game with a handful of information sets. CFR solves it in less than a second. It gives the *right* frequency of
  bluffs and of calls. That is an **exam with a known answer** for any other method, and a source of examples for the explanation in the outline.

---

## 7. Belief models learned from play

**The idea.** Don't sample all hands equally. Train a network on finished games, where the true hand is known: "given what
you saw, which cards did they hold?" It is ordinary supervised learning, with free labels. Two ways [F for both]:

1. **Guess the cards directly,** card by card ([Solinas and others](https://arxiv.org/abs/1903.09604), Ataraxos).
2. **Ask a model of the player:** "how likely would you have acted like this with that hand?", and weigh each hand by the
   answer. This is Bayes' rule ([Rebstock and others](https://arxiv.org/abs/1905.10911)).

### What it was worth [F]

| Game | Compared | Gain |
|---|---|---|
| Skat, [2009](https://www.ijcai.org/Proceedings/09/Papers/236.pdf) | simple statistics from bids against none | 996 to 779 points per 36 games |
| Skat, [2019](https://arxiv.org/abs/1903.09604) | guess per card against none | +7.6 to +9.4 points per game in suit games, +3.7 to +4.0 in grand, +8.9 to +10.8 in null. One standard deviation is 1.0 to 1.4 |
| Skat, [2019](https://arxiv.org/abs/1905.10911) | model of the player against none | +10.4, +3.6, +6.3 |
| | model of the player against guess per card | +2.3, +0.6 (not significant), +1.6; about 5 times slower |
| Stratego, [Ataraxos](https://arxiv.org/abs/2511.07312) | search with learned beliefs, against beliefs that assume a random player | 2,218 against 2,148 Elo, about 60%. The margins (2,177 to 2,266, and 2,108 to 2,188) overlap a little |
| Hanabi, [Learned Belief Search](https://arxiv.org/abs/2106.09086) | learned instead of exact beliefs | 55 to 91% of the gain of exact search, 4.6 to 35.8 times cheaper |

In Skat nearly all of the gain came when *defending*, where the opponent's bid says most about the hidden cards [F]. The Magic
equivalent would be decisions *against* an opponent who has done something telling: held mana back, attacked into a larger creature, not
played a land [G].

### What it doesn't solve

- **It isn't a decision.** Without a search or a policy that uses it, a perfect guess is worth nothing. This project saw
  that: odds as inputs were right, but the network ignored them [M, 25.4].
- **It believes that people play like the training games.** Rebstock's paper warns that a clever opponent can deceive it [F]. Ataraxos switches off random parts
  of the network during training (dropout), so that it copes better with people who play differently [F].
- **Better guesses don't always win more.** In the same Skat paper, the version with more samples and a better hit rate was worse in null games [F].

### Cost here

The Skat model learned from 20 million *human* games [F]. Labels from self-play are free: a million games take 1.4 hours, and training a small
network on them perhaps 1 to 3 hours [E]. **Affordable.** Exact counting is the baseline to beat: known deck, cards seen,
mana held back. BOT.md, 25.2, already has a first version. Ataraxos trained its belief network only *after* the player was finished, on
its games, since each new player holds different hands in the same situations [F for the order].

---

## 8. All-seeing teachers and critics

In training, the program knows the hidden cards. There are three ways to use that, and they are very different.

### 8.1 Copy an all-seeing teacher: risky

First train a player that sees everything, then let a fair student copy it. For driving this worked very well
([Learning by cheating](https://arxiv.org/abs/1912.12294)) [F, abstract]. There the hidden part (what is on the road) can mostly be
*seen* in the camera image. The student learns to look.

An opponent's hand can't be seen. The paper on the [imitation gap](https://arxiv.org/abs/2007.12173) has the best
example [F]. Several doors, one hides a prize (+2), the others a penalty (−2). One more door needs a code that must be
tried out, but always gives +1. The teacher knows the prize door and opens it. The student copies "open one of those doors", picks at random, and loses on average. Worse: **it never sees anyone try the code.**

In Magic [E]: the all-seeing teacher attacks into open mana exactly when no trick is there. The student sees attacks into open
mana that always succeed, and learns to attack. It never sees playing around a trick, or waiting to learn more.

The Mahjong bot Suphx tried it: "simple knowledge distillation does not work well" [F].

### 8.2 Take the extra sight away slowly: works, unstable

[Suphx](https://arxiv.org/abs/2003.13590) begins with the hidden tiles as inputs and switches them off bit by bit [F]. Then it trains on
without them. The final part needed two tricks (a tenth of the learning rate, rejecting outliers), or it was unstable. The bot was rated above 99.99% of ranked human
players on a large platform. The measured gain of this part is "additional", shown only in a figure, for one training per variant. Each variant took 44 graphics cards for two days.

### 8.3 An all-seeing critic: the best offer

Only the *critic*, which says how good a position was, sees everything. The *player* never does, and the critic is thrown away
afterwards. The idea: "you lost, but they had the perfect draw: not your mistake" removes luck from the lesson. **The player can't learn
to rely on hidden cards, since it never has them** [E].

| Game | With against without | Mark |
|---|---|---|
| StarCraft II, [AlphaStar](https://storage.googleapis.com/deepmind-media/research/alphastar/AlphaStar_unformatted.pdf), figure 3K | 82% against 22% average win rate, in a simplified test against fixed opponents | [F] |
| Dou dizhu, [PerfectDou](https://arxiv.org/abs/2203.16406), table 4 | 73.2% against 71.7% (against DouZero after 1 billion samples), 52.4% against 48.6% (after 10 billion) | [F] |
| Robot arms in simulation, [Pinto and others](https://arxiv.org/abs/1710.06542) | "significantly improves performance" | [F, abstract] |

**In dou dizhu other things mattered more** [F]. The same method without the all-seeing critic *and* without an
intermediate reward got 50.9% and 34.6%. That reward counts how much closer each player came to an empty hand, also with all cards seen.
So "perfect information" went in twice, and the intermediate reward seems to weigh more than the critic. It changes what is learned, though: without it, the
win rate was as high or higher (73.8% and 54.0%) but the points were worse.

**A trap** ([Baisero and Amato](https://arxiv.org/abs/2105.11674)) [F]: a critic that sees *only* the true state gives wrong grades in general,
since it can't tell what the player could know. The correct critic gets **both**: the true state and everything the player has seen.
That is easy to do right from the start.

**Cost here:** one more network in training, nothing in play. Perhaps 1.3 to 2 times as long for each learning step [E]. **It requires that the hidden
cards reach only the critic.** The test for leaks in `crates/bot` must cover that.

---

## 9. Self-play with policy and value networks

**The idea.** One network looks at what a player may see and gives probabilities for the actions. It plays itself, and moves that led to
wins become likelier. It handles hidden information *without modelling it*: a network can't use what it doesn't get, so there is no strategy
fusion. Bluffs can emerge, since the policy is random by nature [E].

### The old objection, and why it weakened

In rock-paper-scissors, simple self-play runs in circles: all rock, then all paper, and so on. For years the answer was
elaborate: averages of all past players ([NFSP](https://arxiv.org/abs/1603.01121)), growing populations
([PSRO](https://arxiv.org/abs/1711.00832)), networks imitating CFR.

A comparison of 7,000 training runs and 345,000 processor hours ([Rudolph and others](https://arxiv.org/abs/2502.08938)) found [F]:

- **Plain policy gradients (PPO and relatives) were as good or better in all five test games.** ESCHER and PSRO were largely not competitive.
- **The important setting is randomness.** The best reward for entropy was 0.05 to 0.2, larger than the usual presets of the common libraries.
- Their own caution: five small games, four of them similar, 10 million steps, one version of each rival. They don't claim to have proven it.

[Magnetic mirror descent](https://arxiv.org/abs/2206.05825) is the theory behind it: pull the policy gently towards a random or older one, and limit the size of
each step. Ataraxos does the same, strong at first and weaker later. Its authors report that relaxing too early gives quick gains, then a collapse of
randomness and a bot that is easy to exploit [F]. Our training already has a "magnet" setting [M].

### Results and costs [F]

| Bot | Game | Training | Strength |
|---|---|---|---|
| **[Ataraxos](https://arxiv.org/abs/2511.07312)**, 2025/26 | Stratego | 163 million games; 16 H100 for a week, belief network 4 H100 for 4 days; under $8,000 | 15 wins, 1 loss, 4 draws against the most decorated player; 38 to 2 against visitors of the world championship |
| the same | dou dizhu | 4 H100 for 2 days, belief 8 hours; 1.9 and 3.3 million parameters | beats PerfectDou and DouZero |
| the same | Hanabi | one L40 card for 2 days per variant (policy) | best scores so far |
| [DeepNash](https://arxiv.org/abs/2206.15378), 2022 | Stratego | 1,024 TPUs, by a later account 2 to 3 months and $3 to 4.5 million, 5.5 billion games | third on a platform for human players, 84% wins there. No search |
| [DouZero](https://arxiv.org/abs/2106.06135), 2021 | dou dizhu | **one server: 48 processors, 4 old graphics cards**, 10 to 30 days | better than all earlier programs, first of 344 bots |
| [PerfectDou](https://arxiv.org/abs/2203.16406), 2022 | dou dizhu | 880 cores, 8 graphics cards, 2.5 billion samples | an early version already beats DouZero with a tenth of its samples (52.4%) |
| [AlphaHoldem](https://aaai.org/papers/04689-alphaholdem-high-performance-artificial-intelligence-for-heads-up-no-limit-poker-via-end-to-end-reinforcement-learning/), 2022 | poker, two players | **one computer, one graphics card, 3 days** | beat the bots Slumbot and DeepStack over 100,000 hands [abstract] |
| Suphx, 2020 | Mahjong | 44 graphics cards for 2 days per training, after learning from human games | above 99.99% of ranked players |
| [AlphaStar](https://storage.googleapis.com/deepmind-media/research/alphastar/AlphaStar_unformatted.pdf), 2019 | StarCraft II | 44 days, many TPUs | top human level. Without human games it was hopeless in the test (149 against 1,540 Elo) |
| [OpenAI Five](https://arxiv.org/abs/1912.06680), 2019 | Dota 2 | 10 months, up to 1,536 graphics cards | beat the world champions |

### What search adds on top

Ataraxos samples hidden pieces from its belief network, tries each move, plays 40 steps ahead *with its own fair policy on both sides*, and
nudges its policy a little towards what worked. That is section 4's repair with better parts. In Stratego [F]:

| Version | Elo | Wins against no search [E] |
|---|---|---|
| no search | 2,095 | |
| search as used | 2,218 | about 67% |
| a fifth of the playouts, a quarter of the depth | 2,169 | about 60% |
| beliefs of a random player | 2,148 | about 58% |
| **without staying close to the network's policy** | **1,733** | **about 11%** |

The last line is the warning: a search that simply picks the best average finds the network's quirks and falls for them. In dou dizhu,
search used only **200 playouts per decision** and gained 0.107 ±0.012 points per game over the network alone, two thirds of
the network's own lead over PerfectDou (0.152) [F]. In Hanabi, search helped every player tested, weak ones most: from 15.4 to 19.5 points of 25 for the
weakest, from 24.42 to 24.66 for the best ([Learned Belief Search, table 2](https://arxiv.org/abs/2106.09086)) [F].

Two hundred playouts per decision is five times as many as `MonteCarlo(40)` makes: about 0.06 to 0.18 games per second and core, so 1,000 games
in 12 to 35 minutes, if the player inside is as fast as today's rules of thumb. **So this form of search fits here** for matches and for
teaching, though not inside each self-play game. A network as the player inside is slower unless many positions are asked at once [E].

### Huge numbers of actions

Dou dizhu has very many combinations per move. Two solutions worked: score each legal action from its own description (DouZero), or
build it up in small steps and search at each (Ataraxos) [F]. The second is our `next_picks`.

### Weaknesses

- **Strong doesn't mean safe.** Against the superhuman Go program KataGo, trained opponents win over 97% *without playing Go well*, by leading it into blunders
  ([Wang and others](https://arxiv.org/abs/2211.00241)) [F]. And Go hides nothing. An opponent trained only to beat our champion is a useful test.
- **Forgetting.** In AlphaStar's test, pure self-play kept a worst result of 46% against its own past versions, with a share of older
  opponents 71%, at the same Elo [F]. So a pool of past champions is cheap insurance.
- **Learns what its opponents demand.** If nobody holds tricks, it won't learn to play around them [M, 25.4].

### What fits on this computer

| Published run | On a MacBook Air at the ratio of 19 | |
|---|---|---|
| Ataraxos, Stratego (3,072 H100 hours) | 6.5 years | **no** |
| Ataraxos, dou dizhu (224 H100 hours) | about 6 months | no |
| PerfectDou's 1 billion samples, *with our small network* | 5.7 hours of learning, plus playing: if a game of Magic has 100 to 200 decisions [G], 200 games per second give 20,000 to 40,000 a second, so 7 to 14 hours | **about a day** |

The last line is the hopeful one [E]. A billion decisions brought dou dizhu from nothing to the level of an earlier best bot. But their network
was larger, and Magic is broader: thousands of cards instead of 54. A fixed pair of decks is the fair comparison.

---

## 10. What seeing everything is worth (the cheating bot)

The brief wants to compare a cheating bot with the same bot playing fairly. Others did [F]:

| Study | Result |
|---|---|
| Dou dizhu, Cowling and others | 56.5% with open cards, 43.6% fair: **13 points**. But the difference was significant in only 1,421 of 5,000 deals |
| Lord of the Rings, the same paper | for one side the cheater was clearly better; for the other, a cheater with several trees was only on a par with fair ISMCTS |
| Skat, Furtak and Buro | cheating soloist: 60.5 instead of 55.2 points. Cheating defenders: hold the soloist to 32.4 instead of 55.2 |
| the same | **the fair bot with better playouts gained about 7 as soloist, more than the cheater's 5** |
| Skat, Rebstock and others, table IV | cheating *lost* 3.3 and 8.5 points per game in two kinds of game, and won 9.8 in the third |

The two Skat studies seem to contradict each other, and the second calls its own result "interesting" without explaining it. A possible reason [G]: whoever
knows the true cards *and* assumes that the opponents know them too gives up on moves that only work because the others are in the dark.

**What this means for the experiment:**

1. **The gap isn't a ceiling.** It measures "this search with open cards" against "this search with sampled cards". A better fair method can beat the cheater.
2. **It mixes two things:** knowing the cards, and assuming that the opponent knows ours. Use a cheater that sees everything but models a *fair* opponent.
3. **Split it up.** Four bots with the same search: uniform hands from an unknown deck, uniform hands from the known list (today's `sample`), the true hand but unknown library
   order, everything. Each step prices one kind of hidden information, which is question 1 of the brief.
4. **Look at positions, not only win rates.** In dou dizhu, knowledge mattered in about 28% of deals. Find those, and they are the puzzle positions for the exam.
5. **A small gap can mean a weak bot.** One that never plays around anything gains nothing from knowing when it should. **That is the case today:**
   nobody in the playouts of `MonteCarlo` ever uses an instant at the right moment (section 4). Repair this first, or the experiment gives a false "no" [E].

---

## 11. Comparison table

"Here" is my estimate for one person with this computer.

| Method | Solves | Ignores | Needs | Best evidence | Here |
|---|---|---|---|---|---|
| **Sample worlds, solve each with open cards** | uncertainty about cards, roughly | bluffs, gaining information, "I'll know later", what plays reveal | no training; games that can be copied | expert level in bridge card play and Skat | **yes**, as a baseline |
| **Sample worlds, play on with a fair player** | also most of "I'll know later" | own bluffs, mostly; depends on the player inside | the same, plus a fast fair player; up to 8 times slower | beat the best Skat bot | **yes, first choice for search** |
| **αμ** (same move in all worlds) | strategy fusion for the next few own moves | assumes opponents see everything | 20 to 40 worlds, a solver for open cards | small gains in bridge | possible; many actions make it expensive |
| **ISMCTS** | one move for worlds that look alike | the opponent seems to know your hand; many actions | about 10,000 playouts per decision | better in 2 of 3 games, even in the one with many actions | weak fit |
| **CFR on tables** | everything, bluffs included, with proof | size | a small game; two players | solved simplified poker, superhuman with search | **only tiny puzzles**, but there it is ideal |
| **CFR with networks and public beliefs** | the same, for larger games | needs few possible hidden hands | hundreds of graphics cards | superhuman poker | no |
| **Search without common knowledge** (Obscuro) | bluffs and information, in large games | may be unsound; a list of all worlds | a very good position score, a fast game | beat the best human 16 to 4 on an ordinary computer | not now; much work, look again when the value network is good |
| **Belief model** | what plays reveal | decides nothing alone; can be deceived | 1 million or more games; a stable player | +4 to +10 points per game in Skat, about 60% wins in Stratego | **yes**, second |
| **Copy an all-seeing teacher** | slow learning | waiting, scouting, playing around | a strong cheater | good where the hidden part can be seen; failed in Mahjong | no |
| **All-seeing critic** | luck in the lessons | nothing in play: only faster learning | a second network; must also see the player's view | 2 to 4 points (dou dizhu); very large (StarCraft) | **yes**, cheap |
| **Self-play with a policy network** | all of it implicitly, bluffs too | explains nothing; learns only what opponents demand | 10^8 to 10^11 decisions, enough randomness | the strongest bots in Stratego, dou dizhu, Mahjong, StarCraft | **yes for small games**, open for real decks |
| **The three together** (Ataraxos) | most of it | exact guarantees | the sum | best in four games | **the direction**, in small steps |

---

## 12. Lessons for the outline

**What I would put into it.** All of these are my judgment [E], resting on the facts above.

1. **Aim for Ataraxos in small:** a fair policy and value network, a belief model, and a short search that stays close to the
   policy. Reach it by steps that each give a complete bot.
2. **Begin with search, not with training.** Sampling plus a fair player inside needs no training and exists. Test two changes
   separately and in this order: a player inside that can hold and use instants, then likelier worlds.
3. **Make the search stay close to its policy.** Leaving that out cost Ataraxos about 480 Elo. For a bot without a network, the equivalent is to deviate from the
   simple player's choice only if the gain is clear. `MonteCarlo` does that already, and so did Hanabi's search [F]. Keep it.
4. **Don't sample more, sample better.** Measure strength at 20, 40, 80, 160, and 320 playouts once. Then stop.
5. **Give the critic full sight and the player none.** And give the critic the player's view too. Don't copy an all-seeing teacher.
6. **Keep the policy random enough during self-play,** reduce that slowly, and watch it as a number. A sudden drop is an alarm.
7. **Solve three to five tiny Magic games exactly with CFR:** a bluffed trick, a block with a possible trick, a held counterspell. Then
   every method has an exam with a right answer, also for bluffing. A win rate can't show that.
8. **Train an opponent just to beat the champion** now and then. It finds what average win rates hide.
9. **Known deck first.** All strong results have a known set of possible hidden cards. No source here handles an unknown deck
   from a large pool. That is the part of Magic where these games teach least, so it belongs high on the ladder.
10. **The gym must make hidden cards matter.** Magic decks where nobody has a trick are the wrong place to test any of this.

**What doesn't transfer from other games**

- Nearly all have a small, fixed set of cards or pieces. Magic has thousands with their own rules texts.
- In bridge and Skat no new cards arrive. In Magic, drawing is a large part of the luck, so knowing the hand helps less and for a shorter time [G].
- Their engines are far faster. The one of Ataraxos aims at some 10 million Stratego positions per second on a graphics card [F].

**Cheapest tests of the open questions** [E]

| Question | Test | Cost |
|---|---|---|
| Does it help if the player inside can cast instants in combat and in response? | `MonteCarlo` with and without, decks with many tricks, 1,000 games | 2 to 7 minutes to run, if it stays as fast; writing it is the work |
| How much is hidden information worth for each pair of decks? | the four bots of section 10, 1,000 games for each step and pair of decks (±3 points). Only after the first test | 2 to 7 minutes per 1,000 games, twice that if two searching bots meet |
| Where do more playouts stop helping? | 20 to 320 playouts, same seeds, 1,000 games each | 0.6 to 1.8 hours for a pair of decks |
| Is Magic a good game for sampling? | the three properties of Long and others, by random playouts | under an hour, plus writing it |
| Does an all-seeing critic help? | the same training with and without, small fixed decks, two seeds | 4 runs of 30 to 60 minutes |
| Can a learned belief beat counting? | compare the probability given to the true hand, on games held back | 1.4 hours of games, 1 to 3 hours of training |

**Reasons to change one's mind**

- If the bot that knows the true hand wins less than 2 points more even in decks full of tricks, and even with a better
  player inside, then beliefs aren't worth the work yet.
- If self-play without search beats the searching bots after a day on two fixed decks, put the computing into training and keep search for matches.
- If neither happens, Obscuro's method is the strongest alternative that runs on an ordinary computer.

---

## 13. Sources, and what I couldn't open

I downloaded the papers and read the parts that matter here (abstract, results, computing, limits), not every page. "Abstract" means
that I rely on nothing beyond it.

| Source | Read |
|---|---|
| Long, Sturtevant, Buro, Furtak 2010: [Understanding the Success of Perfect Information Monte Carlo Sampling](https://cdn.aaai.org/ojs/7562/7562-13-11092-1-2-20201228.pdf) | nearly all |
| Ginsberg 2001: [GIB: Imperfect Information in a Computationally Challenging Game](https://arxiv.org/abs/1106.0669) | parts; the text was damaged by conversion |
| Cazenave, Ventos 2019: [The αμ Search Algorithm for the Game of Bridge](https://arxiv.org/abs/1911.07960) | parts |
| Buro, Long, Furtak, Sturtevant 2009: [Improving State Evaluation, Inference, and Search in Trick-Based Card Games](https://www.ijcai.org/Proceedings/09/Papers/236.pdf) (Kermit) | parts |
| Furtak, Buro 2013: [Recursive Monte Carlo Search for Imperfect Information Games](https://skatgame.net/mburo/ps/recmc13.pdf) | parts |
| Solinas, Rebstock, Buro 2019: [Improving Search with Supervised Learning in Trick-Based Card Games](https://arxiv.org/abs/1903.09604) | parts |
| Rebstock and others 2019: [Policy Based Inference in Trick-Taking Card Games](https://arxiv.org/abs/1905.10911) | parts |
| Cowling, Powley, Whitehouse 2012: [Information Set Monte Carlo Tree Search](https://eprints.whiterose.ac.uk/75048/1/CowlingPowleyWhitehouse2012.pdf) | large parts |
| Goodman 2019: [Re-determinizing ISMCTS in Hanabi](https://arxiv.org/abs/1902.06075) | parts |
| Zinkevich and others 2007: [Regret Minimization in Games with Incomplete Information](https://poker.cs.ualberta.ca/publications/NIPS07-cfr.pdf) (CFR) | parts |
| Brown, Sandholm 2019: [Superhuman AI for multiplayer poker](https://noambrown.github.io/papers/19-Science-Superhuman.pdf) (Pluribus) | parts |
| Brown, Sandholm, Amos 2018: [Depth-Limited Solving](https://arxiv.org/abs/1805.08195) (Modicum) | parts |
| Moravčík and others 2017: [DeepStack](https://arxiv.org/abs/1701.01724) | parts |
| Brown, Lerer, Gross, Sandholm 2018: [Deep CFR](https://arxiv.org/abs/1811.00164) | abstract and results |
| McAleer and others 2022: [ESCHER](https://arxiv.org/abs/2206.04122) | abstract and results |
| Brown and others 2020: [ReBeL](https://arxiv.org/abs/2007.13544) | parts |
| Schmid and others 2021: [Student of Games](https://arxiv.org/abs/2112.03178) | parts |
| Zhang, Sandholm 2025: [Obscuro, fog of war chess](https://arxiv.org/abs/2506.01242) | main text, large parts |
| Sokota and others 2025, version of October 2026: [Ataraxos](https://arxiv.org/abs/2511.07312) | main text, large parts of the supplement |
| Perolat and others 2022: [DeepNash](https://arxiv.org/abs/2206.15378) | parts; duration and price come from the Ataraxos paper |
| Zha and others 2021: [DouZero](https://arxiv.org/abs/2106.06135) | parts |
| Yang and others 2022: [PerfectDou](https://arxiv.org/abs/2203.16406) | parts |
| Li and others 2020: [Suphx](https://arxiv.org/abs/2003.13590) | parts |
| Vinyals and others 2019: [AlphaStar](https://storage.googleapis.com/deepmind-media/research/alphastar/AlphaStar_unformatted.pdf) | parts, and figure 3 as a picture |
| Berner and others 2019: [OpenAI Five](https://arxiv.org/abs/1912.06680) | parts |
| Rudolph and others 2025: [Reevaluating Policy Gradient Methods for Imperfect-Information Games](https://arxiv.org/abs/2502.08938) | parts |
| Sokota and others 2022: [Magnetic mirror descent](https://arxiv.org/abs/2206.05825) | abstract |
| Heinrich, Silver 2016: [NFSP](https://arxiv.org/abs/1603.01121); Lanctot and others 2017: [PSRO](https://arxiv.org/abs/1711.00832) | abstract, a few passages |
| Hu and others 2021: [Learned Belief Search](https://arxiv.org/abs/2106.09086) | parts |
| Baisero, Amato 2021: [Unbiased Asymmetric Reinforcement Learning](https://arxiv.org/abs/2105.11674) | parts |
| Weihs and others 2020: [Bridging the Imitation Gap](https://arxiv.org/abs/2007.12173) | introduction |
| Chen and others 2019: [Learning by cheating](https://arxiv.org/abs/1912.12294); Pinto and others 2017: [Asymmetric Actor Critic](https://arxiv.org/abs/1710.06542) | abstract |
| Wang and others 2022: [Adversarial Policies Beat Superhuman Go AIs](https://arxiv.org/abs/2211.00241) | parts |
| [Singularity Hub on NooK](https://singularityhub.com/2022/04/03/a-hybrid-ai-just-beat-eight-world-champions-at-bridge-and-explained-how-it-did-it/); [AlphaHoldem](https://aaai.org/papers/04689-alphaholdem-high-performance-artificial-intelligence-for-heads-up-no-limit-poker-via-end-to-end-reinforcement-learning/) | **only a machine summary of the page**; for AlphaHoldem the page has only the abstract |
| [NVIDIA H100](https://www.nvidia.com/en-us/data-center/h100/), [Wikipedia: Apple M2](https://en.wikipedia.org/wiki/Apple_M2) | the numbers for speed |

**Also opened, but not needed for a conclusion:** Libratus (Science 2017),
[Monte Carlo CFR](https://papers.nips.cc/paper/2009/file/00411460f7c92d2124a67ea0f4cb5f85-Paper.pdf),
[DREAM](https://arxiv.org/abs/2006.10410), [SPARTA](https://arxiv.org/abs/1912.02318),
[Bayesian Action Decoder](https://arxiv.org/abs/1811.01458), [update equivalence](https://arxiv.org/abs/2304.13138) (the theory behind Ataraxos's search),
[subgame solving without common knowledge](https://arxiv.org/abs/2106.06068), and
[Joint Policy Search](https://arxiv.org/abs/2008.06495) for bidding in bridge.

**Didn't open:**

- **Frank and Basin 1998**, the origin of "strategy fusion" and "non-locality": the university's page answers "410 Gone", and
  the publisher's page didn't deliver the paper. I describe both flaws from Long and others and from GIB.
- **The full AlphaHoldem paper:** the download gives a web page instead. So its network, its samples, and its margins of error are missing here.
- **A technical paper on NooK:** I found only press reports.

**Not found:** a method for hidden information where the opponent's *deck* is unknown and comes from a large pool; and the value
of an all-seeing critic measured in a two-player card game.

**Not checked:** the speeds in the brief (I took them as given); the number of decisions
in a game of Magic (100 to 200 is a guess).
