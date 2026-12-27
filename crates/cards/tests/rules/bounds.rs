//! Work that never ends, or would take all the memory. Not rules, except that none of this is a
//! draw: it isn't known whether the game could go on.

use Step::*;
use mtg_cards::scenario::*;
use mtg_engine::state::AbortReason::{self, *};

const CARDS: &str = r#"[
  (name: "Find", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
    Search(what: [Type(Creature)], slot: "one"),
    Process(does: [Note(what: Each([Slot("all"), Slot("one")]), slot: "all")],
      again: Compare(Count(Slot("one")), Ge, N(1)))])]),
  (name: "Stuck", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [Process(
    does: [GainLife(who: You, amount: N(1))], again: Compare(Life(You), Ge, N(1)))])]),
  (name: "Breed", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [Process(
    does: [Create(token: CopyOf(of: All([Type(Creature)])))],
    again: Compare(Life(You), Ge, N(1)))])]),
  (name: "Horde", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
    Create(count: N(2000000000), token: New(types: [Creature], subtypes: ["Elf"], power: N(1), toughness: N(1)))])]),
  (name: "Crowd", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
    Create(count: N(1000), token: New(types: [Creature], subtypes: ["Elf"], power: N(1), toughness: N(1)))])]),
  (name: "Riches", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
    AddManaOf(choices: These([Red]), count: N(2000000000))])]),
  (name: "Heads", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
    FlipCoin(count: N(2000000000), slot: "won")])]),
  (name: "Twice", types: [Enchantment], abilities: [
    Replace(would: CreateTokens(who: You), does: [Amount(Times(2, TriggeringAmount))])]),
  (name: "Shepherd", types: [Enchantment], abilities: [
    Triggered(when: Moves(what: [Type(Creature)], to: Battlefield),
      body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Double", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(targets: [(what: [Opponent])],
    effects: [Remember(slot: "much", value: N(1)), Process(does: [
      GainLife(who: You, amount: Stored("much")), LoseLife(who: Target(0), amount: Stored("much")),
      Remember(slot: "much", value: Times(2, Stored("much")))],
      again: Compare(Life(You), Lt, N(2147483647)))])]),
]"#;

/// How the game ends when this spell is cast.
fn ends(s: Scenario, spell: &str) -> AbortReason {
    let mut s = s.hand(A, spell).start(A, PrecombatMain);
    s.cast(A, spell).pass().pass();
    match s.result() {
        Some(GameResult::Aborted(why)) => *why,
        other => panic!("{spell}: {other:?}, {:?}", s.game.decision()),
    }
}

/// Without any event. This is what was left of a card without the part that finds another each time. It
/// once took more memory each time, until there was none.
#[test]
fn nothing_happens_for_ever() {
    let s = Scenario::new().define(CARDS).library(A, "Memnite").hand(A, "Find");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Find").pass().pass().select(&["Memnite"]);
    assert_eq!(s.result(), Some(&GameResult::Aborted(StepLimit)));
}

#[test]
fn steps_without_a_decision() {
    let s = Scenario::with(|c| c.step_limit = 10_000).define(CARDS);
    assert_eq!(ends(s, "Stuck"), StepLimit);
}

/// The last of them is stopped before it has begun.
#[test]
fn creatures_that_double() {
    let s = Scenario::with(|c| c.object_limit = 1000).battlefield(A, "Memnite");
    let mut s = s.define(CARDS).hand(A, "Breed").start(A, PrecombatMain);
    s.cast(A, "Breed").pass().pass();
    assert_eq!(s.result(), Some(&GameResult::Aborted(ObjectLimit)));
    assert_eq!(s.names(A, Zone::Battlefield).len(), 512);
}

/// More than there is memory for: nothing is made of any of it.
#[test]
fn far_too_many_at_once() {
    for spell in ["Horde", "Riches", "Heads"] {
        assert_eq!(ends(Scenario::new().define(CARDS), spell), ObjectLimit, "{spell}");
    }
    let s = Scenario::new().define(CARDS).battlefield(A, "Twice");
    assert_eq!(ends(s, "Horde"), ObjectLimit);
}

/// Everything triggers for each of them.
#[test]
fn far_too_many_triggers() {
    let s = Scenario::with(|c| c.object_limit = 4000).define(CARDS).battlefield(A, "5 Shepherd");
    assert_eq!(ends(s, "Crowd"), ObjectLimit);
}

/// Also by default there is room for much more than players ever have.
#[test]
fn a_large_board_is_no_reason_to_stop() {
    let s = Scenario::new().define(CARDS).battlefield(A, "Twice").hand(A, "Crowd");
    let mut s = s.library(A, "9 Forest").library(B, "9 Forest").start(A, PrecombatMain);
    s.cast(A, "Crowd").pass().pass();
    assert_eq!(s.names(A, Zone::Battlefield).len(), 2001);
    s.to(End);
    assert_eq!(s.result(), None);
}

/// Whoever wins every flip of Game of Chaos gets there after 31 of them. It stays at the largest number
/// there is, rather than to begin again below zero.
#[test]
fn numbers_that_double_without_end() {
    let s = Scenario::new().define(CARDS).hand(A, "Double");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Double").target(&["B"]).pass().pass();
    assert_eq!((s.life(A), s.life(B)), (i32::MAX, 20 - i32::MAX));
    assert_eq!(s.result(), Some(&GameResult::Win(A)));
}
