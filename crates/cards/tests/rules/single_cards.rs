//! Mechanisms that hardly more than one card has.

use Step::*;
use mtg_cards::scenario::*;

const CARDS: &str = r#"[
  // Draws: the first other than that of the draw step, and those that cycling causes.
  (name: "Stretch", types: [Enchantment], abilities: [
    Replace(would: Draw(who: You, first_other: true), does: [Do([Draw(who: You, count: N(4))])])]),
  (name: "Double", types: [Enchantment], abilities: [
    Replace(would: Draw(who: You, first_other: true), does: [Do([Draw(who: You, count: N(2))])])]),
  (name: "One", mana_cost: "{0}", types: [Instant], abilities: [Spell(effects: [Draw(who: You)])]),
  (name: "Cyclist", mana_cost: "{9}", types: [Creature], power: 1, toughness: 1, abilities: [
    Named(word: Cycling, cost: [Mana("{0}")]),
    Triggered(when: Does(act: Cycle, who: You, what: [This]), body: (effects: [Draw(who: You)]))]),
  (name: "Desert", types: [Land], abilities: [Named(word: Cycling, cost: [Mana("{0}")])]),
  (name: "Winds", types: [Enchantment], abilities: [
    Replace(would: Draw(who: You, cycled: Some([Not(Type(Land))])), does: [Do([
      GainLife(who: You, amount: ManaValue(Triggering))])])]),
  // A cost that is paid several times, each time with things that go together.
  (name: "Grunt", types: [Creature], power: 4, toughness: 4, abilities: [
    Named(word: CumulativeUpkeep, cost: [
      OnBottom(what: [In(Graveyard)], count: N(2), together: [SamePlayer])])]),
  (name: "Age", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [PutCounters(kind: "age", on: All([Named("Grunt")]))])]),
  // Solving.
  (name: "Case", types: [Enchantment], subtypes: ["Case"], abilities: [
    Activated(cost: [Mana("{0}")], body: (effects: [
      Lasting(what: This, does: [Become(Solved)], until: Forever)])),
    Triggered(when: Does(act: Solve, who: You), body: (effects: [GainLife(who: You, amount: N(1))]))]),
]"#;
fn scene() -> Scenario {
    Scenario::new().define(CARDS).library(A, "20 Forest").library(B, "20 Forest")
}
fn settle(s: &mut Play) {
    while !s.stack().is_empty() {
        s.pass();
    }
}
fn hand(s: &Play, p: PlayerId) -> usize {
    s.names(p, Zone::Hand).len()
}

// Four cards instead of the first, and then one for each. [CR 614.11]
#[test]
fn the_first_draw_of_a_turn() {
    let s = scene().battlefield(A, "Stretch").hand(A, "One; One");
    let mut s = s.start(A, PrecombatMain);
    s.cast_and_resolve(A, "One");
    assert_eq!(hand(&s, A), 1 + 4);
    s.cast_and_resolve(A, "One");
    assert_eq!(hand(&s, A), 4 + 1);
}
// The card of the draw step is spared, and doesn't count as the first. [CR 504.1, 614.11]
#[test]
fn the_first_draw_apart_from_that_of_the_step() {
    let mut s = scene().battlefield(A, "Stretch").hand(A, "One; One").start(A, Upkeep);
    s.to(Draw);
    assert_eq!(hand(&s, A), 2 + 1);
    s.cast_and_resolve(A, "One");
    assert_eq!(hand(&s, A), 2 + 4);
    // Before it, a draw counts, and that of the step stays a single card.
    let mut s = scene().battlefield(A, "Stretch").hand(A, "One; One").start(A, Upkeep);
    s.cast_and_resolve(A, "One");
    s.to(Draw);
    assert_eq!(hand(&s, A), 1 + 4 + 1);
}
// Two of them: the second one is applied to the first of the cards that are drawn instead.
// [CR 614.5, 616.1]
#[test]
fn two_that_change_the_first_draw() {
    let s = scene().battlefield(A, "Stretch; Double").hand(A, "One; One");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "One").pass().pass().replace(A, "Stretch");
    assert_eq!(hand(&s, A), 1 + 4 + 2 - 1);
    s.cast_and_resolve(A, "One");
    assert_eq!(hand(&s, A), 5 + 1);
}
// Not a draw that only follows from cycling, nor one of a land. [CR 702.29a, 702.29c]
#[test]
fn drawing_because_of_cycling() {
    let s = scene().battlefield(A, "Winds").hand(A, "Cyclist; Desert; One");
    let mut s = s.start(A, PrecombatMain);
    s.activate("Cyclist");
    settle(&mut s);
    assert_eq!((s.life(A), hand(&s, A)), (20 + 9, 2 + 1));
    s.activate("Desert");
    settle(&mut s);
    assert_eq!((s.life(A), hand(&s, A)), (29, 2 + 1));
    s.cast_and_resolve(A, "One");
    assert_eq!((s.life(A), hand(&s, A)), (29, 1 + 1 + 1));
}
// Each payment is made by itself. The spell is another card of my graveyard. [CR 702.24a]
#[test]
fn a_cumulative_upkeep_of_cards_from_a_single_graveyard() {
    for (mine, theirs, stays) in [(1, 2, true), (3, 0, true), (2, 1, false), (0, 5, true)] {
        let s = scene().battlefield(A, "Grunt").hand(A, "Age");
        let s = s.graveyard(A, &format!("{mine} Shock")).graveyard(B, &format!("{theirs} Opt"));
        let mut s = s.start(A, PrecombatMain);
        s.cast_and_resolve(A, "Age").to_turn(A, Upkeep).pass().pass();
        if stays {
            s.yes_no(A, Reason::MayPay, true);
            while s.decision().reason != Reason::Priority {
                let Kind::Select { from, .. } = &s.decision().kind else { panic!() };
                let first = from[0];
                s.answer(Answer::Select(vec![first]));
            }
            let left = s.names(A, Zone::Graveyard).len() + s.names(B, Zone::Graveyard).len();
            assert_eq!(left, 1 + mine + theirs - 4);
        }
        assert_eq!(s.names(A, Zone::Battlefield).contains(&"Grunt".to_string()), stays, "{mine}");
    }
}
// Only once, since it is solved after that. [CR 720.3a, 720.3b]
#[test]
fn solving_a_case() {
    let mut s = scene().battlefield(A, "Case").start(A, PrecombatMain);
    for _ in 0..2 {
        s.activate("Case");
        settle(&mut s);
        assert_eq!(s.life(A), 21);
    }
}
