//! Costs that X or a number decides about, abilities in exile, what is dealt at once, places in a
//! library, and a few small questions about permanents.

use Step::*;
use mtg_cards::scenario::*;

const CARDS: &str = r#"[
  // Costs.
  (name: "Vigor", mana_cost: "{5}", types: [Instant], abilities: [
    AlternativeCost(cost: [ChooseOpponent("who"), GainLife(who: Slot("who"), amount: N(3))]),
    Spell(effects: [LoseLife(who: You, amount: N(1))])]),
  (name: "Broodship", types: [Artifact], abilities: [
    MayPlayFrom(from: Graveyard, what: [Type(Creature)], once: true, plus: [Life(N(2))])]),
  (name: "Newt", mana_cost: "{0}", types: [Creature], power: 1, toughness: 1),
  (name: "Eft", mana_cost: "{0}", types: [Creature], power: 1, toughness: 1),
  (name: "Heavy Blade", mana_cost: "{2}", types: [Artifact], subtypes: ["Equipment"], abilities: [
    Named(word: Equip, cost: [Generic(ManaValue(This))])]),
  (name: "By Weight", types: [Enchantment], abilities: [
    MayPayFor(who: You, what: [Type(Creature)], from: [Hand], cost: [Generic(ManaValue(This))])]),
  (name: "Green Bear", mana_cost: "{1}{G}", types: [Creature], power: 2, toughness: 2),
  (name: "Shoal", mana_cost: "{X}{G}{G}", types: [Instant], abilities: [
    AlternativeCost(cost: [Exile(what: [Color(Green), In(Hand), Other, ManaValue(Eq, X)])]),
    Spell(effects: [GainLife(who: You, amount: X)])]),
  (name: "Distortion", types: [Artifact], abilities: [
    Activated(cost: [Discard(what: [ManaValue(Eq, X)])], body: (effects: [GainLife(who: You, amount: X)]))]),
  (name: "Soil", types: [Enchantment], abilities: [
    Activated(cost: [Exile(what: [Type(Creature), In(Graveyard)], count: N(2), together: [SamePlayer])],
      body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Nils", types: [Creature], power: 1, toughness: 1, abilities: [
    AttackCost(whom: You, what: [HasCounter(Some("+1/+1"))],
      cost: [Generic(Counters("+1/+1", Slot("it")))])]),
  // Where they work, and lands that cost nothing.
  (name: "Torrent", types: [Creature], power: 1, toughness: 1, abilities: [
    Activated(zone: Exile, cost: [Life(N(1))], body: (effects: [Move(what: This, to: Battlefield, tapped: true)]))]),
  (name: "Gift", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Move(what: Top(), to: Exile, slot: "it"),
      Rules(rules: [MayPlay(what: Slot("it"), paying: Some([]))], until: EndOfTurn)])]),
  // The chosen color.
  (name: "Second Sun", mana_cost: "{0}", types: [Artifact], abilities: [
    Replace(would: Enter(), does: [Also([ChooseWord(from: Any(Color), slot: "color"), Link("color")])]),
    Triggered(when: TappedForMana(what: [Type(Land)], kind: Some(Green)), only_if: Chose("color", "Green"),
      body: (effects: [GainLife(who: You, amount: N(1))]))]),
  // Faces.
  (name: "Pupil", types: [Creature], power: 1, toughness: 1, other: Back(
    name: "Master", types: [Planeswalker], loyalty: 4)),
  // Damage and scrying.
  (name: "Overflow", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [
      Damage(source: This, to: Target(0), amount: N(5), excess_to: Some(Controller(Target(0))), excess: Some("over")),
      GainLife(who: You, amount: Stored("over"))])]),
  (name: "Bystander", types: [Creature], power: 0, toughness: 9, abilities: [
    Triggered(when: Damage(source: [], to: [This]), together: true, least: 3, body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Watcher", types: [Creature], power: 1, toughness: 1, abilities: [
    Triggered(when: Does(act: Scry, who: You), body: (effects: [GainLife(who: You, amount: TriggeringAmount)]))]),
  (name: "Look", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [Act(act: Scry, count: N(3))])]),
  // Places in a library.
  (name: "Cellar", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Move(what: Bottom(count: N(2)), to: Hand)])]),
  (name: "Absent", mana_cost: "{X}", types: [Sorcery], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [Move(what: Target(0), to: Library, beneath: X)])]),
  // Small questions.
  (name: "Ahau", types: [Enchantment], abilities: [
    Triggered(when: Step(step: BeginCombat, whose: You), body: (effects: [
      GainLife(who: You, amount: BasePower(All([Type(Creature)])))]))]),
  (name: "Key", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [LoseLife(who: You, amount: Count(All([Type(Artifact), HasManaAbility])))])]),
  (name: "Total", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [LoseLife(who: You, amount: Count(All([Type(Creature), NewlyControlled])))])]),
  (name: "Rock", types: [Artifact], abilities: [
    Activated(cost: [Tap], body: (effects: [AddManaOf(choices: These([Green]))]))]),
  (name: "Dasher", types: [Creature], power: 1, toughness: 1, abilities: [Keyword(Haste)]),
  (name: "Tempest", mana_cost: "{1}", types: [Sorcery], abilities: [
    Spell(effects: [GainLife(who: You, amount: HowMuch(when: Casts(who: You, what: [Other])))])]),
  (name: "No Walls", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [ChooseWord(from: Any(CreatureType), except: [Subtype("Wall")], slot: "type")])]),
  // Until it is cast from exile.
  (name: "Outlaw", mana_cost: "{1}", types: [Creature], power: 1, toughness: 1, abilities: [
    Activated(zone: Hand, cost: [Exile(what: [This, In(Hand)])], body: (
      targets: [(what: [Type(Creature)])], effects: [
        Lasting(what: Target(0), does: [Boost(power: N(3), toughness: N(0))], until: CastFromExile(Now(This))),
        Rules(rules: [MayPlay(what: Now(This))], until: Forever)]))]),
  // Dice, and a spell that can't be copied.
  (name: "Dice", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [RollDice(sides: 6, count: N(3), slot: "roll"),
      GainLife(who: You, amount: Rolled("roll", Even)), LoseLife(who: Opponents, amount: Rolled("roll", Is(Eq, 6)))])]),
  (name: "Single", mana_cost: "{0}", types: [Instant], abilities: [
    Cant(what: BeCopied([This])), Spell(effects: [GainLife(who: You, amount: N(1))])]),
  (name: "Common", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [GainLife(who: You, amount: N(1))])]),
  (name: "Fork", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [In(Stack), Spell])], effects: [Copy(what: Target(0))])]),
]"#;

fn scene() -> Scenario {
    Scenario::new().define(CARDS)
}
fn power(s: &Play, name: &str) -> i32 {
    s.game.chars(s.permanent(name)).power.unwrap()
}

// "You may have an opponent gain 3 life rather than pay this spell's mana cost."
// [CR 118.9, 601.2h]
#[test]
fn an_opponent_gains_life_as_a_cost() {
    let mut s = scene().hand(A, "Vigor").start(A, PrecombatMain);
    s.cast(A, "Vigor");
    assert_eq!(s.life(B), 23);
}
// "Once during each of your turns, you may cast a creature spell from your graveyard by paying 2
// life in addition to paying its other costs." [CR 601.3, 118.8]
#[test]
fn a_permission_with_another_cost_is_used_up() {
    let s = scene().battlefield(A, "Broodship").graveyard(A, "Newt; Eft");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Newt").resolve();
    assert_eq!(s.life(A), 18);
    assert!(!s.offers("Eft"));
}
// "Equip {X}, where X is its mana value." [CR 118.4, 602.2b]
#[test]
fn an_ability_that_costs_as_much_as_a_number() {
    for (lands, can) in [(1, false), (2, true)] {
        let board = format!("{lands} Forest; Heavy Blade; Memnite");
        let s = scene().battlefield(A, &board).start(A, PrecombatMain);
        assert_eq!(s.can_activate("Heavy Blade"), can);
    }
}
// "You may pay {X} rather than pay the mana cost, where X is that spell's mana value."
// [CR 118.9]
#[test]
fn as_much_as_its_mana_value() {
    for (board, can) in [("2 Island", false), ("2 Island; By Weight", true)] {
        let s = scene().battlefield(A, board).hand(A, "Green Bear").start(A, PrecombatMain);
        assert_eq!(s.offers("Green Bear"), can, "{board}");
    }
}
// "You may exile a green card with mana value X from your hand rather than pay this spell's mana
// cost." [CR 107.3a, 118.9, 601.2b]
#[test]
fn x_says_what_to_exile() {
    let s = scene().hand(A, "Shoal; Heavy Blade").start(A, PrecombatMain);
    assert!(!s.offers("Shoal"), "nothing green");
    let mut s = scene().hand(A, "Shoal; Green Bear").start(A, PrecombatMain);
    s.begin_cast(A, "Shoal").x(2).resolve();
    assert_eq!((s.life(A), s.names(A, Zone::Exile)), (22, vec!["Green Bear".to_string()]));
}
// The same for an ability. [CR 107.3a, 602.2b]
#[test]
fn x_says_what_to_discard() {
    let s = scene().battlefield(A, "Distortion").hand(A, "Green Bear; Outlaw");
    let mut s = s.start(A, PrecombatMain);
    s.activate("Distortion");
    let range = s.decision().kind.clone();
    assert!(matches!(range, Kind::Number { min: 1, max: 2 }), "{range:?}");
    s.x(1).resolve();
    assert_eq!((s.life(A), s.names(A, Zone::Graveyard)), (21, vec!["Outlaw".to_string()]));
}
// "Exile two creature cards from a single graveyard." [CR 601.2h, 118.3]
#[test]
fn cards_from_one_graveyard() {
    let s = scene().battlefield(A, "Soil").graveyard(A, "Newt").graveyard(B, "Eft");
    assert!(!s.start(A, PrecombatMain).can_activate("Soil"));
    let s = scene().battlefield(A, "Soil").graveyard(A, "Newt; Memnite");
    let mut s = s.graveyard(B, "Eft").start(A, PrecombatMain);
    s.activate("Soil").resolve();
    assert_eq!((s.life(A), s.names(B, Zone::Graveyard).len()), (21, 1));
    let s = scene().battlefield(A, "Soil").graveyard(A, "Newt; Memnite");
    let mut s = s.graveyard(B, "Eft; Outlaw").start(A, PrecombatMain);
    s.activate("Soil").select(&["Eft"]).resolve();
    assert_eq!(s.names(A, Zone::Graveyard).len(), 2);
    assert!(s.names(B, Zone::Graveyard).is_empty());
}
// "Can't attack you unless its controller pays {X}, where X is the number of counters on that
// creature." [CR 508.1h]
#[test]
fn each_attacker_costs_its_own() {
    for (lands, can) in [(1, false), (2, true)] {
        let board = format!("{lands} Forest; Hill Giant (2 +1/+1)");
        let s = scene().battlefield(A, &board).battlefield(B, "Nils");
        let s = s.start(A, PrecombatMain);
        assert_eq!(!s.can_attack().is_empty(), can);
    }
}

// An ability that works in exile. [CR 113.6b, 602.2]
#[test]
fn an_ability_in_exile() {
    let mut s = scene().exile(A, "Torrent").exile(B, "Torrent").start(A, PrecombatMain);
    let own =
        |s: &Play| s.options().iter().filter(|c| matches!(c, Choice::Activate { .. })).count();
    assert_eq!(own(&s), 1);
    let it = s.options().into_iter().find(|c| matches!(c, Choice::Activate { .. })).unwrap();
    s.choose(it).resolve();
    assert!(s.tapped("Torrent"));
}
// "You may play that card without paying its mana cost." [CR 305.1, 118.9]
#[test]
fn a_land_that_is_played_for_nothing() {
    let mut s = scene().hand(A, "Gift").library(A, "Forest").start(A, PrecombatMain);
    s.cast(A, "Gift").resolve();
    s.play_land(A, "Forest");
    s.permanent("Forest");
    let mut s = scene().hand(A, "Gift").library(A, "Green Bear").start(A, PrecombatMain);
    s.cast(A, "Gift").resolve();
    s.cast(A, "Green Bear").resolve();
}
// "If the chosen color is green." [CR 607.2d]
#[test]
fn whether_a_color_was_chosen() {
    for (color, life) in [("Green", 21), ("Red", 20)] {
        let s = scene().battlefield(A, "Forest").hand(A, "Second Sun");
        let mut s = s.start(A, PrecombatMain);
        s.cast(A, "Second Sun").pass().pass();
        s.word(A, color).activate("Forest");
        while !s.stack().is_empty() {
            s.pass();
        }
        assert_eq!(s.life(A), life, "{color}");
    }
}
// A position with a planeswalker on the back of a card. [CR 306.5b, 712.8e]
#[test]
fn loyalty_of_the_face_that_is_up() {
    let s = scene().battlefield(A, "Pupil (transformed)").start(A, PrecombatMain);
    assert_eq!(s.game.chars(s.permanent("Master")).loyalty, Some(4));
}

// "Excess damage is dealt to its controller instead." How much that was. [CR 120.4a, 120.10]
#[test]
fn excess_damage_dealt_elsewhere_counts() {
    let s = scene().battlefield(B, "Hill Giant").hand(A, "Overflow");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Overflow", "Hill Giant").resolve();
    assert_eq!((s.life(A), s.life(B)), (22, 18));
}
// "Whenever this creature is dealt 3 or more damage": by two at once as well. [CR 603.2c]
#[test]
fn enough_damage_at_once() {
    for (name, life) in [("Green Bear", 21), ("Memnite", 20)] {
        let s = scene().battlefield(A, "Bystander").battlefield(B, &format!("2 {name}"));
        let mut s = s.start(A, PrecombatMain);
        s.attack(&["Bystander"]);
        s.block(&[(name, "Bystander"), (&format!("{name}#2"), "Bystander")]);
        s.to(EndCombat);
        assert_eq!(s.life(A), life, "{name}");
    }
}
// "The number of cards looked at while scrying this way." [CR 701.22a, 701.22d]
#[test]
fn fewer_cards_to_scry() {
    let s = scene().battlefield(A, "Watcher").library(A, "2 Forest").hand(A, "Look");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Look").pass().pass();
    while s.decision().reason != Reason::Priority {
        let Kind::Select { from, min, .. } = s.decision().kind.clone() else { panic!() };
        let v = from.iter().take(min as usize).copied().collect();
        s.answer(Answer::Select(v));
    }
    s.resolve();
    assert_eq!(s.life(A), 22);
}

// The bottom cards of a library. [CR 401.1]
#[test]
fn from_the_bottom() {
    let s = scene().library(A, "Newt; Eft; Forest").hand(A, "Cellar");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Cellar").resolve();
    let mut hand = s.names(A, Zone::Hand);
    hand.sort();
    assert_eq!(hand, ["Eft", "Forest"]);
}
// "Just beneath the top X cards of its owner's library." [CR 401.7]
#[test]
fn beneath_the_top_cards() {
    for (x, place) in [(0, 0), (2, 2), (9, 3)] {
        let s = scene().library(B, "3 Forest").battlefield(B, "Memnite");
        let mut s = s.battlefield(A, "9 Forest").hand(A, "Absent").start(A, PrecombatMain);
        s.begin_cast(A, "Absent").x(x).target(&["Memnite"]).pay().resolve();
        let from_top = s.names(B, Zone::Library).iter().rev().position(|n| n == "Memnite");
        assert_eq!(from_top, Some(place), "{x}");
    }
}

// Base power leaves counters out. [CR 208.4b]
#[test]
fn base_power_as_a_number() {
    let s = scene().battlefield(A, "Ahau; Hill Giant (2 +1/+1)").start(A, PrecombatMain);
    let mut s = s;
    s.to(BeginCombat);
    s.resolve();
    assert_eq!(s.life(A), 23);
}
// "With a mana ability", and "you haven't controlled continuously". [CR 605.1a, 302.6]
#[test]
fn small_questions() {
    let s = scene().battlefield(A, "Rock; Distortion; Memnite").hand(A, "Key");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Key").resolve();
    assert_eq!(s.life(A), 19);
    let s = scene().battlefield(A, "Dasher (sick); Memnite").hand(A, "Total");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Total").resolve();
    assert_eq!(s.life(A), 19);
}
// "The total mana value of other spells you've cast this turn." [CR 202.3, 608.2i]
#[test]
fn how_much_was_cast() {
    let s = scene().battlefield(A, "2 Forest; Mountain").hand(A, "Green Bear; Newt; Tempest");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Green Bear").resolve();
    s.cast(A, "Newt").resolve();
    s.cast(A, "Tempest").resolve();
    assert_eq!(s.life(A), 22);
}
// "Choose a creature type other than Wall." [CR 205.3m]
#[test]
fn any_type_but_one() {
    let mut s = scene().hand(A, "No Walls").start(A, PrecombatMain);
    s.cast(A, "No Walls").pass().pass();
    let has = |s: &Play, w: &str| {
        s.options().iter().any(|c| matches!(c, Choice::Word(x) if format!("{x:?}").contains(w)))
    };
    assert!(has(&s, "Goblin") && !has(&s, "Wall"));
}
// "Until this card is cast from exile." [CR 611.2a]
#[test]
fn until_it_is_cast() {
    let s = scene().battlefield(A, "Memnite; Forest").hand(A, "Outlaw");
    let mut s = s.start(A, PrecombatMain);
    let it = s.options().into_iter().find(|c| matches!(c, Choice::Activate { .. }));
    s.choose(it.expect("from the hand")).target(&["Memnite"]).resolve();
    assert_eq!(power(&s, "Memnite"), 4);
    s.cast(A, "Outlaw");
    assert_eq!(power(&s, "Memnite"), 1);
}
// "For each even result", "for each 6 you rolled". [CR 706.2]
#[test]
fn how_many_dice_show_that() {
    let mut s = scene().hand(A, "Dice").start(A, PrecombatMain);
    s.dice(6, &[6, 2, 3]);
    s.cast(A, "Dice").resolve();
    assert_eq!((s.life(A), s.life(B)), (22, 19));
}
// "This spell can't be copied." [CR 101.2, 113.6g]
#[test]
fn a_spell_that_cant_be_copied() {
    for (name, life) in [("Common", 22), ("Single", 21)] {
        let mut s = scene().hand(A, &format!("{name}; Fork")).start(A, PrecombatMain);
        s.cast(A, name);
        s.cast_at(A, "Fork", name);
        while !s.stack().is_empty() {
            s.pass();
        }
        assert_eq!(s.life(A), life, "{name}");
    }
}
