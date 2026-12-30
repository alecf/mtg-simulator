# MTG rules engine

**For `/contribute` and `/add-cards`, skip everything below**: the skill has all that is needed. Cards are data
(`python/mtg_sim/cards`), and `mtg-cards` checks them. Reading documents or running `./verify` for them only costs tokens.

**For "continue bot development with an agent swarm"** (or anything close to it), also skip everything below: use the
skill `bot-swarm`, which says what to read and what to do. No `./verify` for it as long as only documents change.

Start of every session, and after any compaction: read `docs/BRIEF.md` (the
owner's spec), `docs/PLAYTEST_BRIEF.md` (the same for the playtester), `docs/PROGRESS.md`, `docs/ARCHITECTURE.md`, and `git log -15`,
run `./verify`, then continue from "Next step" in `PROGRESS.md`.

- Rule text: `python3 rules/ledger.py show 601.2` (never work from memory).
- Tag code with `// [CR 104.3a]` and tests with the same above `#[test]`, then
  `python3 rules/ledger.py sync`. Set statuses with `ledger.py set`.
- `./verify --quick` must pass before every commit that has more than cards, and the full `./verify` before every push.
  Both skip what can't have changed since it passed: seconds if only the playtester changed, 5 and
  over 20 minutes after a change to the engine. After a single change there, run only the rules
  tests ("Working quickly" in `PROGRESS.md`).

The parent directories' CLAUDE.md files are about an unrelated coding course.
