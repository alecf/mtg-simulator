//! Counters on permanents and players. CR 122, 107.6, 107.14, 104.3d.

use Step::*;
use mtg_cards::scenario::*;

fn count(s: &Play, name: &str, kind: &str) -> u32 {
    on(s, s.permanent(name).into(), kind)
}
fn on(s: &Play, e: Entity, kind: &str) -> u32 {
    s.game.counters(e).get(&CounterKind::new(kind)).copied().unwrap_or(0)
}
fn size(s: &Play, name: &str) -> (i32, i32) {
    let c = s.game.chars(s.permanent(name));
    (c.power.unwrap(), c.toughness.unwrap())
}

// [CR 122.1, 122.1a]
#[test]
fn power_and_toughness() {
    let mut s = Scenario::new()
        .hand(A, "2 Battlegrowth")
        .battlefield(A, "2 Forest; Runeclaw Bear; Hill Giant (2 -1/-1)")
        .start(A, PrecombatMain);
    assert_eq!(size(&s, "Hill Giant"), (1, 1));
    s.cast_at(A, "Battlegrowth", "Runeclaw Bear").resolve();
    assert_eq!((size(&s, "Runeclaw Bear"), count(&s, "Runeclaw Bear", "+1/+1")), ((3, 3), 1));
    s.cast_at(A, "Battlegrowth", "Runeclaw Bear").resolve();
    assert_eq!(size(&s, "Runeclaw Bear"), (4, 4));
}

// A +1/+1 and a -1/-1 counter are removed together. [CR 122.3, 704.5q]
#[test]
fn opposite_counters() {
    let mut s = Scenario::new()
        .hand(A, "Battlegrowth")
        .battlefield(A, "Forest; Hill Giant (2 -1/-1)")
        .start(A, PrecombatMain);
    s.cast_at(A, "Battlegrowth", "Hill Giant").resolve();
    assert_eq!((count(&s, "Hill Giant", "+1/+1"), count(&s, "Hill Giant", "-1/-1")), (0, 1));
    assert_eq!(size(&s, "Hill Giant"), (2, 2));
}

// A creature with toughness 0 dies without being destroyed. [CR 704.5f, 122.1a]
#[test]
fn toughness_zero() {
    let mut s = Scenario::new().battlefield(A, "Devoted Druid (1 -1/-1)").start(A, PrecombatMain);
    s.activate("Devoted Druid");
    // It is gone before the ability resolves.
    assert_eq!(s.names(A, Zone::Graveyard), ["Devoted Druid"]);
    assert_eq!(s.stack(), ["Devoted Druid ability"]);
    s.resolve().expects(A, Reason::Priority);
}

// Putting a counter on it is a cost, paid before the ability resolves. [CR 118.1, 122.1]
#[test]
fn a_counter_as_a_cost() {
    let mut s = Scenario::new().battlefield(A, "Devoted Druid").start(A, PrecombatMain);
    s.activate_nth("Devoted Druid", 1).activate("Devoted Druid");
    assert_eq!((s.tapped("Devoted Druid"), size(&s, "Devoted Druid")), (true, (-1, 1)));
    s.resolve();
    assert!(!s.tapped("Devoted Druid"));
}

// Keyword counters give the keyword. [CR 122.1b]
#[test]
fn keyword_counters() {
    let mut s = Scenario::new()
        .battlefield(A, "Hill Giant (1 flying); Goblin Piker (sick, 1 haste)")
        .battlefield(B, "Runeclaw Bear; Wind Drake; Craw Wurm (1 reach)")
        .start(A, PrecombatMain);
    s.attack(&["Hill Giant", "Goblin Piker"]);
    let giant = s.permanent("Hill Giant");
    s.to(DeclareBlockers);
    let Kind::Block { blockers } = &s.decision().kind else { panic!() };
    let can: Vec<_> = blockers.iter().map(|(b, of)| (s.name(*b), of.contains(&giant))).collect();
    let expected = [("Runeclaw Bear", false), ("Wind Drake", true), ("Craw Wurm", true)];
    assert_eq!(can, expected.map(|(n, x)| (n.to_string(), x)));
}

// Counters don't go along to another zone. [CR 122.2, 400.7]
#[test]
fn counters_are_lost_with_a_change_of_zones() {
    let mut s = Scenario::new()
        .hand(A, "Unsummon")
        .battlefield(A, "Island; Runeclaw Bear (2 +1/+1); 2 Forest")
        .start(A, PrecombatMain);
    s.cast_at(A, "Unsummon", "Runeclaw Bear").resolve();
    s.cast_and_resolve(A, "Runeclaw Bear");
    assert_eq!((count(&s, "Runeclaw Bear", "+1/+1"), size(&s, "Runeclaw Bear")), (0, (2, 2)));
}

// [CR 122.5]
#[test]
fn moving_all_counters() {
    let mut s = Scenario::new()
        .hand(A, "Fate Transfer")
        .battlefield(A, "2 Island; Runeclaw Bear (2 +1/+1, 1 charge); Hill Giant")
        .start(A, PrecombatMain);
    s.begin_cast(A, "Fate Transfer").target(&["Runeclaw Bear"]);
    assert_eq!(s.candidates(), ["Hill Giant"], "another creature");
    s.target(&["Hill Giant"]).pay().resolve();
    assert!(s.game.counters(s.permanent("Runeclaw Bear").into()).is_empty());
    assert_eq!((count(&s, "Hill Giant", "+1/+1"), count(&s, "Hill Giant", "charge")), (2, 1));
    assert_eq!((size(&s, "Runeclaw Bear"), size(&s, "Hill Giant")), ((2, 2), (5, 5)));
}

// If the second creature is gone, the first keeps its counters. [CR 122.5, 608.2b]
#[test]
fn counters_with_nowhere_to_go() {
    let mut s = Scenario::new()
        .hand(A, "Bioshift")
        .hand(B, "Shock")
        .battlefield(A, "Forest; Craw Wurm (2 +1/+1); Runeclaw Bear")
        .battlefield(B, "Mountain; Hill Giant")
        .start(A, PrecombatMain);
    s.begin_cast(A, "Bioshift").target(&["Craw Wurm"]);
    assert_eq!(s.candidates(), ["Runeclaw Bear"], "with the same controller");
    s.target(&["Runeclaw Bear"]).pay();
    s.cast_at(B, "Shock", "Runeclaw Bear").resolve();
    s.pass().pass().expects(A, Reason::Amount).answer(Answer::Number(2));
    assert_eq!(count(&s, "Craw Wurm", "+1/+1"), 2);
}

// "Any number" may be zero, and no more than there are. [CR 107.1c, 122.5]
#[test]
fn moving_any_number() {
    for n in 0..=2 {
        let mut s = Scenario::new()
            .hand(A, "Bioshift")
            .battlefield(A, "Forest; Craw Wurm (2 +1/+1); Runeclaw Bear")
            .start(A, PrecombatMain);
        s.begin_cast(A, "Bioshift").target(&["Craw Wurm"]).target(&["Runeclaw Bear"]).pay();
        s.pass().pass().expects(A, Reason::Amount);
        assert_eq!(s.decision().kind, Kind::Number { min: 0, max: 2 });
        s.answer(Answer::Number(n));
        let now = (count(&s, "Craw Wurm", "+1/+1"), count(&s, "Runeclaw Bear", "+1/+1"));
        assert_eq!(now, (2 - n, n));
    }
}

// The counters a creature had when it died are put on another one: as many of
// each kind, even though the originals no longer exist. [CR 122.8, 122.2, 603.10a]
#[test]
fn counters_of_something_that_died() {
    let mut s = Scenario::new()
        .hand(A, "2 Shock")
        .battlefield(A, "2 Mountain; Buzzard-Wasp Colony; Memnite (1 +1/+1, 3 charge); Eager Cadet")
        .start(A, PrecombatMain);
    s.cast_at(A, "Shock", "Eager Cadet").resolve();
    assert!(s.stack().is_empty(), "it had no counters");
    s.cast_at(A, "Shock", "Memnite").resolve();
    assert_eq!(s.stack(), ["Buzzard-Wasp Colony ability"]);
    s.resolve();
    let of = |kind| count(&s, "Buzzard-Wasp Colony", kind);
    assert_eq!((of("+1/+1"), of("charge")), (1, 3));
}

// Any kind of counter from any permanent, chosen when paying. [CR 118.3, 601.2h, 602.2b]
#[test]
fn removing_a_counter_as_a_cost() {
    let mut s = Scenario::new()
        .battlefield(A, "Power Conduit; Hill Giant (1 -1/-1, 1 charge); Memnite")
        .battlefield(B, "Runeclaw Bear (1 +1/+1)")
        .start(A, PrecombatMain);
    s.activate("Power Conduit").mode(1).target(&["Hill Giant"]).expects(A, Reason::PayCost);
    // The opponent's counters aren't offered.
    let on = s.permanent("Hill Giant");
    assert_eq!(s.options(), [0, 1].map(|kind| Choice::Counter { on, kind }));
    s.choose(Choice::Counter { on, kind: 0 });
    assert_eq!((count(&s, "Hill Giant", "-1/-1"), count(&s, "Hill Giant", "charge")), (0, 1));
    s.resolve();
    assert_eq!(size(&s, "Hill Giant"), (4, 4));
}

// [CR 118.3]
#[test]
fn no_counter_to_remove() {
    let s = Scenario::new()
        .battlefield(A, "Ion Storm; Memnite (1 -1/-1); 2 Mountain; Power Conduit")
        .start(A, PrecombatMain);
    assert!(!s.can_activate("Ion Storm"), "that isn't the right kind");
    let mut s = Scenario::new()
        .battlefield(A, "Ion Storm (1 charge); Hill Giant; 2 Mountain")
        .start(A, PrecombatMain);
    s.activate("Ion Storm").target(&["B"]).pay().resolve();
    assert_eq!((s.life(B), count(&s, "Ion Storm", "charge")), (18, 0));
    assert!(!s.can_activate("Ion Storm"));
}

// "Whenever you put one or more counters" triggers once however many there are.
// [CR 122.6, 603.2c]
#[test]
fn counters_being_put() {
    let mut s = Scenario::new()
        .hand(A, "Angel's Mercy")
        .hand(B, "Battlegrowth")
        .library(A, "3 Forest")
        .battlefield(A, "4 Plains; Exemplar of Light")
        .battlefield(B, "Forest")
        .start(A, PrecombatMain);
    // Bob puts this one, not Alice.
    s.cast_at(B, "Battlegrowth", "Exemplar of Light").resolve();
    assert!(s.stack().is_empty());
    s.cast_and_resolve(A, "Angel's Mercy").resolve();
    assert_eq!(s.stack(), ["Exemplar of Light ability"]);
    s.resolve();
    assert_eq!((s.names(A, Zone::Hand).len(), size(&s, "Exemplar of Light")), (1, (5, 5)));
}

// "When the fourth counter is put on": when there were fewer than four before and
// at least four after. [CR 122.7, 603.12]
#[test]
fn the_nth_counter() {
    let mut s = Scenario::new()
        .hand(A, "2 Shock")
        .battlefield(A, "2 Mountain; Death to Our Enemies (2 plan)")
        .battlefield(B, "Hill Giant")
        .start(A, PrecombatMain);
    s.cast_at(A, "Shock", "B").resolve();
    assert_eq!((count(&s, "Death to Our Enemies", "plan"), s.stack().len()), (3, 1));
    s.resolve().cast_at(A, "Shock", "B").resolve();
    assert_eq!(s.stack(), ["Shock", "Death to Our Enemies ability"]);
    s.resolve();
    assert_eq!(s.names(A, Zone::Graveyard), ["Shock", "Death to Our Enemies"]);
    s.expects(A, Reason::Targets)
        .target(&["B", "Hill Giant"])
        .divide(&[("B", 4), ("Hill Giant", 3)]);
    s.resolve();
    assert_eq!((s.life(B), s.names(B, Zone::Graveyard)), (14, vec!["Hill Giant".to_string()]));
    assert_eq!(s.names(A, Zone::Battlefield).iter().filter(|n| *n == "Treasure Token").count(), 2);
}

// ---- Players ----

// [CR 104.3d, 122.1f, 704.5c]
#[test]
fn ten_poison_counters() {
    for had in [8, 9] {
        let mut s = Scenario::new()
            .hand(A, "Prologue to Phyresis")
            .library(A, "Forest")
            .counters(B, had, "poison")
            .battlefield(A, "2 Island")
            .start(A, PrecombatMain);
        s.cast_and_resolve(A, "Prologue to Phyresis");
        assert_eq!(on(&s, B.into(), "poison"), had + 1);
        let won = (had == 9).then_some(GameResult::Win(A));
        assert_eq!(s.game.result(), won.as_ref());
        assert_eq!(s.game.player(B).lost, (had == 9).then_some(LossReason::Poison));
    }
}

// Poison counters are not damage, and "that much" is the number lost.
// [CR 122.1, 608.2c, 608.2h]
#[test]
fn losing_poison_counters() {
    let mut s = Scenario::new()
        .hand(A, "Leeches")
        .counters(A, 7, "poison")
        .battlefield(A, "3 Plains")
        .start(A, PrecombatMain);
    s.cast_at(A, "Leeches", "A").resolve();
    assert_eq!((on(&s, A.into(), "poison"), s.life(A)), (0, 13));
}

// [CR 107.14, 122.1, 118.3]
#[test]
fn energy() {
    let mut s = Scenario::new()
        .hand(A, "Aether Hub; Tune the Narrative")
        .library(A, "2 Forest")
        .battlefield(A, "Island")
        .start(A, PrecombatMain);
    s.play_land(A, "Aether Hub").resolve();
    assert_eq!(on(&s, A.into(), "energy"), 1);
    s.activate("Island").begin_cast(A, "Tune the Narrative").spend().resolve();
    assert_eq!(on(&s, A.into(), "energy"), 3);
    s.activate_nth("Aether Hub", 1).choose(Choice::Mana(ManaType::Green));
    assert_eq!((on(&s, A.into(), "energy"), s.mana(A)), (2, vec![ManaType::Green]));

    // Without energy only the other ability can be used.
    let s = Scenario::new().battlefield(A, "Aether Hub").start(A, PrecombatMain);
    let hub = s.permanent("Aether Hub");
    let of = |c: &&Choice| matches!(c, Choice::Activate { obj, .. } if *obj == hub);
    assert_eq!(s.options().iter().filter(of).count(), 1);
}

// ---- {Q} ----

// It must be tapped, and not be summoning sick. [CR 107.6, 302.6]
#[test]
fn the_untap_symbol() {
    let start = |pili: &str| {
        Scenario::new().battlefield(A, &format!("2 Forest; {pili}")).start(A, PrecombatMain)
    };
    assert!(!start("Pili-Pala").can_activate("Pili-Pala"));
    assert!(!start("Pili-Pala (tapped, sick)").can_activate("Pili-Pala"));
    let mut s = start("Pili-Pala (tapped)");
    s.activate("Forest").activate("Forest#2").activate("Pili-Pala").spend();
    s.choose(Choice::Mana(ManaType::Blue));
    // A mana ability, though it doesn't tap.
    assert_eq!((s.mana(A), s.tapped("Pili-Pala")), (vec![ManaType::Blue], false));
}

// The counters are gone with the source, so as many new ones are put. (No real card was
// found with such an ability.) [CR 122.9, 122.8]
#[test]
fn counters_of_something_sacrificed_to_pay() {
    let mut s = Scenario::new()
        .define(
            r#"[(name: "Legacy", types: [Artifact], abilities: [
                Activated(cost: [Sacrifice(what: [This])], body: (
                    targets: [(what: [Type(Creature)])],
                    effects: [SameCounters(of: This, on: Target(0))],
                )),
            ])]"#,
        )
        .battlefield(A, "Legacy (2 +1/+1, 1 charge); Memnite (1 +1/+1)")
        .start(A, PrecombatMain);
    s.activate("Legacy").target(&["Memnite"]).pay().resolve();
    let memnite = s.game.object(s.permanent("Memnite")).unwrap();
    let counters: Vec<_> = memnite.counters.values().copied().collect();
    assert_eq!(counters, [3, 1]);
}
