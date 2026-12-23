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
