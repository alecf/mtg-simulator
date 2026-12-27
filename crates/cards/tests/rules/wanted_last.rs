//! Counters that are chosen, turns and phases that bring something along, what lasting abilities
//! remember, and costs about attachments, tapped creatures and the library.

use Step::*;
use mtg_cards::scenario::*;

const CARDS: &str = r#"[
  // Counters.
  (name: "Heartless", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [
      RemoveCounters(count: N(3), from: Target(0), up_to: true)])]),
  (name: "Two Off", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [RemoveCounters(count: N(2), from: Target(0))])]),
  (name: "Nesting", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature), ControlledBy(You)]), (what: [Type(Creature)])], effects: [
      MoveCounters(count: N(1), from: Target(0), onto: Target(1))])]),
  // Turns and phases.
  (name: "Last Fortune", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [ExtraTurn(with: [(when: Step(step: End, whose: Players), body: (effects: [LoseGame(You)]))])])]),
  (name: "Moraug", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Extra(what: [Combat], with: [(when: Step(step: BeginCombat, whose: Players), body: (effects: [
      Untap(All([Type(Creature), ControlledBy(You)])), GainLife(who: You, amount: N(1))]))])])]),
  // Numbers and words remembered.
  (name: "Later", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Remember(slot: "n", value: Count(All([Type(Creature)]))),
      Delayed(ability: (when: Step(step: End, whose: Players), body: (effects: [GainLife(who: You, amount: Stored("n"))]))),
      Destroy(All([Type(Creature)]))])]),
  (name: "Chief", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [ChooseWord(from: Any(CreatureType), slot: "type"),
      Emblem(abilities: [Static(what: [Type(Creature), ControlledBy(You), Chosen("type")],
        does: [Boost(power: N(1), toughness: N(1))])])])]),
  // Values.
  (name: "At Least", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [
      GainLife(who: You, amount: Max([N(0), Sum([Count(All([Type(Creature), ControlledBy(You)])), N(-1)])])),
      LoseLife(who: Opponents, amount: Min([N(2), Count(All([Type(Creature), ControlledBy(You)]))]))])]),
  (name: "Thousand", types: [Enchantment], abilities: [
    Triggered(when: Casts(who: You, what: [Type(Instant)]), body: (effects: [
      GainLife(who: You, amount: EarlierCasts(of: Triggering, who: You, what: [Other, Type(Instant)]))]))]),
  (name: "Nothing", mana_cost: "{0}", types: [Instant], abilities: [Spell(effects: [])]),
  (name: "Not An Instant", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [])]),
  (name: "Halves", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [LoseLife(who: Players, amount: Half(of: Life(Slot("them")), up: true)),
      Damage(to: Players, amount: Count(All([Type(Creature), ControlledBy(Slot("them"))])))])]),
  // What a spell targets.
  (name: "Dack", types: [Enchantment], abilities: [
    Triggered(when: Casts(who: You, what: [Targets([Type(Creature)])]), body: (effects: [
      Tap(TargetsOf(Triggering))]))]),
  (name: "Poke Two", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)], max: N(2))], effects: [])]),
  // Filters.
  (name: "Gold Bear", mana_cost: "{R}{G}", types: [Creature], power: 2, toughness: 2),
  (name: "Two Colors", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [GainLife(who: You, amount: Count(All([Type(Creature), ColorCount(Eq, N(2))])))])]),
  // Costs.
  (name: "Ornithopter", mana_cost: "{0}", types: [Artifact, Creature], power: 0, toughness: 2),
  (name: "Bola", types: [Artifact], subtypes: ["Equipment"], abilities: [
    Static(what: [Among(Host(This))], does: [Gain([
      Activated(cost: [Tap, Unattach(Giver)], body: (targets: [(what: [Player])], effects: [
        Damage(to: Target(0), amount: N(1))]))])]),
    Named(word: Equip, cost: [Mana("{0}")])]),
  (name: "Many Takers", types: [Artifact], abilities: [
    Activated(cost: [RemoveCounters(count: N(3), from: [Type(Creature), ControlledBy(You)], among: true)],
      body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Foretold", types: [Enchantment], abilities: [
    MayPayFor(who: You, cost: [Mana("{0}")], once: true, any_turn: true)]),
  (name: "Big Bolt", mana_cost: "{9}", types: [Instant], abilities: [
    Spell(effects: [LoseLife(who: Opponents, amount: N(3))])]),
  (name: "Shanna", types: [Creature], power: 1, toughness: 1, abilities: [
    Cant(what: BeTargeted(what: [This], from: [Not(Spell)], of: Some(Opponents)))]),
  (name: "Spell Ward", types: [Creature], power: 1, toughness: 1, abilities: [
    Cant(what: BeTargeted(what: [This], from: [Spell], of: Some(Opponents)))]),
  (name: "Poke One", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [])]),
  (name: "Poker", types: [Artifact], abilities: [
    Activated(cost: [Mana("{0}")], body: (targets: [(what: [Type(Creature)])], effects: []))]),
  (name: "Next First", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Remember(slot: "n", value: N(0)),
      ForEach(what: Players, slot: "each", after_you: true, do: [
        Remember(slot: "n", value: Sum([Stored("n"), N(1)])),
        LoseLife(who: Slot("each"), amount: Stored("n"))])])]),
  // What was in combat, and damage dealt at once.
  (name: "Ares", types: [Creature], power: 0, toughness: 9, abilities: [
    Triggered(when: Moves(what: [Type(Creature), Attacking], from: Battlefield, to: Graveyard),
      body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Zap", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [Destroy(Target(0))])]),
  (name: "Pyro", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Damage(to: All([Type(Creature)]), amount: N(1))])]),
  (name: "Dealer", types: [Enchantment], abilities: [
    Triggered(when: Damage(source: [Type(Sorcery)]), together: true,
      body: (effects: [GainLife(who: You, amount: TriggeringAmount)]))]),
  (name: "Taker", types: [Enchantment], abilities: [
    Triggered(when: Damage(source: [], to: [Type(Creature)]), together: true,
      body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Pirates", types: [Enchantment], abilities: [
    Triggered(when: Damage(source: [Type(Creature), ControlledBy(You)], to: [Player], combat_only: true),
      together: true, to_all: true, body: (effects: [GainLife(who: You, amount: N(1))]))]),
  // Searches, countering, and values.
  (name: "Verge", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Search(what: [Subtype("Forest")], slot: "it"), Search(what: [Subtype("Plains")], slot: "other", again: true),
      Move(what: Slot("it"), to: Hand), Move(what: Slot("other"), to: Hand), Shuffle()])]),
  (name: "Both Lands", types: [Land], subtypes: ["Forest", "Plains"]),
  (name: "Baral", types: [Enchantment], abilities: [
    Triggered(when: Countered(what: [Spell], by: You), body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Negate It", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [In(Stack)])], effects: [Counter(Target(0))])]),
  (name: "Drown", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature), PowerAndToughness(Le, CardsIn(Graveyard, Controller(Slot("candidate"))))])],
      effects: [Destroy(Target(0))])]),
  (name: "Dust", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)], min: N(0), max: If(TurnOf(You), N(2), N(1)))], effects: [Destroy(Target(0))])]),
  (name: "Six Types", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [GainLife(who: You, amount: PermanentTypesAmong(All([In(Graveyard)])))])]),
  (name: "Falco", types: [Enchantment], abilities: [
    Shows(what: Top()), MayPlayFrom(from: Library, what: [], plus: [Life(N(2))])]),
  (name: "Wake Up", types: [Artifact], abilities: [
    Activated(cost: [UntapTapped(what: [Type(Creature)])], body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Put Back", types: [Artifact], abilities: [
    Activated(cost: [Tap, OnTop(what: [In(Hand), OwnedBy(You)])], body: (effects: [GainLife(who: You, amount: N(1))])),
    Activated(cost: [OnBottom(what: [In(Graveyard), OwnedBy(You)])], body: (effects: [GainLife(who: You, amount: N(1))]))]),
]"#;
fn scene() -> Scenario {
    Scenario::new().define(CARDS).library(A, "9 Forest").library(B, "9 Forest")
}
fn settle(s: &mut Play) {
    while !s.stack().is_empty() {
        s.pass();
    }
}
fn counters(s: &Play, name: &str) -> Vec<(String, u32)> {
    let all = &s.game.object(s.permanent(name)).unwrap().counters;
    all.iter().map(|(k, n)| (k.name().to_string(), *n)).collect()
}

// ---- Counters ----

// "Remove up to three counters from target creature": of whatever kinds, and not more than wanted.
// [CR 122.1, 608.2d]
#[test]
fn up_to_three_counters() {
    let there = "Hill Giant (2 +1/+1, 2 charge)";
    let s = scene().battlefield(B, there).hand(A, "Heartless; Two Off");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Heartless", "Hill Giant").pass().pass();
    s.expects(A, Reason::PickCounter).answer(Answer::Choose(0));
    s.answer(Answer::Choose(1)).answer(Answer::Choose(2));
    assert_eq!(counters(&s, "Hill Giant"), [("+1/+1".into(), 1), ("charge".into(), 1)]);
    // Exactly two are all that are left.
    s.cast_at(A, "Two Off", "Hill Giant").pass().pass();
    if s.decision().reason == Reason::PickCounter {
        s.answer(Answer::Choose(0));
    }
    assert!(counters(&s, "Hill Giant").is_empty());
}
// "Move a counter from target permanent you control onto a second target". [CR 122.5]
#[test]
fn a_counter_of_a_chosen_kind_moves() {
    let there = "Hill Giant (2 +1/+1, 1 charge); Memnite";
    let mut s = scene().battlefield(A, there).hand(A, "Nesting").start(A, PrecombatMain);
    s.cast(A, "Nesting").target(&["Hill Giant"]).target(&["Memnite"]).pay().pass().pass();
    s.expects(A, Reason::PickCounter).answer(Answer::Choose(1));
    assert_eq!(counters(&s, "Hill Giant"), [("+1/+1".into(), 2)]);
    assert_eq!(counters(&s, "Memnite"), [("charge".into(), 1)]);
}

// ---- Turns and phases ----

// "Take an extra turn after this one. At the beginning of that turn's end step, you lose the game."
// Not at the end of this one. [CR 500.7, 603.7a]
#[test]
fn an_extra_turn_with_an_end() {
    let mut s = scene().hand(A, "Last Fortune").start(A, PrecombatMain);
    s.cast_and_resolve(A, "Last Fortune");
    s.to(End);
    assert!(s.stack().is_empty());
    s.to_turn(A, PrecombatMain);
    assert_eq!(s.life(A), 20);
    s.to(End);
    assert_eq!(s.stack().len(), 1);
    s.pass().pass();
    assert_eq!(s.game.result(), Some(&GameResult::Win(B)));
}
// "There's an additional combat phase after this phase. At the beginning of that combat, untap all
// creatures you control": twice, once in each of the two. [CR 500.8, 603.7a]
#[test]
fn each_extra_combat_has_its_own() {
    let s = scene().battlefield(A, "Memnite (tapped)").hand(A, "2 Moraug");
    let mut s = s.start(A, PrecombatMain);
    s.cast_and_resolve(A, "Moraug").cast_and_resolve(A, "Moraug");
    let mut lives = vec![];
    while s.game.turn().step != PostcombatMain {
        s.pass();
        if s.decision().reason != Reason::Priority {
            s.attack(&[]);
        }
        if lives.last() != Some(&s.life(A)) {
            lives.push(s.life(A));
        }
    }
    assert_eq!(lives, [20, 21, 22]);
}

// ---- What is remembered ----

// The number as it was, not as it is when the trigger resolves. [CR 603.7a, 608.2h]
#[test]
fn a_number_for_later() {
    let s = scene().battlefield(A, "3 Memnite").hand(A, "Later");
    let mut s = s.start(A, PrecombatMain);
    s.cast_and_resolve(A, "Later").to(End);
    settle(&mut s);
    assert_eq!(s.life(A), 23);
}
// "Choose a creature type. You get an emblem with 'Creatures you control of the chosen type ...'".
// [CR 114.4, 607.2d]
#[test]
fn an_emblem_knows_the_word() {
    let s = scene().battlefield(A, "Hill Giant; Memnite").hand(A, "Chief");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Chief").pass().pass().word(A, "Giant");
    let power = |n: &str| s.game.chars(s.permanent(n)).power;
    assert_eq!((power("Hill Giant"), power("Memnite")), (Some(4), Some(1)));
}

// ---- Values and filters ----

#[test]
fn the_greatest_and_the_least() {
    for (there, mine, theirs) in [("Forest", 20, 20), ("4 Memnite", 23, 18)] {
        let mut s = scene().battlefield(A, there).hand(A, "At Least").start(A, PrecombatMain);
        s.cast_and_resolve(A, "At Least");
        assert_eq!((s.life(A), s.life(B)), (mine, theirs));
    }
}
// "Each player loses half their life", "damage to each player equal to the number of creatures that
// player controls". [CR 608.2h]
#[test]
fn a_number_for_each_player() {
    let s = scene().life(B, 11).battlefield(A, "3 Memnite").battlefield(B, "Memnite");
    let mut s = s.hand(A, "Halves").start(A, PrecombatMain);
    s.cast_and_resolve(A, "Halves");
    assert_eq!((s.life(A), s.life(B)), (10 - 3, 5 - 1));
}
// "For each other instant spell you've cast before it this turn." [CR 601.2i]
#[test]
fn spells_cast_before_it() {
    let s = scene().battlefield(A, "Thousand").hand(A, "Not An Instant; 3 Nothing");
    let mut s = s.start(A, PrecombatMain);
    s.cast_and_resolve(A, "Not An Instant");
    for gained in [0, 1, 3] {
        s.cast(A, "Nothing");
        settle(&mut s);
        assert_eq!(s.life(A), 20 + gained);
    }
}
// "Whenever you cast a spell that targets one or more creatures, tap those creatures."
// [CR 115.1, 608.2h]
#[test]
fn what_that_spell_targets() {
    let s = scene().battlefield(A, "Dack").battlefield(B, "Memnite; Hill Giant; Craw Wurm");
    let mut s = s.hand(A, "Poke Two").start(A, PrecombatMain);
    s.cast(A, "Poke Two").target(&["Memnite", "Hill Giant"]);
    settle(&mut s);
    assert!(s.tapped("Memnite") && s.tapped("Hill Giant") && !s.tapped("Craw Wurm"));
}
// [CR 105.2, 105.2b]
#[test]
fn exactly_two_colors() {
    let s = scene().battlefield(A, "2 Gold Bear; Memnite; Hill Giant").hand(A, "Two Colors");
    let mut s = s.start(A, PrecombatMain);
    s.cast_and_resolve(A, "Two Colors");
    assert_eq!(s.life(A), 22);
}

// ---- Costs ----

// "{T}, Unattach [this Equipment]", an ability of the creature. [CR 602.1a, 701.3d]
#[test]
fn unattached_to_pay() {
    let mut s = scene().battlefield(A, "Bola; Hill Giant").start(A, PrecombatMain);
    s.activate("Bola").target(&["Hill Giant"]).resolve();
    s.activate("Hill Giant").target(&["B"]).pay();
    assert_eq!(s.game.object(s.permanent("Bola")).unwrap().attached, None);
    settle(&mut s);
    assert_eq!(s.life(B), 19);
    assert!(!s.can_activate("Hill Giant"));
}
// "Untap a tapped creature you control". [CR 118.3, 701.26b]
#[test]
fn untapped_to_pay() {
    let s =
        scene().battlefield(A, "Wake Up; Memnite (tapped)").battlefield(B, "Ornithopter (tapped)");
    let mut s = s.start(A, PrecombatMain);
    s.activate("Wake Up").pay();
    assert!(!s.tapped("Memnite") && s.tapped("Ornithopter"));
    settle(&mut s);
    assert_eq!(s.life(A), 21);
    assert!(!s.can_activate("Wake Up"));
}
// "Put a card from your hand on top of your library", "a card from your graveyard on the bottom".
// [CR 118.3, 401.2]
#[test]
fn put_on_the_library_to_pay() {
    let s = scene().battlefield(A, "Put Back").hand(A, "Memnite").graveyard(A, "Ornithopter");
    let mut s = s.start(A, PrecombatMain);
    s.activate_nth("Put Back", 0).pay();
    settle(&mut s);
    // Only the second one is offered, as it is tapped.
    s.activate_nth("Put Back", 0).pay();
    settle(&mut s);
    let library = s.names(A, Zone::Library);
    assert_eq!((library.len(), s.life(A)), (11, 22));
    assert!(library.first() != library.last());
    assert_eq!(s.names(A, Zone::Hand).len() + s.names(A, Zone::Graveyard).len(), 0);
}
// "Remove three counters from among creatures you control": of any kinds. [CR 118.3, 122.1]
#[test]
fn counters_from_among_several() {
    let there = "Many Takers; Hill Giant (1 +1/+1, 1 charge); Memnite (2 charge)";
    let s = scene().battlefield(A, there).battlefield(B, "Craw Wurm (5 charge)");
    let mut s = s.start(A, PrecombatMain);
    s.activate("Many Takers").expects(A, Reason::PayCost);
    // The +1/+1 counter stays.
    s.answer(Answer::Choose(1)).answer(Answer::Choose(1));
    if s.decision().reason == Reason::PayCost {
        s.answer(Answer::Choose(1));
    }
    settle(&mut s);
    assert_eq!(counters(&s, "Hill Giant"), [("+1/+1".into(), 1)]);
    assert_eq!((counters(&s, "Memnite"), s.life(A)), (vec![], 21));
    assert!(!s.can_activate("Many Takers"));
}
// "Once each turn, you may pay {0} rather than pay the mana cost for a spell you cast." [CR 118.9]
#[test]
fn another_cost_once_each_turn() {
    let s = scene().battlefield(A, "Foretold").hand(A, "3 Big Bolt; Nothing");
    let mut s = s.start(A, PrecombatMain);
    // Cast for its own cost, a spell doesn't use it up.
    s.begin_cast(A, "Nothing");
    if s.decision().reason == Reason::WhichCost {
        s.answer(Answer::Choose(0));
    }
    settle(&mut s);
    s.cast_and_resolve(A, "Big Bolt");
    assert_eq!(s.life(B), 17);
    assert!(!s.offers("Big Bolt"));
    // In the turn of an opponent, too.
    s.to_turn(B, PrecombatMain).pass();
    s.cast_and_resolve(A, "Big Bolt");
    assert_eq!(s.life(B), 14);
    assert!(!s.offers("Big Bolt"));
}
// "Can't be the target of abilities", or of spells only: also while the spell is still a card.
// [CR 115.4, 601.2c, 602.2b]
#[test]
fn not_the_target_of_abilities_only() {
    for (there, spell, ability) in [("Shanna", true, false), ("Spell Ward", false, true)] {
        let s = scene().battlefield(B, there).battlefield(A, "Poker").hand(A, "Poke One");
        let s = s.start(A, PrecombatMain);
        assert_eq!((s.offers("Poke One"), s.can_activate("Poker")), (spell, ability));
    }
}
// "Starting with the next opponent in turn order". [CR 101.4]
#[test]
fn starting_with_the_next_opponent() {
    let s = Scenario::of(3).define(CARDS).hand(B, "Next First");
    let mut s = s.start(B, PrecombatMain);
    s.cast(B, "Next First");
    settle(&mut s);
    assert_eq!((s.life(C), s.life(A), s.life(B)), (19, 18, 17));
}

// ---- Combat and damage ----

// "Whenever an attacking creature dies": it was one as it died. [CR 603.10a, 608.2h]
#[test]
fn an_attacking_creature_dies() {
    let s = scene().battlefield(A, "Ares; 2 Memnite").hand(A, "2 Zap");
    let mut s = s.start(A, PrecombatMain);
    s.attack(&["Memnite#1"]);
    s.priority(A).cast_at(A, "Zap", "Memnite#1");
    settle(&mut s);
    assert_eq!(s.life(A), 21);
    s.priority(A).cast_at(A, "Zap", "Memnite");
    settle(&mut s);
    assert_eq!(s.life(A), 21);
}
// "Whenever a source deals damage": once for all that it deals at the same time. "Whenever a
// creature is dealt damage": once for each of them. [CR 603.2c]
#[test]
fn damage_dealt_at_once() {
    for (watcher, gained) in [("Dealer", 3), ("Taker", 3)] {
        let s = scene().battlefield(A, watcher).battlefield(B, "3 Hill Giant").hand(A, "Pyro");
        let mut s = s.start(A, PrecombatMain);
        s.cast_and_resolve(A, "Pyro");
        assert_eq!(s.stack().len(), if watcher == "Dealer" { 1 } else { 0 });
        while s.decision().reason == Reason::TriggerOrder || !s.stack().is_empty() {
            match s.decision().reason {
                Reason::TriggerOrder => s.answer(Answer::Choose(0)),
                _ => s.pass(),
            };
        }
        assert_eq!(s.life(A), 20 + gained);
    }
    // Two blockers that deal damage to one creature: one trigger.
    let s = scene().battlefield(A, "Taker; Craw Wurm").battlefield(B, "2 Memnite");
    let mut s = s.start(A, PrecombatMain);
    s.attack(&["Craw Wurm"]).block(&[("Memnite#1", "Craw Wurm"), ("Memnite#2", "Craw Wurm")]);
    s.divide(&[("Memnite#1", 5), ("Memnite#2", 1)]);
    while s.game.turn().step != PostcombatMain {
        match s.decision().reason {
            Reason::TriggerOrder => s.answer(Answer::Choose(0)),
            _ => s.pass(),
        };
    }
    // The creature that attacked, and the two that it dealt damage to.
    assert_eq!(s.life(A), 23);
}
// "Whenever one or more creatures you control deal combat damage to one or more players."
#[test]
fn damage_to_one_or_more_players() {
    let s = Scenario::of(3).define(CARDS).battlefield(A, "Pirates; 2 Memnite");
    let mut s = s.start(A, PrecombatMain);
    s.attack_at(&[("Memnite#1", "B"), ("Memnite#2", "C")]).to(EndCombat);
    settle(&mut s);
    assert_eq!((s.life(A), s.life(B), s.life(C)), (21, 19, 19));
}

// ---- Searches, countering, and values ----

// A card that is a Forest and a Plains is found once. [CR 701.23h]
#[test]
fn found_only_once() {
    let s = Scenario::new().define(CARDS).library(A, "Both Lands; Hill Giant").hand(A, "Verge");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Verge").pass().pass();
    s.select(&["Both Lands"]);
    // There is no other to find.
    assert_eq!(s.names(A, Zone::Hand), ["Both Lands"]);
    assert_eq!(s.decision().reason, Reason::Priority);
}
// "Whenever a spell or ability you control counters a spell." [CR 701.6a]
#[test]
fn who_counters() {
    for (who, gained) in [(A, 1), (B, 0)] {
        let s = scene().battlefield(A, "Baral").hand(A, "Nothing").hand(who, "Negate It");
        let mut s = s.start(A, PrecombatMain);
        s.cast(A, "Nothing").priority(who).cast_at(who, "Negate It", "Nothing");
        settle(&mut s);
        assert_eq!(s.life(A), 20 + gained);
    }
}
// "With power and toughness no greater than the number of cards in its controller's graveyard."
#[test]
fn compared_with_its_own_controller() {
    let there = scene().battlefield(A, "Memnite").battlefield(B, "Ornithopter; Craw Wurm");
    let mut s = there.graveyard(B, "2 Forest").hand(A, "Drown").start(A, PrecombatMain);
    s.begin_cast(A, "Drown");
    assert_eq!(s.candidates(), ["Ornithopter"]);
}
// "If it's your turn, up to two." [CR 601.2c]
#[test]
fn how_many_targets_there_may_be() {
    for (turn, n) in [(A, 2), (B, 1)] {
        let s = scene().battlefield(B, "3 Memnite").hand(A, "Dust");
        let mut s = s.start(turn, PrecombatMain);
        s.priority(A).begin_cast(A, "Dust");
        assert!(matches!(s.decision().kind, Kind::Select { max, .. } if max == n));
    }
}
// [CR 110.4]
#[test]
fn permanent_types_only() {
    let s = scene().graveyard(A, "Memnite; Forest; Verge; Zap").hand(A, "Six Types");
    let mut s = s.start(A, PrecombatMain);
    s.cast_and_resolve(A, "Six Types");
    assert_eq!(s.life(A), 23);
}
// "You may cast spells from the top of your library by paying 2 life in addition to their other
// costs." No lands. [CR 118.8, 601.2f]
#[test]
fn cast_from_the_library_for_more() {
    let s = Scenario::new().define(CARDS).library(A, "Memnite; Forest").battlefield(A, "Falco");
    let mut s = s.start(A, PrecombatMain);
    s.cast_and_resolve(A, "Memnite");
    assert_eq!(s.life(A), 18);
    assert!(!s.offers("Forest"));
}
