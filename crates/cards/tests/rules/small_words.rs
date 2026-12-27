//! Words that a few cards need: phases before a step with their triggers, finding fewer than there
//! are, tokens that are exiled as they would enter, becoming saddled, playing from any graveyard,
//! opponents who choose targets, abilities of spells, targets as they were chosen, the last one
//! remembered, activated abilities, creature types, and the first card of a draw step.

use Step::*;
use mtg_cards::scenario::*;

const CARDS: &str = r#"[
  (name: "Small", types: [Creature], subtypes: ["Goblin", "Warrior"], power: 1, toughness: 1),
  (name: "Large", types: [Creature], subtypes: ["Giant", "Warrior"], power: 3, toughness: 3),
  (name: "War", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
    Extra(what: [Combat, Main], after: Before(End), with: [
      (when: Step(step: BeginCombat, whose: Players), body: (effects: [
        Untap(All([Type(Creature), Attacked]))]))])])]),
  (name: "Up To Two", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
    Search(zones: [Library, Graveyard], what: [Type(Creature)], max: N(2), up_to: true, slot: "found"),
    Move(what: Slot("found"), to: Hand)])]),
  (name: "Two", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
    Search(zones: [Library, Graveyard], what: [Type(Creature)], max: N(2), slot: "found"),
    Move(what: Slot("found"), to: Hand)])]),
  (name: "Moonlight", types: [Enchantment], abilities: [
    Replace(would: Enter(what: [Type(Creature), Not(CastFrom(Hand))]), does: [To(zone: Exile)])]),
  (name: "Make", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
    Create(count: N(2), token: New(colors: [Red], types: [Creature], subtypes: ["Goblin"], power: N(1), toughness: N(1))),
    Create(token: New(colors: [], types: [Artifact], subtypes: ["Treasure"]))])]),
  (name: "Horse", types: [Creature], subtypes: ["Horse", "Mount"], power: 2, toughness: 2, abilities: [
    Named(word: Saddle, n: N(1)),
    Triggered(when: Does(act: BecomeSaddled, what: [This]), body: (effects: [
      GainLife(who: You, amount: TriggeringAmount)]))]),
  (name: "Great Work", types: [Enchantment], abilities: [
    MayPlayFrom(from: Graveyard, whose: Players, what: [Type(Sorcery)])]),
  (name: "Flash Back", mana_cost: "{0}", types: [Sorcery], abilities: [
    Named(word: Flashback, cost: [Life(N(1))]), Spell(effects: [GainLife(who: You, amount: N(3))])]),
  (name: "Preach", types: [Creature], power: 1, toughness: 1, abilities: [
    Activated(cost: [Tap], opponent: "they", body: (
      targets: [(what: [Type(Creature), ControlledBy(Slot("they"))], by: Slot("they"))],
      effects: [Destroy(Target(0))]))]),
  (name: "Storm", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [GainLife(who: You, amount: N(1))]),
    Activated(cost: [Life(N(2))], zone: Stack, anybody: true, body: (effects: [
      GainLife(who: You, amount: N(5))]))]),
  (name: "Keeper", types: [Creature], power: 1, toughness: 1, abilities: [
    Activated(cost: [Tap], body: (
      targets: [(what: [Opponent],
        as_chosen: [HasCards(Hand, Gt, HandSize(You))])],
      effects: [LoseLife(who: Target(0), amount: N(1))]))]),
  (name: "Draw", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [Draw(who: You, count: N(3))])]),
  (name: "Last One", types: [Artifact], abilities: [
    Activated(cost: [], body: (effects: [
      Choose(from: [Player], slot: "p"), LinkAnew("p")])),
    Activated(cost: [], body: (effects: [LoseLife(who: Linked("p"), amount: N(1))]))]),
  (name: "Mana Rock", types: [Artifact], abilities: [
    Activated(cost: [Tap], body: (effects: [AddMana([Red])]))]),
  (name: "Ping Rock", types: [Artifact], abilities: [
    Activated(cost: [Tap], body: (effects: [LoseLife(who: Opponents, amount: N(1))]))]),
  (name: "Smash", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
    Destroy(All([Type(Artifact), HasActivatedAbility(but_mana: true)]))])]),
  (name: "Smash More", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
    Destroy(All([Type(Artifact), HasActivatedAbility()]))])]),
  (name: "Kinds", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
    GainLife(who: You, amount: CreatureTypesAmong(All([Type(Creature)])))])]),
  (name: "Tap Wires", types: [Enchantment], abilities: [
    Triggered(when: Draws(who: Players, only_first: true), body: (effects: [
      GainLife(who: You, amount: N(1))]))]),
  (name: "Trove", types: [Artifact], abilities: [
    MayPlayFrom(from: Exile, what: [Type(Sorcery)], once: true)]),
]"#;

fn scene() -> Scenario {
    Scenario::new().define(CARDS)
}

// Each of the two phases has its own trigger. [CR 500.8, 603.7]
#[test]
fn a_combat_after_the_main_phase() {
    let s = scene().battlefield(A, "Large").hand(A, "2 War").start(A, PrecombatMain);
    let mut s = s;
    s.cast(A, "War").resolve().cast(A, "War").resolve();
    for left in [17, 14, 11] {
        s.to(DeclareAttackers).attack(&["Large"]).to(PostcombatMain);
        assert_eq!(s.life(B), left);
        assert!(s.tapped("Large"));
    }
    s.to(End);
    assert_eq!(s.life(B), 11);
}
// "Up to two" can be fewer, also of what everybody can see. Otherwise that has to be found.
// [CR 701.23b, 701.23d]
#[test]
fn finding_fewer_in_the_open() {
    for (spell, least) in [("Up To Two", 0), ("Two", 2)] {
        let s = scene().graveyard(A, "Small; Large").hand(A, spell);
        let mut s = s.library(A, "5 Forest").start(A, PrecombatMain);
        s.begin_cast(A, spell).pay().pass().pass();
        if least == 0 {
            s.expects(A, Reason::Search).select(&["Large"]);
        }
        s.to(PostcombatMain);
        assert_eq!(s.names(A, Zone::Hand).len(), if least == 0 { 1 } else { 2 }, "{spell}");
    }
}
// They never come to the battlefield. Another kind of token does. [CR 111.7, 614.6]
#[test]
fn tokens_are_exiled_instead() {
    let s = scene().battlefield(A, "Moonlight").hand(A, "Make").start(A, PrecombatMain);
    let mut s = s;
    s.cast(A, "Make").resolve();
    assert_eq!(s.names(A, Zone::Battlefield), ["Moonlight", "Treasure Token"]);
    assert!(s.names(A, Zone::Exile).is_empty());
}
// As the ability resolves, not as its cost is paid. [CR 702.171a, 702.171b]
#[test]
fn it_becomes_saddled() {
    let s = scene().battlefield(A, "Horse; 2 Large").start(A, PrecombatMain);
    let mut s = s;
    s.activate("Horse").select(&["Large#1", "Large#2"]);
    assert_eq!(s.stack(), ["Horse ability"]);
    s.resolve();
    assert_eq!((s.stack().len(), s.life(A)), (1, 20));
    s.resolve();
    assert_eq!(s.life(A), 22);
}
// Those of others as well, but without the flashback that only their owner has. [CR 601.3, 702.34a]
#[test]
fn from_any_graveyard() {
    let s = scene().battlefield(A, "Great Work").graveyard(B, "Kinds; Storm; Flash Back");
    let mut s = s.start(A, PrecombatMain);
    assert!(s.offers("Kinds") && !s.offers("Storm") && s.offers("Flash Back"));
    s.cast(A, "Flash Back").resolve();
    // Nothing was paid for it, and it went back to where it was.
    assert_eq!(s.life(A), 23);
    assert_eq!(s.names(B, Zone::Graveyard).len(), 3);
    // For another player there is no such permission.
    let s = scene().battlefield(A, "Great Work").graveyard(A, "Kinds").start(B, PrecombatMain);
    assert!(!s.offers("Kinds"));
}
// One of theirs, and they choose which. Without one, there is nothing to activate it for.
// [CR 602.3, 601.2c]
#[test]
fn an_opponent_chooses_among_their_own() {
    let s = scene().battlefield(A, "Preach").battlefield(B, "Small; Large");
    let mut s = s.start(A, PrecombatMain);
    s.activate("Preach").expects(B, Reason::Targets);
    assert_eq!(s.candidates(), ["Small", "Large"]);
    s.select(&["Small"]).resolve();
    assert_eq!(s.names(B, Zone::Graveyard), ["Small"]);
    let s = scene().battlefield(A, "Preach; Small").start(A, PrecombatMain);
    assert!(!s.can_activate("Preach"));
}
// Any player, while it is on the stack. [CR 113.6, 602.2]
#[test]
fn an_ability_of_a_spell_on_the_stack() {
    let s = scene().hand(A, "Storm").start(A, PrecombatMain);
    let mut s = s;
    assert!(!s.options().iter().any(|c| matches!(c, Choice::Activate { .. })));
    s.cast(A, "Storm");
    s.activate("Storm").resolve();
    assert_eq!((s.life(A), s.life(B)), (23, 20));
    s.pass().priority(B);
    s.activate("Storm").resolve();
    assert_eq!((s.life(A), s.life(B)), (23, 23));
    s.resolve();
    assert_eq!(s.life(A), 24);
}
// Only as it is activated does it matter how many cards they have. [CR 601.2c, 608.2b]
#[test]
fn a_target_as_it_was_chosen() {
    let s = scene().battlefield(A, "Keeper").hand(A, "Draw").hand(B, "2 Small");
    let mut s = s.library(A, "9 Forest").start(A, PrecombatMain);
    s.activate("Keeper").target(&["B"]).cast(A, "Draw").resolve();
    assert_eq!(s.names(A, Zone::Hand).len(), 3);
    s.resolve();
    assert_eq!(s.life(B), 19);
    let s = scene().battlefield(A, "Keeper").hand(A, "2 Small").hand(B, "2 Small");
    assert!(!s.start(A, PrecombatMain).can_activate("Keeper"));
}
// What was chosen before is forgotten. [CR 607.2d]
#[test]
fn the_last_chosen_player() {
    let mut s = scene().battlefield(A, "Last One").start(A, PrecombatMain);
    for who in ["A", "B"] {
        s.activate_nth("Last One", 0).pass().pass();
        s.expects(A, Reason::ChooseObjects).select(&[who]);
    }
    s.activate_nth("Last One", 1).resolve();
    assert_eq!((s.life(A), s.life(B)), (20, 19));
}
// [CR 602.1, 605.1a]
#[test]
fn with_an_activated_ability() {
    for (spell, left) in [("Smash", 2), ("Smash More", 1)] {
        let s = scene().battlefield(B, "Mana Rock; Ping Rock; Moonlight").hand(A, spell);
        let mut s = s.start(A, PrecombatMain);
        s.cast(A, spell).resolve();
        assert_eq!(s.names(B, Zone::Battlefield).len(), left, "{spell}");
    }
}
// Goblin, Warrior, and Giant. [CR 205.3m]
#[test]
fn creature_types_among_them() {
    let s = scene().battlefield(A, "2 Small; Mana Rock").battlefield(B, "Large").hand(A, "Kinds");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Kinds").resolve();
    assert_eq!(s.life(A), 23);
}
// Not for the second one, nor for the first at another time. [CR 504.1, 121.2]
#[test]
fn the_first_card_of_the_draw_step() {
    let s = scene().battlefield(A, "Tap Wires").hand(B, "2 Draw");
    let mut s = s.library(B, "20 Forest").library(A, "20 Forest").start(B, Upkeep);
    s.cast(B, "Draw").resolve();
    assert_eq!((s.life(A), s.stack().len()), (20, 0));
    s.to(Step::Draw).resolve();
    assert_eq!(s.life(A), 21);
    s.cast(B, "Draw").resolve();
    assert_eq!((s.life(A), s.stack().len()), (21, 0));
}
// Once is once, also for a card that another player owns. [CR 400.7i, 601.3]
#[test]
fn once_from_exile() {
    let s = scene().battlefield(A, "Trove").exile(B, "Kinds; Flash Back").start(A, PrecombatMain);
    let mut s = s;
    assert!(s.offers("Kinds") && s.offers("Flash Back"));
    s.cast(A, "Flash Back").resolve();
    assert_eq!(s.life(A), 23);
    assert!(!s.offers("Kinds"));
}
