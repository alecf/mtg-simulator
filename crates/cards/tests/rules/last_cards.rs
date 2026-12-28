//! What single cards ask of the engine and nothing else does.

use Step::*;
use mtg_cards::scenario::*;

const CARDS: &str = r#"[
  (name: "Toll", types: [Enchantment], abilities: [Must(what: Attack(what: [Type(Creature),
    ControlledBy(Opponents)], if_attacks: [Type(Creature), ControlledBy(Controller(Slot("it")))]))]),
  (name: "Joiner", types: [Creature], power: 3, toughness: 4, abilities: [Must(what: Attack(
    what: [This], if_attacks: [Type(Creature), ControlledBy(You)]))]),
  (name: "Bey", types: [Creature], power: 4, toughness: 3, abilities: [Must(what: Attack(
    what: [Type(Creature), ControlledBy(You)], if_attacks: [This]))]),
  (name: "One at a Time", types: [Artifact], abilities: [Cant(what: AttackMoreThan(n: 1, what: []))]),
  (name: "Pride", types: [Creature], power: 3, toughness: 3,
    abilities: [Must(what: BeBlocked(what: [This], exactly: true))]),
  (name: "Bear Bait", types: [Creature], power: 1, toughness: 1,
    abilities: [Must(what: BeBlocked(what: [This], by: [Subtype("Bear")]))]),
  (name: "Twice", types: [Creature], power: 2, toughness: 7,
    abilities: [Must(what: BeBlocked(what: [This])), Must(what: BeBlocked(what: [This], least: 2))]),
  (name: "Armed", types: [Creature], power: 4, toughness: 6, abilities: [MoreBlocks(what: [This], n: 1,
    times: Count(All([Subtype("Equipment"), AttachedTo([This])])))]),
  (name: "Homebody", types: [Creature], power: 4, toughness: 4,
    abilities: [Cant(what: Attack(what: [This]), only_if: ExtraTurn)]),
  (name: "Again", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [ExtraTurn()])]),
  (name: "Stick", types: [Artifact], subtypes: ["Equipment"], abilities: [Named(word: Equip, cost: [Mana("{1}")])]),
  (name: "Prison", types: [Enchantment], abilities: [AttackCost(whom: You, cost: [Mana("{2}")])]),
  (name: "Drums", types: [Enchantment], abilities: [Cant(what: BeBlockedByFewerThan(n: 2,
    what: [Type(Creature), ControlledBy(You)]))]),
  (name: "Shout", mana_cost: "{0}", types: [Instant], abilities: [Spell(effects: [GainLife(who: You,
    amount: Count(All([Type(Creature), HadToAttack])))])]),
]"#;

fn table(mine: &str, theirs: &str) -> Scenario {
    Scenario::new().define(CARDS).battlefield(A, mine).battlefield(B, theirs)
}
fn attacks(mine: &str, theirs: &str) -> Vec<String> {
    table(mine, theirs).start(A, BeginCombat).legal()
}
fn blocks(mine: &str, attackers: &[&str], theirs: &str) -> Vec<String> {
    let mut s = table(mine, theirs).start(A, BeginCombat);
    s.attack(attackers).legal()
}

// "If a creature an opponent controls attacks, all creatures that opponent controls attack if
// able." Nobody has to begin. [CR 508.1d]
#[test]
fn all_or_none() {
    let two = "Memnite; Hill Giant";
    assert_eq!(attacks(two, "Toll"), ["", "Memnite, Hill Giant"]);
    assert_eq!(attacks("Memnite; Hill Giant; Toll", "").len(), 4, "it is about opponents");
    assert_eq!(attacks("Memnite; Hill Giant (tapped); Runeclaw Bear", "Toll").len(), 2);
    // One that has to attack takes the others along.
    assert_eq!(attacks("Memnite; Juggernaut", "Toll"), ["Memnite, Juggernaut"]);
    // As many as can: one, whichever.
    assert_eq!(attacks(two, "Toll; One at a Time"), ["", "Hill Giant", "Memnite"]);
}

// Nobody has to pay for one that could join. [CR 508.1d]
#[test]
fn joining_for_a_price() {
    let legal = attacks("Memnite; Hill Giant; 4 Plains", "Toll; Prison");
    assert_eq!(legal.len(), 4, "{legal:?}");
}

// [CR 508.1d]
#[test]
fn one_that_joins_and_one_that_leads() {
    assert_eq!(attacks("Joiner; Memnite", ""), ["", "Joiner", "Joiner, Memnite"]);
    assert_eq!(attacks("Bey; Memnite", ""), ["", "Bey, Memnite", "Memnite"]);
    // The Joiner attacks because it has to, if another one does. [CR 506.7]
    let mut s = table("Joiner; Memnite", "").hand(A, "Shout").start(A, BeginCombat);
    s.attack(&["Joiner", "Memnite"]).cast(A, "Shout").resolve();
    assert_eq!(s.life(A), 21);
}

// "Must be blocked by exactly one creature if able." [CR 509.1c]
#[test]
fn by_exactly_one() {
    let two = "Memnite; Hill Giant";
    assert_eq!(blocks("Pride", &["Pride"], two).len(), 2, "one or the other");
    // With menace that isn't possible, so anything is legal. [CR 509.1b]
    let menace = "Pride; Drums";
    assert_eq!(blocks(menace, &["Pride"], two), ["", "Memnite > Pride, Hill Giant > Pride"]);
    // Each of three is blocked by one, and there are six ways.
    let v = blocks("3 Pride", &["Pride", "Pride#2", "Pride#3"], "3 Memnite");
    assert_eq!(v.len(), 6, "{v:?}");
}

// "Must be blocked by a Bear if able": one of them. [CR 509.1c]
#[test]
fn by_one_of_a_kind() {
    let v = blocks("Bear Bait", &["Bear Bait"], "2 Runeclaw Bear; Memnite");
    assert_eq!(v.len(), 6, "one Bear or both, with the Memnite or not: {v:?}");
    assert_eq!(blocks("Bear Bait", &["Bear Bait"], "Memnite").len(), 2);
}

// "Must be blocked if able, and must be blocked by two or more creatures if able." [CR 509.1c]
#[test]
fn by_two_or_more() {
    assert_eq!(blocks("Twice", &["Twice"], "Memnite"), ["Memnite > Twice"]);
    assert_eq!(blocks("Twice", &["Twice"], "2 Memnite; Hill Giant").len(), 4);
}

// "An additional creature for each Equipment attached to it." [CR 509.1a]
#[test]
fn more_blocks_for_each() {
    let start = |theirs| {
        let mine = "Memnite; Hill Giant; Runeclaw Bear";
        blocks(mine, &["Memnite", "Hill Giant", "Runeclaw Bear"], theirs).len()
    };
    assert_eq!(start("Armed"), 1 + 3);
    assert_eq!(start("Armed; Stick (on Armed)"), 1 + 3 + 3);
    assert_eq!(start("Armed; Stick (on Armed); Stick (on Armed)"), 8);
}

// An extra turn is one that an effect made, whoever takes it. [CR 500.7]
#[test]
fn not_in_an_extra_turn() {
    let s = Scenario::new().define(CARDS).battlefield(A, "Homebody").hand(A, "Again");
    let mut s = s.library(A, "9 Plains").library(B, "9 Plains").start(A, PrecombatMain);
    s.cast(A, "Again").resolve().to(BeginCombat);
    assert_eq!(s.legal(), ["", "Homebody"]);
    s.to_turn(A, BeginCombat);
    assert_eq!(s.legal(), [""]);
    s.to_turn(B, PrecombatMain).to_turn(A, BeginCombat);
    assert_eq!(s.legal(), ["", "Homebody"]);
}
