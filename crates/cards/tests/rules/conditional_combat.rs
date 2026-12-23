//! Combat rules that apply only on a condition or to some creatures, and damage of several
//! creatures with trample. Each expectation is counted by hand. CR 508.1, 509.1, 510.1.

use Step::*;
use mtg_cards::scenario::*;

fn law(ability: &str) -> String {
    format!(r#"[(name: "Law", types: [Enchantment], abilities: [{ability}])]"#)
}
/// Applies only if the defending player controls an artifact.
const IF: &str = "only_if: Some(Exists([Type(Artifact), ControlledBy(Defender)]))";

fn attacks(ability: &str, theirs: &str) -> usize {
    Scenario::new()
        .define(&law(ability))
        .battlefield(A, "Hill Giant; Gray Ogre; Sol Ring (tapped); Law")
        .battlefield(B, theirs)
        .start(A, BeginCombat)
        .legal()
        .len()
}
fn blocks(ability: &str, theirs: &str) -> usize {
    let mut s = Scenario::new()
        .define(&law(ability))
        .battlefield(A, "Hill Giant; Gray Ogre; Law")
        .battlefield(B, &format!("Runeclaw Bear; Craw Wurm; {theirs}"))
        .start(A, BeginCombat);
    s.attack(&["Hill Giant", "Gray Ogre"]).legal().len()
}

// Four ways to attack with two creatures, less what the condition brings about.
// [CR 508.1c, 508.1d, 508.5]
#[test]
fn attacks_on_a_condition() {
    for (what, left) in [
        ("Cant(what: AttackMoreThan(n: 1)", 3),
        ("Cant(what: AttackWithout(what: [Type(Creature)])", 2),
        ("Must(what: Attack(what: [Type(Creature)])", 1),
        ("Must(what: AttackWithOne(who: Players)", 3),
        ("Must(what: AttackWithOne(who: Opponents)", 4),
        (r#"AttackCost(cost: [Mana("{1}")]"#, 1),
    ] {
        let ability = format!("{what}, {IF})");
        assert_eq!(attacks(&ability, ""), 4, "{what}");
        assert_eq!(attacks(&ability, "Sol Ring"), left, "{what}");
    }
    assert_eq!(attacks("Cant(what: AttackMoreThan(n: 1, whom: Some(Defender)))", ""), 3);
}

// Each of two creatures can block either of two, or none: nine ways.
// [CR 509.1b, 509.1c, 509.1d]
#[test]
fn blocks_on_a_condition() {
    for (what, left) in [
        ("Cant(what: BlockMoreThan(n: 1)", 5),
        ("Must(what: Block(what: [Type(Creature)])", 4),
        (r#"BlockCost(cost: [Mana("{1}")]"#, 1),
    ] {
        let ability = format!("{what}, {IF})");
        assert_eq!(blocks(&ability, ""), 9, "{what}");
        assert_eq!(blocks(&ability, "Sol Ring (tapped)"), left, "{what}");
    }
    // Only the Bear has to pay, or can block both.
    assert_eq!(blocks(r#"BlockCost(what: [Subtype("Bear")], cost: [Mana("{1}")])"#, ""), 3);
    assert_eq!(blocks(r#"MoreBlocks(what: [Subtype("Bear")], n: Some(1))"#, ""), 12);
}

// Only the creature it says. [CR 609.4, 702.3b]
#[test]
fn one_defender_can_attack() {
    let s = Scenario::new()
        .define(
            r#"[(name: "Restless Wall", types: [Creature], power: 1, toughness: 4, abilities: [
                Keyword(Defender), AttackAsThough(what: [This], lacks: Defender),
            ]), (name: "Dull Wall", types: [Creature], power: 1, toughness: 4, abilities: [
                Keyword(Defender),
            ])]"#,
        )
        .battlefield(A, "Restless Wall; Dull Wall")
        .start(A, BeginCombat);
    assert_eq!(s.legal(), ["", "Restless Wall"]);
}

// ---- Two creatures with trample ----

fn tramplers(blockers: &str, blocks: &[(&str, &str)]) -> Play {
    let mut s = Scenario::new()
        .define(
            r#"[
                (name: "First", types: [Creature], power: 5, toughness: 5, abilities: [Keyword(Trample)]),
                (name: "Second", types: [Creature], power: 3, toughness: 3, abilities: [Keyword(Trample)]),
                (name: "Rampart", types: [Creature], power: 0, toughness: 6),
                (name: "Fence", types: [Creature], power: 0, toughness: 3),
                (name: "Hedge", types: [Creature], power: 0, toughness: 3),
            ]"#,
        )
        .battlefield(A, "First; Second")
        .battlefield(B, &format!("High Ground; {blockers}"))
        .start(A, BeginCombat);
    s.attack(&["First", "Second"]).block(blocks).to(CombatDamage);
    s
}

// Together they have to assign it 6. The second one can do 3 of that, and then has to.
// [CR 510.1e, 702.19b]
#[test]
fn two_tramplers_blocked_by_one() {
    let mut s = tramplers("Rampart", &[("Rampart", "First"), ("Rampart", "Second")]);
    s.expects(A, Reason::CombatDamage);
    s.refuses(Answer::Divide(vec![2, 3]));
    s.answer(Answer::Divide(vec![3, 2])).expects(A, Reason::CombatDamage);
    s.refuses(Answer::Divide(vec![2, 1]));
    s.refuses(Answer::Divide(vec![0, 3]));
    s.answer(Answer::Divide(vec![3, 0]));
    assert_eq!((s.life(B), s.names(B, Zone::Graveyard)), (18, vec!["Rampart".into()]));
}

// The second one can't assign lethal damage to both of them. [CR 510.1e, 702.19b]
#[test]
fn two_tramplers_blocked_by_two() {
    let blocks = [("Fence", "First"), ("Fence", "Second"), ("Hedge", "First"), ("Hedge", "Second")];
    let mut s = tramplers("Fence; Hedge", &blocks);
    s.refuses(Answer::Divide(vec![0, 0, 5]));
    s.refuses(Answer::Divide(vec![1, 1, 3]));
    s.answer(Answer::Divide(vec![0, 3, 2])).answer(Answer::Divide(vec![3, 0, 0])).to(EndCombat);
    assert_eq!((s.life(B), s.names(B, Zone::Graveyard).len()), (18, 2));
}

// What the first one passed over has to get its lethal damage from the other, which could
// otherwise assign its damage to its own two blockers as it likes. [CR 510.1e, 702.19b]
#[test]
fn relying_on_the_second_trampler() {
    let start = || {
        let blocks = [("Rampart", "First"), ("Rampart", "Second"), ("Fence", "Second")];
        tramplers("Rampart; Fence", &blocks)
    };
    let mut s = start();
    s.answer(Answer::Divide(vec![3, 2]));
    s.refuses(Answer::Divide(vec![2, 1, 0]));
    s.refuses(Answer::Divide(vec![0, 3, 0]));
    s.answer(Answer::Divide(vec![3, 0, 0])).to(EndCombat);
    assert_eq!((s.life(B), s.names(B, Zone::Graveyard)), (18, vec!["Rampart".into()]));
    let mut s = start();
    s.answer(Answer::Divide(vec![5, 0])).answer(Answer::Divide(vec![0, 3, 0])).to(EndCombat);
    assert_eq!((s.life(B), s.names(B, Zone::Graveyard)), (20, vec!["Fence".into()]));
}

// Deathtouch that is still to come makes 1 enough. [CR 702.2c, 702.19b]
#[test]
fn a_trampler_before_deathtouch() {
    let mut s = Scenario::new()
        .battlefield(A, "Stomper Cub; Typhoid Rats")
        .battlefield(B, "Craw Wurm; High Ground")
        .start(A, BeginCombat);
    s.attack(&["Stomper Cub", "Typhoid Rats"]);
    s.block(&[("Craw Wurm", "Stomper Cub"), ("Craw Wurm", "Typhoid Rats")]).to(CombatDamage);
    s.answer(Answer::Divide(vec![0, 5]));
    assert_eq!(s.decision().reason, Reason::CombatDamage); // The Wurm's own damage.
    s.divide(&[("Stomper Cub", 6)]).to(EndCombat);
    assert_eq!((s.life(B), s.names(B, Zone::Graveyard)), (15, vec!["Craw Wurm".into()]));
}

// Without trample, there is nothing to keep to. [CR 510.1c]
#[test]
fn a_plain_division() {
    let mut s = Scenario::new()
        .battlefield(A, "Hill Giant")
        .battlefield(B, "Runeclaw Bear; Memnite")
        .start(A, BeginCombat);
    s.attack(&["Hill Giant"]);
    s.block(&[("Runeclaw Bear", "Hill Giant"), ("Memnite", "Hill Giant")]).to(CombatDamage);
    let Kind::Divide { ranks, .. } = &s.decision().kind else { panic!() };
    assert!(ranks.is_empty());
    s.answer(Answer::Divide(vec![0, 3]));
    let none = |e: &Event| matches!(e, Event::Damage { amount: 0, .. });
    assert!(!s.batches().flatten().any(none));
    assert_eq!(s.names(B, Zone::Graveyard), ["Memnite"]);
}

// Of the four damage it takes, only one was needed because of deathtouch; and exactly
// lethal damage isn't excess damage. [CR 120.10, 702.2c]
#[test]
fn excess_damage_of_two_sources() {
    let run = |mine: &[&str], life| {
        let mut s = Scenario::new()
            .define(
                r#"[(name: "Watcher", types: [Enchantment], abilities: [Triggered(
                    when: Excess(what: [Type(Creature)]),
                    body: (effects: [GainLife(who: You, amount: Sum([TriggeringAmount, N(10)]))]),
                )])]"#,
            )
            .define(r#"[(name: "Rampart", types: [Creature], power: 0, toughness: 5), (name: "Law", types: [Enchantment], abilities: [MoreBlocks(what: [Type(Creature)])])]"#)
            .battlefield(A, "Typhoid Rats; Hill Giant; Gray Ogre; Watcher")
            .battlefield(B, "Rampart; Law")
            .start(A, BeginCombat);
        let blocks: Vec<_> = mine.iter().map(|a| ("Rampart", *a)).collect();
        s.attack(mine).block(&blocks).to(EndCombat);
        assert_eq!(s.life(A), life);
    };
    run(&["Typhoid Rats", "Hill Giant"], 33);
    run(&["Hill Giant", "Typhoid Rats"], 33);
    run(&["Hill Giant", "Gray Ogre"], 20);
}

// It isn't attacking then, so nobody is asked what it attacks. [CR 508.4a]
#[test]
fn entering_attacking_outside_combat() {
    let mut s = Scenario::new()
        .define(
            r#"[(name: "Gate", types: [Artifact], abilities: [Activated(cost: [Mana("{0}")], body: (
                effects: [Move(what: All([In(Hand), OwnedBy(You)]), to: Battlefield, combat: Some(Attacking()))],
            ))])]"#,
        )
        .battlefield(A, "Gate")
        .battlefield(B, "Chandra Nalaar (3 loyalty)")
        .hand(A, "Hill Giant")
        .start(A, PrecombatMain);
    s.activate("Gate").resolve().expects(A, Reason::Priority);
    let giant = s.game.object(s.permanent("Hill Giant")).unwrap();
    assert!(s.game.turn().attackers.is_empty() && giant.protector.is_none());
}

// An Aura from a hand that can't enchant anything stays there, as the same object.
// [CR 303.4g]
#[test]
fn an_aura_stays_in_hand() {
    let mut s = Scenario::new()
        .define(
            r#"[(name: "Gate", types: [Artifact], abilities: [Activated(cost: [Mana("{0}")], body: (
                effects: [Move(what: All([In(Hand), OwnedBy(You)]), to: Battlefield)],
            ))])]"#,
        )
        .battlefield(A, "Gate")
        .hand(A, "Holy Strength")
        .start(A, PrecombatMain);
    let aura = s.find(Zone::Hand, A, "Holy Strength");
    s.activate("Gate").resolve();
    assert_eq!(s.find(Zone::Hand, A, "Holy Strength"), aura);
}
