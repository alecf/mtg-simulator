//! What effects say about casting a card right now, how things were as a spell was cast, and
//! smaller things that cards say.

use Step::*;
use mtg_cards::scenario::*;
use mtg_engine::{
    decision::{Kind, Reason},
    keywords::Keyword,
};

const CARDS: &str = r#"[
  (name: "Laccolith", types: [Creature], power: 3, toughness: 3, abilities: [
    Triggered(when: BecomesBlocked(what: [This]), body: (effects: [
      May(then: [Rules(rules: [Cant(what: AssignCombatDamage([This]))]),
        GainLife(who: You, amount: N(5))])]))]),
  (name: "Unlock", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(targets: [(what: [In(Graveyard)])], effects: [
      CastFree(what: Target(0), only: [Type(Instant)], slot: "it"),
      If(cond: Compare(Count(Slot("it")), Eq, N(0)), then: [GainLife(who: You, amount: N(3))])])]),
  (name: "Buy It", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(targets: [(what: [In(Graveyard)])], effects: [
      CastPaying(what: Target(0), only: [Type(Instant)], slot: "it"),
      If(cond: Compare(Count(Slot("it")), Ge, N(1)), then: [GainLife(who: You, amount: N(1))])])]),
  (name: "Glimmer", mana_cost: "{1}", types: [Instant], abilities: [
    Spell(effects: [LoseLife(who: Opponents, amount: N(1))])]),
  (name: "Scorn", mana_cost: "{0}", types: [Instant], abilities: [
    NotesAsCast(name: "dragon", only_if: Exists([Subtype("Dragon"), ControlledBy(You)])),
    Spell(effects: [If(cond: SoAsCast("dragon"), then: [GainLife(who: You, amount: N(4))],
      or_else: [GainLife(who: You, amount: N(1))])])]),
  (name: "Orator", mana_cost: "{0}", types: [Creature], power: 1, toughness: 1, abilities: [
    NotesAsCast(name: "dragon", only_if: Exists([Subtype("Dragon"), ControlledBy(You)])),
    Triggered(when: Moves(what: [This], to: Battlefield), only_if: SoAsCast("dragon"),
      body: (effects: [GainLife(who: You, amount: N(2))]))]),
  (name: "Whelp", mana_cost: "{0}", types: [Creature], subtypes: ["Dragon"], power: 1, toughness: 1),
  (name: "Echo", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [In(Stack), Type(Instant)])], effects: [Copy(what: Target(0))])]),
  (name: "Forgery", types: [Artifact], abilities: [
    Activated(cost: [Tap], body: (effects: [AddManaOf(choices: AnyColor, count: N(2),
      only: [Word(Equip)])]))]),
  (name: "Vessel", types: [Artifact], abilities: [
    Activated(cost: [Tap], body: (effects: [
      AddManaOf(choices: AnyColor, count: N(2), different: true)]))]),
  (name: "Free Blade", types: [Artifact], subtypes: ["Equipment"], abilities: [
    Named(word: Equip, cost: [Mana("{0}")], per_turn: 1)]),
  (name: "Two Blade", types: [Artifact], subtypes: ["Equipment"], abilities: [
    Named(word: Equip, cost: [Mana("{2}")])]),
  (name: "One Of Them", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Move(what: Top(count: N(3)), to: Exile, slot: "it"),
      Rules(rules: [MayPlay(what: Those(Slot("it"), [Type(Instant)]), once: true)])])]),
  (name: "Zap", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [LoseLife(who: Opponents, amount: N(1))])]),
  (name: "Mirror", types: [Artifact], abilities: [
    Replace(would: CreateTokens(who: You), does: [TokensLike(CopyOf(of: This))])]),
  (name: "Three Bears", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Create(token: New(types: [Creature], subtypes: ["Bear"], power: N(2),
      toughness: N(2)), count: N(3))])]),
  (name: "Biomancer", types: [Creature], power: 2, toughness: 4, abilities: [
    Replace(would: Enter(what: [Type(Creature), Other, ControlledBy(You)]),
      does: [Gains([Subtypes(types: ["Mutant"], keep: true), Gain([Keyword(Flying)])])])]),
  (name: "Twin", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [Create(token: CopyOf(of: Target(0)))])]),
  (name: "Yasharn", types: [Creature], power: 4, toughness: 4, abilities: [
    Cant(what: PayWith(life: true, sacrifice: [Not(Type(Land))]))]),
  (name: "Altar", types: [Artifact], abilities: [
    Activated(cost: [Sacrifice(what: [Type(Creature)])],
      body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Pact", types: [Artifact], abilities: [
    Activated(cost: [Life(N(2))], body: (effects: [Draw(who: You)]))]),
  (name: "Edict", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Sacrifice(who: You, what: [Type(Creature)]), LoseLife(who: You, amount: N(1))])]),
  (name: "Guardian", types: [Creature], power: 3, toughness: 3, abilities: [
    Static(what: [This, Not(HasDealtDamage)], does: [Gain([Keyword(Hexproof)])])]),
  (name: "Two Words", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [ChooseWord(from: Any(Color), slot: "a"),
      ChooseWord(from: Any(Color), other_than: ["a"], slot: "b")])]),
]"#;
fn scene() -> Scenario {
    Scenario::new().define(CARDS).library(A, "9 Island").library(B, "9 Island")
}

// "It assigns no combat damage this turn": it is dealt damage, but deals none. [CR 510.1a]
#[test]
fn no_combat_damage() {
    for (yes, life, there) in [(true, 25, true), (false, 20, false)] {
        let s = scene().battlefield(A, "Laccolith").battlefield(B, "Hill Giant");
        let mut s = s.start(A, PrecombatMain);
        s.attack(&["Laccolith"]).block(&[("Hill Giant", "Laccolith")]).pass().pass();
        s.answer(Answer::YesNo(yes)).to(PostcombatMain);
        assert_eq!(s.life(A), life);
        assert_eq!(s.names(B, Zone::Battlefield).contains(&"Hill Giant".into()), there);
        assert!(!s.names(A, Zone::Battlefield).contains(&"Laccolith".into()));
    }
}

// "If you don't cast it this way", and what is cast has to be like that. [CR 608.2g]
#[test]
fn whether_it_was_cast() {
    let start = |card: &str| {
        let s = scene().hand(A, card).graveyard(A, "Glimmer; Memnite").battlefield(A, "Island");
        s.start(A, PrecombatMain)
    };
    let mut s = start("Unlock");
    s.cast_at(A, "Unlock", "Glimmer").pass().pass();
    s.expects(A, Reason::CastNow).select(&["Glimmer"]);
    assert_eq!((s.stack(), s.life(A)), (vec!["Glimmer".to_string()], 20));
    let mut s = start("Unlock");
    s.cast_at(A, "Unlock", "Glimmer").pass().pass().select(&[]);
    assert_eq!((s.stack().len(), s.life(A)), (0, 23));
    // Not an instant, so nobody is asked.
    let mut s = start("Unlock");
    s.cast_at(A, "Unlock", "Memnite").resolve();
    assert_eq!(s.life(A), 23);
    let mut s = start("Buy It");
    s.cast_at(A, "Buy It", "Glimmer").pass().pass().select(&["Glimmer"]).pay();
    assert_eq!((s.stack(), s.life(A)), (vec!["Glimmer".to_string()], 21));
    assert!(s.tapped("Island"));
}

// "If you controlled a Dragon as you cast this spell", whatever has become of it. A copy wasn't
// cast. [CR 601.2i, 707.10]
#[test]
fn how_it_was_as_it_was_cast() {
    let s = scene().hand(A, "Scorn; Echo").battlefield(A, "Whelp").start(A, PrecombatMain);
    let mut s = s;
    s.cast(A, "Scorn").cast_at(A, "Echo", "Scorn").resolve();
    s.resolve();
    assert_eq!(s.life(A), 21);
    s.resolve();
    assert_eq!(s.life(A), 25);
    // Of the permanent that it became.
    for (board, life) in [("Whelp", 22), ("Memnite", 20)] {
        let mut s = scene().hand(A, "Orator").battlefield(A, board).start(A, PrecombatMain);
        s.cast(A, "Orator").resolve();
        while !s.stack().is_empty() {
            s.resolve();
        }
        assert_eq!(s.life(A), life);
    }
}

// "Spend this mana only on equip abilities." [CR 106.6]
#[test]
fn mana_for_one_keyword() {
    let s = scene().battlefield(A, "Forgery; Two Blade; Memnite").hand(A, "Glimmer");
    let mut s = s.start(A, PrecombatMain);
    s.activate("Forgery").choose(Choice::Mana(ManaType::Red));
    s.choose(Choice::Mana(ManaType::Red));
    assert!(!s.offers("Glimmer"));
    s.activate("Two Blade").target(&["Memnite"]).pay().resolve();
    assert!(s.game.object(s.permanent("Two Blade")).unwrap().attached.is_some());
}
// "Add two mana of different colors." [CR 106.1b]
#[test]
fn different_colors() {
    let mut s = scene().battlefield(A, "Vessel").start(A, PrecombatMain);
    s.activate("Vessel").choose(Choice::Mana(ManaType::Red)).expects(A, Reason::ManaColor);
    assert_eq!(s.options().len(), 4);
    assert!(!s.options().contains(&Choice::Mana(ManaType::Red)));
}
// "Equip {0}. Activate only once each turn." [CR 602.5b]
#[test]
fn equipping_once_each_turn() {
    let s = scene().battlefield(A, "Free Blade; Memnite; Hill Giant");
    let mut s = s.start(A, PrecombatMain);
    let blade = s.permanent("Free Blade");
    let can = |s: &Play| {
        s.options().iter().any(|c| matches!(c, Choice::Activate { obj, .. } if *obj == blade))
    };
    assert!(can(&s));
    s.activate("Free Blade").target(&["Memnite"]).resolve();
    assert!(!can(&s));
    s.to_turn(A, PrecombatMain);
    assert!(can(&s));
}
// "You may cast an instant spell from among them this turn." [CR 601.3]
#[test]
fn only_one_of_them() {
    let s = Scenario::new()
        .define(CARDS)
        .hand(A, "One Of Them")
        .library(A, "Zap; Glimmer; Memnite; 5 Island");
    let mut s = s.battlefield(A, "Island").start(A, PrecombatMain);
    s.cast(A, "One Of Them").resolve();
    assert!(s.offers("Zap") && s.offers("Glimmer") && !s.offers("Memnite"));
    s.cast(A, "Zap").resolve();
    assert!(!s.offers("Glimmer"));
}

// "If you would create one or more tokens, instead create that many tokens that are copies of
// this." [CR 614.1a, 707.2]
#[test]
fn copies_instead_of_tokens() {
    let mut s = scene().battlefield(A, "Mirror").hand(A, "Three Bears").start(A, PrecombatMain);
    s.cast(A, "Three Bears").resolve();
    assert_eq!(s.names(A, Zone::Battlefield).len(), 4);
    assert!(s.names(A, Zone::Battlefield).iter().all(|n| n.starts_with("Mirror")));
}
// "Enters as a Mutant in addition to its other types": a copy isn't one. [CR 611.2e, 707.2]
#[test]
fn what_is_gained_as_it_enters() {
    let s = scene().battlefield(A, "Biomancer").hand(A, "Memnite; Twin").battlefield(B, "Whelp");
    let mut s = s.hand(B, "Twin").start(A, PrecombatMain);
    s.cast(A, "Memnite").resolve();
    let mutant = |s: &Play, name: &str| {
        let c = s.game.chars(s.permanent(name));
        (c.has(Keyword::Flying), format!("{:?}", c.subtypes).contains("Mutant"))
    };
    assert_eq!(mutant(&s, "Memnite"), (true, true));
    s.to_turn(B, PrecombatMain);
    s.cast_at(B, "Twin", "Memnite").resolve();
    assert_eq!(mutant(&s, "Memnite#2"), (false, false));
}

// "Players can't pay life or sacrifice nonland permanents to cast spells or activate
// abilities": effects still make them. [CR 101.2, 118.3]
#[test]
fn what_cant_be_paid_with() {
    for (board, able) in [("Yasharn", false), ("Hill Giant", true)] {
        let s = scene().battlefield(A, "Altar; Pact").battlefield(B, board).hand(A, "Edict");
        let s = s.battlefield(A, "Memnite").library(A, "9 Island");
        let mut s = s.start(A, PrecombatMain);
        for name in ["Altar", "Pact"] {
            let it = s.permanent(name);
            let can = |c: &Choice| matches!(c, Choice::Activate { obj, .. } if *obj == it);
            assert_eq!(s.options().iter().any(can), able, "{name}");
        }
        s.cast(A, "Edict").resolve();
        assert_eq!(s.life(A), 19);
        assert!(!s.names(A, Zone::Battlefield).contains(&"Memnite".into()));
    }
}
// "As long as it hasn't dealt damage yet." [CR 120.2]
#[test]
fn until_it_deals_damage() {
    let mut s = scene().battlefield(A, "Guardian").start(A, PrecombatMain);
    let hexproof = |s: &Play| s.game.chars(s.permanent("Guardian")).has(Keyword::Hexproof);
    assert!(hexproof(&s));
    s.attack(&["Guardian"]).to(PostcombatMain);
    assert_eq!(s.life(B), 17);
    assert!(!hexproof(&s));
    s.to_turn(A, PrecombatMain);
    assert!(!hexproof(&s));
}
// "Choose two colors." [CR 607.2d]
#[test]
fn another_color() {
    let mut s = scene().hand(A, "Two Words").start(A, PrecombatMain);
    s.cast(A, "Two Words").pass().pass();
    let Kind::Choose { options, .. } = s.decision().kind.clone() else { panic!() };
    assert_eq!(options.len(), 5);
    s.answer(Answer::Choose(0));
    let Kind::Choose { options: left, .. } = s.decision().kind.clone() else { panic!() };
    assert_eq!(left, options[1..]);
}
