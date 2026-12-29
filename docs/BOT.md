# The bot

How we intend to build the strongest Magic player we can. Nothing here is built yet. `BRIEF.md` ruled strong AI out
for the engine project; this is the later project it left room for. Everything else in it still applies.

This is the second version. The first one designed how the bot should think: a game plan with named fields, prices for
resources, stages of learning. Section 4 puts each of those ideas on trial, and most of them lose their place *inside*
the bot.

## 0. How to use this document

Much of this will turn out to be wrong, so it is made to be rewritten.

| Part | Sections | Changes |
|---|---|---|
| Goal and rules of evidence | 1, 2 | Rarely, and only by a decision of the owner |
| **Ideas on trial** | 4 | **After every experiment.** It is also the register of techniques |
| The bot, the gym, the training | 5 to 10 | When an experiment shows a part to be wrong |
| Order of work | 14 | After every gate |
| Registers: hypotheses, experiments, decisions | 15 to 17 | After every experiment |

**The one rule:** an experiment isn't finished until this file has changed. If a result contradicts a section, rewrite
the section and don't add a note below it.

**Where a claim comes from:** **[M]** measured here. **[P]** published by others, mostly read as extracted summaries
(section 19). **[E]** an estimate from other numbers. **[H]** a hypothesis, to be tested.

---

## 1. The goal

**Win as many games as possible.** One against one first, all formats in the end, against the best opponents we can
find.

Understanding Magic isn't the goal. It is what winning will demand, since nobody wins with a deck whose point they
miss. So we don't build understanding in, and don't grade it. We build a situation in which a bot that lacks it loses.

Two consequences that the first version got wrong:

- **Memory is allowed.** The best players know the cards, the decks, and the matchups by heart. A bot that knows a
  card from a million games should use that. Coping with new cards is a strength as well, but not a matter of purity.
- **Preparation counts.** Much of what a strong player knows about a game is worked out before it: which deck, what it
  is for, what the others bring. The bot may spend hours of computing on that (5.3).

| Level | Measured by |
|---|---|
| 0 Legal | done: the built-in agents |
| 1 Beats rules of thumb | clearly beats `Heuristic` and `MonteCarlo(40)`, with decks it didn't train on |
| 2 Beats other engines' bots | matches against the AI of Forge or XMage |
| 3 Good person | even with experienced Limited players |
| 4 Strong person | even with players who win far more than most |
| 5 Best | wins a fixed series against top players |

**How realistic?** Levels 1 and 2 have been reached on a desktop: MagicLP, 1.8 million parameters and 16 CPU cores,
wins 66% against Forge's AI [P]. Superhuman play with hidden information exists in Stratego, for under $8,000 [P], and
in fog of war chess [P]. For Magic, nobody we found has shown level 3 or more, and what we read of MagicLP doesn't
mention combo decks. Level 5 in one format is plausible. Level 5 in all of them is open research.

---

## 2. Rules of evidence

### 2.1 The bitter lesson, used honestly

The lesson, in short: methods that get better with more computing, which are learning and search, have beaten methods
that build in how people think. Built-in knowledge helps at first, then becomes a ceiling, and its upkeep takes the
time that the general method needed.

Two things keep it from being the whole answer here:

- **We don't have endless computing.** KataGo reached the strength of an earlier Go program with about 50 times less
  of it. Most of its improvements were general, but inputs made for Go were worth a factor of 1.55, and predicting who
  owns which point, 1.65 [P]. Knowledge can buy a factor. It rarely raises the ceiling.
- **Nothing is free of knowledge.** The engine, the list of legal choices, and the decks we train with are all ours.
  The question is *where* knowledge goes.

### 2.2 Shape the gym, not the brain

| Where knowledge goes | Allowed? | Why |
|---|---|---|
| **The world:** rules, decks, opponents, where games start | Yes, freely | more computing makes more of it |
| **The structure of the problem:** order of cards in hand doesn't matter, what is hidden stays hidden, one's win is the other's loss | Yes | true, not an opinion |
| **Facts the engine knows:** legal choices, spells cast this turn, who dies in this combat | Yes, if it pays for its time | exact, only saves learning it |
| **Opinions:** what a plan is, what matters, which role to play, in which order to learn | **Only after it has beaten the plain version** | this is where the ceiling comes from |

### 2.3 The burden of proof

The **plain version** is the starting point of everything: one network, everything visible as input, winning as the
only reward, playing itself. Whatever we add has to beat it.

**The crutch test.** With and without the addition, the same total computing including what the addition itself costs,
at least three runs each, at two sizes: small, and four times as large.

| Its lead at the larger size | Verdict |
|---|---|
| holds or grows | keep it |
| shrinks | a crutch: use it early, and plan its removal |
| there is none | out, however sensible it sounds |

### 2.4 Defaults, never walls

The bot may have shortcuts, but must be able to overrule each of them. An option that we removed because it is "never
right" is a game that it can't win.

**The walls that stand today** are all in `is_offered` and `is_payment` of `crates/bot/src/play.rs`. Each was put there
for a measured reason, and each has to go or be shown harmless in phase 1:

| The bot can't | Why it is there | What it costs |
|---|---|---|
| choose which mana pays | the engine's autotapper does it | plays that need a certain land left, and all decks with rituals |
| make mana while nothing asks for it | was two of three decisions, nearly always useless | mana before a spell that empties one's hand or lands |
| begin the same spell a fourth time in one step, after it was taken back three times as unpayable | a player that is losing learned never to finish the game | nothing known |

---

## 3. Where we stand

Measured on 29 December 2026 on an Apple M5 (4 fast and 6 efficient cores, 32 GB), by processor time. The second column
is from a quiet computer; the first and `MonteCarlo` were measured while other tests ran, and are likely better.

| Per core [M] | Simple decks (`README.md`) | Real Limited decks |
|---|---|---|
| `Random`, games per second | 160 to 190 | 72 (games of 43 turns) |
| `Heuristic` | 50 to 165 | 43 (games of 18 turns) |
| `MonteCarlo(40)` | 0.3 to 0.9 | 0.11 |
| Turns per second, `Random` | | about 1,400 |
| Decisions of a game, both players, without forced ones | | 220 to 410 (6 games) |

- Of 1,855 decisions in those 6 games, **73% were about priority**, with 4.5 options on average, and 18% about mana.
  Single choices are small. Their sequence is long.
- **With a network on both sides, all cores together: 150 to 200 games per second** with real decks.
- The time of the engine is spread thinly: nothing in the profile stands out, so there is no quick gain left.

**A combo deck as a test:** 62 cards, no creatures, 24 cards that replace themselves, 8 rituals, Pyromancer Ascension,
and Banefire, Empty the Warrens, and Grapeshot to win [M].

| Pilot | Opponent | Result |
|---|---|---|
| `Heuristic` | does nothing | wins on its own turn 25 on average (1,000 games) |
| `Heuristic` | a simple red deck, also `Heuristic` | **wins 0.6%** (1,000 games, 95% interval 0.3% to 1.3%) |
| `MonteCarlo(40)` | does nothing | wins on turn 21 on average (16 games) |

In 300 games against nobody, `Heuristic` **didn't cast a single ritual**. It is the bitter lesson in small: `worth.rs`
is our opinion of what matters, and this deck is outside of it. Looking further ahead with the same opinion hardly
helped.

---

## 4. Every idea on trial

**Keep**: in the plain version. **Change**: in it, in another form. **Tool**: not in the bot, but useful to us. **Earn
it**: has to win the crutch test. **Out**: dropped, with the reason. Nothing is deleted.

### 4.1 Inside the bot

| Idea of the first version | For it | Against it | Verdict |
|---|---|---|---|
| **A game plan with named fields** (routes, needs, posture) | readable; could guide a bot that explores badly | a bottleneck: the bot can only think what we made a field for. Its errors are passed on, and it is trained for something other than winning | **Out.** The whole decklist goes into the network. The plan is whatever it makes of that. Returns only on the last rung of section 7 |
| **Reading what cards want and provide** | exact, costs no training | our theory of synergy. Misses what needs several steps, and combinations nobody thought of | **Tool**, at most for proposing decks to train with |
| **Prices** of a card, a turn, a point of life | nice to look at | the answers come from the bot's own value model, so it can't learn anything from them that it doesn't know | **Tool** for finding errors |
| **Counted quantities as inputs** | some can't be seen on the board at all | a list chosen by us grows, and hides what we forgot | **Change.** Three kinds, see 5.2: state is a must, calculations have to pay for themselves, opinions are out |
| **Cards only by definition, never by identity** | works with new cards | gives up memory. MagicLP uses card features *plus* a learned correction for each card [P], and its specialist beats its generalists on its set | **Change.** Both, with the correction left out at random in training, so that the bot can do without it |
| **Sums over objects, no attention** | fast; attention brought MagicLP nothing [P] | true at its size and with its decks. A combo is about how cards interact | **Keep** as a start, with one look from the position at the whole deck. Test again at each larger size |
| **Beliefs as a part of their own** | people think that way | a network that sees what happened can do this inside. MagicLP gained nothing [P] | **Earn it.** First as an extra output with a true answer: self-play knows the hidden hand |
| **Value model with extra outputs** (length, final life) | true answers for free; worth a factor of 1.65 in Go [P] | extra outputs for hand and next action did nothing for MagicLP [P] | **Earn it.** Early and cheap to test |
| **Rules that answer trivial decisions** | 73% of decisions are about priority | "trivial" is an opinion, and a wall | **Change.** Only forced choices are skipped. For the rest the network has to be fast |
| **The engine's autotapper pays** | saves most of the 18% of decisions that are about mana | which mana is left decides games with rituals | **Change.** Default, with "pay by hand" as an option that the bot can choose |
| **Deliberately small network** | many games | may only be right for little computing | **Change.** Measured, not decided (section 9) |

### 4.2 How it is taught

| Idea of the first version | For it | Against it | Verdict |
|---|---|---|---|
| **Six stages of learning** | sounds like how people learn | our guess at the order. Each change of aim makes it forget, and each stage needs its own tuning | **Out.** One run, one aim. Difficulty adjusts itself (section 6) |
| **Reward for progress toward a plan** | speeds up learning; in theory it doesn't change the best play | in practice it has weights, thresholds, and a schedule, all ours, and gets exploited | **Out.** Win or lose |
| **Practicing goals** ("nine spells this turn") | explores where winning is too rare to learn from | the list of goals is ours, and most of what is practiced never wins | **Earn it.** Rung 4 of section 7 |
| **Starting close to the win** | turned a hopeless search in one Atari game into a record; failed in two others [P] | positions we build teach our combos | **Change.** Start from the bot's *own* wins, some steps back. Rung 2 |
| **Decks built around an idea** | random piles teach nothing | our ideas only | **Change.** Real decks, changed at random, chosen by how much is learned from them (6.1) |
| **Imitating people** | sensible play at once | 17lands has no order and no targets, only Limited, and people are a ceiling | **Tool.** Decks, and a yardstick. Rebuilding whole games is out unless a warm start proves to matter *and* `Heuristic` is too poor for it |
| **Copying `Heuristic` first** | MagicLP's early runs from nothing failed, those from a copy worked [P] | it never casts a ritual, so a copy hardly ever tries one | **Change.** Short, with a floor under the chance of each option. Always beside a run from nothing |
| **Player skill as an input; human weight fading by a schedule** | | more knobs for something that disappears | **Out** |
| **Error book sorted by pattern** | aims at weaknesses | the patterns are ours | **Change.** Practice more where the bot was most surprised. In another field, choosing levels that way brought 76% [P] |
| **A list of patterns to teach** | a check that nothing is missing | teaching to the list | **Out** of the process |
| **A league of opponents** | guards against going in circles | no gain for MagicLP [P]; costs games | **Earn it.** Start with a few past versions |
| **Language models as builders:** find bugs, run experiments | built a bot near the top of Hearthstone Battlegrounds [P] | will fool any exam that can be fooled | **Later**, once the exams are solid. It is a way to use computing, and so on the right side of the lesson |

### 4.3 How it is judged

| Idea of the first version | For it | Against it | Verdict |
|---|---|---|---|
| **First gate: judging boards of unseen sets** | tests whether patterns carry over | we would go on to self-play whatever came out. A gate that changes nothing isn't one | **Out** as a gate |
| **Whole sets never trained on** | shows memory against understanding | costs strength for good | **Change.** Each new set is an exam on the day it appears, and training material the day after |
| **Agreement with strong people** | tells direction early | rewards being human, and punishes being better | **Tool**, up to level 3 |
| **Puzzles** | exact | easy to train for by accident | **Tool:** an alarm when something breaks. Never chooses between versions |
| **Subtracting luck from results** | far fewer games | between bots, 10,000 games take about a minute | **Later**, for games against people |
| **Plan tests** (the wrong plan, no plan) | shows whether the deck is understood | | **Tool.** Show the bot the wrong decklist: if it plays as well, it ignores its deck |

### 4.4 Two large ones

**One bot for everything?** The first version wanted a single bot that plays each deck. The strongest player isn't
that. It is a broad base that then *practices* for one deck and one field (5.3). In MagicLP, the bot for one set beats
those for six and fourteen sets on it, 55 to 45 and 53 to 47 [P].

**Search.** Not now: that stands. But it has to be said plainly what this means for a goal of best play. Search is one
of the two things that turn computing into strength, and both superhuman bots for games with hidden information that
we looked at use it while playing [P]. In one study with the board game Hex, ten times more training could be replaced
by about fifteen times more thinking [P]. The first version wanted to decide by sorting mistakes, which is again our
opinion. Better: **measure the exchange rate** once there is a good bot (9.3). Until then it only means that copies of
the game stay cheap and that the value model can judge any position.

---

## 5. The bot

### 5.1 One network

```
  my whole deck ────────┐
  cards still in it ────┤
  the board, all zones ─┤                       ┌──► a score for each legal option  ──► play
  what has happened ────┼──►  ONE NETWORK  ─────┤
  what I know of theirs ┤                       ├──► chance of winning
  the options now ──────┘                       └──► extra outputs, if they earn their place
```

- **Nothing between input and choice has a name that we gave it.** If the bot needs a plan, it will form one, because
  the deck is in view at every decision and only winning is rewarded.
- **Options are scored, not numbered.** The network scores what `Decision::next` offers. New cards need no new
  outputs.
- **Reading the deck costs almost nothing.** Cards and decks are read once and stored. At each decision, only what
  changed is read again.
- **To look inside** we train small readers beside it ("how many turns does it think it has?"). They never feed back
  into it.

### 5.2 Inputs

| Kind | Examples | Rule |
|---|---|---|
| **State that the board doesn't show** | spells cast this turn, land played, cards drawn, what was revealed, what happened in which order | **Must be in.** Without it, no network can play well |
| **What the engine can calculate** | what can be paid for, who dies in this combat | in if it wins the crutch test, *including* the engine's time for it |
| **Opinions** | tempo, role, threat, "is a combo deck" | never |

- **Cards:** the definition, read by a small network once per card, plus a learned correction for each known card. The
  correction is left out at random. New cards simply don't have one.
- **The opponent's deck:** shown fully, partly, or not at all, at random. So one network plays with open decklists, in
  known fields, and blind.
- **History:** the last events in order, as a first try. Whether a memory over the whole game is worth its time is
  open. In Stratego it wasn't [P].

### 5.3 Before the game

Four things that a strong player does before sitting down, and what they are here:

| Player | Bot | When |
|---|---|---|
| Years of practice | training on many decks | once, always going on |
| Studying a list | reading the deck into the network | at the start of a game, in a moment |
| **Testing for an event** | **more self-play with this deck against the expected field** | **hours before a match** |
| Choosing what to bring | playing many decks against the field, and taking what wins most | days before |

The third is where understanding a strange deck may come from when the broad training wasn't enough: the bot doesn't
have to see through a new combo at a glance if it may practice for an hour. It is also the easiest to test (G7).

### 5.4 During the game

- What the deck wants and what the board demands meet in the same network, at each decision. Nothing has to be handed
  over, and no plan has to be kept or revised by a rule.
- Hands, mulligans, scrying, sideboarding, and draft picks are decisions like the others, and get no systems of their
  own.
- Between games of a match, what was seen stays in the input.
- Later perhaps: thinking time (9.3).

---

## 6. The gym

This is where our knowledge of Magic belongs. The bot becomes what its games demand. **If a kind of deck, opponent, or
trick doesn't occur, or never wins, the bot won't learn it, whatever its design.**

### 6.1 Decks

| Source | Gives |
|---|---|
| **Game data of 17lands, all 38 sets** | the real decks of a very large number of games. The best thing in it for us: what people really bring |
| **Constructed lists** | decks that aren't fair. Needs a source that allows it |
| **Changed decks** | a few cards exchanged, kept if they win or if something is learned |
| **Decks from all cards** | later, against memorizing |

- **Not chosen by us.** Decks and pairings come up more often the more the bot was surprised in them, and the longer
  they weren't played. A share is always drawn evenly, so that nothing disappears.
- **Hopeless pairings teach little.** Where one side wins 95%, play fewer.

### 6.2 Opponents

Mostly the current version against itself. About one game in five against an older one. Exploiters, trained only to
beat the current one, as an exam first, and as opponents if they find something.

### 6.3 Difficulty that adjusts itself

A deck that loses every game teaches nothing, and a beginner with a combo deck loses every game. So a part of the
games has a handicap: an older opponent, or a different starting life, set by itself so that both sides win about
half. As the bot improves, the handicap disappears without anybody deciding it.

### 6.4 Where games begin

Mostly at the beginning. Some from the middle of the bot's own games, chosen like decks: where it was surprised.
**Such starts are marked in the input,** because they give away something about hidden cards [P].

---

## 7. The hard case: decks with one strange way to win

The question that decides how much of our thinking the bot needs. The plain version may fail here, for reasons that
are well known:

- **The reward misleads.** A ritual without a finisher makes a game worse. So does milling yourself, or giving the
  opponent life. Early on the bot learns, correctly, not to do that.
- **Many right steps in a row.** If each of ten steps is tried rarely, all ten together never happen.
- **A poor win hides the good one.** Two goblins on turn four win now and then. That is enough to stop looking.

**The ladder.** Each rung has more of our ideas in it than the one before. Start at the bottom, give each the same
computing, and **stop at the first that works.**

| Rung | What is added | How much of it is our opinion |
|---|---|---|
| **0** | nothing: the plain version, with such decks among the others | none |
| **1** | difficulty that adjusts itself (6.3) | none |
| **2** | starts from the bot's own wins, some steps before the end, going back as it succeeds | hardly any |
| **3** | extra outputs: how many spells, cards, creatures there will be some turns from now | which things are predicted |
| **4** | practicing goals about such numbers, with failed tries counted as tries for what was reached | which goals |
| **5** | plans from reading the definitions, as goals for rung 4 | the whole theory of the first version |

**What "works" means:** at most 5 points behind a bot trained for a long time on that deck alone, against the same
opponents, with several decks that weren't used for development. The deck of section 3 is for development only.

**If even the specialist fails** with a deck, the broad bot isn't at fault. Then the ladder is climbed for the
specialist first, since that is cheaper.

The owner's examples (emptying your own library, giving the opponent life, two decks with the same cheap spells and
opposite aims) are good test cases for exactly this. They say what must come out, and not how.

---

## 8. Training

- **Reward:** 1 for a win, 0 for a loss, half for a draw. Nothing else. No discount for time.
- **Method:** plain policy gradients with a brake (each update may change play only so much), and a pull toward
  variety that becomes weaker. In a comparison of over 7,000 runs, such methods did at least as well as those made for
  hidden information [P].
- **Credit over long games:** a game has 200 to 400 decisions. The value model carries the result back. Its quality
  decides how fast anything is learned, so it is the first place to look if learning is slow.
- **Decisions aren't equal.** Most are "pass". Learn more from the surprising ones: the Stratego bot used only the
  most telling quarter, and each round took 2.5 times less time [P].
- **A value model that sees everything** may help in training, since it only judges. It never plays. Earn it.
- **Settings to start from** are those that MagicLP published for Magic [P]. Search for better ones only by the runs
  of 9.1.
- **From nothing or from a copy:** both, side by side, at each larger size, until one wins clearly.

---

## 9. Computing

If the lesson holds, this section decides more than section 5. **The plan is good if ten times more computing would
make the bot much better without any new idea.**

### 9.1 A ladder of sizes

Train at 1, 4, and 16 times the computing, with networks of three sizes, before any clever idea. In Hex, strength grew
evenly with each factor of ten, and small runs predicted larger ones [P]. If that holds here, we get:

- a forecast of what more computing would bring, before paying for it
- the right size of network for each budget
- a line that each new idea has to lift, and not only a point

If strength stops growing, no idea about Magic helps until we know why.

### 9.2 Games per second come first

| Games with real decks and the small network | |
|---|---|
| On this Mac, all cores, playing only [M] | 150 to 200 games per second, **13 to 17 million a day** |
| Learning from them [M] | takes about as long again as playing, so **half of that in training** |

For comparison: the Stratego bot needed about 160 million games [P], so about three weeks here at this rate, if a
game of Magic teaches as much. An early version of MagicLP trained for about 12.5 hours on 16 cores [P].

1. **Stay in Rust** for everything that happens at each decision. Today, Python agents go through JSON.
2. **Ask the network for many games at once.**
3. **Make the engine faster with real decks.** Profile first. It may be worth more than any idea in section 4.
4. **Rent processor cores before graphics cards.** With a small network the games are the bottleneck, and they run
   side by side without limit.

Judge everything by **strength per hour**, never by strength alone.

### 9.3 Training or thinking?

At the end of phase 3, measure once: how much does the bot gain by thinking longer, with the simplest method there is,
and how much by putting the same computing into training? Until then we don't build or design a search. After it, the
number decides and not a feeling.

---

## 10. Data from people

Its part is smaller than in the first version, because it can't teach the best play. Still a good starting point,
above all for decks.

| Files of 17lands [M] | Number | Sets | Premier Draft files, packed | For us |
|---|---|---|---|---|
| **Game data** | 143 | 38 | 1.8 GB | **decks to train with**; a warm start for reading decks; how strong a deck is with people |
| **Replay data** | 115 | 30 | 11.2 GB | a yardstick up to level 3; which hands people keep |
| **Draft data** | 76 | 37 | 5.8 GB | drafting, much later |

- **Game data** has one row per game: deck, sideboard, opening hand, cards drawn, result, and how often the player
  wins. **Replay data** adds what each player did in each turn, without the order, most targets, and the opponent's
  hand.
- **For phase 1, the game data of one set is enough:** about 60 MB.
- Licence: CC BY 4.0. Name the source. Their guidelines (read on 29 December 2026) ask not to scrape the site, and
  welcome the use of these files. The owner allows any amount that training needs.
- `python -m mtg_bot.data FDN DSK` fetches a set once and takes 1,000 decks from it at random, one per draft: half to
  train with, half only for exams.

**A warm start from game data** (guess a hidden card of a deck; predict the result from deck and hand) is cheap and
has the right form: general, no opinions, and more data makes it better. It has to win the crutch test like everything
else.

**Traps:** cards drawn in long games look better or worse because of the length. Kept hands were chosen. Good players
draft better decks. Rows of one draft belong together: never split them between training and test.

---

## 11. Exams

**What chooses between versions is only this:** games won against a fixed group of opponents, with decks it didn't
train on, averaged over decks, with the worst tenth of the decks shown beside it. The rest is for finding errors.

| Exam | Chooses? | Asks |
|---|---|---|
| **The fixed group:** `Heuristic`, `MonteCarlo(40)`, chosen past versions, later the bots of other engines | **yes** | stronger? |
| An exploiter with fixed computing | from phase 4 | how much can a specialist win against it? |
| **The newest set**, before training on it | no | does it cope with new cards? |
| The wrong decklist | no | does it use its deck? |
| Puzzles, agreement with people, looking inside | no | is something broken? |
| **People** | phase 4 | the goal |

- **Games are cheap, runs are not.** Between bots, ±1 point takes 9,604 games, which is about a minute. But two runs
  that differ only in the seed can end several points apart. So: at least three runs before believing a difference,
  and no conclusion from one.
- **Both seats:** the same decks and shuffles with seats swapped.
- **Against people:** decks given to both, seats swapped, a protocol fixed before. 400 games are needed to show a true
  55%, and fewer if luck is subtracted. Start with the owner in the playtester. Let them play the same version often:
  finding holes is the purpose.

---

## 12. Known traps

The usual ways in which such projects fail, and how each would look here.

| Trap | Here | Guard |
|---|---|---|
| **A measure becomes the target** | better at puzzles, worse at Magic | only the fixed group chooses, and it gets new members |
| **Something leaks** | numbers of objects, order of a list, or shared luck give away hidden cards. A Hearthstone bot seemed 23.6 points better because of copied luck [P] | exchange what is hidden: each decision has to stay the same. The engine tests its own agents that way |
| **The world is exploited** | one wrongly made card wins everything | look at the ten strangest cards each week. Strange means a bug until shown otherwise |
| **Going in circles** | beats the last version, loses to the one before | play against all past versions |
| **Variety dies too early** | always the same opening, options with no chance at all | watch it as a number. Weaken the pull more slowly |
| **It learns to pass** | most decisions are "pass", so a network that always passes looks right most of the time | learn from surprise, judge by wins |
| **A copy inherits blindness** | rituals are never tried | floor under each option, a run from nothing beside it |
| **Fitting to the opponents** | wins against one bot only | new opponents, exploiters |
| **Forgetting** | new sets push out old decks | always an even share of all decks |
| **Learning from chosen data** | 17lands: who played, which hands were kept | use it for decks, not for what is right |
| **Luck of the seed** | an idea looks good once | three runs |
| **Knobs** | each idea brings settings that need tuning | count them as its cost |
| **Growing complicated** | ten ideas, each a little useful, nobody knows which | twice a year: take each out, one by one |
| **Falling for one's own plan** | this document | the crutch test, and section 0 |

---

## 13. What the engine needs

| Need | Why | Phase |
|---|---|---|
| A profile with real decks, and what follows from it | games per second decide everything | 0 |
| An agent with a network in Rust, for many games at once | without it no self-play | 0 |
| State that the board doesn't show, in one go: counts and the last events | 5.2 | 0 |
| "Pay by hand" as an option beside the autotapper, in simulations | defaults, never walls | 1 |
| Starting from any moment of an earlier game | copies and saving do this already. Needs an archive | 2 |
| Different starting life for each player | handicaps (6.3). There is one number for all today | 2 |
| Matches with sideboards | Constructed | 4 |
| "Do this 40 times" | loops cost a decision for each step today (`DECISIONS.md`) | 4 |
| Worlds that don't know the opponent's deck | `sample` shuffles their real cards. Matters only for thinking ahead | only if 9.3 says so |

General functions only, nothing special for the bot, a tag and a test for whatever touches a rule, and `./verify` as
always. **An error in the engine becomes a strategy.**

---

## 14. The order of work

Phases are for *us*: what we build, and how large. The bot has one aim from the first day to the last. Gates have
fallbacks, and no phase is repeated with more hours in the hope that it helps.

### Phase 0: The machine
*Nothing about Magic strategy. Most projects like this one die of errors here.*

- Profile the engine with real decks. Network in Rust, many games at once. Exams, leak test, speed measured each
  night.
- **Tiny problems with known answers:** a deck of lands and burn, whose fastest win can be worked out. Two equal decks
  have to end at 50%.
- **Gate:** tiny problems solved, no leaks, at least 100 games per second with real decks and a network on this Mac.
- **Fallback:** too slow: engine first, before any training. Tiny problems unsolved: there is a bug. Don't go on.

### Phase 1: The plain version
*As dumb as possible, to have something that every idea must beat.*

- Decks of one set from the game data. Win or lose. Itself and a few past versions. From nothing and from a copy.
- **Gate:** at least 75% against `Heuristic` and 60% against `MonteCarlo(40)` with decks it didn't train on, and still
  getting better.
- **Fallback:** look in this order: errors, value model, variety, speed, size. Not: new ideas about Magic.

### Phase 2: The hard case
- Section 7, from the lowest rung. Unfair decks among fair ones.
- **Gate:** at most 5 points behind specialists, with unfair decks that weren't used for development. No loss with
  fair ones.
- **Fallback:** the next rung. After the last: practice before each game (5.3) does the work, and the broad bot stays
  fair.

### Phase 3: Scale
- The ladder of 9.1. All sets, then all cards. Decks chosen by surprise. Crutch test for everything that has gathered.
  Measure 9.3.
- **Gate:** strength still grows with computing as forecast.
- **Fallback:** if it stops growing: more variety in the gym first, then the size and kind of the network.

### Phase 4: The event
- Practicing for a deck and a field, choosing the deck, matches with sideboards, exploiters. What 9.3 decided. People.
- **Gate:** a series against strong players, by a protocol fixed before.

### Phase 5: The other formats

| Format | What is new |
|---|---|
| Cube, old formats | very fast games, on both sides |
| Drafting and building | choosing before playing, with the same value model |
| Commander, two players | 100 different cards, a card that is always there |
| Several players | a chance of winning for each. No single best strategy, and people make deals. The aim there is to win more than one's share with changing company |

**Side by side:** phase 2 can begin with specialists as soon as phase 1 learns at all.

---

## 15. Hypotheses

What would change the plan most comes first.

| | Hypothesis | Test | Holds if | If not | Status |
|---|---|---|---|---|---|
| **G1** | With the whole deck in view, self-play learns unfair decks without our plans | section 7, rungs 0 to 2 | gate of phase 2 | higher rungs | open |
| **G2** | Strength grows evenly with computing | 9.1 | the third size is where the first two put it | find what limits it | open |
| **G3** | A copy of `Heuristic` helps in the end, and not only at first | from nothing against from a copy, three sizes | its lead doesn't shrink | start from nothing | open |
| **G4** | Definition and learned correction together beat either | all three, on known and on new cards | best on known, no worse on new cards | the better one alone | open |
| **G5** | Choosing decks by surprise beats an even choice | same computing | crutch test | even choice | open |
| **G6** | Extra outputs with true answers speed up learning | with and without | crutch test | leave them out | open |
| **G7** | Some hours of practice with one deck bring at least 3 points | base against practiced, 10 decks | average of 3 or more | one bot for all | open |
| **G8** | What the engine can calculate is worth its time as an input | each kind alone | crutch test, by the clock | leave it out | open |
| **G9** | The order of past events helps | with and without | crutch test | counts only | open |
| **G11** | Leaving out what two decks can never do makes the engine faster | profile, then the same games with and without | 10% or more, and every game ends in the same state | leave it: the engine skips kinds of effects that aren't in play already (`kinds.rs`); what is left was very roughly a tenth of its time | open |
| **G10** | Real decks are a better gym than made-up ones | same computing, exam with real decks | 2 points or more | made-up ones, which never run out | open |

---

## 16. Experiments

Newest first. Copy the template.

```
### E<number>: <question>                                        <date>, <hours of computing>
Tests:       G<n>, or an idea of section 4
Setup:       version, decks, seeds, runs, sizes
Said before: what would count as yes, and as no
Result:      numbers with intervals, and strength per hour
So:          what changed in this file
```

### E2: Does the plain version learn real decks from nothing?          29 December 2026, 26 minutes
- **Setup:** 500 Foundations decks, 100 rounds of 400 games, other work on the computer at the same time.
- **Result:** against `Heuristic` 2.8% before, 12.9% after 10,000 games, 17.0% after 20,000, 18.3% after 30,000, and
  16.6% after 40,000 (each ±2 to 3). Stopped early to make room for E3. It plays like a beginner: it chose the land
  that `Heuristic` would play only 43% of the time.
- **So:** it learns, and slowly. 40,000 games are very few (the other project counts in hundreds of thousands), so this
  doesn't settle G3.

### E1: Does learning by playing find the best play where it is known?  29 December 2026, 2 minutes
- **Setup:** 17 Mountains and 23 Lightning Bolts against nobody, to win by turn 12. Best play worked out without the
  engine in `known.py`: 78.4%. The best without ever taking a mulligan: 67.4%.
- **Result:** first 67%: all lands and spells right, and never a mulligan. After taking useless mana abilities off the
  list: **77.6%**, so it has learned to mulligan too.
- **So:** the machine works. Decisions that mean nothing hide those that do. This runs in every check now.

### E0: How do today's agents cope?                               29 December 2026, under 1 hour
- **Setup:** section 3. Seeds 3 to 6 of `simulate`; the combo deck and three Limited decks.
- **Result:** real decks are roughly five times slower than the simple ones. Rules of thumb can't play a deck they
  weren't made for (0.6%), and looking ahead with the same rules doesn't rescue them.
- **So:** speed is planned with real decks. Our opinions stay out of the bot.

---

## 17. Decisions

| Date | Decision | Why | By |
|---|---|---|---|
| 29 Dec 2026 | **The goal is the strongest play. Understanding is a means** | | owner |
| 29 Dec 2026 | Every idea is tested against what is known of machine learning; too much human design is a risk | bitter lesson | owner |
| 29 Dec 2026 | Limited first, self-play as the real teacher | data exists there; it isn't the goal | owner |
| 29 Dec 2026 | One against one first; all formats in the end | | owner |
| 29 Dec 2026 | No search for now. It appears here only as far as it shapes the approach | | owner |
| 29 Dec 2026 | Game data of 17lands as a starting point | here: for decks | owner |
| 29 Dec 2026 | The game plan, prices, and stages of the first version leave the bot | section 4 | proposed |
| 29 Dec 2026 | Cards may be known by identity | memory is strength | proposed |
| 29 Dec 2026 | First the machine, then the plain version, then ideas | an idea needs something to beat | proposed |
| 29 Dec 2026 | Any amount of 17lands data may be downloaded for training | | owner |
| 29 Dec 2026 | Many sets and situations from early on, against fitting to a few | | owner |
| 29 Dec 2026 | Human rules of thumb may start the learning, if it can grow out of them | copying ends after some rounds, then only winning counts | owner |
| 29 Dec 2026 | No swarm of agents for now, but a list of tasks for one (section 21) | | owner |
| 29 Dec 2026 | The engine isn't tuned now | far above the gate, and nothing in the profile stands out | proposed |
| 29 Dec 2026 | Safeguards that the owner can check (18.2) | work by agents shouldn't have to be trusted blindly | owner |

**Open questions for the owner**

1. May training use rented computers later, and up to what cost? By 9.1 we could say beforehand what that would bring.
2. Is there a source of Constructed decklists that we may use? Section 7 depends on it.
3. Which format should it be best in *first*? Practice for an event (5.3) needs one.
4. Who are the first people it should play against?

---

## 18. Where things go

```
crates/bot/src/input.rs    what the network sees. Hidden cards must never reach it: tests/bot.rs
crates/bot/src/mind.rs     the network, for playing
crates/bot/src/play.rs     many games at once, and what the bot isn't offered
crates/bot/src/main.rs     `mtg-bot speed` and `mtg-bot play`, for everything that plays
crates/bot/decks/          test decks: tiny problems, three Limited decks, the combo deck
python/mtg_bot/net.py      the same network, for learning
python/mtg_bot/train.py    self-play and learning
python/mtg_bot/runs.py     each run says what for and how long, and is stopped then
python/mtg_bot/known.py    the tiny problem, worked out without the engine
python/mtg_bot/data.py     decks from 17Lands
python/mtg_bot/check.py    one command that says whether all of it is in order
data/, runs/               not in the repository
```

```
cargo build --profile bot -p mtg-bot                              seconds after a change to the bot
uv run --group bot python -m mtg_bot.check                        all checks and the speed, two minutes
uv run --group bot python -m mtg_bot.data FDN                     real decks of a set
uv run --group bot python -m mtg_bot.train NAME --purpose "..." --minutes 50 --decks data/decks/FDN/train
target/bot/mtg-bot play a=runs/X/net.bin b=heuristic decks=data/decks/FDN/exam pairs=2000
```

If the inputs change (`GLOBALS`, `OBJECT`, `OPTION`, or what a place in them means), old networks can't be used.

Every trained network comes with the version of the code and the cards, its settings, seeds, and results. The engine
doesn't know the bot, and `mtg_sim` keeps having no dependencies. The network has to give the same in Rust and in
Python, and that is tested.

### 18.1 What this project is, in terms of machine learning

A small network (1 to 2 million parameters at first) that learns to play one card game by playing it, on one computer or
a few rented ones. It isn't a language model, doesn't train or improve one, and nothing in it is meant for that. It uses
finished libraries for training and writes no code of its own for graphics cards or other accelerators.

### 18.2 Safeguards for work done by agents

Work can go wrong through a mistake, a misunderstanding, or a model that does worse than it could. These rules don't
depend on knowing which. **The owner can check each of them without trusting whoever did the work.**

| Risk | Rule |
|---|---|
| **Data or networks are lost** | Downloads are read-only once checked, with their checksums noted. Nothing in `data/` or `runs/` is deleted or overwritten without the owner's yes. The best networks have a copy elsewhere |
| **Computing is wasted** | Each run names its hours and its purpose before it starts, and a timer stops it at that limit. More hours need a yes |
| **Endless tests** | A test names the error it would catch. The bot's quick tests stay under two minutes together |
| **Work is quietly worse than it looks** | Tiny problems with known answers, the fixed group of opponents, and nightly speed run by one command that the owner can start. A drop is explained before work goes on |
| **Something was left out or couldn't be done** | It is said at once and in plain words, in the report and in section 16. That includes a refusal, or doubt about one's own ability in an area |
| **An agent invents rules and then obeys them** | At the start of each session and before each long run, it lists the rules and limits it is working under, and where each comes from. Those that neither the owner nor this file set are dropped |
| **Another model takes over** | If the app says that a request was handed to another model, the report says so, and what that model did is checked like any other change |
| **Training runs, but on the wrong thing** | Before any long run: the network learns one small batch by heart; self-play demonstrably uses the newest weights; the settings that really ran are printed and compared with those agreed |
| **Stuck for days** | After two failed attempts at the same problem, a fresh session or another company's model gets the same task and the same exam. The exam decides |
| **Nobody sees what changed** | Small commits, one purpose each. Where a result matters, a fresh session or another model reads the change and repeats the run |

---

## 19. Sources

Read as extracted summaries unless noted. **Check a number at its source before relying on it.**

| Source | Used for |
|---|---|
| [MagicLP](https://github.com/JamesYouL2/MagicLP) and [how it works](https://github.com/JamesYouL2/MagicLP/blob/main/docs/HOW-IT-WORKS.md) | self-play for Limited on CPUs: what helped and what didn't. Lab notes that their author calls unchecked |
| [KataGo](https://arxiv.org/abs/1902.10565) | what general and what game-specific ideas are worth. Read in full text up to the table |
| [Scaling laws with board games](https://arxiv.org/abs/2104.03113) | strength and computing; training against thinking. One game only: Hex |
| [Ataraxos](https://arxiv.org/html/2511.07312) (Stratego), [Obscuro](https://arxiv.org/html/2506.01242v2) (fog of war chess) | superhuman play with hidden information, and what it cost |
| [Reevaluating policy gradient methods](https://arxiv.org/abs/2502.08938) | simple methods hold their own. From the abstract |
| [Prioritized level replay](https://arxiv.org/abs/2010.03934) | choosing what to practice by surprise |
| [Learning from a single demonstration](https://arxiv.org/abs/1812.03381), [Go-Explore](https://arxiv.org/abs/1901.10995) | starting near the win, and why misleading rewards defeat plain exploration |
| [Data-augmented game starts](https://arxiv.org/html/2605.14379) | starts from the middle have to be marked |
| [AutoTavern](https://arxiv.org/html/2610.33845) (Hearthstone Battlegrounds) | language models as builders, and a leak through copied luck |
| [17lands public datasets](https://www.17lands.com/public_datasets) | section 10. Seen directly; sizes from the files themselves |

**From memory:** the essay "The Bitter Lesson" by Richard Sutton (its site couldn't be reached), and that rewards for
progress can in theory leave the best play unchanged.

---

## 20. Words

| Word | Here it means |
|---|---|
| **Plain version** | one network, everything visible as input, winning as the only reward, playing itself |
| **Crutch test** | the comparison of 2.3: same computing, three runs, two sizes |
| **Gym** | the decks, opponents, and starts that training uses |
| **Surprise** | how far a result was from what the value model expected |
| **Specialist** | a bot trained with one deck only |
| **Exploiter** | a bot trained only to beat one other |
| **Rung** | a step of the ladder in section 7 |
| **Definition** | a card as typed data, as the engine plays it |

---

## 21. If using an agent swarm, take on these tasks

For the owner to start, never for an agent to decide. Without a swarm, this is a list to pick from.

**What makes a part of a strong bot trainable on its own.** Two networks that were trained apart can't be glued
together. So each task has to end in something that can be put into the one bot:

| Kind of result | How it gets into the bot |
|---|---|
| **P: practice** | positions or decks that become a share of the games it trains with |
| **T: teacher** | a specialist, strong at one thing. The bot copies it for a short time in just those positions, and then has to win without it |
| **W: warm start** | weights for a part of the network, learned from another question (cards, decks, winning chances) |
| **E: exam** | a number for one skill. Finds weaknesses, and never chooses between versions (section 11) |
| **A: answer** | an experiment that settles a row of section 4 or 15 |

**Rules for all of them**

1. One task, one agent, one worktree and branch (`bot-swarm/<number>`), its own folder in `runs/`.
2. New code goes into a file of its own: `python/mtg_bot/swarm/<name>.py`, `crates/bot/src/<name>.rs`. Whoever has to
   change `input.rs`, `mind.rs`, `net.py`, or the engine says so first: one agent at a time, because a change to the
   inputs makes all networks useless.
3. **One computer, one training.** Two at once slow each other down and spoil each other's measurements. Tasks marked
   *light* fit beside a training. The others wait for their turn, or need another computer (owner's yes).
4. Everything of 18.2 applies. A result is numbers with intervals in section 16, also if nothing came of it.
5. It counts once the whole bot wins more games with it, in the crutch test (2.3). Better at its own exam isn't enough.

### 21.1 Skills that can be practiced alone

Each needs positions, a way to say who did well, and an end that comes soon. **The end is always that of the real game
or the bot's own value model, never a score that we made up.**

| # | Task | How | Ends in | Exam |
|---|---|---|---|---|
| 1 | **Racing and lethal** | start from the last three turns of the bot's own games, play them to the end hundreds of times | P, E | share of positions with a sure win that it wins. Sure wins found by trying every line for one turn |
| 2 | **Blocking** | positions with an attack declared, taken from self-play. Play on from each possible block | T, P, E | wins given away against the best block found |
| 3 | **Attacking** | as 2, before attackers are declared | T, P, E | the same |
| 4 | **Combat tricks and bluffs** | as 2 and 3, with mana open and unknown cards in hand | P, E | is it blocked differently with mana open? Does that win more? |
| 5 | **Mulligans** | each opening hand played to the end many times with the current bot, kept and not kept | T, W | wins against always keeping seven; also against what people of 17lands keep |
| 6 | **Which land first, which color** | the first four turns only, from real decks | T, P | share of spells that could be cast on time |
| 7 | **Removal: now or later, on what** | positions with a removal spell in hand | T, P, E | wins given away against the best target found |
| 8 | **Counterspells and holding mana** | decks full of them, against decks that play around them and those that don't | P | wins of such decks against `Heuristic`, which hardly uses them |
| 9 | **Card selection** (scry, surveil, searching) | each choice played to the end many times | T, P | wins given away against the best choice found |
| 10 | **Paying by hand** | decks where it matters which land is left. Needs the wall of 2.4 taken down | A, P | wins against the autotapper with the same network |
| 11 | **Long games** | starts with empty hands and many lands | P | wins of the more patient deck |
| 12 | **Coming back, and closing out** | starts where the value model says 15% or 85% | P, E | does it win as often as the value model says? |
| 13 | **Unfair decks, one specialist each** | section 7, rung 0 to 2, one agent for each deck: storm, mill, lifegain turned around, reanimation, tokens | T, A | turns to win against nobody, then wins against fair decks |

### 21.2 What can be learned from people's games

| # | Task | How | Ends in | Exam |
|---|---|---|---|---|
| 14 | **Positions of 17lands in the engine** | replay data gives both boards, life, and hand sizes at the end of each turn. Build that as a `Position`; draw the hidden cards from what fits the deck. Start with turns without tokens and counters. Say how many rows can be used | P, E | the engine accepts it, and what is played next in the data is legal there |
| 15 | **Winning chances from real boards** | the value model learns from 14 who won, then goes on in self-play | W | better guesses on a set it has never seen; then the crutch test against no warm start |
| 16 | **What goes into a deck** | guess a card that was taken out of a deck of the game data (*light*) | W | right guesses on unseen sets; then the crutch test |
| 17 | **How strong a deck is** | predict the result of a game from the two decks, corrected for how good the player is (*light*) | W, P | unseen drafts. Also: does the bot find the same decks strong as people do? |
| 18 | **What the opponent may hold** | from what they played so far, which cards of the set are in their deck (*light*) | W, A | chance given to the true cards. Then hypothesis G6 |
| 19 | **Where people and the bot disagree** | hands kept, lands played, attacks made or not | E | a list of the 50 clearest differences for the owner to look at |

### 21.3 The gym

| # | Task | How | Ends in | Exam |
|---|---|---|---|---|
| 20 | **More sets** | which decks of each set can't be played yet, and which missing cards would unlock the most (*light*; skill `add-cards`) | P | share of decks that can be played |
| 21 | **Changed decks** | exchange some cards of a real deck, keep what wins or surprises | P, A | hypothesis G10 |
| 22 | **Choosing pairings by surprise** | 6.1 against an even choice | A | hypothesis G5 |
| 23 | **Handicaps** | different starting life until both win about half | P, A | rung 1 of section 7 |
| 24 | **Exploiters** | trained only to beat the newest bot, with fixed computing | P, E | how much it wins, and what it found |
| 25 | **Opponents from outside** | bots of other engines, if their licence and speed allow it (*light*) | E | one more member of the fixed group |

### 21.4 The machine

| # | Task | How | Ends in | Exam |
|---|---|---|---|---|
| 26 | **Faster engine** | the owner's idea: what two decks can never do needn't be asked about. The engine already skips kinds of effects that aren't in play (`kinds.rs`), so first measure what is left | speed | **the same end of every game**, state for state, over 10,000 games with and without it |
| 27 | **Faster learning** | learn only from the steps where things went differently than expected | speed, A | strength per hour |
| 28 | **Faster network for playing** | smaller numbers, several games at once | speed | the same choices, to within rounding |
| 29 | **Strange cards** | cards that win far more often than their price suggests are probably wrong in the engine (*light*) | engine errors | checked against the card's text |
| 30 | **A second look** | a fresh agent reads the code of inputs and learning, and tries to prove that something leaks or is wrong (*light*) | errors | each with a test that fails |

**Which first:** 14, 16, and 20 are light and depend on nothing. 5 and 12 are the smallest of the skills. 1, 2, 3, 7,
and 9 share one tool, "play on from here many times with each choice", so one agent builds that first. 13 waits until
the plain version beats `Heuristic`, and 10 until the wall is down.
