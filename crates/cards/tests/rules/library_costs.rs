//! More words for libraries, graveyards and exile: costs that others depend on or that are about
//! several cards together, copies that stay linked, and what has just been drawn or shuffled.

use Step::*;
use mtg_cards::scenario::*;

const CARDS: &str = r#"[
  // What it is paid with is chosen first.
  (name: "Brink", types: [Artifact], abilities: [
    Activated(cost: [Exile(what: [In(Graveyard), OwnedBy(You), Type(Creature)], early: true, slot: "it"),
      ManaCostOf(of: PaidWith("it"))], body: (effects: [Create(token: CopyOf(of: PaidWith("it")))]))]),
  (name: "Foundry", types: [Artifact], abilities: [
    Activated(cost: [Exile(what: [Type(Artifact), ControlledBy(You), Other], count: OrMore(N(1)), early: true, slot: "paid")],
      body: (targets: [(what: [Type(Artifact), In(Graveyard), ManaValue(Le, ManaValue(PaidWith("paid")))])],
        effects: [Move(what: Target(0), to: Hand)]))]),
  (name: "Costly", mana_cost: "{3}", types: [Artifact]),
  (name: "Cheap", mana_cost: "{1}", types: [Artifact]),
  (name: "Red One", mana_cost: "{R}", types: [Creature], power: 1, toughness: 1),
  (name: "No Cost", types: [Creature], power: 1, toughness: 1),
  (name: "Escaping", mana_cost: "{9}", types: [Creature], power: 1, toughness: 1, abilities: [
    Named(word: Escape, cost: [Exile(what: [In(Graveyard), OwnedBy(You), Other], types: N(3))])]),
  (name: "Symbolic", types: [Artifact], abilities: [
    Activated(cost: [Exile(what: [In(Graveyard), OwnedBy(You)], total: (Symbols(Red), N(2)))],
      body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Hybrid", mana_cost: "{R/G}{2/R}{1}", types: [Sorcery], abilities: [Spell(effects: [])]),
  (name: "Pointing", mana_cost: "{0}", types: [Sorcery], abilities: [
    AdditionalCost([Choose(what: [Type(Creature), ControlledBy(You)], slot: "one")]),
    Spell(effects: [GainLife(who: You, amount: Power(PaidWith("one")))])]),
  (name: "Forager", types: [Enchantment], abilities: [
    MayPlayFrom(from: Graveyard, what: [Type(Creature)], plus: [Forage])]),
  (name: "Dusty Road", types: [Enchantment], abilities: [
    MayPlayFrom(from: Graveyard, what: [Type(Land)], gains: [Gain([Replace(would: Enter(), does: [Tapped])])])]),
  // Copies.
  (name: "Mimic", mana_cost: "{0}", types: [Creature], power: 1, toughness: 1, abilities: [
    Triggered(when: Moves(what: [This], to: Battlefield), body: (effects: [
      Move(what: All([In(Graveyard), OwnedBy(You)]), to: Exile, slot: "exiled"), Link("exiled")])),
    Activated(cost: [Mana("{0}")], body: (targets: [(what: [In(Exile), Among(Linked("exiled"))])], effects: [
      BecomeCopy(of: Target(0), except: [ThisAbility])]))]),
  (name: "Doppel", mana_cost: "{0}", types: [Creature], power: 0, toughness: 0, abilities: [
    Replace(would: Enter(), does: [First([
      Choose(from: [Type(Creature)], min: N(0), slot: "it"), Change([CopyOf(of: Slot("it"))])])])]),
  (name: "Thrice", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(targets: [(what: [In(Graveyard)])], effects: [CopyCard(what: Target(0), to: Some(Exile), times: N(3), slot: "copies"),
      GainLife(who: You, amount: Count(Slot("copies")))])]),
  (name: "Kept", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Act(act: Surveil, count: N(3), slot: "kept"), GainLife(who: You, amount: Stored("kept"))])]),
  (name: "Bouncer", mana_cost: "{9}", types: [Creature], power: 3, toughness: 3, abilities: [
    Replace(would: Move(what: [This], to: Graveyard, discard: true), zone: Hand,
      does: [To(zone: Battlefield), Counters(kind: "+1/+1", count: N(2))])]),
  (name: "Drop It", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [Discard(who: You)])]),
  // An Aura for what is gone.
  (name: "Tailor", mana_cost: "{0}", types: [Creature], power: 1, toughness: 1, abilities: [
    Triggered(when: Moves(what: [This], to: Battlefield), body: (effects: [
      GainLife(who: You, amount: Count(All([In(Graveyard), CouldEnchant(This)])))]))]),
  (name: "Any Coat", mana_cost: "{0}", types: [Enchantment], subtypes: ["Aura"], abilities: [Enchant([Type(Creature)])]),
  (name: "Land Coat", mana_cost: "{0}", types: [Enchantment], subtypes: ["Aura"], abilities: [Enchant([Type(Land)])]),
  (name: "Bolt", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [Destroy(Target(0))])]),
  // Speed.
  (name: "Speed Up", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [IncreaseSpeed(who: You, by: N(2))])]),
  (name: "Slow Down", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [IncreaseSpeed(who: You, by: N(-1))])]),
  // Turning up, shuffling and drawing.
  (name: "Hidden", types: [Creature], power: 1, toughness: 1, abilities: [Morph(cost: [Mana("{0}")])]),
  (name: "Show It", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [FaceDown])], effects: [TurnFaceUp(Target(0))])]),
  (name: "Unveiler", types: [Artifact], abilities: [
    Triggered(when: TurnedFaceUp(what: [], by: Some(You)), body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Shuffled", types: [Artifact], abilities: [
    Triggered(when: Shuffles(who: Players, own: true), body: (effects: [GainLife(who: TriggeringPlayer, amount: N(1))]))]),
  (name: "Shuffle You", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [Shuffle(who: You)])]),
  (name: "Shuffle Them", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [Shuffle(who: Opponents)])]),
  (name: "Ring", types: [Artifact], abilities: [
    Activated(cost: [Discard(what: [LastDrawn])], body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Draw Two", mana_cost: "{0}", types: [Instant], abilities: [Spell(effects: [Draw(who: You, count: N(2))])]),
  // Special actions.
  (name: "Later", mana_cost: "{9}", types: [Sorcery], abilities: [
    Named(word: Foretell, cost: [Mana("{0}")]), Spell(effects: [])]),
  (name: "Charger", types: [Creature], power: 1, toughness: 1, abilities: [
    AsThoughFlash(of: Special(of: Foretell, by: Some(You), what: [In(Hand)]))]),
]"#;
fn scene() -> Scenario {
    Scenario::new().define(CARDS).library(A, "9 Forest").library(B, "9 Forest")
}
/// Keep these in the order they are in, if it is asked.
fn keep_order(s: &mut Play) {
    while s.decision().reason != Reason::Priority {
        let Kind::Select { from, .. } = &s.decision().kind else { panic!("{:?}", s.decision()) };
        let all = from.clone();
        s.answer(Answer::Select(all));
    }
}
fn settle(s: &mut Play) {
    while !s.stack().is_empty() {
        s.pass();
    }
}

// The mana cost is that of the card that is exiled. What has none can't be paid.
// [CR 118.6, 601.2b, 602.2b]
#[test]
fn its_mana_cost() {
    for (lands, can) in [("Mountain", true), ("Forest", false)] {
        let s = scene().battlefield(A, "Brink").battlefield(A, lands).graveyard(A, "Red One");
        assert_eq!(s.start(A, PrecombatMain).can_activate("Brink"), can, "{lands}");
    }
    let s = scene().battlefield(A, "Brink; Mountain").graveyard(A, "No Cost; Red One");
    let mut s = s.start(A, PrecombatMain);
    s.activate("Brink").pay();
    settle(&mut s);
    assert_eq!(s.names(A, Zone::Exile), ["Red One"]);
    assert!(s.tapped("Mountain") && s.names(A, Zone::Battlefield).contains(&"Red One".into()));
}
// Without enough to pay with there is no target, so it can't be activated. [CR 601.2c, 602.2b]
#[test]
fn a_target_for_what_is_paid() {
    for (with, can) in [("Cheap", false), ("Costly", true), ("2 Cheap; Costly", true)] {
        let s = scene().battlefield(A, "Foundry").battlefield(A, with).graveyard(A, "Costly");
        assert_eq!(s.start(A, PrecombatMain).can_activate("Foundry"), can, "{with}");
    }
}
// [CR 205.2a, 601.2h]
#[test]
fn three_card_types_among_them() {
    for (with, can) in [("Forest; Bolt; Red One", true), ("Forest; 2 Bolt", false)] {
        let s = scene().graveyard(A, "Escaping").graveyard(A, with).start(A, PrecombatMain);
        assert_eq!(s.offers("Escaping"), can, "{with}");
    }
}
// Hybrid symbols are of each of their colors, and generic ones of none. [CR 107.4e, 202.1]
#[test]
fn symbols_of_a_color() {
    for (with, can) in [("Hybrid", true), ("Red One; Costly", false), ("2 Red One", true)] {
        let s = scene().battlefield(A, "Symbolic").graveyard(A, with).start(A, PrecombatMain);
        assert_eq!(s.can_activate("Symbolic"), can, "{with}");
    }
}
// It is chosen as the spell is cast, and nothing happens to it. [CR 601.2b, 601.2h]
#[test]
fn choosing_as_a_cost() {
    assert!(!scene().hand(A, "Pointing").start(A, PrecombatMain).offers("Pointing"));
    let s = scene().hand(A, "Pointing").battlefield(A, "Red One");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Pointing");
    settle(&mut s);
    assert_eq!((s.life(A), s.tapped("Red One")), (21, false));
}
// The card is on the stack by the time its costs are paid. [CR 601.2a, 601.2h, 701.61a]
#[test]
fn not_paid_with_itself() {
    for (with, can) in [("2 Bolt", false), ("3 Bolt", true)] {
        let s =
            scene().battlefield(A, "Forager; Mountain").graveyard(A, "Red One").graveyard(A, with);
        assert_eq!(s.start(A, PrecombatMain).offers("Red One"), can, "{with}");
    }
}
// [CR 305.1, 614.12]
#[test]
fn lands_played_this_way_enter_tapped() {
    let s = scene().battlefield(A, "Dusty Road").graveyard(A, "Mountain").hand(A, "Forest");
    let mut s = s.start(A, PrecombatMain);
    let land = s.find(Zone::Graveyard, A, "Mountain");
    s.choose(Choice::PlayLand(land));
    assert!(s.tapped("Mountain"));
    let mut s = scene().battlefield(A, "Dusty Road").hand(A, "Forest").start(A, PrecombatMain);
    s.play_land(A, "Forest");
    assert!(!s.tapped("Forest"));
}

// The ability it keeps still finds what it exiled, but that of a copy doesn't.
// [CR 607.2a, 607.5, 707.9a]
#[test]
fn a_kept_ability_stays_linked() {
    let s = scene().hand(A, "Mimic; Doppel").graveyard(A, "Red One; Hidden");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Mimic");
    settle(&mut s);
    s.activate("Mimic").target(&["Red One"]);
    settle(&mut s);
    s.activate("Red One").target(&["Hidden"]);
    settle(&mut s);
    assert_eq!(s.names(A, Zone::Battlefield), ["Hidden"]);
    assert!(s.can_activate("Hidden"));
    s.cast(A, "Doppel");
    s.pass().pass();
    s.select(&["Hidden"]);
    let able = s.options().iter().filter(|c| matches!(c, Choice::Activate { .. })).count();
    assert_eq!((s.names(A, Zone::Battlefield).len(), able), (2, 1));
}
// [CR 707.12]
#[test]
fn copied_three_times() {
    let mut s = scene().hand(A, "Thrice").graveyard(A, "Bolt").start(A, PrecombatMain);
    s.cast_at(A, "Thrice", "Bolt").resolve();
    assert_eq!(s.life(A), 23);
}
// "For each card you put on top of your library." [CR 701.25a]
#[test]
fn surveil_keeps_some() {
    for (gone, life) in [(&["Hidden"][..], 22), (&["Hidden", "Bolt", "Cheap"], 20)] {
        let s = Scenario::new().define(CARDS).library(A, "Hidden; Bolt; Cheap; 9 Forest");
        let mut s = s.hand(A, "Kept").start(A, PrecombatMain);
        s.cast(A, "Kept").pass().pass();
        s.expects(A, Reason::ChooseObjects).select(gone);
        keep_order(&mut s);
        settle(&mut s);
        assert_eq!(s.life(A), life);
    }
}
// Once it is gone, it counts as it last was. [CR 303.4a, 608.2h]
#[test]
fn an_aura_for_what_is_gone() {
    for dies in [true, false] {
        let s = scene().hand(A, "Tailor").hand(B, "Bolt").graveyard(B, "Any Coat; Land Coat");
        let mut s = s.start(A, PrecombatMain);
        s.cast(A, "Tailor").pass().pass();
        if dies {
            s.priority(B).cast_at(B, "Bolt", "Tailor");
        }
        settle(&mut s);
        assert_eq!((s.life(A), s.names(A, Zone::Graveyard).is_empty()), (21, !dies));
    }
}

// "This effect can't reduce their speed below 1", and there is none to reduce. [CR 702.179c]
#[test]
fn reducing_speed() {
    let mut s = scene().hand(A, "3 Slow Down; Speed Up").start(A, PrecombatMain);
    s.cast(A, "Slow Down").resolve();
    assert_eq!(s.game.player(A).speed, None);
    s.cast(A, "Speed Up").resolve();
    assert_eq!(s.game.player(A).speed, Some(2));
    for _ in 0..2 {
        s.cast(A, "Slow Down").resolve();
        assert_eq!(s.game.player(A).speed, Some(1));
    }
}
// Whoever takes the special action or controls the effect does it. [CR 708.7]
#[test]
fn who_turned_it_up() {
    for (who, life) in [(A, 21), (B, 20)] {
        let s = scene().battlefield(A, "Unveiler; Hidden (face down)").hand(who, "Show It");
        let mut s = s.start(A, PrecombatMain);
        s.priority(who).cast_at(who, "Show It", "Hidden");
        settle(&mut s);
        assert_eq!(s.life(A), life);
    }
}
// Only of the player who shuffles their own because of what they control. [CR 701.24a]
#[test]
fn causing_yourself_to_shuffle() {
    let s = scene().battlefield(B, "Shuffled").hand(A, "Shuffle You; Shuffle Them");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Shuffle Them");
    settle(&mut s);
    assert_eq!((s.life(A), s.life(B)), (20, 20));
    s.cast(A, "Shuffle You");
    settle(&mut s);
    assert_eq!((s.life(A), s.life(B)), (21, 20));
}
// "The last card you drew this turn." [CR 121.1]
#[test]
fn the_last_card_drawn() {
    let s =
        Scenario::new().define(CARDS).library(A, "Hidden; Bolt; 9 Forest").library(B, "9 Forest");
    let mut s = s.battlefield(A, "Ring").hand(A, "Draw Two; Cheap").start(A, PrecombatMain);
    assert!(!s.can_activate("Ring"));
    s.cast(A, "Draw Two").resolve();
    s.activate("Ring").resolve();
    assert!(s.names(A, Zone::Graveyard).contains(&"Bolt".into()));
    assert!(!s.can_activate("Ring"), "it has left the hand");
    let s =
        Scenario::new().define(CARDS).library(A, "Hidden; Bolt; 9 Forest").library(B, "9 Forest");
    let mut s = s.battlefield(A, "Ring").hand(A, "Draw Two").start(A, PrecombatMain);
    s.cast(A, "Draw Two").resolve().to_turn(B, PrecombatMain);
    s.priority(A);
    assert!(!s.can_activate("Ring"), "that was another turn");
}
// Otherwise only during their own turn. [CR 116.2h, 702.143a]
#[test]
fn foretelling_at_any_time() {
    for (with, can) in [("Charger", true), ("Memnite", false)] {
        let s = scene().battlefield(A, with).battlefield(A, "2 Forest").hand(A, "Later");
        let mut s = s.start(B, PrecombatMain);
        s.priority(A);
        assert_eq!(s.allows_special("Later"), can, "{with}");
    }
}
// [CR 122.6, 614.1a, 614.12]
#[test]
fn discarded_onto_the_battlefield() {
    let mut s = scene().hand(A, "Bouncer; Drop It").start(A, PrecombatMain);
    s.cast(A, "Drop It").resolve();
    let it = s.game.object(s.permanent("Bouncer")).unwrap();
    assert_eq!(it.counters.values().sum::<u32>(), 2);
    assert_eq!(s.names(A, Zone::Battlefield), ["Bouncer"]);
}
