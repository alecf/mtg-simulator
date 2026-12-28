//! What a few cards that are played a great deal ask for: copies for one turn, one more copy of a
//! spell, abilities that trigger as others do, a turn after a controlled one, mana of the chosen color.

use Step::*;
use mtg_cards::scenario::*;
use mtg_engine::{decision::Reason, event::Event, types::CardType};

const CARDS: &str = r#"[
  (name: "Bear", types: [Creature], power: 2, toughness: 2),
  (name: "Giant", types: [Creature], power: 3, toughness: 3),
  (name: "Bolt", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [AnyTarget])], effects: [Damage(to: Target(0), amount: N(1))])]),
  (name: "Mirror", mana_cost: "{0}", types: [Artifact], abilities: [
    Replace(would: Enter(), does: [First([
      Choose(from: [Type(Creature)], min: N(0), slot: "it"),
      Change([CopyOf(of: Slot("it"), except: [Is([Gain([Keyword(Haste)])])], until: EndOfTurn)])])])]),
  (name: "Double", mana_cost: "{0}", types: [Creature], power: 1, toughness: 1, abilities: [
    Replace(would: Enter(), does: [First([
      Choose(from: [Type(Creature), Other], min: N(0), slot: "it"),
      Change([CopyOf(of: Slot("it"), except: [OtherAbilities])])])]),
    Keyword(Flying)]),
  (name: "Staff", types: [Artifact], abilities: [MoreCopies]),
  (name: "Twice", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [In(Stack)])], effects: [Copy(what: Target(0), count: N(2))])]),
  (name: "Never", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [In(Stack)])], effects: [Copy(what: Target(0), count: N(0))])]),
  (name: "All Others", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [In(Stack)])], effects: [
      Copy(what: Target(0), each: Some(All([Type(Creature), Not(Among(TargetsOf(Target(0))))])))])]),
  (name: "Pinger", types: [Creature], power: 1, toughness: 1, abilities: [
    Activated(cost: [Tap], body: (targets: [(what: [Player])], effects: [
      Damage(to: Target(0), amount: N(1))]))]),
  (name: "Echo", types: [Enchantment], abilities: [
    Triggered(when: TriggersOwn(Attacks(what: [Type(Creature), ControlledBy(You)])),
      body: (effects: [Copy(what: Triggering)]))]),
  (name: "Raider", types: [Creature], power: 0, toughness: 1, abilities: [
    Triggered(when: Attacks(what: [This]), body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Herald", types: [Creature], power: 0, toughness: 1, abilities: [
    Triggered(when: Attacks(what: [Other, Type(Creature)]),
      body: (effects: [GainLife(who: You, amount: N(10))]))]),
  (name: "Leader", types: [Creature], power: 0, toughness: 1, abilities: [
    Triggered(when: AttacksWith(who: You), body: (effects: [GainLife(who: You, amount: N(100))]))]),
  (name: "Promise", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Player])], effects: [ControlNextTurn(who: Target(0), extra: true)])]),
  (name: "Throne", types: [Artifact], abilities: [
    Replace(would: Enter(), does: [First([ChooseWord(from: Any(Color), slot: "color"), Link("color")])]),
    Activated(cost: [Mana("{2}")], body: (effects: [GainLife(who: You, amount: N(1))]), only_mana: "color")]),
  (name: "Carrier", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
    Move(what: All([In(Hand), OwnedBy(You), Type(Artifact)]), to: Battlefield)])]),
  (name: "Rainbow", types: [Enchantment], abilities: [AnyMana(colors_only: true)]),
  (name: "Thief", types: [Creature], power: 1, toughness: 1, abilities: [
    Activated(cost: [Mana("{B}")], body: (effects: [GainLife(who: You, amount: N(5))])),
    Static(what: [This], does: [GainActivated(All([Type(Creature), ControlledBy(Opponents)]))]),
    AnyMana(of: Some(OwnGiven), colors_only: true)]),
  (name: "Dragon", types: [Creature], power: 5, toughness: 5, abilities: [
    Activated(cost: [Mana("{R}")], body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Void", types: [Creature], power: 5, toughness: 5, abilities: [
    Activated(cost: [Mana("{C}")], body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Alone", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature), Where(Not(Exists([In(Battlefield),
      NameOf(Slot("candidate")), Not(Among(Slot("candidate")))])))])], effects: [Destroy(Target(0))])]),
  (name: "Relic", types: [Artifact], abilities: [
    Activated(cost: [], body: (effects: [ForEach(what: Players, slot: "p", do: [
      Note(what: All([Type(Creature)]), slot: "all"), Link("all")])])),
    Activated(cost: [], body: (effects: [Destroy(Linked("all"))]))]),
  (name: "Vortex", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
    ForEach(what: Opponents, slot: "p", do: [FlipCoin(slot: "flip"),
      If(cond: Compare(Stored("flip"), Ge, N(1)),
        then: [Note(what: Each([Slot("won"), Slot("p")]), slot: "won")],
        or_else: [Note(what: Each([Slot("lost"), Slot("p")]), slot: "lost")])]),
    ForEach(what: Slot("won"), slot: "p", do: [Draw(who: You)]),
    Damage(to: Slot("lost"), amount: N(3))])]),
  (name: "Growth", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
    Create(who: Players, token: CopyOf(of: Those(All([Type(Creature)]), [ControlledBy(Slot("them"))])))])]),
]"#;

fn scene() -> Scenario {
    Scenario::new().define(CARDS)
}
fn three() -> Scenario {
    Scenario::of(3).define(CARDS)
}

// It is something else for the rest of the turn, and then what it was. [CR 611.2, 707.4, 514.2]
#[test]
fn a_copy_until_the_turn_ends() {
    let s = scene().battlefield(B, "Bear").hand(A, "Mirror");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Mirror").pass().pass().select(&["Bear"]);
    let id = s
        .game
        .battlefield()
        .iter()
        .copied()
        .find(|o| s.game.object(*o).unwrap().controller == Some(A));
    let id = id.unwrap();
    assert_eq!((s.name(id), s.can_attack()), ("Bear".into(), vec!["Bear".to_string()]));
    s.to_turn(B, Upkeep);
    assert_eq!(s.name(id), "Mirror");
    assert!(!s.game.chars(id).is(CardType::Creature));
}
// It keeps what it has printed, but not what makes it a copy. [CR 707.9a]
#[test]
fn a_copy_with_its_other_abilities() {
    let s = scene().battlefield(A, "Giant").hand(A, "Double");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Double").pass().pass().select(&["Giant"]);
    let giants = s.game.battlefield().iter().filter(|o| s.game.chars(**o).power == Some(3));
    let with: Vec<_> = giants.map(|o| s.game.chars(*o).abilities.len()).collect();
    assert_eq!(with, [0, 1]);
}

// Each Staff adds one for a spell that is copied at all, and new targets can be chosen for that one
// only. [CR 707.10, 614.1a]
#[test]
fn one_more_copy_of_a_spell() {
    for (staffs, copy, life) in
        [("Staff", "Twice", 16), ("2 Staff", "Twice", 15), ("Staff", "Never", 19)]
    {
        let s = scene().battlefield(A, staffs).hand(A, &format!("Bolt; {copy}"));
        let mut s = s.start(A, PrecombatMain);
        s.cast_at(A, "Bolt", "B").cast_at(A, copy, "Bolt").pass().pass();
        while s.decision().reason != Reason::Priority {
            s.expects(A, Reason::NewTargets).select(&["B"]);
        }
        while !s.stack().is_empty() {
            s.resolve();
        }
        assert_eq!(s.life(B), life, "{staffs} {copy}");
    }
}
#[test]
fn new_targets_for_the_additional_copy() {
    let s = three().battlefield(A, "Staff").hand(A, "Bolt; Twice");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Bolt", "B").cast_at(A, "Twice", "Bolt").pass().pass().pass();
    s.expects(A, Reason::NewTargets).select(&["C"]);
    while !s.stack().is_empty() {
        s.resolve();
    }
    assert_eq!((s.life(B), s.life(C)), (17, 19));
}
// The others keep the targets that they were made for. [CR 707.10e]
#[test]
fn an_additional_copy_beside_one_for_each() {
    let s = scene().battlefield(A, "Staff; Bear; Giant; Dragon").hand(A, "Bolt; All Others");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Bolt", "Bear").cast_at(A, "All Others", "Bolt").pass().pass();
    if s.decision().reason == Reason::CopyOrder {
        s.select(&["Giant", "Dragon"]);
    }
    s.expects(A, Reason::NewTargets).select(&["Dragon"]);
    while !s.stack().is_empty() {
        s.resolve();
    }
    assert_eq!(["Bear", "Giant", "Dragon"].map(|name| s.damage(name)), [1, 1, 2]);
}
// An ability isn't a spell. [CR 113.1, 112.1]
#[test]
fn no_additional_copy_of_an_ability() {
    let s = scene().battlefield(A, "Staff; Pinger").hand(A, "Twice");
    let mut s = s.start(A, PrecombatMain);
    s.activate("Pinger").target(&["B"]);
    s.begin_cast(A, "Twice");
    let ability = s.candidates()[0].clone();
    s.target(&[&ability]).pay();
    while !s.stack().is_empty() {
        s.resolve();
    }
    assert_eq!(s.life(B), 17);
}

// Only abilities of the creature that attacked, and because it did: not what another one's attack
// made trigger, but also "whenever you attack". [CR 603.3b, 603.2]
#[test]
fn what_its_own_attack_makes_trigger() {
    let s = scene().battlefield(A, "Echo; Raider; Herald; Leader").start(A, PrecombatMain);
    let mut s = s;
    let all = |s: &mut Play| {
        while s.decision().reason == Reason::TriggerOrder || !s.stack().is_empty() {
            if s.decision().reason == Reason::TriggerOrder {
                let c = s.options()[0];
                s.choose(c);
            } else {
                s.pass();
            }
        }
    };
    s.attack(&["Raider", "Leader"]);
    all(&mut s);
    // 1 and 100 twice, but 10 for each of the two others only once.
    assert_eq!(s.life(A), 20 + 2 + 200 + 20);
}

// They take a turn after the one in which they are controlled, and are free in that one.
// [CR 500.7, 724.1]
#[test]
fn a_turn_after_a_controlled_one() {
    let s = three().hand(A, "Promise");
    let mut s =
        s.library(A, "9 Bear").library(B, "9 Bear").library(C, "9 Bear").start(A, PrecombatMain);
    s.cast_at(A, "Promise", "C").resolve();
    let mut turns = vec![];
    for _ in 0..4 {
        s.to(Upkeep);
        turns.push((s.game.turn().active, s.game.decider(C)));
    }
    assert_eq!(turns, [(B, C), (C, A), (C, C), (A, C)]);
}
// Of two effects only the last one controls the turn, but there is a turn after it for each.
// [CR 724.1a, 500.7]
#[test]
fn a_turn_for_each_of_two_effects() {
    let s = scene().hand(A, "2 Promise").library(A, "9 Bear").library(B, "9 Bear");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Promise", "B").resolve().cast_at(A, "Promise", "B").resolve();
    let mut turns = vec![];
    for _ in 0..4 {
        s.to(Upkeep);
        turns.push((s.game.turn().active, s.game.decider(B)));
    }
    assert_eq!(turns, [(B, A), (B, B), (B, B), (A, B)]);
}

// [CR 602.1b, 107.4, 609.4b]
#[test]
fn only_mana_of_the_chosen_color() {
    for (lands, color, more, can) in [
        ("2 Swamp", "Black", "", true),
        ("Swamp; Forest", "Black", "", false),
        ("2 Forest", "Black", "", false),
        ("2 Forest", "Black", "; Rainbow", true),
    ] {
        let s = scene().battlefield(A, &format!("{lands}{more}")).hand(A, "Carrier; Throne");
        let mut s = s.start(A, PrecombatMain);
        s.cast(A, "Carrier").pass().pass().word(A, color);
        assert_eq!(s.can_activate("Throne"), can, "{lands} {color} {more}");
    }
    // Without a color there is no such mana.
    let s = scene().battlefield(A, "2 Swamp; Throne").start(A, PrecombatMain);
    assert!(!s.can_activate("Throne"));
}
// "Those abilities" are only the ones it got from the others, and colorless isn't a color.
// [CR 609.4b, 105.4]
#[test]
fn any_color_for_the_given_abilities() {
    for (theirs, lands, can) in
        [("Dragon", "Forest", true), ("Void", "Forest", false), ("Bear", "Forest", false)]
    {
        let s = scene().battlefield(A, &format!("Thief; {lands}")).battlefield(B, theirs);
        let s = s.start(A, PrecombatMain);
        assert_eq!(s.can_activate("Thief"), can, "{theirs}");
    }
}

// [CR 201.2a]
#[test]
fn the_only_one_with_its_name() {
    let s = scene().battlefield(A, "2 Bear; Giant").battlefield(B, "Dragon").hand(A, "Alone");
    let mut s = s.start(A, PrecombatMain);
    s.begin_cast(A, "Alone");
    let mut can = s.candidates();
    can.sort();
    assert_eq!(can, ["Dragon", "Giant"]);
}

// What is remembered twice is still one object, and dies once. [CR 607.1, 404.3]
#[test]
fn the_same_object_remembered_by_each() {
    let s = three().battlefield(A, "Relic; Bear; Giant").start(A, PrecombatMain);
    let mut s = s;
    s.activate_nth("Relic", 0).resolve();
    s.activate_nth("Relic", 1).pass().pass().pass();
    s.expects(A, Reason::GraveyardOrder).select(&["Giant", "Bear"]);
    assert_eq!(s.names(A, Zone::Graveyard).len(), 2);
}

// All coins are flipped first. Those who lost theirs are dealt damage at the same time.
// [CR 608.2c, 705.1]
#[test]
fn coins_for_each_opponent() {
    let mut s = Scenario::of(4)
        .define(CARDS)
        .hand(A, "Vortex")
        .library(A, "9 Bear")
        .start(A, PrecombatMain);
    s.coins(&[false, true, false]).cast(A, "Vortex").pass().pass().pass().pass();
    while s.decision().reason != Reason::Priority {
        s.answer(Answer::Choose(0));
    }
    let hit = |b: &&Vec<Event>| b.iter().filter(|e| matches!(e, Event::Damage { .. })).count() == 2;
    assert_eq!(s.batches().filter(hit).count(), 1);
    assert_eq!(s.names(A, Zone::Hand).len(), 1);
}
// [CR 608.2c, 111.2]
#[test]
fn a_copy_of_each_for_its_controller() {
    let s = three().battlefield(A, "Bear; Giant").battlefield(C, "Dragon").hand(A, "Growth");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Growth").resolve();
    let count = [A, B, C].map(|p| s.names(p, Zone::Battlefield).len());
    assert_eq!(count, [4, 0, 2]);
}
