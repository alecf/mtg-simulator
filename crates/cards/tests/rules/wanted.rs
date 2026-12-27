//! What single cards needed: other numbers of modes, things that go together, "as though its
//! power were greater", and numbers that no other card asks for.

use Step::*;
use mtg_cards::scenario::*;
use mtg_engine::types::CardType;

const CARDS: &str = r#"[
  // Modes.
  (name: "Will", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(modes: (if_so: (cond: Exists([Type(Artifact), ControlledBy(You)]), max: 2), options: [
      (effects: [GainLife(who: You, amount: N(1))]),
      (effects: [GainLife(who: You, amount: N(10))]),
    ]))]),
  (name: "Monument", types: [Enchantment], abilities: [
    Triggered(when: GainsLife(who: Opponents), body: (modes: (fresh: Turn, options: [
      (effects: [GainLife(who: You, amount: N(1))]),
      (effects: [GainLife(who: You, amount: N(10))]),
    ])))]),
  (name: "Pact", types: [Enchantment], abilities: [
    Triggered(when: GainsLife(who: Opponents), body: (modes: (fresh: Ever, options: [
      (effects: [GainLife(who: You, amount: N(1))]),
      (effects: [GainLife(who: You, amount: N(10))]),
    ])))]),
  (name: "Bowls", types: [Artifact], abilities: [
    Activated(cost: [Mana("{0}")], body: (modes: (fresh: Ever, options: [
      (effects: [GainLife(who: You, amount: N(1))]),
      (effects: [GainLife(who: You, amount: N(10))]),
    ])))]),
  (name: "Whim", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(modes: (random: true, options: [
      (effects: [GainLife(who: You, amount: N(1))]),
      (effects: [GainLife(who: You, amount: N(10))]),
      (targets: [(what: [Type(Creature)])], effects: [Destroy(Target(0))]),
    ]))]),
  (name: "Up To Artifacts", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(modes: (number: (N(0), Count(All([Type(Artifact), ControlledBy(You)]))), options: [
      (effects: [GainLife(who: You, amount: N(1))]),
      (effects: [GainLife(who: You, amount: N(10))]),
      (effects: [GainLife(who: You, amount: N(100))]),
    ]))]),
  (name: "Different Players", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(modes: (min: 1, max: 3, other_players: true, options: [
      (targets: [(what: [Player])], effects: [GainLife(who: Target(0), amount: N(1))]),
      (targets: [(what: [Player])], effects: [GainLife(who: Target(0), amount: N(10))]),
      (targets: [(what: [Player])], effects: [GainLife(who: Target(0), amount: N(100))]),
    ]))]),
  (name: "Life For B", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [GainLife(who: You, amount: N(1))])]),
  // Strength.
  (name: "Pilot", types: [Creature], power: 1, toughness: 1, abilities: [
    StrongerFor(to: [Crew], by: N(2))]),
  (name: "Rider", types: [Creature], power: 1, toughness: 4, abilities: [
    StrongerFor(to: [Crew, Saddle], by: N(2))]),
  (name: "Heavy", types: [Creature], power: 0, toughness: 4, abilities: [
    UsesToughness(what: [This], to: [Crew])]),
  (name: "Ship", types: [Artifact], subtypes: ["Vehicle"], power: 5, toughness: 5, abilities: [
    Named(word: Crew, n: N(3))]),
  (name: "Horse", types: [Creature], power: 2, toughness: 2, abilities: [
    Named(word: Saddle, n: N(3))]),
  // Landwalk.
  (name: "Islander", types: [Creature], power: 1, toughness: 1, abilities: [
    Landwalk([Subtype("Island")])]),
  (name: "Woodsman", types: [Creature], power: 1, toughness: 1, abilities: [
    Landwalk([Subtype("Forest")])]),
  (name: "Both Walker", types: [Creature], power: 1, toughness: 1, abilities: [
    Landwalk([Subtype("Island")]), Landwalk([Subtype("Forest")])]),
  (name: "Drain The Sea", types: [Enchantment], abilities: [
    Static(what: [Type(Creature)], does: [LoseThese([Landwalk([Subtype("Island")])])])]),
  (name: "Sea Wall", types: [Enchantment], abilities: [
    BlockAsThough(whom: [], keyword: Landwalk, has: false, land: [Subtype("Island")])]),
  (name: "Sink Islanders", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [Destroy(All([Type(Creature), HasExactly(Landwalk([Subtype("Island")]))]))])]),
  // X.
  (name: "At Least One", types: [Artifact], abilities: [
    Activated(cost: [Mana("{X}"), XIs(Ge, N(1))], body: (effects: [GainLife(who: You, amount: X)]))]),
  (name: "Spell Of One", mana_cost: "{X}", types: [Instant], abilities: [
    AdditionalCost([XIs(Ge, N(1))]),
    Spell(effects: [GainLife(who: You, amount: X)])]),
  (name: "Essence", types: [Artifact], abilities: [
    Replace(would: Enter(), does: [Counters(kind: "elixir", count: N(3))]),
    Activated(cost: [RemoveCounters(kinds: ["elixir"], count: Counters("elixir", This))],
      x: Counters("elixir", This), x_as_paid: true,
      body: (effects: [GainLife(who: You, amount: Times(2, X))]))]),
  (name: "Storage", types: [Land], abilities: [
    Activated(cost: [Tap, RemoveCounters(kinds: ["charge"], count: X)],
      body: (effects: [AddManaOf(choices: These([Blue]), count: X)]))]),
  (name: "Four Drop", mana_cost: "{4}", types: [Artifact]),
  // Flashback costs.
  (name: "Echoing", mana_cost: "{1}", types: [Sorcery], abilities: [
    Spell(effects: [GainLife(who: You, amount: N(1))]),
    Named(word: Flashback, cost: [Mana("{3}")])]),
  (name: "Cheap Echo", types: [Enchantment], abilities: [
    CostChange(of: Spells(cast_by: You, paid: "Flashback"), by: Less(mana: "{2}"))]),
  (name: "Dear Echo", types: [Enchantment], abilities: [
    CostChange(of: Spells(paid: "Flashback"), by: More([Mana("{2}")]))]),
  (name: "Own Echo", mana_cost: "{1}", types: [Sorcery], abilities: [
    Spell(effects: [GainLife(who: You, amount: N(1))]),
    Named(word: Flashback, cost: [Mana("{3}")]),
    CostChange(of: This, by: Less(mana: "{1}"), only_if: Paid("Flashback"),
      times: Count(All([Type(Artifact), ControlledBy(You)])))]),
  // Things that go together.
  (name: "Small Total", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(targets: [(what: [Type(Creature)], min: N(0), max: N(9), together: [Total(Power, Le, N(4))])],
      effects: [Destroy(Target(0))])]),
  (name: "Two Players", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(targets: [(what: [Type(Creature)], min: N(2), max: N(2), together: [DifferentPlayers])],
      effects: [Destroy(Target(0))])]),
  (name: "Dig", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [
      Search(what: [Type(Creature)], max: N(3), together: [DifferentNames], slot: "it"),
      Move(what: Slot("it"), to: Hand), Shuffle()])]),
  (name: "Creature And Land", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [
      Choose(from: [In(Graveyard), OwnedBy(You)], min: N(0), max: N(2),
        together: [OneEach([[Type(Creature)], [Type(Land)]])], slot: "it"),
      Move(what: Slot("it"), to: Hand)])]),
  (name: "Share", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [
      Choose(from: [Type(Creature)], min: N(2), max: N(2), together: [ShareCreatureType], slot: "it"),
      Destroy(Slot("it"))])]),
  // Numbers.
  (name: "Powers", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [GainLife(who: You, amount: Different(Power, All([Type(Creature), ControlledBy(You)])))])]),
  (name: "Fullest Hand", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [GainLife(who: You, amount: Most(of: Opponents, each: HandSize(Slot("it"))))])]),
  (name: "Tribe", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [GainLife(who: You, amount: MostOfOneType(All([Type(Creature), ControlledBy(You)])))])]),
  (name: "Red Symbols", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [GainLife(who: You, amount: ManaSymbols([Red], All([Type(Creature), ControlledBy(You)])))])]),
  (name: "Hybrid", mana_cost: "{R/G}{R}{G}{2}", types: [Creature], power: 4, toughness: 4),
  (name: "Three Each", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [
      Damage(to: All([Type(Creature)]), amount: N(3), total: "all"),
      GainLife(who: You, amount: Stored("all"))])]),
  (name: "Shielded", types: [Creature], power: 1, toughness: 1, abilities: [
    Replace(would: Damage(to: [This]), does: [Prevent(N(1))])]),
  // Untapping, and haste for one thing.
  (name: "Seedborn", types: [Enchantment], abilities: [
    AlsoUntaps([Type(Creature), ControlledBy(You)])]),
  (name: "Stiff", types: [Creature], power: 1, toughness: 1, abilities: [
    Cant(what: UntapInStep([This]))]),
  (name: "Elixir", types: [Artifact], abilities: [
    AsThoughHaste(what: [Type(Creature), ControlledBy(You)], to: [Activate])]),
  (name: "Drill", types: [Enchantment], abilities: [
    AsThoughHaste(what: [Type(Creature), ControlledBy(You)], to: [Attack])]),
  (name: "Tapper", types: [Creature], power: 1, toughness: 1, abilities: [
    Activated(cost: [Tap], body: (effects: [GainLife(who: You, amount: N(1))]))]),
  // Changing types over and over.
  (name: "Idol", types: [Artifact], abilities: [
    Activated(cost: [Mana("{0}")], body: (effects: [Lasting(what: This, does: [
      CardTypes(types: [Artifact, Creature]), Subtypes(types: ["Turtle"]),
      Base(power: N(3), toughness: N(3))])]))]),
  (name: "Unmake Artifacts", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [Lasting(what: All([Type(Artifact)]), does: [CardTypes(types: [Land])])])]),
  (name: "Baker", types: [Creature], power: 1, toughness: 1, abilities: [
    Activated(cost: [Mana("{0}")], body: (effects: [Create(token: Named(Food))]))]),
]"#;
fn scene() -> Scenario {
    Scenario::new().define(CARDS).library(A, "9 Forest").library(B, "9 Forest")
}
/// Whether the choice of modes can be ended here.
fn may_stop(s: &Play) -> bool {
    s.options().contains(&Choice::Done)
}

// ---- Modes ----

// "Choose one. If you control an artifact as you cast this spell, you may choose both instead."
// [CR 601.2b, 700.2a]
#[test]
fn both_if_it_is_so() {
    let mut s = scene().hand(A, "Will").start(A, PrecombatMain);
    s.begin_cast(A, "Will").mode(1).pay().resolve();
    assert_eq!(s.life(A), 30);
    let s = scene().battlefield(A, "Memnite").hand(A, "2 Will");
    let mut s = s.start(A, PrecombatMain);
    s.begin_cast(A, "Will").mode(1).expects(A, Reason::Mode);
    assert!(may_stop(&s));
    s.mode(0).pay().resolve();
    assert_eq!(s.life(A), 31);
    s.begin_cast(A, "Will").mode(1).choose(Choice::Done).pay().resolve();
    assert_eq!(s.life(A), 41);
}
// "Choose one that hasn't been chosen this turn." With none left, the ability is removed.
// [CR 603.3c, 700.2b]
#[test]
fn a_mode_not_chosen_this_turn() {
    let s = scene().battlefield(A, "Monument").hand(B, "4 Life For B");
    let mut s = s.start(A, PrecombatMain);
    let cast = |s: &mut Play| {
        s.priority(B).cast(B, "Life For B").pass().pass();
    };
    cast(&mut s);
    s.expects(A, Reason::Mode).mode(0).pass().pass();
    cast(&mut s);
    // The other one is all there is.
    if s.decision().reason == Reason::Mode {
        assert_eq!(s.options(), [Choice::Mode(1)]);
        s.mode(1);
    }
    s.pass().pass();
    assert_eq!(s.life(A), 31);
    cast(&mut s);
    assert!(s.stack().is_empty());
    s.to_turn(B, PrecombatMain);
    cast(&mut s);
    s.expects(A, Reason::Mode);
    assert_eq!(s.options().len(), 2);
}
// "Choose one that hasn't been chosen": by this object. A new one starts afresh, and so does
// another one with the same name. [CR 400.7, 603.3c, 700.2]
#[test]
fn a_mode_never_chosen() {
    let s = scene().battlefield(A, "Pact").hand(B, "3 Life For B").library(B, "9 Forest");
    let mut s = s.start(A, PrecombatMain);
    s.priority(B).cast(B, "Life For B").pass().pass().mode(1).pass().pass();
    s.to_turn(B, PrecombatMain);
    s.cast(B, "Life For B").pass().pass();
    if s.decision().reason == Reason::Mode {
        assert_eq!(s.options(), [Choice::Mode(0)]);
        s.mode(0);
    }
    s.pass().pass();
    assert_eq!(s.life(A), 31);
    s.cast(B, "Life For B").pass().pass();
    assert!(s.stack().is_empty());
}
// The same of an activated ability: when nothing is left to choose, it can't be activated.
// [CR 602.2b, 700.2a]
#[test]
fn an_activated_ability_runs_out_of_modes() {
    let mut s = scene().battlefield(A, "2 Bowls").start(A, PrecombatMain);
    for i in 0..2 {
        s.activate("Bowls#1");
        if s.decision().reason == Reason::Mode {
            s.mode(i);
        }
        s.pay().resolve();
    }
    assert_eq!(s.life(A), 31);
    assert!(!s.can_activate("Bowls#1") && s.can_activate("Bowls#2"));
}
// "Choose one at random": nobody is asked, and only what is legal can be chosen. [CR 700.2]
#[test]
fn a_mode_at_random() {
    let mut s = scene().hand(A, "9 Whim").start(A, PrecombatMain);
    for _ in 0..9 {
        s.begin_cast(A, "Whim").pay().expects(A, Reason::Priority).resolve();
    }
    let gained = s.life(A) - 20;
    let tens = gained / 9;
    assert!(gained > 9 && gained < 90, "always the same mode: {gained} {tens}");
}
// "Choose up to X, where X is the number of artifacts you control." [CR 601.2b, 700.2d]
#[test]
fn as_many_modes_as_something() {
    let s = scene().battlefield(A, "2 Memnite").hand(A, "Up To Artifacts");
    let mut s = s.start(A, PrecombatMain);
    s.begin_cast(A, "Up To Artifacts");
    assert!(may_stop(&s));
    s.mode(2).mode(0).pay().resolve();
    assert_eq!(s.life(A), 121);
}
// "Each mode must target a different player." With two players, there can't be three modes.
// [CR 601.2c, 700.2c]
#[test]
fn each_mode_another_player() {
    let mut s = scene().hand(A, "Different Players").start(A, PrecombatMain);
    s.begin_cast(A, "Different Players").mode(0).mode(2);
    s.expects(A, Reason::Targets);
    assert_eq!(s.candidates(), ["A", "B"]);
    s.target(&["B"]);
    if s.decision().reason == Reason::Targets {
        assert_eq!(s.candidates(), ["A"]);
        s.target(&["A"]);
    }
    s.pay().resolve();
    assert_eq!((s.life(A), s.life(B)), (120, 21));
}

// ---- Strength and landwalk ----

// "Crews Vehicles as though its power were 2 greater", which says nothing about saddling.
// [CR 609.4, 702.122a, 702.171a]
#[test]
fn stronger_for_crewing() {
    let on = |with: &str| scene().battlefield(A, "Ship; Horse").battlefield(A, with);
    let can = |with: &str, what: &str| on(with).start(A, PrecombatMain).can_activate(what);
    assert!(can("Pilot", "Ship") && !can("Pilot", "Horse"));
    assert!(can("Rider", "Ship") && can("Rider", "Horse"));
    assert!(can("Heavy", "Ship") && !can("Heavy", "Horse"));
    let mut s = on("Rider; Memnite").start(A, PrecombatMain);
    let memnite = s.permanent("Memnite");
    s.activate("Horse").refuses(Answer::Select(vec![memnite.into()]));
    s.select(&["Rider"]).resolve();
    assert!(s.tapped("Rider"));
}
// Losing islandwalk leaves forestwalk alone. [CR 113.10b, 702.14a, 702.14c]
#[test]
fn one_landwalk_is_lost() {
    let blocked = |attacker: &str, lands: &str, with: &str| {
        let s = scene().battlefield(A, attacker).battlefield(A, with);
        let s = s.battlefield(B, "Memnite").battlefield(B, lands);
        let mut s = s.start(A, PrecombatMain);
        s.attack(&[attacker]).to(DeclareBlockers);
        s.decision().reason == Reason::Blockers && !s.can_block("Memnite").is_empty()
    };
    for with in ["Drain The Sea", "Sea Wall"] {
        assert!(!blocked("Islander", "Island", "Bonesplitter"));
        assert!(blocked("Islander", "Island", with), "{with}");
        assert!(!blocked("Woodsman", "Forest", with), "{with}");
        assert!(!blocked("Both Walker", "Forest", with), "{with}");
        assert!(blocked("Both Walker", "Island", with), "{with}");
    }
}
// "With islandwalk" isn't "with landwalk". [CR 702.14a]
#[test]
fn with_one_landwalk() {
    let s = scene().battlefield(A, "Islander; Woodsman; Both Walker; Memnite");
    let mut s = s.hand(A, "Sink Islanders").start(A, PrecombatMain);
    s.cast_and_resolve(A, "Sink Islanders");
    assert_eq!(s.names(A, Zone::Battlefield), ["Woodsman", "Memnite"]);
}

// ---- X and costs ----

// "X can't be 0." [CR 107.3a, 601.2b, 602.2b]
#[test]
fn x_cannot_be_zero() {
    let on = |lands: &str| {
        let s = scene().battlefield(A, "At Least One").battlefield(A, lands);
        s.hand(A, "Spell Of One").start(A, PrecombatMain)
    };
    let s = on("Forest (tapped)");
    assert!(!s.can_activate("At Least One") && !s.offers("Spell Of One"));
    let mut s = on("3 Forest");
    s.activate("At Least One").expects(A, Reason::X);
    s.refuses(Answer::Number(0)).x(2).pay().resolve();
    assert_eq!(s.life(A), 22);
    s.begin_cast(A, "Spell Of One").refuses(Answer::Number(0)).x(1).pay().resolve();
    assert_eq!(s.life(A), 23);
}
// "Remove all elixir counters from this: You gain 2 life for each counter removed this way."
// [CR 602.2b]
#[test]
fn counted_before_it_is_paid() {
    let s = scene().battlefield(A, "Essence (3 elixir)").start(A, PrecombatMain);
    let mut s = s;
    s.activate("Essence").pay();
    let it = s.permanent("Essence");
    let there = s.game.observe(A).battlefield;
    assert!(there.iter().any(|o| o.id == it && o.counters.is_empty()));
    s.resolve();
    assert_eq!(s.life(A), 26);
}
// X in the cost of a mana ability, while something is paid for. [CR 107.3a, 605.3b]
#[test]
fn x_in_a_mana_ability() {
    let s = scene().battlefield(A, "Storage (4 charge)").hand(A, "Four Drop");
    let mut s = s.start(A, PrecombatMain);
    assert!(s.offers("Four Drop"));
    s.activate("Storage").expects(A, Reason::X).x(4);
    assert_eq!(s.mana(A).len(), 4);
    s.cast_and_resolve(A, "Four Drop");
    assert!(s.names(A, Zone::Battlefield).contains(&"Four Drop".to_string()));
}
// "Flashback costs you pay cost {2} less", and the same spell from the hand costs as much as
// always. [CR 601.2f, 702.34a]
#[test]
fn flashback_costs_change() {
    // With these on the battlefield, the least number of lands it can be cast with.
    let lands = |with: &str, card: &str, back: bool| {
        (0..9).find(|n| {
            let s = scene().battlefield(A, with).battlefield(A, &format!("Memnite; {n} Forest"));
            let s = if back { s.graveyard(A, card) } else { s.hand(A, card) };
            s.start(A, PrecombatMain).offers(card)
        })
    };
    assert_eq!(lands("Memnite", "Echoing", true), Some(3));
    assert_eq!(lands("Cheap Echo", "Echoing", true), Some(1));
    assert_eq!(lands("Dear Echo", "Echoing", true), Some(5));
    for with in ["Cheap Echo", "Dear Echo"] {
        assert_eq!(lands(with, "Echoing", false), Some(1), "{with}");
    }
    // "This spell costs {1} less to cast this way for each artifact you control."
    assert_eq!(lands("Memnite", "Own Echo", true), Some(1));
    assert_eq!(lands("Memnite", "Own Echo", false), Some(1));
}

// ---- Things that go together ----

// "Any number of target creatures with total power 4 or less." [CR 601.2c]
#[test]
fn targets_with_a_total() {
    let s = scene().battlefield(B, "Hill Giant; 2 Memnite; Craw Wurm").hand(A, "Small Total");
    let mut s = s.start(A, PrecombatMain);
    s.begin_cast(A, "Small Total");
    assert_eq!(s.candidates().len(), 3);
    s.target(&["Hill Giant"]);
    assert_eq!(s.candidates(), ["Memnite", "Memnite"]);
    s.target(&["Memnite"]).expects(A, Reason::Priority).resolve();
    assert_eq!(s.names(B, Zone::Battlefield), ["Memnite", "Craw Wurm"]);
}
// "Two target creatures controlled by different players." [CR 601.2c]
#[test]
fn targets_of_different_players() {
    let s = scene().battlefield(B, "2 Memnite").hand(A, "Two Players");
    assert!(!s.start(A, PrecombatMain).offers("Two Players"));
    let s = scene().battlefield(A, "Hill Giant").battlefield(B, "2 Memnite");
    let mut s = s.hand(A, "Two Players").start(A, PrecombatMain);
    s.begin_cast(A, "Two Players").target(&["Memnite"]);
    assert_eq!(s.candidates(), ["Hill Giant"]);
    s.target(&["Hill Giant"]).resolve();
    assert_eq!(s.names(B, Zone::Battlefield).len(), 1);
}
// "Search for up to three creature cards with different names." Any number can be found, as they
// are in a hidden zone. [CR 201.2b, 701.23b]
#[test]
fn cards_with_different_names() {
    let s = Scenario::new().define(CARDS).library(A, "2 Memnite; 2 Hill Giant; Craw Wurm; Forest");
    let mut s = s.library(B, "Forest").hand(A, "Dig").start(A, PrecombatMain);
    s.cast(A, "Dig").pass().pass().expects(A, Reason::Search);
    assert_eq!(s.candidates().len(), 5);
    s.select(&["Memnite"]);
    assert_eq!(s.candidates().len(), 3);
    s.select(&["Hill Giant"]).select(&[]).expects(A, Reason::Priority);
    assert_eq!(s.names(A, Zone::Hand).len(), 2);
}
// "A creature card and/or a land card." [CR 608.2d]
#[test]
fn one_of_each() {
    let s = scene().graveyard(A, "2 Memnite; 2 Forest; Opt").hand(A, "Creature And Land");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Creature And Land").pass().pass().expects(A, Reason::ChooseObjects);
    assert_eq!(s.candidates().len(), 4);
    s.select(&["Forest"]);
    assert_eq!(s.candidates(), ["Memnite", "Memnite"]);
    s.select(&["Memnite"]).expects(A, Reason::Priority);
    let mut hand = s.names(A, Zone::Hand);
    hand.sort();
    assert_eq!(hand, ["Forest", "Memnite"]);
}
// "Two creatures that share a creature type." What can't be one of two isn't offered.
// [CR 205.3m, 608.2d]
#[test]
fn sharing_a_creature_type() {
    let s = scene().battlefield(A, "Hill Giant; Llanowar Elves").battlefield(B, "Hill Giant");
    let mut s = s.hand(A, "Share").start(A, PrecombatMain);
    s.cast(A, "Share").pass().pass().expects(A, Reason::ChooseObjects);
    assert_eq!(s.candidates(), ["Hill Giant", "Hill Giant"]);
    s.select(&["Hill Giant#1"]).select(&["Hill Giant"]).expects(A, Reason::Priority);
    assert_eq!(s.names(A, Zone::Battlefield), ["Llanowar Elves"]);
}

// ---- Numbers ----

// Memnite 1, Hill Giant 3, twice. [CR 208.1]
#[test]
fn numbers_about_creatures() {
    let s = scene().battlefield(A, "2 Memnite; 2 Hill Giant; Hybrid; Llanowar Elves");
    let s = s.hand(B, "3 Forest").hand(A, "Powers; Fullest Hand; Tribe; Red Symbols");
    let mut s = s.start(A, PrecombatMain);
    let mut gained = |card: &str| {
        let before = s.life(A);
        s.cast_and_resolve(A, card);
        s.life(A) - before
    };
    assert_eq!(gained("Powers"), 3);
    assert_eq!(gained("Fullest Hand"), 3);
    // Two Giants; the Constructs are two as well. [CR 205.3m]
    assert_eq!(gained("Tribe"), 2);
    // {3}{R} twice, and {R/G} and {R}. [CR 107.4e]
    assert_eq!(gained("Red Symbols"), 4);
}
// "Damage dealt this way" is what was dealt, after prevention, and all that a creature with
// little toughness was dealt. [CR 120.4, 615.1]
#[test]
fn all_damage_dealt_this_way() {
    let s = scene().battlefield(A, "Shielded").battlefield(B, "Memnite; Craw Wurm");
    let mut s = s.hand(A, "Three Each").start(A, PrecombatMain);
    s.cast_and_resolve(A, "Three Each");
    assert_eq!(s.life(A), 28);
}

// ---- Untapping and haste ----

// "Untap all creatures you control during each other player's untap step", all at the same time
// as that player's. [CR 502.3]
#[test]
fn untapped_in_another_untap_step() {
    let s = scene().battlefield(A, "Seedborn; Memnite (tapped); Stiff (tapped); Island (tapped)");
    let mut s = s.battlefield(B, "Hill Giant (tapped)").start(A, PrecombatMain);
    s.to_turn(B, Upkeep);
    // What doesn't untap during its controller's untap step does in this one.
    assert!(!s.tapped("Memnite") && !s.tapped("Hill Giant") && !s.tapped("Stiff"));
    assert!(s.tapped("Island"));
}
// "You may activate abilities of creatures you control as though those creatures had haste": they
// can't attack for that, and the other way round. [CR 302.6, 609.4]
#[test]
fn as_though_haste() {
    let on = |with: &str| {
        let s = scene().battlefield(A, "Tapper (sick)").battlefield(A, with);
        s.start(A, PrecombatMain)
    };
    assert!(!on("Island").can_activate("Tapper"));
    let mut s = on("Elixir; Memnite");
    s.activate("Tapper").resolve();
    assert_eq!(s.life(A), 21);
    let mut s = on("Elixir; Memnite");
    s.to(DeclareAttackers);
    assert_eq!(s.can_attack(), ["Memnite"]);
    let mut s = on("Drill");
    assert!(!s.can_activate("Tapper"));
    s.to(DeclareAttackers);
    assert_eq!(s.can_attack(), ["Tapper"]);
}

// ---- Types that change over and over ----

// A hundred effects on one object are worked out in the order of their timestamps, and an effect
// that depends on them waits for them. [CR 613.7, 613.8]
#[test]
fn many_type_changes() {
    let mut s = scene().battlefield(A, "Idol; Bonesplitter").hand(A, "Unmake Artifacts");
    s = s.battlefield(B, "Memnite");
    let mut s = s.start(A, PrecombatMain);
    for _ in 0..100 {
        s.activate("Idol").resolve();
    }
    let c = s.game.chars(s.permanent("Idol"));
    assert_eq!((c.power, c.toughness), (Some(3), Some(3)));
    assert!(c.is(CardType::Creature) && c.is(CardType::Artifact));
    s.cast_and_resolve(A, "Unmake Artifacts");
    let c = s.game.chars(s.permanent("Idol"));
    assert!(c.is(CardType::Land) && !c.is(CardType::Creature) && c.subtypes.is_empty());
    s.activate("Idol").resolve();
    let c = s.game.chars(s.permanent("Idol"));
    assert!(c.is(CardType::Creature) && c.is(CardType::Artifact) && !c.is(CardType::Land));
}

// What made a token is known, also after that has left. [CR 111.1, 111.2]
#[test]
fn what_made_a_token() {
    let mut s = scene().battlefield(A, "Baker").start(A, PrecombatMain);
    s.activate("Baker").resolve();
    let seen = s.game.observe(B);
    let food = seen.battlefield.iter().find(|o| &*o.chars.name == "Food Token").unwrap();
    assert_eq!(food.maker.as_deref(), Some("Baker"));
    let baker = seen.battlefield.iter().find(|o| &*o.chars.name == "Baker").unwrap();
    assert_eq!(baker.maker, None);
}
