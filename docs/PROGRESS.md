# Progress

**Milestone:** M0 to M10 are done and tagged. What is left is under "Next step".

## Done
M0 to M10: the whole of the Comprehensive Rules (`python3 rules/ledger.py show RULE` gives the code and tests of
each rule), the card format, players that choose for themselves, series of games, and the Python API. The module map
is in `docs/ARCHITECTURE.md`. What each milestone brought, file by file: `git show 08ab39e:docs/PROGRESS.md`.
No rule is `todo` or `deferred` (`python3 rules/ledger.py report`).

## Cards
`uv run mtg-cards status` counts them: 32,596 of the 32,598 cards that tournaments know can be played (28 December
2026). Chaos Orb and Falling Star can't, since they are thrown onto a real table.

- Most are made from their Oracle text if all of it is understood (`python/mtg_cards`), and kept in
  `mtg_sim/library.ron`. The others are written one by one: a file each in `mtg_sim/cards`, or in `crates/cards/data`.
- `/add-cards` writes chosen ones, `/contribute` a pull request with the next ones (`CONTRIBUTING.md`).
- How the parser is built, and how to add to it: "From text to cards" in `docs/ARCHITECTURE.md`.
- Most definitions that came after the first 16,440 were read against their text, and many were played, also with
  three players. About one to four in 100 were wrong, and were put right. So some mistakes are left, most likely
  in cards that no test plays, and in the first ones, which were read by shape and not one by one.
- 503 cards that were both written by hand and read by the parser came out differently. All were compared: 89 had a
  mistake on one side or both, now put right. `uv run mtg-cards coverage` lists those that still differ, in ways that
  make no difference. After a change to the parser, a new name there is worth a look.

## Playtester (`python/mtg_playtest`, `docs/PLAYTEST_BRIEF.md`)
`uv run mtg-playtest`: paste a deck and goldfish it, with undo, the text and picture of each card, tokens with the
picture that goes with their maker, piles, the stack, import from Moxfield by a bookmark or an address, and what is done without
asking ("Automations"). With 2 players, a bot that moves at random plays a real deck on the other side of a two-sided table:
`docs/TWO_PLAYER.md` is its specification. Every other part of the brief is open, such as a bot that plays well and two people.

## Next step
1. **New sets.** `uv run mtg-cards pool` lists which new cards are refused and why, `pool --why WORDS` which they are.
   `/add-cards` writes single ones.
2. **Play what no test plays.** `uv run mtg-cards soak --since REV` plays each card that is new since then, a minute at
   a time, and says what broke, got stuck, or did nothing. Then settle each finding by the Oracle text and the rules.
3. **The rest of the playtester's brief**, once the owner wants it: an opponent that plays well first.
   `Session._at_random` is the one place that chooses its moves.

After a change to the parser: `uv run mtg-cards pool --save` before it, `pool --diff` after it, read what is new or
different, then `pool --write`. (`import` only adds cards.) After a change to the engine: `mtg-cards check --all`.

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
  the same. What is left is spread thinly: a third is the invariant check, and the rest is mostly
  applying the layers, working out which actions are possible and how to pay, and finding triggers.
- Mutation runs: M6 had 2 real gaps among 844 mutants. For M7 to M10, a random sample of 480 of 5,357:
  49 didn't compile, 328 were caught, 103 weren't. New tests (`unnoticed.rs`, `judgement.rs`) catch 34
  of the 51 in the engine, and 22 of the 52 in `crates/sim`. The other 17 in the engine only skip a
  shortcut or make no difference found with real cards; the other 30 are weights, ties, and messages
  of the players. More gaps like the 34 are to be expected among the mutants not tried.
- Each example of an `implemented` rule needs a test with the tag `RULE#n`, or a reason
  (`ledger.py set` with "RULE#n reason"). `rules/milestones.py examples` checks it.

## Known problems
What the engine does otherwise than the rules is in `docs/DECISIONS.md`, "Where the engine falls short". Besides:
- A click for a spell with a very large X can take 5 seconds.
- `./verify` skips the tests in Chrome (`test_playtest_board.py`) if its Python has no Playwright.
