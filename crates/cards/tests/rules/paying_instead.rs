//! Tapping or exiling things rather than paying mana. CR 701.67.

use Step::*;
use mtg_cards::scenario::*;

const CARDS: &str = r#"[
  (name: "Watcher", types: [Enchantment], abilities: [
    Triggered(when: Does(act: Waterbend, who: You), body: (effects: [
      GainLife(who: You, amount: N(1))]))]),
  (name: "Drizzle", types: [Enchantment], abilities: [
    Activated(cost: [Waterbend("{0}")], body: (effects: [GainLife(who: You, amount: N(10))]))]),
  (name: "Tide", types: [Enchantment], abilities: [
    Activated(cost: [Waterbend("{X}{U}")], body: (effects: [GainLife(who: You, amount: X)]))]),
  (name: "Snowy", mana_cost: "{S}{G}", types: [Creature], power: 1, toughness: 1),
  (name: "Discounter", types: [Artifact], abilities: [
    CostChange(of: Abilities(activated_by: Some(You)), by: Less(mana: "{1}"))]),
]"#;

fn play(battlefield: &str, hand: &str) -> Play {
    let s = Scenario::new().define(CARDS).battlefield(A, battlefield).hand(A, hand);
    s.library(A, "8 Forest").battlefield(B, "Hill Giant").start(A, PrecombatMain)
}
/// Finish activating mana abilities.
fn done(s: &mut Play) {
    s.expects(A, Reason::ManaAbilities).choose(Choice::Pay);
}
/// Make all the mana there can be, and then pay.
fn all_mana(s: &mut Play) {
    while let [Choice::Activate { .. }, ..] = s.options()[..] {
        s.expects(A, Reason::ManaAbilities).answer(Answer::Choose(0));
    }
    done(s);
}
fn instead(s: &Play) -> Vec<String> {
    let name = |c| if let Choice::Instead(o) = c { Some(s.name(o)) } else { None };
    s.options().into_iter().filter_map(name).collect()
}
fn tap_for_it(s: &mut Play, name: &str) {
    let it = Choice::Instead(s.permanent(name));
    s.expects(A, Reason::SpendMana).choose(it);
}

// Artifacts and creatures, even ones that are summoning sick and the source itself.
// [CR 701.67a, 701.67c]
#[test]
fn flexible_waterbender() {
    let field = "Flexible Waterbender (sick); Memnite; Gray Ogre (tapped); Sol Ring; Watcher";
    let mut s = play(field, "");
    s.activate("Flexible Waterbender");
    done(&mut s);
    assert_eq!(instead(&s), ["Flexible Waterbender", "Memnite", "Sol Ring"]);
    for name in ["Memnite", "Sol Ring", "Flexible Waterbender"] {
        tap_for_it(&mut s, name);
    }
    assert_eq!(s.stack(), ["Flexible Waterbender ability", "Watcher ability"]);
    assert!(s.tapped("Memnite") && s.tapped("Sol Ring") && s.tapped("Flexible Waterbender"));
    s.resolve().resolve();
    assert_eq!((s.life(A), s.game.chars(s.permanent("Flexible Waterbender")).power), (21, Some(5)));
}
// Mana that a reduction takes off needn't be paid at all. [CR 701.67a, 118.7a]
#[test]
fn cheaper_waterbending() {
    let mut s = play("Flexible Waterbender; Memnite; Discounter", "");
    s.activate("Flexible Waterbender");
    done(&mut s);
    tap_for_it(&mut s, "Memnite");
    tap_for_it(&mut s, "Discounter");
    assert_eq!(s.stack(), ["Flexible Waterbender ability"]);
}
// Any of it can be paid with mana, and it is waterbending even so. [CR 701.67c]
#[test]
fn waterbending_with_mana() {
    let mut s = play("Ruthless Waterbender; 2 Swamp; Watcher", "");
    s.activate("Ruthless Waterbender");
    all_mana(&mut s);
    while s.decision().reason == Reason::SpendMana {
        let mana = s.options().iter().position(|c| matches!(c, Choice::Spend { .. })).unwrap();
        s.answer(Answer::Choose(mana));
    }
    assert!(!s.tapped("Ruthless Waterbender"));
    s.resolve();
    assert_eq!(s.life(A), 21);
    let mut s = play("Drizzle; Watcher", "");
    s.activate("Drizzle").resolve();
    assert_eq!(s.life(A), 21, "nothing is a cost too");
}
// What has to be tapped for {T} can't help. [CR 701.67a, 118.3]
#[test]
fn north_pole_patrol() {
    let s = play("North Pole Patrol; Memnite; 2 Island (tapped)", "");
    let patrol = s.permanent("North Pole Patrol");
    let second = Choice::Activate { obj: patrol, ability: 1 };
    assert!(!s.options().contains(&second));
    let mut s = play("North Pole Patrol; 3 Memnite", "");
    s.activate_nth("North Pole Patrol", 1).target(&["Hill Giant"]);
    done(&mut s);
    while s.decision().reason != Reason::Priority {
        s.answer(Answer::Choose(0));
    }
    s.resolve();
    assert!(s.tapped("Hill Giant") && s.tapped("Memnite#3") && s.tapped("North Pole Patrol"));
}
// Six at most, and none for the mana cost of the spell. [CR 701.67b, 701.67b#1]
#[test]
fn spirit_water_revival() {
    let s = play("2 Island; 9 Memnite", "Spirit Water Revival");
    assert!(!s.offers("Spirit Water Revival"), "the generic part of the mana cost remains");
    let mut s = play("3 Island; 5 Memnite", "Spirit Water Revival");
    s.begin_cast(A, "Spirit Water Revival");
    assert_ne!(s.decision().reason, Reason::OptionalCosts, "five aren't enough");
    let mut s = play("3 Island; 7 Memnite", "Spirit Water Revival");
    s.begin_cast(A, "Spirit Water Revival");
    s.expects(A, Reason::OptionalCosts).choose(Choice::OptionalCost(0));
    all_mana(&mut s);
    let mut asked = 0;
    while s.decision().reason != Reason::Priority {
        // The mana is always kept for what can't do without it.
        if !instead(&s).is_empty() {
            assert!(!s.options().iter().any(|c| matches!(c, Choice::Spend { .. })));
            asked += 1;
        }
        s.answer(Answer::Choose(0));
    }
    assert_eq!(asked, 6);
    assert!(!s.tapped("Memnite#7"));
    s.resolve();
    assert_eq!((s.names(A, Zone::Hand).len(), s.names(A, Zone::Library).len()), (7, 1));
    assert_eq!(s.names(A, Zone::Exile), ["Spirit Water Revival"]);
}
// Not for colored mana. X is part of it. [CR 701.67a, 107.3a]
#[test]
fn waterbending_for_x() {
    let mut s = play("Tide; Island; 2 Memnite", "");
    s.activate("Tide");
    let Kind::Number { max, .. } = s.decision().kind else { panic!("{:?}", s.decision()) };
    assert_eq!(max, 2);
    s.x(2).pay();
    while s.decision().reason != Reason::Priority {
        s.answer(Answer::Choose(0));
    }
    s.resolve();
    assert_eq!(s.life(A), 22);
}
// Mana that can pay for something nothing else can pay for isn't offered for the rest.
// [CR 107.4h, 601.2h]
#[test]
fn snow_mana_is_kept_for_snow_symbols() {
    let s = Scenario::new().define(CARDS).battlefield(A, "Forest; Snow-Covered Forest");
    let mut s = s.hand(A, "Snowy").start(A, PrecombatMain);
    s.begin_cast(A, "Snowy").pay();
    while s.decision().reason == Reason::SpendMana {
        assert_eq!(s.options().len(), 1);
        s.answer(Answer::Choose(0));
    }
    assert_eq!(s.stack(), ["Snowy"]);
}
