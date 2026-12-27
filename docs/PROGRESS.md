# Progress

**Milestone:** M0 to M10 are done and tagged. What is left is under "Next step".

## Done
M0 to M10: the whole of the Comprehensive Rules (`python3 rules/ledger.py show RULE` gives the code and tests of
each rule), the card format, players that choose for themselves, series of games, and the Python API. The module map
is in `docs/ARCHITECTURE.md`. What each milestone brought, file by file: `git show 08ab39e:docs/PROGRESS.md`.

## Playtester (`python/mtg_playtest`, `docs/PLAYTEST_BRIEF.md`)
- `uv run mtg-playtest`: paste a deck and goldfish it, with undo, the text of each card
  (`oracle.py`), its picture (`images.py`), and a pile for each zone that opens on a click. Every other part of the brief is open;
  the owner put off an AI opponent and two players (there is only a list of seats).

- Cards that the engine lacks are made from their Oracle text if all of it is understood (`python/mtg_cards`,
  `translate.py`): some 16,440 of the 32,605 that tournaments know. All of them
  that weren't written by hand are in `mtg_sim/library.ron`; `uv run mtg-cards import` adds new ones.
  `uv run mtg-cards coverage` lists the most common reasons for refusing. Not covered at all:
  Sagas, Classes, and the other layouts named under "Next step".
- The rest are written by Claude, one file each in `mtg_sim/cards`: `/add-cards` for chosen ones, `/contribute`
  for a pull request with the next ones (`CONTRIBUTING.md`; `cards.py`, `batch.py`, `examine.py`, `script.py`).
  `uv run mtg-cards status` counts them and says what they need from the engine.

## Next step
No rule is `todo` or `deferred`. What is open is the parser (`python/mtg_cards/parse.py`), stopped halfway on
2026-12-26. The owner wants every keyword, common trigger, and common condition read, so that cards needn't be
written singly. In the parser now: airbend and other keyword actions, prototype, triggers and conditions taken apart
by grammar, ability names before a dash skipped (`MEANT` lists those that mean something), and the keywords of
spells, of costs, of permanents, and those given by other cards. To do, in this order:

1. **Merge `unfinished/parser/kinds.py`** (finished and tested by itself; 1,197 cards: Sagas, prepare, Spacecraft,
   Planets, levelers, mutate, Rooms, Cases, Classes, flip cards, copy tokens, clones, "becomes an N/N creature").
   It is a whole `parse.py` that began as `base.py`:
   `git merge-file --diff3 python/mtg_cards/parse.py unfinished/parser/base.py unfinished/parser/kinds.py`.
   Expect many conflicts: both sides wrote rules for quoted abilities, tokens, "where X is", and conditions. Keep the
   present file's where both say the same. Its tests are `test_keywords_kinds.py.txt` (rename to `.py`, into
   `python/tests`); in `test_cards.py` drop the refusal of "If it's night, it becomes day. Otherwise, ...".
   Afterwards no card may be lost: compare what the parser makes of every card before and after.
   Chimeric Idol is refused on purpose ("free changes of type" in `activated`): the engine gets very slow with many
   type-changing effects on one object, and a random game never ended. Mend that in `layers.rs`, then allow it.
2. **Finish `unfinished/parser/actions.py`** (stopped halfway, unchecked): exert, blight, collect evidence, forage,
   behold and other keyword actions. Take single rules from it rather than merging it. Same base.
3. Delete `unfinished/`, then `uv run mtg-cards import`. It only adds cards: after a correction of the parser, write
   the entries of `library.ron` that came out differently again. Then `./verify --quick`.
4. Sieges need `"defense"` in `FRAME` of `python/mtg_playtest/oracle.py`, and the card data fetched again.
5. What the engine can't say: crewing or saddling "as though its power were 2 greater" (20 cards), landwalk of one
   kind being lost or ignored, how often something mutated, "X can't be 0", flashback costs that are reduced.
   `x: Counters(...)` of an activated ability is counted again after the counters were paid (Essence Bottle).
   The engine does ask for X in mana abilities now; `activated` still refuses X that isn't mana there (storage
   lands, 13 cards): test one, then drop that.
6. A look at what was imported last: new cards were read by shape, not one by one, so a rare misreading is possible.
7. **Werewolves and day/night**: 58 of 88 such cards are read. The parser knows "no spells were cast last turn", "a
   player cast two or more spells last turn", "it's night", "it becomes night", "whenever day becomes night or night
   becomes day". The other 30 are refused, most for something else that they say: `uv run mtg-cards brief "Mayor of Avabruck"`
   shows what. Also Ulrich of the Krallenhorde, Tovolar's Huntmaster, Geier Reach Bandit, Outland Liberator, Sunstreak
   Phoenix, Celestus Sanctifier, Component Collector, Obsessive Astronomer, Into the Night, Wolf Strike. Unknown on
   purpose so far: "whenever night becomes day" (The Weekly Princess).
8. **Check the faster `./verify --quick`** (what it leaves out: "Testing only what changed" in `docs/DECISIONS.md`).
   It passed in a copy of the project without the parser work of points 1 and 2, but not yet on everything together.
   Then see that it still finds faults: break the engine on purpose in three or four places, one at a time (a layer, a
   trigger, the hash of a state, saving), run the test program `properties` with `MTG_QUICK=1`, and see it fail. If it
   doesn't, try everything at more decisions (`4 * every` in `check_many`, `crates/sim/tests/properties.rs`).
9. **Make it faster still.** After a change to the engine it took 212 s (1,130 s of processor time) on 10 cores that
   others used too; before, the tests alone took 319 s. Longest: `test_games.py` 178 s (51 s when alone), `properties`
   163 s, `test_examples.py` 69 s. Building after an edit of the engine: 6 s. After a change of only a card or the
   parser, `test_games`, `test_examples`, and `test_experiments` are skipped (`alone` in `verify`); not timed yet.
   - In the one test looked at, about a third was `check_invariants`, which applies all layers again after every
     event. Checking less of it in quick mode is the largest gain left.
   - `test_python_understands_every_card` plays 10 games one after another, 37 s on one core. Some 80 to 90% of that
     is the engine, so writing it in Rust gains little. `Game.submit` keeps Python's lock (`crates/python/src/lib.rs`;
     `play_many` lets go of it with `py.detach`): do so there, and play each game in a thread. With only 3 games it
     sees too few kinds of options.
   - `cargo test -p mtg-sim` builds the engine a second time (3 min), `cargo test --workspace --test properties` doesn't.

How to work on it: a card is refused unless every word is understood. `uv run mtg-cards coverage` lists the
commonest reasons. The full `./verify` hasn't been run on the branch `playtester`; it has to pass before a push.

## Working quickly
- Rules tests while editing: `CARGO_TARGET_DIR=target/fast cargo test --profile fast -p mtg-cards
  --test rules -- FILTER` (40 s for all of them, with the build). Property tests of one deck: the
  dev profile, not `--release`. A deck there on 12 or more City of Brass starts at 100 life, or its
  expensive cards never get cast.
- `./verify --quick` for each commit and plain `./verify` before a push, in the background; they skip what
  can't have changed (`--all` doesn't). `--milestone N` to close a milestone. One heavy job at a time, under `nice`. A mutation run must stop whole process groups when time is up.
- At a milestone's end: the fresh reviewer, a mutation run (a few first), then only the survivors again.
- Write the cards, tests, and engine changes of a group before its first full test run; bigger
  groups where rules share machinery.

## Notes for later
- A known card moving from one hidden zone to another unrevealed makes other
  players uncertain which card moved; `known_by` handles only hand to hidden.
- Nearly all the time of `./verify` goes to the random games of `properties.rs`. To speed them up, run a
  test with `MTG_ENDS=1 … -- --nocapture`: it prints what stands for all final states, which has to stay
  the same. What is left is spread thinly: applying the layers (a third of it for the invariant
  check), working out which actions are possible, and copying the game for `with_form`/`as_played`.
- Mutation runs: M6 had 2 real gaps among 844 mutants. For M7 to M10, a random sample of 480 of 5,357:
  49 didn't compile, 328 were caught, 103 weren't. New tests (`unnoticed.rs`, `judgement.rs`) catch 34
  of the 51 in the engine, and 22 of the 52 in `crates/sim`. The other 17 in the engine only skip a
  shortcut or make no difference found with real cards; the other 30 are weights, ties, and messages
  of the players. More gaps like the 34 are to be expected among the mutants not tried.
- Each example of an `implemented` rule needs a test with the tag `RULE#n`, or a reason
  (`ledger.py set` with "RULE#n reason"). `rules/milestones.py examples` checks it.

## Known problems
- `Boost` counts a computed amount below zero as zero (107.1b); doubling is `Multiply`.
