# Architecture

Written before the engine, and kept up with it since. It describes what exists.
Section 10 says how each of the hard cases of the brief works, section 12 how cards are made from
their text, and section 13 how the playtester works.

## 1. Shape

```
crates/engine   pure rules core: no I/O, clock, globals, or outside randomness
crates/cards    card definitions as data (RON files), parsed into engine types
crates/sim      agents and the parallel batch runner
crates/python   PyO3 bindings
python/         mtg_sim       the Python package (the product), with the cards that are data
                mtg_cards     the parser: from Oracle text to card definitions
                mtg_playtest  the playtester, and the tool `mtg-cards`
                examples, tests
rules/          CR parser, ledger
```

A `Game` is one plain value: `Clone + Serialize + Hash`. It owns everything,
including unfinished work and its RNG. There are three ways in:

```
game.run()            -> Some(&Decision) | None when the game is over
game.submit(answer)   -> Ok | Err(why it is illegal), state untouched on Err
game.observe(player)  -> Observation
```

## 2. Control flow: a stack of frames

The engine never recurses into unfinished rules work and never calls an agent.
`game.frames: Vec<Frame>` is the call stack, as data. The driver loop steps the
top frame; a step may finish, push a child, or set `game.pending = Decision`.
`submit` validates against `pending`, stores the answer, and the asking frame
consumes it on its next step. A frame stepped without an answer asks again, so a
question can be withdrawn and asked afresh. Results pass to the parent through
`game.committed` (the last batch) and `game.paid`.

| Frame | Rules | Notes |
|---|---|---|
| `Setup`, `Mulligan`, `Opening` | 103 | |
| `Turn`, `Phase`, `Step`, `Untap`, `Ending` | 500–514, 725 | `Turn` is the bottom of the stack for the whole game |
| `Priority`, `Triggers` | 117, 603.3 | SBA → triggers → SBA loop, then the decision |
| `Announce` | 601.2, 602.2, 603.3c–d | one enum state per lettered step |
| `Pay` | 118, 601.2f–h | total cost, mana window, then payment |
| `ManaAbility` | 605 | |
| `Defender`, `Attack`, `Block`, `CombatDamage` | 507–510 | |
| `Run` | 608 | what an ability says: its effects, how far it has got, and its slots |
| `Events` | 614–616, 120.4 | one batch being replaced, then committed |
| `Instead`, `Aftermath` | 614.5, 615.5 | what has been applied, and what is done afterwards |
| `TeamDraws`, `DrawCards`, `Draws` | 121.2 | each player's draws, one at a time |

Consequences: cloning mid-resolution is `clone()`; saving is serialization;
nothing special is needed for tree search.

Every question goes through one function, `ask(player, kind)`. It applies
player control (724), handles players who have left (800.4f–h), auto-answers
forced choices if configured, and records the choice either way.

### What has happened
`turn.past` holds this turn's batches, `turn.past_before` those of the turn before (`past.rs`), each with
`Arc`s of the objects involved, so remembering copies only what changes later. A batch is noted before
characteristics are worked out again, because a static ability may ask about it, and completed before
triggers are looked for. A question goes through `Game::causes`, as for triggers, on a copy of the game
in which those objects are as they were (608.2h, 608.2i).

### Decisions
`Decision { player, decider, kind }`. `player` is whose choice it is under the
rules; `decider` is who answers. Kinds are few and structural (choose an action,
select some of these, order these, divide N among these, yes/no, number,
attackers, blockers, pay), each with a machine-readable `reason`.

A complete `Answer` is checked by `submit`. Large option sets are never listed.
Instead `Decision::next(picks)` offers the legal next small steps, so any agent
can construct any legal answer by picking from short lists.

## 3. State

**Ids.** `CardId` is a physical card, fixed for the game. `ObjId` is an object;
every zone change allocates a fresh one (400.7). Ids are never reused.

**Object.** `{ id, zone, owner, controller, components, status, counters,
timestamp, entered_turn, ... }`. An object is nearly always one thing: a card, a
token, or a copy (`ObjKind`). A melded permanent (713) or a merged one (731) is an
`ObjKind::Merged` (`merged.rs`), which holds several of those.
Abilities on the stack and emblems are objects with an ability payload and no
component, so card, token, copy, ability, and emblem stay distinct.

**Departure.** An object that leaves a zone is not deleted. It is marked
departed, keeps the characteristics it had just before the event (its last-known
information), and records `became: Vec<ObjId>`, the list of new objects. The
exceptions in 400.7 are explicit reads of `became`; nothing else follows it.
Departed objects are collected at end of turn if nothing refers to them.

**Views.** All reads of characteristics go through a computed `View` (§5).
Reading an `ObjId` gives current values if it is still there and last-known
values otherwise. Static abilities may not use last-known values (604.7), so the
layer engine has no access to departed objects.

**Cheap clones.** Objects sit behind `Arc` with copy-on-write; card definitions,
programs, and views are shared `Arc`s. So is each effect of a resolved spell or ability (`lasting.rs`), of
which a long game can have hundreds, with what is remembered of it: the kinds of its rules, and what it does,
ready for the layers. It can only be changed through functions that forget that. In card definitions, rare large
parts are boxed, since a list has room for the largest variant in each place.

**RNG.** A small in-tree generator. Each player's shuffles use a separate stream
from everything else, so two versions of a deck can be compared with common
random numbers. Agents have their own seeds, outside the game.

## 4. Events

`Event` is the only description of a change and `commit` the only code that
mutates. A batch is a list of simultaneous events.

1. **Propose** a batch.
2. **Replace.** For each event, collect applicable replacement and prevention
   effects not already in its `applied` list. The affected player (or controller,
   or owner; several players in APNAP order) picks one, restricted to the highest
   nonempty tier of 616.1a–e. Apply it, record it, and repeat. Events derived
   from an event inherit `applied`, which is all 614.5 needs.
3. **Lower.** An event may contain others (616.1g). `Destroy` contains a move to
   the graveyard; `CreateTokens` contains entries; `Damage` contains its results
   (120.4). The outer event is settled first, then lowered, and the inner events
   go through step 2.
4. **Commit** the whole batch at once: keep the old `View`, mutate, build the new
   `View`.
5. **Observe.** Match triggers against (events, old view, new view). Those listed
   in 603.10 use the old view and the rest the new one. Because both views cover
   the whole batch, creatures dying together see each other die.

A draw of N cards is N successive batches, not one (121.2). Costs are paid with
the same events, so replacement effects see them (118.11).

**Entering the battlefield.** The proposed `Enter` event carries everything still
undecided: controller, copy source, face, tapped, counters, attachments, and
choices. Replacements edit those fields. Which replacements apply is decided from
the permanent *as it would exist* (614.12): clone the game, enter it there, and
look. Cheap clones make this honest approach affordable, and it only runs when
some such effect could exist.

**Afterwards.** What an effect does besides changing the event (615.5), or instead of it, is
a list of effects that runs directly after the batch, before whatever proposed it goes on. A
`Frame::Instead` marker below it holds what has been applied to the event; `propose` gives that
to everything proposed above it, so that 614.5 holds across a replaced draw as well.

**"Can't"** effects (614.17) are checked before replacements and block an event,
leaving only self-replacement effects able to act on it.

## 5. Characteristics

`layers.rs` works out the characteristics and controller of every object after 613
and keeps them in the object (`Object::current`, absent if they are the base ones).
It does so from scratch after a commit, before triggers look at anything, unless nothing that the
effects at work look at has changed (`calm.rs`). The property tests do it in any case after every
event and compare.

For each layer and sublayer in order:

1. Collect the effects that apply here: stored effects (from resolutions, with
   their locked object sets, 611.2c), effects of static abilities *that exist in
   the working state at this moment*, and effects that already began in an earlier
   layer, which keep their object set even if the ability is gone (613.6).
2. Characteristic-defining abilities first (613.3).
3. Pick the next effect: the earliest timestamp among those that depend on no
   other remaining effect; if there is a dependency loop, the earliest in the
   loop. Apply it, then re-evaluate everything (613.8c). If none of them can depend on another, and no
   condition that isn't met can become so in this layer, all are applied in order at once. It is looked
   again only after one that gives something an ability with an effect.

**Dependency is computed, not declared.** A depends on B if, on a scratch copy,
applying B changes whether A exists, what it applies to, or what it does
(613.8a). A cheap test of what each effect reads and writes skips pairs that
cannot interact.

"Settled" effects, from resolutions, depend on nothing, with one exception: a
subtype does nothing unless it fits the card types (205.3d), so an effect that gives
one depends on those that change card types.

**Timestamps.** `Game::clock` goes up with every event, so no two objects get the same
timestamp. Objects that arrive together are sorted before they do, in APNAP order and
as their controllers choose (613.7m). An `AbilityId` says which effect gave an ability
and when, which keeps abilities and their links apart (607.5, 613.7a).

**What an object is without effects** is one of: its face-down values, the values it
copies, or its printed ones, in that order (613.2, 708.2). Copy effects store the
copiable values captured when they began (707.2b–c).
Player and rule-modifying effects (613.10–11) are applied after objects.

**Several sets of characteristics.** `Chars::other` lists what else an object could be (a back face,
an Adventure, each half of a split card), and `Object::side` says which it is: 0 for the ordinary
one, n for the nth of those. Moving resets it, except where a face or prototype stays from the stack to
the battlefield. A card is offered as `CastAs { form: Side(n) }` when a copy of the game in which it
is that (`Game::with_form`) would let it be cast. Being double-faced isn't copiable, so `copiable()`
leaves the faces out; `made_as_copy()` keeps both for tokens and copies made as copies. For flip
cards and Rooms the permanent's `flipped` and `doors` choose instead (`Game::face_up_chars`), after
copy effects have applied, so a copy goes by its own status.

## 6. The effect language

Cards are serde data: RON when written by hand, JSON for tools, one schema. An
ability is `Spell`, `Activated`, `Triggered`, `Static`, or `Keyword`. Bodies are
lists of typed `Effect`s over typed `Value`s, `Filter`s, `Ref`s, `Condition`s,
and `Duration`s. Results are bound to named slots so later text can say "that
card". Keywords expand to the same primitives wherever the CR defines them that
way; the few that change core procedures (e.g. first strike) are flags the core
reads. The engine never compares a name to a constant.

**Keyword actions (701)** that are made of other instructions are templates in the same
language (`actions.ron`), and the engine has no code for any single one. `Effect::Act`
proposes `Event::Do`, which effects can replace ("if you would scry"); the template runs for
those that are left, and ends with `Event::Did`, which abilities trigger on.

**Linked abilities (607).** Abilities that refer to each other share a `link` key
in the definition. What the first did is stored in the game, not on the
permanent, under `(ObjId, instance, link)`. `instance` identifies the grant that
supplied the pair, so pairs acquired separately cannot mix (607.5).

**Targets** are stored as object ids plus the filter, and rechecked on resolution.

## 7. Casting, activating, and reversing

`Announce` walks 601.2a–i. Its first step stores `before: Arc<Game>`, the state just
before the proposal, frames included. Mana abilities activated along the way are
journaled as their *committed* batches.

To reverse (734.1): restore `before`, except for the random number generators
(randomness is never replayed) and the card table (see §8), then re-commit the batches of those mana
abilities that must stay or that the player chooses to keep. Committed events
name concrete objects and the ids they produced, so they re-apply without
re-running any choice or replacement. A batch must stay if it moved cards to or
from a library, shuffled, or revealed library cards. Mana spent on another
retained mana ability ties the two together.

What a player learned is kept too: knowledge (§8) is merged forward, not restored.

Actions offered at priority are filtered by a payability check. The check may
only say "no" when it is certain, so nothing castable is hidden.

## 8. Hidden information

Each object records which players know its identity. Looking, revealing, and
public zones add to it; it survives while the object keeps its id. Shuffling
gives every card in the library a new id in the new order, so an id says nothing
about where a card used to be. `observe(p)` emits an unknown object as its id,
zone, and owner only. It includes what a player controlled by `p` can see (724.4).

`sample(p, seed)` returns a full game consistent with `observe(p)`: relabel the
cards unknown to `p`, within each owner, and reseed the RNG. It changes the card
table, not the objects, so saved states inside frames stay consistent. A pending
question for another player is withdrawn, because its options show their hand. Games that `p` can't tell apart have the
same samples. Drawing uniformly is exact for unseen libraries and hands but ignores
inference from behavior; that limit is documented for users.

## 9. Ending and loops

`GameResult` is `Win`, `Draw { reason }`, or `Aborted { reason }`.

- **Mandatory loop (104.4b).** Since the last time any player had a real
  alternative, record a canonical hash at each priority (ids renumbered by
  position, timestamps by rank). A repeat proves a loop: draw.
- A mandatory sequence that keeps growing never repeats exactly. The decision limit
  ends it as `Aborted { DecisionLimit }`, because the engine has not proved a loop. The same
  limit ends games in which players go on forever by choice.
- Work without decisions is bounded too (`bounds.rs`): `step_limit` counts the steps since the last
  decision, and `object_limit` is about the number of objects and of simultaneous
  events. A number that an effect names is compared with it before anything is made of
  it. Such games are `Aborted` with a reason of their own. Only a `Process` whose condition always
  holds, and in which nobody chooses anything, is known to be endless: that is a draw.

## 10. Hard cases

**Humility and Opalescence.** Opalescence (types, layer 4; P/T, 7b) starts
applying to Humility in layer 4. In layer 6 Humility removes all creatures'
abilities, including its own and any on Opalescence if that is a creature. Both
effects have begun, so both still apply in 7b (613.6), in timestamp order. This
needs only the "already began" list in §5 step 1.

**Blood Moon and Urborg.** Both apply in layer 4. On a scratch copy, applying
Blood Moon to nonbasic lands makes Urborg a Mountain without its ability, so
Urborg's effect stops existing: Urborg depends on Blood Moon and waits. When its
turn comes it no longer exists. No special case.

**Clone copying a creature that enters with counters, plus another
replacement.** The `Enter` event starts as Clone. The copy effect is the only one
in tier 616.1c, so it goes first and fills `copy`. The preview is rebuilt, now
showing "enters with counters", which joins the outside replacement (e.g.
doubling counters) in tier 616.1e, and the player orders those. If the copied
creature is itself a Clone-like card, its copy effect becomes applicable the same
way, and 707.9e falls out because extra copy riders are stored on the `copy`
field and overwritten with it.

**Several replacements on one event, each at most once.** §4 step 2: `applied`
travels with the event and everything derived from it.

**Panglacial Wurm.** A search is a decision of the `Run` frame. While it waits, objects
whose abilities allow casting "while searching" are offered beside the search
choices. Choosing one pushes `Announce` on top. When it finishes, or is reversed to
`before` (which includes the `Run` frame), the search is still there. The spell
goes on the stack above the resolving one, and nobody gets priority (608.2g).

**A mana ability that reveals or draws, during an illegal cast.** Under the
pinned 605.1a, an ability whose own cost or effect moves cards to or from a
library is not a mana ability. It can still happen through replacement effects
(paying life replaced by exiling library cards). Those batches are flagged as
irreversible and re-committed after the restore (§7). Merely replaying the
player's inputs would be wrong: if the spell came from the top of the library, it
is back on top, and the replay would exile it.

**Mindslaver** (`ending.rs`). `ask` sets `decider` from the player-control effects; the latest
wins (724.1a). `player` is unchanged, so costs, permissions, and objects are the
controlled player's (724.5a). Conceding is not a decision the engine asks for; it
is a separate call by the real player (724.6).

**Subgames** (`new_games.rs`). While a subgame is played, it is the `Game`, and the main game is
kept inside it (`Game::main`), so running, deciding, and observing need nothing special. Both
have the same table of cards; each card has an object in only one of them. `Game::sample`
exchanges unknown cards across both, since a player doesn't know which cards the opponent's hand
in the main game keeps out of the subgame. When the subgame has a result, `run` puts the main
game back, with the cards in its libraries, and goes on with the effect.

**Teams** (`teams.rs`). `Config::teams` says who plays together. If they share their turns,
`turn.active` is the first of them, and `is_active` is true for all; if they share a life total,
events change it for each of them.

**Several turns at once** (`markers.rs`). In a Grand Melee game, `Game::turn`, `stack`, and `frames`
belong to one of the turn markers. `change_turn` puts them away and goes on with the next one, which
happens only where players would begin to pass, so that nothing is unfinished.

**Cards that stay in the command zone** (`casual.rs`). Vanguards, schemes, and conspiracies are
controlled by their owners while they are face up there, and `Object::works_in` lets the abilities of
anything controlled in that zone work. `must_stay` stops every move out of it. Scheme decks are
`Zone::Schemes`; a scheme is set in motion by a template in `actions.ron`, and a state-based action
puts it back.

**Planechase** (`planes.rs`). Planar decks are `Zone::Planes`. Nobody stores who the planar controller
is: it follows from the active player, and `hand_over_planes` changes the controller of what is face up
as a turn begins and before a player leaves. Planeswalking is a template in `actions.ron`. The
planeswalking ability is in `rules.ron`, like other abilities without a source. The planar die has an
event of its own, `Event::PlanarDie`, so nothing that asks for a number sees it.

**Ante** (`ante.rs`). `Zone::Ante` is a shared zone like exile. The owner of a card can change
(`Event::Own`), in `Game::cards` as well as in the object, and then it changes hands if each player has
such a zone of their own.

**What a draft leaves behind** (`drafts.rs`). `Player::notes` holds what a player noted, which everybody
can see. `Object::set_aside` of a card in exile is the name of the card it was exiled for before the game.

**Restarting** (`new_games.rs`). A new game takes the place of the old one, with objects for all
cards but the exempted ones, which keep theirs. The rest of the resolving effect is a frame
between the setup and the first turn (728.4).

**Merged and melded permanents changing zones.** One object departs, one `Move`
event is committed, and `became` and `also` list one new object per component. "A creature
dies" matches the event once; "a card is put into a graveyard" counts components.
Effects that follow the object get all of them (713.8c, 731.3c).
A replacement applies to the event and so to all components (713.8d); 731.3e
(token and card components) splits the destination per component.

**Phasing with attachments** (`phasing.rs`). A phased-out permanent keeps its zone and
everything on it, but is in the list `phased_out` instead of `battlefield`, and
`Game::present` doesn't find it, so code that means to see it has to ask for it. Its
characteristics stay as they were. `Object.phased` says what it phased out with, if that
was "indirectly" (it returns with it), and whether it waits for an event (610.4). One that
phased out directly rechecks its host (702.26i). No event is a zone change.

**Oblivion Ring leaving early.** The leaves trigger resolves first and reads
`(ring, instance, link)`: empty, so nothing returns. The enters trigger then
exiles its target and writes to the same key. Nothing reads it again, so the card
stays exiled. Storage outlives the permanent because it is in the game.

**What is offered can be paid for** (`means.rs`). Each source of mana is known by itself: what its mana can
be, what that can be spent on, what it takes, and what is used up for it, so that nothing is tapped or
sacrificed twice. Whether a cost can be paid is a matching of its symbols with these; if some take mana
themselves, a search over them. After a fixed number of tries it says yes: something offered that can't
be paid for is undone (733.1), while something legal that isn't offered would be a wrong game. The property
tests look for a way to pay for everything that is offered in a sample of the decisions
(`can_be_finished` in `check.rs`), by trying out answers and without this code.

**A source acting after it left.** Damage and values name the source by `ObjId`.
Reading a departed object yields its last-known information (608.2h, 113.7a), so
lifelink, color, power, and controller are right. A static ability cannot do this,
because the layer engine sees only present objects (604.7).

**A player leaves a four-player game.** `leave(p)` follows 800.4a in order: end
effects giving `p` control, remove everything `p` owns (phased-out included),
remove `p`'s non-card objects from the stack, exile what `p` still controls. It is
run immediately from the driver, not as an SBA. Later rules are guards in one
place each: entering or creating under an absent player (800.4b, d), `ask`
(800.4f–h), turn advance (800.4k, m), and an absent active player (800.4j).
`default_controller` is stored separately from `controller` for 800.4c.

## 11. Attacks on this design

- *Input replay for reversal.* Rejected; see the mana case above. This is why
  committed events must carry the ids they created.
- *Triggers checked after each event.* Would break simultaneous deaths, so
  matching happens once per batch with two views.
- *Storing link data on the permanent.* Lost when it leaves; moved to the game.
- *Preview by asking only the entering object's own abilities.* Misses external
  effects that grant or remove abilities (Yixlid Jailer, Blood Moon and shocklands),
  so the preview uses the full layer engine.
- *Object ids as information.* Sequential ids would reveal a card's library slot
  after a shuffle; hence new ids on shuffle.
- *Forced choices skipped silently.* They would be missing from replays and from
  loop detection, so `ask` records them as automatic.
- *Known weakness: rebuild cost.* Computing dependency by trial is quadratic in
  the effects of a layer. The read/write test keeps it rare enough: `README.md` has the
  number of games per second.
- *Known weakness: arbitrary-depth lookahead in 601.4–601.5* ("may consider any
  other choices"). The legality check for an early choice must search later ones.
  Plan: a bounded search over the remaining announcement, on clones.

## 12. From text to cards

A card can come from three places. If several have it, the first of these counts:

1. `crates/cards/data/*.ron`: compiled in, with tests in Rust. They were chosen to exercise the rules.
2. `python/mtg_sim/cards/<first letters>/<name>.card`: one file for each card that somebody wrote: a comment with
   its name and the hash of its Oracle text, the definition, and tests that are data (`mtg_playtest/script.py`). A file
   with `needs: ...` in the place of a definition says what the engine lacks, and the card can't be played.
3. `python/mtg_sim/library.ron`: one line for each card that the parser understands. It is generated.

`import mtg_sim` adds 2 and 3 (`library.py`). None of them needs a build of the engine.

**The parser** (`python/mtg_cards`) gives a definition, or raises `Refused`. `parse.py` is its base. `Parser` takes a
card apart into faces, lines, and keywords; `Text` reads a line, and knows what was mentioned so far. A rule is a pattern
for a whole clause and what it means. A text is tried as one clause first, then in ever smaller parts, so a rule for two
sentences wins over the rules for each. `matching.py` finds the rules that could fit without trying each,
`ron.py` changes definitions that were read already, and `several.py` has what several players do at once.

**Plug-ins** are the files in `python/mtg_cards/rules`, one for each family of wordings, all loaded by its `__init__.py`,
which explains the decorators: `@rule` for a clause, `@line_rule` for a whole line, `@keyword_rule` for a keyword, and
`@more(METHOD, PATTERN)` for what a method of `Text` would refuse. They are tried after the rules of the base, in the order
of the list `ORDER` in that `__init__.py`: the first rule that fits decides. A new file goes to the end of it, and a file
comes after those that it imports. What a file is called doesn't matter.

**A new card:** `/add-cards "Name"` in Claude Code, or by hand `uv run mtg-cards brief "Name"`, which has the lines
that the parser doesn't understand, the answers in `target/cards/batch.txt`, then `uv run mtg-cards try`.
**A new wording** that several cards share: a rule in a plug-in with a test in `python/tests`, and `mtg-cards pool --diff`
for what it changes in all cards, before `pool --write`. **A new word of the format:** a part in `card.rs`, a row in
`CARD_FORMAT.md`, and `python3 rules/gen_reference.py` for `CARD_REFERENCE.md`.

## 13. The playtester

```
index.html    the page: draws what it gets, and sends which option was clicked
server.py     Python's own HTTP server, on this computer only; one game
session.py    the game as somebody plays it: view, options, undo, what is done without asking
wording.py    what abilities and options are called, in the words of the card
chronicle.py  what happened, in lines and one at a time, for a game against a bot; only what this player saw
opponents/    the decks that the bot can play
bots.py       who can play them: the bots of `crates/bot`, through `guest.rs` there
trail.py      which card is which after it has changed zones, for the page to move it
oracle.py     names and texts of all cards; images.py: the pictures of one deck
symbols.py    the symbols in costs and texts, and the back of a card
moxfield.py   a deck by its address on Moxfield, with an approved user agent; secret, so not in the repository
tokens.py     which token card shows a token, by the table tokens.json (made by token_table.py)
```

**The engine decides everything.** `Session.view` gives the page the player's observation and the options for the pending
decision, from `next_picks`; `pick` takes the number of one. Every answer has a mark of the question that the page showed
(`now`), so that a click can't answer another one. `undo` goes back to a copy of the game from before the last answer.

`Game::submit` is called by `submit_watching`, which also returns what was on the stack until the next question. What is offered
at once, and what is about to be lost, is in the engine's `playing.rs`.

**Two sides** (`TWO_PLAYER.md`). With the seat `random` or `bot`, `_advance` stops after each thing that is worth seeing, and the
page asks for the next one with `go` after a moment, so the pace is the page's and the game is never ahead of what is shown.
`Chronicle` makes the log and these beats from the engine's events and from what the player observed. Blocks, like
attacks, go to the session as pairs all at once, and the engine says whether they are legal.

**What is done without asking** is in `Session._automatic`, by the settings of `Automations`. After each answer `_advance`
goes on until a person has to be asked. `_stops` says where there is something to do besides making mana.

**The autotapper** is the engine's `Game::autotap` (`announce/autotap.rs`), separate from the `payment_advice` that
simulations use. It finds out what each source makes and what that costs by trying it in copies of the game, looks for the
ways to pay, and takes the one that leaves most: `DECISIONS.md` has the order of what counts. It works on a budget of
copies, and if it finds nothing in it, the player is asked.

**The board.** `arrange` in `index.html` places cards so that nothing scrolls or is cut off. Permanents that are the
same in all that this player can see (`likeness`), and of which nothing else is only true of one (`bound`), are one stack.
Graveyards, exile, the command zone, and phased-out permanents are piles: the newest card on top, and all of them in a
window after a click.

**What moves.** `draw` makes the page anew each time, and it is at once right and can be clicked. Only then does `settle`
compare where every card was (`look`) with where it is now, and let each one go from there to its place, in at most
180 ms and with nothing but translate, scale, rotate and opacity. What is still on its way when the next state comes
starts from where it is. A card on its way to the stack, where there is only a line of text, is a copy in `#air`, which
no click meets. A card that changes zones is a new object, so `Session.view` says what it was before (`trail`) and where
those went that can't be seen any more (`gone`), for each player only what they saw. `Trail` reads that from the log of
the engine, which `take_log` empties. After undo, a restart, and what the engine has taken back, and with
`prefers-reduced-motion`, nothing moves.

**Tokens.** An observation says which card made a token and what it was then (`maker`, `made`). `tokens.py` takes the
token card that looks most like that, from the set of the maker's printing or the nearest one.
