//! Keyword abilities. CR 702.

use Step::*;
use mtg_cards::scenario::*;

/// What this creature may block.
fn may_block(s: &Play, blocker: &str) -> Vec<String> {
    let Kind::Block { blockers } = &s.decision().kind else { panic!("{:?}", s.decision()) };
    let b = blockers.iter().find(|(b, _)| *b == s.permanent(blocker));
    b.map(|(_, can)| can.iter().map(|a| s.name(*a)).collect()).unwrap_or_default()
}

// [CR 702.9a, 702.9b, 702.17a, 702.17b]
#[test]
fn flying_and_reach() {
    let mut s = Scenario::new()
        .battlefield(A, "Wind Drake; Hill Giant")
        .battlefield(B, "Serra Angel; Giant Spider; Craw Wurm")
        .start(A, PrecombatMain);
    s.attack(&["Wind Drake", "Hill Giant"]);
    while s.decision().reason != Reason::Blockers {
        s.pass();
    }
    assert_eq!(may_block(&s, "Serra Angel"), ["Wind Drake", "Hill Giant"]);
    assert_eq!(may_block(&s, "Giant Spider"), ["Wind Drake", "Hill Giant"]);
    assert_eq!(may_block(&s, "Craw Wurm"), ["Hill Giant"]);
    let (wurm, drake) = (s.permanent("Craw Wurm"), s.permanent("Wind Drake"));
    s.refuses(Answer::Block(vec![(wurm, drake)]));
}

// [CR 702.3a, 702.3b, 702.10a, 702.10b, 302.6]
#[test]
fn defender_and_haste() {
    let s = Scenario::new()
        .battlefield(A, "Wall of Wood; Raging Goblin (sick); Hill Giant (sick); Memnite")
        .start(A, PrecombatMain);
    assert_eq!(s.can_attack(), ["Raging Goblin", "Memnite"]);
}

// [CR 702.20a, 702.20b, 508.1f]
#[test]
fn vigilance() {
    let mut s = Scenario::new().battlefield(A, "Serra Angel; Hill Giant").start(A, PrecombatMain);
    s.attack(&["Serra Angel", "Hill Giant"]);
    assert_eq!((s.tapped("Serra Angel"), s.tapped("Hill Giant")), (false, true));
    s.to(EndCombat);
    assert_eq!(s.life(B), 13);
}

// [CR 702.8a, 117.1a]
#[test]
fn flash() {
    let mut s = Scenario::new()
        .hand(B, "King Cheetah; Runeclaw Bear")
        .battlefield(B, "4 Forest")
        .start(A, Upkeep);
    s.priority(B);
    assert_eq!((s.offers("King Cheetah"), s.offers("Runeclaw Bear")), (true, false));
    s.cast_and_resolve(B, "King Cheetah");
    assert_eq!(s.names(B, Zone::Battlefield).last().unwrap(), "King Cheetah");
}

// Any damage from it is enough. [CR 702.2b, 704.5h]
#[test]
fn deathtouch() {
    let mut s = Scenario::new()
        .battlefield(A, "Craw Wurm; Hill Giant")
        .battlefield(B, "Typhoid Rats; Runeclaw Bear")
        .start(A, PrecombatMain);
    s.attack(&["Craw Wurm", "Hill Giant"]);
    s.block(&[("Typhoid Rats", "Craw Wurm"), ("Runeclaw Bear", "Hill Giant")]).to(EndCombat);
    assert_eq!(s.names(A, Zone::Graveyard), ["Craw Wurm"], "1 damage from the Rats");
    assert_eq!(s.damage("Hill Giant"), 2, "2 damage from the Bear");
}

// It does nothing more to a player. [CR 702.2b, 120.3a]
#[test]
fn deathtouch_matters_only_to_creatures() {
    let mut s = Scenario::new().battlefield(A, "Typhoid Rats").start(A, PrecombatMain);
    s.attack(&["Typhoid Rats"]).to(EndCombat);
    assert_eq!(s.life(B), 19);
}

// A deathtouch counter does the same. What matters is the source as it last was,
// even if it has left since. [CR 122.1b, 702.2d, 702.2e]
#[test]
fn deathtouch_of_a_source_that_is_gone() {
    let mut s = Scenario::new()
        .hand(B, "Shock")
        .battlefield(A, "Prodigal Sorcerer (1 deathtouch)")
        .battlefield(B, "Craw Wurm; Mountain")
        .start(A, PrecombatMain);
    s.activate("Prodigal Sorcerer").target(&["Craw Wurm"]);
    s.cast_at(B, "Shock", "Prodigal Sorcerer").resolve();
    assert_eq!(s.names(A, Zone::Graveyard), ["Prodigal Sorcerer"]);
    s.resolve();
    assert_eq!(s.names(B, Zone::Graveyard), ["Shock", "Craw Wurm"]);
}
