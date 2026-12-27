//! What reading the cards again left in doubt: what was done "this way", targets that have to fit
//! together as they are checked again, what a spell could target, and "since your last turn".

use Step::*;
use mtg_cards::scenario::*;

const CARDS: &str = r#"[
  (name: "Small", types: [Creature], power: 1, toughness: 1),
  (name: "Other Small", types: [Creature], power: 1, toughness: 1),
  (name: "Large", types: [Creature], power: 5, toughness: 5),
  (name: "Watcher", types: [Creature], power: 1, toughness: 1, abilities: [
    Triggered(when: Targeted(what: [This], by: [Spell]),
      only_if: Exists([Type(Creature), Other, ControlledBy(You), CouldTarget(TriggeringOther)]),
      body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Shield", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [Regenerate(Target(0))])]),
  (name: "Guard", mana_cost: "{0}", types: [Enchantment], subtypes: ["Aura"], abilities: [
    Enchant([Type(Creature)]), Keyword(UmbraArmor)]),
  (name: "Wrath", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
    Destroy(All([Type(Creature)])), ThisWay("gone"),
    GainLife(who: You, amount: Count(Slot("gone")))])]),
  (name: "Bury", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
    Move(what: All([Type(Creature)]), to: Graveyard), ThisWay("gone"),
    GainLife(who: You, amount: Count(Slot("gone")))])]),
  (name: "No Graves", types: [Enchantment], abilities: [
    Replace(would: Move(what: [Named("Small")], to: Graveyard), does: [To(zone: Exile)])]),
  (name: "Both", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(
    targets: [(what: [Type(Creature)], min: N(2), max: N(2), together: [SamePlayer])],
    effects: [Destroy(Target(0))])]),
  (name: "Take", mana_cost: "{0}", types: [Instant], abilities: [Spell(
    targets: [(what: [Type(Creature)])], effects: [
      Lasting(what: Target(0), does: [Control(You)], until: Forever)])]),
  (name: "Shoot", mana_cost: "{0}", types: [Instant], abilities: [Spell(
    targets: [(what: [Type(Creature)])], effects: [Destroy(Target(0))])]),
  (name: "Weaken", mana_cost: "{0}", types: [Instant], abilities: [Spell(
    targets: [(what: [Type(Creature), Power(Le, N(2))])], effects: [Tap(Target(0))])]),
  (name: "Marauder", mana_cost: "{0}", types: [Creature], power: 1, toughness: 1, abilities: [
    Static(what: [This, In(Stack)], zone: Stack,
      only_if: Compare(Count(All([In(Graveyard), OwnedBy(You)])), Ge, N(1)),
      does: [Gain([Keyword(Cascade)])])]),
  (name: "Peace", types: [Artifact], abilities: [Activated(cost: [], body: (effects: [
    If(cond: Compare(HowOften(when: Damage(source: [], to: [Among(You)], combat: true),
        during: SinceYourLastTurn), Eq, N(0)),
      then: [GainLife(who: You, amount: N(10))])]))]),
]"#;

fn scene() -> Scenario {
    Scenario::new().define(CARDS)
}

// What regenerates isn't destroyed, nor is what an Aura with umbra armor saves.
// [CR 614.6, 701.8b, 701.19a, 702.89a]
#[test]
fn destroyed_this_way() {
    let s = scene().battlefield(A, "Small; Large; Watcher").hand(A, "Shield; Guard; Wrath");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Shield", "Large").resolve();
    s.cast(A, "Wrath");
    let mut t = s.clone();
    s.resolve();
    assert_eq!((s.life(A), s.names(A, Zone::Battlefield)), (22, vec!["Large".to_string()]));
    t.resolve();
    assert_eq!(t.life(A), 22);

    let s = scene().battlefield(A, "Small; Large").hand(A, "Guard; Wrath");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Guard", "Large").resolve();
    s.cast(A, "Wrath").resolve();
    assert_eq!((s.life(A), s.names(A, Zone::Battlefield)), (21, vec!["Large".to_string()]));
}
// It is destroyed wherever it goes then, but it isn't put into a graveyard. [CR 614.6]
#[test]
fn it_went_elsewhere() {
    for (spell, life) in [("Wrath", 22), ("Bury", 21)] {
        let s = scene().battlefield(A, "Small; Large; No Graves").hand(A, spell);
        let mut s = s.start(A, PrecombatMain);
        s.cast(A, spell).resolve();
        assert_eq!((s.life(A), s.names(A, Zone::Exile).len()), (life, 1), "{spell}");
    }
}
// Neither of two creatures "controlled by the same player" is a legal target once they aren't,
// but one is if the other one is gone. [CR 608.2b]
#[test]
fn not_controlled_by_the_same_player_any_more() {
    for (response, left) in [("Take", 2), ("Shoot", 0), ("Weaken", 0)] {
        let s = scene().battlefield(B, "Small; Other Small").hand(A, "Both; Take; Shoot; Weaken");
        let mut s = s.start(A, PrecombatMain);
        s.begin_cast(A, "Both").target(&["Small"]).target(&["Other Small"]).pay();
        s.cast_at(A, response, "Small").resolve().resolve();
        let there = [A, B].map(|p| s.names(p, Zone::Battlefield).len());
        assert_eq!(there.iter().sum::<usize>(), left, "{response}");
    }
}
// A creature with power 5 is none that a spell for creatures with power 2 or less could target.
// [CR 115.1, 603.4, 707.10d]
#[test]
fn what_that_spell_could_target() {
    for (other, spell, life) in
        [("Small", "Weaken", 21), ("Large", "Weaken", 20), ("Large", "Shoot", 21)]
    {
        let s = scene().battlefield(A, &format!("Watcher; {other}")).hand(A, spell);
        let mut s = s.start(A, PrecombatMain);
        s.cast_at(A, spell, "Watcher").resolve();
        assert_eq!(s.life(A), life, "{other}, {spell}");
    }
}
// What happened during that turn doesn't count, all turns after it do. [CR 608.2i]
#[test]
fn since_your_last_turn() {
    let s = Scenario::of(3).define(CARDS).battlefield(A, "Peace").battlefield(B, "Small");
    let s = [A, B, C].into_iter().fold(s, |s, p| s.library(p, "9 Forest"));
    let mut s = s.start(A, PrecombatMain);
    s.activate("Peace").resolve();
    assert_eq!(s.life(A), 30);
    s.to_turn(B, PrecombatMain);
    s.attack_at(&[("Small", "A")]).to(PostcombatMain);
    assert_eq!(s.life(A), 29);
    s.to_turn(C, PrecombatMain);
    s.to_turn(A, PrecombatMain).activate("Peace").resolve();
    assert_eq!(s.life(A), 29);
    s.to_turn(B, PrecombatMain);
    s.to_turn(A, PrecombatMain).activate("Peace").resolve();
    assert_eq!(s.life(A), 39);
}
// The spell is what it says as it becomes cast, so that cascade triggers. [CR 601.2i, 702.85a]
#[test]
fn a_spell_that_gives_itself_cascade() {
    for (yard, stack) in [("", 1), ("Small", 2)] {
        let s = scene().graveyard(A, yard).hand(A, "Marauder").library(A, "3 Small");
        let mut s = s.start(A, PrecombatMain);
        s.cast(A, "Marauder");
        assert_eq!(s.stack().len(), stack, "{yard}");
    }
}
