# Step 2: What earlier bots for Magic and Hearthstone teach

*29 December 2026. Research only: no code was changed and no program of the repository was run. Poker, bridge, Stratego,
and general methods for hidden information are in [step 3](3-hidden-games.md). Every source is in section 11, with how
much of it I read.*

**Marks:** **[F]** fact: the source says so (which doesn't make its measurement good), or it is plain arithmetic on such
numbers. **[E]** my estimate, with the reasoning. **[G]** my guess. **[B]** measured earlier in this project
([BOT.md](../BOT.md)); I didn't repeat it.

**Numbers:** 0.654 and 65.4% both mean a share of games won; "+5 points" means five percentage points. "±" is the
source's own error. For MagicLP it fits one standard error [E, from the number of games], so double it for a 95% range.

## Contents

1. [Summary](#1-summary)
2. [The words needed](#2-the-words-needed)
3. [Overview table](#3-overview-table)
4. [The AIs inside Magic programs: Forge and XMage](#4-the-ais-inside-magic-programs-forge-and-xmage)
5. [Learned Magic bots](#5-learned-magic-bots): MagicLP, manabot, mtg-kernel, others
6. [Academic work on Magic](#6-academic-work-on-magic)
7. [Language models as players and as builders](#7-language-models-as-players-and-as-builders)
8. [Hearthstone and its relatives](#8-hearthstone-and-its-relatives)
9. [The same question across sources](#9-the-same-question-across-sources)
10. [Lessons for the outline](#10-lessons-for-the-outline)
11. [Sources, and what I couldn't open](#11-sources-and-what-i-couldnt-open)

---

## 1. Summary

1. **MagicLP is real, and it is the closest relative of this project.** It is a third party's network for Magic draft
   decks (1.8 million parameters), with public weights and unusually open lab notes. It learned by playing itself, and
   needs under 0.1 ms per decision on one processor core [F].
2. **Learning Magic by self-play is affordable.** Three independent projects did it with only win or loss as the reward.
   One reports a bill of $7.76, another used one 16-core desktop [F]. A MacBook Air is slower, but a small network
   should be possible [E].
3. **The surest extra gain is a short search on top of a network, at the moment of decision:** about 11 to 17 points
   against the same network without search, in two projects [F]. In a third it gained nothing measurable [F], so it
   depends on the network being good.
4. **Teaching the network what the search finds failed in both projects that report trying it** [F]. The outline
   shouldn't rest on an AlphaZero-like loop.
5. **Seeing the opponent's hand was worth less than expected in Magic:** about 5 points in MagicLP and 1 to 5 in manabot,
   on top of search [F]. Both used draft decks. With counterspells and combos it may be worth more [G].
6. **No Magic bot I found has a tested strength against good human players.** Nearly all claims are relative to a
   hand-written bot, and one project's hand-written bot rose from 18% to 62% against the same opponent once its bugs
   were fixed [F]. A win rate against a weak bot says little.
7. **Leaks through copied games are a proven danger.** In one project a search seemed to gain 23.6 points because the
   copy also carried the state of the random number generator. Without the leak the gain was −0.65 ± 1.14 [F].
8. **Language models are better at building bots than at playing.** Their play of Magic is reported as poor and costs
   about a dollar or more per game [F, one author's report].

**A caution about our exam sets.** MagicLP trained and tuned on FRA, and its later versions on HOB and MSH too. Its method
is general knowledge and may be used. Its weights, its games, and its results for those three sets must not enter our
training, tuning, or statistics. I therefore give no number for a single one of these sets. Its averages over all sets
contain them.

---

## 2. The words needed

| Word | Meaning here |
|---|---|
| **Policy** | A rule that picks a move for a position. A *policy network* gives each legal move a probability |
| **Value network, critic** | A network that estimates the chance of winning from a position |
| **Self-play** | The bot learns from games against itself or its earlier versions |
| **Reinforcement learning** | Learning from the result of one's own actions (here: win or loss), not from labelled examples |
| **PPO** | A common reinforcement learning method. It makes good moves more likely, but limits each change |
| **Lambda (λ)** | A setting from 0 to 1. Near 1, a move is judged by the final result; lower, more by the critic's estimate soon after it. Lower means less noise, and more trust in the critic |
| **Anchor** | A penalty for moving far from an earlier version of the network |
| **Behaviour cloning** | Learning to imitate a player's recorded moves (ordinary classification) |
| **DAgger** | Cloning in rounds: the student plays, the teacher says what it would have done, the student learns that |
| **Distillation, expert iteration** | Search finds better moves, and the network is trained to pick them without search. AlphaZero works this way |
| **Rollout** | Playing a copied game on, often to its end, to see how a move turns out |
| **Flat Monte Carlo** | Try each move with several rollouts and take the best average. Our `MonteCarlo` is of this kind |
| **MCTS** | Monte Carlo tree search: rollouts that also build a tree of good continuations and visit promising ones more often |
| **World, determinization** | One guess at all hidden cards. The bot searches several worlds and averages |
| **Belief model** | A model that says which hidden cards are likely, given what was seen |
| **Oracle** | A cheating bot that sees hidden cards. It measures what the information is worth |
| **Paired games** | The same deals played twice with sides swapped, so that luck partly cancels |
| **Elo** | A rating from game results. It only has meaning within the group of players measured |
| **Exploiter** | A bot trained only to beat one fixed bot. It finds weaknesses that average opponents don't |
| **Limited, Constructed** | Magic with decks from a draft or sealed pool, against decks built freely beforehand. Limited has more creature combat and fewer combos |

---

## 3. Overview table

| Bot | Method | Strength, and against whom | Computing |
|---|---|---|---|
| Forge, default | Hand-written rules | Loses 34:66 to MagicLP (100 games) | Very fast |
| Forge, Monte Carlo (new) | Flat Monte Carlo over moves the rules approve | On the same choices, about as good as MagicLP's network | 0.45 to 1.5 s per decision |
| XMage "mad" | Tree search with a hand-written evaluation | Loses about 36:64 to MagicLP (300 games) | Seconds per decision |
| XMage MCTS | MCTS over reshuffled worlds | I found no measurement | 2 s × skill |
| **MagicLP** | Cloning, then PPO self-play | 0.685 vs the search bot "Deep" of its time; level with today's strongest Deep | 16-core desktop, one graphics card at first |
| MagicLP + search | The same, plus short rollouts | 0.825 vs an older Deep, where the network alone had 0.741 | About 5 s per game |
| **manabot** | Self-play from win or loss | 65.6% vs its own improved rule bot, one training run | 57.5 h on half a cloud graphics card, $7.76 |
| **mtg-kernel** (Basilisk) | Self-play from random start, 9 Constructed decks | Elo 1548 to 1620, rule bot 1163, random 1000 | Not stated; 1.2 million parameters |
| Cowling et al. 2012 | MCTS, creatures and lands only | 50.5% vs an expert rule bot | 0.2 s per move |
| Zhang & Buro 2017 (Hearthstone) | MCTS with learned rollouts | 72% vs Silverfish, before the learned part | 5 s per move, laptop |
| ByteRL (Hearthstone) | Self-play, no search | 4 matches to 0 vs one top streamer | 24 graphics cards, 5,856 cores, up to 23 days |
| AutoTavern (Battlegrounds) | Self-play, built by language models | Human ladder, about 15,000 points | Thousands of data-center GPU hours |
| Shadowverse hobbyist, 2026 | Several parts, details unpublished | First on 4 of 7 class ladders | Two consumer graphics cards |

All rows [F], with the doubts given below.

---

## 4. The AIs inside Magic programs: Forge and XMage

### 4.1 Forge: rules, and since late 2026 a careful Monte Carlo layer

**Method.** The default AI is a large collection of hand-written rules per card effect. Its documentation says it isn't
trained, is best with aggressive and midrange decks, fair to poor with control, and "pretty bad" with combo [F]. Special
combos need their own code (I saw plan classes for single decks), which shows what this route costs [E].

**The new part**, `FlatMonteCarloPicker.java` (changed as late as 24 December 2026), is a useful design [F]:

- The rules propose plays. Monte Carlo only compares plays they already approve, plus "do nothing and hold the mana".
- Each world reshuffles the opponent's hidden cards. All candidates see the same worlds and random seeds.
- The rule AI plays on for a while, then a hand-written evaluation scores the position. Half of the weight can go to a
  look through the opponent's next turn.
- The rules' own choice gets a bonus, so it is overruled only for a clear gain.
- Default: 5 candidates × 4 rollouts, 450 ms per decision. Largest desktop setting: 8 × 8, 1.5 s, 6 s per turn.

**Hidden information.** `HiddenInfoShuffler` pools the opponent's *real* hand and library and reshuffles them. So it knows
the exact decklist but not the hand, and draws every hand with equal probability, whatever the opponent did [F]. Our own
`sample` has the same flaw [B].

**Strength.** I found no figure from Forge itself. MagicLP measured it (section 5.1).

**What transfers:** the design as a whole: rules propose, a few shared worlds decide, the default gets a bonus. Also Forge
as an outside opponent: it has a command-line mode for AI matches, with a time limit after which a game is a draw [F].
**What doesn't:** its rules, written for its own card scripts, and its speed.

### 4.2 XMage: tree search, and an MCTS player nobody seems to have measured

**The usual AI ("mad")** searches its own and the opponent's plays with a hand-written evaluation, up to 5,000 nodes and
3 s × skill level [F, source]. The search asks for the opponent's playable cards *without* the hidden ones, so it doesn't
expect cards from the hand [F]. The copy isn't reshuffled, so the true order of the library is in it; I didn't check
whether that ever influences a choice [G: sometimes]. In MagicLP's logs it looked at a median of only 2 nodes per search,
and skill 6 was no stronger than skill 1 [F].

**The Monte Carlo player** (`ComputerPlayerMCTS`) builds one tree per processor thread, each with one reshuffled world,
and adds up the results. Time is 2 s × skill. A comment says the most it knows is which cards are in the opponent's deck,
so it too knows the decklist [F]. With 8 threads that is only 8 worlds per decision [E]. I found no measurement of its
strength, and a class for its random play is marked as outdated [F].

**What transfers:** XMage as a second outside opponent. **What doesn't:** its search, which is slow because copying a
game there is slow [E]. Our engine's fast copy is a real advantage.

---

## 5. Learned Magic bots

### 5.1 MagicLP

**What it is [F].** A network that plays Magic Limited in *DeckLogic*, a private simulator written in Rust. The code
and notes are at <https://github.com/JamesYouL2/MagicLP>; the weights are published as releases. The author says that the
notes were written by Claude and not all checked, so treat them as lab notes, not as a paper.

**Method [F].**

1. *Cloning.* It imitated 100,000 games of "Deep", the simulator's search bot: 0.467 against Deep.
2. *One round of DAgger:* 0.483.
3. *PPO self-play,* with win or loss as the only reward, then averaging the weights of several runs.

The network is small and plain. It adds up and takes the maximum over the cards in 8 groups (zone × owner), with no
attention (the costly part of modern language networks). It scores each legal action through the cards the action
names. Forced decisions are skipped. A card is described by its features plus a learned correction for that card.

**Strength [F].**

| Version | Opponent | Share won |
|---|---|---|
| MagicLP-1 | Deep v20 | 0.685 ± 0.006 on fresh seeds |
| MagicLP-6 | Deep v67 | 0.680 |
| MagicLP-9 | Deep v100, mean over 14 sets | 0.548 ± 0.002 |
| MagicLP-9 | Deep v119, the strongest, mean over 14 sets | 0.510 ± 0.008 |

- The first result was 0.701 when the best of nine checkpoints was reported with the seeds that chose it. Fresh seeds gave
  0.685. **Picking the best and reporting the same games flatters by 1 to 2 points.**
- Deep kept improving, so the latest network is only level with the strongest hand-made search bot.
- It was never tested against humans.

**Against outside opponents [F].** An adapter lets the network answer the decisions it understands; the host program's own
AI answers the rest.

| Opponent | Result | Control: the same adapter with the network off |
|---|---|---|
| Forge, default | 0.660 ± 0.048 (100 games), 0.690 ± 0.027 (150 pairs) | |
| Forge, default, with MagicLP's search | 0.727 to 0.770 | |
| Forge, Monte Carlo at maximum | 0.560 ± 0.028 | 0.523; the network adds only 0.037 ± 0.032 |
| XMage | 0.61, 0.69, 0.63 (100 games each) | 0.545 ± 0.035 |
| Argentum engine's AI | 0.480 ± 0.033 | |

The control matters. Against Forge's Monte Carlo AI, most of the lead came from the adapter and the host's own AI. **On
the decisions it took over, a much-trained network was not clearly better than flat Monte Carlo with good rules.** A
coarse first adapter scored 0.480 where a finer one had 0.610, so connecting two engines is a source of error itself.

**Computing [F].** MagicLP-1's final run took about 12.5 hours on a 16-core desktop with 12 threads and one graphics
card, 15 million decisions per training run. Later versions added 15.6 to 450 million decisions, now on 16 processor
cores only. A game has about 140 real choices per player. The notes see a plateau since version 5.

**What helped, and what didn't [F].**

| Helped | Gain |
|---|---|
| Anchor to its own recent version, renewed every 25 updates | The largest: 0.585 head to head |
| λ from 0.98 to 0.9 | Signal against noise 3.4 times better |
| Averaging the weights of several runs | 0.02 to 0.05 |
| More varied decks | 0.01 to 0.02 |

*No gain:* attention, larger networks, extra learning goals (guess the opponent's hand or next action), a league of
earlier opponents, and lower or falling learning rates beyond a fraction of a point. An exploiter scored 0.500 ± 0.003
after 14.1 million decisions. It started from the same weights with the same recipe, so this shows that *this recipe*
finds no weakness, not that there is none [E].

**Search on top [F].** Only where the network is unsure, it takes its favourite moves, plays each in the same sampled
worlds for 16 decisions with the network on both sides, and lets the value network score the end.

| Setting (6 candidates unless noted) | vs the raw network | vs Deep v26 | Search time per game |
|---|---|---|---|
| No search | 0.500 | 0.741 ± 0.014 | 0 |
| 4 candidates, 32 worlds, only if the top move is under 95% | 0.659 ± 0.014 | 0.818 ± 0.013 | 19.3 s |
| **8 worlds, only if under 99%** | **0.654 ± 0.013** | **0.825 ± 0.012** | **5.0 s** |
| 16 worlds, only if under 99% | 0.674 ± 0.013 | 0.826 ± 0.013 | 13.6 s |

- Eight worlds keep 85% of the gain of 32. More candidates and more searched decisions pay better than more worlds.
- Ignoring moves the network gives under 2% loses 30% of the gain.
- Stopping after 16 decisions and asking the value network beat full rollouts by 0.05, at a fifth of the cost.
- About 20% of the rollouts were exact duplicates (two copies of one card).

**What the network couldn't learn from the search [F].** Several attempts at distillation failed, and search inside
training gave 0.474, worse than without. A probe of everything the network computes recovered under 5% of the search's
gain. The notes conclude that what search finds only shows after a line is played out over many decisions.

**Hidden information [F].**

- With the opponent's true hand in the search, it won 0.717 against the raw network instead of 0.669 (2,000 pairs): **about 5
  points.** Against Deep the gain was only 0.012 ± 0.009 and 0.026 ± 0.011.
- A learned belief model gained nothing (−0.002 ± 0.007). It picked the true hand out of 16 a third of the time, but had
  only learned to guess the number of lands.
- The reason was the *proposals*: the sampled hands contained just 3.3% of the opponent's true nonland cards. In 51% of
  decisions no sampled hand contained any. Reweighting can't fix samples that are all wrong.

**Luck [F].** The deal explains 40% of the variance of results. Of deals played four times, 46% had the same winner each
time. Careful rollouts to reduce noise in training weren't worth it: one probe costs as much as 2,540 self-play
decisions.

**New cards [F].** One network over several sets, using only card features, loses 0.03 to 0.055 to a specialist on the
specialist's set. On a set it had never seen, features beat "blank cards" (0.57), but won only 0.35 to 0.37 against Deep.

**What transfers:** almost everything about method: the small network, the skipping of forced moves, anchor, λ, weight
averaging, gated search, and the checks. **What doesn't:** draft decks have few combos, few counterspells, and little
library manipulation, so Constructed needs its own evidence. It also had a strong search bot to clone, which we lack.
Our `Heuristic` is probably a weaker teacher [E].

### 5.2 manabot

**Method [F].** An open Rust engine with learning in Python (<https://github.com/manabot-community/manabot>). Self-play
with win or loss as reward; cards are described by small "programs" of their effects and read by an attention network.
It learns only from the quarter of the moves with the largest surprise.

**Strength and computing [F].** A network of 6.0 million parameters, trained for 57.5 hours on half a cloud graphics card
(Colab L4), about 514,000 games and 95.5 million decisions, for **$7.76**. It won 65.6% against its fast rule bot (version 4)
and 89.0% against an earlier one. This is one training run, on draft decks of one set. The authors call it a proof of
life, not yet a strong human drafter. The large network overtook one with 0.55 million parameters only after 15 to 18 hours.

**The number for a Mac [F].** On an M1 Mac mini, learning ran at 90, 40, and 25 decisions per second for three network
sizes. Apple's own graphics routes (MLX, MPS) were slower than the processor. At 90 per second, 95.5 million decisions
take 12 days; at 25, 44 days [arithmetic]. **A large attention network is out of reach on a MacBook Air;** a small
one of MagicLP's kind isn't [E].

**Search on top [F],** ten decks, one network, called exploratory by the authors:

| Worlds per decision | Gain over the raw network | Time per decision, Mac mini | Extra gain if the true hand is known |
|---|---|---|---|
| 4 | +12.5 points | 0.9 s | +0.8 |
| 8 | +15.7 | 1.85 s | +4.2 |
| 16 | +17.4 | 3.5 s | +5.2 |

A tree search with 1,024 steps gained only 4.5 points in 4.5 s. A few worlds with shallow search were much better.

**Failures they report [F].** Early on, a learned value was worse than random rollouts. Expert iteration lost 26:74.
Rewards for intermediate goals were dropped. Training against a stronger fixed opponent was dropped. Exploiters stayed
at or below 26%. A model for the opponent's hand hardly beat plain counting.

**Their audit of the rule bot is the best warning about yardsticks [F].** It had burned its own face 21 times in 100
games. After repairs to targeting, combat, and timing it rose from **18.3% to 62.0% against the same fixed network**, and
got faster. Every earlier win rate against it had been inflated.

**New sets [F].** Trained on one set, the network fell from 65.6% to 45.5% against the rule bot on another. Training only
on the new set made it forget the old one (27%). Training on both kept over 62% on each. Matching a teacher's score
against the rule bot didn't mean parity: head to head, the joint network still lost to its teacher (42%).

**What transfers:** the audit, the search table, joint training on old and new cards, the Mac speeds. **What doesn't:**
the size of the network.

### 5.3 mtg-kernel and Spellbench: Constructed decks

**Method [F].** A network of 1.23 million parameters plays nine Pauper decks (Constructed, commons only). It started from
random weights: no human games, no cloning, win or loss as the only reward. Opponents were its current self (30%), a
fixed earlier version (50%), and another earlier network (20%). λ was 0.9, as in MagicLP. Basilisk 2 took about 10.5
million further games. The model cards don't state the hardware.

**Strength [F].** On the project's own board, where random play is 1000:

| Player | Elo |
|---|---|
| Basilisk 3 | 1620 |
| Basilisk 2 | 1548 (1492 to 1608) |
| Basilisk 1 | 1444 |
| Basilisk 1 with search | 1399 (the ranges overlap) |
| Best entry without learning | 1285 |
| Built-in rule bot | 1163 |

- Search didn't help Basilisk 1 measurably. Later versions ship with search in their player, but I found no measured gain.
- Against XMage's AI, a report of September 2026 has 44.7%, 49.3%, and 46.5%, short of the goal of 60%. I found no
  later figure.
- In two logged games against a human, Basilisk 1 made eight clear mistakes: needless chump blocks, a removal spell
  whose only legal target was its own creature, and the like. The card says it isn't a human-level player.
- An exploiter aimed at one fixed version ended at 50.4% and 50.8% of 6,144 games each. The report itself calls this no
  evidence, because it can't say whether the target is solid or the recipe is too weak.

**What transfers:** the best evidence that the recipe works for *Constructed* decks and from random weights; the mix of
opponents; a public board with fixed entries. **What doesn't:** nine fixed decks known in advance. The Basilisk 4 card
says to treat other decks as unknown.

### 5.4 Others

- **Jace** (<https://github.com/ryansaxe/jace>): planned belief model and search on manabot's engine. In progress, with
  no strength given [F].
- **Argentum, phase.rs, DeckLogic's bot kit:** I read the READMEs in part. The first two have tree-search AIs. The third
  lets others run bots offline with paired scoring, so it might serve as an outside yardstick [E].
- **MageZero,** described in search results as an AlphaZero-like bot for one deck in XMage: its page didn't open, so I
  rely on nothing from it.

---

## 6. Academic work on Magic

### 6.1 Cowling, Ward, Powley 2012: MCTS for a simplified Magic

**Setting [F].** Only creatures without abilities, and lands. Both players have the same known 40-card deck. MCTS chooses
which cards to play; attacks and blocks follow rules. So there are no instants, no tricks, and no unknown decklist.

**Yardstick [F].** An expert rule bot. It won 48 of 114 games (42%) against seven mostly strong humans.

**Results [F].**

- Plain MCTS with random rollouts, over all hidden cards at once: 23% against the expert bot.
- The best version: 50.5%, at 0.17 to 0.2 s per move. Ten times more thinking raised it only to 52.0%.
- What helped: splitting "which cards do I play" into yes-or-no steps, one card at a time; removing plainly worse moves;
  and 20 to 100 worlds for a budget of 10,000 simulations. **Extra time should go into more worlds, not deeper trees.**
- Rollouts by a weaker, partly random player beat rollouts by the expert rules by about 10 points. Rollouts that always
  play the same way repeat the same mistakes [E].
- Results weren't transitive (A beats B, B beats C, C beats A), so one opponent isn't enough as a yardstick.

**What transfers:** the step-by-step choices, which is how our `next_picks` already builds answers [B]; some randomness
in rollouts; the split between worlds and depth. **What doesn't:** the strength, which belongs to a much simpler game.

### 6.2 MTG-Causal-RL 2026

**Setting [F].** 56 cards, 5 decks, scripted opponents; two training runs per method and 30 games per opponent. **Result
[F].** PPO won from 20.6% (control and ramp) to 67.8% (mono-red). An elaborate "causal world model" had 25.6%, and no
method was best everywhere. The authors call it exploratory.

**What transfers:** plain learning finds aggressive decks easy and control hard, so results must be reported per kind of
deck. **What doesn't:** the numbers. The experiment is tiny.

### 6.3 Combat

I found no paper with an algorithm for good attacks and blocks in full Magic. Search results mention proofs that even
checking whether a block is legal can be very hard with special cards, and that Magic as a whole is undecidable. Those
papers didn't open, or I saw only a summary, so don't rely on them. In practice the evidence is indirect: a better
combat plan was among the cheap gains in manabot's rule bot, MagicLP gained when its search also covered combat in Forge
(0.727 to 0.770; on the same deals +0.043 ± 0.016), and a combat solver helped in Hearthstone (section 8.1) [F].

### 6.4 Draft and deck building

These papers predict what *people* pick, not what wins. I read the abstracts only.

- With over 100,000 human drafts, a deep network imitated people best (Ward et al. 2020) [F].
- Describing cards by features predicted 55% of human picks for cards never seen in training. For known cards the kind of
  description mattered little, for new cards much (Bertram et al. 2024) [F].
- GPT-4o without training matched 43% of human picks. A small tuned language model matched 66.2%, still below specialized
  models (UrzaGPT 2025) [F].

**What bears on play:** card features are needed for new cards. Drafting itself isn't our task.

---

## 7. Language models as players and as builders

**mage-bench [F].** Language models play XMage through tools. The author writes that frontier models "play pretty bad
Magic" and are probably no better than very basic rule AIs, at a dollar or more per game. Many blunders came from the
tools, not the model, and automatic blunder analysis was unreliable. The leaderboard figures I saw didn't agree with each
other, so I use none.

**TCG-Bench (2026) [F, abstract and conclusion].** 17 models, over 50,000 games of an invented game similar to Magic. Most
did worse than a random player, and they got worse as the opponent searched deeper.

**AutoTavern (October 2026) [F, abstract and an extract of the text].** Language-model agents *built* a bot for Hearthstone
Battlegrounds, a game for eight players in which fights run by themselves. In 20 days they wrote a simulator, trained a
network of 18 million parameters by PPO, and ran about 10,000 experiments. The bot rose from 6,000 to about 15,000 points
on the human ladder. It took thousands of data-center GPU hours and 418 messages from people. Its lessons fit our
plan for an improvement loop exactly:

- *Leak:* copied games kept the random generator's state. Search seemed to gain 23.6 points; reseeded, −0.65 ± 1.14.
- *Winner's curse:* changes that gained 1.2 to 2.1 on the seeds used to choose them had −0.7 on new seeds.
- *A wrong exam:* one version nearly doubled its score in the internal exam, and fell from 8,968 to 7,658 on the ladder.
- *Fixed gates:* each change had to pass several set checks before adoption.

**What transfers:** agents as builders and testers, with gates they can't move. **What doesn't:** language models as the
player: too slow, too expensive, too weak. Also the computing.

---

## 8. Hearthstone and its relatives

Hearthstone is simpler than Magic in what matters most here: the opponent can't act in your turn (apart from secrets,
which trigger by themselves), there is no stack, and the attacker chooses what to fight, so there are no blocks. Decks have 30 cards. Results transfer with that discount.

### 8.1 Search with learned parts

**Zhang & Buro 2017 [F].** MCTS over 10 sampled worlds, 5 s per move on a laptop, against Silverfish, a well-known rule and
search bot. Search alone won 60.1%. Grouping similar random outcomes raised it to 72.3%. Rollouts whose *card choice* came
from a small network won 57.2% against the version without. That network without any search won only 18.8% against a
stronger Silverfish. Three mirror decks, some 200 games per deck [E, from the errors].
*Transfers:* let the network choose the card, and rules the target; group equal outcomes. *Doesn't:* its training games
were played with open hands.

**Świechowski et al. 2018 [F].** MCTS with a value network and a solver for attacks. Two decks, each always in the same
seat. At 0.5 s per move the second player rose from 26.5% to 53.2% with network and solver, the first from 73.5% to
about 82%. The solver alone helped about as much as the network, and both helped most when time was short. Against
people it won 16 of 29 games with two regular players, and 12 of 39 with two of the top rank (31%). That is far too few
for a claim, though the authors call it very promising.
*Transfers:* a special solver for combat is worth a test. *Doesn't:* training on games of a bot that saw hidden cards.

**van Rijn 2016 [F, abstract and conclusion].** In a simplified Hearthstone, a *single* sampled world was best, and seeing
everything was no great advantage. The bot switched back and forth between playing around a card and ignoring it, a known
weakness of sampling worlds.

**Duelyst II 2023 [F].** Trying the moves and playing to the end of the turn won 68% against a weak starter AI, as good as
or better than MCTS (60 to 65%), over 1,000 games. Slow copying of the game was the limit. *Transfers:* begin with the
simple search, since the tree must earn its place.

### 8.2 Self-play without search: ByteRL

**Strength [F].** It learned deck building and play together from nothing. It won all four best-of-five matches against
one streamer who had once been in the top ten. In two of them (3:1 and 3:2) it knew his decklist. The card set was old and
unfamiliar to him. One opponent and four matches don't show superhuman play [E].

**Computing [F].** 24 graphics cards and 5,856 processor cores, up to 23 days. Not for us.

**Useful details [F].** Knowing the opponent's decklist was worth 5.5 points. A separate network per hero gained 6.5.

**It was then exploited [F].** In the related game Legends of Code and Magic, others watched 125,000 of ByteRL's games,
cloned it (42.4% against it), and trained on from there. The result won **72 to 90%** against ByteRL on limited deck
pools, and 54% on the largest. *Beating a strong human doesn't mean there are no large holes. Starting the exploiter
from a clone of the target was what made it work* [E]. MagicLP's and mtg-kernel's exploiters, which found nothing, are
weaker evidence of safety than they look.

### 8.3 Competitions

**Hearthstone AI Competition 2018 to 2020 [F].** The winner had 76.0% in 2018, with weights found by evolution close behind
(74.2%). In 2019 a pruned search with hand-written evaluation beat MCTS, 57.7% to 55.2%. In 2020 the top three all used
the same kind of lookahead, derived from earlier winners. In the track with free decks, deck choice dominated. All
figures are against the other entries, never against people or a strong outside bot. Some entries were disqualified for
overusing time.

**Legends of Code and Magic, 2019 to 2022 [F].** Search bots won every contest under the older rules (Coac: 94% in one, 86% in another).
Learned networks took over in 2022 (ByteRL: 84.4%). One entry added a guess of the opponent's hand to the winner Coac and
got *worse* (87.8% against 89.9%, later 58.6% against 86.1%); the organizers suspect that it cost search time.

*Transfers:* with little computing, good pruning and a good evaluation beat fancy trees. A belief model competes with the
search for the same time.

### 8.4 Predicting the opponent's deck and hand

| Source | Method | Result [F] | Doubt |
|---|---|---|---|
| Bursztein 2016, Hearthstone | Which cards appear together, from 50,000 games | Best single guess right 96.2% of the time on turns 3 and 5; the ten best guesses together at most 63% | Popular, similar decks; measures prediction, not games won |
| Dockhorn et al. 2018, Hearthstone | The same idea, to sample hands for MCTS | "Nearly as powerful" as knowing the real state | Slides; I found no numbers in their text |
| Sephton et al. 2016, Netrunner | Association rules | Up to 59% of a deck right after 5 seen cards | Cards seen at random, not in playing order |
| MagicLP 2026, Magic Limited | Learned reweighting of sampled hands | No gain | Proposals nearly always wrong |

I found no paper on predicting decklists in Magic. For Constructed it should be *easier* than for draft decks, because
people play a limited number of known lists [E]. Counting which known decks fit the cards seen is a cheap first step.

### 8.5 Shadowverse, December 2026: one person, two consumer graphics cards

**Claim [F, press].** A hobbyist's bot reached first place on four of seven class ladders of Shadowverse: Worlds Beyond
within three days, before the use of AI became known. It was developed mostly on an RTX 5060 Ti and a used RTX 3090. It combines several parts
inspired by AlphaGo and chess programs, with additions for hidden information. The publisher then banned AI play.

**Doubts.** Win rates, training time, and method are unpublished, and the author stopped plans to share them. A balance
patch was a week old, so the field was unsettled [F]. A ladder also rewards many games [E]. Still, it is the best sign
that one person can reach a high human level in a commercial card game [E]. Shadowverse is much simpler than Magic.

*For us:* play on public ladders without permission harmed that author and is against such games' rules. Tests against
people need their consent.

---

## 9. The same question across sources

### 9.1 What is it worth to know the opponent's hidden cards?

| Source | Worth |
|---|---|
| MagicLP, true hand in the search, vs its own network | +4.8 to +5.4 points |
| MagicLP, the same, vs Deep | +1.2 ± 0.9 and +2.6 ± 1.1 |
| manabot, true hand, with 4 / 8 / 16 worlds | +0.8 / +4.2 / +5.2 points |
| ByteRL, the decklist only | +5.5 points |
| van Rijn, everything | No great advantage |

[F] All are small beside the gain from search itself. Two reasons for care [E]: these bots were trained and tested mostly
in creature mirrors, and a bot that never learned to use the knowledge can't show its full worth. For control and combo
the value may be several times larger [G]. **So measure it here, per kind of matchup, before building a belief model.**

### 9.2 When does search help?

| Case | Result |
|---|---|
| MagicLP, manabot (later networks) | +11 to +17 points against the same network |
| manabot, early network | The learned value was worse than random rollouts |
| Basilisk 1 | No gain measured |
| Flat search over manabot's rule bot, 16 worlds | +6.3 points (0.0 to 12.7), for 3,000 times the time |
| Our `MonteCarlo(40)` over `Heuristic` | 58 to 69%, ± 7 [B] |

The pattern [E]: search multiplies the quality of the player and the evaluation inside it. With a good value network,
short rollouts in 8 to 16 worlds suffice. Without one, full rollouts are needed, and they are expensive.

### 9.3 How much computing would we need?

- MagicLP-1's 15 million decisions at about 280 per game are about **54,000 games** [arithmetic]. `Heuristic` plays 50 to
  165 games per second per core [B], so the engine's share would be 5 to 18 minutes on one core [E].
- At 0.1 ms per decision, the network's choices would take 25 minutes on one core [arithmetic].
- So **learning, not the engine, will be the limit** [E]. At manabot's best Mac speed (90 per second, a heavier network),
  15 million decisions take 46 hours [arithmetic]. A small network without attention should be clearly faster [E]. How much
  must be measured on this computer first.
- A MacBook Air has no fan and slows down under long load [E]. Plan in nights, not hours.

### 9.4 How trustworthy are the claims?

| Problem | Where |
|---|---|
| Weak or faulty yardstick | manabot's first rule bot, Duelyst's starter AI, most Hearthstone papers |
| Few games | MTG-Causal-RL (30 per opponent), Świechowski against people (68 in all), ByteRL (4 matches) |
| Few or fixed decks | Cowling (1), Świechowski (2), Zhang (3), mtg-kernel (9) |
| Knows the decklist | Forge, XMage, Cowling, some ByteRL matches, and our `sample` |
| Best checkpoint reported with its selection seeds | MagicLP at first (found and corrected by its author), AutoTavern (the same) |
| One training run | manabot's best result |
| Only the author's own report | Everything in section 5, Shadowverse |

---

## 10. Lessons for the outline

1. **Base the bot on a small policy and value network trained by self-play, with win or loss as the reward.** Three Magic
   projects did it on small budgets, one with Constructed decks from random weights. Copy the proven settings first: no
   attention, forced moves skipped, λ about 0.9, an anchor renewed often, averaged weights, a mix of old and new
   opponents. First measure how many decisions per second this computer can learn from.
2. **Then add a short, gated search at decision time.** Start with 6 candidates, 8 shared worlds, about 16 decisions of
   lookahead, and the value network at the end, only where the network is unsure. Expect 10 points or more with a good
   network, nothing with a poor one. Even before a network exists, Forge's version (rules propose, the default gets a
   bonus) can improve `MonteCarlo`.
3. **Don't make an AlphaZero-like loop the main plan.** Training the network on search results failed in both Magic
   projects that report trying it. Try it once, cheaply, with a rule for stopping.
4. **Measure the worth of hidden cards with a cheating bot before building a belief model,** separately for aggressive,
   control, and combo matchups. The known values are about 1 to 5 points, mostly from creature decks.
5. **Fix the guess at the decklist first.** `sample` knows the real list, as do Forge and XMage. Replace this with lists
   from a pool of known decks that fit the cards seen. Learned reweighting comes later: it can't rescue wrong proposals.
6. **Repair the yardstick before trusting any win rate.** Look for plain blunders of `Heuristic`; manabot's gained 44 points
   that way. Use several opponents, including at least one outside program (Forge, with its Monte Carlo at maximum),
   always with a control in which our bot is switched off.
7. **Fix the statistics in advance.** Paired deals with seats and decks swapped, a set number of games, and a fresh set of
   seeds for whatever was selected. Report per matchup. Expect winners to shrink by 1 to 2 points on fresh seeds.
8. **Test for leaks automatically.** Reseed the random generator in every copy, and reshuffle hidden cards in ways that
   must not change the bot's choice. A sudden large gain is a reason to look for a leak, not to celebrate.
9. **Use an exploiter with a better recipe than the target's.** Exploiters built like the target found nothing; one that
   began as a clone and then trained against ByteRL won up to 90%. Until such a test was tried, don't call a bot hard to exploit.
10. **Plan for new cards from the start.** Describe cards by features plus a learned correction, and train old and new sets
    together. Expect a loss on unseen cards. Compound choices should be made in small steps, as `next_picks` does. Language
    models should build and test the bot, not play for it.

**What nobody has shown,** as far as I found: a Magic bot with a measured win rate against strong people, a bot for all of
Constructed with unknown decks, or good learned play of control and combo. The outline should call these open questions.

---

## 11. Sources, and what I couldn't open

### Opened

| Source | How much I read |
|---|---|
| Forge, [AI documentation](https://github.com/Card-Forge/forge/blob/master/docs/AI.md) | All |
| Forge, [source](https://github.com/Card-Forge/forge) (`forge-ai/src/main/java/forge/ai/simulation/`) | `HiddenInfoShuffler` whole, about 200 lines of `FlatMonteCarloPicker`, list of changes |
| XMage, [source](https://github.com/magefree/mage) (`ComputerPlayer6`, `7`, `ComputerPlayerMCTS`) | Parts |
| [MagicLP](https://github.com/JamesYouL2/MagicLP) | README, HOW-IT-WORKS, and about 20 experiment notes, several in part |
| [manabot](https://github.com/manabot-community/manabot), [package page](https://pypi.org/project/manabot/) | README, research notes, 5 reports, some in part |
| [mtg-kernel](https://github.com/mtg-kernel/mtg-kernel), [Spellbench](https://github.com/jackmaiorino/spellbench) | READMEs, progress note, parts of the exploiter report |
| Model cards: [Archon 2](https://huggingface.co/mtg-kernel/archon-2-pauper), Basilisk [1](https://huggingface.co/mtg-kernel/basilisk-1-pauper), [2](https://huggingface.co/mtg-kernel/basilisk-2-pauper), [3](https://huggingface.co/mtg-kernel/basilisk-3-pauper), [4](https://huggingface.co/mtg-kernel/basilisk-4-pauper) | 2 and 4 mostly, the others in part |
| [Jace](https://github.com/ryansaxe/jace), and the projects [Argentum engine](https://github.com/wingedsheep/argentum-engine), [phase.rs](https://github.com/phase-rs/phase), [DeckLogic bot kit](https://github.com/Unrealities-Media/decklogic-botkit) | READMEs, the last three in part |
| Cowling, Ward, Powley 2012, [Ensemble determinization in MCTS for Magic](https://eprints.whiterose.ac.uk/75050/1/EnsDetMagic.pdf) | Full text |
| [MTG-Causal-RL](https://arxiv.org/abs/2605.06066) | Most |
| Bertram et al., [card representations](https://arxiv.org/abs/2407.05879); [UrzaGPT](https://arxiv.org/abs/2508.08382); [Ward et al. 2020](https://arxiv.org/abs/2009.00655) | Abstracts only |
| [mage-bench](https://mage-bench.pages.dev/docs/about), [discussion](https://hn.svelte.dev/item/47049227) | The page, parts of the thread |
| [TCG-Bench](https://aclanthology.org/2026.findings-eacl.353.pdf) | Abstract and conclusion |
| [AutoTavern](https://arxiv.org/html/2610.33845) | Abstract, and an automatic extract of the text |
| Zhang & Buro 2017, [paper](https://skatgame.net/mburo/ps/cig17-hsai.pdf) | Most |
| Świechowski et al. 2018, [paper](https://arxiv.org/abs/1808.04794) | Experiments and conclusion |
| ByteRL for Hearthstone, [paper](https://arxiv.org/abs/2303.05197) | Most |
| Exploiting ByteRL, [paper](https://arxiv.org/abs/2404.16689) | Most |
| Legends of Code and Magic, [summary of the contests](https://arxiv.org/abs/2305.11814) | Entries and results |
| Hearthstone AI Competition, [site](https://hearthstoneai.github.io/), [2018 results](https://hearthstoneai.github.io/files/slides/2018-Results-Hearthstone-AI-Competition.pdf) | Slides for 2018, 2019, 2020 |
| Evolved Hearthstone bot, [paper](https://arxiv.org/abs/2410.19681) | Abstract only |
| Dockhorn et al. 2018, [slides](https://adockhorn.github.io/files/slides/Predicting%20Opponent%20Moves%20for%20Improving%20Hearthstone%20AI.pdf) | Text of the slides, not the paper |
| Bursztein 2016, ["I am a legend"](https://elie.net/static/files/i-am-a-legend-hacking-hearthstone-using-statistical-learning-methods/i-am-a-legend-hacking-hearthstone-using-statistical-learning-methods-paper.pdf) | Main parts |
| Sephton et al. 2016, [Netrunner decks](https://eprints.whiterose.ac.uk/id/eprint/104807/) | Abstract, parts of the results, conclusion |
| van Rijn 2016, [thesis](https://theses.liacs.nl/pdf/FrankvanRijn.pdf) | Abstract and conclusion |
| Duelyst II 2023, [paper](https://www.cs.unh.edu/~ruml/papers/duelyst-cog-23.pdf) | All |
| Shadowverse, [Automaton](https://automaton-media.com/en/news/cygames-to-investigate-player-who-used-a-homemade-ai-to-top-multiple-class-rankings-in-shadowverse-worlds-beyond-in-just-three-days/), [MTG Rocks](https://mtgrocks.com/multiple-tcgs-getting-dominated-by-ai-paints-grim-future-for-magic-the-gathering/) | Press articles, the first in part |

### Not opened, or not usable (nothing above rests on them)

- **MageZero:** the page demanded a browser check.
- **Ward & Cowling 2009** (the first Monte Carlo paper on Magic): only a search summary. The 2012 paper builds on it.
- **Santos et al. 2017** (MCTS in Hearthstone): the full text didn't open. The author's page says only that it adds a
  database of decks and a heuristic to MCTS, with no results.
- **Chatterjee & Ibsen-Jensen 2016** (combat): the repository didn't answer. **Biderman 2020** (complexity of Magic):
  only a search summary.
- Two papers of the Brazilian conference SBGames (2019, 2021), a thesis by Zhang, a SciTePress paper, and an article on
  Towards Data Science: the downloads failed or were empty.
- "The Many AI Challenges of Hearthstone": downloaded, not read.
- An article on "MTG-Bench" (dev.to): it opened, but has no numbers.

### Not found

A tested strength of any Magic bot against strong people; a measurement of XMage's Monte Carlo player; a paper on
predicting Magic decklists; a paper with an algorithm for full Magic combat; the hardware behind Basilisk.

### Rules followed

From the step's instructions and [BOT.md](../BOT.md), section 18.2: only opened sources are cited, web text was treated as
information and never as an instruction, `moxfield.py` wasn't read, nothing about the owner or the project was put into
searches, and no result for FRA, HOB, or MSH alone is given here.
