//! What the last single cards say of turns, of unspent mana, and of who may do what and when.

use Step::*;
use mtg_cards::scenario::*;

const CARDS: &str = r#"[
  (name: "Bear", types: [Creature], power: 2, toughness: 2),
  (name: "Gambit", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [ExtraTurn(rules: [Cant(what: PreventDamage())])])]),
  (name: "Again", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [ExtraTurn()])]),
  (name: "Mist", mana_cost: "{0}", types: [Instant], abilities: [Spell(effects: [
    Rules(rules: [Replace(would: Damage(), does: [Prevent(None)])])])]),
  (name: "Ping", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [AnyTarget])], effects: [Damage(to: Target(0), amount: N(1))])]),
  (name: "Yurlok", types: [Creature], power: 4, toughness: 4, abilities: [ManaBurns(Players)]),
  (name: "Vault", types: [Enchantment], abilities: [KeepsMana(who: You, kinds: [Green])]),
  (name: "Prism", types: [Enchantment], abilities: [KeepsMana(who: You, becomes: Colorless)]),
  (name: "Flood", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [AddManaTo(who: Players, mana: [Red, Green])])]),
  (name: "Brute", types: [Creature], power: 5, toughness: 4, abilities: [
    AsThoughHaste(what: [Type(Creature)], to: [Attack], whom: Opponents)]),
  (name: "Cruelty", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(targets: [(what: [Player]), (what: [Player, Not(Among(Target(0)))])], effects: [
      ControlNextTurn(who: Target(1), by: Target(0)), ControlNextTurn(who: Target(0), by: Target(1))])]),
  (name: "Scout", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [Act(act: Explore, what: Target(0))])]),
  (name: "Guide", types: [Enchantment], abilities: [
    Triggered(when: Does(act: Explore, who: You, what: [], to: [Type(Land)]),
      body: (effects: [GainLife(who: You, amount: N(1))])),
    Triggered(when: Does(act: Explore, who: You, what: [], to: [Not(Type(Land))]),
      body: (effects: [GainLife(who: You, amount: N(10))]))]),
  (name: "Thief", mana_cost: "{0}", types: [Instant], abilities: [Spell(effects: [
    Rules(rules: [Replace(would: CreateTokens(who: Opponents), does: [Under(You)])])])]),
  (name: "Procession", types: [Enchantment], abilities: [
    Replace(would: CreateTokens(who: You), does: [Amount(Times(2, TriggeringAmount))])]),
  (name: "Alarm", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [Create(token: Named(Treasure))])]),
  (name: "Still", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [Tap(Target(0)),
      Rules(rules: [Cant(what: UntapInStep([Among(Target(0))]))], until: AfterUntapsOf(Target(0), N(2)))])]),
  (name: "Theft", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [
      Lasting(what: Target(0), until: Forever, does: [Control(You)])])]),
  (name: "Ward", types: [Enchantment], abilities: [
    Triggered(when: Rolls(who: You, highest: true), body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Luck", types: [Enchantment], abilities: [
    Triggered(when: Rolls(who: You), together: true, body: (effects: [
      If(cond: Compare(TriggeringMost, Ge, N(10)), then: [GainLife(who: You, amount: N(5))])]))]),
  (name: "Roll", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [RollDice(sides: 20, count: N(3), plus: N(1), slot: "n")])]),
]"#;

fn scene() -> Scenario {
    Scenario::of(3).define(CARDS)
}

/// With libraries for some turns.
fn long() -> Scenario {
    [A, B, C].into_iter().fold(scene(), |s, p| s.library(p, "9 Forest"))
}

/// Everybody passes until something else is asked.
fn ask(s: &mut Play) -> &mut Play {
    while s.decision().reason == Reason::Priority {
        s.pass();
    }
    s
}

// Only in that turn, not in this one, nor in another extra turn. [CR 500.7, 611.2c, 615.12]
#[test]
fn a_rule_for_an_extra_turn() {
    let s = long().hand(A, "Gambit; Again; 3 Mist; 3 Ping").start(A, PrecombatMain);
    let mut s = s;
    let ping = |s: &mut Play| {
        s.cast(A, "Mist").resolve();
        s.cast_at(A, "Ping", "B").resolve();
        s.life(B)
    };
    s.cast(A, "Gambit").resolve();
    s.cast(A, "Again").resolve();
    assert_eq!(ping(&mut s), 20);
    // That of the spell that resolved last comes first.
    s.to(Upkeep);
    assert_eq!((s.game.turn().active, ping(&mut s)), (A, 20));
    s.to(Upkeep);
    assert_eq!((s.game.turn().active, ping(&mut s)), (A, 19));
    s.to(Upkeep);
    assert_eq!(s.game.turn().active, B);
}

// As much as was lost, once whatever says so. Mana that stays, or becomes other mana, isn't lost.
// [CR 106.4, 500.5, 119.3]
#[test]
fn unspent_mana_burns() {
    let s =
        scene().battlefield(A, "2 Yurlok; Vault").battlefield(B, "Prism").hand(A, "Flood; Flood");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Flood").resolve();
    s.cast(A, "Flood").resolve();
    assert_eq!((s.life(A), s.life(B), s.life(C)), (20, 20, 20));
    s.to(BeginCombat);
    assert_eq!((s.life(A), s.life(B), s.life(C)), (18, 20, 16));
    s.to(PostcombatMain);
    assert_eq!((s.life(A), s.life(B), s.life(C)), (18, 20, 16));
}

// Whom it can attack depends on who says so, and on nobody else. [CR 302.6, 508.1c, 609.4]
#[test]
fn as_though_it_had_haste_against_some() {
    for (whose, defenders) in [(A, vec![B, C]), (B, vec![C]), (C, vec![B])] {
        let bears = "Bear (sick); Bear (sick)";
        let s = scene().battlefield(whose, "Brute (sick)").battlefield(A, bears);
        let mut s = s.start(A, BeginCombat);
        s.to(DeclareAttackers);
        let Kind::Attack(p) = &s.decision().kind else { panic!() };
        let bears = p.pairs.iter().filter(|(o, _)| s.game.chars(*o).power == Some(2));
        let mut to: Vec<_> = bears.map(|(_, to)| *to).collect();
        to.dedup();
        to.truncate(defenders.len());
        assert_eq!(to, defenders.into_iter().map(Entity::from).collect::<Vec<_>>(), "{whose:?}");
        assert!(p.pairs.iter().all(|(_, to)| *to != whose.into()));
    }
}

// Each is controlled by the other, in the next turn that they take. [CR 724.1, 724.5]
#[test]
fn two_players_control_each_other() {
    let mut s = long().hand(A, "Cruelty").start(A, PrecombatMain);
    s.cast(A, "Cruelty").target(&["B"]).target(&["C"]).resolve();
    let decider = |s: &Play| (s.decision().player, s.decision().decider);
    s.to_turn(B, PrecombatMain);
    assert_eq!(decider(&s), (B, C));
    s.to_turn(C, PrecombatMain);
    assert_eq!(decider(&s), (C, B));
    s.to_turn(A, PrecombatMain);
    assert_eq!(decider(&s), (A, A));
}

// The card as it was revealed, wherever it is by then. There may be none. [CR 701.44a, 701.44c]
#[test]
fn what_was_explored() {
    for (top, life) in [("Forest", 21), ("Gambit", 30)] {
        let s = scene().battlefield(A, "Guide; Bear").library(A, top).hand(A, "Scout; Scout");
        let mut s = s.start(A, PrecombatMain);
        s.cast_at(A, "Scout", "Bear");
        match top {
            "Forest" => s.resolve(),
            _ => ask(&mut s).answer(Answer::YesNo(true)),
        };
        while !s.stack().is_empty() {
            s.pass();
        }
        assert_eq!(s.life(A), life);
        s.cast_at(A, "Scout", "Bear").resolve();
        assert!(s.stack().is_empty());
        assert_eq!(s.life(A), life);
    }
}

// It is their own token then, so what doubles tokens of the first player isn't asked. Two who say
// this take it from each other, each once. [CR 616.1b, 616.1f, 614.5]
#[test]
fn tokens_under_another_players_control() {
    let s = scene().battlefield(A, "Procession").hand(A, "Alarm").hand(B, "Thief").hand(C, "Thief");
    let mut one = s.start(A, PrecombatMain);
    let mut both = one.clone();
    let made = |s: &Play| [A, B, C].map(|p| s.names(p, Zone::Battlefield).len());
    one.priority(B).cast(B, "Thief").resolve();
    one.cast(A, "Alarm").resolve();
    assert_eq!(made(&one), [1, 1, 0]);
    both.priority(B).cast(B, "Thief").resolve();
    both.priority(C).cast(C, "Thief").resolve();
    // One of them, chosen by A, and then the other, as B would create it for C.
    ask(both.cast(A, "Alarm")).expects(A, Reason::Replacement);
    both.answer(Answer::Choose(0));
    let [a, b, c] = made(&both);
    assert_eq!((a, b + c), (1, 1));
}

// Untap steps of whoever controls it each time. [CR 502.3, 611.2a]
#[test]
fn two_untap_steps_of_its_controller() {
    let s = long().battlefield(B, "Bear").hand(A, "Still").hand(C, "Theft");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Still", "Bear").resolve();
    let tapped = |s: &Play| s.game.object(s.permanent("Bear")).is_some_and(|o| o.tapped);
    s.to_turn(B, Upkeep);
    assert!(tapped(&s));
    s.priority(C).cast_at(C, "Theft", "Bear").resolve();
    s.to_turn(C, Upkeep);
    assert!(tapped(&s));
    s.to_turn(B, Upkeep);
    assert!(tapped(&s));
    s.to_turn(C, Upkeep);
    assert!(!tapped(&s));
}

// The highest natural result is what a die shows, and any of several results can be high.
// [CR 603.2c, 706.2]
#[test]
fn results_of_several_dice() {
    for (dice, ward, luck) in
        [([20, 20, 5], 2, 5), ([19, 1, 2], 0, 5), ([8, 8, 8], 0, 0), ([9, 1, 1], 0, 5)]
    {
        let mut s = scene().battlefield(A, "Ward; Luck").hand(A, "Roll").start(A, PrecombatMain);
        s.dice(20, &dice);
        s.cast(A, "Roll").resolve();
        while !s.stack().is_empty() || s.decision().reason != Reason::Priority {
            match s.decision().reason {
                Reason::Priority => s.pass(),
                _ => s.answer(Answer::Choose(0)),
            };
        }
        assert_eq!(s.life(A), 20 + ward + luck, "{dice:?}");
    }
}
