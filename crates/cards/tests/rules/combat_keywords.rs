//! Keyword abilities about combat, dying, and growing. CR 702.

use Step::*;
use mtg_cards::scenario::*;

const CARDS: &str = r#"[
  (name: "Kill", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [Destroy(Target(0))])]),
  (name: "Kill All", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [Destroy(All([Type(Creature)]))])]),
  (name: "Grow", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [
      Lasting(what: Target(0), does: [Boost(power: N(3), toughness: N(3))])])]),
  (name: "Shrink", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [PutCounters(kind: "-1/-1", on: Target(0))])]),
  (name: "Plus", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [PutCounters(kind: "+1/+1", on: Target(0))])]),
  (name: "Trainer", types: [Enchantment], abilities: [
    Triggered(when: Does(act: Train, what: [Type(Creature)]),
      body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Frozen", types: [Enchantment], abilities: [
    Cant(what: PutCounters([Type(Creature)]))]),
  (name: "Steady Life", types: [Enchantment], abilities: [Cant(what: LoseLife(You))]),
  (name: "Ashiok", supertypes: [Legendary], types: [Planeswalker], subtypes: ["Ashiok"], loyalty: 9),
  (name: "Counted", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [
      PutCounters(kind: "decayed", on: Target(0)), PutCounters(kind: "exalted", on: Target(0))])]),
]"#;

fn scene() -> Scenario {
    Scenario::new().define(CARDS).library(A, "20 Forest").library(B, "20 Forest")
}
fn size(s: &Play, name: &str) -> (i32, i32) {
    let c = s.game.chars(s.permanent(name));
    (c.power.unwrap(), c.toughness.unwrap())
}
fn counters(s: &Play, name: &str, kind: &str) -> u32 {
    let o = s.game.object(s.permanent(name)).unwrap();
    o.counters.iter().find(|(k, _)| k.name() == kind).map_or(0, |(_, n)| *n)
}
fn there(s: &Play, p: PlayerId, name: &str) -> usize {
    s.names(p, Zone::Battlefield).iter().filter(|n| *n == name).count()
}

// +2/+2 for each blocker beyond the first, as many as there are when it resolves.
// [CR 702.23a, 702.23b]
#[test]
fn rampage() {
    let s = scene().battlefield(A, "Wolverine Pack").battlefield(B, "3 Memnite").hand(B, "Kill");
    let mut s = s.start(A, BeginCombat);
    s.attack(&["Wolverine Pack"]);
    let all = ["Memnite#1", "Memnite#2", "Memnite#3"];
    s.block(&all.map(|m| (m, "Wolverine Pack")));
    let mut t = s.clone();
    s.resolve();
    assert_eq!(size(&s, "Wolverine Pack"), (6, 8));
    // Whatever happens to them later.
    s.priority(B).cast_at(B, "Kill", "Memnite#1").pay().resolve();
    assert_eq!(size(&s, "Wolverine Pack"), (6, 8));
    t.priority(B).cast_at(B, "Kill", "Memnite#1").pay().resolve();
    t.resolve();
    assert_eq!(size(&t, "Wolverine Pack"), (4, 6));
}
// [CR 702.23a]
#[test]
fn rampage_with_few_blockers() {
    let s = scene().battlefield(A, "Wolverine Pack").battlefield(B, "Memnite").hand(B, "Kill");
    let mut s = s.start(A, BeginCombat);
    s.attack(&["Wolverine Pack"]).block(&[("Memnite", "Wolverine Pack")]);
    let mut t = s.clone();
    s.resolve();
    assert_eq!(size(&s, "Wolverine Pack"), (2, 4));
    t.priority(B).cast_at(B, "Kill", "Memnite").pay().resolve();
    t.resolve();
    assert_eq!(size(&t, "Wolverine Pack"), (2, 4));
}

// [CR 702.39a]
#[test]
fn provoke() {
    let s =
        scene().battlefield(A, "Goblin Grappler").battlefield(B, "Hill Giant (tapped); Memnite");
    let mut s = s.start(A, BeginCombat);
    s.attack(&["Goblin Grappler"]).target(&["Hill Giant"]);
    let mut t = s.clone();
    s.pass().pass().yes_no(A, Reason::May, true);
    assert!(!s.tapped("Hill Giant"));
    s.to(DeclareBlockers);
    assert_eq!(
        s.legal(),
        ["Hill Giant > Goblin Grappler", "Hill Giant > Goblin Grappler, Memnite > Goblin Grappler"]
    );
    t.pass().pass().yes_no(A, Reason::May, false);
    assert!(t.tapped("Hill Giant"));
}

// Whether it blocks or becomes blocked, once however many creatures that is about.
// [CR 702.45a]
#[test]
fn bushido() {
    let s =
        scene().battlefield(A, "Devoted Retainer").battlefield(B, "2 Memnite; Devoted Retainer");
    let mut s = s.start(A, BeginCombat);
    s.attack(&["Devoted Retainer"]);
    let mine = "A's Devoted Retainer";
    s.block(&[("Memnite#1", mine), ("Memnite#2", mine), ("B's Devoted Retainer", mine)]);
    assert_eq!(s.stack().len(), 2);
    s.resolve().resolve();
    assert_eq!((size(&s, mine), size(&s, "B's Devoted Retainer")), ((2, 2), (2, 2)));
}
// The number is worked out when it resolves. [CR 702.1b, 702.45a]
#[test]
fn bushido_x() {
    let s = scene().battlefield(A, "Memnite; Gray Ogre").battlefield(B, "Fumiko the Lowblood");
    let mut s = s.hand(A, "Kill").start(A, BeginCombat);
    s.to(DeclareAttackers);
    assert_eq!(s.legal(), ["Memnite, Gray Ogre"]);
    s.attack(&["Memnite", "Gray Ogre"]).block(&[("Fumiko the Lowblood", "Memnite")]);
    let mut t = s.clone();
    s.resolve();
    assert_eq!(size(&s, "Fumiko the Lowblood"), (5, 4));
    t.cast_at(A, "Kill", "Gray Ogre").pay().resolve();
    t.resolve();
    assert_eq!(size(&t, "Fumiko the Lowblood"), (4, 3));
}

// Each instance by itself. [CR 702.68a, 702.68b]
#[test]
fn frenzy() {
    let s = scene().battlefield(A, "2 Frenzy Sliver; Metallic Sliver").battlefield(B, "Memnite");
    let mut s = s.start(A, BeginCombat);
    s.attack(&["Metallic Sliver", "Frenzy Sliver#1"]).block(&[("Memnite", "Frenzy Sliver#1")]);
    s.trigger("Metallic Sliver");
    assert_eq!(s.stack().len(), 2);
    s.resolve().resolve();
    assert_eq!(size(&s, "Metallic Sliver"), (3, 1));
}

// Also for another creature, but only one that attacks alone. [CR 702.83a, 702.83b]
#[test]
fn exalted() {
    let mut s = scene().battlefield(A, "Aven Squire; Gray Ogre; Memnite").start(A, BeginCombat);
    let mut t = s.clone();
    s.attack(&["Gray Ogre"]).resolve();
    assert_eq!(size(&s, "Gray Ogre"), (3, 3));
    t.attack(&["Gray Ogre", "Memnite"]);
    assert!(t.stack().is_empty());
}
// [CR 702.83a, 702.83b]
#[test]
fn attacking_a_player_and_a_planeswalker_isnt_alone() {
    let s = scene().battlefield(A, "Aven Squire; Gray Ogre").battlefield(B, "Ashiok");
    let mut s = s.start(A, BeginCombat);
    s.attack_at(&[("Aven Squire", "Ashiok"), ("Gray Ogre", "B")]);
    assert!(s.stack().is_empty());
}

// The defending player chooses. [CR 702.86a]
#[test]
fn annihilator() {
    let s = scene().battlefield(A, "Ulamog's Crusher").battlefield(B, "2 Island; Memnite");
    let mut s = s.start(A, BeginCombat);
    s.attack(&["Ulamog's Crusher"]).pass().pass().expects(B, Reason::Sacrifice);
    s.select(&["Island#1", "Island#2"]).expects(B, Reason::GraveyardOrder);
    s.select(&["Island#1", "Island#2"]);
    assert_eq!(s.names(B, Zone::Battlefield), ["Memnite"]);
}

// [CR 702.91a, 702.91b]
#[test]
fn battle_cry() {
    let s = scene().battlefield(A, "2 Goblin Wardriver; Memnite; Gray Ogre").start(A, BeginCombat);
    let mut s = s;
    s.attack(&["Goblin Wardriver#1", "Goblin Wardriver#2", "Memnite"]);
    s.trigger("Goblin Wardriver").resolve().resolve();
    assert_eq!((size(&s, "Memnite"), size(&s, "Gray Ogre")), ((3, 1), (2, 2)));
    assert_eq!((size(&s, "Goblin Wardriver#1"), size(&s, "Goblin Wardriver#2")), ((3, 2), (3, 2)));
}

// Only players that were attacked count, by any creature. [CR 702.121a]
#[test]
fn melee() {
    let field = "Wings of the Guard; Memnite";
    for (bird, other, n) in [("B", "B", 1), ("Ashiok", "B", 1), ("Ashiok", "Ashiok", 0)] {
        let mut s = scene().battlefield(A, field).battlefield(B, "Ashiok").start(A, BeginCombat);
        s.attack_at(&[("Wings of the Guard", bird), ("Memnite", other)]).resolve();
        assert_eq!(size(&s, "Wings of the Guard"), (1 + n, 1 + n), "{bird} {other}");
    }
}

// The player with the most life, or tied; it doesn't matter later. [CR 702.105a]
#[test]
fn dethrone() {
    for (life, whom, n) in [(20, "B", 1), (21, "B", 0), (1, "B", 1), (1, "Ashiok", 0)] {
        let s =
            scene().battlefield(A, "Marchesa's Emissary").battlefield(B, "Ashiok").life(A, life);
        let mut s = s.start(A, BeginCombat);
        s.attack_at(&[("Marchesa's Emissary", whom)]);
        assert_eq!(s.stack().len(), n, "{life} {whom}");
        if n > 0 {
            s.resolve();
        }
        assert_eq!(counters(&s, "Marchesa's Emissary", "+1/+1") as usize, n);
    }
}

// Once, however many creatures block it. [CR 702.130a]
#[test]
fn afflict() {
    let s =
        scene().battlefield(A, "Khenra Eternal").battlefield(B, "2 Memnite").start(A, BeginCombat);
    let mut s = s;
    s.attack(&["Khenra Eternal"]);
    s.block(&[("Memnite#1", "Khenra Eternal"), ("Memnite#2", "Khenra Eternal")]);
    assert_eq!(s.stack().len(), 1);
    s.resolve();
    assert_eq!(s.life(B), 19);
}

// Less power both when it is chosen and when the ability resolves. [CR 702.134a]
#[test]
fn mentor() {
    let s =
        scene().battlefield(A, "Hammer Dropper; Memnite; Craw Wurm; Hill Giant").hand(A, "2 Grow");
    let mut s = s.start(A, BeginCombat);
    s.attack(&["Hammer Dropper", "Memnite", "Craw Wurm"]).expects(A, Reason::Targets);
    assert_eq!(s.candidates(), ["Memnite"]);
    s.target(&["Memnite"]);
    let mut t = s.clone();
    s.resolve();
    assert_eq!(counters(&s, "Memnite", "+1/+1"), 1);
    // 1 + 3 is still less than 5; with 3 more it isn't.
    t.cast_at(A, "Grow", "Memnite").pay().resolve();
    t.cast_at(A, "Grow", "Memnite").pay().resolve();
    t.resolve();
    assert_eq!(counters(&t, "Memnite", "+1/+1"), 0);
}
// [CR 702.134c]
#[test]
fn mentoring_with_the_aegis() {
    let s = scene().battlefield(A, "Hill Giant; Aegis of the Legion (on Hill Giant); Memnite");
    let mut s = s.start(A, BeginCombat);
    s.attack(&["Hill Giant", "Memnite"]).target(&["Memnite"]).resolve();
    assert_eq!((counters(&s, "Memnite", "+1/+1"), counters(&s, "Memnite", "shield")), (1, 0));
    s.resolve();
    assert_eq!((counters(&s, "Memnite", "shield"), counters(&s, "Hill Giant", "shield")), (1, 0));
}

// [CR 122.1b, 702.147a]
#[test]
fn decayed() {
    let s = scene().battlefield(A, "Falcon Abomination; 3 Island").battlefield(B, "Gray Ogre");
    let mut s = s.hand(A, "Counted; Falcon Abomination").start(A, PrecombatMain);
    s.cast(A, "Falcon Abomination").pay().resolve().resolve();
    s.to_turn(B, BeginCombat).attack(&["Gray Ogre"]).to(DeclareBlockers);
    assert!(s.can_block("Zombie Token").is_empty());
    s.to_turn(A, BeginCombat).attack(&["Zombie Token"]).resolve().to(CombatDamage);
    assert_eq!((s.life(B), there(&s, A, "Zombie Token")), (18, 1));
    s.to(EndCombat).resolve();
    assert_eq!(there(&s, A, "Zombie Token"), 0);
}
// [CR 122.1b, 702.83a, 702.147a]
#[test]
fn decayed_and_exalted_counters() {
    let mut s = scene().battlefield(A, "Gray Ogre").hand(A, "Counted").start(A, PrecombatMain);
    s.cast_at(A, "Counted", "Gray Ogre").pay().resolve();
    s.attack(&["Gray Ogre"]).trigger("Gray Ogre");
    s.resolve().resolve().to(CombatDamage);
    assert_eq!(s.life(B), 17);
    s.to(EndCombat).resolve();
    assert_eq!(there(&s, A, "Gray Ogre"), 0);
}

// With one of greater power, which matters only as they attack. [CR 702.149a, 702.149c]
#[test]
fn training() {
    let s = scene().battlefield(A, "Gryff Rider; Hill Giant; Gray Ogre; Trainer").hand(A, "Kill");
    let mut s = s.start(A, BeginCombat);
    let mut t = s.clone();
    t.attack(&["Gryff Rider", "Gray Ogre"]);
    assert!(t.stack().is_empty());
    s.attack(&["Gryff Rider", "Hill Giant"]);
    s.cast_at(A, "Kill", "Hill Giant").pay().resolve();
    s.resolve();
    assert_eq!((counters(&s, "Gryff Rider", "+1/+1"), s.life(A)), (1, 20));
    s.resolve();
    assert_eq!(s.life(A), 21);
}
// It trains only if a counter is put on it. [CR 702.149c]
#[test]
fn no_training_without_a_counter() {
    let s =
        scene().battlefield(A, "Gryff Rider; Hill Giant; Trainer; Frozen").start(A, BeginCombat);
    let mut s = s;
    s.attack(&["Gryff Rider", "Hill Giant"]).resolve();
    assert!(s.stack().is_empty());
}

// [CR 702.70a, 702.70b]
#[test]
fn poisonous() {
    let s = scene().battlefield(A, "2 Virulent Sliver; Craw Wurm").start(A, BeginCombat);
    let mut s = s;
    s.attack(&["Virulent Sliver#1", "Craw Wurm"]).block(&[]).to(CombatDamage);
    s.trigger("Virulent Sliver").resolve().resolve();
    assert_eq!((s.life(B), s.game.player(B).counters.values().sum::<u32>()), (13, 2));
}

// Only the first time. [CR 702.112a, 702.112b]
#[test]
fn renown() {
    let mut s = scene().battlefield(A, "Topan Freeblade").start(A, BeginCombat);
    s.attack(&["Topan Freeblade"]).block(&[]).to(CombatDamage).resolve();
    assert_eq!(counters(&s, "Topan Freeblade", "+1/+1"), 1);
    s.to_turn(A, BeginCombat).attack(&["Topan Freeblade"]).block(&[]).to(CombatDamage);
    assert!(s.stack().is_empty());
    assert_eq!((s.life(B), counters(&s, "Topan Freeblade", "+1/+1")), (15, 1));
}
// The second instance does nothing, and one that has left doesn't become renowned.
// [CR 702.112b, 702.112c]
#[test]
fn becoming_renowned() {
    let twice = r#"[(name: "Twice", types: [Creature], power: 1, toughness: 1, abilities: [
      Named(word: Renown, n: N(1)), Named(word: Renown, n: N(3))])]"#;
    let s = scene().define(twice).battlefield(A, "Valeron Wardens (tapped); Twice").hand(A, "Kill");
    let mut s = s.start(A, BeginCombat);
    s.attack(&["Twice"]).block(&[]).to(CombatDamage).trigger("Twice");
    assert_eq!(s.stack().len(), 2);
    let mut t = s.clone();
    s.resolve().resolve().resolve();
    assert!(s.stack().is_empty());
    assert!([1, 3].contains(&counters(&s, "Twice", "+1/+1")));
    assert_eq!(s.names(A, Zone::Hand).len(), 2);
    t.cast_at(A, "Kill", "Twice").pay().resolve();
    t.resolve().resolve();
    assert_eq!((t.stack().len(), t.names(A, Zone::Hand).len()), (0, 0));
}

// It is colorless everywhere. [CR 702.114a, 702.115a]
#[test]
fn ingest_and_devoid() {
    let s = scene().battlefield(A, "Culling Drone").hand(A, "Culling Drone").start(A, BeginCombat);
    let mut s = s;
    for o in [s.permanent("Culling Drone"), s.find(Zone::Hand, A, "Culling Drone")] {
        assert!(s.game.chars(o).colors.is_empty());
    }
    s.attack(&["Culling Drone"]).block(&[]).to(CombatDamage).resolve();
    assert_eq!(s.names(B, Zone::Exile), ["Forest"]);
}

// [CR 702.46a]
#[test]
fn soulshift() {
    let s = scene().battlefield(A, "Hundred-Talon Kami").hand(A, "Kill");
    let mut s =
        s.graveyard(A, "Strangleroot Geist; Memnite; Hundred-Talon Kami").start(A, PrecombatMain);
    s.cast_at(A, "Kill", "Hundred-Talon Kami").pay().resolve();
    // It has mana value 5 itself.
    assert_eq!(s.candidates(), ["Strangleroot Geist"]);
    s.target(&["Strangleroot Geist"]).pass().pass().yes_no(A, Reason::May, true);
    assert_eq!(s.names(A, Zone::Hand), ["Strangleroot Geist"]);
}

// [CR 702.79a]
#[test]
fn persist() {
    let s =
        scene().battlefield(A, "Safehold Elite").hand(A, "Shrink; 2 Kill").start(A, PrecombatMain);
    let mut s = s;
    let mut t = s.clone();
    t.cast_at(A, "Shrink", "Safehold Elite").pay().resolve();
    t.cast_at(A, "Kill", "Safehold Elite").pay().resolve();
    assert!(t.stack().is_empty());
    s.cast_at(A, "Kill", "Safehold Elite").pay().resolve().resolve();
    assert_eq!(counters(&s, "Safehold Elite", "-1/-1"), 1);
    s.cast_at(A, "Kill", "Safehold Elite").pay().resolve();
    assert!(s.stack().is_empty() && there(&s, A, "Safehold Elite") == 0);
}
// Under its owner's control. [CR 702.79a]
#[test]
fn persist_for_the_owner() {
    let steal = r#"[(name: "Steal", mana_cost: "{0}", types: [Sorcery], abilities: [
      Spell(targets: [(what: [Type(Creature)])], effects: [
        Lasting(what: Target(0), does: [Control(You)], until: Forever)])])]"#;
    let s = scene().define(steal).battlefield(B, "Safehold Elite").hand(A, "Steal; Kill");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Steal", "Safehold Elite").pay().resolve();
    s.cast_at(A, "Kill", "Safehold Elite").pay().resolve().resolve();
    assert_eq!((there(&s, A, "Safehold Elite"), there(&s, B, "Safehold Elite")), (0, 1));
}

// [CR 702.93a]
#[test]
fn undying() {
    let s = scene()
        .battlefield(A, "2 Strangleroot Geist")
        .hand(A, "Plus; Kill All")
        .start(A, PrecombatMain);
    let mut s = s;
    s.cast_at(A, "Plus", "Strangleroot Geist#1").pay().resolve();
    s.cast_and_resolve(A, "Kill All");
    assert_eq!(s.stack().len(), 1);
    s.resolve();
    assert_eq!((there(&s, A, "Strangleroot Geist"), size(&s, "Strangleroot Geist")), (1, (3, 2)));
}

// [CR 702.135a]
#[test]
fn afterlife() {
    let s = scene().battlefield(A, "Imperious Oligarch").hand(A, "Kill").start(A, PrecombatMain);
    let mut s = s;
    s.cast_at(A, "Kill", "Imperious Oligarch").pay().resolve().resolve();
    let c = s.game.chars(s.permanent("Spirit Token"));
    assert_eq!((c.power, c.toughness, c.colors.len()), (Some(1), Some(1), 2));
    assert!(c.has(mtg_engine::card::Keyword::Flying));
}

// Power to power and toughness to toughness, when it enters and again when it resolves.
// [CR 702.100a]
#[test]
fn evolve() {
    let s =
        scene().battlefield(A, "Cloudfin Raptor").hand(A, "2 Memnite; Shield Bearer; Kill; Grow");
    let mut s = s.battlefield(A, "2 Plains").start(A, PrecombatMain);
    s.cast(A, "Memnite").pay().resolve();
    let mut t = s.clone();
    s.resolve();
    assert_eq!(size(&s, "Cloudfin Raptor"), (1, 2));
    // Neither is greater now.
    s.cast(A, "Memnite").pay().resolve();
    assert!(s.stack().is_empty());
    // Toughness is enough, also as it last was.
    s.cast(A, "Shield Bearer").pay().resolve();
    s.cast_at(A, "Kill", "Shield Bearer").pay().resolve();
    s.resolve();
    assert_eq!(size(&s, "Cloudfin Raptor"), (2, 3));
    t.cast_at(A, "Grow", "Cloudfin Raptor").pay().resolve();
    t.resolve();
    assert_eq!(counters(&t, "Cloudfin Raptor", "+1/+1"), 0);
}
// What isn't a creature has nothing to compare, and one that got no counter hasn't evolved.
// [CR 702.100b, 702.100c, 702.100d]
#[test]
fn evolving() {
    let odd = r#"[(name: "Odd", types: [Artifact], abilities: [Keyword(Evolve)]),
      (name: "Double", types: [Creature], power: 0, toughness: 1,
        abilities: [Keyword(Evolve), Keyword(Evolve)])]"#;
    let s = scene()
        .define(odd)
        .battlefield(A, "Renegade Krasis; Odd; Topan Freeblade (1 +1/+1); Double");
    let mut s = s.hand(A, "Craw Wurm").battlefield(A, "6 Forest").start(A, PrecombatMain);
    s.cast(A, "Craw Wurm").pay().resolve();
    s.trigger("Renegade Krasis").trigger("Double");
    assert_eq!(s.stack().len(), 3);
    s.resolve().resolve();
    assert_eq!(counters(&s, "Double", "+1/+1"), 2);
    s.resolve().resolve();
    assert_eq!(counters(&s, "Topan Freeblade", "+1/+1"), 2);
    assert_eq!((counters(&s, "Double", "+1/+1"), counters(&s, "Renegade Krasis", "+1/+1")), (3, 1));
}

// [CR 702.107a]
#[test]
fn outlast() {
    let s = scene().battlefield(A, "Ainok Bond-Kin; 2 Plains").start(A, PrecombatMain);
    let mut s = s;
    s.activate("Ainok Bond-Kin").pay().resolve();
    assert_eq!(size(&s, "Ainok Bond-Kin"), (3, 2));
    assert!(s.tapped("Ainok Bond-Kin"));
    s.to_turn(A, Upkeep);
    assert!(!s.can_activate("Ainok Bond-Kin"));
    let s = scene().battlefield(A, "Ainok Bond-Kin (sick); 2 Plains").start(A, PrecombatMain);
    assert!(!s.can_activate("Ainok Bond-Kin"));
}

// [CR 702.108a, 702.108b]
#[test]
fn prowess() {
    let s = scene()
        .battlefield(A, "Monastery Swiftspear")
        .hand(A, "Memnite; Grow")
        .start(A, PrecombatMain);
    let mut s = s;
    s.cast(A, "Memnite").pay();
    assert_eq!(s.stack().len(), 1);
    s.resolve().cast_at(A, "Grow", "Memnite").pay();
    assert_eq!(s.stack().len(), 2);
    s.resolve();
    assert_eq!((size(&s, "Monastery Swiftspear"), size(&s, "Memnite")), ((2, 3), (1, 1)));
}

// [CR 702.123a]
#[test]
fn fabricate() {
    let s = scene().battlefield(A, "3 Swamp").hand(A, "Weaponcraft Enthusiast; Kill");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Weaponcraft Enthusiast").pay().resolve();
    let (mut t, mut u) = (s.clone(), s.clone());
    s.pass().pass().yes_no(A, Reason::May, true);
    assert_eq!((size(&s, "Weaponcraft Enthusiast"), there(&s, A, "Servo Token")), ((2, 3), 0));
    t.pass().pass().yes_no(A, Reason::May, false);
    assert_eq!((size(&t, "Weaponcraft Enthusiast"), there(&t, A, "Servo Token")), ((0, 1), 2));
    u.cast_at(A, "Kill", "Weaponcraft Enthusiast").pay().resolve();
    u.resolve();
    assert_eq!(there(&u, A, "Servo Token"), 2);
}
// If no counters can be put on it, the tokens are created instead. [CR 702.123a]
#[test]
fn fabricate_without_counters() {
    let s = scene().battlefield(A, "3 Swamp; Frozen").hand(A, "Weaponcraft Enthusiast");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Weaponcraft Enthusiast").pay().resolve().pass().pass().yes_no(A, Reason::May, true);
    assert_eq!(there(&s, A, "Servo Token"), 2);
}

// Life is gained only for what is lost. [CR 702.101a, 702.101b]
#[test]
fn extort() {
    for (field, life) in [("Memnite", (21, 19)), ("Steady Life", (20, 20))] {
        let s = scene().battlefield(A, "Syndic of Tithes; Swamp").battlefield(B, field);
        let mut s = s.hand(A, "Memnite").start(A, PrecombatMain);
        s.cast(A, "Memnite").pay().pass().pass().yes_no(A, Reason::MayPay, true).pay();
        assert_eq!((s.life(A), s.life(B)), life, "{field}");
        assert_eq!(s.stack().len(), 1);
    }
}

// [CR 702.110a, 702.110b]
#[test]
fn exploit() {
    let s = scene().battlefield(A, "5 Swamp; Memnite").battlefield(B, "Hill Giant");
    let mut s = s.hand(A, "Silumgar Butcher; Kill").start(A, PrecombatMain);
    s.cast(A, "Silumgar Butcher").pay().resolve();
    let (mut t, mut u) = (s.clone(), s.clone());
    s.pass().pass().yes_no(A, Reason::May, true).select(&["Memnite"]);
    s.target(&["Hill Giant"]).resolve();
    assert!(s.names(B, Zone::Battlefield).is_empty());
    // It can be the one sacrificed.
    t.pass().pass().yes_no(A, Reason::May, true).select(&["Silumgar Butcher"]);
    t.target(&["Hill Giant"]).resolve();
    assert!(t.names(B, Zone::Battlefield).is_empty());
    // It has to be there for that.
    u.cast_at(A, "Kill", "Silumgar Butcher").pay().resolve();
    u.pass().pass().yes_no(A, Reason::May, true);
    assert_eq!(there(&u, A, "Memnite"), 0);
    assert!(u.stack().is_empty() && there(&u, B, "Hill Giant") == 1);
}

// Each instance triggers by itself.
// [CR 702.23c, 702.39b, 702.45b, 702.46b, 702.86b, 702.105b, 702.115b, 702.121b]
// [CR 113.2c, 702.123b, 702.130b, 702.134b, 702.135b, 702.149b]
#[test]
fn having_it_twice() {
    // What makes it trigger: attacking, being blocked, dealing damage, entering, dying.
    let all = [
        ("Named(word: Rampage, n: N(1))", "block"),
        ("Keyword(Provoke)", "attack"),
        ("Named(word: Bushido, n: N(1))", "block"),
        ("Named(word: Soulshift, n: N(5))", "die"),
        ("Named(word: Annihilator, n: N(1))", "attack"),
        ("Keyword(Dethrone)", "attack"),
        ("Keyword(Ingest)", "damage"),
        ("Keyword(Melee)", "attack"),
        ("Named(word: Fabricate, n: N(1))", "enter"),
        ("Named(word: Afflict, n: N(1))", "block"),
        ("Keyword(Mentor)", "attack"),
        ("Named(word: Afterlife, n: N(1))", "die"),
        ("Keyword(Training)", "attack"),
    ];
    for (word, how) in all {
        let twice = format!(
            r#"[(name: "Twice", mana_cost: "{{0}}", types: [Creature], power: 3, toughness: 3,
              abilities: [{word}, {word}])]"#
        );
        let s = scene().define(&twice).battlefield(A, "Twice; Memnite; Craw Wurm");
        let s =
            s.battlefield(B, "Gray Ogre").hand(A, "Kill; Twice").graveyard(A, "Strangleroot Geist");
        let mut s = s.start(A, PrecombatMain);
        match how {
            "enter" => {
                s.cast(A, "Twice").pay().pass().pass();
            }
            "die" => {
                s.cast_at(A, "Kill", "Twice").pay().pass().pass();
            }
            _ => {
                s.attack(&["Twice", "Memnite", "Craw Wurm"]);
            }
        }
        match how {
            "block" => {
                s.block(&[("Gray Ogre", "Twice")]);
            }
            "damage" => {
                s.block(&[]).to(CombatDamage);
            }
            _ => {}
        }
        // Put them on the stack in any order, with any target.
        while s.stack().len() < 2 {
            match s.decision().reason {
                Reason::TriggerOrder => {
                    s.trigger("Twice");
                }
                Reason::Targets => {
                    let first = s.candidates()[0].clone();
                    s.target(&[&first]);
                }
                r => panic!("{word}: {r:?} with {:?} on the stack", s.stack()),
            }
        }
        if s.decision().reason == Reason::Targets {
            let first = s.candidates()[0].clone();
            s.target(&[&first]);
        }
        assert_eq!((s.stack().len(), s.decision().reason), (2, Reason::Priority), "{word}");
    }
}
