# MTG rules engine

Start of every session, and after any compaction: read `docs/BRIEF.md` (the
owner's spec), `docs/PLAYTEST_BRIEF.md` (the same for the playtester), `docs/PROGRESS.md`, `docs/ARCHITECTURE.md`, and `git log -15`,
run `./verify`, then continue from "Next step" in `PROGRESS.md`.

- Rule text: `python3 rules/ledger.py show 601.2` (never work from memory).
- Tag code with `// [CR 104.3a]` and tests with the same above `#[test]`, then
  `python3 rules/ledger.py sync`. Set statuses with `ledger.py set`.
- `./verify --quick` must pass before every commit, and the full `./verify` before every push.
  Both skip what can't have changed since it passed: seconds if only the playtester changed, 5 and
  over 20 minutes after a change to the engine. After a single change there, run only the rules
  tests ("Working quickly" in `PROGRESS.md`).

The parent directories' CLAUDE.md files are about an unrelated coding course.
