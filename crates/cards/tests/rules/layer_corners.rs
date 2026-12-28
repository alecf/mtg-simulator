//! What mutants of the layer code showed to be untested. The cards are invented, each to
//! show one thing.

use Step::*;
use mtg_cards::scenario::*;
use mtg_engine::types::CardType;

const CARDS: &str = r#"[
  (name: "Ones", types: [Enchantment], abilities: [
    Static(what: [Type(Creature)], does: [Base(power: N(1), toughness: N(1))])]),
  (name: "Threes", types: [Enchantment], abilities: [
    Static(what: [Type(Creature)], does: [Base(power: N(3), toughness: N(3))])]),
  (name: "Counter of Lands", types: [Creature], power: 0, toughness: 0, abilities: [
    Defines([Base(power: Count(All([Type(Land)])), toughness: Count(All([Type(Land)])))])]),
  (name: "Clan", mana_cost: "{0}", types: [Enchantment], abilities: [
    Replace(would: Enter(), does: [First([ChooseWord(from: Any(CreatureType), slot: "type"),
      Link("type")])]),
    Static(what: [Type(Creature), ControlledBy(You)], does: [ChosenType(slot: "type")]),
    Static(what: [Type(Creature), In(Library)], does: [ChosenType(slot: "type")]),
    Static(what: [Type(Creature), In(Hand)], does: [ChosenType(slot: "type")]),
    Static(what: [Type(Creature), In(Graveyard)], does: [ChosenType(slot: "type")])]),
  (name: "Counter of Names", types: [Creature], abilities: [
    Defines([Base(power: DifferentNames(All([Type(Land), ControlledBy(You)])),
      toughness: Sum([N(1), ColorsAmong(All([Type(Land)])), Counters("oil", This)]))])]),
  (name: "Blue Island", types: [Land]),
  (name: "Leech", types: [Creature], abilities: [
    Defines([Base(power: Highest(ManaValue, All([In(Graveyard), OwnedBy(You)])),
      toughness: Highest(ManaValue, All([In(Graveyard), OwnedBy(You)])))])]),
  (name: "Stalker", mana_cost: "{B}{B}", types: [Creature], abilities: [
    Defines([Base(power: ManaSymbols([Black], All([In(Graveyard), OwnedBy(You)])),
      toughness: ManaSymbols([Black], All([Type(Creature), ControlledBy(You)])))])]),
  (name: "Hoarder", types: [Creature], abilities: [
    Defines([Base(power: ManaValue(All([In(Graveyard), OwnedBy(You)])),
      toughness: Sum([N(1), Unspent(Green, You)]))])]),
  (name: "Nemesis", mana_cost: "{0}", types: [Creature], abilities: [
    Replace(would: Enter(), does: [First([Choose(from: [Player], slot: "player"), Link("player")])]),
    Defines([Base(power: Count(All([In(Graveyard), OwnedBy(Linked("player"))])),
      toughness: Count(All([In(Graveyard), OwnedBy(Linked("player"))])))])]),
  (name: "Holy Legends", types: [Land], abilities: [
    Static(what: [Supertype(Legendary)], does: [CardTypes(types: [Enchantment], keep: true)])]),
  (name: "Famous Creatures", types: [Land], abilities: [
    Static(what: [Type(Creature)], does: [Supertypes(add: [Legendary])])]),
  (name: "Living Artifacts", types: [Land], abilities: [
    Static(what: [Type(Artifact)], does: [CardTypes(types: [Creature], keep: true)])]),
  (name: "Old Cart", types: [Artifact], subtypes: ["Vehicle"], power: 1, toughness: 1),
  (name: "White is Black", types: [Enchantment], abilities: [
    Static(what: [Color(White), Type(Creature)], does: [Colors(colors: [Black], keep: true)])]),
  (name: "All White", types: [Enchantment], abilities: [
    Static(what: [Type(Creature)], does: [Colors(colors: [White])])]),
  (name: "Awakened Land", types: [Land], abilities: [
    Static(what: [This], does: [CardTypes(types: [Creature], keep: true),
      Base(power: N(2), toughness: N(2))])]),
  (name: "Role Model", types: [Creature], power: 1, toughness: 1, abilities: [
    Static(what: [Type(Creature), Other], does: [Base(power: Power(This), toughness: N(9))])]),
  (name: "Big Shoes", types: [Enchantment], subtypes: ["Aura"], abilities: [
    Enchant([Type(Creature)]),
    Static(what: [Among(Host(This))], does: [Base(power: N(5), toughness: N(5))])]),
  (name: "Sturdy Weaklings", types: [Enchantment], abilities: [
    Static(what: [Type(Creature), Power(Le, N(3))], does: [Base(power: None, toughness: N(7))])]),
  (name: "Tax", mana_cost: "{0}", types: [Instant], abilities: [Spell(effects: [
    Rules(rules: [CostChange(of: Spells(), by: More([Mana("{1}")]),
      times: Count(All([Type(Creature)])))])])]),
  (name: "Toll", mana_cost: "{0}", types: [Instant], abilities: [Spell(effects: [
    Rules(until: Forever, rules: [HandSize(who: Players, to: Is(Count(All([Type(Creature)]))))])])]),
  (name: "Sprout", mana_cost: "{0}", types: [Creature], power: 1, toughness: 1),
  (name: "Double Boost", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [Lasting(what: Target(0), does: [
      Boost(power: Times(2, Count(All([Type(Land)]))), toughness: N(0))])])]),
  (name: "Two Gifts", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [Lasting(what: Target(0), does: [
      Gain([Activated(cost: [Mana("{0}")], per_turn: 1,
              body: (effects: [GainLife(who: You, amount: N(1))])),
            Activated(cost: [Mana("{0}")], per_turn: 1,
              body: (effects: [GainLife(who: You, amount: N(10))]))]),
      Gain([Activated(cost: [Mana("{0}")], per_turn: 1,
              body: (effects: [GainLife(who: You, amount: N(100))]))])])])]),
  (name: "Every Kind", types: [Enchantment], abilities: [
    Static(what: [Type(Creature)], does: [EverySubtype(Creature)])]),
  (name: "Living Blade", types: [Artifact, Creature], subtypes: ["Equipment"],
    power: 1, toughness: 1),
  (name: "All Swamps", types: [Enchantment], abilities: [
    Static(what: [Type(Land)], does: [Subtypes(types: ["Swamp"], keep: true)])]),
  (name: "Walker", types: [Planeswalker], subtypes: ["Jace"], loyalty: 4, abilities: []),
  (name: "Red Hands", types: [Enchantment], abilities: [
    Static(what: [In(Hand)], does: [Colors(colors: [Red])])]),
  (name: "Anything", types: [Creature], power: 1, toughness: 1, abilities: [
    Defines([EverySubtype(Creature)])]),
  (name: "Zombie Mirror", types: [Creature], mana_cost: "{0}", power: 1, toughness: 1, abilities: [
    Activated(cost: [Mana("{0}")], body: (targets: [(what: [Type(Creature)])], effects: [
      BecomeCopy(what: This, of: Target(0),
        except: [Is([Subtypes(types: ["Zombie"])])])]))]),
  (name: "Idol", types: [Artifact], abilities: [
    Activated(cost: [Mana("{0}")], body: (effects: [Lasting(what: This, does: [
      CardTypes(types: [Artifact, Creature]), Subtypes(types: ["Turtle"]),
      Base(power: N(3), toughness: N(3))])]))]),
]"#;

fn scene(a: &str) -> Scenario {
    Scenario::new().define(CARDS).battlefield(A, a).library(A, "9 Forest").library(B, "9 Forest")
}
fn pt(s: &Play, name: &str) -> (i32, i32) {
    let c = s.game.chars(s.permanent(name));
    (c.power.unwrap(), c.toughness.unwrap())
}
fn is(s: &Play, name: &str, t: CardType) -> bool {
    s.game.chars(s.permanent(name)).is(t)
}

// Characteristic-defining abilities first, however new they are. [CR 613.4a, 613.4b, 613.3]
#[test]
fn defined_before_set() {
    let s = scene("Ones; Counter of Lands; 3 Forest").start(A, Upkeep);
    assert_eq!(pt(&s, "Counter of Lands"), (1, 1));
}

// Each waits for the next, though it is older. [CR 613.8a, 613.8b, 613.8c]
#[test]
fn a_chain_of_three() {
    for order in [
        "Holy Legends; Famous Creatures; Living Artifacts",
        "Living Artifacts; Famous Creatures; Holy Legends",
        "Famous Creatures; Holy Legends; Living Artifacts",
    ] {
        let s = scene(&format!("{order}; Old Cart; Gray Ogre")).start(A, Upkeep);
        let now = [CardType::Artifact, CardType::Creature, CardType::Enchantment];
        assert!(now.iter().all(|t| is(&s, "Old Cart", *t)), "{order}");
    }
    // Without a creature, the second does nothing yet that the first would wait for. By the
    // time it does, the first has been applied, to nothing.
    let s = scene("Holy Legends; Famous Creatures; Living Artifacts; Old Cart").start(A, Upkeep);
    assert!(is(&s, "Old Cart", CardType::Creature));
    assert!(!is(&s, "Old Cart", CardType::Enchantment));
}

// What an effect applies to can depend on colors. [CR 613.8a]
#[test]
fn depending_on_colors() {
    let s = scene("White is Black; All White; Gray Ogre").start(A, Upkeep);
    assert_eq!(s.game.chars(s.permanent("Gray Ogre")).colors.iter().count(), 2);
}

// Blood Moon takes away the ability, so that waits for it. [CR 613.8a, 305.7]
#[test]
fn depending_on_existence() {
    let s = scene("Awakened Land; Blood Moon").start(A, Upkeep);
    assert!(!is(&s, "Awakened Land", CardType::Creature));
    let s = scene("Awakened Land").start(A, Upkeep);
    assert_eq!(pt(&s, "Awakened Land"), (2, 2));
}

// What it does depends on another effect that sets power. [CR 613.8a]
#[test]
fn depending_on_power() {
    let s = scene("Role Model; Gray Ogre; Big Shoes (on Role Model)").start(A, Upkeep);
    assert_eq!((pt(&s, "Role Model"), pt(&s, "Gray Ogre")), ((5, 5), (5, 9)));
    // What it applies to does.
    let s = scene("Sturdy Weaklings; Threes; Craw Wurm").start(A, Upkeep);
    assert_eq!(pt(&s, "Craw Wurm"), (3, 7));
}

// Numbers in what changes the rules are worked out once. [CR 611.2d]
#[test]
fn numbers_that_stay() {
    let mut s = scene("Gray Ogre; 2 Swamp").hand(A, "Tax; 2 Sprout").start(A, PrecombatMain);
    s.cast_and_resolve(A, "Tax");
    s.cast_and_resolve(A, "Sprout");
    assert!(s.offers("Sprout"), "it still costs only {{1}} more");
    let mut s =
        scene("Gray Ogre; Hill Giant").hand(A, "Toll; 5 Forest; Sprout").start(A, PrecombatMain);
    s.cast_and_resolve(A, "Toll").cast_and_resolve(A, "Sprout");
    s.to(Cleanup).expects(A, Reason::HandSize);
    let Kind::Select { min, .. } = s.decision().kind else { panic!() };
    assert_eq!(min, 3, "2 of the 5 cards stay");
}

// [CR 611.2d, 107.1b]
#[test]
fn twice_a_number() {
    let mut s = scene("Gray Ogre; 2 Swamp").hand(A, "Double Boost").start(A, PrecombatMain);
    s.cast_at(A, "Double Boost", "Gray Ogre").resolve();
    assert_eq!(pt(&s, "Gray Ogre"), (6, 2));
}

// Abilities from one effect are different abilities, each with a limit of its own.
// [CR 602.5b, 113.2c]
#[test]
fn gifts_are_different_abilities() {
    let mut s = scene("Gray Ogre").hand(A, "Two Gifts").start(A, PrecombatMain);
    s.cast_at(A, "Two Gifts", "Gray Ogre").resolve();
    for _ in 0..3 {
        s.activate("Gray Ogre").resolve();
    }
    assert_eq!(s.life(A), 131);
    assert!(!s.can_activate("Gray Ogre"));
}

// Subtypes of other sets stay. [CR 205.1b, 205.3d]
#[test]
fn every_creature_type() {
    let s = scene("Every Kind; Living Blade").start(A, Upkeep);
    let c = s.game.chars(s.permanent("Living Blade"));
    let has = |name: &str| c.subtypes.iter().any(|t| t.to_string() == name);
    assert!(has("Equipment") && has("Goblin") && has("Zombie"));
}

// Each of the effects brings the type that its subtype needs, so none depends on another. Working out
// that they don't took minutes when each was compared with each. [CR 205.3d, 613.8a]
#[test]
fn a_turtle_again_and_again() {
    let mut s = scene("Idol").start(A, PrecombatMain);
    for _ in 0..80 {
        s.activate("Idol").resolve();
    }
    assert!(is(&s, "Idol", CardType::Creature) && is(&s, "Idol", CardType::Artifact));
    assert_eq!(pt(&s, "Idol"), (3, 3));
    let c = s.game.chars(s.permanent("Idol"));
    assert_eq!(c.subtypes.iter().map(ToString::to_string).collect::<Vec<_>>(), ["Turtle"]);
    s.to_turn(B, Upkeep);
    assert!(!is(&s, "Idol", CardType::Creature));
}

// How many names, colors or counters there are is settled before power is worked out, so none of
// these depends on another, wherever they are. That took minutes too. [CR 604.3, 613.4a, 613.8a]
#[test]
fn many_that_count_names() {
    let mut s = scene("Counter of Names; Forest; 2 Swamp; Memnite")
        .library(A, "99 Counter of Names")
        .hand(A, "7 Counter of Names; Blue Island")
        .start(A, PrecombatMain);
    assert_eq!(pt(&s, "Counter of Names"), (2, 1));
    s.play_land(A, "Blue Island");
    assert_eq!(pt(&s, "Counter of Names"), (3, 1));
    let c = s.game.chars(s.find(Zone::Hand, A, "Counter of Names"));
    assert_eq!((c.power, c.toughness), (Some(3), Some(1)));
}

// The same for mana values, and for the graveyard of a chosen player. [CR 202.3, 604.3, 613.4a, 613.8a]
#[test]
fn many_that_look_into_graveyards() {
    let s = scene("60 Leech").library(A, "99 Leech").graveyard(A, "Craw Wurm; Forest");
    let s = s.graveyard(B, "3 Forest").hand(A, "10 Nemesis");
    let mut s = s.start(A, PrecombatMain);
    assert_eq!(pt(&s, "Leech"), (6, 6));
    for _ in 0..10 {
        s.cast(A, "Nemesis").pass().pass().select(&["B"]);
    }
    assert_eq!(pt(&s, "Nemesis"), (3, 3));
}

// Nor does anything here change mana costs or unspent mana.
// [CR 107.4e, 202.1, 202.3, 604.3, 613.4a, 613.8a]
#[test]
fn many_that_count_mana_symbols() {
    let s = scene("30 Stalker; 30 Hoarder; Forest").library(A, "50 Stalker; 50 Hoarder");
    let mut s = s.graveyard(A, "2 Stalker; Craw Wurm").start(A, PrecombatMain);
    assert_eq!((pt(&s, "Stalker"), pt(&s, "Hoarder")), ((4, 60), (10, 1)));
    s.activate("Forest");
    assert_eq!((pt(&s, "Stalker"), pt(&s, "Hoarder")), ((4, 60), (10, 2)));
}

// A chosen creature type takes no abilities, as that of a basic land would, and nothing here sets card
// types, so none of these depends on another: the last one counts. Each more than doubled the time.
// [CR 305.7, 613.7, 613.8a]
#[test]
fn one_clan_after_another() {
    let mut s = scene("Gray Ogre; Forest")
        .library(A, "60 Hill Giant")
        .hand(A, "20 Clan")
        .start(A, PrecombatMain);
    for i in 0..20 {
        s.cast(A, "Clan").pass().pass().word(A, if i % 2 == 0 { "Goblin" } else { "Elf" });
    }
    let c = s.game.chars(s.permanent("Gray Ogre"));
    assert_eq!(c.subtypes.iter().map(ToString::to_string).collect::<Vec<_>>(), ["Elf"]);
}

// A Swamp that becomes a Swamp has one ability to tap for {B}, not two. [CR 305.6]
#[test]
fn the_same_type_twice() {
    let s = scene("All Swamps; Swamp; Forest").start(A, PrecombatMain);
    let n = |name| s.game.chars(s.permanent(name)).abilities.len();
    assert_eq!((n("Swamp"), n("Forest")), (1, 2));
}

// Counters matter only on the battlefield. [CR 306.5a, 306.5c]
#[test]
fn loyalty_elsewhere() {
    let s = scene("Red Hands").hand(A, "Walker").start(A, Upkeep);
    let c = s.game.chars(s.find(Zone::Hand, A, "Walker"));
    assert_eq!((c.loyalty, c.colors.iter().count()), (Some(4), 1));
}

// The ability that defines creature types isn't copied if the copy has its own.
// [CR 707.9d]
#[test]
fn copying_all_but_the_types() {
    let mut s = scene("Zombie Mirror; Anything").start(A, PrecombatMain);
    s.activate("Zombie Mirror").target(&["Anything"]).resolve();
    let copy = s.permanent("Anything#1");
    let other = s.permanent("Anything#2");
    let mut n = [copy, other].map(|o| s.game.chars(o).subtypes.len());
    n.sort();
    assert_eq!(n[0], 1);
    assert!(n[1] > 100);
}
