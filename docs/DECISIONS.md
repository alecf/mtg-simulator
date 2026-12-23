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
