//! What was wrong when all cards were read again: which spells are kicked, what isn't a spell, what
//! costs less, and what counts though it is gone.

use Step::*;
use mtg_cards::scenario::*;

const CARDS: &str = r#"[
  (name: "Blade", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [Destroy(Target(0))])]),
  (name: "Wind", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Destroy(All([Type(Creature), ControlledBy(Opponents)]))])]),
  (name: "Small", types: [Creature], power: 1, toughness: 1),
  (name: "Middle", types: [Creature], power: 2, toughness: 2),
  (name: "Large", types: [Creature], power: 3, toughness: 3),
  // Mana for kicked spells.
  (name: "Druid", types: [Land], abilities: [
    Activated(cost: [Tap], body: (effects: [
      AddManaOf(choices: These([Green]), count: N(2), only: [Cast([PaidFor("Kicker")])])]))]),
  (name: "Many Kicks", mana_cost: "{G}", types: [Creature], power: 2, toughness: 2, abilities: [
    Named(word: Multikicker, cost: [Mana("{1}")])]),
  (name: "Two Kicks", mana_cost: "{G}", types: [Creature], power: 2, toughness: 2, abilities: [
    Named(word: Kicker, cost: [Mana("{1}")], name: "{1} kicker"),
    Named(word: Kicker, cost: [Mana("{1}{W}")], name: "{1}{W} kicker")]),
  // Spells and abilities.
  (name: "Foliage", types: [Enchantment], abilities: [
    Cant(what: BeTargeted(what: [Type(Creature)], from: [Spell]))]),
  (name: "Leveler", mana_cost: "{0}", types: [Artifact], abilities: [
    Triggered(when: Casts(who: You, what: [This]), zone: Stack, body: (
      targets: [(what: [Type(Creature)], min: N(0))], effects: [Destroy(Target(0))]))]),
  // Buyback.
  (name: "Again And Again", mana_cost: "{3}{R}", types: [Sorcery], abilities: [
    Named(word: Buyback, cost: [Life(N(3))]), Spell(effects: [GainLife(who: You, amount: N(1))])]),
  (name: "For Three", mana_cost: "{1}{R}", types: [Sorcery], abilities: [
    Named(word: Buyback, cost: [Mana("{3}")]), Spell(effects: [GainLife(who: You, amount: N(1))])]),
  (name: "Crystal", types: [Artifact], abilities: [
    CostChange(of: Spells(paid: "Buyback"), by: Less(mana: "{2}"))]),
  // Those that convoked it.
  (name: "Imperious", mana_cost: "{G}{G}", types: [Creature], power: 1, toughness: 1, abilities: [
    Keyword(Convoke),
    Replace(would: Enter(), does: [Counters(kind: "+1/+1", count: Times(2, Count(PaidWith("Convoke"))))])]),
  (name: "Green One", types: [Creature], color_indicator: [Green], power: 1, toughness: 1),
  // The greatest of them.
  (name: "Hunter", types: [Enchantment], abilities: [
    Triggered(when: Moves(what: [Type(Creature), ControlledBy(Opponents)], from: Battlefield, to: Graveyard),
      provided: Compare(Power(Triggering), Ge, Highest(Power, All([Type(Creature), ControlledBy(Controller(Triggering))]))),
      body: (effects: [Draw(who: You, count: N(1))]))]),
  // Damage at the same time.
  (name: "Both", mana_cost: "{0}", types: [Sorcery], abilities: [Keyword(Lifelink),
    Spell(targets: [(what: [Type(Creature)]), (what: [Opponent])], effects: [
      Damage(to: Target(0), amount: N(2), and: [(Target(1), N(1))])])]),
  (name: "Glad", types: [Enchantment], abilities: [
    Triggered(when: GainsLife(who: You), body: (effects: [Draw(who: You, count: N(1))]))]),
  // No counter at all.
  (name: "None", types: [Enchantment], abilities: [
    Replace(would: PutCounters(on: [Named("Large")]), does: [Amount(N(0))])]),
  (name: "Put", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
    PutCounters(kind: "+1/+1", on: All([Type(Creature)])), ThisWay("on"),
    GainLife(who: You, amount: Count(Slot("on")))])]),
]"#;

fn scene() -> Scenario {
    Scenario::new().define(CARDS)
}
/// Pay the first optional cost that is offered so many times, and no other.
fn extra(s: &mut Play, times: usize) {
    for _ in 0..times {
        s.expects(A, Reason::OptionalCosts);
        let c = s.options()[0];
        s.choose(c);
    }
    if s.decision().reason == Reason::OptionalCosts {
        s.choose(Choice::Done);
    }
}

// A multikicker cost is a kicker cost, and a spell with two kicker costs is kicked if one of them is
// paid. [CR 702.33c, 702.33d, 106.6]
#[test]
fn whatever_kicks_it() {
    for spell in ["Many Kicks", "Two Kicks"] {
        let s = scene().battlefield(A, "Druid").hand(A, spell).start(A, PrecombatMain);
        assert!(s.offers(spell), "{spell}");
        let mut s = s;
        s.begin_cast(A, spell);
        extra(&mut s, 1);
        s.pay();
        assert_eq!(s.stack(), [spell]);
    }
}
// The source of the ability is a spell, but it is the ability that has the target. [CR 112.1, 113.7, 115.1]
#[test]
fn an_ability_of_a_spell_is_no_spell() {
    let s = scene().battlefield(A, "Foliage").battlefield(B, "Small").hand(A, "Leveler; Blade");
    let mut s = s.start(A, PrecombatMain);
    assert!(!s.offers("Blade"));
    s.cast(A, "Leveler").target(&["Small"]).resolve();
    assert_eq!(s.names(B, Zone::Graveyard), ["Small"]);
}
// It takes from what is paid for buyback, and there only from generic mana. [CR 118.7, 118.7a, 702.27a]
#[test]
fn buyback_costs_less() {
    for (spell, lands, can) in [
        ("Again And Again", 3, false),
        ("Again And Again", 4, true),
        ("For Three", 2, false),
        ("For Three", 3, true),
    ] {
        let s = scene().battlefield(A, "Crystal").battlefield(A, &format!("{lands} Mountain"));
        let mut s = s.hand(A, spell).start(A, PrecombatMain);
        let cheap = lands >= if spell == "For Three" { 2 } else { 4 };
        assert_eq!(s.offers(spell), cheap, "{spell} for {lands}");
        if !cheap {
            continue;
        }
        s.begin_cast(A, spell);
        assert_eq!(s.decision().reason == Reason::OptionalCosts, can, "{spell} for {lands}");
        if can {
            extra(&mut s, 1);
            s.pay().resolve();
            assert_eq!(s.names(A, Zone::Hand), [spell]);
            let tapped = (1..=lands).filter(|n| s.tapped(&format!("Mountain#{n}"))).count();
            assert_eq!(tapped, lands, "{spell}");
        }
    }
}
// Two Crystals take no more than there is. [CR 118.7a]
#[test]
fn buyback_costs_no_less_than_nothing() {
    let s = scene().battlefield(A, "2 Crystal; 2 Mountain").hand(A, "For Three");
    let mut s = s.start(A, PrecombatMain);
    s.begin_cast(A, "For Three");
    extra(&mut s, 1);
    s.pay().resolve();
    assert!(s.tapped("Mountain#1") && s.tapped("Mountain#2"));
    assert_eq!(s.names(A, Zone::Hand), ["For Three"]);
}
// It looks back to how it was cast. [CR 608.2i, 702.51c]
#[test]
fn what_convoked_it_is_gone() {
    let s = scene().battlefield(A, "2 Green One").hand(A, "Imperious").hand(B, "Blade");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Imperious").pass();
    let first = Answer::Select(vec![one_of(&s)]);
    s.begin_cast(B, "Blade").answer(first).pay();
    s.resolve().resolve();
    assert_eq!(s.game.chars(s.permanent("Imperious")).power, Some(5));
}
/// One of the creatures that `A` has.
fn one_of(s: &Play) -> Entity {
    Entity::Object(s.game.zone(Zone::Battlefield, A)[0])
}
// What left at the same time is compared as it was. [CR 603.10a]
#[test]
fn the_greatest_of_those_that_died() {
    for (theirs, drawn) in [("Large; Middle", 1), ("2 Middle; Small", 2), ("Small", 1)] {
        let s = scene().battlefield(A, "Hunter").battlefield(B, theirs).hand(A, "Wind");
        let mut s = s.library(A, "9 Forest").start(A, PrecombatMain);
        s.cast(A, "Wind").resolve();
        // Two that trigger at once are put in order.
        while s.decision().reason == Reason::TriggerOrder {
            let first = s.options()[0];
            s.choose(first);
        }
        s.to(PostcombatMain);
        assert_eq!(s.names(A, Zone::Hand).len(), drawn, "{theirs}");
    }
    // Something greater stays.
    let s = scene().battlefield(A, "Hunter").battlefield(B, "Large; Middle").hand(A, "Blade");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Blade", "Middle").resolve();
    assert!(s.stack().is_empty());
}
// One source, one instruction, one event: life is gained once. [CR 120.3f, 702.15e, 608.2e]
#[test]
fn damage_to_both_at_once() {
    let s = scene().battlefield(A, "Glad").battlefield(B, "Large").hand(A, "Both");
    let mut s = s.library(A, "9 Forest").start(A, PrecombatMain);
    s.cast(A, "Both").target(&["Large"]).target(&["B"]).pay().resolve();
    assert_eq!((s.life(A), s.life(B), s.damage("Large")), (23, 19, 2));
    assert_eq!(s.stack().len(), 1);
}
// A counter that was replaced with none was not put on it. [CR 614.6]
#[test]
fn no_counter_was_put_on_it() {
    let s = scene().battlefield(A, "None; Large; Small").hand(A, "Put").start(A, PrecombatMain);
    let mut s = s;
    s.cast(A, "Put").resolve();
    assert_eq!(s.life(A), 21);
}
