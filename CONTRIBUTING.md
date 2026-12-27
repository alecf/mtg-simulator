# Contributing cards

You need git, a C linker, Python 3.12, [Rust](https://rustup.rs), [uv](https://docs.astral.sh/uv/), the
[GitHub CLI](https://cli.github.com) signed in, and [Claude Code](https://claude.com/claude-code).

```bash
git clone https://github.com/two-twentyseven/mtg-simulator.git && cd mtg-simulator && claude
```

Then type `/contribute`, or `/contribute 5` for 5 cards instead of 20. The first time builds the engine, which
takes some minutes. If you can't push to this repository, the pull request comes from a fork that is made for you.

For cards of your choice: `/add-cards "Goblin Guide" "Fire // Ice"` or `/add-cards deck.txt`, then
`uv run mtg-cards submit`.

## What happens

1. `mtg-cards next` picks cards whose open lines are alike, well-known ones first, without those that are in an
   open pull request. The parser has already written all it understands, so mostly one line is left. Next to it
   are the finished cards and parts of the format that come nearest.
2. Claude writes that line, and tests in a small language. `mtg-cards try` keeps the cards that are right.
3. Cards that have only the same lines, perhaps with other numbers, are made from them without Claude.
4. A second Claude, who hasn't seen the work, compares each text with its meaning.
5. `mtg-cards submit` checks all of it again and opens the pull request.

## What a card has to pass

- Its name, cost, types, and size are those of the printed card, and it was written for today's Oracle text.
- What its lines say (targets, "may", "other", whose, how many) is found in its definition.
- Its tests pass. They are played through the playtester's own session, so the card works there too.
- Its tests notice if any part of what was written is left out, or a number is another one.
- Random games with it, in the engine and in the playtester, break no invariant.

A card that the engine can't express gets a file that says what is missing (`needs:`), and stays unplayable.
There are no approximations.

## Reviewing and merging

The check "Cards" does all of this again for a pull request, and runs the tests of all other cards. It fails if there
is anything but cards in it. So a green one can't change the engine or other cards, and can be merged as it is.
What a check can't prove is that a text was understood: `uv run mtg-cards review` shows each new card's text
next to its meaning, for a look at some of them.

If two people wrote the same card, git reports a conflict in its file. Keep either.

## The files

Each card is one file, `python/mtg_sim/cards/<first letters>/<name>.card`: a comment with its name and the hash of
its text, the definition, and the tests. Nothing has to be built for it. Cards that the parser makes by itself are in
`library.ron`, and those made with the engine in `crates/cards/data`.
