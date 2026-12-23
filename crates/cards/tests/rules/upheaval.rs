//! Corners of the layers that an independent review found.

use Step::*;
use mtg_cards::scenario::*;

const CARDS: &str = r#"[
  (name: "Keep", mana_cost: "{0}", types: [Instant], abilities: [Spell(targets: [(what: [])],
    effects: [Lasting(what: Target(0), does: [Control(You)], until: Forever)])]),
  (name: "Take", mana_cost: "{0}", types: [Instant], abilities: [Spell(targets: [(what: [])],
    effects: [Lasting(what: Target(0), does: [Control(You)])])]),
  (name: "Mass Theft", types: [Enchantment], abilities: [
    Static(what: [Type(Creature), ControlledBy(Opponents)],
      does: [Control(You), Boost(power: N(1), toughness: N(1))])]),
  (name: "Ones", types: [Enchantment], abilities: [
    Static(what: [Type(Creature)], does: [Base(power: N(1), toughness: N(1))])]),
  (name: "Threes", types: [Enchantment], abilities: [
    Static(what: [Type(Creature)], does: [Base(power: N(3), toughness: N(3))])]),
  (name: "Raise", mana_cost: "{0}", types: [Instant], abilities: [Spell(effects: [
    Move(what: All([In(Graveyard), Type(Enchantment)]), to: Battlefield, under: Owner)])]),
  (name: "Bright Ones", types: [Artifact], subtypes: ["Equipment"], abilities: [
    Static(what: [Among(Host(This))], does: [Base(power: N(1), toughness: N(1))])]),
  (name: "Bright Threes", types: [Artifact], subtypes: ["Equipment"], abilities: [
    Static(what: [Among(Host(This))], does: [Base(power: N(3), toughness: N(3))])]),
  (name: "Arm", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])],
      effects: [Attach(what: All([Subtype("Equipment")]), to: Target(0))])]),
  (name: "Starry", types: [Enchantment], subtypes: ["Aura"], abilities: [Enchant([]),
    Static(what: [Among(Host(This))], does: [CardTypes(types: [Enchantment])])]),
  (name: "Untype", mana_cost: "{0}", types: [Instant], abilities: [Spell(targets: [(what: [])],
    effects: [Lasting(what: Target(0), does: [LoseSubtypes(Land)])])]),
  (name: "Walk", mana_cost: "{0}", types: [Instant], abilities: [Spell(targets: [(what: [])],
    effects: [Lasting(what: Target(0),
      does: [CardTypes(types: [Creature], keep: true), Base(power: N(3), toughness: N(3))])])]),
  (name: "Vampirize", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [
      Lasting(what: Target(0), does: [Subtypes(types: ["Vampire"], keep: true)], until: Forever)])]),
  (name: "Every Forest", types: [Enchantment], abilities: [
    Static(what: [Type(Creature)], does: [Subtypes(types: ["Forest"], keep: true)])]),
  (name: "To Land", mana_cost: "{0}", types: [Instant], abilities: [Spell(targets: [(what: [])],
    effects: [Lasting(what: Target(0), does: [CardTypes(types: [Land], keep: true)])])]),
  (name: "Five", mana_cost: "{0}", types: [Enchantment],
    abilities: [HandSize(who: You, to: Is(N(5)))]),
  (name: "Give Two", mana_cost: "{0}", types: [Enchantment], subtypes: ["Aura"], abilities: [
    Enchant([Type(Creature)]),
    Static(what: [Among(Host(This))], does: [Gain([HandSize(who: You, to: Is(N(2)))])])]),
  (name: "Borrow Spell", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [In(Stack), Type(Creature)])],
      effects: [Lasting(what: Target(0), does: [Control(You)], until: EndOfTurn)])]),
  (name: "Newt", mana_cost: "{0}", types: [Creature], power: 1, toughness: 1),
  (name: "Home", mana_cost: "{0}", types: [Instant], abilities: [Spell(effects: [
    Lasting(what: All([Type(Creature)]), does: [Control(Owner(Slot("it")))], until: Forever)])]),
  (name: "Homes", mana_cost: "{0}", types: [Artifact], abilities: [
    Static(what: [Type(Creature)], does: [Control(Owner(Slot("it")))])]),
]"#;

fn scene(a: &str, b: &str) -> Scenario {
    Scenario::new()
        .define(CARDS)
        .battlefield(A, a)
        .battlefield(B, b)
        .library(A, "9 Forest")
        .library(B, "9 Forest")
}
fn controller(s: &Play, name: &str) -> PlayerId {
    s.game.object(s.permanent(name)).unwrap().controller.unwrap()
}
fn pt(s: &Play, name: &str) -> (i32, i32) {
    let c = s.game.chars(s.permanent(name));
    (c.power.unwrap(), c.toughness.unwrap())
}
fn subtypes(s: &Play, name: &str) -> Vec<String> {
    let c = s.game.chars(s.permanent(name));
    let mut v: Vec<_> = c.subtypes.iter().map(|t| t.to_string()).collect();
    v.sort();
    v
}

// Who controls Control Magic changes what it does, so it waits for the other effect, even
// though it is older or newer. [CR 613.8a, 613.8b, 109.5]
#[test]
fn control_magic_under_new_control() {
    let mut s = scene("Gray Ogre", "Control Magic (on Gray Ogre)")
        .hand(A, "Keep; Take")
        .start(A, PrecombatMain);
    assert_eq!(controller(&s, "Gray Ogre"), B);
    let mut t = s.clone();
    s.cast_at(A, "Keep", "Control Magic").resolve();
    assert_eq!((controller(&s, "Control Magic"), controller(&s, "Gray Ogre")), (A, A));
    t.cast_at(A, "Take", "Control Magic").resolve();
    assert_eq!(controller(&t, "Gray Ogre"), A);
    t.to_turn(B, Upkeep);
    assert_eq!((controller(&t, "Control Magic"), controller(&t, "Gray Ogre")), (B, B));
}

// What it applies to and the bonus follow its controller too. [CR 613.6, 613.8a]
#[test]
fn a_stolen_thief() {
    let mut s =
        scene("Mass Theft; Hill Giant", "Gray Ogre").hand(B, "Keep").start(A, PrecombatMain);
    assert_eq!((controller(&s, "Gray Ogre"), pt(&s, "Gray Ogre")), (A, (3, 3)));
    s.cast_at(B, "Keep", "Mass Theft").resolve();
    assert_eq!((controller(&s, "Gray Ogre"), pt(&s, "Gray Ogre")), (B, (2, 2)));
    assert_eq!((controller(&s, "Hill Giant"), pt(&s, "Hill Giant")), (B, (4, 4)));
}

// The order is that from when they entered, whoever's turn it is now. [CR 613.7m]
#[test]
fn the_order_stays_the_same() {
    let mut s = scene("", "Gray Ogre")
        .graveyard(A, "Ones")
        .graveyard(B, "Threes")
        .hand(A, "Raise")
        .start(A, PrecombatMain);
    s.cast(A, "Raise").resolve();
    assert_eq!(pt(&s, "Gray Ogre"), (3, 3));
    s.to_turn(B, Upkeep);
    assert_eq!(pt(&s, "Gray Ogre"), (3, 3));
}

// [CR 613.7e, 613.7m]
#[test]
fn attached_at_the_same_time() {
    for (first, last, size) in
        [("Bright Ones", "Bright Threes", 3), ("Bright Threes", "Bright Ones", 1)]
    {
        let mut s = scene("Gray Ogre; Bright Ones; Bright Threes", "")
            .hand(A, "Arm")
            .start(A, PrecombatMain);
        s.cast_at(A, "Arm", "Gray Ogre").pass().pass().expects(A, Reason::TimestampOrder);
        s.select(&[first, last]);
        assert_eq!(pt(&s, "Gray Ogre"), (size, size));
    }
    // The active player's come first.
    for (active, size) in [(A, 3), (B, 1)] {
        let mut s = scene("Gray Ogre; Bright Ones", "Bright Threes")
            .hand(A, "Arm")
            .start(active, PrecombatMain);
        s.cast_at(A, "Arm", "Gray Ogre").resolve();
        assert_eq!(pt(&s, "Gray Ogre"), (size, size));
    }
}

// The mana ability goes with the land type. [CR 305.6, 205.1a]
#[test]
fn no_longer_a_forest() {
    let mut s = scene("Dryad Arbor; Starry (on Dryad Arbor); Forest", "")
        .hand(A, "Untype")
        .start(A, PrecombatMain);
    assert!(s.game.chars(s.permanent("Dryad Arbor")).abilities.is_empty());
    assert!(subtypes(&s, "Dryad Arbor").is_empty());
    s.cast_at(A, "Untype", "Forest").resolve();
    assert!(subtypes(&s, "Forest").is_empty());
    assert!(s.game.chars(s.permanent("Forest")).abilities.is_empty());
    s.to_turn(B, Upkeep);
    assert_eq!(s.game.chars(s.permanent("Forest")).abilities.len(), 1);
}

// It is a Vampire only while it is a creature, even if it becomes one again by a later
// effect. [CR 205.3d, 613.8a]
#[test]
fn a_land_is_no_vampire() {
    let mut s = scene("Forest", "").hand(A, "Walk; Vampirize; Walk").start(A, PrecombatMain);
    s.cast_at(A, "Walk", "Forest").resolve();
    s.cast_at(A, "Vampirize", "Forest").resolve();
    assert_eq!(subtypes(&s, "Forest"), ["Forest", "Vampire"]);
    s.to_turn(B, Upkeep);
    assert_eq!(subtypes(&s, "Forest"), ["Forest"]);
    s.cast_at(A, "Walk", "Forest").resolve();
    assert_eq!(subtypes(&s, "Forest"), ["Forest", "Vampire"]);
}

// It gets the land type, and the mana ability, once it is a land. [CR 205.3d, 305.6, 613.8a]
#[test]
fn a_creature_is_no_forest() {
    let mut s = scene("Every Forest; Gray Ogre", "").hand(A, "To Land").start(A, PrecombatMain);
    assert_eq!(subtypes(&s, "Gray Ogre"), ["Ogre"]);
    s.cast_at(A, "To Land", "Gray Ogre").resolve();
    assert_eq!(subtypes(&s, "Gray Ogre"), ["Forest", "Ogre"]);
    assert_eq!(s.game.chars(s.permanent("Gray Ogre")).abilities.len(), 1);
}

// The one an Aura gives is as old as the Aura. [CR 613.11, 613.7a]
#[test]
fn a_granted_hand_size() {
    for (first, discards) in [("Five", 5), ("Give Two", 2)] {
        let mut s =
            scene("Gray Ogre", "").hand(A, "Five; Give Two; 7 Forest").start(A, PrecombatMain);
        if first == "Five" {
            s.cast_and_resolve(A, "Five");
        }
        s.cast_at(A, "Give Two", "Gray Ogre").resolve();
        if first != "Five" {
            s.cast_and_resolve(A, "Five");
        }
        s.to(End).pass().pass().expects(A, Reason::HandSize);
        let Kind::Select { min, .. } = &s.decision().kind else { panic!() };
        assert_eq!(*min, discards);
    }
}

// Its controller by default is the one who cast it. [CR 110.2b]
#[test]
fn a_borrowed_spell() {
    let mut s = scene("", "").hand(A, "Newt").hand(B, "Borrow Spell").start(A, PrecombatMain);
    s.cast(A, "Newt").cast_at(B, "Borrow Spell", "Newt").resolve().resolve();
    assert_eq!(controller(&s, "Newt"), B);
    s.to_turn(B, Upkeep);
    assert_eq!(controller(&s, "Newt"), A);
}

// "Each player gains control of the creatures they own." [CR 613.1b, 108.3]
#[test]
fn everybody_goes_home() {
    for card in ["Home", "Homes"] {
        let mut s = scene("Gray Ogre", "Hill Giant")
            .hand(A, &format!("Keep; {card}"))
            .start(A, PrecombatMain);
        s.cast_at(A, "Keep", "Hill Giant").resolve();
        assert_eq!(controller(&s, "Hill Giant"), A);
        s.cast_and_resolve(A, card);
        assert_eq!((controller(&s, "Hill Giant"), controller(&s, "Gray Ogre")), (B, A));
    }
}

// [CR 303.4e]
#[test]
fn whose_ability_it_is() {
    let gain = r#"cost: [Mana("{0}")], body: (effects: [GainLife(who: You, amount: N(1))])"#;
    let card = format!(
        r#"[(name: "Bond", types: [Enchantment], subtypes: ["Aura"], abilities: [
            Enchant([Type(Creature)]), Activated({gain}),
            Static(what: [Among(Host(This))], does: [Gain([Activated({gain})])])])]"#
    );
    let mut s = Scenario::new()
        .define(&card)
        .battlefield(B, "Gray Ogre")
        .battlefield(A, "Bond (on B's Gray Ogre)")
        .start(A, PrecombatMain);
    assert!(s.can_activate("Bond") && !s.can_activate("Gray Ogre"));
    s.activate("Bond").resolve();
    assert_eq!((s.life(A), s.life(B)), (21, 20));
    s.priority(B);
    assert!(!s.can_activate("Bond") && s.can_activate("Gray Ogre"));
    s.activate("Gray Ogre").resolve();
    assert_eq!((s.life(A), s.life(B)), (21, 21));
}

// [CR 110.3]
#[test]
fn printed_and_then_modified() {
    let mut s = scene("Dryad Arbor", "").hand(A, "Walk; Vampirize").start(A, PrecombatMain);
    let of = |s: &Play| s.game.chars(s.permanent("Dryad Arbor")).clone();
    let printed = of(&s);
    assert_eq!((&*printed.name, pt(&s, "Dryad Arbor")), ("Dryad Arbor", (1, 1)));
    assert_eq!(subtypes(&s, "Dryad Arbor"), ["Dryad", "Forest"]);
    s.cast_at(A, "Walk", "Dryad Arbor").resolve();
    s.cast_at(A, "Vampirize", "Dryad Arbor").resolve();
    assert_eq!(pt(&s, "Dryad Arbor"), (3, 3));
    assert_eq!(subtypes(&s, "Dryad Arbor"), ["Dryad", "Forest", "Vampire"]);
    assert_eq!((of(&s).name, of(&s).colors), (printed.name, printed.colors));
}
