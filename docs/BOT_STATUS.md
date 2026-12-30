# Where the bot stands

Read this first, and leave it true. The rules for working with it are in
[the skill](../.claude/skills/bot-swarm/SKILL.md). The task itself is [Part 1 of BOT.md](BOT.md#part-1-the-brief).

| | |
|---|---|
| **Stage** | 1: write the outline, `docs/BOT_OUTLINE.md` |
| **State** | wave 1 (steps 1 to 4) is done, wave 2 (steps 5 to 8) is running |
| **Next** | steps 5 to 8, then 9 and 10 |
| **Outline approved by the owner** | no |
| **Last session** | 29 December 2026: set up this process. Nothing of the outline is written |

## Board for stage 1

`open`, `running` (with the date), `done`, or `blocked` (with the reason). Only the lead changes this file.

| Step | What | Writes | Needs | State |
|---|---|---|---|---|
| 1 | Check the claims of the brief | `docs/bot_outline/1-facts.md` | | done |
| 2 | Prior work: Magic and Hearthstone | `docs/bot_outline/2-card-games.md` | | done |
| 3 | Prior work: poker, bridge, Stratego, and methods for hidden information | `docs/bot_outline/3-hidden-games.md` | | done |
| 4 | What our own experiments say | `docs/bot_outline/4-own-results.md` | | done |
| 5 | Hidden information | `docs/bot_outline/5-hidden-information.md` | 1 to 4 | running (29 December) |
| 6 | The ladder | `docs/bot_outline/6-ladder.md` | 1 to 4 | running (29 December) |
| 7 | Architecture and techniques | `docs/bot_outline/7-architecture.md` | 1 to 4 | running (29 December) |
| 8 | The improvement loop | `docs/bot_outline/8-loop.md` | 1 to 4 | running (29 December) |
| 9 | Problems 1 to 47 | `docs/bot_outline/9-problems-a.md` | 5 to 8 | open |
| 10 | Problems 48 to 100 | `docs/bot_outline/10-problems-b.md` | 5 to 8 | open |
| 11 | Milestones, first five experiments, open questions, summary; put it together | `docs/BOT_OUTLINE.md` | 5 to 10 | open |
| 12 | Two skeptical reviews, then repairs | `docs/BOT_OUTLINE.md` | 11 | open |

## Waiting for the owner

- Which computer are the budgets for? The brief says MacBook Air, `BOT.md` section 3 an M5, and the work now runs on an M2 Max
  MacBook Pro (8 fast and 4 slow cores, 32 GB). Until this is answered, the outline counts for the Air.

## Log

Newest first. For each session: date, what was finished, where exactly it stopped, what the next one should know, and what
didn't work.

- **29 December 2026.** The brief and the 100 problems became Parts 1 and 2 of `BOT.md`; everything before it is Part 3.
  The board above was written. The full `./verify` hasn't run on the bot's code since E7, by the owner's choice; the
  bot's own tests passed.
