# Outline: a Magic bot that improves itself

29 December 2026. A plan only. **[F]** fact: measured, read in code or a source, or arithmetic. **[E]** estimate. **[G]** guess.
Reasons, details, and sources are in ten notes in [`bot_outline/`](bot_outline/README.md); "note 7" is `7-…`. Times are for the MacBook Air, taken as twice those of the M2 Max used now [E]. "±" is a 95% interval, a **point** is one
percentage point of games won.

## 1. Summary

**The approach.** One small neural network learns by playing against itself. Around it sits a short search for decisions where the network is
unsure: it deals the hidden cards at random several times, plays each imagined game on for a while, and compares. We build the search first,
with hand-written parts where the network goes later. It needs no training, and also gives us a cheating bot that
prices hidden information and a finder of mistakes.

**The first rung.** Two decks of plain creatures, one with six Giant Growth, one with six Rebuke. Both players know both lists, not the hands. So hidden information shrinks to one question: *do they have the trick?* A first test says that it matters
here: a simple search that was told the opponent's hand won 57.0% ±2.8 against the same search without that knowledge. Without tricks in the decks it was 49.3% ±2.8 [F; a prototype, one set of seeds].

**The biggest risk: believing progress that isn't there.** In a [Hearthstone Battlegrounds bot](https://arxiv.org/html/2610.33845), search seemed to
gain 23.6 points, because copied games also carried the coming random numbers. Repaired, it gained nothing [F]. Our own
ideas were judged by one training run each, and nobody knows how far equal runs differ [F]. So the
measuring tools come first, and a program decides about progress, not the agent.

**The second risk: self-play may not get there.** Our best network won 48.5% ±1.6 against `Heuristic`, after 14 million decisions [F]. The plan counts on 290 million
in one night on the Air [E], far more than similar projects report. Experiments 1 and 5 test both.

**How strong?** [E, people: G]

| Against | Today [F] | One month | Six months |
|---|---|---|---|
| `Heuristic`, fixed decks | 71.9% ±3.2 (prototype search) | 70 to 80% | 75 to 85% |
| `Heuristic`, many draft decks | 63.0% ±3.9 (`MonteCarlo(40)`) | 60 to 70% | 70 to 80% |
| People | not tested | beats beginners | an average drafter, with creature decks |

So the first month buys tools and certainty, hardly strength. Control, combo, and unknown decks stay weak. Luck keeps even a perfect player far below 100%. We found no Magic bot tested against strong people.

**Corrections to the brief** [F, note 1]. Most claims hold. But `sample` gives away the exact unseen cards, sideboard included, and can build impossible worlds (a foretold card
became an Island in 289 of 300). `compare` pairs decks, not bots; `mtg-bot play` pairs bots.

## 2. The hard part: hidden information

### Where to start

With open cards, choosing a play is only a matter of looking ahead. Hidden cards add three questions:

1. **What could they have?** Deal the unseen cards at random many times. Each deal is a **world**.
2. **What do they probably have?** Some worlds fit their behavior better. Those probabilities are a **belief**.
3. **What do I do, without knowing which world is real?** I need *one* play for all worlds that look alike to me.

The third is the hard one; better guesses don't answer it.

### What is hidden

| Hidden | How much it matters | When |
|---|---|---|
| **Library order** | much luck, but nobody can know it. Dealing at random is right | always; never needs a model |
| **Their hand** | most: is this attack or spell safe? | rung 1 |
| **Their intentions:** why attack, why leave mana open? | the best evidence about the hand | rung 1, more on 2 |
| **Their decklist** | which hands are possible at all | postponed to rung 4 |

### The flaw of `sample`

It shuffles the opponent's *real* unseen cards and calls all hands equally likely.

- **Knowing the list is fine** where the test says that lists are known. Against an unknown deck it is cheating.
- **Equal hands are fine** only until the opponent has had a chance to act on them. Say they keep one card, played no land, and left four
  lands untapped. Unseen are 12 lands, 12 creatures, 6 instants. Counting says 20% for an instant. If they would have
  played a land 95% of the time and a creature 90%, then 0.6 lands, 1.2 creatures, and 6 instants are left to explain it: **77%** [F, arithmetic on assumed habits].

Replacements, from cheap to expensive: weigh hands by such habits, or by asking a model of the player "would you have done
this with that hand?"; draw fitting lists from a pool; a network that proposes hands. Habits need a
**record of public events**, which the engine doesn't give today. Drawing other lists needs a change of the engine.

### Why searching sampled worlds misleads

**The position** (solved on the engine [F]). Your turn.

| | You | Opponent |
|---|---|---|
| Life | 4 | 5 |
| Battlefield | 1 Swamp, 5 Mountains, untapped | 6 untapped Islands, Air Elemental (4/4, flying) |
| Hand | Duress, Cabal Therapy, Lava Axe | 1 unknown card |

- **Lava Axe** (five mana) deals 5 damage: exactly lethal.
- **Duress** (one mana): they reveal their hand, you *choose* a card from it that is neither creature nor land, and they discard it.
- **Cabal Therapy** (one mana): you *name* a card, then they reveal their hand and discard all cards with that name.

Next turn Air Elemental kills you. Your mana pays for Lava Axe and *one* of the others. Ten cards are unseen, all of a kind that one keeps for the other's turn, so equally likely: 2 Cancel, 2 Negate, and 1 Draining
Whelk can counter Lava Axe; 3 Essence Scatter and 2 Unsummon can't. Whelk is a creature, so Duress can't take it.

| Play | Really wins | A search that sees each world's cards believes |
|---|---|---|
| Lava Axe at once | 50% | 50% |
| **Duress, then Lava Axe** | **90%:** all but Whelk | 90% |
| Cabal Therapy, then Lava Axe | **70%:** name Cancel, and 5 + 2 of 10 are fine | **100%** |

The search picks Cabal Therapy and throws away 20 points. With Duress you choose *after* seeing the hand, with Therapy *before*. The search forgets that difference: in the Cancel world it names Cancel, in the
Whelk world Whelk. You must choose *one* name for all worlds. This is **strategy fusion**, and more worlds don't cure it. A card that only *shows* their hand looks worthless
to such a search, since it believes it knows already. And it never bluffs, since in its worlds the opponent sees its hand.

**The cheap repair:** let each world be played on by a **fair player**, who sees only its own hand. With `Heuristic` in that role, the search
chose Duress, though it promised 100% instead of 90%: the player inside wasted its Whelk [F]. A search is only as good as that player.

**Our `MonteCarlo` fails earlier.** Nobody in its imagined games counters a spell or uses a trick in combat. It cast Lava Axe in 100 of 100 trials even against nothing but Cancels [F].

### Bluffing needs something else

They have a 2/2, one Forest open, and one card: Giant Growth in 30% of cases. You have a 3/3. Suppose they win 40% if they stay home, 60% unblocked, 100% if you block
into the trick, 0% if you block a bluff.

- They never bluff: you never block, and they win 46%.
- They always attack: you always block, and they win 30%.
- Best is a **mix**: attack with the trick, and in 29% of the other cases. Then blocking or not is equally good for you, and they win 50% [F, arithmetic on assumed numbers].

A search that always takes the best option can't mix. A network can: it gives probabilities, and we draw from them. **Puzzles**, tiny games solved exactly, test whether its mix is good.

### The options

*Policy:* a rule that gives each option a probability. *Value:* the chance of winning from here. *Playout:* playing an imagined game onward quickly.

| Option | Solves | Ignores | Cost here | For one person with a laptop? |
|---|---|---|---|---|
| **Determinized search:** sampled worlds, solved with open cards | what they could have | later ignorance, bluffs, evidence | no training | only for comparison |
| **The same with a fair player inside** | most later ignorance | own bluffs | 1.6 hours for 1,000 games, both sides searching | **yes, first** |
| **Information-set MCTS** (Monte Carlo tree search): one tree of moves for all worlds that look alike | one play for all worlds | they seem to know our hand; many actions | 68 hours for 1,000 games | no |
| **Belief model** | what they probably have | decides nothing alone | a million games, 5 to 10 hours | **yes, late** |
| **Policy and value networks by self-play** | all in principle, bluffs too | whatever its opponents never punish | 1 to 2 days per billion decisions | **yes, small decks first** |
| **Regret minimization,** poker's method: replay, and choose more often what would have been better | everything, exact mixes included | size | seconds for tiny games; impossible for Magic | **for puzzles only** |
| **All-seeing teacher,** copied | slow learning | waiting, finding out, playing around | cheap | no |
| **All-seeing critic:** only grades moves in training | luck in the lessons | nothing in play | 1.3 to 2 times the learning time | only if seeing everything explains 3 points more of recorded results; elsewhere it didn't [F] |

### The cheating bot

One search, three levels of knowledge, always with fair players inside. ***List*** is the fair bot and knows the opponent's list. ***Hand*** also knows their hand; its lead is the price of the hand.
***All*** also knows both libraries; its further lead is luck of the draw, which no fair bot can earn.

- **First an entrance exam:** ten positions in which knowing the hand changes the right play. *Hand* must solve nine, or the gap looks small
  only because the bot can't use what it knows. Today's `MonteCarlo` would fail.
- **Then matches,** 500 pairs each (±2.6 points). If the interval contains 2 or 5, 1,000 fresh pairs (±1.9) decide.

*Hand* ahead by **5 points or more:** habits, then learned beliefs. **2 to 5:** habits only, which cost under 1% of the time. **Under 2:** leave guessing alone, improve the player and its judgment.

**The gap is no ceiling.** Bluffing isn't in it, and part of it no fair bot can get. So it only decides whether to work on *guessing*. Two Magic projects measured 1 to 5 points [F].

## 3. The ladder

| Rung | Decks | Teaches | Leaves out | To move up |
|---|---|---|---|---|
| **1. Tricks** | green, 6 Giant Growth; white, 6 Rebuke | combat, racing, respecting and holding a trick, bluffing | counterspells, burn, card texts, colors | the five conditions below |
| **2. Answers** | five one-colored decks: rung 1's two; blue with counterspells; black and red with removal | what to answer, and when | card texts, two colors | the same, and over 50% on average with each deck |
| **3. Real cards** | the 3 draft decks here, then 12 of one set; lists known | texts, mana of two colors | guessing the deck | the same, but 65% against scripts |
| **4. Unknown list** | 200 lists of that set as a known pool | which deck is it? | new cards | at most 3 points lost by not being told the list |
| **5. New cards** | 14 sets to learn from, others held back | cards never seen | strange decks | at most 5 points worse in held-back sets |
| **6. Strange decks** | control and combo; a branch, open after 3 | long plans, other ways to win | sideboards | at most 5 points behind a specialist |

**The five conditions,** all with one frozen bot and fresh seeds. "At least" means the lower end of the 95% interval.

1. **Against each opponent, not on average:** at least 55% against a frozen copy of the hand-made search, 70% against `Heuristic` and
   each script. The scripts never use tricks, always keep mana for one, bluff with open mana, always attack, or never attack first.
2. **An exploiter,** a bot built only to beat this one: the lower end of its interval isn't above 60%.
3. **It uses hidden information:** it beats versions that can't see the opponent's untapped mana and hand size. For networks, three of them, trained just as long.
4. **Puzzles:** at most 3 points of winning chance lost on average.
5. **The cheating gap** is measured and written down, whatever it is.

The numbers in 1 are fixed after a day of baselines. If one condition is still missed after three
ideas or two weeks, the owner decides. We guess that exploiters will win 60 to 75% even after six months [G]; if only that is missing, we advise moving on.

**Changes to the brief's example**

- **Goldfishing** is only a check that learning works: it teaches never to block.
- **Open cards** are the cheating bot, on every rung.
- **Hidden hands and tricks come together.** Creature decks without
  tricks stay as *comparison decks*: what fails on rung 1 but works there has to do with tricks.
- **Real cards come before unknown lists,** so each failure has one cause.

**Why not start simpler?** The same search gained as much over `Heuristic` with tricks (71.9% ±3.2) as without (70.4% ±3.2) [F],
so nothing is lost, and only here can hidden information be measured. **Weak point:** two decks may reward a rule that is right only there. Exchanging
the tricks, without tuning, shows it early.

**The sets FRA, HOB, and MSH,** used in most earlier experiments [F], stay shut until rung 5 is passed, and are opened once.

## 4. Architecture

```
 what I may see --> NETWORK --> a chance for each option --> over 99% sure? --> play it
                       |                                        | no
                       +--> chance of winning                   v
 WORLD SOURCE --> 8 weighted worlds --> SEARCH: 6 options in the same worlds, a fair PLAYER
                                        for both sides, a JUDGE at the end
                                                                v
                       draw from the network's chances; overrule only for a gain
                       of one standard error and one point
```

The network is fast and can bluff, but errs in rare positions. The search is slow and can't bluff, but it calculates. *Example:* a Bear attacks, we hold Rebuke. The network says 60% wait, 40% Rebuke. The search finds waiting 0.5 points better: not clear, so we draw, 60 to 40.

**Exchanging world source, player, and judge** gives every bot we need:

| Bot | Player inside | Judge | Work [G] |
|---|---|---|---|
| 1. Search by hand | repaired `Heuristic`, and two others | hand-written score | 1 week |
| 2. Learned judge | the same | boosted trees (many small decision trees, added up) trained on who won | 3 days |
| 3. Network alone | none | none | 2 weeks, mostly nights |
| **4. Network and search** | the network | its value | 1 week |
| 5. Better worlds | the network | its value | from month 2 |

**Why search first?** The other tools depend on it. It gets two weeks at most, since our
player and judge inside are weak.

**Four rules that came out of the 100 problems:**

1. **The search must not destroy bluffs.** Always picking the best option turns 29% into 0 or 100%. Hence the last lines
   of the picture, and bot 4 must not be worse than bot 3 on the puzzles.
2. **The player inside must know tricks.** `Heuristic` casts creatures before combat, uses Rebuke at the first chance, never plans a double block, and
   ignores open mana when attacking and blocking [F, from the code]. Experiment 2 tests repairs of the first three. For the fourth, each world gets one of
   three players: `Heuristic`, one that keeps mana for tricks, one that respects open mana. Even so, bots 1 and 2 probably can't meet rung 1's conditions.
3. **Eight worlds miss rare tricks.** At a chance of 18%, all eight lack it in 20% of cases [F]. So half of the worlds get a trick, weighed by the real chances.
4. **Imagined games stop after the other player's next combat,** not after a fixed 16 decisions, on which the costs below still rest.

**Methods for each decision**

| Decision | Simplest version | Later |
|---|---|---|
| Mulligan | keep 2 to 5 lands | boosted trees |
| Land; paying | rule; the engine's choice | network; "pay by hand" as an extra option |
| Casting, targets, modes, X | search over every castable spell | network, search if unsure |
| Attacks, blocks | search over up to 10 complete attacks, all blocks up to 32 | network creature by creature, search if unsure |
| Holding up a response | "pass" is always a candidate | network |

**The brief's four questions**

- *Many objects, unseen cards.* Each object becomes 64 numbers by the same small network, and these are added up by zone. A card is read from its rules definition,
  plus a learned correction that is left out at random in training. What the engine works out (who dies, what mana is left) is an input for any card. To be repaired before rung 5:
  "deal 3, draw 1" and "deal 1, draw 3" look alike [F].
- *Huge action sets.* Answers are built in small steps (`next_picks`), and each legal step gets a score. The search compares only a few complete answers.
- *Cheap guides expensive.* The network picks the candidates, says when to search, and replaces the end of a playout. To catch what it is wrongly sure of,
  a random 2% of the skipped decisions is searched after the game.
- *Simplest version:* two decks, the existing network, self-play, no search. Anything more must win at equal *time*, in three runs each.

**Size and speed.** About 0.65 million weights. A night of 10 hours gives about 1.5 million games [E]. If bot 4 plays a bot that doesn't search, a game takes 10 seconds
of one core, and 1,000 pairs 50 minutes [E]. Renting is justified only if a week-long run still improves at its end.

**Search doesn't teach the network.** That recipe (AlphaZero: the network learns to copy the search) failed in both Magic projects that tried it [F].

**Keep** the engine, `next_picks`, the network's form, self-play code, and `mtg-bot play`; `Random` as a test; `Heuristic` as baseline and first helper; the earlier collection of learned rules (52.7% ±1.0 against `Heuristic`), frozen as an opponent.
**Replace** `sample` by a world source, and `MonteCarlo`'s candidates: it never searches where `Heuristic` passes. **Throw away** `MonteCarlo`'s player inside, which never uses a trick in combat, and its score.

**The interface** is fast enough: copying a game takes 2 µs [F]. Missing are the record of public events, a view without
hidden cards (today only a test holds the network back), the known list as an input, and positions with attackers declared.

**The strongest alternative:** no policy network. Rules propose, search decides, learning supplies only the judge. It copes with new cards at once,
and Forge's version nearly matches a much-trained network [F, note 2]. But it never bluffs, and someone must write rules for each kind of deck. **We switch if**

- after ten nights of self-play in all, bot 4 isn't at least 3 points better than bot 2 at equal time;
- or equal training runs end more than 5 points apart;
- or the whole learning loop makes under 1,000 decisions a second.

**Prior work: what transfers, what doesn't**

- [manabot](https://github.com/manabot-community/manabot), Magic: self-play for $7.76. *Yes:* winning as the only reward is enough; added search helps. *No:* few cards; rented graphics card.
- [MagicLP](https://github.com/JamesYouL2/MagicLP), Magic draft decks. *Yes:* network of our form; first settings for the search. *No:* weights and scores: trained on our exam sets.
- [ByteRL](https://arxiv.org/abs/2303.05197), Hearthstone. *Yes:* strong without search; but [exploiters](https://arxiv.org/abs/2404.16689) found big holes in its version for another card game. *No:* thousands of cores; no plays on the other's turn.
- [Ataraxos](https://arxiv.org/abs/2511.07312), Stratego: 15 wins, 1 loss, 4 draws against a top player. *Yes:* self-play, guesses, short search. *No:* 3,000 hours of a data-center card, over six years on the Air [E].
- [Pluribus](https://noambrown.github.io/papers/19-Science-Superhuman.pdf), poker. *Yes:* mixing; exact answers for small games. *No:* needs few possible hands: 1,326 in poker.
- [GIB](https://arxiv.org/abs/1106.0669), bridge. *Yes:* sampled worlds can reach expert card play. *No:* bridge shows its cards quickly.

## 5. The improvement loop

**The agent proposes, a fixed program decides.** This **referee** draws random seeds only after a candidate is handed in, applies fixed limits, and logs every attempt.
A **pair** is two games with the same decks and luck, with the bots exchanged.

1. **Measure** the champion against each opponent.
2. **Find mistakes.** At decisions from won *and* lost games (lost ones alone confuse bad luck with bad play), play on many times from each answer. Group costly ones, and confirm each group on fresh decisions.
   First check the judge: one promised +6.4 points for attacks that really cost 1.2 [F].
3. **Choose** by points to gain per hour. Write down the predicted gain and what would refute it. One in four must be a larger, new idea.
4. **Change one thing,** behind a switch. Switched off, the bot must play exactly as before.
5. **Test** in stages, 6. **promote or reject,** 7. **log** result against prediction, and what it says about the cause.

**The rule for promotion**

- **Checks:** all tests pass, no leak (information that the bot may not have), time within the limit
- **Puzzles:** average winning chance lost grows by at most 1 point
- **Small match, 100 pairs:** at least 45%, no crash
- **Main match, up to 15,000 pairs:** a sequential test accepts "1 point better" over "no better"
- **Confirmation, 7,400 fresh pairs:** over 1.96 standard errors above 50%
- **Guards:** against each opponent and with each group of decks, surely at most 3 points worse than the champion

Slow searching bots are tested for 3 points, with up to 1,650 and then 850 pairs. The confirmation uses other decks where the rung has many; on rungs 1 and 2 only the seeds are new.

**Statistics.** Stopping at a good moment accepts a useless idea in 16% of cases instead of 2.5% [F, simulated]. The **sequential test** avoids this: after each batch
it asks how much better "1 point better" explains the results than "equal", and stops when the ratio passes a fixed limit. No decision is a rejection. A useless
candidate passes both matches in 0.04% of cases, so 100 of them give one false promotion with 4% chance. One truly 1 point better passes in 82% [F, simulated].

Games needed for an 80% chance of finding a gain (5% error):

| True gain | Independent games | Pairs, similar networks | Pairs, unlike bots |
|---|---|---|---|
| 5 points | 785 | 221 | 385 |
| 2 | 4,906 | 1,378 | 2,404 |
| 1 | 19,622 | 5,512 | 9,615 |

**Two kinds of luck.** Many games tell how good *this network* is, only several training runs whether *the idea* is good. So a training idea gets three runs against six without it, three more
if unclear, then six fresh ones. The champion changes only if one network, trained further with the accepted idea, also passes the rule above. If equal runs differ by 1 point (one standard deviation), this finds a gain of 2 points in 78% of cases; if by 2 points, in only 20% [F, simulated].

**Opponents.** `Heuristic`, the frozen rules, `MonteCarlo(40)`, the five scripts, up to four past champions, later Forge. **Circles:** for every three bots, the referee checks whether A beats B, B beats C, and C beats A by more than chance. After every fifth promotion an **exploiter** attacks the champion: for bots 1 and 2 a search with 8 times the thinking time, from bot 3 on a copy trained only to beat it. The alarm sounds
at 60%.

**Held-out tests.** Decks are split into training, main match, confirmation, and report; some puzzles are sealed for the report too. **Today nothing stops the agent from reading any file,** since it runs under the owner's
account [F]. A real lock is a second account on the Mac that holds the referee and the sealed decks. Second best: an encrypted file whose password only the owner knows.

**Failure modes.** Each guard is itself tested by planting the fault:

- **Hidden cards, list, or random numbers leak:** if what is hidden is exchanged, the decision must stay the same
- **Engine bug exploited:** replay games of cards that win suspiciously often
- **Fits one deck or opponent:** the guards above
- **Wins only by thinking longer:** searching bots are compared at equal time
- **Wins hide bad play:** count plain blunders, also those of the opponents

**Memory.** One log line per experiment; failed ideas, why, and when to retry; every champion. A new session first reads one generated page.

**Budget.** A run: 60 minutes, longer needs the owner. An idea: two attempts, 10 hours. A day of 16 hours holds **about six training ideas that fail**, or two that succeed, or 20 small changes to other bots [E].

**Stalled** means 20 experiments or 5 days without promotion. Then, in order: check judge and statistics; run once four times as long; try the alternative; propose another rung; stop and ask the owner.

**The agent may** change the bot, its training, and its notes. **It needs the owner** for the referee, held-out tests, engine, longer runs, money, and changing rungs. **Never:** open sealed tests, change the log, delete data or champions.

## 6. Milestones

Working times are guesses for one agent [G], computing is for the Air [E].

| | Goal and deliverable | Pass | Computing | Abandon or change if |
|---|---|---|---|---|
| **M0** 1.5 weeks | **Measuring that can be trusted:** referee, planted faults, solvers for tiny games and for one turn, world source, record of public events (decision 7) | all planted faults caught; of 200 copies of `Heuristic` with their own random numbers at most 9 pass the main match, none is promoted | 1.5 h for the copies, 4 h for experiment 1 | learning loop under 1,000 decisions a second: choose the alternative now |
| **M1** 1.5 weeks | **Search by hand and cheating bot** (experiments 2 to 4): bot 1, price of the hand on rung 1 | at least 55% against `MonteCarlo(40)` at equal time; *Hand* solves 9 of 10 | 35 min for 1,000 pairs; one or two nights for the cheater | under 52% after a week: keep it as a tool, go on |
| **M2** 3 days | **Learned judge:** bot 2 | where it overrules `Heuristic`, games played to the end confirm at least half of the promised gain; at least 53% against bot 1 | 10 min of games, 2 h for exam and match | fails twice: leave it out |
| **M3** 2 weeks | **Network alone** (experiment 5): bot 3, trained on rung 1 | at most 3 points behind bot 2; puzzles at most 3 points | up to ten nights, 2.9 billion decisions | three nights without progress: change inputs and opponents, then the alternative |
| **M4** 2 weeks | **Both, and rung 1 passed:** bot 4 | 5 points over bot 3, 3 over bot 2 at equal time; not worse on puzzles; the five conditions | 1 h for each match, half a day for the rung | no gain: repair the network's value if it is inaccurate, otherwise switch to the alternative |
| **M5** to month 3 or 4 | **Rungs 2 and 3**, first session of the loop overnight | the conditions of the rungs | six ideas a day; 30 to 50 min for each test | over 1 game in 200 breaks: repair the engine first |
| **M6** to month 6 | **Rungs 4 and 5**, then the closed exam sets once | 3 points for the list, 5 for new cards; prediction for the exam written down before | some 40 nights, at most 60 | guessing from the pool is no better than "average deck of these colors": use the average |

After one month we are early in M3, so that month's strength rests on bots 1 and 2. Rung 3 by month six is likely, rung 5 is a hope [G]. Rung 6 has no date.

**The largest technical danger is in M4:** a network that plays both sides of an imagined world may see too much, and that looks like progress.

## 7. The first five experiments

They run before the referee is finished, so pairs and limits are fixed here.

### 1. How fast do we learn, and how equal are equal runs?

- **Hypothesis:** at least 8,000 decisions a second, playing and learning together; equal runs differ by about 1 point (standard deviation).
- **Method:** the existing speed test, cold and after 30 minutes of load. Then six equal training runs of 30 minutes on rung 1's decks, all matches between them, 1,000 pairs each.
- **Cost:** 4 hours, hardly any new code. **Needs the owner's yes.**

What the result means:

- **Speed: 8,000 or more:** the plan stands
- **1,000 to 8,000:** M3 takes longer; shorter tests of ideas
- **under 1,000:** the alternative
- **Spread: up to 1 point:** the rule for ideas works as planned
- **1 to 2:** test only ideas that promise 3 points or more
- **over 2:** short runs settle nothing; repeat with 2-hour runs before M3

Six runs give the spread only within a factor of about two [F, arithmetic]. In doubt, the worse row counts.

### 2. Is the player inside wasting its tricks?

- **Hypothesis:** of four small rules added to `Heuristic`, two or more gain at least 2 points: creatures after combat; Rebuke only on larger attackers unless life is low; Rebuke only after blocks; a second blocker if the pair kills the attacker.
- **Method:** each against plain `Heuristic` on rung 1, 650 pairs (±1.4). Whatever gains over 1.4 points is repeated with 1,300 fresh pairs, since one of four may win by luck. It holds if that interval lies above 50%. All that hold are then tested together.
- **Cost:** half a day of writing, minutes of computing.

What the result means:

- **one or more hold:** add them before experiment 4, or the cheater can't use what it knows
- **none:** the code plays better than it looks; so check our list of costly problems

### 3. Where does the search gain its 22 points?

- **Hypothesis:** attacks bring more than half of them, and searching when to cast a trick adds at least 3.
- **Method:** the prototype search on rung 1 against the player from experiment 2: only attacks; only blocks; both; both and casting. 400 pairs each (about ±2.5).
- **Cost:** a day of writing, about 1.5 hours.

What the result means:

- **attacks or blocks bring over two thirds:** bot 1's effort goes there: proposing complete attacks, or listing all blocks
- **neither:** complete attacks first
- **casting adds 3 or more:** "pass or cast" is searched from the start; otherwise not before bot 4
- **under 5 points in all:** the repaired player needs little search; start M3 earlier

### 4. What is the hidden hand worth?

- **Hypothesis:** *Hand* beats *List* by 4 to 8 points with tricks, and by under 2 without. The prototype gave 7.0 and −0.7, but searched only combat, and its player inside wasted tricks.
- **Method:** entrance exam. *List* against itself, with other random numbers: must include 50%. Then *Hand* and *All* against *List*, on rung 1 and on the comparison decks, 500 pairs each, with the second round of section 2.
- **Cost:** three days of writing; 5 × 1.6 = 8 hours, up to 15 with second rounds. **Needs the owner's yes.**

What the result means:

- ***Hand* fails the exam, or loses:** nothing learned about hidden cards: repair the player inside, or the error
- **Any other gap with tricks:** as in section 2. Habits come right after bot 2; under 2 points, we measure again on rung 2
- **over 3 without tricks:** suspect a leak, stop, and search for it
- ***All* far above *Hand*:** draws decide; nothing to earn there

### 5. Can self-play learn to respect a trick?

- **Hypothesis:** after one night, the network wins at least 60% against `Heuristic`, and attacks less often into open mana that could mean Rebuke.
- **Method:** three runs of 10 hours on rung 1: two from a copy of `Heuristic`, one from random weights. Every hour 1,000 pairs against `Heuristic` and the scripts, and ten twins: pairs of positions that differ only in the opponent's untapped lands. Its nights can run while 3 is being written.
- **Cost:** three nights; 290 million decisions each, some 20 times what our best network saw. **Needs the owner's yes.**

What the result means:

- **over 60%, eight twins solved:** M3 as planned
- **over 60%, fewer twins:** it learned to beat careless opponents: more of the scripts in training, then repeat
- **60% or less, still rising:** computing is the limit: longer runs before new ideas
- **60% or less, flat:** wrong inputs or opponents: look for mistakes first

Equal runs over 5 points apart speak for the alternative.

## 8. Open questions, and what only the owner can decide

**Decisions,** with our advice

1. **Approve this outline?**
2. **What is it for?** For an opponent to play against, rung 3 matters most; for research on hidden information, rungs 1 and 2. We assume the second.
3. **Which computer?** The brief says MacBook Air, `BOT.md` an M5; the work now runs on an M2 Max. *Advice:* the M2 Max, which halves the times here.
4. **Runs over 60 minutes:** experiments 1, 4, and 5, and nights in general? *Advice:* yes, up to 10 hours. The computer is slow meanwhile.
5. **The lock:** a second account on the Mac (30 minutes), or the encrypted file? *Advice:* the account, before the loop first runs overnight.
6. **Shut FRA, HOB, and MSH** until rung 5 is passed? *Advice:* yes. They aren't fresh any more, so a set released later should be the real final exam.
7. **Changes to the engine:** record of public events, worlds with other decklists, starting with attackers declared? *Advice:* yes, the first one now.
8. **Thinking time:** *advice:* 150 ms per unforced decision on average, set finally when bot 4 is measured.
9. **Decklists for rung 6:** which source may be used? Not urgent.

**Open questions:** Does the search keep the network's bluffs (M4)? Do lessons from rung 1 carry over (rung 2)? What do the agent's tokens cost?

---

# Appendix: the 100 problems

Not counted in the length. The list itself is Part 2 of [`BOT.md`](BOT.md). Reasons for each row are in notes 9 and 10.

## A. The two lists of ten

### The ten that probably cost the most on rung 1

**Points** are what a bot loses if it handles the problem as `Heuristic` does and everything else well. They overlap, so **don't add them**.
Firm ground is only this [F]: a search for *attacks and blocks alone* won 71.9% against `Heuristic`, 22 points above even; knowing the hand
added 7.0 ±2.8; never casting a trick cost 28.6; always holding mana for one cost 3.8.

| Rank | # | Why | Points |
|---|---|---|---|
| 1 | **50** An attack is as good as the best block against it | most of the 22 points must lie here or in 49, since nothing else was searched | 8 to 14 [E] |
| 2 | **49** Blocks, above all double blocks | `Heuristic` never plans one, and two 3/3 stop a 5/6 | 3 to 6 [E] |
| 3 | **51** Tricks reverse combat (with 1, 5, 6, 16) | 4 to 5 tricks a game, all in combat. Good guesses can earn a part of the 7 points | 3 to 5 [E] |
| 4 | **62** Judging a position | every imagined game ends in a judgment, and ours once promised +6.4 points for attacks that cost 1.2 | 3 to 5 [E] |
| 5 | **24** Use the mana or hold it (with 80) | comes up in most turns with a trick in hand; always and never holding are both wrong | 2 to 4 [E] |
| 6 | **74** The price of playing around a card | caution without counting costs 3.8 points; ignoring Rebuke costs creatures | 2 to 4 [E] |
| 7 | **38** Now, or a better target (with 41, 72) | `Heuristic` gladly spends Rebuke on Savannah Lions, and then faces a Gorger | 1 to 3 [G] |
| 8 | **56** Which trades are good | nearly every combat offers one, and the score uses the same values at any life total | 2 to 3 [E] |
| 9 | **53** Racing | turns the meaning of every attack around; `Heuristic` looks one turn ahead | 2 to 3 [E] |
| 10 | **35** Before or after combat | a creature cast before combat takes the mana for Giant Growth and shows more than it must | 1 to 2 [G] |

**In defense.** Five are combat, because these decks win by combat and the largest gain measured here came from it. Four decide when a trick is cast, and one is the judge. The split between 50 and 49 is a guess until experiment 3.
Unlike note 10, the list has 24, 38, and 35 in place of 80, 72, and 100: 80 and 72 are the same decisions seen from another side. 100 ("which decision lost?") steers all work but loses no game, so it isn't ranked. Nearly on the list:
25 (planning turns ahead), 54 (seeing one's own lethal attack *with* the trick), 95 (mulligans, about 0.4 points [G]). Bluffing (11) costs nothing as long as
no opponent reacts to open mana; against an exploiter it may enter.
**What would refute the order:** experiments 2 and 3 test ranks 1, 3, 5, 7, and 10, though only for weak bots. Notes 9 and 10 name a test of an hour or less for each of the others; rank 6 also needs a small solver.

### The ten that can safely wait

"Safely" means: absent from rungs 1 and 2, *and* adding it later breaks nothing. Of all that fit, these come latest or are easiest to add.

| Rank | # | Until | Why it is safe |
|---|---|---|---|
| 1 | **94** Formats, many players | the owner asks | every test here has two players and 20 life |
| 2 | **98** Sideboarding (with 13) | matches of three games | a program of its own around the finished bot |
| 3 | **86** Extra turns and combats | rung 6 | on no list; the engine plays them correctly |
| 4 | **37** Holding priority | rung 6 | rare outside combos; the option is already offered |
| 5 | **60** Planeswalkers, battles | the first list with one | a rule of thumb exists |
| 6 | **93** Other ways to win | rung 6 | poison and combos don't occur earlier |
| 7 | **82** *Finding* combos | rung 6 | needs a specialist |
| 8 | **42** Order of our own triggers | rung 3 | then trying all orders is enough |
| 9 | **85** Copying, stealing | rung 5 | the engine states what a permanent is *now*, and the bot reads that |
| 10 | **9** Face-down cards | the first set with them | a repair of the world source, not of the design |

**Left out on purpose.** The other half of 82, a guard against pointless repetition, is needed from the first day. 88 to 90 (new cards) also come late, but they decide what the network reads, and changed inputs make old networks useless. 3 and 4 (unknown
list) need a change of the engine that should be ordered early. 23 and 26 (paying, rituals) change how the bot is asked. 97 (play or draw) takes minutes to
test, and drawing first may be right in the slow white mirror.

## B. What is really the same problem

All 100, sorted by the mechanism that handles them. One repair helps a whole row.

| Problem behind it | Rows | One test |
|---|---|---|
| **Combat is one calculation** | 48, 49, 50, 52, 54, 55, 56, 57, 58, 59, 60, 61 | small boards with all answers listed: loss of the bot's answer |
| **Do they have it, and what does fear cost?** | 1, 5, 6, 16, 51, 73, 74 | change the number of copies, find the point where the answer turns |
| **My own secrets** | 10, 11, 12, 32 | tiny games: what does a perfect opponent gain? |
| **Now or later** | 24, 27, 28, 29, 36, 38, 47, 72, 80, 83 | twins in which waiting is right once and wrong once |
| **A turn is one plan** | 19, 34, 35, 37, 39, 40, 41, 42, 43, 44, 45, 46, 77, 81 | list all whole turns on small boards |
| **Plain odds** | 2, 14, 15, 20, 75, 95, 96, 97 | the calculated chance, or many played-out deals |
| **Which cards can be there at all?** | 3, 4, 7, 8, 9, 13, 98 | true list, pool, wrong list |
| **What a thing is worth depends on the rest** | 18, 30, 31, 33, 53, 62 to 71, 76, 86, 87, 91, 92, 93 | stated chances against results, separately by deck, turn, and life |
| **Mana over several turns** | 21, 22, 23, 25, 26 | small cases solved by trying everything |
| **Anything can turn up** | 78, 79, 82, 84, 85, 88, 89, 90, 94 | leave cards out of training |
| **Who or what was to blame?** | 17, 99, 100 | plant the fault |

54 and 55 are one calculation with the sides exchanged; 95 and 96 are one question. The largest row, "what a thing is worth", is a single part: the judge. That is why bot 2 exists.

## C. What the list misses

1. **Acting in an imagined game on knowledge one won't have.** Strategy fusion, the center of section 2, is none of the 100. *Test:* Duress against Cabal Therapy.
2. **The right rate of mixing.** 11 names the bluff, not how often. *Test:* the exact puzzles, asked 200 times.
3. **What kind of player is this?** Every search imagines an opponent with habits, and nobody says which. *Test:* the same bot must beat the script that always waits *and* the one that bluffs.
4. **Rare but decisive positions,** which self-play hardly ever sees. *Remedy:* start some training games there.
5. **Dividing thinking time.** 80 asks which decisions matter, not what thinking costs.
6. **Sticking to a plan** over several decisions, or dropping it for a reason. *Test:* how often does the bot spend mana that it held a moment before?
7. **Counting one's own library.** 14 and 15 assume it; `observe` doesn't say it.
8. **Stalls,** when nobody can attack and somebody must find a plan. In the white mirror 5% of games last over 43 turns [F].
9. **Building the deck.** Outside this project, but every claim about strength should say that decks were given.

## D. The table

**Bots 1 to 5** are those of section 4. **First rung:** where the problem first matters; "beside" means only in the exact puzzles, "outside" on no rung. **Twin** or **pair:** two positions
that differ in one thing, with different right answers; the bot must get both. **Loss:** winning chance given away against the best answer, measured by playing on 512 times. **"Fails today":** `Heuristic`
fails it, as far as its code tells; nothing was run. Limits such as "18 of 20" are first proposals. **Log score:** a penalty for confident wrong probabilities. **Horizon:** how far the search looks. **λ:** how much a move is judged by the final result instead of soon after it.

| # | Problem | Handled by | First rung | Test |
|---|---|---|---|---|
| 1 | Hidden hand, and its size | search over sampled hands; belief model later | 1 | Cheating bot: Hand against List, 500 pairs, after the entrance exam. Pair: they hold no card, or five, with mana open |
| 2 | Order of both libraries | search: dealt at random | 1 | Exchange both orders behind the same view, 1,000 positions: same decision. A planted bot that searches in `copy()` must be caught |
| 3 | Unknown decklist | belief model: lists drawn from a pool | 4 | One bot with the true list, the pool, or a wrong list: pool at most 3 points behind true, wrong clearly last |
| 4 | Their lands show their deck | belief model: the same pool | 4 | 1,000 saved games, only lands seen by turn 3: the true deck's colors get more probability than from "all decks equally common" |
| 5 | Untapped mana | search (fair player inside); learned model (input) | 1 | Ten pairs, their three Plains tapped or untapped: nine right. The bot beats its copy that is blind to open mana, 800 pairs |
| 6 | What they didn't do | belief model: simple habits; until then ignored | 1 | Saved games not used for counting: "do they hold the trick?" gets a better log score than from counting cards |
| 7 | Known cards in hidden places | rules of thumb: the engine tracks them | 2 | Gravedigger returned Zombie Goliath: all 1,000 sampled hands contain it. Once it is cast, that copy is in none |
| 8 | Scry, surveil, searching | search for our own; their knowledge is ignored | 3 | After we leave a card on top, every world has it there. Pair: useful or useless card seen, keep or bottom |
| 9 | Face-down cards | belief model, crude: only cards that could be there | 5 | They foretell a card: all 1,000 worlds show a card with foretell. Fails today (Island in 289 of 300) |
| 10 | Our plays leak information | ignored; the network may learn some of it | 4 | Same bot against an opponent told our list, and one that must guess: under 1 point of difference, stay with "ignored" |
| 11 | Bluffing | learned model (its randomness); ignored by bots 1 and 2 | beside | "Small creature attacks a bigger one, one Forest open": a perfect opponent gains at most 3 points against the bot's mix |
| 12 | Their beliefs about our hand | learned model by self-play; ignored by search | 1 | Our bot against List and against Hand: the difference is what our secrets are worth. It has to grow with training |
| 13 | Changed decks after sideboarding | ignored | none yet | Once there are matches of three games: tell the bot the new list, or only the old one, 500 matches each |
| 14 | Drawing outs | search; learned model (exact odds as inputs) | 1 | Only Giant Growth wins the race: with 2 or 10 left among 20 cards, the predicted chance is within 5 points of the calculated one |
| 15 | Chance of the next land | rules of thumb (2 to 5 lands), then boosted trees | 1 | Hands with 1 to 6 lands, 20,000 games each for keeping and not: the bot agrees wherever they differ by 3 points |
| 16 | Chance that they hold an answer | belief model: counting, then habits | 1 | 2,000 saved decisions: where the bot says 20 to 40%, the trick is there in 20 to 40%. Better log score than counting |
| 17 | Luck hides right and wrong | learned judge; the loop's statistics | 1 | Judge on unseen games: each tenth of its predictions is right within 3 points. 200 copies with their own random numbers: none promoted |
| 18 | Risk when behind, safety when ahead | search and judge: they count wins, not material | 1 | Pair: an all-out attack loses only to Rebuke. Attack if we die next turn anyway, stay home if we win slowly |
| 19 | When to draw, scry, shuffle | search | 2 | Five Islands, no land in hand, Divination and Coral Merfolk: Divination first, in at least 95% of 100 libraries |
| 20 | Coins, dice, cascade | search: new luck in each world | 3 | Goblin Bangchuckers: 1,000 imagined flips give 45 to 55% heads. Other random numbers in the real game: same decision |
| 21 | Which land to play | rules of thumb, then learned model | 3 | Two different lands, a two-drop, a three-drop: only one order casts both on time. 50 such hands, answers by trying all orders |
| 22 | When to play tapped lands | rules of thumb, then learned model | 3 | Pair: Dimir Guildgate and Island in hand, with nothing to cast this turn, or with a spell that needs the Island |
| 23 | Which lands to tap | rules of thumb: the engine's payment | 3 | Two Plains and a Forest, Glory Seeker and Giant Growth: Seeker is paid with both Plains. The engine's advice doesn't look at the hand |
| 24 | Use all mana or hold some back | search ("pass" is a candidate), then learned model | 1 | Four Plains, Rebuke and Assault Griffin in hand: 50 boards on which one choice is clearly better; 80% right |
| 25 | Planning several turns | search inside its horizon; judge beyond; no plan is kept | 1 | Goldfishing with known draws: all sequences for turns 2 to 6 are tried. The bot spends at least 95% of the best total of mana |
| 26 | One-shot mana | Treasure: the engine's payment; rituals: ignored | 3 | One Swamp, Dark Ritual, Warpath Ghoul: Ghoul on turn 1. Fails today; needs "make mana now" as an option |
| 27 | Size of X | search over a few values | 3 | Blaze, five Mountains, they have 4 life: X = 4 now. Pair: 5 life and a sixth land in hand: play the land first, X = 5 |
| 28 | Kicker now, or cheap now | search | 3 | Burst Lightning, five Mountains: with kicker on Air Elemental, without on Runeclaw Bear if a four-drop is in hand too |
| 29 | Alternative costs | search: each way is a candidate | 3 | Mulldrifter with three Islands: evoke now if nothing else can be cast and lands are missing; wait if two more are in hand |
| 30 | Life as a resource | search and judge | 3 | Pair: Night's Whisper at 20 life is cast, at 2 life never. Then the largest life total at which refusing wins more |
| 31 | The graveyard as a resource | search; learned model (zone as input) | 2 | Five Swamps, Gravedigger and Zombie Goliath in hand: pair with an empty graveyard, and with a second Goliath in it |
| 32 | Holding extra lands | ignored | 1 | `Heuristic` that keeps every land after the seventh, against the champion, 600 pairs: over 1 point gained, reconsider |
| 33 | What to sacrifice, and when | rules of thumb (least valuable), then search | 3 | They cast Murder on our Goliath, we have Village Rites and a Walking Corpse: sacrifice the Goliath in response |
| 34 | Order of spells in a turn | search, one step at a time | 2 | As 19. And: 200 turns with two castable spells; both orders played on; the bot's order costs under 1 point on average |
| 35 | Before or after combat | search: "pass" in the first main phase | 1 | Three Forests, Centaur Courser and Giant Growth in hand, a good attack: attack first with the mana open. Fails today |
| 36 | Acting at the end of their turn | rules of thumb (exists), search | 2 | Shock, they have no creature: 5,000 games of casting it now against waiting through their turn; the bot takes the clear winner |
| 37 | Holding priority | ignored | 6 | 1,000 saved games: at our own spell on the stack, does anything but passing gain 3 points? Under one case in 100 games, leave it |
| 38 | Respond now or wait for a better target | search ("pass" is a candidate), then learned model | 1 | Pair: Savannah Lions attack at 20 life, Rebuke in hand, bigger creatures in their list, or none left |
| 39 | Last in, first out | rules: the engine resolves; search looks ahead | 2 | Shock on our Runeclaw Bear, Forest open: Giant Growth in response. Fails today outside the blocking step |
| 40 | Baiting a counterspell | search, only if the player inside counters | 2 | Seven Swamps, Walking Corpse and Zombie Goliath, against a script that counters the first creature: Corpse first |
| 41 | Two for one in response | search | 1 | Runeclaw Bear attacks into Rebuke, one Forest open: wait for the blocks and for Giant Growth, then Rebuke |
| 42 | Order of our own triggers | ignored: random today | 3 | 20 positions with two triggers whose order matters, solved by trying both: 95% right. Fails today, at about half |
| 43 | "Next end step", "until your next turn" | search, if its horizon reaches that far | 3 | Five cards of the set with such texts, two-turn positions solved by trying everything: four right |
| 44 | Land before or after drawing | rules of thumb say "land first"; search must be able to disagree | 3 | Two different lands in hand, Divination castable without them: cast it first. Fails today |
| 45 | When to shuffle | search | 3 | Pair, from a saved game: a scry left a needed or a useless card on top. Evolving Wilds waits, or is used at once |
| 46 | One window for several abilities | search, one step at a time | 3 | Mana for either an equip or a creature, and an attack possible: equip before combat, creature only after. 20 boards |
| 47 | Skipping a play that gets better | search ("pass" is a candidate) | 2 | Gravedigger with an empty graveyard: pair with a trade coming next turn, or no trade in sight |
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
