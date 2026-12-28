//! The rest of what single cards that are played a great deal ask for: attacking alone, exile until
//! somebody is the monarch, whose ability destroyed it, counters that stay, mana for colors only.

use Step::*;
use mtg_cards::scenario::*;
use mtg_engine::{decision::Reason, types::CounterKind};

const CARDS: &str = r#"[
  (name: "Bear", types: [Creature], power: 2, toughness: 2),
  (name: "Giant", types: [Creature], subtypes: ["Giant"], power: 3, toughness: 3),
  (name: "Box", types: [Artifact]),
  (name: "Hermit", types: [Creature], power: 1, toughness: 4, abilities: [
    Cant(what: AttackBeside([This])),
    Triggered(when: Unblocked(what: [This, AttackingWhom(Players)]), body: (effects: [
      SetLife(who: TriggeringPlayer, to: N(1)),
      Rules(rules: [Cant(what: AssignCombatDamage([This]))], until: EndOfCombat)]))]),
  (name: "Jailer", mana_cost: "{0}", types: [Artifact], abilities: [
    Triggered(when: Moves(what: [This], to: Battlefield), body: (
      targets: [(what: [Type(Creature), ControlledBy(Opponents)])],
      effects: [ExileUntilMonarch(what: Target(0), who: Opponents)]))]),
  (name: "Crown", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Player])], effects: [Take(who: Target(0), title: Monarch)])]),
  (name: "Justice", types: [Enchantment], abilities: [
    Triggered(when: Destroyed(what: [Not(Type(Creature)), ControlledBy(You)], by: Opponents),
      body: (effects: [LoseLife(who: TriggeringPlayer, amount: N(1))]))]),
  (name: "Smash", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [In(Battlefield)])], effects: [Destroy(Target(0))])]),
  (name: "Give Up", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Player])], effects: [Sacrifice(who: Target(0), what: [Type(Artifact)])])]),
  (name: "Lasting Stun", types: [Enchantment], abilities: [
    Cant(what: RemoveCounters(kind: "stun", from: [ControlledBy(Opponents)]))]),
  (name: "Stun", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [
      Tap(Target(0)), PutCounters(kind: "stun", on: Target(0))])]),
  (name: "Keeper", types: [Enchantment], abilities: [
    Cant(what: TriggersRemove(by: You, what: [In(Battlefield), Type(Creature), ControlledBy(You)]))]),
  (name: "Toll", types: [Enchantment], abilities: [
    Triggered(when: Step(step: Upkeep, whose: Players), body: (effects: [
      Sacrifice(who: Players, what: [Type(Creature)])]))]),
  (name: "Altar", types: [Artifact], abilities: [
    Activated(cost: [Sacrifice(what: [Type(Creature)])], body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Eater", types: [Artifact], abilities: [
    Triggered(when: Moves(what: [Type(Artifact), Not(This)], to: Battlefield), body: (
      targets: [(what: [Type(Creature)])],
      effects: [Move(what: Target(0), to: Exile, slot: "exiled"), Link("exiled")])),
    Static(what: [This], does: [
      CardTypes(types: [Creature], keep: true),
      Base(power: Power(Last(All([In(Exile), Type(Creature), Among(Linked("exiled"))]))),
        toughness: Toughness(Last(All([In(Exile), Type(Creature), Among(Linked("exiled"))])))),
      CreatureTypesOf(Last(All([In(Exile), Type(Creature), Among(Linked("exiled"))])))],
      only_if: Exists([In(Exile), Type(Creature), Among(Linked("exiled"))]))]),
  (name: "Trinket", mana_cost: "{0}", types: [Artifact]),
  (name: "Well", types: [Artifact], abilities: [
    Activated(cost: [Tap], body: (effects: [
      AddManaOf(choices: These([White]), only: [NotGeneric]),
      AddManaOf(choices: These([Green]), only: [NotGeneric])]))]),
  (name: "Plain", mana_cost: "{1}", types: [Artifact]),
  (name: "Two", mana_cost: "{G}{W}", types: [Artifact]),
  (name: "Mixed", mana_cost: "{1}{G}", types: [Artifact]),
  (name: "Watcher", types: [Creature], power: 2, toughness: 5, abilities: [Keyword(Defender),
    AttackAsThough(what: [This], lacks: Defender, whom: Those(Players, [AttackedLastTurn(You)]))]),
  (name: "Charm", mana_cost: "{W}", types: [Enchantment], subtypes: ["Aura"], abilities: [
    Enchant([Type(Creature)])]),
  (name: "Coat", mana_cost: "{W}", types: [Enchantment], subtypes: ["Aura"], abilities: [
    Enchant([In(Battlefield)])]),
  (name: "Ties", mana_cost: "{W}", types: [Enchantment], subtypes: ["Aura"], abilities: [
    Enchant([Type(Artifact)])]),
  (name: "Back", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [Move(what: All([In(Graveyard), OwnedBy(You), Subtype("Aura")]), to: Battlefield,
      onto: Some([Type(Creature)]))])]),
  (name: "Quiet", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [In(Stack), OneOf([ActivatedAbility, TriggeredAbility])])], effects: [
      Counter(Target(0)), ThisWay("it"),
      Lasting(what: Those(SourceOf(Slot("it")), [In(Battlefield), Type(Creature)]), does: [LoseAbilities],
        until: Forever)])]),
  (name: "Tapper", types: [Creature], power: 1, toughness: 1, abilities: [
    Activated(cost: [Tap], body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Tap Box", types: [Artifact], abilities: [
    Activated(cost: [Tap], body: (effects: [GainLife(who: You, amount: N(1))]))]),
]"#;

fn three() -> Scenario {
    Scenario::of(3).define(CARDS)
}
fn scene() -> Scenario {
    Scenario::new().define(CARDS)
}
fn there(s: &Play, p: PlayerId, name: &str) -> bool {
    s.names(p, Zone::Battlefield).iter().any(|n| n == name)
}
fn stun(s: &Play, on: &str) -> u32 {
    let all = &s.game.object(s.permanent(on)).unwrap().counters;
    all.get(&CounterKind::new("stun")).copied().unwrap_or(0)
}

// Neither with another, nor another beside it, whomever they attack. [CR 506.5, 508.1c]
#[test]
fn it_attacks_alone() {
    let s = three().battlefield(A, "Hermit; Bear; Giant").start(A, DeclareAttackers);
    let mut both = s.clone();
    both.attack_at(&[("Bear", "B"), ("Giant", "C")]);
    let mut alone = s.clone();
    alone.attack_at(&[("Hermit", "B")]);
    let beside = std::panic::catch_unwind(move || {
        let mut s = s;
        s.attack_at(&[("Hermit", "B"), ("Bear", "C")]);
    });
    assert!(beside.is_err());
}

// Only who it attacks, and it deals none itself. [CR 119.5, 509.3g, 510.1a]
#[test]
fn the_player_it_attacks_is_left_with_one() {
    let s = three().battlefield(A, "Hermit").start(A, DeclareAttackers);
    let mut s = s;
    s.attack_at(&[("Hermit", "C")]).to(DeclareBlockers).priority(A).resolve();
    s.to(PostcombatMain);
    assert_eq!((s.life(A), s.life(B), s.life(C)), (20, 20, 1));
}

// Any opponent, also one whose creature it wasn't; not its controller. [CR 610.3, 726.3]
#[test]
fn until_an_opponent_is_the_monarch() {
    let s = three().battlefield(B, "Bear").hand(A, "Jailer; 2 Crown").start(A, PrecombatMain);
    let mut s = s;
    s.cast(A, "Jailer").resolve().target(&["Bear"]).resolve();
    assert!(!there(&s, B, "Bear"));
    s.cast_at(A, "Crown", "A").resolve();
    assert!(!there(&s, B, "Bear"));
    s.cast_at(A, "Crown", "C").resolve();
    assert!(there(&s, B, "Bear"));
}

// Not even if the artifact is gone, and not at all if it happened before it resolved. [CR 610.3b]
#[test]
fn its_source_does_not_matter() {
    let s = three().battlefield(B, "Bear").hand(A, "Jailer; Crown; Smash").start(A, PrecombatMain);
    let mut s = s;
    s.cast(A, "Jailer").resolve().target(&["Bear"]).resolve();
    s.cast_at(A, "Smash", "Jailer").resolve();
    assert!(!there(&s, B, "Bear"));
    s.cast_at(A, "Crown", "B").resolve();
    assert!(there(&s, B, "Bear"));
    let s = three().battlefield(B, "Bear").hand(A, "Jailer; Crown").start(A, PrecombatMain);
    let mut s = s;
    s.cast(A, "Jailer").resolve().target(&["Bear"]).cast_at(A, "Crown", "C").resolve().resolve();
    assert!(there(&s, B, "Bear"));
}

// By what an opponent controls, and only if it is destroyed. [CR 701.8b, 701.21a]
#[test]
fn who_destroyed_it() {
    let start = |who| {
        let s = three().battlefield(A, "Justice; Box; Bear").hand(who, "Smash; Give Up");
        s.start(who, PrecombatMain)
    };
    let mut s = start(C);
    s.cast_at(C, "Smash", "Box").resolve().resolve();
    assert_eq!((s.life(B), s.life(C)), (20, 19));
    let mut s = start(C);
    s.cast_at(C, "Smash", "Bear").resolve();
    assert!(s.stack().is_empty());
    let mut s = start(C);
    s.cast_at(C, "Give Up", "A").resolve();
    assert!(s.stack().is_empty() && !there(&s, A, "Box"));
    let mut s = start(A);
    s.cast_at(A, "Smash", "Box").resolve();
    assert!(s.stack().is_empty());
}

// Nor does it untap: the counter would have to go for that. [CR 101.2, 122.1d]
#[test]
fn counters_that_stay() {
    for with in [false, true] {
        let s = scene().battlefield(A, if with { "Lasting Stun; Giant" } else { "Giant" });
        let s = s.library(A, "9 Bear").library(B, "9 Bear");
        let s = s.battlefield(B, "Bear").hand(A, "2 Stun").start(A, PrecombatMain);
        let mut s = s;
        s.cast_at(A, "Stun", "Bear").resolve().cast_at(A, "Stun", "Giant").resolve();
        s.to_turn(B, Upkeep);
        assert_eq!((stun(&s, "Bear"), s.tapped("Bear")), (u32::from(with), true));
        s.to_turn(A, Upkeep);
        assert_eq!((stun(&s, "Giant"), s.tapped("Giant")), (0, true));
    }
}

// Their triggered abilities, not another player's, and not a cost. [CR 101.2, 118.3]
#[test]
fn what_triggered_abilities_spare() {
    for (whose, there_still) in [(A, true), (B, false)] {
        let s = three().battlefield(A, "Keeper; Bear").battlefield(whose, "Toll");
        let mut s = s.battlefield(C, "Giant").start(A, Upkeep);
        s.resolve();
        assert_eq!((there(&s, A, "Bear"), there(&s, C, "Giant")), (there_still, false));
    }
    let mut s = scene().battlefield(A, "Keeper; Bear; Altar").start(A, PrecombatMain);
    assert!(s.can_activate("Altar"));
    s.activate("Altar").resolve();
    assert_eq!((s.life(A), there(&s, A, "Bear")), (21, false));
}

// [CR 205.1a, 607.2a, 613.4b]
#[test]
fn as_the_last_one_exiled() {
    let s = scene().battlefield(A, "Eater").battlefield(B, "Bear; Giant");
    let mut s = s.hand(A, "2 Trinket").start(A, PrecombatMain);
    let is = |s: &Play| {
        let c = s.game.chars(s.permanent("Eater"));
        (c.power, c.toughness, c.subtypes.iter().map(ToString::to_string).collect::<Vec<_>>())
    };
    s.cast(A, "Trinket").resolve().target(&["Giant"]).resolve();
    assert_eq!(is(&s), (Some(3), Some(3), vec!["Giant".to_string()]));
    s.cast(A, "Trinket").resolve().target(&["Bear"]).resolve();
    assert_eq!(is(&s), (Some(2), Some(2), vec![]));
}

// [CR 107.4b, 106.6]
#[test]
fn mana_for_colors_only() {
    let s = scene().battlefield(A, "Well").hand(A, "Plain; Two; Mixed").start(A, PrecombatMain);
    let mut s = s;
    assert!(s.offers("Two") && !s.offers("Plain") && !s.offers("Mixed"));
    s.activate("Well");
    assert!(s.offers("Two") && !s.offers("Plain") && !s.offers("Mixed"));
    s.cast(A, "Two").resolve();
    assert!(there(&s, A, "Two") && s.mana(A).is_empty());
}

// Only those who did, in the last turn that was theirs. [CR 508.6, 609.4]
#[test]
fn who_attacked_last_turn() {
    let s = three().battlefield(A, "Watcher").battlefield(B, "Bear").battlefield(C, "Giant");
    let s = s.library(A, "9 Box").library(B, "9 Box").library(C, "9 Box");
    let mut s = s.start(B, DeclareAttackers);
    s.attack_at(&[("Bear", "A")]);
    s.to_turn(C, DeclareAttackers);
    s.attack_at(&[("Giant", "B")]);
    s.to_turn(A, DeclareAttackers);
    let mut at_b = s.clone();
    at_b.attack_at(&[("Watcher", "B")]);
    let at_c = std::panic::catch_unwind(move || {
        let mut s = s;
        s.attack_at(&[("Watcher", "C")]);
    });
    assert!(at_c.is_err());
}

// What could only enchant something else stays where it is. [CR 303.4f, 303.4g]
#[test]
fn onto_creatures_only() {
    let s = scene().battlefield(A, "Bear; Box").graveyard(A, "Charm; Coat; Ties").hand(A, "Back");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Back").pass().pass();
    while s.decision().reason == Reason::Enchant {
        assert_eq!(s.candidates(), ["Bear"]);
        s.select(&["Bear"]);
    }
    let on = |s: &Play, name: &str| s.game.object(s.permanent(name)).unwrap().attached;
    let bear = Some(s.permanent("Bear").into());
    assert_eq!((on(&s, "Charm"), on(&s, "Coat")), (bear, bear));
    assert!(s.names(A, Zone::Graveyard).contains(&"Ties".to_string()));
    let mut s =
        scene().graveyard(A, "Coat").battlefield(A, "Box").hand(A, "Back").start(A, PrecombatMain);
    s.cast(A, "Back").resolve();
    assert!(s.names(A, Zone::Graveyard).contains(&"Coat".to_string()));
}

// [CR 113.7, 701.6a]
#[test]
fn whose_ability_was_countered() {
    let s = scene().battlefield(A, "Tapper; Tap Box").hand(B, "2 Quiet").start(A, PrecombatMain);
    let mut s = s;
    s.activate("Tapper").pass().cast_at(B, "Quiet", "Tapper ability").resolve();
    s.activate("Tap Box").pass().cast_at(B, "Quiet", "Tap Box ability").resolve();
    let has = |s: &Play, name: &str| !s.game.chars(s.permanent(name)).abilities.is_empty();
    assert_eq!((s.life(A), has(&s, "Tapper"), has(&s, "Tap Box")), (20, false, true));
}
