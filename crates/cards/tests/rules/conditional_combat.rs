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

// Any split that leaves the second one enough to finish both is legal: each needs 3, and there are
// 8 in all. [CR 510.1e, 702.19b]
#[test]
fn two_tramplers_share_two_blockers() {
    let blocks = [("Fence", "First"), ("Fence", "Second"), ("Hedge", "First"), ("Hedge", "Second")];
    for (first, second) in [
        ([3, 0, 2], [0, 3, 0]),
        ([1, 2, 2], [2, 1, 0]),
        ([2, 1, 2], [1, 2, 0]),
        ([0, 3, 2], [3, 0, 0]),
    ] {
        let mut s = tramplers("Fence; Hedge", &blocks);
        s.answer(Answer::Divide(first.to_vec()));
        s.answer(Answer::Divide(second.to_vec())).to(EndCombat);
        assert_eq!((s.life(B), s.names(B, Zone::Graveyard).len()), (18, 2), "{first:?}");
    }
}

/// What attacks in `every_shared_division`: power, deathtouch, and which of the blockers block it.
type Trampler = (i32, bool, &'static [usize]);

/// Attackers with trample and blockers with these toughnesses. If there is a planeswalker, with
/// this much loyalty, they attack that and have trample over planeswalkers.
fn trampling(attackers: &[Trampler], blockers: &[i32], loyalty: Option<u32>) -> Play {
    let word = if loyalty.is_some() { "TrampleOverPlaneswalkers" } else { "Trample" };
    let mut cards = String::new();
    for (i, (power, deathtouch, _)) in attackers.iter().enumerate() {
        let more = if *deathtouch { ", Keyword(Deathtouch)" } else { "" };
        cards += &format!(
            r#"(name: "Attacker {i}", types: [Creature], power: {power}, toughness: 9,
                abilities: [Keyword({word}){more}]),"#
        );
    }
    for (i, toughness) in blockers.iter().enumerate() {
        cards += &format!(
            r#"(name: "Blocker {i}", types: [Creature], power: 0, toughness: {toughness}, abilities: [
                MoreBlocks(what: [This])]),"#
        );
    }
    let list =
        |what: &str, n: usize| (0..n).map(|i| format!("{what} {i}")).collect::<Vec<_>>().join("; ");
    let walker = loyalty.map_or(String::new(), |n| format!("; Chandra Nalaar ({n} loyalty)"));
    let mut s = Scenario::new()
        .define(&format!("[{cards}]"))
        .battlefield(A, &list("Attacker", attackers.len()))
        .battlefield(B, &format!("{}{walker}", list("Blocker", blockers.len())))
        .start(A, BeginCombat);
    let at = if loyalty.is_some() { "Chandra Nalaar" } else { "B" };
    let names: Vec<_> = (0..attackers.len()).map(|i| format!("Attacker {i}")).collect();
    s.attack_at(&names.iter().map(|n| (&**n, at)).collect::<Vec<_>>());
    let pairs: Vec<_> = attackers.iter().zip(&names).collect();
    let pairs =
        pairs.iter().flat_map(|(a, n)| a.2.iter().map(move |b| (format!("Blocker {b}"), n)));
    let pairs: Vec<_> = pairs.collect();
    s.block(&pairs.iter().map(|(b, a)| (&**b, &****a)).collect::<Vec<_>>()).to(CombatDamage);
    s
}

/// All ways to divide `total` among `n`.
fn divisions(total: u32, n: usize) -> Vec<Vec<u32>> {
    if n == 1 {
        return vec![vec![total]];
    }
    let rest = |x| divisions(total - x, n - 1).into_iter().map(move |v| [vec![x], v].concat());
    (0..=total).flat_map(rest).collect()
}

/// The divisions that can be built from picks.
fn picked(d: &Decision) -> Vec<Vec<u32>> {
    let (mut out, mut todo) = (vec![], vec![vec![]]);
    while let Some(picks) = todo.pop() {
        match d.next(&picks) {
            Next::Done(Answer::Divide(v)) => out.push(v),
            Next::Done(a) => panic!("{a:?}"),
            Next::Pick(options) => {
                todo.extend((0..options.len()).map(|i| [&picks[..], &[i]].concat()));
            }
        }
    }
    out.sort();
    out
}

/// What the attackers can assign together, one after the other. Each of them has to be able to
/// go on from whatever was accepted before.
fn accepted(s: &Play, so_far: Vec<(String, Vec<u32>)>, out: &mut Vec<Vec<(String, Vec<u32>)>>) {
    let d = match s.game.decision() {
        Some(d) if d.reason == Reason::CombatDamage => d,
        _ => {
            let mut all = so_far;
            all.sort();
            return out.push(all);
        }
    };
    let Kind::Divide { total, among, .. } = &d.kind else { panic!() };
    let all = divisions(*total, among.len()).into_iter();
    let legal: Vec<_> = all.filter(|v| d.check(&Answer::Divide(v.clone())).is_ok()).collect();
    assert!(!legal.is_empty(), "nothing is legal after {so_far:?}");
    assert_eq!(picked(d), legal, "after {so_far:?}");
    for v in legal {
        let mut next = s.clone();
        next.answer(Answer::Divide(v.clone()));
        accepted(&next, [&so_far[..], &[(s.name(d.about.unwrap()), v)]].concat(), out);
    }
}

// What is accepted, compared with all assignments of which the total keeps to the rule: whoever
// assigns damage beyond something needs that to be assigned lethal damage by all of them together.
// [CR 510.1e, 702.19b, 702.19c, 702.2c]
#[test]
fn every_shared_division() {
    let boards: &[(&[Trampler], &[i32], Option<u32>)] = &[
        (&[(5, false, &[0, 1]), (3, false, &[0, 1])], &[3, 3], None),
        (&[(3, false, &[0, 1]), (5, false, &[0, 1])], &[2, 4], None),
        (&[(4, false, &[0, 1]), (3, false, &[1, 2])], &[2, 3, 2], None),
        (&[(4, false, &[0]), (3, false, &[0, 1])], &[3, 3], None),
        // Not enough for both, however they do it.
        (&[(3, false, &[0, 1]), (2, false, &[0, 1])], &[4, 4], None),
        // Deathtouch on the first, the second, and both.
        (&[(3, true, &[0, 1]), (3, false, &[0, 1])], &[3, 4], None),
        (&[(4, false, &[0, 1]), (1, true, &[0, 1])], &[3, 3], None),
        (&[(4, false, &[0, 1, 2]), (2, true, &[0, 1, 2])], &[2, 3, 2], None),
        (&[(2, true, &[0, 1]), (1, true, &[0, 1])], &[3, 3], None),
        // Three of them.
        (&[(3, false, &[0, 1]), (2, false, &[1, 2]), (3, false, &[0, 2])], &[2, 2, 2], None),
        (&[(3, false, &[0, 1]), (2, false, &[0, 1]), (2, true, &[0, 1])], &[3, 4], None),
        // A planeswalker, that the second can only get to beyond its blocker.
        (&[(4, false, &[]), (3, false, &[0])], &[2], Some(3)),
        (&[(4, false, &[0]), (3, false, &[0, 1])], &[2, 1], Some(3)),
        (&[(3, true, &[0]), (4, false, &[0])], &[3], Some(2)),
        (&[(4, false, &[0]), (3, true, &[0, 1])], &[3, 3], Some(2)),
    ];
    for (attackers, blockers, loyalty) in boards {
        let mut found = vec![];
        accepted(&trampling(attackers, blockers, *loyalty), vec![], &mut found);
        found.sort();
        // Blockers, then the planeswalker, then the player.
        let of = |a: &Trampler| divisions(a.0 as u32, a.2.len() + 1 + loyalty.iter().count());
        let mut all: Vec<Vec<Vec<u32>>> = vec![vec![]];
        for a in *attackers {
            let each = of(a);
            let longer = |v: Vec<Vec<u32>>| {
                each.iter().map(|x| [&v[..], std::slice::from_ref(x)].concat()).collect::<Vec<_>>()
            };
            all = all.into_iter().flat_map(longer).collect();
        }
        let legal = |v: &Vec<Vec<u32>>| {
            let lethal = |b: usize| {
                let hit = attackers.iter().zip(v).filter_map(|(a, v)| {
                    let i = a.2.iter().position(|x| *x == b)?;
                    Some((v[i], a.1))
                });
                let hit: Vec<_> = hit.collect();
                hit.iter().any(|(n, deathtouch)| *n > 0 && *deathtouch)
                    || hit.iter().map(|x| x.0).sum::<u32>() >= blockers[b] as u32
            };
            attackers.iter().zip(v).all(|(a, given)| {
                let beyond: u32 = given[a.2.len()..].iter().sum();
                let walker = attackers.iter().zip(v).map(|(a, v)| v[a.2.len()]).sum::<u32>();
                let through = loyalty.is_some() && *given.last().unwrap() > 0;
                (beyond == 0 || a.2.iter().all(|b| lethal(*b)))
                    && (!through || loyalty.is_some_and(|n| walker >= n))
            })
        };
        let name = |v: Vec<Vec<u32>>| -> Vec<_> {
            v.into_iter().enumerate().map(|(i, v)| (format!("Attacker {i}"), v)).collect()
        };
        let mut expected: Vec<_> = all.into_iter().filter(legal).map(name).collect();
        expected.sort();
        assert_eq!(found, expected, "{attackers:?} {blockers:?} {loyalty:?}");
    }
}

// The second one has to deal with its own blocker before it gets to the planeswalker, so only 1 of
// its 3 damage can be relied on for that. [CR 510.1e, 702.19c]
#[test]
fn relying_on_one_that_is_blocked() {
    let mut s = trampling(&[(4, false, &[]), (3, false, &[0])], &[2], Some(3));
    s.refuses(Answer::Divide(vec![1, 3]));
    s.answer(Answer::Divide(vec![2, 2])).answer(Answer::Divide(vec![2, 1, 0])).to(EndCombat);
    assert_eq!((s.life(B), s.names(B, Zone::Graveyard).len()), (18, 2));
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
