//! What replaced and prevented events leave for everything else. CR 120.4, 508.4e, 603.2g,
//! 603.7f, 608.2m, 609.6, 609.7c, 610.3a, 701.40f.

use Step::*;
use mtg_cards::scenario::*;

const CARDS: &str = r#"[
  (name: "Giant", types: [Creature], power: 5, toughness: 5),
  (name: "Doomed", types: [Creature], power: 1, toughness: 1, abilities: [
    Triggered(when: Moves(what: [This], from: Battlefield, to: Graveyard), body: (effects: []))]),
  (name: "Hurt", types: [Enchantment], abilities: [
    Triggered(when: Damage(source: [], to: [Player]), body: (effects: [
      GainLife(who: You, amount: N(1))]))]),
  (name: "Ward", types: [Enchantment], abilities: [
    Replace(would: Damage(by: [Color(Red)], to: [Among(You)]), does: [Prevent(None)])]),
  (name: "Late Grave", types: [Enchantment], abilities: [
    Replace(would: Move(what: [Type(Creature)], from: Battlefield, to: Graveyard), does: [
      Also([Delayed(ability: (when: Step(step: End, whose: Players), body: (effects: [
        GainLife(who: You, amount: N(1))])))])])]),
  (name: "Kill", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [])], effects: [Destroy(Target(0))])]),
  (name: "Vanish", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Move(what: This, to: Exile), GainLife(who: You, amount: N(3))])]),
  (name: "Cell", types: [Artifact], abilities: [
    Activated(cost: [Mana("{0}")], body: (targets: [(what: [Type(Creature)])], effects: [
      ExileUntilLeaves(what: Target(0))]))]),
  (name: "Steal", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [])], effects: [Lasting(what: Target(0), does: [Control(You)], until: Forever)])]),
  (name: "Ambush", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Planeswalker)])], effects: [
      Move(what: All([In(Hand), OwnedBy(You), Type(Creature)]), to: Battlefield,
           combat: Some(Attacking(whom: Some(Target(0)))))])]),
  (name: "Drill", types: [Enchantment], abilities: [
    Replace(would: Enter(what: [Type(Creature)]),
            does: [Joins(Attacking(whom: Some(All([Type(Planeswalker)]))))])]),
]"#;

fn begin(a: [&str; 2], b: [&str; 2], step: Step) -> Play {
    Scenario::new()
        .define(CARDS)
        .battlefield(A, a[0])
        .hand(A, a[1])
        .library(A, "9 Forest")
        .battlefield(B, b[0])
        .hand(B, b[1])
        .library(B, "9 Forest")
        .start(A, step)
}
fn scene(a: [&str; 2], b: [&str; 2]) -> Play {
    begin(a, b, PrecombatMain)
}

// The whole damage event counts: at 2 life, one of two 5/5 creatures is stopped for 5 life, so
// losing 5 and gaining 5 at once doesn't need Worship. [CR 120.4b, 120.4c, 120.4d, 120.4d#2]
#[test]
fn worship_and_awe_strike() {
    let start = || {
        let mut s = Scenario::new()
            .define(CARDS)
            .battlefield(A, "2 Giant")
            .battlefield(B, "Worship; Memnite; Plains")
            .hand(B, "Awe Strike")
            .life(B, 2)
            .start(A, BeginCombat);
        s.attack(&["Giant", "Giant#2"]);
        s
    };
    let mut s = start();
    s.cast(B, "Awe Strike").target(&["Giant"]).pay().resolve();
    s.block(&[]).to(CombatDamage);
    assert_eq!(s.life(B), 2);
    // Both together take the player to 1.
    let mut s = start();
    s.block(&[]).to(CombatDamage);
    assert_eq!(s.life(B), 1);
}

// Damage that is prevented triggers nothing; what is left of it does. [CR 603.2g, 603.2g#1]
#[test]
fn prevented_damage_triggers_nothing() {
    let mut s = scene(["Hurt; 2 Plains", "Mending Hands"], ["2 Mountain", "Shock; Lightning Bolt"]);
    s.cast_at(A, "Mending Hands", "A").resolve();
    s.cast_at(B, "Shock", "A").resolve();
    assert!(s.stack().is_empty());
    s.cast_at(B, "Lightning Bolt", "A").resolve();
    assert_eq!(s.stack(), ["Hurt ability"], "2 of the 4 were left");
    assert_eq!(s.life(A), 19);
}

// The same for what is replaced: a creature that is exiled instead doesn't die. [CR 603.2g]
#[test]
fn a_replaced_event_triggers_nothing() {
    for (counter, triggers) in [("", 1), (" (1 finality)", 0)] {
        let mut s = scene([&format!("Doomed{counter}"), "Kill"], ["", ""]);
        s.cast_at(A, "Kill", "Doomed").resolve();
        assert_eq!(s.stack().len(), triggers);
    }
}

// Both kinds of continuous effects, from a permanent and from a spell. The color of a permanent
// and that of a spell count alike. [CR 609.6, 609.7c]
#[test]
fn sources_with_a_property() {
    let mut s = begin(["Gray Ogre; Memnite", ""], ["Ward; Mountain", ""], BeginCombat);
    s.attack(&["Gray Ogre", "Memnite"]).to(PostcombatMain);
    assert_eq!(s.life(B), 19, "only from the one that isn't red");
    let mut s = scene(["Mountain", "Shock"], ["Ward", ""]);
    s.cast_at(A, "Shock", "B").resolve();
    assert_eq!(s.life(B), 20);
}

// The delayed trigger belongs to whoever controlled the enchantment then, even if someone else
// does later. [CR 603.7f]
#[test]
fn a_delayed_trigger_from_a_replacement() {
    let mut s = scene(["Late Grave; Memnite", "Kill"], ["", "Steal"]);
    s.cast_at(A, "Kill", "Memnite").resolve();
    s.cast_at(B, "Steal", "Late Grave").resolve();
    s.to(End);
    assert_eq!(s.stack(), ["Late Grave ability"]);
    s.resolve();
    assert_eq!((s.life(A), s.life(B)), (21, 20));
}

// A spell that exiles itself still does the rest. [CR 608.2m]
#[test]
fn a_spell_that_leaves_while_resolving() {
    let mut s = scene(["", "Vanish"], ["", ""]);
    s.cast(A, "Vanish").resolve();
    assert_eq!((s.life(A), s.names(A, Zone::Exile)), (23, vec!["Vanish".to_string()]));
}

// The artifact has left while its ability was on the stack, so nothing is exiled. [CR 610.3a]
#[test]
fn until_what_has_already_left_leaves() {
    let mut s = scene(["Cell", ""], ["Memnite", "Kill"]);
    s.activate("Cell").target(&["Memnite"]);
    s.cast_at(B, "Kill", "Cell").resolve().resolve();
    assert_eq!(s.names(B, Zone::Battlefield), ["Memnite"]);
    assert!(s.names(B, Zone::Exile).is_empty());
}

// One effect says that it attacks the planeswalker, the other only that it is attacking.
// [CR 508.4e, 508.4]
#[test]
fn attacking_because_of_two_effects() {
    let chandra = "Chandra Nalaar";
    // The one that puts it onto the battlefield says so.
    let mut s = begin(["Kira Nerys, Firebrand", "Memnite; Ambush"], [chandra, ""], BeginCombat);
    s.attack(&["Kira Nerys, Firebrand"]).cast_at(A, "Ambush", chandra).pass().pass();
    s.expects(A, Reason::Priority);
    let what = |s: &Play| s.game.turn().attackers.last().unwrap().clone();
    let it = s.permanent("Memnite");
    assert_eq!((what(&s).obj, what(&s).target), (it, Some(s.permanent(chandra).into())));
    // The replacement effect says so; the other lets its controller choose.
    let mut s =
        begin(["Drill; Preeminent Captain", "Preeminent Captain"], [chandra, ""], BeginCombat);
    s.attack(&["Preeminent Captain"]).pass().pass();
    s.select(&["Preeminent Captain"]).expects(A, Reason::Priority);
    assert_eq!(what(&s).target, Some(s.permanent(chandra).into()));
}

// With nothing else said, its controller chooses, and it enters tapped. [CR 508.4]
#[test]
fn kira_nerys() {
    let mut s = begin(
        ["Kira Nerys, Firebrand; 2 Plains", "Raise the Alarm"],
        ["Chandra Nalaar", ""],
        BeginCombat,
    );
    s.attack(&["Kira Nerys, Firebrand"]).cast(A, "Raise the Alarm").pay().pass().pass();
    s.expects(A, Reason::AttackWhat).select(&["Chandra Nalaar"]);
    s.expects(A, Reason::AttackWhat).answer(Answer::Select(vec![B.into()]));
    assert_eq!(s.game.turn().attackers.len(), 3);
    assert!(s.tapped("Soldier Token") && s.tapped("Soldier Token#2"));
}

// Neither a creature card nor another card is manifested. [CR 701.40f, 614.17d]
#[test]
fn manifesting_what_cant_enter() {
    for top in ["Hill Giant", "Shock"] {
        let mut s = Scenario::new()
            .battlefield(A, "Grafdigger's Cage; 2 Plains")
            .hand(A, "Soul Summons")
            .library(A, &format!("{top}; 3 Forest"))
            .start(A, PrecombatMain);
        s.cast(A, "Soul Summons").pay().resolve();
        assert_eq!(s.names(A, Zone::Library).len(), 4, "{top}");
        assert_eq!(s.names(A, Zone::Battlefield).len(), 3);
    }
}
