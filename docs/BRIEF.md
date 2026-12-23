# Build a complete Magic: The Gathering rules engine

(The project owner's brief, verbatim. It is the approved spec.)

You are building a rules engine for Magic: The Gathering from the official Comprehensive Rules (CR). It will be the foundation for simulation experiments: playing thousands of games, comparing deck variants, testing agents, and answering questions that hypergeometric math can't. This is a long, mostly unattended project spanning many sessions. Work through the milestones in order, and leave the repo usable at every commit.

## 1. What done looks like

1. Every numbered rule and subrule in the CR has an entry in a machine-checked ledger, and every rule that governs gameplay is implemented and tested.
2. A Python user can set up a game, plug in agents, run many games in parallel, and get structured results.
3. Cards are data. Adding an ordinary card means writing a definition, with no engine changes.
4. Games are deterministic, replayable from a seed and choice list, and can be cloned at any decision point.

**Out of scope for now:** parsing Oracle text, bulk Scryfall import, any GUI, networked play, and strong AI. The engine comes first; a later project will compile Scryfall cards, one set at a time, into the card format you design here. You may look up the Oracle text of individual cards you need as test fixtures.

## 2. Sources of truth

- **The CR is the authority.** Get the TXT version linked from https://magic.wizards.com/en/rules. At the time of writing it is `https://media.wizards.com/2026/downloads/MagicCompRules%2020261106.txt` (effective November 6, 2026). Check for a newer one once, at the start, then pin that version for the whole project. If you can't download it, ask me to put it at `rules/source/cr.txt`; that is one of the few reasons to stop.
- **Do not implement from memory.** Your memory of the rules is a blend of many past versions. Rules change and sections get renumbered, especially in the 700s. For example, older rules had a damage assignment order for multiple blockers, and that was removed in 2024. Before implementing a rule, read its current text, the rules it cross-references, and the relevant glossary entries.
- Rule numbers in this prompt are pointers for finding things. If one disagrees with the pinned text, the text wins.
- When the CR is ambiguous, use official card rulings. Record the interpretation in `docs/DECISIONS.md`.

## 3. Technology

- **Core in Rust.** The state space needs exhaustive enums, cheap cloning, and speed.
- **Python package on top** via PyO3 and maturin, managed with `uv`. All experiments will be written in Python, so treat this API as the product. It must be typed and documented, and must release the GIL during batch simulation.
- The core has no I/O, no wall clock, no global mutable state, and no randomness outside the game's own seeded RNG.
- Check current library docs before using an API. Keep dependencies few.

Suggested layout; change it if you have a better reason:

```
crates/engine/     state, events, layers, stack, combat, decisions
crates/cards/      card definition format, fixture cards
crates/sim/        batch runner, baseline agents
crates/python/     bindings
python/            Python package, examples, tests
rules/             ledger, extraction scripts, source/ (gitignored)
docs/              ARCHITECTURE, DECISIONS, PROGRESS, CARD_FORMAT
```

## 4. Architecture requirements

These are the choices that are ruinous to retrofit. Get them right before writing breadth.

### 4.1 Decisions are data, and the engine is resumable
The engine runs until a player must choose something, then returns a `Decision` naming the player, the kind of choice, and its constraints. The caller submits a choice and the engine continues. No agent callbacks from inside the engine.

- Every choice the rules give a player is surfaced: mulligans, modes, targets, X, payments, trigger order, replacement-effect order, attackers, blockers, damage division, searches, "may" choices, and the rest.
- A game must be cloneable, serializable, and resumable **in the middle of a spell resolving or being cast**. Represent in-progress work as explicit state (a stack of frames or equivalent), never as the host language's call stack. Tree search depends on this.
- Choices made automatically because only one is legal should be configurable, and logged either way.
- Some decisions have enormous option sets, such as blocks or mana payment. Provide a validator for a complete answer, and a way to build the answer in small enumerable steps. Never enumerate a combinatorial set eagerly.

### 4.2 All changes go through events
State changes are proposed as events, modified by replacement and prevention effects, committed, and then observed by triggers. Nothing mutates game state around this path. Support simultaneous events as real batches: creatures dying together must see each other die.

### 4.3 Objects and identity
- An object that changes zones becomes a new object (CR 400.7), with the listed exceptions implemented explicitly.
- Keep last-known information for anything that can be referenced after it leaves.
- Keep card, object, permanent, spell, ability on the stack, token, copy, and emblem distinct. Keep owner and controller distinct.

### 4.4 Characteristics are computed
Store base values and active continuous effects, and derive current characteristics through the full layer system (CR 613): all layers and sublayers, characteristic-defining abilities, timestamps, and dependency. Cache if you like, but include a debug mode that recomputes from scratch and asserts equality.

### 4.5 A typed effect language
Card behavior is expressed in a serializable, typed intermediate representation: costs, conditions, filters, targets, durations, one-shot effects, continuous effects, replacements, triggers, and values computed from game state.

- The engine never branches on a card name.
- If a fixture card can't be expressed, extend the language with a general primitive. Don't add a one-off.
- Keyword abilities expand to the same primitives wherever the CR defines them that way.
- This language is the target for the future Scryfall compiler, so document it with that reader in mind.

### 4.6 Hidden information
Provide a per-player observation that exposes only what that player may know, including cards revealed or looked at earlier. Agents receive observations, not the full state. Also provide a way to sample a full state consistent with a player's observation, for search agents.

### 4.7 Casting and illegal actions
Follow the casting and activation sequences step by step (CR 601.2, 602.2), including mana abilities activated midway. If an action turns out to be illegal, reverse it as the CR prescribes, including what can't be reversed.

### 4.8 Loops
Detect or bound endless games. A loop of only mandatory actions is a draw under the CR. Separately, have a configurable decision limit that ends a simulation with an explicit `aborted` result, never disguised as a draw.

### 4.9 Design against the hard cases first
In milestone 0, before writing engine code, write in `docs/ARCHITECTURE.md` how the design handles each of these. If one needs a special hack, the design is wrong.

- Humility with Opalescence; Blood Moon with Urborg, Tomb of Yawgmoth (layers and dependency)
- Clone entering as a copy of a creature that enters with counters, with another enters-replacement in play
- Several replacement effects applying to one event, chosen by the affected player, each at most once
- Casting Panglacial Wurm while searching a library
- A mana ability that reveals or draws cards, activated while casting a spell that proves illegal
- Controlling another player's turn (Mindslaver)
- Subgames (Shahrazad) and restarting the game (Karn Liberated)
- Merged permanents (mutate) and melded permanents changing zones
- Phasing with attached Auras and Equipment
- Linked abilities when the permanent leaves before its first ability resolves (Oblivion Ring)
- A source dealing damage or being counted after it has left the battlefield
- A player leaving a four-player game while their spells and stolen permanents are around

## 5. The rules ledger

"Every rule" has to be measurable. Write a script that parses the CR into one entry per rule and subrule, with its examples attached. Validate it: IDs are unique, none are lost, and letter gaps are explained.

Each committed entry (`rules/ledger/`) has the rule ID, text hash, status, the code that implements it, the tests that cover it, and notes. Statuses:

| Status | Meaning |
|---|---|
| `todo` | Not yet handled |
| `implemented` | Enforced by the engine and covered by at least one behavioral test |
| `definitional` | A heading, definition, or cross-reference with no behavior of its own; note says where the behavior lives |
| `not_applicable` | Can't affect a simulated game (illustrations, physical card handling); note says why |
| `deferred` | Governs gameplay but isn't done; note says what is missing |

`definitional` and `not_applicable` are the easy ways to cheat this ledger. Use them only when a skeptical judge would agree. Never assign them in bulk by pattern without reading each rule.

Tag tests with the rule IDs they cover, and generate the test links in the ledger from those tags instead of maintaining them by hand.

Create one command, `./verify`, that runs formatting, lints, all tests, and the ledger checks. It must exit nonzero on failure, and end with a short summary: tests passed and failed, and ledger counts by status, overall and per CR section. A `--milestone N` option should also check that milestone's exit criteria.

## 6. Testing

- **CR examples.** Turn every gameplay `Example:` in the CR into a test tagged with its rule. They are valuable but cover only a fraction of the rules, so they are a floor.
- **Fixture cards.** Write real cards by hand in the card format, chosen because they exercise specific rules or appear in CR examples. Check each against its current Oracle text. Prefer real cards to invented ones, since they have rulings to test against.
- **Scenario tests.** Build a concise way to set up a board, script choices, and assert results. It should read like a judge question. Invest in this early, because you'll write well over a thousand of them.
- **Expected results come from the rules.** Work out the outcome from the CR text before running the code, and cite the rule. Never paste the engine's output in as the expected value.
- **Property tests.** Random legal games on random fixture decks, checking invariants after every step: no card lost or duplicated, every offered action accepted, no illegal action accepted, observations leak nothing, replay reproduces the same state hash, clone-and-continue matches the original, cached characteristics match recomputed ones.
- **Statistical checks.** Compare opening hands and land draws with hypergeometric values. This validates shuffling and drawing.
- **Mutation testing** on the core modules at the end of each milestone, to find tests that pass regardless.
- Every bug found gets a regression test first.

Never weaken, skip, or delete a test to get a pass. If a test's expectation is wrong, fix it with a CR citation in the commit message.

## 7. Milestones

Complete them in order. Each ends with `./verify --milestone N` passing, an updated `docs/PROGRESS.md`, and a git tag.

**M0: Foundations.** Toolchain, ledger extraction, `./verify`, and `docs/ARCHITECTURE.md` including the hard cases in 4.9. Read all of CR sections 1, 4, 5, and 6 before finalizing the design.

**M1: A playable slice.** Zones, objects, turn structure, priority, the basic stack, mana, lands, creature spells, simple combat, state-based actions, winning and losing, mulligans. Include the Python bindings, a random agent, replay, and the property-test harness. *Exit:* from Python, 10,000 random games between two simple decks finish with no invariant violations.

**M2: Spells and abilities.** Full casting and activation, all cost types, targeting, modes, X, copies on the stack, mana abilities, triggered abilities of every kind (delayed, reflexive, state, intervening-if), linked abilities, resolution, last-known information. CR 1xx and 6xx apart from continuous, replacement, and prevention effects.

**M3: Combat.** All of the combat phase: attack and block requirements and restrictions with correct maximization, evasion, first and double strike, damage assignment, removal from combat, attacking planeswalkers and battles, extra combats.

**M4: Continuous effects.** The complete layer system, copying, text-changing, face-down objects, control changes.

**M5: Replacement and prevention.** Complete, including enters-the-battlefield replacements, self-replacement, redirection, skipping, and interaction order.

**M6: Every keyword.** Every keyword action (CR 701) and keyword ability (CR 702), including old and obscure ones such as banding. Generate the checklist from the CR. Each gets at least one fixture card, and tests for each of its subrules that has behavior.

**M7: Every card type and shape.** CR 2xx and 3xx, and the 7xx sections on unusual layouts, face-down cards, designations, and game-altering effects: double-faced, split, adventure, Saga, Class, prototype, meld, dungeons, day and night, monarch, initiative, subgames, controlling players, ending turns, and all others present in the pinned text.

**M8: Multiplayer and variants.** Free-for-all with players leaving, Commander in full, Two-Headed Giant and the other CR 8xx options, then the CR 9xx casual variants.

**M9: Experiment layer.** See section 8.

**M10: Audit.** Re-read the CR from start to finish against the ledger with fresh eyes, challenging each `definitional`, `not_applicable`, and `deferred` entry. Finish `docs/CARD_FORMAT.md` as a specification the Scryfall compiler project can start from, including which common Oracle text patterns map to which primitives. *Exit:* no `todo` entries, and every `deferred` entry has a specific reason I would accept.

## 8. The experiment layer

- Game setup from decklists or from an arbitrary board state, so I can ask "from this position, how often do I win?"
- A small `Agent` interface in Python, and faster built-in Rust agents: random, a simple heuristic player (plays lands on curve, casts what it can, attacks and blocks sensibly), and a basic determinized Monte Carlo search.
- A parallel batch runner with reproducible per-game seeds, giving the same results at any thread count.
- Results as tables that load straight into pandas: per-game outcomes, plus optional per-turn metrics and event logs. Report confidence intervals with win rates.
- Paired comparison of two deck versions using common random numbers, balanced for who plays first.
- Worked examples as scripts or notebooks:
  1. land count versus mana screw, checked against hypergeometric values
  2. probability of casting a given spell on curve, with real color requirements and tapped lands
  3. 16, 17, or 18 lands compared by win rate
  4. a goldfish kill-turn distribution
  5. a head-to-head with first-player advantage reported
- Benchmarks for games per second and clones per second. Aim for at least 100 random-agent two-player games per second per core on simple decks. Profile before optimizing, and never trade correctness for speed.

State plainly in the docs that win rates measure a deck **as piloted by that agent**. A weak agent will undervalue complex cards.

## 9. How to work

**Start of every session, and after any context compaction:** read this file, `docs/PROGRESS.md`, `docs/ARCHITECTURE.md`, and the recent git log. Run `./verify`. Then continue from the next item in `PROGRESS.md`.

**The loop:** choose a small group of related rules → read their exact text → write tests from the text → implement → run `./verify` → update the ledger → commit. Keep commits small and name the rule numbers in the message.

**Keep state on disk.** Your context will be lost many times. `PROGRESS.md` holds the current milestone, what's done, the exact next step, and known problems. Keep it under 150 lines. Usage limits may cut a session off without warning, so never leave more than one small group uncommitted.

**Decide for yourself.** I'm not available for routine questions. Choose the option most faithful to the CR, log anything significant in `DECISIONS.md`, and continue. This prompt is the approved spec: if an installed skill or plugin calls for a brainstorming session or design sign-off, treat it as already given. Stop for me only if you can't obtain the CR, need credentials or money, or would have to break a requirement in this file.

**When stuck:** after three failed attempts at the same problem, write down what you know, reconsider the design, and try something different. If it still resists, mark the rule `deferred` with specifics and move on.

**Refactor when the design is fighting you.** Two special cases for the same reason mean a missing abstraction. Fix it now, because M6 multiplies every shortcut.

**Subagents** are allowed, but usage is limited, so use them where they pay off:
- Reviewing at the end of each milestone. Give a fresh reviewer the rule text and the tests, but not your implementation notes, and ask it to find rules that are misread, missing, or tested only trivially.
- Independent batches of keywords in M6, once two or three have been done by hand to set the pattern.
- Don't have several agents editing the engine core at once.

**Report honestly.** Say what is incomplete. Never describe something as working without having run it, and never present a stub as an implementation. An accurate `deferred` is worth more than a false `implemented`.

## 10. Begin

Start with M0. Set up the repo, get the CR, build the ledger, read the sections listed, and write the architecture document. Before you write engine code, reread section 4 and try to break your own design with the cases in 4.9. Then continue to M1 without waiting for me.
