//! Ignoring effects, spending mana as though it were other mana, casting cards without
//! a mana cost, playing more lands, and what spells target.

use ManaType::*;
use Step::*;
use mtg_cards::scenario::*;

// ---- Effects that players may pay to ignore ----

fn ignore(s: &Play) -> Option<Choice> {
    s.options().into_iter().find(|c| matches!(c, Choice::Ignore { .. }))
}

// Nobody can search libraries. The rest of the instructions is still followed. A
// player who pays {2} may search this turn, but only that player.
// [CR 116.1, 116.2d, 116.3, 101.2, 101.3]
#[test]
fn paying_to_ignore_an_effect() {
    let mut s = Scenario::new()
        .hand(A, "2 Rampant Growth")
        .battlefield(A, "4 Forest; 2 Plains")
        .battlefield(B, "Leonin Arbiter; 2 Plains")
        .library(A, "9 Island")
        .library(B, "9 Island")
        .start(A, PrecombatMain);
    s.cast_and_resolve(A, "Rampant Growth");
    assert_eq!(s.names(A, Zone::Library).len(), 9, "nothing to find");
    let shuffles = |s: &Play| {
        s.batches().flatten().filter(|e| matches!(e, Event::Shuffle { player: A, .. })).count()
    };
    assert_eq!(shuffles(&s), 1);
    let mut other = s.clone();
    s.activate("Plains").activate("Plains#2");
    let c = ignore(&s).unwrap();
    s.choose(c).spend().expects(A, Reason::Priority);
    assert!(s.stack().is_empty(), "a special action");
    assert_eq!(ignore(&s), None);
    s.cast(A, "Rampant Growth").pass().pass().expects(A, Reason::Search);
    // The other player's payment is no help.
    other.pass();
    other.expects(B, Reason::Priority);
    other.activate("B's Plains").activate("B's Plains#2");
    let c = ignore(&other).unwrap();
    other.choose(c).spend();
    other.to(PostcombatMain).cast_and_resolve(A, "Rampant Growth");
    assert_eq!(other.names(A, Zone::Library).len(), 9);
}

// It is over when the turn is. [CR 116.2d]
#[test]
fn ignoring_ends_with_the_turn() {
    let mut s = Scenario::new()
        .battlefield(A, "Leonin Arbiter; 2 Plains")
        .library(A, "9 Island")
        .library(B, "9 Island")
        .start(A, PrecombatMain);
    s.activate("Plains").activate("Plains#2");
    let c = ignore(&s).unwrap();
    s.choose(c).spend().to_turn(A, PrecombatMain);
    assert!(ignore(&s).is_some());
}

// Someone who can't search can't choose to either. Whether they "do" is about
// searching, not about finding something. [CR 118.12b, 701.23g, 101.3]
#[test]
fn choosing_to_search() {
    let start = |field: &str| {
        let mut s = Scenario::new()
            .hand(A, "Path to Exile")
            .battlefield(A, "Plains")
            .battlefield(A, field)
            .battlefield(B, "Hill Giant")
            .library(B, "Memnite")
            .start(A, PrecombatMain);
        s.cast_at(A, "Path to Exile", "Hill Giant").pass().pass();
        assert_eq!(s.names(B, Zone::Exile), ["Hill Giant"]);
        s
    };
    let shuffles =
        |s: &Play| s.batches().flatten().filter(|e| matches!(e, Event::Shuffle { .. })).count();
    let mut s = start("");
    s.yes_no(B, Reason::May, true).priority(A);
    assert_eq!(shuffles(&s), 1, "there was nothing to find");
    let mut s = start("");
    s.yes_no(B, Reason::May, false).priority(A);
    assert_eq!(shuffles(&s), 0);
    let mut s = start("Leonin Arbiter");
    s.expects(A, Reason::Priority);
    assert_eq!(shuffles(&s), 0);
}

// ---- No mana cost ----

// It can't be paid, but an alternative cost can. [CR 118.6, 118.6a, 202.1b, 601.3]
#[test]
fn a_card_without_a_mana_cost() {
    let mut s = Scenario::new()
        .hand(A, "Asmoranomardicadaistinaculdacar; Shock")
        .battlefield(A, "The Underworld Cookbook; 9 Swamp")
        .library(A, "Forest; The Underworld Cookbook")
        .start(A, PrecombatMain);
    let name = "Asmoranomardicadaistinaculdacar";
    assert!(!s.offers(name));
    s.activate("The Underworld Cookbook").select(&["Shock"]).resolve();
    assert!(s.offers(name));
    s.cast(A, name).pass().pass().pass().pass();
    s.yes_no(A, Reason::May, true).select(&["The Underworld Cookbook"]);
    assert_eq!(s.names(A, Zone::Hand), ["The Underworld Cookbook"]);
    assert_eq!(s.names(A, Zone::Library), ["Forest"]);
}

// Having no mana cost, its mana value is 0. [CR 202.3a]
#[test]
fn a_card_without_a_mana_cost_for_free() {
    use mtg_engine::view::Chars;
    let c = mtg_cards::CardDb::fixtures().get("Asmoranomardicadaistinaculdacar").unwrap().clone();
    let c = Chars::printed(&c);
    assert_eq!((c.mana_cost.is_none(), c.mana_value(0)), (true, 0));
}

// ---- Mana as though it were other mana ----

// Any color isn't any type: {C} still needs colorless mana.
// [CR 609.4b, 609.4, 118.14]
#[test]
fn mana_of_any_color() {
    let mut s = Scenario::new()
        .hand(A, "Shock; Watchwolf; Emiel the Blessed")
        .battlefield(A, "Chromatic Orrery; 2 Island")
        .library(A, "9 Forest")
        .start(A, PrecombatMain);
    assert!(s.offers("Shock") && s.offers("Watchwolf"));
    s.begin_cast(A, "Shock").target(&["B"]).activate("Island").spend().resolve();
    assert_eq!(s.life(B), 18);
    s.activate_nth("Chromatic Orrery", 1);
    s.begin_cast(A, "Emiel the Blessed").spend().resolve();
    assert_eq!(s.mana(A), [Colorless]);
}

// [CR 609.4b, 107.4c]
#[test]
fn mana_of_any_color_is_not_colorless() {
    let mut s = Scenario::new()
        .hand(A, "Null Elemental Blast; Shock; Emiel the Blessed")
        .battlefield(A, "Chromatic Orrery; Island; Watchwolf")
        .start(A, PrecombatMain);
    s.activate_nth("Chromatic Orrery", 1);
    s.begin_cast(A, "Emiel the Blessed").spend().resolve();
    assert!(s.offers("Null Elemental Blast"), "one colorless mana is left");
    s.begin_cast(A, "Shock").target(&["B"]).spend().resolve();
    assert!(!s.offers("Null Elemental Blast"), "the Island is no help");
}

// Only for creature spells. The mana itself doesn't change. [CR 609.4b, 118.14]
#[test]
fn mana_of_any_type_for_creature_spells() {
    let mut s = Scenario::new()
        .hand(A, "Shock; Turn Aside; Savannah Lions")
        .battlefield(A, "Vizier of the Menagerie; Swamp")
        .library(A, "Llanowar Elves; Forest; Island")
        .start(A, PrecombatMain);
    assert!(!s.offers("Shock"));
    assert!(s.offers("Savannah Lions") && s.offers("Llanowar Elves"));
    let seen = |s: &Play, p| s.game.observe(p).players[0].library.len();
    assert_eq!((seen(&s, A), seen(&s, B)), (1, 0), "only A may look");
    s.cast_and_resolve(A, "Llanowar Elves");
    assert_eq!(s.names(A, Zone::Battlefield).len(), 3);
    assert!(!s.offers("Forest"), "not a creature");
}

// [CR 105.2]
#[test]
fn colors_among_permanents() {
    let mut s = Scenario::new()
        .battlefield(A, "Chromatic Orrery; 5 Forest; Watchwolf; Savannah Lions; Hill Giant")
        .library(A, "9 Forest")
        .start(A, PrecombatMain);
    s.activate("Forest").activate("Forest#2").activate("Forest#3").activate("Forest#4");
    s.activate("Forest#5").activate_nth("Chromatic Orrery", 0).spend().resolve();
    assert_eq!(s.names(A, Zone::Hand).len(), 3);
}

// ---- Paying during resolution ----

// How to pay for a hybrid symbol is chosen just before paying. [CR 118.13b, 118.12]
#[test]
fn a_hybrid_symbol_during_resolution() {
    let mut s = Scenario::new()
        .hand(A, "Memnite")
        .battlefield(A, "Emiel the Blessed; Forest; Plains")
        .start(A, PrecombatMain);
    s.cast_and_resolve(A, "Memnite").pass().pass();
    s.yes_no(A, Reason::MayPay, true).expects(A, Reason::HowToPay);
    s.choose(Choice::PayMana(Green)).activate("Forest").spend().priority(A);
    assert_eq!(s.game.chars(s.permanent("Memnite")).power, Some(2));
    assert!(!s.tapped("Plains"));
}

// ---- Lands ----

// [CR 305.2, 305.2a]
#[test]
fn more_than_one_land() {
    let mut s = Scenario::new()
        .hand(A, "5 Forest")
        .hand(B, "Forest")
        .battlefield(A, "2 Exploration")
        .start(A, PrecombatMain);
    s.play_land(A, "Forest").play_land(A, "Forest");
    assert!(s.offers("Forest"));
    s.play_land(A, "Forest");
    assert!(!s.offers("Forest"));
}

// ---- What a spell targets ----

// The current state of the targets counts, and one that has left is ignored.
// [CR 115.9b, 115.2]
#[test]
fn a_spell_that_targets_something() {
    let start = || {
        let mut s = Scenario::new()
            .hand(A, "Shock; Fling")
            .hand(B, "Turn Aside; Shock")
            .battlefield(A, "3 Mountain")
            .battlefield(B, "Hill Giant; Island; Mountain; Memnite")
            .start(A, PrecombatMain);
        s.priority(A);
        s
    };
    let mut s = start();
    s.cast_at(A, "Shock", "Hill Giant").pass();
    assert!(s.offers("Turn Aside"));
    s.cast_at(B, "Turn Aside", "Shock").resolve();
    assert!(s.stack().is_empty());
    let mut s = start();
    s.cast_at(A, "Shock", "B").pass();
    assert!(!s.offers("Turn Aside"), "it targets a player");
    let mut s = start();
    s.cast_at(A, "Shock", "Memnite").pass();
    s.cast_at(B, "Shock", "Memnite").resolve().pass();
    assert!(!s.offers("Turn Aside"), "its target is gone");
}

// [CR 115.9c, 115.7a, 115.3]
#[test]
fn a_spell_that_targets_only_a_player() {
    let mut s = Scenario::new()
        .hand(A, "Shock")
        .hand(B, "Rebound")
        .battlefield(A, "Mountain; Memnite")
        .battlefield(B, "2 Island")
        .start(A, PrecombatMain);
    let mut other = s.clone();
    s.cast_at(A, "Shock", "B").pass();
    s.cast_at(B, "Rebound", "Shock").pass().pass();
    // Not the Memnite, which Shock could target too.
    s.expects(B, Reason::NewTargets).select(&["A"]).resolve();
    assert_eq!((s.life(A), s.life(B)), (18, 20), "the only other player");
    other.cast_at(A, "Shock", "Memnite").pass();
    assert!(!other.offers("Rebound"));
}

// Two targets, even if one of them is the Golem, aren't only the Golem.
// [CR 115.9c, 707.10c]
#[test]
fn a_spell_that_targets_only_this() {
    let mut s = Scenario::new()
        .hand(A, "Shock; Fate Transfer")
        .battlefield(A, "Reflective Golem; Memnite; Mountain; 4 Swamp")
        .start(A, PrecombatMain);
    let mut other = s.clone();
    other.begin_cast(A, "Fate Transfer").target(&["Reflective Golem"]).target(&["Memnite"]).pay();
    assert_eq!(other.stack().len(), 1);
    s.cast_at(A, "Shock", "Reflective Golem");
    assert_eq!(s.stack().len(), 2);
    s.pass().pass().yes_no(A, Reason::MayPay, true).pay();
    s.expects(A, Reason::NewTargets).select(&["B"]);
    assert_eq!(s.stack(), ["Shock", "Shock"]);
    s.resolve();
    assert_eq!(s.life(B), 18);
}

// ---- Cards that say where they can be cast from ----

// Only its owner may, at the usual times, and paying for it.
// [CR 113.6f, 604.6, 601.3]
#[test]
fn casting_a_card_from_the_graveyard_or_exile() {
    let start = |step| {
        Scenario::new()
            .graveyard(A, "Squee, the Immortal; Hill Giant")
            .graveyard(B, "Squee, the Immortal")
            .battlefield(A, "4 Mountain; Grim Lavamancer")
            .start(A, step)
    };
    assert!(!start(Upkeep).offers("Squee, the Immortal"));
    let mut s = start(PrecombatMain);
    assert_eq!(s.options().iter().filter(|c| matches!(c, Choice::Cast(_))).count(), 1);
    s.cast(A, "Squee, the Immortal").resolve();
    assert!(s.names(A, Zone::Battlefield).contains(&"Squee, the Immortal".into()));
    // Exiled to pay a cost.
    let mut s = start(PrecombatMain);
    s.activate("Grim Lavamancer").target(&["B"]).pay();
    assert_eq!(s.names(A, Zone::Exile).len(), 2);
    s.resolve();
    s.begin_cast(A, "Squee, the Immortal").expects(A, Reason::ManaAbilities);
}

// One after the other, in any order. Nobody gets priority until all are cast, and the
// last one cast resolves first. [CR 608.2g, 601.2, 118.9]
#[test]
fn casting_several_spells_during_resolution() {
    let mut s = Scenario::new()
        .hand(A, "Villainous Wealth")
        .library(B, "Shock; Forest; Craw Wurm; Memnite; Mountain")
        .battlefield(A, "2 Forest; 2 Swamp; 2 Island; Mountain")
        .start(A, PrecombatMain);
    s.begin_cast(A, "Villainous Wealth").x(4).target(&["B"]).pay().pass().pass();
    // Neither the land nor the spell that costs too much.
    assert_eq!(s.candidates(), ["Shock", "Memnite"]);
    s.select(&["Memnite"]).expects(A, Reason::CastNow).select(&["Shock"]).target(&["B"]);
    s.expects(A, Reason::Priority);
    assert_eq!(s.stack(), ["Memnite", "Shock"]);
    s.resolve().resolve();
    assert_eq!((s.life(B), s.names(B, Zone::Exile).len()), (18, 2));
    assert!(s.names(A, Zone::Battlefield).contains(&"Memnite".into()));
}
