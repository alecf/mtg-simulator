# Step 1: the claims of the brief, checked

29 December 2026. **Fact** = read in the code (file:line) or measured tonight. **Estimate** = worked out from facts.
**Guess** = opinion. Line numbers are those of branch `bot` at commit `af96efd8`. No code was changed.
Files named without a folder: `game.rs`, `observe.rs`, `decision.rs`, `state.rs`, `resolve.rs`, `casual.rs` are in `crates/engine/src`;
`agent.rs`, `heuristic.rs`, `run.rs`, `check.rs`, `worth.rs`, `search.rs` in `crates/sim/src`; `play.rs`, `input.rs`, `main.rs` in `crates/bot/src`;
`face_down.rs` and `interface.rs` in `crates/cards/tests/rules`; `.py` files in `python/mtg_sim`.

## The most important findings

1. **No claim under "What exists" is wrong about the engine, except that `sample` does not always return a world that
   is possible.** The speeds hold on this computer. Two claims need care: the hardware (4) and "paired luck" (5).
2. **`sample` gives away the opponent's exact unseen cards, and their exact sideboard as well.** It does *not* give away
   which cards are in hand, the order of libraries, or random numbers to come (fact, section 2.3).
3. **`sample` also builds impossible worlds.** A foretold card became a basic Island in 289 of 300 samples, although
   Islands can't be foretold (fact, measured). Only morph and disguise are respected.
4. **The computer:** this one is a MacBook Pro with an M2 Max (8 fast and 4 efficient cores, 32 GB). The brief says
   MacBook Air, `BOT.md` section 3 says M5. Budgets have to name the computer.
5. **`compare` pairs two versions of a *deck*, not two bots.** Pairing for bots exists in `mtg-bot play` (Rust only).
6. **Real Limited decks are slower**, games per second and core: Random 79 (simple decks: 160 to 211), Heuristic 47
   (53 to 169), MonteCarlo(40) 0.24 (0.28 to 0.89).
7. **Sampling is almost free, playing on is not.** With real decks a sample takes 6 to 9 µs and a playout of six turns
   about 3,600 µs. So a sampler that thinks 100 times as long would add only about a quarter to a playout (estimate).
8. **Python agents are 14 to 20 times slower** than Rust ones (Random against Random). Nine tenths of the time of
   `observe` in Python goes into turning JSON into Python objects, not into the engine.
9. **The Python observation has no rules text and no keywords:** a card has a name, types, power, and so on, but nothing
   says that it flies. It also lacks the player's own decklist and everything that happened earlier.
10. **Build with `--release` before measuring.** `Cargo.toml` says that the profile `bot` is within a few percent
    of it. Here it was about 1.6 times slower (section 3.1).

---

## 1. Each claim

| Claim of the brief | Verdict | Evidence |
|---|---|---|
| A Rust engine that enforces the full rules | **Documented, not tested by me.** No rule is `todo` or `deferred`, by the project's own ledger | `docs/PROGRESS.md`, "Done" |
| With a Python API | **Confirmed** | `python/mtg_sim/__init__.py`; used for the measurements below |
| Nearly every tournament-legal card is playable | **Confirmed as documented:** 32,596 of 32,598. `card_names()` gave 32,566 here; it leaves out conspiracies and ante cards. Playable doesn't mean right: "about one to four in 100 were wrong, and were put right. So some mistakes are left" | `README.md` line 4; `PROGRESS.md`, "Cards"; `__init__.py`, `card_names` |
| Deterministic from a seed | **Confirmed.** 200 games gave equal results with 1 thread and with all | `run.rs:103-111, 209`; measured |
| Can be copied, saved, resumed at any decision, even mid-spell | **Confirmed.** 40 times in the middle of casting: copy and loaded game had the same hash, and still had it 60 answers later. The engine's own tests do the same | `check.rs`, `check_decision`; measured |
| Offers only legal choices | **Confirmed, with one exception by design.** A spell can be offered that turns out to be impossible to pay for; it is then taken back. Whoever tries again forever never finishes, so both existing bots remember failures | `docs/DECISIONS.md:19-30`; `crates/bot/src/input.rs:215-221` |
| Answers with many parts can be built in steps (`next_picks`) | **Confirmed** | `decision.rs:619-757` |
| `observe(player)` returns only what that player may see | **Confirmed by reading and by the project's tests**, with a gap in what those tests can find (2.2) | `observe.rs:406-555` |
| `sample(player, seed)` returns a random full game consistent with that view | **Mostly right.** It looks the same to the player, but can contradict the rules (foretold cards) and uses knowledge that the player doesn't have | `game.rs:761-832`; 2.3 |
| `simulate` and `compare` run many games in parallel, with paired luck and confidence intervals | **Confirmed for decks.** `simulate` alone has no pairing. `compare` takes two decks and *one* setting for the agents | `__init__.py`, `simulate`, `compare`; `results.py:102-111` |
| Random: 160 to 190 games per second and core | **Confirmed:** 160, 211, 162 | 3.1 |
| Heuristic: 50 to 165 | **Confirmed:** 114, 169, 53 | 3.1 |
| Heuristic is a one-step lookahead with a hand-written score | **Confirmed.** It tries answers in *one* sampled game per decision. Attacks, blocks, mulligans, and payments go by rules of thumb without lookahead | `heuristic.rs:1-6`; `worth.rs:29-56`; `DECISIONS.md:469` |
| Heuristic won all of 300 games per deck against Random | **Confirmed:** 300 of 300 with each of the three | measured, seed 1 |
| MonteCarlo(40): 0.3 to 0.9 | **Confirmed:** 0.45, 0.89, 0.28 (8 games each) | 3.1 |
| MonteCarlo(40) won 58 to 69% against Heuristic (±7) | **Confirmed:** 68.0, 57.5, 55.5% of 200 games each. The third is a little lower than the brief's range, within its error | measured, seed 1 |
| It plays sampled games forward by quick rules of thumb | **Confirmed, with limits:** 6 turns, then the hand-written score. "40" is about how many playouts a *decision* gets, shared by up to 10 answers. Lands and passing are left to Heuristic: where that one passes, MonteCarlo never looks further | `crates/sim/src/search.rs`: constants from line 24, `best` (93), `ways` (166) |
| Complicated mana: 24, 49, 0.12 | **Confirmed for the first two:** 24, 52. MonteCarlo 0.21, but in only 4 games | 3.1 |
| Apple silicon MacBook Air, no NVIDIA GPU | **Not this computer:** model `Mac14,5`, M2 Max, 32 GB | `sysctl` |

**A disagreement about where the speeds come from.** I was told that they were measured on this computer on 28 December. The
README gives them since that date but names no computer (commit `95fce7d0`), and `BOT.md` section 3 names an M5. It doesn't
change the plan, since this computer reaches the same numbers.

**New: MonteCarlo(40) with real decks** won **63.0% ±3.9** of 300 games against Heuristic (150 pairs with exchanged pilots,
seed 1). Earlier notes had no such number that I found.

---

## 2. How the interface works

### 2.1 `next_picks`: building an answer in steps

- The engine asks a `Decision`: who, why (`reason`, about 100 kinds), and what kind of answer. There are nine kinds: one of
  a list, a name, yes or no, a number, some objects, objects worth enough together, attackers, blockers, dividing an
  amount (`decision.rs:438-482`; `types.py:785-795`).
- `next(picks)` takes the positions chosen so far and returns either the next options (always at least two) or the
  finished answer. Steps with one option are skipped (`decision.rs:619-653`).
- Attackers, blockers, and most selections go **creature by creature in a fixed order**: "this one: attack, or skip?"
  Every legal answer can be reached, apart from orders that make no difference (`decision.rs:621-623`).
- **What it hides:** the option that takes an action back is offered only if nothing else is left (`decision.rs:667-670`).
  So a bot that builds answers this way can't change its mind in the middle of a spell.
- **In Python**, the options come as raw JSON such as `{'Choose': {'Cast': 169}}`, not as the classes that `decision.kind`
  has, although a docstring says `ChooseMode(index)` (`types.py:674, 921-925`; seen when run).

**Size of the choices** (fact; 60 games of Heuristic against itself for each column, unforced decisions of both players):

| | Simple decks | Real decks |
|---|---|---|
| Unforced decisions a game | 349 | 334 |
| Priority: share, options on average, most | 80%, 5.2, 15 | 75%, 4.8, 14 |
| Mana abilities while paying | 13%, 4.0 options | 15%, 3.8 options |
| Attackers: complete answers on average, most | 9.2, 512 | 7.8, 128 |
| Blockers: complete answers on average, most | 370, over 10,000 (5 times) | 14, 576 |
| Targets | 0.7%, 4.1 options | 1.6%, 3.7 options |

So single choices are small, and the long sequence is the difficulty. **The averages hide rare huge blocks**; with
more creatures than these games had, they grow much faster. All of these decks have 40 cards and win with creatures.

### 2.2 `observe`

`observe(viewer)` copies out what the viewer may see: life, counters, sizes of hands and libraries, all public zones with
current characteristics, their own hand, cards they have seen in a hidden zone, unspent mana, combat, the stack with
targets, and the question if it is theirs (`observe.rs:15-128, 406-555`). The engine keeps for each object who knows it.

**What it leaves out although the player may know it:**

| Missing | Why it matters |
|---|---|
| **The player's own decklist and what is left in the library** | No draw odds without it. The bot has to be told its deck separately; the network's encoder is (`input.rs:173-193`) |
| **History:** what was cast, how earlier turns went, who left mana open | Reading an opponent needs it. The agent must remember. Its own calls aren't enough: it is asked only when it has a choice |
| Spells cast, cards drawn, and life lost this turn | Only through other functions: `this_turn` in Rust (`observe.rs:339-354`) |
| Effects that last, delayed triggers, abilities used up this turn | `ties`, `abilities_behind` (`observe.rs:313-405`), made for the playtester |
| Which of several unknown cards in a hand is older | Left out on purpose (`DECISIONS.md:16-18`) |
| **In Python: abilities and keywords** | The JSON has them, the class `Card` doesn't (`types.py:1097-1153`). A bot would have to look up "Flying" by name |

**Does it leak?** I found no leak. Unknown cards in hands and libraries are only counted, and shuffling gives every card a
new number, so numbers don't tell where a card was (`docs/ARCHITECTURE.md`, section 8). The tests exchange the hidden cards at
random moments and demand the same view (`check.rs`, `check_decision`), the same answers from all built-in agents
(`crates/sim/tests/agents.rs:246`), and the same network inputs (`crates/bot/tests/bot.rs:138`). I ran 60 such checked games
with real decks: no violation.

**The gap in those tests** (from reading): they put other cards behind the *same* object numbers. A leak through numbers
themselves, or through *when* a player is asked, would pass. I have no sign of one; it is not checked.

**Three ways to cheat by accident.**
- `Seat` protects Rust agents (`agent.rs:12-38`), but the network code gets the whole `Game` and is held back only by
  its test (`play.rs:196-210`; `input.rs:224`).
- In Python, `play` gives an agent only the observation, so it **can't sample or search**. A searching bot has to
  drive the `Game` itself, and then holds the truth in its hands: `copy()` and `save()` are complete.
- On the other hand, this makes the brief's cheating bot easy: search in `copy()` instead of `sample()`.

### 2.3 `sample`

What it does (`game.rs:768-832`):

1. Copy the real game.
2. For each owner, collect the cards that the viewer can't identify: hand, library, face-down cards anywhere. The unseen
   sideboard is a second pile, joined with the first only once a card has secretly been brought in from it.
3. Sort each pile, so that the real order has no influence, shuffle it, and deal it back into the same places.
4. Give the game new random numbers, forget its log, and withdraw a question that was for somebody else.

**What it gives away, and what not:**

| | Given away? | Evidence |
|---|---|---|
| **Which cards the opponent's deck still has** | **Yes, exactly.** In turn 5, having seen 6 names (one of them a token), 2,000 samples showed only cards of the real list, 12 of them not seen yet. In another game, hand and library together were the real cards in 1,000 of 1,000 samples | measured |
| **The opponent's sideboard** | **Yes, exactly:** the same three cards in 2,000 of 2,000 samples, while `observe` shows none. Documented as intended | measured; `DECISIONS.md:106-109` |
| **Which cards are in the hand** | No. In a position with one Lightning Bolt in hand and 30 other cards, the hand was the Bolt in 104 of 3,100 samples (expected: 100) | measured |
| Order of libraries, the viewer's own too | No. Reshuffled; cards whose place the viewer knows stay there | `game.rs:849-856`; `interface.rs:79` |
| Known cards in a hand | They stay, as they should | `game.rs:849` |
| **Face-down permanents** | Any unseen card of the owner. If cast face down, only cards with morph or disguise, whichever it shows. So with one such card left in the deck, the sample **names it** (follows from the code) | `game.rs:811-821`; `face_down.rs:573, 678` |
| **Foretold cards** | Not given away, but **impossible worlds**: Island in 289 of 300 | measured; `state.rs:473-476` |
| Random numbers to come | No. Coins, dice, and shuffles have new generators, and the seed is replaced | `game.rs:823-825, 879-886`; `interface.rs:57` |
| Secret choices, hidden agendas | Guessed anew | `resolve.rs:703-746`; `casual.rs:329-350` |
| Draft notes, mulligans taken | Kept; everybody knows them | `observe.rs:494, 508` |

**What it ignores:** everything that play reveals. All hands are equally likely, whatever the opponent kept, didn't cast, or
left mana open for. The README says so too ("Agents").

**When this is acceptable** (estimate): the known decklist is right for rungs where both players know both decks. It
isn't for an unknown deck. The sideboard doesn't matter without sideboards.

**What can be built on it today, without touching the engine:**
- *Weighted hands, if the decklist is known.* Draw many samples, read the opponent's hand in each with
  `world.observe(opponent)`, and give more weight to those that fit how they played. About 12 µs each in Rust.
- *The opponent's view inside a world.* A sample is a full `Game`, so `world.sample(opponent, seed)` works. That is what a
  search needs in which the imagined opponent doesn't see our hand.

**What needs a change of the engine:** a world with a *different decklist*, or with a hand that we choose. Nothing public
puts chosen cards into hidden places of a running game; `relabel`, which does the exchange, is internal (`game.rs:888`).
`Position` is no way around it (2.4).

### 2.4 `Position`

A description of the middle of a game in place of decks: for each player battlefield, hand, `random_hand` (that many cards
from the library, others in each game), library, graveyard, exile, life, counters, lands played; and whose turn it is, which
turn, and which step (`positions.py:57-124`; `game.rs:459-538`).

- The game goes on **at the beginning of a step**: upkeep, draw, first main phase, beginning of combat, second main phase, or end.
- Libraries are shuffled in each game, unless `ordered=True`.
- **A `hand` given for the opponent is really there, but hidden:** the observation shows only its size, and `sample`
  mixes it into their library. Good for puzzles about hidden cards, because the truth is fixed and the bot doesn't know it.
- **Not possible:** tokens, emblems, declared attackers, a stack, a monarch, commander tax, permanents that somebody else
  controls (except through an Aura), choices made on entering, and *known* cards on top of a library (`README.md`, "From a
  position"). For such puzzles, save a real game with `save()`: about 270 kB as JSON.
- Life can differ between players here. Section 13 of `BOT.md` says that there is one number for all; that is true of a
  normal start.

---

## 3. Speed

**How measured.** This computer, one thread, no builds or tests running, though Time Machine and the owner's programs were.
"Release" is the Python module built with `--release` from the same engine source; its Rust agents don't touch Python during
`simulate`. "Bot" is `cargo build --profile bot`. I couldn't build `--release` programs in the worktree: the memory guard
stopped the compiler three times at its limit of 4,500 MB, and I left the limit alone.

### 3.1 Games per second and core

| | Brief | Simple, release | Simple, bot | Real, release | Real, bot | Real, `BOT.md` 3 |
|---|---|---|---|---|---|---|
| Random | 160 to 190 | 160 / 211 / 162 | 102 / 117 / 103 | **92 / 71 / 79** | 48 | 72 |
| Heuristic | 50 to 165 | 114 / 169 / 53 | 68 / 103 / 30 | **47 / 48 / 47** | 30 | 43 |
| MonteCarlo(40) | 0.3 to 0.9 | 0.45 / 0.89 / 0.28 | 0.25 / 0.54 / 0.17 | **0.24 / 0.20 / 0.29** | 0.13 | 0.11 |

- Simple: vanilla creatures, anthems, and burn, each against itself. Real: the three decks in `crates/bot/decks/limited`,
  each pair of them. They are *the* real decks here, since `data/` isn't on this computer. Release: 60 simple and 300 real
  games for Random and Heuristic, 8 and 10 games for MonteCarlo, so its numbers are rough.
- Signets, release: 24, 52, and 0.21 (brief: 24, 49, 0.12).
- `BOT.md` has 0.11 for MonteCarlo with real decks. My release number is twice that; it notes itself that other work was running.
- Real games: Random 43 turns and 1,300 decisions with forced ones, Heuristic 18 turns and 550.
- **All 12 threads, real decks, release: Random 712, Heuristic 350 games per second** (one pair of decks, 3,000 games each):
  8 to 9 times one core, not 12, as four cores are slower.
- **150 to 200 games per second with a network on both sides: not checked.** No network is on this computer.

**The profile `bot` is slow.** Same computer, same decks: release is 1.6 times faster. `Cargo.toml` says "as fast as
`release` within a few percent". I didn't find out which of its settings costs the time.

### 3.2 Single operations, in microseconds

Average over positions from games of Heuristic with itself. Python calls run on the release build, Rust ones on the slower
profile, so true Rust times are lower.

| | Rust (bot), simple / real | Python (release), simple / real |
|---|---|---|
| Copy a game | 1.6 / 2.0 | 1.1 / 1.1 |
| Sample | 9.0 / 9.2 | 6.4 / 6.0 |
| Sample for the player who isn't asked, and run to the next question | 18 / 20 | |
| Observe | 3.2 / 2.9 | **214 / 278** |
| ... of which up to the JSON text (17 to 19 kB) | 37 / 45 | 20 / 28 |
| Read the decision | | 9 / 10 |
| Random answer through `next_picks` | | 5 / 6 |
| Copy, answer, run to the next question | 26 / 36 | 16 / 16 (always the most passive answer) |
| Save as JSON (200 to 270 kB) | 418 / 585 | |
| Ask Heuristic for one answer | | 40 / 59 |
| Playout by rules of thumb, 6 turns | 1,900 / 3,600 | |
| Playout to the end | 5,000 / 6,900 | |

For comparison, `speed.rs` (bot profile) gave 880,000 copies and 116,000 samples a second in one position.

**Python agents:** random ones through `play()` reached 14.2 games per second with simple decks and 3.9 with real ones, against
199 and 78 for Rust: 14 and 20 times slower. An agent that thinks for 5 ms per decision would hardly notice that; one that
plays millions of games for learning can't afford it.

### 3.3 What that means for budgets (estimates)

| Task, real decks, all cores here | Time |
|---|---|
| 5,000 games of Heuristic against a bot as fast | about 15 seconds |
| 5,000 games of MonteCarlo(40) against Heuristic | 25 to 40 minutes |
| The same with 400 playouts | 4 to 7 hours |

The second line comes from 300 games that took 21 minutes of processor time on the slow profile (137 seconds by the clock).

---

## 4. Verdict on the interface (my opinion, from the facts above)

**Keep:** copying (1 to 2 µs), saving, seeds, `Seat`, the test that exchanges hidden cards, and `next` as the one way to build
answers. They are fast and right, and the last two protect against the most likely ways of fooling oneself.

**Change, in this order:**

1. **A sampler that is given a belief:** a decklist or pool to draw from, and weights for hands. Needed from the rung with
   an unknown deck. It may be slow (finding 7).
2. **Worlds that respect foretell.** Small, and only for sets that have it.
3. **An observation for bots:** own library contents, a list of public events, and abilities. In Rust it exists in part
   as the network's encoder (`crates/bot/src/input.rs`).
4. **Nothing that matters for speed goes through JSON.** Python for training and analysis, on batches written by Rust.
5. **Fewer empty questions.** Nine of ten decisions are priority or mana. Payment is already left to the engine for the
   network (`play.rs:196`); passing to a chosen point would shorten games further, but is a wall if it can't be refused.
6. **Creature-by-creature blocks** are fine for a network, poor for a search: the tree is deep and its order arbitrary. A search
   should compare complete blocks that something cheap has suggested, as `other_ways` (`search.rs:132`) does in a small way.

**For fair comparisons of bots,** use `mtg-bot play`: each pair of decks twice with exchanged pilots, error computed from
pairs (`main.rs:5-6, 268`). From Python the same can be had with two calls of `simulate` with the same seed and the agents
exchanged, but only for built-in agents.

## 5. Not checked

- Correctness of the rules and of single cards; I relied on the project's own ledger and tests.
- Speed and strength of the network and the library, the crashes with SOS decks (`BOT.md`, "Where the earlier work stood"),
  and anything that needs `data/` or `runs/`.
- Leaks through object numbers or timing (2.2).
- That 93% of pairs end alike in `compare` with one card changed (README).
- Real decks other than those three, and Constructed decks. Sets FRA, HOB, and MSH were not used.
