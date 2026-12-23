//! Leftovers of CR 115, 117, 118, 120 and 121: what is a target, who may act when,
//! damage, and what isn't drawing.

use Step::*;
use mtg_cards::scenario::*;

// ---- Targets ----

// Choosing new targets doesn't change the mode, so only creatures are possible.
// [CR 115.8, 115.7d]
#[test]
fn new_targets_for_a_modal_spell() {
    let mut s = Scenario::new()
        .hand(A, "Izzet Charm")
        .hand(B, "Redirect")
        .battlefield(A, "Island; Mountain; Hill Giant")
        .battlefield(B, "2 Island; Runeclaw Bear")
        .start(A, PrecombatMain);
    s.begin_cast(A, "Izzet Charm").mode(1).target(&["Runeclaw Bear"]).pay().pass();
    s.cast_at(B, "Redirect", "Izzet Charm").pass().pass();
    s.expects(B, Reason::NewTargets);
    let mut all = s.candidates();
    all.sort();
    assert_eq!(all, ["Hill Giant", "Runeclaw Bear"], "neither players nor spells");
    s.select(&["Hill Giant"]).resolve();
    assert_eq!(s.damage("Hill Giant"), 2);
    assert_eq!(s.names(B, Zone::Battlefield).len(), 3);
}

// Being affected isn't being a target: nothing is chosen, and a creature that says
// something about becoming a target notices nothing. [CR 115.10, 115.10a]
#[test]
fn affected_but_not_targeted() {
    let start = |card: &str, field: &str| {
        Scenario::new()
            .hand(B, card)
            .battlefield(A, "Phantasmal Bear")
            .battlefield(B, field)
            .start(B, PrecombatMain)
    };
    let mut s = start("Day of Judgment", "4 Plains");
    s.cast(B, "Day of Judgment").expects(B, Reason::Priority);
    assert_eq!(s.stack(), ["Day of Judgment"]);
    let mut s = start("Shock", "Mountain");
    s.cast_at(B, "Shock", "Phantasmal Bear");
    assert_eq!(s.stack().len(), 2);
}

// ---- Acting and priority ----

// The trigger waits until a player would receive priority, after the whole spell and
// after state-based actions. Nobody has priority in between.
// [CR 117.2a, 117.2d, 117.2e, 117.3b, 117.5]
#[test]
fn triggers_wait_for_the_end_of_a_resolution() {
    let mut s = Scenario::new()
        .hand(A, "Izzet Charm; Memnite")
        .library(A, "2 Forest")
        .library(B, "Forest")
        .battlefield(A, "Island; Mountain")
        .battlefield(B, "Underworld Dreams")
        .life(A, 2)
        .start(A, PrecombatMain);
    s.begin_cast(A, "Izzet Charm").mode(2).pay().pass().pass();
    // Both cards were drawn, and the discard comes before the triggers.
    s.expects(A, Reason::Discard);
    assert!(!s.stack().iter().any(|n| n.contains("ability")));
    s.select(&["Forest", "Forest#2"]);
    s.expects(A, Reason::GraveyardOrder).select(&["Forest", "Forest#2"]);
    s.expects(B, Reason::TriggerOrder);
}

// ---- Costs ----

// An increase doesn't make an unpayable cost payable, but it is part of what the
// alternative costs. [CR 118.6a, 118.9d]
#[test]
fn an_unpayable_cost_increased() {
    let name = "Asmoranomardicadaistinaculdacar";
    let start = |lands: &str| {
        let mut s = Scenario::new()
            .hand(A, &format!("{name}; Shock"))
            .battlefield(A, "The Underworld Cookbook; Alabaster Leech")
            .battlefield(A, lands)
            .start(A, PrecombatMain);
        assert!(!s.offers(name));
        s.activate("The Underworld Cookbook").select(&["Shock"]).resolve();
        s
    };
    assert!(start("Swamp").offers(name), "the Leech is about white spells");
    assert!(!start("Forest").offers(name));
}

// ---- Damage ----

// The spell doesn't destroy the creature, and neither does the damage. A state-based
// action does. [CR 120.5, 120.5#1, 120.2b, 120.1, 120.3]
#[test]
fn damage_does_not_destroy() {
    let mut s = Scenario::new()
        .hand(A, "Lightning Bolt")
        .battlefield(A, "Mountain")
        .battlefield(B, "Runeclaw Bear")
        .start(A, PrecombatMain);
    s.cast_at(A, "Lightning Bolt", "Runeclaw Bear").resolve();
    let at = |f: &dyn Fn(&Event) -> bool| s.batches().position(|b| b.iter().any(f)).unwrap();
    let damage = at(&|e| matches!(e, Event::Damage { amount: 3, .. }));
    let destroyed = at(&|e| matches!(e, Event::Destroy { .. }));
    assert!(damage < destroyed, "separate events");
    assert_eq!(s.names(B, Zone::Graveyard), ["Runeclaw Bear"]);
}

// No damage at all, so nothing triggers. [CR 120.8]
#[test]
fn zero_damage_is_no_damage() {
    let mut s = Scenario::new().battlefield(A, "El-Hajjâj").start(A, BeginCombat);
    s.attack(&["El-Hajjâj"]).block(&[]).to(CombatDamage);
    assert_eq!(s.stack(), ["El-Hajjâj ability"]);
    s.resolve();
    assert_eq!((s.life(A), s.life(B)), (21, 19));

    // The Walker has no power.
    let mut s = Scenario::new()
        .hand(A, "Fling")
        .battlefield(A, "2 Mountain; Phyrexian Walker")
        .start(A, PrecombatMain);
    s.begin_cast(A, "Fling").target(&["B"]).pay().resolve();
    assert_eq!(s.life(B), 20);
    assert!(!s.batches().flatten().any(|e| matches!(e, Event::Damage { .. })));
}

// "That much" is what this creature dealt, not what the others did at the same time.
// [CR 120.9]
#[test]
fn damage_by_one_source_of_several() {
    let mut s =
        Scenario::new().battlefield(A, "El-Hajjâj; Craw Wurm; Hill Giant").start(A, BeginCombat);
    s.attack(&["El-Hajjâj", "Craw Wurm", "Hill Giant"]).block(&[]).to(CombatDamage).resolve();
    assert_eq!((s.life(A), s.life(B)), (21, 10));
}

// "Whenever you gain life" doesn't trigger when 0 life is gained. [CR 119.9]
#[test]
fn gaining_no_life() {
    let stack_after = |x| {
        let mut s = Scenario::new()
            .hand(A, "Dawnglow Infusion")
            .battlefield(A, "2 Forest; Ajani's Pridemate")
            .start(A, PrecombatMain);
        s.begin_cast(A, "Dawnglow Infusion").x(x);
        s.pay().resolve();
        s.stack().len()
    };
    assert_eq!((stack_after(0), stack_after(1)), (0, 1));
}

// ---- Cards put into a hand ----

// That isn't drawing: nothing triggers, and it isn't limited. [CR 121.5]
#[test]
fn putting_a_card_into_a_hand_is_not_drawing() {
    let mut s = Scenario::new()
        .hand(A, "Diabolic Tutor")
        .library(A, "Memnite; Island")
        .library(B, "Forest")
        .battlefield(A, "4 Swamp; Spirit of the Labyrinth")
        .battlefield(B, "Underworld Dreams")
        .start(A, PrecombatMain);
    s.cast(A, "Diabolic Tutor").pass().pass().select(&["Memnite"]);
    s.expects(A, Reason::Priority);
    assert_eq!(s.names(A, Zone::Hand), ["Memnite"]);
    assert!(s.stack().is_empty());
    assert_eq!(s.life(A), 20);
}

// "You may have target player draw a card": not if that player can't draw, but an
// empty library doesn't matter. [CR 121.3a]
#[test]
fn having_another_player_draw() {
    let start = |field: &str, step| {
        let mut s = Scenario::new()
            .hand(A, "Coral Eel")
            .battlefield(A, "Dire Undercurrents; 2 Island")
            .battlefield(B, field)
            .library(A, "9 Forest")
            .start(A, step);
        if step == Upkeep {
            s.to(PrecombatMain);
        }
        s.cast_and_resolve(A, "Coral Eel");
        s
    };
    let mut s = start("", PrecombatMain);
    s.target(&["B"]).pass().pass().yes_no(A, Reason::May, true);
    assert_eq!(s.result(), Some(&GameResult::Win(A)), "it had no cards");
    let mut s = start("Spirit of the Labyrinth", Upkeep);
    let hand = s.names(A, Zone::Hand).len();
    s.target(&["A"]).pass().pass().expects(A, Reason::Priority);
    assert_eq!(s.names(A, Zone::Hand).len(), hand, "already drew this turn");
}
