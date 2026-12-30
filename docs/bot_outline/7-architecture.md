# Step 7: Architecture and techniques

*29 December 2026. A plan only: no code was changed, no program of the repository was run. Sources I opened myself are in
section 12; "2, section 5.1" means our own notes.*

**Marks:** **[F]** fact (read in code or in a source, or plain arithmetic), **[M]** measured earlier in this project,
**[E]** my estimate, **[G]** my guess.

---

## Condensed version for the outline

**The bot is one small network that plays by itself, and a short search around it for the decisions where it is unsure.**
We build the search first, with hand-written parts in the places where the network goes later.

```
 what I may see ──► NETWORK ──► a chance for each option ──► sure (over 99%)? ──► play it
                       │                                          │ no
                       └──► chance of winning                     ▼
 WORLD SOURCE ──► 8 imagined worlds ──► SEARCH: 6 options in the same 8 worlds, 16 decisions onward,
 (their deck, hand)                      a fair PLAYER for both sides, a JUDGE at the end
                                                                  ▼
                                         leave the network's choice only for a clear gain
```

The search has three exchangeable parts: *world source, player, judge*. Exchanging them gives every bot we need:

| Order | Bot | Player inside | Judge at the end | New work |
|---|---|---|---|---|
| 1 | Search by hand | `Heuristic` for two turns, then rules of thumb | hand-written score | 1 week |
| 2 | Learned judge | the same | model trained on who won | 3 days |
| 3 | Network alone | | | 2 weeks, mostly nights |
| 4 | **Network and search** | the network | the network's value | 1 week |
| 5 | Better worlds | as 4 | as 4 | from month 2 |

**Why search first, although the network is the goal.** It needs no training, and gives a cheating bot, a tool that finds
mistakes, and an opponent that uses tricks. But it is only as good as the player inside. So it gets two weeks. Then
the nights belong to self-play: the network learns from winning and losing against itself.

**Search doesn't teach the network.** This failed in both Magic projects that tried it, five times in all [F]. Likely reasons: one
searched decision costs as much as learning from about 440 played ones [E], and the network can't see in its inputs why the
search prefers a move [F]. We search when playing, and to find mistakes.

**Methods for each decision**

| Decision | Simplest version | Later |
|---|---|---|
| Mulligan, bottom | 2 to 5 lands | boosted trees on played-out hands, then the network |
| Land | rule | network |
| Paying | the engine's choice | "pay by hand" as an extra option |
| Casting, targets, modes, X | search over what `Heuristic` suggests | network, search if unsure |
| Attacks, blocks | search over up to 10 complete answers | network creature by creature, search if unsure |
| Holding up a response | "pass" is always a candidate | network; exact answers from tiny games as a test |
| Sideboard, play or draw | none, play first | try by simulation |

**Four problems**

- *Many objects, new cards:* each card is read from its rules definition, plus a learned correction for known cards. Objects are
  added up by zone. What the engine can work out (who dies, what mana is left) is an input, and holds for any card.
- *Huge action sets:* answers are built in small steps, and each legal step gets a score. The search compares only a few complete answers.
- *Cheap guides expensive:* the network picks the candidates, says when to search, and ends playouts early.
- *Evidence for more:* a larger part must win at equal *time*, in three training runs each.

**Size and speed.** About 0.65 million weights, plus 64 for each known card. For the Air I count half of what was measured on
an M5:

| | A second | A night of 10 hours |
|---|---|---|
| Learning alone | 22,000 decisions | |
| Playing and learning in turn | 8,000 | 290 million, 1.5 million games |
| Games with one searching side | 0.65 | 24,000 |

Another project reached 90 a second on an M1 Mac mini, playing included, with a network that compares all objects with each
other. Learning alone: 134 against our 45,000. The design explains most of this, not all, so the first task is to measure ours again.

**One night buys** six training runs of 90 minutes: one idea, tested with three runs against three.

**Hidden information** sits in four places: world source, fair player inside, inputs about the opponent's deck and
past actions, and randomness in the network's play.

**Strongest alternative:** no policy network at all. Rules propose, the search decides, and learning supplies only the judge
(boosted trees). In the program Forge, a much-trained network was only 3.7 ±3.2 points
better than such a search [F]. We switch if, after ten nights, bot 4 isn't at least 3 points better than bot 2 at equal time.

**How strong?** [E]

| | After one month | After six months |
|---|---|---|
| Few fixed decks, against `Heuristic` | 70 to 80% | 75 to 85% |
| Many draft decks, against `Heuristic` | 60 to 70% | 70 to 80% |
| Forge at its strongest | not measured | 45 to 57% |
| People | beats beginners [G] | an average drafter with creature decks [G] |
| Control, combo, unknown decks | weak | open |

We found no Magic bot with a tested strength against strong people, and shouldn't promise one.

---

## Contents of the details

1. [Search or training first?](#1-search-or-training-first)
2. [Why the network doesn't learn from the search](#2-why-the-network-doesnt-learn-from-the-search)
3. [A method for each decision](#3-a-method-for-each-decision)
4. [The four points under "Address"](#4-the-four-points-under-address)
5. [Keep, replace, throw away](#5-keep-replace-throw-away)
6. [The design, part by part](#6-the-design-part-by-part)
7. [Speed, and what a night buys](#7-speed-and-what-a-night-buys)
8. [Order of building, with reasons to stop](#8-order-of-building-with-reasons-to-stop)
9. [The strongest alternative](#9-the-strongest-alternative)
10. [Hidden information in this design](#10-hidden-information-in-this-design)
11. [How strong, honestly](#11-how-strong-honestly)
12. [Corrections to earlier notes, sources, not checked](#12-corrections-to-earlier-notes-sources-not-checked)

**Words.** *Policy:* a rule that gives each option a probability. *Value:* the chance of winning from here. *Self-play:* learning
from games against oneself. *PPO:* the usual method for it; it makes moves that went better than expected likelier, a little at a
time. *Playout:* playing an imagined game onward. *World:* one guess at all hidden cards. *Boosted trees:* many small decision trees
added up. *Attention:* a layer in which every object is compared with every other.

---

## 1. Search or training first?

Step 2 says: a small network by self-play, search later. Step 3 says: begin with search. They answer different questions.

| Question | Answer | Evidence |
|---|---|---|
| What will make the bot strong? | **the network** | Search over a rule bot gained 6.3 points for 3,000 times the time in manabot, about 13 here. Search over a good network gained 11 to 17 (2, sections 5 and 9.2) [F] |
| What should exist first? | **the search** | It needs no training, and four other pieces of the project depend on it |

**What depends on the search:**

1. *The cheating bot.* It is the same search with another world source. The present playouts would make its gain look falsely
   small, because nobody in them uses an instant at the right moment (3, section 4).
2. *The tool for finding mistakes*, which the improvement loop needs in its second step.
3. *An opponent of another style.* All of ours descend from `Heuristic` (4, section 1).
4. *The place where the network is later plugged in.* World source, pairing, and the rule for leaving the first choice stay.

**Why not stop there.** A search multiplies the quality of the player and the judge inside it. Both are hand-written now.
`Heuristic` won 0.6% with a combo deck, and looking ahead with the same opinions hardly helped (that rests on 16 games) [M].

**Why not train first.** We have no opponent that punishes careless play, no measure for what hidden cards are worth, and don't
know how far two equal training runs differ. Training would produce numbers that nobody can interpret, which is what step 4 found.

**The limit:** two weeks for bots 1 and 2, whatever comes out. Measuring the spread between equal training runs can already run
in those nights, since it needs only existing code.

**The cheapest experiment that could overturn this order:** `MonteCarlo` with `Heuristic` as the player for the first two turns, against
today's, at equal *time*, 500 pairs with real decks. If it gains nothing, bot 1 is finished at once, and training starts a week earlier.

## 2. Why the network doesn't learn from the search

The famous recipe (AlphaZero) lets a search find better moves and trains the network to play them. I read the reports of
both Magic projects that tried it. All rows [F].

| Trial | Result |
|---|---|
| MagicLP: the finished network imitates its search ([E29](https://github.com/JamesYouL2/MagicLP/blob/main/docs/research/magiclp-e29-2026-11-30/RESULT.md)) | nine students, none better. On new games they copied at most 16% of the corrections, which the search itself repeats in 88% |
| MagicLP: search inside training ([E33](https://github.com/JamesYouL2/MagicLP/blob/main/docs/research/magiclp-e33-2026-12-03/RESULT.md)) | 47.4 ±0.3% against the same training without it. Play became more random |
| manabot: first trial (2, section 5.2) | lost 26 to 74 |
| manabot: [young network](https://github.com/manabot-community/manabot/blob/main/experiments/reports/small_exit_v2.md), code repaired | 44.1% and 24.2% against plain self-play after two hours, two runs each |
| manabot: [mature network](https://github.com/manabot-community/manabot/blob/main/experiments/reports/post_plateau_exit.md) | 43.8% against plain self-play after six hours, two runs each, although the search had won 60.9% against that network |

**Two causes, which add up:**

1. **Price.** In the last trial, plain self-play saw about 259,000 games in six hours, the version with search 16,000 to 29,000 [F]. Here
   one searched decision would cost the time in which self-play learns from about 440 decisions (section 7) [E].
2. **The lesson isn't visible in the inputs.** MagicLP let a second model read everything that its network computes. It recovered
   about 3% of what the search gains ([E32](https://github.com/JamesYouL2/MagicLP/blob/main/docs/research/magiclp-e32-2026-12-02/RESULT.md)) [F]. So the network learns the
   average: a little less trust in its first choice, everywhere.

**What I conclude:**

- The plan works without this step. Search stays at the moment of play, where it earned 8 points against a foreign bot (74.1 to
  82.5%) and 15 against the bare network [F].
- **Teaching an *untrained* network is another matter.** MagicLP began by copying a search bot and reached 46.7% against it [F].
  Bot 3 also begins with a copy, but of the fast player: 100,000 games of it take minutes, of bot 1 a day or more [E].
- **One cheap second try, much later.** The tool for finding mistakes writes down searched decisions anyway. MagicLP's test needs
  no games: train on 85% of them, and check on the rest whether the student's changes are worth more than nothing. Only a clear yes
  earns a training run. The time to ask is when three runs in a row bring no progress.
- **What may teach instead:** the search shows *kinds* of mistakes. The answer to a kind is a new input, or new games in which it
  matters, not a label for each position.

## 3. A method for each decision

A real game has some 190 decisions of both players that aren't forced and aren't payments (section 7) [E]. About three of four
are priority: cast something, or pass (1, section 2.1) [F].

| Decision | Simplest version | Recommended | What would justify more |
|---|---|---|---|
| **Mulligan** | keep 6 or 7 cards with 2 to 5 lands (exists) | **Boosted trees** first: draw 200,000 hands, play each with the fast bot, learn "chance to win with this hand". Two options, few facts, about 20 minutes of games on the Air. Later the network, which learned it by itself in the tiny problem (67 to 77.6% of possible 78.4%) [M] | trees and network differ in over 5% of hands, and playing those out favors one |
| **Bottom** | even out lands and spells (exists) | score every choice with the same trees: for a hand of 7, 7 or 21 possibilities at one or two cards | nothing, it is rare |
| **Land** | `Heuristic`'s rule | network; bot 1 also searches it if the hand has different lands | the tool for mistakes shows lands among the five most expensive kinds |
| **Mana to pay with** | the engine's suggestion | **leave it there** for decks with one or two colors. Add "pay by hand" as an option that can be refused | replay lost games with other payments: over 1 point lost, or any deck with rituals |
| **What to cast** | `Heuristic`: try each, take the best score | search over its suggestions, then the network, plus search when unsure | |
| **Targets, modes, X** | try up to 12 answers, for X four values (exists) | the network in small steps: spell, then mode, then target. For X: 0, 1, largest, exactly lethal, all that is left after the next spell | decks built around X |
| **Attacks** | rules of thumb | *bots 1 and 2:* compare up to 10 complete attacks. *Bots 3 and 4:* creature by creature with exact facts (who can block, who dies) | a special calculation for combat if attacks stay the most expensive kind. MagicLP's plans for whole attacks changed nothing in 20 pairs once search was there ([E41](https://github.com/JamesYouL2/MagicLP/blob/main/docs/research/magiclp-e41-2026-12-08/RESULT.md)) [F] |
| **Blocks** | rules of thumb | the same. Up to 32 complete blocks: list them all (the average with real decks is 14). More: only those that something cheap suggests | our weakest kind of choice [M], so test the input "who blocks whom" (`bonds`) first |
| **Holding up a response** | "pass" is a candidate at every search | the network, trained against opponents that hold tricks. **It can't be a rule:** its worth is that the opponent doesn't know | the tiny games with an exact answer (3, section 6). Win rates can't show this skill |
| **Sideboarding** | none | not before matches exist. Then: exchange 1 to 4 cards, play 2,000 fast games for each change, take the best | best-of-three with real sideboards becomes a rung |
| **Play or draw** | always play first | count it once for each kind of deck, by simulation | |

**Where trees fit and where they don't.** Trees are good when there are few options, facts with fixed names, and little data. So they
get mulligans and the first judge. They are also a good *magnifying glass*: a small tree on "was this decision a mistake?" names
weaknesses in words. They fit badly where any number of objects and options occur, and they can't learn by self-play, step by step, as a network can.

**Why one network and not nine.** Decisions belong together: whoever attacks with everything needs another spell afterwards. One
network also shares what it knows about cards. The table says what stands in *until* the network is better, decision by decision.

## 4. The four points under "Address"

### 4.1 Many objects, and cards never seen

**The position.** Each object (permanent, card in hand, spell) becomes 64 numbers, by the same small network for all. For each of 10
zones we take the sum and the largest value. The result has a fixed length, whatever the number of objects. It exists, it is fast, and MagicLP
does the same. **What it can't see:** who blocks whom. The facts about each option repair the most important part [M].

**Cards.** Three layers, from general to special:

| Layer | Example | New cards |
|---|---|---|
| Plain numbers and words of the definition | "2/2, flying, costs 3; when it enters: draw" | works |
| What the *engine* works out for this option | "attacker dies, blocker survives, 2 mana left" | **works best: the engine knows the card** |
| A learned correction for each card | "this one is better than it looks" | empty. It is left out at random in training, so the network copes without |

**Repair, but not at once.** The present reading of definitions can't tell "deal 3 damage, draw 1 card" from "deal 1, draw 3" (BOT.md
22.1) [M]. Two fixed decks don't need this, since each card has its own correction. It is due before the rung with
unfamiliar cards.

**An idea to test on that rung [G]:** *what-if numbers.* For each option, copy an imagined world, do it, let the stack resolve
with everybody passing, and give the network the difference in life, cards, and power on the board. `Heuristic` already works
like this inside. Copying and running takes 16 to 36 µs (1, section 3.2), with 5 options 0.1 to 0.2 ms, so playing would
become up to half again as slow [E]. A warning: *deciding* by a score one step later was worse than MagicLP's network [F, E32]. So these are
inputs and nothing more.

**How we know:** train without two of the ordinary training sets and test on those. The three exam sets stay closed.

### 4.2 Huge action sets

- **For the network: small steps.** The engine's `next_picks` offers a few options at a time, and the network scores each from
  its own description. No list of all possible actions is ever needed. This solved the same problem in the card game dou dizhu (3, section 9).
- **For the search: few complete answers.** Creature by creature would make a deep tree in an arbitrary order. So: take the network's
  likeliest answers, some drawn at random from it, "nothing", "everything", and one creature more or less. Remove copies.
- **Remove equal options.** Two copies of one card are one choice. In MagicLP about 20% of playouts were such repetitions [F].
- **A door that stays open.** Options that the network finds unlikely must be tried too: ignoring those under 2% cost MagicLP's search 30% of
  its gain [F].

### 4.3 Where the cheap guides the expensive

| Cheap | Expensive that it saves | Worth, in MagicLP's measurements [F] |
|---|---|---|
| The network's certainty | searching obvious decisions | searching below 99% certainty instead of 95% gained 24% more |
| The network's ranking | playouts of bad options | 6 candidates instead of 4: +16% |
| Its value after 16 decisions | playouts to the end | **better and five times cheaper**: 61.3 instead of 56.0% |
| Few worlds, the same for all options | many worlds | 8 worlds keep 85% of the gain of 32 |
| Trees or counting for hands | sampling impossible hands | nothing yet; see section 10 |

### 4.4 The simplest version that could work

**One pair of fixed decks, the network that exists, self-play, no search.** What would justify each addition:

| Addition | Evidence needed |
|---|---|
| Search when playing | at least 5 points against the bare network, and 3 against a bot that isn't related |
| Inputs `pair` and `bonds` | win at equal *time*, three runs each. They cost 30 ms a batch instead of 20 [M] |
| Larger network | the present one stops improving over two nights, *and* the larger one wins at equal time. In MagicLP, wider and deeper both failed ([E17](https://github.com/JamesYouL2/MagicLP/blob/main/docs/research/magiclp-e17-2026-11-16/RESULT.md): 49.2 ±0.5%) [F] |
| Attention | the same. Not before runs last days |
| An all-seeing critic | see 6.3: a cheap test first |
| Belief about the hand | the cheater with the true hand gains at least 3 points |

## 5. Keep, replace, throw away

I checked step 4's verdicts in the code. I agree with most.

| Part | Verdict | My reason, or where I differ |
|---|---|---|
| `Random`, `Idle` | keep as tests | agree |
| `Heuristic` | keep: baseline, first player inside, first teacher | It *can* use tricks: it keeps effects that enlarge creatures until blocks are declared, and acts in the opponent's end step (`heuristic.rs`, `is_worth_trying`). So it is the simplest player inside that knows instants |
| `MonteCarlo`: shell | **keep** | same worlds and luck for all options, halving, and leaving the first choice only for a clear gain. These are the right ideas. Step 4 is too short here |
| `MonteCarlo`: player inside and score | **throw away** | agree. `quick.rs`, `play`, casts only in its own main phase with an empty stack |
| `MonteCarlo`: its candidates | **replace** | not in step 4: where `Heuristic` passes or plays a land, nothing is searched (`search.rs`, `ways`). So the bot can never discover that it should have acted when `Heuristic` waits |
| Library of trees | freeze | agree. Its tool for playing on from a decision becomes the tool for mistakes, with any player inside |
| Network, simple form | **keep as the design to begin with** | Step 4 says "not as the design". But it has the right shape: MagicLP's best network is built the same way, and nothing richer has won at equal time, there or here. What should change is inputs, not layers |
| Facts about an option | keep | agree |
| Odds of hidden cards | keep, off by default | agree |
| Self-play code | keep; new opponents, three runs | agree |
| PyTorch for learning, Rust for playing | keep | equal results are tested in both languages |

### The interface between engine and bot

**Speed isn't the problem.** Copying takes 2 µs, sampling 6 to 9. An imagined continuation of 16 decisions with the network takes about
4,000 µs [E]. **What the bot sees and what it can do are the problem.** In this order:

| # | Change | Why | Before which bot |
|---|---|---|---|
| 1 | **A record of public events**, kept by the engine or beside it | The network's memory is filled only when its player is asked something (`input.rs`, `state` calls `past.see`). So it misses events. And in an imagined world, the *opponent's* network needs *its* memory, which nobody has kept | 4 (search with a network) |
| 2 | **A world source as a part of its own:** true game, true hand, uniform from a list, weighted, another list | the cheating bot, fair bots, and later beliefs are then one setting | 1. Another list needs a change of the engine (1, section 2.3) |
| 3 | **A view without hidden fields** for the network | today it gets the whole `Game` and only a test holds it back. MagicLP uses a type that has no place for hidden cards | 3 |
| 4 | **Suggest complete answers, and merge equal ones** | 4.2 | 1 |
| 5 | **The opponent's known decklist as an input** | missing today (4, section 2). Needed as soon as lists are known | 3 |
| 6 | **"Pay by hand" and "make mana now" as options** | the two walls of BOT.md 2.4. Rituals are impossible without | decks with rituals |
| 7 | "Pass until something happens" as one *more* option | shorter games. It must never replace the single steps | only if a test shows strength for each hour |

JSON and Python stay out of everything that happens at each decision.

## 6. The design, part by part

### 6.1 The search

| | |
|---|---|
| **In** | the game as I may see it; a world source; a player; a judge; a limit in playouts |
| **Out** | one answer; for the log: each option's average, its error, and the first choice |
| **Settings to start with** | 6 candidates, 8 worlds, 16 decisions onward, only below 99% certainty (MagicLP's best for the price) [F] |
| **Choice** | the network's first choice, unless another one is better by one standard error *and* one point |
| **Cost** | 6 × 8 × 16 = 768 decisions of the network for one searched decision |

**No tree.** In manabot a pruned tree lost to a full one and a full tree beat flat playouts in only 12 deals, and
later lost to better-tuned flat ones ([report](https://github.com/manabot-community/manabot/blob/main/experiments/reports/search_filtering.md)) [F]. A tree also believes that
it will know hidden cards later. **The last row of "choice" isn't decoration:** without staying close to its network, the search of the Stratego bot
collapsed (3, section 9).

**Bot 1's version:** `Heuristic` suggests, up to 10 candidates, 40 to 160 playouts. `Heuristic` plays two turns for both sides, then rules of
thumb for two to four more, then the hand-written score. Two real turns raised the agreement with real games from 0.43 to 0.58 [M].
`Heuristic` plays 47 real games a second and `Random` 79, so I expect two to three times today's price per playout [E].

### 6.2 The learned judge (bot 2)

*Question:* "who wins from here?" *Data:* 100,000 games of `Heuristic` with itself, ten positions each: a million rows in about 10 minutes on the Air
[E]. *Model:* boosted trees on the facts with names that `playbook.rs` already computes. It is ordinary classification: win or loss.
**Exam before use:** for 1,700 decisions, does the search with this judge prefer the same answers as real games played to the end? Today's score is 0.43 to
0.58. Under 0.65 it isn't used [E for the limit].

### 6.3 The network (bot 3)

| | Size |
|---|---|
| Card: definition (280 numbers) to 64, plus a correction | 18,000 weights, plus 64 for each known card |
| Object: 64 + 48 facts, to 96, to 64 | 17,000 |
| Position: 12 groups × 128 + 242 numbers, to 256, to 256 | 521,000 |
| Value: to 64, to 1 | 17,000 |
| Options: position, two objects, 88 facts, to 96, to 1 (with `pair`) | 73,000 |
| **Together** | **about 0.65 million**, with 5,000 known cards 0.97 million; 4 MB |

Two groups are new: the opponent's known list, and the last 16 public events as objects ("cast this, in that step").

- **In:** what this player may see. **Out:** a probability for each option offered, and the chance of winning.
- **Training:** first a copy of `Heuristic` (minutes). Then self-play with win or loss as the only reward. MagicLP's settings, since they
  were earned on Magic: λ 0.9 (how much a move is judged by the final result), a pull toward its own version of 25 rounds ago, averaging of weights (2, section 5.1).
- **Opponents** (step 8 decides; my assumption): 60% itself, 20% older versions, 20% others, bot 1's fast player among them.
- **Once from nothing:** on the fixed decks, three runs also start from random weights. mtg-kernel did it that way, and a copy inherits blind spots.

**No all-seeing critic for now. Here I differ from step 3.** Such a critic sees all cards while training and only judges. MagicLP measured beforehand what
it could bring: seeing everything that the opponent knew raised the explained share of results from 36.2 to 37.4%
([report](https://github.com/JamesYouL2/MagicLP/blob/main/docs/research/oracle-critic-probe-2026-11-16/RESULT.md)) [F]. Most of what a critic can't know is the *future*: draws
and later play. For decks with many tricks and counterspells it may differ [G]. The same test costs about an hour with our recorded games. We do it
there, and build the critic only if the share rises by over 3 points.

### 6.4 The world source

See section 10.

## 7. Speed, and what a night buys

### Where the numbers come from

| | On the M5 of BOT.md | For the Air I count half |
|---|---|---|
| Playing, network on both sides | 800 games in 6.2 s: 129 a second [M, E6] | 65 games a second |
| Learning (two passes over each decision, counted once) | 42,000 to 48,500 decisions a second [M, 23] | 22,500 |
| Decisions in a game, both sides | 3.4 s × 45,000 / 800 = **about 190** [E] | the same |
| Playing, in decisions | 24,600 a second | 12,400 |
| **Playing, then learning** | 1 / (1/24,600 + 1/45,000) = 15,900 | **8,000 a second** |

**A guess about the computer:** BOT.md names an M5 with 4 fast and 6 efficient cores. That may well *be* the owner's Air. Then the middle
column holds, apart from the loss through heat over a whole night. Until somebody measures, I plan with the right one.

### Why 45,000 here and 90 elsewhere?

The 90 come from [manabot on an M1 Mac mini](https://github.com/manabot-community/manabot/blob/main/experiments/reports/mini_baseline_backends.md), for its *smallest* network of three
(width 64, two layers). The number includes playing. Learning alone was 134 a second [F]. So the fair comparison is **45,000 to 134, a factor of 340:**

| Cause | Factor | Basis |
|---|---|---|
| Attention instead of sums | 30 to 40, up to 170 against our faster code | here a transformer took 3,400 ms for a batch, the simple network 80 to 115 ms then and 20 ms now [M] |
| M1 against M5 | 1.5 to 2.5 | [G] |
| Hand-made code, each different object calculated once | about 2.5 (contained in the 170) | [M] |
| Number of passes, filling up of batches, counting | unknown | not compared |

170 × 2 = 340. That it fits so well is luck; the causes are rough.

**A more uncomfortable comparison.** MagicLP's network resembles ours, with about twice the weights. It learned from about 2,000 to 2,700 decisions a
second on 16 cores ([E17](https://github.com/JamesYouL2/MagicLP/blob/main/docs/research/magiclp-e17-2026-11-16/RESULT.md)) [F, second number by arithmetic]. We claim 17 to 24 times that. Its middle
layer has 3 times the weights; more passes and our special code may explain the rest, but I can't show it. **So the first task is to run
`mtg_bot.bench` again on the Air, for 30 minutes, and to count the decisions independently.** If the truth is a tenth, learning takes most of the time, a night
gives about 65 million decisions, and the plan still works with fewer decks at once.

### What a night of 10 hours buys (Air, cautious)

| Use | Arithmetic | Result |
|---|---|---|
| Self-play | 8,000 × 36,000 | **290 million decisions, 1.5 million games** |
| One idea, honestly | 6 runs × 90 min × 8,000 | 43 million decisions for each run, plus an hour of matches |
| Matches of fast bots | 65 × 36,000 | 2.3 million games |
| Matches, one side searches | 27 searched decisions × 768 × 0.5 ms = 10 s on one core; / 7 cores = 1.5 s | 24,000 games. **1,000 pairs take 50 minutes** |
| Searched positions to learn from | 768 × 0.5 ms / 7 = 55 ms | 650,000. In the same 55 ms, self-play learns from 440 decisions |

The 27 searched decisions for each side and game are MagicLP's (17,212 in 320 games with both sides searching) [F]. It is a check on my
0.5 ms: on the M5 I get 5 s for each game, and MagicLP measured 5.0 s.

**To compare:** MagicLP's first good version used 15 million decisions for each run, manabot's 95.5 million (2, section 5) [F]. So one night is much. But our best network
has seen only about 14 million in self-play (89 rounds of 800 games) and won 48.5% against `Heuristic`. No run was longer than an hour, so **nobody
knows how the curve goes on**. Equal numbers of decisions don't mean equal progress.

**Against a person,** a searched decision takes 0.4 s on one core of the Air. That is fast enough without any tricks.

**Cloud?** Not in the first month. A small network uses a graphics card badly (it brought no speed here [M]), so one would rent processor
cores. Reason to do so: the curve still rises after a week, and three runs for each idea take longer than a night.

## 8. Order of building, with reasons to stop

Each step ends with a complete bot that plays whole games.

| Bot | Done when | Reason to stop or skip |
|---|---|---|
| **0. Measure** (2 days) | speed on the Air; spread between four equal runs; `MonteCarlo` with real decks | |
| **1. Search by hand** (1 week) | at least 55% against `MonteCarlo(40)` at equal *time* | under 52% after a week: keep it as a tool, go to 3 |
| **2. Learned judge** (3 days) | passes the exam of 6.2, and wins 53% against bot 1 | fails twice: leave it out |
| **3. Network alone** (2 weeks) | fixed decks, 60% against `Heuristic` and level with bot 2, which thinks over a hundred times longer | no progress over three nights: opponents and inputs first, then section 9 |
| **4. Both** (1 week) | 5 points over bot 3, 3 points over bot 2 at equal time | no gain, and the value is badly calibrated: repair the value, not the search |
| **5. Worlds, more decks, new cards** (from month 2) | along the ladder of step 6 | each has its own test in section 10 |

**The largest technical risk is in bot 4:** the network has to play *both* sides in an imagined world, each with only its own view and
memory. A mistake there is a leak, and leaks look like progress (2, section 7: 23.6 points that vanished). Guard: exchange
hidden cards that the bot can't know, and every choice has to stay the same.

**Later, if a deck is known in advance:** some hours of self-play with that deck against the expected field, starting from the general network.

## 9. The strongest alternative

**"Rules propose, search decides, learning only judges."** No policy network, no self-play by reinforcement.

| Part | In this design |
|---|---|
| Suggestions | `Heuristic` and written rules, up to 12 complete answers. A Claude session adds rules where the tool for mistakes shows gaps |
| Player inside | a fast rule player that holds and uses instants |
| Worlds | 16 to 32, the same for all answers |
| Judge | boosted trees, trained on millions of positions with the known winner. New games by the better bot, a new judge, and so on |
| Speed | 0.1 to 0.3 games a second and core on this computer, half on the Air [E] |
| One night | about 15,000 to 45,000 games for matches on the Air, or a new judge in under an hour |

**Why it is a serious rival:**

- In Forge, MagicLP's network was only 3.7 ±3.2 points better than Forge's rules with flat playouts, on the decisions that it took over (2, section 5.1) [F].
- In the contests for Hearthstone and Legends of Code and Magic, pruned search with a good score won for years; in the second, networks took over in 2022 (2, section 8.3) [F].
- It copes with new cards from the first day, because the engine plays them out.
- One can read what it does. There is no training that differs by several points from run to run.

**Why it isn't my choice:** every deck needs suggestions that somebody has written, which is why Forge needs special code for single combos. In our combo test this family
won 0.6%. It never bluffs. It is too slow to produce millions of games. And each improvement of the player makes it slower.

**We switch if one of these happens:**

1. After ten nights of self-play on the fixed decks, bot 4 isn't at least 3 points better than bot 2 at equal time (2,000 pairs).
2. Three equal training runs end more than 5 points apart, even after a night each. Then no improvement can be shown at our budget.
3. The measured speed on the Air is under 1,000 decisions a second in the whole loop.

**And in the other direction:** if bot 3 *without* search beats bot 2 clearly within a week, then all computing goes into training, and search is
used only in matches. Bots 1 and 2 are most of this alternative already, so switching loses only the network's nights.

The second alternative is the method of Obscuro (3, section 6): it finds bluffs by solving a small game at each move. It needs an excellent value model, so it can only come after bot 4.

## 10. Hidden information in this design

*Assumptions:* step 5 explains the subject and defines the cheating bot. I assume that it is my search with four world sources: all cards true;
true hand; uniform from the known list; uniform from an unknown deck. I assume decklists are known until the rung with a pool of decks.

| Part | What it carries | What it can't do |
|---|---|---|
| **World source** | which cards they may have. Step 1: the list instead of `sample`'s secret knowledge. Step 2: which decks of the pool fit the cards seen. Step 3: weigh hands by "would they have played like that?", asking *our own network* as the model of the opponent | say what to do |
| **Fair player inside** | nobody in an imagined game knows the world. That removes most of the mistake "I'll know when the time comes" | remove all of it: our own hand is the same in every world |
| **Inputs** | open mana, known cards, their list, past actions | count reliably |
| **The network's randomness** | bluffing, and being hard to read. In training and matches it draws from its probabilities; the setting that keeps it random falls slowly and is watched | prove that the bluffing is right. For that there are the tiny games with an exact answer |

**Weighing hands** costs little: 100 samples (1 ms) and one evaluation of the network for each and each remembered decision. With 10 decisions that is 1,000
evaluations, about as much as one searched decision [E]. **But suggest well before weighing:** MagicLP's weighing failed because the sampled hands hardly ever contained
a card that the opponent held (2, section 5.1). With a known 40-card list this problem is small; with an unknown deck it is *the* problem.

**When to spend time here:** only once the cheater with the true hand wins at least 3 points more *with bot 4's player inside*. Known values are 1 to 5 points, mostly in creature decks.

## 11. How strong, honestly

**What the forecast rests on:** our network reached 48.5% after 14 million decisions. MagicLP's search added 8 points against a foreign bot. Luck limits everybody: in MagicLP's
measurements, the deal alone explains 40% of the differences between results (2, section 5.1). So 80% against a sensible bot is very much, and 95% impossible.

| Measured against | After one month | After six months | Basis |
|---|---|---|---|
| `Heuristic`, 2 to 6 fixed decks | 70 to 80% (chance to reach 70: about 60%) | 75 to 85% | [E] |
| `MonteCarlo(40)`, the same decks, equal time | 60 to 70% | 70 to 80% | [E] |
| `Heuristic`, many draft decks of known sets | 60 to 70% | 70 to 80% | [E] |
| The same with sets never trained on | 5 to 10 points less | 3 to 6 points less | [E], from 48.5 against 40.0% today and 3 to 5.5 points in MagicLP |
| Forge, default | connection not built | 55 to 68% | [E]; MagicLP 66 to 69% |
| Forge, Monte Carlo at maximum | | 45 to 57% | [E]; MagicLP 56%, mostly thanks to Forge's own part |
| An opponent trained only to beat it | not tested | wins 60 to 75% | [G]; ByteRL lost 72 to 90% |
| People, 100 games with consent (±10 points) | beats beginners | 35 to 50% against experienced drafters, creature decks | [G] |
| Tiny games with exact answers | 3 of 5 within 5 points of perfect | all | [G] |

**After six months, still unlikely:** good play with control and combo decks, any Constructed deck against an unknown one, strength near professionals. No source shows
any of these (2, section 10).

**A warning about the first row.** Beating `Heuristic` by a lot can mean having learned its habits. The rows count only together.

## 12. Corrections to earlier notes, sources, not checked

**For the lead and the other steps:**

1. *Decisions per game.* Step 2 (section 9.3) counts 280 for both sides. MagicLP's own data say about 137 to 160 *for both sides together*: 2.73 million in 20,000 games,
   and 95,873 in 600. Its description of "about 140 per seat" doesn't fit its files. So 15 million decisions are about 100,000 games, not 54,000.
2. *All-seeing critic.* Step 3 lists its worth in a two-player card game as "not found". MagicLP's test exists and is discouraging (6.3).
3. *`MonteCarlo` never searches where `Heuristic` passes.* The candidate list has to change along with the playouts.
4. *The present network's memory has gaps* (section 5, number 1). This may contribute to the failure of the odds (BOT.md 25.4) [G].
5. *"42,000 to 48,500" was measured on an M5,* not on the computer used now, and counts learning only. Whoever plans should use 8,000 a second for the whole loop.

**Opened for this step.** MagicLP: [How it works](https://github.com/JamesYouL2/MagicLP/blob/main/docs/HOW-IT-WORKS.md) (all), E17, E29, E32, E33, and the test of the all-seeing critic
(all), E41 (most). manabot: speeds on the Mac mini and filtering of the search (all), two reports on learning from search (results and reasons, not every
table). The authors say that MagicLP's notes were written by Claude and not all checked. They are lab notes. All other statements about earlier work come from steps 2 and 3.

**A caution about the exam sets.** The MagicLP experiments used here were made with a network trained on one of our exam sets. I use their conclusions about *method* and starting
values for settings, and take over no weights, games, or decks. But the numbers quoted (74.1 to 82.5% and so on) do come from that set. **The lead should decide whether
that is acceptable.** The settings have to be tested again on our own decks in any case.

**Not checked:** all speeds of the network on this computer and on the Air; heat during a night; the size of `pair` and the two new groups in milliseconds; that `Heuristic` inside the
playouts costs only two to three times as much; the working days in the tables, which are guesses for one agent with an owner who looks at results daily.
