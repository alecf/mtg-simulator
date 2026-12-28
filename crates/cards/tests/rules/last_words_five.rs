//! What the last single cards say of blocks that change, of whom creatures attack, and of what is
//! noted for something.

use Step::*;
use mtg_cards::scenario::*;

const CARDS: &str = r#"[
  (name: "Bear", types: [Creature], power: 2, toughness: 2),
  (name: "Wall", types: [Creature], power: 0, toughness: 9),
  (name: "Kill", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [Destroy(Target(0))])]),
  (name: "Pull", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature), Blocking])], effects: [Unblock(Target(0))])]),
  (name: "Turn", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [BecomeBlocked(Target(0))])]),
  (name: "Sprout", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature), Attacking])], effects: [
      Create(token: New(types: [Creature], subtypes: ["Saproling"], power: N(1), toughness: N(1)),
        combat: Some(Blocking(what: Some(Target(0)))))])]),
  (name: "Lure", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Player]), (what: [Attacking], min: N(0), max: N(9))], effects: [
      Reselect(what: Target(1), to: Target(0))])]),
  (name: "Veer", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Attacking])], effects: [Reselect(what: Target(0), players: true)])]),
  (name: "Jace", types: [Planeswalker], loyalty: 5),
  (name: "Sloth", types: [Enchantment], abilities: [BlockTapped([Type(Creature), ControlledBy(You)])]),
  (name: "Tactics", types: [Enchantment], abilities: [ChoosesCombat(who: Those(Players, [Player, ActivePlayer]), blocks: true)]),
  (name: "Formation", types: [Enchantment], abilities: [AssignsForAttackers]),
  (name: "Pass", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(targets: [(what: [Type(Creature)]), (what: [Player])], effects: [
      Lasting(what: Target(0), does: [Control(Target(1))], until: Forever)])]),
  (name: "Hot Potato", types: [Creature], power: 1, toughness: 1, abilities: [
    Triggered(when: GainsControl(who: You, what: [This]),
      body: (effects: [LoseLife(who: You, amount: N(3))]))]),
  (name: "Toll", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
    ForEach(what: Players, slot: "they", do: [ChooseNumber(who: Slot("they"), max: N(5), slot: "n"),
      Remember(slot: "paid", by: Slot("they"), value: Sum([NumberOf("paid", Slot("they")), Stored("n")])),
      Remember(slot: "paid", by: Slot("they"), value: Sum([NumberOf("paid", Slot("they")), Stored("n")]))]),
    GainLife(who: Opponents, amount: NumberOf("paid", You))])]),
  (name: "Diary", types: [Artifact], abilities: [
    Triggered(when: Casts(who: You, what: [Type(Creature)]), body: (effects: [
      ChooseWord(from: CreatureTypesOf(Triggering), other_than: ["type"], slot: "type"), LinkAlso("type"),
      GainLife(who: You, amount: WordsNoted("type", This))]))]),
  (name: "Elf Druid", mana_cost: "{0}", types: [Creature], subtypes: ["Elf", "Druid"], power: 1, toughness: 1),
  (name: "Elf", mana_cost: "{0}", types: [Creature], subtypes: ["Elf"], power: 1, toughness: 1),
  (name: "Modes", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(modes: (min: 0, max: 3, repeat: true, options: [
      (effects: [GainLife(who: You, amount: N(1))]), (effects: [GainLife(who: You, amount: N(1))])]))]),
  (name: "Riku", types: [Enchantment], abilities: [
    Triggered(when: Casts(who: You, what: [Where(Compare(ModesOf(Slot("candidate")), Ge, N(1)))]),
      body: (effects: [GainLife(who: You, amount: Times(10, ModesOf(Triggering)))]))]),
  (name: "Gift", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [NextSpell(who: Opponents, does: [Gain([Keyword(Lifelink)])])])]),
  (name: "Ping", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Player])], effects: [Damage(to: Target(0), amount: N(1))])]),
  (name: "Quarry", types: [Land], abilities: [
    Activated(cost: [Tap], body: (effects: [AddMana([Colorless])])),
    Activated(cost: [], body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Tyrant", types: [Creature], power: 2, toughness: 4, abilities: [
    Static(what: [This], does: [GainNonmana(All([Type(Land), ControlledBy(Opponents)]))])]),
  (name: "Ydwen Efreet", mana_cost: "{R}{R}{R}", types: [Creature], subtypes: ["Efreet"], power:
    3, toughness: 6, abilities: [Triggered(when: Blocks(what: [This]), body: (effects:
    [FlipCoin(slot: "won"), If(cond: Compare(Stored("won"), Lt, N(1)), then: [Unblock(This),
    Rules(rules: [Cant(what: Block(what: [Among(This)]))])])]))]),
  (name: "Risky Move", mana_cost: "{3}{R}{R}{R}", types: [Enchantment], abilities:
    [Triggered(when: Step(step: Upkeep, whose: Players), body: (effects: [Lasting(what: This, does:
    [Control(TriggeringPlayer)], until: Forever)])), Triggered(when: GainsControl(who: You, what:
    [This]), body: (effects: [Choose(from: [Type(Creature), ControlledBy(You)], slot: "it"),
    Choose(from: [Opponent], slot: "whom"), FlipCoin(slot: "won"), If(cond: Compare(Stored("won"),
    Lt, N(1)), then: [Lasting(what: Slot("it"), does: [Control(Slot("whom"))], until:
    Forever)])]))]),
]"#;

fn scene() -> Scenario {
    Scenario::of(3).define(CARDS)
}

/// Everybody passes until something else is asked.
fn ask(s: &mut Play) -> &mut Play {
    while s.decision().reason == Reason::Priority {
        s.pass();
    }
    s
}

// Only if nothing else has blocked it in this combat, whether that is still there or not.
// [CR 506.4, 509.1h]
#[test]
fn what_it_blocked_becomes_unblocked() {
    let fight = |blocks: &[(&str, &str)], first: Option<(&str, &str)>| {
        let s =
            scene().battlefield(A, "Bear").battlefield(B, "Wall; Elf").hand(A, "Pull; Turn; Kill");
        let mut s = s.start(A, BeginCombat);
        s.attack(&["Bear"]).block(blocks);
        if let Some((card, at)) = first {
            s.cast_at(A, card, at).resolve();
        }
        s.cast_at(A, "Pull", "Wall").resolve();
        s.to(EndCombat);
        s.life(B)
    };
    let one = [("Wall", "Bear")];
    let two = [("Wall", "Bear"), ("Elf", "Bear")];
    assert_eq!(fight(&one, None), 18);
    // It was blocked, so nothing became blocked.
    assert_eq!(fight(&one, Some(("Turn", "Bear"))), 18);
    assert_eq!(fight(&two, None), 20);
    assert_eq!(fight(&two, Some(("Kill", "Elf"))), 20);

    // An effect said that it's blocked before the creature came.
    for (turn, life) in [(false, 18), (true, 20)] {
        let s = scene().battlefield(A, "Bear").hand(A, "Pull; Turn").hand(B, "Sprout");
        let mut s = s.start(A, BeginCombat);
        s.attack(&["Bear"]).to(DeclareBlockers);
        if turn {
            s.cast_at(A, "Turn", "Bear").resolve();
        }
        s.priority(B).cast_at(B, "Sprout", "Bear").resolve();
        s.cast_at(A, "Pull", "Saproling Token").resolve().to(EndCombat);
        assert_eq!(s.life(B), life, "{turn}");
    }
}

// Without a choice, and only a player if it says so. [CR 508.7, 508.7a, 508.7c]
#[test]
fn who_is_attacked_instead() {
    let s = scene().battlefield(A, "2 Bear").battlefield(C, "Jace").hand(A, "Lure; Veer");
    let mut s = s.start(A, BeginCombat);
    s.attack_at(&[("Bear", "B"), ("Bear#2", "B")]);
    s.cast(A, "Lure").target(&["C"]).target(&["Bear", "Bear#2"]).resolve();
    ask(s.cast_at(A, "Veer", "Bear")).expects(A, Reason::AttackWhat);
    assert_eq!(s.candidates(), ["B", "C"]);
    s.select(&["B"]).to(EndCombat);
    assert_eq!((s.life(B), s.life(C)), (18, 18));
}

// Those of its controller only, and nothing else about blocking changes. [CR 509.1a, 609.4]
#[test]
fn tapped_creatures_that_block() {
    let s = scene().battlefield(A, "Bear").battlefield(B, "Sloth; Wall (tapped)");
    let s = s.battlefield(C, "Elf (tapped)");
    let s = s.start(A, BeginCombat);
    let mut one = s.clone();
    assert_eq!(one.attack_at(&[("Bear", "B")]).can_block("Wall"), ["Bear"]);
    let mut other = s;
    assert!(other.attack_at(&[("Bear", "C")]).can_block("Elf").is_empty());
}

// The attacking player declares them, whoever's effect it is. [CR 509.1]
#[test]
fn the_attacker_arranges_blocks() {
    for active in [A, B] {
        let s = scene().battlefield(C, "Tactics").battlefield(active, "Bear");
        let other = if active == A { B } else { C };
        let mut s = s.battlefield(other, "Wall").start(active, BeginCombat);
        s.attack(&["Bear"]);
        while s.decision().reason != Reason::Blockers {
            s.pass();
        }
        assert_eq!((s.decision().player, s.decision().decider), (other, active));
    }
}

// Only for creatures that attack the player, not somebody else or a planeswalker. [CR 510.1c]
#[test]
fn the_one_who_is_attacked_divides_damage() {
    for (whose, by) in [(B, B), (C, A)] {
        let s = scene()
            .battlefield(whose, "Formation")
            .battlefield(A, "Bear")
            .battlefield(B, "Wall; Elf");
        let mut s = s.start(A, BeginCombat);
        s.attack_at(&[("Bear", "B")]).block(&[("Wall", "Bear"), ("Elf", "Bear")]);
        while s.decision().reason != Reason::CombatDamage {
            s.pass();
        }
        assert_eq!(s.decision().player, by);
    }
}

// Not as it enters, and for whoever has it then. [CR 603.2]
#[test]
fn control_of_it_is_gained_from_another_player() {
    let s = scene().battlefield(A, "Hot Potato").hand(A, "Pass; Pass").start(A, PrecombatMain);
    let mut s = s;
    s.cast(A, "Pass").target(&["Hot Potato"]).target(&["A"]).resolve();
    assert_eq!((s.life(A), s.stack().len()), (20, 0));
    s.cast(A, "Pass").target(&["Hot Potato"]).target(&["C"]).resolve().resolve();
    assert_eq!((s.life(A), s.life(B), s.life(C)), (20, 20, 17));
}

// Each player has a number of their own. [CR 107.1c, 608.2c]
#[test]
fn a_number_for_each_player() {
    let mut s = scene().hand(A, "Toll").start(A, PrecombatMain);
    ask(s.cast(A, "Toll"));
    for (p, n) in [(A, 2), (B, 5), (C, 1)] {
        s.expects(p, Reason::Amount).answer(Answer::Number(n));
    }
    assert_eq!((s.life(A), s.life(B), s.life(C)), (20, 24, 24));
}

// Each type once. If all have been noted, nothing is. [CR 607.2d, 608.2d]
#[test]
fn creature_types_that_were_noted() {
    let s = scene().battlefield(A, "Diary").hand(A, "Elf Druid; Elf; Elf Druid; Bear");
    let mut s = s.start(A, PrecombatMain);
    ask(s.cast(A, "Elf Druid")).word(A, "Elf");
    assert_eq!(s.life(A), 21);
    s.resolve().cast(A, "Elf").resolve();
    assert_eq!(s.life(A), 22);
    ask(s.resolve().cast(A, "Elf Druid")).word(A, "Druid");
    assert_eq!(s.life(A), 24);
}

// The same mode twice counts twice, and without a mode it isn't at least one. [CR 700.2, 700.2d]
#[test]
fn how_many_modes_were_chosen() {
    let mut s = scene().battlefield(A, "Riku").hand(A, "Modes; Ping").start(A, PrecombatMain);
    s.begin_cast(A, "Modes").mode(0).mode(0).mode(1).pay().resolve();
    assert_eq!(s.life(A), 50);
    s.resolve().cast_at(A, "Ping", "B").resolve();
    assert_eq!((s.life(A), s.life(B)), (53, 19));
}

// The next one of each of them, not of who says so. [CR 611.2f]
#[test]
fn the_next_spell_of_another_player() {
    let s = scene().hand(A, "Gift; Ping").hand(B, "Ping; Ping").start(A, PrecombatMain);
    let mut s = s;
    s.cast(A, "Gift").resolve();
    s.cast_at(A, "Ping", "C").resolve();
    assert_eq!(s.life(A), 20);
    s.priority(B).cast_at(B, "Ping", "C").resolve();
    assert_eq!((s.life(B), s.life(C)), (21, 18));
    s.priority(B).cast_at(B, "Ping", "C").resolve();
    assert_eq!((s.life(B), s.life(C)), (21, 17));
}

// [CR 605.1a, 607.5]
#[test]
fn all_activated_abilities_but_mana_abilities() {
    let s = scene().battlefield(A, "Tyrant").battlefield(B, "Quarry").start(A, PrecombatMain);
    let mut s = s;
    let tyrant = s.permanent("Tyrant");
    assert_eq!(s.game.chars(tyrant).abilities.len(), 2);
    s.activate("Tyrant").resolve();
    assert_eq!(s.life(A), 21);
}

// If the flip is lost, what it blocked is unblocked, and it can't block again. [CR 705.2, 509.1h]
#[test]
fn a_coin_for_a_blocker() {
    for (won, life, there) in [(true, 20, 1), (false, 18, 2)] {
        let s = scene().battlefield(A, "Bear").battlefield(B, "Ydwen Efreet").hand(A, "Pull");
        let mut s = s.start(A, BeginCombat);
        s.coins(&[won]);
        s.attack(&["Bear"]).block(&[("Ydwen Efreet", "Bear")]).to(EndCombat);
        let left = s.names(A, Zone::Battlefield).len() + s.names(B, Zone::Battlefield).len();
        assert_eq!((s.life(B), left), (life, there), "{won}");
    }
}

// Whoever has it from another player chooses, and loses the creature with the flip. [CR 705.2]
#[test]
fn a_coin_for_a_creature() {
    for won in [true, false] {
        let s = scene().battlefield(A, "Risky Move").battlefield(B, "Bear; Elf").library(B, "Bear");
        let mut s = s.start(A, PrecombatMain);
        s.coins(&[won]);
        s.to_turn(B, Upkeep);
        ask(&mut s).select(&["Bear"]);
        ask(&mut s).select(&["C"]);
        assert_eq!(s.names(C, Zone::Battlefield).len(), usize::from(!won));
        assert!(s.names(B, Zone::Battlefield).contains(&"Risky Move".to_string()));
    }
}
