# Progress

**Milestone:** M2 (spells and abilities), just begun. M0 and M1 are tagged.

## Done
- M0: CR pinned and parsed (3,183 rules, 278 examples), ledger with generated
  code and test links, `./verify`, architecture with the hard cases.
- M1: two-player games with lands and creatures without abilities: setup and
  mulligans, turns, priority, mana, casting with reversal, combat, state-based
  actions 704.5a/b/f/g, conceding.
  - `crates/cards/src/scenario.rs`: the scenario language for rules tests.
  - `crates/sim`: agents, batch runner, `check.rs` (the property checks).
  - `python/mtg_sim`: typed package; `simulate`, `Game`, `play`.
  - Exit criterion met: 10,000 checked random games from Python, no violations.
  - Mutation testing done (472 mutants). Survivors left on purpose: equivalent
    ones (zero damage or empty batches, clearing damage of 0), stream numbers of
    the generators, multiplayer mulligans, `known_by` after leaving a public
    zone and damage to something that has left (reachable from M2 on).

## Next step
M2, starting with the effect language in `crates/engine/src/card.rs`: instants
and sorceries with targets, resolved by an interpreter frame.

## Notes for M2
- Objects are cards only so far; abilities on the stack and copies need a kind.
- Last-known information is dropped at each new turn (`Event::TurnBegins`); that
  must go once anything refers to objects across turns.
- A known card moving from one hidden zone to another unrevealed makes other
  players uncertain which card moved; `known_by` can't express that yet.
- X, hybrid, Phyrexian, and snow costs parse but such cards are never offered.
- Mandatory loops (104.4b) are not detected yet; only the decision limit exists.

## Known problems
- Only two-player games (multiplayer is M8).
- The cleanup maximum hand size is the constant 7 (effects come in M4).
- 704.5f (zero toughness) is written but has no test: no fixture can reach it yet.
