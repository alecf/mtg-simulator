//! Keyword abilities that copy the spell or let another be cast: storm, gravestorm, replicate,
//! conspire, casualty, demonstrate, cascade, ripple; and that change what a spell costs or stop
//! others: split second, affinity, undaunted, convoke, delve, improvise, bargain. CR 702.

use Step::*;
use mtg_cards::scenario::*;

const CARDS: &str = r#"[
  (name: "Free", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [GainLife(who: You, amount: N(1))])]),
  (name: "Kill", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [Destroy(Target(0))])]),
  (name: "Stop", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [In(Stack), Spell])], effects: [Counter(Target(0))])]),
  (name: "Again", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [In(Stack), Spell])], effects: [Copy(what: Target(0))])]),
  (name: "Two Storms", mana_cost: "{0}", types: [Instant], abilities: [
    Keyword(Storm), Keyword(Storm), Spell(effects: [LoseLife(who: Opponents, amount: N(1))])]),
  (name: "Two Gravestorms", mana_cost: "{0}", types: [Instant], abilities: [
    Keyword(Gravestorm), Keyword(Gravestorm),
    Spell(effects: [LoseLife(who: Opponents, amount: N(1))])]),
  (name: "Two Replicates", mana_cost: "{0}", types: [Instant], abilities: [
    Named(word: Replicate, cost: [Life(N(1))], name: "one"),
    Named(word: Replicate, cost: [Life(N(2))], name: "two"),
    Spell(effects: [LoseLife(who: Opponents, amount: N(1))])]),
  (name: "Two Conspires", mana_cost: "{0}", color_indicator: [Red], types: [Instant], abilities: [
    Named(word: Conspire, name: "one"), Named(word: Conspire, name: "two"),
    Spell(effects: [LoseLife(who: Opponents, amount: N(1))])]),
  (name: "Two Casualties", mana_cost: "{0}", types: [Instant], abilities: [
    Named(word: Casualty, n: N(1), name: "one"), Named(word: Casualty, n: N(3), name: "two"),
    Spell(effects: [LoseLife(who: Opponents, amount: N(1))])]),
  (name: "Two Cascades", mana_cost: "{2}", types: [Instant], abilities: [
    Keyword(Cascade), Keyword(Cascade), Spell(effects: [])]),
  (name: "Two Ripples", mana_cost: "{0}", types: [Instant], abilities: [
    Named(word: Ripple, n: N(1)), Named(word: Ripple, n: N(2)), Spell(effects: [])]),
  (name: "Two Affinities", mana_cost: "{6}", types: [Creature], power: 1, toughness: 1, abilities: [
    Named(word: Affinity, what: [Type(Artifact)]), Named(word: Affinity, what: [Subtype("Forest")])]),
  (name: "Two Undaunted", mana_cost: "{2}", types: [Creature], power: 1, toughness: 1, abilities: [
    Keyword(Undaunted), Keyword(Undaunted)]),
  (name: "Ears", types: [Enchantment], abilities: [
    Triggered(when: Casts(who: Players), body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Echo", types: [Enchantment], abilities: [
    Triggered(when: Casts(who: Opponents), body: (effects: [
      CastFree(what: All([In(Hand), OwnedBy(You)]))]))]),
  (name: "Twice Over", mana_cost: "{3}", types: [Instant], abilities: [
    Keyword(Convoke), Keyword(Convoke), Keyword(Improvise), Keyword(Improvise), Keyword(Delve),
    Keyword(Delve), Keyword(SplitSecond), Keyword(SplitSecond), Spell(effects: [])]),
  (name: "Haggle", mana_cost: "{0}", types: [Instant], abilities: [
    Keyword(Bargain), Spell(
      targets: [(what: [Type(Creature)], min: TimesPaid("Bargain"), max: TimesPaid("Bargain"))],
      effects: [Destroy(Target(0)), Draw(who: You)])]),
  (name: "Pinger", types: [Artifact], abilities: [
    Activated(cost: [Life(N(1))], body: (effects: [GainLife(who: You, amount: N(2))]))]),
]"#;

fn scene() -> Scenario {
    Scenario::new().define(CARDS).library(A, "9 Forest").library(B, "9 Forest")
}
/// Pay the optional cost this many times.
#[track_caller]
fn extra(s: &mut Play, times: usize) {
    for _ in 0..times {
        let p = s.decision().player;
        s.expects(p, Reason::OptionalCosts);
        let c = s.options()[0];
        s.choose(c);
    }
    if s.decision().reason == Reason::OptionalCosts {
        s.choose(Choice::Done);
    }
}
/// Resolve the ability that makes copies, which get these targets.
#[track_caller]
fn copies(s: &mut Play, targets: &[&str]) {
    s.pass().pass();
    for t in targets {
        s.target(&[t]);
    }
    assert_eq!(s.decision().reason, Reason::Priority);
}
fn resolve_all(s: &mut Play) {
    while !s.stack().is_empty() {
        s.resolve();
    }
}
fn untapped(s: &Play, p: PlayerId) -> usize {
    let all = s.game.zone(Zone::Battlefield, p);
    let ready = |o: &&ObjId| {
        let o = s.game.object(**o).unwrap();
        o.controller == Some(p) && !o.tapped
    };
    all.iter().filter(ready).count()
}

// ---- Storm and gravestorm ----

// "When you cast this spell, copy it for each other spell that was cast before it this turn.
// If the spell has any targets, you may choose new targets for any of the copies."
// [CR 702.40a]
#[test]
fn storm() {
    let s = scene().battlefield(A, "2 Mountain").battlefield(B, "Memnite").hand(B, "Free");
    let mut s = s.hand(A, "Grapeshot; 2 Free").start(A, PrecombatMain);
    s.cast_and_resolve(A, "Free").cast_and_resolve(B, "Free");
    s.priority(A).cast_at(A, "Grapeshot", "B");
    assert_eq!(s.stack(), ["Grapeshot", "Grapeshot ability"]);
    // Later ones don't count.
    s.cast(A, "Free").resolve();
    copies(&mut s, &["Memnite", "A"]);
    assert_eq!(s.stack(), ["Grapeshot"; 3]);
    resolve_all(&mut s);
    assert_eq!((s.life(A), s.life(B)), (20 + 2 - 1, 20 + 1 - 1));
    assert_eq!(s.names(B, Zone::Graveyard).len(), 2);
}
// The copies aren't cast, spells of earlier turns don't count, countered ones do, and
// countering the spell doesn't affect the copies. [CR 702.40a, 707.10]
#[test]
fn what_storm_counts() {
    let s = scene().battlefield(A, "4 Mountain").hand(A, "2 Grapeshot; 2 Free").hand(B, "2 Stop");
    let mut s = s.start(B, PrecombatMain);
    s.cast_and_resolve(A, "Free").to_turn(A, PrecombatMain);
    s.cast(A, "Free").cast_at(B, "Stop", "Free").resolve();
    s.priority(A).cast_at(A, "Grapeshot", "B").cast_at(B, "Stop", "Grapeshot").resolve();
    assert_eq!(s.stack(), ["Grapeshot ability"]);
    copies(&mut s, &["B", "B"]);
    resolve_all(&mut s);
    assert_eq!(s.life(B), 18);
    s.priority(A).cast_at(A, "Grapeshot", "B");
    copies(&mut s, &["B"; 4]);
    resolve_all(&mut s);
    assert_eq!(s.life(B), 13);
}
// Each instance triggers separately. [CR 702.40b, 702.69b]
#[test]
fn two_storms() {
    let mut s = scene().hand(A, "Free; Two Storms").start(A, PrecombatMain);
    s.cast_and_resolve(A, "Free").cast(A, "Two Storms");
    resolve_all(&mut s);
    assert_eq!(s.life(B), 20 - 3);
    let s = scene().battlefield(A, "Memnite").hand(A, "Kill; Two Gravestorms");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Kill", "Memnite").resolve().cast(A, "Two Gravestorms");
    resolve_all(&mut s);
    assert_eq!(s.life(B), 20 - 3);
}
// "For each permanent that was put into a graveyard from the battlefield this turn."
// [CR 702.69a]
#[test]
fn gravestorm() {
    let s = scene().battlefield(A, "3 Swamp; Memnite").battlefield(B, "Gray Ogre");
    let mut s = s.hand(A, "Bitter Ordeal; 2 Kill").start(A, PrecombatMain);
    s.cast_at(A, "Kill", "Memnite").resolve().cast_at(A, "Kill", "Gray Ogre").resolve();
    s.cast_at(A, "Bitter Ordeal", "B");
    copies(&mut s, &["B", "A"]);
    for (whose, exiled) in [(A, (1, 0)), (B, (1, 1)), (B, (1, 2))] {
        s.pass().pass().expects(A, Reason::Search);
        s.select(&["Forest#1"]);
        assert_eq!(s.names(whose, Zone::Exile).last().unwrap(), "Forest");
        assert_eq!((s.names(A, Zone::Exile).len(), s.names(B, Zone::Exile).len()), exiled);
    }
}

// ---- Replicate, conspire, casualty, demonstrate ----

// "Copy it for each time its replicate cost was paid." [CR 702.56a]
#[test]
fn replicate() {
    let s =
        scene().battlefield(A, "4 Mountain").battlefield(B, "Memnite; Sol Ring; Phyrexian Walker");
    let mut s = s.hand(A, "Shattering Spree").start(A, PrecombatMain);
    let mut t = s.clone();
    s.begin_cast(A, "Shattering Spree");
    extra(&mut s, 2);
    s.target(&["Memnite"]).pay();
    assert_eq!(untapped(&s, A), 1);
    copies(&mut s, &["Sol Ring", "Phyrexian Walker"]);
    resolve_all(&mut s);
    assert_eq!(s.names(B, Zone::Graveyard).len(), 3);
    // Not paid: it doesn't trigger.
    t.begin_cast(A, "Shattering Spree");
    extra(&mut t, 0);
    t.target(&["Memnite"]).pay();
    assert_eq!(t.stack(), ["Shattering Spree"]);
}
// Each is paid for separately and triggers because of its own payments. [CR 702.56b]
#[test]
fn two_replicates() {
    let mut s = scene().hand(A, "Two Replicates").start(A, PrecombatMain);
    s.begin_cast(A, "Two Replicates").expects(A, Reason::OptionalCosts);
    let (one, two) = (s.options()[0], s.options()[1]);
    s.choose(one).choose(one).choose(two).choose(Choice::Done).pay();
    if s.decision().reason == Reason::TriggerOrder {
        s.answer(Answer::Choose(0));
    }
    assert_eq!((s.life(A), s.stack().len()), (20 - 4, 3));
    resolve_all(&mut s);
    assert_eq!(s.life(B), 20 - 4);
}
// "Tap two untapped creatures you control that each share a color with it."
// [CR 702.78a]
#[test]
fn conspire() {
    let s =
        scene().battlefield(A, "4 Mountain; Hill Giant; Gray Ogre (sick); Memnite; Runeclaw Bear");
    let mut s = s.hand(A, "Burn Trail").start(A, PrecombatMain);
    s.begin_cast(A, "Burn Trail");
    extra(&mut s, 1);
    s.target(&["B"]).pay();
    assert!(s.tapped("Hill Giant") && s.tapped("Gray Ogre"));
    assert!(!s.tapped("Memnite") && !s.tapped("Runeclaw Bear"));
    copies(&mut s, &["Memnite"]);
    resolve_all(&mut s);
    assert_eq!((s.life(B), s.names(A, Zone::Graveyard).len()), (17, 2));
    let s = scene().battlefield(A, "4 Mountain; Hill Giant; Memnite; Gray Ogre (tapped)");
    let mut s = s.hand(A, "Burn Trail").start(A, PrecombatMain);
    s.begin_cast(A, "Burn Trail").expects(A, Reason::Targets);
}
// [CR 702.78b]
#[test]
fn two_conspires() {
    for (creatures, copies) in [("Hill Giant; Gray Ogre", 1), ("2 Hill Giant; 2 Gray Ogre", 2)] {
        let s = scene().battlefield(A, creatures).hand(A, "Two Conspires");
        let mut s = s.start(A, PrecombatMain);
        s.begin_cast(A, "Two Conspires");
        while s.decision().reason == Reason::OptionalCosts {
            let c = s.options()[0];
            s.choose(c);
        }
        while !matches!(s.decision().reason, Reason::Priority | Reason::TriggerOrder) {
            if let Kind::Select { from, min, .. } = &s.decision().kind {
                let v = from[..*min].to_vec();
                s.answer(Answer::Select(v));
            } else {
                s.pay();
            }
        }
        if s.decision().reason == Reason::TriggerOrder {
            s.answer(Answer::Choose(0));
        }
        resolve_all(&mut s);
        assert_eq!(s.life(B), 20 - 1 - copies, "{creatures}");
    }
}
// "You may sacrifice a creature with power N or greater." [CR 702.153a]
#[test]
fn casualty() {
    let s = scene().battlefield(A, "2 Mountain; Memnite; Gray Ogre").battlefield(B, "2 Hill Giant");
    let mut s = s.hand(A, "Light 'Em Up").start(A, PrecombatMain);
    s.begin_cast(A, "Light 'Em Up");
    extra(&mut s, 1);
    s.target(&["Hill Giant#1"]).pay();
    assert_eq!(s.names(A, Zone::Graveyard), ["Gray Ogre"]);
    copies(&mut s, &["Hill Giant#2"]);
    resolve_all(&mut s);
    assert_eq!((s.damage("Hill Giant#1"), s.damage("Hill Giant#2")), (2, 2));
    let s = scene().battlefield(A, "2 Mountain; Memnite").hand(A, "Light 'Em Up");
    let mut s = s.start(A, PrecombatMain);
    s.begin_cast(A, "Light 'Em Up").expects(A, Reason::Targets);
}
// [CR 702.153b]
#[test]
fn two_casualties() {
    let s = scene().battlefield(A, "Memnite; Hill Giant").hand(A, "Two Casualties");
    let mut s = s.start(A, PrecombatMain);
    s.begin_cast(A, "Two Casualties").expects(A, Reason::OptionalCosts);
    // Only the second one.
    let c = s.options()[1];
    s.choose(c).choose(Choice::Done).pay();
    assert_eq!(s.names(A, Zone::Graveyard), ["Hill Giant"]);
    assert_eq!(s.stack().len(), 2);
    resolve_all(&mut s);
    assert_eq!(s.life(B), 18);
}
// "You may copy it. If you copy the spell, choose an opponent. That player copies the spell."
// The opponent's copy resolves first. [CR 702.144a]
#[test]
fn demonstrate() {
    let s = scene().battlefield(A, "4 Plains; Memnite").battlefield(B, "Hill Giant; Gray Ogre");
    let mut s = s.hand(A, "Excavation Technique").start(A, PrecombatMain);
    s.cast_at(A, "Excavation Technique", "Hill Giant").pass().pass();
    let mut t = s.clone();
    s.yes_no(A, Reason::May, true).expects(A, Reason::NewTargets).target(&["Gray Ogre"]);
    s.expects(A, Reason::ChooseObjects).select(&["B"]);
    s.expects(B, Reason::NewTargets).target(&["Memnite"]);
    assert_eq!(s.stack().len(), 3);
    s.resolve();
    assert_eq!(s.names(A, Zone::Graveyard), ["Memnite"]);
    s.resolve();
    assert_eq!(s.names(B, Zone::Graveyard), ["Gray Ogre"]);
    s.resolve();
    let treasures =
        |p| s.names(p, Zone::Battlefield).iter().filter(|n| n.starts_with("Treasure")).count();
    assert_eq!((treasures(A), treasures(B)), (2, 4));
    t.yes_no(A, Reason::May, false);
    assert_eq!(t.stack(), ["Excavation Technique"]);
}

// ---- Cascade and ripple ----

// "Exile cards from the top of your library until you exile a nonland card whose mana value is
// less than this spell's mana value. You may cast that card without paying its mana cost."
// The others go to the bottom. [CR 702.85a]
#[test]
fn cascade() {
    let s = Scenario::new().battlefield(A, "4 Mountain; Forest").hand(A, "Bloodbraid Elf");
    let s = s.library(A, "Forest; Siege Wurm; Bloodbraid Elf; Shock; Memnite; Island");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Bloodbraid Elf");
    assert_eq!(s.stack(), ["Bloodbraid Elf", "Bloodbraid Elf ability"]);
    s.pass().pass().expects(A, Reason::CastNow);
    assert_eq!(s.candidates(), ["Shock"]);
    let mut t = s.clone();
    s.select(&["Shock"]).target(&["B"]).pay();
    assert_eq!(s.stack(), ["Bloodbraid Elf", "Shock"]);
    assert!(s.names(A, Zone::Exile).is_empty());
    let library = s.names(A, Zone::Library);
    assert_eq!(library.len(), 5);
    let mut below = library[2..].to_vec();
    if library[0] != "Memnite" {
        below = library[..3].to_vec();
    }
    below.sort();
    assert_eq!(below, ["Bloodbraid Elf", "Forest", "Siege Wurm"]);
    t.select(&[]);
    assert_eq!((t.stack().len(), t.names(A, Zone::Library).len()), (1, 6));
}
// It is all of them if there is no such card. The spell needn't be there any more.
// [CR 702.85a]
#[test]
fn cascade_without_a_card() {
    let s = Scenario::new().define(CARDS).battlefield(A, "3 Mountain; Forest");
    let s = s.library(A, "Forest; Siege Wurm").hand(A, "Bloodbraid Elf").hand(B, "Stop");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Bloodbraid Elf").cast_at(B, "Stop", "Bloodbraid Elf").resolve().resolve();
    assert!(s.stack().is_empty());
    assert_eq!(s.names(A, Zone::Library).len(), 2);
}
// [CR 702.85c]
#[test]
fn two_cascades() {
    let s = scene().battlefield(A, "2 Mountain").hand(A, "Two Cascades");
    let mut s = s.library(A, "Free; Free; Island").start(A, PrecombatMain);
    s.cast(A, "Two Cascades");
    assert_eq!(s.stack().len(), 3);
    for _ in 0..2 {
        s.pass().pass().select(&["Free"]).pay().resolve();
    }
    assert_eq!(s.life(A), 22);
}
// Given to spells by a permanent. [CR 702.85a, 702.85c]
#[test]
fn the_first_sliver() {
    let s = scene().battlefield(A, "The First Sliver; 2 Swamp").library(A, "Free; Island");
    let mut s = s.hand(A, "Frenzy Sliver").start(A, PrecombatMain);
    s.cast(A, "Frenzy Sliver").pass().pass().select(&["Free"]).pay();
    assert_eq!(s.stack(), ["Frenzy Sliver", "Free"]);
    let s = scene().battlefield(A, "2 Swamp").hand(A, "Frenzy Sliver");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Frenzy Sliver");
    assert_eq!(s.stack().len(), 1);
}
// "As you cascade": after exiling cards, before choosing whether to cast one, and even if none
// was found. [CR 702.85b]
#[test]
fn averna() {
    let field = "Averna, the Chaos Bloom; 4 Mountain; Forest";
    for library in ["Island; Swamp; Shock; Plains", "Island; Swamp"] {
        let s = Scenario::new().battlefield(A, field).hand(A, "Bloodbraid Elf");
        let mut s = s.library(A, library).start(A, PrecombatMain);
        s.cast(A, "Bloodbraid Elf").pass().pass();
        assert_eq!(s.candidates(), ["Island", "Swamp"]);
        s.select(&["Swamp"]);
        assert!(s.tapped("Swamp"));
        if library.contains("Shock") {
            s.expects(A, Reason::CastNow).select(&[]);
        }
        let mut left = s.names(A, Zone::Library);
        left.sort();
        let mut other: Vec<_> = library.split("; ").filter(|n| *n != "Swamp").collect();
        other.sort();
        assert_eq!(left, other);
    }
}
// "You may cast any of those cards with the same name as this spell without paying their mana
// costs, then put all revealed cards not cast this way on the bottom." [CR 702.60a]
#[test]
fn ripple() {
    let s = Scenario::new().battlefield(A, "2 Mountain").hand(A, "Surging Flame");
    let s = s.library(A, "Surging Flame; Shock; Surging Flame; Forest; Island");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Surging Flame", "B").pass().pass();
    let mut t = s.clone();
    s.yes_no(A, Reason::May, true).expects(A, Reason::CastNow);
    assert_eq!(s.candidates(), ["Surging Flame"; 2]);
    s.select(&["Surging Flame#1"]).target(&["B"]).pay().select(&["Surging Flame"]);
    s.target(&["B"]).pay();
    s.expects(A, Reason::ChooseObjects).select(&["Shock", "Forest"]);
    assert_eq!(s.names(A, Zone::Library).len(), 3);
    // Both of them were cast, so they ripple as well.
    s.expects(A, Reason::TriggerOrder).answer(Answer::Choose(0));
    assert_eq!(s.stack().len(), 5);
    t.yes_no(A, Reason::May, false);
    assert_eq!((t.stack().len(), t.names(A, Zone::Library).len()), (1, 5));
}
// [CR 702.60b]
#[test]
fn two_ripples() {
    let mut s = scene().hand(A, "Two Ripples").start(A, PrecombatMain);
    s.cast(A, "Two Ripples");
    if s.decision().reason == Reason::TriggerOrder {
        s.answer(Answer::Choose(0));
    }
    assert_eq!(s.stack().len(), 3);
}

// ---- Split second ----

// "Players can't cast other spells or activate abilities that aren't mana abilities." Mana
// abilities, special actions, and triggered abilities go on. [CR 702.61a, 702.61b]
#[test]
fn split_second() {
    let s = scene().battlefield(A, "2 Mountain; Pinger").hand(A, "Sudden Shock; Free");
    let s = s.battlefield(B, "Pinger; Ears; Forest").hand(B, "Free");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Sudden Shock", "B");
    assert_eq!(s.stack(), ["Sudden Shock", "Ears ability"]);
    for p in [A, B] {
        s.priority(p);
        assert!(!s.offers("Free") && !s.can_activate("Pinger"), "{p:?}");
    }
    s.activate("Forest").resolve();
    assert_eq!(s.life(B), 21);
    s.priority(A);
    assert!(!s.offers("Free"));
    s.resolve();
    assert_eq!(s.life(B), 19);
    assert!(s.offers("Free"));
}
// Not even while a triggered ability resolves that would let one be cast. A copy has it too.
// [CR 702.61a, 702.61b, 101.2]
#[test]
fn split_second_and_casting_for_free() {
    for (spell, asked) in [("Sudden Shock", false), ("Shock", true)] {
        let s = scene().battlefield(A, "2 Mountain").hand(A, spell);
        let mut s = s.battlefield(B, "Echo").hand(B, "Free").start(A, PrecombatMain);
        s.cast_at(A, spell, "B").pass().pass();
        assert_eq!(s.decision().reason == Reason::CastNow, asked, "{spell}");
    }
}

// ---- Affinity and undaunted ----

// "This spell costs {1} less to cast for each [text] you control." [CR 702.41a]
#[test]
fn affinity() {
    let s = scene().battlefield(A, "Memnite; Sol Ring (tapped); 3 Plains");
    let mut s = s.battlefield(B, "Memnite").hand(A, "Frogmite").start(A, PrecombatMain);
    s.cast(A, "Frogmite");
    assert_eq!(untapped(&s, A), 4 - 2);
    let s = scene().battlefield(A, "4 Forest").hand(A, "Tangle Golem").start(A, PrecombatMain);
    let mut s = s;
    s.cast(A, "Tangle Golem");
    assert_eq!(untapped(&s, A), 1);
}
// [CR 702.41b]
#[test]
fn two_affinities() {
    let s = scene().battlefield(A, "2 Forest; 2 Memnite").hand(A, "Two Affinities");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Two Affinities");
    assert_eq!(untapped(&s, A), 4 - 2);
}
// "This spell costs {1} less to cast for each opponent you have." [CR 702.125a, 702.125c]
#[test]
fn undaunted() {
    let s = scene().battlefield(A, "6 Plains").battlefield(B, "Memnite; Hill Giant");
    let mut s = s.hand(A, "Sublime Exhalation; Two Undaunted").start(A, PrecombatMain);
    let mut t = s.clone();
    s.cast(A, "Sublime Exhalation").resolve();
    assert_eq!((untapped(&s, A), s.names(B, Zone::Battlefield).len()), (0, 0));
    t.cast(A, "Two Undaunted");
    assert_eq!(untapped(&t, A), 6);
}

// ---- Convoke, improvise, delve ----

// Up to two green creatures for {G}{G}, and up to three others: the total cost is {3}{G}{G}.
// [CR 702.51a, 702.51b, 702.51b#1, 601.2f, 601.2h]
#[test]
fn siege_wurm() {
    let field = "Heartless Summoning; 3 Runeclaw Bear; 3 Hill Giant; Forest";
    let mut s = scene().battlefield(A, field).hand(A, "Siege Wurm").start(A, PrecombatMain);
    s.begin_cast(A, "Siege Wurm").expects(A, Reason::ManaAbilities).choose(Choice::Pay);
    for name in ["Runeclaw Bear"; 2].into_iter().chain(["Hill Giant"; 3]) {
        let all = s.game.zone(Zone::Battlefield, A).to_vec();
        let it =
            |o: &ObjId| s.name(*o).starts_with(name) && s.options().contains(&Choice::Instead(*o));
        let it = all.into_iter().find(it).expect(name);
        s.expects(A, Reason::SpendMana).choose(Choice::Instead(it));
    }
    // Nothing is left to pay, and one bear and the land are untapped.
    s.expects(A, Reason::Priority);
    assert_eq!((s.stack(), untapped(&s, A)), (vec!["Siege Wurm".to_string()], 3));
}
// Hill Giants can't pay for {G}. [CR 702.51a]
#[test]
fn convoke_and_colors() {
    let s = scene().battlefield(A, "7 Hill Giant").hand(A, "Siege Wurm").start(A, PrecombatMain);
    assert!(!s.offers("Siege Wurm"));
    let field = "5 Hill Giant; 2 Runeclaw Bear (sick)";
    let mut s = scene().battlefield(A, field).hand(A, "Siege Wurm").start(A, PrecombatMain);
    s.cast(A, "Siege Wurm");
    assert_eq!(untapped(&s, A), 0);
}
// "Said to have convoked that spell." [CR 702.51c]
#[test]
fn venerated_loxodon() {
    let field = "Memnite; Hill Giant; 3 Plains; Gray Ogre (tapped)";
    let s = scene().battlefield(A, field).hand(A, "Venerated Loxodon");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Venerated Loxodon").resolve().resolve();
    let power = |n: &str| s.game.chars(s.permanent(n)).power.unwrap();
    assert_eq!((power("Memnite"), power("Hill Giant")), (2, 4));
    assert_eq!((power("Gray Ogre"), power("Venerated Loxodon")), (2, 4));
}
// "For each generic mana, you may exile a card from your graveyard." Not for {B}.
// [CR 702.66a, 702.66b]
#[test]
fn delve() {
    let s = scene().battlefield(A, "2 Swamp").graveyard(A, "8 Forest").hand(A, "Gurmag Angler");
    let mut s = s.start(A, PrecombatMain);
    s.begin_cast(A, "Gurmag Angler");
    let swamp = s.options()[0];
    s.choose(swamp).choose(Choice::Pay);
    while s.decision().reason == Reason::SpendMana {
        let all = s.options();
        let card = all.iter().position(|c| matches!(c, Choice::Instead(_)));
        s.answer(Answer::Choose(card.unwrap_or(0)));
    }
    assert_eq!((s.names(A, Zone::Exile).len(), s.names(A, Zone::Graveyard).len()), (6, 2));
    assert_eq!(untapped(&s, A), 1);
    let s = scene().graveyard(A, "8 Forest").hand(A, "Gurmag Angler").start(A, PrecombatMain);
    assert!(!s.offers("Gurmag Angler"));
    let s = scene().battlefield(A, "Swamp").graveyard(A, "5 Forest").graveyard(B, "Forest");
    assert!(!s.hand(A, "Gurmag Angler").start(A, PrecombatMain).offers("Gurmag Angler"));
}
// "You may tap an untapped artifact you control rather than pay that mana."
// [CR 702.126a, 702.126b]
#[test]
fn improvise() {
    let s = scene().battlefield(A, "3 Memnite; 2 Plains; Phyrexian Walker (tapped)");
    let mut s = s.hand(A, "Foundry Assembler").start(A, PrecombatMain);
    s.cast(A, "Foundry Assembler").resolve();
    assert_eq!(untapped(&s, A), 1);
    let s = scene().battlefield(A, "3 Memnite; Plains; Phyrexian Walker (tapped); Hill Giant");
    assert!(!s.hand(A, "Foundry Assembler").start(A, PrecombatMain).offers("Foundry Assembler"));
}

// ---- Bargain ----

// "You may sacrifice an artifact, enchantment, or token." [CR 702.166a, 702.166b, 702.166c]
#[test]
fn bargain() {
    let s = scene().battlefield(A, "2 Forest; Sol Ring; Hill Giant").battlefield(B, "Memnite");
    let mut s = s.hand(A, "Troublemaker Ouphe; Again").start(A, PrecombatMain);
    let mut t = s.clone();
    s.begin_cast(A, "Troublemaker Ouphe");
    extra(&mut s, 1);
    s.pay();
    assert_eq!(s.names(A, Zone::Graveyard), ["Sol Ring"]);
    s.resolve().target(&["Memnite"]).resolve();
    assert_eq!(s.names(B, Zone::Exile), ["Memnite"]);
    t.begin_cast(A, "Troublemaker Ouphe");
    extra(&mut t, 0);
    t.pay().resolve();
    assert!(t.stack().is_empty());
    let s = scene().battlefield(A, "2 Forest; Hill Giant").hand(A, "Troublemaker Ouphe");
    let mut s = s.start(A, PrecombatMain);
    s.begin_cast(A, "Troublemaker Ouphe").expects(A, Reason::ManaAbilities);
}
// The cost is reduced once it is known that it is bargained. [CR 702.166b, 601.2f]
#[test]
fn a_bargain_that_costs_less() {
    let s = scene().battlefield(A, "3 Island; Memnite").hand(A, "Ice Out; Free");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Free").begin_cast(A, "Ice Out");
    extra(&mut s, 1);
    s.target(&["Free"]).pay();
    assert_eq!(untapped(&s, A), 1);
    s.resolve();
    assert_eq!((s.life(A), s.stack().len()), (20, 0));
}
// [CR 702.166b, 702.166c]
#[test]
fn candy_grapple() {
    for (paid, dies) in [(0, false), (1, true)] {
        let s = scene().battlefield(A, "2 Swamp; Memnite").battlefield(B, "Siege Wurm");
        let mut s = s.hand(A, "Candy Grapple").start(A, PrecombatMain);
        s.begin_cast(A, "Candy Grapple");
        extra(&mut s, paid);
        s.target(&["Siege Wurm"]).pay().resolve();
        assert_eq!(s.names(B, Zone::Battlefield).is_empty(), dies);
    }
}
// Its targets are chosen only if it was bargained. [CR 702.166d, 601.2c]
#[test]
fn targets_of_a_bargained_spell() {
    let s = scene().battlefield(A, "Sol Ring").battlefield(B, "Memnite").hand(A, "Haggle");
    let s = s.start(A, PrecombatMain);
    for paid in [0, 1] {
        let mut s = s.clone();
        s.begin_cast(A, "Haggle");
        extra(&mut s, paid);
        if paid == 1 {
            s.expects(A, Reason::Targets).target(&["Memnite"]);
        }
        s.pay().resolve();
        assert_eq!(s.names(B, Zone::Graveyard).len(), paid);
        assert_eq!(s.names(A, Zone::Hand).len(), 1);
    }
}

// Having them twice is the same: each thing pays for one mana.
// [CR 702.51d, 702.61c, 702.66c, 702.126c]
#[test]
fn redundant_instances() {
    let s =
        scene().battlefield(A, "Hill Giant; Sol Ring (tapped); Alpha Myr").graveyard(A, "Forest");
    let mut s = s.hand(A, "Twice Over").start(A, PrecombatMain);
    s.cast(A, "Twice Over");
    assert_eq!((untapped(&s, A), s.names(A, Zone::Exile).len()), (0, 1));
    s.resolve();
    let s = scene().battlefield(A, "Alpha Myr").graveyard(A, "Forest").hand(A, "Twice Over");
    assert!(!s.start(A, PrecombatMain).offers("Twice Over"));
}
