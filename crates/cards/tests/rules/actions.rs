//! Keyword actions. CR 701.

use Step::*;
use mtg_cards::scenario::*;
use mtg_engine::types::CounterKind;

const CARDS: &str = r#"[
  (name: "Scry None", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [Act(act: Scry, count: N(0))])]),
  (name: "Scry Three", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [Act(act: Scry, count: N(3))])]),
  (name: "All Look", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [Act(act: Scry, who: Players, count: N(2))])]),
  (name: "Surveil None", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [Act(act: Surveil, count: N(0))])]),
  (name: "Surveil One", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [Act(act: Surveil)])]),
  (name: "Everyone Explores", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [Act(act: Explore, what: All([Type(Creature)]))])]),
  (name: "Everyone Connives", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [Act(act: Connive, what: All([Type(Creature)]), count: N(2))])]),
  (name: "Hardly Connive", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [Act(act: Connive, what: All([Type(Creature)]), count: N(0))])]),
  (name: "Kill", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [])], effects: [Destroy(Target(0))])]),
  (name: "Copy Cat", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Act(act: Populate)])]),
  (name: "Hush", types: [Enchantment], abilities: [
    Replace(would: Move(to: Graveyard), does: [To(zone: Library)])]),
]"#;

/// A has the first list on the battlefield, the second in hand, and the third as their library.
fn scene(a: [&str; 3], b: [&str; 3]) -> Play {
    Scenario::new()
        .define(CARDS)
        .battlefield(A, a[0])
        .hand(A, a[1])
        .library(A, a[2])
        .battlefield(B, b[0])
        .hand(B, b[1])
        .library(B, b[2])
        .start(A, PrecombatMain)
}
const NOBODY: [&str; 3] = ["", "", "Forest"];

/// Top first.
fn library(s: &Play, p: PlayerId) -> Vec<String> {
    s.names(p, Zone::Library).into_iter().rev().collect()
}
fn count(s: &Play, p: PlayerId, name: &str) -> usize {
    s.names(p, Zone::Battlefield).iter().filter(|n| *n == name).count()
}
fn counters(s: &Play, on: &str) -> u32 {
    let of = &s.game.object(s.permanent(on)).unwrap().counters;
    of.get(&CounterKind::new("+1/+1")).copied().unwrap_or(0)
}

/// Make the choices that leave no choice.
fn forced(s: &mut Play) -> &mut Play {
    while let Kind::Select { from, min, .. } = &s.decision().kind
        && *min == from.len()
    {
        let all = from.clone();
        s.answer(Answer::Select(all));
    }
    s
}
fn among(s: &Play) -> Vec<String> {
    let mut v = s.candidates();
    v.sort();
    v
}

// ---- Scry ----

// Any number of them on the bottom, in any order, and the rest on top, in any order.
// [CR 701.22, 701.22a]
#[test]
fn crystal_ball() {
    let look = || {
        let mut s = scene(["Crystal Ball; Forest", "", "Memnite; Gray Ogre; Shock; Opt"], NOBODY);
        s.activate("Crystal Ball").pay().pass().pass().expects(A, Reason::ChooseObjects);
        assert_eq!(among(&s), ["Gray Ogre", "Memnite"]);
        s
    };
    let mut s = look();
    s.select(&[]).select(&["Gray Ogre", "Memnite"]);
    assert_eq!(library(&s, A), ["Gray Ogre", "Memnite", "Shock", "Opt"]);
    let mut s = look();
    forced(s.select(&["Memnite"]));
    assert_eq!(library(&s, A), ["Gray Ogre", "Shock", "Opt", "Memnite"]);
    let mut s = look();
    s.select(&["Memnite", "Gray Ogre"]);
    let l = library(&s, A);
    assert_eq!((&l[..2], l.len()), (&["Shock".to_string(), "Opt".to_string()][..], 4));
}

// Only the player who scries sees them. [CR 701.22a, 701.20e]
#[test]
fn nobody_else_sees_them() {
    let mut s = scene(["Island", "Opt", "Memnite; Shock"], NOBODY);
    s.cast(A, "Opt").pay().pass().pass();
    let known = |s: &Play, p| {
        let l = &s.game.observe(p).players[0].library;
        l.len()
    };
    assert_eq!((known(&s, A), known(&s, B)), (1, 0));
    s.select(&["Memnite"]);
    assert_eq!(s.names(A, Zone::Hand), ["Shock"]);
}

// It triggers after all of that, once for each instruction, and not for "scry 0".
// [CR 701.22b, 701.22d]
#[test]
fn flamespeaker_adept() {
    let mut s = scene(["Flamespeaker Adept", "Scry None; Scry Three", "2 Memnite"], NOBODY);
    s.cast_and_resolve(A, "Scry None");
    assert!(s.stack().is_empty());
    s.cast(A, "Scry Three").pass().pass();
    s.expects(A, Reason::ChooseObjects);
    assert!(s.stack() == ["Scry Three"], "not yet");
    s.select(&["Memnite#1", "Memnite#2"]).resolve();
    assert_eq!(s.game.chars(s.permanent("Flamespeaker Adept")).power, Some(4));
    // Even with an empty library.
    let mut s = scene(["Flamespeaker Adept", "Scry Three", ""], NOBODY);
    s.cast_and_resolve(A, "Scry Three");
    assert_eq!(s.stack(), ["Flamespeaker Adept ability"]);
}

// Everybody looks, then they decide in turn order, and then the cards move. [CR 701.22c]
#[test]
fn everybody_scries() {
    let mut s = scene(["", "All Look", "Memnite; Shock; Opt"], ["", "", "Forest; Island; Swamp"]);
    s.cast(A, "All Look").pass().pass();
    s.expects(A, Reason::ChooseObjects);
    assert_eq!(s.game.observe(B).players[1].library.len(), 2, "B has looked already");
    s.select(&["Memnite", "Shock"]);
    forced(&mut s).expects(B, Reason::ChooseObjects);
    assert_eq!(library(&s, A), ["Memnite", "Shock", "Opt"], "nothing has moved");
    forced(s.select(&["Forest"]));
    assert_eq!(
        (library(&s, A)[0].as_str(), library(&s, B)),
        ("Opt", vec!["Island".into(), "Swamp".into(), "Forest".into(),])
    );
}

// ---- Surveil ----

// [CR 701.25, 701.25a]
#[test]
fn notion_rain() {
    let mut s = scene(
        ["Island; 2 Swamp; Dimir Spybug", "Notion Rain", "Memnite; Gray Ogre; Shock; Opt"],
        NOBODY,
    );
    s.cast(A, "Notion Rain").pay().pass().pass();
    s.expects(A, Reason::ChooseObjects).select(&["Memnite"]);
    forced(&mut s);
    s.resolve();
    assert_eq!(s.names(A, Zone::Graveyard), ["Memnite", "Notion Rain"]);
    assert_eq!(s.names(A, Zone::Hand), ["Gray Ogre", "Shock"]);
    assert_eq!((s.life(A), counters(&s, "Dimir Spybug")), (18, 1));
}
// [CR 701.25c, 701.25d]
#[test]
fn when_a_player_surveils() {
    let mut s = scene(["Dimir Spybug", "Surveil None; Surveil One", ""], NOBODY);
    s.cast_and_resolve(A, "Surveil None");
    assert!(s.stack().is_empty());
    s.cast_and_resolve(A, "Surveil One");
    assert_eq!(s.stack(), ["Dimir Spybug ability"], "though there was no card");
}

// ---- Fateseal and clash ----

// [CR 701.29, 701.29a]
#[test]
fn spin_into_myth() {
    let mut s = scene(["5 Island", "Spin into Myth", ""], ["Hill Giant", "", "Memnite; Shock"]);
    s.cast_at(A, "Spin into Myth", "Hill Giant").pass().pass();
    s.answer(Answer::Select(vec![B.into()])).expects(A, Reason::ChooseObjects);
    assert_eq!(among(&s), ["Hill Giant", "Memnite"]);
    forced(s.select(&["Hill Giant"]));
    assert_eq!(library(&s, B), ["Memnite", "Shock", "Hill Giant"]);
}

// Only one opponent's library is looked at, whoever that is.
// [CR 701.29a]
#[test]
fn fateseal_among_three() {
    let mut s = Scenario::of(3)
        .battlefield(A, "5 Island")
        .battlefield(B, "Hill Giant")
        .hand(A, "Spin into Myth")
        .library(A, "9 Wastes")
        .library(B, "Memnite; 9 Forest")
        .library(C, "Shock; Craw Wurm; 9 Forest")
        .start(A, PrecombatMain);
    s.cast_at(A, "Spin into Myth", "Hill Giant").pass().pass().pass();
    s.answer(Answer::Select(vec![C.into()])).expects(A, Reason::ChooseObjects);
    assert_eq!(among(&s), ["Craw Wurm", "Shock"]);
    forced(s.select(&["Shock"]));
    assert_eq!(library(&s, B)[..2], ["Hill Giant", "Memnite"]);
    let theirs = library(&s, C);
    assert_eq!((&*theirs[0], &*theirs[theirs.len() - 1], theirs.len()), ("Craw Wurm", "Shock", 11));
}

// Both reveal, then each decides in turn. The greater mana value wins.
// [CR 701.30, 701.30a, 701.30b, 701.30c, 701.30d]
#[test]
fn lash_out() {
    let clash = |mine: &str, theirs: &str| {
        let mut s =
            scene(["2 Mountain; Sylvan Echoes", "Lash Out", mine], ["Craw Wurm", "", theirs]);
        s.cast_at(A, "Lash Out", "Craw Wurm").pass().pass();
        forced(&mut s);
        s
    };
    let mut s = clash("Gray Ogre; Forest", "Memnite; Island");
    s.expects(A, Reason::ChooseObjects);
    assert_eq!(s.game.observe(B).players[0].library.len(), 1, "it is revealed");
    s.select(&["Gray Ogre"]).expects(B, Reason::ChooseObjects).select(&[]);
    assert_eq!(library(&s, A), ["Forest", "Gray Ogre"]);
    assert_eq!(library(&s, B), ["Memnite", "Island"]);
    assert_eq!((s.damage("Craw Wurm"), s.life(B)), (3, 17));
    assert_eq!(s.stack(), ["Sylvan Echoes ability"], "after the clash");
    for (mine, theirs, life) in
        [("Forest", "Memnite", 20), ("Memnite", "Gray Ogre", 20), ("Memnite", "", 17)]
    {
        let mut s = clash(mine, theirs);
        s.select(&[]);
        if !theirs.is_empty() {
            s.select(&[]);
        }
        assert_eq!((s.life(B), s.stack().is_empty()), (life, life == 20), "{mine} and {theirs}");
    }
}

// ---- Explore ----

// [CR 701.44, 701.44a]
#[test]
fn merfolk_branchwalker() {
    let play = |top: &str| {
        let mut s = scene(["2 Forest", "Merfolk Branchwalker", &format!("{top}; Swamp")], NOBODY);
        s.cast(A, "Merfolk Branchwalker").pay().resolve().pass().pass();
        s
    };
    let s = play("Island");
    assert_eq!((s.names(A, Zone::Hand), library(&s, A).len()), (vec!["Island".into()], 1));
    assert_eq!(counters(&s, "Merfolk Branchwalker"), 0);
    for yes in [true, false] {
        let mut s = play("Memnite");
        s.yes_no(A, Reason::May, yes);
        assert_eq!(s.names(A, Zone::Graveyard).len(), usize::from(yes));
        assert_eq!(library(&s, A).len(), 2 - usize::from(yes));
        assert_eq!(counters(&s, "Merfolk Branchwalker"), 1);
    }
}

// It explores though it has left, and with no card to reveal. Its last controller does it.
// [CR 701.44b, 701.44c]
#[test]
fn exploring_after_it_left() {
    let mut s = scene(
        ["3 Forest; Wildgrowth Walker", "Jadelight Ranger", "Island"],
        ["", "Kill", "Forest"],
    );
    s.cast(A, "Jadelight Ranger").pay().resolve();
    s.cast_at(B, "Kill", "Jadelight Ranger").resolve();
    s.resolve();
    assert_eq!(s.names(A, Zone::Hand), ["Island"]);
    s.trigger("Wildgrowth Walker");
    assert_eq!(s.stack(), ["Wildgrowth Walker ability"; 2], "the second time without a card");
    s.resolve().resolve();
    assert_eq!((counters(&s, "Wildgrowth Walker"), s.life(A)), (2, 26));
}

// One after the other. The active player begins and chooses which of theirs is next.
// [CR 701.44d]
#[test]
fn several_explore() {
    let mut s = scene(
        ["Hill Giant; Gray Ogre", "Everyone Explores", "Island; Swamp"],
        ["Craw Wurm", "", "Memnite; Forest"],
    );
    s.cast(A, "Everyone Explores").pass().pass().expects(A, Reason::ChooseObjects);
    assert_eq!(among(&s), ["Gray Ogre", "Hill Giant"]);
    forced(s.select(&["Gray Ogre"]));
    assert_eq!(s.names(A, Zone::Hand), ["Island", "Swamp"]);
    s.yes_no(B, Reason::May, true);
    let who = s.batches().flatten().filter_map(|e| match e {
        Event::Did { what, .. } => Some(s.name(what[0])),
        _ => None,
    });
    assert_eq!(who.collect::<Vec<_>>(), ["Gray Ogre", "Hill Giant", "Craw Wurm"]);
    assert_eq!(counters(&s, "Craw Wurm"), 1);
}

// ---- Connive ----

// [CR 701.50, 701.50a, 701.50f]
#[test]
fn hypnotic_grifter() {
    for (gone, n) in [("Island", 0), ("Memnite", 1)] {
        let mut s = scene(
            ["3 Island; Hypnotic Grifter; Iron Monger, Sadistic Tycoon", "Memnite", "Island"],
            NOBODY,
        );
        s.activate("Hypnotic Grifter").pay().pass().pass();
        s.expects(A, Reason::Discard).select(&[gone]);
        assert_eq!(counters(&s, "Hypnotic Grifter"), n);
        s.resolve();
        assert_eq!(counters(&s, "Iron Monger, Sadistic Tycoon"), 1);
    }
}
// If it has left, its last controller still draws and discards, and it did connive.
// [CR 701.50b]
#[test]
fn conniving_after_it_left() {
    let mut s = scene(
        ["3 Island; Hypnotic Grifter; Iron Monger, Sadistic Tycoon", "", "Memnite"],
        ["", "Kill", "Forest"],
    );
    s.activate("Hypnotic Grifter").pay();
    s.cast_at(B, "Kill", "Hypnotic Grifter").resolve();
    s.resolve();
    assert_eq!(s.names(A, Zone::Graveyard), ["Hypnotic Grifter", "Memnite"]);
    assert_eq!(s.stack(), ["Iron Monger, Sadistic Tycoon ability"]);
}
// A number of cards, a counter for each nonland card, one creature after the other. Nothing
// happens for 0. [CR 701.50c, 701.50d, 701.50e]
#[test]
fn several_connive() {
    let mut s = scene(
        [
            "Hill Giant; Gray Ogre",
            "Everyone Connives; Hardly Connive",
            "Memnite; Shock; Island; Opt",
        ],
        ["Craw Wurm", "", "2 Forest"],
    );
    s.cast_and_resolve(A, "Hardly Connive");
    assert!(!s.batches().flatten().any(|e| matches!(e, Event::Did { .. })));
    s.cast(A, "Everyone Connives").pass().pass();
    s.expects(A, Reason::ChooseObjects).select(&["Hill Giant"]);
    forced(&mut s);
    // Two cards drawn and both discarded, and then two more.
    assert_eq!((counters(&s, "Hill Giant"), counters(&s, "Gray Ogre")), (2, 1));
    assert_eq!((counters(&s, "Craw Wurm"), s.names(B, Zone::Graveyard).len()), (0, 2));
}
// What is discarded into a library unseen has no qualities, so it isn't a nonland card.
// [CR 701.9c]
#[test]
fn discarded_and_not_seen() {
    let mut s = scene(["3 Island; Hypnotic Grifter; Hush", "", "Memnite; Forest"], NOBODY);
    s.activate("Hypnotic Grifter").pay().resolve();
    assert_eq!((counters(&s, "Hypnotic Grifter"), library(&s, A).len()), (0, 2));
}

// Nor can it pay a cost that asks for a creature card: all of it is undone. It can pay one
// that asks for any card. [CR 701.9c, 734.1]
#[test]
fn discarding_unseen_to_pay() {
    let start = |hush| {
        let mut s = Scenario::new()
            .define(CARDS)
            .define(
                r#"[(name: "Outlet", types: [Artifact], abilities: [
                  Activated(cost: [Discard(what: [Type(Creature)])], body: (effects: [
                    GainLife(who: You, amount: N(1))])),
                  Activated(cost: [Discard(what: [])], body: (effects: [
                    GainLife(who: You, amount: N(3))]))])]"#,
            )
            .battlefield(A, hush)
            .hand(A, "Memnite; Shock")
            .library(A, "Forest")
            .battlefield(A, "Outlet")
            .start(A, PrecombatMain);
        let before = s.names(A, Zone::Hand);
        s.activate_nth("Outlet", 0);
        assert_eq!(s.names(A, Zone::Hand) == before, !hush.is_empty());
        s
    };
    let mut s = start("");
    s.resolve();
    assert_eq!(s.life(A), 21);
    let mut s = start("Hush");
    s.priority(A);
    assert_eq!((s.stack().len(), library(&s, A).len()), (0, 1));
    s.activate_nth("Outlet", 1).select(&["Memnite"]).resolve();
    assert_eq!((s.life(A), library(&s, A).len()), (23, 2));
}

// ---- Endure ----

// [CR 701.63, 701.63a]
#[test]
fn dusyut_earthcarver() {
    for yes in [true, false] {
        let mut s = scene(["6 Forest", "Dusyut Earthcarver", ""], NOBODY);
        s.cast(A, "Dusyut Earthcarver").pay().resolve().pass().pass();
        s.yes_no(A, Reason::May, yes);
        assert_eq!(counters(&s, "Dusyut Earthcarver"), if yes { 3 } else { 0 });
        assert_eq!(count(&s, A, "Spirit Token"), usize::from(!yes));
    }
    // It can't get counters any more.
    let mut s = scene(["6 Forest", "Dusyut Earthcarver", ""], ["", "Kill", "Forest"]);
    s.cast(A, "Dusyut Earthcarver").pay().resolve();
    s.cast_at(B, "Kill", "Dusyut Earthcarver").resolve();
    s.resolve();
    let c = s.game.chars(s.permanent("Spirit Token"));
    assert_eq!((c.power, c.toughness), (Some(3), Some(3)));
}
// [CR 701.63b]
#[test]
fn enduring_nothing() {
    let mut s = scene(["Krumar Initiate; Swamp", "", ""], NOBODY);
    s.activate("Krumar Initiate").x(0).pay().resolve();
    assert_eq!((count(&s, A, "Spirit Token"), counters(&s, "Krumar Initiate")), (0, 0));
}

// ---- Counters ----

// [CR 701.46, 701.46a]
#[test]
fn aeromunculus() {
    let mut s = scene(["Aeromunculus; 8 Forest; 2 Island", "", ""], NOBODY);
    s.activate("Aeromunculus").pay().activate("Aeromunculus").pay().resolve();
    assert_eq!(counters(&s, "Aeromunculus"), 1);
    s.resolve();
    assert_eq!(counters(&s, "Aeromunculus"), 1, "it has one already");
}

// Among those with the least toughness, on resolution. It doesn't target.
// [CR 701.39, 701.39a]
#[test]
fn bolster() {
    let mut s = scene(["Memnite; Wind Drake; Craw Wurm; 3 Forest", "Cached Defenses", ""], NOBODY);
    s.cast(A, "Cached Defenses").pay().pass().pass();
    forced(&mut s);
    assert_eq!(counters(&s, "Memnite"), 3);
    // It is chosen on resolution.
    let mut s = scene(
        ["Memnite; Wind Drake; Craw Wurm; 3 Forest", "Cached Defenses", ""],
        ["", "Kill", "Forest"],
    );
    s.cast(A, "Cached Defenses").pay().cast_at(B, "Kill", "Memnite").resolve().pass().pass();
    forced(&mut s);
    assert_eq!(counters(&s, "Wind Drake"), 3);
}
#[test]
fn bolster_with_a_choice() {
    let mut s = scene(["2 Hill Giant; 3 Forest", "Cached Defenses", ""], ["Memnite", "", "Forest"]);
    s.cast(A, "Cached Defenses").pay().pass().pass().expects(A, Reason::ChooseObjects);
    s.select(&["Hill Giant#2"]);
    assert_eq!((counters(&s, "Hill Giant#1"), counters(&s, "Hill Giant#2")), (0, 3));
}

// Any number of permanents and players, one of each kind they have. [CR 701.34, 701.34a]
#[test]
fn proliferate() {
    let mut s = Scenario::new()
        .battlefield(A, "3 Island; Hill Giant (2 +1/+1); Gray Ogre")
        .hand(A, "Steady Progress")
        .library(A, "Forest")
        .battlefield(B, "Craw Wurm (1 -1/-1, 2 charge)")
        .counters(B, 3, "poison")
        .start(A, PrecombatMain);
    s.cast(A, "Steady Progress").pay().pass().pass().expects(A, Reason::ChooseObjects);
    assert_eq!(among(&s), ["B", "Craw Wurm", "Hill Giant"]);
    s.select(&["B", "Craw Wurm"]);
    let of = |s: &Play, k: &str| {
        let c = &s.game.object(s.permanent("Craw Wurm")).unwrap().counters;
        c.get(&CounterKind::new(k)).copied()
    };
    assert_eq!((of(&s, "-1/-1"), of(&s, "charge")), (Some(2), Some(3)));
    assert_eq!(counters(&s, "Hill Giant"), 2);
    let poison = s.game.player(B).counters.get(&CounterKind::new("poison")).copied();
    assert_eq!(poison, Some(4));
}

// ---- Tokens ----

// [CR 701.36, 701.36a, 701.36b]
#[test]
fn populate() {
    let mut s = scene(["2 Plains; Hill Giant", "Raise the Alarm; 2 Copy Cat", ""], NOBODY);
    s.cast_and_resolve(A, "Copy Cat");
    assert_eq!(count(&s, A, "Hill Giant"), 1, "not a token");
    s.cast_and_resolve(A, "Raise the Alarm").cast(A, "Copy Cat").pass().pass();
    s.expects(A, Reason::ChooseObjects).select(&["Soldier Token#1"]);
    assert_eq!(count(&s, A, "Soldier Token"), 3);
}
#[test]
fn wayfaring_temple() {
    let mut s = scene(["Wayfaring Temple; Plains; Plains", "Raise the Alarm", ""], NOBODY);
    s.cast_and_resolve(A, "Raise the Alarm").to(DeclareAttackers).attack(&["Wayfaring Temple"]);
    s.to(CombatDamage).pass().pass();
    s.expects(A, Reason::ChooseObjects).select(&["Soldier Token#1"]);
    assert_eq!((s.life(B), count(&s, A, "Soldier Token")), (17, 3));
}
// [CR 701.16, 701.16a]
#[test]
fn thraben_inspector() {
    let mut s = scene(["Plains", "Thraben Inspector", ""], NOBODY);
    s.cast_and_resolve(A, "Thraben Inspector").resolve();
    assert_eq!(count(&s, A, "Clue Token"), 1);
}
// [CR 701.70, 701.70a]
#[test]
fn patient_instructor() {
    for (gone, n) in [("Island", 0), ("Memnite", 1)] {
        let mut s = scene(["3 Plains", "Patient Instructor; Memnite", "Island"], NOBODY);
        s.cast_and_resolve(A, "Patient Instructor").pass().pass();
        s.expects(A, Reason::Discard).select(&[gone]);
        assert_eq!(count(&s, A, "Human Soldier Token"), n);
    }
}

// ---- Manifest dread ----

// [CR 701.62, 701.62a, 701.62b]
#[test]
fn manifest_dread() {
    let mut s =
        scene(["2 Forest; Paranormal Analyst", "Manifest Dread", "Hill Giant; Shock; Opt"], NOBODY);
    s.cast(A, "Manifest Dread").pay().pass().pass().expects(A, Reason::ChooseObjects);
    assert_eq!(among(&s), ["Hill Giant", "Shock"]);
    s.select(&["Hill Giant"]);
    assert_eq!(s.names(A, Zone::Graveyard), ["Shock", "Manifest Dread"]);
    assert!(s.game.observe(A).battlefield.iter().any(|o| o.face_down));
    s.pass().pass();
    forced(&mut s);
    assert_eq!(s.names(A, Zone::Hand), ["Shock"]);
    // It triggers even if there is nothing to look at.
    let mut s = scene(["2 Forest; Paranormal Analyst", "Manifest Dread", ""], NOBODY);
    s.cast_and_resolve(A, "Manifest Dread");
    assert_eq!(s.stack(), ["Paranormal Analyst ability"]);
}

// ---- Replacing keyword actions ----

// [CR 701.25b, 616.1]
#[test]
fn enhanced_surveillance() {
    let look = |yes| {
        let mut s = scene(
            ["Enhanced Surveillance", "Surveil None; Surveil One", "Memnite; Shock; Opt; Forest"],
            NOBODY,
        );
        s.cast_and_resolve(A, "Surveil None");
        s.cast(A, "Surveil One").pass().pass().yes_no(A, Reason::May, yes);
        s
    };
    let mut s = look(true);
    s.expects(A, Reason::ChooseObjects);
    assert_eq!(among(&s), ["Memnite", "Opt", "Shock"]);
    s.select(&["Memnite", "Shock"]);
    forced(&mut s);
    assert_eq!((library(&s, A).len(), s.names(A, Zone::Graveyard).len()), (2, 4));
    assert_eq!(among(look(false).expects(A, Reason::ChooseObjects)), ["Memnite"]);
}
#[test]
fn the_other_ability_of_enhanced_surveillance() {
    let mut s = Scenario::new()
        .battlefield(A, "Enhanced Surveillance")
        .graveyard(A, "Memnite; Shock")
        .library(A, "Forest")
        .start(A, PrecombatMain);
    s.activate("Enhanced Surveillance").resolve();
    assert_eq!((library(&s, A).len(), s.names(A, Zone::Exile).len()), (3, 1));
}
// "If you would scry a number of cards": scry 0 isn't one. [CR 701.22b, 614.1a]
#[test]
fn kenessos() {
    let mut s = scene(
        ["Kenessos, Priest of Thassa; Island", "Scry None; Opt", "Memnite; Shock; Swamp"],
        NOBODY,
    );
    s.cast_and_resolve(A, "Scry None").cast(A, "Opt").pay();
    s.pass().pass().expects(A, Reason::ChooseObjects);
    assert_eq!(among(&s), ["Memnite", "Shock"]);
}
#[test]
fn the_other_ability_of_kenessos() {
    let play = |top: &str| {
        let list = format!("{top}; Swamp");
        let mut s = scene(["Kenessos, Priest of Thassa; 4 Forest", "", &list], NOBODY);
        s.activate("Kenessos, Priest of Thassa").pay().pass().pass();
        s
    };
    let mut s = play("Memnite");
    s.yes_no(A, Reason::May, true);
    assert_eq!(library(&s, A), ["Swamp", "Memnite"]);
}
// It explores twice, and this doesn't apply to those again. [CR 614.5, 701.44d]
#[test]
fn topography_tracker() {
    let mut s = scene(
        ["3 Forest; Wildgrowth Walker", "Topography Tracker; Everyone Explores", "3 Island; Swamp"],
        NOBODY,
    );
    s.cast_and_resolve(A, "Topography Tracker").resolve();
    assert_eq!(count(&s, A, "Map Token"), 1);
    s.cast(A, "Everyone Explores").pass().pass();
    while !s.stack().is_empty() || s.decision().reason != Reason::Priority {
        match s.decision().reason {
            Reason::TriggerOrder => s.trigger("Wildgrowth Walker"),
            Reason::Priority => s.pass(),
            _ => forced(&mut s),
        };
    }
    let explored = s.batches().flatten().filter(|e| matches!(e, Event::Did { .. })).count();
    assert_eq!((explored, s.names(A, Zone::Hand).len()), (4, 4));
}

// ---- Tokens that do these ----

// [CR 111.10s, 701.44a]
#[test]
fn a_map() {
    let mut s = scene(
        ["4 Forest; Hill Giant", "Topography Tracker", "Island; Swamp"],
        ["Craw Wurm", "", "Forest"],
    );
    s.cast_and_resolve(A, "Topography Tracker").resolve();
    s.activate("Map Token");
    assert_eq!(among(&s), ["Hill Giant", "Topography Tracker"]);
    s.target(&["Hill Giant"]).pay().resolve();
    assert_eq!((s.names(A, Zone::Hand).len(), count(&s, A, "Map Token")), (2, 0));
}
// [CR 111.10e, 500.4, 707.2]
#[test]
fn niko_light_of_hope() {
    let mut s = scene(
        ["Plains; Island; 4 Mountain; Hill Giant", "Niko, Light of Hope", "Memnite; Shock; 3 Opt"],
        NOBODY,
    );
    s.cast_and_resolve(A, "Niko, Light of Hope").resolve();
    assert_eq!(count(&s, A, "Shard Token"), 2);
    s.to_turn(A, PrecombatMain);
    s.activate("Shard Token#1").pay().pass().pass().expects(A, Reason::ChooseObjects);
    forced(s.select(&[]));
    assert_eq!(count(&s, A, "Shard Token"), 1);
    s.activate("Niko, Light of Hope").target(&["Hill Giant"]).pay().resolve();
    assert_eq!((count(&s, A, "Hill Giant"), count(&s, A, "Shard Token")), (1, 0));
    // The effect ends as the step begins, before the ability resolves.
    s.to(End);
    assert_eq!((count(&s, A, "Hill Giant"), count(&s, A, "Shard Token")), (0, 1));
    s.resolve();
    assert_eq!((count(&s, A, "Hill Giant"), count(&s, A, "Shard Token")), (1, 1));
}
// [CR 111.10n]
#[test]
fn unassuming_sage() {
    let mut s = scene(["4 Plains", "Unassuming Sage", "3 Memnite"], NOBODY);
    s.cast(A, "Unassuming Sage").pay().resolve().pass().pass();
    s.yes_no(A, Reason::MayPay, true).pay();
    assert_eq!(s.game.chars(s.permanent("Unassuming Sage")).power, Some(3));
    s.to_turn(A, DeclareAttackers).attack(&["Unassuming Sage"]);
    assert_eq!(s.stack(), ["Unassuming Sage ability"]);
    s.pass().pass().expects(A, Reason::ChooseObjects);
}
