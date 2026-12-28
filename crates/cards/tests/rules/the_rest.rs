//! What the last cards that are left ask of the engine.

use Step::*;
use mtg_cards::scenario::*;
use mtg_engine::{event::Event, types::ManaType};

const CARDS: &str = r#"[
  (name: "Bear", mana_cost: "{0}", types: [Creature], power: 2, toughness: 2, abilities: []),
  (name: "Giant", types: [Creature], power: 4, toughness: 4, abilities: []),
  (name: "Bolt", mana_cost: "{0}", types: [Instant], abilities: [Spell(targets: [(what: [AnyTarget])],
    effects: [Damage(to: Target(0), amount: N(3))])]),
  (name: "Sting", mana_cost: "{0}", types: [Instant], abilities: [Spell(targets: [(what: [AnyTarget])],
    effects: [Damage(to: Target(0), amount: N(1))])]),
  (name: "Venom", mana_cost: "{0}", types: [Artifact], abilities: [Activated(cost: [Mana("{0}")],
    body: (targets: [(what: [AnyTarget])], effects: [Damage(to: Target(0), amount: N(1))])),
    Keyword(Deathtouch)]),
  (name: "Shrink", mana_cost: "{0}", types: [Instant], abilities: [Spell(targets: [(what: [Type(Creature)])],
    effects: [Lasting(what: Target(0), does: [Boost(power: N(-4), toughness: N(-4))])])]),
  (name: "Sturdy", types: [Creature], power: 4, toughness: 4, abilities: [
    Cant(what: DieOfManySources([This]))]),
  (name: "Pile On", mana_cost: "{0}", types: [Instant], abilities: [Spell(targets: [(what: [Type(Creature)])],
    effects: [PutCounters(kind: "charge", on: Target(0)), PutCounters(kind: "+1/+1", on: Target(0), count: N(2))])]),
  (name: "Sorter", mana_cost: "{0}", types: [Instant], abilities: [Spell(targets: [(what: [In(Battlefield)])],
    effects: [ForEachKind(of: Target(0), slot: "kind", do: [
      ChooseWord(from: Named(["more", "less"]), slot: "way"),
      If(cond: Chose("way", "more"), then: [PutCounters(kind: "=kind", on: Target(0))],
        or_else: [RemoveCounters(kind: "=kind", from: Target(0), count: N(1))])])])]),
  (name: "Leech", types: [Enchantment], abilities: [Triggered(when: AnyOf([
      Tapped(what: [Type(Artifact), ControlledBy(Opponents)]),
      Activates(who: Opponents, what: [Type(Artifact)], mana: true, tap: false)]),
    body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Gadget", types: [Artifact], abilities: [
    Activated(cost: [Tap], body: (effects: [AddMana([Green])])),
    Activated(cost: [Mana("{0}")], body: (effects: [AddMana([Red])])),
    Activated(cost: [Mana("{0}")], body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Maze", types: [Enchantment], abilities: [
    Cant(what: Use(Spells(what: [SharesColorWithLastSpell])))]),
  (name: "Red Thing", mana_cost: "{0}", color_indicator: [Red], types: [Instant], abilities: [Spell(effects: [])]),
  (name: "Red and Blue Thing", mana_cost: "{0}", color_indicator: [Red, Blue], types: [Instant], abilities: [Spell(effects: [])]),
  (name: "Blue Thing", mana_cost: "{0}", color_indicator: [Blue], types: [Instant], abilities: [Spell(effects: [])]),
  (name: "Truce", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [Rules(rules: [
    Cant(what: Attack(what: [Type(Creature)])),
    Cant(what: BeTargeted(what: [OneOf([Player, In(Battlefield)])], not_triggered: true))],
    until: EndOfFollowingTurn)])]),
  (name: "Pinger", types: [Artifact], abilities: [
    Activated(cost: [Mana("{0}")], body: (targets: [(what: [Player])], effects: [Damage(to: Target(0), amount: N(1))])),
    Triggered(when: Step(step: Upkeep, whose: You), body: (targets: [(what: [Opponent])],
      effects: [LoseLife(who: Target(0), amount: N(1))]))]),
  (name: "Fumes", mana_cost: "{0}", types: [Instant], abilities: [Spell(targets: [(what: [Subtype("Plains")])],
    effects: [Rules(rules: [Replace(would: Mana(from: [Among(Target(0))]),
      does: [ManaOf(of: These([Colorless]), rather_than: [White])])], until: Forever)])]),
  (name: "Two Colors", types: [Land], subtypes: ["Plains", "Island"], abilities: []),
  (name: "Gavel", mana_cost: "{0}", types: [Instant], abilities: [Spell(effects: [Rules(rules: [ChoosesVotes])])]),
  (name: "Poll", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [Vote(Words(["up", "down"])),
    GainLife(who: You, amount: Stored("up")), LoseLife(who: You, amount: Stored("down"))])]),
  (name: "Broker", types: [Enchantment], abilities: [MoreVotes(may: true)]),
  (name: "Fierce Bolt", mana_cost: "{0}", types: [Instant], abilities: [
    Cant(what: PreventDamage(by: [This], to: [Type(Creature)]), zone: Stack),
    Cant(what: RedirectDamageFrom(by: [This], to: [Type(Creature)]), zone: Stack),
    Spell(targets: [(what: [AnyTarget])], effects: [Damage(to: Target(0), amount: N(3))])]),
  (name: "Ward Off", mana_cost: "{0}", types: [Instant], abilities: [Spell(effects: [
    Rules(rules: [Replace(would: Damage(), does: [Prevent(None)])])])]),
  (name: "Martyr", types: [Creature], power: 1, toughness: 9, abilities: [
    Replace(would: Damage(to: [OneOf([Among(You), Type(Creature)]), Not(This)]), does: [Redirect(This)])]),
  (name: "Six", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [RollDice(sides: 6, slot: "roll"), GainLife(who: You, amount: Stored("roll"))])]),
  (name: "Two Sixes", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [RollDice(sides: 6, count: N(2), slot: "roll"), GainLife(who: You, amount: Stored("roll"))])]),
  (name: "Twenty", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [RollDice(sides: 20, slot: "roll"), GainLife(who: You, amount: Stored("roll"))])]),
  (name: "Swapper", types: [Creature], power: 2, toughness: 5, abilities: [ExchangesRoll(sides: 6)]),
  (name: "Bamboozle", mana_cost: "{0}", types: [Instant], abilities: [Spell(targets: [(what: [Player])], effects: [
    Rules(rules: [Replace(would: RollDice(who: Target(0)), next: Time, does: [ExtraDieFor(You)])])])]),
  (name: "Reveler", types: [Enchantment], abilities: [Triggered(when: Rolls(who: Players), together: true,
    body: (effects: [LoseLife(who: Opponents, amount: N(1))]))]),
  (name: "Fair Mana", mana_cost: "{0}", types: [Instant], abilities: [Spell(effects: [Rules(rules: [
    Replace(would: AddsMana(who: You), does: [
      ManaOf(of: These([White]), rather_than: [White, Blue, Black, Red, Green])])])])]),
  (name: "Ritual", mana_cost: "{0}", types: [Instant], abilities: [Spell(effects: [
    AddMana([Black, Black, Colorless])])]),
  (name: "Present", mana_cost: "{0}", types: [Instant], abilities: [Spell(targets: [(what: [Player])],
    effects: [AddManaTo(who: Target(0), mana: [Red])])]),
  (name: "Choice", types: [Artifact], abilities: [Activated(cost: [Tap],
    body: (effects: [AddManaOf(choices: AnyColor)]))]),
  (name: "Drain", mana_cost: "{X}{1}", types: [Sorcery], abilities: [XOnlyAmong([Black, Red]),
    Spell(effects: [GainLife(who: You, amount: SpentOnX(Black)), LoseLife(who: Opponents, amount: X)])]),
  (name: "Twin", mana_cost: "{0}", types: [Instant], abilities: [Spell(targets: [(what: [In(Stack), Spell])],
    effects: [Copy(what: Target(0))])]),
  (name: "Pact", mana_cost: "{0}", types: [Instant], abilities: [Spell(effects: [Emblem(name: "Deal",
    this_turn: true, abilities: [Activated(cost: [Life(N(1))], body: (effects: [AddMana([Colorless])]))])])]),
  (name: "Five", mana_cost: "{5}", types: [Artifact], abilities: []),
  (name: "Halt", mana_cost: "{0}", types: [Instant], abilities: [Spell(effects: [Rules(rules: [
    AttacksUntapped(what: [Type(Creature), ControlledBy(You)], only_if: Is(Target(0), [Not(Tapped)]))])],
    targets: [(what: [Type(Creature)])])]),
  (name: "Share", mana_cost: "{0}", types: [Instant], abilities: [Spell(
    targets: [(what: [Type(Creature)], min: N(1), max: N(3), divide: N(3))],
    effects: [PutCounters(kind: "+1/+1", count: Divided, on: Target(0)), ThisWay("those"),
      ForEach(what: Slot("those"), slot: "it", do: [
        GainLife(who: You, amount: AmountFor("those", Slot("it")))])])]),
  (name: "Shield", mana_cost: "{0}", types: [Instant], abilities: [Spell(targets: [(what: [Type(Creature)])],
    effects: [Note(what: You, slot: "caster"), Lasting(what: Target(0), does: [Gain([Activated(
      cost: [Mana("{0}")], anybody: true, only_if: Is(You, [Among(Slot("caster"))]),
      body: (targets: [(what: [Player])], effects: [LoseLife(who: Target(0), amount: N(1))]))])])])]),
  (name: "Golem", mana_cost: "{2}", types: [Creature], power: 1, toughness: 2, abilities: [
    Named(word: Kicker, cost: [Mana("{X}")]), XOneOfEach,
    Replace(would: Enter(), only_if: Paid("Kicker"), does: [Counters(kind: "+1/+1", count: X)])]),
  (name: "Riddler", types: [Artifact], abilities: [Activated(cost: [Mana("{0}")], body: (effects: [
    ChooseWord(secret: true, from: Fresh(["1", "2"]), slot: "mine"),
    If(cond: Is(You, [ChoseWord("mine", "1")]), then: [Remember(slot: "1", value: N(1)), Link("1")]),
    If(cond: Is(You, [ChoseWord("mine", "2")]), then: [Remember(slot: "2", value: N(1)), Link("2")]),
    If(cond: Is(You, [OneOf([ChoseWord("mine", "1"), ChoseWord("mine", "2")])]), then: [
      ChooseWord(who: Opponents, from: Named(["1", "2"]), slot: "guess"),
      GainLife(who: You, amount: N(1))])]))]),
]"#;
fn scene() -> Scenario {
    Scenario::new().define(CARDS)
}
fn size(s: &Play, name: &str) -> (i32, i32) {
    let c = s.game.chars(s.permanent(name));
    (c.power.unwrap(), c.toughness.unwrap())
}

// ---- Damage ----

// Only as much as one source has dealt counts. Deathtouch is another matter, and so is a toughness
// of 0. [CR 704.5f, 704.5g, 704.5h]
#[test]
fn lethal_only_from_one_source() {
    let start = || {
        let s = scene().battlefield(A, "Sturdy; Giant; Venom").hand(A, "3 Bolt; Sting; Shrink");
        s.start(A, PrecombatMain)
    };
    let mut s = start();
    s.cast_at(A, "Bolt", "Sturdy").resolve().cast_at(A, "Bolt", "Sturdy").resolve();
    s.cast_at(A, "Sting", "Sturdy").resolve();
    assert_eq!(s.damage("Sturdy"), 7);
    s.activate("Venom").target(&["Sturdy"]).resolve();
    assert_eq!(s.names(A, Zone::Graveyard).iter().filter(|n| *n == "Sturdy").count(), 1);
    let mut s = start();
    s.cast_at(A, "Bolt", "Giant").resolve().cast_at(A, "Bolt", "Giant").resolve();
    assert_eq!(s.names(A, Zone::Battlefield), ["Sturdy", "Venom"]);
    s.cast_at(A, "Shrink", "Sturdy").resolve();
    assert_eq!(s.names(A, Zone::Battlefield), ["Venom"]);
}
// What one source has dealt adds up, and is gone after the turn. [CR 120.6, 514.2]
#[test]
fn one_source_again_and_again() {
    const TOOL: &str = r#"[(name: "Needle", types: [Artifact], abilities: [Activated(cost: [Mana("{0}")],
      body: (targets: [(what: [Type(Creature)])], effects: [Damage(to: Target(0), amount: N(1))]))])]"#;
    let s = scene().define(TOOL).battlefield(A, "Sturdy; Needle").library(B, "9 Forest");
    let mut s = s.library(A, "9 Forest").start(A, PrecombatMain);
    for _ in 0..3 {
        s.activate("Needle").target(&["Sturdy"]).resolve();
    }
    s.to_turn(B, PrecombatMain);
    for _ in 0..3 {
        s.priority(A).activate("Needle").target(&["Sturdy"]).resolve();
    }
    assert_eq!(s.damage("Sturdy"), 3);
    s.priority(A).activate("Needle").target(&["Sturdy"]).resolve();
    assert_eq!(s.names(A, Zone::Battlefield), ["Needle"]);
}
// For a creature only. [CR 614.9, 615.12, 101.2]
#[test]
fn damage_that_stays_on_a_creature() {
    let start = || scene().hand(A, "Fierce Bolt; Ward Off; Bolt");
    let mut s = start().battlefield(B, "Giant").start(A, PrecombatMain);
    s.cast(A, "Ward Off").resolve().cast_at(A, "Fierce Bolt", "Giant").resolve();
    assert_eq!(s.damage("Giant"), 3);
    let start = || start().battlefield(B, "Giant; Martyr");
    let mut s = start().start(A, PrecombatMain);
    s.cast_at(A, "Fierce Bolt", "Giant").resolve();
    assert_eq!((s.damage("Giant"), s.damage("Martyr")), (3, 0));
    let mut s = start().start(A, PrecombatMain);
    s.cast_at(A, "Fierce Bolt", "B").resolve();
    assert_eq!((s.life(B), s.damage("Martyr")), (20, 3));
    let mut s = start().start(A, PrecombatMain);
    s.cast_at(A, "Bolt", "Giant").resolve();
    assert_eq!((s.damage("Giant"), s.damage("Martyr")), (0, 3));
}

// ---- Counters ----

// One choice for each kind there is, and only for those. [CR 122.1]
#[test]
fn for_each_kind_of_counter() {
    let s = scene().battlefield(A, "Giant").hand(A, "Pile On; 2 Sorter");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Sorter", "Giant").resolve();
    assert_eq!(s.decision().reason, Reason::Priority);
    s.cast_at(A, "Pile On", "Giant").resolve().cast_at(A, "Sorter", "Giant").pass().pass();
    let counters = |s: &Play, kind: &str| {
        let o = s.game.object(s.permanent("Giant")).unwrap();
        o.counters.iter().find(|(k, _)| k.name() == kind).map_or(0, |(_, n)| *n)
    };
    s.word(A, "more").word(A, "less");
    let now = (counters(&s, "charge"), counters(&s, "+1/+1"));
    assert!(now == (2, 1) || now == (0, 3), "{now:?}");
}

// ---- Abilities ----

// {T} in the cost of a mana ability taps it; without that symbol the activation itself counts.
// [CR 602.1a, 605.3b]
#[test]
fn abilities_without_the_tap_symbol() {
    let mut s = scene().battlefield(A, "Leech").battlefield(B, "Gadget").start(B, PrecombatMain);
    s.activate_nth("Gadget", 0).resolve();
    assert_eq!(s.life(A), 21);
    // It is tapped, so its first ability isn't offered.
    s.activate_nth("Gadget", 0).resolve();
    assert_eq!(s.life(A), 22);
    s.activate_nth("Gadget", 1).resolve().resolve();
    assert_eq!((s.life(A), s.life(B)), (23, 21));
}
// This turn and the next one, whoever's that is. A triggered ability can have targets.
// [CR 113.3b, 113.3c, 514.2]
#[test]
fn a_truce_for_two_turns() {
    let s = scene().battlefield(A, "Giant; Pinger").battlefield(B, "Bear; Pinger");
    let s = s.hand(A, "Truce; Bolt").library(A, "9 Forest").library(B, "9 Forest");
    let mut s = s.start(A, PrecombatMain);
    assert!(s.offers("Bolt") && s.can_activate("Pinger"));
    s.cast(A, "Truce").resolve();
    assert!(!s.offers("Bolt") && !s.can_activate("Pinger"));
    s.to_turn(B, Upkeep).target(&["A"]).resolve();
    assert_eq!(s.life(A), 19);
    s.to(PrecombatMain);
    assert!(s.can_attack().is_empty());
    s.to_turn(A, Upkeep).target(&["B"]).resolve().to(PrecombatMain);
    assert_eq!(s.life(B), 19);
    assert!(s.offers("Bolt") && s.can_activate("Pinger"));
}

// ---- Spells and mana ----

// The colors of the last spell cast, whoever cast it, until the turn is over. [CR 105.2, 601.2i]
#[test]
fn not_the_color_of_the_last_spell() {
    let s =
        scene().battlefield(B, "Maze").hand(A, "2 Red Thing; Blue Thing; Red and Blue Thing; Bolt");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Red Thing");
    let can = |s: &Play, names: [&str; 3]| names.map(|n| s.offers(n));
    let all = ["Red Thing", "Blue Thing", "Red and Blue Thing"];
    assert_eq!(can(&s, all), [false, true, false]);
    s.resolve();
    assert_eq!(can(&s, all), [false, true, false]);
    s.cast(A, "Blue Thing").resolve();
    assert_eq!(can(&s, all), [true, false, false]);
    s.cast_at(A, "Bolt", "B").resolve();
    assert_eq!(can(&s, all), [true, false, true]);
}
// Only the white mana, and for as long as the land is there. [CR 106.12b, 611.2a]
#[test]
fn colorless_instead_of_white() {
    let s = scene().battlefield(A, "Two Colors; Plains").hand(A, "Fumes");
    let mut s = s.library(A, "9 Forest").library(B, "9 Forest").start(A, PrecombatMain);
    s.cast_at(A, "Fumes", "Two Colors").resolve().to_turn(B, Upkeep).to_turn(A, PrecombatMain);
    for (nth, mana) in [(0, ManaType::Colorless), (1, ManaType::Blue)] {
        let mut s = Play::new(s.game.clone());
        s.activate_nth("Two Colors", nth);
        assert_eq!(s.mana(A), [mana]);
    }
    s.activate("Plains");
    assert_eq!(s.mana(A), [ManaType::White]);
}

// ---- Votes ----

// Somebody else chooses what a player votes for, but not whether they vote once more. The latest
// effect counts. [CR 701.38a, 701.38d]
#[test]
fn choosing_the_votes_of_others() {
    let s = scene().hand(A, "Gavel; Poll").hand(B, "Gavel").battlefield(B, "Broker");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Gavel").resolve().cast(A, "Poll").pass().pass();
    let voter = |s: &Play, p| s.game.abilities_behind(p).voter;
    assert_eq!([voter(&s, A), voter(&s, B)], [Some(A), None]);
    s.expects(A, Reason::Vote).mode(0);
    assert_eq!(voter(&s, A), Some(B), "whoever chooses knows whose vote it is");
    s.expects(A, Reason::Vote).mode(0);
    s.yes_no(B, Reason::Vote, true).expects(A, Reason::Vote).mode(0);
    assert_eq!(s.life(A), 23);
    let s = scene().hand(A, "Gavel; Poll").hand(B, "Gavel").battlefield(B, "Broker");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Gavel").resolve().pass().cast(B, "Gavel").resolve().cast(A, "Poll").pass().pass();
    s.expects(B, Reason::Vote).mode(1).expects(B, Reason::Vote).mode(1);
    // They chose anyway, so they aren't asked twice.
    s.expects(B, Reason::Vote).choose(Choice::Done);
    assert_eq!(s.life(A), 18);
}

// ---- Dice ----

// One result for the power or the toughness, and only of six-sided dice. [CR 701.12g, 706.2]
#[test]
fn exchanging_a_roll() {
    let s = scene().battlefield(A, "Swapper").hand(A, "2 Two Sixes; Twenty; Six").hand(B, "Six");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Two Sixes").dice(6, &[3, 4]).pass().pass();
    s.expects(A, Reason::AfterRoll);
    assert_eq!(s.options().len(), 2 * 2 + 1);
    let of = |s: &Play, die: usize, power: bool| {
        let is = |c: &Choice| matches!(c, Choice::ExchangeRoll { die: d, power: p, .. } if (*d, *p) == (die, power));
        s.options().into_iter().find(is).expect("offered")
    };
    let c = of(&s, 1, false);
    s.choose(c);
    assert_eq!((s.life(A), size(&s, "Swapper")), (20 + 3 + 5, (2, 4)));
    // Now a 1 for the power of 2.
    s.cast(A, "Six").dice(6, &[1]).pass().pass();
    let c = of(&s, 0, true);
    s.choose(c);
    assert_eq!((s.life(A), size(&s, "Swapper")), (28 + 2, (1, 4)));
    s.cast(A, "Twenty").dice(20, &[7]).resolve();
    assert_eq!((s.life(A), s.decision().reason), (37, Reason::Priority));
    s.cast(A, "Two Sixes").dice(6, &[1, 1]).pass().pass();
    s.expects(A, Reason::AfterRoll).choose(Choice::Done);
    assert_eq!((s.life(A), size(&s, "Swapper")), (39, (1, 4)));
    s.pass().cast(B, "Six").dice(6, &[6]).resolve();
    assert_eq!(s.life(B), 26);
}
// They see all of the rolls first. What is ignored has never happened. [CR 706.6]
#[test]
fn somebody_else_ignores_a_roll() {
    let s = scene().battlefield(A, "Reveler").hand(A, "Bamboozle").hand(B, "2 Two Sixes");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Bamboozle", "B").resolve().pass();
    s.cast(B, "Two Sixes").dice(6, &[6, 1, 5]).pass().pass();
    s.expects(A, Reason::IgnoreRoll);
    assert_eq!(s.options().len(), 3);
    s.choose(Choice::IgnoreRoll { die: 0, result: 6 });
    assert_eq!((s.life(B), s.stack().len()), (26, 1));
    s.resolve().priority(B).cast(B, "Two Sixes").dice(6, &[2, 2]).resolve();
    assert_eq!(s.life(B), 26 - 1 + 4);
}

// ---- Mana ----

// Whoever gets the mana, and whether or not something is tapped for it. [CR 106.4, 614.1a]
#[test]
fn white_whatever_is_added() {
    let s = scene().hand(A, "Fair Mana; Ritual; Present").battlefield(A, "Choice; Forest; Wastes");
    let mut s = s.hand(B, "Ritual").start(A, PrecombatMain);
    s.cast(A, "Fair Mana").resolve().cast(A, "Ritual").resolve();
    use ManaType::{Black, Colorless, White};
    let sorted = |s: &Play, p| {
        let mut all = s.mana(p);
        all.sort_unstable();
        all
    };
    let mut wanted = vec![White, White, Colorless];
    wanted.sort_unstable();
    assert_eq!(sorted(&s, A), wanted);
    s.cast_at(A, "Present", "B").resolve();
    assert_eq!(s.mana(B), [White]);
    s.activate("Forest").activate("Wastes").activate("Choice").answer(Answer::Choose(0));
    assert_eq!(sorted(&s, A).iter().filter(|m| **m == White).count(), 4);
    s.pass().cast(B, "Ritual").resolve();
    assert_eq!(s.mana(B).iter().filter(|m| **m == Black).count(), 2);
}
// Only of these types, and what was spent on X is known apart from the rest. A copy was paid for
// with nothing. [CR 107.3a, 601.2h, 707.10]
#[test]
fn what_x_was_paid_with() {
    let s = scene().hand(A, "Drain; Twin").battlefield(A, "2 Swamp; Mountain; 4 Wastes");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Drain").x(3).pay().cast_at(A, "Twin", "Drain").resolve().resolve();
    assert_eq!((s.life(A), s.life(B)), (20, 17));
    s.resolve();
    assert_eq!((s.life(A), s.life(B)), (22, 14));
}
// Life for mana, also while something is being paid for, until the turn is over. No emblem.
// [CR 118.12, 605.3a, 514.2]
#[test]
fn life_for_mana_this_turn() {
    let s = scene().hand(A, "Pact; Five").library(A, "9 Wastes").library(B, "9 Wastes");
    let mut s = s.start(A, PrecombatMain);
    assert!(!s.offers("Five"));
    s.cast(A, "Pact").resolve();
    for _ in 0..5 {
        s.activate("Deal");
    }
    assert_eq!((s.life(A), s.mana(A).len()), (15, 5));
    s.cast(A, "Five").resolve();
    assert!(s.names(A, Zone::Battlefield).contains(&"Five".to_string()));
    assert_eq!(s.names(A, Zone::Command), ["Deal"]);
    s.to_turn(B, PrecombatMain);
    assert!(s.names(A, Zone::Command).is_empty());
}

// ---- Others ----

// As they attack, and only while the condition holds. [CR 508.1f]
#[test]
fn attacking_without_tapping() {
    for tapped in [false, true] {
        let sturdy = if tapped { "Sturdy (tapped)" } else { "Sturdy" };
        let s = scene().battlefield(A, "Giant; Bear").battlefield(A, sturdy).hand(A, "Halt");
        let mut s = s.start(A, PrecombatMain);
        s.cast_at(A, "Halt", "Sturdy").resolve().to(DeclareAttackers).attack(&["Giant", "Bear"]);
        assert_eq!((s.tapped("Giant"), s.tapped("Bear")), (tapped, tapped));
    }
}
// How many counters each of them got is known afterwards. [CR 608.2h]
#[test]
fn how_many_counters_this_way() {
    let mut s = scene().battlefield(A, "Giant; Bear").hand(A, "2 Share").start(A, PrecombatMain);
    s.begin_cast(A, "Share").target(&["Giant"]).answer(Answer::Divide(vec![3])).pay().resolve();
    assert_eq!((s.life(A), size(&s, "Giant")), (23, (7, 7)));
}
// Only the player who gave it the ability, whoever controls the creature. [CR 602.5e]
#[test]
fn only_you_may_activate_it() {
    let s = scene().battlefield(B, "Giant").hand(A, "Shield");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Shield", "Giant").resolve();
    assert!(s.can_activate("Giant"));
    s.pass();
    assert_eq!(s.decision().player, B);
    assert!(!s.can_activate("Giant"));
}
// X can't be more than the colors there are, and the player chooses which. [CR 107.3a, 601.2b]
#[test]
fn one_mana_of_each_color() {
    let s = scene().hand(A, "Golem").battlefield(A, "3 Forest; Mountain; 3 Wastes; Island");
    let mut s = s.start(A, PrecombatMain);
    s.begin_cast(A, "Golem").choose(Choice::OptionalCost(1));
    let Kind::Number { min, max } = s.expects(A, Reason::X).decision().kind else { panic!() };
    assert_eq!((min, max), (0, 3));
    s.x(2);
    // Red and green, blue and green, or blue and red.
    assert_eq!(s.options().iter().filter(|c| matches!(c, Choice::PayWith(_))).count(), 3);
    s.answer(Answer::Choose(0)).pay().resolve();
    assert_eq!(size(&s, "Golem"), (3, 4));
}
// The secret is told to nobody, and is known afterwards, so it can't be chosen again.
// [CR 607.2d, 400.7]
#[test]
fn a_secret_that_is_new_each_time() {
    let mut s = scene().battlefield(A, "Riddler").start(A, PrecombatMain);
    let names = |s: &Play| match &s.decision().kind {
        Kind::Name { names } => names.iter().map(|n| n.to_string()).collect::<Vec<_>>(),
        k => panic!("{k:?}"),
    };
    s.activate("Riddler").pass().pass().expects(A, Reason::ChooseWord);
    assert_eq!(names(&s), ["1", "2"]);
    s.answer(Answer::Choose(1)).expects(B, Reason::ChooseWord).answer(Answer::Choose(0));
    s.activate("Riddler").pass().pass().expects(A, Reason::ChooseWord);
    assert_eq!(names(&s), ["1"]);
    s.answer(Answer::Choose(0)).answer(Answer::Choose(0));
    assert_eq!(s.life(A), 22);
    // Nothing is left to choose.
    s.activate("Riddler").resolve();
    assert_eq!((s.life(A), s.decision().reason), (22, Reason::Priority));
}

// ---- One spell for any mana ----

// Only what its mana cost asks for, and only for one spell of each effect. Other costs are paid as always,
// and it doesn't let a card be cast from anywhere else. [CR 609.4b, 601.2f, 601.2h]
#[test]
fn any_mana_for_one_spell() {
    const STAR: &str = r#"[
      (name: "Star", types: [Artifact], abilities: [Activated(cost: [Mana("{0}")], body: (effects: [
        Rules(rules: [MayPayFor(who: You, cost: [ManaCostOf(of: This, any_type: true)],
          once: true, any_turn: true)])]))]),
      (name: "Deep", mana_cost: "{U}{B}", types: [Artifact], abilities: []),
      (name: "Shallow", mana_cost: "{1}{U}", types: [Artifact], abilities: [
        OptionalCost(name: "more", cost: [Mana("{W}")])]),
      (name: "Heavy", mana_cost: "{U}", types: [Artifact], abilities: [AdditionalCost([Mana("{U}")])]),
      (name: "Either", mana_cost: "{2/U}{W/B}{R/P}", types: [Artifact], abilities: []),
      (name: "Flood", mana_cost: "{X}{U}", types: [Sorcery], abilities: [
        Spell(effects: [GainLife(who: You, amount: X)])]),
    ]"#;
    let start = |hand: &str, lands: &str| {
        let s = scene().define(STAR).hand(A, hand).battlefield(A, &format!("Star; {lands}"));
        s.graveyard(A, "Deep").library(A, "9 Forest").library(B, "9 Forest").start(A, PrecombatMain)
    };
    let mut s = start("2 Deep", "8 Forest");
    assert!(!s.offers("Deep"));
    s.activate("Star").resolve();
    assert!(s.options().iter().filter(|c| matches!(c, Choice::Cast(_))).count() == 2);
    s.cast(A, "Deep").resolve();
    assert!(!s.offers("Deep"));
    s.activate("Star").resolve().activate("Star").resolve().cast(A, "Deep").resolve();
    assert!(!s.offers("Deep"));
    // Two effects are for two spells, until the turn is over.
    let mut s = start("3 Deep", "8 Forest");
    s.activate("Star").resolve().activate("Star").resolve();
    s.begin_cast(A, "Deep").answer(Answer::Choose(0)).pay().resolve();
    assert!(s.offers("Deep"));
    s.cast(A, "Deep").resolve();
    assert!(!s.offers("Deep"));
    let mut s = start("Deep", "8 Forest");
    s.activate("Star").resolve().to_turn(B, Upkeep);
    s.to_turn(A, PrecombatMain);
    assert!(!s.offers("Deep"));
    // An additional cost.
    for (lands, more) in [("3 Forest", false), ("2 Forest; Plains", true)] {
        let mut s = start("Shallow", lands);
        s.activate("Star").resolve().begin_cast(A, "Shallow");
        assert_eq!(s.decision().reason == Reason::OptionalCosts, more);
    }
    for (lands, can) in [("5 Forest", false), ("Forest; Island", true)] {
        let mut s = start("Heavy", lands);
        s.activate("Star").resolve();
        assert_eq!(s.offers("Heavy"), can, "{lands}");
    }
    // Hybrid and Phyrexian symbols.
    let mut s = start("Either", "3 Forest");
    assert!(!s.offers("Either"));
    s.activate("Star").resolve();
    assert!(s.offers("Either"));
    let mut s = start("Flood", "5 Forest");
    s.activate("Star").resolve().cast(A, "Flood").x(4).pay().resolve();
    assert_eq!(s.life(A), 24);
}

// ---- Blockers in piles ----

const PILES: &str = r#"[
  (name: "Fog", mana_cost: "{0}", types: [Instant], abilities: [Spell(effects: [Rules(rules: [BlocksInPiles])])]),
  (name: "Bird", types: [Creature], power: 1, toughness: 1, abilities: [Keyword(Flying)]),
  (name: "Pair", types: [Creature], power: 1, toughness: 1, abilities: [Keyword(Menace)]),
  (name: "Toll", types: [Creature], power: 1, toughness: 1, abilities: [
    BlockCost(whom: [This], cost: [Mana("{1}")])]),
]"#;
/// Up to the question about piles, after an attack with these.
fn piles(seed: u64, attackers: &[&str], theirs: &str) -> Play {
    let s = Scenario::with(|c| c.seed = seed).define(CARDS).define(PILES).hand(A, "Fog");
    let mut s =
        s.battlefield(A, &attackers.join("; ")).battlefield(B, theirs).start(A, PrecombatMain);
    s.attack(attackers).cast(A, "Fog").resolve();
    s.pass().pass().expects(B, Reason::BlockPiles);
    s
}
fn blocked(s: &Play) -> Vec<(ObjId, ObjId)> {
    let of =
        |e: &Event| if let Event::Block { blocks, .. } = e { Some(blocks.clone()) } else { None };
    s.batches().flatten().find_map(of).expect("a declaration")
}
// Chance decides which attacker a pile is for. Who can't block that one doesn't block at all.
// [CR 509.1, 702.9b]
#[test]
fn blockers_in_piles() {
    let mut seen = [0, 0];
    for seed in 0..12 {
        let mut s = piles(seed, &["Giant", "Bird"], "2 Sturdy; Bear (tapped)");
        let (giant, bird) = (s.permanent("Giant"), s.permanent("Bird"));
        let Kind::Block(p) = s.decision().kind.clone() else { panic!() };
        assert_eq!(p.pairs.len(), 3 * 2);
        let all = p.pairs.iter().filter(|(_, a)| *a == bird.into()).map(|x| (x.0, bird)).collect();
        s.answer(Answer::Block(all));
        let now = blocked(&s);
        assert!(now.iter().all(|(_, a)| *a == giant), "{now:?}");
        assert!(now.is_empty() || now.len() == 2, "{now:?}");
        seen[now.len() / 2] += 1;
    }
    assert!(seen[0] > 0 && seen[1] > 0, "{seen:?}");
}
// What stops a creature from blocking alone does so here. [CR 509.1b, 702.111b]
#[test]
fn piles_and_restrictions() {
    for (n, wanted) in [(1, 0), (2, 2)] {
        let mut s = piles(1, &["Pair"], "2 Bear");
        let Kind::Block(p) = s.decision().kind.clone() else { panic!() };
        let pair = s.permanent("Pair");
        s.answer(Answer::Block(p.pairs.iter().take(n).map(|x| (x.0, pair)).collect()));
        assert_eq!(blocked(&s).len(), wanted);
    }
}
// Nobody has to pay so that a creature can block. [CR 509.1c, 509.1d]
#[test]
fn piles_and_costs() {
    for pays in [false, true] {
        let mut s = piles(1, &["Toll"], "Bear; Wastes");
        let (bear, toll) = (s.permanent("Bear"), s.permanent("Toll"));
        s.answer(Answer::Block(vec![(bear, toll)])).expects(B, Reason::Blockers);
        s.answer(Answer::Block(if pays { vec![(bear, toll)] } else { vec![] }));
        if pays {
            s.pay();
        }
        assert_eq!((blocked(&s).len(), s.tapped("Wastes")), (pays as usize, pays));
    }
}

/// Whoever puts something onto the battlefield loses 1 life; `Quiet Fields` protects who didn't.
const PUTTING: &str = r#"[
  (name: "Bear", mana_cost: "{0}", types: [Creature], power: 2, toughness: 2, abilities: []),
  (name: "Field", types: [Land], abilities: []),
  (name: "Tax", types: [Enchantment], abilities: [
    Triggered(when: Moves(what: [Not(Type(Artifact))], to: Battlefield, put_by: Players),
      body: (effects: [LoseLife(who: TriggeringPlayer, amount: N(1))]))]),
  (name: "Quiet Fields", types: [Enchantment], abilities: [
    Cant(what: Attack(what: [Type(Creature)], whom: All([Player, Not(Where(AnyOf([
      Happened(when: Casts(who: Slot("candidate")), during: LastTurnOf(Slot("candidate"))),
      Happened(when: Moves(what: [Not(Token)], to: Battlefield, put_by: Slot("candidate")),
        during: LastTurnOf(Slot("candidate")))])))])))]),
  (name: "Dig Up", mana_cost: "{0}", types: [Instant], abilities: [Spell(targets: [
      (what: [In(Graveyard), Type(Creature)])],
    effects: [Move(what: Target(0), to: Battlefield, under: Owner)])]),
  (name: "Invite", mana_cost: "{0}", types: [Instant], abilities: [Spell(targets: [(what: [Player])],
    effects: [Choose(who: Target(0), from: [In(Hand), Type(Creature), OwnedBy(Target(0))], slot: "one"),
      Move(what: Slot("one"), to: Battlefield, under: You, put_by: Target(0))])]),
  (name: "Call", mana_cost: "{0}", types: [Instant], abilities: [Spell(effects: [
    Create(token: New(types: [Creature], subtypes: ["Bear"], power: N(1), toughness: N(1)))])]),
  (name: "Jailer", mana_cost: "{0}", types: [Creature], power: 1, toughness: 1, abilities: [
    Triggered(when: Moves(what: [This], to: Battlefield), body: (targets: [(what: [Type(Land)])],
      effects: [ExileUntilLeaves(what: Target(0))]))]),
  (name: "Doom", mana_cost: "{0}", types: [Instant], abilities: [Spell(targets: [(what: [Type(Creature)])],
    effects: [Destroy(Target(0))])]),
]"#;
fn putting() -> Scenario {
    Scenario::of(3).define(PUTTING).battlefield(C, "Tax")
}
// Whoever plays the land, casts the spell, or is told to do it, under whosever control it is.
// [CR 110.2a, 305.1, 608.3a, 701.7a]
#[test]
fn who_puts_it_onto_the_battlefield() {
    let lives = |s: &Play| [A, B, C].map(|p| s.life(p));
    let mut s = putting().hand(A, "Field; Bear; Call").start(A, PrecombatMain);
    s.play_land(A, "Field").resolve();
    assert_eq!(lives(&s), [19, 20, 20]);
    s.cast_and_resolve(A, "Bear").resolve();
    assert_eq!(lives(&s), [18, 20, 20]);
    s.cast_and_resolve(A, "Call").resolve();
    assert_eq!(lives(&s), [17, 20, 20]);
    // Its owner controls it then, but hasn't done it.
    let mut s = putting().hand(A, "Dig Up").graveyard(B, "Bear").start(A, PrecombatMain);
    s.cast_at(A, "Dig Up", "Bear").resolve().resolve();
    assert_eq!((lives(&s), s.names(B, Zone::Battlefield)), ([19, 20, 20], vec!["Bear".into()]));
    // Somebody else does it, and it is under the control of whoever cast the spell.
    let mut s = putting().hand(A, "Invite").hand(B, "Bear").start(A, PrecombatMain);
    s.begin_cast(A, "Invite").answer(Answer::Select(vec![B.into()])).pay();
    s.pass().pass().pass().select(&["Bear"]);
    let bear = s.permanent("Bear");
    assert_eq!(s.game.object(bear).unwrap().controller, Some(A));
    s.resolve();
    assert_eq!(lives(&s), [20, 19, 20]);
}
// It is back because a time is over: no effect tells a player to do that. [CR 610.3]
#[test]
fn nobody_puts_back_what_was_exiled_until_then() {
    let s = putting().hand(A, "Jailer; Doom").battlefield(B, "Field");
    let mut s = s.start(A, PrecombatMain);
    s.cast_and_resolve(A, "Jailer");
    // `Tax` triggers as well, under the control of another player.
    s.expects(A, Reason::Targets).select(&["Field"]);
    while !s.stack().is_empty() {
        s.resolve();
    }
    assert_eq!((s.life(A), s.names(B, Zone::Exile)), (19, vec!["Field".to_string()]));
    s.cast_at(A, "Doom", "Jailer").resolve();
    assert_eq!(s.names(B, Zone::Battlefield), ["Field"]);
    assert!(s.stack().is_empty());
    assert_eq!([A, B, C].map(|p| s.life(p)), [19, 20, 20]);
}
// Only what they did in their own last turn counts, and a token doesn't. [CR 508.1c, 508.1d]
#[test]
fn only_who_did_something_is_attacked() {
    for (hand, does, attacked) in [
        ("Bear", "Bear", true),
        ("Field", "Field", true),
        ("Call", "Call", true), // It is cast.
        ("", "", false),
    ] {
        let s = Scenario::of(3).define(PUTTING).battlefield(A, "Quiet Fields; Bear");
        let s = s.library(A, "9 Field").library(B, "9 Field").library(C, "9 Field");
        let mut s = s.hand(B, hand).start(B, PrecombatMain);
        match does {
            "" => &mut s,
            "Field" => s.play_land(B, does),
            _ => s.cast_and_resolve(B, does),
        };
        s.to_turn(A, PrecombatMain);
        let may = s.legal();
        assert_eq!(may.iter().any(|a| a == "Bear"), attacked, "{does}: {may:?}");
        assert!(!may.iter().any(|a| a.contains("Player")), "{may:?}"); // C did nothing.
    }
}
