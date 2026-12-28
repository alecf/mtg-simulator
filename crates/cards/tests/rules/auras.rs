//! Auras: what they target, what they are attached to, and when they go away.

use ManaType::*;
use Step::*;
use mtg_cards::scenario::*;

fn host(s: &Play, aura: &str) -> Option<Entity> {
    s.game.object(s.permanent(aura)).unwrap().attached
}

// An Aura spell has a target, its enchant ability says which, and the permanent it
// becomes is attached to that. Being attached isn't targeting.
// [CR 115.1b, 303.4, 303.4a, 303.4b, 601.2c, 608.3, 608.3c, 702.5a]
#[test]
fn casting_an_aura() {
    let mut s = Scenario::new()
        .hand(A, "Wild Growth")
        .battlefield(A, "2 Forest; Memnite")
        .battlefield(B, "Swamp")
        .start(A, PrecombatMain);
    s.begin_cast(A, "Wild Growth").expects(A, Reason::Targets);
    assert_eq!(s.candidates(), ["Forest", "Forest", "Swamp"]);
    s.target(&["Forest#2"]).activate("Forest").pay().resolve();
    assert_eq!(host(&s, "Wild Growth"), Some(s.permanent("Forest#2").into()));
    // "Whenever enchanted land is tapped for mana, its controller adds an additional
    // {G}." [CR 303.4m]
    s.activate("Forest#2");
    assert_eq!(s.mana(A), [Green, Green]);
}

// [CR 303.1, 303.2]
#[test]
fn casting_an_enchantment() {
    let mut s = Scenario::new()
        .hand(A, "Phyrexian Arena; Shock")
        .hand(B, "Phyrexian Arena")
        .battlefield(A, "3 Swamp; Mountain")
        .battlefield(B, "3 Swamp")
        .start(A, PrecombatMain);
    let mut other = s.clone();
    other.cast_at(A, "Shock", "B");
    assert!(!other.offers("Phyrexian Arena"), "the stack isn't empty");
    other.pass();
    assert!(!other.offers("Phyrexian Arena"), "not B's turn");
    s.cast_and_resolve(A, "Phyrexian Arena");
    let arena = s.game.object(s.permanent("Phyrexian Arena")).unwrap();
    assert_eq!(arena.controller, Some(A));
}

// Without anything to enchant it can't be cast. If the target is gone when it would
// resolve, it goes to the graveyard. [CR 303.4a, 608.2b, 608.3b, 601.2c]
#[test]
fn an_aura_without_a_target() {
    let start = |mine: &str| {
        Scenario::new()
            .hand(A, "Spirit Loop")
            .hand(B, "Shock")
            .battlefield(A, "2 Plains")
            .battlefield(A, mine)
            .battlefield(B, "Mountain; Hill Giant")
            .start(A, PrecombatMain)
    };
    assert!(!start("").offers("Spirit Loop"), "only a creature of A's will do");
    let mut s = start("Memnite");
    s.begin_cast(A, "Spirit Loop").target(&["Memnite"]).pay().pass();
    s.cast_at(B, "Shock", "Memnite").resolve().resolve();
    assert_eq!(s.names(A, Zone::Graveyard), ["Memnite", "Spirit Loop"]);
    assert!(s.stack().is_empty(), "it was never on the battlefield");
}

// The Aura goes when the creature does, as a state-based action, and its own ability
// then finds it in the graveyard. [CR 303.4c, 704.5m, 400.7e, 603.6e]
#[test]
fn the_enchanted_creature_leaves() {
    let mut s = Scenario::new()
        .hand(B, "Unsummon")
        .battlefield(A, "Memnite; Spirit Loop (on Memnite)")
        .battlefield(B, "Island")
        .start(B, PrecombatMain);
    s.cast_at(B, "Unsummon", "Memnite").resolve();
    assert_eq!(s.names(A, Zone::Graveyard), ["Spirit Loop"]);
    assert_eq!(s.stack(), ["Spirit Loop ability"]);
    s.resolve();
    assert_eq!(s.names(A, Zone::Hand), ["Memnite", "Spirit Loop"]);
}

// "Enchanted creature" is what it was when it died: also its controller, power and
// toughness. [CR 303.4m, 603.10a, 608.2h]
#[test]
fn when_enchanted_creature_dies() {
    let mut s = Scenario::new()
        .hand(A, "Day of Judgment")
        .battlefield(A, "4 Plains; Memnite")
        .battlefield(B, "Craw Wurm")
        .battlefield(A, "Death Watch (on Craw Wurm)")
        .battlefield(B, "Murder Investigation (on Craw Wurm)")
        .start(A, PrecombatMain);
    s.cast_and_resolve(A, "Day of Judgment").priority(A);
    assert_eq!(s.stack().len(), 2);
    s.resolve().resolve();
    assert_eq!((s.life(A), s.life(B)), (24, 14));
    assert_eq!(s.names(B, Zone::Battlefield).len(), 6, "soldiers");
}

// Both the creature and the Aura can be found, though the Aura followed only because
// of a state-based action. [CR 400.7f, 603.6e, 303.4i, 603.7e]
#[test]
fn returning_attached_to_the_same_card() {
    let start = || {
        let mut s = Scenario::new()
            .hand(B, "2 Murder")
            .battlefield(A, "Runeclaw Bear; Gift of Immortality (on Runeclaw Bear)")
            .battlefield(B, "6 Swamp")
            .library(B, "Swamp")
            .start(A, PrecombatMain);
        s.pass().cast_at(B, "Murder", "Runeclaw Bear").resolve().priority(A);
        assert_eq!(s.names(A, Zone::Graveyard).len(), 2);
        s.resolve();
        assert_eq!(s.names(A, Zone::Battlefield), ["Runeclaw Bear"]);
        s
    };
    let mut s = start();
    s.to(End);
    let ability = s.game.object(s.game.stack()[0]).unwrap();
    assert_eq!(
        (s.stack(), ability.controller),
        (vec!["Gift of Immortality ability".into()], Some(A))
    );
    s.resolve();
    assert_eq!(host(&s, "Gift of Immortality"), Some(s.permanent("Runeclaw Bear").into()));
    // With nothing to be attached to, the Aura stays where it is.
    let mut s = start();
    s.pass().cast_at(B, "Murder", "Runeclaw Bear").resolve().to(End).resolve();
    assert!(s.names(A, Zone::Battlefield).is_empty());
    assert!(s.names(A, Zone::Graveyard).contains(&"Gift of Immortality".to_string()));
}

// Whoever puts it onto the battlefield chooses, without targeting, among what is there
// already. Without a legal object the Aura stays. [CR 303.4f, 303.4g]
#[test]
fn an_aura_enters_without_being_cast() {
    let mut s = Scenario::new()
        .hand(A, "Replenish")
        .graveyard(A, "Wild Growth; Spirit Loop; Leyline of Anticipation; Curse of Thirst")
        .battlefield(A, "4 Plains")
        .battlefield(B, "Hill Giant; Swamp")
        .start(A, PrecombatMain);
    s.cast(A, "Replenish").pass().pass();
    s.expects(A, Reason::Enchant);
    let about = s.decision().about.unwrap();
    assert_eq!(s.name(about), "Wild Growth");
    assert_eq!(s.candidates().len(), 5, "any land");
    s.select(&["Swamp"]).expects(A, Reason::Enchant);
    assert_eq!(s.candidates(), ["A", "B"], "only players, for a Curse");
    s.select(&["B"]);
    assert_eq!(host(&s, "Curse of Thirst"), Some(B.into()));
    assert_eq!(host(&s, "Wild Growth"), Some(s.permanent("Swamp").into()));
    assert!(s.names(A, Zone::Graveyard).contains(&"Spirit Loop".to_string()));
    assert!(s.names(A, Zone::Battlefield).contains(&"Leyline of Anticipation".to_string()));
}

// [CR 702.5d, 303.4]
#[test]
fn enchanting_a_player() {
    let mut s = Scenario::new()
        .hand(A, "Curse of Thirst")
        .battlefield(A, "5 Swamp; Memnite; Curse of the Bloody Tome (on B)")
        .library(A, "9 Forest")
        .library(B, "9 Forest")
        .start(A, PrecombatMain);
    s.begin_cast(A, "Curse of Thirst");
    assert_eq!(s.candidates(), ["A", "B"]);
    s.target(&["B"]).pay().resolve().to_turn(B, Upkeep);
    s.expects(A, Reason::TriggerOrder).trigger("Curse of Thirst");
    s.resolve().resolve();
    assert_eq!(s.life(B), 18, "two Curses");
    assert_eq!(s.names(B, Zone::Graveyard).len(), 2);
}

// Moved, it gets a new timestamp. If it can't enchant the other creature, it can't
// be chosen, and nothing moves. [CR 303.4j, 608.2d, 701.3a, 701.3b, 701.3c]
#[test]
fn attaching_an_aura_to_something_else() {
    let start = |aura: &str| {
        let mut s = Scenario::new()
            .battlefield(A, "4 Plains; Crown of the Ages; Memnite")
            .battlefield(B, "Hill Giant")
            .battlefield(A, &format!("{aura} (on Memnite)"))
            .start(A, PrecombatMain);
        s.activate("Crown of the Ages").target(&[aura]).pay();
        s
    };
    let mut s = start("Death Watch");
    let before = s.game.object(s.permanent("Death Watch")).unwrap().timestamp;
    s.pass().pass().expects(A, Reason::ChooseObjects).select(&["Hill Giant"]);
    assert_eq!(host(&s, "Death Watch"), Some(s.permanent("Hill Giant").into()));
    assert!(s.game.object(s.permanent("Death Watch")).unwrap().timestamp > before);
    let mut s = start("Spirit Loop");
    s.pass().pass().priority(A); // There is nothing to choose.
    assert_eq!(host(&s, "Spirit Loop"), Some(s.permanent("Memnite").into()));
}

// ---- Mana equal to a mana cost ----

// Hybrid symbols are a choice, a generic one is colorless mana, {X} is nothing, and
// snow and Phyrexian symbols are colorless and colored.
// [CR 106.8, 106.9, 106.10, 106.11, 107.3g]
#[test]
fn mana_equal_to_a_mana_cost() {
    let resonance = |card: &str| {
        let mut s = Scenario::new()
            .battlefield(A, card)
            .battlefield(A, &format!("Elemental Resonance (on {card})"))
            .library(A, "9 Forest")
            .start(A, Draw);
        s.to(PrecombatMain);
        assert_eq!(s.stack(), ["Elemental Resonance ability"], "not a mana ability");
        s.pass().pass();
        s
    };
    let sorted = |s: &Play| {
        let mut v = s.mana(A);
        v.sort();
        v
    };
    let mut s = resonance("Golgari Longlegs"); // {3}{B/G}{B/G}
    s.expects(A, Reason::ManaColor).choose(Choice::PayMana(Black));
    s.choose(Choice::PayMana(Green)).priority(A);
    assert_eq!(sorted(&s), [Black, Green, Colorless, Colorless, Colorless]);
    let s = resonance("Hill Giant"); // {3}{R}
    assert_eq!(sorted(&s), [Red, Colorless, Colorless, Colorless]);
    let s = resonance("Icehide Golem"); // {S}
    assert_eq!(s.mana(A), [Colorless]);
    let mut s = resonance("Spined Thopter"); // {2}{U/P}
    s.priority(A);
    assert_eq!(sorted(&s), [Blue, Colorless, Colorless]);
    let s = resonance("Watchwolf");
    assert_eq!(s.mana(A).len(), 2);
    let s = resonance("Forest"); // No mana cost.
    assert!(s.mana(A).is_empty());
}

// A card that has left the zone it went to isn't found. [CR 603.6, 603.6e, 400.7]
#[test]
fn the_aura_card_is_gone_too() {
    let mut s = Scenario::new()
        .hand(A, "Unsummon")
        .battlefield(A, "Memnite; Spirit Loop (on Memnite); Island; Mountain; Grim Lavamancer")
        .graveyard(A, "Forest")
        .start(A, PrecombatMain);
    s.cast_at(A, "Unsummon", "Memnite").resolve();
    assert_eq!(s.stack(), ["Spirit Loop ability"]);
    s.activate("Grim Lavamancer").target(&["B"]).pay().select(&["Spirit Loop", "Forest"]);
    s.resolve().resolve();
    assert_eq!(s.names(A, Zone::Exile).len(), 2);
    assert_eq!(s.names(A, Zone::Hand), ["Memnite"]);
}
