//! Phasing. CR 702.26, 610.4, 502.1.

use Step::*;
use mtg_cards::scenario::*;

const CARDS: &str = r#"[
  (name: "Many Draws", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Draw(who: You, count: Count(All([Type(Creature), ControlledBy(You)])))])]),
  (name: "Blast", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [Destroy(All([Type(Creature)]))])]),
  (name: "Clean Up", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [Destroy(All([Type(Enchantment)]))])]),
  (name: "Scratch", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [Damage(to: Target(0), amount: N(2))])]),
  (name: "Bigger", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [
      Lasting(what: Target(0), does: [Boost(power: N(3), toughness: N(3))]),
      Lasting(what: Target(0), does: [Boost(power: N(10), toughness: N(10))], until: Forever)])]),
  (name: "Steal", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [
      Lasting(what: Target(0), does: [Control(You)], until: EndOfTurn), Untap(Target(0))])]),
  (name: "Welcome", types: [Enchantment], abilities: [
    Triggered(when: Moves(what: [Type(Creature)], to: Battlefield),
      body: (effects: [GainLife(who: You, amount: N(1))])),
    Triggered(when: Moves(what: [Type(Creature)], from: Battlefield),
      body: (effects: [GainLife(who: You, amount: N(1))])),
    Triggered(when: Unattached(what: [Subtype("Equipment")]),
      body: (effects: [GainLife(who: You, amount: N(1))])),
    Triggered(when: Tapped(what: [Type(Creature)]),
      body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Warden", types: [Creature], power: 1, toughness: 1, abilities: [
    Triggered(when: Moves(what: [This], to: Battlefield), body: (effects: []))]),
  (name: "Gone Blade", types: [Artifact], subtypes: ["Equipment"], abilities: [
    Keyword(Phasing), Named(word: Equip, cost: [Mana("{0}")])]),
  (name: "Away", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [])], effects: [Phase(out: Target(0))])]),
  (name: "No Untapping", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Rules(rules: [Replace(would: Step(step: Untap, whose: You), does: [Do([])],
      next: Time)], until: Forever)])]),
  (name: "Soldiers", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Create(token: New(colors: [White], types: [Creature], subtypes: ["Soldier"], power: N(1), toughness: N(1)))])]),
]"#;

fn scene() -> Scenario {
    Scenario::new().define(CARDS).library(A, "20 Forest").library(B, "20 Forest")
}
fn there(s: &Play, p: PlayerId, name: &str) -> bool {
    s.names(p, Zone::Battlefield).iter().any(|n| n == name)
}
fn out(s: &Play) -> Vec<String> {
    s.game.phased_out().iter().map(|o| s.name(*o)).collect()
}
fn size(s: &Play, name: &str) -> (i32, i32) {
    let c = s.game.chars(s.permanent(name));
    (c.power.unwrap(), c.toughness.unwrap())
}
fn host(s: &Play, name: &str) -> Option<String> {
    let host = s.game.object(s.permanent(name)).unwrap().attached?;
    host.object().map(|o| s.name(o))
}

// Out and in, before its controller untaps, in every untap step of theirs. One that phases in can
// attack. [CR 502.1, 702.26a, 702.26c, 703.4a]
#[test]
fn every_other_turn() {
    let mut s = scene().battlefield(A, "Breezekeeper; Gray Ogre").start(A, PrecombatMain);
    s.to(DeclareAttackers).attack(&["Breezekeeper"]).to_turn(B, Upkeep);
    assert!(there(&s, A, "Breezekeeper"));
    s.to_turn(A, Upkeep);
    assert_eq!(out(&s), ["Breezekeeper"]);
    s.to_turn(B, Upkeep);
    assert!(!there(&s, A, "Breezekeeper"));
    s.to_turn(A, Upkeep);
    assert!(there(&s, A, "Breezekeeper") && out(&s).is_empty());
    // It is there in time to untap.
    assert!(!s.tapped("Breezekeeper"));
    s.to(DeclareAttackers);
    assert_eq!(s.can_attack(), ["Gray Ogre", "Breezekeeper"]);
}

// [CR 110.5, 702.26b, 702.26b#1]
#[test]
fn a_spell_doesnt_count_it() {
    let field = "Breezekeeper; Gray Ogre; Memnite; 0 Island";
    let mut s = scene().battlefield(A, field).hand(A, "Many Draws; Away").start(A, PrecombatMain);
    s.cast_at(A, "Away", "Memnite").pay().resolve();
    let before = s.names(A, Zone::Hand).len();
    s.cast_and_resolve(A, "Many Draws");
    assert_eq!(s.names(A, Zone::Hand).len(), before - 1 + 2);
}

// [CR 702.26b, 702.26b#2]
#[test]
fn a_spell_doesnt_destroy_it() {
    let mut s =
        scene().battlefield(B, "Gray Ogre; Memnite").hand(A, "Blast; Away").start(A, PrecombatMain);
    s.cast_at(A, "Away", "Memnite").pay().resolve();
    s.cast_and_resolve(A, "Blast");
    assert!(s.names(B, Zone::Battlefield).is_empty());
    s.to_turn(B, Upkeep);
    assert_eq!(s.names(B, Zone::Battlefield), ["Memnite"]);
}

// A target that has phased out is illegal. [CR 608.2b, 702.26b]
#[test]
fn reality_ripple_in_response() {
    let s =
        scene().battlefield(B, "Gray Ogre; 2 Island").hand(B, "Reality Ripple").hand(A, "Scratch");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Scratch", "Gray Ogre").pay();
    s.priority(B).cast_at(B, "Reality Ripple", "Gray Ogre").pay().resolve();
    s.resolve();
    s.to_turn(B, Upkeep);
    assert_eq!(s.damage("Gray Ogre"), 0);
}

// Nothing triggers on it entering, leaving, or being tapped or unattached, and counters and
// tokens stay. [CR 702.26d, 702.26g, 702.26j]
#[test]
fn slip_out_the_back() {
    let field = "Gray Ogre; Bonesplitter; 2 Island; Welcome";
    let s = scene().battlefield(A, field).hand(A, "Slip Out the Back; Soldiers; Away");
    let mut s = s.start(A, PrecombatMain);
    s.activate("Bonesplitter").target(&["Gray Ogre"]).pay().resolve();
    s.cast_at(A, "Slip Out the Back", "Gray Ogre").pay().resolve();
    assert_eq!(out(&s), ["Gray Ogre", "Bonesplitter"]);
    s.cast_and_resolve(A, "Soldiers").resolve();
    s.cast_at(A, "Away", "Soldier Token").pay().resolve();
    s.to_turn(A, Upkeep);
    assert_eq!(s.life(A), 21); // for the token
    assert!(s.stack().is_empty());
    assert_eq!(size(&s, "Gray Ogre"), (5, 3));
    assert_eq!(host(&s, "Bonesplitter").as_deref(), Some("Gray Ogre"));
    assert!(there(&s, A, "Soldier Token"));
}

// Directly and indirectly at once is indirectly: it waits for the creature.
// [CR 702.26g, 702.26h]
#[test]
fn directly_and_indirectly() {
    let s = scene().battlefield(B, "Gray Ogre").battlefield(A, "Breezekeeper; Gone Blade");
    let mut s = s.start(A, PrecombatMain);
    s.activate("Gone Blade").target(&["Breezekeeper"]).pay().resolve();
    s.to_turn(A, Upkeep);
    assert_eq!(out(&s), ["Breezekeeper", "Gone Blade"]);
    s.to_turn(B, Upkeep).to_turn(A, Upkeep);
    assert_eq!(host(&s, "Gone Blade").as_deref(), Some("Breezekeeper"));
}

// By itself, it comes back attached if what it was attached to is still there.
// [CR 702.26i, 702.26j]
#[test]
fn equipment_that_phased_out_directly() {
    for gone in [false, true] {
        let s = scene().battlefield(A, "Gray Ogre; Gone Blade; Welcome").hand(A, "Blast");
        let mut s = s.start(A, PrecombatMain);
        s.activate("Gone Blade").target(&["Gray Ogre"]).pay().resolve();
        s.to_turn(A, Upkeep);
        assert_eq!(out(&s), ["Gone Blade"]);
        if gone {
            s.cast_and_resolve(A, "Blast").resolve();
        }
        let life = s.life(A);
        s.to_turn(B, Upkeep).to_turn(A, Upkeep);
        assert_eq!(host(&s, "Gone Blade").is_none(), gone);
        assert_eq!(s.life(A), life);
    }
}

// An Aura that comes back without the creature goes to the graveyard. [CR 702.26i, 704.5m]
#[test]
fn aura_that_phased_out_directly() {
    let s = scene().battlefield(A, "Gray Ogre; Island").hand(A, "Vanishing; Away; Blast");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Vanishing", "Gray Ogre").pay().resolve();
    s.cast_at(A, "Away", "Vanishing").pay().resolve();
    s.cast_and_resolve(A, "Blast");
    s.to_turn(A, Upkeep);
    assert_eq!(s.names(A, Zone::Graveyard).iter().filter(|n| *n == "Vanishing").count(), 1);
}

// It goes with the creature and comes back with it. [CR 702.26g]
#[test]
fn vanishing() {
    let s = scene().battlefield(A, "3 Island").battlefield(B, "Gray Ogre").hand(A, "Vanishing");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Vanishing", "Gray Ogre").pay().resolve();
    s.activate("Vanishing").pay().resolve();
    assert_eq!(out(&s), ["Gray Ogre", "Vanishing"]);
    // Not in its own controller's untap step, but in the creature's.
    s.to_turn(B, Upkeep);
    assert_eq!(host(&s, "Vanishing").as_deref(), Some("Gray Ogre"));
}

// [CR 506.4, 702.26b]
#[test]
fn removed_from_combat() {
    let s = scene().battlefield(A, "Gray Ogre").battlefield(B, "Hill Giant").hand(B, "Away");
    let mut s = s.start(A, BeginCombat);
    s.to(DeclareAttackers).attack(&["Gray Ogre"]).to(DeclareBlockers);
    s.block(&[("Hill Giant", "Gray Ogre")])
        .priority(B)
        .cast_at(B, "Away", "Hill Giant")
        .pay()
        .resolve();
    s.to(EndCombat);
    // It was blocked.
    assert_eq!((s.life(B), s.damage("Gray Ogre")), (20, 0));
}

// Damage goes away while it is phased out, and effects end, but others go on.
// [CR 514.2, 702.26e, 702.26f]
#[test]
fn effects_on_what_is_phased_out() {
    let s = scene().battlefield(A, "Hill Giant").hand(A, "Bigger; Scratch; Away");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Bigger", "Hill Giant").pay().resolve();
    s.cast_at(A, "Scratch", "Hill Giant").pay().resolve();
    assert_eq!((size(&s, "Hill Giant"), s.damage("Hill Giant")), ((16, 16), 2));
    s.cast_at(A, "Away", "Hill Giant").pay().resolve();
    s.to_turn(A, Upkeep);
    assert_eq!((size(&s, "Hill Giant"), s.damage("Hill Giant")), ((13, 13), 0));
}

// It phases in in the untap step of who controlled it, under its owner's control if the effect
// has ended. That is a ruling for Teferi's Protection. [CR 702.26a, 702.26f]
#[test]
fn stolen_and_phased_out() {
    let s = scene().battlefield(B, "Gray Ogre").hand(A, "Steal; Away");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Steal", "Gray Ogre").pay().resolve();
    s.cast_at(A, "Away", "Gray Ogre").pay().resolve();
    s.to_turn(B, Upkeep);
    assert!(!there(&s, B, "Gray Ogre"));
    s.to_turn(A, Upkeep);
    assert!(there(&s, B, "Gray Ogre"));
}

// "For as long as" an effect's source is there, it has to be phased in. [CR 611.2b, 702.26f]
#[test]
fn effects_that_track_it() {
    let keeper = r#"[(name: "Keeper", types: [Creature], power: 1, toughness: 1, abilities: [
      Activated(cost: [], body: (targets: [(what: [Type(Creature)])], effects: [Lasting(
        what: Target(0), does: [Control(You)], until: While(Exists([This, ControlledBy(You)])))]))])]"#;
    let s =
        scene().define(keeper).battlefield(A, "Keeper").battlefield(B, "Gray Ogre").hand(A, "Away");
    let mut s = s.start(A, PrecombatMain);
    s.activate("Keeper").target(&["Gray Ogre"]).resolve();
    assert!(there(&s, A, "Gray Ogre"));
    s.cast_at(A, "Away", "Keeper").pay().resolve();
    assert!(there(&s, B, "Gray Ogre"));
    s.to_turn(A, Upkeep);
    assert!(there(&s, A, "Keeper") && there(&s, B, "Gray Ogre"));
}

// No untap step, no phasing. [CR 702.26m]
#[test]
fn skipping_the_untap_step() {
    let s = scene().battlefield(A, "Breezekeeper; Gray Ogre").hand(A, "No Untapping; Away");
    let mut s = s.start(A, PrecombatMain);
    s.cast_and_resolve(A, "No Untapping");
    s.cast_at(A, "Away", "Gray Ogre").pay().resolve();
    s.to_turn(A, Upkeep);
    assert!(there(&s, A, "Breezekeeper") && !there(&s, A, "Gray Ogre"));
    s.to_turn(B, Upkeep).to_turn(A, Upkeep);
    assert!(!there(&s, A, "Breezekeeper") && there(&s, A, "Gray Ogre"));
}

// Having phasing twice is the same. [CR 702.26p]
#[test]
fn cloak_of_invisibility() {
    let s = scene().battlefield(A, "Breezekeeper; Island").hand(A, "Cloak of Invisibility");
    let mut s = s.battlefield(B, "Wind Drake").start(A, PrecombatMain);
    s.cast_at(A, "Cloak of Invisibility", "Breezekeeper").pay().resolve();
    s.to(DeclareAttackers).attack(&["Breezekeeper"]).to(DeclareBlockers);
    assert!(s.can_block("Wind Drake").is_empty());
    s.to_turn(A, Upkeep);
    assert_eq!(out(&s), ["Breezekeeper", "Cloak of Invisibility"]);
    s.to_turn(B, Upkeep).to_turn(A, Upkeep);
    assert!(out(&s).is_empty());
}

// Looking back in time, and not phasing out at all. [CR 603.10b, 702.26a]
#[test]
fn ertais_familiar() {
    let mut s = scene().battlefield(A, "Ertai's Familiar; Island").start(A, PrecombatMain);
    s.to_turn(A, Upkeep).resolve();
    assert_eq!((out(&s).len(), s.names(A, Zone::Graveyard).len()), (1, 3));
    s.to_turn(B, Upkeep).to_turn(A, Upkeep);
    assert!(there(&s, A, "Ertai's Familiar") && s.stack().is_empty());
    // Until A's next upkeep.
    s.activate("Ertai's Familiar").pay().resolve();
    s.to_turn(B, Upkeep).to_turn(A, Upkeep);
    assert!(there(&s, A, "Ertai's Familiar"));
    s.to_turn(B, Upkeep).to_turn(A, Upkeep);
    assert!(!there(&s, A, "Ertai's Familiar"));
}

// [CR 702.26c]
#[test]
fn shimmering_efreet() {
    let mut s = scene()
        .battlefield(A, "Shimmering Efreet")
        .battlefield(B, "Gray Ogre")
        .start(A, PrecombatMain);
    s.to_turn(A, Upkeep).to_turn(B, Upkeep).to_turn(A, Upkeep);
    s.target(&["Gray Ogre"]).resolve();
    assert_eq!(out(&s), ["Gray Ogre"]);
}

// Both at the same time. [CR 702.26e]
#[test]
fn time_and_tide() {
    let s =
        scene().battlefield(A, "Breezekeeper; Gray Ogre; 2 Island").hand(A, "Time and Tide; Away");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Away", "Gray Ogre").pay().resolve();
    s.cast_and_resolve(A, "Time and Tide");
    assert_eq!(out(&s), ["Breezekeeper"]);
    assert!(there(&s, A, "Gray Ogre"));
}

// Not in an untap step, but when Oubliette leaves, tapped without "becoming" tapped.
// [CR 610.4, 610.4a]
#[test]
fn oubliette() {
    let s = scene().battlefield(A, "3 Swamp; Welcome").battlefield(B, "Gray Ogre; Memnite");
    let mut s = s.hand(A, "Oubliette").hand(B, "Clean Up").start(A, PrecombatMain);
    s.cast(A, "Oubliette").pay().pass().pass().target(&["Gray Ogre"]).resolve();
    assert_eq!(out(&s), ["Gray Ogre"]);
    s.to_turn(B, PrecombatMain);
    assert_eq!(out(&s), ["Gray Ogre"]);
    s.cast_and_resolve(B, "Clean Up");
    assert!(s.tapped("Gray Ogre") && s.stack().is_empty());
    assert_eq!(s.life(A), 20);
}

// Gone before its ability resolves. [CR 610.4c]
#[test]
fn oubliette_is_gone() {
    let s = scene().battlefield(A, "3 Swamp").battlefield(B, "Gray Ogre");
    let mut s = s.hand(A, "Oubliette").hand(B, "Clean Up").start(A, PrecombatMain);
    s.cast(A, "Oubliette").pay().pass().pass().target(&["Gray Ogre"]);
    s.priority(B).cast_and_resolve(B, "Clean Up").resolve();
    assert!(there(&s, B, "Gray Ogre") && !s.tapped("Gray Ogre"));
}

// Phased in by something else, it has nothing to do with Oubliette any more, and Oubliette
// phasing out isn't leaving. [CR 610.4a, 702.26d]
#[test]
fn oubliette_and_time_and_tide() {
    let s = scene().battlefield(A, "5 Swamp; 2 Island").battlefield(B, "Gray Ogre");
    let mut s = s.hand(A, "Oubliette; Time and Tide; 2 Away; Clean Up").start(A, PrecombatMain);
    s.cast(A, "Oubliette").pay().pass().pass().target(&["Gray Ogre"]).resolve();
    let mut t = s.clone();
    t.cast_at(A, "Away", "Oubliette").pay().resolve();
    assert_eq!(out(&t), ["Gray Ogre", "Oubliette"]);

    s.cast_and_resolve(A, "Time and Tide");
    assert!(there(&s, B, "Gray Ogre") && !s.tapped("Gray Ogre"));
    s.cast_at(A, "Away", "Gray Ogre").pay().resolve();
    s.cast_and_resolve(A, "Clean Up");
    assert_eq!(out(&s), ["Gray Ogre"]);
    s.to_turn(B, Upkeep);
    assert!(there(&s, B, "Gray Ogre") && !s.tapped("Gray Ogre"));
}

// [CR 702.16j, 702.26b]
#[test]
fn teferis_protection() {
    let s = scene().battlefield(A, "3 Plains; Gray Ogre").battlefield(B, "Hill Giant");
    let mut s = s.hand(A, "Teferi's Protection").start(B, BeginCombat);
    s.to(DeclareAttackers).attack(&["Hill Giant"]);
    s.priority(A).cast(A, "Teferi's Protection").pay().resolve();
    assert!(s.names(A, Zone::Battlefield).is_empty());
    assert_eq!(s.names(A, Zone::Exile), ["Teferi's Protection"]);
    s.to_turn(A, Upkeep);
    assert_eq!((s.life(A), s.names(A, Zone::Battlefield).len()), (20, 4));
}

// [CR 607.2d, 702.26a]
#[test]
fn shimmer() {
    let s = scene().battlefield(A, "4 Island; Forest").hand(A, "Shimmer");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Shimmer").pay().pass().pass().word(A, "Island");
    s.to_turn(A, Upkeep);
    assert_eq!(out(&s), ["Island"; 4]);
}

// A player sees what is phased out. [CR 702.26b]
#[test]
fn taniwha() {
    let mut s = scene().battlefield(A, "Taniwha; 2 Island").start(A, Upkeep);
    s.resolve();
    let seen = s.game.observe(B);
    assert_eq!((seen.battlefield.len(), seen.phased_out.len()), (1, 2));
}

// An effect only finds what is phased in when it begins, also if the rest returns during its
// duration. [CR 611.2c, 702.26e]
#[test]
fn an_effect_doesnt_include_it() {
    let rally = r#"[(name: "Rally", mana_cost: "{0}", types: [Instant], abilities: [Spell(effects: [
      Lasting(what: All([Type(Creature)]), does: [Boost(power: N(1), toughness: N(1))])])])]"#;
    let s = scene().define(rally).battlefield(A, "Hill Giant; Gray Ogre; 2 Island");
    let mut s = s.hand(A, "Away; Rally; Time and Tide").start(A, PrecombatMain);
    s.cast_at(A, "Away", "Gray Ogre").pay().resolve();
    s.cast_and_resolve(A, "Rally").cast_and_resolve(A, "Time and Tide");
    assert_eq!((size(&s, "Hill Giant"), size(&s, "Gray Ogre")), ((4, 4), (2, 2)));
}

const JAILER: &str = r#"[(name: "Jailer", types: [Enchantment], abilities: [
  Activated(cost: [], body: (targets: [(what: [Type(Creature)])],
    effects: [PhaseOutUntilLeaves(what: Target(0))]))])]"#;

// Gone while an activated ability waits to resolve. [CR 610.4b]
#[test]
fn an_activated_ability_of_something_gone() {
    let s = scene().define(JAILER).battlefield(A, "Jailer").battlefield(B, "Gray Ogre");
    let mut s = s.hand(B, "Clean Up").start(A, PrecombatMain);
    s.activate("Jailer").target(&["Gray Ogre"]);
    s.priority(B).cast_and_resolve(B, "Clean Up").resolve();
    assert!(there(&s, B, "Gray Ogre"));
}

// Two that leave together let go together: the creature sees the other one phase in as well.
// [CR 610.4d]
#[test]
fn both_return_at_once() {
    let watcher = r#"[(name: "Watcher", types: [Creature], power: 1, toughness: 1, abilities: [
      Triggered(when: PhasesIn(what: [Type(Creature)]),
        body: (effects: [GainLife(who: You, amount: N(1))]))])]"#;
    let s = scene().define(JAILER).define(&JAILER.replace("Jailer", "Other Jailer"));
    let s = s.define(watcher).battlefield(A, "Jailer; Other Jailer").hand(A, "Clean Up");
    let mut s = s.battlefield(B, "Gray Ogre; Watcher").start(A, PrecombatMain);
    s.activate("Jailer").target(&["Gray Ogre"]).resolve();
    s.activate("Other Jailer").target(&["Watcher"]).resolve();
    assert_eq!(out(&s).len(), 2);
    s.cast_and_resolve(A, "Clean Up");
    // Its controller puts both on the stack.
    s.trigger("Watcher").resolve().resolve();
    assert_eq!(s.life(B), 22);
}
