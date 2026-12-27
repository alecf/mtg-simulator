---
name: add-cards
description: Use when a deck or card can't be played because the parser refuses it ("not understood"), or when asked to add, write, or implement cards for the playtester or the engine.
---

# Adding cards

The parser makes most cards for nothing. Write only what it refuses, from a brief, in one batch.
A card does everything it says or it isn't added: no approximations, no blank cards.

## 1. Get the brief

```bash
uv run mtg-cards brief deck.txt        # or: brief "Goblin Guide" "Fire // Ice"
```

It has all that is usually needed: a draft with everything the parser understood, each `TODO` with its
text, and the wordings (`~`) and finished cards most like it. Do not read `docs/CARD_FORMAT.md` or
`docs/CARD_REFERENCE.md` as a whole (60,000 tokens). `grep` them for the one word that is missing.

## 2. Decide for each TODO

| The brief says | Do |
|---|---|
| "is on N cards: teach the parser" | Add one `@rule` to `python/mtg_cards/parse.py`, next to one like it, and a case in `python/tests/test_cards.py`. It serves every card with that wording. If the wording around it differs from card to card, write the card. |
| nothing of the kind | Write the card into `crates/cards/data/written.ron`: the draft, with the TODOs filled in |
| the format has no way to say it | Add `Name: what is missing` to `python/mtg_cards/blocked.txt`, and tell the user. Extend the engine only if they ask. |

A parser rule has to refuse whatever it isn't sure about: which object "it" is, or "may" against "must".

## 3. Test

One test for each written card in `crates/cards/tests/rules/written.rs`, like those there. Test every
sentence of the text, and the case in which it does nothing. For rulings or rules that matter:
`python3 rules/ledger.py show 601.2`.

```bash
CARGO_TARGET_DIR=target/fast cargo test --profile fast -p mtg-cards --test rules -- written 2>&1 | grep -E "^error|panicked|test result" -A4
uv run mtg-cards check                   # names, costs, types, and sizes against the printed cards
uv run mtg-cards brief deck.txt          # what is left: nothing, or only blocked cards
```

After a parser rule also run `uv run mtg-cards coverage`: no card may be unreadable, and no new name may
appear among those that differ from what was written by hand.

Random games with every written card run in `./verify`, without anything to add for them.

Write all cards of a batch before the first test run. `./verify --quick` once, at the end.
