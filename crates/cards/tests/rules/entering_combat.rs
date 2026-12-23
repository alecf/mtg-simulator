//! More phases, timing around combat, entering and leaving it by effects, and what
//! triggers on attacking and blocking. CR 500.8-500.10, 506.3-506.8, 508.2-508.8, 509.2-509.4.

use Step::*;
use mtg_cards::scenario::*;

const CHANDRA: &str = "Chandra Nalaar (6 loyalty)";

/// A game at A's beginning of combat, with an extra card.
fn with(card: &str, mine: &str, theirs: &str) -> Scenario {
    Scenario::new()
        .define(&format!("[{card}]"))
        .battlefield(A, mine)
        .battlefield(B, theirs)
        .library(A, "9 Island")
        .library(B, "9 Island")
}
/// An enchantment with one triggered ability that does this.
fn watcher(when: &str, effect: &str) -> String {
    format!(
        r#"(name: "Watcher", types: [Enchantment], abilities: [
            Triggered(when: {when}, body: (effects: [{effect}])),
        ]),"#
    )
}
fn after(s: &Play, step: Step) -> Vec<Step> {
    let all = s.steps();
    let i = all.iter().position(|s| *s == step).unwrap();
    all[i + 1..].to_vec()
}

// ---- Additional phases and steps ----

// [CR 500.8, 505.1a, 506.1, 508.8]
#[test]
fn another_combat_and_main_phase() {
    let mut s = Scenario::new()
        .hand(A, "Relentless Assault")
        .battlefield(A, "4 Mountain; Hill Giant; Memnite")
        .library(A, "9 Island")
        .library(B, "9 Island")
        .start(A, BeginCombat);
    s.attack(&["Hill Giant"]).to(PostcombatMain);
    s.cast_and_resolve(A, "Relentless Assault");
    assert!(!s.tapped("Hill Giant") && s.tapped("Mountain"));
    // Both can attack. Without attackers, only this phase's steps would be skipped.
    s.attack(&["Hill Giant", "Memnite"]).to(PostcombatMain).to(End);
    assert_eq!(s.life(B), 20 - 3 - 4);
    let second = [
        BeginCombat,
        DeclareAttackers,
        DeclareBlockers,
        CombatDamage,
        EndCombat,
        PostcombatMain,
        End,
    ];
    assert_eq!(after(&s, PostcombatMain), second);
}

// Cast in the first main phase, both phases come before the usual combat, which is
// skipped in part when nobody attacks. [CR 500.8, 508.8]
#[test]
fn the_added_phases_come_first() {
    let mut s = Scenario::new()
        .hand(A, "Relentless Assault")
        .battlefield(A, "4 Mountain; Memnite")
        .start(A, PrecombatMain);
    s.cast_and_resolve(A, "Relentless Assault");
    s.attack(&[]).to(PostcombatMain).to(BeginCombat).attack(&["Memnite"]).to(End);
    assert_eq!(s.life(B), 19);
    let expected = [
        BeginCombat,
        DeclareAttackers,
        EndCombat,
        PostcombatMain,
        BeginCombat,
        DeclareAttackers,
        DeclareBlockers,
        CombatDamage,
        EndCombat,
        PostcombatMain,
        End,
    ];
    assert_eq!(after(&s, PrecombatMain), expected);
}

// In the order in which they were created, the last one first. [CR 500.8]
#[test]
fn the_most_recent_phase_comes_first() {
    let mut s = with(
        r#"(name: "Bell", types: [Artifact], abilities: [
            Activated(cost: [Mana("{0}")], body: (effects: [Extra(what: [Step(Upkeep)])])),
            Activated(cost: [Mana("{0}")], body: (effects: [Extra(what: [Step(End)])])),
            Activated(cost: [Mana("{0}")], body: (effects: [
                Extra(what: [Step(Draw)], after: ThisStep),
            ])),
        ])"#,
        "Bell",
        "",
    )
    .start(A, PostcombatMain);
    s.activate_nth("Bell", 0).resolve();
    s.activate_nth("Bell", 1).resolve();
    s.activate_nth("Bell", 2).resolve();
    s.to_turn(B, Upkeep);
    assert_eq!(after(&s, PostcombatMain)[..5], [Draw, End, Upkeep, End, Cleanup]);
}

// It attacks for the first time only once. The creatures are untapped before the damage.
// [CR 500.8, 508.3a]
#[test]
fn aurelia() {
    let mut s =
        Scenario::new().battlefield(A, "Aurelia, the Warleader; Hill Giant").start(A, BeginCombat);
    let both = ["Aurelia, the Warleader", "Hill Giant"];
    s.attack(&both).resolve();
    assert!(!s.tapped("Hill Giant"));
    s.to(EndCombat);
    assert_eq!(s.life(B), 14);
    s.attack(&both).expects(A, Reason::Priority);
    assert!(s.stack().is_empty());
    s.to(End);
    assert_eq!(s.life(B), 8);
    assert_eq!(s.steps().iter().filter(|s| **s == BeginCombat).count(), 2);
}

// Only the first upkeep of a turn makes another one, and only their own. [CR 500.9]
#[test]
fn an_additional_upkeep_step() {
    let mut s = Scenario::new()
        .battlefield(A, "Paradox Haze (on A)")
        .library(A, "9 Island")
        .library(B, "9 Island")
        .start(B, End);
    s.to_turn(A, Upkeep).resolve().to(PrecombatMain);
    let mine = after(&s, Untap);
    assert_eq!(mine, [Upkeep, Upkeep, Draw, PrecombatMain]);
    s.to_turn(B, PrecombatMain);
    assert_eq!(s.steps().iter().filter(|s| **s == Upkeep).count(), 3);
}

// The example: as many beginning phases, with nothing but an upkeep step.
// [CR 500.10, 500.10#1, 500.11]
#[test]
fn obeka() {
    let mut s = Scenario::new()
        .battlefield(A, "Obeka, Splitter of Seconds")
        .library(A, "9 Island")
        .start(A, BeginCombat);
    s.attack(&["Obeka, Splitter of Seconds"]).to(CombatDamage).resolve().to(PostcombatMain);
    assert_eq!(after(&s, CombatDamage), [EndCombat, Upkeep, Upkeep, PostcombatMain]);
    assert!(s.names(A, Zone::Hand).is_empty() && s.tapped("Obeka, Splitter of Seconds"));
}

// "You get" does nothing in the turn of someone else. [CR 500.10a]
#[test]
fn additional_phases_in_an_opponents_turn() {
    for (who, extra) in [("Some(You)", false), ("None", true), ("Some(Opponents)", true)] {
        let bell = format!(
            r#"(name: "Bell", types: [Artifact], abilities: [
                Activated(cost: [Mana("{{0}}")], body: (effects: [
                    Extra(what: [Combat], who: {who}),
                    Extra(what: [Step(Upkeep)], after: ThisStep, who: {who}),
                ])),
            ])"#
        );
        let mut s = with(&bell, "Bell", "").start(B, PostcombatMain);
        s.priority(A).activate("Bell").resolve().to(End);
        let found = after(&s, PostcombatMain);
        assert_eq!(
            (found.contains(&BeginCombat), found.contains(&Upkeep)),
            (extra, extra),
            "{who}"
        );
    }
}

// ---- Timing ----

/// In which steps a spell can be cast if it has this condition, in a turn with two combat
/// phases, where the creature attacks in these.
fn times(condition: &str, first: bool, second: bool) -> Vec<Step> {
    let card = format!(
        r#"(name: "Timely", mana_cost: "{{0}}", types: [Instant], abilities: [
            CastOnlyIf({condition}), Spell(effects: [Draw(who: You)])]),
        (name: "Bell", types: [Artifact], abilities: [
            Activated(cost: [Mana("{{0}}")], body: (effects: [
                Extra(what: [Combat]), Untap(All([Type(Creature)]))])),
        ])"#
    );
    let mut s = with(&card, "Memnite; Bell", "").hand(A, "Timely").start(A, PrecombatMain);
    let (mut out, mut combats, mut rung) = (vec![], 0, false);
    loop {
        let step = s.game.turn().step;
        match s.decision().reason {
            Reason::Attackers => {
                combats += 1;
                let attack = if combats == 1 { first } else { second };
                s.attack(if attack { &["Memnite"] } else { &[] });
                continue;
            }
            Reason::Blockers => {
                s.block(&[]);
                continue;
            }
            _ => {}
        }
        if s.decision().player == A && s.offers("Timely") && !(step == EndCombat && !rung) {
            out.push(step);
        }
        if step == Cleanup || step == End && s.decision().player == B {
            return out;
        }
        if step == EndCombat && s.decision().player == A && !rung {
            rung = true;
            s.activate("Bell").resolve();
            continue;
        }
        s.pass();
    }
}

// Only during combat: in each combat phase. [CR 506.8, 506.8b, 506.8c, 506.8f]
#[test]
fn during_combat_around_blockers() {
    let after = "Combat(during: true, after: Some(DeclareBlockers))";
    let one = [DeclareBlockers, CombatDamage, EndCombat];
    assert_eq!(times(after, true, true), [one, one].concat());
    // Without that step there is no time after it, not even at the end of combat.
    assert_eq!(times(after, false, true), one);
    assert_eq!(times(after, false, false), []);
    let before = "Combat(during: true, before: Some(DeclareBlockers))";
    let one = [BeginCombat, DeclareAttackers];
    assert_eq!(times(before, true, true), [one, one].concat());
    // [CR 506.8e]
    assert_eq!(times(before, false, false), [one, one].concat());
}

// Without "during combat", it is about the first combat phase.
// [CR 506.8a, 506.8b, 506.8d, 506.8e]
#[test]
fn before_or_after_a_point_of_the_first_combat() {
    let before = |step| times(&format!("Combat(before: Some({step}))"), true, true);
    assert_eq!(before("DeclareAttackers"), [PrecombatMain, BeginCombat]);
    assert_eq!(before("DeclareBlockers"), [PrecombatMain, BeginCombat, DeclareAttackers]);
    assert_eq!(before("BeginCombat"), [PrecombatMain]);
    let damage = "Combat(before: Some(CombatDamage))";
    let main = [PrecombatMain, BeginCombat, DeclareAttackers];
    assert_eq!(times(damage, true, true), [&main[..], &[DeclareBlockers]].concat());
    assert_eq!(times(damage, false, true), main);
    let after = times("Combat(after: Some(PostcombatMain))", true, false);
    assert_eq!(after, [BeginCombat, DeclareAttackers, EndCombat, PostcombatMain, End]);
    let after = times("Combat(after: Some(DeclareAttackers))", false, false);
    let rest = [DeclareAttackers, EndCombat, BeginCombat, DeclareAttackers, EndCombat];
    assert_eq!(after, [&rest[..], &[PostcombatMain, End]].concat());
}

// ---- Entering attacking or blocking ----

// It enters attacking, but never attacked: nothing triggers, and only one creature
// "attacked". [CR 508.4, 508.3a, 508.4c, 508.6]
#[test]
fn a_token_that_is_attacking() {
    let w = watcher("Attacks(what: [Type(Creature)])", "GainLife(who: You, amount: N(1))");
    let mut s = with(&w, "Skyknight Vanguard; Watcher; Silent Arbiter", "")
        .hand(A, "Search Party Captain")
        .start(A, BeginCombat);
    s.attack(&["Skyknight Vanguard"]).trigger("Skyknight Vanguard").resolve().resolve();
    assert!(s.stack().is_empty());
    assert_eq!((s.game.turn().attackers.len(), s.life(A)), (2, 21));
    assert!(s.tapped("Soldier Token"));
    s.to(EndCombat);
    assert_eq!(s.life(B), 18);
}

// Its controller chooses what it attacks, whatever the other one attacks.
// [CR 508.4, 508.4d, 506.3d]
#[test]
fn choosing_what_it_attacks() {
    let mut s = Scenario::new()
        .hand(A, "Preeminent Captain; Memnite")
        .battlefield(A, "Preeminent Captain")
        .battlefield(B, CHANDRA)
        .start(A, BeginCombat);
    s.attack(&["Preeminent Captain"]).pass().pass().expects(A, Reason::ChooseObjects);
    assert_eq!(s.candidates(), ["Preeminent Captain"]);
    s.select(&["Preeminent Captain"]).expects(A, Reason::AttackWhat);
    s.select(&["Chandra Nalaar"]).expects(A, Reason::Priority);
    s.to(DeclareBlockers).block(&[]).to(EndCombat);
    assert_eq!(s.life(B), 18);
    let chandra = s.permanent("Chandra Nalaar");
    assert_eq!(s.game.chars(chandra).loyalty, Some(4));
}

/// "Gate" does this, as often as one likes.
fn gate(targets: &str, effect: &str) -> String {
    format!(
        r#"(name: "Gate", types: [Artifact], abilities: [
            Activated(cost: [Mana("{{0}}")], body: (targets: [{targets}], effects: [{effect}])),
        ])"#
    )
}
const FROM_HAND: &str = "All([In(Hand), OwnedBy(You)])";

// After blockers have been declared, it is unblocked. In the turn of an opponent or
// outside of combat it just enters, and so does what isn't a creature.
// [CR 506.3a, 506.3b, 506.3d, 508.4d]
#[test]
fn when_it_can_enter_attacking() {
    let g =
        gate("", &format!("Move(what: {FROM_HAND}, to: Battlefield, combat: Some(Attacking()))"));
    let attackers = |s: &Play| s.game.turn().attackers.clone();
    let start = |hand: &str, active| {
        with(&g, "Gate; Memnite", "Goblin Piker").hand(A, hand).start(active, PrecombatMain)
    };
    for step in [DeclareBlockers, CombatDamage, EndCombat] {
        let mut s = start("Hill Giant", A);
        s.attack(&["Memnite"]).block(&[]);
        if step != DeclareBlockers {
            s.to(step);
        }
        s.activate("Gate").resolve();
        let new = attackers(&s).pop().unwrap();
        assert_eq!((new.blocked, attackers(&s).len()), (Some(false), 2), "{step:?}");
        s.to(PostcombatMain);
        assert_eq!(s.life(B), if step == DeclareBlockers { 16 } else { 19 });
    }
    // Before that it can still be blocked, and has the later steps take place.
    for step in [BeginCombat, DeclareAttackers] {
        let mut s = start("Hill Giant", A);
        s.to(BeginCombat);
        if step == DeclareAttackers {
            s.attack(&[]);
        }
        s.activate("Gate").resolve();
        assert_eq!(attackers(&s)[0].blocked, None);
        if step == BeginCombat {
            s.attack(&[]);
        }
        s.block(&[("Goblin Piker", "Hill Giant")]).to(PostcombatMain);
        assert_eq!((s.life(B), s.names(B, Zone::Graveyard).len()), (20, 1));
    }
    let mut s = start("Millstone", A);
    s.to(BeginCombat).activate("Gate").resolve();
    assert_eq!((attackers(&s), s.names(A, Zone::Hand).len()), (vec![], 0));
    let mut s = start("Hill Giant", A);
    s.activate("Gate").resolve();
    assert_eq!((attackers(&s), s.names(A, Zone::Hand).len()), (vec![], 0));
    let mut s = start("Hill Giant", B);
    s.to(BeginCombat).priority(A).activate("Gate").resolve();
    assert_eq!((attackers(&s), s.names(A, Zone::Hand).len()), (vec![], 0));
}

// "Attacking that planeswalker", which isn't there any more. One's own, or something
// else, can't be attacked either. [CR 506.3c, 508.4a, 508.4b]
#[test]
fn attacking_something_that_cant_be() {
    let run = |permanent: &str, first: &str| {
        let card = gate(
            "(what: [Not(Type(Creature))])",
            &format!(
                "{first} Move(what: {FROM_HAND}, to: Battlefield,
                             combat: Some(Attacking(whom: Some(Target(0)))))"
            ),
        );
        let mine = "Gate; Memnite; Chandra Nalaar (6 loyalty)";
        let mut s = with(&card, mine, &format!("{CHANDRA}; Forest"))
            .hand(A, "Hill Giant")
            .start(A, BeginCombat);
        s.attack(&["Memnite"]).activate("Gate").target(&[permanent]).resolve();
        assert!(s.names(A, Zone::Hand).is_empty());
        s.game.turn().attackers.len() == 2
    };
    assert!(run("B's Chandra Nalaar", ""));
    assert!(!run("B's Chandra Nalaar", "Destroy(Target(0)),"));
    assert!(!run("A's Chandra Nalaar", ""));
    assert!(!run("Forest", ""));
}

// An effect that says that a creature is attacking, or has it block another one.
// [CR 508.4, 508.4b, 509.1g, 509.3a, 509.3b]
#[test]
fn joining_combat() {
    let g = gate("(what: [Type(Creature)])", "Join(what: Target(0), combat: Attacking())");
    let mut s = with(&g, "Gate; Memnite; Hill Giant (sick)", "Goblin Piker").start(A, BeginCombat);
    s.attack(&["Memnite"]);
    for (who, now) in [("Hill Giant", 2), ("Hill Giant", 2), ("Goblin Piker", 2)] {
        s.activate("Gate").target(&[who]).resolve();
        assert_eq!(s.game.turn().attackers.len(), now, "{who}");
    }
    assert!(!s.tapped("Hill Giant"));
    s.to(EndCombat);
    assert_eq!(s.life(B), 16);

    let w = watcher("Blocks(what: [Type(Creature)])", "GainLife(who: You, amount: N(1))");
    let g = gate(
        "(what: [Type(Creature), ControlledBy(Opponents)])",
        "Join(what: Target(0), combat: Blocking())",
    );
    let mine = "Gate; Watcher; Memnite; Hill Giant";
    let mut s = with(&format!("{w} {g}"), mine, "Craw Wurm").start(A, BeginCombat);
    s.attack(&["Memnite", "Hill Giant"]).block(&[("Craw Wurm", "Memnite")]).resolve();
    assert_eq!(s.life(A), 21);
    s.activate("Gate").target(&["Craw Wurm"]).pass().pass().expects(B, Reason::BlockWhat);
    // It was blocking already, so it doesn't trigger again.
    s.select(&["Hill Giant"]).expects(A, Reason::Priority);
    assert!(s.stack().is_empty());
    assert!(s.game.turn().attackers.iter().all(|a| a.blockers.len() == 1));
}

// ---- Entering blocking ----

// [CR 509.4, 509.4b, 509.3c, 509.3d]
#[test]
fn flash_foliage() {
    let start = |mine: &str, block: &[(&str, &str)]| {
        let mut s = Scenario::new()
            .hand(B, "Flash Foliage")
            .library(B, "Island")
            .battlefield(A, mine)
            .battlefield(B, "3 Forest; Memnite")
            .start(A, BeginCombat);
        assert!(!s.priority(B).offers("Flash Foliage"));
        let name = mine.split(';').next().unwrap().to_string();
        s.attack(&[&name]).priority(B);
        assert!(!s.offers("Flash Foliage"), "not before blockers are declared");
        s.block(block);
        (s, name)
    };
    // An unblocked creature becomes blocked, also one with flying.
    let (mut s, name) = start("Wind Drake", &[]);
    s.cast_at(B, "Flash Foliage", &name).resolve().to(EndCombat);
    assert_eq!((s.life(B), s.names(B, Zone::Hand).len()), (20, 1));
    // "Becomes blocked" triggers only if it wasn't.
    let (mut s, name) = start("Deepwood Tantiv", &[]);
    s.cast_at(B, "Flash Foliage", &name).resolve().resolve();
    assert_eq!(s.life(A), 22);
    let (mut s, name) = start("Deepwood Tantiv", &[("Memnite", "Deepwood Tantiv")]);
    s.resolve();
    s.cast_at(B, "Flash Foliage", &name).resolve();
    assert_eq!((s.life(A), s.stack().len()), (22, 0));
    // "Becomes blocked by a creature" does in any case.
    let (mut s, name) = start("Somberwald Vigilante", &[("Memnite", "Somberwald Vigilante")]);
    s.resolve();
    assert_eq!(s.names(B, Zone::Graveyard), ["Memnite"]);
    s.cast_at(B, "Flash Foliage", &name).resolve();
    assert_eq!(s.stack().len(), 1);
}

// Nothing "blocks" when something enters blocking. The creature it replaces is in the
// hand by then. [CR 509.4, 509.3a, 509.3b]
#[test]
fn aetherplasm() {
    let start = || {
        let mut s = Scenario::new()
            .hand(B, "Pride Guardian; Loyal Sentry")
            .battlefield(A, "Hill Giant")
            .battlefield(B, "Aetherplasm")
            .start(A, BeginCombat);
        s.attack(&["Hill Giant"]).block(&[("Aetherplasm", "Hill Giant")]);
        s.pass().pass().yes_no(B, Reason::May, true).expects(B, Reason::ChooseObjects);
        s
    };
    let mut s = start();
    assert_eq!(s.candidates().len(), 3, "itself as well");
    s.select(&["Pride Guardian"]).expects(A, Reason::Priority);
    assert!(s.stack().is_empty());
    s.to(CombatDamage);
    assert_eq!((s.life(B), s.names(B, Zone::Graveyard)), (20, vec!["Pride Guardian".into()]));
    let mut s = start();
    s.select(&[]).to(EndCombat);
    assert_eq!(s.life(B), 20, "it stays blocked");
}

// Only a creature that attacks its controller, or their planeswalker, can be blocked by
// it. [CR 506.3a, 506.3e, 509.4a]
#[test]
fn blocking_something_that_isnt_attacking() {
    let run = |hand: &str, target: &str, by| {
        let card = gate(
            "(what: [Type(Creature)])",
            &format!(
                "Move(what: {FROM_HAND}, to: Battlefield, combat: Some(Blocking(what: Some(Target(0)))))"
            ),
        );
        let mut s =
            with(&card, "Memnite; Gate; Goblin Piker", "Gate").hand(by, hand).start(A, BeginCombat);
        s.attack(&["Memnite"]).priority(by);
        s.activate(if by == A { "A's Gate" } else { "B's Gate" }).target(&[target]).resolve();
        assert!(s.names(by, Zone::Hand).is_empty());
        s.game.turn().attackers[0].blockers.len()
    };
    assert_eq!(run("Hill Giant", "Memnite", B), 1);
    assert_eq!(run("Millstone", "Memnite", B), 0);
    assert_eq!(run("Hill Giant", "Goblin Piker", B), 0);
    assert_eq!(run("Hill Giant", "Memnite", A), 0);
}

// ---- Becoming blocked, and leaving combat ----

// Without a creature that blocks it, it deals no damage unless it has trample.
// [CR 509.1h, 509.3c, 509.3d, 510.1c, 702.19d]
#[test]
fn curtain_of_light() {
    for (mine, life, gained) in [
        ("Hill Giant", 20, 0),
        ("Stomper Cub", 15, 0),
        ("Deepwood Tantiv", 20, 2),
        ("Somberwald Vigilante", 20, 0),
    ] {
        let mut s = Scenario::new()
            .hand(B, "Curtain of Light")
            .library(B, "Island")
            .battlefield(A, mine)
            .battlefield(B, "2 Plains")
            .start(A, BeginCombat);
        s.attack(&[mine]).block(&[]).cast_at(B, "Curtain of Light", mine).resolve();
        assert_eq!(s.stack().len(), usize::from(gained > 0), "{mine}");
        s.to(EndCombat);
        assert_eq!((s.life(B), s.life(A)), (life, 20 + gained), "{mine}");
    }
}

// [CR 506.4, 509.1g, 509.1h]
#[test]
fn removed_from_combat() {
    let mut s = Scenario::new()
        .battlefield(A, "Reconnaissance; Hill Giant; Memnite")
        .battlefield(B, "Goblin Piker")
        .start(A, BeginCombat);
    s.attack(&["Hill Giant", "Memnite"]).block(&[("Goblin Piker", "Hill Giant")]);
    s.activate("Reconnaissance").target(&["Hill Giant"]).resolve();
    assert!(!s.tapped("Hill Giant") && s.game.turn().attackers.len() == 1);
    s.to(EndCombat);
    assert_eq!((s.life(B), s.damage("Hill Giant"), s.damage("Goblin Piker")), (19, 0, 0));
    // The blocker goes on being a blocking creature although it blocks nothing.
    let mut s = Scenario::new()
        .battlefield(A, "Reconnaissance; Hill Giant; Memnite")
        .battlefield(B, "Goblin Piker; Labyrinth of Skophos; 4 Forest")
        .start(A, BeginCombat);
    s.attack(&["Hill Giant", "Memnite"]).block(&[("Goblin Piker", "Hill Giant")]);
    s.activate("Reconnaissance").target(&["Hill Giant"]).resolve().priority(B);
    s.activate_nth("Labyrinth of Skophos", 0);
    assert_eq!(s.candidates(), ["Memnite", "Goblin Piker"]);
    // Without its blocker, an attacker stays blocked.
    let mut s = Scenario::new()
        .battlefield(A, "Hill Giant")
        .battlefield(B, "Goblin Piker; Labyrinth of Skophos; 4 Forest")
        .start(A, BeginCombat);
    s.attack(&["Hill Giant"]).block(&[("Goblin Piker", "Hill Giant")]).priority(B);
    s.activate_nth("Labyrinth of Skophos", 0).target(&["Goblin Piker"]).pay().resolve();
    s.to(EndCombat);
    assert_eq!((s.life(B), s.damage("Hill Giant"), s.names(B, Zone::Graveyard).len()), (20, 0, 0));
}

// It attacks something else now, but has attacked only once. [CR 508.7, 508.7a, 508.7b, 508.7c]
#[test]
fn reselecting() {
    let mut s = Scenario::new()
        .hand(B, "Portal Mage")
        .battlefield(A, "Hill Giant; Akki Ronin")
        .battlefield(B, &format!("{CHANDRA}; 3 Island; Curse of Shallow Graves (on B)"))
        .start(A, BeginCombat);
    s.attack_at(&[("Hill Giant", "Chandra Nalaar")]).expects(A, Reason::Priority);
    s.cast(B, "Portal Mage").resolve();
    s.target(&["Hill Giant"]).pass().pass().yes_no(B, Reason::May, true);
    s.expects(B, Reason::AttackWhat);
    assert_eq!(s.candidates(), ["B", "Chandra Nalaar"]);
    s.select(&["B"]).expects(A, Reason::Priority);
    assert!(s.stack().is_empty(), "nobody is attacked again");
    s.to(EndCombat);
    assert_eq!(s.life(B), 17);
    // Damage was dealt to the player, but it "attacked" the planeswalker.
    let giant = s.permanent("Hill Giant");
    assert_eq!(s.game.turn().attackers.iter().filter(|a| a.obj == giant).count(), 1);
    // Not when it enters at another time.
    let mut s = Scenario::new()
        .hand(B, "Portal Mage")
        .battlefield(A, "Hill Giant")
        .battlefield(B, &format!("{CHANDRA}; 3 Island"))
        .start(A, BeginCombat);
    s.attack(&["Hill Giant"]).block(&[]).cast(B, "Portal Mage").resolve();
    s.expects(A, Reason::Priority);
}

// ---- Triggers on attacking ----

/// How often this triggers when A attacks like that.
fn triggers(when: &str, attack: &[(&str, &str)]) -> usize {
    let theirs = format!("{CHANDRA}; Forest");
    let mine = "Watcher; Hill Giant; Memnite; Runeclaw Bear";
    let mut s = with(&watcher(when, "Draw(who: You)"), mine, &theirs).start(A, BeginCombat);
    s.attack_at(attack);
    while s.decision().reason == Reason::TriggerOrder {
        s.trigger("Watcher");
    }
    s.stack().len()
}

const GIANT: (&str, &str) = ("Hill Giant", "B");
const MEMNITE: (&str, &str) = ("Memnite", "B");
const BEAR: (&str, &str) = ("Runeclaw Bear", "B");
const AT_CHANDRA: (&str, &str) = ("Memnite", "Chandra Nalaar");

// [CR 508.1m, 508.2b, 508.3, 508.3a, 508.3c]
#[test]
fn whenever_a_creature_attacks() {
    let all = "Attacks(what: [Type(Creature)])";
    assert_eq!(triggers(all, &[]), 0);
    assert_eq!(triggers(all, &[GIANT, AT_CHANDRA]), 2);
    assert_eq!(triggers("Attacks(what: [Color(Red)])", &[GIANT, AT_CHANDRA]), 1);
    let player = "Attacks(what: [Type(Creature)], whom: [Player])";
    assert_eq!(triggers(player, &[GIANT, AT_CHANDRA]), 1);
    let walker = "Attacks(what: [Type(Creature)], whom: [Type(Planeswalker)])";
    assert_eq!(triggers(walker, &[GIANT, AT_CHANDRA]), 1);
    assert_eq!(triggers(walker, &[GIANT]), 0);
}

// Once, however many there are. [CR 508.3b, 508.3d, 508.3e]
#[test]
fn whenever_a_player_attacks() {
    let any = "AttacksWith(who: You)";
    assert_eq!(triggers(any, &[]), 0);
    assert_eq!(triggers(any, &[GIANT]), 1);
    assert_eq!(triggers(any, &[GIANT, MEMNITE, BEAR]), 1);
    assert_eq!(triggers("AttacksWith(who: Opponents)", &[GIANT]), 0);
    let two = "AttacksWith(who: You, least: 2)";
    assert_eq!(triggers(two, &[GIANT]), 0);
    assert_eq!(triggers(two, &[GIANT, AT_CHANDRA]), 1);
    let red = "AttacksWith(who: You, what: [Color(Red)], least: 2)";
    assert_eq!(triggers(red, &[GIANT, MEMNITE]), 0);
    // Each player or planeswalker that is attacked.
    let player = "AttacksWith(whom: [Player])";
    assert_eq!(triggers(player, &[GIANT, BEAR]), 1);
    assert_eq!(triggers(player, &[AT_CHANDRA]), 0);
    let either = "AttacksWith(whom: [])";
    assert_eq!(triggers(either, &[GIANT, AT_CHANDRA]), 1);
    let each = "AttacksWith(whom: [OneOf([Player, Type(Planeswalker)])])";
    assert_eq!(triggers(each, &[GIANT, BEAR, AT_CHANDRA]), 2);
}

// [CR 506.5, 506.6]
#[test]
fn attacking_alone() {
    let alone = "Attacks(what: [Type(Creature)], alone: true)";
    assert_eq!(triggers(alone, &[GIANT]), 1);
    assert_eq!(triggers(alone, &[GIANT, AT_CHANDRA]), 0);
    let player = "Attacks(what: [Type(Creature)], whom: [Player], alone: true)";
    assert_eq!(triggers(player, &[GIANT, AT_CHANDRA]), 1, "no other attacks that player");
    assert_eq!(triggers(player, &[GIANT, BEAR]), 0);
}

// The real cards. [CR 506.5, 508.3d, 508.3e]
#[test]
fn cards_that_trigger_on_attacks() {
    let mut s = Scenario::new()
        .hand(A, "Island")
        .library(A, "9 Forest")
        .battlefield(A, "Military Intelligence; Akki Ronin; Memnite")
        .battlefield(B, "Curse of Shallow Graves (on B)")
        .start(A, BeginCombat);
    s.attack(&["Akki Ronin", "Memnite"]);
    assert_eq!(s.stack().len(), 2);
    s.pass().pass().yes_no(A, Reason::May, true).resolve();
    assert_eq!(s.names(A, Zone::Hand).len(), 2);
    assert!(s.tapped("Zombie Token"));
    let mut s = Scenario::new()
        .hand(A, "Island")
        .library(A, "9 Forest")
        .battlefield(A, "Military Intelligence; Akki Ronin; Memnite")
        .start(A, BeginCombat);
    s.attack(&["Akki Ronin"]).pass().pass().yes_no(A, Reason::May, true);
    if s.decision().reason == Reason::Discard {
        s.select(&["Island"]);
    }
    assert_eq!(s.names(A, Zone::Hand), ["Forest"]);
}

// What it is, and who it attacks, are settled as it is declared. A creature that changes
// later doesn't matter. [CR 508.2a, 508.2a#1, 508.2b]
#[test]
fn as_it_is_declared() {
    // "Whenever a creature with a flying counter attacks", given one afterwards.
    let w = watcher("Attacks(what: [Has(Flying)])", "Draw(who: You)");
    let g = gate("(what: [Type(Creature)])", r#"PutCounters(kind: "flying", on: Target(0))"#);
    let mut s = with(&format!("{w} {g}"), "Gate; Watcher; Memnite", "").start(A, BeginCombat);
    s.attack(&["Memnite"]).activate("Gate").target(&["Memnite"]).resolve();
    assert!(s.stack().is_empty());
    s.to(DeclareBlockers).block(&[]).expects(A, Reason::Priority);
    assert!(s.stack().is_empty());
}

// The creature need not be there any more, nor be a creature. [CR 608.2i, 608.2i#1, 508.6]
#[test]
fn creatures_you_attacked_with() {
    let mut s = Scenario::new()
        .hand(A, "Search Party Captain; Shock")
        .library(A, "9 Island")
        .battlefield(A, "Hill Giant; Memnite; Mountain; 2 Plains")
        .start(A, BeginCombat);
    assert!(!s.offers("Search Party Captain"));
    s.attack(&["Hill Giant", "Memnite"]).cast_at(A, "Shock", "Memnite").resolve();
    s.to(PostcombatMain);
    s.cast(A, "Search Party Captain").resolve().resolve();
    assert_eq!(s.names(A, Zone::Hand), ["Island"]);
}

// One creature that attacked twice counts once. Next turn it doesn't. [CR 608.2i]
#[test]
fn attacked_twice() {
    let g = gate("", "Extra(what: [Combat]), Untap(All([Type(Creature)]))");
    let life = r#"(name: "Count", mana_cost: "{0}", types: [Instant], abilities: [
        Spell(effects: [GainLife(who: You, amount: AttackedWith(You))])]),"#;
    let mut s =
        with(&format!("{life} {g}"), "Gate; Memnite", "").hand(A, "2 Count").start(A, BeginCombat);
    s.attack(&["Memnite"]).to(EndCombat).activate("Gate").resolve();
    s.attack(&["Memnite"]).to(PostcombatMain);
    s.cast(A, "Count").resolve();
    assert_eq!(s.life(A), 21);
    s.to_turn(B, Upkeep).priority(A).cast(A, "Count").resolve();
    assert_eq!(s.life(A), 21);
}

// [CR 506.7]
#[test]
fn creatures_that_had_to_attack() {
    let w =
        watcher("Damage(source: [HadToAttack], to: [Player], combat_only: true)", "Draw(who: You)");
    let run = |theirs: &str, attack: &[&str]| {
        let mut s = with(&w, "Watcher; Juggernaut; Memnite", theirs).start(A, BeginCombat);
        s.attack(attack).to(CombatDamage);
        s.stack().len()
    };
    assert_eq!(run("", &["Juggernaut", "Memnite"]), 1);
    // The player had to attack with something, but not with this one.
    let mut s = with(&w, "Watcher; Memnite", "Trove of Temptation").start(A, BeginCombat);
    s.attack(&["Memnite"]).to(CombatDamage);
    assert!(s.stack().is_empty());
}

// ---- Triggers on blocking ----

// [CR 509.1i, 509.2a, 509.3, 509.3a, 509.3b]
#[test]
fn whenever_a_creature_blocks() {
    let run = |when: &str, block: &[(&str, &str)]| {
        let mut s = with(
            &watcher(when, "Draw(who: You)"),
            "Watcher; Memnite; Hill Giant",
            "Goblin Piker; Palace Guard",
        )
        .start(A, BeginCombat);
        s.attack(&["Memnite", "Hill Giant"]).block(block);
        while s.decision().reason == Reason::TriggerOrder {
            s.trigger("Watcher");
        }
        s.stack().len()
    };
    let both = [("Palace Guard", "Memnite"), ("Palace Guard", "Hill Giant")];
    let two = [("Palace Guard", "Memnite"), ("Goblin Piker", "Memnite")];
    let one = [("Goblin Piker", "Memnite")];
    let blocks = "Blocks(what: [Type(Creature)])";
    assert_eq!([run(blocks, &both), run(blocks, &two), run(blocks, &[])], [1, 2, 0]);
    let each = "Blocks(what: [Type(Creature)], each: true)";
    assert_eq!([run(each, &both), run(each, &two)], [2, 2]);
    let red = "Blocks(what: [Type(Creature)], whom: [Color(Red)], each: true)";
    assert_eq!([run(red, &both), run(red, &two)], [1, 0]);
    // [CR 509.3e]
    let several = "Blocks(what: [Type(Creature)], least: 2)";
    assert_eq!([run(several, &both), run(several, &two)], [1, 0]);
    // [CR 509.3c, 509.3d, 509.3e]
    let blocked = "BecomesBlocked(what: [Type(Creature)])";
    assert_eq!([run(blocked, &both), run(blocked, &two), run(blocked, &[])], [2, 1, 0]);
    let by = "BecomesBlocked(what: [Type(Creature)], each: true)";
    assert_eq!([run(by, &both), run(by, &two)], [2, 2]);
    let by_red = "BecomesBlocked(what: [Type(Creature)], by: [Color(Red)], each: true)";
    assert_eq!([run(by_red, &both), run(by_red, &two)], [0, 1]);
    let by_two = "BecomesBlocked(what: [Type(Creature)], least: 2)";
    assert_eq!([run(by_two, &both), run(by_two, &two), run(by_two, &one)], [0, 1, 0]);
    // [CR 508.3f, 509.3g]
    let free = "Unblocked(what: [Type(Creature)])";
    assert_eq!([run(free, &both), run(free, &two), run(free, &[])], [0, 1, 2]);
}

// More blockers later. A second one brings it to two, a third one changes nothing.
// [CR 509.3e]
#[test]
fn reaching_a_number_of_blockers_later() {
    let w = watcher(
        "BecomesBlocked(what: [Type(Creature)], least: 2)",
        "GainLife(who: You, amount: N(1))",
    );
    let g = gate(
        "",
        r#"Create(who: Opponents, combat: Some(Blocking()), token: New(
            types: [Creature], subtypes: ["Wall"], power: N(0), toughness: N(1)))"#,
    );
    let mut s =
        with(&format!("{w} {g}"), "Watcher; Gate; Craw Wurm", "Memnite").start(A, BeginCombat);
    s.attack(&["Craw Wurm"]).block(&[("Memnite", "Craw Wurm")]);
    s.activate("Gate").resolve();
    assert_eq!(s.stack().len(), 1);
    s.resolve().activate("Gate").resolve();
    assert_eq!((s.stack().len(), s.life(A)), (0, 21));
}

// What it is as it becomes a blocker is what counts. [CR 509.3f, 509.3f#1]
#[test]
fn as_blockers_are_declared() {
    let w = watcher("BecomesBlocked(what: [This], each: true)", "Draw(who: You)")
        .replace("[This]", "[Type(Creature)]")
        .replace("each: true", "by: [Has(Flying)], each: true");
    let g = gate("(what: [Type(Creature)])", r#"PutCounters(kind: "flying", on: Target(0))"#);
    let mut s =
        with(&format!("{w} {g}"), "Gate; Watcher; Memnite", "Goblin Piker").start(A, BeginCombat);
    s.attack(&["Memnite"]).block(&[("Goblin Piker", "Memnite")]);
    s.activate("Gate").target(&["Goblin Piker"]).resolve();
    assert!(s.stack().is_empty());
}

// The real cards. [CR 509.3a, 509.3b, 509.3c, 509.3d, 509.3g, 508.3f]
#[test]
fn cards_that_trigger_on_blocks() {
    let start = |mine: &str, theirs: &str, block: &[(&str, &str)]| {
        let mut s = Scenario::new()
            .battlefield(A, mine)
            .battlefield(B, theirs)
            .graveyard(B, "3 Forest")
            .start(A, BeginCombat);
        s.attack(&[mine]).block(block);
        s
    };
    let mut s = start("Craw Wurm", "Loyal Sentry", &[("Loyal Sentry", "Craw Wurm")]);
    s.resolve();
    assert_eq!((s.names(A, Zone::Graveyard).len(), s.names(B, Zone::Graveyard).len()), (1, 4));
    let two = [("Pride Guardian", "Deepwood Tantiv"), ("Memnite", "Deepwood Tantiv")];
    let mut s = start("Deepwood Tantiv", "Pride Guardian; Memnite", &two);
    assert_eq!(s.stack().len(), 2);
    s.resolve().resolve();
    assert_eq!((s.life(A), s.life(B)), (22, 23));
    let mut s = start("Guiltfeeder", "Memnite", &[]);
    s.resolve();
    assert_eq!(s.life(B), 17);
    let s = start("Guiltfeeder", "Memnite", &[("Memnite", "Guiltfeeder")]);
    assert!(s.stack().is_empty());
}

// "Attacks and isn't blocked" also for one that never attacked. [CR 509.3g, 508.4]
#[test]
fn a_token_that_isnt_blocked() {
    let w = watcher("Unblocked(what: [Type(Creature)])", "GainLife(who: You, amount: N(1))");
    let mut s = with(&w, "Watcher; Skyknight Vanguard", "Wind Drake").start(A, BeginCombat);
    s.attack(&["Skyknight Vanguard"]).resolve();
    s.block(&[("Wind Drake", "Skyknight Vanguard")]).resolve();
    assert_eq!((s.life(A), s.stack().len()), (21, 0));
}

// It attacked what it was declared to attack, whatever it attacks now. [CR 508.6, 508.7a]
#[test]
fn whom_a_creature_attacked() {
    let card = gate(
        "(what: [Type(Creature)])",
        r#"Reselect(what: Target(0)),
           GainLife(who: You, amount: Count(All([Type(Creature), AttackedWhom(Opponents)]))),
           GainLife(who: Opponents, amount: Count(All([AttackingWhom(Opponents)])))"#,
    );
    let mut s = with(&card, "Gate; Memnite; Hill Giant", CHANDRA).start(A, BeginCombat);
    s.attack_at(&[("Memnite", "Chandra Nalaar"), ("Hill Giant", "B")]);
    s.activate("Gate").target(&["Memnite"]).pass().pass().expects(A, Reason::AttackWhat);
    s.select(&["B"]);
    assert_eq!((s.life(A), s.life(B)), (21, 22));
}

// [CR 506.5]
#[test]
fn blocking_alone() {
    let w = watcher("Blocks(what: [Type(Creature)], alone: true)", "Draw(who: You)");
    let run = |block: &[(&str, &str)]| {
        let mine = "Watcher; Memnite; Hill Giant";
        let mut s = with(&w, mine, "Goblin Piker; Palace Guard").start(A, BeginCombat);
        s.attack(&["Memnite", "Hill Giant"]).block(block);
        s.stack().len()
    };
    let alone = [("Palace Guard", "Memnite"), ("Palace Guard", "Hill Giant")];
    let two = [("Palace Guard", "Memnite"), ("Goblin Piker", "Memnite")];
    assert_eq!([run(&alone), run(&two), run(&[])], [1, 0, 0]);
}

// The same timing for an ability. [CR 506.8g, 602.5]
#[test]
fn trap_runner() {
    let mut s = Scenario::new()
        .battlefield(A, "Hill Giant")
        .battlefield(B, "Trap Runner")
        .start(A, BeginCombat);
    assert!(!s.priority(B).can_activate("Trap Runner"));
    s.attack(&["Hill Giant"]).priority(B);
    assert!(!s.can_activate("Trap Runner"));
    s.block(&[]).priority(B).activate("Trap Runner").target(&["Hill Giant"]).resolve();
    s.to(EndCombat);
    assert_eq!(s.life(B), 20);
}

// A mana ability with a condition is offered only while it holds, also while paying.
// [CR 602.5]
#[test]
fn a_mana_ability_with_a_condition() {
    let card = r#"[(name: "Camp", types: [Land], abilities: [
        Activated(cost: [Tap], only_if: Some(Exists([Type(Artifact)])),
                  body: (effects: [AddMana([Red])])),
    ])]"#;
    for (more, able) in [("", false), ("; Millstone", true)] {
        let mut s = Scenario::new()
            .define(card)
            .hand(A, "Shock")
            .battlefield(A, &format!("Camp{more}"))
            .start(A, PrecombatMain);
        assert_eq!((s.can_activate("Camp"), s.offers("Shock")), (able, able));
        if able {
            s.cast_at(A, "Shock", "B").resolve();
            assert_eq!(s.life(B), 18);
        }
    }
}

// ---- Extra turns ----

fn turns(s: &mut Play, n: usize) -> Vec<PlayerId> {
    (0..n)
        .map(|_| {
            let number = s.game.turn().number;
            while s.game.turn().number == number {
                match s.decision().reason {
                    Reason::Attackers => s.attack(&[]),
                    Reason::Blockers => s.block(&[]),
                    _ => s.pass(),
                };
            }
            s.game.turn().active
        })
        .collect()
}

// The most recently created one is taken first, and then the usual order goes on from
// where it was. [CR 500.7]
#[test]
fn extra_turns() {
    let start = |hand: &str| {
        Scenario::new()
            .hand(A, hand)
            .battlefield(A, "20 Island")
            .library(A, "20 Memnite")
            .library(B, "20 Memnite")
            .start(A, PrecombatMain)
    };
    let mut s = start("Time Walk");
    s.cast(A, "Time Walk").resolve();
    assert_eq!(turns(&mut s, 4), [A, B, A, B]);
    let mut s = start("2 Time Warp");
    s.cast(A, "Time Warp").target(&["A"]).pay().resolve();
    s.cast(A, "Time Warp").target(&["B"]).pay().resolve();
    // B's extra turn, A's, and then B's regular one.
    assert_eq!(turns(&mut s, 5), [B, A, B, A, B]);
}

// In turn order, so the last player's is first. [CR 500.7]
#[test]
fn an_extra_turn_for_each_player() {
    let mut s = with(&gate("", "ExtraTurn(who: Players)"), "Gate", "").start(A, PostcombatMain);
    s.activate("Gate").resolve();
    assert_eq!(turns(&mut s, 4), [B, A, B, A]);
}

// ---- Priority and triggers in the steps of a turn ----

// [CR 500.2, 500.3, 500.12, 503.1, 505.2, 505.6, 507.2, 509.2, 511.1, 513.1]
#[test]
fn who_gets_priority_when() {
    let mut s = Scenario::new()
        .battlefield(A, "Memnite")
        .library(A, "9 Island")
        .library(B, "9 Island")
        .start(B, End);
    let mut seen = vec![];
    while s.game.turn().active == B || s.game.turn().step != Cleanup {
        let d = s.decision();
        let turn = s.game.turn();
        if turn.active == A && d.reason == Reason::Priority {
            seen.push((turn.step, d.player));
        }
        match d.reason {
            Reason::Attackers => s.attack(&["Memnite"]),
            Reason::Blockers => s.block(&[]),
            _ => s.pass(),
        };
        if s.game.turn().active == B && !seen.is_empty() {
            break;
        }
    }
    // Both players in each of them, the active one first; nobody in the untap and
    // cleanup steps.
    let steps = [
        Upkeep,
        Draw,
        PrecombatMain,
        BeginCombat,
        DeclareAttackers,
        DeclareBlockers,
        CombatDamage,
        EndCombat,
        PostcombatMain,
        End,
    ];
    let expected: Vec<_> = steps.into_iter().flat_map(|s| [(s, A), (s, B)]).collect();
    assert_eq!(seen, expected);
}

// A trigger at the beginning of each step waits until someone would get priority. During
// combat, that is before the active player does, but after the turn-based action.
// [CR 500.6, 511.2]
#[test]
fn at_the_beginning_of_a_step() {
    for step in [Untap, Upkeep, Draw, PrecombatMain, BeginCombat, EndCombat, PostcombatMain, End] {
        let w = watcher(
            &format!("Step(step: {step:?}, whose: You)"),
            "GainLife(who: You, amount: N(1))",
        );
        let mut s = with(&w, "Watcher", "").start(B, End);
        s.to_turn(A, if step == Untap { Upkeep } else { step }).expects(A, Reason::Priority);
        assert_eq!(s.stack(), ["Watcher ability"], "{step:?}");
        s.resolve().to_turn(B, Upkeep);
        assert_eq!(s.life(A), 21);
    }
}

// The step doesn't back up. [CR 513.2]
#[test]
fn entering_during_the_end_step() {
    let w = watcher("Step(step: End, whose: Players)", "GainLife(who: You, amount: N(1))");
    let g = gate("", &format!("Move(what: {FROM_HAND}, to: Battlefield)"));
    let mut s = with(&format!("{w} {g}"), "Gate", "").hand(A, "Watcher").start(A, End);
    s.activate("Gate").resolve();
    assert!(s.stack().is_empty());
    s.to_turn(B, End).resolve();
    assert_eq!(s.life(A), 21);
}

// "After [a player's] upkeep step", also with a second one. [CR 503.2]
#[test]
fn after_the_upkeep_step() {
    let card = r#"[(name: "Late", mana_cost: "{0}", types: [Instant], abilities: [
        CastOnlyIf(After(Upkeep)), Spell(effects: [Draw(who: You)])])]"#;
    let mut s = Scenario::new()
        .define(card)
        .hand(A, "Late")
        .battlefield(A, "Paradox Haze (on A)")
        .library(A, "9 Island")
        .start(B, End);
    s.to_turn(A, Upkeep);
    assert!(!s.offers("Late"));
    s.resolve();
    assert!(!s.offers("Late"), "still in the first one");
    s.pass().pass();
    assert_eq!(s.steps().last(), Some(&Upkeep));
    assert!(s.offers("Late"));
    s.to(Draw);
    assert!(s.offers("Late"));
}

// Triggers from damage and from the creatures that die of it are on the stack before
// anyone gets priority. [CR 510.3a]
#[test]
fn triggers_from_combat_damage() {
    let w = watcher("Damage(source: [Type(Creature)], to: [Type(Creature)])", "Draw(who: You)");
    let v = r#"(name: "Mourner", types: [Enchantment], abilities: [
        Triggered(when: Moves(what: [Type(Creature)], from: Some(Battlefield), to: Some(Graveyard)),
                  body: (effects: [Draw(who: You)]))]),"#;
    let mine = "Watcher; Mourner; Hill Giant";
    let mut s = with(&format!("{w} {v}"), mine, "Goblin Piker").start(A, BeginCombat);
    s.attack(&["Hill Giant"]).block(&[("Goblin Piker", "Hill Giant")]).pass().pass();
    while s.decision().reason == Reason::TriggerOrder {
        s.trigger("Watcher");
    }
    s.expects(A, Reason::Priority);
    assert_eq!((s.game.turn().step, s.stack().len()), (CombatDamage, 3));
}

// [CR 702.2f, 702.2c]
#[test]
fn deathtouch_twice() {
    let card = r#"[(name: "Viper", types: [Creature], power: 3, toughness: 3, abilities: [
        Keyword(Deathtouch), Keyword(Deathtouch), Keyword(Trample)])]"#;
    let mut s = Scenario::new()
        .define(card)
        .battlefield(A, "Viper")
        .battlefield(B, "Craw Wurm")
        .start(A, BeginCombat);
    s.attack(&["Viper"]).block(&[("Craw Wurm", "Viper")]).pass().pass();
    s.divide(&[("Craw Wurm", 1), ("B", 2)]).to(EndCombat);
    assert_eq!((s.life(B), s.names(B, Zone::Graveyard).len()), (18, 1));
}
