# Step 9a: problems 1 to 47

29 December 2026. **[F]** fact: read in our code or notes, or arithmetic. **[E]** estimate. **[G]** guess. Nothing was run for
this step. What the code does was read in `heuristic.rs`, `quick.rs`, `worth.rs`, and `search.rs` (all in `crates/sim/src`).

## The table for the appendix

- **Bots 1 to 5** are those of step 7: search by hand, learned judge, network, network and search, better worlds.
- **First rung:** 1 Tricks, 2 Answers, 3 Real cards, 4 Unknown list, 5 New cards, 6 Strange decks. "Beside" is a tiny game with an exact answer.
- **"Pair"** in a test: two positions that differ in one thing, with different right answers. The bot must get both. If no exact answer
  exists, "right" is what wins at least 5 points more in 5,000 games played on by the best bot.
- **"Fails today"**: `Heuristic` fails it, as far as its code tells [F]. Such a test has shown that it can fail.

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
| 17 | Luck hides right and wrong | learned judge; the loop's statistics | 1 | Judge on unseen games: each tenth of its predictions is right within 3 points. 200 copies of the champion as candidates: none promoted |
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

## 1. What is really the same problem

Nine mechanisms cover all but 7, 37, 42, and 43, which stand alone. Numbers from 48 on belong to the other list.

| Group | Problems | One mechanism | One test |
|---|---|---|---|
| **A. Do they have it?** | 1, 5, 6, 16; 51, 73, 74 | worlds drawn by *kind of hand* (trick or no trick), with a weight for each kind | log score of "they hold a trick" on saved games, then ten pairs |
| **B. My own secrets** | 10, 11, 12, 32 | a network that mixes, and a search that lets it | tiny games: what does a perfect opponent gain? |
| **C. Now or later** | 24, 28, 36, 38, 47; 27, 29, 72, 80 | "wait" is always a candidate, and the search looks past their next combat | pairs in which waiting is right once and wrong once |
| **D. Order inside a turn** | 19, 34, 35, 39, 40, 41, 44, 45, 46; 77, 81 | a player inside with a sensible order; no search over whole turns | positions in which one order is never worse than the other |
| **E. Plain odds** | 2, 14, 15, 20; 75, 95 | dealing at random, plus exact numbers as inputs | compare with the calculated chance |
| **F. Which deck?** | 3, 4, 9, 13; 63 | a sampler that takes lists | true list, pool, wrong list |
| **G. Wins, not material** | 18, 30, 31, 33; 53, 62 to 71, 76 | a judge that says "chance to win" | same board, other life total |
| **H. Mana over turns** | 21, 22, 23, 25, 26 | rules of thumb, then the network | small cases solved by trying everything |
| **I. Learning through luck** | 17; 99, 100 | many games, fixed rules | copies of the champion as candidates |

**What follows for the design**

1. **A, C, and D are most of rung 1 [G], and one pair of positions can mix them up.** An attack into open mana may be wrong because of the
   odds (A), or because a creature should have been cast later (D). So each puzzle carries the letter of its group, and the
   loop counts failures by letter, not by puzzle.
2. **A and C need each other.** If nobody in the imagined games fears an answer, waiting looks worthless; if nobody waits, open mana means nothing. That
   is why step 6's Waiter lost (46.2%) [F]. Test both only against opponents that do both.
3. **One interface for A and F.** The world source should return worlds *with weights*: kind of hand, later kind of deck. Then habits, pools, and learned beliefs
   are only other weights.
4. **Problems 37, 42, 43, 45, and 46 need no component of their own.** They need candidates that are never filtered out, and enough horizon.

## 2. What the design handles badly

| Problem | What is wrong | Acceptable? |
|---|---|---|
| **11, 12** | Bots 1 and 2 can't bluff. Bot 4 loses the network's mix again (hole 1 below) | for bots 1 and 2. Bot 4 has to be repaired before rung 1 is passed, since the puzzles belong to the condition for moving up |
| **6** | ignored until the habits exist. These need a record of past events, which is planned later (hole 2) | until the cheating bot has been measured |
| **35, 38, 41** | the player inside casts creatures before combat whenever that raises its score; uses Rebuke at the *first* chance, already on small creatures; and so has none left when Giant Growth is cast [F, from the code] | **no.** It misjudges tricks in every imagined game. Repair the player first, about a day [E] |
| **39** | `Heuristic` uses Giant Growth only after blocks are declared. It never saves a creature with it at another time [F] | on rung 1 yes, as Rebuke isn't stopped by it. Before rung 2 no |
| **25** | each decision is searched anew, and nothing remembers a plan. One search may hold mana for a trick, the next one spends it | until rung 3. Measure it: how often does the bot spend mana that it held a moment before? |
| **23, 26** | the payment advice doesn't look at the hand (`autotap.rs`, line 3); mana can't be made in advance | 23 on rungs 1 and 2, with one color. 26 until a deck has rituals |
| **42** | chosen at random by all rule bots [F] | until rung 3. Then try all orders for two or three triggers |
| **8, 10, 32, 37** | nothing in the design | yes. 10 until rung 4; the others until a count shows cases that cost something |
| **13** | nothing, and no rung asks for it. `sample` even gives away the real sideboard | yes, as long as only single games are promised. Say so in the outline |

## 3. Important problems missing from the list

1. **Knowing in an imagined game what one won't know in the real one.** Step 5's main point, but none of the 100. Test: Duress against Cabal Therapy.
2. **What kind of player is this?** 6, 11, and 16 all assume habits. A read that is right against a careful player is wrong
   against a careless one, and nobody tells us which one we face. Test: the same bot against Waiter and Bluffer; at least 55% against *each*.
3. **Sticking to a plan,** or dropping it for a reason. 77 speaks of planning a turn, not of several separate decisions that undo each other.
4. **Where to spend thinking time.** A few decisions matter (80), but thinking has a price, too. Test: the same total time, spread evenly or by need.
5. **What is left in one's own library.** 14 and 15 assume that one knows it. `observe` doesn't say it, so the bot has to keep count (1, section 2.2) [F].

## 4. Candidates for the ten that cost the most on rung 1

**Basis.** Measured there: knowing the hand is worth 7 points to a searching bot; never using tricks costs 28.6 points
against `Heuristic` (78.6%); always holding mana for one costs 3.8 (46.2%) [F]. Everything below is a guess [G], in points for a bot like bot 1, averaged over the
three pairings. **The numbers overlap and mustn't be added.** Problems of combat (48 to 61) aren't ranked here. I expect three or four of them in the final ten.

| Rank | # | Points | Why | Cheapest experiment |
|---|---|---|---|---|
| 1 | **16** answer in hand? | 2 to 4 | Rung 1 is built around it. The 7 points are the price of *knowing*; good guesses get a part | search with worlds weighted by simple habits against equal hands, 300 pairs, about an hour here |
| 2 | **24** use or hold mana | 2 to 3 | Comes up in most turns with a trick in hand. Always holding is wrong, never holding too | search "cast or pass" in the second main phase as well, against the search of attacks and blocks alone, 300 pairs |
| 3 | **38** now, or a better target | 1 to 3 | By its score, `Heuristic` gains from Rebuke on almost any creature, even Savannah Lions [F]. White has six and must face bigger ones | script: Rebuke only on power 3 or more, unless life is under 8, against `Heuristic`. 600 pairs, minutes |
| 4 | **35** before or after combat | 1 to 2 | Without haste, a creature cast before combat does nothing in it, but takes the mana for Giant Growth. Casting it afterwards is almost never worse. Only green gains | script: creatures only in the second main phase, against `Heuristic`. 600 pairs, minutes |
| 5 | **5** untapped mana | 1 to 2 | the clearest sign for 16. Whoever overlooks it fears tricks that can't be cast | the copy that is blind to open mana, 800 pairs. Step 6 demands it anyway |
| 6 | **41** two for one | 1 to 2 | Rebuke after Giant Growth takes two cards. Waiting for the blocks costs little, as Growth doesn't stop "destroy" | script: Rebuke only after blocks, against `Heuristic`. 600 pairs, minutes |
| 7 | **25** several turns ahead | 1 to 2 | `Heuristic` takes the best single spell. With four Plains that is Assault Griffin (gain 4.15 by its score), not two Glory Seekers (4.4) [F, arithmetic] | count unused mana in 1,000 saved games; then a script that picks the best *set* of spells |
| 8 | **15** next land | 0.5 to 1.5 | 17 lands and 2 to 5 as the rule for keeping. A hand with two finds a third in two draws in 71% [F] | play out 20,000 hands of 2 and of 5 lands, kept and not. 20 minutes |
| 9 | **6** what they didn't do | 0.5 to 1.5 | the part of 16 that counting misses. Small while the opponents have careless habits | the log score from saved games, without a match |
| 10 | **1** size of the hand | 0.5 to 1 | what remains after 5, 6, and 16. The worlds handle size correctly without further work | the pair with no card or five |

- **Just outside:** 14 (small decks of creatures have few single outs), 18 (search handles it if the judge is good), and
  11. Bluffing costs nothing against today's opponents, since none of them reacts to open mana. Against an exploiter it may enter the ten.
- **17 isn't in the list, but on another one.** It loses no game by itself. It makes all learning slower, and the loop is the answer.
- **For the final ten of all 100** I'd take 16 (including 1, 5, 6), 24, 38 (including 41), 35, and perhaps 25.

**The best bargain:** the three scripts for 35, 38, and 41. Together with writing them half a day [E]. If two of them win at least 2 points, the player
inside the search has to be repaired before the cheating bot is measured. Otherwise that match prices knowledge that the player wastes.

## 5. Candidates for the ten that can safely wait

"Safely" means: it can't occur on rungs 1 and 2, or measurably doesn't matter, and waiting breaks nothing that would have to be built differently.

| Rank | # | Wait until | Why it is safe |
|---|---|---|---|
| 1 | **13** sideboarding | matches of three games | no rung has them. It is a program of its own around the bot |
| 2 | **42** order of triggers | 3 | no triggers on rung 1, only Gravedigger's on 2. Later, trying all orders is enough |
| 3 | **37** holding priority | 6 | rare outside combos; the option is offered by the engine already |
| 4 | **9** face-down cards | the first set that has them | a repair of the sampler, not of the design |
| 5 | **20** coins and dice | 3 | the worlds already average over them |
| 6 | **45** when to shuffle | 3 | needs both a shuffle and knowledge of the top card |
| 7 | **43** exact end of effects | 3 | no such card earlier; a question of horizon |
| 8 | **46** one window | 3 | no activated abilities earlier; the same mechanism as 24 and 35 |
| 9 | **29** alternative costs | 3 | each way to cast is already a candidate |
| 10 | **32** holding extra lands | 4, or a count | the only one that exists on rung 1. No opponent there reads the size of a hand |

**Not in this list on purpose:** 26 and 23 look harmless, but need a change in how the bot is asked. 3 and 4 wait too, but need a change of the engine that
should be ordered early. 10 waits for rung 4, but then may matter.

## 6. Contradictions and holes in notes 5 to 8

**The three that matter**

1. **The search of bot 4 removes the bluffs.** Step 7 (section 10) leaves bluffing to the network's randomness. But below 99% certainty the search takes over (6.1), and it plays "the network's first
   choice, unless another one is better". A mix such as "bluff in 29%" *is* a decision below 99%, and at the right mix the options are worth the same. So the search always answers with
   the first choice, and 29% becomes 0 or 100%. In step 5's example, never bluffing costs 4 points against somebody who knows it, and always
   bluffing 20 (they block every time: 30% instead of 50%) [F, arithmetic]. *Repair:* if no option is clearly better, **draw from the
   network's probabilities** among those that the search finds about equal. *Test:* the tiny games, bot 3 against bot 4. If bot 4 is worse, this is why.
2. **Habits need a memory that isn't there in time.** Step 5 weighs hands right after the cheating bot and says "no engine change". But "had four lands open and did nothing" or "has held this card since
   before their last turn" is history. `observe` has none, leaves out on purpose which card is older, and an agent only sees what happens when it is asked something (1, section 2.2) [F].
   Step 7 plans the record of public events only before bot 4. **It has to come before the habits, so with bot 1 or 2.**
3. **Eight worlds are too few for rare answers.** With one card in hand and all six tricks unseen, the trick has 18%, and in 20% of cases none of 8 worlds has it. With three tricks
   unseen (9%) it is 47% [F, arithmetic]. The bot then attacks as if the risk were zero, or it overrates it. Step 7's evidence for 8 worlds comes from decks with few tricks [G]. *Repair without more
   playouts:* draw half of the worlds with a trick and half without, and weigh the averages by the real chances. Samples cost 6 to 9 µs, so
   drawing until one fits is nearly free. It is also the place where the habits go in.

**Smaller ones**

| Notes | What doesn't fit | Proposal |
|---|---|---|
| 6 and 8 | puzzles: 6 scores "winning chance lost, at most 3 points on average", 8 wants "solved or not", with at least half of the probability on the right answer. For a mix there is no right answer | two kinds: positions with one right answer (8's rule) and tiny games (6's rule) |
| 6 and 8 | exploiter: 6 allows a lower end of at most 55%, 8 sounds the alarm at 60%. 6 describes a search, 8 a trained copy | 60% as an alarm in the loop, 55% for moving up; the search for bots without training, the copy for networks |
| 6 and 8 | the scripts differ: never uses tricks, Waiter, Bluffer in 6; always attacks, never attacks first, holds tricks in 8 | 6's three on rung 1. 8's "always attacks" joins them; it is cheap |
| 6, rung 1 | "leaves out spells in reply to spells". Not quite: Rebuke after Giant Growth is a two for one, and in green mirrors both can grow | write "leaves out counterspells and burn", and put 41 on rung 1 |
| 7 and 8 | time: bot 4 needs about 10 s for each side and game on the Air, so 63 to 109 ms for each unforced decision (330 or 190 in a game). 8 proposes a limit of 50 ms [F, arithmetic] | set the limit after bot 4 was measured, and say for which computer |
| 7, inside | the table says that casting searches "what `Heuristic` suggests"; its section 5 says that this is the very fault to repair | "every castable spell, and pass" everywhere. Otherwise 38, 39, and 41 can't be learned from search |
| 7, 6.1 | "16 decisions onward" are about a turn and a half (190 decisions in 17 or 18 turns). Holding Rebuke pays off only in *their* combat | end playouts after their next combat, not after a count. Compare both at equal time |
| 5, 7, and common ground | the gap from which beliefs are worth work: 2 or 5 points in step 5, 3 in step 7 | step 5's table, since it separates cheap habits from learned beliefs |
| 8, sections 3.5 and 5 | "other decks for the confirmation" can't be met on rungs 1 and 2, where the decks are fixed | there, confirm with *exchanged tricks*: another growth spell, another removal of attackers. Step 6 wanted that test anyway |

**What would refute me:** if the three scripts of section 4 win nothing, the player inside is better than its code looks, and ranks 3, 4, and 6 fall out of the list.

**Not checked:** all points in section 4; whether the positions in the table have the answers I expect. I checked costs and texts of the cards that carry a test in our
definitions, but no position was set up. Those marked "fails today" come from reading, not from a run. Nor did I check whether a
card named here also appears in one of the three closed sets.
