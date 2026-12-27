# MTG rules engine

Start of every session, and after any compaction: read `docs/BRIEF.md` (the
owner's spec), `docs/PLAYTEST_BRIEF.md` (the same for the playtester), `docs/PROGRESS.md`, `docs/ARCHITECTURE.md`, and `git log -15`,
run `./verify`, then continue from "Next step" in `PROGRESS.md`.

- Rule text: `python3 rules/ledger.py show 601.2` (never work from memory).
- Tag code with `// [CR 104.3a]` and tests with the same above `#[test]`, then
  `python3 rules/ledger.py sync`. Set statuses with `ledger.py set`.
- `./verify --quick` (5 minutes) must pass before every commit, and the full `./verify`
  (over 20 minutes) before every push. After a single change, run only the rules tests
  ("Working quickly" in `PROGRESS.md`).

The parent directories' CLAUDE.md files are about an unrelated coding course.
