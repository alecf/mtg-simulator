//! Loops that nobody can get out of, with everything that is different each time though the state is
//! the same: new objects, timestamps, abilities, and what is noted. [CR 104.4b, 733.4]

use Step::*;
use mtg_cards::scenario::*;
use mtg_engine::decision::Next;

const CARDS: &str = r#"[
  (name: "Aether Flash", types: [Enchantment], abilities: [
    Triggered(when: Moves(what: [Type(Creature)], to: Battlefield), body: (effects: [Damage(to: Triggering, amount: N(2))]))]),
  (name: "Cathars' Crusade", types: [Enchantment], abilities: [
    Triggered(when: Moves(what: [Type(Creature), ControlledBy(You)], to: Battlefield),
      body: (effects: [PutCounters(kind: "+1/+1", on: All([Type(Creature), ControlledBy(You)]))]))]),
  (name: "Safehold Elite", mana_cost: "{1}{G/W}", types: [Creature], subtypes: ["Elf", "Scout"], power: 2, toughness: 2,
    abilities: [Keyword(Persist)]),
  (name: "Animate Dead", mana_cost: "{1}{B}", types: [Enchantment], subtypes: ["Aura"], abilities: [Enchant([Type(Creature), In(Graveyard)]), Triggered(when: Moves(what: [This], to: Battlefield), body: (effects: [If(cond: Exists([This]), then: [Move(what: Host(This), to: Battlefield, under: You, slot: "it"), Link("it"), Lasting(what: This, does: [Lose([Enchant]), Gain([Enchant([Type(Creature), Among(Linked("it"))])])], until: Forever), Attach(what: This, to: Slot("it"))])])), Triggered(when: Moves(what: [This], from: Battlefield), body: (effects: [Sacrifice(who: Controller(Linked("it")), what: [Among(Linked("it"))])])), Static(what: [Among(Host(This))], does: [Boost(power: N(-1))])]),
  (name: "Worldgorger Dragon", mana_cost: "{3}{R}{R}{R}", types: [Creature], subtypes: ["Nightmare", "Dragon"], power: 7, toughness: 7, abilities: [Keyword(Flying), Keyword(Trample), Triggered(when: Moves(what: [This], to: Battlefield), body: (effects: [Move(what: All([Other, ControlledBy(You)]), to: Exile, slot: "exiled"), Link("exiled")])), Triggered(when: Moves(what: [This], from: Battlefield), body: (effects: [Move(what: All([In(Exile), Among(Linked("exiled"))]), to: Battlefield, under: Owner)]))]),
  // One comes back whenever another leaves, and always as something new.
  (name: "Wing Ring", mana_cost: "{0}", types: [Enchantment], abilities: [
    Triggered(when: Moves(what: [This], to: Battlefield), body: (
      targets: [(what: [Named("Wing Ring"), Other])],
      effects: [Move(what: Target(0), to: Exile, slot: "it"), Link("it")])),
    Triggered(when: Moves(what: [This], from: Battlefield), body: (
      effects: [Move(what: All([In(Exile), Among(Linked("it"))]), to: Battlefield, under: Owner)])),
    Static(what: [Type(Creature)], does: [Gain([Keyword(Flying), Triggered(when: Moves(what: [This], from: Battlefield, to: Graveyard), body: (effects: [Draw(who: You)]))])])]),
  // In each round something else happens to what stays.
  (name: "Stamp", types: [Enchantment], abilities: [
    Triggered(when: Moves(what: [Named("Wing Ring")], to: Battlefield), body: (effects: [
      RemoveCounters(from: This, kind: "charge", count: N(1)), PutCounters(on: This, kind: "charge")]))]),
  (name: "Note", types: [Enchantment], abilities: [
    Triggered(when: Moves(what: [Named("Wing Ring")], to: Battlefield), body: (effects: [
      Note(what: Triggering, slot: "last"), Link("last")]))]),
  (name: "Until Later", types: [Enchantment], abilities: [
    Triggered(when: Moves(what: [Named("Wing Ring")], to: Battlefield), body: (effects: [
      Lasting(what: All([Type(Creature)]), does: [Gain([Keyword(Haste)])])]))]),
  (name: "Pinger", types: [Artifact], abilities: [
    Triggered(when: Moves(what: [Named("Wing Ring")], to: Battlefield), body: (effects: [
      GainLife(who: Players, amount: N(1)), Damage(to: Players, amount: N(1))]))]),
  (name: "Slow", types: [Enchantment], abilities: [
    Triggered(when: Moves(what: [Named("Wing Ring")], to: Battlefield), body: (effects: [
      GainLife(who: You, amount: N(1))])),
    Triggered(when: Moves(what: [Named("Wing Ring")], to: Battlefield), only_if: Compare(Life(You), Ge, N(100)),
      body: (effects: [WinGame(You)]))]),
  (name: "Quiet", types: [Enchantment], abilities: [Replace(would: Draw(who: Players), does: [Do([])])]),
]"#;

/// Everybody passes, and makes the first choice there is, or the last candidate as a target, until
/// nothing is left to resolve. How many times.
fn go_on(s: &mut Play, most: usize) -> usize {
    for n in 0..most {
        if s.result().is_some() || s.stack().is_empty() && s.decision().reason == Reason::Priority {
            return n;
        }
        let d = s.decision().clone();
        if d.reason == Reason::Priority {
            s.pass();
        } else if d.reason == Reason::Targets {
            let last = s.candidates().pop().unwrap();
            s.target(&[&last]);
        } else {
            let mut picks = vec![];
            while let Next::Pick(_) = d.next(&picks) {
                picks.push(0);
            }
            let Next::Done(a) = d.next(&picks) else { unreachable!() };
            s.answer(a);
        }
    }
    most
}
/// Two rings, one of which has exiled the other, and a third.
fn rings(more: &str) -> Play {
    let s = Scenario::with(|c| c.auto_forced = true).define(CARDS);
    let s = s.hand(A, "3 Wing Ring").library(A, "9 Forest").library(B, "9 Forest");
    let mut s = s.battlefield(A, more).start(A, PrecombatMain);
    for _ in 0..3 {
        s.cast(A, "Wing Ring");
        go_on(&mut s, 700);
    }
    s
}

#[test]
fn whatever_is_new_in_each_round() {
    let all = ["", "Memnite", "Stamp", "Note", "Memnite; Until Later", "Pinger", "Memnite; Stamp; Note"];
    let ends = all.map(|more| (more, rings(more).result().cloned()));
    assert_eq!(ends, all.map(|more| (more, Some(GameResult::Draw))));
}
// It ends some day, so the states aren't the same.
#[test]
fn a_loop_that_wins() {
    assert_eq!(rings("Slow").result(), Some(&GameResult::Win(A)));
}

// The creature gets -1/-1 and +1/+1, dies of 2 damage, and persists. [CR 702.79a, 704.5q]
#[test]
fn a_creature_that_persists_for_ever() {
    let s = Scenario::with(|c| c.auto_forced = true).define(CARDS).library(A, "9 Forest");
    let s = s.battlefield(A, "Aether Flash; Mountain").battlefield(B, "Cathars' Crusade; Safehold Elite");
    let mut s = s.library(B, "9 Forest").hand(A, "Shock").start(A, PrecombatMain);
    s.cast_at(A, "Shock", "Safehold Elite");
    go_on(&mut s, 700);
    assert_eq!(s.result(), Some(&GameResult::Draw));
}

// Nobody can draw or do anything else. [CR 104.4b]
#[test]
fn turns_without_end() {
    let s = Scenario::with(|c| c.auto_forced = true).define(CARDS).battlefield(A, "Quiet");
    let mut s = s.start(A, PrecombatMain);
    for _ in 0..200 {
        if s.result().is_some() {
            break;
        }
        s.pass_or_decline();
    }
    assert_eq!(s.result(), Some(&GameResult::Draw), "turn {}", s.game.turn().number);
}

// The dragon exiles Animate Dead, so it leaves, and what returns brings it back. With a lord, whose
// effect on the others is a new one each time. [CR 104.4b, 607.2a]
#[test]
fn worldgorger_dragon_and_animate_dead() {
    for more in ["2 Swamp", "2 Swamp; Glorious Anthem", "2 Swamp; Sol Ring; Forest"] {
        let s = Scenario::with(|c| c.auto_forced = true).define(CARDS);
        let s = s.graveyard(A, "Worldgorger Dragon").hand(A, "Animate Dead");
        let s = s.library(A, "9 Forest").library(B, "9 Forest");
        let mut s = s.battlefield(A, more).start(A, PrecombatMain);
        s.cast(A, "Animate Dead");
        go_on(&mut s, 2000);
        assert_eq!(s.result(), Some(&GameResult::Draw), "{more}");
    }
}
