# Step 6: the ladder

29 December 2026. **[F]** fact: read, or measured for this step. **[E]** estimate. **[G]** guess. "±" is a 95% interval.
A **pair** is two games with the same cards and luck, pilots exchanged.

## Condensed version for the outline

**We start with two decks of plain creatures and one kind of trick each.** Both players know both lists; the hands are
hidden. So hidden information shrinks to one question: do they have the trick? A first test says that this is the right
place [F]: the same simple search, once told the true hand, won **57.0% ±2.8** against its fair self. With the tricks
replaced by creatures it won 49.3% ±2.8. There, hidden hands were worth nothing that we could measure.

| Rung | Decks | Adds | To move up (all of it) | One test on the Air [E] |
|---|---|---|---|---|
| **1. Tricks** (start) | green with 6 Giant Growth, white with 6 Rebuke | is the trick there? | at least 55% against the frozen search, 70% against each script; uses open mana; exploiter stays under 55%; puzzles | 12 min for each script, 24 for each searching bot |
| **2. Answers** | one deck for each color: 1's two, plus counterspells, removal, burn | what to answer, and when | as 1, and no deck far behind | 30 min |
| **3. Real cards** | the 3 Limited decks here, then 12 of one set, lists known | card texts, two colors | as 1, but 65% against scripts | 30 to 50 min |
| **4. Unknown list** | 200 lists of that set as the known pool | which deck is it? | at most 3 points lost by not being told the list | 30 to 50 min |
| **5. New cards** | about 14 sets to learn from, others held back | cards never seen | at most 5 points worse in held-back sets | 40 to 65 min |
| **6. Strange decks** | Constructed control and combo; a side branch, open after 3 | long plans, other ways to win | at most 5 points behind a specialist | 20 to 35 min |

"At least" means the lower end of the 95% interval. The numbers are provisional. They are fixed after a day of
baselines, before development.

**Changes to the brief's example**

- **Goldfishing is a test, not a rung.** It teaches the mana curve, but also to attack always and never to block or
  wait. We keep it as a two-minute check that learning works.
- **Open cards are not a rung either.** They are the cheating bot, which runs on *every* rung as a measuring tool.
- **Hidden hands and tricks are one rung.** Without tricks there was no measurable hidden information to learn from.
  The version without tricks stays as a *control*: if something fails on rung 1, we run it there. If it works there, the
  trick is the problem. If not, combat is.
- **Real cards come before unknown lists**, so that a failure has one cause.
- **Control and combo get their own rung.** No existing bot can teach them: `Heuristic` won 0.6% with a combo deck. A
  taste of control (blue) and aggro (red) comes on rung 2.

**The opponents** are never only one: `Heuristic`; three small scripts (never casts tricks; keeps mana
for one; bluffs with open mana); `MonteCarlo(40)`; a frozen fair search; past champions; and an exploiter, built only to
beat the champion. **A bot must pass against each one, not on average,** so a weak one can't carry it upward.

**Not perfection:** if one condition is still missed after three different ideas or two weeks, the owner decides whether
to move on with the gap written down.

**Beside the ladder: puzzles with an exact answer.** Five tiny positions, solved by regret minimization, such as "attack
into a bigger creature with one open mana: how often without the trick?" They are the only exam that sees bluffing.

**Data:** rungs 1 and 2 need nothing new. Rung 3 needs one file of about 60 MB from 17lands, rung 5 more sets. Rung 6 needs a source of decklists that the owner approves. **FRA, HOB, and MSH stay
shut until rung 5 is passed**, and are then opened once.

**Why not start without tricks?** It is simpler, and a bot could learn combat there. But the same search gained as much
over `Heuristic` with tricks (71.9% ±3.2) as without (70.4% ±3.2), so we lose nothing by starting with them, and only
there can the center of this project be measured.

**Weakest point:** two decks with one trick each may reward a rule that is only right there. Rung 2 is the check.

---

## 1. What I measured

This computer (M2 Max), 10 processes, engine module of the main folder, 29 December. Scripts:
`scripts/6-*.py.txt`.

### 1.1 The decks of rung 1, complete

| Green | | White | |
|---|---|---|---|
| 17 Forest | | 17 Plains | |
| **6 Giant Growth** {G} | instant, +3/+3 until end of turn | **6 Rebuke** {2}{W} | instant, destroy target attacking creature |
| 5 Runeclaw Bear {1}{G} | 2/2 | 3 Savannah Lions {W} | 2/1 |
| 6 Centaur Courser {2}{G} | 3/3 | 5 Glory Seeker {1}{W} | 2/2 |
| 4 Rumbling Baloth {2}{G}{G} | 4/4 | 3 Pillarfield Ox {3}{W} | 2/4 |
| 2 Vastwood Gorger {5}{G} | 5/6 | 3 Assault Griffin {3}{W} | 3/2, flying |
| | | 3 Siege Mastodon {4}{W} | 3/5 |

**Control (no tricks).** Green: 17 Forest, 7 Bear, 8 Courser, 5 Baloth, 3 Gorger. White: 17 Plains, 4 Lions, 7 Seeker, 4 Ox,
4 Griffin, 4 Mastodon.

40 cards each. All are playable; I compared costs, types, sizes, and effects with the engine's definitions [F]. Six copies are
more than a tournament allows (four in Constructed). That is on purpose: with *one* trick in a deck, "what do they have?" is one
number, which counting can check.

**Why these two tricks.** Giant Growth costs one mana and works in attack and defense, so it is nearly always
threatened. Rebuke costs three and punishes only attackers. Keeping three mana open often means not casting a creature. So
one deck asks "do I respect it?", the other also "do I pay for waiting?"

How likely is a trick in hand, by counting alone, if 33 cards are unseen [F, arithmetic]:

| Cards in hand | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|
| all 6 unseen | 18% | 34% | 46% | 57% | 66% |
| 3 of them unseen | 9% | 18% | 26% | 33% | 40% |

The answer is rarely near 0 or 1. This is a deck in which guessing better can pay.

### 1.2 Are the games sensible?

`Heuristic` against itself, 2,000 games each [F]. Turns count both players.

| | Won by the first | Turns, middle | 95% end by | Games per second and core |
|---|---|---|---|---|
| Green, Green | 49.9% | 18 | 29 | 54 |
| Green, White | 46.0% ±2.2 | 17 | 26 | 70 |
| White, White | 48.9% | 24 | 43 | 36 |
| Control: Green, White | 64.0% | 16 | 21 | 96 |

- No game was cut short. The decks are close to even. The control isn't, which doesn't matter, since pilots are exchanged.
- `MonteCarlo(40)` against `Heuristic`: 71.2, 60.0, and 68.8% of 160 games each (±7 to 8), 0.5 to 0.6 games per second
  and core.
- An earlier white deck without fliers and with more Oxen stalled: one control game in 20 took over 60 turns. Therefore
  the Griffins.

### 1.3 Do the tricks matter?

Pilots, all built around `Heuristic` in Python:

- **Never:** the same, but never casts a trick.
- **Waiter:** with a trick in hand and a creature in play, it casts only what leaves mana for the trick.
- **Search:** for attacks and blocks it compares up to 7 answers in 8 sampled worlds, 6 more turns each, played on by
  `Heuristic` *with its tricks*. Everything else as `Heuristic`. It deviates only if the gain is larger than its standard error.
- **Search that peeks:** the same, but only worlds with the opponent's true hand. Libraries stay unknown. In 17% of its
  worlds only the number of tricks was right, because no exact match was found quickly; so its knowledge is not quite complete.

| Match, tricks | Result | Pairs |
|---|---|---|
| `Heuristic` against Never | 78.6% ±2.0 (green mirror 68.1, white mirror 87.2) | 600 |
| Waiter against `Heuristic` | **46.2% ±1.6** (green 44.6, white 50.0) | 600 |
| Search against `Heuristic` | 71.9% ±3.2 | 240 |
| Search against Waiter | 76.5% ±3.2 | 240 |
| **Peeking search against Search** | **57.0% ±2.8** | 300 |
| Peeking search against `Heuristic` | 75.8% ±3.6 | 200 |

| Match, control | Result | Pairs |
|---|---|---|
| Search against `Heuristic` | 70.4% ±3.2 | 240 |
| **Peeking search against Search** | **49.3% ±2.8** | 150 |

What follows:

1. **Tricks happen in nearly every game** [F]: about 4 to 5 a game, all during combat, at least one in 97 to 100%
   of the games in which both pilots use them.
2. **Knowing the hand is worth 7 points here, and nothing measurable in the control.** The difference is 7.7 ±4.0
   [F, arithmetic]. It speaks against skipping hidden information, and against starting without tricks.
3. **Against `Heuristic` the peeker's extra gain is unclear:** 3.9 ±4.8. MagicLP also saw less against a foreign bot
   (2, section 9.1). So the price of hidden information should be measured against the same bot.
4. **Waiting blindly loses.** Nobody in these games respects open mana, so holding it back earns nothing. The Waiter is needed
   as a sparring partner, not as a yardstick. "Bots don't hold up mana" is partly *right* against today's opponents. It
   becomes wrong only when opponents start to fear the trick. That is one more reason for a pool that changes.
5. **A playout player that uses its instants is affordable.** In Python, two processor seconds a game. This replaces the
   playouts of `MonteCarlo`, which never use one in combat.

Limits: one set of seeds; a small search that treats only combat; the decks were adjusted for balance, but only before these matches
and without looking at the peeker. 57% is what *this* bot gains from the hand, not a ceiling (3, section 10).

---

## 2. Rules for all rungs

### 2.1 When a bot may move up

A rung is passed when **all** of these hold for one frozen bot, on fresh seeds:

1. **Against each opponent of the pool,** the lower end of the 95% interval is above the number of that rung. No average. Because
   all must be passed, testing against many opponents doesn't make a lucky pass more likely.
2. **An exploiter with a fixed budget** (8 times the champion's thinking time, and it knows the champion's program) doesn't
   get a lower end above 55%. The simplest one is a search with the champion as the imagined opponent; it needs no training. If the
   champion searches too, that would be too slow, so its fast inner player stands in for it.
   Exploiters built like their target found nothing in other projects (2, section 10), so this one must have more.
3. **Hidden information is used:** the bot beats a copy of itself that is blind to the opponent's open mana and
   number of cards, with the lower end above 50%. For rung 4: blind to the cards already seen.
4. **Puzzles:** on average at most 3 points of winning chance lost against the exact answer.
5. **The cheating gap was measured** and written down, whatever it is. It decides the next work, not promotion.

**Why this can't be met by exploiting one weak bot:** condition 1 is as strict as the hardest opponent, 2 looks for the holes of the bot
itself, and 3 and 4 don't depend on who loses.

**Why it doesn't demand perfection:** none of the numbers is near 100. A deal often decides a game (in MagicLP 46% of deals had
the same winner four times out of four; 2, section 5.1). And there is an exit: after three different ideas or two weeks
without passing the last condition, the owner decides. The cheapest sign that a rung is used up: 8 times the thinking time gains under 3 points.

**If the bot learns by training,** the rule has to be met by two of three training runs, not by the best one (4, section 3.1).

### 2.2 How many games

The spread of a pair was 0.17 to 0.26 here [F]. With 0.25 [arithmetic]:

- 600 pairs (1,200 games) give ±2.0 points. A true lead of 3 points over the bar is then seen in about 84% of cases.
- 800 pairs with a spread of 0.2 show a gain of 2 points with 80% chance. That is for condition 3.

**Time for 600 pairs** [E from measured runs]: Search against `Heuristic` took 138 seconds for 240 pairs, so about 6 minutes here
and **12 on the Air** (twice as long, by the lead's rule). With a searching opponent twice that. A full test on rung 1, four scripts and two
searching opponents: 4 × 12 + 2 × 24 = **96 minutes on the Air**, in Python; exploiter and puzzles come on top. Between
fast bots 600 pairs take 3 seconds here. So a small match of 100 pairs comes first, and the full test only for candidates for the title.

### 2.3 The pool of opponents

| Opponent | State | What it demands |
|---|---|---|
| `Heuristic` | exists | uses tricks after blocks and answers spells, but only with mana left by chance |
| Never | 10 lines, tested here | punishes a bot that is afraid of everything |
| Waiter | 20 lines, tested here | really keeps mana open. Later with a random share of waiting |
| Bluffer | to write | attacks into larger creatures whenever mana is open, with or without the trick. Punishes a bot that always believes |
| `MonteCarlo(40)` | exists | a different style of judging |
| Frozen search | prototype here, to be rebuilt in Rust | the yardstick of rung 1 |
| Past champions, exploiter | come with the loop | no standing still, no holes |

Waiter and Bluffer together matter: one makes it right to respect open mana, the other makes it wrong to respect it always.
**The guard for the pool itself:** if a naive bot that ignores open mana beats every script by as much as the champion does,
the scripts don't demand attention. Then they are repaired, not the champion.

### 2.4 The puzzles, a permanent exam

A tiny game has few hidden hands, few choices, and libraries without anything that matters, so it can be played out completely. Regret
minimization (repeated self-play that shifts toward what one regrets not having done) then finds the best mix.

| Puzzle | Asks | From rung |
|---|---|---|
| Small creature attacks a bigger one, one Forest open | how often to bluff; how often to block | 1 |
| Racing: attack into three open Plains, or stay home | when to play around it although it costs a turn | 1 |
| Four mana: a creature now, or a small one and Rebuke ready | the price of waiting | 1 |
| Essence Scatter in hand, a middling creature on the stack | answer now, or wait for the better one | 2 |
| They didn't cast anything with three open mana | what does a pass reveal? | 2 |

- **Scoring** is by winning chance lost against a best-playing opponent, not by "right move": where the best answer is a mix,
  one move isn't right or wrong. So the bot is asked about the same puzzle many times.
- **Never for training or choosing versions,** except for a second group with other numbers that may be looked at.
- `Position` can't start with attackers declared (1, section 2.4). It can start at the beginning of combat, which is enough
  for all of these except the counterspell, which has to begin a step earlier.
- Abandon a puzzle if its solution changes when unimportant cards are changed. Then it wasn't tiny.

---

## 3. The rungs in detail

### Control: creatures only

**Not a rung to climb.** It serves for finding causes, and as a zero for the cheating bot: if the peeker ever gains clearly here,
first look for a leak. Time: like rung 1, a third less.

### Rung 1: tricks

- **Decks:** section 1.1. Green against green, green against white, white against white, equally often.
- **Teaches:** attacks, blocks, racing, the mana curve; respecting, holding, and bluffing a trick; counting what is left.
- **Leaves out:** spells in reply to spells, card texts, colors, unknown lists, sideboards.
- **To move up:** section 2.1, with **55% against the frozen search** and **70% against each script and against `Heuristic`**.
  For scale: the prototype search reached 71.9% ±3.2 against `Heuristic`, so its lower end is 68.7. The bar is a little above
  what an evening's prototype does. If the baselines show that 70% can't be reached against some script, the bar is set
  before development, at the prototype's result.
- **Abandon or change if:** a cheater with a better search gains under 2 points (then more tricks or cheaper ones); 8 times the
  thinking gains nothing and the search is hardly better than `Heuristic` (then the decks leave too little to decide); or a one-line
  rule such as "never attack into three open mana" does as well as the champion.

### Rung 2: answers

Rung 1's decks stay, and three join [F: checked with the engine]:

| Blue | Black | Red |
|---|---|---|
| 17 Island | 17 Swamp | 17 Mountain |
| 4 Essence Scatter (counter creature spell) | 5 Murder | 4 Lightning Strike |
| 2 Cancel | 5 Walking Corpse | 3 Shock |
| 2 Divination | 5 Warpath Ghoul | 5 Goblin Piker |
| 4 Coral Merfolk | 4 Gravedigger | 5 Canyon Minotaur |
| 4 Wind Drake | 4 Zombie Goliath | 2 Hill Giant |
| 4 Snapping Drake | | 4 Fire Elemental |
| 3 Air Elemental | | |

`Heuristic` with 1,000 games for each of the 15 pairings: the most uneven ones are 67 to 33 (red against black) and 66 to 34 (red against white), median 14 to 24 turns, none cut short [F]. Usable as they are.

- **Teaches:** which creature deserves the removal; now or in reply; mana open on the other's turn; face or creature; card advantage.
- **Leaves out:** real card texts, mana of two colors, unknown lists.
- **To move up:** as rung 1, with the champion of rung 1 (adapted without tuning) as an extra opponent, at least 55%. Also: with each
  of the five decks, the average over all opponents is above 50%, so that no style is simply not understood. 1,500 pairs, 100 for each pairing.
- **Time:** 3,000 games, about 15 minutes here, 30 on the Air [E, from the speed on rung 1].
- **Skip if:** never. It is the check on whether rung 1 taught something general. **Shorten if** the champion of rung 1 passes at once.

### Rung 3: real cards, known lists

- **Decks:** first the three in `crates/bot/decks/limited` (17 lands each, two colors). Then 12 lists of one set, FDN for
  example, by lot from 17lands: at most two of a color pair, 6 for development and 6 only for the test.
- **Teaches:** creatures with text, two colors, choices on entering, value of a card in a situation.
- **Leaves out:** guessing the list. New cards.
- **Opponents:** the pool, with scripts extended from "trick" to "any instant", and the existing library of exceptions (52.7% against
  `Heuristic` in known sets; 4, section 1).
- **To move up:** 55% against the frozen search and the library, 65% against each script. More luck comes from uneven decks, so the bar is lower [G].
- **Time:** 1,500 pairs against a fast bot 15 to 25 minutes here, 30 to 50 on the Air [E from 1, section 3.3].
- **Abandon if:** more than one game in 200 breaks or is cut short. That is a task for the engine, not the bot.

### Rung 4: unknown list from a known pool

- **Decks:** 200 lists of the same set as a pool that the bot may study. Opponents come half from the pool, half from other lists of
  the same set.
- **Teaches:** "two swamps and this creature: probably that deck, so removal is likely".
- **Needs from the engine:** worlds with a *different* decklist, which `sample` can't make (1, section 2.3). It is the first rung that requires a change there.
- **Measured by three versions of one bot:** told the true list; given only the pool; given a wrong list of the same colors. The
  step from the first to the second is the price. **To move up:** at most 3 points, and the third version clearly worst.
- **Skip if:** the wrong list costs under 2 points already on rung 3. That test takes one line and an hour, so do it there first.
- **Abandon if:** pool guessing is no better than "average deck of these colors". Then use the average.
- **Leaves out:** cards never seen.

### Rung 5: unfamiliar cards

- **Decks:** about 14 sets for learning. Three more sets, drawn by lot, for choosing between versions; NEO and two others only for
  the test of this rung. Decks of 17lands for each.
- **Teaches:** playing a card from its definition instead of from experience.
- **To move up:** in the held-back sets at most 5 points worse against the same pool than in the known ones. For comparison: our
  network lost 8.5 points (48.5 to 40.0; 4, section 4.4), MagicLP's general network 3 to 5.5 against specialists (2, section 5.1).
  At least 2,000 pairs for each group.
- **Then, once: FRA, HOB, and MSH,** with a prediction written down before. It is logged. The result changes nothing on this rung.
- **Abandon if:** leaving out *learning* sets in turn shows the same gap for any network. Then those sets are hard, not unfamiliar.
- A bot that only searches, without learning, has little to learn here. For it this rung is a test of its position score. It may pass at once.

### Rung 6: strange decks (a branch, open after rung 3)

- **Why a branch:** control and combo need known lists only, not unknown ones or new cards. Waiting until rung 5 would hide a weakness of the
  architecture for months. But it must not hold up the main road, since nobody I know of has shown good learned play of them (2, section 10).
- **Decks:** one aggressive deck, one with few creatures and many answers, one combo deck. For combo, the Pyromancer Ascension list is
  in `crates/bot/decks/unfair`; it is used for development, so it can't be the test. Others need a source.
- **Teaches:** plans over many turns; pieces that are worthless alone; winning late and safely.
- **Opponents:** the champion of rung 3 with fair decks. `Heuristic` is useless as a teacher here (6 of 1,000 games; 4, section 4).
- **To move up:** at most 5 points behind a bot trained only for that deck (the test of B 7), 500 pairs for each deck.
- **Time:** 1,000 games at 0.12 to 0.21 a second and core, 8.5 cores: 9 to 16 minutes here, about 20 to 35 on the Air [E].
- **Abandon if:** the *specialist* wins under 30% after a week, with a deck that people win with. Then only creature decks are promised, and that is said openly.

---

## 4. What is missing on this computer

| For | What | From where |
|---|---|---|
| Rungs 1, 2, 3 (first part) | nothing | in this file and in the repository |
| Rungs 3 and 4 | game data of one set, about 60 MB, for 1,000 decks | `python -m mtg_bot.data FDN`. It loads the public 17lands file for Premier Draft (CC BY 4.0, source to be named) and takes one deck per draft, half for training and half for tests. The owner has allowed this (B 10 and 17) |
| Rung 5 | the other 14 sets, NEO, and five more; 1.8 GB for all 38 | the same. SOS crashes the engine now and then: leave it out until repaired |
| Rung 6 | Constructed lists | **open: question to the owner** (B 17). Until then, write two lists by hand from well-known cards |

I didn't download anything, so whether the address still works is **not checked**.

---

## 5. Why rung 1, and not the best alternative

**The best alternative is the control:** the same creatures without tricks. For it: the smallest game that is still Magic, faster by a
third, and a failure there is easy to understand. It is also what the brief's order suggests.

1. **It has almost no hidden information to handle:** 49.3% ±2.8 for the peeker. Something up to 2 points may exist. A project whose center is
   hidden information would spend its first weeks where that can't be seen.
2. **It trains a wrong habit.** Without instants, open mana means nothing, and ignoring it is right. Exactly that was the trouble with the
   network that ignored the odds (4, section 5).
3. **Nothing is lost by skipping it.** Combat is learned on rung 1 as well: the search gained the same 70 to 72% over `Heuristic`.
4. **We keep its benefit** by keeping it as a control.

**The second alternative: real decks at once.** It is where the earlier work was. Everything was hard to interpret there, because
cards, colors, lists, and sets were mixed (4, section 9). There are also only three such decks here.

**The honest objection:** rung 1 adds *two* things to nothing, combat and tricks. The control separates them again when that matters.

---

## 6. What is uncertain

| Doubt | Cheapest test |
|---|---|
| Do 7 points for the hand hold with a better search? | the same match with 32 worlds instead of 8, and with priority decisions included, 300 pairs: about an hour here [E] |
| Do the scripts really demand respect? | a bot that ignores open mana against the whole pool, 600 pairs each: seconds to minutes |
| Is 70% against each script reachable? | the frozen search against all of them, before the bar is fixed: under an hour |
| Does rung 1 only teach these two decks? | exchange Giant Growth for another trick and Rebuke for another, without tuning. If the lead falls by over 5 points, it was memorized |
| The bars of rungs 3 to 6 | guesses until the rung before is passed |
