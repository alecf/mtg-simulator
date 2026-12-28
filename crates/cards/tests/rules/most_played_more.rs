//! More of what single cards that are played a great deal ask for: a chosen kind of counter, what was
//! attached to something, X doubled, modes that may be left out, several players hit at once, abilities
//! that resolve anyway or don't trigger.

use Step::*;
use mtg_cards::scenario::*;
use mtg_engine::{
    decision::{Kind, Reason},
    types::CounterKind,
};

const CARDS: &str = r#"[
  (name: "Bear", types: [Creature], power: 2, toughness: 2),
  (name: "Giant", types: [Creature], power: 3, toughness: 3),
  (name: "Pirate", types: [Creature], subtypes: ["Pirate"], power: 1, toughness: 1),
  (name: "Sword", types: [Artifact], subtypes: ["Equipment"], abilities: [
    Activated(cost: [Mana("{0}")], body: (targets: [(what: [Type(Creature), ControlledBy(You)])],
      effects: [Attach(what: This, to: Target(0))]))]),
  (name: "Doom", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [Destroy(Target(0))])]),
  (name: "Mixed", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [
      PutCounters(kind: "charge", on: Target(0)), PutCounters(kind: "study", count: N(2), on: Target(0))])]),
  (name: "Module", types: [Artifact], abilities: [
    Activated(cost: [], body: (targets: [(what: [OneOf([In(Battlefield), Player])])], effects: [
      ChooseWord(from: CountersOn(Target(0)), slot: "kind"),
      PutCounters(kind: "=kind", on: Target(0))])),
    Activated(cost: [], body: (targets: [(what: [OneOf([In(Battlefield), Player])])], effects: [
      ChooseWord(from: CountersOn(Target(0)), slot: "kind"),
      RemoveCounters(kind: "=kind", count: N(1), from: Target(0))]))]),
  (name: "Surveyor", types: [Enchantment], abilities: [
    Triggered(when: Moves(what: [Type(Land), ControlledBy(Opponents)], to: Battlefield, unplayed: true),
      together: true, body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Isle", types: [Land]),
  (name: "Settle", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [Move(what: All([In(Hand), OwnedBy(You), Type(Land)]), to: Battlefield)])]),
  (name: "Heir", mana_cost: "{0}", types: [Enchantment], abilities: [
    Triggered(when: Moves(what: [Type(Creature)], from: Battlefield, to: Graveyard), body: (effects: [
      GainLife(who: You, amount: Count(Those(AttachedTo(Triggering), [ControlledBy(You)])))]))]),
  (name: "Chooser", types: [Enchantment], abilities: [
    Triggered(when: Step(step: BeginCombat, whose: You), body: (modes: (optional: true, other_players: true,
      min: 2, max: 2, options: [
        (targets: [(what: [Player])], effects: [GainLife(who: Target(0), amount: N(1))]),
        (targets: [(what: [Player])], effects: [LoseLife(who: Target(0), amount: N(1))]),
        (targets: [(what: [Player])], effects: [GainLife(who: Target(0), amount: N(5))])])))]),
  (name: "Bloom", types: [Enchantment], abilities: [
    Triggered(when: Casts(who: You, what: [Type(Creature), HasX]), body: (effects: [DoubleX(Triggering)])),
    Triggered(when: AnyOf([Casts(who: You, what: [Type(Instant)]), Activates(who: You)]),
      only_if: Is(Each([Those(Triggering, [Spell]), TriggeringOther]), [HasX]),
      body: (effects: [Copy(what: Each([Those(Triggering, [Spell]), TriggeringOther]))]))]),
  (name: "Hydra", mana_cost: "{X}", types: [Creature], power: 0, toughness: 0, abilities: [
    Replace(would: Enter(), does: [Counters(kind: "+1/+1", count: X)])]),
  (name: "Blaze", mana_cost: "{X}", types: [Instant], abilities: [
    Spell(targets: [(what: [Player])], effects: [Damage(to: Target(0), amount: X)])]),
  (name: "Pump", types: [Artifact], abilities: [
    Activated(cost: [Mana("{X}")], body: (effects: [GainLife(who: You, amount: X)])),
    Activated(cost: [Mana("{1}")], body: (effects: [GainLife(who: You, amount: N(100))]))]),
  (name: "Memory", mana_cost: "{0}", types: [Instant], abilities: [
    NotesNumber(name: "power", number: Highest(Power, All([Type(Creature), ControlledBy(You)]))),
    Spell(effects: [GainLife(who: You, amount: AsCast("power"))])]),
  (name: "Twice", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [In(Stack)])], effects: [Copy(what: Target(0))])]),
  (name: "Drake", mana_cost: "{0}", types: [Creature], power: 3, toughness: 3, abilities: [
    Triggered(when: Moves(what: [This], to: Battlefield), body: (
      targets: [(what: [Type(Creature), ControlledBy(Opponents)], min: N(0))], effects: [
        ExchangeControl(what: Each([This, Target(0)]), slot: "both"),
        If(cond: Compare(Count(Slot("both")), Eq, N(0)), then: [Sacrifice(who: You, what: [This])])],
      always_resolves: true))]),
  (name: "Shy", types: [Creature], power: 1, toughness: 1, abilities: [Keyword(Hexproof)]),
  (name: "Warded", types: [Creature], power: 1, toughness: 1, abilities: [
    Named(word: Ward, cost: [Mana("{2}")]),
    Triggered(when: Targeted(what: [This]), body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Nowhere", types: [Enchantment], abilities: [
    TargetAsThough(what: [Type(Creature), ControlledBy(Opponents)], lacks: Hexproof, by: Players),
    Cant(what: TriggerWord(word: Ward, of: [Type(Creature), ControlledBy(Opponents)]))]),
  (name: "Tapper", types: [Creature], power: 1, toughness: 1, abilities: [
    Activated(cost: [Tap], body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Payer", types: [Creature], power: 1, toughness: 1, abilities: [
    Activated(cost: [Mana("{1}")], body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Waker", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature), HasActivatedAbility(tap: true)])], effects: [Untap(Target(0))])]),
  (name: "Dawn", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)], min: N(0), max: N(3), divide: N(3), up_to: true)],
      effects: [PutCounters(kind: "+1/+1", count: Divided, on: Target(0))])]),
  (name: "Mimic", types: [Artifact], abilities: [
    Activated(cost: [Mana("{X}{X}"), XIs(Ge, N(1))], body: (targets: [(what: [In(Stack), ActivatedAbility])],
      effects: [Copy(what: Target(0), count: X)], uncopiable: true))]),
  (name: "Veil", mana_cost: "{0}", types: [Instant], abilities: [Spell(effects: [Rules(rules: [
    Cant(what: BeCounteredBy(what: [Spell, ControlledBy(You)], by: [Spell, Color(Blue)]))])])]),
  (name: "Blue No", mana_cost: "{0}", color_indicator: [Blue], types: [Instant], abilities: [
    Spell(targets: [(what: [In(Stack), Spell])], effects: [Counter(Target(0))])]),
  (name: "No", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [In(Stack), Spell])], effects: [Counter(Target(0))])]),
  (name: "Blue Box", color_indicator: [Blue], types: [Artifact], abilities: [
    Activated(cost: [], body: (targets: [(what: [In(Stack), Spell])], effects: [Counter(Target(0))]))]),
  (name: "Captain", types: [Enchantment], abilities: [
    Triggered(when: Damage(source: [Subtype("Pirate"), ControlledBy(You)], to: [Opponent]),
      together: true, to_all: true, body: (effects: [
        GainLife(who: You, amount: Count(TriggeringPlayers)),
        LoseLife(who: TriggeringPlayers, amount: N(10))]))]),
]"#;

fn scene() -> Scenario {
    Scenario::new().define(CARDS)
}
fn three() -> Scenario {
    Scenario::of(3).define(CARDS)
}
fn count(s: &Play, on: &str, kind: &str) -> u32 {
    let all = &s.game.object(s.permanent(on)).unwrap().counters;
    all.get(&CounterKind::new(kind)).copied().unwrap_or(0)
}

// [CR 122.1]
#[test]
fn a_counter_of_the_chosen_kind() {
    let s = scene().battlefield(A, "Bear; Module").hand(A, "Mixed").start(A, PrecombatMain);
    let mut s = s;
    s.cast_at(A, "Mixed", "Bear").resolve();
    s.activate_nth("Module", 0).target(&["Bear"]).pass().pass().choose(Choice::Mode(1));
    assert_eq!((count(&s, "Bear", "study"), count(&s, "Bear", "charge")), (3, 1));
    s.activate_nth("Module", 1).target(&["Bear"]).pass().pass().choose(Choice::Mode(0));
    assert_eq!((count(&s, "Bear", "study"), count(&s, "Bear", "charge")), (3, 0));
    // There is nothing to choose without any. [CR 609.3]
    s.activate_nth("Module", 0).target(&["Module"]).resolve();
    s.expects(A, Reason::Priority);
}
#[test]
fn a_counter_of_a_players() {
    let s = scene().battlefield(A, "Module").counters(B, 2, "poison").start(A, PrecombatMain);
    let mut s = s;
    s.activate_nth("Module", 0).target(&["B"]).pass().pass();
    if s.decision().reason == Reason::ChooseWord {
        s.choose(Choice::Mode(0));
    }
    let poison = &s.game.player(B).counters;
    assert_eq!(poison.get(&CounterKind::new("poison")), Some(&3));
}

// [CR 305.4, 603.2c]
#[test]
fn lands_that_were_not_played() {
    let s = scene().battlefield(A, "Surveyor").hand(B, "3 Isle; Settle").start(B, PrecombatMain);
    let mut s = s;
    s.play_land(B, "Isle").expects(B, Reason::Priority);
    assert_eq!((s.life(A), s.stack().len()), (20, 0));
    s.cast(B, "Settle").resolve().resolve();
    assert_eq!(s.life(A), 21);
}

// The Equipment stays, and an Aura leaves later: both were attached to it. [CR 603.10a, 608.2h]
#[test]
fn what_was_attached_to_it() {
    let s = scene().battlefield(A, "Heir; Bear; Sword; Module").hand(A, "Doom");
    let mut s = s.start(A, PrecombatMain);
    s.activate("Sword").target(&["Bear"]).resolve();
    s.cast_at(A, "Doom", "Bear").resolve().resolve();
    assert_eq!(s.life(A), 21);
}

// Both or neither. [CR 603.3c, 700.2b]
#[test]
fn two_modes_or_none() {
    let mut s = scene().battlefield(A, "Chooser").start(A, PrecombatMain);
    s.to(BeginCombat).expects(A, Reason::Mode);
    s.choose(Choice::Done).expects(A, Reason::Priority);
    assert_eq!(s.stack().len(), 0);
    let mut s = scene().battlefield(A, "Chooser").start(A, PrecombatMain);
    s.to(BeginCombat).choose(Choice::Mode(0));
    assert!(!s.options().contains(&Choice::Done));
    s.choose(Choice::Mode(1)).target(&["A"]);
    if s.decision().reason != Reason::Priority {
        s.target(&["B"]);
    }
    s.resolve();
    assert_eq!((s.life(A), s.life(B)), (21, 19));
}

// The permanent enters with twice as much, and what was paid stays. [CR 107.3m, 701.10a]
#[test]
fn twice_the_x() {
    let s = scene().battlefield(A, "Bloom; 3 Forest").hand(A, "Hydra").start(A, PrecombatMain);
    let mut s = s;
    s.begin_cast(A, "Hydra").x(3).pay().resolve().resolve();
    assert_eq!(s.game.chars(s.permanent("Hydra")).power, Some(6));
}
// A copy has the same X. An ability counts if its cost has {X}, and only then. [CR 707.10, 602.1a]
#[test]
fn copies_of_what_has_an_x() {
    let s =
        scene().battlefield(A, "Bloom; Pump; 5 Forest").hand(A, "Blaze").start(A, PrecombatMain);
    let mut s = s;
    s.begin_cast(A, "Blaze").x(2).target(&["B"]).pay().resolve().resolve().resolve();
    assert_eq!((s.life(B), s.stack().len()), (16, 0));
    s.activate_nth("Pump", 0).x(2).pay().resolve().resolve().resolve();
    assert_eq!((s.life(A), s.stack().len()), (24, 0));
    s.activate_nth("Pump", 1).pay();
    assert_eq!(s.stack().len(), 1);
}

// As it was then, whatever is there now. A copy wasn't cast. [CR 601.2i, 707.10]
#[test]
fn a_number_noted_as_it_was_cast() {
    let s = scene().battlefield(A, "Giant; Bear").hand(A, "Memory; Doom").start(A, PrecombatMain);
    let mut s = s;
    s.cast(A, "Memory").cast_at(A, "Doom", "Giant").resolve().resolve();
    assert_eq!(s.life(A), 23);
    let s = scene().battlefield(A, "Giant").hand(A, "Memory; Twice").start(A, PrecombatMain);
    let mut s = s;
    s.cast(A, "Memory").cast_at(A, "Twice", "Memory").resolve().resolve();
    assert_eq!(s.life(A), 20);
    s.resolve();
    assert_eq!(s.life(A), 23);
}

// [CR 608.2b, 701.12b]
#[test]
fn it_resolves_without_its_target() {
    let whose = |s: &Play, name: &str| s.game.object(s.permanent(name)).unwrap().controller;
    let start = || {
        let s = scene().battlefield(B, "Bear").hand(A, "Drake").hand(B, "Doom");
        let mut s = s.start(A, PrecombatMain);
        s.cast(A, "Drake").resolve();
        s
    };
    let mut s = start();
    s.target(&["Bear"]).resolve();
    assert_eq!((whose(&s, "Drake"), whose(&s, "Bear")), (Some(B), Some(A)));
    let mut s = start();
    s.target(&["Bear"]).pass().cast_at(B, "Doom", "Bear").resolve().resolve();
    assert_eq!(s.names(A, Zone::Graveyard), ["Drake"]);
    let mut s = start();
    s.target(&[]).resolve();
    assert_eq!(s.names(A, Zone::Graveyard), ["Drake"]);
}

// For everybody, not only for whoever has it. Only the ward ability doesn't trigger.
// [CR 609.4, 702.11e, 603.2f]
#[test]
fn nothing_protects_them() {
    for with in [false, true] {
        let s = three().battlefield(A, if with { "Nowhere" } else { "Isle" });
        let s = s.battlefield(B, "Shy; Warded; Bear").hand(C, "Doom").start(C, PrecombatMain);
        let mut s = s;
        s.begin_cast(C, "Doom");
        assert_eq!(s.candidates().contains(&"Shy".to_string()), with);
        s.target(&["Warded"]).pay();
        if s.decision().reason == Reason::TriggerOrder {
            let first = s.options()[0];
            s.choose(first);
        }
        assert_eq!(s.stack().len(), if with { 2 } else { 3 });
    }
}

// [CR 107.5, 602.1a]
#[test]
fn with_a_tap_symbol_in_its_cost() {
    let s = scene().battlefield(A, "Tapper; Payer; Bear").hand(A, "Waker").start(A, PrecombatMain);
    let mut s = s;
    s.begin_cast(A, "Waker");
    assert_eq!(s.candidates(), ["Tapper"]);
}

// How many is announced, one for each target at least. [CR 601.2d]
#[test]
fn up_to_that_many_among_them() {
    let s = scene().battlefield(A, "Bear; Giant").hand(A, "Dawn").start(A, PrecombatMain);
    let mut s = s;
    s.begin_cast(A, "Dawn").target(&["Bear", "Giant"]);
    assert_eq!(s.decision().kind, Kind::Number { min: 2, max: 3 });
    s.answer(Answer::Number(3)).divide(&[("Bear", 2), ("Giant", 1)]).pay().resolve();
    assert_eq!((count(&s, "Bear", "+1/+1"), count(&s, "Giant", "+1/+1")), (2, 1));
    let s = scene().battlefield(A, "Bear; Giant").hand(A, "Dawn").start(A, PrecombatMain);
    let mut s = s;
    s.begin_cast(A, "Dawn").target(&["Bear"]).answer(Answer::Number(1));
    if matches!(s.decision().kind, Kind::Divide { .. }) {
        s.divide(&[("Bear", 1)]);
    }
    s.pay().resolve();
    assert_eq!(count(&s, "Bear", "+1/+1"), 1);
}

// [CR 101.2, 707.10]
#[test]
fn an_ability_that_is_not_copied() {
    let s =
        scene().battlefield(A, "Mimic; Tapper; 4 Forest").hand(A, "Twice").start(A, PrecombatMain);
    let mut s = s;
    s.activate("Tapper").activate("Mimic");
    s.x(2);
    let ability = s.candidates()[0].clone();
    s.target(&[&ability]).pay();
    assert_eq!(s.stack().len(), 2);
    s.begin_cast(A, "Twice").target(&["Mimic ability"]).pay().resolve();
    assert_eq!(s.stack().len(), 2);
    s.resolve().resolve().resolve().resolve();
    assert_eq!((s.life(A), s.stack().len()), (23, 0));
}

// By blue spells, neither by others nor by abilities of something blue. [CR 101.2, 112.1]
#[test]
fn not_countered_by_blue_spells() {
    for (what, there) in [("Blue No", true), ("No", false)] {
        let s = scene().hand(A, "Veil; Drake").hand(B, what).start(A, PrecombatMain);
        let mut s = s;
        s.cast(A, "Veil").resolve().cast(A, "Drake").pass().cast_at(B, what, "Drake").resolve();
        assert_eq!(!s.stack().is_empty(), there, "{what}");
    }
    let s = scene().hand(A, "Veil; Drake").battlefield(B, "Blue Box").start(A, PrecombatMain);
    let mut s = s;
    s.cast(A, "Veil").resolve().cast(A, "Drake").pass();
    s.activate("Blue Box").target(&["Drake"]).resolve();
    assert!(s.stack().is_empty());
}

// One ability for all of them, and it is about each. [CR 603.2c]
#[test]
fn all_players_hit_at_once() {
    let s = three().battlefield(A, "Captain; 3 Pirate").start(A, DeclareAttackers);
    let mut s = s;
    let pirates: Vec<_> =
        s.game.battlefield().iter().copied().filter(|o| s.name(*o) == "Pirate").collect();
    assert_eq!(pirates.len(), 3);
    s.attack_at(&[("Pirate", "B"), ("Pirate#2", "B"), ("Pirate#3", "C")]);
    s.to(CombatDamage);
    assert_eq!(s.stack().len(), 1);
    s.resolve();
    assert_eq!((s.life(A), s.life(B), s.life(C)), (22, 8, 9));
}
