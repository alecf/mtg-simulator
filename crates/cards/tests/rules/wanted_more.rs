//! What was done "this way", copies and activated abilities that others see, what can't happen, and
//! mana that stays.

use Step::*;
use mtg_cards::scenario::*;

const CARDS: &str = r#"[
  // What was done this way.
  (name: "Sweep", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Destroy(All([Type(Creature)])), ThisWay("gone"),
      GainLife(who: You, amount: Count(Those(Slot("gone"), [Not(Token)]))),
      ForEach(what: Slot("gone"), slot: "each", do: [
        LoseLife(who: Controller(Slot("each")), amount: N(1))])])]),
  (name: "Rock", types: [Creature], power: 1, toughness: 1, abilities: [Keyword(Indestructible)]),
  (name: "Hush All", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Tap(All([Type(Creature)])), ThisWay("it"), GainLife(who: You, amount: Count(Slot("it")))])]),
  // Copies.
  (name: "Magecraft", types: [Enchantment], abilities: [
    Triggered(when: AnyOf([Casts(who: You, what: [OneOf([Type(Instant), Type(Sorcery)])]), Copies(who: You, what: [OneOf([Type(Instant), Type(Sorcery)])])]),
      body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Twin", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [In(Stack), OneOf([Type(Instant), Type(Sorcery)])])], effects: [
      Copy(what: Target(0), count: N(2), new_targets: true, slot: "copies"),
      GainLife(who: You, amount: Times(10, Count(Slot("copies"))))])]),
  (name: "One Life", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [LoseLife(who: Opponents, amount: N(1))])]),
  (name: "Rings", types: [Artifact], abilities: [
    Triggered(when: Activates(who: You), body: (effects: [
      MayPay(cost: [Mana("{1}")], then: [Copy(what: TriggeringOther, new_targets: true)])]))]),
  (name: "Prod", types: [Artifact], abilities: [
    Activated(cost: [Tap], body: (targets: [(what: [Player])], effects: [Damage(to: Target(0), amount: N(1))]))]),
  (name: "Typhoon", mana_cost: "{9}", types: [Enchantment], abilities: [
    Named(word: Cycling, cost: [Mana("{X}{1}")]),
    Triggered(when: Does(act: Cycle, who: You, what: [This]), body: (effects: [
      GainLife(who: You, amount: TriggeringAmount)]))]),
  // Damage that isn't combat damage.
  (name: "Pain Reader", types: [Enchantment], abilities: [
    Triggered(when: Damage(source: [], to: [Player], combat: false),
      body: (effects: [GainLife(who: You, amount: TriggeringAmount)]))]),
  // Libraries.
  (name: "Dig Two", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Reveal(what: TopUntil(what: [Type(Land)], count: N(2))),
      Move(what: TopUntil(what: [Type(Land)], count: N(2)), to: Graveyard)])]),
  (name: "Exile Two", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [ExileUntil(until: [Type(Land)], count: N(2), slot: "it", all: "all"),
      Move(what: Slot("it"), to: Hand)])]),
  // What can't happen.
  (name: "Gallery", types: [Artifact], abilities: [Cant(what: LegendRule([ControlledBy(You)]))]),
  (name: "Hero", types: [Creature], supertypes: [Legendary], power: 1, toughness: 1),
  (name: "Orb", types: [Artifact], abilities: [
    Cant(what: Trigger(when: Moves(what: [Type(Creature)], to: Battlefield)))]),
  (name: "Their Orb", types: [Artifact], abilities: [
    Cant(what: Trigger(when: Moves(to: Battlefield), of: [ControlledBy(Opponents)]))]),
  (name: "Welcome", types: [Creature], power: 1, toughness: 1, mana_cost: "{0}", abilities: [
    Triggered(when: Moves(what: [This], to: Battlefield), body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Slow Them", types: [Enchantment], abilities: [
    Cant(what: UseUnless(of: Spells(cast_by: Opponents), unless: SorceryTime(TriggeringPlayer)))]),
  (name: "Keep It", types: [Enchantment], abilities: [Cant(what: BeSacrificed([Type(Creature), ControlledBy(You)]))]),
  (name: "Edict", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Sacrifice(who: Players, what: [Type(Creature)])])]),
  (name: "Altar", types: [Artifact], abilities: [
    Activated(cost: [Sacrifice(what: [Type(Creature)])], body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Healthy", types: [Enchantment], abilities: [
    Cant(what: PutCountersOf(kind: "-1/-1", on: [Type(Creature), ControlledBy(You)]))]),
  (name: "Wither", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [PutCounters(kind: "-1/-1", on: All([Type(Creature)])), PutCounters(kind: "+1/+1", on: All([Type(Creature)]))])]),
  // Who puts counters.
  (name: "More Of Mine", types: [Enchantment], abilities: [
    Replace(would: PutCounters(on: [], by: You), does: [Amount(Times(2, TriggeringAmount))])]),
  (name: "Grow All", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [PutCounters(kind: "+1/+1", on: All([Type(Creature)]))])]),
  // Because of an opponent.
  (name: "Loxodon", types: [Creature], power: 4, toughness: 4, abilities: [
    Replace(would: Move(what: [This], to: Graveyard, discard: true, caused_by: Opponents), zone: Hand,
      does: [To(zone: Battlefield)])]),
  (name: "Mind Rot", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(targets: [(what: [Player])], effects: [Discard(who: Target(0))])]),
  (name: "Grudge", types: [Enchantment], abilities: [
    Triggered(when: Discards(who: You, caused_by: Opponents), body: (effects: [GainLife(who: You, amount: N(3))]))]),
  // Mana that stays.
  (name: "Omnath", types: [Enchantment], abilities: [KeepsMana(who: You, kinds: [Green])]),
  (name: "Kruphix", types: [Enchantment], abilities: [KeepsMana(who: You, becomes: Colorless)]),
  (name: "Green Rite", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [AddMana([Green, Red])])]),
  // Enters untapped.
  (name: "Tapped Land", types: [Land], abilities: [Replace(would: Enter(), does: [Tapped])]),
  (name: "Spelunking", types: [Enchantment], abilities: [
    Replace(would: Enter(what: [Type(Land), ControlledBy(You)]), does: [Untapped])]),
  // Other costs for spells.
  (name: "Omniscience", types: [Enchantment], abilities: [MayPayFor(who: You, from: [Hand], cost: [])]),
  (name: "Rooftop", types: [Enchantment], abilities: [
    MayPayFor(who: You, what: [Type(Creature)], cost: [Mana("{0}")])]),
  (name: "Free For All", types: [Enchantment], abilities: [MayPayFor(who: Players, cost: [Life(N(1))])]),
  (name: "Free Turn", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Rules(rules: [AsCast(of: Spells(cast_by: You), gain: [Gain([Keyword(Lifelink)])]),
      MayPayFor(who: You, from: [Hand], cost: [])])])]),
  (name: "Big One", mana_cost: "{9}", types: [Creature], power: 9, toughness: 9),
  (name: "Big Bolt", mana_cost: "{9}", types: [Sorcery], abilities: [
    Spell(effects: [Damage(to: Opponents, amount: N(3))])]),
  // About spells and players.
  (name: "Not Cast", types: [Enchantment], abilities: [
    Triggered(when: Moves(what: [Type(Creature), Not(WasCast(Players))], to: Battlefield),
      body: (effects: [GainLife(who: You, amount: N(1))])),
    Triggered(when: Moves(what: [Type(Creature), WasCast(You), WasCastFrom(Hand)], to: Battlefield),
      body: (effects: [GainLife(who: You, amount: N(10))]))]),
  (name: "Raise", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(targets: [(what: [Type(Creature), In(Graveyard)])], effects: [Move(what: Target(0), to: Battlefield)])]),
  (name: "Finish", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Player, LostLife(Ge, N(2))])], effects: [GainLife(who: You, amount: N(1))])]),
  (name: "Drain", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [LoseLife(who: Opponents, amount: N(1))])]),
  (name: "Hoard", mana_cost: "{2}", types: [Sorcery], abilities: [
    Spell(effects: [GainLife(who: You, amount: SpentFrom(of: This, from: [Subtype("Treasure")]))])]),
  (name: "Pay Dirt", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Create(token: Named(Treasure))])]),
  // Once for each player.
  (name: "Zellix", types: [Enchantment], abilities: [
    Triggered(when: Mills(what: [Type(Creature)]), together: true, by_player: true,
      body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Mill Two", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Mill(who: Players, count: N(2))])]),
]"#;
fn scene() -> Scenario {
    Scenario::new().define(CARDS).library(A, "9 Forest").library(B, "9 Forest")
}
fn has(s: &Play, p: PlayerId, name: &str) -> usize {
    s.names(p, Zone::Battlefield).iter().filter(|n| *n == name).count()
}
fn settle(s: &mut Play) {
    while s.decision().reason == Reason::TriggerOrder || !s.stack().is_empty() {
        match s.decision().reason {
            Reason::TriggerOrder => s.answer(Answer::Choose(0)),
            _ => s.pass(),
        };
    }
}

// ---- This way ----

// "Destroy all creatures. You gain 1 life for each nontoken creature destroyed this way": not what
// is indestructible, and as they were. [CR 608.2h, 701.8a, 702.12b]
#[test]
fn what_was_destroyed_this_way() {
    let s = scene().battlefield(A, "Memnite; Rock").battlefield(B, "2 Memnite").hand(A, "Sweep");
    let mut s = s.start(A, PrecombatMain);
    // The order for the two of one player. [CR 608.2f]
    s.cast(A, "Sweep").pass().pass();
    s.expects(B, Reason::GraveyardOrder).select(&["Memnite#1", "Memnite#2"]);
    s.expects(A, Reason::ChooseObjects).select(&["Memnite#1"]);
    assert_eq!((s.life(A), s.life(B)), (20 + 3 - 1, 18));
    assert_eq!(has(&s, A, "Rock"), 1);
    // Nothing at all, whatever was done before.
    let mut s = scene().battlefield(A, "Rock").hand(A, "2 Sweep").start(A, PrecombatMain);
    s.cast_and_resolve(A, "Sweep").cast_and_resolve(A, "Sweep");
    assert_eq!(s.life(A), 20);
}
// Only what wasn't tapped yet becomes tapped. [CR 701.26a]
#[test]
fn what_was_tapped_this_way() {
    let s = scene().battlefield(A, "Memnite; Memnite (tapped)").hand(A, "2 Hush All");
    let mut s = s.start(A, PrecombatMain);
    s.cast_and_resolve(A, "Hush All");
    assert_eq!(s.life(A), 21);
    s.cast_and_resolve(A, "Hush All");
    assert_eq!(s.life(A), 21);
}

// ---- Copies and abilities ----

// "Whenever you cast or copy an instant or sorcery spell": once for each copy. [CR 707.10]
#[test]
fn cast_or_copied() {
    let s = scene().battlefield(A, "Magecraft").hand(A, "One Life; Twin");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "One Life").cast_at(A, "Twin", "One Life");
    settle(&mut s);
    // Two spells and two copies, and ten for each of the copies.
    assert_eq!((s.life(A), s.life(B)), (24 + 20, 17));
}
// "Whenever you activate an ability, if it isn't a mana ability, you may pay {1}. If you do, copy
// that ability." [CR 602.2, 707.10]
#[test]
fn an_ability_is_copied() {
    let s = scene().battlefield(A, "Rings; Prod; Forest");
    let mut s = s.start(A, PrecombatMain);
    s.activate("Prod").target(&["B"]).pay();
    assert_eq!(s.stack().len(), 2);
    s.pass().pass();
    s.answer(Answer::YesNo(true));
    if s.decision().reason == Reason::ManaAbilities {
        s.pay();
    }
    if s.decision().reason != Reason::Priority {
        s.target(&["A"]);
    }
    settle(&mut s);
    assert_eq!((s.life(A), s.life(B)), (19, 19));
}
// X of the cycling ability. [CR 107.3a, 702.29d]
#[test]
fn x_of_cycling() {
    let mut s = scene().battlefield(A, "4 Forest").hand(A, "Typhoon").start(A, PrecombatMain);
    s.activate("Typhoon").x(3).pay();
    settle(&mut s);
    assert_eq!(s.life(A), 23);
}
// "Whenever a source deals noncombat damage to a player." [CR 120.1a, 120.2]
#[test]
fn damage_that_is_not_combat_damage() {
    let s = scene().battlefield(A, "Pain Reader; Memnite; Prod");
    let mut s = s.start(A, PrecombatMain);
    s.activate("Prod").target(&["B"]).pay();
    settle(&mut s);
    assert_eq!((s.life(A), s.life(B)), (21, 19));
    s.attack(&["Memnite"]).to(EndCombat);
    assert_eq!((s.life(A), s.life(B)), (21, 18));
}

// ---- Libraries ----

// "Until you reveal two land cards." [CR 701.20a]
#[test]
fn until_there_are_two() {
    let order = "Memnite; Forest; Hill Giant; Island; Swamp";
    let s = Scenario::new().define(CARDS).library(A, order).hand(A, "Dig Two");
    let mut s = s.start(A, PrecombatMain);
    s.cast_and_resolve(A, "Dig Two");
    assert_eq!(s.names(A, Zone::Library), ["Swamp"]);
    let s = Scenario::new().define(CARDS).library(A, order).hand(A, "Exile Two");
    let mut s = s.start(A, PrecombatMain);
    s.cast_and_resolve(A, "Exile Two");
    let mut hand = s.names(A, Zone::Hand);
    hand.sort();
    assert_eq!((hand, s.names(A, Zone::Exile).len()), (vec!["Forest".into(), "Island".into()], 2));
}

// ---- What can't be ----

// "The legend rule doesn't apply to permanents you control." [CR 704.5j]
#[test]
fn without_the_legend_rule() {
    let s = scene().battlefield(A, "Gallery; 2 Hero").battlefield(B, "Hero");
    let mut s = s.start(A, PrecombatMain);
    s.expects(A, Reason::Priority);
    assert_eq!(has(&s, A, "Hero"), 2);
}
// "Creatures entering don't cause abilities to trigger", or only those of opponents. [CR 603.2f]
#[test]
fn what_does_not_trigger() {
    let life = |a: &str, b: &str| {
        let s = scene().battlefield(A, a).battlefield(B, b).hand(A, "Welcome");
        let mut s = s.start(A, PrecombatMain);
        s.cast_and_resolve(A, "Welcome");
        settle(&mut s);
        s.life(A)
    };
    assert_eq!(life("Memnite", "Memnite"), 21);
    assert_eq!(life("Orb", "Memnite"), 20);
    assert_eq!(life("Their Orb", "Memnite"), 21);
    assert_eq!(life("Memnite", "Their Orb"), 20);
}
// "Each opponent can cast spells only any time they could cast a sorcery." [CR 307.5, 601.3]
#[test]
fn only_at_sorcery_speed() {
    let s = scene().battlefield(A, "Slow Them").hand(A, "2 Drain").hand(B, "2 Drain");
    let mut s = s.start(A, PrecombatMain);
    assert!(s.offers("Drain"));
    s.cast(A, "Drain").pass();
    assert!(!s.offers("Drain"));
    s.pass().to_turn(B, PrecombatMain);
    assert!(s.offers("Drain"));
    s.pass();
    assert!(s.offers("Drain")); // A isn't their own opponent.
}
// Neither by an effect nor to pay a cost. [CR 101.2, 118.3, 701.21a]
#[test]
fn what_cannot_be_sacrificed() {
    let s = scene().battlefield(A, "Keep It; Memnite; Altar").battlefield(B, "Memnite; Altar");
    let mut s = s.hand(A, "Edict").start(A, PrecombatMain);
    assert!(!s.can_activate("Altar"));
    s.cast_and_resolve(A, "Edict");
    assert_eq!((has(&s, A, "Memnite"), has(&s, B, "Memnite")), (1, 0));
}
// One kind of counter only. [CR 122.1, 614.17d]
#[test]
fn one_kind_of_counter_cannot_be_put() {
    let s = scene().battlefield(A, "Healthy; Hill Giant").battlefield(B, "Craw Wurm");
    let mut s = s.hand(A, "Wither").start(A, PrecombatMain);
    s.cast_and_resolve(A, "Wither");
    let stats = |n: &str| s.game.chars(s.permanent(n)).power;
    assert_eq!((stats("Hill Giant"), stats("Craw Wurm")), (Some(4), Some(6)));
}
// "If you would put counters on a permanent", whoever controls it. [CR 614.16]
#[test]
fn by_who_puts_the_counters() {
    let power = |caster: PlayerId| {
        let s = scene().battlefield(A, "More Of Mine; Hill Giant").hand(caster, "Grow All");
        let mut s = s.start(caster, PrecombatMain);
        s.cast_and_resolve(caster, "Grow All");
        s.game.chars(s.permanent("Hill Giant")).power
    };
    assert_eq!((power(A), power(B)), (Some(5), Some(4)));
}

// ---- Because of an opponent ----

// "If a spell or ability an opponent controls causes you to discard this card", and "whenever" it
// does. [CR 109.5, 701.9a, 614.12]
#[test]
fn discarded_because_of_an_opponent() {
    for (caster, there, life) in [(A, 0, 20), (B, 1, 23)] {
        let s = scene().battlefield(A, "Grudge").hand(A, "Loxodon").hand(caster, "Mind Rot");
        let mut s = s.start(caster, PrecombatMain);
        s.cast_at(caster, "Mind Rot", "A").resolve();
        settle(&mut s);
        assert_eq!((has(&s, A, "Loxodon"), s.life(A)), (there, life));
    }
    // Nor at the end of the turn. [CR 514.1]
    let s = scene().battlefield(A, "Grudge").hand(A, "8 Loxodon");
    let mut s = s.start(A, End);
    s.pass().pass().expects(A, Reason::HandSize).select(&["Loxodon#1"]);
    assert_eq!((has(&s, A, "Loxodon"), s.life(A)), (0, 20));
}

// ---- Mana that stays ----

// "You don't lose unspent green mana as steps and phases end", and what becomes colorless instead.
// [CR 106.4, 500.5]
#[test]
fn mana_that_is_kept() {
    let pool = |with: &str| {
        let s = scene().battlefield(A, with).hand(A, "Green Rite");
        let mut s = s.start(A, PrecombatMain);
        s.cast_and_resolve(A, "Green Rite").to(End);
        s.mana(A)
    };
    assert_eq!(pool("Memnite"), []);
    assert_eq!(pool("Omnath"), [ManaType::Green]);
    assert_eq!(pool("Kruphix"), [ManaType::Colorless; 2]);
}

// "Lands you control enter untapped": whichever is applied first. [CR 614.1d, 616.1]
#[test]
fn lands_enter_untapped() {
    let s = scene().battlefield(A, "Spelunking").hand(A, "Tapped Land");
    let mut s = s.start(A, PrecombatMain);
    s.play_land(A, "Tapped Land");
    if s.decision().reason == Reason::Replacement {
        s.replace(A, "Tapped Land");
    }
    assert!(!s.tapped("Tapped Land"));
    let mut s = scene().hand(A, "Tapped Land").start(A, PrecombatMain);
    s.play_land(A, "Tapped Land");
    assert!(s.tapped("Tapped Land"));
}

// ---- Other costs ----

// "You may cast spells from your hand without paying their mana costs", "you may pay {0} rather
// than pay the mana cost for creature spells you cast", and any player. [CR 118.9, 601.2f]
#[test]
fn another_cost_for_spells() {
    let s = scene().battlefield(A, "Omniscience").hand(A, "Big One; Big Bolt");
    let mut s = s.start(A, PrecombatMain);
    s.cast_and_resolve(A, "Big One").cast_and_resolve(A, "Big Bolt");
    assert_eq!((has(&s, A, "Big One"), s.life(B)), (1, 17));
    let s = scene().battlefield(A, "Rooftop").hand(A, "Big One; Big Bolt");
    let s = s.start(A, PrecombatMain);
    assert!(s.offers("Big One") && !s.offers("Big Bolt"));
    let s = scene().battlefield(B, "Free For All").hand(A, "Big Bolt");
    let mut s = s.start(A, PrecombatMain);
    s.cast_and_resolve(A, "Big Bolt");
    assert_eq!((s.life(A), s.life(B)), (19, 17));
    // Not for others.
    let s = scene().battlefield(B, "Rooftop").hand(A, "Big One");
    assert!(!s.start(A, PrecombatMain).offers("Big One"));
}
// From an effect that lasts for the turn. [CR 611.2a]
#[test]
fn another_cost_this_turn() {
    let s = scene().hand(A, "Free Turn; Big Bolt; Big One");
    let mut s = s.start(A, PrecombatMain);
    assert!(!s.offers("Big Bolt"));
    s.cast_and_resolve(A, "Free Turn").cast_and_resolve(A, "Big Bolt");
    // It had lifelink since it was cast.
    assert_eq!((s.life(A), s.life(B)), (23, 17));
    s.to_turn(B, PrecombatMain).to_turn(A, PrecombatMain);
    assert!(!s.offers("Big One"));
}

// ---- Spells and players ----

// "If it wasn't cast", "if you cast it from your hand", about another permanent. [CR 603.4, 601.2i]
#[test]
fn whether_it_was_cast() {
    let s = scene().battlefield(A, "Not Cast").graveyard(A, "Memnite").hand(A, "Raise; Memnite");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Raise", "Memnite").resolve();
    settle(&mut s);
    assert_eq!(s.life(A), 21);
    s.cast_and_resolve(A, "Memnite");
    settle(&mut s);
    assert_eq!(s.life(A), 31);
}
// "An opponent who lost 2 or more life this turn." [CR 119.3]
#[test]
fn who_lost_life() {
    let s = scene().hand(A, "2 Drain; Finish");
    let mut s = s.start(A, PrecombatMain);
    s.cast_and_resolve(A, "Drain");
    assert!(!s.offers("Finish"));
    s.cast_and_resolve(A, "Drain");
    s.cast_at(A, "Finish", "B").resolve();
    assert_eq!(s.life(A), 21);
}
// "For each mana from a Treasure spent to cast it", also after the Treasure is gone. [CR 106.3]
#[test]
fn mana_from_a_treasure() {
    let s = scene().battlefield(A, "Forest").hand(A, "Pay Dirt; Hoard");
    let mut s = s.start(A, PrecombatMain);
    s.cast_and_resolve(A, "Pay Dirt").cast_and_resolve(A, "Hoard");
    assert_eq!(s.life(A), 21);
}
// "Whenever a player mills one or more creature cards": once for each player. [CR 603.2c]
#[test]
fn together_for_each_player() {
    let s = Scenario::new().define(CARDS).library(A, "3 Memnite").library(B, "3 Memnite");
    let mut s = s.battlefield(A, "Zellix").hand(A, "Mill Two").start(A, PrecombatMain);
    s.cast_and_resolve(A, "Mill Two");
    settle(&mut s);
    assert_eq!(s.life(A), 22);
}
