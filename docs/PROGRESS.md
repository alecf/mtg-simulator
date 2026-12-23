# Progress

**Milestone:** M1 (a playable slice), in final review. M0 is tagged `m0`.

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

## Next step
Finish the M1 review (mutation testing, fresh reviewer), tag `m1`. Then M2,
starting with the effect language in `crates/engine/src/card.rs`: instants and
sorceries with targets, resolved by an interpreter frame.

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
