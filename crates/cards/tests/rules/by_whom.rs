//! Votes for players, what a spell or ability has done rather than a cost, the next combat phase of
//! a player, and colorless mana as though it were colored.

use Step::*;
use mtg_cards::scenario::*;
use mtg_engine::{card::Keyword, types::CounterKind};

const CARDS: &str = r#"[
  (name: "Bear", types: [Creature], power: 2, toughness: 2),
  (name: "Giant", types: [Creature], power: 3, toughness: 3),
  (name: "Waste", types: [Land], abilities: [Activated(cost: [Tap], body: (effects: [AddMana([Colorless])]))]),
  (name: "Forest", types: [Land], abilities: [Activated(cost: [Tap], body: (effects: [AddMana([Green])]))]),
  (name: "Council", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
    Vote(Players(who: Players, slot: "votes")),
    ForEach(what: Players, slot: "they", do: [Draw(who: Slot("they"), count: NumberOf("votes", Slot("they")))]),
    LoseLife(who: All([Player, ChoseNumber("votes", Eq, N(0))]), amount: N(1)),
    GainLife(who: Slot("votes"), amount: N(1))])]),
  (name: "Dilemma", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
    Vote(Objects(what: [Type(Creature)], slot: "most", optional: true)),
    If(cond: Compare(Count(Slot("most")), Eq, N(0)), then: [Draw(who: Players)], or_else: [Destroy(Slot("most"))])])]),
  (name: "Uphill", types: [Enchantment], abilities: [
    Replace(would: Enter(what: [Type(Creature)], played: Opponents), does: [Tapped])]),
  (name: "Wisp", types: [Creature], power: 1, toughness: 3, abilities: [
    Triggered(when: Step(step: BeginCombat, whose: You), body: (effects: [
      Choose(from: [Opponent], slot: "player"), LinkAnew("player")])),
    Static(what: [Type(Creature), Attacking, AttackingWhom(Linked("player"))], does: [Boost(power: N(1), toughness: N(0))])]),
  (name: "Horde", types: [Creature], power: 1, toughness: 1, abilities: [
    Static(what: [Type(Creature), Attacking], does: [Boost(power: N(1), toughness: N(0))])]),
  (name: "Seize", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [Lasting(what: Target(0), does: [Control(You)])])]),
  (name: "Liege", types: [Creature], power: 0, toughness: 0, abilities: [Defines([Base(
    power: If(Is(This, [Attacking]), Count(All([Type(Land), ControlledBy(Defender)])), Count(All([Type(Land), ControlledBy(You)]))),
    toughness: N(3))])]),
  (name: "Runner", mana_cost: "{0}", types: [Creature], power: 1, toughness: 1),
  (name: "Arbor", types: [Land, Creature], power: 1, toughness: 1),
  (name: "Bringer", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Move(what: All([In(Hand), OwnedBy(You), Named("Arbor")]), to: Battlefield)])]),
  (name: "Teen", types: [Creature], power: 2, toughness: 2, abilities: [
    Static(what: [This], does: [Gain([Static(what: [Type(Creature), ControlledBy(You)], does: [Gain([Keyword(Menace)])])])]),
    Static(what: [This], does: [Gain([Static(what: [Type(Creature), ControlledBy(You)], does: [Gain([Keyword(Flying)])])])])]),
  (name: "Watcher", types: [Creature], power: 1, toughness: 1, abilities: [
    Triggered(when: Moves(what: [], from: Battlefield, to: Exile, by: You), together: true,
      body: (effects: [PutCounters(kind: "+1/+1", count: Count(Triggering), on: This)]))]),
  (name: "Exiler", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [Move(what: Target(0), to: Exile)])]),
  (name: "Killer", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [Destroy(Target(0))])]),
  (name: "Sweeper", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [Move(what: All([Type(Creature), Not(Named("Watcher"))]), to: Exile)])]),
  (name: "Peace", types: [Enchantment], abilities: [
    Replace(would: Move(to: Graveyard), does: [To(zone: Exile)])]),
  (name: "Altar", types: [Artifact], abilities: [
    Activated(cost: [Exile(what: [Type(Creature), ControlledBy(You), Not(Named("Watcher"))])], body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Dare", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [
      Rules(rules: [Must(what: Attack(what: [Among(Target(0))]))], until: DuringNextCombat(Controller(Target(0))))])]),
  (name: "Puppeteer", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(targets: [(what: [Opponent])], effects: [
      Rules(rules: [ControlPlayers(who: Target(0))], until: DuringNextCombat(Target(0)))])]),
  (name: "Theft", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [])], effects: [
      Move(what: Target(0), to: Exile, slot: "it"),
      Rules(rules: [MayPlay(what: Those(Slot("it"), [Not(Type(Land))]), colorless_as_any: true)], until: Forever)])]),
  (name: "Wurm", mana_cost: "{R}{R}", types: [Creature], power: 5, toughness: 5),
  (name: "Debt", types: [Enchantment], abilities: [
    Named(word: CumulativeUpkeep, cost: [Life(N(1))]),
    Triggered(when: Does(act: MissUpkeep, what: [This]), body: (effects: [
      Move(what: All([In(Library), OwnedBy(TriggeringPlayer)]), to: Exile)]))]),
  (name: "Peeper", types: [Creature], power: 1, toughness: 1, abilities: [
    MayPlayFrom(from: Graveyard, what: [Happened(when: Does(act: Surveil, who: You))])]),
  (name: "Peek", mana_cost: "{0}", types: [Instant], abilities: [Spell(effects: [Act(act: Surveil, count: N(1))])]),
  (name: "Free", mana_cost: "{0}", types: [Creature], power: 1, toughness: 1),
]"#;

fn scene() -> Scenario {
    Scenario::new().define(CARDS)
}

fn three() -> Scenario {
    Scenario::of(3).define(CARDS)
}

/// How many +1/+1 counters are on it.
fn on(s: &Play, name: &str) -> u32 {
    let all = &s.game.object(s.permanent(name)).unwrap().counters;
    all.get(&CounterKind::new("+1/+1")).copied().unwrap_or(0)
}

// [CR 701.38a, 701.38b]
#[test]
fn votes_for_players() {
    let s = three().hand(A, "Council").library(A, "9 Bear").library(B, "9 Bear");
    let mut s = s.library(C, "9 Bear").start(A, PrecombatMain);
    s.cast(A, "Council").pass().pass().pass();
    s.expects(A, Reason::Vote).choose(Choice::Player(B));
    s.expects(B, Reason::Vote).choose(Choice::Player(C));
    s.expects(C, Reason::Vote).choose(Choice::Player(B));
    let hands = [A, B, C].map(|p| s.names(p, Zone::Hand).len());
    assert_eq!(hands, [0, 2, 1]);
    // B has the most, and only A has none.
    assert_eq!([s.life(A), s.life(B), s.life(C)], [19, 21, 20]);
}

// [CR 701.38a]
#[test]
fn a_vote_for_nothing() {
    let scene = || {
        let s = three().battlefield(B, "Bear; Giant").hand(A, "Dilemma");
        let s = s.library(A, "9 Bear").library(B, "9 Bear").library(C, "9 Bear");
        let mut s = s.start(A, PrecombatMain);
        s.cast(A, "Dilemma").pass().pass().pass();
        s
    };
    // Those who vote for none don't count: one vote is the most.
    let mut s = scene();
    let giant = Choice::Object(s.permanent("Giant"));
    s.expects(A, Reason::Vote).choose(Choice::Done);
    s.expects(B, Reason::Vote).choose(Choice::Done);
    s.expects(C, Reason::Vote).choose(giant);
    assert_eq!(s.names(B, Zone::Graveyard), ["Giant"]);
    assert_eq!(s.names(A, Zone::Hand).len(), 0);
    let mut s = scene();
    s.choose(Choice::Done).choose(Choice::Done).choose(Choice::Done);
    assert_eq!(s.names(B, Zone::Graveyard).len(), 0);
    assert_eq!([A, B, C].map(|p| s.names(p, Zone::Hand).len()), [1, 1, 1]);
}

// [CR 109.5, 603.2c]
#[test]
fn what_a_spell_of_yours_exiles() {
    let s = scene().battlefield(A, "Watcher").battlefield(B, "2 Bear; Giant");
    let s = s.hand(A, "Exiler; Sweeper").hand(B, "Exiler");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Exiler", "Giant").resolve().resolve();
    assert_eq!(on(&s, "Watcher"), 1);
    // Once for all that are exiled together.
    s.cast_and_resolve(A, "Sweeper").resolve();
    assert_eq!((on(&s, "Watcher"), s.stack().len()), (3, 0));
    // Not what a spell of somebody else exiles.
    let s = scene().battlefield(A, "Watcher").battlefield(B, "Bear").hand(B, "Exiler");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(B, "Exiler", "Bear").resolve();
    assert_eq!((on(&s, "Watcher"), s.stack().len()), (0, 0));
}

// [CR 614.6]
#[test]
fn exiled_instead_by_your_spell() {
    let s = scene().battlefield(A, "Watcher; Peace").battlefield(B, "Bear").hand(A, "Killer");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Killer", "Bear").resolve().resolve();
    assert_eq!(on(&s, "Watcher"), 1);
}

// [CR 118.1, 602.2b]
#[test]
fn a_cost_is_no_ability_that_exiles() {
    let s = scene().battlefield(A, "Watcher; Altar; Bear");
    let mut s = s.start(A, PrecombatMain);
    s.activate("Altar").resolve();
    assert_eq!(s.names(A, Zone::Exile), ["Bear"]);
    assert_eq!((s.life(A), on(&s, "Watcher")), (21, 0));
}

// [CR 508.1d, 611.2a]
#[test]
fn in_their_next_combat_phase() {
    let s = scene().battlefield(B, "Bear").hand(A, "Dare");
    let mut s = s.library(A, "9 Giant").library(B, "9 Giant").start(A, PrecombatMain);
    s.cast_at(A, "Dare", "Bear").resolve();
    let must = |s: &mut Play| {
        s.to_turn(B, DeclareAttackers);
        s.decision().player
    };
    assert_eq!(must(&mut s), B);
    s.refuses(Answer::Attack(vec![]));
    s.attack(&["Bear"]);
    // The one after that is free.
    s.to_turn(A, Upkeep);
    must(&mut s);
    s.attack(&[]);
}

// [CR 611.2a, 724.5]
#[test]
fn another_player_leads_their_next_combat() {
    let s = scene().battlefield(B, "Bear").hand(A, "Puppeteer");
    let mut s = s.library(A, "9 Giant").library(B, "9 Giant").start(A, PrecombatMain);
    s.cast_at(A, "Puppeteer", "B").resolve();
    let who = |s: &Play| (s.decision().player, s.decision().decider);
    s.to_turn(B, PrecombatMain);
    assert_eq!(who(&s), (B, B));
    s.to(BeginCombat);
    assert_eq!(who(&s), (B, A));
    s.to(PostcombatMain);
    assert_eq!(who(&s), (B, B));
    s.to_turn(A, Upkeep).to_turn(B, BeginCombat);
    assert_eq!(who(&s), (B, B));
}

// [CR 609.4b]
#[test]
fn colorless_as_though_it_were_colored() {
    // It works with what is colorless, but not with another color.
    for (lands, can) in [("2 Waste", true), ("Waste; Forest", false), ("Waste", false)] {
        let s = scene().battlefield(A, lands).battlefield(B, "Wurm").hand(A, "Theft");
        let mut s = s.start(A, PrecombatMain);
        s.cast_at(A, "Theft", "Wurm").resolve();
        assert_eq!(s.offers("Wurm"), can, "{lands}");
        if can {
            s.cast(A, "Wurm").pay().resolve();
            assert!(s.names(A, Zone::Battlefield).contains(&"Wurm".to_string()));
        }
    }
}

// [CR 702.24a]
#[test]
fn a_cumulative_upkeep_that_is_not_paid() {
    let s = scene().battlefield(A, "Debt").library(A, "9 Bear").library(B, "9 Bear");
    let mut s = s.start(B, End);
    s.to_turn(A, Upkeep).pass().pass().yes_no(A, Reason::MayPay, true);
    assert_eq!((s.life(A), s.names(A, Zone::Exile).len(), s.stack().len()), (19, 0, 0));
    s.to_turn(B, End).to_turn(A, Upkeep).pass().pass().yes_no(A, Reason::MayPay, false);
    assert_eq!(s.names(A, Zone::Graveyard), ["Debt"]);
    s.resolve();
    // One was drawn in the turn before this one.
    assert_eq!((s.names(A, Zone::Exile).len(), s.names(B, Zone::Exile).len()), (8, 0));
}

// [CR 701.25a]
#[test]
fn cards_surveilled_this_turn() {
    let s = scene().battlefield(A, "Peeper").hand(A, "2 Peek").graveyard(A, "Free");
    let mut s = s.library(A, "Free; 9 Bear").library(B, "9 Bear").start(A, PrecombatMain);
    // The one that was there all along can't be cast.
    assert!(!s.offers("Free"));
    s.cast(A, "Peek").pass().pass();
    s.expects(A, Reason::ChooseObjects).select(&["Free"]);
    assert_eq!(s.names(A, Zone::Graveyard).iter().filter(|n| *n == "Free").count(), 2);
    assert!(s.offers("Free"));
    s.cast(A, "Free").resolve();
    assert!(!s.offers("Free"));
}

// [CR 701.18b, 305.1]
#[test]
fn creatures_played_by_opponents() {
    let s = scene().battlefield(A, "Uphill").hand(B, "Runner; 2 Arbor; Bringer");
    let mut s = s.library(A, "9 Bear").library(B, "9 Bear").start(B, PrecombatMain);
    s.cast(B, "Runner").resolve();
    assert!(s.tapped("Runner"));
    s.play_land(B, "Arbor");
    assert!(s.tapped("Arbor"));
    // That one is put onto the battlefield, not played.
    // Those are put onto the battlefield, not played.
    s.cast(B, "Bringer").resolve();
    let arbors = s.game.battlefield().iter().filter(|o| s.name(**o) == "Arbor");
    let tapped = arbors.map(|o| s.game.object(*o).unwrap().tapped).collect::<Vec<_>>();
    assert_eq!(tapped, [true, false]);
}

// [CR 113.2c, 613.8c]
#[test]
fn two_abilities_that_each_give_one() {
    let s = scene().battlefield(A, "Teen; Bear").start(A, PrecombatMain);
    for name in ["Teen", "Bear"] {
        let now = s.game.chars(s.permanent(name));
        assert!(now.with(Keyword::Menace) && now.with(Keyword::Flying));
    }
}

// [CR 506.4c, 611.3a, 800.4a]
#[test]
fn whom_they_attacked_has_lost() {
    let s = three().battlefield(A, "Wisp; Bear");
    let s = s.library(A, "9 Bear").library(B, "9 Bear").library(C, "9 Bear");
    let mut s = s.start(A, PrecombatMain);
    s.to(BeginCombat).pass().pass().pass();
    s.expects(A, Reason::ChooseObjects).select(&["B"]);
    s.attack_at(&[("Wisp", "B"), ("Bear", "B")]);
    let power = |s: &Play, name| s.game.chars(s.permanent(name)).power;
    assert_eq!((power(&s, "Wisp"), power(&s, "Bear")), (Some(2), Some(3)));
    s.game.concede(B);
    s.game.check_invariants().unwrap();
    s.game.run();
    s.game.check_invariants().unwrap();
    assert_eq!((power(&s, "Wisp"), power(&s, "Bear")), (Some(1), Some(2)));
    s.to(EndCombat);
    s.game.check_invariants().unwrap();
}

// Attacking what a player who loses defended. [CR 506.4, 506.4c, 611.3a, 800.4a]
#[test]
fn attackers_of_a_player_who_has_lost() {
    let s = three().battlefield(B, "Bear").battlefield(A, "Horde; Giant");
    let s = s.library(A, "9 Bear").library(B, "9 Bear").library(C, "9 Bear");
    let mut s = s.start(A, PrecombatMain);
    s.attack_at(&[("Horde", "C"), ("Giant", "B")]);
    s.game.concede(A);
    s.game.check_invariants().unwrap();
    s.game.run();
    s.game.check_invariants().unwrap();
}

// Whatever changes its controller is removed from combat, and isn't attacking any more.
// [CR 506.4, 611.3a]
#[test]
fn an_attacker_with_another_controller() {
    let s = scene().battlefield(A, "Horde; Giant").battlefield(B, "Bear").hand(B, "2 Seize");
    let s = s.library(A, "9 Bear").library(B, "9 Bear");
    let mut s = s.start(A, PrecombatMain);
    s.attack(&["Horde", "Giant"]);
    let power = |s: &Play, name| s.game.chars(s.permanent(name)).power;
    assert_eq!((power(&s, "Horde"), power(&s, "Giant")), (Some(2), Some(4)));
    s.pass().cast_at(B, "Seize", "Giant").resolve();
    assert_eq!((power(&s, "Horde"), power(&s, "Giant")), (Some(2), Some(3)));
    s.game.check_invariants().unwrap();
    // The one that says so as well.
    s.priority(B).cast_at(B, "Seize", "Horde").resolve();
    assert_eq!((power(&s, "Horde"), power(&s, "Giant")), (Some(1), Some(3)));
    assert_eq!(s.names(B, Zone::Battlefield).len(), 3);
    s.game.check_invariants().unwrap();
}

// [CR 508.5, 604.3]
#[test]
fn a_number_that_combat_decides() {
    let s = three()
        .battlefield(A, "Liege; Forest")
        .battlefield(B, "2 Forest")
        .battlefield(C, "3 Forest");
    let s = s.library(A, "9 Bear").library(B, "9 Bear").library(C, "9 Bear");
    let mut s = s.start(A, PrecombatMain);
    let power = |s: &Play| s.game.chars(s.permanent("Liege")).power;
    assert_eq!(power(&s), Some(1));
    s.attack_at(&[("Liege", "C")]);
    assert_eq!(power(&s), Some(3));
    s.to(PostcombatMain);
    assert_eq!(power(&s), Some(1));
    s.game.check_invariants().unwrap();
}
