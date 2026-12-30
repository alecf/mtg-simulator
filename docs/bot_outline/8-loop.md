# Step 8: The improvement loop

## The improvement loop (condensed, for the outline)

The loop has one principle: **the agent proposes, a fixed program decides.** This
**referee** draws random seeds only after a candidate is handed in, applies fixed thresholds, and logs every attempt. A **pair** is two games
with the same decks and luck, with the bots exchanged.

**One round**

1. **Measure** the champion against the pool of opponents.
2. **Find mistakes.** At decisions of won and lost games, play on many times from each answer. Group the costly ones by
   simple features and confirm each group on fresh decisions. First check the judge itself: earlier here, a poor one promised
   +6.4 points for attacks that really cost 1.2.
3. **Choose** the weakness with the most points to gain per hour of computing. Write down a predicted gain and what would
   refute it. One experiment in four must be a larger idea that didn't come from the list of mistakes.
4. **Change one thing,** behind a switch. With the switch off, the bot must play exactly as before.
5. **Test** in stages, cheapest first.
6. **Promote or reject** by the table.
7. **Log** result against prediction.

**The rule for promotion** (for networks; other bots: see details)

| Stage | Continue only if |
|---|---|
| Checks | all tests pass, no leak is found, time per game is within the limit |
| Puzzles | no puzzle with a proven answer is newly lost |
| Small match, 100 pairs | at least 45%, no crash |
| Main match, up to 15,000 pairs | a sequential test accepts "1 point better" over "no better" |
| Confirmation, 7,400 pairs, fresh seeds and other decks | more than 1.96 standard errors above 50% |
| Guards | against each opponent and in each group of decks, surely no more than 3 points worse than the champion |

A main match without a decision is a rejection too, noted as "possibly small": up to three of those may be tried
together once. No candidate gets a second try. In simulation, a
useless candidate passes both matches in 0.04% of cases, so 100 of them give one false promotion with 4% chance. One that is
truly 1 point better passes both in 82%, one 2 points better almost always.

**Numbers of games** (80% chance of finding the gain, 5% error)

| True gain | Independent games | Pairs of similar networks | Pairs of unlike bots |
|---|---|---|---|
| 5 points | 785 | 221 | 385 |
| 3 | 2,180 | 613 | 1,069 |
| 2 | 4,906 | 1,378 | 2,404 |
| 1 | 19,622 | 5,512 | 9,615 |
| 0.5 | 78,490 | 22,048 | 38,460 |

**There are two kinds of luck.** Many games tell how good *this network* is. Only several training runs tell whether *the idea*
is good, because equal runs end at different strengths. A training idea needs three runs against six runs without it, three more if that is unclear, and then six fresh ones. If equal
runs differ by 1 point (one standard deviation), this finds a gain of 2 points in 78% of cases; if by 2 points, only 20%.
That spread has never been measured here. **Measuring it is the loop's first experiment.**

**Opponents.** Today's bots, three scripted styles (always attacks, never attacks first, holds its tricks), up to
four past champions, and later an outside program. For every three bots, the referee checks whether A beats B, B
beats C, and C beats A by more than chance. After every fifth promotion, an **exploiter**, a copy trained only to beat the champion,
looks for holes that averages hide.

**Held-out tests.** Decks are split into four groups: training, main match, confirmation, and report. FRA, HOB, and MSH are only for final exams.
Fresh seeds need no secrecy. Decks do, and **today no lock stops the agent from reading any file**, since it runs under
the owner's account. A real lock takes the owner about half an hour: a second account on the Mac that holds the referee and
the sealed decks. Until then, they belong in an encrypted file whose password only the owner knows. The best final
test is a set released after the bot was frozen.

**Main dangers,** each with a guard that is itself tested by planting the fault:

| Danger | Guard |
|---|---|
| Hidden cards, the decklist, or copied random numbers leak | change what is hidden: the decision must stay the same |
| Wins through an engine bug | replay games of cards that win suspiciously often |
| Fits one deck or opponent | limits for each, other decks for confirmation |
| Wins only by thinking longer | fixed work per decision, and a time limit |
| Wins hide bad play | count plain blunders for every bot |
| The yardstick itself blunders | the same count for opponents; repaired ones are added, not replaced |

**Memory.** A log with one line per experiment, a list of failed ideas and when to try them again, and every champion with its
program. A new session reads one generated page first.

**Budget on the Air** (estimates): a rejected fast bot costs about 10 minutes, a rejected training idea 2.6 hours, a rejected
searching bot 25 minutes. So a day of 16 hours holds **about six training ideas**, or 20 small changes to other bots. An
idea gets two attempts and at most 10 hours.

**When progress stalls** (20 experiments or 5 days without promotion): check the judge and the
statistics; try one run four times as long; switch to the strongest alternative design; propose another rung; ask the owner.

**The agent may** change the bot, its training, and its notes. **It needs the owner** for everything that judges, the engine, rented
computers, longer runs, and changing rungs.

---

# Details

**[F]** fact from our notes, the code, or a source that I opened. **[S]** my own simulation, no games played. **[E]** estimate, **[G]** guess.
"4, section 3" means section 3 of `4-own-results.md`; "B" is `docs/BOT.md`. A *point* is one percentage point of games won.

**Assumptions about other steps.** Step 6 decides rungs and decks, step 7 the kind of bot. The rule therefore has three classes:
*rule bots* (such as `Heuristic`), *networks*, and *searching bots*. On rungs without an opponent, "games won" means "won by turn N".

## 1. The parts

| Part | Exists? | Job |
|---|---|---|
| `mtg-bot play` | yes [F] | matches in pairs, with exchanged pilots and an interval worked out from pairs |
| `runs.py` | yes [F] | stops a run after its stated time, never overwrites, records settings and version of the code |
| `check.py` | yes, extend | tests; needs the leak tests of section 8 |
| `playbook.py match`, `look`, `worst` | yes, for the library only [F] | the start of the referee and of the search for mistakes |
| **`referee`** | to build | takes a candidate, runs all stages, writes the verdict. Never edited by the loop |
| **`judge`** | to build, from `look` | plays on from decisions, for any bot |
| **`loop state`** | to build | writes the page that a new session reads |

A **candidate** is a folder: the network or settings, the commit, the switch, the hypothesis, and a checksum of all of it.

## 2. The seven steps

### Step 1. Measure the champion
- **In:** champion, pool, decks of the group *select*. **Program:** `referee measure`.
- **Out:** a table of games won against each opponent and in each group of decks, time per game, blunders per 100 games (section 8),
  and crashes. It is kept as `champions/N/measured.json`.
- Done once for each champion and again if the pool, the engine, or the cards change. Results from different versions of these are
  never compared.

### Step 2. Find its mistakes

**2a. Collect.** 1,000 games of the champion against the pool, saved with their seeds, so that each decision can be reached again.
Take decisions from *all* games. The brief suggests lost games; these are good for reading, but biased for counting: a lost game
contains more bad luck, and bad luck looks like bad play. Report won and lost games separately.

**2b. Screen.** For 2,000 unforced decisions: at most 10 answers (the bot's favorites and those of a simple rule bot), 32 games
each, played on by the champion on both sides in the *same* sampled worlds for each answer.

**2c. Look deeper.** The 200 decisions with the largest apparent loss get 512 games per answer *in new worlds*. The loss is
measured on these alone. Otherwise the largest losses are partly the largest errors.

A single decision stays uncertain even then: with 512 games per answer, the standard error of a difference is at most
0.707/√512 = 3.1 points. **So single decisions are examples, and only groups are evidence.** [F, arithmetic]

**2d. Check the judge** before believing it. All four must hold:

| Check | How | Passes if |
|---|---|---|
| Known answers | puzzles with an exact solution, some of them tiny games that include bluffing (3, section 12) | at least 95% right |
| Real games | where judge and champion disagree: both answers played to the end by the real bots, 1,000 decisions not used before | the real gain is above 0 by 2 standard errors, and at least half of what was promised |
| Another opponent | the same with another style from the pool playing on | same sign; otherwise the weakness is called "only against X" |
| Fairness | the leak tests of section 8 | no difference |

Why so strict: rules of thumb as judge promised +6.4 points for the library's attacks; real games gave −1.2 (4, section 4.2) [F].
Such a judge fails the second check. A judge that samples worlds has a further flaw: it doesn't see the value of hiding
something or finding something out. Only the exact tiny games can reveal that.

**2e. Name.** A program fits a decision tree of depth 3 to the losses in half of the games. Its features are plain: kind of
decision, turn, who is ahead, open mana of both, tricks in hand, number of possible blockers. Groups that lose clearly in the *other*
half too (2 standard errors) are kept. The agent reads 20 examples from each and writes one line in `weaknesses.jsonl`:

```json
{"id":"W12","name":"attacks into open mana","rule":"kind=attack and their_open_mana>=2 and my_attackers>=2",
 "per_game":0.8,"loss":2.1,"loss_error":0.5,"points_per_game":1.7,"only_against":null,"patch":null,"status":"open"}
```

The name is a guess, and the `rule` is what counts: a program can find the cases again and see whether they improved.

**2f. Price it with a patch.** Let the judge itself make the decisions of this one group and the champion all others, 500 pairs against
the champion. This measures what *repairing the group* would bring, in games won. It is noisy (standard error 1.2
points), so it is only a filter: below 0, the weakness goes to the end of the list.

**Cost on the Air** [E]. A game from the middle takes a rule bot about 10.6 ms per core, and the Air counts as 4.25 cores of this
computer. Screening: 2,000 × 4 answers × 32 games × 10.6 ms / 4.25 = 11 minutes. Deeper: 200 × 4 × 512 gives 17 minutes. For a
network at 75 games a second: 28 and 46 minutes. A patch: 20 minutes to an hour. So a full search for mistakes takes one to
three hours. Do it after each promotion or after ten rejections, not in each round.

### Step 3. Choose and predict
- **Score** = points per game (or the patch result) × chance of success ÷ hours of computing. The agent supplies the chance.
  After 20 experiments the log shows how often it was right, and the program scales its chances accordingly.
- **One in four is a "large idea"**, not from the list: a new input, another design, more computing. Lists of mistakes only
  lead to small repairs of what exists.
- **Write before testing:** what changes, why it should help, the predicted gain with a range, which weakness should shrink and by
  how much, and what result would refute it. The program refuses a candidate without these.

### Step 4. One change
- One switch, off by default. **Test:** with the switch off, 200 games must end in the same final states as the champion's.
- Settings that need tuning belong to the change. At most five settings may be tried, all listed beforehand, on the *training* decks. The
  best one becomes the candidate.
- A program shows the changed files. Anything outside the permitted folders (section 11) stops the round.

### Step 5. Test in stages
Section 5 has the thresholds. Puzzles never promote anything: whoever optimizes puzzles gets better at puzzles.

### Step 6. Promote or reject
The referee writes the verdict. On promotion it archives the new champion, renews the pool, and puts the guard results in as the new measurement.

### Step 7. Learn
The agent adds two lines to the log: what was expected against what happened, and what that says about the cause. *Did the
targeted weakness shrink?* If the bot improved but the weakness didn't, the explanation was wrong although the change was good.
Then the next idea must not be built on that explanation.

## 3. Statistics

### 3.1 How many games

The number for a gain *g* is n = (z₁ + z₂)² · s² / g². Here *s* is the spread (standard deviation) of one result. The z-values are
1.96 and 0.84 for the usual convention: 5% error, two-sided, and 80% **power**, the chance of finding a gain that is really there.
The promotion rule uses 2.5% one-sided and 90% power (1.96 and 1.28), because missing good ideas is expensive too. [F, arithmetic]

| True gain | Independent games | Pairs, versions of a rule bot (s = 0.18) | Pairs, networks (0.265) | Pairs, unlike bots (0.35) |
|---|---|---|---|---|
| **80% power** | | | | |
| 5 points | 785 | 102 | 221 | 385 |
| 3 | 2,180 | 283 | 613 | 1,069 |
| 2 | 4,906 | 636 | 1,378 | 2,404 |
| 1 | 19,622 | 2,544 | 5,512 | 9,615 |
| 0.5 | 78,490 | 10,173 | 22,048 | 38,460 |
| **90% power, as in the rule** | | | | |
| 5 points | 1,051 | 137 | 296 | 515 |
| 3 | 2,919 | 379 | 820 | 1,431 |
| 2 | 6,567 | 852 | 1,845 | 3,219 |
| 1 | 26,270 | 3,405 | 7,380 | 12,873 |
| 0.5 | 105,080 | 13,619 | 29,517 | 51,490 |

- A pair has two games. The spreads are those of step 4 (section 3.2). It uses 0.24 for networks, I use the more careful 0.265 that
  it also found, hence larger numbers. For `MonteCarlo(40)` against `Heuristic`, 63.0% ±3.9 from 150 pairs gives 0.24 [F, arithmetic].
- The brief's "5,000 games for 52%" is right for independent games.
- **Paired seeds and swapped seats:** both games of a pair have the same two decks, shuffles, and starting deck; the bots change
  places. The unit for every interval is the pair, never the game. `mtg-bot play` does this already [F].

### 3.2 Stopping early without cheating

**The trap.** Looking after every 250 pairs and stopping as soon as the result is "significant" accepts a useless candidate in **15.7%** of
cases after 40 looks, not 2.5% [S].

**My choice: a sequential probability ratio test (SPRT)**, in the form that the chess program Stockfish uses for its tests:
unknown quantities are replaced by their estimates, and pairs are the unit
([Fishtest mathematics](https://official-stockfish.github.io/docs/fishtest-wiki/Fishtest-Mathematics.html)) [F]. The idea: after each
batch, ask how much better "it is D points better" explains the results than "it is equal". Stop when the ratio is overwhelming either way.

```
H0: true score 0.5        H1: true score 0.5 + D        error 0.025, missed gains 0.10
after each batch:  n = pairs so far,  m = mean of the pairs,  v = their variance (at least 0.01)
L = n * D * (m - 0.5 - D/2) / v
from the second batch on:   L >= ln(0.90 / 0.025) =  3.58  -> passed
                            L <= ln(0.10 / 0.975) = -2.28  -> rejected
at the largest number of pairs without either              -> undecided, which counts as rejected
```

| Class | D | Batch | Largest number of pairs | Confirmation, fixed |
|---|---|---|---|---|
| Rule bots | 1 point | 250 | 8,500 | 4,250 |
| Networks | 1 point | 250 | 15,000 | 7,400 |
| Searching bots | 3 points | 50 | 1,650 | 850 |

**Checked by simulation** [S]: 10,000 matches for each cell, results drawn as 0, ½, or 1 with the measured spread.

| | True gain | Passed | Undecided | Pairs on average | A fixed match needs |
|---|---|---|---|---|---|
| Networks, D = 1 | −1 | 0.00% | 0.0% | 1,293 | 7,380 |
| | **0** | **1.69%** | 0.7% | 3,570 | |
| | +0.5 | 35.6% | 10.1% | 6,673 | |
| | **+1** | **91.6%** | 1.3% | 4,907 | |
| | +2 | 99.98% | 0.0% | 1,903 | |
| Searching, D = 3 | 0 | 1.58% | 0.8% | 415 | 820 |
| | +1.5 | 34.2% | 12.1% | 771 | |
| | +3 | 91.6% | 1.7% | 564 | |

The error stays under the promised 2.5% in all twelve combinations of spread and D that I tried (1.3 to 2.3%). That is because
looking only after batches makes the test somewhat stricter. The test saves half of the games for useless candidates.

### 3.3 The second match

The winner of a main match looks better than it is. In the simulation, a candidate with a true gain of 0.5 points that passed had
shown 1.08 on average, and one with no gain at all 1.29 [S]. So:
- **The confirmation has a fixed length, fresh seeds, and other decks.** Only its number is ever quoted as the gain.
- Both matches together let a useless candidate pass in 0.04% of cases.

| True gain | Passes both matches |
|---|---|
| −1 | 0.000% |
| 0 | 0.042% |
| +0.25 | 1.1% |
| +0.5 | 12.6% |
| +1 | 82% |
| +1.5 | 99.3% |
| +2 | 99.97% |

[S: 400,000 matches for the row 0, 40,000 for the others.] The rule rarely finds half-point gains. That is a deliberate
price; they can be bundled (section 5).

### 3.4 Many ideas: a limit for the whole series

| 100 useless ideas | Chance of at least one false promotion |
|---|---|
| one match at 2.5% | 92% |
| main match and confirmation | **4%** [S] |

**The limit:** a *season* is at most 100 main matches or one rung, whichever ends first. After it, decks are divided anew, and the
last champion plays the first one of the season, 7,400 pairs on the *report* decks. Two alarms: the first one wins, or the total gain is less than half of
what the confirmations add up to. (Gains don't add up exactly, so less than half is the alarm, not any difference.) Matches that
broke off or were repeated count towards the 100.

### 3.5 Luck of the decks

If an idea helps with some decks and hurts with others, more games don't help; more *decks* do. I simulated an idea with no gain on
average over all decks, whose effect varies from deck to deck by 4 points (one standard deviation) [S]:

| Decks in the match | Promoted if the confirmation has the same decks | With other decks |
|---|---|---|
| 3 | 37% | 16% |
| 30 | 16% | 4.8% |
| 100 | 4.8% | 1.3% |
| 400 | 0.6% | 0.2% |

So: **at least 400 decks for each match where a claim about "decks in general" is made, and other ones for the confirmation.** On a
rung with a few fixed decks these decks *are* the question. That is fine, but nothing may then be claimed about others.
How much effects really vary between decks is unknown; `by_deck` in the output of `mtg-bot play` will show it.

### 3.6 Luck of the training run

**Two questions, two rules.** *Is this network better?* Matches answer that, and the champion may be a lucky run: it really is
that strong. *Is this way of training better?* That needs several runs. Mixing them up is the error of E5 to E8 (4, section 3.1).
How often one run each, 4,000 pairs, "proves" a useless idea [S]:

| Spread of equal runs | False "significant" gain |
|---|---|
| 0.5 points | 16% |
| 1 | 29% |
| 2 | 39% |

**The rule for adopting a training idea:**

```
standing: 6 runs of today's recipe (seeds 1 to 6)
A. 3 runs with the idea. Each plays 1,000 pairs against each of the 6.
   d = mean of the new runs - mean of the 6;   t = d / (pooled spread of the runs * sqrt(1/k + 1/6))
   t >= 3.0 -> B      d <= 0 -> rejected      else 3 more runs, then t >= 2.2 -> B, else rejected
B. 6 fresh runs with the idea against the same 6:  t >= 2.2 -> adopted, and these are the new standing runs. Else rejected
```

| Spread of equal runs | Gain 0 | 1 | 2 | 3 | 5 |
|---|---|---|---|---|---|
| 0.5 points | 0.4% | 69% | 100% | 100% | 100% |
| 1 | 0.5% | 19% | 78% | 99% | 100% |
| 2 | 0.5% | 5% | 20% | 51% | 95% |

[S, 400,000 repetitions for each cell.] A useless idea costs 4.7 runs on average, an adopted one 9 to 10.

- **From idea to champion.** All these runs begin at one stored network, the same for the whole comparison. If the idea is adopted, the
  *champion* is trained further with it, and the result goes through the rule of section 5 like any other candidate. Training
  on without a new idea gives candidates too.
- **All runs of a comparison do the same number of training steps.** If the idea makes a step 20% slower, it gets a sixth fewer. Don't stop by the
  clock: the Air has no fan, and a warm computer would decide.
- The six standing runs are shared by many ideas. If they happened to be weak, several useless ideas look good at once. Part B doesn't
  remove that completely (0.5% instead of 0.1% with new ones). So renew them after ten ideas.
- **If equal runs differ by 2 points or more, short runs can't settle small ideas.** Then the options are longer runs, averaging the weights of
  several runs (which helped MagicLP, 2, section 5.1), or testing only ideas that promise 4 points and more.
- *Choosing the best checkpoint is a match too.* The best of nine equal ones, 1,000 pairs each, looks 1.2 points better than it is [S].
  So the last checkpoint is the candidate, or an average of the last ones, never "the best".

## 4. Pool, circles, exploiter

**The pool** has at most 12 members:

| Member | Why | Leaves? |
|---|---|---|
| `Heuristic`, the frozen library | the scale for everything before | never |
| `MonteCarlo(40)` | another way to play, slow | never; only in guards |
| Three scripted styles: always attacks, never attacks first, holds instants for the other's turn | nobody in today's family does the third (4, section 1) | never |
| Up to 4 past champions | against going in circles | see below |
| Later one outside program (Forge), with a control match in which our bot is switched off (2, section 5.1) | not related to us | never |
| The latest exploiter that found a hole | the hole must stay closed | when replaced by a stronger one |

**Renewal, without judgment:** after a promotion the old champion joins. If there are more than four, the one leaves whose results
against the whole pool are most like another's (smallest sum of squared differences). The one that does best against the current
champion always stays. The pool has a version number. Training uses the pool too, except one scripted style and the outside
program, which are only for testing.

**Circles.** If one number for strength explained everything, the odds would multiply: with s(A,B) = ln(p/(1−p)), p being the share
that A wins against B,

    C = s(A,B) + s(B,C) + s(C,A) = 0        circle index = |C| / 3 × 25, about the points per match that don't fit

- **Alarm** if the index is above 2 points *and* |C| is above 3.5 standard errors. Ten bots have 120 groups of three, so the
  limit is strict.
- With 1,000 pairs for each match: false alarm in 4% of whole tables, and a circle of 3 points per match is found in 93% of cases, one of
  5 points nearly always [S].
- **What follows from an alarm** with the champion in it: the member that beats it gets a double share of the training games and can't leave the pool.
  Promotions from then on also require at least 50% against that member, or a gain of 2 points against it.
- Cost: 45 matches of 2,000 games. Networks on the Air: 20 minutes [E], without `MonteCarlo`, which would add three hours. Once per season, and after each exploiter.

**The exploiter** starts as a copy of the champion and trains only to beat it while it stays frozen, with fixed computing (three runs of 30
minutes). Starting from a copy matters: that is what found holes of 72 to 90% in ByteRL (2, section 8.2) [F]. The number to
report is the best run's result on fresh seeds.
- **Alarm** at 60% [G], or 3 points more than the last champion allowed with the same computing.
- **"Found nothing" proves nothing** unless the exploiter can find something. Test: against a champion that was told never to
  block, it has to win clearly more.
- For bots that don't learn, a random search over the settings of a rule bot takes its place.
- After every fifth promotion and before a rung is left.

## 5. The rule for promotion

```
CLASS          rule bot      network      searching bot
D              1             1            3           points
small match    100, 45%      100, 45%     25, 40%     pairs, lowest result
guard limit    3             3            5           points
guard error    0.8           0.8          1.5         standard error that the guard matches must reach

decide(candidate):
 0  hypothesis, prediction, commit, checksum present?   allowed files only?        no -> INVALID
    the same checksum was judged before?                                          yes -> INVALID
    main matches in this season >= 100?                                           yes -> SEASON OVER
 1  all tests, leak tests, "switch off = champion"                                 any fails -> BROKEN
    time per game <= 1.10 x champion, or <= the limit of its class (section 6)     no -> TOO SLOW
 2  every puzzle with a proven answer that the champion solves is still solved     no -> REJECTED (puzzle)
 3  small match:   result too low, or any crash, endless, or huge game             -> REJECTED (small)
    now draw new seeds from the operating system, write them to the log
 4  main match on the select decks: the SPRT of 3.2
       rejected -> REJECTED        undecided -> REJECTED (possibly small)
 5  confirmation on the confirm decks, new seeds, fixed number:  z > 1.96          no -> REJECTED (unconfirmed)
 6  guards, for each opponent and each group of decks:
       d = candidate's result - champion's result, same seeds
       d - 1.645 x error > -limit                                                  any fails -> REJECTED (guard X)
    blunders per 100 games: not more than champion's + 2 standard errors           no -> REJECTED (blunders)
 7  PROMOTED. Quoted gain = result of stage 5
```

**Notes**

- **Puzzles:** the bot uses fixed random seeds there, so an answer is either right or wrong. For bots that choose at random, "solved" means that
  the right answer has at least half of the probability. A puzzle without a *proven* answer never blocks anything.
- **Guards demand proof of "not much worse"**, not just absence of proof of "worse". To reach an error of 0.8 with a spread of 0.35 takes
  2 × 0.35² / 0.008² = 3,830 pairs for each opponent; 1.5 takes 1,090. The champion's half is stored. With six opponents, a candidate that is equal everywhere passes
  in 90%, one that is 1 point better everywhere in almost 100%. One that is 3 points worse against a single opponent passes in 5%, 5
  points worse never [S]. `MonteCarlo(40)` always has the limits of the last column, because it is slow.
- **Groups of decks:** at most six, fixed when the rung begins (for example by speed and number of instants). They use the games of
  stage 5, so here d is simply the result minus 50. Of 7,400 pairs, 1,200 to 2,300 contain a deck of the group, which gives an error of 0.5 to 0.8 points without
  new games. Searching bots have only 850 pairs, so at most three groups.
- **The gray zone.** Undecided candidates go on a list. Up to three of them may be combined into one new candidate, once. If that passes, all stay. If not, all
  are closed. A guard that fails doesn't open negotiations: the failure becomes a weakness on the list, and a *new* candidate can address it.
- **Simplifications** (less code, or faster) don't have to be better, only not worse. Same test with H0 = "1 point worse" and H1 = "equal". An
  equal one passes in 92% of cases, one that is a point worse in 1.9% [S]. Confirmation: z > 1.96 against 0.49. At most three in a
  season, because each may cost a little.
- **Broken games:** today crashes and endless games count as draws (4, section 7.6). A bot that is losing could profit from that. In the
  referee they count as *lost* for the bot that had to decide, and any such game in stage 3 rejects. Later, more than 1 in 1,000 does.
- **Repairs of real errors** in the bot, such as a leak, are not subject to the rule: they go in even if the bot gets weaker, and the
  champion is measured again.

## 6. Speed and time

- **Matches count work, not time.** A bot gets a fixed number of playouts or network calls. Otherwise games couldn't be repeated, and a
  second program running on the computer would change who wins.
- Time is measured separately: 200 fixed games on one core, champion and candidate in turn, three times, middle value.
- **Limits for a class:** rule bots and networks, twice the time per game that the first champion of the class needs; searching bots, a number set by the
  owner. My proposal is 50 ms per unforced decision on average on one core [E]; `MonteCarlo(40)` needs about 13 (4.2 s for a game with some 330).
- **Searching bots are compared at equal time.** If the candidate is more than 10% slower, the champion gets more playouts until both take as
  long. If it still loses less, the idea was more than thinking time.
- For training ideas, time counts by itself: slower means fewer steps (3.6).

## 7. Held-out tests

**Decks,** divided once by a program, with checksums in the repository:

| Group | Used for | Who may see results |
|---|---|---|
| **train** | training, tuning, looking for mistakes | agent, everything |
| **select** | main matches | agent, by deck |
| **confirm** | confirmation | agent, by group of decks |
| **report** | end of a season, leaving a rung | verdict and one rounded number |
| **final:** FRA, HOB, MSH | milestones | the owner starts it; one number for each set |

- Positions are divided the same way: open puzzles for work, sealed ones for the report. New ones are made from saved games by a program,
  so there is no shortage.
- **Lists with the same cards aren't new cards** (4, section 3.4). For a claim about unfamiliar cards, whole sets are kept out. Until the finals, sets that nobody
  has used take that role.
- FRA, HOB, and MSH were already looked at in many experiments (4, section 3.4), so they are only partly fresh. **The honest final exam is a set
  released after the bot was frozen.** Nobody can peek at that.
- **A report must give little away.** Each number that comes back can be used for selection. A machine-learning contest has the same problem; one published
  answer is to release a new score only if it is significantly better than the best so far
  ([Blum and Hardt](https://arxiv.org/abs/1502.04585)) [F]. Hence: rounded to whole points, and at most six reports per rung.

### What really prevents peeking

The agent runs under the owner's account, which is also an administrator's. It can read every file that the owner can, and change every
program that judges it. [F, checked with `id`; the repository has no rules that deny reading. Personal settings weren't checked]

| Measure | Prevents | Doesn't prevent |
|---|---|---|
| **Seeds are drawn after the candidate is handed in** | choosing or training for the test games, without any secret | nothing to add; the strongest measure, and free |
| **Rules in Claude Code** that deny reading a folder | its file tools, and commands that it recognizes, from opening the files | a script that opens the file itself ([documentation](https://code.claude.com/docs/en/permissions)) [F] |
| **Its sandbox**, with the folder denied (`sandbox.credentials`) and retries outside switched off (`allowUnsandboxedCommands: false`, [setup](https://code.claude.com/docs/en/sandbox-setup.md)) | the same for scripts | the documentation says itself that it "isn't a security boundary" ([source](https://code.claude.com/docs/en/sandboxing)) [F] |
| **An encrypted file** for *report* and *final*, password only with the owner and *not* in the Mac's keychain | reading, as long as it is closed | reading while it is open; the owner has to be there |
| **A second account ("referee")** that owns program, sealed decks, thresholds, and log | reading and changing, also by scripts. The agent only puts candidates into a mailbox and reads verdicts | tricks inside the candidate's own code, which runs there; an administrator password typed into a terminal that the agent uses |
| Checksums and a log of accesses | nothing | it makes changes **visible** |

**My recommendation.** Now: seeds after handing in, rules plus sandbox, encrypted file. Before the loop runs overnight for the first time:
the second account, about 30 minutes of the owner's time [E].

**Remaining holes.** Code of a candidate runs where the sealed decks are, and could write them down. The referee gives it no network and no place to write, and
passes on only the verdict. But whoever wants to cheat could still find a way. This protects against carelessness and temptation, not against an enemy. And
the cards of FRA, HOB, and MSH are public and in the repository: there, only "never used in training" can be checked, not "never seen".

**What the owner has to do:** create the account, install each new version of the referee after reading the change, start final exams, and
once a season repeat one promotion with other seeds.

## 8. Failure modes

**A guard that has never caught anything is a hope.** Each one is tested by planting the fault ("sabotage"). The planted bots stay in
the repository, and the referee must reject all of them, each time it is changed.

| # | Failure | Guard | The guard's own test |
|---|---|---|---|
| 1 | **Hidden cards leak** | exchange hidden cards, same view: same decision. Exists [F]; extend it to real decks and real play | a bot that looks at the opponent's hand |
| 2 | **Random numbers are copied.** A copy of the game knows future draws. Elsewhere this looked like +23.6 points, and was −0.65 when repaired (2, section 7) [F] | same view, other library order and random numbers: same decision. Bots get only what `sample` returns, never `copy()` | a search that uses `copy()` |
| 3 | **The decklist is known.** `sample` gives the exact unseen cards and the sideboard, and today's test can't see that (4, section 6) [F] | the same position with *other* unseen cards of the opponent: same decision, unless the rung allows knowing the list. `Position` can set up both, at the beginning of a step (1, section 2.4) | today's `Heuristic` with `sample`: **the test has to flag it** |
| 4 | **Engine bugs are exploited** | for each card, games won when it was drawn against its normal value; the ten strangest are replayed and compared with the rules text. Also: games of unusual length, repeated actions | a card whose definition was falsified: 1 mana for 9 damage |
| 5 | **Fits one deck or opponent** | guards for each, other decks for confirmation, sealed report | a bot with a special rule for one deck of *select* |
| 6 | **Wins by thinking longer** | section 6 | the champion with twice the playouts, called an "idea": must come out as too slow, or as equal at equal time |
| 7 | **Win rate hides bad play** | blunders per 100 games: misses a sure win on the board; uses removal on its own creature or burn on itself; does nothing with a useful play available. Some of these can be right, so only the *comparison* counts, and the agent reads 20 examples after each promotion | a bot that makes one of these errors in one of 20 cases |
| 8 | **The yardstick blunders.** One project's rule bot had burned its own face 21 times in 100 games; repaired, it rose from 18 to 62% against the same network (2, section 5.2) [F] | the same count for all opponents. A repaired one joins as a *new* member, the old one stays | – |
| 9 | **The judge is wrong** | 2d | the rules-of-thumb judge of B 24.3: must fail |
| 10 | **Winner's curse** | second match, fixed length | 200 copies of the champion as candidates: expect none promoted |
| 11 | **Luck of a training run** | 3.6 | today's recipe handed in as an "idea" |
| 12 | **A match isn't logged.** The unlogged 51.7% (4, section 2) | only the referee can play on *select*, and it writes the line *before* playing. An unfinished line counts as a rejection | stop it in the middle |
| 13 | **The champion changes unnoticed,** since shared code, engine, or cards changed | champions keep their own program; 20 stored games must end in the same state | change one card |
| 14 | **Broken games help the loser** | count as lost (section 5) | a bot that never finishes when behind |
| 15 | **Trains on the wrong thing:** old weights, copied games | the checks of B 18.2 before each long run, and no game twice in a batch | feed old weights |
| 16 | **Puzzles become the goal** | they never promote; new ones each season | – |
| 17 | **The agent talks itself into it:** an exception for a promising candidate, a new threshold | verdicts come only from the referee | the agent has no command for it |

Rows 8 and 16 have no sabotage test; they rely on reading. A **sudden large gain** (over 5 points for a small change) counts as a leak until shown
otherwise: the referee then repeats rows 1 to 4 on 10 times as many positions before stage 5.

## 9. Memory

```
loop/STATE.md            one page, written by a program: champion, rung, season, open experiment, budget, alarms
loop/log.jsonl           one line for each experiment, only ever added to; written by the referee
loop/weaknesses.jsonl    section 2
loop/failed.md           failed ideas
loop/champions/N/        network or settings, program, commit, checksums, measured.json, 20 stored games
loop/pool.json           members and version
```

One line of the log (shown on several):

```json
{"id":"E031","time":"2027-01-14T21:07","rung":"open cards","season":2,"main_match":17,"class":"network",
 "kind":"repair","weakness":"W12","change":"attack options get the number of possible tricks as an input","commit":"…","checksum":"…",
 "predicted":{"gain":2.0,"range":[0.5,3.5],"chance":0.3,"weakness_loss":[2.1,1.0]},"refuted_if":"no gain, or W12 stays above 1.8",
 "versions":{"engine":"…","cards":"…","pool":7,"referee":"…"},"training_runs":{"with":9,"without":6,"spread":1.1},
 "small":{"pairs":100,"score":0.52},"main":{"seed":812…,"pairs":4750,"score":0.5103,"L":3.59},
 "confirm":{"seed":…,"pairs":7400,"score":0.5095,"error":0.0031},"guards":{"heuristic":[0.8,0.8],"…":[]},
 "blunders":[3.1,2.9],"hours":6.4,"verdict":"PROMOTED","learned":"…","next":"…"}
```

**`failed.md`:** idea; experiment; result with interval; *failed or not decided*; why (known or guessed); **"try again if ..."** with a testable
condition ("if training takes 10 times as many games"). Without that condition, ideas are either repeated forever or buried although only the time was
wrong. Before a new hypothesis, the agent searches this file and says which entries are related.

**A new session reads,** in this order: `STATE.md`; the last 10 lines of the log; open weaknesses; `failed.md`; and only then the documents that
the current experiment needs. Together under 5,000 words. Then it runs `loop state --check`: checksums, 20 stored games, and whether an experiment
was interrupted. An interrupted *training* may be repeated from the start. An interrupted *match* is continued with its logged seed.

**Champions are never deleted.** A network of one or two million numbers is a few megabytes. A copy goes elsewhere after each promotion (B 18.2).

## 10. Budget, cost, and what to do when it stalls

### What one experiment costs on the Air

Assumptions [E]: the Air has half the speed of this computer, 16 hours a day belong to the loop, one thing runs at a time. Games per second on all cores:
rule bots 27 (like the library) to 175 (like `Heuristic`); networks 75; `MonteCarlo(40)` 1.0 against itself and 1.6 against a fast bot. **The speed for networks
comes from B and wasn't measured on this computer** (1, section 3.1). A training run is 30 minutes, for the 15 minutes in B.

| | Rule bot | Training idea for a network | Searching bot |
|---|---|---|---|
| Tests, puzzles, small match | 6 min | 6 min | 11 min |
| Training | – | 4.7 runs, 2.35 h; games between the runs 13 min | – |
| Main match of a useless candidate | 2,150 pairs, 0.5 to 3 min | – | 415 pairs, 14 min |
| **Rejected, total** | **6 to 9 min** | **about 2.6 h** | **about 25 min** |
| Good candidate: main match and confirmation | 7,160 pairs, up to 9 min | 12,300 pairs, 6 min | 1,414 pairs, 47 min |
| Guards | about 40 min, of which `MonteCarlo` 23 | about 33 min | four opponents, 91 min |
| **Promoted, total** | **about 1 h** | 9 to 10 runs with part B (5 h), training the champion further (0.5 h), matches (0.9 h): **about 6.5 h** | **about 2.5 h** |
| **Honest experiments in 16 hours** | computing allows 100; **limit 20** | **about 6** | about 20 rejected and 3 promoted |

- A network that changes *without* new training (another way to choose a move, averaged weights) costs as little as a rule bot.
- On this computer everything takes half as long.
- **A searching bot with 400 playouts** costs ten times as much: 2.5 hours for a rejection, a day for a promotion. So search ideas are chosen at 40 playouts,
  and only promoted ones are confirmed at full strength. An advantage at 40 may vanish at 400; the confirmation shows it.
- For searching bots, a gain of 1 point costs 7,140 games for a useless candidate (2 hours) and 24,600 for a good one (almost 7 hours). That is why D is 3 there.
- The agent itself is no bottleneck: writing a small change is a matter of minutes, against hours of computing. **That is the reason for the limit of 20 a day.**
  Where tests cost nothing, guessing replaces thinking, and the season's 100 matches would be gone in a day.

### Limits

| For | Limit |
|---|---|
| one run | 60 minutes, as `runs.py` has it [F]; more needs the owner |
| one experiment | 7 hours of computing on the Air |
| one idea | two attempts, and the second only if the first had a proven error; 10 hours in all |
| one day | 16 hours, 20 experiments. At least a tenth of the time goes to checking: repeating a promotion, sabotage tests |
| one season | 100 main matches |
| one rung | six reports; a quarter of the time planned for it without any promotion: tell the owner |

### When it stalls

**Stalled** means 20 experiments or 5 days of computing without promotion, whichever comes first. Then, in this order:

1. **Is it the measurement?** Repeat the judge's four checks and the sabotage tests. Count the undecided ones: with five or more,
   there are small gains, and bundling or more games helps. (1 experiment)
2. **Is it the computing?** One training run four times as long. If strength still rises, ideas aren't the bottleneck, and the owner decides about more computing.
   Needs the owner's yes for the length.
3. **Is it the approach?** Look for mistakes with a *different* judge, then test the strongest alternative of the architecture section, with its own budget of 5 days.
4. **Is the rung finished?** If its measured condition is met, propose moving up. If not, and steps 1 to 3 brought nothing, the rung was too hard or too
   easy. Propose a neighboring one.
5. **Ask the owner,** with one page: what was tried, the best number, two proposals with their costs. The loop stops meanwhile. It doesn't go on in
   order to look busy.

**Stop at once** if a leak test fails, a champion doesn't reproduce its stored games, a sabotage bot is accepted, or the disk or memory gets short.

## 11. What the agent may do alone

| Alone | Only with the owner's yes | Never |
|---|---|---|
| bot code, inputs, network, training, settings | referee, thresholds, seeds, statistics | open sealed decks or positions |
| hypotheses, weaknesses, `failed.md` | division of decks, puzzles that judge | change or delete lines of the log |
| past champions in the pool, by the rule | fixed opponents, outside programs | delete champions, `data/`, `runs/` |
| runs up to 60 minutes | longer runs, rented computers, money | train on FRA, HOB, MSH |
| repairs of plain errors in the bot, with a test | engine and cards (they change every result) | play people or on public platforms |
| proposing any change of the middle column, with a reason | moving to another rung | promote by its own decision |

**How it is enforced.** With the second account, by the operating system: only the referee's lines in the log count, and the agent's
account can't write there. A changed copy in the repository has no effect until the owner installs it. Without it, only visibly: checksum
of the referee in each line, a check that forbidden files are unchanged, and the owner's review before merging. *The owner should merge in the
browser:* an agent that is logged in to GitHub as the owner could approve its own changes.

## 12. What is weakest, and the cheapest experiment for it

| Weak point | Settled by | Cost on the Air |
|---|---|---|
| **How much equal training runs differ is unknown.** With 2 points, the rule for ideas is nearly blind to gains under 3 | six equal runs, all matches between them. They are the standing runs anyway | 3 to 3.5 h |
| The spread of pairs comes from published intervals, for networks that no longer exist here | the first 1,000 pairs of each kind | minutes |
| How much an idea's effect varies between decks | `by_deck` of the first three ideas | nothing extra |
| Whether the judge finds real weaknesses | patch and real games for the first five groups | half a day |
| Speed of the Air | the speed test, cold and after 30 minutes of load | 1 h |
| Alarm limits for exploiter (60%) and sudden gains (5 points) are guesses | the first two seasons | – |

**Objections I considered.** *"Too strict, so progress will be slow."* Gains of 2 points pass almost always, and early on such gains exist. A false
champion costs more: everything after it is measured against it. *"Bayesian methods or a control of the false discovery rate are more elegant."* They are, but two
independent matches can be explained in a sentence and need no assumption about how many ideas are good.

**The simulations** (`sim.py`, `runs.py`, `recipe2.py`) are in a temporary folder outside the repository. 3.2, 3.6, and section 4 define the
tests completely. They should be rebuilt as tests of the referee, whose own numbers must then agree with the tables here.
