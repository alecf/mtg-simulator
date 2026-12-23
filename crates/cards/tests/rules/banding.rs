//! Banding. CR 702.22, 508.1e.

use Step::*;
use mtg_cards::scenario::*;
use mtg_engine::card::Keyword;

const CARDS: &str = r#"[
  (name: "King", supertypes: [Legendary], color_indicator: [White], types: [Creature], power: 2, toughness: 2),
  (name: "Queen", supertypes: [Legendary], color_indicator: [Blue], types: [Creature], power: 2, toughness: 2),
  (name: "Swampwalker", types: [Creature], power: 2, toughness: 2, abilities: [
    Landwalk([Subtype("Swamp")])]),
  (name: "Alarmed", types: [Creature], power: 2, toughness: 2, abilities: [
    Triggered(when: BecomesBlocked(what: [This]), body: (effects: [GainLife(who: You, amount: N(1))])),
    Triggered(when: BecomesBlocked(what: [This], each: true),
      body: (effects: [GainLife(who: You, amount: N(10))]))]),
  (name: "Ambush", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Attacking])], effects: [BecomeBlocked(Target(0))])]),
  (name: "Ambusher", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Attacking])], effects: [Create(
      token: New(colors: [White], types: [Creature], subtypes: ["Soldier"], power: N(1), toughness: N(1)),
      combat: Some(Blocking(what: Some(Target(0)))))])]),
  (name: "Leave", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Attacking])], effects: [RemoveFromCombat(Target(0))])]),
  (name: "Forget", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [
      Lasting(what: Target(0), does: [Lose([Banding])])])]),
  (name: "Trampler", types: [Creature], power: 6, toughness: 6, abilities: [Keyword(Trample)]),
  (name: "Many Arms", types: [Creature], power: 4, toughness: 4, abilities: [
    MoreBlocks(what: [This], n: None)]),
  (name: "Ashiok", supertypes: [Legendary], types: [Planeswalker], subtypes: ["Ashiok"], loyalty: 5),
]"#;

fn scene() -> Scenario {
    Scenario::new().define(CARDS)
}
/// The bands, each with the names of its members, those alone too.
fn bands(s: &Play) -> Vec<Vec<String>> {
    let mut out: Vec<(Option<u32>, Vec<String>)> = vec![];
    for a in &s.game.turn().attackers {
        let name = s.name(a.obj);
        match out.iter_mut().find(|(b, _)| b.is_some() && *b == a.band) {
            Some((_, v)) => v.push(name),
            None => out.push((a.band, vec![name])),
        }
    }
    out.into_iter().map(|x| x.1).collect()
}
fn blockers(s: &Play, attacker: &str) -> Vec<String> {
    let a = s.permanent(attacker);
    let a = s.game.turn().attackers.iter().find(|x| x.obj == a).expect("it attacks");
    a.blockers.iter().map(|b| s.name(*b)).collect()
}

// Any number with banding, and one without. Each is in one band only.
// [CR 508.1e, 702.22a, 702.22c]
#[test]
fn who_can_be_in_a_band() {
    let field = "Benalish Hero; Mesa Pegasus; Shield Bearer; Gray Ogre; Hill Giant";
    let all = ["Benalish Hero", "Mesa Pegasus", "Shield Bearer", "Gray Ogre", "Hill Giant"];
    let mut s = scene().battlefield(A, field).start(A, BeginCombat);
    s.attack(&all).expects(A, Reason::Band);
    assert_eq!(s.candidates(), &all[1..]);
    s.select(&["Gray Ogre"]).expects(A, Reason::Band);
    assert_eq!(s.candidates(), ["Mesa Pegasus", "Shield Bearer"]);
    s.select(&["Mesa Pegasus"]);
    assert_eq!(s.candidates(), ["Shield Bearer"]);
    let mut t = s.clone();
    s.select(&[]).expects(A, Reason::Band);
    // Shield Bearer's own band.
    assert_eq!(s.candidates(), ["Hill Giant"]);
    s.select(&["Hill Giant"]);
    assert_eq!(
        bands(&s),
        [&["Benalish Hero", "Mesa Pegasus", "Gray Ogre"][..], &["Shield Bearer", "Hill Giant"]]
    );
    t.select(&["Shield Bearer"]);
    assert_eq!(bands(&t).len(), 2);
}

// One that was asked about first and stayed alone can still join another. [CR 702.22c]
#[test]
fn joining_later() {
    let field = "Benalish Hero; Mesa Pegasus; Gray Ogre";
    let mut s = scene().battlefield(A, field).start(A, BeginCombat);
    s.attack(&["Benalish Hero", "Mesa Pegasus", "Gray Ogre"]).select(&[]);
    assert_eq!(s.candidates(), ["Benalish Hero", "Gray Ogre"]);
    s.select(&["Benalish Hero"]).select(&[]);
    assert_eq!(bands(&s), [&["Benalish Hero", "Mesa Pegasus"][..], &["Gray Ogre"]]);
}

// [CR 702.22d]
#[test]
fn attacking_the_same_thing() {
    let s = scene().battlefield(A, "Benalish Hero; Gray Ogre; Hill Giant").battlefield(B, "Ashiok");
    let mut s = s.start(A, BeginCombat);
    s.attack_at(&[("Benalish Hero", "Ashiok"), ("Gray Ogre", "Ashiok"), ("Hill Giant", "B")]);
    assert_eq!(s.expects(A, Reason::Band).candidates(), ["Gray Ogre"]);
}

// No question when there is nobody with banding. [CR 508.1e]
#[test]
fn no_bands() {
    let mut s = scene().battlefield(A, "Gray Ogre; Hill Giant").start(A, BeginCombat);
    s.attack(&["Gray Ogre", "Hill Giant"]).expects(A, Reason::Priority);
}

// [CR 702.22g, 702.22h, 702.22h#1]
#[test]
fn blocking_one_of_them() {
    let s = scene()
        .battlefield(A, "Mesa Pegasus; Swampwalker")
        .battlefield(B, "Swamp; Wind Drake; Gray Ogre");
    let mut s = s.start(A, BeginCombat);
    s.attack(&["Mesa Pegasus", "Swampwalker"]).select(&["Swampwalker"]).to(DeclareBlockers);
    assert_eq!(s.can_block("Wind Drake"), ["Mesa Pegasus"]);
    assert!(s.can_block("Gray Ogre").is_empty());
    s.block(&[("Wind Drake", "Mesa Pegasus")]);
    assert_eq!(blockers(&s, "Swampwalker"), ["Wind Drake"]);
    assert_eq!(blockers(&s, "Mesa Pegasus"), ["Wind Drake"]);
}

// Each other one "becomes blocked by that same blocking creature", which triggers.
// [CR 509.3c, 509.3d, 702.22h]
#[test]
fn becoming_blocked_with_the_band() {
    let s = scene().battlefield(A, "Benalish Hero; Alarmed").battlefield(B, "Gray Ogre; Memnite");
    let mut s = s.start(A, BeginCombat);
    s.attack(&["Benalish Hero", "Alarmed"]).select(&["Alarmed"]);
    s.block(&[("Gray Ogre", "Benalish Hero"), ("Memnite", "Alarmed")]);
    s.trigger("Alarmed").trigger("Alarmed");
    assert_eq!(s.stack().len(), 3);
    assert_eq!(blockers(&s, "Alarmed").len(), 2);
    assert_eq!(blockers(&s, "Benalish Hero").len(), 2);
}

// The same for a creature that enters blocking one of them. [CR 509.3d, 702.22h]
#[test]
fn entering_blocking() {
    let s =
        scene().battlefield(A, "Benalish Hero; Alarmed").hand(B, "Ambusher").start(A, BeginCombat);
    let mut s = s;
    s.attack(&["Benalish Hero", "Alarmed"]).select(&["Alarmed"]).to(DeclareBlockers);
    s.priority(B).cast_at(B, "Ambusher", "Benalish Hero").pay().resolve();
    assert_eq!(blockers(&s, "Alarmed"), ["Soldier Token"]);
    s.trigger("Alarmed");
    assert_eq!(s.stack().len(), 2);
}

// [CR 702.22i]
#[test]
fn becoming_blocked_by_an_effect() {
    let s = scene().battlefield(A, "Benalish Hero; Alarmed; Gray Ogre").hand(B, "Ambush");
    let mut s = s.start(A, BeginCombat);
    s.attack(&["Benalish Hero", "Alarmed", "Gray Ogre"]).select(&["Alarmed"]).to(DeclareBlockers);
    s.priority(B).cast_at(B, "Ambush", "Benalish Hero").pay().resolve();
    // Not blocked by a creature.
    assert_eq!(s.stack().len(), 1);
    s.resolve().to(EndCombat);
    assert_eq!((s.life(A), s.life(B)), (21, 18));
}

// It lasts, whatever becomes of the ability, but not for what leaves combat.
// [CR 702.22e, 702.22f]
#[test]
fn how_long_a_band_lasts() {
    for card in ["Forget", "Leave"] {
        let s =
            scene().battlefield(A, "Benalish Hero; Swampwalker").battlefield(B, "Swamp; Memnite");
        let mut s = s.hand(A, card).start(A, BeginCombat);
        s.attack(&["Benalish Hero", "Swampwalker"]).select(&["Swampwalker"]);
        s.cast_at(A, card, "Benalish Hero").pay().resolve();
        if card == "Forget" {
            s.block(&[("Memnite", "Benalish Hero")]);
            assert_eq!(blockers(&s, "Swampwalker"), ["Memnite"]);
        } else {
            assert_eq!(bands(&s), [["Swampwalker"]]);
            assert!(s.can_block("Memnite").is_empty());
        }
    }
}

// The attacking player divides the damage of what blocks a creature with banding.
// [CR 702.22k]
#[test]
fn dividing_the_blockers_damage() {
    let s = scene().battlefield(A, "Benalish Hero; Hill Giant").battlefield(B, "Hill Giant");
    let mut s = s.start(A, BeginCombat);
    s.attack(&["Benalish Hero", "Hill Giant"]).select(&["Hill Giant"]);
    s.block(&[("B's Hill Giant", "A's Hill Giant")])
        .to(CombatDamage)
        .expects(A, Reason::CombatDamage);
    s.divide(&[("Benalish Hero", 3)]);
    assert_eq!(s.names(A, Zone::Battlefield), ["Hill Giant"]);
    assert_eq!(s.damage("Hill Giant"), 0);
    assert!(s.names(B, Zone::Battlefield).is_empty());
}

// The defending player divides the damage of what a creature with banding blocks, only among
// the creatures blocking it, even if it has trample. [CR 702.22j]
#[test]
fn dividing_the_attackers_damage() {
    let s = scene().battlefield(A, "Trampler").battlefield(B, "Benalish Hero; Gray Ogre");
    let mut s = s.start(A, BeginCombat);
    s.attack(&["Trampler"]).block(&[("Benalish Hero", "Trampler"), ("Gray Ogre", "Trampler")]);
    s.to(CombatDamage).expects(B, Reason::CombatDamage);
    assert_eq!(s.candidates(), ["Benalish Hero", "Gray Ogre"]);
    s.divide(&[("Benalish Hero", 6)]);
    assert_eq!((s.life(B), s.names(B, Zone::Battlefield)), (20, vec!["Gray Ogre".to_string()]));
}

// Alone it takes all of it, and nothing tramples over. [CR 510.1c, 702.22j]
#[test]
fn blocking_a_trampler_alone() {
    let s =
        scene().battlefield(A, "Trampler").battlefield(B, "Shield Bearer").start(A, BeginCombat);
    let mut s = s;
    s.attack(&["Trampler"]).block(&[("Shield Bearer", "Trampler")]).to(EndCombat);
    assert_eq!((s.life(B), s.names(B, Zone::Graveyard)), (20, vec!["Shield Bearer".to_string()]));
}

// Without banding any more when damage is dealt, its controller divides as usual.
// [CR 510.1c, 702.22j]
#[test]
fn banding_lost_before_damage() {
    let s = scene().battlefield(A, "Craw Wurm").battlefield(B, "Benalish Hero; Gray Ogre");
    let mut s = s.hand(A, "Forget").start(A, BeginCombat);
    s.attack(&["Craw Wurm"]).block(&[("Benalish Hero", "Craw Wurm"), ("Gray Ogre", "Craw Wurm")]);
    s.cast_at(A, "Forget", "Benalish Hero").pay().resolve();
    s.to(CombatDamage).expects(A, Reason::CombatDamage);
}

// One white legendary creature is enough for legendary ones of any color, but not for others.
// [CR 702.22b, 702.22c]
#[test]
fn bands_with_other() {
    let field = "Cathedral of Serra; King; Queen; Gray Ogre";
    let mut s =
        scene().battlefield(A, field).battlefield(B, "Many Arms; Craw Wurm").start(A, BeginCombat);
    let queen = s.permanent("Queen");
    s.attack(&["King", "Queen", "Gray Ogre"]).expects(A, Reason::Band);
    assert_eq!(s.candidates(), ["Queen"]);
    s.select(&["Queen"]);
    assert_eq!(bands(&s), [&["King", "Queen"][..], &["Gray Ogre"]]);
    assert!(s.game.turn().attackers.iter().any(|a| a.obj == queen));
    // Both are blocked by it, so the attacker divides its damage. [CR 702.22k]
    s.block(&[("Craw Wurm", "Queen")]).to(CombatDamage).expects(A, Reason::CombatDamage);
}

// Being blocked by one creature, they have to be two of the kind. [CR 702.22j, 702.22k]
#[test]
fn bands_with_other_and_damage() {
    for (other, who) in [("Queen", B), ("Gray Ogre", A)] {
        let s = scene()
            .battlefield(A, "Craw Wurm")
            .battlefield(B, &format!("Cathedral of Serra; King; {other}"));
        let mut s = s.start(A, BeginCombat);
        s.attack(&["Craw Wurm"]).block(&[("King", "Craw Wurm"), (other, "Craw Wurm")]);
        s.to(CombatDamage).expects(who, Reason::CombatDamage);
    }
}

// Losing banding is losing "bands with other" too, but not the other way around.
// [CR 702.22b]
#[test]
fn losing_it() {
    let field = "Cathedral of Serra; King; Benalish Hero; Tolaria; Shelkin Brownie";
    let mut s = scene().battlefield(A, field).start(A, Upkeep);
    let words = |s: &Play, name: &str| {
        let c = s.game.chars(s.permanent(name));
        (c.has(Keyword::Banding), c.with(Keyword::BandsWithOther))
    };
    assert_eq!((words(&s, "King"), words(&s, "Benalish Hero")), ((false, true), (true, false)));
    let mut t = s.clone();
    t.activate("Shelkin Brownie").target(&["Benalish Hero"]).resolve();
    assert_eq!(words(&t, "Benalish Hero"), (true, false));
    s.activate("Shelkin Brownie").target(&["King"]).resolve();
    assert_eq!(words(&s, "King"), (false, false));
    t.activate("Tolaria").target(&["King"]).resolve();
    assert_eq!(words(&t, "King"), (false, false));
}

// Two instances are no more than one. [CR 702.22m]
#[test]
fn twice() {
    let s =
        scene().battlefield(A, "Benalish Hero; Gray Ogre; Hill Giant; Baton of Morale; 2 Plains");
    let mut s = s.start(A, PrecombatMain);
    s.activate("Baton of Morale").target(&["Benalish Hero"]).pay().resolve();
    s.attack(&["Benalish Hero", "Gray Ogre", "Hill Giant"]).select(&["Gray Ogre"]);
    assert_eq!(bands(&s), [&["Benalish Hero", "Gray Ogre"][..], &["Hill Giant"]]);
}

// [CR 702.22c]
#[test]
fn wolves_of_the_hunt() {
    let s = scene()
        .battlefield(A, "Master of the Hunt; 8 Forest")
        .library(A, "9 Forest")
        .library(B, "9 Forest")
        .start(A, PrecombatMain);
    let mut s = s;
    s.activate("Master of the Hunt").pay().resolve();
    s.activate("Master of the Hunt").pay().resolve();
    s.to_turn(B, Upkeep).to_turn(A, BeginCombat);
    s.attack(&["Wolves of the Hunt#1", "Wolves of the Hunt#2", "Master of the Hunt"]);
    assert_eq!(s.expects(A, Reason::Band).candidates().len(), 1);
}

// What is "banded with this creature". [CR 702.22c, 702.22g]
#[test]
fn camel() {
    let s = scene().battlefield(A, "Camel; Gray Ogre; Hill Giant").battlefield(B, "3 Desert");
    let mut s = s.start(A, BeginCombat);
    s.attack(&["Camel", "Gray Ogre", "Hill Giant"]).select(&["Gray Ogre"]).block(&[]).to(EndCombat);
    for (i, name) in ["Camel", "Gray Ogre", "Hill Giant"].iter().enumerate() {
        s.priority(B).activate(&format!("B's Desert#{}", i + 1)).target(&[name]).resolve();
    }
    assert_eq!((s.damage("Camel"), s.damage("Gray Ogre"), s.damage("Hill Giant")), (0, 0, 1));
}
