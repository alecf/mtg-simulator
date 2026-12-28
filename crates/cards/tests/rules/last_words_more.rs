//! More of what the last single cards ask for: what a spell or an ability causes, what is so for
//! each of several, and what matters only on the stack or as a spell is cast.

use Step::*;
use mtg_cards::scenario::*;

const CARDS: &str = r#"[
  (name: "Bear", types: [Creature], power: 2, toughness: 2),
  (name: "Wall", types: [Creature], power: 0, toughness: 4, abilities: [Keyword(Defender)]),
  (name: "Brute", types: [Creature], power: 4, toughness: 1),
  (name: "Saint", types: [Creature], power: 2, toughness: 2, abilities: [Keyword(Lifelink)]),
  (name: "Hidden", mana_cost: "{2}", types: [Creature], power: 3, toughness: 3, abilities: [
    Morph(cost: [Mana("{0}")])]),
  (name: "Bless", mana_cost: "{0}", color_indicator: [White], types: [Instant], abilities: [
    Spell(targets: [(what: [Player])], effects: [GainLife(who: Target(0), amount: N(3))])]),
  (name: "Dim Bless", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Player])], effects: [GainLife(who: Target(0), amount: N(3))])]),
  (name: "Altar", types: [Artifact], abilities: [
    Activated(cost: [], body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Ping", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [AnyTarget])], effects: [Damage(to: Target(0), amount: N(1))])]),
  (name: "Twist", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [Tap(Target(0))])]),
  (name: "Straighten", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [Untap(Target(0))])]),
  (name: "Unmask", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [TurnFaceUp(Target(0))])]),
  (name: "Study", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Player])], effects: [Draw(who: Target(0), count: N(2))])]),
  (name: "Light the Fuse", mana_cost: "{0}", types: [Instant], abilities: [Spell(effects: [
    PutCounters(kind: "fuse", on: All([Type(Creature)]), count: N(2))])]),
  (name: "Deny", mana_cost: "{1}", types: [Instant], abilities: [
    Spell(targets: [(what: [In(Stack), Spell])], effects: [Counter(Target(0))])]),
  (name: "Swap", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [In(Stack), Spell])], effects: [
      ChangeTargets(what: Target(0), how: New, by: Controller(Target(0)))])]),
  (name: "Sun Spark", types: [Enchantment], abilities: [
    Triggered(when: GainsLife(who: You, by: [Spell, Color(White)]),
      body: (effects: [Damage(to: Opponents, amount: N(1))]))]),
  (name: "Gore", types: [Enchantment], abilities: [
    Replace(would: GainLife(who: Players, by_own: true), does: [
      Do([LoseLife(who: TriggeringPlayer, amount: TriggeringAmount)])])]),
  (name: "Dread", types: [Enchantment], abilities: [
    Triggered(when: TurnedFaceUp(what: [], who: You), body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Squad", types: [Enchantment], abilities: [
    Triggered(when: StateOf([Type(Creature), Where(Compare(Counters("fuse", Slot("candidate")), Ge, N(2)))]),
      body: (effects: [RemoveCounters(kind: "fuse", from: Triggering),
        Damage(to: Controller(Triggering), amount: N(1))]))]),
  (name: "Torch", mana_cost: "{0}", types: [Sorcery], abilities: [
    CostChange(of: Spells(what: [Targets([This])]), by: More([Mana("{2}")]), on_stack: true),
    Spell(targets: [(what: [AnyTarget])], effects: [Damage(to: Target(0), amount: N(2))])]),
  (name: "Eclipse", types: [Enchantment], abilities: [Static(what: [Type(Land)], does: [LoseButMana])]),
  (name: "Forge", types: [Land], abilities: [
    Activated(cost: [Tap], body: (effects: [AddMana([Red])])),
    Activated(cost: [], body: (effects: [Damage(to: Opponents, amount: N(1))]))]),
  (name: "Leash", mana_cost: "{0}", types: [Enchantment], subtypes: ["Aura"], abilities: [
    Enchant([Type(Creature)]), EnchantAsCast([Not(Untapped)]),
    Static(what: [Among(Host(This))], does: [Control(You)])]),
  (name: "Titan", types: [Enchantment], abilities: [LethalByPower([Type(Creature), ControlledBy(You)])]),
  (name: "Trap", types: [Enchantment], abilities: [RevealsDrawn(Opponents),
    Triggered(when: Draws(who: Opponents, what: [Named("Bear")]),
      body: (effects: [Damage(to: TriggeringPlayer, amount: N(1))]))]),
  (name: "Witch", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [Destroy(All([Type(Creature), Untapped, Not(Attacked), CouldAttack]))])]),
  (name: "Pebble", types: [Artifact]),
  (name: "Stone", mana_cost: "{0}", types: [Artifact]),
  (name: "Song", types: [Enchantment], abilities: [
    Static(what: [Type(Artifact), Not(Type(Creature))], does: [
      CardTypes(types: [Creature], keep: true), Base(power: N(3), toughness: N(3))]),
    Replace(would: Move(what: [This], from: Battlefield), does: [Also([Rules(rules: [
      Static(what: [Type(Artifact), Not(Type(Creature))], does: [
        CardTypes(types: [Creature], keep: true), Base(power: N(3), toughness: N(3))])])])])]),
  (name: "Hush", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Enchantment)])], effects: [Destroy(Target(0))])]),
]"#;

fn scene() -> Scenario {
    Scenario::of(3).define(CARDS)
}

// Not damage dealt in combat, nor a spell of another color. [CR 119.9, 608.2c]
#[test]
fn a_spell_causes_life_to_be_gained() {
    for (spell, life) in [("Bless", 19), ("Dim Bless", 20)] {
        let mut s =
            scene().battlefield(A, "Sun Spark; Altar").hand(A, spell).start(A, PrecombatMain);
        s.cast_at(A, spell, "A").resolve();
        while !s.stack().is_empty() {
            s.pass();
        }
        assert_eq!((s.life(A), s.life(B), s.life(C)), (23, life, life), "{spell}");
        s.activate("Altar").resolve();
        assert_eq!((s.life(A), s.life(B)), (24, life));
    }
}

// Only the controller of what causes it loses the life. [CR 614.1a, 119.3]
#[test]
fn life_from_ones_own_spells() {
    let s = scene().battlefield(C, "Gore").battlefield(A, "Altar; Saint").hand(A, "2 Bless");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Bless", "A").resolve();
    assert_eq!(s.life(A), 17);
    s.cast_at(A, "Bless", "B").resolve();
    assert_eq!(s.life(B), 23);
    s.activate("Altar").resolve();
    assert_eq!(s.life(A), 16);
    s.to(DeclareAttackers).attack_at(&[("Saint", "B")]).to(PostcombatMain);
    assert_eq!((s.life(A), s.life(B)), (18, 21));
}

// With a special action, or with an effect; whoever controls the permanent. [CR 708.8, 116.2b]
#[test]
fn whoever_turns_it_face_up() {
    for (who, gained) in [(A, 1), (B, 0)] {
        let s = scene().battlefield(A, "Dread; 3 Plains").hand(A, "Hidden").hand(who, "Unmask");
        let mut s = s.start(A, PrecombatMain);
        s.cast_face_down(A, "Hidden").pay().resolve();
        // The only creature there.
        s.priority(who).cast(who, "Unmask");
        let Kind::Select { from, .. } = s.decision().kind.clone() else { panic!("no target") };
        s.answer(Answer::Select(from)).resolve();
        while !s.stack().is_empty() {
            s.pass();
        }
        assert_eq!(s.life(A), 20 + gained);
    }
}

// Each of them triggers it, once until that has resolved. [CR 603.8]
#[test]
fn a_state_of_each_of_them() {
    let s = scene().battlefield(A, "Squad; Bear").battlefield(B, "Wall").battlefield(C, "Brute");
    let mut s = s.hand(A, "Light the Fuse").start(A, PrecombatMain);
    s.cast(A, "Light the Fuse").resolve();
    let mut seen = 0;
    while !s.stack().is_empty() || s.decision().reason != Reason::Priority {
        seen = seen.max(s.stack().len());
        match s.decision().reason {
            Reason::TriggerOrder => s.answer(Answer::Choose(0)),
            _ => s.pass(),
        };
    }
    assert_eq!(seen, 3);
    assert_eq!((s.life(A), s.life(B), s.life(C)), (19, 19, 19));
}

// [CR 113.6b, 601.2f]
#[test]
fn dearer_while_it_is_on_the_stack() {
    for (spell, left) in [("Torch", 0), ("Ping", 2)] {
        let s = scene().hand(A, spell).battlefield(B, "3 Island").hand(B, "Deny");
        let mut s = s.start(A, PrecombatMain);
        s.cast_at(A, spell, "C").priority(B).cast_at(B, "Deny", spell);
        let islands = s.game.battlefield().iter().filter(|o| s.name(**o) == "Island");
        let untapped = islands.filter(|o| !s.game.object(**o).unwrap().tapped).count();
        assert_eq!(untapped, left, "{spell}");
        s.resolve();
        assert_eq!(s.life(C), 20);
    }
}

// [CR 605.1a, 613.1f]
#[test]
fn nothing_but_mana_abilities() {
    let mut s = scene().battlefield(A, "Forge").start(A, PrecombatMain);
    s.activate("Forge");
    let s = scene().battlefield(A, "Forge").battlefield(B, "Eclipse").start(A, PrecombatMain);
    let forge = s.permanent("Forge");
    let has = &s.game.chars(forge).abilities;
    assert_eq!(has.len(), 1);
}

// Neither when it resolves nor when a permanent becomes tapped later. [CR 303.4a, 601.2c, 608.3b]
#[test]
fn what_can_be_chosen_as_it_is_cast() {
    let s = scene().battlefield(B, "Bear (tapped); Wall").hand(A, "Leash").hand(B, "Straighten");
    let mut s = s.start(A, PrecombatMain);
    s.begin_cast(A, "Leash");
    assert_eq!(s.candidates(), ["Bear"]);
    s.target(&["Bear"]).priority(B).cast_at(B, "Straighten", "Bear").resolve().resolve();
    assert_eq!(s.game.object(s.permanent("Bear")).unwrap().controller, Some(A));
    let s = scene().battlefield(B, "Wall").hand(A, "Leash").start(A, PrecombatMain);
    assert!(!s.offers("Leash"));
}

// At least 1, and only for those of its controller. [CR 704.5g, 120.4a]
#[test]
fn lethal_by_power() {
    let s = scene().battlefield(A, "Titan; Brute; Wall").battlefield(B, "Bear; Wall");
    let mut s = s.hand(A, "9 Ping").start(A, PrecombatMain);
    for left in [2, 2, 2, 1] {
        assert_eq!(s.names(A, Zone::Battlefield).iter().filter(|n| *n != "Titan").count(), 2);
        s.cast_at(A, "Ping", "Brute").resolve();
        assert_eq!(s.names(A, Zone::Battlefield).iter().filter(|n| *n != "Titan").count(), left);
    }
}

// Whoever controls the spell chooses. [CR 115.7d]
#[test]
fn new_targets_chosen_by_its_controller() {
    let mut s = scene().hand(A, "Ping").hand(B, "Swap").start(A, PrecombatMain);
    s.cast_at(A, "Ping", "B").priority(B).cast_at(B, "Swap", "Ping").pass().pass().pass();
    assert_eq!(s.decision().player, A);
}

// Each card by itself, and everybody sees it. [CR 121.2, 121.9, 701.20a]
#[test]
fn a_card_like_this_is_drawn() {
    let s = scene().battlefield(A, "Trap").hand(A, "2 Study").library(B, "Bear; Wall; Bear");
    let mut s = s.library(A, "2 Bear").start(A, PrecombatMain);
    for (who, life) in [("B", 19), ("A", 19)] {
        s.cast_at(A, "Study", who).resolve();

        while !s.stack().is_empty() {
            s.pass();
        }
        assert_eq!((s.life(A), s.life(B)), (20, life));
    }
}

// Defender, summoning sickness, and what was tapped as attackers were declared. [CR 508.1a, 508.1c]
#[test]
fn what_could_have_attacked() {
    let s = scene()
        .battlefield(A, "Bear; Wall; Brute (tapped); Saint (sick)")
        .hand(A, "Witch; Straighten");
    let mut s = s.start(A, PrecombatMain);
    s.to(PostcombatMain).cast_at(A, "Straighten", "Brute").resolve();
    s.cast(A, "Witch").resolve();
    let mut left = s.names(A, Zone::Battlefield);
    left.sort();
    assert_eq!(left, ["Brute", "Saint", "Wall"]);
}

// The effect goes on until the end of the turn, also for what enters later. [CR 611.2a, 613.1]
#[test]
fn a_static_ability_that_goes_on() {
    let s = scene().battlefield(A, "Song; Pebble").hand(A, "Hush; Stone");
    let mut s = s.start(A, PrecombatMain);
    let size = |s: &Play, name: &str| s.game.chars(s.permanent(name)).power;
    assert_eq!(size(&s, "Pebble"), Some(3));
    s.cast_at(A, "Hush", "Song").resolve();
    assert_eq!(size(&s, "Pebble"), Some(3));
    s.cast(A, "Stone").resolve();
    assert_eq!(size(&s, "Stone"), Some(3));
    s.to_turn(B, Upkeep);
    assert_eq!((size(&s, "Pebble"), size(&s, "Stone")), (None, None));
}
