//! Keywords of a few spells and Auras that need rules of their own.
//! CR 702.50, 702.65, 702.99, 702.148, 702.150, 701.12e.

use Step::*;
use mtg_cards::scenario::*;
use mtg_engine::{card::Keyword, types::CounterKind};

const CARDS: &str = r#"[
  (name: "Kill", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [Destroy(Target(0))])]),
  (name: "Nope", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [In(Stack)])], effects: [Counter(Target(0))])]),
  (name: "Take", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])],
      effects: [Lasting(what: Target(0), does: [Control(You)], until: Forever)])]),
  (name: "Steal", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Enchantment)])],
      effects: [Lasting(what: Target(0), does: [Control(You)], until: Forever)])]),
  (name: "Petrify", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])],
      effects: [Lasting(what: Target(0), does: [CardTypes(types: [Artifact])])])]),
  (name: "Copycat", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [In(Stack), Spell])], effects: [Copy(what: Target(0))])]),
  (name: "Doubler", types: [Enchantment], abilities: [
    Replace(would: PutCounters(on: [ControlledBy(You)], by_effect: true),
      does: [Amount(Times(2, TriggeringAmount))])]),
  (name: "Freebie", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [GainLife(who: You, amount: N(3))]), Keyword(Cipher)]),
  (name: "Saga", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(targets: [(what: [Player])], effects: [LoseLife(who: Target(0), amount: N(2))]),
    Keyword(Epic)]),
  (name: "Green Coat", types: [Enchantment], subtypes: ["Aura"], mana_cost: "{G}", abilities: [
    Enchant([Type(Creature), Color(Green)])]),
  (name: "Big Coat", types: [Enchantment], subtypes: ["Aura"], mana_cost: "{G}", abilities: [
    Enchant([Type(Creature)]),
    Static(what: [Among(Host(This))], does: [Boost(power: N(3), toughness: N(3))])]),
]"#;

fn scene(mine: &str, theirs: &str) -> Scenario {
    let s = Scenario::new().define(CARDS).battlefield(A, mine).battlefield(B, theirs);
    s.library(A, "20 Forest").library(B, "20 Forest")
}
fn pt(s: &Play, name: &str) -> (i32, i32) {
    let c = s.game.chars(s.permanent(name));
    (c.power.unwrap(), c.toughness.unwrap())
}

// ---- Cipher ----

// It goes from the stack to exile, encoded on a creature. When that hits a player, a copy can be
// cast. [CR 702.99a, 702.99b]
#[test]
fn cipher() {
    let s = scene("4 Island; Hill Giant; Runeclaw Bear", "").hand(A, "Last Thoughts");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Last Thoughts").pass().pass();
    // It has drawn the card already.
    assert_eq!(s.names(A, Zone::Hand).len(), 1);
    s.select(&["Hill Giant"]);
    let [card] = s.game.exile()[..] else { panic!("one card") };
    assert_eq!(s.game.object(card).unwrap().tied, Some(s.permanent("Hill Giant")));
    assert!(s.names(A, Zone::Graveyard).is_empty());
    s.to(DeclareAttackers).attack(&["Hill Giant", "Runeclaw Bear"]).to(CombatDamage);
    assert_eq!(s.stack().len(), 1);
    s.pass().pass().select(&["Last Thoughts"]).resolve();
    assert_eq!(s.names(A, Zone::Hand).len(), 2);
    // The copy isn't represented by a card, so it isn't encoded on anything.
    assert_eq!(s.game.exile(), [card]);
}
// Without choosing a creature, or if it doesn't resolve, it goes to the graveyard.
// [CR 702.99a, 608.2n]
#[test]
fn not_encoded() {
    let s = scene("Hill Giant", "").hand(A, "2 Freebie; Nope").start(A, PrecombatMain);
    let mut s = s;
    s.cast(A, "Freebie").pass().pass().select(&[]);
    assert_eq!(s.names(A, Zone::Graveyard), ["Freebie"]);
    s.cast(A, "Freebie").cast_at(A, "Nope", "Freebie").resolve();
    assert_eq!(s.names(A, Zone::Graveyard).len(), 3);
    assert!(s.game.exile().is_empty());
}
// A copy of the spell isn't a card. [CR 702.99a]
#[test]
fn a_copy_is_not_encoded() {
    let s = scene("Hill Giant", "").hand(A, "Freebie; Copycat");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Freebie").cast_at(A, "Copycat", "Freebie").resolve().resolve();
    assert_eq!(s.life(A), 23);
    assert!(s.game.exile().is_empty());
}
// It stays encoded when somebody else controls the creature or when that is no creature for a
// while, and whoever controls the creature casts the copy. [CR 702.99a, 702.99c]
#[test]
fn encoded_whatever_happens() {
    let s = scene("Hill Giant", "").hand(A, "Freebie; Petrify").hand(B, "Take");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Freebie").pass().pass().select(&["Hill Giant"]);
    s.cast_at(A, "Petrify", "Hill Giant").resolve();
    let giant = s.permanent("Hill Giant");
    assert_eq!(s.game.chars(giant).triggered().count(), 1);
    s.to_turn(B, Upkeep).cast_at(B, "Take", "Hill Giant").resolve();
    s.to_turn(A, Upkeep).to_turn(B, DeclareAttackers);
    s.attack(&["Hill Giant"]).to(CombatDamage).pass().pass().select(&["Freebie"]).resolve();
    assert_eq!((s.life(A), s.life(B)), (20, 23));
}
// When the creature leaves, the card stays in exile, encoded on nothing. [CR 702.99c]
#[test]
fn the_creature_leaves() {
    let s = scene("Hill Giant; Runeclaw Bear", "").hand(A, "Freebie; Kill");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Freebie").pass().pass().select(&["Hill Giant"]);
    s.cast_at(A, "Kill", "Hill Giant").resolve();
    assert_eq!(s.game.exile().len(), 1);
    s.to_turn(B, Upkeep).to_turn(A, DeclareAttackers).attack(&["Runeclaw Bear"]).to(CombatDamage);
    assert!(s.stack().is_empty());
}

// ---- Cleave ----

// For its cleave cost, the words in brackets aren't there. [CR 702.148a, 702.148b]
#[test]
fn cleave() {
    for (cleaved, left) in [(false, 1), (true, 0)] {
        let s = scene("5 Swamp; Plains", "Hill Giant; Runeclaw Bear").hand(A, "Path of Peril");
        let mut s = s.start(A, PrecombatMain);
        s.begin_cast(A, "Path of Peril");
        let i = s.options().iter().position(|c| matches!(c, Choice::AlternativeCost(_)) == cleaved);
        let c = s.options()[i.expect("there are both")];
        s.choose(c).pay().resolve();
        assert_eq!(s.names(B, Zone::Battlefield).len(), left);
    }
}
// Also in what is chosen while it resolves. [CR 702.148a]
#[test]
fn cleaving_a_choice() {
    let s = scene("Swamp", "").hand(A, "Dread Fugue").hand(B, "Hill Giant; Shock; Forest");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Dread Fugue", "B").pass().pass();
    assert_eq!(s.candidates().len(), 1);
    s.select(&["Shock"]);
    assert_eq!(s.names(B, Zone::Graveyard), ["Shock"]);
    let s = scene("3 Swamp", "").hand(A, "Dread Fugue").hand(B, "Hill Giant; Shock; Forest");
    let mut s = s.start(A, PrecombatMain);
    s.begin_cast(A, "Dread Fugue");
    let way = s.options().iter().copied().find(|c| matches!(c, Choice::AlternativeCost(_)));
    s.choose(way.expect("it can be cleaved")).target(&["B"]).pay().pass().pass();
    assert_eq!(s.candidates().len(), 2);
    s.select(&["Hill Giant"]);
    assert_eq!(s.names(B, Zone::Graveyard), ["Hill Giant"]);
}

// ---- Compleated ----

fn loyalty(s: &Play) -> u32 {
    let jace = s.game.object(s.permanent("Jace, the Perfected Mind")).unwrap();
    jace.counters.get(&CounterKind::new("loyalty")).copied().unwrap_or(0)
}
/// Cast it from four lands or three, which decides how the last symbol is paid for.
fn jace(lands: &str, more: &str) -> Play {
    let mine = format!("{lands}{more}");
    let s = scene(&mine, "").hand(A, "Jace, the Perfected Mind");
    let mut s = s.start(A, PrecombatMain);
    s.begin_cast(A, "Jace, the Perfected Mind");
    if s.decision().reason == Reason::HowToPay {
        let mana = s.options()[0];
        s.choose(mana);
    }
    s.pay().resolve();
    s
}
// Two fewer counters if life was paid. [CR 702.150a, 107.4f]
#[test]
fn compleated() {
    let s = jace("4 Island", "");
    assert_eq!((loyalty(&s), s.life(A)), (5, 20));
    let s = jace("3 Island", "");
    assert_eq!((loyalty(&s), s.life(A)), (3, 18));
}
// Other effects about the counters apply as well, in the order its controller chooses.
// [CR 702.150a, 616.1]
#[test]
fn compleated_and_doubled() {
    let s = jace("4 Island", "; Doubler");
    assert_eq!(loyalty(&s), 10);
    for (first, n) in [("Doubler", 5 * 2 - 2), ("Jace, the Perfected Mind", (5 - 2) * 2)] {
        let s = scene("3 Island; Doubler", "").hand(A, "Jace, the Perfected Mind");
        let mut s = s.start(A, PrecombatMain);
        s.cast(A, "Jace, the Perfected Mind").pass().pass().replace(A, first);
        assert_eq!(loyalty(&s), n, "{first}");
    }
}
// Only as it enters: counters it gets later are what they are. [CR 702.150a]
#[test]
fn compleated_later() {
    let mut s = jace("3 Island", "");
    s.activate_nth("Jace, the Perfected Mind", 0);
    if s.decision().reason == Reason::Targets {
        s.select(&[]);
    }
    assert_eq!(loyalty(&s), 4);
}

// ---- Epic ----

// No more spells, but copies of this one in each of their upkeeps, without epic and with new
// targets if they like. [CR 702.50a, 702.50b]
#[test]
fn epic() {
    let s = scene("", "").hand(A, "Saga; Kill; Freebie").start(A, PrecombatMain);
    let mut s = s;
    s.cast_at(A, "Saga", "B").resolve();
    assert_eq!(s.life(B), 18);
    assert!(!s.offers("Freebie"));
    s.to_turn(B, Upkeep);
    assert!(s.stack().is_empty());
    for (turn, life) in [(1, 16), (2, 14)] {
        s.to_turn(A, Upkeep);
        assert_eq!(s.stack().len(), 1, "one trigger in turn {turn}");
        s.pass().pass();
        if s.decision().reason != Reason::Priority {
            s.target(&["B"]);
        }
        let copy = s.stack()[0].clone();
        assert_eq!(copy, "Saga");
        let id = s.game.zone(Zone::Stack, A)[0];
        assert!(!s.game.chars(id).with(Keyword::Epic));
        s.resolve();
        assert!(s.stack().is_empty());
        assert_eq!(s.life(B), life);
        s.to_turn(B, Upkeep);
    }
}
// A real one: an enchantment every turn. [CR 702.50a]
#[test]
fn enduring_ideal() {
    let s = Scenario::new().battlefield(A, "7 Plains").hand(A, "Enduring Ideal");
    let s = s.library(A, "5 Forest; 3 Glorious Anthem; 5 Forest").library(B, "9 Forest");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Enduring Ideal").pass().pass().select(&["Glorious Anthem#1"]);
    s.to_turn(B, Upkeep).to_turn(A, Upkeep).resolve().pass().pass();
    s.select(&["Glorious Anthem#1"]);
    let n = s.names(A, Zone::Battlefield).iter().filter(|n| *n == "Glorious Anthem").count();
    assert_eq!(n, 2);
}

// ---- Aura swap ----

// The other Aura is attached to what this one was attached to. [CR 702.65a, 701.12e]
#[test]
fn aura_swap() {
    let s = scene("3 Island; Hill Giant; Arcanum Wings (on Hill Giant)", "").hand(A, "Big Coat");
    let mut s = s.start(A, PrecombatMain);
    s.activate("Arcanum Wings").pay().pass().pass().select(&["Big Coat"]);
    assert_eq!(pt(&s, "Hill Giant"), (6, 6));
    assert!(!s.game.chars(s.permanent("Hill Giant")).has(Keyword::Flying));
    let coat = s.permanent("Big Coat");
    let giant: Entity = s.permanent("Hill Giant").into();
    assert_eq!(s.game.object(coat).unwrap().attached, Some(giant));
    assert_eq!(s.names(A, Zone::Hand), ["Arcanum Wings"]);
}
// The only Aura can't enchant that creature. [CR 702.65b, 702.65b#1]
#[test]
fn an_aura_that_does_not_fit() {
    let s = scene("3 Island; Hill Giant; Arcanum Wings (on Hill Giant)", "").hand(A, "Green Coat");
    let mut s = s.start(A, PrecombatMain);
    s.activate("Arcanum Wings").pay().pass().pass();
    if s.decision().reason != Reason::Priority {
        s.select(&["Green Coat"]);
    }
    assert_eq!(s.names(A, Zone::Hand), ["Green Coat"]);
    assert!(s.game.chars(s.permanent("Hill Giant")).has(Keyword::Flying));
}
// Its owner is another player. [CR 702.65b, 702.65b#2, 701.12d]
#[test]
fn an_aura_of_somebody_else() {
    let s = scene("3 Island; Hill Giant", "Arcanum Wings (on Hill Giant)");
    let mut s = s.hand(A, "Big Coat; Steal").start(A, PrecombatMain);
    s.cast_at(A, "Steal", "Arcanum Wings").resolve();
    s.activate("Arcanum Wings").pay().pass().pass();
    if s.decision().reason != Reason::Priority {
        s.select(&["Big Coat"]);
    }
    assert_eq!(s.names(A, Zone::Hand), ["Big Coat"]);
    assert_eq!(pt(&s, "Hill Giant"), (3, 3));
}
