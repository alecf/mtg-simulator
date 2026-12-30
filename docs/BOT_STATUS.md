# Where the bot stands

Read this first, and leave it true. The rules for working with it are in
[the skill](../.claude/skills/bot-swarm/SKILL.md). The task itself is [Part 1 of BOT.md](BOT.md#part-1-the-brief).

| | |
|---|---|
| **Stage** | 1: the outline, [`docs/BOT_OUTLINE.md`](BOT_OUTLINE.md) |
| **State** | all 12 steps are done: **waiting for approval** |
| **Next** | the owner approves the outline or asks for changes. Then stage 2: a new board from M0 and the first five experiments |
| **Outline approved by the owner** | no |
| **Last session** | 29 December 2026: the whole outline, two reviews, and the repairs |

## Board for stage 1

`open`, `running` (with the date), `done`, or `blocked` (with the reason). Only the lead changes this file.

| Step | What | Writes | Needs | State |
|---|---|---|---|---|
| 1 | Check the claims of the brief | `docs/bot_outline/1-facts.md` | | done |
| 2 | Prior work: Magic and Hearthstone | `docs/bot_outline/2-card-games.md` | | done |
| 3 | Prior work: poker, bridge, Stratego, and methods for hidden information | `docs/bot_outline/3-hidden-games.md` | | done |
| 4 | What our own experiments say | `docs/bot_outline/4-own-results.md` | | done |
| 5 | Hidden information | `docs/bot_outline/5-hidden-information.md` | 1 to 4 | done |
| 6 | The ladder | `docs/bot_outline/6-ladder.md` | 1 to 4 | done |
| 7 | Architecture and techniques | `docs/bot_outline/7-architecture.md` | 1 to 4 | done |
| 8 | The improvement loop | `docs/bot_outline/8-loop.md` | 1 to 4 | done |
| 9 | Problems 1 to 47 | `docs/bot_outline/9-problems-a.md` | 5 to 8 | done |
| 10 | Problems 48 to 100 | `docs/bot_outline/10-problems-b.md` | 5 to 8 | done |
| 11 | Milestones, first five experiments, open questions, summary; put it together | `docs/BOT_OUTLINE.md` | 5 to 10 | done |
| 12 | Two skeptical reviews, then repairs | `docs/BOT_OUTLINE.md` | 11 | done |

## Waiting for the owner

With the lead's advice; more in section 8 of the outline.

1. **Approve the outline**, or say what to change.
2. What is the bot for: an opponent to play against, or research on hidden information? The outline assumes the second.
3. Which computer? The brief says MacBook Air, `BOT.md` an M5, and the work now runs on an M2 Max. *Advice:* the M2 Max. Times in the outline are for the Air.
4. Runs over 60 minutes: experiments 1, 4, and 5, and nights. *Advice:* yes, up to 10 hours.
5. A second account on the Mac for the referee and the sealed decks (about 30 minutes), or an encrypted file? *Advice:* the account.
6. Shut FRA, HOB, and MSH until rung 5 is passed? *Advice:* yes.
7. Changes to the engine: a record of public events, worlds with other decklists, starting with attackers declared. *Advice:* yes, the first one now.
8. Thinking time per decision. *Advice:* 150 ms on average, to be set when bot 4 is measured.
9. Decklists for rung 6: which source? Not urgent.

## Log

Newest first. For each session: date, what was finished, where exactly it stopped, what the next one should know, and what
didn't work.

- **29 December 2026, second session.** Steps 1 to 12, all with subagents, on the branch `bot`. Only documents changed. Stopped after the repairs:
  nothing is half done. Good to know: `data/` and `runs/` don't exist on the M2 Max, so there are no networks and only three draft decks here. The
  decks of rung 1 are in note 6, section 1.1. What didn't work: the outline grew to 6,600 words with the repairs, and was cut to
  6,000 again. Not checked by anyone: the test positions in the table of the 100 problems (nothing was run), and the learning speed, which is
  experiment 1. The reviewers' reports aren't stored; what they changed is in the outline and in `bot_outline/README.md`.
- **29 December 2026.** The brief and the 100 problems became Parts 1 and 2 of `BOT.md`; everything before it is Part 3.
  The board above was written. The full `./verify` hasn't run on the bot's code since E7, by the owner's choice; the
  bot's own tests passed.
