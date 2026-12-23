//! Triggered abilities and linked abilities. CR 603, 607.

use Step::*;
use mtg_cards::scenario::*;

// The ability goes on the stack the next time a player would get priority, and is
// controlled by whoever controlled its source. [CR 603.1, 603.2, 603.3, 603.3a, 603.6a, 117.5]
#[test]
fn enters_the_battlefield() {
    let mut s = Scenario::new()
        .hand(A, "Elvish Visionary")
        .library(A, "Forest")
        .battlefield(A, "2 Forest")
        .start(A, PrecombatMain);
    s.cast(A, "Elvish Visionary");
    assert_eq!(s.stack(), ["Elvish Visionary"]);
    s.resolve().expects(A, Reason::Priority);
    assert_eq!(s.stack(), ["Elvish Visionary ability"]);
    let o = s.game.object(s.game.stack()[0]).unwrap();
    assert_eq!((o.controller, s.game.chars(o.id).types.is_empty()), (Some(A), true));
    s.resolve();
    assert_eq!(s.names(A, Zone::Hand), ["Forest"]);
}

// It triggers on the newcomers in one event, including for each other, but not for
// itself. [CR 603.2c, 603.6a, 603.2]
#[test]
fn another_creature_enters() {
    let mut s = Scenario::new()
        .hand(A, "Soul Warden; Memnite")
        .hand(B, "Memnite")
        .battlefield(A, "Plains; Soul Warden")
        .battlefield(B, "Soul Warden")
        .start(A, PrecombatMain);
    s.cast_and_resolve(A, "Soul Warden");
    assert_eq!(s.stack().len(), 2, "the two that were there");
    s.resolve().resolve();
    assert_eq!((s.life(A), s.life(B)), (21, 21));
    s.cast_and_resolve(A, "Memnite").expects(A, Reason::TriggerOrder);
}

// The active player's abilities go on the stack first, so they resolve last.
// Each player orders their own. [CR 603.3b, 101.4, 405.3]
#[test]
fn the_order_of_triggers() {
    let mut s = Scenario::new()
        .hand(B, "Memnite")
        .battlefield(A, "Soul Warden; Blood Artist; Soul Warden")
        .battlefield(B, "Soul Warden")
        .start(B, PrecombatMain);
    s.cast_and_resolve(B, "Memnite").expects(A, Reason::TriggerOrder);
    assert_eq!(s.options().len(), 2);
    let (first, second) = (s.game.battlefield()[0], s.game.battlefield()[2]);
    s.choose(Choice::Trigger { source: second, waiting: 1 }).expects(B, Reason::Priority);
    let stack: Vec<_> = s.game.stack().iter().map(|o| s.game.object(*o).unwrap()).collect();
    assert_eq!(stack.iter().map(|o| o.controller.unwrap()).collect::<Vec<_>>(), [B, A, A]);
    let source = |i: usize| match &stack[i].kind {
        ObjKind::Ability(a) => a.source,
        _ => panic!(),
    };
    assert_eq!((source(1), source(2)), (second, first));
}

// Creatures that die together see each other die.
// [CR 603.10, 603.10a, 603.10a#1, 603.6c, 603.2c, 603.2c#1]
#[test]
fn dying_together() {
    let mut s = Scenario::new()
        .hand(B, "Day of Judgment")
        .battlefield(A, "Blood Artist; Memnite")
        .battlefield(B, "4 Plains; Hill Giant")
        .start(B, PrecombatMain);
    s.cast_and_resolve(B, "Day of Judgment");
    // Three creatures died, including Blood Artist itself.
    for left in [2, 1] {
        s.expects(A, Reason::TriggerOrder);
        assert_eq!(s.options().len(), left + 1);
        s.trigger("Blood Artist").target(&["B"]);
    }
    s.target(&["B"]);
    assert_eq!(s.stack().len(), 3);
    s.resolve().resolve().resolve();
    assert_eq!((s.life(A), s.life(B)), (23, 17));
}

// A creature that is returned to a hand hasn't died. [CR 700.4, 603.2]
#[test]
fn leaving_is_not_dying() {
    let mut s = Scenario::new()
        .hand(A, "Unsummon")
        .battlefield(A, "Blood Artist; Memnite; Island")
        .start(A, PrecombatMain);
    s.cast_at(A, "Unsummon", "Memnite").resolve();
    assert!(s.stack().is_empty());
}

// A target is chosen when the ability goes on the stack; it may have to be the
// creature itself, and without any legal target the ability is removed.
// [CR 603.3d, 601.2c, 115.1c]
#[test]
fn a_trigger_with_a_target() {
    let mut s = Scenario::new()
        .hand(A, "Flametongue Kavu")
        .battlefield(A, "4 Mountain")
        .start(A, PrecombatMain);
    s.cast_and_resolve(A, "Flametongue Kavu").expects(A, Reason::Targets);
    assert_eq!(s.candidates(), ["Flametongue Kavu"]);
    s.target(&["Flametongue Kavu"]).resolve();
    assert_eq!(s.names(A, Zone::Graveyard), ["Flametongue Kavu"]);

    let mut s = Scenario::new()
        .hand(A, "Faceless Butcher")
        .battlefield(A, "4 Swamp")
        .start(A, PrecombatMain);
    s.cast_and_resolve(A, "Faceless Butcher").expects(A, Reason::Priority);
    assert!(s.stack().is_empty(), "there is no other creature");
}

// [CR 603.2b, 503.1a, 603.3]
#[test]
fn at_the_beginning_of_upkeep() {
    let mut s = Scenario::new()
        .library(A, "9 Forest")
        .library(B, "9 Forest")
        .battlefield(A, "Phyrexian Arena")
        .start(B, PostcombatMain);
    s.to_turn(A, Upkeep);
    assert_eq!(s.stack(), ["Phyrexian Arena ability"]);
    s.resolve().to(Draw);
    assert_eq!((s.life(A), s.names(A, Zone::Hand).len()), (19, 2));
    s.to_turn(B, Upkeep);
    assert!(s.stack().is_empty(), "only its controller's upkeep");
}

// ---- Intervening "if" ----

// Checked when the event happens, and again on resolution.
// [CR 603.4, 603.4#1, 104.2b]
#[test]
fn an_intervening_if() {
    let start = |life| {
        let mut s = Scenario::new()
            .library(A, "9 Forest")
            .library(B, "9 Forest")
            .hand(B, "Lightning Bolt")
            .battlefield(A, "Test of Endurance")
            .battlefield(B, "Mountain")
            .life(A, life)
            .start(B, PostcombatMain);
        s.to_turn(A, Upkeep);
        s
    };
    assert!(start(49).stack().is_empty(), "it doesn't trigger");
    let mut s = start(50);
    assert_eq!(s.stack(), ["Test of Endurance ability"]);
    s.resolve();
    assert_eq!(s.result(), Some(&GameResult::Win(A)));
    let mut s = start(52);
    s.cast_at(B, "Lightning Bolt", "A").resolve().resolve();
    assert_eq!((s.life(A), s.result(), s.stack().len()), (49, None, 0));
}

// Howling Mine is untapped as the step begins, but not when the ability resolves.
// [CR 603.4, 504.1, 504.2]
#[test]
fn howling_mine() {
    let start = || {
        let mut s = Scenario::new()
            .library(A, "9 Forest")
            .library(B, "9 Forest")
            .battlefield(A, "Howling Mine")
            .start(A, PostcombatMain);
        s.to_turn(B, Draw);
        s
    };
    let mut s = start();
    assert_eq!(s.names(B, Zone::Hand).len(), 1, "the normal draw has happened");
    s.resolve();
    assert_eq!((s.names(B, Zone::Hand).len(), s.names(A, Zone::Hand).len()), (2, 0));
}

// ---- What triggers ----

// It triggers on casting, so it resolves before the spell, and even if the spell
// is countered. [CR 601.2i, 603.2, 603.3]
#[test]
fn casting_a_spell() {
    let mut s = Scenario::new()
        .hand(A, "Shock; Memnite")
        .battlefield(A, "Guttersnipe; Mountain")
        .start(A, PrecombatMain);
    s.cast_at(A, "Shock", "Guttersnipe");
    assert_eq!(s.stack(), ["Shock", "Guttersnipe ability"]);
    s.resolve();
    assert_eq!((s.life(B), s.stack().len()), (18, 1));
    s.resolve().cast(A, "Memnite");
    assert_eq!(s.stack(), ["Memnite"]);
}

// Drawing two cards is two events. [CR 121.2, 603.2c, 603.2]
#[test]
fn drawing_cards() {
    let mut s = Scenario::new()
        .hand(A, "Vision Skeins")
        .library(A, "2 Forest")
        .library(B, "2 Forest")
        .battlefield(A, "2 Island; Underworld Dreams")
        .start(A, PrecombatMain);
    s.cast_and_resolve(A, "Vision Skeins").expects(A, Reason::TriggerOrder);
    s.trigger("Underworld Dreams").resolve().resolve();
    assert_eq!((s.life(A), s.life(B)), (20, 18));
}

// [CR 119.9, 603.2, 608.2h]
#[test]
fn gaining_life() {
    let mut s = Scenario::new()
        .hand(A, "Angel's Mercy")
        .battlefield(A, "4 Plains; Sanguine Bond; Soul Warden")
        .start(A, PrecombatMain);
    s.cast_and_resolve(A, "Angel's Mercy").target(&["B"]).resolve();
    assert_eq!((s.life(A), s.life(B)), (27, 13));
}

// Each time it becomes the target; the ability resolves first.
// [CR 603.2, 601.2i, 602.2b]
#[test]
fn becoming_a_target() {
    let mut s = Scenario::new()
        .hand(B, "Unsummon")
        .battlefield(A, "Phantasmal Bear; Prodigal Pyromancer")
        .battlefield(B, "Island")
        .start(A, PrecombatMain);
    s.activate("Prodigal Pyromancer").target(&["B"]);
    assert_eq!(s.stack().len(), 1, "a player was the target");
    s.cast_at(B, "Unsummon", "Phantasmal Bear");
    assert_eq!(s.stack()[1..], ["Unsummon", "Phantasmal Bear ability"]);
    s.resolve();
    assert_eq!(s.names(A, Zone::Graveyard), ["Phantasmal Bear"]);
    s.resolve();
    assert_eq!(s.names(B, Zone::Graveyard), ["Unsummon"]);
}

// [CR 508.1m, 508.2, 508.3a, 508.5]
#[test]
fn attacking() {
    let mut s = Scenario::new()
        .battlefield(A, "Vicious Conquistador; Agate-Blade Assassin; Memnite")
        .start(A, PrecombatMain);
    s.attack(&["Vicious Conquistador", "Agate-Blade Assassin", "Memnite"]);
    s.trigger("Agate-Blade Assassin").resolve().resolve();
    assert_eq!((s.life(A), s.life(B)), (21, 18));
}

// Only a change from untapped to tapped counts. [CR 603.2e, 603.2e#1]
#[test]
fn becoming_tapped() {
    let mut s = Scenario::new()
        .hand(B, "Cryptic Command")
        .library(B, "Forest")
        .battlefield(A, "City of Brass; Reassembling Skeleton")
        .start(A, PrecombatMain);
    s.activate("City of Brass").choose(Choice::Mana(ManaType::Blue));
    assert_eq!(s.stack(), ["City of Brass ability"]);
    s.resolve();
    assert_eq!(s.life(A), 19);
}

// ---- State triggers ----

// It triggers as soon as the state is true, not again while the ability is on the
// stack, and again afterwards if it is still true. [CR 603.8, 603.8#1]
#[test]
fn a_state_trigger() {
    let mut s = Scenario::new()
        .hand(A, "Stifle; Memnite")
        .hand(B, "Shock")
        .battlefield(A, "Emperor Crocodile; Memnite; Island")
        .battlefield(B, "Mountain")
        .start(A, PrecombatMain);
    assert!(s.stack().is_empty());
    s.cast_at(B, "Shock", "Memnite").resolve();
    assert_eq!(s.stack(), ["Emperor Crocodile ability"]);
    let before = s.game.clone();
    s.expects(A, Reason::Priority).pass().expects(B, Reason::Priority);
    assert_eq!(s.stack(), ["Emperor Crocodile ability"], "only once");
    s.game = before;
    // Countered, it triggers right away again.
    s.cast_at(A, "Stifle", "Emperor Crocodile ability").resolve();
    assert_eq!(s.stack(), ["Emperor Crocodile ability"]);
    s.resolve();
    assert_eq!(s.names(A, Zone::Battlefield), ["Island"]);
}

// ---- Delayed triggers ----

// [CR 603.7, 603.7a, 603.7b, 603.7d, 513.1a, 603.2b]
#[test]
fn a_delayed_trigger() {
    let mut s = Scenario::new()
        .hand(A, "Liberate; Liberate")
        .library(A, "9 Forest")
        .library(B, "9 Forest")
        .battlefield(A, "4 Plains; Hill Giant; Memnite")
        .start(A, PrecombatMain);
    s.cast_at(A, "Liberate", "Hill Giant").resolve();
    assert_eq!(s.names(A, Zone::Exile), ["Hill Giant"]);
    s.to(End);
    assert_eq!(s.stack(), ["Liberate ability"]);
    // One cast now has to wait for the next end step.
    s.cast_at(A, "Liberate", "Memnite").resolve().resolve();
    assert_eq!(s.names(A, Zone::Exile), ["Memnite"]);
    assert_eq!(s.names(A, Zone::Battlefield).last().unwrap(), "Hill Giant");
    s.to_turn(B, End);
    assert_eq!(s.stack(), ["Liberate ability"]);
    s.resolve().to_turn(A, End);
    assert!(s.stack().is_empty(), "each triggers only once");
}

// A creature exiled by Liberate in response returns only once; the effect tracks
// one object. [CR 603.7c, 400.7]
#[test]
fn a_delayed_trigger_finds_only_its_object() {
    let mut s = Scenario::new()
        .hand(A, "2 Liberate")
        .library(A, "9 Forest")
        .battlefield(A, "4 Plains; Hill Giant")
        .start(A, PrecombatMain);
    s.cast_at(A, "Liberate", "Hill Giant").cast_at(A, "Liberate", "Hill Giant").resolve();
    s.resolve().to(End);
    assert_eq!(s.stack().len(), 1, "the second one did not resolve");
}

// ---- Reflexive triggers ----

// The target is chosen only after the sacrifice, and the players may respond.
// [CR 603.12, 603.12#1, 603.5, 118.12]
#[test]
fn a_reflexive_trigger() {
    let start = |other| {
        let mut s = Scenario::new()
            .hand(A, "Dahar Master")
            .battlefield(A, "4 Mountain")
            .battlefield(A, other)
            .start(A, PrecombatMain);
        s.cast_and_resolve(A, "Dahar Master");
        assert_eq!(s.stack(), ["Dahar Master ability"], "even if nothing can be sacrificed");
        s.pass().pass();
        s
    };
    let mut s = start("Memnite");
    s.yes_no(A, Reason::MayPay, true).expects(A, Reason::Targets);
    assert_eq!(s.names(A, Zone::Graveyard), ["Memnite"]);
    s.target(&["B"]).expects(A, Reason::Priority);
    assert_eq!(s.stack(), ["Dahar Master ability"]);
    s.resolve();
    assert_eq!(s.life(B), 18);

    let mut s = start("Memnite");
    s.yes_no(A, Reason::MayPay, false).expects(A, Reason::Priority);
    assert!(s.stack().is_empty());

    let mut s = start("");
    s.expects(A, Reason::Priority);
    assert!(s.stack().is_empty());
}

// ---- Linked abilities ----

// [CR 607.1, 607.2a, 603.6c, 610.3]
#[test]
fn exiled_until_it_leaves() {
    let mut s = Scenario::new()
        .hand(A, "2 Journey to Nowhere; Disenchant")
        .battlefield(A, "6 Plains")
        .battlefield(B, "Hill Giant; Craw Wurm")
        .start(A, PrecombatMain);
    s.cast_and_resolve(A, "Journey to Nowhere").target(&["Hill Giant"]).resolve();
    s.cast_and_resolve(A, "Journey to Nowhere").target(&["Craw Wurm"]).resolve();
    assert_eq!(s.names(B, Zone::Exile), ["Hill Giant", "Craw Wurm"]);
    s.cast_at(A, "Disenchant", "Journey to Nowhere").resolve().resolve();
    // Only the card exiled with this one, and under its owner's control.
    assert_eq!(s.names(B, Zone::Battlefield), ["Hill Giant"]);
    assert_eq!(s.names(B, Zone::Exile), ["Craw Wurm"]);
    let giant = s.game.object(s.permanent("Hill Giant")).unwrap();
    assert_eq!(giant.controller, Some(B));
}

// It leaves before its first ability resolves: the second one resolves first and
// finds nothing, and the creature stays exiled. [CR 607.2a, 603.6c]
#[test]
fn leaving_before_the_first_ability_resolves() {
    let mut s = Scenario::new()
        .hand(A, "Journey to Nowhere")
        .hand(B, "Disenchant")
        .battlefield(A, "2 Plains")
        .battlefield(B, "Hill Giant; 2 Plains")
        .start(A, PrecombatMain);
    s.cast_and_resolve(A, "Journey to Nowhere").target(&["Hill Giant"]);
    s.cast_at(B, "Disenchant", "Journey to Nowhere").resolve();
    assert_eq!(s.stack().len(), 2);
    s.resolve();
    assert!(s.names(B, Zone::Battlefield).contains(&"Hill Giant".into()));
    s.resolve();
    assert_eq!(s.names(B, Zone::Exile), ["Hill Giant"]);
}

// If the ability that exiles was copied, both cards return.
// [CR 607.3, 707.10]
#[test]
fn a_copied_linked_ability() {
    let mut s = Scenario::new()
        .hand(A, "Journey to Nowhere; Disenchant")
        .battlefield(A, "6 Plains; Strionic Resonator")
        .battlefield(B, "Hill Giant; Craw Wurm")
        .start(A, PrecombatMain);
    s.cast_and_resolve(A, "Journey to Nowhere").target(&["Hill Giant"]);
    s.activate("Strionic Resonator").target(&["Journey to Nowhere ability"]).pay();
    s.pass().pass().target(&["Craw Wurm"]).resolve().resolve();
    assert!(s.names(B, Zone::Battlefield).is_empty());
    s.cast_at(A, "Disenchant", "Journey to Nowhere").resolve().resolve();
    assert_eq!(s.names(B, Zone::Battlefield).len(), 2);
}
