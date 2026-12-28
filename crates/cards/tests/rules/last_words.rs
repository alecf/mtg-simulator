//! What single cards ask of the engine and nothing else does, apart from combat.

use Step::*;
use mtg_cards::scenario::*;

const CARDS: &str = r#"[
  (name: "Echo", types: [Creature], power: 1, toughness: 1, abilities: [Triggered(
    when: CountersPut(what: [Type(Creature), Subtype("Fox")], by: You),
    body: (effects: [GainLife(who: You, amount: N(1)), TheseCounters(on: This)]))]),
  (name: "Sampler", types: [Creature], power: 1, toughness: 1, abilities: [Triggered(
    when: CountersPut(what: [Type(Creature), Subtype("Fox")]),
    body: (effects: [TheseCounters(on: This, who: TriggeringOther, one_each: true)]))]),
  (name: "Baby", mana_cost: "{0}", types: [Creature], subtypes: ["Fox"], power: 1, toughness: 1,
    abilities: [Replace(would: Enter(), does: [Counters(kind: "+1/+1", count: N(2)), Counters(kind: "charge")])]),
  (name: "Grow", mana_cost: "{0}", types: [Instant], abilities: [Spell(targets: [(what: [Type(Creature)])],
    effects: [PutCounters(kind: "+1/+1", on: Target(0), count: N(2))])]),
  (name: "Refuge", mana_cost: "{0}", types: [Instant], abilities: [Spell(targets: [(what: [Player])], effects: [
    Note(what: Target(0), slot: "foe"),
    Lasting(what: All([Type(Creature), ControlledBy(You)]),
      does: [Gain([Named(word: Protection, what: [BelongsTo(Slot("foe"))])])]),
    Rules(rules: [PlayersHave(who: You, have: [Named(word: Protection, what: [BelongsTo(Slot("foe"))])])])])]),
  (name: "Sting", mana_cost: "{0}", types: [Instant], abilities: [Spell(targets: [(what: [AnyTarget])],
    effects: [Damage(to: Target(0), amount: N(1))])]),
  (name: "Pretender", mana_cost: "{0}", types: [Creature], power: 0, toughness: 3, abilities: [
    Morph(cost: [Mana("{0}")]),
    Replace(would: TurnFaceUp(), does: [First([
      Choose(from: [Type(Creature), Other], min: N(0), slot: "it"),
      Change([CopyOf(of: Slot("it"), until: While(Not(Is(This, [FaceDown]))))])])])]),
  (name: "Bloomer", types: [Creature], power: 2, toughness: 5, abilities: [
    Triggered(when: TurnedFaceUp(what: [This]), body: (effects: [GainLife(who: You, amount: N(4))]))]),
  (name: "Lie Low", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [TurnFaceDown(Target(0))])]),
  (name: "Poll", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [Vote(Words(["yes", "no"]))])]),
  (name: "Census", types: [Enchantment], abilities: [Triggered(when: Voted, body: (effects: [
    LoseLife(who: All([Opponent, VotedUnlike(You)]), amount: N(2)),
    GainLife(who: All([Opponent, VotedLike(You)]), amount: N(5))]))]),
  (name: "Tale", types: [Enchantment], subtypes: ["Saga"], abilities: [
    Named(word: Chapter, n: N(1), ability: Spell(effects: [GainLife(who: You, amount: N(1))])),
    Named(word: Chapter, n: N(2), ability: Spell(effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Reader", types: [Enchantment], abilities: [
    Triggered(when: FinalChapterTriggers(of: [Subtype("Saga"), ControlledBy(You)]),
      body: (effects: [LoseLife(who: Opponents, amount: N(1))])),
    Triggered(when: Resolves(what: [FinalChapter, SourceIs([Subtype("Saga"), ControlledBy(You)])]),
      body: (effects: [LoseLife(who: Opponents, amount: N(10))]))]),
  (name: "Lore", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(targets: [(what: [])],
    effects: [PutCounters(kind: "lore", on: Target(0))])]),
  (name: "Nope", mana_cost: "{0}", types: [Instant], abilities: [Spell(targets: [(what: [In(Stack), Not(Spell)])],
    effects: [Counter(Target(0))])]),
  (name: "Crown", mana_cost: "{0}", types: [Instant], abilities: [Spell(targets: [(what: [Player])],
    effects: [Take(who: Target(0), title: Monarch)])]),
  (name: "Avenger", types: [Enchantment], abilities: [Triggered(when: Takes(who: Opponents, title: Monarch),
    only_if: Held(You, Monarch), body: (effects: [LoseLife(who: TriggeringPlayer, amount: N(2))]))]),
  (name: "Walker", types: [Planeswalker], subtypes: ["Jace"], loyalty: 3, abilities: [
    Activated(cost: [Loyalty(N(-3))], body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Second", types: [Planeswalker], subtypes: ["Jace"], loyalty: 3, abilities: []),
  (name: "Third", types: [Planeswalker], subtypes: ["Teferi"], loyalty: 3, abilities: []),
  (name: "Shelter", types: [Enchantment], abilities: [KeepsLoyalty(what: [Type(Planeswalker), ControlledBy(You)],
    only_if: Exists([Type(Creature), ControlledBy(You)]))]),
  (name: "Bolt", mana_cost: "{0}", types: [Instant], abilities: [Spell(targets: [(what: [AnyTarget])],
    effects: [Damage(to: Target(0), amount: N(3))])]),
  (name: "Census of Walkers", mana_cost: "{0}", types: [Instant], abilities: [Spell(effects: [Times(
    times: PlaneswalkerTypesAmong(All([Type(Planeswalker), ControlledBy(You)])),
    do: [GainLife(who: You, amount: N(1)), LoseLife(who: Opponents, amount: N(1))])])]),
  (name: "Kinds", mana_cost: "{0}", types: [Instant], abilities: [Spell(effects: [GainLife(who: You,
    amount: CounterKinds(All([ControlledBy(You)])))])]),
  (name: "Second Thoughts", mana_cost: "{0}", types: [Instant], abilities: [Spell(
    targets: [(what: [In(Stack), Spell, NthSpell(2)])], effects: [Counter(Target(0))])]),
  (name: "Goad", mana_cost: "{0}", types: [Instant], abilities: [Spell(targets: [(what: [Type(Creature)])],
    effects: [Lasting(what: Target(0), does: [Goaded, Boost(power: N(1), toughness: N(1))], until: NextTurn(You))])]),
  (name: "Calm", mana_cost: "{0}", types: [Instant], abilities: [Spell(targets: [(what: [Type(Creature)])],
    effects: [NoLongerGoaded(Target(0))])]),
  (name: "Lizard", types: [Creature], power: 1, toughness: 1, abilities: [
    Activated(cost: [Mana("{0}")], body: (effects: [Regenerate(This)])),
    Triggered(when: Regenerates(what: [This]), body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Grudge", types: [Creature], power: 2, toughness: 2, abilities: [
    Triggered(when: Step(step: End, whose: You), body: (effects: [
      LoseLife(who: All([Opponent, HurtBy(This)]), amount: N(1)),
      LoseLife(who: All([Opponent, HurtByNamed("Grudge")]), amount: N(4)),
      If(cond: Is(This, [HasDealtCombatDamage]), then: [GainLife(who: You, amount: N(1))])])),
    Activated(cost: [Mana("{0}")], body: (targets: [(what: [Player])],
      effects: [Damage(to: Target(0), amount: N(1))]))]),
  (name: "One Time", types: [Artifact], abilities: [Triggered(when: Step(step: Upkeep, whose: You),
    once: true, body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Unlife", types: [Enchantment], abilities: [DamageAsThough(has: Infect, to: [Among(You)],
    only_if: Compare(Life(You), Le, N(5)))]),
  (name: "Spell-Wary", mana_cost: "{0}", types: [Instant], abilities: [Spell(targets: [(what: [Type(Creature)])],
    effects: [Lasting(what: Target(0), does: [Boost(power: N(3), toughness: N(3))],
      until: Event(Casts(who: Players, what: [Type(Creature)])))])]),
  (name: "Glasses", types: [Artifact], abilities: [AnyMana(spent: [White], like: [Red])]),
  (name: "Dawn", types: [Enchantment], abilities: [AnyMana(colors_only: true, spent: [White], others_colorless: true)]),
  (name: "Red Thing", mana_cost: "{R}", types: [Creature], power: 1, toughness: 1, abilities: []),
  (name: "Blue Thing", mana_cost: "{U}", types: [Creature], power: 1, toughness: 1, abilities: []),
  (name: "White Thing", mana_cost: "{W}", types: [Creature], power: 1, toughness: 1, abilities: []),
  (name: "Pure Thing", mana_cost: "{C}", types: [Creature], power: 1, toughness: 1, abilities: []),
  (name: "Plain Thing", mana_cost: "{1}", types: [Creature], power: 1, toughness: 1, abilities: []),
  (name: "Grown", mana_cost: "{G}", types: [Creature], power: 5, toughness: 6,
    abilities: [OnlyManaFrom([Type(Creature)])]),
  (name: "Elf", types: [Creature], power: 1, toughness: 1, abilities: [
    Activated(cost: [Tap], body: (effects: [AddMana([Green])]))]),
  (name: "Turncoat", types: [Creature], power: 1, toughness: 1, abilities: [Triggered(
    when: Moves(what: [This], to: Graveyard, from: Battlefield), body: (effects: [
    Move(what: Now(Triggering), to: Battlefield, flipped: true)]))],
    other: Flip(name: "Turned", types: [Creature], power: 4, toughness: 4, abilities: [])),
  (name: "Wild Shot", mana_cost: "{0}", types: [Instant], abilities: [Spell(targets: [(what: [Opponent], random: true)],
    effects: [Damage(to: Target(0), amount: N(1))])]),
  (name: "Whim", mana_cost: "{0}", types: [Instant], abilities: [Spell(targets: [(what: [In(Stack), Spell])],
    effects: [ChangeTargets(what: Target(0), how: Random, to: Each([All([Player, Not(Among(You))])]))])]),
  (name: "Whirl", types: [Enchantment], abilities: [Triggered(when: TargetsChosen(),
    only_if: Is(Triggering, [In(Stack), TargetCount(Eq, 1)]), body: (effects: [GainLife(who: You, amount: N(1)),
      ChangeTargets(what: Triggering, how: Random)]))]),
  (name: "Zap", types: [Artifact], abilities: [Activated(cost: [Tap], body: (targets: [(what: [Opponent])],
    effects: [Damage(to: Target(0), amount: N(1))]))]),
  (name: "Twin", mana_cost: "{0}", types: [Instant], abilities: [Spell(targets: [(what: [In(Stack), Spell])],
    effects: [Copy(what: Target(0))])]),
  (name: "Lynching", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
    Vote(Secret(Each(what: [Player, Not(Among(Slot("voter")))], slot: "v"))),
    Damage(to: Slot("v"), amount: AmountFor("v", Slot("them")))])]),
  (name: "Dilemma", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
    Vote(Secret(Each(what: [Type(Creature)], slot: "v", up_to: true))),
    Remember(slot: "most", value: Most(of: Slot("v"), each: AmountFor("v", Slot("it")))),
    Destroy(Those(Slot("v"), [Where(Compare(AmountFor("v", Slot("candidate")), Eq, Stored("most")))]))])]),
  (name: "Say Twice", types: [Enchantment], abilities: [MoreVotes()]),
  (name: "Tithe", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
    Vote(Words(["gold", "blood"])), ForEach(what: Slot("gold"), slot: "p", do: [LoseLife(who: Slot("p"), amount: N(1))])])]),
  (name: "Share Out", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
    Choose(from: [Type(Creature), ControlledBy(You)], min: N(0), max: N(3), slot: "c"),
    Divide(total: N(3), among: Slot("c"), slot: "c"),
    PutCounters(kind: "+1/+1", on: Slot("c"), count: AmountFor("c", Slot("them")))])]),
  (name: "Threat", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(targets: [(what: [Player])], effects: [
    Note(what: Target(0), slot: "it"),
    Delayed(unless: (Slot("it"), [Mana("{1}")]), ability: (when: Step(step: Draw, whose: Slot("it")),
      body: (effects: [LoseLife(who: Slot("it"), amount: N(2))])))])]),
  (name: "Lure", types: [Enchantment], abilities: [
    MayPayFor(who: Players, what: [Type(Creature), ManaValue(Le, N(3))], cost: [], name: Some("Lure")),
    AsThoughFlash(of: Spells(cast_by: Players, what: [Type(Creature)], paid: Some("Lure")))]),
  (name: "Curse", types: [Enchantment], subtypes: ["Aura"], abilities: [
    Cant(what: Attack(what: [Among(Host(This))]), only_if: Not(Ignores(Controller(Host(This)))),
      unless_paid: Some([Mana("{1}")]), paid_by: Some(Controller(Host(This)))),
    Cant(what: Use(Abilities(of: [Among(Host(This))])), only_if: Not(Ignores(Controller(Host(This)))))]),
  (name: "Teacher", types: [Creature], subtypes: ["Horror"], power: 1, toughness: 1, abilities: [
    Activated(cost: [Tap], body: (targets: [(what: [Type(Artifact)])], effects: [
      Lasting(what: All([Subtype("Horror")]), does: [GainActivated(Target(0)),
        Gain([AnyMana(of: Some(OwnGiven), colors_only: true, spent: [Blue])])])])),
    Activated(cost: [Mana("{G}")], body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Pupil", types: [Creature], subtypes: ["Horror"], power: 1, toughness: 1, abilities: [
    Activated(cost: [Mana("{G}")], body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Lesson", types: [Artifact], abilities: [
    Activated(cost: [Mana("{R}")], body: (effects: [GainLife(who: You, amount: N(10))]))]),
]"#;

fn table(mine: &str, theirs: &str) -> Scenario {
    let s = Scenario::new().define(CARDS).battlefield(A, mine).battlefield(B, theirs);
    s.library(A, "9 Plains").library(B, "9 Plains")
}
fn counters(s: &Play, on: &str, kind: &str) -> u32 {
    let of = &s.game.object(s.permanent(on)).unwrap().counters;
    of.get(&CounterKind::new(kind)).copied().unwrap_or(0)
}
fn power(s: &Play, name: &str) -> i32 {
    s.game.chars(s.permanent(name)).power.unwrap()
}

// "Put the same number and kind of counters on it." Entering with counters is putting them, and
// two kinds at once are one time. [CR 122.6, 603.2c]
#[test]
fn the_same_counters() {
    let mut s = table("Echo; Sampler", "").hand(A, "Baby; Grow").start(A, PrecombatMain);
    s.cast(A, "Baby").resolve();
    while s.decision().reason == Reason::TriggerOrder {
        s.answer(Answer::Choose(0));
    }
    s.resolve().resolve();
    assert_eq!((counters(&s, "Echo", "+1/+1"), counters(&s, "Echo", "charge")), (2, 1));
    assert_eq!((counters(&s, "Sampler", "+1/+1"), counters(&s, "Sampler", "charge")), (1, 1));
    assert_eq!(s.life(A), 21);
}
// Who puts them is who controls the effect. [CR 122.6a]
#[test]
fn counters_that_others_put() {
    let mut s = table("Echo; Sampler; Baby", "").hand(B, "Grow").start(A, PrecombatMain);
    s.cast_at(B, "Grow", "Baby").resolve().resolve();
    assert_eq!((counters(&s, "Echo", "+1/+1"), counters(&s, "Sampler", "+1/+1")), (0, 1));
}

// Whenever players finish voting: once, however many voted. [CR 701.38d]
#[test]
fn who_voted_like_you() {
    let s = Scenario::of(3).define(CARDS).battlefield(A, "Census").hand(A, "Poll");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Poll").pass().pass().pass();
    for (p, vote) in [(A, 0), (B, 0), (C, 1)] {
        s.expects(p, Reason::Vote).answer(Answer::Choose(vote));
    }
    s.pass().pass().pass();
    assert_eq!([A, B, C].map(|p| s.life(p)), [20, 25, 18]);
}

// The final chapter ability triggers, and later it resolves. [CR 715.2d, 608.2p]
#[test]
fn the_last_chapter() {
    // The first counter comes with the main phase. [CR 714.3c]
    let start = || {
        let s = table("Tale; Reader", "Tale").hand(A, "2 Lore");
        let mut s = s.start(A, PrecombatMain);
        s.resolve();
        s
    };
    let mut s = start();
    assert_eq!((s.life(A), s.life(B)), (21, 20), "the first one isn't the last");
    s.cast_at(A, "Lore", "A's Tale").resolve();
    while s.decision().reason == Reason::TriggerOrder {
        s.answer(Answer::Choose(0));
    }
    s.resolve().resolve().resolve();
    assert_eq!((s.life(A), s.life(B)), (22, 9));
    // Another player's isn't yours.
    let mut s = start();
    s.cast_at(A, "Lore", "B's Tale").resolve().resolve();
    s.cast_at(A, "Lore", "B's Tale").resolve().resolve();
    assert_eq!((s.life(B), s.stack().len()), (22, 0));
}
// One that is countered hasn't resolved. [CR 608.2p, 701.6a]
#[test]
fn the_last_chapter_countered() {
    let mut s = table("Tale; Reader", "").hand(A, "Lore").hand(B, "Nope").start(A, PrecombatMain);
    s.resolve().cast_at(A, "Lore", "Tale").resolve();
    // The chapter ability is below the one that triggered on it.
    s.resolve().begin_cast(B, "Nope");
    let one = s.candidates();
    s.select(&[one[0].as_str()]).pay().resolve();
    assert_eq!((s.life(A), s.life(B), s.stack().len()), (21, 19, 0));
}

// "If you were the monarch as the turn began." [CR 726.1, 603.4]
#[test]
fn monarch_as_the_turn_began() {
    let mut s = table("Avenger", "").hand(A, "Crown").hand(B, "2 Crown").start(A, PrecombatMain);
    s.cast_at(A, "Crown", "A").resolve().cast_at(B, "Crown", "B").resolve();
    assert_eq!((s.life(B), s.stack().len()), (20, 0), "not as it began");
    let mut s = table("Avenger", "").hand(A, "Crown").hand(B, "2 Crown").start(A, PrecombatMain);
    s.cast_at(A, "Crown", "A").resolve().to_turn(B, PrecombatMain);
    s.cast_at(B, "Crown", "B").resolve().resolve();
    assert_eq!(s.life(B), 18);
}

// All but one of the loyalty counters are removed, if it is by damage. [CR 120.3c, 614.1a]
#[test]
fn the_last_loyalty_counter() {
    let start = |mine: &str| {
        let s = table(mine, "").hand(B, "2 Bolt").start(A, PrecombatMain);
        s
    };
    let mut s = start("Walker; Shelter; Memnite");
    s.cast_at(B, "Bolt", "Walker").resolve();
    assert_eq!(counters(&s, "Walker", "loyalty"), 1);
    s.cast_at(B, "Bolt", "Walker").resolve();
    assert_eq!(counters(&s, "Walker", "loyalty"), 1);
    let mut s = start("Walker; Shelter");
    s.cast_at(B, "Bolt", "Walker").resolve();
    assert_eq!(s.names(A, Zone::Graveyard), ["Walker"]);
    // As a cost, all of them can go.
    let mut s = start("Walker; Shelter; Memnite");
    s.activate("Walker").resolve();
    assert_eq!((s.life(A), s.names(A, Zone::Graveyard)), (21, vec!["Walker".to_string()]));
}

// As many times as there are types, one after the other. [CR 205.3j, 608.2c]
#[test]
fn as_many_times_as_types() {
    let s = table("Walker; Second; Third", "").hand(A, "Census of Walkers");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Census of Walkers").resolve();
    assert_eq!((s.life(A), s.life(B)), (22, 18));
}

// Kinds, not counters. [CR 122.1]
#[test]
fn kinds_of_counters() {
    let s = table("Walker; Second; Baby; Memnite", "Baby").hand(A, "2 Kinds; Grow");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Kinds").resolve();
    assert_eq!(s.life(A), 21, "loyalty");
    s.cast_at(A, "Grow", "Memnite").resolve().cast(A, "Kinds").resolve();
    assert_eq!(s.life(A), 23);
}

// The second spell of the turn, whoever cast the first. [CR 601.2i]
#[test]
fn the_second_spell() {
    let s = table("Memnite", "").hand(A, "2 Kinds").hand(B, "Grow; 2 Second Thoughts");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(B, "Grow", "Memnite").cast(A, "Kinds");
    s.begin_cast(B, "Second Thoughts");
    assert_eq!(s.candidates(), ["Kinds"]);
    s.select(&["Kinds"]).pay().resolve();
    assert_eq!(s.stack(), ["Grow"]);
    s.resolve().cast(A, "Kinds");
    s.priority(B);
    assert!(!s.offers("Second Thoughts"), "that is the fourth");
}

// Only the goading ends. [CR 701.15a]
#[test]
fn not_goaded_any_more() {
    let s = table("", "Hill Giant").hand(A, "Goad").hand(B, "Calm");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Goad", "Hill Giant").resolve();
    let goaded = |s: &Play| s.game.chars(s.permanent("Hill Giant")).goaded_by.contains(A);
    assert!(goaded(&s));
    s.cast_at(B, "Calm", "Hill Giant").resolve();
    assert_eq!((goaded(&s), power(&s, "Hill Giant")), (false, 4));
}

// It regenerates when it would have been destroyed, not when the shield is made. [CR 701.19a]
#[test]
fn when_it_regenerates() {
    let mut s = table("Lizard", "").hand(B, "Bolt").start(A, PrecombatMain);
    s.activate("Lizard").resolve();
    assert_eq!((s.life(A), s.stack().len()), (20, 0));
    s.cast_at(B, "Bolt", "Lizard").resolve().resolve();
    assert_eq!((s.life(A), s.tapped("Lizard")), (21, true));
}

// Whom it has hurt, and how. [CR 120.1, 400.7, 510.2]
#[test]
fn whom_it_has_hurt() {
    let mut s = table("Grudge", "").start(A, PrecombatMain);
    s.activate("Grudge").select(&["B"]).pay().resolve().to(End).resolve();
    assert_eq!((s.life(A), s.life(B)), (20, 18), "that was no combat damage");
    let mut s = table("Grudge", "").start(A, BeginCombat);
    s.attack(&["Grudge"]).to(End).resolve();
    assert_eq!((s.life(A), s.life(B)), (21, 20 - 2 - 5));
}

// "This ability triggers only once." [CR 603.2]
#[test]
fn once_and_no_more() {
    let mut s = table("One Time", "").start(B, PrecombatMain);
    s.to_turn(A, Upkeep).resolve().to_turn(B, Upkeep).to_turn(A, PrecombatMain);
    assert_eq!(s.life(A), 21);
}

// Damage to you as though its source had infect, as long as that is so. [CR 120.3b, 609.4]
#[test]
fn as_though_with_infect() {
    let start = |life| table("Unlife", "").life(A, life).hand(B, "2 Bolt").start(A, PrecombatMain);
    let mut s = start(6);
    s.cast_at(B, "Bolt", "A").resolve();
    assert_eq!((s.life(A), poison(&s, A)), (3, 0));
    s.cast_at(B, "Bolt", "A").resolve();
    assert_eq!((s.life(A), poison(&s, A)), (3, 3));
    let mut s = start(3);
    s.cast_at(B, "Bolt", "B").resolve();
    assert_eq!((s.life(B), poison(&s, B)), (17, 0), "only to that player");
}
fn poison(s: &Play, p: PlayerId) -> u32 {
    s.game.player(p).counters.get(&CounterKind::new("poison")).copied().unwrap_or(0)
}

// "Until a player casts a creature spell": as it is cast. [CR 611.2a, 601.2i]
#[test]
fn until_something_happens() {
    let s = table("Hill Giant", "").hand(A, "Spell-Wary; Kinds; Baby");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Spell-Wary", "Hill Giant").resolve().cast(A, "Kinds").resolve();
    assert_eq!(power(&s, "Hill Giant"), 6);
    s.to_turn(B, PrecombatMain).to_turn(A, PrecombatMain);
    assert_eq!(power(&s, "Hill Giant"), 6);
    s.cast(A, "Baby");
    assert_eq!((power(&s, "Hill Giant"), s.stack().len()), (3, 1));
}

fn affords(mine: &str, card: &str) -> bool {
    table(mine, "").hand(A, card).start(A, PrecombatMain).offers(card)
}

// White mana as though it were red. [CR 609.4b]
#[test]
fn one_type_as_another() {
    assert!(affords("Glasses; Plains", "Red Thing"));
    assert!(affords("Glasses; Mountain", "Red Thing"));
    assert!(affords("Glasses; Plains", "White Thing"));
    assert!(!affords("Glasses; Mountain", "White Thing"), "not the other way");
    assert!(!affords("Glasses; Plains", "Blue Thing"));
    assert!(!affords("Glasses; Plains", "Pure Thing"));
}
// "You may spend white mana as though it were mana of any color. You may spend other mana only as
// though it were colorless mana." [CR 609.4b, 101.2]
#[test]
fn other_mana_only_as_colorless() {
    for card in ["Red Thing", "Blue Thing", "White Thing", "Plain Thing"] {
        assert!(affords("Dawn; Plains", card), "{card}");
    }
    assert!(!affords("Dawn; Plains", "Pure Thing"), "that isn't a color");
    assert!(!affords("Dawn; Mountain", "Red Thing"));
    assert!(affords("Dawn; Mountain", "Pure Thing"));
    assert!(affords("Dawn; Mountain", "Plain Thing"));
    let mut s = table("Dawn; Plains", "").hand(A, "Red Thing").start(A, PrecombatMain);
    s.cast(A, "Red Thing").resolve();
    assert_eq!(power(&s, "Red Thing"), 1);
}

// "Spend only mana produced by creatures to cast this spell." [CR 106.6, 601.2h]
#[test]
fn only_mana_from_creatures() {
    assert!(!affords("Forest", "Grown"));
    assert!(affords("Forest; Elf", "Grown"));
    let mut s = table("Forest; Elf", "").hand(A, "Grown").start(A, PrecombatMain);
    s.cast(A, "Grown").resolve();
    let left = s.mana(A).len();
    assert_eq!(
        (power(&s, "Grown"), s.tapped("Elf"), left),
        (5, true, usize::from(s.tapped("Forest")))
    );
}

// It comes back flipped. [CR 110.5b, 710.2]
#[test]
fn returned_flipped() {
    let mut s = table("Turncoat", "").hand(B, "Bolt").start(A, PrecombatMain);
    s.cast_at(B, "Bolt", "Turncoat").resolve().resolve();
    assert_eq!(s.names(A, Zone::Battlefield), ["Turned"]);
    assert_eq!(power(&s, "Turned"), 4);
}

// "Target opponent chosen at random": nobody is asked, and it is never you. [CR 601.2c]
#[test]
fn a_target_at_random() {
    let mut hit = [0; 3];
    for seed in 0..40 {
        let s = Scenario::of_with(3, |c| c.seed = seed).define(CARDS).hand(A, "Wild Shot");
        let mut s = s.start(A, PrecombatMain);
        s.cast(A, "Wild Shot").resolve();
        for (p, n) in [A, B, C].iter().zip(&mut hit) {
            *n += 20 - s.life(*p);
        }
    }
    assert_eq!((hit[0], hit[1] + hit[2]), (0, 40));
    assert!(hit[1] > 5 && hit[2] > 5, "{hit:?}");
}

// Among the legal ones that the effect allows, the present one as well. [CR 115.7]
#[test]
fn targets_reselected_at_random() {
    let mut hit = [0; 3];
    for seed in 0..40 {
        let s = Scenario::of_with(3, |c| c.seed = seed).define(CARDS);
        let mut s = s.hand(A, "Whim").hand(B, "Bolt").start(A, PrecombatMain);
        s.cast_at(B, "Bolt", "A").cast_at(A, "Whim", "Bolt").resolve().resolve();
        for (p, n) in [A, B, C].iter().zip(&mut hit) {
            *n += (20 - s.life(*p)) / 3;
        }
    }
    assert_eq!((hit[0], hit[1] + hit[2]), (0, 40), "not A, whom it had targeted");
    assert!(hit[1] > 5 && hit[2] > 5, "{hit:?}");
}
// Without another legal target it keeps the one it has.
#[test]
fn no_other_target() {
    let mut s = table("", "Memnite").hand(A, "Whim; Grow").start(A, PrecombatMain);
    s.cast_at(A, "Grow", "Memnite").cast_at(A, "Whim", "Grow").resolve().resolve();
    assert_eq!(power(&s, "Memnite"), 3);
}

// Spells, abilities and copies, once their targets are chosen, but not when these are changed.
// [CR 601.2c, 602.2b, 707.10]
#[test]
fn whenever_targets_are_chosen() {
    let mut s = table("Whirl; Zap", "").hand(A, "Bolt; Kinds; Twin").start(A, PrecombatMain);
    s.cast(A, "Kinds");
    assert_eq!(s.stack().len(), 1, "it has none");
    s.resolve().activate("Zap").select(&["B"]);
    assert_eq!(s.stack().len(), 2);
    s.resolve();
    assert_eq!((s.life(A), s.stack().len()), (21, 1), "changing it isn't another time");
    s.resolve();
    assert_eq!(s.life(B), 19);
    // Bolt, Twin and the copy: three times.
    s.cast_at(A, "Bolt", "B").resolve();
    let life = s.life(A);
    s.cast_at(A, "Twin", "Bolt").resolve();
    assert_eq!(s.life(A), life + 1);
    let there = s.stack().len();
    s.resolve();
    assert_eq!(s.stack().len(), there - 1 + 2, "the copy, and the ability for it");
}

// For another player each, all at once: whoever got votes is hurt for each. [CR 701.38b]
#[test]
fn votes_for_players() {
    let s = Scenario::of(3).define(CARDS).hand(B, "Lynching");
    let mut s = s.start(B, PrecombatMain);
    s.cast(B, "Lynching").pass().pass().pass();
    for (p, others, i) in [(B, [A, C], 1), (C, [A, B], 0), (A, [B, C], 1)] {
        s.expects(p, Reason::Vote);
        assert_eq!(s.options(), others.map(Choice::Player));
        s.answer(Answer::Choose(i));
    }
    assert_eq!([A, B, C].map(|p| s.life(p)), [19, 20, 18]);
}

// "Votes for up to one creature": they don't have to, and the ones with the most votes count. [CR 701.38a]
#[test]
fn votes_for_up_to_one() {
    let start = |votes: &[&str]| {
        let s = Scenario::of(3)
            .define(CARDS)
            .hand(A, "Dilemma")
            .battlefield(A, "Memnite")
            .battlefield(B, "Hill Giant");
        let mut s = s.start(A, PrecombatMain);
        s.cast(A, "Dilemma").pass().pass().pass();
        for (p, vote) in [A, B, C].into_iter().zip(votes) {
            let it = match *vote {
                "" => Choice::Done,
                name => Choice::Object(s.permanent(name)),
            };
            s.expects(p, Reason::Vote).choose(it);
        }
        [A, B].map(|p| s.names(p, Zone::Graveyard)).concat()
    };
    assert_eq!(start(&["", "", ""]), ["Dilemma"]);
    assert_eq!(start(&["", "Memnite", ""]), ["Memnite", "Dilemma"]);
    assert_eq!(start(&["Hill Giant", "Memnite", "Memnite"]), ["Memnite", "Dilemma"]);
    assert_eq!(start(&["Hill Giant", "Memnite", ""]), ["Memnite", "Dilemma", "Hill Giant"]);
}

// "For each vote, the voter": twice for one who voted twice. [CR 701.38d]
#[test]
fn for_each_vote_the_voter() {
    let mut s = table("Say Twice", "").hand(A, "Tithe").start(A, PrecombatMain);
    s.cast(A, "Tithe").pass().pass();
    for p in [A, A, B] {
        s.expects(p, Reason::Vote).answer(Answer::Choose(0));
    }
    assert_eq!((s.life(A), s.life(B)), (18, 19));
}

// "Distribute three among any number of creatures you control": as it resolves, and each of them
// gets some. [CR 107.1c, 608.2c]
#[test]
fn distributed_as_it_resolves() {
    let start = |chosen: &[&str]| {
        let s = table("Memnite; Hill Giant; Gray Ogre", "").hand(A, "Share Out");
        let mut s = s.start(A, PrecombatMain);
        s.cast(A, "Share Out").pass().pass().select(chosen);
        s
    };
    let now = |s: &Play| ["Memnite", "Hill Giant", "Gray Ogre"].map(|n| counters(s, n, "+1/+1"));
    let mut s = start(&["Memnite", "Hill Giant"]);
    s.refuses(Answer::Divide(vec![3, 0]));
    s.divide(&[("Memnite", 2), ("Hill Giant", 1)]);
    assert_eq!(now(&s), [2, 1, 0]);
    assert_eq!(now(&start(&["Gray Ogre"])), [0, 0, 3]);
    assert_eq!(now(&start(&[])), [0, 0, 0]);
}

// "Unless they pay {1} before that step": a special action, for that player and only until then.
// [CR 116.2c, 603.7b]
#[test]
fn unless_they_pay_before() {
    let can = |s: &Play| s.options().iter().any(|c| matches!(c, Choice::EndEffect(_)));
    let start = || {
        let s = table("2 Plains", "2 Plains").hand(A, "Threat");
        let mut s = s.start(A, PrecombatMain);
        s.cast_at(A, "Threat", "B").resolve();
        s
    };
    let mut s = start();
    assert!(!can(&s), "that isn't the one who pays");
    s.priority(B);
    assert!(can(&s));
    s.choose(Choice::EndEffect(0)).pay();
    assert_eq!((can(&s), s.stack().len()), (false, 0));
    s.to_turn(B, PrecombatMain);
    assert_eq!(s.life(B), 20);
    let mut s = start();
    s.to_turn(B, Draw);
    assert_eq!(s.stack().len(), 1);
    s.priority(B);
    assert!(!can(&s), "it is too late");
    s.resolve().to_turn(A, PrecombatMain).to_turn(B, PrecombatMain);
    assert_eq!(s.life(B), 18, "once");
}

// Without paying and as though it had flash, but not with flash for its mana cost.
// [CR 118.9, 601.3b]
#[test]
fn flash_that_comes_with_a_cost() {
    let s = table("Lure", "9 Forest").hand(B, "Runeclaw Bear; Craw Wurm").hand(A, "Memnite");
    let mut s = s.start(A, Upkeep);
    assert!(s.offers("Memnite"), "for no mana, which is its mana cost as well");
    s.priority(B);
    assert_eq!((s.offers("Runeclaw Bear"), s.offers("Craw Wurm")), (true, false));
    s.cast(B, "Runeclaw Bear").resolve();
    assert_eq!(s.names(B, Zone::Battlefield).len(), 10);
    let untapped = s.game.controlled_by(B).filter(|o| !s.game.object(*o).unwrap().tapped).count();
    assert_eq!(untapped, 10, "there was no choice to pay for it");
}

// "That creature's controller may pay for that player to ignore this effect until end of turn":
// all of it, and nobody else may. [CR 116.2d]
#[test]
fn ignoring_all_of_an_effect() {
    let can = |s: &Play| s.options().iter().any(|c| matches!(c, Choice::Ignore { .. }));
    let s = table("Elf; 2 Plains", "Curse (on Elf); 2 Plains");
    let mut s = s.start(A, PrecombatMain);
    assert!(!s.can_activate("Elf") && can(&s));
    let mut other = s.clone();
    other.priority(B);
    assert!(!can(&other));
    let it = s.options().into_iter().find(|c| matches!(c, Choice::Ignore { .. })).unwrap();
    s.choose(it).pay();
    assert!(s.can_activate("Elf") && !can(&s));
    s.to(BeginCombat);
    assert_eq!(s.legal(), ["", "Elf"]);
    s.to_turn(B, Upkeep).to_turn(A, BeginCombat);
    assert_eq!(s.legal(), [""]);
}

// "You may spend blue mana as though it were mana of any color to activate those abilities": those
// that they gained, and not their own. [CR 609.4b, 613.1f]
#[test]
fn any_color_for_what_was_given() {
    let start = |lands: &str| {
        let mut s = table(&format!("Teacher; Pupil; {lands}"), "Lesson").start(A, PrecombatMain);
        s.activate("Teacher").select(&["Lesson"]).resolve();
        s
    };
    let mut s = start("Island");
    let can = |s: &Play, who: &str| {
        let it = s.permanent(who);
        let of = |c: &Choice| matches!(c, Choice::Activate { obj, .. } if *obj == it);
        s.options().iter().filter(|c| of(c)).count()
    };
    assert_eq!((can(&s, "Teacher"), can(&s, "Pupil")), (1, 1));
    s.activate("Pupil").pay().resolve();
    assert_eq!(s.life(A), 30);
    let s = start("Plains");
    assert_eq!((can(&s, "Teacher"), can(&s, "Pupil")), (0, 0), "only blue mana");
}

// "You and [those] gain protection from the chosen player": from this one, although what gets the
// ability knows nothing of the choice, and until the end of the turn. [CR 702.16k, 607.2d]
#[test]
fn protection_from_who_was_chosen() {
    let s = Scenario::of(3).define(CARDS).hand(A, "Refuge; Sting").battlefield(A, "Memnite");
    let mut s = s.hand(B, "Sting").hand(C, "Sting").library(B, "Memnite").start(A, PrecombatMain);
    s.cast_at(A, "Refuge", "B").pass().pass().pass();
    let can = |s: &Play, who| {
        let mut s = s.clone();
        s.begin_cast(who, "Sting");
        let there = s.candidates();
        ["A", "Memnite", "B"].map(|x| there.contains(&x.into()))
    };
    assert_eq!(can(&s, A), [true; 3]);
    assert_eq!(can(&s, B), [false, false, true]);
    assert_eq!(can(&s, C), [true; 3]);
    s.to_turn(B, PrecombatMain);
    assert_eq!(can(&s, B), [true; 3]);
}

// "As this is turned face up, you may choose another creature. If you do, until this is turned face
// down, it becomes a copy of that creature": what triggers then is what it has copied, and face
// down it is itself again. [CR 614.1e, 708.8, 707.2, 611.2b]
#[test]
fn a_copy_as_it_is_turned_up() {
    let mut s =
        table("Bloomer; 3 Island", "").hand(A, "Pretender; Lie Low").start(A, PrecombatMain);
    s.cast_face_down(A, "Pretender").pay().resolve();
    let it = s.permanent("Pretender");
    let is = |s: &Play| {
        let c = s.game.chars(it);
        (c.power, c.toughness)
    };
    assert_eq!(is(&s), (Some(2), Some(2)));
    s.turn_up("Pretender").select(&["Bloomer"]).pass().pass();
    assert_eq!((is(&s), s.life(A)), ((Some(2), Some(5)), 24));
    s.begin_cast(A, "Lie Low").answer(Answer::Select(vec![it.into()])).resolve();
    assert_eq!(is(&s), (Some(2), Some(2)));
    s.turn_up("Pretender").select(&[]);
    assert_eq!((is(&s), s.life(A)), ((Some(0), Some(3)), 24));
}
