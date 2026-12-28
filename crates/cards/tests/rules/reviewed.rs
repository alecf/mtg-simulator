//! Where words that came later meet each other: tokens beside other tokens, targets that depend on
//! each other in unusual ways, numbers for each of several creatures, and numbers that are huge.

use Step::*;
use mtg_cards::scenario::*;
use mtg_engine::decision::Next;

const CARDS: &str = r#"[
  // Tokens.
  (name: "Squirrels", types: [Enchantment], abilities: [
    Replace(would: CreateTokens(who: You), does: [AndTokens(count: TriggeringAmount, token: New(
      types: [Creature], subtypes: ["Squirrel"], colors: [Green], power: N(1), toughness: N(1)))])]),
  (name: "Angels", types: [Enchantment], abilities: [
    Replace(would: CreateTokens(who: You, types: [Creature]), does: [Tokens(
      types: [Creature], subtypes: ["Angel"], colors: [White], power: N(4), toughness: N(4))])]),
  (name: "Bears", types: [Enchantment], abilities: [
    Replace(would: CreateTokens(who: You, types: [Creature]), does: [TokensLike(New(
      types: [Creature], subtypes: ["Bear"], colors: [Green], power: N(2), toughness: N(2)))])]),
  (name: "Three Times", types: [Enchantment], abilities: [
    Replace(would: CreateTokens(who: You, types: [Creature]), does: [Amount(Times(3, TriggeringAmount))])]),
  (name: "Two Treasures", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [Create(count: N(2), token: Named(Treasure))])]),
  (name: "Model", types: [Enchantment], abilities: [
    Replace(would: CreateTokens(who: You), may: true, does: [First([
      Choose(from: [Type(Creature)], slot: "one"), Change([TokensLike(CopyOf(of: Slot("one")))])])])]),
  // Secrets.
  (name: "Bids", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [ChooseNumber(who: Players, max: N(9), secret: true, slot: "n"),
      LoseLife(who: You, amount: NumberOf("n", You))])]),
  (name: "Fame", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [ChooseWord(who: Players, from: Named(["fame", "money"]), secret: true, slot: "w"),
      GainLife(who: All([Player, ChoseWord("w", "money")]), amount: N(4))])]),
  (name: "Council", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
    Vote(Secret(Each(what: [Player], slot: "votes"))),
    LoseLife(who: Slot("votes"), amount: N(1))])]),
  (name: "Verdict", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
    Vote(Secret(Objects(what: [Type(Creature)], slot: "most", up_to: true))), Destroy(Slot("most"))])]),
  // Targets.
  (name: "Kin", mana_cost: "{0}", types: [Instant], abilities: [Spell(
    targets: [(what: [Type(Creature)]), (what: [Type(Creature), SharesCreatureType(Target(0)), Not(Among(Target(0)))])],
    effects: [Destroy(Target(1))])]),
  (name: "Match", mana_cost: "{0}", types: [Instant], abilities: [Spell(
    targets: [(what: [Type(Creature)]), (what: [Type(Artifact), Where(Compare(ManaValue(Slot("candidate")), Eq, Power(Target(0))))])],
    effects: [Destroy(Target(1))])]),
  (name: "Whoever", mana_cost: "{0}", types: [Instant], abilities: [Spell(
    targets: [(what: [Type(Creature)], min: N(0), random: true)],
    effects: [Destroy(Target(0)), GainLife(who: You, amount: N(1))])]),
  // Numbers.
  (name: "Forge", types: [Enchantment], abilities: [Static(what: [Type(Creature)], does: [
    Boost(power: If(Is(Slot("it"), [Type(Artifact)]), N(3), N(1)), toughness: N(0))])]),
  (name: "Huge", types: [Creature], power: 2147483647, toughness: 2147483647),
  (name: "Strength", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [GainLife(who: You, amount: Power(All([Type(Creature)])))])]),
  (name: "Cull", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Destroy(All([Type(Creature), PowerAndToughness(Ge, N(5))]))])]),
  (name: "Blast", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Damage(amount: N(2147483647), to: Opponents)])]),
  (name: "Grow", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(targets: [(what: [Type(Creature)])],
      effects: [PutCounters(on: Target(0), kind: "charge", count: N(2147483647))])]),
  (name: "Swell", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(targets: [(what: [Type(Creature)])],
      effects: [PutCounters(on: Target(0), kind: "+1/+1", count: N(2147483647))])]),
  (name: "Triple", types: [Enchantment], abilities: [
    Static(what: [Type(Creature)], does: [Multiply(power: 3, toughness: 3)])]),
  (name: "Count", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [GainLife(who: You, amount: Counters("charge", All([Type(Creature)])))])]),
  (name: "Endless", types: [Enchantment], abilities: [Cant(what: LoseGame(You))]),
  // Combat.
  (name: "War Drums", types: [Enchantment], abilities: [Static(what: [Type(Creature)], does: [Gain([Keyword(Menace)])])]),
  (name: "Melee", types: [Enchantment], abilities: [
    Must(what: Attack(what: [Type(Creature)])), Must(what: Block(what: [Type(Creature)]))]),
  (name: "Decoy", types: [Creature], power: 1, toughness: 9, abilities: [Must(what: Block(whom: [This]))]),
  (name: "Six", types: [Creature], power: 6, toughness: 6, abilities: [Keyword(Trample)]),
  (name: "Pack", types: [Creature], power: 1, toughness: 1, abilities: [Keyword(Banding)]),
  // Damage and what is known about it.
  (name: "Overkill", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Damage(amount: N(3), to: All([Type(Creature)]), total: "all", excess: "over", dealt: "them"),
      GainLife(who: You, amount: Stored("all")), LoseLife(who: Opponents, amount: Stored("over")),
      Tap(Slot("them"))])]),
  (name: "Pair Up", mana_cost: "{0}", types: [Instant], abilities: [Spell(targets: [
      (what: [Type(Creature), ControlledBy(You)], min: N(0), max: N(2)), (what: [Type(Creature), Not(Among(Target(0)))])],
    effects: [Damage(source: Target(0), to: Target(1), amount: Power(Slot("source")))])]),
  (name: "Rest", mana_cost: "{X}", types: [Sorcery], abilities: [Spell(
    targets: [(what: [In(Graveyard), OwnedBy(You)], min: X, max: X, together: [Different(ManaValue)])],
    effects: [Move(what: Target(0), to: Hand)])]),
  (name: "Feast", mana_cost: "{X}", types: [Sorcery], abilities: [Spell(
    targets: [(what: [In(Graveyard)], min: X, max: X, together: [SamePlayer])],
    effects: [Move(what: Target(0), to: Exile)])]),
  (name: "Drain", mana_cost: "{0}", types: [Instant], abilities: [Spell(
    targets: [(what: [Type(Creature)]), (what: [Player])],
    effects: [LoseLife(who: Target(1), amount: Product([N(2), Power(Target(0))])), GainLife(who: You, amount: N(1))])]),
  (name: "Sacrifices", mana_cost: "{0}", types: [Artifact], abilities: [Activated(
    cost: [Sacrifice(what: [Type(Creature), Power(Eq, X)])], body: (effects: [GainLife(who: You, amount: X)]))]),
  (name: "Emptying", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(targets: [(what: [Type(Creature)])],
    effects: [PutCounters(on: Target(0), kind: "+1/+1", count: N(1000)), RemoveCounters(count: N(1000000), from: Target(0), up_to: true)])]),
]"#;
fn scene() -> Scenario {
    Scenario::new().define(CARDS).library(A, "9 Forest").library(B, "9 Forest")
}
fn has(s: &Play, name: &str) -> usize {
    s.names(A, Zone::Battlefield).iter().filter(|n| *n == name).count()
}

// "If one or more creature tokens would be created under your control" is about those only, even
// if others are created with them. [CR 616.1f, 701.7a, 701.7b]
#[test]
fn only_some_of_the_tokens() {
    let made = |field: &str| {
        let s = scene().battlefield(A, field).hand(A, "Two Treasures");
        let mut s = s.start(A, PrecombatMain);
        s.cast_and_resolve(A, "Two Treasures");
        ["Treasure", "Squirrel", "Angel", "Bear"].map(|n| has(&s, &format!("{n} Token")))
    };
    assert_eq!(made("Squirrels"), [2, 2, 0, 0]);
    assert_eq!(made("Squirrels; Angels"), [2, 0, 2, 0]);
    assert_eq!(made("Squirrels; Bears"), [2, 0, 0, 2]);
    assert_eq!(made("Squirrels; Three Times"), [2, 6, 0, 0]);
}

// "You may choose a creature. If you do, instead create that many tokens that are copies of it."
// Which effect that is a part of makes no difference. [CR 614.6, 701.7b]
#[test]
fn tokens_like_one_chosen_first() {
    let s = scene().battlefield(A, "Model; Hill Giant").hand(A, "Two Treasures");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Two Treasures").pass().pass().answer(Answer::YesNo(true)).select(&["Hill Giant"]);
    assert_eq!((has(&s, "Hill Giant"), has(&s, "Treasure Token")), (3, 0));
}

// Nothing can be chosen first that leaves nothing for the second target. [CR 601.2c, 601.5]
#[test]
fn targets_that_have_to_match() {
    let s = scene().hand(A, "Kin").battlefield(A, "Raging Goblin; Goblin Piker; Llanowar Elves");
    let mut s = s.start(A, PrecombatMain);
    s.begin_cast(A, "Kin").expects(A, Reason::Targets);
    assert_eq!(s.candidates(), ["Raging Goblin", "Goblin Piker"]);
    let s = scene().hand(A, "Kin").battlefield(A, "Raging Goblin; Llanowar Elves");
    assert!(!s.start(A, PrecombatMain).offers("Kin"));

    let s = scene().hand(A, "Match").battlefield(A, "Hill Giant; Llanowar Elves; Sol Ring");
    let mut s = s.start(A, PrecombatMain);
    s.begin_cast(A, "Match").expects(A, Reason::Targets);
    assert_eq!(s.candidates(), ["Llanowar Elves"], "one with mana value 1");
}

// "Up to one target creature chosen at random", and there is none. [CR 601.2c, 115.6]
#[test]
fn nothing_to_choose_at_random() {
    let mut s = scene().hand(A, "Whoever").start(A, PrecombatMain);
    s.cast_and_resolve(A, "Whoever");
    assert_eq!(s.life(A), 21);
}

// Each creature by itself. [CR 613.4c]
#[test]
fn a_boost_that_depends_on_the_creature() {
    for field in ["Forge; Memnite; Hill Giant", "Forge; Hill Giant; Memnite"] {
        let s = scene().battlefield(A, field).start(A, PrecombatMain);
        let power = |n: &str| s.game.chars(s.permanent(n)).power;
        assert_eq!((power("Memnite"), power("Hill Giant")), (Some(4), Some(4)), "{field}");
    }
}

// Added up, they stay at the largest number there is. [CR 107.1]
#[test]
fn huge_numbers_together() {
    let s = scene().hand(A, "Strength").battlefield(A, "2 Huge").start(A, PrecombatMain);
    let mut s = s;
    s.cast_and_resolve(A, "Strength");
    assert_eq!(s.life(A), i32::MAX);
}
#[test]
fn huge_power_and_toughness() {
    let mut s = scene().hand(A, "Cull").battlefield(A, "Huge; Memnite").start(A, PrecombatMain);
    s.cast_and_resolve(A, "Cull");
    assert_eq!(s.names(A, Zone::Battlefield), ["Memnite"]);
}
#[test]
fn huge_damage_again_and_again() {
    let s = scene().hand(A, "3 Blast").battlefield(B, "Endless");
    let mut s = s.start(A, PrecombatMain);
    for _ in 0..3 {
        s.cast_and_resolve(A, "Blast");
    }
    assert!(s.life(B) < 0);
}
#[test]
fn huge_numbers_of_counters() {
    let s = scene().hand(A, "3 Grow; Count").battlefield(A, "Memnite");
    let mut s = s.start(A, PrecombatMain);
    for _ in 0..3 {
        s.cast_at(A, "Grow", "Memnite").resolve();
    }
    s.cast_and_resolve(A, "Count");
    assert_eq!(s.life(A), i32::MAX);
}
// With what it had, and with another boost. [CR 613.4c]
#[test]
fn a_creature_that_grows_without_end() {
    let s = scene().hand(A, "2 Swell").battlefield(A, "Memnite; Forge");
    let mut s = s.start(A, PrecombatMain);
    for _ in 0..2 {
        s.cast_at(A, "Swell", "Memnite").resolve();
        let c = s.game.chars(s.permanent("Memnite"));
        assert_eq!((c.power, c.toughness), (Some(i32::MAX), Some(i32::MAX)));
    }
}
#[test]
fn a_huge_creature_three_times_as_strong() {
    let s = scene().battlefield(A, "Huge; Triple; Forge").start(A, PrecombatMain);
    let c = s.game.chars(s.permanent("Huge"));
    assert_eq!((c.power, c.toughness), (Some(i32::MAX), Some(i32::MAX)));
}

// What another player has chosen secretly isn't in what this one can imagine, which is the same
// whatever it was. The game goes on from there. [CR 101.4]
#[test]
fn secrets_that_are_not_in_a_sample() {
    let number = |n| Answer::Number(n);
    let option = |n| Answer::Choose(n as usize);
    let all: [(&str, &dyn Fn(u32) -> Answer); 4] =
        [("Bids", &number), ("Fame", &option), ("Council", &option), ("Verdict", &option)];
    for (spell, answer) in all {
        let after = |n: u32| {
            let mut s = scene().hand(A, spell).battlefield(B, "Memnite").start(A, PrecombatMain);
            s.cast(A, spell).pass().pass().answer(answer(n));
            assert_eq!(s.decision().player, B);
            s
        };
        let (one, other) = (after(0), after(1));
        assert_eq!(one.game.observe(B), other.game.observe(B), "{spell}");
        let mut lives = std::collections::BTreeSet::new();
        for seed in 0..40 {
            let mut g = one.game.sample(B, seed);
            assert_eq!(g.state_hash(), other.game.sample(B, seed).state_hash(), "{spell}");
            // Whoever chose knows it.
            assert_ne!(
                one.game.sample(A, seed).state_hash(),
                other.game.sample(A, seed).state_hash(),
                "{spell}"
            );
            g.run();
            while g.decision().is_some_and(|d| d.reason != Reason::Priority) {
                g.submit(answer(0)).unwrap();
                g.run();
            }
            lives.insert((g.players()[0].life, g.players()[1].life));
        }
        // By chance, unless they choose again in the sample.
        assert!(lives.len() > 1 || ["Council", "Verdict"].contains(&spell), "{spell}: {lives:?}");
    }
}

// "The damage dealt this way", "the excess damage dealt this way" and "each creature dealt damage
// this way", all of it in one instruction. [CR 120.10]
#[test]
fn everything_about_the_same_damage() {
    let s = scene().hand(A, "Overkill").battlefield(B, "Memnite; Hill Giant; Shivan Dragon");
    let mut s = s.start(A, PrecombatMain);
    s.cast_and_resolve(A, "Overkill");
    // Memnite was dealt 2 more than it needed.
    assert_eq!((s.life(A), s.life(B)), (29, 18));
    assert!(s.tapped("Shivan Dragon"));
}

// "Up to two target creatures you control", then "another target creature": whoever chooses the only
// two that there are can't cast it, and has lost nothing. [CR 601.2, 601.2c]
#[test]
fn something_has_to_be_left_as_a_target() {
    let start = || {
        let s = scene().hand(A, "Pair Up").battlefield(A, "Memnite; Hill Giant");
        let mut s = s.start(A, PrecombatMain);
        s.begin_cast(A, "Pair Up").expects(A, Reason::Targets);
        s
    };
    let mut s = start();
    s.target(&["Memnite", "Hill Giant"]).expects(A, Reason::Priority);
    assert_eq!((s.names(A, Zone::Hand), s.stack().len()), (vec!["Pair Up".into()], 0));
    let mut s = start();
    s.target(&["Hill Giant"]).target(&["Memnite"]).resolve();
    assert_eq!(s.names(A, Zone::Battlefield), ["Hill Giant"]);
}

// If one of two targets is illegal, nothing can be known about it, also as a part of a sum.
// [CR 608.2b]
#[test]
fn twice_the_power_of_what_is_gone() {
    let s = scene().hand(A, "Drain").battlefield(B, "Hill Giant").hand(B, "Unsummon");
    let mut s = s.battlefield(B, "Island").start(A, PrecombatMain);
    s.begin_cast(A, "Drain").target(&["Hill Giant"]);
    s.answer(Answer::Select(vec![B.into()])).pass().cast_at(B, "Unsummon", "Hill Giant");
    s.resolve().resolve();
    assert_eq!((s.life(A), s.life(B)), (21, 20));
}

// "Sacrifice a creature with power X": X is chosen, and only what has it will do. [CR 107.3a]
#[test]
fn x_in_what_is_sacrificed() {
    let s = scene().battlefield(A, "Sacrifices; Memnite; Hill Giant");
    let mut s = s.start(A, PrecombatMain);
    s.activate("Sacrifices").x(3).resolve();
    assert_eq!(
        (s.life(A), s.names(A, Zone::Battlefield)),
        (23, vec!["Sacrifices".into(), "Memnite".into()])
    );
}

// There are far too many combinations to try all of them. [CR 601.2, 601.2c]
#[test]
fn many_targets_that_have_to_go_together() {
    let cards = "10 Forest; 10 Llanowar Elves; 10 Raging Goblin; 10 Goblin Piker; 10 Hill Giant";
    for (spell, a, b, most) in [("Rest", cards, "", 4), ("Feast", "30 Forest", "29 Island", 30)] {
        for x in [most, most + 1] {
            let s = scene().hand(A, spell).graveyard(A, a).graveyard(B, b);
            let mut s = s.battlefield(A, "40 Forest").start(A, PrecombatMain);
            s.begin_cast(A, spell).x(x);
            let next = if x == most { Reason::Targets } else { Reason::Priority };
            s.expects(A, next);
        }
    }
}

// Large boards take no longer than a player can wait. [CR 508.1d, 509.1c]
#[test]
fn combat_on_a_large_board() {
    for (a, b) in [("War Drums; Melee", ""), ("Melee; 3 Decoy; Six; 5 Pack", "2 Six; 5 Pack")] {
        let s = Scenario::with(|c| c.check_invariants = false).define(CARDS);
        let s = s.battlefield(A, &format!("40 Memnite; {a}"));
        let mut s = s.battlefield(B, &format!("40 Hill Giant; {b}")).start(A, PrecombatMain);
        s.to(DeclareAttackers);
        loop {
            let d = s.decision().clone();
            let combat = matches!(d.reason, Reason::Attackers | Reason::Blockers);
            let (_, end) = d.walk(|of| Some(if combat { of.len() - 1 } else { 0 }));
            let Next::Done(answer) = end else { unreachable!() };
            s.answer(answer);
            if d.reason == Reason::Blockers {
                break;
            }
        }
    }
}
// Any number of a thousand. [CR 608.2d]
#[test]
fn a_thousand_counters() {
    let s = Scenario::with(|c| c.check_invariants = false).define(CARDS).hand(A, "Emptying");
    let mut s = s.battlefield(A, "Memnite").start(A, PrecombatMain);
    s.cast_at(A, "Emptying", "Memnite").pass().pass();
    for _ in 0..1000 {
        s.expects(A, Reason::PickCounter).answer(Answer::Choose(0));
    }
    let c = s.game.chars(s.permanent("Memnite"));
    assert_eq!((c.power, c.toughness), (Some(1), Some(1)));
}
