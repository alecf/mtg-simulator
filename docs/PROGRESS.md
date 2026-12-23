# Progress

**Milestone:** M2 (spells and abilities), at its end-of-milestone checks. M0 and M1 are tagged.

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
  - Auras; "until this leaves" (610.3); triggers that trigger additional times
    (603.2d); targets an opponent chooses (601.7); "activate only as an instant".
  - Casting while searching (608.2g), several spells during one resolution, cards
    castable from other zones (113.6f).
  - 292 fixture cards; compare with Oracle text by `cards/check_oracle.py`.

## Next step
Finish the end of M2:
1. (done) the fresh reviewer's findings; their tests are in `rules/corners.rs`;
2. go through the surviving mutants of `cargo mutants -p mtg-engine
   --test-package mtg-engine --test-package mtg-cards`;
3. `./verify --milestone 2`, tag `m2`.

Then M3, combat: CR 506-511, 120.3h, 120.10, and what sections 1 and 6 leave to it
(`grep '"M3:' rules/ledger/*.toml`). Every `todo` rule of sections 1 and 600-610 has
a note naming its milestone.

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
