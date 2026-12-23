//! Keyword abilities that stand for others, most of them with a cost. CR 702.1, 702.6, 702.21,
//! 702.25, 702.29, 702.30.

use Step::*;
use mtg_cards::scenario::*;
use mtg_engine::{card::Keyword, types::CardType};

const CARDS: &str = r#"[
  (name: "Forgetful", types: [Enchantment], abilities: [
    Static(what: [In(Hand)], does: [Lose([Cycling])])]),
  (name: "Drained", types: [Enchantment], abilities: [
    Static(what: [In(Hand)], does: [Reword(from: Subtype("Plains"), to: Subtype("Swamp"))])]),
  (name: "Spiky", types: [Creature], power: 2, toughness: 4, abilities: [
    Named(word: Ward, cost: [Life(Power(This))])]),
  (name: "Hellion", types: [Creature], power: 6, toughness: 5, abilities: [
    Named(word: Echo, cost: [Generic(Life(You))])]),
  (name: "Queen", supertypes: [Legendary], types: [Creature], power: 1, toughness: 1),
  (name: "Pinger", types: [Artifact], abilities: [
    Activated(cost: [Tap], body: (targets: [(what: [Type(Creature)])],
      effects: [Damage(to: Target(0), amount: N(1))]))]),
  (name: "Commoner", mana_cost: "{0}", types: [Enchantment], abilities: [
    Static(what: [Type(Creature)], does: [Supertypes(lose: [Legendary])])]),
  (name: "Void", types: [Enchantment], abilities: [
    Replace(would: Move(to: Graveyard), does: [To(zone: Exile)])]),
]"#;

/// Power and toughness.
fn size(s: &Play, name: &str) -> (i32, i32) {
    let c = s.game.chars(s.permanent(name));
    (c.power.unwrap(), c.toughness.unwrap())
}
fn untapped(s: &Play, p: PlayerId) -> usize {
    let lands = s.game.controlled_by(p);
    lands.filter(|o| !s.game.object(*o).unwrap().tapped && s.name(*o) == "Forest").count()
}
/// Whether its cycling ability can be activated.
fn can_cycle(s: &Play, card: &str) -> bool {
    let of = |c| if let Choice::Activate { obj, .. } = c { Some(s.name(obj)) } else { None };
    s.options().into_iter().filter_map(of).any(|name| name == card)
}
fn scene() -> Scenario {
    Scenario::new().define(CARDS).library(A, "8 Forest").library(B, "8 Forest")
}

// ---- Equip ----

// "Attach this permanent to target creature you control. Activate only as a sorcery."
// [CR 702.6a, 702.6b]
#[test]
fn equip() {
    let field = "Bonesplitter; Hill Giant; Gray Ogre; 2 Forest";
    let mut s = scene().battlefield(A, field).battlefield(B, "Memnite").start(A, Upkeep);
    assert!(!s.can_activate("Bonesplitter"));
    s.to(PrecombatMain);
    s.activate("Bonesplitter");
    assert_eq!(s.candidates(), ["Hill Giant", "Gray Ogre"]);
    s.target(&["Hill Giant"]).pay().resolve();
    assert_eq!(size(&s, "Hill Giant"), (5, 3));
    s.activate("Bonesplitter").target(&["Gray Ogre"]).pay().resolve();
    assert_eq!(size(&s, "Hill Giant"), (3, 3));
    assert_eq!(size(&s, "Gray Ogre"), (4, 2));
}

// Each of its equip abilities has its own cost and targets. What it is attached to needn't
// stay that way. [CR 702.6c, 702.6d]
#[test]
fn equip_with_a_quality() {
    let field = "Blackblade Reforged; Hill Giant; Queen; 7 Forest; Mountain";
    let mut s = scene().battlefield(A, field).hand(A, "Commoner").start(A, PrecombatMain);
    s.activate_nth("Blackblade Reforged", 0);
    assert_eq!(s.candidates(), ["Queen"]);
    s.target(&["Queen"]).pay().resolve();
    assert_eq!(size(&s, "Queen"), (9, 9));
    assert!(untapped(&s, A) >= 4);
    s.cast_and_resolve(A, "Commoner");
    assert_eq!(size(&s, "Queen"), (9, 9));

    let mut s = scene().battlefield(A, field).start(A, PrecombatMain);
    s.activate_nth("Blackblade Reforged", 1);
    assert_eq!(s.candidates(), ["Hill Giant", "Queen"]);
    s.target(&["Hill Giant"]).pay().resolve();
    assert_eq!((size(&s, "Hill Giant"), untapped(&s, A) <= 1), ((11, 11), true));
}

// It becomes attached although it wasn't a creature before. [CR 702.6e]
#[test]
fn equip_planeswalker() {
    let field = "Luxior, Giada's Gift; Chandra Nalaar; Hill Giant; 4 Forest";
    let mut s = scene().battlefield(A, field).start(A, PrecombatMain);
    let loyalty = s.game.chars(s.permanent("Chandra Nalaar")).loyalty.unwrap();
    s.activate_nth("Luxior, Giada's Gift", 0);
    assert_eq!(s.candidates(), ["Chandra Nalaar"]);
    s.target(&["Chandra Nalaar"]).pay().resolve();
    let c = s.game.chars(s.permanent("Chandra Nalaar"));
    assert!(c.is(CardType::Creature) && !c.is(CardType::Planeswalker));
    assert_eq!(size(&s, "Chandra Nalaar"), (loyalty, loyalty));
    // The other ability can target it now.
    s.activate("Luxior, Giada's Gift");
    assert_eq!(s.candidates(), ["Chandra Nalaar", "Hill Giant"]);
}

// Granted equip abilities, and reductions of all equip costs, variants included.
// [CR 702.6a, 702.1a]
#[test]
fn equip_costs() {
    let field = "Bonesplitter; Luxior, Giada's Gift; Memnite; Puresteel Paladin; Gray Ogre";
    let mut s = scene().battlefield(A, field).start(A, PrecombatMain);
    // Three artifacts: "equip {0}".
    s.activate("Bonesplitter").target(&["Gray Ogre"]).pay().resolve();
    assert_eq!(size(&s, "Gray Ogre"), (4, 2));

    let field = "Bonesplitter; Luxior, Giada's Gift; Auriok Steelshaper; Gray Ogre; Chandra Nalaar";
    let mut s = scene().battlefield(A, field).start(A, PrecombatMain);
    s.activate("Bonesplitter").target(&["Auriok Steelshaper"]).pay().resolve();
    assert_eq!(size(&s, "Auriok Steelshaper"), (4, 2));
    assert!(s.can_activate("Luxior, Giada's Gift"));
}

// ---- Cycling ----

// "[Cost], Discard this card: Draw a card", only from a hand, but the ability exists
// everywhere. [CR 702.29a, 702.29b]
#[test]
fn cycling() {
    let mut s =
        scene().battlefield(A, "Drannith Stinger; Forest").hand(A, "Street Wraith").start(B, End);
    assert!(!s.can_activate("Drannith Stinger"));
    let c = s.game.chars(s.permanent("Drannith Stinger"));
    assert!(c.with(Keyword::Cycling) && c.activated().count() == 1);
    s.priority(A);
    s.activate("Street Wraith");
    assert_eq!((s.life(A), s.names(A, Zone::Graveyard)), (18, vec!["Street Wraith".into()]));
    assert_eq!(s.stack(), ["Street Wraith ability", "Drannith Stinger ability"]);
    s.resolve().resolve();
    assert_eq!((s.life(B), s.names(A, Zone::Hand)), (19, vec!["Forest".into()]));
}

// It triggers wherever the card is by then, and resolves before the card is drawn.
// [CR 702.29c]
#[test]
fn when_you_cycle_this_card() {
    for (more, zone) in [("", Zone::Graveyard), ("; Void", Zone::Exile)] {
        let mut s = scene()
            .battlefield(A, &format!("3 Forest{more}"))
            .hand(A, "Krosan Tusker")
            .start(A, PrecombatMain);
        s.activate("Krosan Tusker").pay();
        assert_eq!(s.names(A, zone), ["Krosan Tusker"]);
        assert_eq!(s.stack(), ["Krosan Tusker ability", "Krosan Tusker ability"]);
        s.pass().pass().yes_no(A, Reason::May, true).select(&["Forest"]);
        assert_eq!((s.names(A, Zone::Hand).len(), s.stack().len()), (1, 1));
        s.resolve();
        assert_eq!(s.names(A, Zone::Hand).len(), 2);
    }
    // Not when it is discarded in another way.
    let mut s = scene().hand(A, "Krosan Tusker; 7 Forest").start(A, End);
    s.to(Cleanup).select(&["Krosan Tusker"]);
    assert!(s.stack().is_empty());
}

// X is chosen for the triggered ability. [CR 702.29c]
#[test]
fn decree_of_justice() {
    let mut s =
        scene().battlefield(A, "5 Plains").hand(A, "Decree of Justice").start(A, PrecombatMain);
    s.activate("Decree of Justice").pay().pass().pass();
    s.yes_no(A, Reason::MayPay, true).expects(A, Reason::X).x(2);
    s.pay();
    assert_eq!(s.names(A, Zone::Battlefield).iter().filter(|n| *n == "Soldier Token").count(), 2);
}

// "These abilities trigger only once when a card is cycled." [CR 702.29d]
#[test]
fn cycles_or_discards() {
    let mut s = scene()
        .battlefield(A, "Faith of the Devoted; Forest")
        .hand(A, "Street Wraith")
        .start(A, PrecombatMain);
    s.activate("Street Wraith");
    assert_eq!(s.stack(), ["Street Wraith ability", "Faith of the Devoted ability"]);
    s.pass().pass().yes_no(A, Reason::MayPay, true).pay();
    assert_eq!((s.life(A), s.life(B)), (20, 18));
}

// "[Type]cycling": any card with that type, or with all of several. [CR 702.29e]
#[test]
fn typecycling() {
    let mut s = Scenario::new()
        .define(r#"[(name: "Grove", types: [Land], subtypes: ["Forest", "Plains"])]"#)
        .battlefield(A, "3 Forest")
        .hand(A, "Eternal Dragon; Ash Barrens")
        .library(A, "Grove; Plains; Wastes; Memnite")
        .start(A, PrecombatMain);
    s.activate("Eternal Dragon").pay().pass().pass();
    assert_eq!(s.candidates(), ["Plains", "Grove"]);
    s.select(&["Grove"]);
    assert_eq!(s.names(A, Zone::Graveyard), ["Eternal Dragon"]);
    s.activate("Ash Barrens").pay().pass().pass();
    assert_eq!(s.candidates().len(), 2);
    s.select(&["Wastes"]);
    assert_eq!(s.names(A, Zone::Hand), ["Grove", "Wastes"]);
}

// Typecycling abilities are cycling abilities: for what triggers, costs, and prohibitions,
// and for what looks for cards with cycling. [CR 702.29f, 702.1d]
#[test]
fn typecycling_is_cycling() {
    let mut s = scene()
        .battlefield(A, "Drannith Stinger; Fluctuator")
        .hand(A, "Eternal Dragon; Ash Barrens")
        .start(A, PrecombatMain);
    s.activate("Eternal Dragon").pay().resolve();
    assert_eq!(s.life(B), 19);
    for (card, able) in [("Stabilizer", false), ("Forgetful", false), ("Drained", true)] {
        let field = format!("2 Forest; {card}");
        let s = scene()
            .battlefield(A, &field)
            .hand(A, "Eternal Dragon; Homing Sliver")
            .start(A, PrecombatMain);
        assert_eq!(can_cycle(&s, "Eternal Dragon"), able, "{card}");
    }
}

// The text that a keyword stands for changes with the word on the card. [CR 612.2, 702.29e]
#[test]
fn swampcycling() {
    let mut s = Scenario::new()
        .define(CARDS)
        .battlefield(A, "2 Forest; Drained")
        .hand(A, "Eternal Dragon")
        .library(A, "Plains; Swamp; Swamp")
        .start(A, PrecombatMain);
    s.activate("Eternal Dragon").pay().pass().pass();
    assert_eq!(s.candidates(), ["Swamp", "Swamp"]);
}

// [CR 702.29e, 604.4]
#[test]
fn homing_sliver() {
    let mut s = Scenario::new()
        .battlefield(A, "3 Forest; Homing Sliver")
        .hand(A, "Metallic Sliver; Memnite")
        .library(A, "Metallic Sliver; Memnite; Metallic Sliver")
        .start(A, PrecombatMain);
    assert!(!can_cycle(&s, "Memnite"));
    s.activate("Metallic Sliver").pay().pass().pass();
    assert_eq!(s.candidates().len(), 2);
}

// ---- Flanking ----

// [CR 702.25a, 702.25b]
#[test]
fn flanking() {
    let mut s = scene()
        .battlefield(A, "Benalish Cavalry; Hill Giant")
        .battlefield(B, "Craw Wurm; Cavalry Master; Gray Ogre")
        .start(A, PrecombatMain);
    s.attack(&["Benalish Cavalry", "Hill Giant"]);
    s.block(&[
        ("Craw Wurm", "Benalish Cavalry"),
        ("Cavalry Master", "Benalish Cavalry"),
        ("Gray Ogre", "Hill Giant"),
    ]);
    assert_eq!(s.stack(), ["Benalish Cavalry ability"]);
    s.resolve();
    assert_eq!((size(&s, "Craw Wurm"), size(&s, "Cavalry Master")), ((5, 3), (3, 3)));
    s.pass().pass().expects(A, Reason::CombatDamage).divide(&[("Craw Wurm", 2)]);
    s.to_turn(B, Upkeep);
    assert_eq!(size(&s, "Craw Wurm"), (6, 4));
}

// Each instance triggers separately. [CR 702.25b]
#[test]
fn flanking_twice() {
    let mut s = scene()
        .battlefield(A, "Benalish Cavalry; Cavalry Master")
        .battlefield(B, "Craw Wurm; Hill Giant")
        .start(A, PrecombatMain);
    s.attack(&["Benalish Cavalry", "Cavalry Master"]);
    s.block(&[("Craw Wurm", "Benalish Cavalry"), ("Hill Giant", "Cavalry Master")]);
    // Its own ability gives nothing to the Master, which is not another creature.
    s.trigger("Benalish Cavalry").trigger("Benalish Cavalry");
    assert_eq!(s.stack().len(), 3);
    s.resolve().resolve().resolve();
    assert_eq!((size(&s, "Craw Wurm"), size(&s, "Hill Giant")), ((4, 2), (2, 2)));
}

// ---- Ward ----

// "Counter that spell or ability unless that player pays [cost]." [CR 702.21a]
#[test]
fn ward() {
    let start = |mana: &str| {
        let mut s = scene()
            .battlefield(A, "Waterfall Aerialist")
            .battlefield(B, &format!("Pinger; {mana}"))
            .hand(B, "Lightning Bolt")
            .hand(A, "Lightning Bolt")
            .start(B, PrecombatMain);
        s.priority(B);
        s
    };
    // Spells.
    let mut s = start("3 Mountain");
    s.cast_at(B, "Lightning Bolt", "Waterfall Aerialist");
    assert_eq!(s.stack(), ["Lightning Bolt", "Waterfall Aerialist ability"]);
    s.pass().pass().yes_no(B, Reason::MayPay, true).pay().resolve();
    assert_eq!(s.names(A, Zone::Graveyard), ["Waterfall Aerialist"]);
    // Abilities, and a player who can't pay.
    let mut s = start("Mountain");
    s.activate("Pinger").target(&["Waterfall Aerialist"]);
    assert_eq!(s.stack(), ["Pinger ability", "Waterfall Aerialist ability"]);
    s.resolve();
    assert!(s.stack().is_empty() && s.names(A, Zone::Graveyard).is_empty());
    // Not its controller's own.
    let mut s = scene()
        .battlefield(A, "Waterfall Aerialist; Mountain")
        .hand(A, "Lightning Bolt")
        .start(A, PrecombatMain);
    s.cast_at(A, "Lightning Bolt", "Waterfall Aerialist");
    assert_eq!(s.stack(), ["Lightning Bolt"]);
}

// "This value is determined at the time the ability resolves." [CR 702.21b, 702.1b]
#[test]
fn ward_with_a_variable_cost() {
    let mut s = scene()
        .battlefield(A, "Spiky; Forest")
        .hand(A, "Giant Growth")
        .battlefield(B, "Mountain")
        .hand(B, "Lightning Bolt")
        .start(B, PrecombatMain);
    s.cast_at(B, "Lightning Bolt", "Spiky");
    s.priority(A);
    s.cast_at(A, "Giant Growth", "Spiky").resolve();
    s.pass().pass().yes_no(B, Reason::MayPay, true);
    assert_eq!((s.life(B), size(&s, "Spiky")), (15, (5, 7)));
    s.resolve();
    assert_eq!(s.damage("Spiky"), 3);
}

// ---- Echo ----

// "If this permanent came under your control since the beginning of your last upkeep".
// [CR 702.30a, 702.30b]
#[test]
fn echo() {
    let start = || {
        let mut s =
            scene().battlefield(A, "Forest").hand(A, "Pouncing Jaguar").start(A, PrecombatMain);
        s.cast_and_resolve(A, "Pouncing Jaguar").to_turn(A, Upkeep);
        s
    };
    let mut s = start();
    assert_eq!(s.stack(), ["Pouncing Jaguar ability"]);
    s.pass().pass().yes_no(A, Reason::MayPay, true).pay();
    assert_eq!(size(&s, "Pouncing Jaguar"), (2, 2));
    // Not again.
    s.to_turn(A, Upkeep);
    assert!(s.stack().is_empty());

    let mut s = start();
    s.pass().pass().yes_no(A, Reason::MayPay, false);
    assert_eq!(s.names(A, Zone::Graveyard), ["Pouncing Jaguar"]);
}

// It matters when it came under this player's control, not when it entered. [CR 702.30a]
#[test]
fn echo_after_a_change_of_control() {
    let mut s = scene()
        .define(
            r#"[(name: "Theft", mana_cost: "{0}", types: [Sorcery], abilities: [
          Spell(targets: [(what: [Type(Creature)])], effects: [
            Lasting(what: Target(0), does: [Control(You)], until: Forever)])])]"#,
        )
        .battlefield(A, "Pouncing Jaguar")
        .hand(B, "Theft")
        .battlefield(B, "Forest")
        .start(A, Upkeep);
    s.to_turn(B, PrecombatMain);
    assert_eq!(s.names(A, Zone::Battlefield), ["Pouncing Jaguar"]);
    s.cast_at(B, "Theft", "Pouncing Jaguar").resolve().to_turn(A, Upkeep);
    assert!(s.stack().is_empty());
    s.to_turn(B, Upkeep);
    assert_eq!(s.stack(), ["Pouncing Jaguar ability"]);
}

// "If your life total is 10 when the ability triggers but 5 when it resolves, the echo cost
// to pay is {5}." [CR 702.1b#1]
#[test]
fn echo_with_a_variable_cost() {
    let mut s = scene()
        .battlefield(A, "Hellion (sick); 5 Forest")
        .life(A, 8)
        .battlefield(B, "Mountain")
        .hand(B, "Lightning Bolt")
        .start(B, End);
    s.to_turn(A, Upkeep);
    assert_eq!(s.stack(), ["Hellion ability"]);
    s.priority(B);
    s.cast_at(B, "Lightning Bolt", "A").resolve();
    s.pass().pass().yes_no(A, Reason::MayPay, true).pay();
    assert_eq!((s.life(A), untapped(&s, A)), (5, 0));
    assert_eq!(size(&s, "Hellion"), (6, 5));
}
