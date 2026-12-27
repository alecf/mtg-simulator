---
name: add-cards
description: Use when a deck or card can't be played because the parser refuses it ("not understood"), or when asked to add, write, or implement cards for the playtester or the engine.
argument-hint: '"Goblin Guide" "Fire // Ice", or deck.txt'
allowed-tools: Bash(uv run mtg-cards *), Edit(/target/cards/**)
---

# Adding cards

`mtg-cards` does everything that needs no thought. You write only the lines that its parser doesn't
understand, and tests. Nothing else has to be read: not the documents in `docs`, nor other cards, and no
`./verify`. A card does everything it says or it isn't added: no approximations.

1. `uv run mtg-cards brief "Goblin Guide" ...`, or `brief deck.txt`. It explains what to write, with
   the nearest wordings (`~`) and parts of the format (`+`). The first time it builds the engine: give it 10 minutes.
2. If a part is missing: `uv run mtg-cards find "during combat" "exile until"`, once, with all you want to know.
3. Write `target/cards/batch.txt` for **all** cards at once, then `uv run mtg-cards try`. It keeps what is right,
   and says what is wrong with the rest. Correct only those parts of the file, and try again.
4. Give one fresh subagent only this: "Run `uv run mtg-cards review` in REPO. For each card, compare every word of
   the text with its meaning below it: who, what, how many, when, how long, may or must, target or not. The
   format is explained by `uv run mtg-cards find WORDS`. Change nothing. List only real differences."
   Correct what is right about its list, with a test for each, and try again.

What to know when writing:

- Expected results come from the Oracle text, never from what the game did. If a test fails, first decide which
  of the two is wrong. For the rules: `python3 rules/ledger.py show 601.2` (once after a clone: `... fetch`).
- Each test also needs the case in which nothing happens: not mine, not this turn, too big, "no".
- `needs:` is the last resort. After three failed tries at a card use it too, with what you found out.
- `untested:` is only for what can't be observed, never for a test that is hard to write.
- Never change the engine, the parser, the checks, or other cards on the way. That is work of its own: tell the user.
