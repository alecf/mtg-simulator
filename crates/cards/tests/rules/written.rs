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

// More damage if a land entered this turn, even one that isn't there any more, but not if it was
// somebody else's. The creature has to be controlled by the player, or by the planeswalker's
// controller. [CR 608.2i]
#[test]
fn searing_blaze() {
    let start = || {
        let s = Scenario::new().battlefield(A, "2 Mountain; Hill Giant");
        let s = s.battlefield(B, "Craw Wurm; Chandra Nalaar").library(A, "Forest; Memnite");
        s.hand(A, "Searing Blaze; Evolving Wilds").start(A, PrecombatMain)
    };
    let mut s = start();
    s.cast(A, "Searing Blaze").target(&["B"]);
    assert_eq!(s.candidates(), ["Craw Wurm"]);
    s.target(&["Craw Wurm"]).pay().resolve();
    assert_eq!((s.life(B), s.damage("Craw Wurm")), (19, 1));

    let mut s = start();
    s.play_land(A, "Evolving Wilds").activate("Evolving Wilds").pass().pass().select(&[]);
    assert_eq!(s.names(A, Zone::Graveyard), ["Evolving Wilds"]);
    s.cast(A, "Searing Blaze").target(&["Chandra Nalaar"]);
    assert_eq!(s.candidates(), ["Craw Wurm"]);
    s.target(&["Craw Wurm"]).pay().resolve();
    assert_eq!((s.life(B), s.damage("Craw Wurm")), (20, 3));
}

// Only if you gained life this turn. With the city's blessing, each token that entered this turn
// is copied, the new Cat among them, but not one from an earlier turn. [CR 608.2i, 702.131b]
#[test]
fn ocelot_pride() {
    let cats = |lands: &str, hand: &str| {
        let s = Scenario::new().battlefield(A, "Ocelot Pride").battlefield(A, lands);
        let mut s = s.hand(A, hand).start(A, PrecombatMain);
        for card in hand.split("; ").filter(|c| !c.is_empty()) {
            s.cast_and_resolve(A, card);
        }
        s.to(End);
        if !s.stack().is_empty() {
            s.resolve();
        }
        let all = s.game.battlefield().iter().map(|o| s.name(*o));
        all.filter(|n| ["Cat", "Soldier"].iter().any(|t| n.starts_with(t))).count()
    };
    assert_eq!(cats("9 Plains", "Raise the Alarm"), 2);
    assert_eq!(cats("4 Plains", "Angel's Mercy"), 1);
    assert_eq!(cats("9 Plains", "Angel's Mercy"), 2);
    assert_eq!(cats("9 Plains", "Raise the Alarm; Angel's Mercy"), 6);
}
