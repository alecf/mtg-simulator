# MTG rules engine

A Magic: The Gathering rules engine in Rust with a Python API, built from the official
Comprehensive Rules. It is unfinished: `docs/PROGRESS.md` says what works and what is next.

## Set up on a new computer

You need git, a C linker (on macOS: `xcode-select --install`), Python 3.12 or newer as
`python3`, [Rust](https://rustup.rs) with clippy and rustfmt, and
[uv](https://docs.astral.sh/uv/). Last used with Rust 1.100.1 and uv 0.13.7 on an Apple silicon Mac.

```bash
git clone https://github.com/two-twentyseven/mtg-simulator.git
cd mtg-simulator
python3 rules/ledger.py fetch   # downloads the pinned rules text, which isn't in the repo
uv sync                         # Python environment, and a first build of the engine
./verify                        # every check; 20 minutes or more the first time
```

If the rules can't be downloaded, copy `rules/source/cr.txt` from another computer. Its
hash is checked against `rules/PINNED.toml`.

## Play a deck

```bash
uv run mtg-playtest
```

It opens a page in the browser where you paste a decklist and play it alone, against an opponent who
does nothing. Only cards that the engine has can be played; it names the others. The first start
builds the engine, which takes some minutes. It also fetches the texts of all cards from Scryfall (26 MB),
which are kept in `~/.cache/mtg-playtest`; without a connection, cards show less of what they do.

If the engine doesn't have a card, the playtester tries to make it from its Oracle text. It does so only if
it understands all of it, and otherwise says what it didn't understand. The cards it makes are kept in
`python/mtg_sim/library.ron` for every later session and simulation, so commit that file.

Cards that it refuses are for Claude: `/add-cards "Goblin Guide"` or `/add-cards deck.txt` in Claude Code
writes and tests them.

With "Use card images" checked, it gets the pictures of your deck's cards from Scryfall for that game: the
printing in the list, such as `(M10) 146`, or else the oldest one. They are never saved to disk.

## Contribute cards

Some 20,000 of the 32,600 cards are still missing. With [Claude Code](https://claude.com/claude-code) and the
[GitHub CLI](https://cli.github.com) signed in (`gh auth login`), open a clone of this project and type

```
/contribute
```

It picks 20 cards that nobody is working on (`/contribute 5` picks 5), writes and tests them, and opens a pull
request from your account. `CONTRIBUTING.md` says what happens on the way, and how to review and merge one.

## Continue the work

- With Claude Code, open this folder and say "continue". `CLAUDE.md` tells it to read the
  brief, the progress notes, and the architecture, and to go on from "Next step".
- `main` holds only commits that passed `./verify`. Work that wasn't committed and pushed
  is only on the computer where it was done, so push before you switch.
- Work on one computer at a time, and `git pull` before you start.
- To keep a personal email out of the public history, set the GitHub no-reply address in each
  new clone: `git config user.email "<id>+<user>@users.noreply.github.com"`.

## Documents

- `docs/BRIEF.md`: what is being built, and how
- `docs/PROGRESS.md`: what is done, the next step, known problems
- `docs/ARCHITECTURE.md`, `docs/DECISIONS.md`: the design, and choices where the rules are unclear
- `CONTRIBUTING.md`: how cards are added, checked, and merged
- `docs/CARD_FORMAT.md`: how to define cards, and `docs/CARD_REFERENCE.md`, every part of the format
- `rules/ledger/`: the status, code, and tests of every rule
