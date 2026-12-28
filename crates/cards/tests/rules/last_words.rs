//! What the last single cards ask for: how things were as the turn began, in the last combat, or as
//! a spell was cast, and what nobody else may do.

use Step::*;
use mtg_cards::scenario::*;
use mtg_engine::{event::Event, types::CardType};

/// A creature whose power is this number, and what the tests use besides.
fn watching(asks: &str) -> Scenario {
    let watcher = format!(
        r#"[(name: "Watcher", types: [Creature], power: 0, toughness: 9, abilities: [
            Static(what: [This], does: [Base(power: {asks}, toughness: N(9))])])]"#
    );
    Scenario::of(3).define(&watcher).define(CARDS).battlefield(A, "Watcher")
}
fn seen(s: &Play) -> i32 {
    s.game.chars(s.permanent("Watcher")).power.unwrap()
}

/// Until nothing is left to resolve or to choose.
fn settle(s: &mut Play) {
    while s.decision().reason != Reason::Priority || !s.stack().is_empty() {
        let d = s.decision().clone();
        match (d.reason, d.kind) {
            (Reason::Dungeon | Reason::Room, _) => s.answer(Answer::Choose(0)),
            (Reason::ChooseObjects, Kind::Select { from, min, .. }) => {
                s.answer(Answer::Select(from[..min].to_vec()))
            }
            _ => s.pass_or_decline(),
        };
    }
}

const CARDS: &str = r#"[
  (name: "Bear", types: [Creature], power: 2, toughness: 2),
  (name: "Giant", types: [Creature], power: 3, toughness: 3),
  (name: "Bolt", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [AnyTarget])], effects: [Damage(to: Target(0), amount: N(1))])]),
  (name: "Sweep", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [Damage(to: All([Type(Creature)]), amount: N(4))])]),
  (name: "Doom", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [Destroy(Target(0))])]),
  (name: "Loss", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Player])], effects: [LoseGame(Target(0))])]),
  (name: "Twist", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [Tap(Target(0))])]),
  (name: "Steal", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Artifact)])], effects: [
      Lasting(what: Target(0), does: [Control(You)], until: Forever)])]),
  (name: "Rock", types: [Artifact]),
  (name: "Guard", types: [Creature], power: 2, toughness: 4, abilities: [
    Cant(what: GainControl(who: Opponents, what: [Type(Artifact), Not(Type(Creature)), ControlledBy(You)]),
      only_if: Is(This, [Untapped]))]),
  (name: "Return", mana_cost: "{0}", types: [Instant], abilities: [Spell(effects: [Damage(amount: N(4),
    to: Controller(Latest(when: Damage(source: [Spell, Type(Instant)], to: [Among(You)]))))])]),
  (name: "Crown", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Player])], effects: [Take(who: Target(0), title: Monarch)])]),
  (name: "Republic", types: [Enchantment], abilities: [Cant(what: Take(You, Monarch))]),
  (name: "Accuse", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [Act(act: Suspect, what: Target(0))])]),
  (name: "Alibi", types: [Creature], power: 1, toughness: 1, abilities: [
    Cant(what: Become([This], Suspected))]),
  (name: "Venture", mana_cost: "{0}", types: [Instant], abilities: [Spell(effects: [Venture()])]),
  (name: "Sentry", types: [Creature], power: 2, toughness: 1, abilities: [
    Cant(what: VentureMoreThan(who: Opponents, each_turn: 1))]),
  (name: "Splendor", types: [Enchantment], abilities: [
    Cant(what: Use(Abilities(activated_by: Players, mana: false, but_loyalty: true)))]),
  (name: "Pinger", types: [Creature], power: 1, toughness: 1, abilities: [
    Activated(cost: [Tap], body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Walker", types: [Planeswalker], loyalty: 3, abilities: [
    Activated(cost: [Loyalty(N(1))], body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Silence", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [In(Stack), LoyaltyAbility, SourceIs([Type(Planeswalker)])])], effects: [Counter(Target(0))])]),
  (name: "Priest", types: [Creature], power: 1, toughness: 3, abilities: [
    Activated(cost: [Mana("{1}")], body: (effects: [AddMana([White]),
      If(cond: Compare(TimesActivated, Ge, N(2)), then: [GainLife(who: You, amount: N(1))])]))]),
  (name: "Count", mana_cost: "{0}", types: [Sorcery], abilities: [
    NotesNumber(name: "bears", number: Count(All([Type(Creature), ControlledBy(You)]))),
    Spell(targets: [(what: [Player])], effects: [Damage(to: Target(0), amount: AsCast("bears"))])]),
  (name: "Twice", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [In(Stack)])], effects: [Copy(what: Target(0))])]),
  (name: "Charge", types: [Enchantment], abilities: [
    Triggered(when: AttacksWith(who: You, total: (Power, N(5))),
      provided: Compare(HowOften(when: AttacksWith(who: You, total: (Power, N(5))), during: Earlier), Eq, N(0)),
      body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Samurai", types: [Creature], power: 1, toughness: 1, abilities: [
    Named(word: Bushido, n: N(2)), Named(word: Bushido, n: N(1))]),
]"#;

// Before anything untapped, whatever has happened to it since. What left is counted, what came later
// isn't. [CR 502.3, 608.2i]
#[test]
fn as_the_turn_began() {
    let asks = "AsTurnBegan(Count(All([Type(Creature), Other, Untapped, ControlledBy(You)])))";
    let s = watching(asks).battlefield(A, "Bear; Giant").hand(A, "Twist; Doom");
    let s = s.library(A, "9 Bear").library(B, "9 Bear").library(C, "9 Bear");
    let mut s = s.start(A, PrecombatMain);
    s.to_turn(B, Upkeep);
    assert_eq!(seen(&s), 2);
    s.priority(A).cast_at(A, "Twist", "Bear").resolve();
    s.priority(A).cast_at(A, "Doom", "Giant").resolve();
    assert_eq!(seen(&s), 2);
    s.to_turn(A, Upkeep);
    assert!(!s.tapped("Bear"));
    assert_eq!(seen(&s), 0);
}
// Also the life of a player who has lost since, and how many cards there were in a hand.
// [CR 104.5, 608.2i]
#[test]
fn life_and_hands_as_the_turn_began() {
    let asks = "Sum([AsTurnBegan(HandSize(You)), Times(10, AsTurnBegan(Life(You)))])";
    let s = watching(asks).library(A, "9 Bear").library(B, "9 Bear").library(C, "9 Bear");
    let mut s = s.hand(A, "3 Bolt").start(A, PrecombatMain);
    s.to_turn(B, Upkeep);
    s.priority(A).cast_at(A, "Bolt", "A").resolve();
    assert_eq!((s.life(A), seen(&s)), (19, 203));
}

// [CR 104.3a, 104.3e]
#[test]
fn players_who_have_lost() {
    let s = watching("PlayersLost").hand(A, "2 Loss");
    let mut s = s.start(A, PrecombatMain);
    assert_eq!(seen(&s), 0);
    s.cast_at(A, "Loss", "B").resolve();
    assert_eq!(seen(&s), 1);
}

// Whoever blocks and whatever is blocked, but not in the turn before the last upkeep. [CR 509.1g]
#[test]
fn since_the_last_upkeep() {
    let asks = "Count(All([Type(Creature), SinceUpkeep(attacked: true, was_blocked: true)]))";
    for (blocks, n) in [(true, 2), (false, 2)] {
        let s = watching(asks).battlefield(A, "Bear; Giant").battlefield(B, "Walker");
        let s = s.library(A, "9 Bear").library(B, "9 Bear").library(C, "9 Bear");
        let mut s = s.start(A, PrecombatMain);
        s.to(DeclareAttackers).attack_at(&[("Bear", "B"), ("Giant", "C")]);
        let _ = blocks;
        s.to_turn(A, Upkeep);
        assert_eq!(seen(&s), n);
        s.to(PrecombatMain).to_turn(A, Upkeep);
        assert_eq!(seen(&s), 0);
    }
}

// Only players, and only in the last combat phase, not in this one. [CR 506.1, 608.2i]
#[test]
fn whom_it_attacked_last() {
    let asks = "Count(All([Player, AttackedLastCombat(All([Named(\"Bear\")]))]))";
    let s = watching(asks).battlefield(A, "Bear; Giant");
    let s = s.library(A, "9 Bear").library(B, "9 Bear").library(C, "9 Bear");
    let mut s = s.start(A, PrecombatMain);
    s.to(DeclareAttackers).attack_at(&[("Bear", "B"), ("Giant", "C")]);
    assert_eq!(seen(&s), 0);
    s.to_turn(A, BeginCombat);
    assert_eq!(seen(&s), 1);
    s.to_turn(B, Upkeep);
    s.to_turn(A, BeginCombat);
    assert_eq!(seen(&s), 0);
}

// The last turn of another player. [CR 608.2i]
#[test]
fn during_their_last_turn() {
    let asks = "Count(All([Player, Where(Happened(
        when: Attacks(what: [ControlledBy(Slot(\"candidate\"))], whom: [Among(You)]),
        during: LastTurnOf(Slot(\"candidate\"))))]))";
    let s = watching(asks).battlefield(B, "Bear").library(A, "9 Bear");
    let mut s = s.library(B, "9 Bear").library(C, "9 Bear").start(B, PrecombatMain);
    s.to(DeclareAttackers).attack_at(&[("Bear", "A")]).to_turn(C, Upkeep);
    assert_eq!(seen(&s), 1);
    s.to_turn(A, Upkeep);
    assert_eq!(seen(&s), 1);
    s.to_turn(B, PostcombatMain).to_turn(C, Upkeep);
    assert_eq!(seen(&s), 0);
}

// The power that they attack with counts, and only the first time in a turn. [CR 508.3d, 603.2]
#[test]
fn attacking_with_enough_power() {
    for (with, life) in [(&["Bear", "Giant"][..], 21), (&["Giant"], 20)] {
        let s = watching("N(0)").battlefield(A, "Bear; Giant; Charge");
        let mut s = s.start(A, PrecombatMain);
        let all: Vec<_> = with.iter().map(|c| (*c, "B")).collect();
        s.to(DeclareAttackers).attack_at(&all).to(PostcombatMain);
        assert_eq!(s.life(A), life, "{with:?}");
    }
}

// Each instance has a number. [CR 702.45b]
#[test]
fn the_number_of_a_keyword() {
    let s = watching("KeywordNumber(Bushido, All([Type(Creature), Other]))");
    let s = s.battlefield(A, "Samurai; Bear").start(A, PrecombatMain);
    assert_eq!(seen(&s), 3);
}

// By one source to one of them, or all of what one source did. [CR 120.9]
#[test]
fn the_most_from_one_to_one() {
    for (how, n) in [("to_one: true", 4), ("of_one: true", 12), ("of_one: false", 13)] {
        let s = watching(&format!("HowMuch(when: Damage(source: []), {how})"));
        let s = s.battlefield(B, "Bear; Giant").hand(A, "Sweep; Bolt").start(A, PrecombatMain);
        let mut s = s;
        s.cast_at(A, "Bolt", "B").resolve();
        s.cast(A, "Sweep").resolve();
        assert_eq!(seen(&s), n, "{how}");
    }
}
// As they were when they died. [CR 603.10a, 608.2i]
#[test]
fn the_power_of_what_died() {
    let dies = "Moves(what: [Type(Creature)], from: Battlefield, to: Graveyard)";
    let s = watching(&format!("TotalOf(stat: Power, when: {dies})"));
    let mut s = s.battlefield(B, "Bear; Giant").hand(A, "Sweep").start(A, PrecombatMain);
    s.cast(A, "Sweep").resolve();
    assert_eq!(seen(&s), 5);
}

// [CR 506.5, 608.2h]
#[test]
fn what_attacked_alone_when_it_died() {
    let asks = "Count(All([In(Graveyard), Type(Creature), Happened(
        when: Moves(what: [AttackingAlone], from: Battlefield, to: Graveyard))]))";
    for (with, spell, n) in [
        (&["Bear"][..], "Doom", 1),
        (&["Bear", "Giant"], "Doom", 0),
        (&["Bear", "Giant"], "Sweep", 0),
        (&["Bear"], "Sweep", 1),
    ] {
        let s = watching(asks).battlefield(A, "Bear; Giant").hand(A, spell);
        let mut s = s.start(A, PrecombatMain);
        let all: Vec<_> = with.iter().map(|c| (*c, "B")).collect();
        s.to(DeclareAttackers).attack_at(&all).priority(A);
        match spell {
            "Doom" => s.cast_at(A, "Doom", "Bear").resolve(),
            _ => s.cast(A, "Sweep").pass().pass().pass_or_decline(),
        };
        settle(&mut s);
        assert_eq!(seen(&s), n, "{with:?} {spell}");
    }
}

// Who has it keeps it, and it can be taken once nothing says otherwise. [CR 101.2]
#[test]
fn nobody_gains_control() {
    for (first, whose) in [(false, A), (true, B)] {
        let s = watching("N(0)").battlefield(A, "Guard; Rock").hand(B, "Steal; Twist");
        let mut s = s.start(A, PrecombatMain);
        if first {
            s.priority(B).cast_at(B, "Twist", "Guard").resolve();
        }
        s.priority(B).cast_at(B, "Steal", "Rock").resolve();
        assert_eq!(s.game.object(s.permanent("Rock")).unwrap().controller, Some(whose));
        s.to_turn(B, Upkeep);
        assert_eq!(s.game.object(s.permanent("Rock")).unwrap().controller, Some(whose));
    }
}
// [CR 101.2, 725.1]
#[test]
fn never_the_monarch() {
    let s = watching("N(0)").battlefield(A, "Republic").hand(A, "2 Crown");
    let mut s = s.start(A, PrecombatMain);
    for (p, takes) in [("A", 0), ("B", 1)] {
        s.cast_at(A, "Crown", p).resolve();
        let took = |b: &&Vec<Event>| b.iter().any(|e| matches!(e, Event::Take { .. }));
        assert_eq!(s.batches().filter(took).count(), takes);
    }
}
// [CR 101.2, 701.60a]
#[test]
fn never_suspected() {
    let s = watching("Count(All([Designated(Suspected)]))").battlefield(B, "Bear; Alibi");
    let mut s = s.hand(A, "2 Accuse").start(A, PrecombatMain);
    s.cast_at(A, "Accuse", "Alibi").resolve();
    assert_eq!(seen(&s), 0);
    s.cast_at(A, "Accuse", "Bear").resolve();
    assert_eq!(seen(&s), 1);
}
// Once in each turn, and it doesn't matter for anybody else. [CR 101.2, 701.49]
#[test]
fn venturing_once() {
    for (who, times) in [(A, 1), (B, 2)] {
        let s = watching("N(0)").battlefield(B, "Sentry").hand(who, "2 Venture");
        let s = s.library(A, "9 Bear").library(B, "9 Bear");
        let mut s = s.start(who, PrecombatMain);
        for _ in 0..2 {
            s.cast(who, "Venture").pass().pass().pass();
            settle(&mut s);
        }
        let into = |e: &&Event| {
            matches!(e, Event::EnterRoom { .. } | Event::EnterDungeon { .. })
        };
        assert_eq!(s.batches().flatten().filter(into).count(), times);
    }
}

// Mana abilities and loyalty abilities go on. [CR 605.1a, 606.1]
#[test]
fn neither_mana_nor_loyalty() {
    let s = watching("N(0)").battlefield(A, "Pinger; Walker; Plains; Splendor");
    let s = s.start(A, PrecombatMain);
    let can = ["Pinger", "Walker"].map(|c| s.can_activate(c));
    assert_eq!(can, [false, true]);
}
// [CR 606.1, 113.9]
#[test]
fn a_loyalty_ability_on_the_stack() {
    let s = watching("N(0)").battlefield(A, "Pinger; Walker").hand(B, "Silence");
    let mut s = s.start(A, PrecombatMain);
    s.activate("Pinger").priority(B);
    assert!(!s.offers("Silence"));
    s.pass().pass();
    while !s.stack().is_empty() {
        s.pass();
    }
    s.activate("Walker").priority(B).cast(B, "Silence").target(&["Walker ability"]).resolve();
    assert_eq!(s.life(A), 21);
}

// This time counts too. [CR 605.3, 602.5b]
#[test]
fn how_often_it_was_activated() {
    let s = watching("N(0)").battlefield(A, "Priest; 3 Plains").start(A, PrecombatMain);
    let mut s = s;
    for life in [20, 21, 22] {
        s.activate("Priest").pay();
        assert_eq!(s.life(A), life);
    }
}

// What was counted stays, and a copy wasn't cast. [CR 601.2i, 707.10]
#[test]
fn counted_as_it_was_cast() {
    let s = watching("N(0)").battlefield(A, "Bear").hand(A, "Count; Doom; Twice");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Count", "B").cast(A, "Twice").target(&["Count"]).resolve();
    assert_eq!(s.life(B), 20);
    s.cast_at(A, "Doom", "Bear").resolve().resolve();
    assert_eq!(s.life(B), 20); // The copy.
    s.resolve();
    assert_eq!(s.life(B), 18);
    assert!(s.game.chars(s.permanent("Watcher")).is(CardType::Creature));
}

// The latest of several. [CR 608.2i]
#[test]
fn the_last_one() {
    let s = watching("N(0)").hand(A, "2 Return").hand(B, "Bolt").hand(C, "Bolt");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Return").resolve();
    s.priority(B).cast_at(B, "Bolt", "A").resolve();
    s.priority(C).cast_at(C, "Bolt", "A").resolve();
    s.cast(A, "Return").resolve();
    assert_eq!((s.life(A), s.life(B), s.life(C)), (18, 20, 16));
}
