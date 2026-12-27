---
name: contribute
description: Use when somebody wants to contribute cards to the library, to work off open cards, or types /contribute. Chooses cards that nobody has made, adds them, and opens a pull request.
argument-hint: "[how many cards, 20 by default]"
disable-model-invocation: true
allowed-tools: Bash(uv run mtg-cards *), Edit(/target/cards/**)
---

# Contributing cards

Whoever starts this wants a pull request with new cards from their GitHub account. That is the whole task: skip
the start of a session that `CLAUDE.md` describes, and read no documents.

1. `uv run mtg-cards next $ARGUMENTS`. It chooses cards that are alike and that nobody else is writing, and prints
   the brief. The first time it builds the engine: give it 10 minutes. If `uv`, `cargo`, or `gh` is missing or
   not signed in, tell the user what to install or run, and stop.
2. Follow steps 2 to 4 of `.claude/skills/add-cards/SKILL.md`, with this brief in the place of its step 1.
3. `uv run mtg-cards submit`. It checks everything again, and sends only the cards. Don't use git yourself.
4. Tell the user the link, how many cards were added, and which ones need more from the engine.

If a card resists, leave it out or say `needs:`; the others don't wait for it.
