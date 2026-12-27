//! What triggered abilities remember about their events, and other details that nothing
//! else would notice if they went wrong. The cards are invented, each to show one thing.

use Step::*;
use mtg_cards::scenario::*;

/// "Watcher", an enchantment of A's, and "Trick", a free instant in A's hand.
fn setup(watcher: &str, trick: &str) -> Scenario {
    Scenario::new()
        .define(&format!(
            r#"[
                (name: "Watcher", mana_cost: "{{0}}", types: [Enchantment],
                 abilities: [{watcher}]),
                (name: "Trick", mana_cost: "{{0}}", types: [Instant], abilities: [{trick}]),
            ]"#
        ))
        .hand(A, "Trick")
        .library(A, "9 Island")
        .library(B, "9 Forest")
}
fn when(when: &str, effects: &str) -> String {
    format!("Triggered(when: {when}, body: (effects: [{effects}]))")
}

// Who it happened to, and how much. [CR 603.2, 603.2e, 120.9, 122.6, 701.21, 701.23]
#[test]
fn the_player_and_the_amount() {
    let that_many = "LoseLife(who: TriggeringPlayer, amount: TriggeringAmount)";
    let three = "LoseLife(who: TriggeringPlayer, amount: N(3))";
    let trigger = |w: &str, effect: &str, trick: &str| {
        let trick = format!("Spell(effects: [{trick}])");
        let mut s = setup(&when(w, effect), &trick)
            .battlefield(A, "Watcher")
            .battlefield(B, "Memnite")
            .start(A, PrecombatMain);
        s.cast(A, "Trick").pass().pass();
        if s.decision().reason == Reason::Search {
            let any = s.candidates()[0].clone();
            s.select(&[&any]);
        }
        let triggered = !s.stack().is_empty();
        if triggered {
            s.resolve();
        }
        (triggered, s.life(A), s.life(B))
    };
    let creature = "[Type(Creature)]";
    let sacrificed = |who| format!("Sacrifices(who: {who}, what: {creature})");
    let sacrifice = "Sacrifice(who: Opponents, what: [Type(Creature)])";
    assert_eq!(trigger(&sacrificed("Players"), three, sacrifice), (true, 20, 17));
    assert_eq!(trigger(&sacrificed("You"), three, sacrifice), (false, 20, 20));
    let destroy = "Destroy(All([Type(Creature)]))";
    assert_eq!(trigger(&sacrificed("Players"), three, destroy), (false, 20, 20));

    let poison = |n| format!(r#"PutCounters(kind: "poison", on: Opponents, count: {n})"#);
    let put = "CountersPut(what: [Player])";
    assert_eq!(trigger(put, that_many, &poison("N(2)")), (true, 20, 18));
    assert_eq!(trigger(put, three, &poison("N(0)")), (false, 20, 20), "none were put");

    let damage = |only| format!("Damage(source: [], to: [Player], combat_only: {only})");
    let burn = "Damage(to: Opponents, amount: N(2))";
    assert_eq!(trigger(&damage(false), that_many, burn), (true, 20, 16));
    assert_eq!(trigger(&damage(true), that_many, burn), (false, 20, 18));

    let gain = "GainLife(who: Opponents, amount: N(5))";
    assert_eq!(trigger("GainsLife(who: Opponents)", that_many, gain), (true, 20, 20));
    assert_eq!(trigger("GainsLife(who: You)", that_many, gain), (false, 20, 25));
    let draw = "Draw(who: Opponents)";
    assert_eq!(trigger("Draws(who: Opponents)", three, draw), (true, 20, 17));
    assert_eq!(trigger("Draws(who: You)", three, draw), (false, 20, 20));
    let shuffle = "Shuffle(who: Opponents)";
    assert_eq!(trigger("Shuffles(who: Players)", three, shuffle), (true, 20, 17));

    let search = |more| format!(r#"Search(who: Opponents, slot: "it", {more})"#);
    let players = "Searches(who: Players)";
    assert_eq!(trigger(players, three, &search("")), (true, 20, 17));
    assert_eq!(trigger("Searches(who: You)", three, &search("")), (false, 20, 20));
    let of_other = r#"Search(who: You, of: Some(Opponents), slot: "it")"#;
    assert_eq!(trigger(players, three, of_other), (false, 20, 20), "their library, not own");
    let graveyard = search("zones: [Graveyard]");
    assert_eq!(trigger(players, three, &graveyard), (false, 20, 20));
}

// Combat damage is damage, too. [CR 120.2, 510.2]
#[test]
fn combat_damage_triggers_both_kinds() {
    for only in [true, false] {
        let w = when(
            &format!("Damage(source: [Type(Creature)], to: [Player], combat_only: {only})"),
            "GainLife(who: You, amount: TriggeringAmount)",
        );
        let mut s = setup(&w, "").battlefield(A, "Watcher; Hill Giant").start(A, BeginCombat);
        s.attack(&["Hill Giant"]).to(CombatDamage).resolve();
        assert_eq!((s.life(A), s.life(B)), (23, 17));
    }
}

// Which object it was about, and what did it. [CR 603.2, 601.2c, 115.1, 122.6]
#[test]
fn the_objects_involved() {
    let trigger = |w: &str, effect: &str, trick: &str| {
        let trick = format!("Spell(targets: [(what: [AnyTarget])], effects: [{trick}])");
        let mut s = setup(&when(w, effect), &trick)
            .battlefield(A, "Watcher")
            .battlefield(B, "Craw Wurm; Memnite")
            .start(A, PrecombatMain);
        s.cast_at(A, "Trick", "Craw Wurm").resolve();
        while !s.stack().is_empty() {
            s.resolve();
        }
        s.names(B, Zone::Graveyard)
    };
    let put = r#"PutCounters(kind: "charge", on: Target(0))"#;
    let creature = "[Type(Creature)]";
    let on = format!("CountersPut(what: {creature})");
    assert_eq!(trigger(&on, "Destroy(Triggering)", put), ["Craw Wurm"]);
    let damaged = format!("Damage(source: [], to: {creature})");
    let burn = "Damage(to: Target(0), amount: N(1))";
    assert_eq!(trigger(&damaged, "Destroy(TriggeringOther)", burn), ["Craw Wurm"]);
    // Countering what targets it.
    let targeted = format!("Targeted(what: {creature})");
    let destroy = "Destroy(Target(0))";
    assert!(trigger(&targeted, "Counter(TriggeringOther)", destroy).is_empty());
    assert_eq!(trigger(&targeted, "Tap(Triggering)", destroy), ["Craw Wurm"]);
}

// A player is targeted. [CR 601.2c, 115.1]
#[test]
fn a_player_becomes_the_target() {
    let w = when("Targeted(what: [Player])", "LoseLife(who: TriggeringPlayer, amount: N(3))");
    let trick =
        "Spell(targets: [(what: [Player])], effects: [GainLife(who: Target(0), amount: N(1))])";
    let mut s = setup(&w, trick).battlefield(A, "Watcher").start(A, PrecombatMain);
    s.cast_at(A, "Trick", "B").resolve();
    assert_eq!((s.life(A), s.life(B)), (20, 17));
}

// "When the second counter is put": once, and not when there are two already.
// [CR 122.7]
#[test]
fn the_nth_counter() {
    let run = |had: &str, count: u32| {
        let w = when(
            r#"CountersPut(kind: Some("charge"), what: [Type(Creature)], nth: Some(2))"#,
            "GainLife(who: You, amount: N(1))",
        );
        let put = format!(
            r#"Spell(effects: [PutCounters(kind: "charge", count: N({count}), on: All([Type(Creature)]))])"#
        );
        let mut s = setup(&w, &put)
            .battlefield(A, &format!("Watcher; Memnite{had}"))
            .start(A, PrecombatMain);
        s.cast(A, "Trick").resolve();
        !s.stack().is_empty()
    };
    assert!(!run("", 1) && run("", 2) && run("", 3));
    assert!(run(" (1 charge)", 1) && run(" (1 charge)", 2));
    assert!(!run(" (2 charge)", 1) && !run(" (3 charge)", 1));
}

// "One or more" adds up what happened at the same time. [CR 603.2c]
#[test]
fn one_or_more() {
    let run = |theirs: &str| {
        let w = "Triggered(when: CountersPut(what: [Type(Creature)]), together: true, body: (
            effects: [GainLife(who: You, amount: N(1)),
                      LoseLife(who: Opponents, amount: TriggeringAmount),
                      Tap(Triggering)]))";
        let put = r#"Spell(effects: [PutCounters(kind: "charge", count: N(2), on: All([Type(Creature)]))])"#;
        let mut s =
            setup(w, put).battlefield(A, "Watcher").battlefield(B, theirs).start(A, PrecombatMain);
        s.cast(A, "Trick").resolve().resolve();
        assert!(s.stack().is_empty());
        let tapped =
            s.game.battlefield().iter().filter(|o| s.game.object(**o).unwrap().tapped).count();
        (s.life(A), s.life(B), tapped)
    };
    assert_eq!(run("Memnite"), (21, 18, 1));
    assert_eq!(run("Memnite; Hill Giant"), (21, 16, 2));
    assert_eq!(run("Memnite; Hill Giant; Craw Wurm"), (21, 14, 3));
}

// "This ability triggers only twice each turn." [CR 603.2h]
#[test]
fn a_limited_number_of_times_each_turn() {
    let w = "Triggered(when: Draws(who: You), per_turn: Some(2), body: (
        effects: [GainLife(who: You, amount: N(1))]))";
    let draw = "Spell(effects: [Draw(who: You, count: N(4))])";
    let mut s = setup(w, draw).battlefield(A, "Watcher").start(A, PrecombatMain);
    s.cast(A, "Trick").pass().pass().trigger("Watcher");
    assert_eq!(s.stack().len(), 2);
    s.resolve().resolve().to_turn(B, Upkeep).to_turn(A, PrecombatMain);
    assert_eq!(s.life(A), 23, "and again on another turn");
}

// "For the first time each turn" is about what came before, however much happens at once.
// [CR 603.2, 608.2i]
#[test]
fn the_first_time_each_turn() {
    let first = "Compare(HowOften(when: GainsLife(who: You), during: Earlier), Eq, N(0))";
    let w = format!(
        "Triggered(when: GainsLife(who: You), provided: {first}, per_turn: 1,
         body: (effects: [LoseLife(who: Opponents, amount: N(5))]))"
    );
    let gain = "Spell(effects: [GainLife(who: You, amount: N(1))])";
    let mut s = setup(&w, gain).battlefield(A, "Watcher").hand(A, "Trick").start(A, PrecombatMain);
    for _ in 0..2 {
        s.cast(A, "Trick").pass().pass();
        while !s.stack().is_empty() {
            s.resolve();
        }
    }
    assert_eq!((s.life(A), s.life(B)), (22, 15));
}

// How many cards somebody has, and how many counters. [CR 122.1, 402.3, 404.1]
#[test]
fn a_player_with_so_many() {
    let run = |cond: &str| {
        let w = when(
            "GainsLife(who: You)",
            &format!("If(cond: {cond}, then: [LoseLife(who: Opponents, amount: N(5))])"),
        );
        let trick = "Spell(effects: [
            PutCounters(kind: \"poison\", count: N(3), on: Opponents),
            GainLife(who: You, amount: N(1))])";
        let mut s = setup(&w, trick).battlefield(A, "Watcher").hand(B, "2 Forest");
        s = s.graveyard(B, "8 Forest");
        let mut s = s.start(A, PrecombatMain);
        s.cast(A, "Trick").pass().pass();
        while !s.stack().is_empty() {
            s.resolve();
        }
        s.life(B) == 15
    };
    assert!(run("Exists([Opponent, HasCards(Hand, Eq, N(2))])"));
    assert!(!run("Exists([Opponent, HasCards(Hand, Le, HandSize(You))])"));
    assert!(run("Exists([Opponent, HasCards(Graveyard, Ge, N(8))])"));
    assert!(!run("Is(You, [HasCards(Graveyard, Ge, N(8))])"));
    assert!(run("Exists([Opponent, CounterCount(\"poison\", Ge, N(3))])"));
    assert!(!run("Exists([Opponent, CounterCount(\"poison\", Ge, N(4))])"));
    assert!(!run("Is(You, [CounterCount(\"poison\", Ge, N(1))])"));
}

// "Your second card each turn" is part of the event, so another card doesn't undo it.
// [CR 603.2, 603.4]
#[test]
fn what_is_so_only_as_it_triggers() {
    let run = |how: &str| {
        let w = format!(
            "Triggered(when: Draws(who: You), {how}: Compare(HowOften(when: Draws(who: You)), Eq,
             N(2)), body: (effects: [GainLife(who: You, amount: N(1))]))"
        );
        let draw = "Spell(effects: [Draw(who: You, count: N(3))])";
        let mut s = setup(&w, draw).battlefield(A, "Watcher").start(A, PrecombatMain);
        s.cast(A, "Trick").pass().pass();
        let n = s.stack().len();
        s.resolve();
        (n, s.life(A))
    };
    assert_eq!(run("provided"), (1, 21));
    assert_eq!(run("only_if"), (1, 20), "an \"if\" is asked again");
}

// ---- Before or after ----

// From a hidden zone to a hand: the card as it is there. [CR 603.6, 603.10a, 400.7]
#[test]
fn the_card_that_was_drawn() {
    let w = when(
        "Moves(what: [OwnedBy(You)], from: Some(Library), to: Some(Hand))",
        "Move(what: Triggering, to: Graveyard)",
    );
    let mut s = setup(&w, "Spell(effects: [Draw(who: You)])")
        .battlefield(A, "Watcher")
        .start(A, PrecombatMain);
    s.cast(A, "Trick").resolve().resolve();
    assert_eq!(s.names(A, Zone::Hand), Vec::<String>::new());
    assert_eq!(s.names(A, Zone::Graveyard), ["Trick", "Island"]);
}

// From a public zone to a hand or library: as it was before, so the ability works
// although the card is in a hidden zone when it triggers. [CR 603.10a]
#[test]
fn a_spell_returned_to_its_owners_hand() {
    for to in ["Hand", "Library"] {
        let mut s = Scenario::new()
            .define(&format!(
                r#"[
                    (name: "Echo", mana_cost: "{{0}}", types: [Instant], abilities: [
                        Spell(effects: [Draw(who: You)]),
                        Triggered(zone: Stack, body: (effects: [GainLife(who: You, amount: N(2))]),
                            when: Moves(what: [This], from: Some(Stack), to: Some({to}))),
                    ]),
                    (name: "Trick", mana_cost: "{{0}}", types: [Instant], abilities: [
                        Spell(targets: [(what: [In(Stack), Spell])],
                              effects: [Move(what: Target(0), to: {to})]),
                    ]),
                ]"#
            ))
            .hand(A, "Echo; Trick")
            .start(A, PrecombatMain);
        s.cast(A, "Echo").cast_at(A, "Trick", "Echo").resolve().resolve();
        assert_eq!(s.life(A), 22, "{to}");
    }
}

// X is that of the spell only for the permanent it became. [CR 107.3m]
#[test]
fn x_of_a_permanent_that_entered() {
    let mut s = Scenario::new()
        .define(
            r#"[(name: "Swelling", mana_cost: "{X}", types: [Enchantment], abilities: [
                Triggered(when: Moves(to: Some(Battlefield)),
                          body: (effects: [GainLife(who: You, amount: Sum([N(1), X]))])),
            ])]"#,
        )
        .hand(A, "Swelling; Memnite")
        .battlefield(A, "2 Forest")
        .start(A, PrecombatMain);
    s.begin_cast(A, "Swelling").x(2).pay().resolve().resolve();
    assert_eq!(s.life(A), 23);
    s.cast(A, "Memnite").resolve().resolve();
    assert_eq!(s.life(A), 24, "X is 0 for others");
}

// What a delayed trigger waits for can depend on what its spell noted. [CR 603.7c]
#[test]
fn a_delayed_trigger_about_that_creature() {
    let trick = r#"Spell(targets: [(what: [Type(Creature)])], effects: [
        Note(what: Target(0), slot: "it"),
        Delayed(this_turn: true, ability: (
            when: Moves(what: [Among(Slot("it"))], from: Some(Battlefield), to: Some(Graveyard)),
            body: (effects: [GainLife(who: You, amount: N(4))]))),
    ])"#;
    for (dies, life) in [("Memnite", 24), ("Goblin Piker", 20)] {
        let mut s = setup("", trick)
            .hand(A, "Shock")
            .battlefield(A, "Mountain; Memnite; Goblin Piker")
            .start(A, PrecombatMain);
        s.cast_at(A, "Trick", "Memnite").resolve();
        s.cast_at(A, "Shock", dies).resolve();
        if !s.stack().is_empty() {
            s.resolve();
        }
        assert_eq!(s.life(A), life, "{dies}");
    }
}

// Two permanents with the same state trigger don't get in each other's way. [CR 603.8]
#[test]
fn state_triggers_of_two_permanents() {
    let w = when("State(Exists([Type(Creature)]))", "Destroy(All([Type(Creature)]))");
    let trick = r#"Spell(effects: [Create(token: New(
        types: [Creature], subtypes: ["Goblin"], power: N(1), toughness: N(1)))])"#;
    let mut s = setup(&w, trick).battlefield(A, "2 Watcher").start(A, PrecombatMain);
    s.cast(A, "Trick").pass().pass();
    assert_eq!(s.decision().reason, Reason::TriggerOrder);
}

// ---- Effects ----

// [CR 401.1, 400.7]
#[test]
fn to_the_bottom_of_a_library() {
    for bottom in [true, false] {
        let trick = format!(
            "Spell(targets: [(what: [Type(Creature)])],
                   effects: [Move(what: Target(0), to: Library, bottom: {bottom})])"
        );
        let mut s = setup("", &trick)
            .battlefield(B, "Memnite")
            .library(B, "2 Forest")
            .start(A, PrecombatMain);
        s.cast_at(A, "Trick", "Memnite").resolve();
        // From the bottom up.
        let names = s.names(B, Zone::Library);
        let at = names.iter().position(|n| n == "Memnite").unwrap();
        assert_eq!(at, if bottom { 0 } else { names.len() - 1 });
    }
}

// Without anything to enchant, only the Aura stays. [CR 303.4i]
#[test]
fn an_aura_with_nothing_to_enchant() {
    let trick = r#"Spell(effects: [
        Move(what: All([In(Graveyard), OwnedBy(You)]), to: Battlefield, attached: Some(Slot("none"))),
    ])"#;
    let mut s = setup("", trick).graveyard(A, "Memnite; Lure").start(A, PrecombatMain);
    s.cast(A, "Trick").resolve();
    assert_eq!(s.names(A, Zone::Battlefield), ["Memnite"]);
    assert_eq!(s.names(A, Zone::Graveyard), ["Lure", "Trick"]);
}

// Something that isn't on the battlefield any more doesn't get counters, and nothing
// triggers. [CR 122.1, 400.7]
#[test]
fn counters_on_something_that_is_gone() {
    let w = when("CountersPut(what: [])", "GainLife(who: You, amount: N(1))");
    let trick = r#"Spell(targets: [(what: [Type(Creature)])], effects: [
        Destroy(Target(0)), PutCounters(kind: "charge", on: Target(0)),
    ])"#;
    let mut s = setup(&w, trick).battlefield(A, "Watcher; Memnite").start(A, PrecombatMain);
    s.cast_at(A, "Trick", "Memnite").resolve();
    assert!(s.stack().is_empty());
}

// An optional effect that isn't "only once each turn" can be done each time.
// [CR 603.2h, 603.5]
#[test]
fn once_each_turn_or_not() {
    for (once, life) in [(true, 21), (false, 22)] {
        let w = format!(
            "Triggered(when: Draws(who: You), do_once: {once}, body: (
                effects: [May(then: [GainLife(who: You, amount: N(1))])]))"
        );
        let draw = "Spell(effects: [Draw(who: You, count: N(2))])";
        let mut s = setup(&w, draw).battlefield(A, "Watcher").start(A, PrecombatMain);
        s.cast(A, "Trick").pass().pass().trigger("Watcher");
        s.pass().pass().yes_no(A, Reason::May, true);
        s.pass().pass();
        if !once {
            s.yes_no(A, Reason::May, true);
        }
        assert_eq!(s.life(A), life);
    }
}

// X and what was noted are the same for "when you do". [CR 603.12, 107.3a]
#[test]
fn when_you_do_remembers() {
    let mut s = Scenario::new()
        .define(
            r#"[(name: "Trick", mana_cost: "{X}", types: [Sorcery], abilities: [
                Spell(targets: [(what: [Type(Creature)])], effects: [
                    Note(what: Target(0), slot: "it"),
                    Reflexive(body: (effects: [
                        GainLife(who: You, amount: X), Destroy(Slot("it")),
                    ])),
                ]),
            ])]"#,
        )
        .hand(A, "Trick")
        .battlefield(A, "2 Forest; Memnite")
        .start(A, PrecombatMain);
    s.begin_cast(A, "Trick").x(2).target(&["Memnite"]).pay().resolve().resolve();
    assert_eq!(s.life(A), 22);
    assert!(s.names(A, Zone::Graveyard).contains(&"Memnite".into()));
}

// "You may pay {X}", when X is that of the spell. [CR 107.3a, 118.12]
#[test]
fn paying_the_x_of_the_spell() {
    let mut s = Scenario::new()
        .define(
            r#"[(name: "Trick", mana_cost: "{X}", types: [Sorcery], abilities: [
                Spell(effects: [
                    MayPay(cost: [Mana("{X}")], then: [GainLife(who: You, amount: N(1))]),
                ]),
            ])]"#,
        )
        .hand(A, "2 Trick")
        .battlefield(A, "5 Forest")
        .start(A, PrecombatMain);
    s.begin_cast(A, "Trick").x(2).pay().pass().pass();
    s.yes_no(A, Reason::MayPay, true).pay();
    assert_eq!(s.life(A), 21);
    let tapped = (1..=5).filter(|n| s.tapped(&format!("Forest#{n}"))).count();
    assert_eq!(tapped, 4);
    // One land is left, so with X = 1 there is nothing to pay with afterwards.
    s.begin_cast(A, "Trick").x(1).pay().resolve();
    assert_eq!(s.life(A), 21);
}

// ---- Searching ----

// One card in all, from either zone: with one that fits in each, it is a choice.
// [CR 701.23a, 701.23b]
#[test]
fn searching_two_zones_for_one_card() {
    let trick = r#"Spell(effects: [
        Search(zones: [Graveyard, Library], what: [Type(Creature)], slot: "it"),
        Move(what: Slot("it"), to: Hand),
    ])"#;
    for card in ["Memnite", "Hill Giant"] {
        let mut s = Scenario::new();
        s = s.define(&format!(
            r#"[(name: "Trick", mana_cost: "{{0}}", types: [Instant], abilities: [{trick}])]"#
        ));
        let mut s = s
            .hand(A, "Trick")
            .graveyard(A, "Memnite")
            .library(A, "Hill Giant; Forest")
            .start(A, PrecombatMain);
        s.cast(A, "Trick").pass().pass().expects(A, Reason::Search);
        s.select(&[card]);
        assert_eq!(s.names(A, Zone::Hand), [card]);
    }
}

// The real one. Only while searching one's own library. [CR 608.2g, 701.23]
#[test]
fn panglacial_wurm() {
    let start = |search: &str| {
        let trick = format!(r#"Spell(effects: [Search(slot: "it", {search})])"#);
        let mut s = Scenario::new()
            .define(&format!(
                r#"[(name: "Trick", mana_cost: "{{0}}", types: [Instant], abilities: [{trick}])]"#
            ))
            .hand(A, "Trick")
            .graveyard(A, "Memnite")
            .library(A, "Panglacial Wurm; Forest; Island")
            .library(B, "Panglacial Wurm; Forest")
            .battlefield(A, "7 Forest")
            .start(A, PrecombatMain);
        s.cast(A, "Trick").pass().pass();
        s
    };
    let mut s = start("what: [Type(Land)]");
    s.expects(A, Reason::CastNow);
    assert_eq!(s.candidates(), ["Panglacial Wurm"]);
    let mut theirs = start("of: Some(Opponents), what: [Type(Land)]");
    theirs.expects(A, Reason::Search);
    let graveyard = start("zones: [Graveyard]");
    assert_ne!(graveyard.decision().reason, Reason::CastNow);
}

// ---- Copies and targets ----

// The one who copies an opponent's ability chooses for themself. [CR 707.10, 115.7d]
#[test]
fn copying_an_opponents_ability() {
    let mut s = Scenario::new()
        .define(
            r#"[
                (name: "Trick", mana_cost: "{0}", types: [Instant], abilities: [
                    Spell(targets: [(what: [In(Stack), ActivatedAbility])],
                          effects: [Copy(what: Target(0), new_targets: true)]),
                ]),
                (name: "Tower", types: [Artifact], abilities: [
                    Activated(cost: [Tap], body: (
                        targets: [(what: [Type(Creature), Not(ControlledBy(You))])],
                        effects: [Destroy(Target(0))])),
                ]),
            ]"#,
        )
        .hand(A, "Trick")
        .battlefield(A, "Memnite")
        .battlefield(B, "Tower; Hill Giant; Craw Wurm")
        .start(B, PrecombatMain);
    s.activate("Tower").target(&["Memnite"]).priority(A);
    s.cast_at(A, "Trick", "Tower ability").pass().pass().expects(A, Reason::NewTargets);
    let mut can = s.candidates();
    can.sort();
    // Its old target may stay although it couldn't be chosen now.
    assert_eq!(can, ["Craw Wurm", "Hill Giant", "Memnite"]);
    s.target(&["Craw Wurm"]).resolve();
    assert_eq!(s.names(B, Zone::Graveyard), ["Craw Wurm"]);
}

// Only what wasn't a target before becomes one. [CR 115.7, 603.2]
#[test]
fn becoming_a_target_by_a_change() {
    let w = when("Targeted(what: [Type(Creature)])", "Tap(Triggering)");
    let mut s = Scenario::new()
        .define(&format!(
            r#"[
                (name: "Watcher", types: [Enchantment], abilities: [{w}]),
                (name: "Pair", mana_cost: "{{0}}", types: [Instant], abilities: [
                    Spell(targets: [(what: [Type(Creature)]), (what: [Type(Creature)])],
                          effects: [GainLife(who: You, amount: N(1))]),
                ]),
                (name: "Trick", mana_cost: "{{0}}", types: [Instant], abilities: [
                    Spell(targets: [(what: [In(Stack), Spell])],
                          effects: [ChangeTargets(what: Target(0), how: One)]),
                ]),
            ]"#
        ))
        .hand(A, "Pair; Trick")
        .battlefield(A, "Watcher; Memnite; Hill Giant; Craw Wurm")
        .start(A, PrecombatMain);
    s.begin_cast(A, "Pair").target(&["Memnite"]).target(&["Hill Giant"]);
    s.expects(A, Reason::TriggerOrder);
    s.trigger("Watcher").resolve().resolve();
    s.cast_at(A, "Trick", "Pair").pass().pass().expects(A, Reason::WhichTarget);
    let first = s.options()[0];
    s.choose(first).target(&["Craw Wurm"]);
    assert_eq!(s.stack().len(), 2, "one trigger, not two: {:?}", s.stack());
    assert!(!s.tapped("Craw Wurm"));
    s.resolve();
    assert!(s.tapped("Craw Wurm"), "it is the new target that triggered it");
}

// A player who couldn't be followed by a legal second target can't be chosen.
// [CR 115.7a, 115.7d]
#[test]
fn new_targets_that_depend_on_each_other() {
    let mut s = Scenario::new()
        .define(
            r#"[
                (name: "Pair", mana_cost: "{0}", types: [Instant], abilities: [
                    Spell(
                        targets: [(what: [Player]),
                                  (what: [Type(Creature), ControlledBy(Target(0))])],
                        effects: [Destroy(Target(1))],
                    ),
                ]),
                (name: "Trick", mana_cost: "{0}", types: [Instant], abilities: [
                    Spell(targets: [(what: [In(Stack), Spell])],
                          effects: [ChangeTargets(what: Target(0), how: New)]),
                ]),
            ]"#,
        )
        .hand(A, "Pair; Trick")
        .battlefield(B, "Memnite; Hill Giant")
        .start(A, PrecombatMain);
    s.begin_cast(A, "Pair").target(&["B"]).target(&["Memnite"]);
    s.cast_at(A, "Trick", "Pair").pass().pass().expects(A, Reason::NewTargets);
    let mut can = s.candidates();
    can.sort();
    assert_eq!(can, ["Hill Giant", "Memnite"], "A controls no creature");
    s.target(&["Hill Giant"]).resolve();
    assert_eq!(s.names(B, Zone::Graveyard), ["Hill Giant"]);
}

// ---- What players see ----

// [CR 405.1, 113.7]
#[test]
fn the_source_of_an_ability_on_the_stack() {
    let mut s = Scenario::new().battlefield(A, "Millstone; 2 Forest").start(A, PrecombatMain);
    s.activate("Millstone").target(&["B"]).pay();
    let source = s.permanent("Millstone");
    let seen = s.game.observe(B).stack[0].announced.clone().unwrap();
    assert_eq!(seen.source, Some(source));
}
