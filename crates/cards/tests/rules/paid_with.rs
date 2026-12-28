//! What costs are paid with: costs that are something a player does, what is known afterwards of
//! what was paid, and mana that is only for some costs.

use Step::*;
use mtg_cards::scenario::*;

const CARDS: &str = r#"[
  (name: "Bear", mana_cost: "{G}", types: [Creature], power: 2, toughness: 2),
  (name: "Roller", types: [Creature], power: 1, toughness: 1, abilities: [
    Activated(cost: [Do(does: [RollDice(sides: 8, slot: "roll")])],
      body: (effects: [GainLife(who: You, amount: Stored("roll"))]))]),
  (name: "Herald", types: [Creature], power: 1, toughness: 1, abilities: [
    Named(word: CumulativeUpkeep, cost: [Do(
      does: [Choose(from: [Type(Land), Not(ControlledBy(You))], slot: "it"),
        Lasting(what: Slot("it"), does: [Control(You)], until: Forever)],
      needs: [Type(Land), Not(ControlledBy(You))], uses_up: true)])]),
  (name: "Fallen", types: [Creature], power: 3, toughness: 5, abilities: [
    Named(word: CumulativeUpkeep, cost: [Mana("{1}")]),
    Triggered(when: UpkeepPaid(what: [This], paid: true),
      body: (effects: [GainLife(who: You, amount: TriggeringMana([Black, Red]))])),
    Triggered(when: UpkeepPaid(what: [This], paid: false),
      body: (effects: [LoseLife(who: You, amount: Counters("age", This))]))]),
  (name: "Fall", types: [Land], abilities: [
    Activated(cost: [Tap], body: (effects: [AddManaOf(choices: These([Blue]), only: [Upkeep])]))]),
  (name: "Warden", types: [Creature], power: 1, toughness: 9, abilities: [
    Named(word: Ward, cost: [Do(does: [PutCounters(kind: "poison", count: N(5), on: You)])])]),
  (name: "Poke", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [Destroy(Target(0))])]),
  (name: "Altar", types: [Artifact], abilities: [
    Activated(cost: [Life(N(3)), Sacrifice(what: [Type(Creature)])], body: (effects: [GainLife(who: You, amount: N(0))]))]),
  (name: "Sign", types: [Enchantment], abilities: [
    Triggered(when: Activates(who: You), only_if: Compare(PaidOn(TriggeringOther, Sacrificed), Ge, N(1)),
      body: (effects: [LoseLife(who: Opponents, amount: PaidOn(TriggeringOther, Life))]))]),
  (name: "Epic", types: [Artifact], abilities: [
    Activated(cost: [Mana("{4}")], instead: [Type(Creature), Untapped, ControlledBy(You)],
      body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Dusk", mana_cost: "{1}", supertypes: [Legendary], types: [Creature], power: 5, toughness: 5,
    abilities: [CommanderTax([Life(N(2))])]),
  (name: "Echoing", types: [Creature], power: 1, toughness: 1, abilities: [
    Named(word: Echo, cost: [Mana("{9}")])]),
  (name: "Free", types: [Enchantment], abilities: [
    MayPayEcho(of: [Type(Creature), ControlledBy(You)], cost: [Mana("{0}")])]),
  (name: "Rhox", mana_cost: "{9}", types: [Creature], power: 5, toughness: 4, abilities: [
    AlternativeCost(cost: [Mana("{W}")], name: "treasured", only_from: [Subtype("Treasure")])]),
  (name: "Drone", types: [Creature], power: 1, toughness: 1, abilities: [
    Activated(cost: [Tap], body: (effects: [AddManaOf(choices: These([Colorless]), only: [ForColorless])]))]),
  (name: "Void", mana_cost: "{1}{C}", types: [Artifact]),
  (name: "Stone", mana_cost: "{1}", types: [Artifact]),
  (name: "Drought", types: [Enchantment], abilities: [
    CostChange(of: Abilities(), by: More([Life(N(1))]), times: ActivationSymbols([Black]))]),
  (name: "Shade", types: [Creature], power: 1, toughness: 1, abilities: [
    Activated(cost: [Mana("{B}{B}")], body: (effects: [GainLife(who: You, amount: N(0))]))]),
  (name: "Explorer", types: [Creature], power: 2, toughness: 4, abilities: [
    Activated(cost: [UntapTapped(what: [Type(Land), ControlledBy(Opponents)])],
      body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Cache", types: [Artifact], abilities: [
    Activated(cost: [RemoveCounters(kinds: ["charge"])], anybody: true,
      body: (effects: [GainLife(who: You, amount: N(1))]))]),
]"#;

fn scene() -> Scenario {
    Scenario::new().define(CARDS).library(A, "9 Forest").library(B, "9 Forest")
}

// What it finds out is known to the ability. [CR 118.1, 602.2b]
#[test]
fn a_die_rolled_as_a_cost() {
    let mut s = scene().battlefield(A, "Roller").start(A, PrecombatMain);
    s.dice(8, &[6]).activate("Roller");
    assert_eq!(s.life(A), 20);
    s.pass().pass();
    assert_eq!(s.life(A), 26);
}

// Another land for each age counter, and without enough of them it can't be paid. [CR 118.3, 702.24a]
#[test]
fn a_land_for_each_age_counter() {
    for (lands, stays) in [("2 Island", true), ("Island", false)] {
        let s = scene().battlefield(A, "Herald (1 age)").battlefield(B, lands);
        let mut s = s.start(A, Untap);
        s.pass().pass();
        if stays {
            s.yes_no(A, Reason::MayPay, true);
            s.expects(A, Reason::ChooseObjects).select(&["Island#1"]);
            s.expects(A, Reason::ChooseObjects).select(&["Island"]);
        }
        assert_eq!(s.names(A, Zone::Battlefield).contains(&"Herald".to_string()), stays);
        assert_eq!(s.names(B, Zone::Battlefield).len(), usize::from(!stays));
    }
}

// Whether it was paid, and with what mana, which can be for nothing else. [CR 106.6, 702.24a]
#[test]
fn cumulative_upkeep_is_paid_or_not() {
    let s = scene().battlefield(A, "Fallen (1 age); Swamp; Fall");
    let mut s = s.start(A, Untap);
    s.pass().pass().yes_no(A, Reason::MayPay, true).pay();
    s.pass().pass();
    assert_eq!(s.life(A), 21);
    let mut s = scene().battlefield(A, "Fallen (1 age); Swamp; Fall").start(A, Untap);
    s.pass().pass().yes_no(A, Reason::MayPay, false);
    s.pass().pass();
    assert_eq!(s.life(A), 18);
    // Not for a spell.
    let s = scene().battlefield(A, "Fall").hand(A, "Stone").start(A, PrecombatMain);
    assert!(!s.offers("Stone"));
}

// Whoever pays does it. [CR 702.21a]
#[test]
fn ward_for_poison_counters() {
    let mut s = scene().battlefield(B, "Warden").hand(A, "Poke").start(A, PrecombatMain);
    s.cast_at(A, "Poke", "Warden").pass().pass().yes_no(A, Reason::MayPay, true);
    s.pass().pass();
    assert!(s.names(B, Zone::Battlefield).is_empty());
    let poison = |p: PlayerId| s.game.player(p).counters.values().sum::<u32>();
    assert_eq!((poison(A), poison(B)), (5, 0));
}

// "If one or more permanents were sacrificed to activate it", "that much life". [CR 602.2b]
#[test]
fn what_an_activation_was_paid_with() {
    let mut s = scene().battlefield(A, "Altar; Sign; Bear; Roller").start(A, PrecombatMain);
    s.activate("Altar").select(&["Bear"]);
    s.pass().pass();
    assert_eq!((s.life(A), s.life(B)), (17, 17));
    s.pass().pass();
    s.activate("Roller");
    assert_eq!(s.stack().len(), 1);
}

// [CR 118.9]
#[test]
fn creatures_tapped_rather_than_mana() {
    let mut s = scene().battlefield(A, "Epic; 3 Bear; Forest").start(A, PrecombatMain);
    s.activate("Epic").pay();
    s.pass().pass();
    assert_eq!(s.life(A), 21);
    let s = scene().battlefield(A, "Epic; 3 Bear").start(A, PrecombatMain);
    assert!(!s.can_activate("Epic"));
}

// [CR 702.30a, 118.9]
#[test]
fn another_cost_for_echo() {
    let mut s = scene().battlefield(A, "Echoing (sick); Free").start(A, Untap);
    s.pass().pass();
    s.yes_no(A, Reason::MayPay, true);
    assert_eq!(s.names(A, Zone::Battlefield).len(), 2);
    let mut s = scene().battlefield(A, "Echoing (sick)").battlefield(B, "Free").start(A, Untap);
    s.pass().pass();
    assert_eq!(s.names(A, Zone::Battlefield).len(), 0);
}

// "Spend only mana produced by Treasures to cast it this way." [CR 106.3]
#[test]
fn only_mana_from_treasures() {
    let s = scene().battlefield(A, "Plains").hand(A, "Rhox").start(A, PrecombatMain);
    assert!(!s.offers("Rhox"));
    let mine = "Plains; Roller";
    let treasure = r#"[(name: "Hoarder", mana_cost: "{0}", types: [Sorcery], abilities: [
      Spell(effects: [Create(token: Named(Treasure))])])]"#;
    let s = scene().define(treasure).battlefield(A, mine).hand(A, "Rhox; Hoarder");
    let mut s = s.start(A, PrecombatMain);
    s.cast_and_resolve(A, "Hoarder").begin_cast(A, "Rhox");
    s.pay();
    // The Plains may be tapped on the way, but its mana can't pay.
    assert!(!s.names(A, Zone::Battlefield).contains(&"Treasure".to_string()));
}

// "Pay a cost that contains {C}." [CR 106.6]
#[test]
fn mana_for_costs_with_colorless_mana() {
    let s = scene().battlefield(A, "2 Drone").hand(A, "Void; Stone").start(A, PrecombatMain);
    assert!(s.offers("Void") && !s.offers("Stone"));
}

// "For each black mana symbol in their activation costs." [CR 107.4, 601.2f]
#[test]
fn more_for_each_symbol_of_an_activation() {
    let s = scene().battlefield(A, "Shade; 2 Swamp").battlefield(B, "Drought");
    let mut s = s.start(A, PrecombatMain);
    s.activate("Shade").pay();
    assert_eq!(s.life(A), 18);
}

// What an opponent controls can be untapped as a cost, and anybody can remove a counter from the
// source of an ability that they may activate. [CR 602.2, 118.3]
#[test]
fn costs_paid_with_what_others_control() {
    let s = scene().battlefield(A, "Explorer; Forest (tapped)").battlefield(B, "Island (tapped)");
    let mut s = s.start(A, PrecombatMain);
    s.activate("Explorer");
    assert!(!s.tapped("Island") && s.tapped("Forest"));
    s.pass().pass();
    assert!(!s.can_activate("Explorer"));
    let mut s = scene().battlefield(B, "Cache (1 charge)").start(A, PrecombatMain);
    s.activate("Cache").pass().pass();
    assert_eq!(s.life(A), 21);
}

// Cast from the command zone for the second time. [CR 903.8]
#[test]
fn life_rather_than_the_commander_tax() {
    let kill = "2 Poke";
    let s =
        Scenario::with(|c| c.commander = Some(mtg_engine::commanders::CommanderGame::Commander))
            .define(CARDS)
            .commander(A, "Dusk")
            .battlefield(A, "2 Forest")
            .hand(A, kill);
    let mut s = s.start(A, PrecombatMain);
    s.cast_and_resolve(A, "Dusk").cast_at(A, "Poke", "Dusk").pass().pass();
    s.expects(A, Reason::CommandZone).select(&["Dusk"]);
    s.cast(A, "Dusk");
    assert_eq!(s.life(A), 38);
}
