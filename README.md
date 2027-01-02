# MTG rules engine

A Magic: The Gathering rules engine in Rust with a Python API, built from the official
Comprehensive Rules. It plays all but two of the 32,598 cards that tournaments know, and has a page in the
browser to try out a deck. `docs/PROGRESS.md` says what is missing and what is next.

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
does nothing. With "Players" set to 2, at the bottom, you play against a bot with a real deck: one of seven that come with
it, a copy of yours, or a list that you paste. "Bot" says who plays it; section 26 of `docs/BOT.md` compares them. If the engine doesn't have a card, it is named, and the game doesn't start. The first start
builds the engine, which takes some minutes. It also fetches the texts of all cards from Scryfall (26 MB),
which are kept in `~/.cache/mtg-playtest`; without a connection, cards show less of what they do.

To bring a deck from Moxfield, open "Import from Moxfield with a bookmark" there and drag its button to your bookmarks
bar, once. Then click that bookmark on the page of a public or unlisted deck. Pasting the
address of a deck instead needs `python/mtg_playtest/moxfield.py`, which isn't in this repository: it asks with a user
agent that Moxfield has approved for one person, and stays out of git.

A click on a card plays it, space takes the yellow button, Z undoes, and R starts again. Against a bot, Enter ends the turn, the tab "Game log" says
what happened, and "Always stop at…" under "Automations" says where to stop. "Automations" says what is
done without asking: paying mana, attacking with everything, ordering triggered abilities, and passing where
there is nothing to do. Cards move to where they go, but never keep you waiting; if your system is set to reduce motion,
or you turn off "Animations" under "Automations", they don't move.

If the engine doesn't have a card, such as one from a new set, the playtester tries to make it from its Oracle text.
It does so only if it understands all of it, and otherwise says what it didn't understand. The cards it makes are kept
in `python/mtg_sim/library.ron` for every later session and simulation, so commit that file.

Cards that it refuses are for Claude: `/add-cards "Goblin Guide"` or `/add-cards deck.txt` in Claude Code
writes and tests them.

With "Use card images" checked, it gets the pictures of your deck's cards from Scryfall for that game: the
printing in the list, such as `(M10) 146`, or else the oldest one, and its tokens from the same set if there are any.
They are never saved to disk; only the back of a card and the symbols are. "Ignore the printings in the list" shows the oldest one of every card. It is off, but goes
on for a list imported from Moxfield, which names a printing for each card even if nobody chose it.

## Contribute cards

No card is open now, but new sets bring more: `uv run mtg-cards status` counts them, and says which need more from
the engine. In Claude Code, `/contribute` picks some that nobody is working on, writes and tests
them, and opens a pull request. See `CONTRIBUTING.md`.

## Experiments

How to ask questions such as "is an 18th land worth it?" from Python. The docstrings of
`mtg_sim` have the details; `python/examples` has five worked examples.

**A win rate measures a deck as piloted by the agent that played it.** The built-in agents are far
from good players. They misjudge cards that need planning, bluffing, or patience, so a card can
look worse than it is. Compare versions of a deck under the same agent, check with a second agent
whether the answer stays the same, and don't read the numbers as what a good player would get.

### Series of games

```python
from mtg_sim import simulate
results = simulate([deck_a, deck_b], games=4000, seed=1, agents="Heuristic", record=["turns"])
print(results.win_rate(0))              # 41.0% (95% CI 39.5% to 42.6%, n=4000)
print(results.win_rate(0, first=True))  # only the games in which it went first
frame = results.to_frame("turns")       # needs pandas: the extra mtg-sim[pandas]
```

- Game `i` depends only on `seed` and `i`: the number of threads and the computer make no difference.
- By default the decks take turns going first. `random_seats=True` seats players at random.
- Tables: `games` always; `turns`, `plays`, and `events` if `record` has "turns", "plays", or "log".
  They are dictionaries of columns, so nothing but `to_frame` needs pandas.
- Intervals: Wilson's for shares, Student's for means. Games that hit `decision_limit` are left out
  of both, and `games` shows which they are.

### Agents

| Agent | What it does | Games per second and core |
|---|---|---|
| `"Random"` | any legal choice | 160 to 190 |
| `"Heuristic"` | tries out what it could do now, takes what leaves it best off | 50 to 165 |
| `MonteCarlo(playouts)` | plays games to the end in its head, in sampled worlds | 0.3 to 0.9 with 40 playouts |
| `"Idle"` | keeps its hand and passes: for goldfishing | |

The speeds are for three simple decks (`cargo run --release -p mtg-sim --example speed`). A deck with
many ways to pay for things is slower: 24, 49, and 0.12.

With three simple decks, Heuristic won all of 300 games against Random with each, and
`MonteCarlo(40)` won 69%, 59%, and 58% of 200 games against Heuristic (each ±7). A Python function
from an observation to an answer is an agent too: see `play`. It is slower.

Sampled worlds deal hidden cards uniformly. No agent draws conclusions from how others have played.

### From a position

`Position` takes the place of the decks and answers "how often do I win from here?". Each game deals
`random_hand` cards from the rest of the deck, and shuffles what is left. A position can't have tokens,
emblems, attackers, a monarch, known cards on top of a library, commander tax or damage so far, or
permanents under somebody else's control except through an Aura. Choices for permanents that make one
as they enter, such as a color, can't be given either.

### Two versions of a deck

`compare(old, new, against, games=...)` plays the same games with both: the same shuffles, the same
player first. The interval is one for paired shares (Bonett and Price), also right if few pairs differ. With one card changed, 93% of
the pairs ended the same way in a test, so far fewer games are needed than for two separate series.
The more the versions differ, the less this helps.

### Worked examples

| Script | Question | Checked against |
|---|---|---|
| `mana_screw.py` | how often do 15 to 18 lands leave you stuck? | exact values from hypergeometric draws |
| `on_curve.py` | how likely is a spell cast on curve, with its colors and tapped lands? | exact values for basic lands |
| `land_count.py` | 16, 17, or 18 lands? | |
| `goldfish.py` | in which turn does a deck win undisturbed? | |
| `head_to_head.py` | which deck wins, and what is going first worth? | |

## Continue the work

For the bot that shall play well: tell Claude Code "continue bot development with an agent swarm".
Where that stands is in `docs/BOT_STATUS.md`.

- With Claude Code, open this folder and say "continue". `CLAUDE.md` tells it to read the
  brief, the progress notes, and the architecture, and to go on from "Next step".
- `main` holds only commits that passed `./verify`. Work that wasn't committed and pushed
  is only on the computer where it was done, so push before you switch.
- Work on one computer at a time, and `git pull` before you start.
- To keep a personal email out of the public history, set the GitHub no-reply address in each
  new clone: `git config user.email "<id>+<user>@users.noreply.github.com"`.

## Documents

- `docs/BRIEF.md`, `docs/PLAYTEST_BRIEF.md`: what is being built, and how, in the owner's words
- `docs/PROGRESS.md`: what is done, the next step, known problems
- `docs/ARCHITECTURE.md`, `docs/DECISIONS.md`: the design, and choices where the rules are unclear
- `CONTRIBUTING.md`: how cards are added, checked, and merged
- `docs/CARD_FORMAT.md`: how to define cards, and `docs/CARD_REFERENCE.md`, every part of the format
- `rules/ledger/`: the status, code, and tests of every rule
