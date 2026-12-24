//! Cases that a review of the first keywords and keyword actions asked for (M6).

use Step::*;
use mtg_cards::scenario::*;

const CARDS: &str = r#"[
  (name: "Kill", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [Destroy(Target(0))])]),
  (name: "Kill All", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [Destroy(All([Type(Creature)]))])]),
  (name: "Steal", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [])], effects: [
      Lasting(what: Target(0), does: [Control(You)], until: Forever)])]),
  (name: "Snuff", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature), Attacking])], effects: [BecomeBlocked(Target(0))])]),
  (name: "Rager", types: [Creature], power: 3, toughness: 3, abilities: [Named(word: Rampage, n: N(2))]),
  (name: "Sun Beast", mana_cost: "{2}", types: [Artifact, Creature], power: 1, toughness: 1,
    abilities: [Keyword(Sunburst)]),
  (name: "Time Out", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [])], effects: [
      Move(what: Target(0), to: Exile, slot: "it"),
      PutCounters(kind: "time", count: N(1), on: Slot("it")),
      Lasting(what: Slot("it"), does: [Gain([Keyword(SuspendOnly)])], until: Forever)])]),
  (name: "Twin", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Create(token: New(types: [Creature], subtypes: ["Elf"], power: N(1), toughness: N(1)))])]),
  (name: "Air", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [])], effects: [Act(act: Airbend, what: Target(0))])]),
  (name: "Bend Watcher", types: [Enchantment], abilities: [
    Triggered(when: Does(act: Airbend, who: You), body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Earth", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Land), ControlledBy(You)])], effects: [
      Act(act: Earthbend, what: Target(0), count: N(2))])]),
  (name: "Untap It", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [])], effects: [Untap(Target(0))])]),
  (name: "Hold", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [])], effects: [Act(act: Detain, what: Target(0))])]),
  (name: "Elder", types: [Creature], power: 1, toughness: 1, abilities: [
    Keyword(Persist), Keyword(Undying)]),
  (name: "Fader", types: [Creature], power: 5, toughness: 5, abilities: [Named(word: Vanishing, n: N(0))]),
  (name: "Both Ways", mana_cost: "{0}", types: [Sorcery], abilities: [
    Named(word: Buyback, cost: [Mana("{0}")]), Named(word: Flashback, cost: [Mana("{0}")]),
    Spell(effects: [GainLife(who: You, amount: N(1))])]),
  (name: "Living Things", types: [Enchantment], abilities: [
    Static(what: [Type(Artifact)], does: [CardTypes(types: [Creature], keep: true),
      Base(power: N(2), toughness: N(2))])]),
  (name: "Flicker It", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [
      Move(what: Target(0), to: Exile, slot: "it"), Move(what: Slot("it"), to: Battlefield)])]),
  (name: "Graveyard Storm", mana_cost: "{0}", types: [Sorcery], abilities: [Keyword(Gravestorm),
    Spell(effects: [GainLife(who: You, amount: N(1))])]),
  (name: "Quick Shift", mana_cost: "{9}", types: [Instant], abilities: [
    Named(word: Suspend, n: N(2), cost: [Mana("{0}")]),
    Spell(effects: [GainLife(who: You, amount: N(5))])]),
  (name: "Split", mana_cost: "{0}", types: [Instant], abilities: [Keyword(SplitSecond),
    Spell(effects: [GainLife(who: You, amount: N(1))])]),
  (name: "Last Words", mana_cost: "{0}", types: [Sorcery], abilities: [Keyword(Epic),
    Spell(effects: [GainLife(who: You, amount: N(1))])]),
  (name: "Travel", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [Act(act: TimeTravel, who: You)])]),
  (name: "Slow Kicker", mana_cost: "{9}", types: [Creature], power: 1, toughness: 1, abilities: [
    Named(word: Suspend, n: N(1), cost: [Mana("{0}")]), Named(word: Kicker, cost: [Mana("{1}")]),
    Replace(would: Enter(what: [This]), only_if: Paid("Kicker"), does: [Counters(kind: "+1/+1", count: N(3))])]),
  (name: "Smash Any", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [])], effects: [Destroy(Target(0))])]),
  (name: "Tie", mana_cost: "{0}", types: [Enchantment], subtypes: ["Aura"], abilities: [
    Enchant([Type(Creature)]), Named(word: AuraSwap, cost: [Mana("{0}")])]),
  (name: "Coat", mana_cost: "{0}", types: [Enchantment], subtypes: ["Aura"], abilities: [Enchant([Type(Creature)])]),
]"#;

fn scene(mine: &str, my_hand: &str, theirs: &str, their_hand: &str) -> Play {
    let s = Scenario::new().define(CARDS).library(A, "20 Forest").library(B, "20 Forest");
    let s = s.battlefield(A, mine).hand(A, my_hand).battlefield(B, theirs).hand(B, their_hand);
    s.start(A, PrecombatMain)
}
fn size(s: &Play, name: &str) -> (i32, i32) {
    let c = s.game.chars(s.permanent(name));
    (c.power.unwrap(), c.toughness.unwrap())
}
fn on(s: &Play, p: PlayerId, name: &str) -> usize {
    s.names(p, Zone::Battlefield).iter().filter(|n| *n == name).count()
}
fn order(s: &mut Play) {
    while s.decision().reason == Reason::TriggerOrder {
        s.answer(Answer::Choose(0));
    }
}

// Whoever controls it when the ability resolves sacrifices it. [CR 702.74a]
#[test]
fn evoke_stolen() {
    let mut s = scene("5 Island", "Mulldrifter", "", "Steal");
    s.begin_cast(A, "Mulldrifter").expects(A, Reason::WhichCost);
    let c = s.options().into_iter().find(|c| matches!(c, Choice::AlternativeCost(_))).unwrap();
    s.choose(c).pay().resolve();
    if s.decision().reason == Reason::TriggerOrder {
        s.answer(Answer::Choose(0));
    }
    s.priority(B).cast_at(B, "Steal", "Mulldrifter").resolve();
    assert_eq!(on(&s, B, "Mulldrifter"), 1);
    s.resolve().resolve();
    assert!(s.stack().is_empty());
    // "Its controller sacrifices it": B.
    assert_eq!(s.names(A, Zone::Graveyard), ["Mulldrifter"]);
}

// What comes back is another object, for which nothing was paid. [CR 400.7, 702.74a]
#[test]
fn evoke_flickered() {
    let mut s = scene("5 Island", "Mulldrifter; Flicker It", "", "");
    s.begin_cast(A, "Mulldrifter").expects(A, Reason::WhichCost);
    let c = s.options().into_iter().find(|c| matches!(c, Choice::AlternativeCost(_))).unwrap();
    s.choose(c).pay().resolve();
    order(&mut s);
    s.cast_at(A, "Flicker It", "Mulldrifter").resolve();
    order(&mut s);
    while !s.stack().is_empty() {
        s.resolve();
    }
    assert_eq!(on(&s, A, "Mulldrifter"), 1);
}

// An effect blocked it, so no creature did. [CR 702.23a, 509.1h]
#[test]
fn rampage_without_blockers() {
    let mut s = scene("Rager", "Snuff", "Memnite", "");
    s.to(DeclareAttackers).attack(&["Rager"]).to(DeclareBlockers).block(&[]);
    s.cast_at(A, "Snuff", "Rager").resolve();
    assert_eq!(s.stack().len(), 1);
    s.resolve();
    assert_eq!(size(&s, "Rager"), (3, 3));
}

// Copy effects are not type-changing effects, so it is entering as a creature. [CR 613.1a, 613.1d, 702.44a]
#[test]
fn sunburst_copy() {
    let mut s = scene("Plains; Island; Swamp; Sun Beast (4 +1/+1)", "Sculpting Steel", "", "");
    s.cast(A, "Sculpting Steel").pay().pass().pass();
    s.select(&["Sun Beast"]);
    let all: Vec<_> =
        s.game.battlefield().iter().copied().filter(|o| s.name(*o) == "Sun Beast").collect();
    assert_eq!(all.len(), 2);
    let new = *all.iter().max().unwrap();
    // It is entering as a creature. Copy effects aren't type-changing effects of layer 4.
    let c = s.game.object(new).unwrap().counters.clone();
    assert_eq!(c.get(&CounterKind::new("+1/+1")), Some(&3), "{c:?}");
}

// It copies an artifact that is a creature only by a type-changing effect. [CR 702.44a, 707.2]
#[test]
fn clone_of_animated_sunburst() {
    // Clone copies Pentad Prism, a creature only because of a type-changing effect.
    let mut s = scene("Living Things; Pentad Prism; 4 Island", "Clone", "", "");
    s.cast(A, "Clone").pay().pass().pass().select(&["Pentad Prism"]);
    let new = *s.game.battlefield().iter().filter(|o| s.name(**o) == "Pentad Prism").max().unwrap();
    let c = &s.game.object(new).unwrap().counters;
    assert_eq!(c.get(&CounterKind::new("charge")), Some(&1), "{c:?}");
}

// A land is played if it is its owner's turn and they have a land to play. [CR 305.2a, 702.62a]
#[test]
fn suspended_land() {
    let mut s = scene("Swamp", "Time Out", "", "");
    s.cast_at(A, "Time Out", "Swamp").resolve();
    s.to_turn(B, PrecombatMain).to_turn(A, Upkeep).resolve();
    assert_eq!(s.stack().len(), 1);
    s.pass().pass();
    // "You may play it without paying its mana cost if able."
    assert_ne!(s.decision().reason, Reason::Priority);
}

// A token ceases to exist in exile, but was airbent. [CR 701.65b]
#[test]
fn airbend_token() {
    let mut s = scene("Bend Watcher", "Twin; Air", "", "");
    s.cast(A, "Twin").resolve();
    let t = s.names(A, Zone::Battlefield).into_iter().find(|n| n != "Bend Watcher").unwrap();
    s.cast_at(A, "Air", &t).resolve();
    assert_eq!(s.stack().len(), 1, "one trigger");
    s.resolve();
    assert_eq!(s.life(A), 21);
}

// It returns under the control of who earthbent it. [CR 701.66a]
#[test]
fn earthbend_stolen() {
    // A bends its own land, B steals it, it dies: back under A's control.
    let mut s = scene("Swamp", "Earth; Kill", "", "Steal");
    s.cast_at(A, "Earth", "Swamp").resolve().priority(B).cast_at(B, "Steal", "Swamp").resolve();
    s.priority(A).cast_at(A, "Kill", "Swamp").resolve().resolve();
    assert_eq!((on(&s, A, "Swamp"), s.tapped("Swamp")), (1, true));
    // B's land, controlled by A.
    let mut s = scene("", "Earth; Kill; Steal", "Swamp", "");
    s.cast_at(A, "Steal", "Swamp").resolve();
    s.cast_at(A, "Earth", "Swamp").resolve().cast_at(A, "Kill", "Swamp").resolve().resolve();
    let c = s.game.object(s.permanent("Swamp")).unwrap().controller;
    assert_eq!(c, Some(A));
}

// The second ability does not find what came back. [CR 400.7, 701.66a]
#[test]
fn earthbend_twice_returns_once() {
    let mut s = scene("Swamp", "2 Earth; Kill; Untap It", "", "");
    s.cast_at(A, "Earth", "Swamp").resolve().cast_at(A, "Earth", "Swamp").resolve();
    s.cast_at(A, "Kill", "Swamp").resolve();
    if s.decision().reason == Reason::TriggerOrder {
        s.answer(Answer::Choose(0));
    }
    assert_eq!(s.stack().len(), 2);
    s.resolve();
    let first = s.permanent("Swamp");
    s.cast_at(A, "Untap It", "Swamp").resolve().resolve();
    assert_eq!((s.permanent("Swamp"), s.tapped("Swamp")), (first, false));
}

// The second ability does not find what the first returned. [CR 400.7, 702.79a, 702.93a]
#[test]
fn persist_and_undying() {
    let mut s = scene("Elder", "Kill", "", "");
    s.cast_at(A, "Kill", "Elder").resolve();
    if s.decision().reason == Reason::TriggerOrder {
        s.answer(Answer::Choose(0));
    }
    s.resolve();
    let first = s.permanent("Elder");
    s.resolve();
    assert_eq!(s.permanent("Elder"), first);
}

// It can't block either, and no mana ability of it can be activated. [CR 701.35a]
#[test]
fn detained() {
    let mut s = scene("Gray Ogre", "2 Hold", "Llanowar Elves; Hill Giant", "");
    s.cast_at(A, "Hold", "Llanowar Elves").resolve().cast_at(A, "Hold", "Hill Giant").resolve();
    s.priority(B);
    assert!(!s.can_activate("Llanowar Elves"));
    s.to(DeclareAttackers).attack(&["Gray Ogre"]);
    s.to(DeclareBlockers);
    if s.decision().reason != Reason::Priority {
        assert!(s.can_block("Hill Giant").is_empty());
    }
}

// Flashback exiles it instead of putting it anywhere else. [CR 702.27a, 702.34a]
#[test]
fn flashback_and_buyback() {
    let s = Scenario::new().define(CARDS).library(A, "20 Forest").library(B, "20 Forest");
    let mut s = s.graveyard(A, "Both Ways").start(A, PrecombatMain);
    s.begin_cast(A, "Both Ways").expects(A, Reason::OptionalCosts);
    s.choose(s.options()[0]);
    if s.decision().reason == Reason::OptionalCosts {
        s.choose(Choice::Done);
    }
    s.pay().pass().pass();
    while s.decision().reason == Reason::Replacement {
        s.choose(s.options()[0]);
    }
    assert_eq!((s.life(A), s.names(A, Zone::Exile).len()), (21, 1));
}

// Tokens and permanents of others count. [CR 702.69a]
#[test]
fn gravestorm_counts_tokens_and_theirs() {
    let mut s = scene("Gray Ogre", "Twin; Kill All; Graveyard Storm", "Hill Giant", "");
    s.cast(A, "Twin").resolve().cast(A, "Kill All").resolve();
    s.cast(A, "Graveyard Storm").resolve();
    assert_eq!(s.stack().len(), 4);
}

// It can't be suspended while it couldn't be cast. [CR 702.61a, 702.62c]
#[test]
fn suspend_under_prohibitions() {
    let mut s = scene("", "Quick Shift; Split", "", "");
    assert!(s.allows_special("Quick Shift"));
    s.cast(A, "Split");
    assert!(!s.allows_special("Quick Shift"), "it couldn't be cast");
    s.resolve();
    assert!(s.allows_special("Quick Shift"));
    let mut s = scene("", "Quick Shift; Last Words", "", "");
    s.cast(A, "Last Words").resolve();
    assert!(!s.allows_special("Quick Shift"), "epic");
}

// Time travel can remove the last counter. [CR 701.56a, 702.62a]
#[test]
fn time_travel_the_last_counter() {
    let mut s = scene("", "Quick Shift; 2 Travel", "", "");
    s.special("Quick Shift").pay();
    for _ in 0..2 {
        s.cast(A, "Travel").pass().pass().select(&[]).select(&["Quick Shift"]);
    }
    assert_eq!(s.stack().len(), 1);
    s.pass().pass().select(&["Quick Shift"]).resolve();
    assert_eq!(s.life(A), 25);
}

// Additional costs can still be paid. [CR 702.62d]
#[test]
fn kicked_after_suspend() {
    let mut s = scene("2 Forest", "Slow Kicker", "", "");
    s.special("Slow Kicker").pay().to_turn(B, PrecombatMain).to_turn(A, Upkeep).resolve();
    s.pass().pass().select(&["Slow Kicker"]).expects(A, Reason::OptionalCosts);
    s.choose(s.options()[0]);
    s.pay().resolve();
    assert_eq!(size(&s, "Slow Kicker"), (4, 4));
}

// Without the Aura, nothing is put anywhere. [CR 702.65b]
#[test]
fn aura_swap_in_response() {
    let mut s = scene("Gray Ogre; Tie (on Gray Ogre)", "Coat; Smash Any", "", "");
    s.activate("Tie").cast_at(A, "Smash Any", "Tie").resolve().pass().pass();
    if s.decision().reason != Reason::Priority {
        s.select(&["Coat"]);
    }
    assert_eq!(
        (s.names(A, Zone::Hand), s.names(A, Zone::Battlefield)),
        (vec!["Coat".to_string()], vec!["Gray Ogre".to_string()])
    );
    assert!(s.names(A, Zone::Graveyard).contains(&"Tie".to_string()));
}

// It is sacrificed when the last counter is removed. [CR 701.56a, 702.63a]
#[test]
fn vanishing_and_time_travel() {
    let mut s = scene("Fader (1 time)", "Travel", "", "");
    s.cast(A, "Travel").pass().pass().select(&[]).select(&["Fader"]).resolve();
    assert_eq!(on(&s, A, "Fader"), 0);
}

// It isn't played in the turn of another player, nor as a second land. [CR 305.2b, 305.3, 702.62a]
#[test]
fn suspended_land_not_playable() {
    let mut s = scene("Swamp", "Time Out; Travel; Forest", "", "");
    s.cast_at(A, "Time Out", "Swamp").resolve().play_land(A, "Forest");
    s.cast(A, "Travel").pass().pass().select(&[]).select(&["Swamp"]);
    s.resolve();
    assert_eq!(s.names(A, Zone::Exile), ["Swamp"]);
    let mut s = scene("Swamp", "Time Out; Travel", "", "");
    s.cast_at(A, "Time Out", "Swamp").resolve().to_turn(B, PrecombatMain).priority(A);
    s.cast(A, "Travel").pass().pass().select(&[]).select(&["Swamp"]);
    s.resolve();
    assert_eq!(s.names(A, Zone::Exile), ["Swamp"]);
}
// "Play" can be a land, even during combat, and uses up the land for the turn.
// [CR 305.2a, 701.18a, 702.75a]
#[test]
fn playing_a_land_while_something_resolves() {
    for (card, there) in [("Island", true), ("Shock", false)] {
        let s = Scenario::new().define(CARDS).library(A, &format!("{card}; 3 Swamp; 20 Forest"));
        let s = s.library(B, "20 Forest").hand(A, "Windbrisk Heights; Forest; Untap It");
        let mut s = s.battlefield(A, "Plains; 3 Memnite").start(A, PrecombatMain);
        s.play_land(A, "Windbrisk Heights").pass().pass().select(&[card]);
        s.cast_at(A, "Untap It", "Windbrisk Heights").resolve();
        s.to_turn(A, DeclareAttackers).attack(&["Memnite#1", "Memnite#2", "Memnite#3"]);
        s.activate("Windbrisk Heights").pay().pass().pass().select(&[card]);
        if there {
            assert_eq!(on(&s, A, "Island"), 1);
            s.to(PostcombatMain);
            assert!(!s.offers("Forest"), "the land for the turn");
        } else {
            s.target(&["B"]).resolve();
            assert_eq!(s.life(B), 18);
        }
    }
}
