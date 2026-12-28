//! What single cards that are played a great deal ask for, with several opponents: an attack that is
//! called off and made on somebody else, blocks by all creatures or none, the first ability of a turn.

use Step::*;
use mtg_cards::scenario::*;
use mtg_engine::types::CounterKind;

const CARDS: &str = r#"[
  (name: "Bear", types: [Creature], power: 2, toughness: 2),
  (name: "Giant", types: [Creature], subtypes: ["Giant"], power: 3, toughness: 3),
  (name: "Ogre", types: [Creature], power: 5, toughness: 5),
  (name: "Gambit", mana_cost: "{0}", types: [Instant], abilities: [Spell(effects: [
    Note(what: All([Type(Creature), Attacking]), slot: "those"),
    RemoveFromCombat(Slot("those")),
    Untap(Slot("those")),
    Extra(what: [Combat]),
    Rules(rules: [
      Must(what: Attack(what: [Among(Slot("those"))])),
      Cant(what: Attack(what: [Among(Slot("those"))], whom: Each([You, All([Type(Planeswalker), ControlledBy(You)])])))],
      until: DuringNextPhase)])]),
  (name: "Kraken", types: [Creature], power: 8, toughness: 8, abilities: [
    Cant(what: BeBlockedByFewerThanAll([This]))]),
  (name: "Tie Down", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [Tap(Target(0))])]),
  (name: "Teacher", types: [Creature], power: 0, toughness: 4, abilities: [
    Activated(cost: [Tap], body: (targets: [(what: [Type(Creature)])], effects: [
      Lasting(what: Target(0), does: [Gain([Replace(
        would: Damage(by: [This], to: [Player], combat: Some(true)),
        does: [Prevent(None), Also([Draw(who: Each([You, TriggeringPlayer]), count: Half(of: Stored("prevented")))])])])])]))]),
  (name: "Anomaly", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
    ForEach(what: Opponents, slot: "they", do: [
      Choose(from: [In(Battlefield), Type(Creature), ControlledBy(Slot("they"))], slot: "it"),
      Note(what: Each([Slot("those"), Slot("it")]), slot: "those")]),
    Choose(from: [Among(Slot("those"))], slot: "one"),
    Create(token: CopyOf(of: Slot("one"), except: [Is([
      Base(power: Power(Slot("those")), toughness: Toughness(Slot("those"))),
      Colors(colors: []), CardTypes(types: [Creature]), Subtypes(types: ["Eldrazi"])])]))])]),
  (name: "Growth", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [PutCounters(kind: "+1/+1", on: Target(0))])]),
  (name: "Hojo", types: [Enchantment], abilities: [
    CostChange(of: Abilities(activated_by: You, targets: [Type(Creature), ControlledBy(You)], first: true),
      by: Less(mana: "{2}"), only_if: TurnOf(You))]),
  (name: "Blesser", types: [Artifact], abilities: [
    Activated(cost: [Mana("{2}")], body: (targets: [(what: [Type(Creature)])], effects: [
      GainLife(who: You, amount: N(1))]))]),
  (name: "Banner", types: [Enchantment], abilities: [
    Triggered(when: AttacksWith(who: You, power: 6), body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Nymph", types: [Creature], power: 1, toughness: 3, abilities: [
    Activated(cost: [Tap], body: (targets: [(what: [Other, ControlledBy(You)])], effects: [
      MoveCounters(count: N(1), from: Target(0), onto: This, lacking: true)]))]),
  (name: "Charge", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [PutCounters(kind: "charge", on: Target(0), count: N(2))])]),
  (name: "Mirror", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [
      Rules(rules: [Replace(would: Enter(what: [Type(Creature)]), next: Time, does: [CopyOf(of: Target(0))])])])]),
  (name: "Pair", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [Create(token: New(types: [Creature], subtypes: ["Soldier"], power: N(1), toughness: N(1)), count: N(2))])]),
  (name: "Bear Now", mana_cost: "{0}", types: [Creature], power: 2, toughness: 2),
  (name: "Exchanger", mana_cost: "{0}", types: [Creature], power: 5, toughness: 3, abilities: [
    Replace(would: Enter(), does: [First([
      Choose(from: [Type(Creature), Other], min: N(0), slot: "it"), Change([ExchangeText(Slot("it"))])])]),
    Triggered(when: Step(step: Upkeep, whose: You), body: (effects: [LoseLife(who: You, amount: N(3))]))]),
]"#;

fn three() -> Scenario {
    Scenario::of(3).define(CARDS)
}
fn scene() -> Scenario {
    Scenario::new().define(CARDS)
}
/// Whether this attack is allowed.
fn allowed(s: &Play, attack: &'static [(&'static str, &'static str)]) -> bool {
    let mut s = s.clone();
    std::panic::catch_unwind(std::panic::AssertUnwindSafe(move || {
        s.attack_at(attack);
    }))
    .is_ok()
}
fn blocks(s: &Play, block: &'static [(&'static str, &'static str)]) -> bool {
    let mut s = s.clone();
    std::panic::catch_unwind(std::panic::AssertUnwindSafe(move || {
        s.block(block);
    }))
    .is_ok()
}
fn counters(s: &Play, on: &str, kind: &str) -> u32 {
    let all = &s.game.object(s.permanent(on)).unwrap().counters;
    all.get(&CounterKind::new(kind)).copied().unwrap_or(0)
}

// All that attacked have to again, but not the one who called it off, and only in that combat.
// [CR 500.8, 506.4, 508.1c, 508.1d]
#[test]
fn an_attack_on_somebody_else() {
    let s = three().battlefield(A, "Bear; Giant; Ogre").hand(B, "Gambit");
    let mut s =
        s.library(A, "9 Bear").library(B, "9 Bear").library(C, "9 Bear").start(A, DeclareAttackers);
    s.attack_at(&[("Bear", "B"), ("Giant", "C")]).to(DeclareBlockers);
    s.priority(B).cast(B, "Gambit").resolve();
    assert!(!s.tapped("Bear") && !s.tapped("Giant"));
    s.to(DeclareAttackers);
    assert_eq!((s.life(B), s.life(C)), (20, 20));
    assert!(!allowed(&s, &[("Bear", "B"), ("Giant", "C")]));
    assert!(!allowed(&s, &[("Giant", "C")]));
    // The one that hadn't attacked may attack whom it likes, or nobody.
    assert!(allowed(&s, &[("Bear", "C"), ("Giant", "C"), ("Ogre", "B")]));
    s.attack_at(&[("Bear", "C"), ("Giant", "C")]).to(PostcombatMain);
    assert_eq!((s.life(B), s.life(C)), (20, 15));
    s.to_turn(A, DeclareAttackers);
    assert!(allowed(&s, &[("Bear", "B")]));
}

// Only those of the player it attacks, but all of those, also one that is tapped. [CR 509.1b]
#[test]
fn all_that_the_defender_has() {
    let s = three().battlefield(A, "Kraken").battlefield(B, "Bear; Giant").battlefield(C, "Ogre");
    let mut s = s.hand(A, "Tie Down").start(A, PrecombatMain);
    let mut tied = s.clone();
    s.to(DeclareAttackers).attack_at(&[("Kraken", "B")]).to(DeclareBlockers);
    assert!(!blocks(&s, &[("Bear", "Kraken")]));
    assert!(blocks(&s, &[("Bear", "Kraken"), ("Giant", "Kraken")]));
    assert!(blocks(&s, &[]));
    tied.cast_at(A, "Tie Down", "Giant").resolve();
    tied.to(DeclareAttackers).attack_at(&[("Kraken", "B")]).to(PostcombatMain);
    assert_eq!(tied.life(B), 12);
}

// That player, whoever it is, and nobody else. Half of 5 is 2. [CR 107.1a, 615.5]
#[test]
fn both_learn_from_it() {
    let s = three().battlefield(A, "Teacher; Ogre").library(A, "5 Bear").library(B, "5 Bear");
    let mut s = s.library(C, "5 Bear").start(A, PrecombatMain);
    s.activate("Teacher").target(&["Ogre"]).resolve();
    s.to(DeclareAttackers).attack_at(&[("Ogre", "C")]).to(PostcombatMain);
    let hands = [A, B, C].map(|p| s.names(p, Zone::Hand).len());
    assert_eq!((s.life(C), hands), (20, [2, 0, 2]));
}

// The sum is what it was as the token was made. [CR 707.9b, 608.2h]
#[test]
fn the_sum_of_their_creatures() {
    let s = three().battlefield(B, "Bear; Ogre").battlefield(C, "Giant").hand(A, "Anomaly; Growth");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Anomaly").pass().pass().pass();
    s.select(&["Bear"]);
    if s.decision().reason != Reason::Priority && s.candidates() == ["Giant"] {
        s.select(&["Giant"]);
    }
    s.select(&["Giant"]);
    let mine = |s: &Play| {
        let id = s
            .game
            .battlefield()
            .iter()
            .copied()
            .find(|o| s.game.object(*o).unwrap().controller == Some(A));
        let c = s.game.chars(id.unwrap());
        (c.power, c.toughness, c.subtypes.iter().map(ToString::to_string).collect::<Vec<_>>())
    };
    assert_eq!(mine(&s), (Some(5), Some(5), vec!["Eldrazi".to_string()]));
    s.cast_at(A, "Growth", "Bear").resolve();
    assert_eq!(mine(&s), (Some(5), Some(5), vec!["Eldrazi".to_string()]));
}

// Of each turn of its controller; one that targets another player's creature isn't it, and doesn't
// use it up. [CR 601.2f, 602.2b]
#[test]
fn the_first_one_costs_less() {
    let s = scene().battlefield(A, "Hojo; Blesser; Bear; 2 Island").battlefield(B, "Giant");
    let mut s = s.library(A, "9 Bear").library(B, "9 Bear").start(A, PrecombatMain);
    let tapped = |s: &Play| ["Island#1", "Island#2"].map(|n| s.tapped(n));
    let mut other = s.clone();
    s.activate("Blesser").target(&["Bear"]).resolve();
    assert_eq!((s.life(A), tapped(&s)), (21, [false; 2]));
    s.activate("Blesser").target(&["Bear"]).pay().resolve();
    assert_eq!((s.life(A), tapped(&s)), (22, [true; 2]));
    assert!(!s.can_activate("Blesser"));
    s.to_turn(B, PrecombatMain).priority(A);
    assert!(!s.can_activate("Blesser"));
    s.to_turn(A, PrecombatMain);
    assert!(s.can_activate("Blesser"));
    other.activate("Blesser").target(&["Giant"]).pay().resolve();
    assert_eq!((other.life(A), tapped(&other)), (21, [true; 2]));
    other.activate("Blesser").target(&["Bear"]).resolve();
    assert_eq!(other.life(A), 22);
}

// [CR 508.3d]
#[test]
fn with_that_much_power() {
    for (with, life) in
        [(vec!["Ogre"], 20), (vec!["Ogre", "Bear"], 21), (vec!["Giant", "Bear"], 20)]
    {
        let mut s = scene().battlefield(A, "Banner; Ogre; Giant; Bear").start(A, DeclareAttackers);
        s.attack(&with).to(DeclareBlockers);
        assert_eq!(s.life(A), life, "{with:?}");
    }
}

// One of each kind that it doesn't have. [CR 122.5]
#[test]
fn one_of_each_kind() {
    let s = scene().battlefield(A, "Nymph; Bear").hand(A, "2 Growth; Growth; Charge");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Growth", "Bear").resolve().cast_at(A, "Growth", "Bear").resolve();
    s.cast_at(A, "Charge", "Bear").resolve();
    let mut has = s.clone();
    s.activate("Nymph").target(&["Bear"]).resolve();
    assert_eq!((counters(&s, "Nymph", "+1/+1"), counters(&s, "Nymph", "charge")), (1, 1));
    assert_eq!((counters(&s, "Bear", "+1/+1"), counters(&s, "Bear", "charge")), (1, 1));
    has.cast_at(A, "Growth", "Nymph").resolve();
    has.activate("Nymph").target(&["Bear"]).resolve();
    assert_eq!((counters(&has, "Nymph", "+1/+1"), counters(&has, "Nymph", "charge")), (1, 1));
    assert_eq!((counters(&has, "Bear", "+1/+1"), counters(&has, "Bear", "charge")), (2, 1));
}

// All that enter together, but nothing that comes later. [CR 614.12, 614.3]
#[test]
fn the_next_ones_to_enter() {
    let s =
        scene().battlefield(A, "Ogre").hand(A, "Mirror; Pair; Bear Now").start(A, PrecombatMain);
    let mut s = s;
    s.cast_at(A, "Mirror", "Ogre").resolve().cast(A, "Pair").resolve();
    s.cast(A, "Bear Now").resolve();
    let mut all = s.names(A, Zone::Battlefield);
    all.sort_unstable();
    assert_eq!(all, ["Bear Now", "Ogre", "Ogre", "Ogre"]);
}

// The controller of the creature that has the words now is "you". [CR 612.5, 109.5]
#[test]
fn words_that_changed_places() {
    let s = three().battlefield(C, "Bear").hand(A, "Exchanger");
    let s = s.library(A, "9 Bear").library(B, "9 Bear").library(C, "9 Bear");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Exchanger").pass().pass().pass().select(&["Bear"]);
    s.to_turn(A, Draw);
    assert_eq!((s.life(A), s.life(B), s.life(C)), (20, 20, 17));
    let c = s.game.chars(s.permanent("Exchanger"));
    assert_eq!((c.power, c.toughness), (Some(5), Some(3)));
}
