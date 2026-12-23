//! Effects that change the rules of the game for a time. CR 611.2c, 611.2e, 611.2f, 613.11.

use Step::*;
use mtg_cards::scenario::*;
use mtg_engine::{card::Keyword, types::Color};

/// The number of cards a player has to discard at the end of their turn.
fn discards(s: &mut Play) -> usize {
    s.to(End).pass().pass();
    match (&s.decision().reason, &s.decision().kind) {
        (Reason::HandSize, Kind::Select { min, max, .. }) if min == max => *min,
        _ => 0,
    }
}

// Unlike with an effect on characteristics, it doesn't matter when they came.
// [CR 611.2c, 613.11]
#[test]
fn falter() {
    let mut s = Scenario::new()
        .battlefield(A, "Runeclaw Bear; 2 Mountain")
        .battlefield(B, "Hill Giant; Wind Drake; 2 Forest")
        .hand(A, "Falter")
        .define(
            r#"[(name: "Ambush", mana_cost: "{0}", types: [Instant], abilities: [Spell(effects: [
                Create(token: New(types: [Creature], subtypes: ["Wolf"], power: N(2), toughness: N(2))),
            ])])]"#,
        )
        .hand(B, "Ambush")
        .library(A, "3 Forest")
        .library(B, "3 Forest")
        .start(A, PrecombatMain);
    s.cast_and_resolve(A, "Falter").cast_and_resolve(B, "Ambush");
    s.attack(&["Runeclaw Bear"]).to(DeclareBlockers);
    assert_eq!(s.can_block("Hill Giant"), [""; 0]);
    assert_eq!(s.can_block("Wolf Token"), [""; 0]);
    assert_eq!(s.can_block("Wind Drake"), ["Runeclaw Bear"]);
    s.block(&[]).to_turn(A, PrecombatMain);
    s.attack(&["Runeclaw Bear"]).to(DeclareBlockers);
    assert_eq!(s.can_block("Hill Giant"), ["Runeclaw Bear"]);
}

// Only the opponents of the one who cast it, and only this turn. What is on the stack
// already isn't affected. [CR 101.2, 613.11, 611.2a]
#[test]
fn silence() {
    let mut s = Scenario::new()
        .battlefield(A, "2 Plains; Forest")
        .battlefield(B, "4 Forest")
        .hand(A, "Silence; Giant Growth")
        .hand(B, "2 Giant Growth")
        .battlefield(B, "Runeclaw Bear")
        .library(B, "3 Forest")
        .start(A, PrecombatMain);
    s.cast_at(B, "Giant Growth", "Runeclaw Bear");
    s.cast(A, "Silence").resolve();
    s.priority(A);
    assert!(s.offers("Giant Growth"));
    s.priority(B);
    assert!(!s.offers("Giant Growth"));
    s.resolve();
    assert_eq!(s.game.chars(s.permanent("Runeclaw Bear")).power, Some(5));
    s.to_turn(B, Upkeep).priority(B);
    assert!(s.offers("Giant Growth"));
}

// Two of them add up, and it is over with the turn.
// [CR 305.2, 305.2a, 305.2b, 611.2a, 613.11]
#[test]
fn explore() {
    let mut s = Scenario::new()
        .battlefield(A, "4 Forest")
        .hand(A, "2 Explore; 6 Island")
        .library(A, "9 Forest")
        .library(B, "9 Forest")
        .start(A, PrecombatMain);
    s.play_land(A, "Island");
    assert!(!s.offers("Island"));
    s.cast_and_resolve(A, "Explore");
    s.play_land(A, "Island");
    assert!(!s.offers("Island"));
    s.cast_and_resolve(A, "Explore");
    s.play_land(A, "Island");
    assert!(!s.offers("Island"));
    s.to_turn(A, PrecombatMain).play_land(A, "Island");
    assert!(!s.offers("Island"));
}

// Effects on the size of a hand apply in the order of their timestamps.
// [CR 402.2, 514.1, 613.11, 107.1b]
#[test]
fn hand_sizes() {
    let two = r#"[
        (name: "Two Cards", mana_cost: "{0}", types: [Artifact], abilities: [
            HandSize(who: You, to: Is(N(2))),
        ]),
    ]"#;
    let discarded = |there: &str, theirs: &str, cast: &[&str]| {
        let hand = cast.iter().map(|c| format!("; {c}")).collect::<String>();
        let mut s = Scenario::new()
            .define(two)
            .battlefield(A, &format!("9 Island; {there}"))
            .battlefield(B, theirs)
            .hand(A, &format!("9 Forest{hand}"))
            .library(B, "3 Forest")
            .start(A, PrecombatMain);
        for c in cast {
            s.cast_and_resolve(A, c);
        }
        discards(&mut s)
    };
    assert_eq!(discarded("", "", &[]), 2);
    assert_eq!(discarded("Spellbook", "", &[]), 0);
    assert_eq!(discarded("Thought Devourer", "", &[]), 6);
    assert_eq!(discarded("Gnat Miser", "2 Gnat Miser", &[]), 4);
    assert_eq!(discarded("Thought Devourer", "", &["Spellbook"]), 0);
    assert_eq!(discarded("Spellbook", "", &["Thought Devourer"]), 0);
    assert_eq!(discarded("Spellbook", "", &["Two Cards"]), 7);
    assert_eq!(discarded("Two Cards", "", &["Spellbook"]), 0);
    assert_eq!(discarded("Thought Devourer", "", &["Two Cards"]), 7);
    // Less than none is none.
    assert_eq!(discarded("Two Cards", "", &["Thought Devourer"]), 9);
}

// [CR 402.2, 611.2a, 500.4]
#[test]
fn enter_the_infinite() {
    let mut s = Scenario::new()
        .battlefield(A, "12 Island")
        .hand(A, "Enter the Infinite")
        .library(A, "12 Forest; Swamp")
        .library(B, "3 Forest")
        .start(A, PrecombatMain);
    s.cast(A, "Enter the Infinite").pass().pass().select(&["Swamp"]);
    assert_eq!(s.names(A, Zone::Hand).len(), 12);
    assert_eq!(s.names(A, Zone::Library), ["Swamp"]);
    s.to_turn(B, PrecombatMain).to_turn(A, PrecombatMain);
    assert_eq!(discards(&mut s), 6);
}

// It waits for a creature spell, applies to that one alone, and not to any cast before
// it. [CR 601.2a, 611.2f]
#[test]
fn insist() {
    let start = || {
        Scenario::new()
            .battlefield(A, "9 Forest")
            .battlefield(B, "9 Island")
            .hand(A, "Insist; 2 Runeclaw Bear; Giant Growth")
            .hand(B, "3 Counterspell")
            .battlefield(B, "Wind Drake")
            .library(A, "9 Forest")
            .library(B, "9 Forest")
            .start(A, PrecombatMain)
    };
    let mut s = start();
    s.cast_and_resolve(A, "Insist");
    s.cast_at(A, "Giant Growth", "Wind Drake");
    s.cast_at(B, "Counterspell", "Giant Growth").resolve();
    assert_eq!(s.stack(), [""; 0]);
    s.cast(A, "Runeclaw Bear");
    s.cast_at(B, "Counterspell", "Runeclaw Bear").resolve();
    assert_eq!(s.stack(), ["Runeclaw Bear"]);
    s.resolve().cast(A, "Runeclaw Bear");
    s.cast_at(B, "Counterspell", "Runeclaw Bear").resolve();
    assert_eq!(s.stack(), [""; 0]);
    assert_eq!(s.names(A, Zone::Battlefield).iter().filter(|n| *n == "Runeclaw Bear").count(), 1);
    // Not after this turn.
    let mut s = start();
    s.cast_and_resolve(A, "Insist").to_turn(A, PrecombatMain).cast(A, "Runeclaw Bear");
    s.cast_at(B, "Counterspell", "Runeclaw Bear").resolve();
    assert_eq!(s.stack(), [""; 0]);
}

// [CR 601.3b, 611.2f]
#[test]
fn quicken() {
    let mut s = Scenario::new()
        .battlefield(A, "3 Island; 4 Forest")
        .hand(A, "Quicken; 2 Explore")
        .library(A, "9 Forest")
        .start(A, Upkeep);
    assert!(!s.offers("Explore"));
    s.cast_and_resolve(A, "Quicken");
    assert!(s.offers("Explore"));
    s.cast_and_resolve(A, "Explore");
    assert!(!s.offers("Explore"));
}

// The number is settled when the ability resolves, and the lower cost counts when it
// comes to whether the spell can be cast at all. [CR 601.2f, 611.2d, 611.2f, 613.11]
#[test]
fn kaza() {
    let mut s = Scenario::new()
        .battlefield(A, "Kaza, Roil Chaser; Prodigal Sorcerer; Mountain")
        .define(
            r#"[(name: "Lava Spike Test", mana_cost: "{2}{R}", types: [Sorcery], abilities: [
                Spell(effects: [LoseLife(who: Opponents, amount: N(3))]),
            ])]"#,
        )
        .hand(A, "2 Lava Spike Test; Prodigal Pyromancer")
        .start(A, PrecombatMain);
    assert!(!s.offers("Lava Spike Test"));
    s.activate("Kaza, Roil Chaser").resolve();
    assert!(s.offers("Lava Spike Test"));
    assert!(!s.offers("Prodigal Pyromancer"));
    s.cast_and_resolve(A, "Lava Spike Test");
    assert_eq!(s.life(B), 17);
    assert!(!s.offers("Lava Spike Test"));
}

// An effect on the characteristics of the next spell applies as it is put on the stack,
// so what looks at the spell as it is cast sees it. [CR 601.2a, 611.2f]
#[test]
fn the_next_spell_is_black() {
    let mut s = Scenario::new()
        .define(
            r#"[
                (name: "Dye", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
                    NextSpell(what: [Type(Creature)], does: [Colors(colors: [Black])]),
                ])]),
                (name: "Watcher", types: [Enchantment], abilities: [Triggered(
                    when: Casts(who: You, what: [Color(Black)]),
                    body: (effects: [GainLife(who: You, amount: N(1))]),
                )]),
            ]"#,
        )
        .battlefield(A, "Watcher; 4 Forest")
        .hand(A, "Dye; 2 Runeclaw Bear")
        .start(A, PrecombatMain);
    s.cast_and_resolve(A, "Dye");
    let colors = |s: &Play, o| s.game.chars(o).colors.iter().collect::<Vec<_>>();
    assert_eq!(colors(&s, s.find(Zone::Hand, A, "Runeclaw Bear")), [Color::Green]);
    s.cast(A, "Runeclaw Bear");
    assert_eq!(s.stack().len(), 2);
    s.resolve().resolve();
    // The permanent is still black. [CR 400.7a]
    assert_eq!(colors(&s, s.permanent("Runeclaw Bear")), [Color::Black]);
    s.cast(A, "Runeclaw Bear");
    assert_eq!(s.stack().len(), 1);
    assert_eq!(s.life(A), 21);
}

// "That creature is a black Zombie in addition to its other colors and types": it enters
// that way. With "becomes", it would only be one afterward. [CR 611.2e]
#[test]
fn rise_from_the_grave() {
    let cards = r#"[
        (name: "Mourner", types: [Enchantment], abilities: [Triggered(
            when: Moves(what: [Subtype("Zombie"), Color(Black)], to: Battlefield),
            body: (effects: [GainLife(who: You, amount: N(1))]),
        )]),
        (name: "Late Zombie", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(
            targets: [(what: [Type(Creature), In(Graveyard)])],
            effects: [
                Move(what: Target(0), to: Battlefield, slot: "it"),
                Lasting(what: Slot("it"), does: [
                    Colors(colors: [Black], keep: true),
                    Subtypes(types: ["Zombie"], keep: true),
                ], until: Forever),
            ],
        )]),
    ]"#;
    for (spell, life) in [("Rise from the Grave", 21), ("Late Zombie", 20)] {
        let mut s = Scenario::new()
            .define(cards)
            .battlefield(A, "Mourner; 5 Swamp")
            .graveyard(B, "Serra Angel")
            .hand(A, spell)
            .start(A, PrecombatMain);
        s.cast_at(A, spell, "Serra Angel").resolve();
        let c = s.game.chars(s.permanent("Serra Angel"));
        assert_eq!(c.colors.iter().collect::<Vec<_>>(), [Color::White, Color::Black]);
        assert_eq!(c.subtypes.len(), 2);
        assert!(c.has(Keyword::Flying));
        while !s.stack().is_empty() {
            s.resolve();
        }
        assert_eq!(s.life(A), life, "{spell}");
    }
}
