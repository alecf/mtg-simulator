//! Keyword actions about counters, and about what a permanent can become without that being a
//! characteristic. CR 701.35, 701.37, 701.41, 701.43, 701.47, 701.60, 701.64, 701.68, 701.71.

use Step::*;
use mtg_cards::scenario::*;
use mtg_engine::types::{CardType, Designation::*};

const CARDS: &str = r#"[
  (name: "Kill", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [])], effects: [Destroy(Target(0))])]),
  (name: "Blank", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [
      Lasting(what: Target(0), does: [LoseAbilities])])]),
  (name: "Steal", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [
      Untap(Target(0)),
      Lasting(what: Target(0), does: [Control(You), Gain([Keyword(Haste)])])])]),
  (name: "Mirror", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [Create(token: CopyOf(of: Target(0)))])]),
  (name: "Suspect It", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [Act(act: Suspect, what: Target(0))])]),
  (name: "Suspicious", types: [Enchantment], abilities: [
    Triggered(when: Does(act: Suspect), body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Stone", types: [Artifact], abilities: [
    Activated(cost: [Mana("{0}")], body: (effects: [Act(act: Harness)])),
    Triggered(when: Does(act: Harness, what: [This]),
      body: (effects: [GainLife(who: You, amount: N(1))])),
    Static(only_if: Is(This, [Designated(Harnessed)]), does: [Gain([
      Triggered(when: Step(step: End, whose: You),
        body: (effects: [GainLife(who: You, amount: N(5))]))])])]),
  (name: "Blighter", types: [Enchantment], abilities: [
    Activated(cost: [Blight(count: N(1), slot: "it")], body: (effects: [
      GainLife(who: You, amount: Power(Slot("it")))])),
    Triggered(when: Does(act: Blight, who: You), body: (effects: [
      GainLife(who: You, amount: N(10))]))]),
  (name: "No Counters", types: [Enchantment], abilities: [
    Cant(what: PutCounters([Type(Creature)]))]),
  (name: "All Subtypes", types: [Creature], power: 1, toughness: 1, abilities: [
    Static(does: [EverySubtype(Creature)])]),
  (name: "Mover", types: [Artifact], abilities: [
    Activated(cost: [Tap], body: (effects: [Untap(This)]))]),
  (name: "Exert Twice", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [
      Act(act: Exert, what: Target(0)), Act(act: Exert, what: Target(0))])]),
]"#;

/// Battlefield and hand of A, then of B.
fn play(a: [&str; 2], b: [&str; 2]) -> Play {
    Scenario::new()
        .define(CARDS)
        .battlefield(A, a[0])
        .hand(A, a[1])
        .library(A, "8 Forest")
        .battlefield(B, b[0])
        .hand(B, b[1])
        .library(B, "8 Forest")
        .start(A, PrecombatMain)
}
const NOBODY: [&str; 2] = ["", ""];

fn size(s: &Play, name: &str) -> (i32, i32) {
    let c = s.game.chars(s.permanent(name));
    (c.power.unwrap(), c.toughness.unwrap())
}
fn counters(s: &Play, name: &str, kind: &str) -> u32 {
    let o = s.game.object(s.permanent(name)).unwrap();
    o.counters.iter().find(|(k, _)| **k == CounterKind::new(kind)).map_or(0, |(_, n)| *n)
}
fn is(s: &Play, name: &str, d: mtg_engine::types::Designation) -> bool {
    s.game.chars(s.permanent(name)).designations.contains(d)
}
/// Cast it and choose the only one there is while it resolves.
fn cast_and_choose(s: &mut Play, spell: &str, only: &str) {
    s.cast(A, spell).pay().pass().pass().expects(A, Reason::ChooseObjects).select(&[only]);
}
fn can_activate(s: &Play, name: &str) -> bool {
    let it = s.permanent(name);
    s.options().iter().any(|c| matches!(c, Choice::Activate { obj, .. } if *obj == it))
}
fn sorted(mut v: Vec<String>) -> Vec<String> {
    v.sort();
    v
}
fn count(s: &Play, p: PlayerId, name: &str) -> usize {
    s.names(p, Zone::Battlefield).iter().filter(|n| *n == name).count()
}

// ---- Support ----

// Up to two targets, one counter each. [CR 701.41a]
#[test]
fn unity_of_purpose() {
    let mut s = play(
        ["4 Island; Hill Giant (tapped); Gray Ogre (tapped)", "Unity of Purpose"],
        ["Craw Wurm (tapped)", ""],
    );
    s.begin_cast(A, "Unity of Purpose").target(&["Hill Giant", "Craw Wurm"]).pay().resolve();
    assert_eq!((size(&s, "Hill Giant"), size(&s, "Craw Wurm")), ((4, 4), (7, 5)));
    assert_eq!(
        (s.tapped("Hill Giant"), s.tapped("Gray Ogre"), s.tapped("Craw Wurm")),
        (false, true, true)
    );
}

// On a permanent it is about other creatures. [CR 701.41a]
#[test]
fn saddleback_lagac() {
    let mut s = play(["4 Forest; Hill Giant", "Saddleback Lagac"], ["Gray Ogre", ""]);
    s.cast_and_resolve(A, "Saddleback Lagac");
    assert_eq!(sorted(s.candidates()), ["Gray Ogre", "Hill Giant"]);
    s.target(&["Hill Giant"]).resolve();
    assert_eq!((size(&s, "Hill Giant"), size(&s, "Gray Ogre")), ((4, 4), (2, 2)));
}

// ---- Monstrosity ----

// Only once, whatever X is. The other ability knows X. [CR 701.37a, 701.37b, 701.37c]
#[test]
fn hydra_broodmaster() {
    let mut s = play(["Hydra Broodmaster; 12 Forest", ""], NOBODY);
    s.activate("Hydra Broodmaster").x(2).pay().resolve();
    assert_eq!((size(&s, "Hydra Broodmaster"), s.stack().len()), ((9, 9), 1));
    s.resolve();
    assert_eq!((count(&s, A, "Hydra Token"), size(&s, "Hydra Token")), (2, (2, 2)));
    s.activate("Hydra Broodmaster").x(3).pay().resolve();
    assert_eq!((size(&s, "Hydra Broodmaster"), s.stack().len()), ((9, 9), 0));
}
// If it has left, it doesn't become monstrous. [CR 701.37b]
#[test]
fn monstrous_too_late() {
    let mut s = play(["Hydra Broodmaster; 5 Forest", ""], ["", "Kill"]);
    s.activate("Hydra Broodmaster").x(2).pay();
    s.pass().cast_at(B, "Kill", "Hydra Broodmaster").resolve();
    s.resolve().priority(A);
    assert_eq!((count(&s, A, "Hydra Token"), s.stack().len()), (0, 0));
}
// It isn't an ability, nor copied. [CR 701.37b]
#[test]
fn domesticated_hydra() {
    let mut s = play(["Domesticated Hydra; 4 Forest", "Blank; Mirror"], NOBODY);
    let trample = |s: &Play, o| s.game.chars(o).has(mtg_engine::card::Keyword::Trample);
    let hydra = s.permanent("Domesticated Hydra");
    assert!(!trample(&s, hydra));
    s.activate("Domesticated Hydra").x(1).pay().resolve();
    assert!(trample(&s, hydra) && is(&s, "Domesticated Hydra", Monstrous));
    s.cast_at(A, "Mirror", "Domesticated Hydra").resolve();
    let copy = s.permanent("Domesticated Hydra#2");
    let copy = if copy == hydra { s.permanent("Domesticated Hydra#1") } else { copy };
    let c = s.game.chars(copy);
    assert!(!c.designations.contains(Monstrous) && !trample(&s, copy));
    let mut s = play(["Domesticated Hydra; 4 Forest", "Blank"], NOBODY);
    s.activate("Domesticated Hydra").x(1).pay().resolve();
    s.cast_at(A, "Blank", "Domesticated Hydra").resolve();
    assert!(is(&s, "Domesticated Hydra", Monstrous));
}

// ---- Amass ----

// [CR 701.47a]
#[test]
fn relentless_advance() {
    let mut s = play(["8 Island; Easterling Vanguard", "2 Relentless Advance; Kill"], NOBODY);
    cast_and_choose(&mut s, "Relentless Advance", "Zombie Army Token");
    assert_eq!((size(&s, "Zombie Army Token"), count(&s, A, "Zombie Army Token")), ((3, 3), 1));
    cast_and_choose(&mut s, "Relentless Advance", "Zombie Army Token");
    assert_eq!((size(&s, "Zombie Army Token"), count(&s, A, "Zombie Army Token")), ((6, 6), 1));
    // It becomes an Orc as well, and keeps its name.
    s.cast_at(A, "Kill", "Easterling Vanguard").resolve().pass().pass();
    s.select(&["Zombie Army Token"]);
    let c = s.game.chars(s.permanent("Zombie Army Token")).clone();
    let kinds: Vec<_> = c.subtypes.iter().map(|t| t.name()).collect();
    assert_eq!((c.power, kinds), (Some(7), vec!["Zombie", "Army", "Orc"]));
}
// [CR 701.47a]
#[test]
fn several_armies() {
    let mut s = play(["4 Island; All Subtypes; Hill Giant", "Relentless Advance"], NOBODY);
    cast_and_choose(&mut s, "Relentless Advance", "All Subtypes");
    assert_eq!((size(&s, "All Subtypes"), count(&s, A, "Zombie Army Token")), ((4, 4), 0));
}
// "The Army you amassed" is the one chosen, even if it got no counters. Without any it is a
// 0/0 that dies only after the spell has resolved. [CR 701.47b, 701.47c]
#[test]
fn widespread_brutality() {
    let mut s = play(
        ["4 Mountain; Swamp; Hill Giant", "Widespread Brutality"],
        ["Gray Ogre; Craw Wurm", ""],
    );
    cast_and_choose(&mut s, "Widespread Brutality", "Zombie Army Token");
    assert_eq!((s.damage("Hill Giant"), s.damage("Craw Wurm")), (2, 2));
    assert_eq!((s.damage("Zombie Army Token"), s.names(B, Zone::Graveyard).len()), (0, 1));
    let mut s = play(
        ["4 Mountain; Swamp; All Subtypes; Honor of the Pure; No Counters", "Widespread Brutality"],
        ["Craw Wurm", ""],
    );
    cast_and_choose(&mut s, "Widespread Brutality", "All Subtypes");
    assert_eq!((size(&s, "All Subtypes"), s.damage("Craw Wurm")), ((1, 1), 1));
}

// ---- Blight ----

// [CR 701.68a, 701.68c]
#[test]
fn sinister_gnarlbark() {
    let mut s = play(["Sinister Gnarlbark; Hill Giant", ""], ["Gray Ogre", ""]);
    s.to(End).pass().pass().expects(A, Reason::ChooseObjects);
    assert_eq!(s.candidates().len(), 2);
    s.select(&["Hill Giant"]);
    assert_eq!((size(&s, "Hill Giant"), s.names(A, Zone::Hand).len()), ((2, 2), 1));
}
// All on one creature, which doesn't have to survive it. [CR 701.68a, 701.68b, 601.2b]
#[test]
fn wild_unraveling() {
    let start = |field: &str| {
        let field = format!("2 Island; {field}");
        let mut s = play(["Mountain", "Shock"], [&field, "Wild Unraveling"]);
        s.cast_at(A, "Shock", "B").priority(B);
        s
    };
    assert!(!start("").offers("Wild Unraveling"));
    assert!(!start("Hill Giant; No Counters").offers("Wild Unraveling"));
    let mut s = start("Memnite; Hill Giant");
    // There is no mana for the other choice.
    s.begin_cast(B, "Wild Unraveling").target(&["Shock"]).pay();
    s.expects(B, Reason::PayCost);
    s.select(&["Memnite"]).resolve();
    assert_eq!(s.names(B, Zone::Graveyard), ["Memnite", "Wild Unraveling"]);
    assert_eq!(s.life(B), 20);
    let mut s = start("Swamp; Hill Giant");
    s.begin_cast(B, "Wild Unraveling").expects(B, Reason::HowToPay);
    s.choose(Choice::PayWith(1)).target(&["Shock"]).pay().resolve();
    assert_eq!((size(&s, "Hill Giant"), s.tapped("Swamp")), ((3, 3), true));
}
// "The blighted creature", and "whenever you blight". [CR 701.68c, 701.68d]
#[test]
fn blighting_to_activate() {
    let mut s = play(["Blighter; Hill Giant; Memnite", ""], NOBODY);
    s.activate("Blighter").expects(A, Reason::PayCost).select(&["Hill Giant"]);
    assert_eq!(s.stack().len(), 2);
    s.resolve();
    assert_eq!(s.life(A), 30, "the trigger is above it");
    s.resolve();
    assert_eq!(s.life(A), 32);
}
// Even if there was nothing to put counters on. [CR 701.68d]
#[test]
fn blighting_nothing() {
    let defs = r#"[(name: "Rot", mana_cost: "{0}", types: [Sorcery], abilities: [
      Spell(effects: [Act(act: Blight, count: N(3))])])]"#;
    let mut s = Scenario::new()
        .define(CARDS)
        .define(defs)
        .battlefield(A, "Blighter")
        .hand(A, "Rot")
        .start(A, PrecombatMain);
    s.cast_and_resolve(A, "Rot").resolve();
    assert_eq!(s.life(A), 30);
}

// ---- Empower Jace ----

// One Jace token gets all of them; another planeswalker or card doesn't. [CR 701.71a]
#[test]
fn keeper_of_the_quiet_hour() {
    let mut s =
        play(["6 Island; Chandra Nalaar (3 loyalty)", "2 Keeper of the Quiet Hour"], NOBODY);
    s.cast_and_resolve(A, "Keeper of the Quiet Hour").pass().pass().select(&["Jace Token"]);
    let jace = |s: &Play| {
        let v = s.names(A, Zone::Battlefield);
        let name = v.into_iter().find(|n| n.contains("Jace")).unwrap();
        (counters(s, &name, "loyalty"), name)
    };
    let (loyalty, name) = jace(&s);
    assert_eq!((loyalty, name.as_str()), (2, "Jace Token"));
    assert!(s.game.chars(s.permanent(&name)).is(CardType::Planeswalker));
    s.cast_and_resolve(A, "Keeper of the Quiet Hour").pass().pass().select(&["Jace Token"]);
    assert_eq!((jace(&s).0, count(&s, A, &name)), (4, 1));
    s.activate_nth(&name, 1).resolve();
    assert_eq!((jace(&s).0, s.names(A, Zone::Hand).len()), (1, 1));
}

// ---- Suspect ----

// [CR 701.60a, 701.60c]
#[test]
fn convenient_target() {
    let mut s =
        play(["Mountain; Hill Giant", "Convenient Target; Kill"], ["Gray Ogre; Craw Wurm", ""]);
    s.begin_cast(A, "Convenient Target").target(&["Gray Ogre"]).pay().resolve();
    s.resolve();
    assert_eq!((size(&s, "Gray Ogre"), is(&s, "Gray Ogre", Suspected)), ((3, 3), true));
    s.cast_at(A, "Kill", "Convenient Target").resolve();
    assert!(is(&s, "Gray Ogre", Suspected), "it stays that way");
    s.to(DeclareAttackers).attack(&["Hill Giant"]).to(DeclareBlockers);
    assert_eq!((s.can_block("Gray Ogre").len(), s.can_block("Craw Wurm").len()), (0, 1));
    s.to_turn(B, DeclareAttackers).attack(&["Gray Ogre"]);
    s.to(PostcombatMain);
    assert_eq!(s.life(A), 18, "one creature can't block it");
}
// [CR 701.60b, 701.60d]
#[test]
fn repeat_offender() {
    let mut s = play(["Repeat Offender; 6 Swamp; Suspicious", "Suspect It; Mirror; Blank"], NOBODY);
    s.activate("Repeat Offender").pay().resolve();
    assert!(is(&s, "Repeat Offender", Suspected));
    s.resolve().cast_at(A, "Suspect It", "Repeat Offender").resolve();
    assert_eq!((s.life(A), s.stack().len()), (21, 0), "it was suspected already");
    s.activate("Repeat Offender").pay().resolve();
    assert_eq!(size(&s, "Repeat Offender"), (3, 2));
    s.cast_at(A, "Blank", "Repeat Offender").resolve();
    let c = s.game.chars(s.permanent("Repeat Offender"));
    assert!(c.abilities.is_empty() && c.designations.contains(Suspected));
    s.cast_at(A, "Mirror", "Repeat Offender").resolve();
    let all =
        s.game.battlefield().iter().filter(|o| s.game.chars(**o).designations.contains(Suspected));
    assert_eq!((all.count(), count(&s, A, "Repeat Offender")), (1, 2));
}
// [CR 701.60a]
#[test]
fn absolving_lammasu() {
    let mut s =
        play(["5 Plains; Hill Giant", "Absolving Lammasu; 2 Suspect It; Kill"], ["Gray Ogre", ""]);
    s.cast_at(A, "Suspect It", "Hill Giant").resolve();
    s.cast_at(A, "Suspect It", "Gray Ogre").resolve();
    assert_eq!(s.game.chars(s.permanent("Gray Ogre")).abilities.len(), 2);
    s.cast_and_resolve(A, "Absolving Lammasu").resolve();
    for name in ["Hill Giant", "Gray Ogre"] {
        assert!(!is(&s, name, Suspected));
        assert!(s.game.chars(s.permanent(name)).abilities.is_empty());
    }
    s.cast_at(A, "Kill", "Absolving Lammasu").resolve().target(&["Gray Ogre"]).resolve();
    assert_eq!((s.life(A), is(&s, "Gray Ogre", Suspected)), (23, true));
}

// ---- Harness ----

// [CR 701.64a, 701.64b]
#[test]
fn harnessing() {
    let mut s = play(["Stone", ""], NOBODY);
    s.activate("Stone").pay().resolve();
    assert_eq!((is(&s, "Stone", Harnessed), s.stack().len()), (true, 1));
    s.resolve().activate("Stone").pay().resolve();
    assert!(s.stack().is_empty());
    s.to(End).resolve();
    assert_eq!(s.life(A), 26);
}

// ---- Detain ----

// Until the next turn of the one who did it. [CR 701.35a]
#[test]
fn lyev_skyknight() {
    let start = |at: &str| {
        let mut s = play(["3 Plains; Island", "Lyev Skyknight"], ["Hill Giant; Mover", ""]);
        s.cast(A, "Lyev Skyknight").pay().resolve();
        assert!(!s.candidates().contains(&"Forest".to_string()));
        s.target(&[at]).resolve();
        s
    };
    let mut s = start("Hill Giant");
    s.pass().priority(B);
    assert!(can_activate(&s, "Mover"));
    s.to_turn(B, PrecombatMain);
    assert_eq!(s.can_attack(), [""; 0]);
    s.to_turn(A, PrecombatMain);
    s.to_turn(B, PrecombatMain);
    assert_eq!(s.can_attack(), ["Hill Giant"]);
    let mut s = start("Mover");
    s.pass().priority(B);
    assert!(!can_activate(&s, "Mover"));
    s.to_turn(A, Upkeep).pass().priority(B);
    assert!(can_activate(&s, "Mover"));
}

// ---- Exert ----

// [CR 701.43a, 701.43d, 508.1g, 607.2h]
#[test]
fn watchful_naga() {
    let start = |yes| {
        let mut s = play(["Watchful Naga; Hill Giant", ""], NOBODY);
        s.to(DeclareAttackers).attack(&["Watchful Naga", "Hill Giant"]);
        s.yes_no(A, Reason::MayPay, yes);
        s
    };
    let hand = |s: &Play| s.names(A, Zone::Hand).len();
    let mut s = start(true);
    s.priority(A);
    assert_eq!(s.stack(), ["Watchful Naga ability"]);
    s.resolve();
    assert_eq!(hand(&s), 1);
    s.to_turn(B, PrecombatMain).to_turn(A, Upkeep);
    assert_eq!((s.tapped("Watchful Naga"), s.tapped("Hill Giant")), (true, false));
    s.to_turn(B, PrecombatMain).to_turn(A, Upkeep);
    assert!(!s.tapped("Watchful Naga"));
    let mut s = start(false);
    assert_eq!((s.stack().len(), hand(&s)), (0, 0));
    s.to_turn(B, PrecombatMain).to_turn(A, Upkeep);
    assert!(!s.tapped("Watchful Naga"));
}
// "Whenever you exert a creature", and nothing to do "when you do". [CR 701.43d]
#[test]
fn trueheart_twins() {
    let mut s = play(["Trueheart Twins; Watchful Naga", ""], NOBODY);
    s.to(DeclareAttackers).attack(&["Trueheart Twins", "Watchful Naga"]);
    s.yes_no(A, Reason::MayPay, true).yes_no(A, Reason::MayPay, true);
    // Two of these, and the one of Watchful Naga.
    while s.decision().reason == Reason::TriggerOrder {
        s.answer(Answer::Choose(0));
    }
    assert_eq!(s.stack().len(), 3);
    s.resolve().resolve().resolve();
    assert_eq!((size(&s, "Watchful Naga"), s.names(A, Zone::Hand).len()), ((4, 2), 1));
}
// Untapped, or several times: all of it is over after the same untap step.
// [CR 701.43b]
#[test]
fn exerted_twice() {
    let mut s = play(["Hill Giant (tapped)", "Exert Twice"], NOBODY);
    s.cast_at(A, "Exert Twice", "Hill Giant").resolve();
    s.to_turn(B, PrecombatMain).to_turn(A, Upkeep);
    assert!(s.tapped("Hill Giant"));
    s.to_turn(B, PrecombatMain).to_turn(A, Upkeep);
    assert!(!s.tapped("Hill Giant"));
}
// As a cost, though not of what has left. If it isn't theirs any more it untaps, since that
// isn't during the untap step of the player who exerted it. [CR 701.43a, 701.43c]
#[test]
fn steward_of_solidarity() {
    let mut s = play(["", "Steal"], ["Steward of Solidarity", ""]);
    s.cast_at(A, "Steal", "Steward of Solidarity").resolve();
    s.activate("Steward of Solidarity").resolve();
    assert_eq!(count(&s, A, "Warrior Token"), 1);
    s.to_turn(B, Upkeep);
    assert!(!s.tapped("Steward of Solidarity"));
    let mut s = play(["Steward of Solidarity", ""], NOBODY);
    s.activate("Steward of Solidarity").resolve();
    s.to_turn(B, PrecombatMain).to_turn(A, Upkeep);
    assert!(s.tapped("Steward of Solidarity"));
}
