//! More of what single cards needed: durations of delayed triggered abilities, loyalty abilities
//! at other times, tokens beside tokens, and descriptions that few cards use.

use Step::*;
use mtg_cards::scenario::*;

const CARDS: &str = r#"[
  // Mana and words.
  (name: "Isle", types: [Land], abilities: [
    Replace(would: Enter(), does: [First([ChooseWord(from: Any(Color), slot: "color"), Link("color")])]),
    Activated(cost: [Tap], body: (effects: [AddManaOf(choices: AnyOf([These([Blue]), Chosen("color")]))]))]),
  (name: "Red One", mana_cost: "{R}", types: [Artifact]),
  (name: "Key", mana_cost: "{0}", types: [Artifact], abilities: [
    Replace(would: Enter(), does: [First([
      ChooseWord(from: These([CardType(Artifact), CardType(Creature)]), slot: "type"), Link("type")])]),
    CostChange(of: Spells(cast_by: You, what: [Chosen("type")]), by: Less(mana: "{1}"))]),
  (name: "Emissary", mana_cost: "{0}", types: [Artifact], abilities: [
    Replace(would: Enter(), does: [First([ChooseWord(from: Any(CardType), slot: "type"), Link("type")])]),
    Static(what: [Type(Creature)], does: [Gain([Named(word: Protection, what: [Chosen("type")])])])]),
  (name: "Two Drop", mana_cost: "{2}", types: [Artifact]),
  // Whose.
  (name: "Gift Of Life", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(targets: [(what: [Player]), (what: [Type(Creature), In(Graveyard)])],
      effects: [Move(what: Target(1), to: Battlefield, under: Player(Target(0)))])]),
  (name: "More For All", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Rules(who: Players, rules: [MoreLands(1)])])]),
  // Lasting.
  (name: "Deterrent", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Delayed(until: NextTurn(You), ability: (
      when: Attacks(what: [Type(Creature)]),
      body: (effects: [LoseLife(who: Controller(Triggering), amount: N(1))])))])]),
  // Planeswalkers.
  (name: "Walker", types: [Planeswalker], loyalty: 5, abilities: [
    Activated(cost: [Loyalty(N(1))], body: (effects: [GainLife(who: You, amount: N(1))])),
    Activated(cost: [Loyalty(N(-2))], body: (effects: [GainLife(who: You, amount: N(2))])),
    Activated(cost: [Mana("{0}")], body: (effects: [GainLife(who: You, amount: N(100))]))]),
  (name: "Any Time", types: [Enchantment], abilities: [
    LoyaltyAsInstant([Type(Planeswalker), ControlledBy(You)])]),
  (name: "Artisan", types: [Enchantment], abilities: [
    Triggered(when: CountersRemoved(kind: "loyalty", what: [Type(Planeswalker)]),
      body: (effects: [GainLife(who: Opponents, amount: TriggeringAmount)]))]),
  (name: "Chronicler", mana_cost: "{9}", types: [Creature], power: 1, toughness: 1, abilities: [
    Named(word: Suspend, n: X, cost: [Mana("{X}{U}"), XIs(Ge, N(1))]),
    Triggered(when: CountersRemoved(kind: "time", what: [This], each: true), zone: Exile,
      body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Hurry", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [RemoveCounters(kind: "time", count: N(2), from: All([In(Exile), HasCounter("time")]))])]),
  (name: "Thief", types: [Planeswalker], loyalty: 4, abilities: [
    Static(what: [This], does: [GainLoyalty(All([Type(Planeswalker), Other]))])]),
  (name: "Twin Walker", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(targets: [(what: [Type(Planeswalker)])], effects: [
      Create(token: CopyOf(of: Target(0), except: [Loyalty(N(1))]))])]),
  // What can't be.
  (name: "Fourth Turn", mana_cost: "{0}", types: [Instant], abilities: [
    Cant(what: Use(This), only_if: AllOf([TurnOf(You), Compare(TurnsTaken(You), Le, N(3))])),
    Spell(effects: [GainLife(who: You, amount: N(1))])]),
  (name: "Host", types: [Enchantment], abilities: [
    Cant(what: Cause(by: Opponents, who: You, to: [Discard, Sacrifice]))]),
  (name: "Render", types: [Enchantment], abilities: [
    Cant(what: Cause(by: Opponents, to: [Search]))]),
  (name: "Edict", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Sacrifice(who: Players, what: [Type(Creature)]), Discard(who: Players)])]),
  (name: "Fetch", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Search(what: [Type(Land)], slot: "it"), Move(what: Slot("it"), to: Hand), Shuffle()])]),
  (name: "Hold Away", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [
      Rules(rules: [Cant(what: PhaseIn([Among(Target(0))]))], until: Forever),
      Phase(out: Target(0))])]),
  (name: "Away", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [Phase(out: Target(0))])]),
  // Libraries.
  (name: "Citadel", types: [Artifact], abilities: [
    Shows(what: Top(), to: You),
    MayPlayFrom(from: Library, what: [], paying: [Life(ManaValue(This))])]),
  (name: "Library Card", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Draw(who: You),
      Choose(from: [In(Hand), OwnedBy(You), DrawnNow], max: N(9), slot: "it"),
      Discard(who: You, these: Slot("it"))])]),
  (name: "Bowmaster", types: [Enchantment], abilities: [
    Triggered(when: Draws(who: Opponents, but_first: true),
      body: (effects: [LoseLife(who: Opponents, amount: N(1))]))]),
  (name: "One Card", mana_cost: "{0}", types: [Instant], abilities: [Spell(effects: [Draw(who: You)])]),
  // Descriptions.
  (name: "Same Kind", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(targets: [(what: [In(Battlefield)])], effects: [
      Destroy(All([SharesCardType(Target(0)), Not(Among(Target(0)))]))])]),
  (name: "Saga Search", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Destroy(All([CostIs(["{0}", "{1}"])]))])]),
  (name: "One Generic", mana_cost: "{1}", types: [Artifact]),
  (name: "Only X", mana_cost: "{X}", types: [Artifact]),
  (name: "Small Ones", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Destroy(All([Type(Creature), BasePower(Eq, N(1)), BaseToughness(Eq, N(1))]))])]),
  (name: "Pumped Ones", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Destroy(All([Type(Creature), Pumped]))])]),
  (name: "Alike", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [GainLife(who: You, amount: MostOfOneName(All([ControlledBy(You)])))])]),
  // Chance and loops.
  (name: "Trickery", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [ChooseNumber(min: 1, max: N(3), random: true, slot: "n"),
      GainLife(who: You, amount: Stored("n"))])]),
  (name: "For Ever", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Process(does: [GainLife(who: You, amount: N(1))], again: AllOf([]))])]),
  // Turns.
  (name: "Again", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [ExtraTurn()])]),
  (name: "No Extra Turns", types: [Enchantment], abilities: [
    Replace(would: Turn(who: Players, extra: true), does: [Do([])])]),
  // Over the whole game.
  (name: "Sun", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [If(cond: Compare(SoFar(You, CastsOf("Sun")), Ge, N(2)),
      then: [GainLife(who: You, amount: N(100))], or_else: [GainLife(who: You, amount: N(7))])])]),
  (name: "Once", mana_cost: "{9}", types: [Instant], abilities: [
    AlternativeCost(cost: [], only_if: Compare(SoFar(You, Casts), Eq, N(0))),
    Spell(effects: [GainLife(who: You, amount: N(1))])]),
  (name: "Turtle", mana_cost: "{9}", types: [Creature], power: 1, toughness: 1, abilities: [
    Named(word: Cycling, cost: [Mana("{0}")]),
    Triggered(when: Does(act: Cycle, who: You, what: [This]),
      body: (effects: [GainLife(who: You, amount: SoFar(You, Cycled("Turtle")))]))]),
  (name: "Once Again", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [If(cond: Compare(SoFar(You, ExtraTurns), Eq, N(0)), then: [ExtraTurn()])])]),
  // Neighbors.
  (name: "Beside", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [GainLife(who: LeftOf(You), amount: N(1)),
      GainLife(who: RightOf(You), amount: N(10))])]),
  // Tokens.
  (name: "Manufactor", types: [Enchantment], abilities: [
    Replace(would: CreateTokens(who: You, subtypes: ["Clue", "Food", "Treasure"]),
      does: [OneTokenOfEach([Clue, Food, Treasure])])]),
  (name: "Extra Treasure", types: [Enchantment], abilities: [
    Replace(would: CreateTokens(who: You, subtypes: ["Treasure"]), does: [AndTokens(token: Named(Treasure))])]),
  (name: "Squirrels", types: [Enchantment], abilities: [
    Replace(would: CreateTokens(who: You), does: [AndTokens(count: TriggeringAmount, token: New(
      types: [Creature], subtypes: ["Squirrel"], colors: [Green], power: N(1), toughness: N(1)))])]),
  (name: "Twice", types: [Enchantment], abilities: [
    Replace(would: CreateTokens(who: You), does: [Amount(Times(2, TriggeringAmount))])]),
  (name: "Two Foods", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [Create(count: N(2), token: Named(Food), tapped: true)])]),
  (name: "A Treasure", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [Create(token: Named(Treasure))])]),
]"#;
fn scene() -> Scenario {
    Scenario::new().define(CARDS).library(A, "9 Forest").library(B, "9 Forest")
}
/// How many permanents with this name a player has.
fn has(s: &Play, p: PlayerId, name: &str) -> usize {
    s.names(p, Zone::Battlefield).iter().filter(|n| *n == name).count()
}
/// Let everything on the stack resolve.
fn settle(s: &mut Play) {
    while !s.stack().is_empty() {
        s.pass().pass();
    }
}

// ---- Mana and words ----

// "Add {U} or one mana of the chosen color" is one ability. [CR 106.1, 605.1a, 607.2d]
#[test]
fn one_type_or_the_chosen_one() {
    let s = scene().hand(A, "Isle; Red One; Memnite");
    let mut s = s.start(A, PrecombatMain);
    s.play_land(A, "Isle").word(A, "Red");
    assert!(s.offers("Red One"));
    s.activate("Isle").choose(Choice::Mana(ManaType::Red));
    s.cast(A, "Red One").resolve();
    assert_eq!(has(&s, A, "Red One"), 1);
    let mut s = scene().hand(A, "Isle; Red One").start(A, PrecombatMain);
    s.play_land(A, "Isle").word(A, "Green");
    assert!(!s.offers("Red One"));
}
// "Choose artifact or creature", and what is "of the chosen type". [CR 205.2b, 607.2d]
#[test]
fn a_chosen_card_type() {
    for (chosen, cheaper) in [("Artifact", true), ("Creature", false)] {
        let s = scene().hand(A, "Key; Two Drop").battlefield(A, "Forest");
        let mut s = s.start(A, PrecombatMain);
        s.cast(A, "Key").pass().pass();
        assert_eq!(s.options().len(), 2);
        s.word(A, chosen);
        assert_eq!(s.offers("Two Drop"), cheaper, "{chosen}");
    }
}
// Protection from the chosen card type, which can be any of them. [CR 205.2a, 702.16b]
#[test]
fn protection_from_a_card_type() {
    let s = scene().hand(A, "Emissary; Hold Away; Gift Of Life").battlefield(A, "Memnite");
    let mut s = s.graveyard(A, "Memnite").start(A, PrecombatMain);
    s.cast(A, "Emissary").pass().pass().word(A, "Instant");
    assert!(!s.offers("Hold Away") && s.offers("Gift Of Life"));
}

// ---- Whose ----

// "Under target player's control." [CR 110.2a]
#[test]
fn under_the_control_of_another() {
    let s = scene().hand(A, "Gift Of Life").graveyard(A, "Memnite");
    let mut s = s.start(A, PrecombatMain);
    s.begin_cast(A, "Gift Of Life").target(&["B"]).target(&["Memnite"]).pay().resolve();
    assert_eq!((has(&s, A, "Memnite"), has(&s, B, "Memnite")), (0, 1));
    let it = s.permanent("Memnite");
    let there = s.game.observe(A).battlefield;
    assert_eq!(there.iter().find(|o| o.id == it).map(|o| o.owner), Some(A));
}
// "Each player may play an additional land this turn." [CR 305.2, 611.2c]
#[test]
fn rules_for_somebody_else() {
    let s = scene().hand(A, "More For All").hand(A, "3 Forest").start(A, PrecombatMain);
    let mut s = s;
    s.cast_and_resolve(A, "More For All").play_land(A, "Forest").play_land(A, "Forest");
    assert!(!s.offers("Forest"));
    s.to_turn(B, PrecombatMain).to_turn(A, PrecombatMain).play_land(A, "Forest");
    assert!(!s.offers("Forest"));
}

// ---- Lasting ----

// "Until your next turn, whenever a creature attacks": as often as that happens, and in the turn
// of the other player too. [CR 603.7b, 603.7c, 611.2a]
#[test]
fn a_delayed_ability_until_your_next_turn() {
    let s = scene().hand(A, "Deterrent").battlefield(A, "Memnite").battlefield(B, "2 Memnite");
    let mut s = s.start(A, PrecombatMain);
    s.cast_and_resolve(A, "Deterrent").attack(&["Memnite"]);
    settle(&mut s);
    assert_eq!(s.life(A), 19);
    s.to_turn(B, PrecombatMain).attack(&["B's Memnite#1", "B's Memnite#2"]);
    if s.decision().reason == Reason::TriggerOrder {
        s.answer(Answer::Choose(0));
    }
    settle(&mut s);
    assert_eq!(s.life(B), 17);
    s.to_turn(A, PrecombatMain).attack(&["Memnite"]);
    assert!(s.stack().is_empty());
}

// ---- Planeswalkers ----

// "On any player's turn any time you could cast an instant", but still only once each turn.
// [CR 606.3]
#[test]
fn loyalty_abilities_at_instant_speed() {
    let can = |with: &str| {
        let s = scene().battlefield(A, "Walker").battlefield(A, with);
        let mut s = s.start(B, PrecombatMain);
        s.priority(A);
        let walker = s.permanent("Walker");
        let of = |c: &&Choice| matches!(c, Choice::Activate { obj, .. } if *obj == walker);
        (s.options().iter().filter(of).count(), s)
    };
    assert_eq!(can("Memnite").0, 1);
    let (n, mut s) = can("Any Time");
    assert_eq!(n, 3);
    s.activate_nth("Walker", 0).resolve();
    assert_eq!(s.life(A), 21);
    s.priority(A);
    let walker = s.permanent("Walker");
    let of = |c: &&Choice| matches!(c, Choice::Activate { obj, .. } if *obj == walker);
    assert_eq!(s.options().iter().filter(of).count(), 1);
}
// "Whenever one or more loyalty counters are removed": by a cost and by damage, once with the
// number. [CR 120.3c, 606.4]
#[test]
fn counters_are_removed() {
    let s = scene().battlefield(A, "Walker; Artisan; Memnite").battlefield(B, "Hill Giant");
    let mut s = s.start(A, PrecombatMain);
    s.activate_nth("Walker", 1);
    assert_eq!(s.stack().len(), 2);
    settle(&mut s);
    assert_eq!((s.life(A), s.life(B)), (22, 22));
    s.to_turn(B, PrecombatMain).attack_at(&[("Hill Giant", "Walker")]);
    s.to(CombatDamage);
    settle(&mut s);
    assert_eq!(s.life(B), 25);
}
// "Suspend X—{X}{U}. X can't be 0", and "whenever a time counter is removed from this card while
// it's exiled": once for each counter. [CR 107.3a, 603.2c, 702.62a]
#[test]
fn suspended_for_x() {
    let s = scene().battlefield(A, "5 Island").hand(A, "Chronicler; Hurry");
    let mut s = s.start(A, PrecombatMain);
    s.special("Chronicler").x(3).pay();
    let counters = |s: &Play| {
        let there = s.game.observe(A).exile;
        there.iter().flat_map(|o| o.counters.values().copied()).sum::<u32>()
    };
    assert_eq!(counters(&s), 3);
    s.cast(A, "Hurry").pass().pass();
    s.expects(A, Reason::TriggerOrder).answer(Answer::Choose(0));
    settle(&mut s);
    assert_eq!((counters(&s), s.life(A)), (1, 22));
}
// Only the loyalty abilities, each with its own cost. [CR 606.1]
#[test]
fn all_loyalty_abilities_of_others() {
    let mut s = scene().battlefield(A, "Walker; Thief").start(A, PrecombatMain);
    let thief = s.permanent("Thief");
    let of = |c: &&Choice| matches!(c, Choice::Activate { obj, .. } if *obj == thief);
    assert_eq!(s.options().iter().filter(of).count(), 2);
    s.activate_nth("Thief", 1).resolve();
    assert_eq!(s.life(A), 22);
}
// "Except its starting loyalty is 1." [CR 306.5b, 707.9b]
#[test]
fn a_copy_with_another_loyalty() {
    let s = scene().battlefield(A, "Walker").hand(A, "Twin Walker");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Twin Walker", "Walker").resolve();
    let all = s.game.observe(A).battlefield;
    let mut loyalty: Vec<u32> =
        all.iter().map(|o| o.counters.values().copied().sum::<u32>()).collect();
    loyalty.sort_unstable();
    assert_eq!(loyalty, [1, 5]);
}

// ---- What can't be ----

// "You can't cast this during your first, second, or third turns of the game." [CR 101.2]
#[test]
fn not_during_the_first_turns() {
    let mut s = scene().hand(A, "Fourth Turn").start(A, PrecombatMain);
    let mut can = vec![s.offers("Fourth Turn")];
    for _ in 0..4 {
        s.to_turn(B, PrecombatMain).to_turn(A, PrecombatMain);
        can.push(s.offers("Fourth Turn"));
    }
    // A scene begins in the fifth turn of the game, the third one of this player.
    assert_eq!(can, [false, true, true, true, true]);
}
// "Spells and abilities your opponents control can't cause you to discard cards or sacrifice
// permanents." Your own can. [CR 101.2]
#[test]
fn not_caused_by_opponents() {
    let s = scene().battlefield(A, "Host; Memnite").battlefield(B, "Memnite").hand(A, "Edict");
    let s = s.hand(A, "2 Forest").hand(B, "Edict; 3 Forest");
    let mut s = s.start(B, PrecombatMain);
    s.cast(B, "Edict").pass().pass();
    s.expects(B, Reason::Discard).select(&["Forest"]).expects(B, Reason::Priority);
    assert_eq!((has(&s, A, "Memnite"), has(&s, B, "Memnite")), (1, 0));
    assert_eq!(s.names(A, Zone::Hand).len(), 3);
    s.to_turn(A, PrecombatMain).cast(A, "Edict").pass().pass();
    assert_eq!(has(&s, A, "Memnite"), 0);
}
// "Spells and abilities your opponents control can't cause their controller to search their
// library." They still shuffle. [CR 101.2, 101.3]
#[test]
fn not_searching_ones_own_library() {
    let s = scene().battlefield(A, "Render").hand(A, "Fetch").hand(B, "Fetch");
    let mut s = s.start(B, PrecombatMain);
    s.cast(B, "Fetch").pass().pass().expects(B, Reason::Priority);
    s.to_turn(A, PrecombatMain).cast(A, "Fetch").pass().pass().expects(A, Reason::Search);
}
// What can't phase in stays where it is. [CR 101.2, 702.26a, 702.26c]
#[test]
fn it_cannot_phase_in() {
    for (card, back) in [("Away", 1), ("Hold Away", 0)] {
        let s = scene().battlefield(A, "Memnite").hand(A, card);
        let mut s = s.start(A, PrecombatMain);
        s.cast_at(A, card, "Memnite").resolve();
        assert_eq!(has(&s, A, "Memnite"), 0);
        s.to_turn(B, PrecombatMain).to_turn(A, PrecombatMain);
        assert_eq!(has(&s, A, "Memnite"), back, "{card}");
    }
}

// ---- Libraries and drawing ----

// "If you cast a spell this way, pay life equal to its mana value rather than pay its mana cost."
// Lands are played as always. [CR 118.9, 119.4, 601.3]
#[test]
fn spells_for_life_from_the_library() {
    let s = Scenario::new().define(CARDS).library(A, "Forest; Craw Wurm; Forest; Craw Wurm");
    let s = s.library(B, "9 Forest").battlefield(A, "Citadel").life(A, 11);
    let mut s = s.start(A, PrecombatMain);
    let first = s.names(A, Zone::Library).last().unwrap().clone();
    // Whichever end the top is at, both kinds of cards are there.
    for _ in 0..2 {
        if s.offers("Forest") {
            s.play_land(A, "Forest");
        } else {
            s.cast(A, "Craw Wurm").resolve();
            assert_eq!(s.life(A), 5);
        }
    }
    assert_eq!((has(&s, A, "Craw Wurm"), has(&s, A, "Forest")), (1, 1), "{first}");
    // Nor another land, nor 6 life of 5.
    assert!(!s.offers("Forest") && !s.offers("Craw Wurm"));
}
// "Cards in your hand drawn this turn." [CR 121.1]
#[test]
fn a_card_drawn_this_turn() {
    let s = Scenario::new().define(CARDS).library(A, "3 Forest").library(B, "Forest");
    let mut s = s.hand(A, "Library Card; Island").start(A, PrecombatMain);
    s.cast(A, "Library Card").pass().pass();
    if s.decision().reason == Reason::ChooseObjects {
        assert_eq!(s.candidates(), ["Forest"]);
        s.select(&["Forest"]);
    }
    assert_eq!(s.names(A, Zone::Hand), ["Island"]);
}
// "Except the first one they draw in each of their draw steps." [CR 121.1, 504.1]
#[test]
fn every_draw_but_the_first() {
    let s = scene().battlefield(A, "Bowmaster").hand(B, "2 One Card");
    let mut s = s.start(A, PrecombatMain);
    s.to_turn(B, Draw);
    assert!(s.stack().is_empty());
    s.cast(B, "One Card").pass().pass();
    settle(&mut s);
    assert_eq!(s.life(B), 19);
    s.to(PrecombatMain).cast(B, "One Card").pass().pass();
    settle(&mut s);
    assert_eq!(s.life(B), 18);
}

// ---- Descriptions ----

// "That shares a card type with it": an artifact creature shares one with both. [CR 205.2b]
#[test]
fn sharing_a_card_type() {
    let s = scene().battlefield(A, "Memnite; Bonesplitter; Hill Giant; Honor of the Pure");
    let mut s = s.hand(A, "Same Kind").start(A, PrecombatMain);
    s.cast_at(A, "Same Kind", "Bonesplitter").resolve();
    let left = s.names(A, Zone::Battlefield);
    assert_eq!(left, ["Bonesplitter", "Hill Giant", "Honor of the Pure"]);
}
// "With mana cost {0} or {1}" isn't "with mana value 1 or less". [CR 202.1]
#[test]
fn an_exact_mana_cost() {
    let s = scene().battlefield(A, "Memnite; One Generic; Only X; Llanowar Elves; Forest");
    let mut s = s.hand(A, "Saga Search").start(A, PrecombatMain);
    s.cast_and_resolve(A, "Saga Search");
    assert_eq!(s.names(A, Zone::Battlefield), ["Only X", "Llanowar Elves", "Forest"]);
}
// Base power is what it is before counters and "gets +1/+1". [CR 208.4b]
#[test]
fn base_power() {
    let scene = |card: &str| {
        let s = scene().battlefield(A, "Memnite (1 +1/+1); Hill Giant; Llanowar Elves");
        let mut s = s.hand(A, card).start(A, PrecombatMain);
        s.cast_and_resolve(A, card);
        s.names(A, Zone::Battlefield)
    };
    assert_eq!(scene("Small Ones"), ["Hill Giant"]);
    assert_eq!(scene("Pumped Ones"), ["Hill Giant", "Llanowar Elves"]);
}
// [CR 201.2a]
#[test]
fn the_most_with_one_name() {
    let s = scene().battlefield(A, "3 Memnite; 2 Forest; Hill Giant").hand(A, "Alike");
    let mut s = s.start(A, PrecombatMain);
    s.cast_and_resolve(A, "Alike");
    assert_eq!(s.life(A), 23);
}

// ---- Chance, loops, turns ----

#[test]
fn a_number_at_random() {
    let mut s = scene().hand(A, "9 Trickery").start(A, PrecombatMain);
    let mut seen = std::collections::BTreeSet::new();
    for _ in 0..9 {
        let before = s.life(A);
        s.cast_and_resolve(A, "Trickery");
        seen.insert(s.life(A) - before);
    }
    assert!(seen.len() > 1 && seen.iter().all(|n| (1..=3).contains(n)), "{seen:?}");
}
// A process that nobody can end is a draw instead of a program that hangs. [CR 104.4b]
#[test]
fn an_endless_process() {
    let mut s = scene().hand(A, "For Ever").start(A, PrecombatMain);
    s.cast(A, "For Ever").pass().pass();
    assert_eq!(s.result(), Some(&GameResult::Draw));
}
// "If a player would begin an extra turn, that player skips that turn instead." [CR 500.7, 614.10]
#[test]
fn extra_turns_are_skipped() {
    for (with, next) in [("Memnite", A), ("No Extra Turns", B)] {
        let s = scene().battlefield(B, with).hand(A, "Again");
        let mut s = s.start(A, PrecombatMain);
        s.cast_and_resolve(A, "Again").to(End).to(Upkeep);
        assert_eq!(s.game.observe(A).active, next, "{with}");
    }
}

// ---- Over the whole game ----

// "You've cast another spell named ~ this game" counts what the opponent has cast for the opponent,
// and goes on over the turns. [CR 601.2i]
#[test]
fn another_spell_with_that_name_this_game() {
    let s = scene().hand(A, "2 Sun").hand(B, "Sun").start(A, PrecombatMain);
    let mut s = s;
    s.cast_and_resolve(A, "Sun");
    assert_eq!(s.life(A), 27);
    s.to_turn(B, PrecombatMain).cast(B, "Sun").pass().pass();
    assert_eq!(s.life(B), 27);
    s.to_turn(A, PrecombatMain).cast(A, "Sun").pass().pass();
    assert_eq!(s.life(A), 127);
}
// "The first spell you've cast this game." [CR 118.9, 601.2i]
#[test]
fn the_first_spell_of_the_game() {
    let mut s = scene().hand(A, "Once; Alike").start(A, PrecombatMain);
    assert!(s.offers("Once"));
    s.cast_and_resolve(A, "Alike");
    assert!(!s.offers("Once"));
}
// [CR 702.29a, 702.29c]
#[test]
fn how_often_a_card_with_that_name_was_cycled() {
    let mut s = scene().hand(A, "2 Turtle").start(A, PrecombatMain);
    s.activate("Turtle");
    settle(&mut s);
    assert_eq!(s.life(A), 21);
    s.activate("Turtle");
    settle(&mut s);
    assert_eq!(s.life(A), 23);
}
// [CR 500.7]
#[test]
fn an_extra_turn_only_once() {
    let mut s = scene().hand(A, "2 Once Again").start(A, PrecombatMain);
    s.cast_and_resolve(A, "Once Again").to(End).to(Upkeep);
    assert_eq!(s.game.observe(A).active, A);
    s.to(PrecombatMain).cast(A, "Once Again").pass().pass().to(End).to(Upkeep);
    assert_eq!(s.game.observe(A).active, B);
}
// The turn order goes to the left, past those who have left the game. [CR 103.1, 800.4a]
#[test]
fn the_players_beside_you() {
    let mut s = Scenario::of(4).define(CARDS).hand(A, "Beside").start(A, PrecombatMain);
    s.cast_and_resolve(A, "Beside");
    let life = [A, B, C, D].map(|p| s.life(p));
    assert_eq!(life, [20, 21, 20, 30]);
    let mut s = scene().hand(A, "Beside").start(A, PrecombatMain);
    s.cast_and_resolve(A, "Beside");
    assert_eq!((s.life(A), s.life(B)), (20, 31));
}

// ---- Tokens ----

// "Instead create one of each": as many of each, tapped as the original ones, and whatever changes
// how many there are does so for all of them. [CR 614.5, 616.1, 701.7b]
#[test]
fn one_token_of_each() {
    let made = |with: &str, card: &str, first: &str| {
        let s = scene().battlefield(A, with).hand(A, card);
        let mut s = s.start(A, PrecombatMain);
        s.cast(A, card).pass().pass();
        if s.decision().reason == Reason::Replacement {
            s.replace(A, first);
        }
        let n = ["Clue", "Food", "Treasure", "Squirrel"].map(|t| has(&s, A, &format!("{t} Token")));
        (n, s)
    };
    let (n, s) = made("Manufactor", "Two Foods", "");
    assert_eq!(n, [2, 2, 2, 0]);
    assert!(s.tapped("Clue Token") && s.tapped("Treasure Token"));
    assert_eq!(made("Manufactor; Twice", "Two Foods", "Twice").0, [4, 4, 4, 0]);
    assert_eq!(made("Manufactor; Twice", "Two Foods", "Manufactor").0, [4, 4, 4, 0]);
    assert_eq!(made("Squirrels", "Two Foods", "").0, [0, 2, 0, 2]);
    assert_eq!(made("Extra Treasure", "Two Foods", "").0, [0, 2, 0, 0]);
    assert_eq!(made("Extra Treasure", "A Treasure", "").0, [0, 0, 2, 0]);
    // One more Treasure and nothing else, or one of each for both of them.
    assert_eq!(made("Extra Treasure; Manufactor", "A Treasure", "Manufactor").0, [1, 1, 2, 0]);
    assert_eq!(made("Extra Treasure; Manufactor", "A Treasure", "Extra Treasure").0, [2, 2, 2, 0]);
    // The other one, chosen first, brings a Treasure that the first can then be about.
    assert_eq!(made("Extra Treasure; Manufactor", "Two Foods", "").0, [2, 2, 3, 0]);
    // Two of them: three of each.
    assert_eq!(made("2 Manufactor", "A Treasure", "Manufactor").0, [3, 3, 3, 0]);
}
