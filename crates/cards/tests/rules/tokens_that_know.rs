//! Tokens that know a card: what is exiled as they are created, and whose abilities they have. And
//! a creature type chosen as a cost.

use Step::*;
use mtg_cards::scenario::*;

const CARDS: &str = r#"[
  (name: "Elder", types: [Creature], subtypes: ["Elf", "Warrior"], power: 1, toughness: 1),
  (name: "Younger", types: [Creature], subtypes: ["Elf", "Warrior"], power: 1, toughness: 1),
  (name: "Raider", types: [Creature], subtypes: ["Goblin", "Warrior"], power: 1, toughness: 1),
  (name: "Beast", types: [Creature], subtypes: ["Beast"], power: 1, toughness: 1),
  (name: "Zap", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [Destroy(Target(0))])]),
  (name: "Again", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [
      Create(token: CopyOf(of: Target(0), except: [Is([Name("Copy")])]))])]),
  // "Exile it. If you do, create a token that's a copy of it, except it has ..."
  (name: "Forge", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [
      Move(what: Target(0), to: Exile, slot: "gone"),
      Create(token: CopyOf(of: Slot("gone"), except: [Is([Gain([
        Triggered(when: Moves(what: [This], from: Battlefield), body: (effects: [
          Move(what: Linked("gone"), to: Graveyard)]))])])]), slot: "made"),
      LinkTo("gone", Slot("made"))])]),
  // "Create a 1/1 token. It gains ..."
  (name: "Bats", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [
      Move(what: Target(0), to: Exile, slot: "gone"),
      Create(token: New(name: "Bat", types: [Creature], power: N(1), toughness: N(1)), slot: "bat"),
      Lasting(what: Slot("bat"), does: [Gain([
        Triggered(when: Moves(what: [This], from: Battlefield), body: (effects: [
          Move(what: Linked("gone"), to: Battlefield)]))])], until: Forever, remembers: ["gone"])])]),
  (name: "Healer", types: [Creature], power: 1, toughness: 1, abilities: [
    Activated(cost: [Mana("{0}")], body: (effects: [GainLife(who: You, amount: N(1))])),
    Triggered(when: Step(step: End, whose: You), body: (effects: [GainLife(who: You, amount: N(5))]))]),
  (name: "Assemble", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [
      Move(what: Target(0), to: Exile, slot: "gone"),
      Create(token: New(name: "Whole", types: [Creature], power: N(8), toughness: N(8),
        triggered_of: Slot("gone")))])]),
  (name: "Kinship", mana_cost: "{0}", types: [Sorcery], abilities: [
    OptionalCost(name: "kin", cost: [
      Behold(what: [Type(Creature)], count: N(2), together: [ShareCreatureType], slot: "two"),
      ChooseSharedType(of: "two", slot: "type")]),
    Spell(effects: [If(cond: Paid("kin"), then: [
      PutCounters(kind: "+1/+1", on: All([Type(Creature), Chosen("type")]))])])]),
]"#;
fn scene() -> Scenario {
    Scenario::new().define(CARDS).library(A, "9 Forest").library(B, "9 Forest")
}
fn power(s: &Play, name: &str) -> Option<i32> {
    s.game.chars(s.permanent(name)).power
}

// A copy of the token has the ability, but nothing was exiled for it. [CR 607.2a, 607.5, 707.2]
#[test]
fn a_token_knows_the_exiled_card() {
    for copied in [false, true] {
        let s = scene().hand(A, "Forge; Again; Zap").battlefield(A, "Elder");
        let mut s = s.start(A, PrecombatMain);
        s.cast_at(A, "Forge", "Elder").resolve();
        assert_eq!(s.names(A, Zone::Battlefield), ["Elder"]);
        if copied {
            s.cast_at(A, "Again", "Elder").resolve();
        }
        s.cast_at(A, "Zap", if copied { "Copy" } else { "Elder" }).resolve();
        while !s.stack().is_empty() {
            s.pass();
        }
        assert_eq!(s.names(A, Zone::Exile).is_empty(), !copied);
        assert_eq!(s.names(A, Zone::Graveyard).contains(&"Elder".into()), !copied);
    }
}
// A copy of this one doesn't even have the ability. [CR 607.2a, 611.2c, 707.2]
#[test]
fn an_ability_it_gains_knows_the_card() {
    for copied in [false, true] {
        let s = scene().hand(A, "Bats; Again; Zap").battlefield(A, "Elder");
        let mut s = s.start(A, PrecombatMain);
        s.cast_at(A, "Bats", "Elder").resolve();
        if copied {
            s.cast_at(A, "Again", "Bat").resolve();
        }
        s.cast_at(A, "Zap", if copied { "Copy" } else { "Bat" }).resolve();
        assert_eq!(s.stack().is_empty(), copied);
        while !s.stack().is_empty() {
            s.pass();
        }
        assert_eq!(s.names(A, Zone::Battlefield), [if copied { "Bat" } else { "Elder" }]);
    }
}
// Only its triggered abilities, and a copy has them too. [CR 111.4, 603.1, 707.2]
#[test]
fn a_token_with_the_abilities_of_a_card() {
    for (again, life) in [(false, 25), (true, 30)] {
        let s = scene().hand(A, "Assemble; Again").battlefield(A, "Healer");
        let mut s = s.start(A, PrecombatMain);
        s.cast_at(A, "Assemble", "Healer").resolve();
        assert!(!s.can_activate("Whole"));
        if again {
            s.cast_at(A, "Again", "Whole").resolve();
        }
        s.to(End);
        if again {
            s.trigger("Whole");
        }
        while !s.stack().is_empty() {
            s.pass();
        }
        assert_eq!(s.life(A), life);
    }
}
// Two that have two types in common: it is up to who casts it. [CR 601.2b, 701.4a]
#[test]
fn a_type_that_two_share() {
    let kin = |with: &str| scene().hand(A, "Kinship").battlefield(A, with).start(A, PrecombatMain);
    // There are no two of the same type.
    let mut s = kin("Elder; Beast");
    s.begin_cast(A, "Kinship");
    assert_ne!(s.decision().reason, Reason::OptionalCosts);

    let mut s = kin("Elder; Raider; Beast");
    s.begin_cast(A, "Kinship");
    s.expects(A, Reason::OptionalCosts).choose(Choice::OptionalCost(0)).pay().resolve();
    assert_eq!(
        [power(&s, "Elder"), power(&s, "Raider"), power(&s, "Beast")],
        [Some(2), Some(2), Some(1)]
    );

    for (word, raider) in [("Elf", 1), ("Warrior", 2)] {
        let mut s = kin("Elder; Younger; Raider");
        s.begin_cast(A, "Kinship");
        s.expects(A, Reason::OptionalCosts).choose(Choice::OptionalCost(0));
        s.expects(A, Reason::PayCost).select(&["Elder"]);
        s.expects(A, Reason::PayCost).select(&["Younger"]);
        s.word(A, word).resolve();
        assert_eq!([power(&s, "Elder"), power(&s, "Raider")], [Some(2), Some(raider)], "{word}");
    }
}
