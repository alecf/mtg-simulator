//! The combat damage step: first strike, double strike, and trample.
//! CR 510, 702.4, 702.7, 702.19.

use Step::*;
use mtg_cards::scenario::*;

/// An attack with these, blocked like this, up to the first combat damage step.
fn fight(mine: &str, theirs: &str, attack: &[&str], block: &[(&str, &str)]) -> Play {
    let mut s = Scenario::new().battlefield(A, mine).battlefield(B, theirs).start(A, BeginCombat);
    s.attack(attack).block(block).to(CombatDamage);
    s
}
fn damage_steps(s: &Play) -> usize {
    s.steps().iter().filter(|s| **s == CombatDamage).count()
}

// ---- First and double strike ----

// [CR 702.7a, 702.7b, 510.4, 510.3, 506.1]
#[test]
fn first_strike() {
    let archers = &["Elvish Archers"];
    let mut s =
        fight("Elvish Archers", "Runeclaw Bear", archers, &[("Runeclaw Bear", "Elvish Archers")]);
    // It dies before it can strike back. There is priority after each part.
    s.expects(A, Reason::Priority);
    assert_eq!(s.names(B, Zone::Graveyard), ["Runeclaw Bear"]);
    s.to(EndCombat);
    assert_eq!(s.names(A, Zone::Battlefield), ["Elvish Archers"]);
    assert_eq!(damage_steps(&s), 2);
    // A bigger one survives, and deals its damage in the second step.
    let mut s = fight("Elvish Archers", "Hill Giant", archers, &[("Hill Giant", "Elvish Archers")]);
    assert_eq!((s.damage("Hill Giant"), s.damage("Elvish Archers")), (2, 0));
    s.to(EndCombat);
    assert_eq!(s.names(A, Zone::Graveyard), ["Elvish Archers"]);
    assert_eq!(s.damage("Hill Giant"), 2, "only once");
}

// The others wait, whichever side has it. [CR 510.4, 510.1b]
#[test]
fn others_wait_for_the_second_step() {
    let mut s = fight(
        "Memnite; Hill Giant",
        "Elvish Archers",
        &["Memnite", "Hill Giant"],
        &[("Elvish Archers", "Memnite")],
    );
    assert_eq!((s.life(B), s.names(A, Zone::Graveyard)), (20, vec!["Memnite".to_string()]));
    s.to(EndCombat);
    assert_eq!((s.life(B), damage_steps(&s)), (17, 2));
}

// [CR 510.4]
#[test]
fn one_step_without_first_strike() {
    let mut s = fight("Memnite", "Elvish Archers", &["Memnite"], &[]);
    s.to(EndCombat);
    assert_eq!((s.life(B), damage_steps(&s)), (19, 1), "it takes part only if it blocks");
}

// [CR 702.4a, 702.4b, 510.4]
#[test]
fn double_strike() {
    let blade = &["Boros Swiftblade"];
    let mut s = fight("Boros Swiftblade", "", blade, &[]);
    assert_eq!(s.life(B), 19);
    s.to(EndCombat);
    assert_eq!(s.life(B), 18);
    // Blocked by a creature that dies at once, it is still blocked in the second step.
    let mut s = fight("Boros Swiftblade", "Memnite", blade, &[("Memnite", "Boros Swiftblade")]);
    assert_eq!(s.names(B, Zone::Graveyard), ["Memnite"]);
    s.to(EndCombat);
    assert_eq!((s.life(B), s.damage("Boros Swiftblade")), (20, 0));
}

/// An instant that does this to "Hill Giant" or another target. (Real ones last only for
/// a turn; keyword counters do the same.)
fn between(effect: &str, giant: &str) -> Play {
    let mut s = Scenario::new()
        .define(&format!(
            r#"[(name: "Trick", types: [Instant], mana_cost: "{{0}}", abilities: [
                Spell(targets: [(what: [Type(Creature)])], effects: [{effect}]),
            ])]"#
        ))
        .hand(A, "Trick")
        .battlefield(A, &format!("Elvish Archers; Hill Giant ({giant})"))
        .start(A, BeginCombat);
    s.attack(&["Elvish Archers", "Hill Giant"]).to(CombatDamage);
    s
}

// Gaining or losing these between the two steps. [CR 702.4c, 702.4d, 702.7c, 122.1b]
#[test]
fn changes_between_the_steps() {
    let put = |kind| format!(r#"PutCounters(kind: "{kind}", on: Target(0))"#);
    let remove = |kind| format!(r#"RemoveCounters(kind: Some("{kind}"), from: Target(0))"#);
    let run = |effect: &str, giant: &str, on: &str| {
        let mut s = between(effect, giant);
        let first = 20 - s.life(B);
        s.cast_at(A, "Trick", on).resolve().to(EndCombat);
        (first, 20 - s.life(B))
    };
    let none = "damage 0";
    assert_eq!(run(&put("first strike"), none, "Hill Giant"), (2, 5), "it still strikes");
    let first = "1 first strike";
    assert_eq!(run(&remove("first strike"), first, "Hill Giant"), (5, 5), "but not again");
    let double = "1 double strike";
    assert_eq!(run(&remove("double strike"), double, "Hill Giant"), (5, 5));
    assert_eq!(run(&put("first strike"), double, "Hill Giant"), (5, 8));
    assert_eq!(run(&put("double strike"), none, "Elvish Archers"), (2, 7), "a second time");
}

// [CR 702.3c, 702.4e, 702.7d, 702.19g]
#[test]
fn two_instances_are_redundant() {
    let blade = "Boros Swiftblade (1 double strike)";
    let mut s = fight(blade, "", &["Boros Swiftblade"], &[]);
    s.to(EndCombat);
    assert_eq!((s.life(B), damage_steps(&s)), (18, 2));
    let mut s = fight("Elvish Archers (1 first strike)", "", &["Elvish Archers"], &[]);
    s.to(EndCombat);
    assert_eq!((s.life(B), damage_steps(&s)), (18, 2));
    let block = [("Runeclaw Bear", "Stomper Cub")];
    let mut s = fight("Stomper Cub (1 trample)", "Runeclaw Bear", &["Stomper Cub"], &block);
    s.refuses(Answer::Divide(vec![1, 4]));
    s.divide(&[("Runeclaw Bear", 2), ("B", 3)]);
    assert_eq!(s.life(B), 17);
    // One effect is enough to get around two instances.
    let s = Scenario::new()
        .define(
            r#"[(name: "Bulwark", types: [Creature], subtypes: ["Wall"], power: 1,
                toughness: 1, abilities: [Keyword(Defender), Keyword(Defender)])]"#,
        )
        .battlefield(A, "Bulwark; Rolling Stones")
        .start(A, BeginCombat);
    assert_eq!(s.legal(), ["", "Bulwark"]);
}

// ---- Trample ----

// [CR 702.19a, 702.19b, 510.1e]
#[test]
fn trample() {
    let start = || {
        fight("Stomper Cub", "Runeclaw Bear", &["Stomper Cub"], &[("Runeclaw Bear", "Stomper Cub")])
    };
    let mut s = start();
    s.expects(A, Reason::CombatDamage);
    s.refuses(Answer::Divide(vec![1, 4]));
    s.refuses(Answer::Divide(vec![0, 5]));
    s.divide(&[("Runeclaw Bear", 2), ("B", 3)]);
    assert_eq!((s.life(B), s.names(B, Zone::Graveyard).len()), (17, 1));
    let mut s = start();
    s.divide(&[("Runeclaw Bear", 5)]);
    assert_eq!(s.life(B), 20, "none has to go through");
}

// It does nothing for a blocker. [CR 702.19a]
#[test]
fn trample_while_blocking() {
    let mut s = fight("Memnite", "Stomper Cub", &["Memnite"], &[("Stomper Cub", "Memnite")]);
    s.expects(A, Reason::Priority);
    assert_eq!((s.life(A), s.names(A, Zone::Graveyard).len()), (20, 1));
}

// The first example: what another attacker assigns to the blocker counts, whichever was
// declared first. Damage already there does as well. [CR 702.19b, 702.19b#1]
#[test]
fn lethal_damage_from_several() {
    let mut s = Scenario::new()
        .battlefield(A, "Craw Wurm (1 trample); Memnite")
        .battlefield(B, "Rumbling Baloth (damage 1); High Ground")
        .start(A, BeginCombat);
    s.attack(&["Craw Wurm", "Memnite"]);
    s.block(&[("Rumbling Baloth", "Craw Wurm"), ("Rumbling Baloth", "Memnite")]);
    s.to(CombatDamage).expects(A, Reason::CombatDamage);
    // Toughness 4, 1 damage, and 1 from Memnite.
    s.refuses(Answer::Divide(vec![1, 5]));
    s.answer(Answer::Divide(vec![2, 4]));
    s.expects(B, Reason::CombatDamage).divide(&[("Memnite", 4)]);
    assert_eq!((s.life(B), s.names(B, Zone::Graveyard).len()), (16, 1));
}

// Only the total has to be lethal, so either of two creatures with trample can leave part
// of it to the other. Then the other one has to do it. [CR 510.1e, 702.19b]
#[test]
fn lethal_damage_shared_by_two_with_trample() {
    let start = || {
        let mut s = Scenario::new()
            .battlefield(A, "Hill Giant (1 trample); Goblin Piker (3 +1/+1, 1 trample)")
            .battlefield(B, "Craw Wurm; High Ground")
            .start(A, BeginCombat);
        s.attack(&["Hill Giant", "Goblin Piker"]);
        s.block(&[("Craw Wurm", "Hill Giant"), ("Craw Wurm", "Goblin Piker")]);
        s.to(CombatDamage).expects(A, Reason::CombatDamage);
        s
    };
    // Toughness 4; the other one can assign up to 5.
    let mut s = start();
    s.answer(Answer::Divide(vec![0, 3])).expects(A, Reason::CombatDamage);
    s.refuses(Answer::Divide(vec![3, 2]));
    s.answer(Answer::Divide(vec![4, 1]));
    s.expects(B, Reason::CombatDamage).answer(Answer::Divide(vec![6, 0]));
    assert_eq!((s.life(B), s.names(B, Zone::Graveyard).len()), (16, 1));
    let mut s = start();
    s.answer(Answer::Divide(vec![2, 1])).refuses(Answer::Divide(vec![1, 4]));
    s.answer(Answer::Divide(vec![2, 3]));
    s.expects(B, Reason::CombatDamage).answer(Answer::Divide(vec![6, 0]));
    assert_eq!(s.life(B), 16);
    // If the first one assigns nothing beyond the blocker, the second is free not to.
    let mut s = start();
    s.answer(Answer::Divide(vec![3, 0])).refuses(Answer::Divide(vec![0, 5]));
    s.answer(Answer::Divide(vec![1, 4]));
    s.expects(B, Reason::CombatDamage).answer(Answer::Divide(vec![6, 0]));
    assert_eq!(s.life(B), 16);
}

// One damage is lethal with deathtouch. [CR 702.2c, 702.19b]
#[test]
fn trample_and_deathtouch() {
    let mut s = fight(
        "Stomper Cub (1 deathtouch)",
        "Craw Wurm; Hill Giant",
        &["Stomper Cub"],
        &[("Craw Wurm", "Stomper Cub"), ("Hill Giant", "Stomper Cub")],
    );
    s.refuses(Answer::Divide(vec![0, 0, 5]));
    s.divide(&[("Craw Wurm", 1), ("Hill Giant", 1), ("B", 3)]);
    assert_eq!((s.life(B), s.names(B, Zone::Graveyard).len()), (17, 2));
}

// Without creatures blocking it any more, all of it goes to the player; without trample,
// none. [CR 702.19d, 510.1c, 509.1h]
#[test]
fn the_blocker_is_gone() {
    for (attacker, life) in [("Stomper Cub", 15), ("Craw Wurm", 20)] {
        let mut s = Scenario::new()
            .hand(A, "Shock")
            .battlefield(A, &format!("{attacker}; Mountain"))
            .battlefield(B, "Memnite")
            .start(A, BeginCombat);
        s.attack(&[attacker]).block(&[("Memnite", attacker)]);
        s.cast_at(A, "Shock", "Memnite").resolve().to(EndCombat);
        assert_eq!(s.life(B), life, "{attacker}");
    }
}

/// Attack a planeswalker with 3 loyalty; one blocker if `blocked`.
fn at_a_planeswalker(attacker: &str, notes: &str, blocked: bool) -> Play {
    let mut s = Scenario::new()
        .define(
            r#"[(name: "Rusher", types: [Creature], power: 7, toughness: 7, abilities: [
                Keyword(TrampleOverPlaneswalkers),
            ])]"#,
        )
        .hand(A, "Murder")
        .battlefield(A, &format!("{attacker}{notes}; Memnite; 3 Swamp"))
        .battlefield(B, "Chandra Nalaar (3 loyalty); Runeclaw Bear")
        .start(A, BeginCombat);
    s.attack_at(&[(attacker, "Chandra Nalaar"), ("Memnite", "Chandra Nalaar")]);
    let blocks = [("Runeclaw Bear", attacker)];
    s.block(if blocked { &blocks } else { &[] });
    s
}

// [CR 510.1b, 306.8, 120.3c, 702.19b, 702.19f]
#[test]
fn trample_and_planeswalkers() {
    let mut s = at_a_planeswalker("Stomper Cub", "", true);
    s.to(CombatDamage).expects(A, Reason::CombatDamage);
    assert_eq!(s.candidates(), ["Runeclaw Bear", "Chandra Nalaar"]);
    s.divide(&[("Runeclaw Bear", 2), ("Chandra Nalaar", 3)]);
    assert_eq!((s.life(B), s.names(B, Zone::Battlefield).len()), (20, 0));
    let mut s = at_a_planeswalker("Stomper Cub", "", false);
    s.to(CombatDamage).expects(A, Reason::Priority);
    assert_eq!(s.life(B), 20, "none is left over for the player");
}

// The example: 1 loyalty is taken care of by the other attacker. (The only real card with
// this ability has others that come later.) [CR 702.19c, 702.19c#1]
#[test]
fn trample_over_planeswalkers() {
    let mut s = at_a_planeswalker("Rusher", "", false);
    s.to(CombatDamage).expects(A, Reason::CombatDamage);
    assert_eq!(s.candidates(), ["Chandra Nalaar", "B"]);
    s.refuses(Answer::Divide(vec![1, 6]));
    s.divide(&[("Chandra Nalaar", 2), ("B", 5)]);
    assert_eq!((s.life(B), s.names(B, Zone::Graveyard)), (15, vec!["Chandra Nalaar".into()]));
    let mut s = at_a_planeswalker("Rusher", "", true);
    s.to(CombatDamage);
    s.refuses(Answer::Divide(vec![1, 3, 3]));
    s.divide(&[("Runeclaw Bear", 2), ("Chandra Nalaar", 2), ("B", 3)]);
    assert_eq!(s.life(B), 17);
}

/// The planeswalker is dealt with before damage.
fn planeswalker_gone(attacker: &str) -> Play {
    let mut s = Scenario::new()
        .define(
            r#"[
                (name: "Rusher", types: [Creature], power: 7, toughness: 7, abilities: [
                    Keyword(TrampleOverPlaneswalkers),
                ]),
                (name: "Farewell", mana_cost: "{0}", types: [Instant], abilities: [
                    Spell(targets: [(what: [Type(Planeswalker)])], effects: [Destroy(Target(0))]),
                ]),
            ]"#,
        )
        .hand(A, "Farewell")
        .battlefield(A, attacker)
        .battlefield(B, "Chandra Nalaar (3 loyalty)")
        .start(A, BeginCombat);
    s.attack_at(&[(attacker, "Chandra Nalaar")]);
    s.cast_at(A, "Farewell", "Chandra Nalaar").resolve();
    s
}

// It goes on attacking, but nothing in particular. It could still be blocked.
// [CR 506.4c, 510.1b, 702.19e, 702.19f]
#[test]
fn the_planeswalker_is_gone() {
    for (attacker, life) in [("Hill Giant", 20), ("Stomper Cub", 20), ("Rusher", 13)] {
        let mut s = planeswalker_gone(attacker);
        let a = &s.game.turn().attackers[0];
        assert_eq!((a.target, a.defender), (None, B));
        s.to(DeclareBlockers).expects(B, Reason::Blockers);
        s.to(EndCombat);
        assert_eq!(s.life(B), life, "{attacker}");
    }
}

// [CR 510.1c]
#[test]
fn as_though_it_werent_blocked() {
    let start = || fight("Lone Wolf", "Memnite", &["Lone Wolf"], &[("Memnite", "Lone Wolf")]);
    let mut s = start();
    s.yes_no(A, Reason::AsUnblocked, true).to(EndCombat);
    assert_eq!((s.life(B), s.damage("Memnite"), s.damage("Lone Wolf")), (18, 0, 1));
    let mut s = start();
    s.yes_no(A, Reason::AsUnblocked, false).to(EndCombat);
    assert_eq!((s.life(B), s.names(B, Zone::Graveyard).len()), (20, 1));
    let s = fight("Lone Wolf", "", &["Lone Wolf"], &[]);
    assert_eq!(s.life(B), 18, "nothing to ask");
}
