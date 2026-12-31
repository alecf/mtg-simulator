# Step 4: what our own experiments say

Notes for the outline, 29 December 2026. Read: `docs/BOT.md` Part 1 and Part 3, `crates/bot`, `crates/sim/src`,
`python/mtg_bot`, `playbook/`. No game was played and nothing was trained for this. The recomputed numbers are statistics on
published numbers only.

**How to read it.** "B 25.4" is section 25.4 of `docs/BOT.md`. Code is cited as file:line. **[F]** is a fact: a number written
down in the repository, code that I read, or arithmetic on those. **[E]** is an estimate, **[G]** a guess. "±" is a 95%
interval, unless "standard error" is said. A **pair** is two games with the same decks, cards, and luck, with the pilots
exchanged. A **run** is one training from beginning to end.

---

## 1. Summary

**What we have is a working laboratory and no strong bot.** [F] All evidence comes from experiments E0 to E8: about nine
hours of computing by their own headings, all dated 29 December (B 16). The best network wins 48.5% ±1.6 against
`Heuristic`, the library 52.7% ±1.0 (B 24.4, 25.3), both with real decks. `MonteCarlo(40)` wins 62% against it, but with three
simple decks only, and no written result has it against the library or a network. So we don't even know which bot is best.

| Part | Verdict | In one sentence |
|---|---|---|
| `Random`, `Idle` | keep | as tests of the machinery, not as opponents |
| `Heuristic` | keep as a baseline and first teacher; **replace** as the main yardstick | everything we have is measured against it or descends from it |
| `MonteCarlo(40)` | keep as a baseline; **throw away its playouts** | the rules of thumb that judge its games misjudge attacks by about 8 points in 100 |
| Library of exceptions | **freeze**: teacher and opponent, no more rounds for now | +2.7 points where it is measured best, and later rounds promise less |
| Its tool "play on from here with each answer" | **keep, and build on it** | the best instrument we have for finding mistakes |
| Network, simple form | keep as the first thing to beat, not as the design | designs were compared on single runs of 26 to 37 minutes |
| Inputs about an option (who dies, what mana is left) | keep | the best supported idea of all |
| Inputs about hidden cards (the odds) | keep the code, claim nothing | see section 5 |
| Self-play training loop | keep the code; **replace opponents, repetitions, and measures** | it learns; how far it goes is unknown |
| Match program (pairs, swapped seats, intervals) | keep | sound, and cheap enough |
| Exams and rules of promotion | **replace** | the same decks select and measure; the "final" sets were looked at in most experiments |

**The five weaknesses that matter most**

1. **One run for each arm.** [F] Every comparison in self-play has one run each (B 16, E5, E6, E8). The intervals count the
   luck of the games, not the luck of the training. The document's own rule asks for three runs at two sizes (B 2.3). **It has
   not been met once.**
2. **All opponents are one family.** [F] `Heuristic`, the library (which is `Heuristic` with exceptions), and networks that
   began by copying one of the two. None keeps mana open for the other's turn on purpose. All that `Heuristic` waits with are
   spells that make creatures bigger, until blocks are known (`heuristic.rs:202`).
3. **The exam sets are no longer untouched.** [F] FRA, HOB, and MSH were measured in E3 to E8, and stand beside the known sets
   in the tables from which designs were chosen.
4. **The most interesting question was never asked.** [F] What would it be worth to *know* the hidden cards? There is no
   cheating bot. Section 25.4 doesn't answer this, although it reads as if it did.
5. **The leak test can't see one kind of leak.** [F] It exchanges the opponent's hidden cards among themselves, so knowledge of
   the opponent's *decklist* passes it. `Heuristic`, `MonteCarlo`, and the library all have that knowledge.

**The cheapest useful order** (section 8): how much two equal runs differ (about an hour), the cheating bot (under an hour in
its first form), then the odds again with an opponent for whom they matter.

---

## 2. What can and can't be checked here

`data/` and `runs/` don't exist on this computer. [F] So these can't be checked, only read in B:

| Result | Would be in | Matters because |
|---|---|---|
| All strengths of networks, E2 to E8 | `runs/exams.jsonl`, `runs/*/log.jsonl` | the case for training rests on them |
| All matches between networks (B 22.4, 25.3) | program output; no file is named | the choice of design and of inputs |
| The networks themselves | `runs/*/net.bin` | nothing can be measured again without training again |
| Judged decisions of the library | `runs/playbook/looks/` | the table of B 24.3, and how good its trees are |
| Recorded games of B 22 and 25 | `runs/netlab/` | all losses |
| Decks | `data/decks/` | how many there are of each set, and how alike |
| Speed of learning | `runs/bench.jsonl` | B 23 |

**In the repository, and checked:** `playbook/log.jsonl` (four rounds, one exam), the library, `prior.json`, all code.

**Two things don't fit together:**

- **The library on unseen sets.** B 24.4 and E7 say 51.7% ±0.6. The only exam in `playbook/log.jsonl` says **50.8%**,
  standard error 0.52, so ±1.0, from 1,500 pairs. [F] That is not distinguishable from 50% (p = 0.12). An interval of ±0.6
  needs about 4,300 pairs [E], so there was probably a second, larger match that nobody logged [G]. If it was played because
  the first was unclear, its number is somewhat too good.
- **How the odds were switched off** (B 25.4). I found no option for it in `mind.rs`, `net.py`, `lab.py`, or `main.rs`. [F]
  It must have been a temporary change. So the test can't be repeated exactly.

**And two descriptions that are plans, not code.** B 5.2 says that the opponent's deck is shown "fully, partly, or not at all,
at random", and names the last events in order as an input. In `input.rs` there is no group for the opponent's deck
(lines 41 to 56), and the past consists of counts of this turn, what was begun in this step, and two numbers about mana left
unused (`think.rs`, `Past`). [F] **The network plays blind to the opponent's list and nearly without memory.**

---

## 3. How sure are the numbers?

### 3.1 Two kinds of luck

A match tells how good *these two networks* are. A training idea is about *all networks that it would produce*. If the same
training is started with another random seed, another network comes out, better or worse. This second spread was never measured
in self-play. B 11 says that two runs "can end several points apart", without a number from here. [F]

So I turned the question around: **how large may the spread between equal runs be before a result stops being significant?**
With one run on each side, the difference has the variance of the match plus twice that of a run. [F, arithmetic]

| Result | As written | Still holds if equal runs spread (one standard deviation) by less than |
|---|---|---|
| E5: simple network beats the one with all parts, same time | 57.1% ±1.0 | **2.5 points** |
| the same in unseen sets | 55.8% ±1.0 | 2.1 |
| E8: facts beat no facts after self-play | 55.1% ±1.3 | **1.8** |
| E6: learn once beats learn twice | 52.5% ±0.8 | 0.85 |
| G15: taught by the library beats taught by `Heuristic` | 51.8% ±1.5 | **0.36** |
| E5: two cheap parts against the simple network, unseen sets | 48.7% ±1.0 | 0.3 |

If the spread is 1 point, two arms with one run each differ by up to ±2.8 by luck alone. With 2 points it is ±5.5, and with
three runs each still ±3.2. [F, arithmetic] What the true spread is: unknown. My guess is 1 to 2 points for runs of 15 minutes
[G]. The only hint is from *copying*, not self-play: two seeds gave 55.9 and 55.1% in known sets, 57.0 and 55.2% in unseen
ones (B 25.3).

**Known and unseen sets aren't two confirmations.** They are the same two networks. They repeat the games, not the training.

### 3.2 Pairs help, but differently for each opponent

The published intervals allow working out how much the average of a pair spreads. For independent games it would be 0.354.
[F for the arithmetic; the number of pairs behind "±1.6" isn't stated, so that row is E]

| Match | Spread of a pair | A pair is worth so many independent games |
|---|---|---|
| library against its next version (log, 4,000 pairs) | 0.18 | 8 |
| library against `Heuristic` (log, 1,500 pairs) | 0.20 | 6 |
| network against network (B 25.3, 1,500 pairs) | 0.24 | 4.5 |
| network against network (B 22.4, 3,000 pairs) | 0.265 | 3.6 |
| network against `Heuristic` (±1.6) | 0.32 to 0.37 | 2 to 2.5 |

The more alike two pilots play, the more pairing helps. **For the loop:** pairs needed to find a gain with 80% chance at the 5%
level. [F, arithmetic]

| True gain | Independent games | Library versions | Networks | Network against something foreign |
|---|---|---|---|---|
| 5 points | 785 | 100 pairs | 180 pairs | 390 pairs |
| 2 points | 4,900 | 620 | 1,100 | 2,400 |
| 1 point | 19,600 | 2,460 | 4,400 | 9,600 |
| 0.5 points | 78,500 | 9,800 | 17,600 | 38,500 |

The brief's "about 5,000 games for 52%" is right for independent games. At 120 to 200 games a second, 4,400 pairs take
about a minute. **Matches are cheap. Repeated trainings are what is missing.**

### 3.3 Many ideas at once

- **B 22.4** has 15 designs and 5 columns. Rows with two runs differ by up to 0.029 between these two. Against the first design
  (0.40), of the variants with one run only `pair` (0.366) is better by more than that in known sets. Blocks with `bonds` (0.622
  against 0.68 to 0.70) also stand out. The rest is a list of candidates. B says so itself. [F]
- **B 25.3** compares four variants of the facts, one seed each except the first. The large effects (55 to 57%) survive any
  correction for that. "Only those about the game" (51.6% ±1.2) doesn't.
- **The library's rule for accepting** looks after every 500 pairs with a strict limit, and at the end with a mild one
  (`playbook.py:221-246`). I simulated it: a candidate that is no better is accepted in **2.5%** of cases, one that is 0.5
  points better in 42%, one that is 1 point better in 94%. [F, 40,000 simulations with a spread of 0.177] That is a decent
  rule. But over 100 useless candidates, at least one gets in with 92% chance. A loop that runs for weeks needs a limit for
  the whole series, or a second, fresh match for each winner.

### 3.4 Decks for selection and decks for measuring

- [F] `decide()` accepts libraries by matches with the `exam` decks of the known sets (`playbook.py:240`), and `exam()` then
  measures with the same decks (`playbook.py:249-255`). So 52.7% was measured on the decks that selected it. With four rounds
  the error is small [E]. In a long loop it isn't.
- [F] The exam during training uses the *training* decks unless `exam_decks` is given (`train.py:188`).
- [F] `exam.py` always uses seed 9: the same games for everyone. Good for comparing two networks, bad as the only measure over
  hundreds of attempts.
- [F] "New decks of known sets" have new lists but the same cards: 1,000 decks of a set are split at random (`data.py`,
  `take`). That tests memory of lists, not understanding of cards.
- **FRA, HOB, MSH.** No network was trained on them [F]. But people and agents looked at them in E3, E5, E6, E7, E8, in the
  designs of B 22.4, and in the check of the odds in B 25.2. That is selection, though a weak one. Only `train.py`
  refuses these sets; `thin.py` and `warm.py`, which record and copy games, don't check. **They should be shut away
  now**, and other sets take over their daily work. B names NEO, for which there are decks that nothing uses.

---

## 4. The evidence, one experiment after the other

| | Claim | How sure | What it does and doesn't show |
|---|---|---|---|
| **E0** | `Heuristic` wins 0.6% with a combo deck | high: 6 of 1,000, 0.3 to 1.3% | One deck, one opponent. Shows that `worth.rs` doesn't value rituals. "Looking ahead hardly helped" rests on **16 games** |
| **E1** | Self-play finds the best play of a tiny problem: 77.6% of 78.4% | high; every check repeats it | No opponent, nothing hidden that matters, one kind of spell. Proves that the pipeline has no gross error, and nothing about Magic |
| **E2** | Learns real decks from nothing, slowly: 2.8 to about 17% | medium: one run, other work beside it | 40,000 games. Says nothing on whether starting from nothing is worse in the long run |
| **E3** | From a copy: about 31% after 48,000 games; other sets 16 to 20% | medium: one run | The gap of 11 to 15 points is large. One set isn't enough for a general bot |
| **E4** | Designs differ in how well they predict | medium for `pair` and `bonds`, else low | Predicting better hardly meant winning more: a loss of 0.363 against 0.40 was worth 1 to 2 points (B 22.4) |
| **E5** | Self-play improves a network: 23.6 to 39.2% in 34 minutes | high that it learns; low for the size | See 4.1 |
| **E5** | The simple network beats the rich one in the same time | medium | Holds unless runs spread by 2.5 points. **Out of date:** the reason was slow learning, which is 2.5 times faster since (B 23) |
| **E6** | Learning once from each game is better | high as repair of an error, low as "2.5 points" | One run each |
| **E7** | The library beats `Heuristic` | high for known sets (52.7% ±1.0), **not shown for unseen ones** | See 2 and 4.2 |
| **E7** | The library beats the network 64 to 36 | high for that day | Out of date after E8 (55 to 45) |
| **E8** | Facts bring 5 points | medium to high | Two seeds of copying agree. But see 4.3 |
| **E8** | The odds aren't used | high for that network against itself | Section 5 |
| **G15** | The library is the better teacher | **low** | Falls if runs spread by 0.4 to 0.5 points. B says "probably" |

### 4.1 Self-play works, and flatters itself

**Elo** is a scale for strength on which only the difference counts: 0 is an even match, 100 points are 64%. [F, arithmetic on
B's numbers]

- E5: against `Heuristic` the network went from 23.6 to 39.2%, which is 128 Elo. That predicts 67.6% against its own start. It
  won **71.6%**. So beating one's own past overstates progress, here by about 4 points.
- E8, a consistency check: from the results against `Heuristic`, the two networks and the library should meet at 45.8 and
  41.4%. Measured: 45.1 and 39.9% (±1.6). Against each other 54.5% was predicted, 55.1% found. **No sign of
  rock-paper-scissors among these bots.** That is weak comfort, because they are one family.
- In unseen sets both networks do 2 to 4 points worse against the library than their results against `Heuristic` predict.
  It may be chance, or the unclear number of the library there.

**"19 points in 13 minutes against 3 points in 1.5 hours"** (B 24.4) isn't a fair comparison. Climbing from 23% is easier than
from 50%, because half of the distance is no longer copying badly. B is also unclear about the time: E6 says 41.3% "after 26
minutes in all". That the network will overtake the library is **likely [E], not shown**, as B also says.

**The curve beyond 40 minutes is unknown.** [F] No run was longer than an hour. The central bet of Part 3, that more computing
makes the bot much better (B 9, G2), has **no evidence for or against it yet**.

### 4.2 The library: a good idea about method, a small gain

[F, from `playbook/log.jsonl`; standard errors in brackets]

| Round | Decisions | Match against the library before | Accepted | Gain it promised over `Heuristic` for each decision, at the margin used, in points |
|---|---|---|---|---|
| 1 | 26,145 | 52.1% (0.53), 1,500 pairs | yes | 0.29 (0.08) |
| 2 | 36,771 | 50.2% (0.27) | no | 0.20 (0.06) |
| 3 | 50,591 | 50.8% (0.28) | yes | 0.16 (0.05) |
| 4 | 63,108 | 50.6% (0.29) | no: 1.9 standard errors, 2 needed | 0.15 (0.04) |

With 2.4 times as much data, the promised gain went **down**. That fits a first estimate that was lucky, or a method near its
limit [E]. Four rounds can't tell these apart.

- **"14,592 rules" sounds like more than it is.** [F] They are the leaves of 228 trees that are added up. The usual name is
  boosted trees. No leaf says more than 1.5 points by itself. "One can read why" is true for the 9 written rules, not for a sum
  of 228 trees.
- **Of the 9 written rules, 8 only confirm `Heuristic`.** One adds something, and it was seen in 94 answers.
- **The ceiling is built in.** [F] It only chooses among up to ten answers that `Heuristic` suggests, one decision at a time.
  Lands are always played as `Heuristic` says (`search.rs:175`).

**The strongest result of all is about judging.** For the same 1,696 decisions, rules of thumb said that the library's attacks
win 6.4 ±0.7 points more. Played on by the real player to the end, they lose 1.2 ±0.8 (B 24.3). The difference of 7.6 is far
beyond chance. Agreement with the real games was 0.43. Two turns of real play first repaired most of it.
**Lesson for the outline: test the judge before collecting judgments.** One warning: "real" here means `Heuristic` playing both
sides. That is the truth about games between `Heuristic` players, not about Magic.

### 4.3 The facts

Large and repeated once while copying: 55.9 and 55.1% in known sets, 57.0 and 55.2% in unseen ones. The 16 numbers about an
option bring nearly all of it (55.2 and 56.0%). [F, B 25.3]

Two limits that B doesn't mention:

- **After self-play the lead was no larger than before:** 55.9 to 55.1%, and 57.0 to 55.4%. [F] So it was gained while copying
  and then kept. By the rule of B 2.3, "holds or grows" has to be shown at a second, larger size. That is open.
- **The teacher sees similar facts.** [F] The library decides with facts such as what an attack risks and what a block kills
  (`playbook.rs`, `attack`, `block`). An input that repeats what the teacher uses makes copying easier by construction. What the
  facts are worth to a network that nobody taught is open.

I still count this as the best supported addition: it is large, cheap (89 rounds instead of 93 in the same time), and says only
what is so.

### 4.4 The gap to unseen sets

48.5 against 40.0% with facts, 44.0 against 36.5% without. [F] Decks and seats are exchanged, so stronger decks don't explain
it. Two explanations remain: the network doesn't understand new cards, or these sets are harder for any network of this kind.
Both are possible. Leaving out some *training* sets in turn would tell them apart, without touching the exam sets.

---

## 5. Section 25.4: the network that ignored the odds

### 5.1 What was done

The network was given numbers such as "they can answer now: 29%". They come from open mana, colors, the number of hidden cards,
and what decks usually contain. After training, the odds and what the opponent did before were switched off, and the network
played against itself without them: **49.8% ±1.1 and 49.9% ±1.0**. As a control, all numbers about the game were switched off:
the whole network then won 59.4 and 57.9%. [F, B 25.4]

### 5.2 What it shows

**This network, trained this way, gets next to nothing from these inputs in games against itself.** Both results together are
49.85% ±0.74, so the gain there is at most about 0.6 points. [F, arithmetic] The conclusion is even a little stronger than B
makes it: switching inputs off confuses a network, which normally *hurts* it. That it didn't hurt means that hardly anything
depended on them. The control shows that the method can notice something.

### 5.3 What it doesn't show

1. **Not that hidden information is unimportant.** The odds are *calculated from what is visible anyway*. Open mana, the number
   of cards in hand, and the colors on the board are inputs of their own (`input.rs`, `globals`). Only the averages about decks
   are new. So the test asks whether doing this sum in advance helps, and not what knowing more would be worth.
   **Only a bot that sees the hand can say that.**
2. **Not that the odds are useless in general.** The opponent was itself. Its teachers don't hold cards back: `Heuristic`
   "holds nothing back" (`heuristic.rs:5`), and when it looks ahead, it assumes that the opponent only passes
   (`heuristic.rs:248-250`). Where nobody waits with a trick, open mana means little, and *ignoring it is right*. B says this
   too, as a hypothesis.
3. **Not that the network can't learn it.** It had 2.3 minutes of copying a teacher without a fact about hidden cards, and 13
   minutes of self-play. By B, the chance of an answer is around 3% in nine of ten decisions. So there were few occasions, and
   each has a small effect on who wins.
4. **Not that the odds are good enough.** See 5.4.
5. **Nothing about beliefs from play.** Two numbers about unused mana are all that says something about earlier turns. Which card
   somebody *didn't* play, how they blocked, what they thought about: none of it is there.
6. **It is one network.** One run, one test.

**A result in B points the other way and isn't discussed there.** In B 25.3, a network taught *with* the odds wins 50.4% ±1.1
(known) and **51.8% ±1.2** (unseen) against one taught without them. The second is 2.9 standard errors from 50, and both
together are 51.0% ±0.8. [F, arithmetic] The likeliest reason is the luck of a single training, since a spread of half a point
is enough. But whoever writes "the odds bring nothing" has to mention it. The honest sentence is: **a benefit of up to about 2
points while copying isn't excluded, and none was found after self-play.**

### 5.4 Are the odds right?

B says "the chances are right". The table in B 25.2 is thinner than that: [F for counts, intervals recomputed as if all cases
were independent]

| Said | True, known sets | True, unseen sets |
|---|---|---|
| 3% | 6% | 3% |
| 29% | 29% | 27% |
| 45 to 46% | 31% (25 to 37%), 221 cases | 52% (45 to 59%), 197 cases |
| 66 to 67% | 54% (35 to 72%), 24 cases | 56% (33 to 77%), 16 cases |

- Cases of one game belong together, so the true intervals are wider.
- In the most frequent row, the truth in known sets is twice what was said. In the row where it would matter, it is 14 points
  too high in known sets and 6 too low in unseen ones.
- **The "truth" isn't quite the same question.** The odds count only cards whose *color* the opponent has open
  (`think.rs:496`). The check accepts any card that is cheap enough, whatever its color (`think.rs`, `truth`). [F] So the check
  counts too many answers. That may explain a part of "3% said, 6% true" [G].
- **All hands are those of `Heuristic`.** The factor 0.6 for lands (`think.rs:30`) describes how *it* plays. B says so.

Verdict: usable as a rough estimate, not proven right.

### 5.5 What would settle it, in this order

1. **Is there anything to gain?** The same bot with the opponent's true hand as input. The group `TheirHand` exists already for
   cards that were revealed, so the network needs no new inputs, only a switch that is impossible to use by accident.
2. **If yes: in which games?** The same against an opponent that waits with its tricks on purpose, and with decks of many or few
   instants.
3. **Only then** the odds: with and without them, against that opponent, three runs each.

If the cheater gains only a point or two even there, hidden hands aren't where the effort belongs. If it gains ten and the odds
bring none of it, the odds are the wrong tool, and learning from what the opponent *did* comes next.

---

## 6. Hidden information: who knows what

[F, from code]

| Bot | Opponent's hand | Opponent's decklist | Draws conclusions from play |
|---|---|---|---|
| `Heuristic`, library | a random one from their true unseen cards | **yes, through `sample`** | no |
| `MonteCarlo` | the same, a new one for each playout | **yes** | no |
| Network | not at all, only what was revealed | no: only averages over training decks | two numbers |

`sample` takes the cards that the viewer can't identify and shuffles them among their places (`crates/engine/src/game.rs:768`).

**What follows**

- The 58 to 69% of `MonteCarlo` include knowing the opponent's list. How much that is worth is unknown. For `Heuristic` it is
  probably very little [E]: its score counts cards in hand and only tells lands from other cards (`worth.rs:47`).
- The network wins 48.5% with *less* information than its opponent has. A small point in its favor.
- When the network copies the library, the teacher has seen a sample drawn from the true list and the pupil hasn't.
  Probably harmless here [E], but a trap as soon as the teacher is a real search.
- **The leak test has a blind spot.** `hidden_cards_make_no_difference` (`crates/bot/tests/bot.rs:138`) compares what the network
  sees in the real game and in samples of it. Samples keep the opponent's decklist, so an input that depends on it stays the
  same and passes. The test also uses two simple decks and random play: hardly any searching, face-down cards, or looking at
  libraries. I found no leak while reading `input.rs` and `think.rs`. But that isn't a test. **Missing: the same test after
  replacing the opponent's unseen cards by *others*, and with real decks.**

---

## 7. Verdicts

### 7.1 `Heuristic`: keep as baseline and teacher, replace as yardstick

- For: fast (43 games a second and core with real decks, B 3), repeatable, no training. Won 300 of 300 against `Random` with
  each deck (`README.md:104`), so at least 98.7%.
- Against: assumes that opponents never answer, never plans, holds nothing back. Useless with unusual decks (E0).
- **Never build on its score.** Beating it by a lot can mean having learned its habits. B 14 asks for 75% against it: a
  gate that a pure exploiter could pass as well.

### 7.2 `MonteCarlo`: keep the class as a baseline, throw away the way it judges

- 69, 59, and 58% of 200 games each (`README.md:105`). Recomputed: 62 to 75, 52 to 66, 51 to 65%. All three together **62%, 58 to
  66%**. [F] So it is stronger than `Heuristic`, but how much depends on the deck, and two of three only just show it.
- Three simple decks, one opponent. **With real decks its strength was never written down.**
- Its playouts are the rules of thumb that B 24.3 showed to be wrong about attacks. B asks for "a look" at this; nobody took one.
- It says itself that it doesn't see the value of hiding or finding out something (`search.rs:8`). It costs about 150 to 400
  times as much as `Heuristic`.
- **This doesn't speak against search.** It speaks against this judge. Search with a learned value instead of rules of thumb was
  never tried here. That Part 3 has "no search for now" was a decision (B 17), not a result.

### 7.3 The library: freeze it, keep its instrument

- Keep it as a teacher (possibly slightly better, G15), as an opponent, and as the bot to beat with real decks until `MonteCarlo` was measured there.
- Stop growing it as a player. For the same hour, the network learned more [E].
- Keep `look`, `worst`, and the judging by real games. The brief's step "find its mistakes, group them" is nearly this. It must
  become independent of `Heuristic`: any bot has to be able to play on, and to suggest the answers.
- Boosted trees stay a serious candidate for *single* decisions with few options, such as mulligans [G]. That was not tested.

### 7.4 The network and its inputs

| Piece | Verdict | Why |
|---|---|---|
| Scoring the options offered, in small steps | keep | fits any card and any number of options; tested in both languages |
| Cards from their definition plus a learned correction | keep, untested | G4 is open. The definition does help: without rules text the loss is 0.417 against 0.40, unseen 0.433 against 0.41, one run |
| Definition as 256 mixed counts | **replace** when learning is fast enough | "deal 3, draw 1" and "deal 1, draw 3" are the same card (B 22.1). A proven defect, although repairing it hasn't won games yet |
| Sums over objects | keep for now | cheap |
| `pair`, `bonds` | **test again first** | cost 30 ms instead of 20 ms for a batch now (B 23). They came out even when learning was slow |
| All parts, transformer | drop until runs take days | 42.9% in the same time; the transformer learns 30 times slower |
| Facts about options | keep | 4.3 |
| Facts about the game | keep, then thin out | one seed, 51.6 and 53.6% |
| The odds | keep, off by default in comparisons | section 5 |
| Opponent's decklist, events in order | **missing: add** | without them no belief about the hand can come from play |
| Not offered: paying by hand, mana in advance | keep for simple decks, remove for combo decks | a wall (B 2.4). What it costs was never measured |

### 7.5 The training loop

- **Keep the code.** It solves the tiny problem, refuses exam sets, checks that games come from the newest weights, and stops on
  time. That is worth more than any result so far.
- **Replace what goes into it.** One game in five is against an older self (`train.py:254`), the rest against itself. No other
  style ever occurs. A bot learns what its games demand, and these never demand to respect open mana.
- **The settings are inherited, not tested:** trace 0.9, small steps, 800 games a round. B 22.1 estimates that a clear direction
  needs 34,000 to 69,000 steps while a batch has 2,048. Larger rounds are the obvious test, and it wasn't done.
- **The value model** (the part that guesses who will win) decides how fast everything else is learned (B 8). How well its
  percentages match the results in self-play isn't written anywhere.
- **"From nothing or from a copy" is open** (G3): one run of 26 minutes on a busy computer.

### 7.6 Evaluation

| Piece | Verdict |
|---|---|
| `mtg-bot play`: same cards, seats exchanged, interval by pairs | keep |
| Rule for accepting libraries | keep the form, add a limit for the whole series and a fresh second match |
| `check.py` | keep as an alarm. Its strength test uses three small decks, and **40 pairs against `MonteCarlo`**: about ±10 points [E]. Not a measure |
| One opponent as the yardstick | **replace** by a pool of different styles, with every result shown for each |
| `exam` decks for selecting and reporting | **replace** by three groups: train, select, report |
| FRA, HOB, MSH in every table | **stop** |
| Loss on recorded games | never choose by it (B 22.4 shows why) |
| Crashes and huge games counted as draws | keep, but report the number for each match |

---

## 8. Open questions, and the cheapest experiment for each

Times are estimates [E] from the speeds in B: about 200 games a second between networks on all cores, 55 for the library, 0.11
for `MonteCarlo` on each core with real decks. **Decks have to be fetched and networks trained again first**, since `data/` and
`runs/` are missing. Except for number 10, no experiment needs FRA, HOB, or MSH, and that one only once.

| # | Question | Cheapest experiment | Cost | What the results would mean |
|---|---|---|---|---|
| 1 | **How far apart do equal runs end?** | E8's training with facts four times, only the seed differs; all six matches | 65 min | under 0.7 points: E6 and E8 stand. Over 2: nothing from self-play is settled except E5, and every idea needs five runs or longer ones |
| 2 | **What is knowing the hidden cards worth?** | `MonteCarlo` with the true game instead of samples, against the fair one, simple decks, 1,000 pairs. Separately: true hand only, and hand with library | 15 to 35 min each | a gap over 5 points: center of the project. Near 0: not a proof, because its playouts hardly use the knowledge. Then number 3 |
| 3 | The same for a network | true hand as input, three runs each with and without | 1.5 to 2 hours | an estimate for self-play at this level. It grows with the opponents' skill, so repeat it on each rung |
| 4 | What is knowing the decklist worth? | `MonteCarlo` whose samples come from *another* deck of the same colors, against the one of today | 15 to 35 min | small: decklists can wait. Large: the sampler has to change before any search is judged |
| 5 | Do the odds matter once somebody waits? | first a scripted opponent that keeps instants for the other's turn; then the test of 25.4 against it, three runs each | a day of work, 2 hours of computing | the whole one wins over 52%: 25.4 was about the gym. If not, the odds go |
| 6 | Does strength go on growing? | one run of 60 minutes, exam every 5; then, with the owner's yes, 4 hours | 1 hour, then 4 | flat after an hour: better opponents or a better value model before more computing |
| 7 | How strong is `MonteCarlo` with real decks, and against the library and the network? | 500 pairs each | about 25 min each | missing for the brief's list of baselines |
| 8 | Do the library's playouts make `MonteCarlo` better? | two turns of `Heuristic` first, then rules of thumb; same number of playouts, then same time | 1 to 2 hours, since each is much slower | better in the same *time*: search is worth more than Part 3 assumes |
| 9 | Are there hidden leaks? | exchange the opponent's unseen cards for others, real decks, every input has to stay the same | an hour of work, minutes to run | any difference is an error |
| 10 | Does the library help in unseen sets? | 10,000 pairs on sets that neither trained nor selected. Not FRA, HOB, MSH unless it is the final exam | 6 min | gives ±0.4 |
| 11 | Are there circles? | all bots and three scripted styles (always attacks, never attacks first, waits with tricks), each against each, 1,000 pairs | about 15 min without `MonteCarlo`, plus writing the styles | large deviations from Elo: one number for strength isn't enough |
| 12 | `pair` and `bonds` with fast learning? | same time, three runs each | 1.5 hours | after 1, because 1 says how many runs are needed |
| 13 | New cards, or hard sets? | train without three of the known sets, compare on these with a network that had them | 30 min a run | a gap: reading cards is the problem. None: the exam sets are harder |

**What isn't cheap to settle:** strength after days of training, decks with one strange way to win, and strength against people.
Nothing here says anything about them.

---

## 9. What this means for the questions of the brief

| Question | What our results say | What they leave open |
|---|---|---|
| Hidden information as the center | Nothing for or against it. Never measured | everything; experiments 2 to 5 |
| Flaw of the sampler | Confirmed in code. All built-in bots profit from the list | the size |
| Sampled worlds mislead | `MonteCarlo` has this flaw by its own description, but its wrong judge is a second one. **Don't mix them up:** first a good judge, then the test of hidden information | which one costs more |
| Which first rung? | Small and complete ones paid off: the tiny problem found a real error (E1). Real decks from 15 sets at once made everything hard to interpret | the next rung between the two: a few fixed decks, where 1,000 pairs take seconds |
| Techniques | Exact facts about options: yes. Boosted trees: small gain. Richer networks: not yet | search with a learned judge |
| Loop | The parts exist: judging decisions, matches, log. Missing: repeated runs, separate decks for selection, varied opponents, a record of *all* matches | |
| Compute | Games between networks are cheap; repeated training is the price. Three runs with and without an idea, 15 minutes each: 1.5 hours, so **five to ten honest experiments a day at most** [E] | |
| How strong after a month? | Today about even with a bot that never holds anything back. No basis for a forecast before experiment 6 | |

**Rules the outline should take over from this**

1. No result counts without its number of *runs*, beside the number of games.
2. First measure how far equal runs differ. Then fix how many are needed.
3. Every match goes to the log, also the second try. The unlogged 51.7% is the example.
4. Test the judge against real games before using it.
5. Whatever changes a program for a test stays in the repository, so that the test can be repeated.
6. The three final sets stay shut until a milestone, and each look is logged.
7. A bot has to be measured against at least one opponent that isn't related to it.
