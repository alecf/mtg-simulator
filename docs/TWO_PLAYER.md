# Two players in the playtester: the specification

The prompt for building it, and afterwards the reference for how it is meant to work. The owner asked for a
two-player option in the playtester: a person against a bot that makes random moves, each with a real deck. **The
interface is the point.** The bot is a stand-in, to be replaced by a better one without touching the page.

## 1. What this is for

Somebody pastes a deck, picks "2 players", and sits across from an opponent whose board, hand, and actions they can
read at a glance. The game should feel like a match of Magic seen from one chair: my side near me, their side far
away, the fight in the middle, and a clear answer at every moment to three questions:

1. **Whose turn is it, and where in the turn are we?**
2. **What just happened?** The opponent acts without me. If I can't follow that, the interface has failed.
3. **What can I do now, and what is the usual thing to do?**

### Goals
- Everything about both sides is on one screen, without scrolling, from 1280 × 720 up.
- The opponent's actions are seen one at a time, at a pace that can be chosen, and can be skipped.
- Ordinary turns need few clicks: the main button (space) always does the expected thing.
- Playing alone stays exactly as it is.

### Not now
A strong opponent, two people, more than two seats, matches with sideboarding, a clock, chat, sounds.

### It would be a failure if
- the opponent's turn were over in one jump, with a changed board and no explanation;
- anything hidden (their hand, a library, the seed) reached the browser;
- a legal choice couldn't be reached, or the game could get stuck;
- the page decided a rule. The engine offers what is legal; the page only shows it.

## 2. What we take from Arena and Magic Online

| From | Idea | Here |
|---|---|---|
| **Playing alone here** | **Everything else: the look of the table and of cards, the list of what can be done, buttons, settings, keys** | all |
| Arena | Mirrored boards: creatures meet in the middle, lands lie at the back | §4 |
| Arena | The opponent's hand is a row of card backs at the top edge | §4 |
| Arena | It only stops where there is something to do | §7 |
| Arena | Arrows for targets and blocks | §5 |
| Magic Online | Stops at chosen steps, for each player's turn | §7 |
| Magic Online | A game log with names of cards that can be looked at | §8 |
| Magic Online | "Pass until something happens" (F4) | §7 |
| Neither | Undo, also of what the opponent did since my last choice | §7 |

Only ideas are taken. No artwork, logo, sound, or asset of either product is used.

**The rule for all that follows:** it is the table for one player, with another board across. The first version had colours for
the sides, a phase bar between them, a banner, a panel at the end, and larger buttons. The owner found it too much like
Magic Online, and those are gone. Whatever isn't needed because there is a second side stays as it is for one player.

## 3. Before the game

At the **bottom of the setup page**, above "Start game", is **Players**, with two choices side by side:
`1 · Goldfish` and `2 · Against a bot`. One player is the default; the last choice is remembered in the browser.

With two players, a panel opens below it:
- **Bot.** Who plays the opponent's deck: those of `mtg_playtest/bots.py` that this copy has, the usual one first.
- **Opponent's deck.** `Surprise me` (one that fits the format), the built-in decks by name, `A copy of my deck`, or
  `Paste a list…`, which opens a second text field.
- **Who goes first.** `Random`, `Me`, `Opponent`.

Built-in decks are text files in `python/mtg_playtest/opponents`. The first comment is the name of the deck, the second
says in a few words what it does. A new file there is a new opponent; nothing else has to be changed. There are six decks
of 60 cards, all with many creatures (so that a random player still makes a game of it), and one Commander deck.

Both decks must be of one format. If only one has a commander, the game doesn't start, and the message says what to
choose instead. Cards of the opponent's list that can't be played are named, as they are for one's own deck.

## 4. The table

```
┌───────────────────────────────────────────────────────────────┬──────────────┐
│ Turn 4 · Main      (20) Opponent  ▯▯▯▯▯      grave  library    │ GUI │ Game log│
│ Your turn               hand 5 · library 48                    ├──────────────┤
├───────────────────────────────────────────────────────────────┤ Your move    │
│  ░░░░░░░░░░░░░░ their lands ░░░░░░░░░░░░░░                      │ [ Pass …   ] │
│        their creatures   and other permanents                  │ [ End turn ] │
└───────────────────────────────────────────────────────────────┘ [ Cast …   ] │
┌───────────────────────────────────────────────────────────────┐ [ Play …   ] │
│        my creatures      and other permanents                  │              │
│  ░░░░░░░░░░░░░░  my lands  ░░░░░░░░░░░░░░                       │ Stack (1)    │
├───────────────────────────────────────────────────────────────┤              │
│ (20)   my hand                         library  grave  exile   │ Automations  │
│  You                                                           │ Undo Restart │
└───────────────────────────────────────────────────────────────┴──────────────┘
```

**Two boards of a fixed size**, both looking like the one for one player, with a gap between them and nothing in it. Neither
grows at the other's cost: a card stays where the eye left it. Within a board, `arrange` places the cards as for one player.
Both use the same card width, the smaller of the two that fit, and cards are as whole as the height allows.

**Mirrored.** From the middle outwards: creatures, other permanents, lands. The creatures always lie against the middle
and the lands against the outer edge, however few cards there are.

**Lands with one name** lie partly over each other, tapped or not, so that each is seen. From five on
(`STACKED_LANDS`) those that are the same are one stack with a number. This is so for one player too.

**The turn and step** are written at the top left, and whose turn it is below. That player has a gold ring.

**Their hand.** One card back for each card (the real back, fetched like the card images; a drawn one until it is
there, offline, or with images off), lying straight and partly over each other, beside their portrait. A card that I am
allowed to know (it was revealed) is face up among them. Cards they draw fly there, and cards they play come from there.

**Piles.** Library, graveyard, and exile of each side on that side. Exile and the command zone are shared zones for the
engine; the page sorts them by owner. An empty exile of the opponent takes no room.

**The right column has two tabs.** `GUI` has the question and all that can be done, as for one player. `Game log` has what
happened. The stack, the settings, and the tools are below either. A dot on `GUI` says that there is a question while the log is shown.

## 5. The stack, arrows, and combat

- The stack is where it is for one player. Each item says **whose** it is, what it
  does, and what it targets.
- **Arrows**, curved, over the whole window: from what is on the stack to each target (orange); from a blocker to what it
  blocks (blue); from an attacker to a planeswalker or battle it attacks (red). An attacker of a player has no arrow, since
  it moves toward the middle, which says the same.
- While I choose a target, a dashed arrow goes from the spell to what the mouse is on, if that can be chosen.
- **Attacking:** click creatures to choose them, then the main button, `Attack with 2`. `Attack all` is beside it. With none
  chosen, the main button (space) is `Attack all`, as for one player and by the owner's wish, and `Don't attack` is below it.
- **Blocking:** click my creature. If there is one attacker that it can block, it does; if there are several, they light up,
  and the next click takes one. This goes in any order, and nothing is declared before the main button, `Block with 2`
  or `No blocks`. A click on a blocker, or `Start over`, takes blocks back. As for attacks, the page sends pairs, and the
  engine says whether they are legal.

## 6. What I am asked

As for one player: the question, the main button in gold, and below it everything else that can be done, which can also be
clicked on the cards. `End turn` is the second button.

A mulligan is asked as `Keep` or `Mulligan`.

## 7. Time: turns, stops, and the pace of the opponent

**Stops** are under "Automations", in `Always stop at…`: a box for each step, for my turn and for the opponent's. The game always stops
there, also if there is nothing to do. They stay for the next games. At the start there are none.

**On my own turn I am asked exactly what I would be asked alone**, which the owner insists on, and a test plays the same games both ways.
So what offers nothing but mana is passed, my main phases too, but not when something would be gone that can still be
used, such as Urza's Saga before its last chapter resolves.

**Without a stop** the game still stops for me when I could do something besides making mana:
- in my main phases, and after attacks and blocks on my turn;
- when something of the opponent is on the stack;
- on the opponent's turn, once attackers are declared, and in the end step.

**Every setting for one player does the same here**, and has a test: autotap, attacking with everything, the order of triggered
abilities, stopping at every step, showing mana abilities, animations, images, and the oldest printings, which holds for both decks.

**End turn** (Enter) passes everything until the turn is over and attacks with nothing that doesn't have to,
unless "Auto attack all" is on. It goes past the steps that "Stop at every step" would stop at. It stops being in
force as soon as the opponent puts something on the stack to which I could respond. On the opponent's turn the same button is
called `Pass the rest of this turn`. Blocks are asked for all the same.

**The pace.** The server stops after each thing worth seeing (a *beat*) and the page asks it to go on after a moment:

| Beat | At normal speed |
|---|---|
| A new turn | 800 ms |
| A spell is cast, an ability activated or triggered | 1100 ms |
| A land is played | 700 ms |
| Attackers or blockers are declared | 1000 ms |
| Something resolves, combat damage | 700 ms |

- `Opponent's pace` under "Automations": slow (×1.7), normal, fast (×0.45), at once.
- Meanwhile the question says what happened, and the main button is `Skip ahead` (space): straight to my next choice.
- The clock waits while a card is enlarged, a pile is open, or the images of a new game are loading.
- Undo works during this too, and goes back to my last choice.

**The bots** see what their player may see, and are asked by the session for one answer after the other
(`crates/bot/src/guest.rs`). Each remembers the game so far; undoing takes that back too. After 200 actions in one turn, a bot
only passes. If they are to be added to: one entry in `bots.py`.

**"Random"** gives a random legal answer, with four exceptions that keep the game watchable: it keeps its hand, pays
with the engine's autotapper, doesn't tap lands for nothing, and passes after 20 actions in a turn.

## 8. What happened

**The log** is the second tab. A line for each event, in words: `You cast Shock → Hill Giant`,
`Hill Giant died`, `Opponent drew a card`. Each turn has a heading. Names of cards can be held or
rested on to enlarge the card, as anywhere. It scrolls to the newest line unless somebody has scrolled up. Undo shortens it.

It is made on the server from the engine's events, with names only for what this player has seen. "Opponent drew a card"
never says which.

## 9. The end

As for one player: the question says `You won on turn 8`, and the board stays as it was. `Restart` and `Undo` work.

## 10. How it is built

- `Session` gets a third kind of seat, `"random"` (and later a fourth, `"bot"`, with a `Skill`), a deck for each seat, and who goes first. Everything that is only for two sides
  depends on `Session.duel`.
- `_advance` stops after a beat (`waiting`), and `go()` continues. An answer that was already worked out is kept for that.
- `chronicle.py` makes lines of the log, and beats, from the engine's events. It knows nothing of the session.
- The view has one more entry, `duel`, which is `null` for one player:

```
duel: { decks: [mine, theirs],   names
        step,                     as the engine calls it
        stops: [[mine?, step]],
        waiting, beat: { kind, text } | null,
        can_end,                  whether "End turn" is possible now
        log: [{ n, kind, who, parts: [text | { card }] }],
        cards: { name: card } }   for the names in the log
```

- New actions of the server: `opponents`, `go`, `stop`, `end_turn`. `new` takes `players`, `opponent`, `opponent_deck`, `first`.
- The page has one layout more, under `body.duel`. What draws a card, a pile, or an option is shared.

## 11. When it is done

- [x] The option is at the bottom of the setup page; one player works as before, and its tests pass unchanged.
- [x] Against each built-in deck, whole games end without an error or a question that can't be answered.
- [x] Nothing hidden is sent, checked with random games: no name from their hand or library that wasn't seen.
- [x] Each action of the opponent is its own beat, and skipping ends in the same state as watching.
- [x] Undo goes back over the opponent's actions, and the log with it.
- [x] Looked at in Chrome at 1280 × 720, 1440 × 820, and 1920 × 1080: opening hand, a full board, blocks, targets, the end.

- [x] Beside the table for one player, nothing looks different that the second side doesn't need.
- [x] Every setting works with two players, each with a test.

## 12. Later

Hold a key for full control; blockers that line up in front of what
they block; statistics after a game; two people.
