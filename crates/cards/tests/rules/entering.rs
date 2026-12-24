//! How permanents enter the battlefield. CR 614.1c-e, 614.12, 614.13, 616.1b-c, 707.5.

use Step::*;
use mtg_cards::scenario::*;
use mtg_engine::{
    card::Keyword,
    types::{Color, Supertype},
};

const CARDS: &str = r#"[
  (name: "Fairy", types: [Creature], subtypes: ["Faerie"], power: 1, toughness: 1),
  (name: "Hatch", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(targets: [(what: [])], effects: [Create(token: CopyOf(of: Target(0)))])]),
  (name: "Hatch Card", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(targets: [(what: [In(Graveyard)])], effects: [Create(token: CopyOf(of: Target(0)))])]),
  (name: "Rise", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(targets: [(what: [In(Graveyard)])], effects: [Move(what: Target(0), to: Battlefield)])]),
  (name: "Rise All", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Move(what: All([In(Graveyard)]), to: Battlefield)])]),
  (name: "Rise Own", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Move(what: All([In(Graveyard)]), to: Battlefield, under: Owner)])]),
  (name: "Top", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Move(what: Top(of: You, count: N(1)), to: Battlefield)])]),
  (name: "Vanilla Copier", mana_cost: "{0}", types: [Creature], power: 1, toughness: 1, abilities: [
    Replace(would: Enter(), does: [First([
      Choose(from: [In(Battlefield)], min: N(0), slot: "it"),
      Change([CopyOf(of: Slot("it"), except: [
        Is([Supertypes(add: [Legendary])]),
        IfIs(what: [Type(Creature)], then: [
          Counters(kind: "+1/+1", count: N(2)), Is([Gain([Keyword(Haste)])])]),
      ])])])])]),
  (name: "No Lands", types: [Enchantment], abilities: [
    Cant(what: Enter(what: [Type(Land)])), Cant(what: PlayLands(Players))]),
  (name: "No Creatures", types: [Enchantment], abilities: [Cant(what: Enter(what: [Type(Creature)]))]),
  (name: "Animate", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [])], effects: [Lasting(what: Target(0), does: [
      CardTypes(types: [Creature], keep: true), Base(power: N(3), toughness: N(3))])])]),
  (name: "Grave Digger", mana_cost: "{0}", types: [Creature], power: 1, toughness: 1, abilities: [
    Replace(would: Enter(), does: [First([
      Choose(from: [In(Graveyard)], min: N(0), max: N(9), slot: "it"),
      Move(what: Slot("it"), to: Exile)])])]),
  (name: "Grinder", mana_cost: "{0}", types: [Creature], power: 1, toughness: 1, abilities: [
    Replace(would: Enter(), does: [First([Mill(who: You, count: N(2))])])]),
  (name: "Eats Creatures", mana_cost: "{0}", types: [Creature], power: 1, toughness: 1, abilities: [
    Replace(would: Enter(), does: [First([
      Choose(from: [Type(Creature), ControlledBy(You)], min: N(0), max: N(9), slot: "it"),
      Remember(slot: "n", value: Count(Slot("it"))),
      Sacrifice(who: You, what: [Among(Slot("it"))], count: Stored("n")),
      Change([Counters(kind: "+1/+1", count: Stored("n"))])])])]),
  (name: "Turn", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [TurnFaceUp(Target(0))])]),
  (name: "Treaty", mana_cost: "{0}", types: [Artifact], abilities: [
    Replace(would: Enter(), does: [First([ChooseWord(from: Named(["war", "peace"]), slot: "side"), Link("side")])]),
    Activated(cost: [Tap], body: (effects: [
      If(cond: Chose("side", "war"), then: [Damage(to: Opponents, amount: N(1))]),
      If(cond: Chose("side", "peace"), then: [GainLife(who: You, amount: N(1))])]))]),
  (name: "Hoard", types: [Artifact], abilities: [
    Activated(cost: [Mana("{0}")], body: (targets: [(what: [In(Graveyard)])], effects: [
      Move(what: Target(0), to: Exile, slot: "it"), Link("it"),
      GainLife(who: You, amount: Count(Linked("it")))]))]),
  (name: "Gift", types: [Creature], power: 1, toughness: 1, abilities: [
    Replace(would: Enter(), does: [First([May(then: [Change([Under(Opponents)])])])]),
    Replace(would: Enter(), does: [First([ChooseWord(from: Any(Color), slot: "color")])])]),
  (name: "Bitter Tea", types: [Artifact], abilities: [
    Activated(cost: [Sacrifice(what: [Type(Creature), ControlledBy(You)])], body: (effects: [GainLife(who: You, amount: N(1))])),
    Activated(cost: [PutCounters(kind: "charge")], body: (effects: [GainLife(who: You, amount: N(1))]))]),
]"#;

fn scene(a: [&str; 2], b: [&str; 2]) -> Play {
    with(a, b, "", "")
}
/// What they have on the battlefield and in hand, and in the graveyards.
fn with(a: [&str; 2], b: [&str; 2], grave_a: &str, grave_b: &str) -> Play {
    Scenario::new()
        .define(CARDS)
        .battlefield(A, a[0])
        .hand(A, a[1])
        .graveyard(A, grave_a)
        .library(A, "9 Forest")
        .battlefield(B, b[0])
        .hand(B, b[1])
        .graveyard(B, grave_b)
        .library(B, "9 Forest")
        .start(A, PrecombatMain)
}
fn pt(s: &Play, name: &str) -> (i32, i32) {
    let c = s.game.chars(s.permanent(name));
    (c.power.unwrap(), c.toughness.unwrap())
}
fn on(s: &Play, name: &str, kind: &str) -> u32 {
    let e = s.permanent(name).into();
    s.game.counters(e).get(&CounterKind::new(kind)).copied().unwrap_or(0)
}
fn there(s: &Play, p: PlayerId) -> Vec<String> {
    s.names(p, Zone::Battlefield)
}
/// Choose what to copy with something that enters.
fn copying(s: &mut Play, p: PlayerId, what: &[&str]) {
    s.expects(p, Reason::ChooseObjects).select(what);
}

// ---- Tapped ----

// [CR 614.1c, 614.1d, 603.6d, 113.6h]
#[test]
fn enters_tapped() {
    let mut s = scene(["9 Forest; Forest", "Scarwood Treefolk; Craw Wurm"], ["", ""]);
    s.cast_and_resolve(A, "Scarwood Treefolk").cast_and_resolve(A, "Craw Wurm");
    assert!(s.tapped("Scarwood Treefolk") && !s.tapped("Craw Wurm"));
    // It is part of entering, so nothing becomes tapped.
    assert!(
        !s.batches()
            .flatten()
            .any(|e| matches!(e, Event::Tap { obj } if *obj == s.permanent("Scarwood Treefolk")))
    );
}

// What it had in the graveyard doesn't matter, but what it will have on the battlefield.
// [CR 614.12, 614.12#2]
#[test]
fn yixlid_jailer_and_scarwood_treefolk() {
    let mut s = with(["Yixlid Jailer", "Rise"], ["", ""], "Scarwood Treefolk", "");
    s.cast_at(A, "Rise", "Scarwood Treefolk").resolve();
    assert!(s.tapped("Scarwood Treefolk"));
}

// An effect on permanents in general doesn't apply to its own source. [CR 614.12, 614.12#3]
#[test]
fn orb_of_dreams() {
    let mut s = scene(["6 Island", "2 Orb of Dreams; Island"], ["", ""]);
    s.cast_and_resolve(A, "Orb of Dreams");
    assert!(!s.tapped("Orb of Dreams"));
    s.play_land(A, "Island").cast_and_resolve(A, "Orb of Dreams");
    assert!(s.tapped("Island#7") && s.tapped("Orb of Dreams#2"));
}

// [CR 614.12]
#[test]
fn kismet_is_about_what_opponents_will_control() {
    let mut s = with(["", "Rise All"], ["Kismet", ""], "Gray Ogre; Glorious Anthem", "Hill Giant");
    s.cast_and_resolve(A, "Rise All");
    assert!(s.tapped("Gray Ogre") && s.tapped("Hill Giant") && !s.tapped("Glorious Anthem"));
}

// The choice comes before it enters, and what is paid is paid by then. [CR 614.12a, 603.6d]
#[test]
fn watery_grave() {
    let mut s = scene(["", "Watery Grave"], ["", ""]);
    s.play_land(A, "Watery Grave").expects(A, Reason::MayPay);
    assert!(there(&s, A).is_empty());
    let mut t = s.clone();
    s.answer(Answer::YesNo(true));
    assert_eq!((s.life(A), s.tapped("Watery Grave")), (18, false));
    t.answer(Answer::YesNo(false));
    assert_eq!((t.life(A), t.tapped("Watery Grave")), (20, true));
}

// Costs of several of them have to be payable together. [CR 614.12b, 101.4c]
#[test]
fn two_shock_lands_with_three_life() {
    let mut s = Scenario::new()
        .define(CARDS)
        .graveyard(A, "2 Watery Grave")
        .hand(A, "Rise All")
        .life(A, 3)
        .start(A, PrecombatMain);
    s.cast(A, "Rise All").pass().pass();
    // Which of them comes first is up to the player. [CR 101.4c]
    s.expects(A, Reason::Replacement).answer(Answer::Choose(0));
    s.yes_no(A, Reason::MayPay, true);
    assert_eq!(s.life(A), 1);
    if s.decision().reason == Reason::MayPay {
        s.refuses(Answer::YesNo(true));
        s.answer(Answer::YesNo(false));
    }
    let tapped = ["Watery Grave#1", "Watery Grave#2"].map(|o| s.tapped(o));
    assert_eq!((s.life(A), tapped.iter().filter(|t| **t).count()), (1, 1));
}

// ---- With counters ----

// [CR 122.6, 122.6a, 614.1c, 107.3m]
#[test]
fn enters_with_counters() {
    let mut s = scene(["6 Forest", "Ivy Elemental; Necrogen Censer"], ["", ""]);
    s.cast(A, "Ivy Elemental").x(2).pay().resolve();
    assert_eq!((pt(&s, "Ivy Elemental"), on(&s, "Ivy Elemental", "+1/+1")), ((2, 2), 2));
    let put = s.batches().flatten().find_map(|e| match e {
        Event::PutCounters { by, count, .. } => Some((*by, *count)),
        _ => None,
    });
    assert_eq!(put, Some((A, 2)));
    s.cast_and_resolve(A, "Necrogen Censer");
    assert_eq!(on(&s, "Necrogen Censer", "charge"), 2);
}

// Without having been cast, X is 0. [CR 107.3g]
#[test]
fn x_is_nothing_from_the_graveyard() {
    let mut s = with(["", "Rise"], ["", ""], "Ivy Elemental", "");
    s.cast_at(A, "Rise", "Ivy Elemental").resolve();
    assert_eq!(s.names(A, Zone::Graveyard).len(), 2);
}

// Counters it enters with are put on it by an effect, also those for loyalty.
// [CR 122.6, 306.5b, 614.16]
#[test]
fn doubled_counters() {
    let mut s = with(
        ["Doubling Season; Forest; Hardened Scales", "Rise; Ivy Elemental"],
        ["", ""],
        "Chandra Nalaar",
        "",
    );
    s.cast_at(A, "Rise", "Chandra Nalaar").resolve();
    assert_eq!(on(&s, "Chandra Nalaar", "loyalty"), 12);
    assert_eq!(s.game.chars(s.permanent("Chandra Nalaar")).loyalty, Some(12));
}

// [CR 707.2, 306.5b]
#[test]
fn a_token_copy_of_a_planeswalker() {
    let mut s = scene(["Chandra Nalaar", "Hatch"], ["", ""]);
    s.cast_at(A, "Hatch", "Chandra Nalaar").resolve();
    let all: Vec<_> =
        s.game.zone(Zone::Battlefield, A).iter().map(|o| s.game.chars(*o).loyalty).collect();
    assert!(all.contains(&Some(6)) || s.decision().reason == Reason::LegendRule, "{all:?}");
    if s.decision().reason == Reason::LegendRule {
        for o in s.candidates() {
            assert_eq!(on(&s, &o, "loyalty"), 6);
        }
    }
}

// [CR 122.6, 113.6i, 614.17d]
#[test]
fn counters_that_cant_be_put() {
    let mut s = scene(["Solemnity; 9 Forest", "Necrogen Censer; Ivy Elemental"], ["", ""]);
    s.cast_and_resolve(A, "Necrogen Censer");
    assert_eq!(on(&s, "Necrogen Censer", "charge"), 0);
    s.cast(A, "Ivy Elemental").x(3).pay().resolve();
    assert_eq!(s.names(A, Zone::Graveyard), ["Ivy Elemental"]);
    // It can't have any itself, not even as it enters. [CR 113.6i]
    let mut s = scene(["Melira's Keepers; 9 Forest; 9 Island", "Altered Ego"], ["", ""]);
    s.cast(A, "Altered Ego").x(3).pay().pass().pass();
    copying(&mut s, A, &["Melira's Keepers"]);
    assert_eq!(on(&s, "Melira's Keepers#2", "+1/+1"), 0);
    assert_eq!(pt(&s, "Melira's Keepers#2"), (4, 4));
}

// ---- Choices ----

// Nobody can do anything between the choice and entering. [CR 614.12a, 607.2d]
#[test]
fn hall_of_triumph() {
    let mut s = scene(["3 Island; Gray Ogre; Coral Eel", "Hall of Triumph"], ["Hill Giant", ""]);
    s.cast(A, "Hall of Triumph").pay().pass().pass();
    assert!(!there(&s, A).contains(&"Hall of Triumph".to_string()));
    s.word(A, "red").expects(A, Reason::Priority);
    assert_eq!(pt(&s, "Gray Ogre"), (3, 3));
    assert_eq!((pt(&s, "Coral Eel"), pt(&s, "Hill Giant")), ((2, 1), (3, 3)));
}

// Each of them has its own choice, and a copy too: that isn't copied.
// [CR 707.6, 707.6#1, 607.2d, 614.1c]
#[test]
fn cloned_automaton() {
    let mut s = scene(["9 Island", "Adaptive Automaton; Clone"], ["Fairy", ""]);
    s.cast(A, "Adaptive Automaton").pay().pass().pass().word(A, "Construct");
    assert_eq!(pt(&s, "Adaptive Automaton"), (2, 2));
    s.cast(A, "Clone").pay().pass().pass();
    copying(&mut s, A, &["Adaptive Automaton"]);
    s.word(A, "Goblin");
    let types = |name| {
        s.game.chars(s.permanent(name)).subtypes.iter().map(|t| t.to_string()).collect::<Vec<_>>()
    };
    assert_eq!(types("Adaptive Automaton#1"), ["Construct"]);
    assert_eq!(types("Adaptive Automaton#2"), ["Construct", "Goblin"]);
    // The first one gives the second +1/+1, but not the other way round.
    assert_eq!((pt(&s, "Adaptive Automaton#1"), pt(&s, "Adaptive Automaton#2")), ((2, 2), (3, 3)));
}

// The first was never chosen for the ability that asks. [CR 607.5a]
#[test]
fn nothing_was_chosen() {
    let mut s = scene(["Unstable Shapeshifter; 2 Forest", "Quirion Elves"], ["", ""]);
    s.cast(A, "Quirion Elves").pay().pass().pass().word(A, "blue").resolve();
    // The Shapeshifter is a copy without a choice.
    s.to_turn(A, Upkeep);
    let mut all = vec![];
    for o in ["Quirion Elves#1", "Quirion Elves#2"] {
        let mut t = s.clone();
        t.activate_nth(o, 1);
        all.push(t.mana(A));
    }
    all.sort();
    assert_eq!(all, [vec![], vec![ManaType::Blue]]);
}

// "Tapped" and a choice are two effects, in either order. [CR 616.1e]
#[test]
fn uncharted_haven() {
    let mut s = scene(["", "Uncharted Haven"], ["", ""]);
    s.play_land(A, "Uncharted Haven").replace(A, "Uncharted Haven").word(A, "red");
    assert!(s.tapped("Uncharted Haven"));
    s.to_turn(A, Upkeep).activate("Uncharted Haven");
    assert_eq!(s.mana(A), [ManaType::Red]);
}

// [CR 607.2d]
#[test]
fn the_chosen_player() {
    let mut s = scene(["4 Island", "Cursed Rack"], ["", "6 Forest"]);
    s.cast(A, "Cursed Rack").pay().pass().pass().expects(A, Reason::ChooseObjects);
    s.answer(Answer::Select(vec![B.into()]));
    s.to_turn(B, Cleanup).expects(B, Reason::HandSize);
}

// [CR 607.2g]
#[test]
fn phyrexian_processor() {
    let mut s = scene(["4 Island", "Phyrexian Processor"], ["", ""]);
    s.cast(A, "Phyrexian Processor").pay().pass().pass().expects(A, Reason::Amount);
    s.answer(Answer::Number(7)).to_turn(A, Upkeep);
    assert_eq!(s.life(A), 13);
    s.activate("Phyrexian Processor").pay().resolve();
    assert_eq!(pt(&s, "Phyrexian Minion Token"), (7, 7));
}

// Anchor words. [CR 614.12c, 607.2m]
#[test]
fn palace_siege() {
    let mut s = with(["5 Swamp", "Palace Siege"], ["", ""], "Gray Ogre", "");
    s.cast(A, "Palace Siege").pay().pass().pass().expects(A, Reason::ChooseWord);
    let mut t = s.clone();
    s.mode(0).to_turn(A, Upkeep).target(&["Gray Ogre"]).resolve();
    assert_eq!((s.life(A), s.names(A, Zone::Graveyard).len()), (20, 0));
    t.mode(1).to_turn(A, Upkeep).resolve();
    assert_eq!((t.life(A), t.life(B), t.names(A, Zone::Graveyard).len()), (22, 18, 1));
}

// Both have to be of one color for the effect, whichever was chosen last.
// [CR 105.3, 607.2d, 613.7a]
#[test]
fn shifting_sky() {
    let mut s = scene(["6 Island; Gray Ogre", "2 Shifting Sky"], ["", ""]);
    s.cast(A, "Shifting Sky").pay().pass().pass().word(A, "white");
    s.cast(A, "Shifting Sky").pay().pass().pass().word(A, "green");
    let c = s.game.chars(s.permanent("Gray Ogre"));
    assert_eq!(c.colors.iter().collect::<Vec<_>>(), [Color::Green]);
}

// ---- Copies ----

// It is a copy from the start. [CR 707.5, 707.5#2]
#[test]
fn clone_of_wall_of_omens() {
    let mut s = scene(["4 Island", "Clone"], ["Wall of Omens", ""]);
    s.cast(A, "Clone").pay().pass().pass();
    copying(&mut s, A, &["Wall of Omens"]);
    assert_eq!(s.stack(), ["Wall of Omens ability"]);
    s.resolve();
    assert_eq!(s.names(A, Zone::Hand).len(), 1);
}

// "You may": then it is a 0/0. [CR 707.5, 614.12a]
#[test]
fn clone_of_nothing() {
    let mut s = scene(["4 Island", "Clone"], ["Wall of Omens", ""]);
    s.cast(A, "Clone").pay().pass().pass();
    copying(&mut s, A, &[]);
    assert_eq!(s.names(A, Zone::Graveyard), ["Clone"]);
}

// The abilities it copies change how it enters. [CR 707.5, 616.2]
#[test]
fn clone_of_something_that_enters_tapped() {
    let mut s = scene(["4 Island", "Clone"], ["Scarwood Treefolk", ""]);
    s.cast(A, "Clone").pay().pass().pass();
    copying(&mut s, A, &["Scarwood Treefolk"]);
    assert!(s.tapped("A's Scarwood Treefolk") && !s.tapped("B's Scarwood Treefolk"));
}

// Two that enter together can't copy each other. Who controls both says which one is first.
// [CR 614.13a, 101.4c]
#[test]
fn clones_entering_together() {
    let mut s = with(["Gray Ogre", "Rise All"], ["", ""], "2 Clone", "");
    s.cast(A, "Rise All").pass().pass().expects(A, Reason::Replacement);
    s.answer(Answer::Choose(1)).expects(A, Reason::ChooseObjects);
    assert_eq!(s.candidates(), ["Gray Ogre"]);
    s.select(&["Gray Ogre"]);
    assert_eq!(s.candidates(), ["Gray Ogre"]);
    s.select(&["Gray Ogre"]);
    assert_eq!(there(&s, A), ["Gray Ogre"; 3]);
}

// The copy effect comes before any other, and the ability that was there is gone.
// [CR 616.1c, 616.1f, 616.1f#2]
#[test]
fn essence_of_the_wild() {
    let mut s =
        scene(["Essence of the Wild; 9 Forest", "Scarwood Treefolk; Ivy Elemental"], ["", ""]);
    s.cast_and_resolve(A, "Scarwood Treefolk");
    assert!(!s.tapped("Essence of the Wild#2"));
    // Either of the two is first, and then the other one still applies.
    s.cast(A, "Ivy Elemental").x(1).pay().pass().pass();
    s.expects(A, Reason::Replacement).answer(Answer::Choose(0));
    assert_eq!(on(&s, "Essence of the Wild#3", "+1/+1"), 0);
    assert_eq!(pt(&s, "Essence of the Wild#3"), (6, 6));
}

// Its effect isn't copying the creature that enters, but others still do something.
// [CR 616.1c, 616.2]
#[test]
fn clone_or_essence() {
    let mut s = scene(["Essence of the Wild; Gray Ogre; 4 Island", "Clone"], ["Kismet", ""]);
    s.cast(A, "Clone").pay().pass().pass();
    let mut t = s.clone();
    s.replace(A, "Clone");
    copying(&mut s, A, &["Gray Ogre"]);
    assert!(s.tapped("Essence of the Wild#2"));
    // After the other one it has lost its own ability.
    t.replace(A, "Essence of the Wild");
    assert!(t.tapped("Essence of the Wild#2"));
}

// [CR 707.9e]
#[test]
fn altered_ego() {
    let mut s = scene(["9 Forest; 9 Island", "Altered Ego"], ["Gray Ogre; Clone (3 +1/+1)", ""]);
    s.cast(A, "Altered Ego").x(3).pay().pass().pass();
    let mut t = s.clone();
    copying(&mut s, A, &["Gray Ogre"]);
    assert_eq!((pt(&s, "A's Gray Ogre"), on(&s, "A's Gray Ogre", "+1/+1")), ((5, 5), 3));
    // As a copy of Clone it copies again, and the counters came with the first copy.
    // [CR 707.9e#1]
    copying(&mut t, A, &["Clone"]);
    copying(&mut t, A, &["Gray Ogre"]);
    assert_eq!((pt(&t, "A's Gray Ogre"), on(&t, "A's Gray Ogre", "+1/+1")), ((2, 2), 0));
}

// If it copies Clone and then nothing, it has the counters. [CR 707.9e]
#[test]
fn altered_ego_as_clone() {
    let mut s = scene(["9 Forest; 9 Island", "Altered Ego"], ["Clone (3 +1/+1)", ""]);
    s.cast(A, "Altered Ego").x(3).pay().pass().pass();
    copying(&mut s, A, &["Clone"]);
    copying(&mut s, A, &[]);
    assert_eq!(on(&s, "A's Clone", "+1/+1"), 3);
}

// Whether it is a creature depends on what it would be, not on what the other is now.
// [CR 707.9f]
#[test]
fn exceptions_for_creatures_only() {
    let mut s = scene(["Forest; Gray Ogre", "2 Vanilla Copier; Animate"], ["", ""]);
    s.cast_at(A, "Animate", "Forest").resolve();
    s.cast(A, "Vanilla Copier").pass().pass();
    copying(&mut s, A, &["Forest"]);
    let c = s.game.chars(s.permanent("Forest#2"));
    assert!(c.supertypes.contains(Supertype::Legendary) && !c.has(Keyword::Haste));
    assert_eq!(on(&s, "Forest#2", "+1/+1"), 0);
    s.cast(A, "Vanilla Copier").pass().pass();
    copying(&mut s, A, &["Gray Ogre"]);
    assert!(s.game.chars(s.permanent("Gray Ogre#2")).has(Keyword::Haste));
    assert_eq!(pt(&s, "Gray Ogre#2"), (4, 4));
}

// The ability triggers after it has entered, and is about what it copied.
// [CR 603.11, 607.2h, 707.9a]
#[test]
fn wall_of_stolen_identity() {
    let mut s = scene(["4 Island", "Wall of Stolen Identity"], ["Gray Ogre", ""]);
    s.cast(A, "Wall of Stolen Identity").pay().pass().pass();
    copying(&mut s, A, &["Gray Ogre"]);
    assert_eq!(s.stack().len(), 1);
    assert!(s.game.chars(s.permanent("A's Gray Ogre")).has(Keyword::Defender));
    s.resolve();
    assert!(s.tapped("B's Gray Ogre"));
    s.to_turn(B, Upkeep);
    assert!(s.tapped("B's Gray Ogre"), "it doesn't untap");
}

// Not if it copies something else after that. [CR 707.9g]
#[test]
fn stolen_identity_of_a_clone() {
    let mut s = scene(["4 Island", "Wall of Stolen Identity"], ["Gray Ogre; Clone (3 +1/+1)", ""]);
    s.cast(A, "Wall of Stolen Identity").pay().pass().pass();
    copying(&mut s, A, &["Clone"]);
    copying(&mut s, A, &["Gray Ogre"]);
    assert!(s.stack().is_empty());
    assert!(!s.tapped("Clone") && !s.tapped("B's Gray Ogre"));
}

// The effect that makes tokens comes first, and then how each of them enters.
// [CR 616.1g, 614.12]
#[test]
fn two_tokens_choose_for_themselves() {
    let mut s = scene(["Doubling Season; Hall of Triumph", "Hatch"], ["Quirion Elves", ""]);
    s.cast_at(A, "Hatch", "Quirion Elves").pass().pass();
    s.expects(A, Reason::Replacement).answer(Answer::Choose(0)).word(A, "red").word(A, "blue");
    let mut all = vec![];
    s.to_turn(A, Upkeep);
    for o in ["A's Quirion Elves#1", "A's Quirion Elves#2"] {
        let mut t = s.clone();
        t.activate_nth(o, 1);
        all.extend(t.mana(A));
    }
    all.sort();
    assert_eq!(all, [ManaType::Blue, ManaType::Red]);
}

// ---- What it is ----

// [CR 208.2b, 614.1c]
#[test]
fn primal_clay() {
    let mut s = scene(["9 Island; 9 Island", "Primal Clay; Clone"], ["", ""]);
    assert_eq!(s.game.chars(s.find(Zone::Hand, A, "Primal Clay")).power.unwrap_or(0), 0);
    s.cast(A, "Primal Clay").pay().pass().pass().mode(1);
    assert_eq!(pt(&s, "Primal Clay"), (2, 2));
    // What was chosen is a part of what is copied, and then the copy has its own choice.
    // [CR 208.2b, 707.2]
    s.cast(A, "Clone").pay().pass().pass();
    copying(&mut s, A, &["Primal Clay"]);
    s.mode(2);
    let c = s.game.chars(s.permanent("Primal Clay#2"));
    assert_eq!(pt(&s, "Primal Clay#2"), (1, 6));
    assert!(c.has(Keyword::Flying) && c.has(Keyword::Defender));
    assert_eq!(pt(&s, "Primal Clay#1"), (2, 2));
}

// [CR 614.1e, 708.11, 208.2b]
#[test]
fn aquamorph_entity() {
    let mut s = scene(["9 Island", "Aquamorph Entity"], ["", ""]);
    s.cast_face_down(A, "Aquamorph Entity").pay().resolve();
    assert_eq!(pt(&s, "Aquamorph Entity"), (2, 2));
    s.turn_up("Aquamorph Entity").pay().expects(A, Reason::ChooseWord);
    s.mode(0).expects(A, Reason::Priority);
    assert_eq!(pt(&s, "Aquamorph Entity"), (5, 1));
}

// [CR 614.1e, 708.11]
#[test]
fn hooded_hydra() {
    let mut s = scene(["9 Forest", "Hooded Hydra; Turn"], ["", ""]);
    s.cast_face_down(A, "Hooded Hydra").pay().resolve();
    assert_eq!(on(&s, "Hooded Hydra", "+1/+1"), 0);
    s.cast_at(A, "Turn", "Hooded Hydra").resolve();
    assert_eq!(pt(&s, "Hooded Hydra"), (5, 5));
}

// ---- Under whose control, and whether at all ----

// First who controls it, so that player makes the choices. [CR 616.1b, 614.12]
#[test]
fn gather_specimens() {
    let mut s = scene(["2 Forest", "Quirion Elves"], ["6 Island; Kismet", "Gather Specimens"]);
    s.cast(A, "Quirion Elves").pay().cast_and_resolve(B, "Gather Specimens");
    s.pass().pass().word(B, "red");
    assert!(there(&s, B).contains(&"Quirion Elves".to_string()));
    // Kismet's controller controls it now.
    assert!(!s.tapped("Quirion Elves"));
}

// It is still a token of the one who creates it. [CR 111.2, 616.1b]
#[test]
fn gathered_tokens() {
    let mut s = scene(["2 Plains", "Raise the Alarm"], ["6 Island", "Gather Specimens"]);
    s.cast(A, "Raise the Alarm").pay().cast_and_resolve(B, "Gather Specimens").resolve();
    let o = s.game.object(s.permanent("Soldier Token")).unwrap();
    assert_eq!((o.controller, o.owner), (Some(B), A));
}

// [CR 614.12, 614.1a]
#[test]
fn containment_priest() {
    let mut s = with(
        ["Containment Priest; 3 Mountain", "Rise; Hatch; Gray Ogre"],
        ["", ""],
        "Hill Giant",
        "",
    );
    s.cast_and_resolve(A, "Gray Ogre");
    s.cast_at(A, "Hatch", "Gray Ogre").resolve();
    s.cast_at(A, "Rise", "Hill Giant").resolve();
    assert_eq!(s.names(A, Zone::Exile), ["Hill Giant"]);
    assert_eq!(there(&s, A).iter().filter(|n| *n == "Gray Ogre").count(), 2);
}

// A spell that can't become a permanent goes to the graveyard. [CR 608.3e, 608.3e#1, 614.17d]
#[test]
fn clone_and_dryad_arbor() {
    let mut s = scene(["No Lands; 4 Island", "Clone; Forest"], ["Dryad Arbor", ""]);
    assert!(!s.offers("Forest"));
    s.cast(A, "Clone").pay().pass().pass();
    copying(&mut s, A, &["Dryad Arbor"]);
    assert_eq!(s.names(A, Zone::Graveyard), ["Clone"]);
}

// Anything else stays where it is. [CR 614.17d]
#[test]
fn grafdiggers_cage() {
    let mut s =
        with(["Grafdigger's Cage; Swamp", "Rise"], ["", ""], "Hill Giant; Gravecrawler", "");
    assert!(!s.offers("Gravecrawler"));
    s.cast_at(A, "Rise", "Hill Giant").resolve();
    assert_eq!(s.names(A, Zone::Graveyard), ["Hill Giant", "Gravecrawler", "Rise"]);
}

// [CR 111.5, 614.17d]
#[test]
fn tokens_that_cant_enter() {
    let mut s = scene(["No Creatures; 2 Plains; Gray Ogre", "Raise the Alarm; Hatch"], ["", ""]);
    s.cast_and_resolve(A, "Raise the Alarm");
    s.cast_at(A, "Hatch", "Gray Ogre").resolve();
    assert_eq!(there(&s, A).len(), 4);
    assert!(!s.batches().flatten().any(|e| matches!(e, Event::CreateToken { .. })));
}

// ---- Other objects that move ----

// [CR 614.13, 614.13a, 614.13a#1, 607.2b, 614.14]
#[test]
fn sutured_ghoul() {
    let mut s = with(["", "Rise All"], ["", ""], "Sutured Ghoul; Runeclaw Bear", "");
    let mut t = with(["", "Rise"], ["", ""], "Sutured Ghoul; Runeclaw Bear; Hill Giant", "");
    s.cast(A, "Rise All").pass().pass();
    // Neither of them can be chosen, so there is nothing to ask.
    assert_eq!(s.names(A, Zone::Battlefield), ["Runeclaw Bear"]);
    assert_eq!(s.names(A, Zone::Exile).len(), 0);
    t.cast_at(A, "Rise", "Sutured Ghoul").pass().pass().expects(A, Reason::ChooseObjects);
    assert_eq!(t.candidates(), ["Runeclaw Bear", "Hill Giant"]);
    t.select(&["Runeclaw Bear", "Hill Giant"]);
    assert_eq!((pt(&t, "Sutured Ghoul"), t.names(A, Zone::Exile).len()), ((5, 5), 2));
}

// What was sacrificed for one can't be for the other. [CR 614.13a]
#[test]
fn eating_the_same_creature() {
    let mut s = with(["Gray Ogre", "Rise All"], ["", ""], "2 Eats Creatures", "");
    s.cast(A, "Rise All").pass().pass().expects(A, Reason::Replacement).answer(Answer::Choose(0));
    assert_eq!(s.candidates(), ["Gray Ogre"]);
    s.select(&["Gray Ogre"]);
    let mut all = ["Eats Creatures#1", "Eats Creatures#2"].map(|o| pt(&s, o));
    all.sort();
    assert_eq!(all, [(1, 1), (2, 2)]);
}

// What enters from the library stays out of it. [CR 614.13b]
#[test]
fn milling_past_what_enters() {
    let mut s = Scenario::new()
        .define(CARDS)
        .hand(A, "Top")
        .library(A, "Grinder; Gray Ogre; Hill Giant; Forest")
        .start(A, PrecombatMain);
    s.cast_and_resolve(A, "Top");
    assert_eq!(there(&s, A), ["Grinder"]);
    assert_eq!(s.names(A, Zone::Graveyard), ["Gray Ogre", "Hill Giant", "Top"]);
    assert_eq!(s.names(A, Zone::Library), ["Forest"]);
}

// ---- Related rules ----

// An instant can't be a permanent, nor can a token be a copy of one. [CR 110.4, 111.5]
#[test]
fn an_instant_that_would_enter() {
    let mut s = with(["", "Rise; Hatch Card"], ["", ""], "Lightning Bolt", "");
    s.cast_at(A, "Rise", "Lightning Bolt").resolve();
    s.cast_at(A, "Hatch Card", "Lightning Bolt").resolve();
    assert!(there(&s, A).is_empty());
    assert_eq!(s.names(A, Zone::Graveyard), ["Lightning Bolt", "Rise", "Hatch Card"]);
}

// Who would control it puts them on it. [CR 122.6a, 616.1b]
#[test]
fn counters_from_the_new_controller() {
    let mut s =
        scene(["6 Forest", "Ivy Elemental"], ["6 Island; Hardened Scales", "Gather Specimens"]);
    s.cast(A, "Ivy Elemental").x(2).pay().cast_and_resolve(B, "Gather Specimens").resolve();
    let put = s.batches().flatten().find_map(|e| match e {
        Event::PutCounters { by, count, .. } => Some((*by, *count)),
        _ => None,
    });
    assert_eq!(put, Some((B, 3)));
}

// What is copied is what it was when it was chosen. [CR 707.2c, 607.2d, 613.2a]
#[test]
fn metamorphic_alteration() {
    let mut s = scene(
        ["6 Island; 3 Swamp; Gray Ogre; Craw Wurm", "Metamorphic Alteration; Clone; Murder"],
        ["", ""],
    );
    s.cast_at(A, "Metamorphic Alteration", "Gray Ogre").pay().pass().pass();
    copying(&mut s, A, &["Craw Wurm"]);
    let ogre = s.permanent("Craw Wurm#1");
    let is = |s: &Play| s.game.chars(ogre).name.to_string();
    assert_eq!((s.game.printed(ogre).name.as_ref(), is(&s)), ("Gray Ogre", "Craw Wurm".into()));
    // Even when the other one is gone.
    s.cast_at(A, "Murder", "Craw Wurm#2").pay().resolve();
    assert_eq!(is(&s), "Craw Wurm");
    // It is copied by others as well. [CR 707.3, 613.2c]
    s.cast(A, "Clone").pay().pass().pass();
    copying(&mut s, A, &["Craw Wurm"]);
    assert_eq!(pt(&s, "Craw Wurm#2"), (6, 4));
}

// [CR 607.2f]
#[test]
fn war_and_peace() {
    let mut s = scene(["", "Treaty"], ["", ""]);
    s.cast(A, "Treaty").pass().pass().expects(A, Reason::ChooseWord);
    let mut t = s.clone();
    s.mode(0).activate("Treaty").resolve();
    assert_eq!((s.life(A), s.life(B)), (20, 19));
    t.mode(1).activate("Treaty").resolve();
    assert_eq!((t.life(A), t.life(B)), (21, 20));
}

// [CR 607.1, 607.1c]
#[test]
fn an_ability_linked_to_itself() {
    let mut s = with(["2 Hoard", ""], ["", ""], "Gray Ogre; Hill Giant; Craw Wurm", "");
    s.activate("Hoard#1").target(&["Gray Ogre"]).resolve();
    s.activate("Hoard#1").target(&["Hill Giant"]).resolve();
    assert_eq!(s.life(A), 23, "one and then two");
    // Not the cards of the other one.
    s.activate("Hoard#2").target(&["Craw Wurm"]).resolve();
    assert_eq!(s.life(A), 24);
}

// Only those that this effect exiled. [CR 607.2b, 614.14]
#[test]
fn void_maw() {
    let mut s =
        with(["Void Maw; Gray Ogre; 3 Swamp; Mountain", "Murder; Shock"], ["Memnite", ""], "", "");
    assert!(!s.can_activate("Void Maw"));
    s.cast_at(A, "Murder", "Gray Ogre").pay().resolve();
    assert_eq!(s.names(A, Zone::Exile), ["Gray Ogre"]);
    s.cast_at(A, "Shock", "Memnite").pay().resolve();
    assert_eq!(s.names(B, Zone::Exile), ["Memnite"]);
    s.activate("Void Maw").select(&["Memnite"]).resolve();
    assert_eq!((s.names(B, Zone::Graveyard).len(), pt(&s, "Void Maw")), (1, (6, 7)));
    s.activate("Void Maw").resolve();
    assert_eq!((s.names(A, Zone::Exile).len(), pt(&s, "Void Maw")), (0, (8, 9)));
    assert!(!s.can_activate("Void Maw"));
}

// The cost is paid, even if something else happens. [CR 118.11]
#[test]
fn a_cost_changed_by_an_effect() {
    let mut s = scene(["Bitter Tea; Gray Ogre; Rest in Peace; Doubling Season", ""], ["", ""]);
    s.activate_nth("Bitter Tea", 0).resolve();
    assert_eq!((s.life(A), s.names(A, Zone::Exile)), (21, vec!["Gray Ogre".to_string()]));
}

// It can't be paid with what can't happen. [CR 614.17b]
#[test]
fn a_cost_that_cant_happen() {
    let s = scene(["Bitter Tea", ""], ["", ""]);
    assert!(s.can_activate("Bitter Tea"));
    let s = scene(["Bitter Tea; Solemnity", ""], ["", ""]);
    assert!(!s.can_activate("Bitter Tea"));
}

// The change to its own effect comes first, and then any other. [CR 614.15, 616.1a]
#[test]
fn galvanic_blast() {
    let mut s = scene(
        ["2 Memnite; 2 Mountain; Furnace of Rath", "2 Galvanic Blast; Phyrexian Walker"],
        ["", ""],
    );
    s.cast(A, "Galvanic Blast");
    s.answer(Answer::Select(vec![B.into()])).pay().resolve();
    assert_eq!(s.life(B), 16);
    s.cast_and_resolve(A, "Phyrexian Walker").cast(A, "Galvanic Blast");
    s.answer(Answer::Select(vec![B.into()])).pay().resolve();
    assert_eq!(s.life(B), 8);
}

// A choice by one player gives the other one, who is earlier in turn order, a choice, which
// then comes before what is left. [CR 101.4d]
#[test]
fn the_order_starts_again() {
    let mut s = with(["", "Rise Own"], ["", ""], "", "2 Gift");
    s.cast(A, "Rise Own").pass().pass();
    s.expects(B, Reason::Replacement).answer(Answer::Choose(0)).yes_no(B, Reason::May, true);
    s.word(A, "red").yes_no(B, Reason::May, false).word(B, "blue");
    assert_eq!((there(&s, A), there(&s, B)), (vec!["Gift".into()], vec!["Gift".into()]));
}

// The Clone copies what the Doppelganger is, with its color and its ability. That ability lets
// the Clone become something else, with the same ability. [CR 707.3, 707.3#1, 707.9a, 707.9c]
#[test]
fn a_clone_of_vesuvan_doppelganger() {
    let mut s =
        scene(["Runeclaw Bear; 9 Island", "Vesuvan Doppelganger; Clone"], ["Hill Giant", ""]);
    let bear = s.permanent("Runeclaw Bear");
    s.cast(A, "Vesuvan Doppelganger").pay().pass().pass();
    s.expects(A, Reason::ChooseObjects).answer(Answer::Select(vec![bear.into()]));
    let doppelganger = *s.game.battlefield().last().unwrap();
    s.cast(A, "Clone").pay().pass().pass();
    s.expects(A, Reason::ChooseObjects).answer(Answer::Select(vec![doppelganger.into()]));
    let clone = *s.game.battlefield().last().unwrap();
    assert_ne!(clone, doppelganger);
    let c = s.game.chars(clone);
    assert_eq!(
        (&*c.name, c.power, c.toughness, c.abilities.len()),
        ("Runeclaw Bear", Some(2), Some(2), 1)
    );
    assert_eq!(c.colors.iter().collect::<Vec<_>>(), [Color::Blue]);
    assert_eq!(c.subtypes.iter().map(ToString::to_string).collect::<Vec<_>>(), ["Bear"]);
    s.to_turn(A, Upkeep);
    s.expects(A, Reason::TriggerOrder).answer(Answer::Choose(0));
    for _ in 0..2 {
        s.expects(A, Reason::Targets).select(&["Hill Giant"]);
    }
    for _ in 0..2 {
        s.pass().pass().yes_no(A, Reason::May, true);
    }
    for id in [clone, doppelganger] {
        let c = s.game.chars(id);
        assert_eq!((&*c.name, c.power, c.abilities.len()), ("Hill Giant", Some(3), 1));
        assert_eq!(c.colors.iter().collect::<Vec<_>>(), [Color::Blue]);
    }
}
