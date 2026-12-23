# Decisions

Interpretations of the CR and significant engineering choices, newest last.

- **CR version.** Pinned to the text effective November 6, 2026 (`rules/PINNED.toml`),
  the version linked from the rules page on 2026-12-22. The text is copyrighted,
  so it is downloaded, not committed; the ledger holds hashes only.
- **RNG in-tree.** Reproducibility must survive dependency upgrades.
- **Card files are RON, with JSON accepted.** RON writes Rust enums without the
  noise of tagged JSON, which matters for hand-written fixtures. Both go through
  the same serde types, so tools can emit JSON.
- **Examples get their own ids** (`601.2c#1`), so coverage of CR examples is
  counted separately from coverage of rules.
- **Graveyard order is asked** (404.3), unless `ask_graveyard_order` is off. It
  matters only to old cards, but it is a choice the rules give.
- **Unknown cards in a hand are counted, not listed.** Their ids would show how
  long each has been held. A human could track that too; the CR does not say
  players may, so observations leave it out.
- **A spell can be announced without enough mana for it** and is then reversed
  (734.1). Agents that build answers with `Decision::next` are offered that only
  when nothing else is possible.
- **Casting is offered only if the player's mana could pay.** The estimate errs
  towards offering.
