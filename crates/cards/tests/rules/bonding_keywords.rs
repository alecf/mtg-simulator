//! Keywords that tie one card to another, or that care about how a card arrives.
//! CR 702.55, 702.75, 702.94, 702.95, 702.141, 702.154, 702.165.

use Step::*;
use mtg_cards::scenario::*;
use mtg_engine::card::Keyword;

const CARDS: &str = r#"[
  (name: "Kill", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [Destroy(Target(0))])]),
  (name: "Nope", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [In(Stack)])], effects: [Counter(Target(0))])]),
  (name: "Take", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])],
      effects: [Lasting(what: Target(0), does: [Control(You)], until: Forever)])]),
  (name: "Give Back", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])],
      effects: [Lasting(what: Target(0), does: [Control(Owner(Target(0)))], until: Forever)])]),
  (name: "Petrify", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])],
      effects: [Lasting(what: Target(0), does: [CardTypes(types: [Artifact])])])]),
  (name: "Muzzle", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])],
      effects: [Lasting(what: Target(0), does: [LoseAbilities], until: Forever)])]),
  (name: "Twin", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [Create(token: CopyOf(of: Target(0)))])]),
  (name: "Smash", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Artifact)])], effects: [Destroy(Target(0))])]),
  (name: "Wings", types: [Enchantment], abilities: [
    Static(what: [Type(Creature), ControlledBy(You)], does: [Gain([Keyword(Flying)])])]),
  (name: "Study", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [Draw(who: You, count: N(2))])]),
  (name: "Sprite", mana_cost: "{0}", types: [Creature], power: 1, toughness: 1),
  (name: "Lookout", mana_cost: "{0}", types: [Creature], power: 3, toughness: 1,
    abilities: [Keyword(Vigilance)]),
]"#;

fn scene(mine: &str, theirs: &str) -> Scenario {
    scene_with("20 Forest", mine, theirs)
}
/// With these cards on top of the library of A.
fn scene_with(library: &str, mine: &str, theirs: &str) -> Scenario {
    let s = Scenario::new().define(CARDS).battlefield(A, mine).battlefield(B, theirs);
    s.library(A, library).library(B, "20 Forest")
}
fn pt(s: &Play, name: &str) -> (i32, i32) {
    let c = s.game.chars(s.permanent(name));
    (c.power.unwrap(), c.toughness.unwrap())
}
fn has(s: &Play, name: &str, k: Keyword) -> bool {
    s.game.chars(s.permanent(name)).with(k)
}
/// What it is paired with.
fn partner(s: &Play, name: &str) -> Option<ObjId> {
    s.game.object(s.permanent(name)).unwrap().paired
}

// ---- Soulbond ----

// It enters, and is paired with another creature if its controller likes.
// [CR 702.95a, 702.95b]
#[test]
fn soulbond_as_it_enters() {
    for yes in [true, false] {
        let s = scene("2 Mountain; Hill Giant (sick)", "Craw Wurm").hand(A, "Lightning Mauler");
        let mut s = s.start(A, PrecombatMain);
        s.cast(A, "Lightning Mauler").resolve().pass().pass();
        // Only one's own creatures.
        assert_eq!(s.candidates().len(), 1);
        s.select(if yes { &["Hill Giant"] } else { &[] });
        assert_eq!(partner(&s, "Hill Giant"), yes.then(|| s.permanent("Lightning Mauler")));
        assert_eq!(partner(&s, "Lightning Mauler"), yes.then(|| s.permanent("Hill Giant")));
        assert_eq!(has(&s, "Hill Giant", Keyword::Haste), yes);
        assert_eq!(has(&s, "Lightning Mauler", Keyword::Haste), yes);
    }
}
// Another creature enters. A creature has only one partner at a time, so it doesn't trigger
// for a third. [CR 702.95a, 702.95d]
#[test]
fn soulbond_as_another_enters() {
    let s = scene("Druid's Familiar", "").hand(A, "2 Sprite");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Sprite").resolve().pass().pass().yes_no(A, Reason::May, true);
    assert_eq!((pt(&s, "Sprite"), pt(&s, "Druid's Familiar")), ((3, 3), (4, 4)));
    let first = s.permanent("Sprite");
    s.cast(A, "Sprite").resolve();
    assert!(s.stack().is_empty());
    assert_eq!(partner(&s, "Druid's Familiar"), Some(first));
}
// With nothing to pair it with, it doesn't trigger. [CR 702.95a, 603.4]
#[test]
fn soulbond_alone() {
    let s = scene("2 Mountain", "Craw Wurm").hand(A, "Lightning Mauler");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Lightning Mauler").resolve();
    assert!(s.stack().is_empty());
}
// One of them has left, isn't a creature, or is controlled by somebody else by then.
// [CR 702.95c]
#[test]
fn soulbond_too_late() {
    for how in ["Kill", "Petrify", "Take"] {
        let s = scene("Druid's Familiar", "").hand(A, "Sprite").hand(B, how);
        let mut s = s.start(A, PrecombatMain);
        s.cast(A, "Sprite").resolve();
        assert_eq!(s.stack().len(), 1);
        s.priority(B).cast_at(B, how, "Sprite").resolve().resolve();
        assert_eq!(partner(&s, "Druid's Familiar"), None, "{how}");
        assert_eq!(pt(&s, "Druid's Familiar"), (2, 2));
    }
}
// They stay unpaired after that, whatever happens. [CR 702.95e]
#[test]
fn pairs_come_apart() {
    for how in ["Kill", "Petrify", "Take"] {
        for whom in ["Sprite", "Druid's Familiar"] {
            let s = scene("Druid's Familiar", "").hand(A, "Sprite; Give Back").hand(B, how);
            let mut s = s.start(A, PrecombatMain);
            s.cast(A, "Sprite").resolve().pass().pass().yes_no(A, Reason::May, true);
            s.priority(B).cast_at(B, how, whom).resolve();
            for name in ["Sprite", "Druid's Familiar"] {
                if s.names(A, Zone::Battlefield).iter().any(|n| n == name) {
                    assert_eq!(partner(&s, name), None, "{how} {whom}");
                }
            }
            if how == "Take" {
                s.priority(A).cast_at(A, "Give Back", whom).resolve();
                assert_eq!(partner(&s, "Druid's Familiar"), None);
                assert_eq!(pt(&s, "Druid's Familiar"), (2, 2));
            }
        }
    }
}
// Losing the ability doesn't unpair it. [CR 702.95e]
#[test]
fn a_pair_without_soulbond() {
    let s = scene("Druid's Familiar", "").hand(A, "Sprite; Muzzle");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Sprite").resolve().pass().pass().yes_no(A, Reason::May, true);
    s.cast_at(A, "Muzzle", "Druid's Familiar").resolve();
    assert_eq!(partner(&s, "Sprite"), Some(s.permanent("Druid's Familiar")));
    assert_eq!(pt(&s, "Sprite"), (1, 1));
}

// ---- Haunt ----

// It is exiled haunting a creature, and its ability works in exile. [CR 702.55a, 702.55b, 702.55c]
#[test]
fn haunt_on_a_creature() {
    let s = scene("Absolver Thrull; Sprite", "2 Glorious Anthem; Hill Giant").hand(A, "3 Kill");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Kill", "Absolver Thrull").resolve();
    s.target(&["Hill Giant"]).resolve();
    let [card] = s.game.exile()[..] else { panic!("it is exiled") };
    assert_eq!(s.game.object(card).unwrap().tied, Some(s.permanent("Hill Giant")));
    // Another creature dies.
    s.cast_at(A, "Kill", "Sprite").resolve();
    assert!(s.stack().is_empty());
    s.cast_at(A, "Kill", "Hill Giant").resolve().target(&["Glorious Anthem#1"]).resolve();
    assert_eq!(s.names(B, Zone::Graveyard).len(), 2);
    assert_eq!(s.game.exile().len(), 1);
}
// "Regardless of whether or not that object is still a creature." [CR 702.55b]
#[test]
fn haunting_what_is_no_creature() {
    let s =
        scene("Absolver Thrull", "Glorious Anthem; Alpha Myr").hand(A, "2 Kill; Petrify; Smash");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Kill", "Absolver Thrull").resolve().target(&["Alpha Myr"]).resolve();
    s.cast_at(A, "Petrify", "Alpha Myr").resolve();
    assert!(!s.game.chars(s.permanent("Alpha Myr")).is(mtg_engine::types::CardType::Creature));
    s.cast_at(A, "Smash", "Alpha Myr").resolve();
    assert_eq!(s.stack().len(), 1);
}
// It goes on haunting a creature that left long ago, which has no effect. [CR 702.55b]
#[test]
fn haunting_in_vain() {
    let s = scene("Absolver Thrull; Sprite", "Hill Giant").hand(A, "3 Kill");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Kill", "Absolver Thrull").resolve().target(&["Hill Giant"]).resolve();
    s.cast_at(A, "Kill", "Hill Giant").resolve().to_turn(B, Upkeep);
    s.to_turn(A, PrecombatMain).cast_at(A, "Kill", "Sprite").resolve();
    assert!(s.stack().is_empty());
    assert_eq!(s.game.exile().len(), 1);
}
// If the target is gone, the card stays in the graveyard. [CR 702.55a, 608.2b]
#[test]
fn haunting_nothing() {
    let s = scene("Absolver Thrull", "Hill Giant").hand(A, "2 Kill");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Kill", "Absolver Thrull").resolve().target(&["Hill Giant"]);
    s.cast_at(A, "Kill", "Hill Giant").resolve().resolve();
    assert!(s.game.exile().is_empty());
    assert!(s.stack().is_empty());
}
// On a sorcery: as it resolves, not if it is countered. [CR 702.55a, 702.55c]
#[test]
fn haunt_on_a_sorcery() {
    let s = scene("Swamp", "Hill Giant").hand(A, "Cry of Contrition; Kill").hand(B, "3 Forest");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Cry of Contrition", "B").pass().pass();
    s.select(&["Forest#1"]).target(&["Hill Giant"]).resolve();
    assert_eq!(s.game.exile().len(), 1);
    s.cast_at(A, "Kill", "Hill Giant").resolve().target(&["B"]).pass().pass();
    s.select(&["Forest#1"]);
    assert_eq!(s.names(B, Zone::Hand).len(), 1);

    let s = scene("Swamp", "Hill Giant").hand(A, "Cry of Contrition").hand(B, "Nope");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Cry of Contrition", "B").priority(B);
    s.cast_at(B, "Nope", "Cry of Contrition").resolve();
    assert!(s.stack().is_empty());
    assert_eq!(s.names(A, Zone::Graveyard), ["Cry of Contrition"]);
}

// ---- Hideaway ----

// One of four cards goes to exile face down, and only its controller has seen it. The rest go
// to the bottom. [CR 702.75a, 702.75b, 607.2a]
#[test]
fn hideaway() {
    let s = scene_with("Shock; Hill Giant; Opt; Craw Wurm; 5 Forest", "2 Island", "");
    let s = s.hand(A, "Watcher for Tomorrow; Kill");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Watcher for Tomorrow").resolve();
    assert!(s.tapped("Watcher for Tomorrow"));
    s.pass().pass();
    assert_eq!(s.candidates().len(), 4);
    s.select(&["Opt"]);
    let [card] = s.game.exile()[..] else { panic!("one card") };
    let o = s.game.object(card).unwrap();
    assert!(o.is_face_down());
    assert!(o.known_by.contains(A) && !o.known_by.contains(B));
    let mut under = s.names(A, Zone::Library)[..3].to_vec();
    under.sort();
    assert_eq!(under, ["Craw Wurm", "Hill Giant", "Shock"]);
    s.cast_at(A, "Kill", "Watcher for Tomorrow").resolve().resolve();
    assert_eq!(s.names(A, Zone::Hand), ["Opt"]);
}
// Whoever controls the permanent may look at the card. [CR 702.75a]
#[test]
fn hideaway_under_new_control() {
    let s = scene("2 Island", "").hand(A, "Watcher for Tomorrow").hand(B, "Take");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Watcher for Tomorrow").resolve().pass().pass().select(&["Forest#1"]);
    let card = s.game.exile()[0];
    s.priority(B).cast_at(B, "Take", "Watcher for Tomorrow").resolve();
    assert!(s.game.object(card).unwrap().known_by.contains(B));
}

// ---- Miracle ----

// The first card drawn in a turn can be revealed and cast for less, at any time.
// [CR 702.94a, 702.94b, 121.9]
#[test]
fn miracle() {
    let s = scene_with("Vanishment; 9 Forest", "Island", "Hill Giant");
    let mut s = s.start(A, Upkeep);
    s.pass().pass().yes_no(A, Reason::RevealDrawn, true);
    let card = s.game.zone(Zone::Hand, A)[0];
    assert!(s.game.object(card).unwrap().known_by.contains(B));
    assert_eq!(s.stack().len(), 1);
    s.pass().pass().select(&["Vanishment"]).target(&["Hill Giant"]).pay().resolve();
    assert!(s.tapped("Island"));
    assert_eq!(s.names(B, Zone::Library).last().map(|n| &**n), Some("Hill Giant"));
    assert_eq!(s.names(A, Zone::Graveyard), ["Vanishment"]);
}
// Without revealing it, it is only drawn, and nobody else learns of it. [CR 702.94a, 121.9]
#[test]
fn no_miracle() {
    let s = scene_with("Vanishment; 9 Forest", "Island", "Hill Giant");
    let mut s = s.start(A, Upkeep);
    s.pass().pass().yes_no(A, Reason::RevealDrawn, false);
    let card = s.game.zone(Zone::Hand, A)[0];
    assert!(!s.game.object(card).unwrap().known_by.contains(B));
    assert!(s.stack().is_empty());
}
// Of two cards drawn together, only the first one. It is asked about before the second is
// drawn. [CR 702.94a, 121.2, 121.9]
#[test]
fn only_the_first_card() {
    let s = scene_with("Vanishment; Opt; 2 Vanishment; 9 Forest", "Island", "Hill Giant");
    let mut s = s.hand(A, "2 Study").start(A, PrecombatMain);
    s.cast(A, "Study").pass().pass();
    assert_eq!(s.game.zone(Zone::Hand, A).len(), 2);
    s.yes_no(A, Reason::RevealDrawn, false);
    assert_eq!(s.game.zone(Zone::Hand, A).len(), 3);
    s.cast(A, "Study").resolve();
    assert_eq!(s.game.zone(Zone::Hand, A).len(), 4);
    assert!(s.stack().is_empty());

    let s = scene_with("Opt; Vanishment; 9 Forest", "Island", "Hill Giant");
    let mut s = s.hand(A, "Study").start(A, PrecombatMain);
    s.cast(A, "Study").resolve();
    assert!(s.stack().is_empty());
}
// X is chosen for the miracle cost, and counts twice in the mana value. [CR 702.94a, 107.3a, 202.3e]
#[test]
fn miracle_with_x() {
    let s = scene_with("Entreat the Angels; 9 Forest", "5 Plains", "");
    let mut s = s.start(A, Upkeep);
    s.pass().pass().yes_no(A, Reason::RevealDrawn, true).pass().pass();
    s.select(&["Entreat the Angels"]).x(3).pay();
    assert_eq!(s.game.chars(s.game.zone(Zone::Stack, A)[0]).name.as_ref(), "Entreat the Angels");
    s.resolve();
    assert_eq!(s.names(A, Zone::Battlefield).iter().filter(|n| *n == "Angel Token").count(), 3);
}

// ---- Encore ----

// A token for each opponent, which has to attack them and is sacrificed in the end.
// [CR 702.141a]
#[test]
fn encore() {
    let s = scene("4 Mountain", "").graveyard(A, "Impulsive Pilferer");
    let mut s = s.start(A, PrecombatMain);
    s.activate("Impulsive Pilferer").pay();
    assert_eq!(s.names(A, Zone::Exile), ["Impulsive Pilferer"]);
    s.resolve();
    assert!(has(&s, "Impulsive Pilferer", Keyword::Haste));
    s.to(DeclareAttackers);
    s.attack(&["Impulsive Pilferer"]).to(End);
    assert_eq!(s.life(B), 19);
    s.resolve();
    assert!(!s.names(A, Zone::Battlefield).contains(&"Impulsive Pilferer".to_string()));
    // It was a copy of the card, so it had this ability too.
    s.resolve();
    assert!(s.names(A, Zone::Battlefield).contains(&"Treasure Token".to_string()));
}
// Not attacking with it isn't legal. [CR 702.141a, 508.1d]
#[test]
fn the_token_has_to_attack() {
    let s = scene("4 Mountain; Hill Giant", "").graveyard(A, "Impulsive Pilferer");
    let mut s = s.start(A, PrecombatMain);
    s.activate("Impulsive Pilferer").pay().resolve().to(DeclareAttackers);
    let without = Answer::Attack(vec![]);
    assert!(s.game.clone().submit(without).is_err());
    s.attack(&["Impulsive Pilferer"]);
}
// Only as a sorcery. [CR 702.141a]
#[test]
fn encore_only_as_a_sorcery() {
    let s = scene("4 Mountain", "").graveyard(A, "Impulsive Pilferer");
    let s = s.start(A, Upkeep);
    let card = s.game.zone(Zone::Graveyard, A)[0];
    let encore = |c: &Choice| matches!(c, Choice::Activate { obj, .. } if *obj == card);
    assert!(!s.options().iter().any(encore));
}

// ---- Enlist ----

// The power of the tapped creature is added. It can't be one that attacks, even if that is
// untapped, or one that came this turn unless it has haste.
// [CR 702.154a, 702.154b, 702.154c, 508.1g]
#[test]
fn enlist() {
    let mine = "Coalition Skyknight; Hill Giant; Lookout; Sprite (sick)";
    let s = scene(mine, "");
    let mut s = s.start(A, DeclareAttackers);
    s.attack(&["Coalition Skyknight", "Lookout"]).yes_no(A, Reason::MayPay, true);
    // Of those that can be tapped there is only the Giant.
    assert!(s.tapped("Hill Giant"));
    assert!(!s.tapped("Lookout") && !s.tapped("Sprite"));
    s.resolve();
    assert_eq!(pt(&s, "Coalition Skyknight"), (5, 2));
    s.to(End);
    assert_eq!(s.life(B), 20 - 5 - 3);
}
// Tapping the other creature is what enlists it, once for each. [CR 702.154c]
#[test]
fn whenever_it_enlists() {
    for (yes, stack) in [(true, 2), (false, 0)] {
        let s = scene("Guardian of New Benalia; Hill Giant", "").start(A, DeclareAttackers);
        let mut s = s;
        s.attack(&["Guardian of New Benalia"]).yes_no(A, Reason::MayPay, yes);
        if yes {
            let first = s.options()[0];
            s.expects(A, Reason::TriggerOrder).choose(first);
        }
        assert_eq!(s.stack().len(), stack);
    }
}
// It is optional, and impossible with nobody else there. [CR 702.154a, 702.154c]
#[test]
fn enlisting_nobody() {
    let mut s = scene("Coalition Skyknight; Hill Giant", "").start(A, DeclareAttackers);
    s.attack(&["Coalition Skyknight"]).yes_no(A, Reason::MayPay, false);
    assert!(s.stack().is_empty() && !s.tapped("Hill Giant"));
    let mut s = scene("Coalition Skyknight", "Hill Giant").start(A, DeclareAttackers);
    s.attack(&["Coalition Skyknight"]);
    assert_eq!(s.decision().reason, Reason::Priority);
}
// Each instance is a cost of its own, with its own trigger. [CR 702.154d]
#[test]
fn enlisting_twice() {
    let define = r#"[(name: "Twice", types: [Creature], power: 1, toughness: 1,
        abilities: [Keyword(Enlist), Keyword(Enlist)])]"#;
    let s = Scenario::new().define(define).battlefield(A, "Twice; Hill Giant; Runeclaw Bear");
    let mut s = s.start(A, DeclareAttackers);
    s.attack(&["Twice"]).yes_no(A, Reason::MayPay, true).yes_no(A, Reason::MayPay, true);
    s.select(&["Hill Giant"]);
    assert!(s.tapped("Hill Giant") && s.tapped("Runeclaw Bear"));
    while s.decision().reason == Reason::TriggerOrder {
        let first = s.options()[0];
        s.choose(first);
    }
    assert_eq!(s.stack().len(), 2);
    s.resolve().resolve();
    assert_eq!(pt(&s, "Twice"), (6, 1));
}

// ---- Backup ----

// The counter, and what is printed below it for another creature, not what is above it.
// [CR 702.165a]
#[test]
fn backup() {
    let s = scene("2 Island; Hill Giant", "").hand(A, "Saiba Cryptomancer");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Saiba Cryptomancer").resolve().target(&["Hill Giant"]).resolve();
    assert_eq!(pt(&s, "Hill Giant"), (4, 4));
    assert!(has(&s, "Hill Giant", Keyword::Hexproof));
    assert!(!has(&s, "Hill Giant", Keyword::Flash) && !has(&s, "Hill Giant", Keyword::Backup));
    s.to_turn(B, Upkeep);
    assert!(!has(&s, "Hill Giant", Keyword::Hexproof));
    assert_eq!(pt(&s, "Hill Giant"), (4, 4));
}
// On itself, it is only a counter: there is no second ability to activate. [CR 702.165a]
#[test]
fn backing_itself_up() {
    let s = scene("Swamp", "").hand(A, "Scorn-Blade Berserker");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Scorn-Blade Berserker").resolve();
    if s.decision().reason == Reason::Targets {
        s.target(&["Scorn-Blade Berserker"]);
    }
    s.resolve();
    let c = s.game.chars(s.permanent("Scorn-Blade Berserker"));
    assert_eq!((c.power, c.toughness), (Some(1), Some(2)));
    assert_eq!(c.activated().count(), 1);
}
// The abilities are settled as it triggers, and what the creature gained isn't among them.
// [CR 702.165c, 702.165d]
#[test]
fn what_backup_gives() {
    let s = scene("2 Island; Wings", "Hill Giant").hand(A, "Saiba Cryptomancer; Muzzle");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Saiba Cryptomancer").resolve().target(&["Hill Giant"]);
    s.cast_at(A, "Muzzle", "Saiba Cryptomancer").resolve().resolve();
    assert!(!has(&s, "Saiba Cryptomancer", Keyword::Hexproof));
    assert!(has(&s, "Hill Giant", Keyword::Hexproof));
    assert!(!has(&s, "Hill Giant", Keyword::Flying));
}
// A copy has the abilities in the same order. [CR 702.165b]
#[test]
fn a_copy_with_backup() {
    let s = scene("Saiba Cryptomancer; Hill Giant", "").hand(A, "Twin");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Twin", "Saiba Cryptomancer").resolve().target(&["Hill Giant"]).resolve();
    assert!(has(&s, "Hill Giant", Keyword::Hexproof));
    assert!(!has(&s, "Hill Giant", Keyword::Flash));
}
