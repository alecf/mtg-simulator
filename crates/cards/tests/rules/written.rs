//! Cards for playing (`data/written.ron`): each does what its Oracle text says.

use Step::*;
use mtg_cards::scenario::*;

// It transforms only if an instant or sorcery card is revealed, which is up to them.
#[test]
fn delver_of_secrets() {
    for (top, reveal, name) in [
        ("Shock", true, "Insectile Aberration"),
        ("Shock", false, "Delver of Secrets"),
        ("Island", true, "Delver of Secrets"),
    ] {
        let s = Scenario::new().battlefield(A, "Delver of Secrets").library(A, top);
        let mut s = s.start(A, Upkeep);
        s.pass().pass().yes_no(A, Reason::May, reveal);
        assert_eq!(s.name(s.game.battlefield()[0]), name, "{top} {reveal}");
        assert_eq!(s.names(A, Zone::Library), [top]);
    }
}

// The land goes to the hand of the defending player, and anything else stays.
#[test]
fn goblin_guide() {
    for (top, hand) in [("Island", 1), ("Shock", 0)] {
        let s = Scenario::new().battlefield(A, "Goblin Guide").library(B, top);
        let mut s = s.start(A, PrecombatMain);
        s.to(DeclareAttackers).attack(&["Goblin Guide"]).resolve();
        assert_eq!(s.names(B, Zone::Hand).len(), hand, "{top}");
        assert_eq!(s.names(B, Zone::Library).len(), 1 - hand);
    }
}

// Only a card that shares a creature type can be played, and it costs nothing.
#[test]
fn leaf_crowned_elder() {
    let start = |top| {
        let s = Scenario::new().battlefield(A, "Leaf-Crowned Elder").library(A, top);
        let mut s = s.start(A, Upkeep);
        s.pass().pass().yes_no(A, Reason::May, true);
        s
    };
    let mut s = start("Leaf-Crowned Elder");
    s.yes_no(A, Reason::May, true).expects(A, Reason::CastNow).select(&["Leaf-Crowned Elder"]);
    s.resolve();
    assert_eq!(s.game.battlefield().len(), 2);
    let mut s = start("Memnite");
    s.expects(A, Reason::Priority);
    assert_eq!(s.names(A, Zone::Library), ["Memnite"]);
}
