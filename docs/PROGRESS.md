# Progress

**Milestone:** M6 (every keyword). M0 to M5 are done and tagged.

## Done
- M0: CR pinned and parsed (3,183 rules, 278 examples), ledger with generated
  code and test links, `./verify`, architecture with the hard cases.
- M1: two-player games with lands and vanilla creatures, from Rust and Python;
  10,000 checked random games; mutation testing.
- M2:
  - The effect language (`engine/src/card.rs`) and its interpreter (`resolve.rs`).
  - Casting and activating step by step, with undoing (`announce.rs`): modes,
    targets, X, alternative/additional/optional costs, hybrid, Phyrexian and snow
    mana, payment order, keeping mana abilities when an action is undone (734.1).
  - Triggers of every kind (`trigger.rs`), linked abilities, last-known
    information, copies on the stack, changing targets.
  - Mandatory loops (`repeat.rs`, 104.4b).
  - Counters, tokens, emblems, loyalty, the legend rule, deathtouch.
  - Mana: riders (106.6), "could produce" (106.7), Drain Power (106.13).
  - What can't happen, timing permissions, opening-hand actions, searching,
    shuffling, milling, revealing, playing cards from other zones.
  - Paying to ignore an effect (116.2d), mana "as though" of any color or type
    (609.4b), additional lands (305.2), "targets only" (115.9c).
  - Auras; "until this leaves" (610.3); triggers that trigger additional times
    (603.2d); targets an opponent chooses (601.7); "activate only as an instant".
  - Casting while searching (608.2g), several spells during one resolution, cards
    castable from other zones (113.6f).
  - 360 fixture cards; compare with Oracle text by `cards/check_oracle.py`.

- M3:
  - Declaring attackers and blockers with the maximum of requirements
    (`pairing.rs`, `combat.rs`), costs to attack and block, evasion, "as though".
  - First and double strike, trample (also over planeswalkers).
  - Extra phases, steps, and turns; entering and leaving combat; all triggers of
    508.3 and 509.3.
  - Battles with defense and protectors (tested with invented single-faced cards;
    the Siege trigger 310.12b is M7), excess damage, combined loyalty costs.

- M4:
  - `layers.rs`: copy effects and layers 2 to 7d with dependency and timestamps
    (613), static abilities, abilities that define characteristics (604.3), lasting
    effects and their durations (611), control changes, rules changed for a time.
  - Copying permanents, spells, and tokens (707) with exceptions.
  - Changing words and whole texts (`words.rs`, 612).
  - Face-down spells and permanents (`face_down.rs`, 708): morph, megamorph, manifest.
  - What doesn't untap (502.3), losing control (603.10d), ending an effect for a cost
    (116.2c), base power (208.4b), Roles and Junk (111.10), limits on counters (122.4).

- M5 so far: `replace.rs`: replacement and prevention effects on damage, draws, life,
  destruction (regeneration), zone changes, counters, tokens, and untapping; shield, stun,
  and finality counters; damage that can't be prevented; choosing a source (609.7);
  entering the battlefield (614.1c-e, 614.12, 614.13, 616.1b-c, 707.5-707.9): tapped, with
  counters, as a copy, choices and costs, what can't enter; skipping turns, phases, and steps
  (614.10); mana (106.12b), numbers of cards drawn (121.2a), what mana does to what it is
  spent on (106.6), life after a whole damage event (120.4d), drawn games (104.4c).

- M6 so far: 14 keyword actions as templates (`actions.ron`): adapt, bolster, clash, connive,
  endure, explore, fateseal, investigate, manifest dread, populate, proliferate, recruit, scry,
  surveil; effects that replace them; Shard, Map, and Sorcerer Role tokens; "until the next end step".
  Then 701.2-701.26 (`doing.rs`): double, triple, exchange, fight, goad, behold, random discards,
  "that many ... instead" for tokens, partial searches, becoming unattached (603.10c).
  Then markers (`markers.rs`): support, monstrosity, amass, blight, empower Jace, suspect, harness,
  detain, exert; optional costs to attack (508.1g); costs with a choice (`Cost::OneOf`).
  Then (`newer.rs`): discover, collect evidence, forage, vote, villainous choices, airbend, earthbend,
  heal, assimilate; `Kind::Gather` (enough in total, for crew too); casting for another cost only
  (`MayCastFrom.paying`, for flashback too).
  Then (`outside.rs`): sideboards (`Zone::Outside`, `Deck`), learn, replacement effects that work in a
  graveyard (`Replace.zone`, for dredge too), "if you cast it" (`WasCast`).
  Then (`paying_instead.rs`): waterbend; tapping or exiling things rather than paying mana
  (`Helper` in `announce.rs`, `Ability::PayInstead`: for convoke, improvise, delve too).
  Then keyword abilities (`keywords.rs`, `keywords.ron`, tests in `keyword_costs.rs`): templates with
  the card's cost, number, or quality; cycling, equip, flanking, ward, echo.
  Then (`protecting.rs`): hexproof, shroud, indestructible, protection (all plain `Cant`s and a
  prevention effect in `keywords.ron`), also for players (`PlayersHave`); lifelink, wither, infect,
  toxic in `Game::lower`; `GainLike` ("the same is true for").
  Then phasing (`phasing.rs`), also "until this leaves" (610.4); banding (`Declare::Band`, `band`,
  and `divided_by_other` in `combat.rs`).
  Then 27 keywords about combat, dying, and growing (`combat_keywords.rs`), all templates; myriad
  waits for M8 (it does nothing with one opponent).
  Then 15 about entering, counters, and staying (`entering_keywords.rs`).
  Then 13 about what a spell is cast for and from where (`casting_keywords.rs`): named costs,
  `Way` and `OwnPermit` in `announce.rs`.
  Then 15 that copy the spell, cast others, or change its cost (`spell_keywords.rs`).
  Then 12 about modes and their costs, changed text, sacrifices chosen early, combat damage dealt
  before, and madness (`mode_keywords.rs`); also pawprints (700.2i).
  Then 14 used from a hand or a graveyard (`hidden_keywords.rs`): ninjutsu to web-slinging.
  Then 15 of Equipment, Vehicles, and Mounts, that bring more creatures, or that add rules to an
  activated ability (`crew_keywords.rs`).
  Then cards set aside for later (`later_keywords.rs`): suspend, foretell, plot, warp, time travel,
  companions; one `Ability::Special` for special actions with cards, `MayPlay` for permissions.
  Then the newest ones (`newest_keywords.rs`): ascend, storied, speed, ∞, firebending, sneak,
  increment, paradigm, power-up, teamwork, beam me up, gift; `rules.ron` for abilities without a source.
  Then disguise and cloak (`face_down.rs`), and soulbond, haunt, hideaway, miracle, encore, enlist,
  and backup (`bonding_keywords.rs`; `Object.paired`, `Object.tied`, `Frame::AsDrawn`).
  Then cipher, cleave, compleated, epic, aura swap, bestow, splice, and assist (`rare_keywords.rs`;
  `Choice::CastAs{card, form}` for what is cast as something else: M7 adds forms to `Form`).
  Then the rules outside 701 and 702 that waited for M6 (`odds.rs`): see "Less common wordings" in
  `CARD_FORMAT.md`; the Ring (`ring.rs`, `Act::Tempt` in `actions.ron`). `Game::as_played` is how a card would be once it is on the stack (610.5).

## Next step
M5 is finished and has tag `m5`. M6: the keyword actions (701) and abilities (702) are done but for
those of layouts (M7) and multiplayer (M8), and the findings of two independent reviews are fixed.
Every CR example of an implemented rule has a test (`examples.rs`). Left for M6: its mutation run,
which is done (844 mutants, 98 missed): try those 98 again on the current code, under a memory limit,
and write tests for what can be observed. Those it found in `announce.rs` have tests now, except `turn_up_to_play`:
without it nothing visible changes, since moving the card shows it too. Then tests for other gaps, `./verify --milestone 6`, and the tag.
M7 has begun. One mechanism (`Chars::other`, `Object::side`, `faces.rs`) covers every card that has
several sets of characteristics: double-faced ones (also tokens and copies, cast transformed, modal),
split cards with fuse and aftermath, adventurer, omen, and prototype cards (`insets.rs`).
Sagas (`sagas.rs`), Classes, Cases, levelers, and station cards are done too (`frames.rs`).
Rooms, flip cards, and incubate too (`halves.rs`), and day and night (`daytime.rs`), craft, and Sieges
(`turning.rs`).
Choosing card names (`names.rs`, from the `Reference` a game is given), preparation cards (`prepare.rs`), meld and mutate (`merged.rs`), dungeons, the monarch, the initiative, and rad counters (`dungeons.rs`, `rules.ron`), ending turns and controlling players (`ending.rs`), restarting and subgames (`new_games.rs`), the world rule; the
parts of cards, card types, and zones (`card_parts.rs`, `zones.rs`, `layout_examples.rs`).
Left of CR 2 to 4: 207.5 (Cryptic Spires), 400.7b/611.3d, 400.7c/h/i/j, 401.6, 400.6. Coins and dice (`chance.rs`), Attractions (`attractions.rs`), stickers (`stickers.rs`, `sheets.ron`), the terms of CR 700 (`terms.rs`), and rules about single cards (`leftovers.rs`, `sectors.rs`) too. Next: 400.7b/611.3d (a permission that gives an ability along with it), 724.2 (Opposition Agent, Word of Command), 730.4a (cards brought into a subgame from the main game).

## Working quickly
- Rules tests while editing: `CARGO_TARGET_DIR=target/fast cargo test --profile fast -p mtg-cards
  --test rules -- FILTER` (40 s for all of them, with the build). Property tests of one deck: the
  dev profile, not `--release`. A deck there on 12 or more City of Brass starts at 100 life, or its
  expensive cards never get cast.
- Plain `./verify` for each commit, in the background; `--milestone N` to close a milestone. At most
  two commits wait unverified. One heavy job at a time, under `nice`; mutants with 3 jobs at most.
- At a milestone's end: the fresh reviewer first, then one mutation run on the core code changed in
  it (try a few mutants first), then only the survivors again.
- Write the cards, tests, and engine changes of a group before its first full test run; bigger
  groups where rules share machinery.

## Notes for later
- A known card moving from one hidden zone to another unrevealed makes other
  players uncertain which card moved; `known_by` handles only hand to hidden.
- Nearly all the time of `./verify` goes to the random games of `properties.rs`; the slowest are those
  with cards set aside, cards cast as several things, and waterbending. Next to speed up:
  `Game::working` runs through all abilities for each question, so an index of the active ones
  would help (M9), and `Game::as_played` copies the game for each card exiled face down. Simple
  decks: about 130 games per second on one thread, with anthems 85.
- Each example of an `implemented` rule needs a test with the tag `RULE#n`, or a reason
  (`ledger.py set` with "RULE#n reason"). `rules/milestones.py examples` checks it, and has to be
  among the criteria of every milestone from M6 on.

## Known problems
- Choosing a protector among several opponents (310.9a, 704.5x) is written but can't
  be tested before M8.
- Only two-player games (multiplayer is M8). Redistributing life totals (119.7, 119.8) waits
  for it too.
- Casting face down isn't offered when an effect lets a player cast a certain card while
  something resolves or while searching.
- `Boost` counts a computed amount below zero as zero (107.1b); doubling is `Multiply`.
