//! The Ring tempts you. [CR 701.54]

use Step::*;
use mtg_cards::scenario::*;
use mtg_engine::types::{Designation, PlayerId, Supertype};

const CARDS: &str = r#"[
  (name: "Tempt", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [Act(act: Tempt)])]),
  (name: "Steal", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])],
      effects: [Lasting(what: Target(0), does: [Control(You)])])]),
  (name: "Mirror", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [Create(token: CopyOf(of: Target(0)))])]),
  (name: "Vanish", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [Phase(out: Target(0))])]),
]"#;

fn scene(mine: &str, hand: &str) -> Scenario {
    let s = Scenario::new().define(CARDS).battlefield(A, mine).hand(A, hand);
    s.library(A, "20 Plains").library(B, "20 Plains")
}
fn is_bearer(s: &Play, name: &str) -> bool {
    s.game.chars(s.permanent(name)).designations.contains(Designation::RingBearer)
}
fn is_legendary(s: &Play, name: &str) -> bool {
    s.game.chars(s.permanent(name)).supertypes.contains(Supertype::Legendary)
}
fn tempted(s: &Play, p: PlayerId) -> u32 {
    s.game.player(p).tempted
}
/// Tempt them and choose that creature.
fn tempt(s: &mut Play, creature: &str) {
    s.cast(A, "Tempt").pass().pass();
    if s.decision().reason == Reason::ChooseObjects {
        s.select(&[creature]);
    }
}
fn count(s: &Play, p: PlayerId, name: &str) -> usize {
    s.names(p, Zone::Battlefield).iter().filter(|n| *n == name).count()
}

// An emblem, once, and one Ring-bearer, until another is chosen. [CR 701.54a, 701.54b, 701.54c]
#[test]
fn the_ring() {
    let mut s = scene("Gray Ogre; Hill Giant", "3 Tempt").start(A, PrecombatMain);
    s.cast(A, "Tempt").pass().pass().expects(A, Reason::ChooseObjects);
    assert_eq!(s.names(A, Zone::Command), ["The Ring"]);
    assert_eq!(s.candidates(), ["Gray Ogre", "Hill Giant"]);
    s.select(&["Gray Ogre"]);
    assert!(is_bearer(&s, "Gray Ogre") && is_legendary(&s, "Gray Ogre"));
    assert!(!is_bearer(&s, "Hill Giant") && !is_legendary(&s, "Hill Giant"));
    tempt(&mut s, "Hill Giant");
    assert!(!is_bearer(&s, "Gray Ogre") && !is_legendary(&s, "Gray Ogre"));
    assert!(is_bearer(&s, "Hill Giant") && is_legendary(&s, "Hill Giant"));
    tempt(&mut s, "Hill Giant");
    assert!(is_bearer(&s, "Hill Giant"));
    assert_eq!((s.names(A, Zone::Command).len(), tempted(&s, A), tempted(&s, B)), (1, 3, 0));
}
// It doesn't come back when the other player's control ends. [CR 701.54a, 701.54e]
#[test]
fn another_player_gains_control() {
    let s = scene("Gray Ogre", "Tempt").hand(B, "Steal");
    let mut s = s.start(A, PrecombatMain);
    tempt(&mut s, "Gray Ogre");
    s.priority(B).cast_at(B, "Steal", "Gray Ogre").resolve();
    assert!(!is_bearer(&s, "Gray Ogre") && !is_legendary(&s, "Gray Ogre"));
    s.to_turn(B, Upkeep);
    assert_eq!(count(&s, A, "Gray Ogre"), 1);
    assert!(!is_bearer(&s, "Gray Ogre"));
}
// A copy isn't one, and phasing out changes nothing. [CR 701.54b, 701.54a]
#[test]
fn copied_and_phased_out() {
    let mut s = scene("Gray Ogre", "Tempt; Mirror; Vanish").start(A, PrecombatMain);
    tempt(&mut s, "Gray Ogre");
    s.cast_at(A, "Mirror", "Gray Ogre").resolve();
    let bearers = |s: &Play| {
        let there = s.game.battlefield().iter();
        there.filter(|o| s.game.chars(**o).designations.contains(Designation::RingBearer)).count()
    };
    assert_eq!((count(&s, A, "Gray Ogre"), bearers(&s)), (2, 1));
    let bearer = *s
        .game
        .battlefield()
        .iter()
        .find(|o| s.game.chars(**o).designations.contains(Designation::RingBearer))
        .unwrap();
    s.begin_cast(A, "Vanish").answer(Answer::Select(vec![bearer.into()])).resolve();
    assert_eq!(bearers(&s), 0);
    s.to_turn(B, Upkeep).to_turn(A, PrecombatMain);
    assert_eq!((count(&s, A, "Gray Ogre"), bearers(&s)), (2, 1));
}
// "Can't be blocked by creatures with greater power." [CR 701.54c]
#[test]
fn greater_power() {
    let s = scene("Gray Ogre", "Tempt").battlefield(B, "Hill Giant; Memnite");
    let mut s = s.start(A, PrecombatMain);
    tempt(&mut s, "Gray Ogre");
    s.to(DeclareAttackers).attack(&["Gray Ogre"]).to(DeclareBlockers);
    assert!(s.can_block("Hill Giant").is_empty());
    assert_eq!(s.can_block("Memnite"), ["Gray Ogre"]);
}
// One ability more each time: what it does when tempted `n` times. [CR 701.54c]
#[test]
fn an_ability_each_time() {
    let run = |n: usize| {
        let s = scene("Gray Ogre", &format!("{n} Tempt")).battlefield(B, "Memnite");
        let mut s = s.start(A, PrecombatMain);
        for _ in 0..n {
            tempt(&mut s, "Gray Ogre");
        }
        s
    };
    for n in 1..=4 {
        // Attacking: draw, then discard.
        let mut s = run(n);
        s.to(DeclareAttackers).attack(&["Gray Ogre"]).priority(A);
        assert_eq!(s.stack().len(), usize::from(n >= 2), "{n}");
        if n >= 2 {
            s.resolve();
            assert_eq!(s.names(A, Zone::Graveyard).iter().filter(|c| *c == "Plains").count(), 1);
        }
        // Unblocked: each opponent loses 3 life.
        let mut hit = s.clone();
        hit.to(DeclareBlockers).block(&[]).to(PostcombatMain);
        assert_eq!(hit.life(B), if n >= 4 { 15 } else { 18 }, "{n}");
        // Blocked: the blocker is sacrificed at end of combat.
        s.to(DeclareBlockers).block(&[("Memnite", "Gray Ogre")]).priority(A);
        assert_eq!(s.stack().len(), usize::from(n >= 3), "{n}");
        s.to(PostcombatMain);
        assert_eq!(s.life(B), 20);
    }
}
#[test] // [CR 701.54c]
fn the_blocker_is_sacrificed() {
    let s = scene("Memnite", "3 Tempt").battlefield(B, "Wall of Tears");
    let mut s = s.start(A, PrecombatMain);
    for _ in 0..3 {
        tempt(&mut s, "Memnite");
    }
    s.to(DeclareAttackers).attack(&["Memnite"]).priority(A).resolve();
    s.to(DeclareBlockers).block(&[("Wall of Tears", "Memnite")]);
    s.to(CombatDamage);
    assert_eq!(count(&s, B, "Wall of Tears"), 1);
    s.to(PostcombatMain);
    assert_eq!(s.names(B, Zone::Graveyard), ["Wall of Tears"]);
}
// It is chosen again, or nothing can be chosen: the Ring tempts them all the same.
// [CR 701.54a, 701.54d]
#[test]
fn call_of_the_ring() {
    let s = scene("Call of the Ring", "Tempt").graveyard(A, "Ringwraiths");
    let mut s = s.start(A, Upkeep);
    s.resolve();
    assert_eq!((tempted(&s, A), s.names(A, Zone::Command).len()), (1, 1));
    // Only Ringwraiths triggers.
    assert_eq!(s.stack(), ["Ringwraiths ability"]);
    s.resolve();
    assert_eq!(s.names(A, Zone::Hand), ["Tempt", "Ringwraiths"]);

    let mut s = scene("Call of the Ring; Gray Ogre", "Tempt").start(A, Upkeep);
    for life in [18, 16] {
        if life == 18 {
            s.pass().pass().select(&["Gray Ogre"]);
        } else {
            tempt(&mut s, "Gray Ogre");
        }
        assert_eq!(s.stack(), ["Call of the Ring ability"]);
        s.pass().pass().yes_no(A, Reason::MayPay, true);
        assert_eq!(s.life(A), life);
    }
}
// "If you chose a creature other than Gandalf as your Ring-bearer": not if none was chosen.
// [CR 701.54d]
#[test]
fn gandalf() {
    let mut s = scene("Gandalf, Friend of the Shire; Gray Ogre", "2 Tempt; Birthday Escape");
    s = s.battlefield(A, "Island");
    let mut s = s.start(A, Upkeep);
    tempt(&mut s, "Gandalf, Friend of the Shire");
    assert!(s.stack().is_empty());
    tempt(&mut s, "Gray Ogre");
    assert_eq!(s.stack(), ["Gandalf, Friend of the Shire ability"]);
    s.resolve();
    // A sorcery as though it had flash.
    assert!(s.offers("Birthday Escape"));
}
// It has to be blocked only while it is the Ring-bearer. [CR 701.54e]
#[test]
fn frodo_baggins() {
    let run = |chosen: &str| {
        let s = scene("Gray Ogre; Forest; Plains", "Frodo Baggins").battlefield(B, "Memnite");
        let mut s = s.start(A, PrecombatMain);
        s.cast(A, "Frodo Baggins").pay().resolve().pass().pass().select(&[chosen]);
        assert_eq!(is_bearer(&s, "Frodo Baggins"), chosen == "Frodo Baggins");
        s.to_turn(B, Upkeep).to_turn(A, DeclareAttackers).attack(&["Frodo Baggins"]);
        s.to(DeclareBlockers);
        s
    };
    run("Frodo Baggins").refuses(Answer::Block(vec![]));
    run("Gray Ogre").block(&[]);
}
// The fourth time counts, and before that it tempts them instead. [CR 701.54c]
#[test]
fn frodo_saurons_bane() {
    let run = |n: usize| {
        let s = scene("Frodo, Sauron's Bane; 5 Swamp", &format!("{n} Tempt"));
        let mut s = s.start(A, PrecombatMain);
        s.activate("Frodo, Sauron's Bane").pay().resolve();
        s.activate_nth("Frodo, Sauron's Bane", 1).pay().resolve();
        for _ in 0..n {
            tempt(&mut s, "Frodo, Sauron's Bane");
        }
        s.to(DeclareAttackers).attack(&["Frodo, Sauron's Bane"]);
        s
    };
    // Tempted three times by then: a card for the attack, then the fourth time instead.
    let mut s = run(3);
    s.to(CombatDamage);
    assert_eq!((s.life(A), s.life(B), s.stack().len()), (22, 18, 1));
    s.pass().pass().select(&["Frodo, Sauron's Bane"]);
    assert_eq!(tempted(&s, A), 4);
    assert!(s.result().is_none());
    let mut s = run(4);
    while s.result().is_none() {
        match s.decision().reason {
            Reason::TriggerOrder => s.answer(Answer::Choose(0)),
            Reason::Blockers => s.block(&[]),
            _ => s.pass(),
        };
    }
    assert_eq!(s.result(), Some(&GameResult::Win(A)));
    // From the damage and perhaps from the Ring, but they didn't lose by having no life.
    assert!(s.life(B) >= 15);
}
