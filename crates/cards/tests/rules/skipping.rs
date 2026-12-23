//! Skipping turns, phases, and steps. CR 500.11, 614.1b, 614.10.

use Step::*;
use mtg_cards::scenario::*;

const CARDS: &str = r#"[
  (name: "Skip Upkeep", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [Rules(until: Forever, rules: [Replace(
      would: Step(step: Upkeep, whose: Players), next: Time, does: [Do([])])])])]),
  (name: "Later", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [Delayed(ability: (when: Step(step: Upkeep, whose: Players),
      body: (effects: [GainLife(who: You, amount: N(1))])))])]),
  (name: "Lull", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [
      Lasting(what: Target(0), does: [Boost(power: N(1), toughness: N(0))], until: NextTurn(You))])]),
]"#;

fn scene(a: [&str; 2], b: [&str; 2]) -> Play {
    Scenario::new()
        .define(CARDS)
        .battlefield(A, a[0])
        .hand(A, a[1])
        .library(A, "20 Forest")
        .battlefield(B, b[0])
        .hand(B, b[1])
        .library(B, "20 Forest")
        .start(A, PrecombatMain)
}
/// Go on to the beginning of the next turn with priority, and say whose it is.
fn next_turn(s: &mut Play) -> PlayerId {
    let now = s.game.turn().number;
    while s.game.turn().number == now {
        match (&s.decision().reason, s.decision().kind.clone()) {
            (Reason::HandSize, Kind::Select { from, min, .. }) => {
                s.answer(Answer::Select(from[..min].to_vec()));
            }
            _ => {
                s.pass_or_decline();
            }
        }
    }
    s.game.turn().active
}
// The next one, and only that. [CR 500.11, 614.1b, 614.10]
#[test]
fn fatigue() {
    let mut s = scene(["2 Island", "Fatigue"], ["", ""]);
    s.cast(A, "Fatigue").answer(Answer::Select(vec![B.into()])).pay().resolve();
    s.to_turn(B, PrecombatMain);
    assert_eq!(s.names(B, Zone::Hand).len(), 0);
    s.to_turn(A, PrecombatMain);
    assert_eq!(s.names(A, Zone::Hand).len(), 1);
    s.to_turn(B, PrecombatMain);
    assert_eq!(s.names(B, Zone::Hand).len(), 1);
}

// Each of the two effects takes a step of its own. [CR 614.10a]
#[test]
fn two_draw_steps() {
    let mut s = scene(["4 Island", "2 Fatigue"], ["", ""]);
    for _ in 0..2 {
        s.cast(A, "Fatigue").answer(Answer::Select(vec![B.into()])).pay().resolve();
    }
    s.to_turn(B, Upkeep).pass().pass();
    // Which of them is used up now is up to B.
    s.expects(B, Reason::Replacement).answer(Answer::Choose(0));
    assert_eq!(s.game.turn().step, PrecombatMain);
    assert_eq!(s.names(B, Zone::Hand).len(), 0);
    s.to_turn(A, PrecombatMain).to_turn(B, PrecombatMain);
    assert_eq!(s.names(B, Zone::Hand).len(), 0);
    s.to_turn(A, PrecombatMain).to_turn(B, PrecombatMain);
    assert_eq!(s.names(B, Zone::Hand).len(), 1);
}

// A step already begun isn't skipped. [CR 614.10]
#[test]
fn in_the_middle_of_it() {
    let mut s = scene(["", "Skip Upkeep; Later"], ["Phyrexian Arena", ""]);
    s.to_turn(B, Upkeep);
    assert_eq!(s.stack().len(), 1);
    s.pass().cast(A, "Skip Upkeep").resolve().resolve();
    assert_eq!((s.life(B), s.game.turn().step), (19, Upkeep));
    // A's upkeep is the one that is skipped.
    s.to_turn(A, Draw);
    assert_eq!(s.steps().iter().filter(|s| **s == Upkeep).count(), 1);
}

// "The next upkeep" is one that isn't skipped. [CR 614.10a]
#[test]
fn the_first_one_that_isnt_skipped() {
    let mut s = scene(["", "Skip Upkeep; Later"], ["", ""]);
    s.cast_and_resolve(A, "Skip Upkeep").cast_and_resolve(A, "Later");
    s.to_turn(B, Draw);
    assert_eq!((s.life(A), s.stack().len()), (20, 0));
    s.to_turn(A, Upkeep).resolve();
    assert_eq!(s.life(A), 21);
}

// [CR 614.10a, 502.3]
#[test]
fn stasis() {
    let mut s = scene(["Island (tapped); Mountain (tapped); Stasis", ""], ["Forest (tapped)", ""]);
    s.to_turn(B, Upkeep);
    assert!(s.tapped("Forest"));
    s.to_turn(A, Upkeep).resolve();
    assert!(s.tapped("Mountain"));
    assert_eq!(s.names(A, Zone::Graveyard), ["Stasis"], "nothing to pay with");
    s.to_turn(B, Upkeep);
    assert!(!s.tapped("Forest"));
}

// [CR 500.11, 603.2]
#[test]
fn eon_hub() {
    let mut s = scene(["Eon Hub; Phyrexian Arena", ""], ["Phyrexian Arena", ""]);
    s.to_turn(B, Draw).to_turn(A, Draw);
    assert_eq!((s.life(A), s.life(B)), (20, 20));
}

// [CR 614.10, 614.10a]
#[test]
fn meditate() {
    let mut s = scene(["6 Island", "2 Meditate"], ["", ""]);
    s.cast_and_resolve(A, "Meditate");
    let mut t = s.clone();
    assert_eq!([(); 4].map(|_| next_turn(&mut s)), [B, B, A, B]);
    t.cast_and_resolve(A, "Meditate");
    assert_eq!(next_turn(&mut t), B);
    t.to(End).pass().pass();
    // Which of them is used up now is up to A.
    t.expects(A, Reason::Replacement).answer(Answer::Choose(0));
    assert_eq!((t.game.turn().active, next_turn(&mut t), next_turn(&mut t)), (B, B, A));
}

// An extra turn is their next turn, if it comes first. [CR 500.7, 614.10]
#[test]
fn an_extra_turn_is_skipped() {
    let mut s = scene(["9 Island", "Meditate; Time Walk"], ["", ""]);
    s.cast_and_resolve(A, "Time Walk").cast_and_resolve(A, "Meditate");
    assert_eq!([(); 3].map(|_| next_turn(&mut s)), [B, A, B]);
}

// "Until your next turn" waits as well. [CR 500.4, 614.10a]
#[test]
fn until_a_turn_that_is_skipped() {
    let mut s = scene(["Gray Ogre; Chronatog", "Lull"], ["", ""]);
    s.cast_at(A, "Lull", "Gray Ogre").resolve().activate("Chronatog").resolve();
    assert!(!s.can_activate("Chronatog"));
    let power = |s: &Play| s.game.chars(s.permanent("Gray Ogre")).power.unwrap();
    assert_eq!((next_turn(&mut s), power(&s)), (B, 3));
    assert_eq!((next_turn(&mut s), power(&s)), (B, 3));
    assert_eq!((next_turn(&mut s), power(&s)), (A, 2));
}

// The whole phase with all its steps. [CR 500.11, 614.10]
#[test]
fn moment_of_silence() {
    let mut s = scene(["Plains; Mountain; Gray Ogre", "Moment of Silence"], ["", ""]);
    s.cast(A, "Moment of Silence").answer(Answer::Select(vec![A.into()])).pay().resolve();
    s.to(PostcombatMain);
    assert_eq!(s.steps(), [PrecombatMain, PostcombatMain]);
    // It says "this turn".
    let mut s = scene(["Plains", "Moment of Silence"], ["Gray Ogre", ""]);
    s.cast(A, "Moment of Silence").answer(Answer::Select(vec![B.into()])).pay().resolve();
    s.to_turn(B, PrecombatMain).attack(&["Gray Ogre"]);
}

// Only the next combat phase, if there are several. [CR 614.10, 500.8]
#[test]
fn a_second_combat_phase() {
    let mut s = scene(
        ["3 Plains; 5 Mountain; Gray Ogre", "Moment of Silence; Relentless Assault"],
        ["", ""],
    );
    s.cast_and_resolve(A, "Relentless Assault");
    s.cast(A, "Moment of Silence").answer(Answer::Select(vec![A.into()])).pay().resolve();
    s.attack(&["Gray Ogre"]).to(PostcombatMain);
    assert_eq!(s.life(B), 18);
    assert_eq!(s.steps().iter().filter(|s| **s == DeclareAttackers).count(), 1);
}

// All of the next turn's, and not this turn's. [CR 614.10]
#[test]
fn false_peace() {
    let mut s = scene(["2 Plains; Gray Ogre", "False Peace"], ["", ""]);
    s.cast(A, "False Peace").answer(Answer::Select(vec![A.into()])).pay().resolve();
    s.attack(&["Gray Ogre"]);
    let none = |s: &Play, n: usize| s.steps()[n..].iter().all(|s| !s.is_combat());
    s.to_turn(A, Upkeep);
    let n = s.steps().len();
    s.to(PostcombatMain);
    assert!(none(&s, n));
    s.to_turn(A, PrecombatMain).attack(&["Gray Ogre"]);
}

// [CR 614.10, 614.10a]
#[test]
fn stonehorn_dignitary() {
    let mut s = scene(["8 Plains", "2 Stonehorn Dignitary"], ["Gray Ogre", ""]);
    for _ in 0..2 {
        s.cast(A, "Stonehorn Dignitary").pay().pass().pass();
        s.answer(Answer::Select(vec![B.into()])).resolve();
    }
    for turn in 0..3 {
        s.to_turn(B, PrecombatMain);
        let n = s.steps().len();
        if turn < 2 {
            if turn == 0 {
                s.pass().pass().expects(B, Reason::Replacement).answer(Answer::Choose(0));
            } else {
                s.to(PostcombatMain);
            }
            assert_eq!(s.steps()[n..], [PostcombatMain]);
        } else {
            s.attack(&["Gray Ogre"]);
        }
        s.to_turn(A, Upkeep);
    }
}

// [CR 500.7, 614.10]
#[test]
fn savor_the_moment() {
    let mut s = scene(["3 Island", "Savor the Moment"], ["", ""]);
    s.cast_and_resolve(A, "Savor the Moment");
    assert_eq!(next_turn(&mut s), A);
    assert!(s.tapped("Island#1") && s.game.turn().step == Upkeep);
    s.to_turn(B, Upkeep).to_turn(A, Upkeep);
    assert!(!s.tapped("Island#1"));
}

// Untapping it is the first thing in the next turn. [CR 614.10b]
#[test]
fn time_vault() {
    let mut s = scene(["Time Vault (tapped)", ""], ["Gray Ogre (tapped)", ""]);
    s.to_turn(B, End).pass().pass();
    s.yes_no(A, Reason::May, true);
    assert_eq!(s.game.turn().active, B);
    assert!(!s.tapped("Time Vault"));
    let all: Vec<_> = s.batches().flatten().cloned().collect();
    let turn = all.iter().rposition(|e| matches!(e, Event::TurnBegins { .. })).unwrap();
    let vault = s.permanent("Time Vault");
    let untap = all.iter().rposition(|e| matches!(e, Event::Untap { obj } if *obj == vault));
    let step = all.iter().rposition(|e| matches!(e, Event::StepBegins { step: Untap, .. }));
    assert!(turn < untap.unwrap() && untap < step);
    let phase = all.iter().rposition(|e| matches!(e, Event::PhaseBegins { .. })).unwrap();
    assert!(untap.unwrap() < phase, "in the turn, but before any phase");
    // It isn't tapped, so there is nothing to skip.
    assert_eq!(next_turn(&mut s), A);
    s.activate("Time Vault").resolve();
    s.to(End).pass().pass().yes_no(A, Reason::May, false);
    assert_eq!((s.game.turn().active, s.tapped("Time Vault")), (A, true));
}

// [CR 614.10, 614.10a]
#[test]
fn yosei() {
    let mut s = scene(["Yosei, the Morning Star; 3 Swamp", "Murder"], ["2 Forest; Gray Ogre", ""]);
    s.cast_at(A, "Murder", "Yosei, the Morning Star").pay().resolve();
    s.answer(Answer::Select(vec![B.into()])).target(&["Forest#1", "Gray Ogre"]).resolve();
    s.to_turn(B, Upkeep);
    assert!(s.tapped("Forest#1") && s.tapped("Gray Ogre") && !s.tapped("Forest#2"));
    s.to_turn(A, Upkeep).to_turn(B, Upkeep);
    assert!(!s.tapped("Forest#1"));
}

// If the combat phase is skipped, the time "before" a point in it ends with the first main
// phase. [CR 506.8e]
#[test]
fn before_a_point_in_combat_that_never_comes() {
    let mut s = Scenario::new()
        .define(
            r#"[(name: "Early", mana_cost: "{0}", types: [Instant], abilities: [
                CastOnlyIf(Combat(before: Some(DeclareBlockers))),
                Spell(effects: [GainLife(who: You, amount: N(1))])])]"#,
        )
        .battlefield(A, "Plains")
        .hand(A, "Moment of Silence; Early")
        .start(A, PrecombatMain);
    s.cast(A, "Moment of Silence").answer(Answer::Select(vec![A.into()])).pay().resolve();
    assert!(s.offers("Early"));
    s.to(PostcombatMain);
    assert!(!s.offers("Early"));
    s.to(End);
    assert!(!s.offers("Early"));
}
