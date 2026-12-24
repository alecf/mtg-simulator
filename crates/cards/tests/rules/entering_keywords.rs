//! Keyword abilities about entering, counters, and staying on the battlefield. CR 702.

use Step::*;
use mtg_cards::scenario::*;
use mtg_engine::card::Keyword;

const CARDS: &str = r#"[
  (name: "Kill", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [Destroy(Target(0))])]),
  (name: "Zap", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [AnyTarget])], effects: [Damage(to: Target(0), amount: N(1))])]),
  (name: "Lose One", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Player])], effects: [LoseLife(who: Target(0), amount: N(1))])]),
  (name: "Flicker It", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [
      Move(what: Target(0), to: Exile, slot: "it"), Move(what: Slot("it"), to: Battlefield)])]),
  (name: "Frozen", types: [Enchantment], abilities: [Cant(what: PutCounters([Type(Creature)]))]),
  (name: "Living Things", types: [Enchantment], abilities: [
    Static(what: [Type(Artifact)], does: [CardTypes(types: [Creature], keep: true),
      Base(power: N(2), toughness: N(2))])]),
  (name: "Both", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Move(what: All([Type(Creature), In(Graveyard), OwnedBy(You)]), to: Battlefield)])]),
  (name: "Same Two", types: [Creature], power: 5, toughness: 5, abilities: [
    Named(word: CumulativeUpkeep, cost: [Life(N(1))]),
    Named(word: CumulativeUpkeep, cost: [Life(N(1))])]),
  (name: "Jund", types: [Enchantment], abilities: [
    Triggered(when: Casts(who: Players, what: [Type(Creature)]), body: (effects: [
      Lasting(what: Triggering, does: [Gain([Named(word: Devour, n: N(5))])], until: Forever)]))]),
]"#;

fn scene() -> Scenario {
    Scenario::new().define(CARDS).library(A, "20 Forest").library(B, "20 Forest")
}
fn size(s: &Play, name: &str) -> (i32, i32) {
    let c = s.game.chars(s.permanent(name));
    (c.power.unwrap(), c.toughness.unwrap())
}
fn has(s: &Play, name: &str, k: Keyword) -> bool {
    s.game.chars(s.permanent(name)).has(k)
}
fn counters(s: &Play, name: &str, kind: &str) -> u32 {
    let e = s.permanent(name).into();
    s.game.counters(e).get(&CounterKind::new(kind)).copied().unwrap_or(0)
}
/// Resolve what is on top, with its replacement effects in any order.
fn enter(s: &mut Play) {
    s.pass().pass();
    while s.decision().reason == Reason::Replacement {
        s.choose(s.options()[0]);
    }
}
fn there(s: &Play, p: PlayerId, name: &str) -> usize {
    s.names(p, Zone::Battlefield).iter().filter(|n| *n == name).count()
}

// ---- Modular and sunburst ----

// All of its counters, also those it got later, or none. [CR 115.1e, 702.43a]
#[test]
fn modular() {
    let s = scene().battlefield(A, "Arcbound Overseer (6 +1/+1); Memnite; Gray Ogre");
    let mut s = s.battlefield(A, "Forest").hand(A, "Arcbound Worker; Kill").start(A, PrecombatMain);
    s.cast(A, "Arcbound Worker").pay().resolve();
    assert_eq!(size(&s, "Arcbound Worker"), (1, 1));
    s.to_turn(B, Upkeep).to_turn(A, Upkeep).resolve();
    assert_eq!((size(&s, "Arcbound Worker"), size(&s, "Memnite")), ((2, 2), (1, 1)));
    s.cast_at(A, "Kill", "Arcbound Worker").pay().resolve();
    let mut c = s.candidates();
    c.sort();
    assert_eq!(c, ["Arcbound Overseer", "Memnite"]);
    s.target(&["Memnite"]);
    let mut t = s.clone();
    s.pass().pass().yes_no(A, Reason::May, true);
    assert_eq!(size(&s, "Memnite"), (3, 3));
    t.pass().pass().yes_no(A, Reason::May, false);
    assert_eq!(size(&t, "Memnite"), (1, 1));
}
// Each instance works by itself. [CR 702.43b]
#[test]
fn modular_twice() {
    let twice = r#"[(name: "Twice", mana_cost: "{0}", types: [Artifact, Creature], power: 0,
      toughness: 0, abilities: [Named(word: Modular, n: N(1)), Named(word: Modular, n: N(2))])]"#;
    let s = scene().define(twice).battlefield(A, "Memnite").hand(A, "Twice; Kill");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Twice").pay();
    enter(&mut s);
    assert_eq!(size(&s, "Twice"), (3, 3));
    s.cast_at(A, "Kill", "Twice").pay().resolve();
    s.trigger("Twice").target(&["Memnite"]).target(&["Memnite"]);
    s.pass().pass().yes_no(A, Reason::May, true);
    s.pass().pass().yes_no(A, Reason::May, true);
    assert_eq!(size(&s, "Memnite"), (7, 7));
}

const COLORS: &str = "Plains; Island; Swamp; 2 Mountain; Forest";
// A counter for each color of mana spent, of a kind that depends on what enters, and also as the
// number of modular. [CR 702.44a, 702.44c]
#[test]
fn sunburst() {
    let s = scene().battlefield(A, COLORS).hand(A, "Arcbound Wanderer").start(A, PrecombatMain);
    let mut s = s;
    s.cast(A, "Arcbound Wanderer").pay().resolve();
    assert_eq!(size(&s, "Arcbound Wanderer"), (5, 5));
    let s =
        scene().battlefield(A, "Plains; Island").hand(A, "Pentad Prism").start(A, PrecombatMain);
    let mut s = s;
    s.cast(A, "Pentad Prism").pay().resolve();
    assert_eq!(
        (counters(&s, "Pentad Prism", "charge"), counters(&s, "Pentad Prism", "+1/+1")),
        (2, 0)
    );
    let s =
        scene().battlefield(A, "3 Plains; Island").hand(A, "Etched Oracle").start(A, PrecombatMain);
    let mut s = s;
    s.cast(A, "Etched Oracle").pay().resolve();
    assert_eq!(size(&s, "Etched Oracle"), (2, 2));
}
// What another effect makes of it doesn't matter. [CR 702.44a]
#[test]
fn sunburst_for_what_becomes_a_creature() {
    let s = scene().battlefield(A, "Living Things; Plains; Island").hand(A, "Pentad Prism");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Pentad Prism").pay().resolve();
    assert_eq!((counters(&s, "Pentad Prism", "charge"), size(&s, "Pentad Prism")), (2, (2, 2)));
}
// Only when it was cast, and only colors count. [CR 702.44b]
#[test]
fn no_sunburst() {
    let s = scene().battlefield(A, "Etched Oracle (3 +1/+1)").hand(A, "Flicker It");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Flicker It", "Etched Oracle").pay().resolve();
    assert_eq!(there(&s, A, "Etched Oracle"), 0);
}
// [CR 702.44d]
#[test]
fn sunburst_twice() {
    let twice = r#"[(name: "Twice", mana_cost: "{2}", types: [Artifact],
      abilities: [Keyword(Sunburst), Keyword(Sunburst)])]"#;
    let s = scene().define(twice).battlefield(A, "Plains; Island").hand(A, "Twice");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Twice").pay();
    enter(&mut s);
    assert_eq!(counters(&s, "Twice", "charge"), 4);
}

// ---- Fading and vanishing ----

// Gone in the upkeep after the one that took the last counter. [CR 702.32a]
#[test]
fn fading() {
    let s = scene().battlefield(A, "4 Forest").hand(A, "Blastoderm").start(A, PrecombatMain);
    let mut s = s;
    s.cast(A, "Blastoderm").pay().resolve();
    for left in [2, 1, 0] {
        s.to_turn(B, Upkeep).to_turn(A, Upkeep).resolve();
        assert_eq!(counters(&s, "Blastoderm", "fade"), left);
    }
    s.to_turn(B, Upkeep).to_turn(A, Upkeep).resolve();
    assert_eq!(there(&s, A, "Blastoderm"), 0);
}
// The example. [CR 707.5#1]
#[test]
fn a_clone_that_fades() {
    let s = scene().battlefield(A, "4 Island").battlefield(B, "Skyshroud Behemoth (tapped)");
    let mut s = s.hand(A, "Clone").start(A, PrecombatMain);
    s.cast(A, "Clone").pay().pass().pass().select(&["Skyshroud Behemoth"]);
    while s.decision().reason == Reason::Replacement {
        s.choose(s.options()[0]);
    }
    assert_eq!(counters(&s, "A's Skyshroud Behemoth", "fade"), 2);
    assert!(s.tapped("A's Skyshroud Behemoth"));
}
// Gone in the upkeep that takes the last counter. [CR 702.63a]
#[test]
fn vanishing() {
    let s = scene().battlefield(A, "4 Swamp").hand(A, "Waning Wurm").start(A, PrecombatMain);
    let mut s = s;
    s.cast(A, "Waning Wurm").pay().resolve();
    s.to_turn(B, Upkeep).to_turn(A, Upkeep).resolve();
    assert_eq!((counters(&s, "Waning Wurm", "time"), s.stack().len()), (1, 0));
    s.to_turn(B, Upkeep).to_turn(A, Upkeep).resolve();
    assert_eq!((there(&s, A, "Waning Wurm"), s.stack().len()), (1, 1));
    s.resolve();
    assert_eq!(there(&s, A, "Waning Wurm"), 0);
}
// Without a number, and nothing at all happens without counters. [CR 702.63b]
#[test]
fn vanishing_without_a_number() {
    let s = scene().battlefield(A, "3 Island").hand(A, "Tidewalker").start(A, PrecombatMain);
    let mut s = s;
    s.cast(A, "Tidewalker").pay().resolve();
    assert_eq!(size(&s, "Tidewalker"), (3, 3));
    s.to_turn(B, Upkeep).to_turn(A, Upkeep).resolve();
    assert_eq!(size(&s, "Tidewalker"), (2, 2));
    let s = scene().battlefield(A, "Waning Wurm").start(A, Untap);
    let mut s = s;
    s.to_turn(B, Upkeep).to_turn(A, Upkeep);
    assert!(s.stack().is_empty());
}
// [CR 702.63c]
#[test]
fn vanishing_twice() {
    let twice = r#"[(name: "Twice", mana_cost: "{0}", types: [Artifact], abilities: [
      Named(word: Vanishing, n: N(2)), Named(word: Vanishing, n: N(1))])]"#;
    let mut s = scene().define(twice).hand(A, "Twice").start(A, PrecombatMain);
    s.cast(A, "Twice").pay();
    enter(&mut s);
    assert_eq!(counters(&s, "Twice", "time"), 3);
    s.to_turn(B, Upkeep).to_turn(A, Upkeep).trigger("Twice").resolve().resolve();
    assert_eq!(counters(&s, "Twice", "time"), 1);
}

// ---- Bloodthirst and ravenous ----

// Damage to an opponent, not other loss of life and not to oneself. [CR 702.54a]
#[test]
fn bloodthirst() {
    for (spell, whom, n) in [("Zap", "B", 3), ("Lose One", "B", 1), ("Zap", "A", 1)] {
        let s =
            scene().battlefield(A, "Mountain; Forest").hand(A, "Scab-Clan Mauler; Zap; Lose One");
        let mut s = s.start(A, PrecombatMain);
        s.cast_at(A, spell, whom).pay().resolve();
        s.cast(A, "Scab-Clan Mauler").pay().resolve();
        assert_eq!(size(&s, "Scab-Clan Mauler"), (n, n), "{spell} {whom}");
    }
}
// This turn. [CR 702.54a]
#[test]
fn bloodthirst_the_turn_after() {
    let s = scene().battlefield(A, "Mountain; Forest").hand(A, "Scab-Clan Mauler; Zap");
    let mut s = s.start(B, PrecombatMain);
    s.priority(A).cast_at(A, "Zap", "B").pay().resolve();
    s.to_turn(A, PrecombatMain).cast(A, "Scab-Clan Mauler").pay().resolve();
    assert_eq!(size(&s, "Scab-Clan Mauler"), (1, 1));
}
// [CR 702.54b, 702.54c]
#[test]
fn bloodthirst_x_and_twice() {
    let twice = r#"[(name: "Twice", mana_cost: "{0}", types: [Creature], power: 1, toughness: 1,
      abilities: [Named(word: Bloodthirst, n: N(1)), Named(word: Bloodthirst, n: N(2))])]"#;
    let s = scene()
        .define(twice)
        .battlefield(A, "7 Forest")
        .hand(A, "Petrified Wood-Kin; 2 Zap; Twice");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Zap", "B").pay().resolve();
    s.cast_at(A, "Zap", "B").pay().resolve();
    s.cast(A, "Petrified Wood-Kin").pay().resolve();
    assert_eq!(size(&s, "Petrified Wood-Kin"), (5, 5));
    s.cast(A, "Twice").pay().pass().pass();
    if s.decision().reason != Reason::Priority {
        s.replace(A, "Twice");
    }
    assert_eq!(size(&s, "Twice"), (4, 4));
}

// X as it was cast. [CR 702.156a, 107.3m]
#[test]
fn ravenous() {
    for (x, cards) in [(4, 0), (5, 1)] {
        let mut s =
            scene().battlefield(A, "8 Forest").hand(A, "Tyrant Guard").start(A, PrecombatMain);
        s.begin_cast(A, "Tyrant Guard").x(x).pay().pass().pass();
        if cards > 0 {
            s.resolve();
        }
        let n = 3 + x as i32;
        assert_eq!((size(&s, "Tyrant Guard"), s.names(A, Zone::Hand).len()), ((n, n), cards));
    }
}

// ---- Graft, amplify, devour ----

// Onto any other creature, if it still has one. [CR 702.58a]
#[test]
fn graft() {
    let s = scene().battlefield(A, "Forest").hand(A, "Simic Initiate").hand(B, "Memnite");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Simic Initiate").pay().resolve();
    assert!(s.stack().is_empty() && size(&s, "Simic Initiate") == (1, 1));
    s.to_turn(B, PrecombatMain).cast(B, "Memnite").pay().resolve();
    let mut t = s.clone();
    s.pass().pass().yes_no(A, Reason::May, true);
    assert_eq!((size(&s, "Memnite"), there(&s, A, "Simic Initiate")), ((2, 2), 0));
    t.pass().pass().yes_no(A, Reason::May, false);
    assert_eq!((size(&t, "Memnite"), size(&t, "Simic Initiate")), ((1, 1), (1, 1)));
}
// [CR 702.58b]
#[test]
fn graft_twice() {
    let twice = r#"[(name: "Twice", mana_cost: "{0}", types: [Creature], power: 0, toughness: 0,
      abilities: [Named(word: Graft, n: N(1)), Named(word: Graft, n: N(2))])]"#;
    let mut s = scene().define(twice).hand(A, "Twice; Memnite").start(A, PrecombatMain);
    s.cast(A, "Twice").pay();
    enter(&mut s);
    assert_eq!(size(&s, "Twice"), (3, 3));
    s.cast(A, "Memnite").pay().resolve().trigger("Twice");
    assert_eq!(s.stack().len(), 2);
}

// Any number of cards with a type in common, which are shown. [CR 702.38a]
#[test]
fn amplify() {
    let s = scene().battlefield(A, "7 Mountain");
    let mut s =
        s.hand(A, "2 Kilnmouth Dragon; Changeling Berserker; Memnite").start(A, PrecombatMain);
    s.cast(A, "Kilnmouth Dragon").pay().pass().pass();
    let mut c = s.candidates();
    c.sort();
    assert_eq!(c, ["Changeling Berserker", "Kilnmouth Dragon"]);
    let mut t = s.clone();
    s.select(&["Changeling Berserker", "Kilnmouth Dragon"]);
    assert_eq!(size(&s, "Kilnmouth Dragon"), (11, 11));
    assert_eq!(s.game.observe(B).players[0].hand.len(), 2);
    t.select(&[]);
    assert_eq!(size(&t, "Kilnmouth Dragon"), (5, 5));
}
// [CR 702.38b]
#[test]
fn amplify_twice() {
    let twice = r#"[(name: "Twice", mana_cost: "{0}", types: [Creature], subtypes: ["Dragon"],
      power: 1, toughness: 1, abilities: [Named(word: Amplify, n: N(1)), Named(word: Amplify, n: N(2))])]"#;
    let s = scene().define(twice).hand(A, "Twice; Kilnmouth Dragon");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Twice").pay().pass().pass();
    while s.decision().reason != Reason::Priority {
        if s.decision().reason != Reason::Replacement {
            s.select(&["Kilnmouth Dragon"]);
        } else {
            s.choose(s.options()[0]);
        }
    }
    assert_eq!(size(&s, "Twice"), (4, 4));
}

// Only creatures you control, as many as you like. [CR 702.82a, 702.82b]
#[test]
fn devour() {
    let s = scene().battlefield(A, "5 Forest; 2 Memnite; Gray Ogre").battlefield(B, "Hill Giant");
    let mut s = s.hand(A, "Skullmulcher").start(A, PrecombatMain);
    s.cast(A, "Skullmulcher").pay().pass().pass();
    assert_eq!(s.candidates().len(), 3);
    s.select(&["Memnite#1", "Gray Ogre"]);
    if s.decision().reason == Reason::GraveyardOrder {
        s.select(&["Memnite", "Gray Ogre"]);
    }
    assert_eq!((size(&s, "Skullmulcher"), there(&s, A, "Memnite")), ((5, 5), 1));
    s.resolve();
    assert_eq!(s.names(A, Zone::Hand).len(), 2);
}
// [CR 702.82c]
#[test]
fn devour_food() {
    let food = r#"[(name: "Snack", mana_cost: "{0}", types: [Artifact], subtypes: ["Food"])]"#;
    let s = scene()
        .define(food)
        .battlefield(A, "2 Forest; Snack; Memnite")
        .battlefield(B, "Craw Wurm; Gray Ogre");
    let mut s = s.hand(A, "Feasting Hobbit").start(A, PrecombatMain);
    s.cast(A, "Feasting Hobbit").pay().pass().pass();
    assert_eq!(s.candidates(), ["Snack"]);
    s.select(&["Snack"]);
    assert_eq!(size(&s, "Feasting Hobbit"), (5, 5));
    s.to_turn(A, BeginCombat).attack(&["Feasting Hobbit"]).to(DeclareBlockers);
    assert!(s.can_block("Gray Ogre").is_empty() && !s.can_block("Craw Wurm").is_empty());
}
// Devoured once and for one of them. Here an enchantment does what the plane does in the
// example. [CR 614.13a#2]
#[test]
fn devoured_by_one_ability() {
    let mut seen = vec![];
    for first in [0, 1] {
        for picks in [[true, false], [false, true], [false, false]] {
            let s = scene()
                .battlefield(A, "3 Mountain; Jund; Gray Ogre")
                .hand(A, "Thunder-Thrash Elder");
            let mut s = s.start(A, PrecombatMain);
            s.cast(A, "Thunder-Thrash Elder").pay().resolve().pass().pass();
            let options = s.options();
            s.choose(options[first]);
            for pick in picks {
                if s.decision().reason == Reason::Priority {
                    break;
                }
                s.select(if pick { &["Gray Ogre"] } else { &[] });
            }
            assert_eq!(s.decision().reason, Reason::Priority);
            seen.push(size(&s, "Thunder-Thrash Elder").0 - 1);
        }
    }
    seen.sort();
    seen.dedup();
    assert_eq!(seen, [0, 3, 5]);
}
// Not what enters at the same time. [CR 614.13a]
#[test]
fn not_devouring_each_other() {
    let s = scene().battlefield(A, "Memnite").graveyard(A, "Thunder-Thrash Elder; Hill Giant");
    let mut s = s.hand(A, "Both").start(A, PrecombatMain);
    s.cast(A, "Both").pay().pass().pass();
    assert_eq!(s.candidates(), ["Memnite"]);
}

// ---- Choices ----

// An opponent decides, and an ability knows. [CR 702.104a, 702.104b]
#[test]
fn tribute() {
    let s = scene().battlefield(A, "Mountain; 2 Forest").hand(A, "Fanatic of Xenagos");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Fanatic of Xenagos").pay().pass().pass().select(&["B"]).expects(B, Reason::May);
    let mut t = s.clone();
    s.yes_no(B, Reason::May, true);
    assert_eq!((size(&s, "Fanatic of Xenagos"), s.stack().len()), ((4, 4), 0));
    t.yes_no(B, Reason::May, false).resolve();
    assert_eq!(size(&t, "Fanatic of Xenagos"), (4, 4));
    assert!(has(&t, "Fanatic of Xenagos", Keyword::Haste));
    assert_eq!(counters(&t, "Fanatic of Xenagos", "+1/+1"), 0);
}

// It can't block with any +1/+1 counter. [CR 702.98a]
#[test]
fn unleash() {
    let s = scene().battlefield(A, "Swamp").hand(A, "Rakdos Cackler").battlefield(B, "Memnite");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Rakdos Cackler").pay().pass().pass();
    for (yes, n) in [(true, 2), (false, 1)] {
        let mut t = s.clone();
        t.yes_no(A, Reason::May, yes);
        assert_eq!(size(&t, "Rakdos Cackler"), (n, n));
        t.to_turn(B, BeginCombat).attack(&["Memnite"]).to(DeclareBlockers);
        assert_eq!(t.can_block("Rakdos Cackler").is_empty(), yes);
    }
}

// Haste for good, and also if it can't get a counter. [CR 702.136a]
#[test]
fn riot() {
    let start = |field: &str| {
        let s = scene().battlefield(A, &format!("Mountain; Forest; {field}"));
        let mut s = s.hand(A, "Zhur-Taa Goblin").start(A, PrecombatMain);
        s.cast(A, "Zhur-Taa Goblin").pay().pass().pass();
        s
    };
    for yes in [true, false] {
        let mut s = start("Memnite");
        s.yes_no(A, Reason::May, yes);
        assert_eq!(size(&s, "Zhur-Taa Goblin").0, 2 + i32::from(yes));
        assert_eq!(has(&s, "Zhur-Taa Goblin", Keyword::Haste), !yes);
        s.to_turn(B, Upkeep);
        assert_eq!(has(&s, "Zhur-Taa Goblin", Keyword::Haste), !yes);
    }
    let mut s = start("Frozen");
    if s.decision().reason == Reason::May {
        s.yes_no(A, Reason::May, true);
    }
    assert!(has(&s, "Zhur-Taa Goblin", Keyword::Haste) && size(&s, "Zhur-Taa Goblin") == (2, 2));
}
// [CR 702.136b]
#[test]
fn riot_twice() {
    let twice = r#"[(name: "Twice", mana_cost: "{0}", types: [Creature], power: 1, toughness: 1,
      abilities: [Keyword(Riot), Keyword(Riot)])]"#;
    let mut s = scene().define(twice).hand(A, "Twice").start(A, PrecombatMain);
    s.cast(A, "Twice").pay().pass().pass();
    let mut answers = [true, false].into_iter();
    while s.decision().reason != Reason::Priority {
        if s.decision().reason == Reason::May {
            s.yes_no(A, Reason::May, answers.next().unwrap());
        } else {
            s.replace(A, "Twice");
        }
    }
    assert!(has(&s, "Twice", Keyword::Haste) && size(&s, "Twice") == (2, 2));
}

// ---- Cumulative upkeep ----

// One more each time; all of it or none. [CR 702.24a]
#[test]
fn cumulative_upkeep() {
    let s = scene().battlefield(A, "Mystic Remora; 2 Island").start(B, End);
    let mut s = s;
    s.to_turn(A, Upkeep).pass().pass().yes_no(A, Reason::MayPay, true).pay();
    s.to_turn(B, Upkeep).to_turn(A, Upkeep).pass().pass().yes_no(A, Reason::MayPay, true).pay();
    assert_eq!(counters(&s, "Mystic Remora", "age"), 2);
    // Three can't be paid with two lands.
    s.to_turn(B, Upkeep).to_turn(A, Upkeep).resolve();
    assert_eq!(there(&s, A, "Mystic Remora"), 0);
}
// Mana as a cost, for each counter. [CR 702.24a]
#[test]
fn braid_of_fire() {
    let mut s = scene().battlefield(A, "Braid of Fire").start(B, End);
    s.to_turn(A, Upkeep).pass().pass().yes_no(A, Reason::MayPay, true);
    s.to_turn(B, Upkeep).to_turn(A, Upkeep).pass().pass().yes_no(A, Reason::MayPay, true);
    assert_eq!(s.mana(A), [ManaType::Red; 2]);
}
// Two different creatures have to be sacrificed, and it can be one of them. [CR 702.24a#1]
#[test]
fn sacrificing_for_each_counter() {
    let s = scene().battlefield(A, "Phyrexian Soulgorger; Memnite; Gray Ogre").start(B, End);
    let mut s = s;
    s.to_turn(A, Upkeep).pass().pass().yes_no(A, Reason::MayPay, true).select(&["Memnite"]);
    assert_eq!(s.names(A, Zone::Graveyard), ["Memnite"]);
    s.to_turn(B, Upkeep).to_turn(A, Upkeep).pass().pass().yes_no(A, Reason::MayPay, true);
    // Exactly the two that are left, so there is nothing more to choose but their order.
    if s.decision().reason == Reason::PayCost {
        s.select(&["Phyrexian Soulgorger", "Gray Ogre"]);
    }
    if s.decision().reason == Reason::GraveyardOrder {
        s.select(&["Gray Ogre", "Phyrexian Soulgorger"]);
    }
    assert!(s.names(A, Zone::Battlefield).is_empty());
}
/// Pay for the ability on the stack, with whatever works for each part.
fn pay_colors(s: &mut Play) {
    s.pass().pass().yes_no(A, Reason::MayPay, true);
    while matches!(s.options().first(), Some(Choice::PayWith(_))) {
        s.choose(s.options()[0]);
    }
    s.pay();
}
// A choice for each counter. [CR 702.24a]
#[test]
fn owl_keeper() {
    let s =
        scene().battlefield(A, "Jötun Owl Keeper; Plains; Island").hand(A, "Kill").start(B, End);
    let mut s = s;
    s.to_turn(A, Upkeep);
    pay_colors(&mut s);
    s.to_turn(B, Upkeep).to_turn(A, Upkeep);
    pay_colors(&mut s);
    assert!(s.tapped("Plains") && s.tapped("Island"));
    s.cast_at(A, "Kill", "Jötun Owl Keeper").pay().resolve().resolve();
    assert_eq!(there(&s, A, "Bird Token"), 2);
}
// The example: 1 life, and then 2 life. [CR 702.24b, 702.24b#1]
#[test]
fn two_cumulative_upkeeps() {
    let mut s = scene().battlefield(A, "Same Two").start(B, End);
    s.to_turn(A, Upkeep).trigger("Same Two");
    s.pass().pass().yes_no(A, Reason::MayPay, true);
    assert_eq!(s.life(A), 19);
    s.pass().pass().yes_no(A, Reason::MayPay, true);
    assert_eq!((s.life(A), counters(&s, "Same Two", "age")), (17, 2));
}
// The example: the draw can be skipped, and the cost is paid. [CR 118.11, 118.11#1]
#[test]
fn paying_by_drawing() {
    let mut s = scene().battlefield(A, "Psychic Vortex; Obstinate Familiar").start(B, End);
    s.to_turn(A, Upkeep).pass().pass().yes_no(A, Reason::MayPay, true);
    s.answer(Answer::YesNo(true));
    assert_eq!((s.names(A, Zone::Hand).len(), there(&s, A, "Psychic Vortex")), (0, 1));
}

// ---- Champion and changeling ----

// [CR 702.72a, 702.72c]
#[test]
fn champion() {
    let s = scene()
        .battlefield(A, "4 Mountain; Gray Ogre; Memnite")
        .hand(A, "Changeling Berserker; Kill");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Changeling Berserker").pay().resolve();
    let mut t = s.clone();
    s.pass().pass().yes_no(A, Reason::MayPay, true);
    assert!(!s.candidates().contains(&"Changeling Berserker".to_string()));
    s.select(&["Gray Ogre"]);
    assert_eq!(s.names(A, Zone::Exile), ["Gray Ogre"]);
    s.cast_at(A, "Kill", "Changeling Berserker").pay().resolve().resolve();
    assert_eq!(there(&s, A, "Gray Ogre"), 1);
    t.pass().pass().yes_no(A, Reason::MayPay, false);
    assert_eq!(there(&t, A, "Changeling Berserker"), 0);
    // Its other ability triggers, and finds nothing.
    t.resolve();
    assert_eq!(there(&t, A, "Gray Ogre"), 1);
}
// If it leaves first, what is exiled then stays there. [CR 702.72b, 607.2k]
#[test]
fn champion_that_left() {
    let s = scene().battlefield(A, "4 Mountain; Gray Ogre").hand(A, "Changeling Berserker; Kill");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Changeling Berserker").pay().resolve();
    s.cast_at(A, "Kill", "Changeling Berserker").pay().resolve().resolve();
    s.pass().pass().yes_no(A, Reason::MayPay, true);
    assert_eq!(s.names(A, Zone::Exile), ["Gray Ogre"]);
    assert!(s.stack().is_empty());
}
// "When a Faerie is championed with this creature". [CR 702.72c, 702.73a]
#[test]
fn mistbind_clique() {
    let s = scene()
        .battlefield(A, "4 Island; Changeling Berserker; Gray Ogre")
        .battlefield(B, "2 Forest");
    let mut s = s.hand(A, "Mistbind Clique").start(A, PrecombatMain);
    s.cast(A, "Mistbind Clique").pay().resolve();
    s.pass().pass().yes_no(A, Reason::MayPay, true);
    assert_eq!(s.names(A, Zone::Exile), ["Changeling Berserker"]);
    s.trigger("Mistbind Clique").target(&["B"]);
    // The Berserker left, so its own ability is on top.
    s.resolve().resolve();
    assert!(s.tapped("Forest#1") && s.tapped("Forest#2"));
}
// In every zone. [CR 702.73a]
#[test]
fn changeling() {
    let s = scene().hand(A, "Changeling Berserker").library(B, "Changeling Berserker");
    let s = s.start(A, PrecombatMain);
    let it = s.find(Zone::Hand, A, "Changeling Berserker");
    let c = s.game.chars(it);
    for t in ["Faerie", "Goblin", "Shapeshifter", "Dragon"] {
        assert!(c.subtypes.iter().any(|x| x.to_string() == t), "{t}");
    }
}
