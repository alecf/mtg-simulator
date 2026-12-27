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
