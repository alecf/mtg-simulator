---
name: playbook
description: Use when asked to improve the bot's library of rules for playing Magic, to run the playbook loop, or to write rules for how to play cards. Finds what the bot does wrong, writes rules, and keeps only what wins games.
argument-hint: "[minutes for this round, 50 by default]"
---

# One round of the playbook loop

The bot is the heuristic player with a library of exceptions: `playbook/`. Your part is to have ideas about *when*
something else is better. The data says how much each is worth, and real games decide. Read `docs/BOT.md`, 24, once.
All commands are `uv run --group bot python -m mtg_bot.playbook ...`. Only one round at a time on a computer.

1. `status`: what is there, and what the last rounds brought.
2. `cycle --minutes N`, in the background: it plays, looks for what would have been better, grows trees, and
   lets games decide. N is the argument, or 50, and at most 60.
3. `worst --count 30`: what the library still does wrong. The sums say where most is lost. The single decisions are
   only examples, and some are luck: look for what several have in common.
4. Write 5 to 15 rules to a new file in `runs/playbook/`, a line of JSON for each. `propose FILE` tests them.
   - `{"when": [["blocking", "=", 1], ["block_life_left", "<=", 3]], "card": null, "target": null, "why": "...", "by": "your model"}`
   - `when` uses facts: `target/bot/mtg-bot facts`. Facts with `usual_` are about what the heuristic player would do.
   - Leave out `add`: the data says how much it is, up or down. So a rule is a *situation*, not an opinion.
   - Prefer what a card does (`destroys`, `boosts`, `deals_damage`) to its name. That works for cards nobody has seen.
     Use `card` only for one that is really different from all others.
   - Look for where the heuristic player is *wrong*. It knows the usual wisdom already: of the first 15 rules, all
     sensible, one said "do it more". The others found that it was right. Say what it would do (`usual_`), and when
     that is a mistake. A rule with an `add` below 0 changes nothing alone, it can only stop another one.
   - Two or three conditions. More than that hardly ever comes up.
5. If any were kept: `grow`, then `match`. The library changes only if the candidate wins.
6. `exam`: the known sets and those that nothing learns from.
7. Tell the user in a few lines: wins in the match and in the exam, with their errors; which rules were kept, which
   weren't, and what you would look at next. Commit `playbook/` if the library changed. Push only if asked.

Never edit `playbook/library.json` by hand, never choose rules by the exam, and never use the decks of FRA, HOB, and
MSH for anything but `exam`. If three rounds in a row bring nothing, say so and stop: then it needs new facts
(`facts` in `crates/bot/src/playbook.rs`) or better playouts, not more rounds.
