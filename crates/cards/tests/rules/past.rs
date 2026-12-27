//! What has happened this turn, asked in the words of triggers. [CR 608.2i]

use Step::*;
use mtg_cards::scenario::*;

/// A creature whose power is this number.
fn watcher(asks: &str) -> String {
    format!(
        r#"[(name: "Watcher", types: [Creature], power: 0, toughness: 9, abilities: [
            Static(what: [This], does: [Base(power: {asks}, toughness: N(9))]),
        ])]"#
    )
}
fn watching(asks: &str) -> Scenario {
    let s = Scenario::new().define(&watcher(asks)).battlefield(A, "Watcher; 9 Plains; 9 Swamp");
    s.battlefield(B, "Hill Giant; Craw Wurm").library(A, "9 Plains").library(B, "9 Plains")
}
fn seen(s: &Play) -> i32 {
    s.game.chars(s.permanent("Watcher")).power.unwrap()
}

// Tokens count, and what has left. What was there before the turn doesn't, nor what entered
// during another turn or under somebody else's control. [CR 608.2i]
#[test]
fn what_entered() {
    let yours = "HowOften(when: Moves(what: [Type(Creature), ControlledBy(You)], to: Battlefield))";
    let mut s = watching(yours).hand(A, "2 Memnite; Raise the Alarm").start(A, PrecombatMain);
    assert_eq!(seen(&s), 0);
    s.cast_and_resolve(A, "Memnite").cast_and_resolve(A, "Raise the Alarm");
    assert_eq!(seen(&s), 3);
    s.to_turn(B, Upkeep);
    assert_eq!(seen(&s), 0);
}

// They count as they last were, and an effect that asks is right at once. [CR 608.2h, 611.3a]
#[test]
fn what_died() {
    let dies = "Moves(what: [Type(Creature)], from: Battlefield, to: Graveyard)";
    for (asks, n) in [
        (format!("HowOften(when: {dies})"), 1),
        (format!("Count(All([In(Graveyard), Happened(when: {dies})]))"), 1),
        (format!("Count(All([Happened(when: {dies})]))"), 0),
    ] {
        let s = watching(&asks).hand(A, "Murder").graveyard(B, "Memnite");
        let mut s = s.start(A, PrecombatMain);
        s.cast_at(A, "Murder", "Hill Giant").resolve();
        assert_eq!(seen(&s), n, "{asks}");
        s.to_turn(B, Upkeep);
        assert_eq!(seen(&s), 0, "{asks}");
    }
}

// How much life, how often, and by whom. [CR 608.2i]
#[test]
fn life_gained() {
    for (asks, n) in [
        ("HowMuch(when: GainsLife(who: You))", 14),
        ("HowOften(when: GainsLife(who: You))", 2),
        ("HowMuch(when: GainsLife(who: Opponents))", 0),
        ("HowMuch(when: LosesLife(who: You))", 0),
        ("Count(Those(Players, [Happened(when: GainsLife(who: Players), to: Player)]))", 1),
    ] {
        let mut s = watching(asks).hand(A, "2 Angel's Mercy").start(A, PrecombatMain);
        s.cast_and_resolve(A, "Angel's Mercy").cast_and_resolve(A, "Angel's Mercy");
        assert_eq!(seen(&s), n, "{asks}");
    }
}

// What was dealt damage, and what dealt it. [CR 120.9, 608.2i]
#[test]
fn damage_dealt() {
    let any = "Damage(source: [])";
    for (asks, n) in [
        (format!("Count(All([Type(Creature), Happened(when: {any}, to: Other)]))"), 1),
        (format!("Count(All([Type(Creature), Happened(when: {any})]))"), 0),
        (format!("HowMuch(when: {any})"), 2),
        ("HowMuch(when: Damage(source: [], combat_only: true))".into(), 0),
    ] {
        let s = watching(&asks).battlefield(A, "Mountain").hand(A, "Shock");
        let mut s = s.start(A, PrecombatMain);
        s.cast_at(A, "Shock", "Craw Wurm").resolve();
        assert_eq!(seen(&s), n, "{asks}");
    }
}

// The turn before this one, and this combat. [CR 608.2i]
#[test]
fn how_far_back() {
    let casts = "Casts(who: Players)";
    let s = watching(&format!("HowOften(when: {casts}, during: LastTurn)"));
    let mut s = s.hand(A, "2 Memnite").start(A, PrecombatMain);
    s.cast_and_resolve(A, "Memnite").cast_and_resolve(A, "Memnite");
    assert_eq!(seen(&s), 0);
    s.to_turn(B, Upkeep);
    assert_eq!(seen(&s), 2);
    s.to_turn(A, Upkeep);
    assert_eq!(seen(&s), 0);

    let s = watching("HowOften(when: Attacks(what: [ControlledBy(You)]), during: Combat)");
    let mut s = s.battlefield(A, "Memnite; Blood Pet").start(A, PrecombatMain);
    s.to(DeclareAttackers).attack(&["Memnite", "Blood Pet"]);
    assert_eq!(seen(&s), 2);
}

// A saved game still knows. [CR 608.2i]
#[test]
fn it_is_saved() {
    let s = watching("HowMuch(when: GainsLife(who: You))").hand(A, "Angel's Mercy");
    let mut s = s.start(A, PrecombatMain);
    s.cast_and_resolve(A, "Angel's Mercy");
    let n = seen(&s);
    let saved = serde_json::to_string(&s.game).unwrap();
    let s = Play::new(serde_json::from_str(&saved).unwrap());
    assert_eq!((seen(&s), n > 0), (n, true));
}

// What depends on how often something has happened by then can't be asked of the past, and that
// is refused instead of answered wrongly.
#[test]
fn what_cannot_be_asked() {
    for when in ["Step(step: Upkeep, whose: You)", "Attacks(what: [], first: true)"] {
        let card = watcher(&format!("HowOften(when: {when})"));
        let read = std::panic::catch_unwind(|| Scenario::new().define(&card));
        assert!(read.is_err(), "{when}");
    }
}
