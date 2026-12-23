# Progress

**Milestone:** M4 (continuous effects). M0 to M3 are tagged.

## Done
- M0: CR pinned and parsed (3,183 rules, 278 examples), ledger with generated
  code and test links, `./verify`, architecture with the hard cases.
- M1: two-player games with lands and vanilla creatures, from Rust and Python;
  10,000 checked random games; mutation testing.
- M2:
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
  - 360 fixture cards; compare with Oracle text by `cards/check_oracle.py`.

- M3:
  - Declaring attackers and blockers with the maximum of requirements
    (`pairing.rs`, `combat.rs`), costs to attack and block, evasion, "as though".
  - First and double strike, trample (also over planeswalkers).
  - Extra phases, steps, and turns; entering and leaving combat; all triggers of
    508.3 and 509.3.
  - Battles with defense and protectors (tested with invented single-faced cards;
    the Siege trigger 310.12b is M7), excess damage, combined loyalty costs.

- M4 so far:
  - `layers.rs`: layers 2 to 7d with dependency and timestamps (613), static
    abilities, abilities that define characteristics (604.3), lasting effects and
    their durations (611), abilities gained and lost, control changes, counters.
  - Leaving combat when the type or controller changes (506.4); Equipment can be
    attached (301.5), without the equip keyword (M6).

## Next step
M4, in this order (`grep '"M4:' rules/ledger/*.toml` for what was put off until now):
1. layer 1: copying (707, 613.2) and face-down objects (708);
2. text changes (612), exchanging control (701.12), 611.2e, 611.2f, 611.3d,
   613.7f, g, m, n, 613.10, 613.11, rules changed for a time (611.2c);
3. end of milestone: fresh reviewer, mutants of `layers.rs`, criteria for M4 in
   `rules/milestones.py`, tag `m4`.

## Notes for later
- 106.6 is still `todo`: "if this mana is spent on ..., that spell can't be
  countered / gains haste" needs continuous effects (M4). 106.6a and 106.12b need
  replacement effects (M5).
- "Enters with counters" works only for loyalty; the ability is M5.
- A known card moving from one hidden zone to another unrevealed makes other
  players uncertain which card moved; `known_by` handles only hand to hidden.
- `Game::means` is the hot spot of random games: what a player could pay with.

## Known problems
- Choosing a protector among several opponents (310.9a, 704.5x) is written but can't
  be tested before M8.
- Only two-player games (multiplayer is M8).
- The cleanup maximum hand size is the constant 7 (effects are still missing).
