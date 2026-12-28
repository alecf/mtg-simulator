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
  // X is what an opponent, who is chosen before it, has.
  (name: "Spoils", mana_cost: "{X}", types: [Sorcery], abilities: [
    AdditionalCost([ChooseOpponent("they"),
      XIs(Eq, Count(All([In(Graveyard), OwnedBy(Slot("they"))])))]),
    Spell(effects: [GainLife(who: You, amount: X)])]),
  // Mana values noted for it.
  (name: "Notary", types: [Creature], power: 0, toughness: 1, abilities: [
    NotesExiled, Defines([Base(power: GreatestNoted)])]),
  (name: "Exile", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [Move(what: Target(0), to: Exile)])]),
  (name: "Two", mana_cost: "{2}", types: [Creature], power: 1, toughness: 1),
  (name: "Three", mana_cost: "{3}", types: [Creature], power: 1, toughness: 1),
  // Spells that have made piles, however many, and guesses.
  (name: "Heap", mana_cost: "{0}", types: [Instant], abilities: [Spell(effects: [
    Separate(what: All([Type(Land)]), slot: "a", other: "b"),
    Separate(what: All([Type(Land)]), slot: "a", other: "b")])]),
  (name: "Guess", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [Did(act: Guess, who: Opponents)])]),
  (name: "Umpire", types: [Artifact], abilities: [Activated(cost: [Mana("{0}")], body: (effects: [
    GainLife(who: You, amount: HowMany(when: AnyOf([
      Does(act: Guess, who: Players), Does(act: Pile, who: Players)])))]))]),
  // Those that were blocked, and who controlled them then.
  (name: "Barrier", types: [Creature], power: 0, toughness: 9),
  (name: "Blame", mana_cost: "{0}", types: [Instant], abilities: [Spell(effects: [
    Destroy(All([Type(Creature), Among(Past(when:
      BecomesBlocked(what: [], by: [Named("Barrier")], each: true)))])), ThisWay("gone"),
    LoseLife(who: ControllerThen(of: Slot("gone"), when:
      BecomesBlocked(what: [], by: [Named("Barrier")], each: true)), amount: N(1))])]),
  (name: "Undo", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [
      DestroyForGood(All([Type(Creature), Among(Past(when:
        BecomesBlocked(what: [Type(Creature)], by: [Among(Target(0))], each: true)))]))])]),
  // The spell itself, wherever it is since.
  (name: "Zap", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Damage(to: Opponents, amount: N(5))])]),
  (name: "Echo", mana_cost: "{0}", types: [Instant], abilities: [Spell(effects: [
    Choose(from: [Among(Past(when: Casts(who: Players, what: [Type(Sorcery)])))], slot: "one"),
    Damage(to: You, amount: HowMuch(when: Damage(source: [Among(Slot("one"))])))])]),
  (name: "Steal", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [
      Lasting(what: Target(0), does: [Control(You)], until: Forever)])]),
  // Cast face down because of the mana that was spent, and turned up by what would happen to it.
  (name: "Mask", types: [Artifact], abilities: [
    Activated(cost: [Mana("{X}")], body: (effects: [
      CastFree(what: All([In(Hand), OwnedBy(You), Type(Creature), PaidByX]), masked: true, slot: "it"),
      Rules(each: Some(Slot("it")), until: While(Is(Now(Slot("it")), [FaceDown])), rules: [
        Replace(would: Tap(what: [Among(Now(Slot("it")))]), does: [
          First([TurnFaceUp(Now(Slot("it")))])]),
        Replace(would: Assign(what: [Among(Now(Slot("it")))]), does: [
          First([TurnFaceUp(Now(Slot("it")))])])])]))]),
  (name: "Hidden", mana_cost: "{1}{G}", types: [Creature], power: 4, toughness: 4),
  // Mana that is noted.
  (name: "Pot", types: [Artifact], abilities: [
    Activated(cost: [Mana("{X}"), Tap], body: (effects: [
      Move(what: All([In(Hand), OwnedBy(You), Named("Two")]), to: Exile, slot: "e"), Link("e"),
      Rules(rules: [MayPlay(what: Slot("e"))], until: Forever), NoteManaSpent("mana")])),
    Activated(cost: [Tap], body: (effects: [
      AddNotedMana(slot: "mana", only: [Cast([Among(Last(Linked("e")))])])]))]),
  // What a die shows, seen from the graveyard.
  (name: "Lucky", mana_cost: "{0}", types: [Instant], abilities: [
    Triggered(when: Rolls(who: You, natural: Some(20)), zone: Graveyard, body: (effects: [
      Move(what: This, to: Hand)]))]),
  (name: "Roll", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [RollDice(sides: 20, count: N(1), plus: N(1), slot: "n")])]),
  // Whoever has the best card may change targets, which isn't a choice for the same ability.
  (name: "Battle", types: [Enchantment], abilities: [
    Triggered(when: TargetsChosen(new_but_by: Some([Named("Battle")])), body: (effects: [
      Note(what: Top(of: Players), slot: "cards"), Reveal(what: Slot("cards")),
      Note(what: Those(Slot("cards"),
        [ManaValue(Eq, Highest(ManaValue, Slot("cards")))]), slot: "best"),
      If(cond: Compare(Count(Slot("best")), Eq, N(1)), then: [
        May(who: Owner(Slot("best")), then: [
          ChangeTargets(what: Triggering, how: All, by: Owner(Slot("best")))])])]))]),
  (name: "Zing", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Opponent])], effects: [Damage(to: Target(0), amount: N(1))])]),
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
// The opponent is chosen first, and so X is settled. [CR 107.3c, 601.2b]
#[test]
fn x_is_what_the_chosen_opponent_has() {
    let s = Scenario::of(3).define(CARDS).battlefield(A, "3 Forest").hand(A, "Spoils");
    let s = s.graveyard(B, "2 Opt").graveyard(C, "4 Opt").graveyard(A, "Opt");
    let mut s = s.start(A, PrecombatMain);
    // Three lands aren't enough for the four cards of the other one, who isn't offered.
    s.begin_cast(A, "Spoils");
    s.x(2).pay().resolve();
    assert_eq!(s.life(A), 22);
}
// Only what goes to exile while it is there, and only this turn. [CR 202.3, 607.2]
#[test]
fn mana_values_noted_for_a_permanent() {
    let s = scene().battlefield(A, "Notary; Two").battlefield(B, "Three").hand(A, "2 Exile");
    let mut s = s.start(A, PrecombatMain);
    let power = |s: &Play| s.game.chars(s.permanent("Notary")).power;
    assert_eq!(power(&s), Some(0));
    s.cast_at(A, "Exile", "Three").resolve();
    assert_eq!(power(&s), Some(3));
    s.cast_at(A, "Exile", "Two").resolve();
    assert_eq!(power(&s), Some(3));
    s.to_turn(B, Upkeep);
    assert_eq!(power(&s), Some(0));
}
// Each spell counts once, however many piles it makes. [CR 700.3]
#[test]
fn spells_that_made_piles_or_had_somebody_guess() {
    let s = scene().battlefield(A, "Umpire; 2 Forest").hand(A, "2 Heap; Guess");
    let mut s = s.start(A, PrecombatMain);
    for spell in ["Heap", "Heap", "Guess"] {
        s.cast(A, spell).pass().pass();
        while s.decision().reason != Reason::Priority {
            s.select(&[]);
        }
    }
    s.activate("Umpire").resolve();
    assert_eq!(s.life(A), 23);
}
// Also after that combat, and whoever controls it now. [CR 509.3d, 608.2i]
#[test]
fn who_controlled_it_as_it_was_blocked() {
    let s = scene().battlefield(A, "Two; Three").battlefield(B, "Barrier").hand(B, "Steal; Blame");
    let mut s = s.start(A, PrecombatMain);
    s.attack(&["Two", "Three"]).block(&[("Barrier", "Two")]).to(PostcombatMain).priority(B);
    s.cast_at(B, "Steal", "Two").resolve().priority(B);
    s.cast_and_resolve(B, "Blame");
    assert_eq!((s.life(A), s.life(B)), (20 - 1, 20 - 1));
    assert_eq!(s.names(A, Zone::Graveyard), ["Two"]);
}
// The wall is a target, and only what it blocked is destroyed. [CR 509.3d, 608.2i]
#[test]
fn destroying_what_a_target_blocked() {
    let s = scene().battlefield(A, "Two; Three").battlefield(B, "Barrier").hand(A, "Undo");
    let mut s = s.start(A, PrecombatMain);
    s.attack(&["Two", "Three"]).block(&[("Barrier", "Two")]).to(PostcombatMain);
    s.cast_at(A, "Undo", "Barrier").resolve();
    assert_eq!(s.names(A, Zone::Battlefield), ["Three"]);
}
// A spell that has resolved can still be chosen for what it did. [CR 608.2i]
#[test]
fn choosing_a_spell_that_was_cast_earlier() {
    let mut s = scene().hand(A, "Zap; Echo").start(A, PrecombatMain);
    s.cast_and_resolve(A, "Zap");
    s.cast(A, "Echo").pass().pass().select(&["Zap"]);
    assert_eq!((s.life(A), s.life(B)), (15, 15));
}
fn masked(lands: &str, x: u32) -> Play {
    let s = scene().battlefield(A, &format!("Mask; {lands}")).battlefield(B, "Two");
    let mut s = s.hand(A, "Hidden").start(A, PrecombatMain);
    s.activate("Mask").x(x).pay().pass().pass();
    s
}
// The mana that was spent has to pay for its mana cost, with its colors. [CR 202.1a, 708.4]
#[test]
fn face_down_for_the_mana_that_was_spent() {
    for (lands, x, can) in [
        ("2 Forest", 2, true),
        ("Forest; Mountain", 2, true),
        ("2 Mountain", 2, false),
        ("Forest", 1, false),
        ("3 Forest", 3, true),
    ] {
        let s = masked(lands, x);
        assert_eq!(s.decision().reason == Reason::CastNow, can, "{lands}");
    }
}
// [CR 510.1, 614.1a, 708.8]
#[test]
fn turned_face_up_by_what_would_happen_to_it() {
    let mut s = masked("2 Forest", 2);
    s.select(&["Hidden"]).resolve();
    let it = *s.game.battlefield().last().unwrap();
    assert_eq!(s.game.chars(it).power, Some(2));
    // It blocks as a 2/2, and assigns damage as what it is.
    s.to_turn(B, PrecombatMain);
    assert!(s.game.object(it).unwrap().is_face_down());
    s.attack(&["Two"]).block(&[("Hidden", "Two")]).to(EndCombat);
    assert_eq!((s.damage("Hidden"), s.names(B, Zone::Graveyard)), (1, vec!["Two".to_string()]));
    assert!(!s.tapped("Hidden"));
    s.to_turn(A, PrecombatMain).attack(&["Hidden"]);
    assert!(s.tapped("Hidden"));
}
// As much as was spent, of the same types, and only for the card exiled last. [CR 106.6, 607.2]
#[test]
fn noted_mana() {
    let s = scene().battlefield(A, "Pot; Forest; Mountain").hand(A, "Two; Three");
    let mut s = s.start(A, PrecombatMain);
    s.activate("Pot").x(2).pay().resolve();
    s.to_turn(A, PrecombatMain).activate_nth("Pot", 1);
    assert_eq!(s.mana(A), vec![ManaType::Red, ManaType::Green]);
    assert!(s.offers("Two") && !s.offers("Three"));
    s.cast_and_resolve(A, "Two");
    assert!(s.names(A, Zone::Battlefield).contains(&"Two".to_string()));
}

// Whatever is added to it. [CR 706.2]
#[test]
fn a_natural_twenty() {
    for (shows, back) in [(20, 1), (19, 0), (1, 0)] {
        let mut s = scene().graveyard(A, "Lucky").hand(A, "Roll").start(A, PrecombatMain);
        s.dice(20, &[shows]);
        s.cast_and_resolve(A, "Roll");
        settle(&mut s);
        assert_eq!(hand(&s, A), back, "{shows}");
    }
}
fn battle(tops: [&str; 3]) -> Play {
    let mut s = Scenario::of(3).define(CARDS).battlefield(B, "Battle").hand(A, "Zing");
    for (p, top) in [A, B, C].into_iter().zip(tops) {
        s = s.library(p, &format!("{top}; 5 Forest"));
    }
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Zing", "B").pass().pass().pass();
    s
}
// The one with the greatest mana value changes the target, once. [CR 115.7a, 202.3]
#[test]
fn who_changes_the_targets() {
    let mut s = battle(["Two", "Forest", "Three"]);
    assert_eq!(s.decision().decider, C);
    s.answer(Answer::YesNo(true));
    while s.decision().reason != Reason::Priority {
        assert_eq!(s.decision().decider, C);
        s.select(&["C"]);
    }
    assert_eq!(s.stack().len(), 1, "that isn't a choice for the same ability");
    settle(&mut s);
    assert_eq!([A, B, C].map(|p| s.life(p)), [20, 20, 19]);
}
// Two that are tied for the greatest. [CR 115.7a]
#[test]
fn nobody_changes_the_targets() {
    let mut s = battle(["Three", "Two", "Three"]);
    assert_eq!((s.decision().reason, s.stack().len()), (Reason::Priority, 1));
    settle(&mut s);
    assert_eq!([A, B, C].map(|p| s.life(p)), [20, 19, 20]);
}
