# Playtester brief

> The owner later cut the first version down: extremely simple, no AI opponent yet, and only a skeleton
> for two players. `PROGRESS.md` says what exists, and `docs/EXPERIMENTS.md` is a part of `README.md` now. The rest of this is for later. Below is the brief as
> it was given.

Add an interactive playtester to this repo: a local web app where I can goldfish a deck, play against the built-in AI, or play a two-player game, with the rules engine enforcing everything. The feel should be Moxfield/Archidekt's playtester (paste a deck, playing within seconds, easy restart and undo) combined with MTG Arena's rules handling (only legal plays offered, automatic mana payment, sensible priority stops). Use original styling; don't copy any product's logos, artwork, or UI assets.

First read CLAUDE.md, docs/ARCHITECTURE.md, docs/CARD_FORMAT.md, docs/EXPERIMENTS.md, python/mtg_sim/__init__.py and python/mtg_sim/types.py. Save this prompt as docs/PLAYTEST_BRIEF.md and link it from CLAUDE.md. docs/BRIEF.md ruled out a GUI and card import; this brief replaces that restriction. Everything else in it still applies, including `./verify` before every commit.

This is the approved spec. Don't stop for design sign-off. Make reasonable decisions, record them in docs/DECISIONS.md, and keep going through the milestones.

## Ground rules
- The engine is the only authority on rules. The UI never decides what is legal or changes game state itself: it shows `game.observe(player)`, presents `game.decision`, and calls `game.submit(answer)`.
- If the UI needs something the engine doesn't expose, add a general API to the engine. Never reimplement a rule in Python or TypeScript.
- Hidden information stays on the server. A browser receives only its own player's observation. Never send the full state, the seed, a save file, or the raw log to a client.
- Never silently approximate a card. If it isn't fully implemented, say so before the game starts.

## Known gaps to solve
Verify each one against the code first.
1. Only about 1,470 cards exist, chosen to exercise rules. Many staples are missing (Ponder, Thoughtseize, Cultivate, Arcane Signet, Birds of Paradise). Most real decks won't load yet.
2. Cards are compiled into the binary with `include_str!`, so adding one needs a rebuild. Add runtime loading of RON files. A game must keep the definitions it started with, and saves must still load.
3. The Python `Card` type leaves out an object's current abilities, and `Activate` identifies an ability only by number. The UI needs readable text for each ability, including granted ones ("has flying until end of turn").
4. The engine asks for mana abilities and spending step by step. Players need one-click casting with a good automatic payment.
5. `log` is raw decisions and events, including hidden ones. Players need a readable log, filtered to what each may see.

## Architecture
- Python server (FastAPI or similar) with WebSockets, using the `mtg_sim` package. TypeScript frontend built with Vite and React. One command, such as `uv run mtg-playtest`, starts it and opens the browser.
- Put it in its own package with optional dependencies, so the core `mtg_sim` install stays dependency-free.
- A session layer between engine and UI owns the game, undo history, stops, auto-pass, and auto-payment. Keep it testable without a browser.
- Bind to localhost by default. Playing from a second device on my network is opt-in, with an unguessable join link for each seat.
- Check current library docs before using their APIs.

## Decks and cards
- Paste or upload a decklist. Accept the text exports of Moxfield, Archidekt, and MTG Arena: counts with or without "x", set codes and collector numbers, foil marks, category tags, sideboard, commander, and companion sections, and double-faced or split names. Don't scrape those sites.
- After import, show the deck with every card marked ready or not implemented. Name unrecognized lines and suggest close matches.
- Get Oracle text and images from Scryfall. Read its API docs, follow its rate limits and image rules, use bulk data for text, and cache on disk outside git. The game must still work offline, with text-only cards.
- If cards are missing, let me choose: cancel, or replace each with a blank placeholder of the same name, cost, and types that is clearly labeled in play. Results from such games must be marked as unreliable.
- Build a workflow for adding cards: `uv run mtg-cards missing deck.txt` lists what a deck needs with its Oracle text, grouped by whether existing primitives seem to cover it. Write a Claude Code skill at `.claude/skills/add-cards/` that takes that list, writes the RON definitions following CARD_FORMAT.md, tests each card's behavior against its Oracle text and rulings, and refuses a card it can't express fully.
- Then use it. Implement every missing card for four complete decks: two simple 60-card decks of different styles, one more complex 60-card deck, and one 100-card Commander deck. Choose popular, representative cards. This proves the workflow and gives me something to play.

## Modes
1. **Goldfish.** Solo play against the "Idle" opponent, which should stay out of the way: compact on screen, with no pauses for its turn unless I set a stop.
2. **Versus AI.** Play "Heuristic" or "MonteCarlo". Run the AI off the main server loop, show that it is thinking, and let me watch its actions at a readable pace.
3. **Two players.** Either both on one screen, with a "pass the device" cover that hides hands, or on two browsers through join links. Handle reconnecting.

Support 60-card and Commander games in every mode. More than two players can wait, but don't hard-code two seats.

## Playing the game
- Layout: both battlefields with lands, creatures, and other permanents in rows, plus hand, stack, graveyards, exile, command zone, life, counters, mana pool, and a clear phase bar. Group identical tokens and lands. Must work on a 13-inch laptop.
- Highlight what can be played now. Click or drag to play. If a card has several options (cast, alternative cost, cycle, activate), show a menu with readable names.
- Hovering or long-pressing enlarges a card and shows its Oracle text, current characteristics, counters, and what is modifying it.
- Every kind of decision needs a usable control: targets chosen on the board with arrows, modes, X, attackers and blockers, damage division, ordering, searching, scry-style choices, yes/no, and numbers. For anything unusual, provide a generic control built on `next_picks`, so no decision can ever leave the game stuck.
- Always show in plain words what is being asked and which card is asking.
- **Mana:** pay automatically by default, keeping the most useful untapped sources and avoiding ones with side effects such as pain or sacrifice. Offer manual payment. Preview which lands will be tapped.
- **Priority:** pass automatically when there is nothing meaningful to do. Provide stops for each phase on each player's turn, "pass until end of turn", "pass until something happens", and a full-control mode. By default, always stop when an opponent's spell or ability can be responded to. Never skip a choice that matters without a setting saying so.
- **Shortcuts:** space to pass or confirm, Z to undo, and keys for next phase, full control, and restart. List them in the app.
- Readable game log with card names that can be hovered.

## Testing a deck
- Restart with a new shuffle, restart with the same shuffle, choose who goes first, and mulligan under the real rules.
- Undo to any earlier decision in goldfish and same-screen games. Against the AI, allow it but mark the game. Between two browsers, the other player must agree, because undoing can reveal information.
- Save, load, and export a game as a replay that can be stepped through.
- A sandbox panel, solo only: put a chosen card in hand or on top of the library, set life, add mana, create a token. Build it as an explicit engine-level API, log each use, and mark the game as edited.
- After a goldfish game, show the turn of the win, damage by turn, lands and mana spent by turn, and cards left stranded in hand.
- A "simulate" button that runs the current deck through `simulate()` in the background, showing kill-turn distribution, mana screw and flood rates, and win rate against a chosen deck, with confidence intervals. State that results reflect the AI's play, not a skilled player's.

## Milestones
Commit and update docs/PROGRESS.md after each one. Each must be usable on its own.
- **P1. Playable slice:** server, session layer, and a plain UI in which I can goldfish one existing deck from mulligan to win, with every decision kind answerable.
- **P2. Good feel:** auto-payment, stops, auto-pass, targeting, combat, undo, shortcuts, readable log and ability text.
- **P3. My decks:** import, Scryfall data, runtime card loading, missing-card report, the add-cards skill, and the four decks.
- **P4. Opponents:** versus AI, same-screen, and two-browser play.
- **P5. Deck testing:** statistics, simulation, replays, sandbox, and the polish listed above.

## Testing
- Unit-test the session layer: auto-payment, stops, undo, and decklist parsing with realistic exports from each site.
- Test that auto-payment never makes a payable spell unpayable, and that auto-pass never skips a decision it shouldn't.
- Test that no message to a client contains anything that player may not know, using randomized games.
- Drive hundreds of random games through the same server API that the browser uses, to find decisions the UI layer can't handle.
- Use Playwright for full games in a real browser: goldfish, versus AI, and two browsers. Look at the screenshots yourself and fix what is confusing, cramped, or ugly.
- When playing reveals a rules bug, fix the engine with a regression test citing the rule.
- Add fast tests to `./verify`. Put the browser tests behind a separate option.

Done means: from a fresh clone, following the README, I can start the app with one command, paste one of the four decks, and play a full game in each mode without getting stuck. Report honestly anything that is unfinished. Start with P1.
