//! Where words that came later meet each other: tokens beside other tokens, targets that depend on
//! each other in unusual ways, numbers for each of several creatures, and numbers that are huge.

use Step::*;
use mtg_cards::scenario::*;

const CARDS: &str = r#"[
  // Tokens.
  (name: "Squirrels", types: [Enchantment], abilities: [
    Replace(would: CreateTokens(who: You), does: [AndTokens(count: TriggeringAmount, token: New(
      types: [Creature], subtypes: ["Squirrel"], colors: [Green], power: N(1), toughness: N(1)))])]),
  (name: "Angels", types: [Enchantment], abilities: [
    Replace(would: CreateTokens(who: You, types: [Creature]), does: [Tokens(
      types: [Creature], subtypes: ["Angel"], colors: [White], power: N(4), toughness: N(4))])]),
  (name: "Bears", types: [Enchantment], abilities: [
    Replace(would: CreateTokens(who: You, types: [Creature]), does: [TokensLike(New(
      types: [Creature], subtypes: ["Bear"], colors: [Green], power: N(2), toughness: N(2)))])]),
  (name: "Three Times", types: [Enchantment], abilities: [
    Replace(would: CreateTokens(who: You, types: [Creature]), does: [Amount(Times(3, TriggeringAmount))])]),
  (name: "Two Treasures", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [Create(count: N(2), token: Named(Treasure))])]),
  // Targets.
  (name: "Kin", mana_cost: "{0}", types: [Instant], abilities: [Spell(
    targets: [(what: [Type(Creature)]), (what: [Type(Creature), SharesCreatureType(Target(0)), Not(Among(Target(0)))])],
    effects: [Destroy(Target(1))])]),
  (name: "Match", mana_cost: "{0}", types: [Instant], abilities: [Spell(
    targets: [(what: [Type(Creature)]), (what: [Type(Artifact), Where(Compare(ManaValue(Slot("candidate")), Eq, Power(Target(0))))])],
    effects: [Destroy(Target(1))])]),
  (name: "Whoever", mana_cost: "{0}", types: [Instant], abilities: [Spell(
    targets: [(what: [Type(Creature)], min: N(0), random: true)],
    effects: [Destroy(Target(0)), GainLife(who: You, amount: N(1))])]),
  // Numbers.
  (name: "Forge", types: [Enchantment], abilities: [Static(what: [Type(Creature)], does: [
    Boost(power: If(Is(Slot("it"), [Type(Artifact)]), N(3), N(1)), toughness: N(0))])]),
  (name: "Huge", types: [Creature], power: 2147483647, toughness: 2147483647),
  (name: "Strength", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [GainLife(who: You, amount: Power(All([Type(Creature)])))])]),
  (name: "Cull", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Destroy(All([Type(Creature), PowerAndToughness(Ge, N(5))]))])]),
  (name: "Blast", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Damage(amount: N(2147483647), to: Opponents)])]),
  (name: "Grow", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(targets: [(what: [Type(Creature)])],
      effects: [PutCounters(on: Target(0), kind: "charge", count: N(2147483647))])]),
  (name: "Swell", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(targets: [(what: [Type(Creature)])],
      effects: [PutCounters(on: Target(0), kind: "+1/+1", count: N(2147483647))])]),
  (name: "Triple", types: [Enchantment], abilities: [
    Static(what: [Type(Creature)], does: [Multiply(power: 3, toughness: 3)])]),
  (name: "Count", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [GainLife(who: You, amount: Counters("charge", All([Type(Creature)])))])]),
  (name: "Endless", types: [Enchantment], abilities: [Cant(what: LoseGame(You))]),
]"#;
fn scene() -> Scenario {
    Scenario::new().define(CARDS).library(A, "9 Forest").library(B, "9 Forest")
}
fn has(s: &Play, name: &str) -> usize {
    s.names(A, Zone::Battlefield).iter().filter(|n| *n == name).count()
}

// "If one or more creature tokens would be created under your control" is about those only, even
// if others are created with them. [CR 616.1f, 701.7a, 701.7b]
#[test]
fn only_some_of_the_tokens() {
    let made = |field: &str| {
        let s = scene().battlefield(A, field).hand(A, "Two Treasures");
        let mut s = s.start(A, PrecombatMain);
        s.cast_and_resolve(A, "Two Treasures");
        ["Treasure", "Squirrel", "Angel", "Bear"].map(|n| has(&s, &format!("{n} Token")))
    };
    assert_eq!(made("Squirrels"), [2, 2, 0, 0]);
    assert_eq!(made("Squirrels; Angels"), [2, 0, 2, 0]);
    assert_eq!(made("Squirrels; Bears"), [2, 0, 0, 2]);
    assert_eq!(made("Squirrels; Three Times"), [2, 6, 0, 0]);
}

// Nothing can be chosen first that leaves nothing for the second target. [CR 601.2c, 601.5]
#[test]
fn targets_that_have_to_match() {
    let s = scene().hand(A, "Kin").battlefield(A, "Raging Goblin; Goblin Piker; Llanowar Elves");
    let mut s = s.start(A, PrecombatMain);
    s.begin_cast(A, "Kin").expects(A, Reason::Targets);
    assert_eq!(s.candidates(), ["Raging Goblin", "Goblin Piker"]);
    let s = scene().hand(A, "Kin").battlefield(A, "Raging Goblin; Llanowar Elves");
    assert!(!s.start(A, PrecombatMain).offers("Kin"));

    let s = scene().hand(A, "Match").battlefield(A, "Hill Giant; Llanowar Elves; Sol Ring");
    let mut s = s.start(A, PrecombatMain);
    s.begin_cast(A, "Match").expects(A, Reason::Targets);
    assert_eq!(s.candidates(), ["Llanowar Elves"], "one with mana value 1");
}

// "Up to one target creature chosen at random", and there is none. [CR 601.2c, 115.6]
#[test]
fn nothing_to_choose_at_random() {
    let mut s = scene().hand(A, "Whoever").start(A, PrecombatMain);
    s.cast_and_resolve(A, "Whoever");
    assert_eq!(s.life(A), 21);
}

// Each creature by itself. [CR 613.4c]
#[test]
fn a_boost_that_depends_on_the_creature() {
    for field in ["Forge; Memnite; Hill Giant", "Forge; Hill Giant; Memnite"] {
        let s = scene().battlefield(A, field).start(A, PrecombatMain);
        let power = |n: &str| s.game.chars(s.permanent(n)).power;
        assert_eq!((power("Memnite"), power("Hill Giant")), (Some(4), Some(4)), "{field}");
    }
}

// Added up, they stay at the largest number there is. [CR 107.1]
#[test]
fn huge_numbers_together() {
    let s = scene().hand(A, "Strength").battlefield(A, "2 Huge").start(A, PrecombatMain);
    let mut s = s;
    s.cast_and_resolve(A, "Strength");
    assert_eq!(s.life(A), i32::MAX);
}
#[test]
fn huge_power_and_toughness() {
    let mut s = scene().hand(A, "Cull").battlefield(A, "Huge; Memnite").start(A, PrecombatMain);
    s.cast_and_resolve(A, "Cull");
    assert_eq!(s.names(A, Zone::Battlefield), ["Memnite"]);
}
#[test]
fn huge_damage_again_and_again() {
    let s = scene().hand(A, "3 Blast").battlefield(B, "Endless");
    let mut s = s.start(A, PrecombatMain);
    for _ in 0..3 {
        s.cast_and_resolve(A, "Blast");
    }
    assert!(s.life(B) < 0);
}
#[test]
fn huge_numbers_of_counters() {
    let s = scene().hand(A, "3 Grow; Count").battlefield(A, "Memnite");
    let mut s = s.start(A, PrecombatMain);
    for _ in 0..3 {
        s.cast_at(A, "Grow", "Memnite").resolve();
    }
    s.cast_and_resolve(A, "Count");
    assert_eq!(s.life(A), i32::MAX);
}
// With what it had, and with another boost. [CR 613.4c]
#[test]
fn a_creature_that_grows_without_end() {
    let s = scene().hand(A, "2 Swell").battlefield(A, "Memnite; Forge");
    let mut s = s.start(A, PrecombatMain);
    for _ in 0..2 {
        s.cast_at(A, "Swell", "Memnite").resolve();
        let c = s.game.chars(s.permanent("Memnite"));
        assert_eq!((c.power, c.toughness), (Some(i32::MAX), Some(i32::MAX)));
    }
}
#[test]
fn a_huge_creature_three_times_as_strong() {
    let s = scene().battlefield(A, "Huge; Triple; Forge").start(A, PrecombatMain);
    let c = s.game.chars(s.permanent("Huge"));
    assert_eq!((c.power, c.toughness), (Some(i32::MAX), Some(i32::MAX)));
}
