//! What several players do at the same time with what each of them has chosen, numbers about whom
//! each attacker attacks, several names chosen for one permanent, and other costs for abilities.

use Step::*;
use mtg_cards::scenario::*;
use mtg_engine::{
    decision::{Choice, Reason},
    event::Event,
    types::CardType,
};

const CARDS: &str = r#"[
  (name: "Bear", types: [Creature], power: 2, toughness: 2),
  (name: "Giant", types: [Creature], power: 3, toughness: 3),
  (name: "Bear Rug", types: [Artifact]),
  (name: "Watch", types: [Enchantment], abilities: [
    Triggered(when: Moves(what: [Type(Creature)], to: Battlefield), together: true, body: (effects: [
      GainLife(who: You, amount: N(1))]))]),
  (name: "Doom", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
    ForEach(what: Players, slot: "they", do: [
      Choose(who: Slot("they"), from: [Not(Type(Land)), In(Battlefield)], slot: "one"),
      Note(what: Slot("one"), slot: "chosen", by: Slot("they"))]),
    PutCounters(kind: "doom", who: Players, on: ChosenBy("chosen", Slot("them")))])]),
  (name: "Judgment", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
    ForEach(what: Players, slot: "they", do: [
      Choose(who: Slot("they"), from: [Type(Creature), ControlledBy(Slot("they"))], slot: "one"),
      Note(what: Slot("one"), slot: "chosen", by: Slot("they"))]),
    Create(who: Players, token: CopyOf(of: ChosenBy("chosen", Slot("them"))))])]),
  (name: "Hands", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
    Create(who: Players, token: New(colors: [], types: [Creature], subtypes: ["Ooze"],
      power: HandSize(Slot("them")), toughness: N(1)))])]),
  (name: "Weeds", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
    Create(who: Players, count: Count(All([Subtype("Forest"), Untapped, ControlledBy(Slot("them"))])),
      token: New(colors: [Green], types: [Creature], subtypes: ["Cat"], power: N(1), toughness: N(1)))])]),
  (name: "Downfall", mana_cost: "{0}", types: [Instant], abilities: [Spell(effects: [
    Lasting(what: All([Type(Creature), Attacking]), does: [Boost(
      power: Count(All([Type(Land), ControlledBy(DefenderFor(Slot("it")))])))], until: EndOfTurn)])]),
  (name: "Moon", types: [Enchantment], abilities: [
    Activated(cost: [], body: (effects: [
      ChooseWord(from: CardNames([Type(Creature)]), slot: "name"), LinkAlso("name")])),
    Static(what: [Type(Creature), Chosen("name")], does: [Boost(power: N(1))])]),
  (name: "Sword", types: [Artifact], subtypes: ["Equipment"], abilities: [
    Named(word: Equip, cost: [Mana("{3}")])]),
  (name: "Forge", types: [Enchantment], abilities: [
    MayPayToActivate(of: Abilities(activated_by: You, word: Equip), cost: [Mana("{0}")],
      only_if: Compare(HowOften(when: Activates(who: You, word: Equip)), Eq, N(0)))]),
  (name: "Views", types: [Enchantment], abilities: [
    MayPayToActivate(of: Abilities(activated_by: You, word: Cycling), cost: [Mana("{0}")])]),
  (name: "Cycler", mana_cost: "{9}", types: [Sorcery], abilities: [
    Named(word: Cycling, cost: [Mana("{2}")])]),
  (name: "Walker", types: [Planeswalker], loyalty: 3),
  (name: "Heart", types: [Artifact], subtypes: ["Vehicle"], power: 4, toughness: 4, abilities: [
    Named(word: Crew, n: N(3)),
    MayPayToActivate(of: Abilities(activated_by: You, of: [This], word: Crew), cost: [
      RemoveCounters(kinds: ["loyalty"], from: [Type(Planeswalker), ControlledBy(You)])])]),
  (name: "Any Such", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
    Move(what: Top(of: You), to: Exile, slot: "it"),
    Rules(rules: [MayPlay(what: Slot("it"), name: "such"), AnyMana(of: Spells(paid: "such"))],
      until: EndOfTurn)])]),
  (name: "Taxing", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
    Move(what: Top(of: You), to: Exile, slot: "it"),
    Rules(rules: [MayPlay(what: Slot("it"), name: "taxed"),
      CostChange(of: Spells(paid: "taxed"), by: More([Mana("{2}")]))], until: Forever)])]),
  (name: "Waste", types: [Land]),
  (name: "Field Watch", types: [Enchantment], abilities: [
    Triggered(when: Moves(what: [Type(Land)], to: Battlefield), together: true, body: (effects: [
      GainLife(who: You, amount: N(1))]))]),
  (name: "Ashes", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
    Destroy(All([Type(Land), Not(Supertype(Basic))])), ThisWay("gone"),
    Search(who: Controller(Slot("gone")), optional: "searched", what: [Type(Land), Supertype(Basic)],
      max: Count(Those(Slot("gone"), [ControlledBy(Slot("them"))])), slot: "found"),
    Move(what: Slot("found"), to: Battlefield, under: Owner), Shuffle(who: Slot("searched"))])]),
  (name: "Hunt", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
    Mill(who: Players, slot: "it"),
    Rules(rules: [MayPlay(what: Those(Slot("it"), [Not(Type(Land))]), milled: true, once: true)])])]),
  (name: "First Spell", mana_cost: "{0}", types: [Sorcery]),
  (name: "Second Spell", mana_cost: "{0}", types: [Sorcery]),
  (name: "Void", types: [Enchantment], abilities: [
    Replace(would: Move(what: [OwnedBy(Opponents)], to: Graveyard), does: [To(zone: Exile)])]),
  (name: "Red Spell", mana_cost: "{R}", types: [Sorcery], abilities: [Spell(effects: [
    GainLife(who: You, amount: N(3))])]),
]"#;

fn scene() -> Scenario {
    Scenario::new().define(CARDS)
}

// Two players can choose the same one: it gets a counter from each of them, at the same time.
// [CR 101.4, 608.2e]
#[test]
fn a_counter_from_each_player() {
    for (second, on_rug, on_bear) in [("Bear Rug", 2, 0), ("Bear", 1, 1)] {
        let s = scene().battlefield(A, "Bear Rug").battlefield(B, "Bear").hand(A, "Doom");
        let mut s = s.start(A, PrecombatMain);
        s.cast(A, "Doom").pass().pass().select(&["Bear Rug"]).select(&[second]);
        let doom = |name| {
            let all = &s.game.object(s.permanent(name)).unwrap().counters;
            all.values().sum::<u32>()
        };
        assert_eq!((doom("Bear Rug"), doom("Bear")), (on_rug, on_bear), "{second}");
        let put = |e: &&Event| matches!(e, Event::PutCounters { .. });
        let by = s.batches().map(|b| b.iter().filter(put).count()).max();
        assert_eq!(by, Some(2), "{second}");
    }
}
// Each gets a copy of their own, and all of these enter at the same time. [CR 101.4, 608.2e]
#[test]
fn a_copy_of_what_each_player_chose() {
    let s = scene().battlefield(A, "Bear; Giant; Watch").battlefield(B, "Giant");
    let mut s = s.hand(A, "Judgment").start(A, PrecombatMain);
    s.cast(A, "Judgment").pass().pass().select(&["Bear"]).select(&["Giant"]);
    let count = |s: &Play, p, name: &str| {
        s.names(p, Zone::Battlefield).iter().filter(|n| *n == name).count()
    };
    assert_eq!((count(&s, A, "Bear"), count(&s, A, "Giant")), (2, 1));
    assert_eq!((count(&s, B, "Bear"), count(&s, B, "Giant")), (0, 2));
    s.resolve();
    assert_eq!((s.life(A), s.stack().len()), (21, 0));
}
// [CR 608.2e]
#[test]
fn tokens_as_large_as_each_hand() {
    let s = scene().hand(A, "Hands; Forest").hand(B, "3 Forest");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Hands").resolve();
    for (p, power) in [(A, 1), (B, 3)] {
        let own =
            s.game.battlefield().iter().find(|o| s.game.object(**o).unwrap().controller == Some(p));
        assert_eq!(s.game.chars(*own.unwrap()).power, Some(power), "{p:?}");
    }
}
// [CR 608.2e]
#[test]
fn as_many_tokens_as_each_has_forests() {
    let s = scene().battlefield(A, "2 Forest; Watch").battlefield(B, "3 Forest");
    let mut s = s.hand(A, "Weeds").start(A, PrecombatMain);
    s.cast(A, "Weeds").resolve().resolve();
    let cats =
        [A, B].map(|p| s.names(p, Zone::Battlefield).iter().filter(|n| *n == "Cat Token").count());
    assert_eq!((cats, s.life(A), s.stack().len()), ([2, 3], 21, 0));
}
// For each of them it is the player whom that one attacks. [CR 508.5a, 611.2d]
#[test]
fn lands_of_whom_each_attacks() {
    let s = Scenario::of(3).define(CARDS).battlefield(A, "Bear; Giant").hand(A, "Downfall");
    let s = s.battlefield(B, "2 Forest").battlefield(C, "Forest");
    let mut s = s.start(A, PrecombatMain);
    s.attack_at(&[("Bear", "B"), ("Giant", "C")]).cast(A, "Downfall").resolve();
    let power = |name| s.game.chars(s.permanent(name)).power;
    assert_eq!((power("Bear"), power("Giant")), (Some(4), Some(4)));
}
// "A name chosen for this" is any of them. [CR 607.2d]
#[test]
fn all_names_that_were_chosen() {
    let s = scene().battlefield(A, "Bear; Giant; Moon");
    let mut s = s.start(A, PrecombatMain);
    let powers =
        |s: &Play| ["Bear", "Giant"].map(|name| s.game.chars(s.permanent(name)).power.unwrap());
    assert_eq!(powers(&s), [2, 3]);
    s.activate("Moon").pass().pass().pick_name(A, "Bear");
    assert_eq!(powers(&s), [3, 3]);
    s.activate("Moon").pass().pass().pick_name(A, "Giant");
    assert_eq!(powers(&s), [3, 4]);
    s.activate("Moon").pass().pass().pick_name(A, "Giant");
    assert_eq!(powers(&s), [3, 4]);
}
// [CR 118.9, 602.2b]
#[test]
fn the_first_equip_ability_for_nothing() {
    let s = scene().battlefield(A, "Bear; Sword; Forge").start(A, PrecombatMain);
    let mut s = s;
    s.activate("Sword").target(&["Bear"]).resolve();
    assert_eq!(
        s.game.object(s.permanent("Sword")).unwrap().attached,
        Some(s.permanent("Bear").into())
    );
    assert!(!s.can_activate("Sword"));
    // With enough mana, there is a choice, and only for the first.
    let s = scene().battlefield(A, "Bear; Sword; Forge; 6 Forest");
    let mut s = s.start(A, PrecombatMain);
    s.activate("Sword").expects(A, Reason::WhichCost);
    assert_eq!(s.options()[0], Choice::NormalCost);
    s.choose(Choice::NormalCost).target(&["Bear"]).pay().resolve();
    s.activate("Sword").expects(A, Reason::Targets);
}
// The card is discarded all the same. [CR 118.9, 702.29a]
#[test]
fn cycling_for_nothing() {
    let s = scene().battlefield(A, "Views").hand(A, "Cycler").library(A, "2 Bear");
    let mut s = s.start(A, PrecombatMain);
    s.activate("Cycler").resolve();
    assert_eq!(s.names(A, Zone::Hand), ["Bear"]);
    assert_eq!(s.names(A, Zone::Graveyard), ["Cycler"]);
}
// [CR 118.9, 702.122a]
#[test]
fn crewed_with_loyalty() {
    assert!(!scene().battlefield(A, "Heart").start(A, PrecombatMain).can_activate("Heart"));
    let s = scene().battlefield(A, "Heart; Walker");
    let mut s = s.start(A, PrecombatMain);
    s.activate("Heart").resolve();
    assert!(s.game.chars(s.permanent("Heart")).is(CardType::Creature));
    assert_eq!(s.game.chars(s.permanent("Walker")).loyalty, Some(2));
}
// The spell that is cast because of this, and no other. [CR 609.4b]
#[test]
fn any_mana_for_what_is_cast_like_this() {
    let s = scene().battlefield(A, "Forest").hand(A, "Any Such; Red Spell").library(A, "Red Spell");
    let mut s = s.start(A, PrecombatMain);
    assert!(!s.offers("Red Spell"));
    s.cast(A, "Any Such").resolve();
    let exiled = s.find(Zone::Exile, A, "Red Spell");
    let all: Vec<_> =
        s.options().into_iter().filter(|c| matches!(c, Choice::Cast { .. })).collect();
    assert_eq!(all.len(), 1, "{all:?} {exiled:?}");
    s.choose(all[0]).pay().resolve();
    assert_eq!(s.life(A), 23);
}

// A spell cast because of this costs {2} more, one from a hand doesn't, and a land costs nothing.
// [CR 118.8, 601.2f]
#[test]
fn a_tax_on_what_is_cast_like_this() {
    for (lands, can) in [("2 Mountain", false), ("3 Mountain", true)] {
        let s = scene().battlefield(A, lands).hand(A, "Taxing").library(A, "Red Spell");
        let mut s = s.start(A, PrecombatMain);
        s.cast(A, "Taxing").resolve();
        assert_eq!(s.offers("Red Spell"), can, "{lands}");
        if can {
            s.cast(A, "Red Spell").resolve();
            assert_eq!((s.life(A), s.can_activate("Mountain")), (23, false));
        }
    }
    let s = scene().battlefield(A, "Mountain").hand(A, "Taxing; Red Spell").library(A, "Forest");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Taxing").resolve().cast_and_resolve(A, "Red Spell");
    s.play_land(A, "Forest");
    assert_eq!((s.life(A), s.names(A, Zone::Exile).len()), (23, 0));
}

// "For each land destroyed this way, its controller may search": once each, for as many cards as they
// have lost lands, and all of those enter together. [CR 608.2e, 701.23h, 701.23i]
#[test]
fn a_land_for_each_that_is_gone() {
    let s = Scenario::of(3).define(CARDS).battlefield(A, "Field Watch; Forest").hand(A, "Ashes");
    let s = s.battlefield(B, "2 Waste").battlefield(C, "Waste").library(A, "3 Forest");
    let mut s = s.library(B, "3 Forest; Bear").library(C, "3 Island").start(A, PrecombatMain);
    s.cast(A, "Ashes").pass().pass().pass();
    s.expects(B, Reason::GraveyardOrder).select(&["Waste", "Waste#2"]);
    let mut without = s.clone();
    s.yes_no(B, Reason::May, true).yes_no(C, Reason::May, true);
    s.expects(B, Reason::Search).select(&["Forest", "Forest#2"]);
    s.expects(C, Reason::Search).select(&["Island"]).resolve();
    let lands = |s: &Play| [A, B, C].map(|p| s.names(p, Zone::Battlefield).len());
    assert_eq!((lands(&s), s.life(A)), ([2, 2, 1], 21));
    without.yes_no(B, Reason::May, false).yes_no(C, Reason::May, true);
    without.expects(C, Reason::Search).select(&["Island"]).resolve();
    assert_eq!((lands(&without), without.life(A)), ([2, 0, 1], 21));
}

// "You may cast a spell from among those cards": one, be it in a graveyard or in exile.
// [CR 601.2a, 701.17c]
#[test]
fn one_of_the_milled_wherever_it_is() {
    let s = scene().battlefield(A, "Void").hand(A, "Hunt");
    let s = s.library(A, "First Spell; Bear").library(B, "Second Spell; Bear");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Hunt").resolve();
    assert_eq!((s.names(A, Zone::Graveyard).len(), s.names(B, Zone::Exile).len()), (2, 1));
    let both = ["First Spell", "Second Spell"];
    let can_cast = |s: &Play, name: &str| {
        s.options().iter().any(|c| matches!(c, Choice::Cast(card) if s.name(*card) == name))
    };
    assert_eq!(both.map(|c| can_cast(&s, c)), [true, true]);
    for (first, other) in [(both[0], both[1]), (both[1], both[0])] {
        let mut s = s.clone();
        s.cast(A, first).resolve();
        assert!(!can_cast(&s, other));
    }
}
