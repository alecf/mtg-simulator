//! What is asked of a turn as it began, and small things that nothing could say: which card was
//! explored, a cost that repeats, counters on what others control, who investigates together.

use Step::*;
use mtg_cards::scenario::*;
use mtg_engine::types::CounterKind;

const CARDS: &str = r#"[
  (name: "Bear", types: [Creature], power: 2, toughness: 2),
  (name: "Giant", types: [Creature], power: 3, toughness: 3),
  (name: "Forest", types: [Land], abilities: [Activated(cost: [Tap], body: (effects: [AddMana([Green])]))]),
  (name: "Hands Off", types: [Artifact], abilities: [
    Triggered(when: Step(step: Upkeep, whose: You), body: (effects: [
      If(cond: Compare(AsTurnBegan(Hand, You), Eq, N(0)), then: [Draw(who: You)], or_else: [LoseLife(who: You, amount: N(1))])]))]),
  (name: "Surge", types: [Enchantment], abilities: [
    Triggered(when: Step(step: Draw, whose: Players), body: (effects: [
      LoseLife(who: TriggeringPlayer, amount: AsTurnBegan(UntappedLands, TriggeringPlayer))]))]),
  (name: "Heir", types: [Creature], power: 1, toughness: 1, abilities: [
    Triggered(when: Step(step: End, whose: You), body: (effects: [
      GainLife(who: You, amount: AsTurnBegan(Life, Opponents))]))]),
  (name: "Baron", types: [Creature], power: 4, toughness: 4, abilities: [
    Triggered(when: Loses(who: [Player, Not(Among(You))]), body: (effects: [
      GainLife(who: You, amount: AsTurnBegan(Life, TriggeringPlayer))]))]),
  (name: "Dreamer", types: [Creature], power: 4, toughness: 1, abilities: [
    Triggered(when: Step(step: Upkeep, whose: You), only_if: Is(This, [BeganTurnUntapped]), body: (effects: [
      PutCounters(kind: "dream", on: This)]))]),
  (name: "Tapper", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [])], effects: [Tap(Target(0))])]),
  (name: "Drain", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [LoseLife(who: Opponents, amount: N(5))])]),
  (name: "Scout", mana_cost: "{0}", types: [Creature], power: 1, toughness: 1, abilities: [
    Triggered(when: Moves(what: [This], to: Battlefield), body: (effects: [Act(act: Explore, what: This)]))]),
  (name: "Conductor", types: [Creature], power: 2, toughness: 3, abilities: [
    Triggered(when: Does(act: Explore, what: [Type(Creature), ControlledBy(You)], to: [Type(Land)]),
      body: (effects: [GainLife(who: You, amount: N(1))])),
    Triggered(when: Does(act: Explore, what: [Type(Creature), ControlledBy(You)], to: [Not(Type(Land))]),
      body: (effects: [PutCounters(kind: "+1/+1", on: This)]))]),
  (name: "Scavengers", types: [Creature], power: 1, toughness: 1, abilities: [
    Activated(cost: [Repeat(Counters("+1/+1", This), [Mana("{G}")])], body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Ancient", types: [Creature], power: 5, toughness: 5, abilities: [
    Named(word: CumulativeUpkeep, cost: [PutCounters(kind: "+1/+1", on: (what: [Type(Creature), ControlledBy(Opponents)]))])]),
  (name: "Growth", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [PutCounters(kind: "+1/+1", on: Target(0))])]),
  (name: "Case", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [Act(act: Investigate, who: Players)])]),
  (name: "Profiteer", types: [Creature], power: 1, toughness: 1, abilities: [
    Triggered(when: Moves(what: [Token], to: Battlefield), together: true, body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Twice", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
    Destroy(Each([All([Type(Creature)]), All([Type(Creature)])]))])]),
  (name: "Shares", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
    Draw(who: Players, count: If(Is(Slot("them"), [Opponent]), N(2), N(1)))])]),
  (name: "Seal", types: [Artifact], abilities: [Cant(what: Search(Players))]),
  (name: "Seek", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
    If(cond: CanSearchLibrary, then: [GainLife(who: You, amount: N(1))], or_else: [LoseLife(who: You, amount: N(1))])])]),
]"#;

/// How many +1/+1 counters are on it.
fn on(s: &Play, name: &str) -> u32 {
    let all = &s.game.object(s.permanent(name)).unwrap().counters;
    all.get(&CounterKind::new("+1/+1")).copied().unwrap_or(0)
}

fn scene() -> Scenario {
    Scenario::new().define(CARDS)
}

// [CR 608.2i]
#[test]
fn the_hand_as_the_turn_began() {
    // Two of them: the second one still knows that the hand was empty.
    let s = scene().battlefield(A, "2 Hands Off").library(A, "9 Bear").library(B, "9 Bear");
    let mut s = s.start(B, End);
    s.to_turn(A, Upkeep).trigger("Hands Off").resolve().resolve();
    assert_eq!((s.names(A, Zone::Hand).len(), s.life(A)), (2, 20));
    // With a card in hand it is damage each time.
    s.to_turn(B, End).to_turn(A, Upkeep).trigger("Hands Off").resolve().resolve();
    assert_eq!(s.life(A), 18);
}

// [CR 608.2i]
#[test]
fn the_untapped_lands_as_the_turn_began() {
    let s = scene().battlefield(B, "Surge").battlefield(A, "3 Forest");
    let s = s.hand(A, "Tapper").library(A, "9 Bear").library(B, "9 Bear");
    let mut s = s.start(B, End);
    s.cast_at(A, "Tapper", "Forest").resolve();
    // Two were untapped as the turn began. By now all three are.
    s.to_turn(A, Draw).resolve();
    assert_eq!(s.life(A), 18);
}

// [CR 608.2i]
#[test]
fn a_life_total_as_the_turn_began() {
    let s = scene().battlefield(A, "Heir").hand(A, "Drain").life(B, 17);
    let mut s = s.library(A, "9 Bear").library(B, "9 Bear").start(B, End);
    s.to_turn(A, PrecombatMain).cast_and_resolve(A, "Drain");
    s.to(End).resolve();
    assert_eq!((s.life(B), s.life(A)), (12, 37));
}

// [CR 608.2i, 800.4a]
#[test]
fn the_life_of_who_has_lost() {
    let s = Scenario::of(3).define(CARDS).battlefield(A, "Baron").hand(A, "2 Drain");
    let mut s = s.life(B, 7).life(C, 30).start(A, PrecombatMain);
    s.cast_and_resolve(A, "Drain").cast_and_resolve(A, "Drain");
    // B had 7 as the turn began, whatever is left of it. The trigger goes on the stack now.
    assert_eq!(s.life(A), 20);
    s.resolve();
    assert_eq!((s.life(A), s.life(C)), (27, 20));
}

// [CR 603.4, 608.2i]
#[test]
fn untapped_as_the_turn_began() {
    let s = scene().battlefield(A, "Dreamer").hand(B, "Tapper");
    let mut s = s.library(A, "9 Bear").library(B, "9 Bear").start(B, End);
    s.cast_at(B, "Tapper", "Dreamer").resolve();
    // It untaps before the upkeep, but was tapped as the turn began.
    s.to_turn(A, Upkeep);
    assert_eq!(s.stack().len(), 0);
    s.to_turn(B, End).to_turn(A, Upkeep);
    assert_eq!(s.stack().len(), 1);
}

// [CR 701.44a]
#[test]
fn which_card_was_explored() {
    let s = scene().battlefield(A, "Conductor").hand(A, "3 Scout").library(A, "Bear; Forest");
    let mut s = s.start(A, PrecombatMain);
    s.cast_and_resolve(A, "Scout").pass().pass().yes_no(A, Reason::May, true).resolve();
    let grown = |s: &Play| on(s, "Conductor");
    assert_eq!((grown(&s), s.life(A)), (1, 20));
    s.cast_and_resolve(A, "Scout").resolve().resolve();
    assert_eq!((grown(&s), s.life(A)), (1, 21));
    // Nothing is there any more, so neither a land nor anything else was explored.
    s.cast_and_resolve(A, "Scout").resolve();
    assert_eq!((grown(&s), s.life(A), s.stack().len()), (1, 21, 0));
}

// [CR 602.2b, 118.3]
#[test]
fn a_cost_repeated_to_activate() {
    let s = scene().battlefield(A, "Scavengers; Forest").hand(A, "2 Growth");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Growth", "Scavengers").resolve();
    s.activate("Scavengers").pay().resolve();
    assert_eq!((s.life(A), s.tapped("Forest")), (21, true));
    // {G}{G} now, and there is no more mana.
    s.cast_at(A, "Growth", "Scavengers").resolve();
    assert!(!s.can_activate("Scavengers"));
}

// [CR 118.3, 702.24a]
#[test]
fn counters_on_what_an_opponent_controls_as_a_cost() {
    let s = scene().battlefield(A, "Ancient; Bear").battlefield(B, "Giant");
    let mut s = s.library(A, "9 Bear").library(B, "9 Bear").start(B, End);
    s.to_turn(A, Upkeep).pass().pass().yes_no(A, Reason::MayPay, true);
    assert_eq!((on(&s, "Giant"), on(&s, "Bear")), (1, 0));
    s.to_turn(B, End).to_turn(A, Upkeep).pass().pass().yes_no(A, Reason::MayPay, true);
    assert_eq!(on(&s, "Giant"), 3);
    assert!(s.names(A, Zone::Battlefield).contains(&"Ancient".to_string()));
    // Nobody else controls a creature, so it can't be paid.
    let s = scene().battlefield(A, "Ancient; Bear").library(A, "9 Bear").library(B, "9 Bear");
    let mut s = s.start(B, End);
    s.to_turn(A, Upkeep).resolve();
    assert_eq!(s.names(A, Zone::Graveyard), ["Ancient"]);
}

// [CR 701.16a, 608.2f]
#[test]
fn everybody_investigates_at_once() {
    let s = Scenario::of(3).define(CARDS).battlefield(A, "Profiteer").hand(A, "Case");
    let mut s = s.start(A, PrecombatMain);
    s.cast_and_resolve(A, "Case");
    assert_eq!(s.stack().len(), 1);
    assert!(
        [A, B, C].iter().all(|p| s.names(*p, Zone::Battlefield).contains(&"Clue Token".into()))
    );
}

// [CR 608.2c]
#[test]
fn destroyed_once_though_said_twice() {
    let s = scene().battlefield(B, "Giant").hand(A, "Twice");
    let mut s = s.start(A, PrecombatMain);
    s.cast_and_resolve(A, "Twice");
    assert_eq!(s.names(B, Zone::Graveyard), ["Giant"]);
}

// [CR 101.2, 608.2d]
#[test]
fn whether_a_library_can_be_searched() {
    for (seal, life) in [("", 21), ("Seal", 19)] {
        let s = scene().battlefield(B, seal).hand(A, "Seek");
        let mut s = s.start(A, PrecombatMain);
        s.cast_and_resolve(A, "Seek");
        assert_eq!(s.life(A), life);
    }
}

// [CR 608.2h, 121.2]
#[test]
fn each_draws_as_many_as_is_said_of_them() {
    let s = scene().hand(A, "Shares").library(A, "9 Bear").library(B, "9 Bear");
    let mut s = s.start(A, PrecombatMain);
    s.cast_and_resolve(A, "Shares");
    assert_eq!((s.names(A, Zone::Hand).len(), s.names(B, Zone::Hand).len()), (1, 2));
}
