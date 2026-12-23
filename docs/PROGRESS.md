# Progress

**Milestone:** M2 (spells and abilities), well under way. M0 and M1 are tagged.

## Done
- M0: CR pinned and parsed (3,183 rules, 278 examples), ledger with generated
  code and test links, `./verify`, architecture with the hard cases.
- M1: two-player games with lands and vanilla creatures, from Rust and Python;
  10,000 checked random games; mutation testing.
- M2 so far:
  - The effect language (`engine/src/card.rs`) and its interpreter (`resolve.rs`).
  - Casting and activating step by step, with undoing (`announce.rs`): modes,
    targets, X, alternative/additional/optional costs, hybrid, Phyrexian and snow
    mana, payment order, keeping mana abilities when an action is undone (734.1).
  - Triggers of every kind (`trigger.rs`), linked abilities, last-known
    information, copies on the stack, changing targets.
  - Mandatory loops (`repeat.rs`, 104.4b).
  - Counters, tokens, emblems, loyalty, the legend rule, deathtouch.
  - Mana: riders (106.6), "could produce" (106.7), Drain Power (106.13).
  - What can't happen, timing permissions, opening-hand actions, searching,
    shuffling, milling, revealing, playing cards from other zones.
  - Paying to ignore an effect (116.2d), mana "as though" of any color or type
    (609.4b), additional lands (305.2), "targets only" (115.9c).
  - 244 fixture cards; compare with Oracle text by `cards/check_oracle.py`.

## Next step
Finish M2: the remaining `todo` rules of CR 1xx and 6xx (`rules/ledger.py list
todo 1`), reading each one. In particular:
- the rest of 114–122: 115.x, 117.x, 118.x, 119.9, 120.x, 121.x, 122.x, many of
  which only need a reading, a tag and perhaps a test;
- 107.1b–107.3p (X rules), 104.3f, 104.4c;
- 106.8–106.11 (Elemental Resonance), with Auras (608.3b, 303.4);
- 608.2g: `CastWhileSearching` exists but is untested (Panglacial Wurm needs
  trample, M3); 108.4a is in `Ref::Controller`, untested;
- 707.10 example 1 (Fork), 707.10d/e;
- 109–122 leftovers, 603.2f, 603.3c, 609, 610, 606.5;
- list the exceptions left to later milestones in `rules/milestones.py`.

Then the end of the milestone: fresh reviewer, mutation testing of the core
modules, `./verify --milestone 2`, tag `m2`.

## Notes for later
- 106.6 is still `todo`: "if this mana is spent on ..., that spell can't be
  countered / gains haste" needs continuous effects (M4). 106.6a and 106.12b need
  replacement effects (M5).
- "Enters with counters" works only for loyalty; the ability is M5.
- A known card moving from one hidden zone to another unrevealed makes other
  players uncertain which card moved; `known_by` handles only hand to hidden.
- `Game::means` is the hot spot of random games: what a player could pay with.

## Known problems
- Only two-player games (multiplayer is M8).
- The cleanup maximum hand size is the constant 7 (effects come in M4).
