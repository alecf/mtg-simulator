//! What spells are given while they are cast, and what lets cards be played: replicate for the
//! spell's own mana cost, convoke that ends as what gives it is sacrificed, what turns with day and
//! night and says how, lands among cards played for another cost, and an empty hand.

use Step::*;
use mtg_cards::scenario::*;

const CARDS: &str = r#"[
  (name: "Djinn", types: [Enchantment], abilities: [
    Static(what: [In(Stack), Spell, ControlledBy(You)],
      does: [Gain([Named(word: Replicate, cost: [ManaCostOf(of: This)])])])]),
  (name: "Ping", mana_cost: "{1}{R}", types: [Instant], abilities: [
    Spell(effects: [LoseLife(who: Opponents, amount: N(1))])]),
  (name: "Fire", mana_cost: "{X}{R}", types: [Instant], abilities: [
    Spell(effects: [LoseLife(who: Opponents, amount: X)])]),
  (name: "Costless", color_indicator: [Red], types: [Instant], abilities: [
    Spell(effects: [LoseLife(who: Opponents, amount: N(1))])]),
  (name: "Freely", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [CastFree(what: All([In(Hand), OwnedBy(You), Named("Costless")]))])]),
  (name: "Bear", mana_cost: "{1}", types: [Creature], power: 2, toughness: 2),
  (name: "Engineer", types: [Creature], power: 1, toughness: 1, abilities: [
    AsCast(of: Spells(cast_by: You, what: [Type(Artifact)]), gain: [Gain([Keyword(Convoke)])],
      meanwhile: true),
    Activated(cost: [Sacrifice(what: [This])], body: (effects: [AddMana([Colorless])]))]),
  (name: "Generous", types: [Creature], power: 1, toughness: 1, abilities: [
    AsCast(of: Spells(cast_by: You, what: [Type(Artifact)]), gain: [Gain([Keyword(Convoke)])]),
    Activated(cost: [Sacrifice(what: [This])], body: (effects: [AddMana([Colorless])]))]),
  (name: "Engine", mana_cost: "{3}", types: [Artifact]),
  (name: "Leeches", mana_cost: "{0}", types: [Enchantment], subtypes: ["Aura", "Curse"],
   abilities: [Enchant([Player]),
    Replace(would: Transform(what: [This]), does: [Also([
      Choose(from: [Player, HostFor(This)], slot: "player"), Attach(what: This, to: Slot("player"))])]),
    Keyword(Daybound)],
   other: Back(name: "Lurker", types: [Creature], power: 4, toughness: 4,
    abilities: [Keyword(Nightbound)])),
  (name: "Dusk", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [BecomeTime(Night)])]),
  (name: "Dawn", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [BecomeTime(Day)])]),
  (name: "Steal", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
    Move(what: Top(count: N(3)), to: Exile, slot: "it"),
    Rules(rules: [MayPlay(what: Slot("it"), paying: Some([Life(N(2))]))])])]),
  (name: "Steal One", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
    Move(what: Top(count: N(3)), to: Exile, slot: "it"),
    Rules(rules: [MayPlay(what: Slot("it"), once: true)])])]),
  (name: "Wheel", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
    May(then: [Discard(who: You, these: Some(All([In(Hand), OwnedBy(You)]))),
      Draw(who: You, count: N(2))])])]),
]"#;
fn scene() -> Scenario {
    Scenario::new().define(CARDS).library(A, "20 Plains").library(B, "20 Plains")
}
/// Pay the replicate cost so many times.
#[track_caller]
fn replicate(s: &mut Play, times: usize) {
    for _ in 0..times {
        s.expects(A, Reason::OptionalCosts);
        let c = s.options()[0];
        s.choose(c);
    }
    if s.decision().reason == Reason::OptionalCosts {
        s.choose(Choice::Done);
    }
}
fn untapped(s: &Play, p: PlayerId) -> usize {
    let own = |o: &&ObjId| {
        let o = s.game.object(**o).unwrap();
        o.controller == Some(p) && !o.tapped
    };
    s.game.battlefield().iter().filter(own).count()
}

// "The replicate cost is equal to its mana cost": it can be paid as often as there is mana for it.
// [CR 702.56a]
#[test]
fn replicate_for_its_mana_cost() {
    let s = scene().battlefield(A, "Djinn; 7 Mountain").hand(A, "Ping");
    let mut s = s.start(A, PrecombatMain);
    s.begin_cast(A, "Ping");
    replicate(&mut s, 2);
    s.pay();
    assert_eq!(untapped(&s, A), 2, "the Djinn, and the seventh land");
    s.resolve().resolve().resolve().resolve();
    assert_eq!(s.life(B), 17);
    // The third time there isn't enough for it.
    let mut s = scene().battlefield(A, "Djinn; 3 Mountain").hand(A, "Ping").start(A, PrecombatMain);
    s.begin_cast(A, "Ping");
    assert_ne!(s.decision().reason, Reason::OptionalCosts);
}
// The X in it is the one that is chosen for the spell. [CR 107.3a, 702.56a]
#[test]
fn replicate_with_x() {
    let mut s = scene().battlefield(A, "Djinn; 6 Mountain").hand(A, "Fire").start(A, PrecombatMain);
    s.begin_cast(A, "Fire");
    replicate(&mut s, 1);
    s.x(2).pay();
    assert_eq!(untapped(&s, A), 1);
    s.resolve().resolve().resolve();
    assert_eq!(s.life(B), 16);
}
// Without a mana cost there is nothing that could be paid. [CR 118.6, 702.56a]
#[test]
fn replicate_without_a_mana_cost() {
    let s = scene().battlefield(A, "Djinn; 6 Mountain").hand(A, "Freely; Costless");
    let mut s = s.start(A, PrecombatMain);
    s.begin_cast(A, "Freely").choose(Choice::Done).pay().pass().pass();
    s.select(&["Costless"]);
    assert_ne!(s.decision().reason, Reason::OptionalCosts);
    s.resolve();
    assert_eq!(s.life(B), 19);
}
// A copy of a permanent spell becomes a token. [CR 702.56a, 608.3f]
#[test]
fn replicated_permanents() {
    let mut s = scene().battlefield(A, "Djinn; 3 Mountain").hand(A, "Bear").start(A, PrecombatMain);
    s.begin_cast(A, "Bear");
    replicate(&mut s, 2);
    s.pay().resolve().resolve().resolve().resolve();
    let bears = s.names(A, Zone::Battlefield).iter().filter(|n| *n == "Bear").count();
    assert_eq!(bears, 3);
}
// "Spells you cast have convoke": not any more once what says so has been sacrificed for mana.
// What a spell has gained as it was cast stays. [CR 601.2g, 601.2h, 610.5, 611.3a, 702.51a]
#[test]
fn convoke_from_what_is_sacrificed() {
    for (giver, stays) in [("Engineer", false), ("Generous", true)] {
        let s = scene().battlefield(A, &format!("{giver}; 2 Memnite")).hand(A, "Engine");
        let mut s = s.start(A, PrecombatMain);
        let mut other = s.clone();
        s.begin_cast(A, "Engine");
        let mana = *s.options().iter().find(|c| matches!(c, Choice::Activate { .. })).unwrap();
        s.choose(mana);
        s.choose(Choice::Pay);
        if s.decision().reason == Reason::UndoMana {
            let undo = s.options()[0];
            s.choose(undo);
        }
        // It couldn't be paid for without convoke, so it is as though nothing had been done.
        assert_eq!(s.game.undone() == 0, stays, "{giver}");
        assert_eq!(s.offers("Engine"), !stays, "{giver}");
        // All three of them convoke it.
        other.cast(A, "Engine").resolve();
        assert_eq!(other.names(A, Zone::Battlefield).len(), 4);
    }
}
// "As this permanent transforms into [this], attach it to a player", also when day and night turn
// it. [CR 701.27i, 702.145c, 702.145f]
#[test]
fn the_day_attaches_it() {
    for chosen in ["A", "B"] {
        let s = scene().hand(A, "Leeches; Dusk; Dawn").start(A, PrecombatMain);
        let mut s = s;
        s.cast_at(A, "Leeches", "B").resolve();
        s.cast_and_resolve(A, "Dusk");
        let id = s.permanent("Lurker");
        assert_eq!(s.game.object(id).unwrap().attached, None);
        s.cast(A, "Dawn").pass().pass();
        s.expects(A, Reason::ChooseObjects).select(&[chosen]);
        assert_eq!(s.permanent("Leeches"), id);
        let host = if chosen == "A" { A } else { B };
        assert_eq!(s.game.object(id).unwrap().attached, Some(host.into()));
        s.to_turn(B, Upkeep);
        assert_eq!(s.permanent("Leeches"), id, "it stays");
    }
}
// "You may play those cards. If you cast a spell this way, pay life rather than its mana cost": a
// land isn't cast, and is played for nothing. [CR 118.9, 305.1]
#[test]
fn a_land_among_cards_for_another_cost() {
    let s = Scenario::new().define(CARDS).library(A, "Plains; Bear; Hill Giant").hand(A, "Steal");
    let mut s = s.start(A, PrecombatMain);
    s.cast_and_resolve(A, "Steal");
    assert!(s.offers("Bear"));
    s.play_land(A, "Plains");
    assert_eq!((s.life(A), s.names(A, Zone::Battlefield)), (20, vec!["Plains".to_string()]));
    s.cast(A, "Bear").resolve();
    assert_eq!(s.life(A), 18);
}
// "You may play one of those cards": a land is one. [CR 305.1, 601.3]
#[test]
fn one_card_that_is_a_land() {
    let s =
        Scenario::new().define(CARDS).library(A, "Plains; Memnite; Memnite").hand(A, "Steal One");
    let mut s = s.start(A, PrecombatMain);
    s.cast_and_resolve(A, "Steal One");
    assert!(s.offers("Memnite"));
    s.play_land(A, "Plains");
    assert!(!s.offers("Memnite"));
}
// "You may discard your hand": also if it is empty. [CR 608.2d]
#[test]
fn an_empty_hand_is_discarded() {
    let mut s = scene().hand(A, "Wheel").start(A, PrecombatMain);
    s.cast(A, "Wheel").pass().pass().expects(A, Reason::May);
    s.answer(Answer::YesNo(true));
    assert_eq!(s.names(A, Zone::Hand).len(), 2);
}

const HOSTS: &str = r#"[
  (name: "Any Aura", types: [Enchantment], subtypes: ["Aura"], abilities: [Enchant([Type(Creature)])]),
  (name: "Red Aura", color_indicator: [Red], types: [Enchantment], subtypes: ["Aura"],
   abilities: [Enchant([Type(Creature)])]),
  (name: "Saint", types: [Creature], power: 1, toughness: 1,
   abilities: [Named(word: Protection, what: [Color(Red)])]),
  (name: "Send", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(
    targets: [(what: [Type(Creature)])], effects: [
      Note(what: All([Subtype("Aura"), AttachedTo([Among(Target(0))])]), slot: "all"),
      Choose(from: [Type(Creature), Not(Among(Target(0))), HostForAll(Slot("all"))], slot: "host"),
      Attach(what: Slot("all"), to: Slot("host"))])]),
  (name: "Hex", types: [Enchantment], subtypes: ["Aura"], abilities: [Enchant([Player])]),
  (name: "Halo", types: [Enchantment], abilities: [
    PlayersHave(who: You, have: [Named(word: Protection, what: [Type(Enchantment)])])]),
  (name: "Pass On", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
    Choose(from: [Player, Not(Among(You)), HostFor(All([Named("Hex")]))], slot: "player"),
    Attach(what: All([Named("Hex")]), to: Slot("player"))])]),
]"#;
// "Attach all Auras enchanting it to another permanent": one that all of them can enchant.
// [CR 303.4j, 608.2d, 702.16c]
#[test]
fn a_host_for_all_of_them() {
    for (aura, saint) in [("Any Aura", true), ("Red Aura", false)] {
        let field = format!(
            "Hill Giant; Any Aura (on Hill Giant); {aura} (on Hill Giant); Saint; 2 Memnite"
        );
        let s = Scenario::new().define(HOSTS).battlefield(A, &field).hand(A, "Send");
        let mut s = s.start(A, PrecombatMain);
        s.cast_at(A, "Send", "Hill Giant").pass().pass().expects(A, Reason::ChooseObjects);
        assert_eq!(s.candidates().contains(&"Saint".to_string()), saint, "{aura}");
    }
    // If there is none, they don't move.
    let field = "Hill Giant; Any Aura (on Hill Giant); Red Aura (on Hill Giant); Saint";
    let s = Scenario::new().define(HOSTS).battlefield(A, field).hand(A, "Send");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Send", "Hill Giant").resolve();
    let host = Some(s.permanent("Hill Giant").into());
    for aura in ["Any Aura", "Red Aura"] {
        assert_eq!(s.game.object(s.permanent(aura)).unwrap().attached, host);
    }
}
// Players are hosts, too, if they don't have protection from it. [CR 303.4j, 608.2d, 702.16c]
#[test]
fn a_player_as_a_host() {
    let s = Scenario::of(3).define(HOSTS).battlefield(A, "Hex (on A)").battlefield(B, "Halo");
    let mut s = s.hand(A, "Pass On").start(A, PrecombatMain);
    s.cast(A, "Pass On").pass().pass().pass();
    s.expects(A, Reason::ChooseObjects);
    assert_eq!(s.candidates().len(), 1);
    s.answer(Answer::Select(vec![C.into()]));
    assert_eq!(s.game.object(s.permanent("Hex")).unwrap().attached, Some(C.into()));
}

// Mana that can't pay for generic mana costs has to pay for the colors, if the rest would be left with
// nothing else: other mana isn't offered for them then, as nobody could go on. [CR 107.4b, 601.2h]
#[test]
fn colors_are_left_for_mana_that_pays_only_for_them() {
    let cards = r#"[
      (name: "Elk", types: [Creature], power: 1, toughness: 1, abilities: [
        Activated(cost: [Tap], body: (effects: [
          AddManaOf(choices: These([Black]), only: [NotGeneric])]))]),
      (name: "Shade", mana_cost: "{1}{B}", types: [Creature], power: 2, toughness: 2),
    ]"#;
    for (field, ways) in [("Elk; Swamp", 1), ("Elk; Swamp; Mountain", 2)] {
        let s = Scenario::new().define(cards).battlefield(A, field).hand(A, "Shade");
        let mut s = s.start(A, PrecombatMain);
        for name in field.split("; ") {
            s.activate(name);
        }
        s.begin_cast(A, "Shade").choose(Choice::Pay).expects(A, Reason::SpendMana);
        assert_eq!(s.options().len(), ways, "{field}");
        // Whatever they take first, the rest can be paid for.
        s.choose(*s.options().last().unwrap());
        while s.decision().reason == Reason::SpendMana {
            assert!(!s.options().is_empty(), "{field}");
            s.answer(Answer::Choose(0));
        }
        s.resolve();
        s.permanent("Shade");
    }
}
