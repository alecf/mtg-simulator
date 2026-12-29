//! Paying for those who leave it to the engine, and counting turns as players do. What is best to
//! tap is a judgment: see `docs/DECISIONS.md`.

use Step::*;
use mtg_cards::scenario::*;
use mtg_engine::types::ObjId;

const CARDS: &str = r#"[
  (name: "Signet", types: [Artifact], abilities: [
    Activated(cost: [Mana("{1}"), Tap], body: (effects: [AddMana([White, Blue])]))]),
  (name: "Two Blue", mana_cost: "{U}{U}", types: [Sorcery], abilities: [Spell(effects: [])]),
  (name: "One", mana_cost: "{1}", types: [Artifact]),
  (name: "Tap Five", mana_cost: "{0}", types: [Sorcery], abilities: [
    AdditionalCost([Mana("{G}"), TapUntapped(what: [Type(Creature)])]), Spell(effects: [])]),
  (name: "Elf", types: [Creature], power: 1, toughness: 1, abilities: [
    Activated(cost: [Tap], body: (effects: [AddMana([Green])]))]),
  (name: "Filter", types: [Land], abilities: [
    Activated(cost: [Mana("{B/R}"), Tap], body: (effects: [AddMana([Black, Red])]))]),
  (name: "Hot Spring", types: [Land], abilities: [
    Activated(cost: [Tap], body: (effects: [AddMana([Red]), LoseLife(who: You, amount: N(1))]))]),
  (name: "Both", mana_cost: "{B}{R}", types: [Artifact]),
  (name: "Either", mana_cost: "{W/U}{W/U}", types: [Artifact]),
  (name: "Red One", mana_cost: "{R}", types: [Artifact]),
  (name: "Hurry", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [ExtraTurn(who: You)])]),
]"#;

fn scene() -> Scenario {
    Scenario::new().define(CARDS).library(A, "9 Plains").library(B, "9 Plains")
}

/// Cast this and let the engine pay. What is tapped then, in order.
fn pays(field: &str, hand: &str, card: &str) -> Vec<String> {
    let mut s = scene().battlefield(A, field).hand(A, hand).start(A, PrecombatMain);
    s.begin_cast(A, card);
    while let Some(a) = s.game.autotap() {
        s.answer(a);
    }
    assert_eq!(s.stack(), [card], "{:?}", s.game.decision());
    let is_tapped = |o: &&ObjId| s.game.object(**o).unwrap().tapped;
    let tapped = s.game.battlefield().iter().filter(is_tapped);
    let mut tapped: Vec<_> = tapped.map(|o| s.name(*o)).collect();
    tapped.sort();
    tapped
}

// The Signet needs the mana that nothing else can use, whatever is in hand. [CR 601.2g, 605.3a]
#[test]
fn mana_for_making_mana() {
    assert_eq!(
        pays("Signet; Forest; Island", "Two Blue", "Two Blue"),
        ["Forest", "Island", "Signet"]
    );
    assert_eq!(pays("Signet; Forest; Island", "One", "One"), ["Forest"]);
}

// The mana for an ability can be hybrid as well, and what isn't simple can be the last source left.
// [CR 107.4e, 601.2b]
#[test]
fn hybrid_symbols() {
    assert_eq!(pays("Filter; Mountain", "Both", "Both"), ["Filter", "Mountain"]);
    assert_eq!(pays("Plains; Island", "Either", "Either"), ["Island", "Plains"]);
    // The Island is left for the other card.
    assert_eq!(pays("Plains; Plains; Island; Island", "Either; Two Blue", "Either"), ["Plains"; 2]);
    assert_eq!(pays("Hot Spring", "Red One", "Red One"), ["Hot Spring"]);
    assert_eq!(pays("Hot Spring; Mountain", "Red One", "Red One"), ["Mountain"]);
}

// A creature that has to be tapped for the cost itself makes no mana for it. [CR 601.2h]
#[test]
fn what_the_rest_of_the_cost_needs() {
    assert_eq!(pays("Elf; Forest", "Tap Five", "Tap Five"), ["Elf", "Forest"]);
    assert_eq!(pays("Elf; Elf", "Tap Five", "Tap Five"), ["Elf", "Elf"]);
}

// Asked about anything else, it has no answer.
#[test]
fn only_about_paying() {
    let s = scene().battlefield(A, "Forest").start(A, PrecombatMain);
    assert_eq!(s.game.autotap(), None);
}

// Extra turns belong to the round they are in. [CR 500.7]
#[test]
fn rounds() {
    let mut s = scene().hand(A, "Hurry").start(A, PrecombatMain);
    let now = |s: &Play| {
        let o = s.game.observe(A);
        (o.round, o.extra_turn)
    };
    let (first, _) = now(&s);
    s.cast_and_resolve(A, "Hurry");
    s.to(End);
    s.to_turn(A, Upkeep);
    assert_eq!(now(&s), (first, true));
    s.to_turn(B, Upkeep);
    let there = now(&s);
    assert!(!there.1);
    s.to_turn(A, Upkeep);
    s.to_turn(B, Upkeep);
    assert_eq!(now(&s), (there.0 + 1, false));
}
// The colorless mana is for the Bog, its green mana for the Elf, and that makes the red mana.
// [CR 601.2g, 605.3a, 605.3b]
#[test]
fn filters_that_pay_for_each_other() {
    let more = r#"[
      (name: "Rock", types: [Land], abilities: [
        Activated(cost: [Tap], body: (effects: [AddMana([Colorless])]))]),
      (name: "Bog", types: [Land], abilities: [
        Activated(cost: [Mana("{1}"), Tap], body: (effects: [AddMana([Black, Green])]))]),
      (name: "Nomad", types: [Creature], power: 2, toughness: 2, abilities: [
        Activated(cost: [Mana("{1}{G}")], body: (effects: [AddManaOf(choices: AnyColor)]))]),
      (name: "House", types: [Land], abilities: [
        Activated(cost: [Tap], body: (effects: [AddMana([Colorless])])),
        Activated(cost: [Mana("{U}{B}"), Tap], body: (effects: [Mill(who: You, count: N(1))]))]),
      (name: "Cavern", types: [Land], abilities: [
        Activated(cost: [Tap], body: (effects: [If(cond: Is(This, [HasCounter("luck")]),
          then: [AddManaOf(choices: AnyColor)], or_else: [AddMana([Colorless])])]))]),
      (name: "Labyrinth", types: [Land], abilities: [
        Activated(cost: [Tap], body: (effects: [If(cond: Is(All([In(Exile), Among(Linked("exiled"))]), []),
          then: [AddMana([Colorless, Colorless])], or_else: [AddMana([Colorless])])])),
        Activated(cost: [Tap], body: (effects: [Move(what: All([In(Exile), Among(Linked("exiled"))]), to: Hand)]))]),
      (name: "Three Colors", mana_cost: "{1}{U}{R}{W}", types: [Artifact]),
    ]"#;
    for rest in [
        "3 Rock",
        "2 Rock",
        "2 Rock; House",
        "2 Rock; Cavern",
        "2 Rock; Labyrinth",
        "Labyrinth; Cavern; House",
        "Cavern; House",
    ] {
        for tapped_before in [false, true] {
            let field = format!("Island; Plains; Bog; Nomad; {rest}");
            let s = scene().define(more).battlefield(A, &field).hand(A, "Three Colors");
            let mut s = s.start(A, PrecombatMain);
            if tapped_before {
                s.activate("Island");
            }
            s.begin_cast(A, "Three Colors");
            while let Some(a) = s.game.autotap() {
                s.answer(a);
            }
            let d = s.decision().reason;
            assert_eq!((s.stack().len(), d), (1, Reason::Priority), "{rest}, {tapped_before}");
        }
    }
}

// Mana abilities that pay for each other, each begun during the one before, take as much to save each,
// not twice as much as the last; and each can still be taken back by itself. [CR 605.3a, 734.1]
#[test]
fn many_mana_abilities_at_once() {
    let mut s = scene().battlefield(A, "12 Signet; Plains").hand(A, "One").start(A, PrecombatMain);
    s.begin_cast(A, "One");
    let size = |s: &Play| serde_json::to_string(&s.game).unwrap().len();
    let mut seen = vec![(s.game.observe(A), size(&s))];
    for i in 1..=12 {
        s.activate(&format!("Signet#{i}"));
        seen.push((s.game.observe(A), size(&s)));
    }
    let grew: Vec<_> = seen.windows(2).map(|w| w[1].1 - w[0].1).collect();
    assert!(grew[11] < grew[1] * 3 / 2, "{grew:?}");
    // Nothing is there to pay with, so the last one is undone, then the one before it. The same in a
    // game that has been saved and loaded.
    let loaded = serde_json::from_str(&serde_json::to_string(&s.game).unwrap()).unwrap();
    let played = std::mem::replace(&mut s.game, loaded);
    for game in [None, Some(played)] {
        if let Some(game) = game {
            s.game = game;
        }
        for (then, _) in seen.iter().rev() {
            assert_eq!(s.game.observe(A), *then);
            s.choose(Choice::Pay);
        }
        s.expects(A, Reason::Priority);
        assert_eq!(s.names(A, Zone::Hand), ["One"]);
    }
}

// What pays for "double the amount of each type of unspent mana you have" is what that isn't about,
// so with mana in the pool the player says which. [CR 601.2g, 602.2b, 701.10f]
#[test]
fn paying_for_the_doubling_of_mana() {
    let double = |c: &str| format!("AddManaOf(choices: These([{c}]), count: Unspent({c}, You))");
    let cube = format!(
        r#"[(name: "Cube", types: [Artifact], abilities: [
             Activated(cost: [Mana("{{1}}"), Tap], body: (effects: [{}, {}]))])]"#,
        double("Red"),
        double("Green")
    );
    let s =
        || scene().define(&cube).battlefield(A, "Cube; Mountain; Forest").start(A, PrecombatMain);
    // With nothing in the pool, there is nothing to choose yet.
    let mut one = s();
    one.activate("Cube");
    assert!(one.game.autotap().is_some());

    let mut s = s();
    s.activate("Mountain").activate("Cube").expects(A, Reason::ManaAbilities);
    assert_eq!(s.game.autotap(), None);
    s.activate("Forest");
    if s.decision().reason == Reason::ManaAbilities {
        s.choose(Choice::Pay);
    }
    s.expects(A, Reason::SpendMana);
    assert_eq!(s.game.autotap(), None);
    let green = |c: &&Choice| matches!(c, Choice::Spend { kind: ManaType::Green, .. });
    let green = *s.options().iter().find(green).unwrap();
    s.choose(green);
    assert_eq!(s.mana(A), [ManaType::Red, ManaType::Red]);
}

// Whoever pays by itself doesn't turn red mana into red mana for ever. [CR 601.2g, 605.3a]
#[test]
fn no_going_in_circles() {
    let filter = r#"[
      (name: "Filter Elf", types: [Creature], power: 1, toughness: 1, abilities: [
        Activated(cost: [Mana("{1}")], body: (effects: [AddManaOf(choices: These([Red, White]))]))]),
      (name: "Three Red", mana_cost: "{R}{R}{R}", types: [Sorcery], abilities: [
        Spell(effects: [])])]"#;
    let field = "Filter Elf; Mountain; 2 Plains";
    let s = scene().define(filter).battlefield(A, field).hand(A, "Three Red");
    let mut s = s.start(A, PrecombatMain);
    s.begin_cast(A, "Three Red");
    let mut answers = 0;
    while let Some(a) = s.game.autotap() {
        s.answer(a);
        answers += 1;
        assert!(answers < 30, "{:?}", s.game.decision());
    }
    assert_eq!(s.stack(), ["Three Red"]);
    assert_eq!(s.expects(A, Reason::Priority).mana(A), []);
}

const CHEST: &str = r#"[
  (name: "Chest", types: [Artifact], abilities: [
    Activated(cost: [Tap, Sacrifice(what: [This])], body: (effects: [AddManaOf(choices: AnyColor)]))]),
  (name: "Tomb", types: [Land], abilities: [
    Activated(cost: [Tap], body: (effects: [AddMana([Colorless, Colorless]), LoseLife(who: You, amount: N(2))]))]),
  (name: "Citadel", types: [Land], abilities: [
    Activated(cost: [Tap], body: (effects: [AddManaOf(choices: AnyColor), LoseLife(who: You, amount: N(5))]))]),
  (name: "Two", mana_cost: "{2}", types: [Artifact]),
  (name: "Gold", mana_cost: "{W}{U}", types: [Artifact]),
]"#;

/// What was sacrificed to pay, of a player with so much life.
fn gives_up(field: &str, card: &str, life: i32) -> Vec<String> {
    let s = scene().define(CHEST).battlefield(A, field).hand(A, card).life(A, life);
    let mut s = s.start(A, PrecombatMain);
    s.begin_cast(A, card);
    while let Some(a) = s.game.autotap() {
        s.answer(a);
    }
    assert_eq!(s.stack(), [card], "{:?}", s.game.decision());
    s.names(A, Zone::Graveyard)
}

// What can be used only once is kept as long as anything else can pay, also if that costs life, or
// takes an ability that costs mana itself. [CR 601.2g, 605.3a]
#[test]
fn treasures_are_kept_for_later() {
    let none: [&str; 0] = [];
    for (field, card) in [
        ("Mountain; Chest", "Red One"),
        ("Tomb; 2 Chest", "Two"),
        ("Citadel; Chest", "Red One"),
        ("2 Hot Spring; 2 Chest", "Two"),
        ("Signet; Mountain; 2 Chest", "Gold"),
        ("Filter; Mountain; 2 Chest", "Both"),
        ("Filter; Citadel; 2 Chest", "Both"),
    ] {
        assert_eq!(gives_up(field, card, 20), none, "{field}");
    }
    assert_eq!(gives_up("Mountain; 2 Chest", "Two", 20), ["Chest"], "one is needed");
    assert_eq!(gives_up("Signet; 2 Chest", "Gold", 20).len(), 1, "one for both colors");
    assert_eq!(gives_up("Tomb; 2 Chest", "Two", 2), ["Chest", "Chest"], "that would be the end");
}
