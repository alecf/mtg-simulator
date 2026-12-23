//! Keyword actions that dig, pay, vote, and bend. CR 701.38, 701.55, 701.57, 701.59, 701.61,
//! 701.65, 701.66, 701.69, 701.72.

use Step::*;
use mtg_cards::scenario::*;
use mtg_engine::types::CardType;

const CARDS: &str = r#"[
  (name: "Kill", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [])], effects: [Destroy(Target(0))])]),
  (name: "Banish", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [])], effects: [Move(what: Target(0), to: Exile)])]),
  (name: "Bounce", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [])], effects: [Move(what: Target(0), to: Hand)])]),
  (name: "Laelia's Echo", types: [Enchantment], abilities: [
    Triggered(when: Moves(what: [OwnedBy(You)], from: Library, to: Exile), together: true,
      body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Discover Zero", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Act(act: Discover, count: N(0))])]),
  (name: "Known Find", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [
      Act(act: Discover, count: N(4), slot: "it"),
      GainLife(who: You, amount: ManaValue(Slot("it")))])]),
  (name: "Hive", types: [Artifact], abilities: [
    Activated(cost: [Mana("{0}")], body: (targets: [(what: [Type(Creature)])], effects: [
      Act(act: Assimilate, what: Target(0), slot: "taken"), Link("taken")])),
    Static(what: [Among(Linked("taken"))], does: [Boost(power: N(5), toughness: N(0))])]),
  (name: "On Discovery", types: [Enchantment], abilities: [
    Triggered(when: Does(act: Discover), body: (effects: [
      GainLife(who: You, amount: N(100))]))]),
  (name: "Bend Watcher", types: [Enchantment], abilities: [
    Triggered(when: Does(act: Airbend, who: You), body: (effects: [
      GainLife(who: You, amount: N(1))])),
    Triggered(when: Does(act: Earthbend, who: You), body: (effects: [
      GainLife(who: You, amount: N(10))]))]),
  (name: "Air", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [])], effects: [Act(act: Airbend, what: Target(0))])]),
  (name: "Air Spell", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [In(Stack), Spell])], effects: [
      Act(act: Airbend, what: Target(0))])]),
  (name: "Pricey", mana_cost: "{9}", types: [Creature], power: 9, toughness: 9, abilities: [
    AlternativeCost(cost: [Mana("{1}")])]),
  (name: "Extra", mana_cost: "{9}", types: [Creature], power: 9, toughness: 9, abilities: [
    AdditionalCost([Life(N(3))])]),
  (name: "Take It", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(targets: [(what: [])], effects: [
      Act(act: Assimilate, what: Target(0), slot: "it"),
      GainLife(who: You, amount: Power(Slot("it")))])]),
  (name: "Mender", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [Heal(Target(0))])]),
  (name: "Both Evil", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [VillainousChoice(who: Players, slot: "they", options: [
      [Sacrifice(who: Slot("they"), what: [Type(Creature)])],
      [LoseLife(who: Slot("they"), amount: N(Count))]])])]),
  (name: "Pay In Full", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [MayPay(who: You, cost: [CollectEvidence(N(0))], then: [
      GainLife(who: You, amount: N(1))])])]),
]"#;

fn scenario() -> Scenario {
    Scenario::new().define(&CARDS.replace("N(Count)", "Count(All([Type(Creature)]))"))
}
/// Battlefield and hand of A, then of B.
fn play(a: [&str; 2], b: [&str; 2]) -> Play {
    let s = scenario().battlefield(A, a[0]).hand(A, a[1]).library(A, "8 Forest");
    s.battlefield(B, b[0]).hand(B, b[1]).library(B, "8 Forest").start(A, PrecombatMain)
}
const NOBODY: [&str; 2] = ["", ""];

fn size(s: &Play, name: &str) -> (i32, i32) {
    let c = s.game.chars(s.permanent(name));
    (c.power.unwrap(), c.toughness.unwrap())
}
fn sorted(mut v: Vec<String>) -> Vec<String> {
    v.sort();
    v
}
fn hand(s: &Play, p: PlayerId) -> Vec<String> {
    sorted(s.names(p, Zone::Hand))
}
fn vote(s: &mut Play, p: PlayerId, i: usize) {
    s.expects(p, Reason::Vote).answer(Answer::Choose(i));
}

// ---- Discover ----

fn favor(library: &str, field: &str) -> Play {
    let mut s = scenario()
        .battlefield(A, &format!("3 Mountain; Hill Giant; {field}"))
        .hand(A, "Etali's Favor")
        .library(A, library)
        .start(A, PrecombatMain);
    s.begin_cast(A, "Etali's Favor").target(&["Hill Giant"]).pay().resolve();
    s
}
// Craw Wurm costs {4}{G}{G}, Gray Ogre {2}{R}. [CR 701.57a]
#[test]
fn etalis_favor() {
    let mut s = favor("Forest; Craw Wurm; Gray Ogre; Memnite; Swamp", "");
    s.pass().pass().expects(A, Reason::CastNow);
    assert_eq!(s.candidates(), ["Gray Ogre"]);
    assert_eq!(sorted(s.names(A, Zone::Exile)), ["Craw Wurm", "Forest", "Gray Ogre"]);
    s.select(&["Gray Ogre"]);
    assert_eq!(s.stack(), ["Gray Ogre"]);
    let library = s.names(A, Zone::Library);
    assert_eq!(library[2..], ["Swamp", "Memnite"]);
    assert_eq!(sorted(library[..2].to_vec()), ["Craw Wurm", "Forest"]);
    s.resolve();
    assert_eq!((size(&s, "Gray Ogre"), size(&s, "Hill Giant")), ((2, 2), (4, 4)));
}
// [CR 701.57a]
#[test]
fn not_casting_what_was_discovered() {
    let mut s = favor("Forest; Gray Ogre; Memnite", "");
    s.pass().pass().expects(A, Reason::CastNow).select(&[]);
    assert_eq!((hand(&s, A), s.stack().len()), (vec!["Gray Ogre".to_string()], 0));
    assert_eq!(s.names(A, Zone::Library), ["Forest", "Memnite"]);
}
// Without anything to find, and "whenever you discover" even so. The cards are exiled one at
// a time, as its rulings say. [CR 701.57a, 701.57b]
#[test]
fn discovering_nothing() {
    let mut s = favor("Forest; Craw Wurm; Swamp", "On Discovery; Laelia's Echo");
    s.resolve();
    assert_eq!((s.names(A, Zone::Library).len(), hand(&s, A).len()), (3, 0));
    while s.decision().reason == Reason::TriggerOrder {
        s.answer(Answer::Choose(0));
    }
    while !s.stack().is_empty() {
        s.resolve();
    }
    assert_eq!(s.life(A), 20 + 100 + 3);
}
// "The discovered card", in the hand or cast. [CR 701.57c]
#[test]
fn the_discovered_card() {
    for cast in [true, false] {
        let s = scenario().hand(A, "Known Find").library(A, "Forest; Craw Wurm; Hill Giant");
        let mut s = s.start(A, PrecombatMain);
        s.cast(A, "Known Find").pay().pass().pass().expects(A, Reason::CastNow);
        s.select(if cast { &["Hill Giant"] } else { &[] });
        assert_eq!(s.life(A), 24);
    }
}
// The same number again, once a turn. [CR 701.57a, 701.57b]
#[test]
fn curator_of_suns_creation() {
    let mut s = favor("Gray Ogre; Craw Wurm; Memnite; Swamp", "Curator of Sun's Creation");
    s.pass().pass().expects(A, Reason::CastNow).select(&[]);
    assert_eq!(s.stack(), ["Curator of Sun's Creation ability"]);
    s.pass().pass().expects(A, Reason::CastNow).select(&[]);
    assert_eq!(
        (hand(&s, A), s.stack().len()),
        (vec!["Gray Ogre".to_string(), "Memnite".to_string()], 0)
    );
}
// "Until you reveal": they stay in the library meanwhile. The Equipment is attached to it.
#[test]
fn rohirrim_chargers() {
    let mut s = scenario()
        .battlefield(A, "Rohirrim Chargers")
        .library(A, "Forest; Craw Wurm; Grafted Wargear; Swamp")
        .start(A, PrecombatMain);
    s.to(DeclareAttackers).attack(&["Rohirrim Chargers"]).yes_no(A, Reason::MayPay, true);
    s.resolve();
    assert_eq!(size(&s, "Rohirrim Chargers"), (7, 6));
    let library = s.names(A, Zone::Library);
    assert_eq!((library.len(), library[2].as_str()), (3, "Swamp"));
    let mut s = scenario()
        .battlefield(A, "Rohirrim Chargers")
        .library(A, "Forest; Craw Wurm")
        .start(A, PrecombatMain);
    s.to(DeclareAttackers).attack(&["Rohirrim Chargers"]).yes_no(A, Reason::MayPay, true);
    s.resolve();
    assert_eq!((size(&s, "Rohirrim Chargers"), s.names(A, Zone::Library).len()), ((4, 4), 2));
}

// ---- Evidence ----

fn evidence(graveyard: &str) -> Play {
    let s = scenario().battlefield(A, "2 Forest").hand(A, "Vitu-Ghazi Inspector");
    let mut s = s.graveyard(A, graveyard).library(A, "5 Forest").start(A, PrecombatMain);
    s.begin_cast(A, "Vitu-Ghazi Inspector");
    s
}
// Whether it was collected is remembered. [CR 701.59a, 701.59c, 607.2i]
#[test]
fn vitu_ghazi_inspector() {
    // 6, 4, 0, and 0.
    let mut s = evidence("Craw Wurm; Hill Giant; Memnite; Forest");
    s.expects(A, Reason::OptionalCosts).choose(Choice::OptionalCost(0)).pay();
    s.expects(A, Reason::PayCost);
    let Kind::Gather { from, .. } = &s.decision().kind else { panic!() };
    let names = s.candidates();
    let one = |name| {
        let i = names.iter().position(|n| n == name).unwrap();
        Answer::Select(vec![from[i]])
    };
    let few = [one("Hill Giant"), one("Memnite"), Answer::Select(vec![])];
    for answer in few {
        s.refuses(answer);
    }
    // More than needed is fine.
    s.select(&["Craw Wurm", "Memnite"]);
    assert_eq!(sorted(s.names(A, Zone::Exile)), ["Craw Wurm", "Memnite"]);
    s.resolve().target(&["Vitu-Ghazi Inspector"]).resolve();
    assert_eq!((size(&s, "Vitu-Ghazi Inspector"), s.life(A)), ((2, 4), 22));
    let mut s = evidence("Craw Wurm; Hill Giant; Memnite; Forest");
    s.expects(A, Reason::OptionalCosts).choose(Choice::Done).pay().resolve();
    assert_eq!((s.stack().len(), s.names(A, Zone::Graveyard).len()), (0, 4));
}
// [CR 701.59b]
#[test]
fn too_little_evidence() {
    let s = evidence("Hill Giant; Memnite; Forest");
    assert_ne!(s.decision().reason, Reason::OptionalCosts);
    let s = scenario().battlefield(A, "Forensic Researcher").battlefield(B, "Hill Giant");
    let s = s.graveyard(A, "Memnite; Forest; Bounce").start(A, PrecombatMain);
    let researcher = s.permanent("Forensic Researcher");
    let second = Choice::Activate { obj: researcher, ability: 1 };
    assert!(!s.options().contains(&second));
}
// [CR 701.59a]
#[test]
fn surveillance_monitor() {
    let start = || {
        let s =
            scenario().battlefield(A, "4 Island; Forensic Researcher").battlefield(B, "Hill Giant");
        let s = s.hand(A, "Surveillance Monitor").graveyard(A, "2 Gray Ogre; Craw Wurm");
        let mut s = s.start(A, PrecombatMain);
        s.cast_and_resolve(A, "Surveillance Monitor").pass().pass();
        s
    };
    let thopters = |s: &Play| s.names(A, Zone::Battlefield).contains(&"Thopter Token".to_string());
    let mut s = start();
    s.yes_no(A, Reason::MayPay, true).select(&["Gray Ogre#1", "Gray Ogre#2"]).resolve();
    assert!(thopters(&s));
    // For any reason.
    let mut s = start();
    s.yes_no(A, Reason::MayPay, false);
    assert!(s.stack().is_empty());
    s.activate_nth("Forensic Researcher", 1).target(&["Hill Giant"]);
    while s.decision().reason == Reason::PaymentOrder {
        s.answer(Answer::Choose(0));
    }
    s.select(&["Craw Wurm"]).resolve();
    assert!(thopters(&s));
    s.resolve();
    assert!(s.tapped("Hill Giant"));
}
// Nothing at all is enough for zero. [CR 701.59a]
#[test]
fn no_evidence_needed() {
    let mut s = scenario().hand(A, "Pay In Full").graveyard(A, "Memnite").start(A, PrecombatMain);
    s.cast(A, "Pay In Full").pay().pass().pass().yes_no(A, Reason::MayPay, true).select(&[]);
    assert_eq!((s.life(A), s.names(A, Zone::Graveyard).len()), (21, 2));
}

// ---- Forage ----

// [CR 701.61a]
#[test]
fn feed_the_cycle() {
    let start = |field: &str, graveyard: &str| {
        let s = scenario().battlefield(A, field).battlefield(B, "Hill Giant");
        s.hand(A, "Feed the Cycle").graveyard(A, graveyard).start(A, PrecombatMain)
    };
    assert!(!start("2 Swamp", "2 Forest").offers("Feed the Cycle"));
    let mut s = start("2 Swamp", "4 Forest");
    s.begin_cast(A, "Feed the Cycle").target(&["Hill Giant"]).pay();
    s.expects(A, Reason::PayCost).select(&["Forest#1", "Forest#2", "Forest#3"]).resolve();
    assert_eq!((s.names(A, Zone::Exile).len(), s.names(B, Zone::Graveyard).len()), (3, 1));
    let mut s = start("3 Swamp", "3 Forest");
    let options = [Choice::PayWith(0), Choice::PayWith(1)];
    s.begin_cast(A, "Feed the Cycle").expects(A, Reason::HowToPay);
    assert_eq!(s.options(), options);
    s.choose(options[1]).target(&["Hill Giant"]).pay().resolve();
    assert_eq!(s.names(A, Zone::Exile).len(), 0);
}
// Either way. [CR 701.61a]
#[test]
fn corpseberry_cultivator() {
    let defs = r#"[(name: "Snack", types: [Artifact], subtypes: ["Food"])]"#;
    let s = scenario().define(defs).battlefield(A, "Corpseberry Cultivator; Snack");
    let mut s = s.graveyard(A, "3 Forest").library(A, "5 Forest").start(A, PrecombatMain);
    s.to(BeginCombat).pass().pass().yes_no(A, Reason::MayPay, true);
    s.expects(A, Reason::HowToPay).choose(Choice::PayWith(1));
    assert_eq!(s.names(A, Zone::Graveyard).len(), 4);
    s.resolve();
    assert_eq!(size(&s, "Corpseberry Cultivator"), (3, 4));
}

// ---- Votes ----

// In turn order from the one whose spell it is. [CR 701.38a, 701.38b]
#[test]
fn plea_for_power() {
    let start = || {
        let mut s = play(["4 Island", "Plea for Power"], NOBODY);
        s.cast(A, "Plea for Power").pay().pass().pass();
        s
    };
    let mut s = start();
    vote(&mut s, A, 0);
    vote(&mut s, B, 0);
    assert!(hand(&s, A).is_empty());
    s.to(End).to(Upkeep);
    assert_eq!(s.game.turn().active, A);
    let mut s = start();
    vote(&mut s, A, 0);
    vote(&mut s, B, 1);
    assert_eq!(hand(&s, A).len(), 3, "it is a tie");
}
// [CR 701.38b]
#[test]
fn councils_judgment() {
    let start = |field: &str| {
        let mut s = play(["3 Plains; Memnite", "Council's Judgment"], [field, ""]);
        s.cast(A, "Council's Judgment").pay().pass().pass();
        s
    };
    let mut s = start("Hill Giant; Gray Ogre; Craw Wurm; Forest");
    let named = |s: &Play, name: &str| {
        let it = Choice::Object(s.permanent(name));
        Answer::Choose(s.options().iter().position(|c| *c == it).unwrap())
    };
    assert_eq!(s.options().len(), 3);
    let (giant, wurm) = (named(&s, "Hill Giant"), named(&s, "Craw Wurm"));
    s.expects(A, Reason::Vote).answer(wurm).expects(B, Reason::Vote).answer(giant);
    assert_eq!(sorted(s.names(B, Zone::Exile)), ["Craw Wurm", "Hill Giant"]);
    let s = start("Forest");
    assert!(s.stack().is_empty(), "there is nothing to vote for");
}
// Each vote counts. [CR 701.38b, 701.38d]
#[test]
fn capital_punishment() {
    let mut s = play(
        ["6 Swamp; 2 Brago's Representative", "Capital Punishment"],
        ["Hill Giant; Gray Ogre; Memnite", "3 Forest"],
    );
    s.cast(A, "Capital Punishment").pay().pass().pass();
    for i in [0, 1, 0] {
        vote(&mut s, A, i);
    }
    vote(&mut s, B, 1);
    s.expects(B, Reason::Sacrifice).select(&["Hill Giant", "Memnite"]);
    s.expects(B, Reason::GraveyardOrder).select(&["Hill Giant", "Memnite"]);
    s.expects(B, Reason::Discard).select(&["Forest#1", "Forest#2"]);
    s.expects(B, Reason::GraveyardOrder).select(&["Forest#1", "Forest#2"]);
    assert_eq!(s.names(B, Zone::Graveyard).len(), 4);
}
// "You may vote an additional time." [CR 701.38d]
#[test]
fn an_optional_vote() {
    let start = || {
        let mut s = play(["4 Island; The Valeyard", "Plea for Power"], NOBODY);
        s.cast(A, "Plea for Power").pay().pass().pass();
        vote(&mut s, A, 1);
        assert_eq!(s.options(), [Choice::Mode(0), Choice::Mode(1), Choice::Done]);
        s
    };
    let mut s = start();
    vote(&mut s, A, 1);
    vote(&mut s, B, 0);
    assert_eq!(hand(&s, A).len(), 3);
    let mut s = start();
    s.choose(Choice::Done);
    vote(&mut s, B, 0);
    assert_eq!(hand(&s, A).len(), 3);
}

// ---- Villainous choices ----

// Even one that does nothing. [CR 701.55a, 701.55b]
#[test]
fn great_intelligences_plan() {
    let start = |a: &str| {
        let mut s = play(["3 Island; 3 Swamp", &format!("Great Intelligence's Plan; {a}")], NOBODY);
        s.begin_cast(A, "Great Intelligence's Plan").target(&["B"]).pay().pass().pass();
        assert_eq!(hand(&s, A).len(), 4);
        s.expects(B, Reason::VillainousChoice);
        s
    };
    let mut s = start("Craw Wurm");
    s.answer(Answer::Choose(0));
    assert_eq!((s.names(A, Zone::Hand).len(), s.stack().len()), (4, 0));
    let mut s = start("Craw Wurm");
    s.answer(Answer::Choose(1)).expects(A, Reason::CastNow).select(&["Craw Wurm"]);
    assert_eq!(s.stack(), ["Craw Wurm"]);
}
// One player after the other: B sees what A's choice did. [CR 701.55d]
#[test]
fn everybody_faces_it() {
    let mut s = play(["Hill Giant", "Both Evil"], ["Gray Ogre", ""]);
    s.cast(A, "Both Evil").pay().pass().pass();
    s.expects(A, Reason::VillainousChoice).answer(Answer::Choose(0));
    if s.decision().reason == Reason::Sacrifice {
        s.select(&["Hill Giant"]);
    }
    s.expects(B, Reason::VillainousChoice).answer(Answer::Choose(1));
    assert_eq!((s.life(A), s.life(B)), (20, 19));
}
// All of it, one time after the other. [CR 701.55c]
#[test]
fn the_valeyard() {
    let mut s = play(["The Valeyard", "Both Evil"], ["Gray Ogre", ""]);
    s.cast(A, "Both Evil").pay().pass().pass();
    s.expects(A, Reason::VillainousChoice).answer(Answer::Choose(1));
    s.expects(B, Reason::VillainousChoice).answer(Answer::Choose(1));
    assert_eq!((s.life(A), s.life(B)), (18, 18));
    s.expects(B, Reason::VillainousChoice).answer(Answer::Choose(0));
    if s.decision().reason == Reason::Sacrifice {
        s.select(&["Gray Ogre"]);
    }
    assert_eq!((s.life(B), s.names(B, Zone::Graveyard).len()), (18, 1));
}

// ---- Airbend ----

// Its owner may cast it for {2}, at the usual times, and for nothing else.
// [CR 701.65a, 118.9, 118.9a]
#[test]
fn whirlwind_technique() {
    let mut s = play(["6 Island; Craw Wurm", "Whirlwind Technique"], ["Pricey; 2 Forest", ""]);
    s.begin_cast(A, "Whirlwind Technique").target(&["A"]).target(&["Craw Wurm", "Pricey"]);
    s.pay().pass().pass().select(&["Forest#1"]);
    assert_eq!(sorted(s.names(A, Zone::Exile)), ["Craw Wurm"]);
    assert!(!s.offers("Craw Wurm"), "there is no mana left");
    s.to_turn(B, PrecombatMain);
    assert!(s.offers("Pricey") && !s.offers("Craw Wurm"));
    s.begin_cast(B, "Pricey").pay().resolve();
    assert_eq!(
        (size(&s, "Pricey"), s.tapped("Forest#1"), s.tapped("Forest#2")),
        ((9, 9), true, true)
    );
    s.to_turn(A, PrecombatMain);
    assert!(s.offers("Craw Wurm"));
}
// Additional costs have to be paid. Once it has been cast, it isn't the same card any more.
// [CR 701.65a, 118.8d]
#[test]
fn additional_costs_of_what_was_airbent() {
    let mut s = play(["2 Forest; Extra", "Air; Banish"], NOBODY);
    s.cast_at(A, "Air", "Extra").resolve();
    s.begin_cast(A, "Extra").pay().resolve();
    assert_eq!((s.life(A), size(&s, "Extra")), (17, (9, 9)));
    s.cast_at(A, "Banish", "Extra").resolve();
    s.to_turn(B, PrecombatMain).to_turn(A, PrecombatMain);
    assert!(!s.offers("Extra"));
}
// Lands can't be played, tokens cease to exist, and spells can be airbent too.
// [CR 701.65a, 701.65b]
#[test]
fn airbending_other_things() {
    let mut s = play(["3 Forest; Bend Watcher", "2 Air"], NOBODY);
    s.cast_at(A, "Air", "Forest#1").resolve().resolve();
    assert_eq!(s.life(A), 21);
    assert!(!s.options().iter().any(|c| matches!(c, Choice::PlayLand(_))));
    let mut s = play(["", "Air Spell"], ["2 Mountain", "Memnite; Shock"]);
    s.to_turn(B, PrecombatMain).cast(B, "Memnite").pay().pass();
    s.cast_at(A, "Air Spell", "Memnite").resolve().priority(B);
    assert_eq!(s.names(B, Zone::Exile), ["Memnite"]);
    s.begin_cast(B, "Memnite").pay().resolve();
    assert_eq!((size(&s, "Memnite"), s.tapped("Mountain#1")), ((1, 1), true));
}

// ---- Earthbend ----

// [CR 701.66a, 701.66b]
#[test]
fn earthbending_lesson() {
    let start = || {
        let mut s = play(
            [
                "3 Mountain; Forest; Swamp; Bend Watcher",
                "Earthbending Lesson; Kill; Banish; Bounce",
            ],
            NOBODY,
        );
        s.begin_cast(A, "Earthbending Lesson").target(&["Swamp"]).pay().resolve();
        assert_eq!(s.stack().len(), 1);
        s.resolve();
        assert_eq!(s.life(A), 30);
        s
    };
    let mut s = start();
    let c = s.game.chars(s.permanent("Swamp"));
    assert!(c.is(CardType::Land) && c.is(CardType::Creature) && c.colors.is_empty());
    assert_eq!((size(&s, "Swamp"), s.can_activate("Swamp")), ((4, 4), true));
    s.to(DeclareAttackers).attack(&["Swamp"]);
    let mut s = start();
    s.cast_at(A, "Kill", "Swamp").resolve();
    assert_eq!(s.names(A, Zone::Graveyard).iter().filter(|n| *n == "Swamp").count(), 1);
    s.resolve();
    assert!(s.tapped("Swamp") && !s.game.chars(s.permanent("Swamp")).is(CardType::Creature));
    let mut s = start();
    s.cast_at(A, "Banish", "Swamp").resolve().resolve();
    assert!(s.tapped("Swamp"));
    let mut s = start();
    s.cast_at(A, "Bounce", "Swamp").resolve();
    assert_eq!((s.stack().len(), s.names(A, Zone::Hand).contains(&"Swamp".to_string())), (0, true));
}
// One that is a creature already becomes 0/0 again and keeps its counters.
// [CR 701.66a]
#[test]
fn earthbending_twice() {
    let mut s = play(
        ["Earth Village Ruffians; Swamp; 3 Mountain; Forest", "Kill; Earthbending Lesson"],
        NOBODY,
    );
    s.cast_at(A, "Kill", "Earth Village Ruffians").resolve().target(&["Swamp"]).resolve();
    assert_eq!(size(&s, "Swamp"), (2, 2));
    s.begin_cast(A, "Earthbending Lesson").target(&["Swamp"]).pay().resolve();
    assert_eq!(size(&s, "Swamp"), (6, 6));
}

// ---- Heal ----

// [CR 701.69a]
#[test]
fn healing() {
    let mut s = play(["2 Mountain; Hill Giant", "2 Shock; Mender"], NOBODY);
    s.cast_at(A, "Shock", "Hill Giant").resolve();
    assert_eq!(s.damage("Hill Giant"), 2);
    s.cast_at(A, "Mender", "Hill Giant").resolve();
    assert_eq!(s.damage("Hill Giant"), 0);
    s.cast_at(A, "Shock", "Hill Giant").resolve();
    assert_eq!(s.damage("Hill Giant"), 2);
}
// [CR 701.69a]
#[test]
fn dr_mccoy() {
    let mut s = play(
        ["4 Plains; 3 Mountain; Gray Ogre; Hill Giant", "Dr. McCoy, Surly Surgeon; 2 Shock"],
        NOBODY,
    );
    s.cast_and_resolve(A, "Dr. McCoy, Surly Surgeon").target(&["Gray Ogre"]).resolve();
    s.cast_at(A, "Shock", "Gray Ogre").resolve();
    assert_eq!((size(&s, "Gray Ogre"), s.damage("Gray Ogre")), ((3, 3), 2));
    s.cast_at(A, "Shock", "Gray Ogre").resolve();
    assert_eq!((size(&s, "Gray Ogre"), s.damage("Gray Ogre")), ((2, 2), 0));
}

// ---- Assimilate ----

fn kinds(s: &Play, name: &str) -> Vec<&'static str> {
    s.game.chars(s.permanent(name)).subtypes.iter().map(|t| t.name()).collect()
}
// It enters as one already, with the counter. [CR 701.72b]
#[test]
fn borg_queen() {
    let s = scenario().battlefield(A, "6 Swamp").hand(A, "Borg Queen, Perfection Manifest");
    let mut s = s.graveyard(B, "Hill Giant").start(A, PrecombatMain);
    s.cast_and_resolve(A, "Borg Queen, Perfection Manifest").target(&["Hill Giant"]).resolve();
    let giant = s.permanent("Hill Giant");
    let c = s.game.chars(giant);
    assert!(c.is(CardType::Artifact) && c.is(CardType::Creature));
    assert_eq!((size(&s, "Hill Giant"), kinds(&s, "Hill Giant")), ((6, 4), vec!["Borg"]));
    assert_eq!(s.game.object(giant).unwrap().controller, Some(A));
}
// A permanent, which may be anything. Only creature types are lost. [CR 701.72a, 701.72c]
#[test]
fn assimilating_permanents() {
    let mut s = play(["", "2 Take It"], ["Hill Giant; Hidden Nursery", ""]);
    s.cast_at(A, "Take It", "Hill Giant").resolve();
    let giant = s.permanent("Hill Giant");
    assert_eq!(s.game.object(giant).unwrap().controller, Some(A));
    assert_eq!((size(&s, "Hill Giant"), kinds(&s, "Hill Giant")), ((4, 4), vec!["Borg"]));
    assert_eq!(s.life(A), 24, "it is the one that was assimilated");
    s.cast_at(A, "Take It", "Hidden Nursery").pass().pass();
    // Without power or toughness it is a 0/0 with a counter.
    assert_eq!(
        sorted(kinds(&s, "Hidden Nursery").iter().map(|k| k.to_string()).collect()),
        ["Borg", "Cave"]
    );
    assert_eq!(s.life(A), 25);
}
// "Assimilated with [this]" is about nothing else that was assimilated. [CR 701.72c, 607.2a]
#[test]
fn assimilated_with_this() {
    let mut s = play(["Hive", "Take It"], ["Hill Giant; Gray Ogre", ""]);
    s.cast_at(A, "Take It", "Gray Ogre").resolve();
    s.activate("Hive").target(&["Hill Giant"]).pay().resolve();
    assert_eq!((size(&s, "Hill Giant"), size(&s, "Gray Ogre")), ((9, 4), (3, 3)));
}
