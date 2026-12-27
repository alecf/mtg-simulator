//! Costs that X or a number decides about, abilities in exile, what is dealt at once, places in a
//! library, and a few small questions about permanents.

use Step::*;
use mtg_cards::scenario::*;

const CARDS: &str = r#"[
  // Tokens in a library, cards that were exiled face down, and cards that were milled.
  (name: "Aurora", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
    Move(what: All([Type(Creature)]), to: Library), Draw(who: You, count: N(2)), Move(what: Top(), to: Graveyard)])]),
  (name: "Pyxis", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
    Move(what: Top(count: N(2)), to: Exile, face_down: (), slot: "pile"),
    Move(what: Slot("pile"), to: Battlefield)])]),
  (name: "Open Pyxis", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
    Move(what: Top(count: N(2)), to: Exile, face_down: (), slot: "pile"), TurnFaceUp(Slot("pile")),
    GainLife(who: You, amount: Count(Those(Slot("pile"), [Type(Sorcery)])))])]),
  (name: "Locke", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
    Mill(who: Players, count: N(1), slot: "it"),
    Rules(rules: [MayPlay(what: Slot("it"), from: Graveyard, once: true, any_mana: true)], until: EndOfTurn)])]),
  (name: "Mine", types: [Land], subtypes: ["Mine"], abilities: [
    Activated(cost: [Tap], body: (effects: [If(
      cond: AllOf([Exists([Subtype("Power-Plant"), ControlledBy(You)]), Exists([Subtype("Tower"), ControlledBy(You)])]),
      then: [AddMana([Colorless, Colorless])], or_else: [AddMana([Colorless])])]))]),
  (name: "Tower", types: [Land], subtypes: ["Tower"], abilities: [
    Activated(cost: [Tap], body: (effects: [AddMana([Colorless])]))]),
  (name: "Plant", types: [Land], subtypes: ["Power-Plant"], abilities: [
    Activated(cost: [Tap], body: (effects: [AddMana([Colorless])]))]),
  // What the last planeswalkers need, and somebody else's hand.
  (name: "Sunset", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
    Emblem(name: "Sunset", abilities: [AlsoDraws(in_step_of: Opponents)])])]),
  (name: "Impostor", mana_cost: "{0}", types: [Artifact], abilities: [
    Replace(would: Enter(), does: [Also([Emblem(name: "Impostor", abilities: [
      MayPlay(what: Linked("exiled"), any_mana: true)])])]),
    Activated(cost: [Life(N(1))], body: (effects: [Move(what: Top(of: Opponents), to: Exile, slot: "exiled"), Link("exiled")])),
    Activated(cost: [Sacrifice(what: [This])], body: (effects: []))]),
  (name: "Betrayer", types: [Enchantment], abilities: [
    CostChange(of: Abilities(activated_by: You, of: [Type(Artifact)]), by: Less(mana: "{2}"),
      only_if: Compare(Activations(what: [Type(Artifact)]), Eq, N(0)))]),
  (name: "Ring", types: [Artifact], abilities: [
    Activated(cost: [Tap], body: (effects: [AddMana([Colorless])]))]),
  (name: "Engine", types: [Artifact], abilities: [
    Activated(cost: [Mana("{2}")], body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Triplets", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
    Reveal(what: All([In(Hand), OwnedBy(Opponents)])),
    Rules(rules: [MayPlay(what: All([In(Hand), OwnedBy(Opponents)]), from: Hand)])])]),
  (name: "Rowan", mana_cost: "{0}", types: [Instant], abilities: [Spell(effects: [
    Rules(rules: [Must(what: Attack(what: [Type(Creature), ControlledBy(Opponents)]))], until: DuringNextTurn(Opponents))])]),
  // Mana that is only for one way to cast a spell.
  (name: "Throne", types: [Land], abilities: [
    Activated(cost: [Tap], body: (effects: [
      AddManaOf(choices: These([Green]), count: N(2), only: [Cast([PaidFor("Kicker")])])]))]),
  (name: "Kick Bear", mana_cost: "{G}", types: [Creature], power: 2, toughness: 2, abilities: [
    Named(word: Kicker, cost: [Mana("{1}")])]),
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
// A position with a planeswalker on the back of a card. [CR 306.5b]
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
        let v = from.iter().take(min).copied().collect();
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
// Tokens are no cards, and stay where they are until they cease to exist. [CR 111.7, 111.8]
#[test]
fn tokens_on_top_of_a_library() {
    let s = scene().battlefield(A, "2 Mountain").hand(A, "Dragon Fodder; Aurora");
    let mut s = s.library(A, "3 Newt; 9 Eft").start(A, PrecombatMain);
    s.cast_and_resolve(A, "Dragon Fodder").cast(A, "Aurora").resolve();
    assert_eq!(s.names(A, Zone::Hand), ["Newt", "Newt"]);
    assert_eq!(s.names(A, Zone::Library).len(), 9);
    assert!(s.names(A, Zone::Graveyard).contains(&"Newt".to_string()));
}
// Neither the player nor the game has to turn it up first; a sorcery stays. [CR 406.3, 307.4]
#[test]
fn from_a_pile_that_is_face_down() {
    let s = scene().hand(A, "Pyxis; Open Pyxis").library(A, "Newt; Look; Newt; Look; 9 Eft");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Pyxis").resolve();
    assert_eq!(s.names(A, Zone::Battlefield), ["Newt"]);
    s.cast(A, "Open Pyxis").resolve();
    assert_eq!(s.life(A), 21);
}
// "You may cast a spell from among those cards", from anybody's graveyard. [CR 601.3]
#[test]
fn cast_from_among_the_milled() {
    let s = scene().hand(A, "Locke").battlefield(A, "2 Swamp").graveyard(B, "Eft");
    let s = s.library(A, "Newt; 9 Eft").library(B, "Green Bear; 9 Eft");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Locke").resolve();
    assert!(s.offers("Green Bear") && s.offers("Newt") && !s.offers("Eft"));
    s.cast(A, "Green Bear").resolve();
    assert!(!s.offers("Newt"));
}
// What makes an amount that is certain now doesn't make other mana any better. [CR 601.2g, 605.3a]
#[test]
fn what_lands_that_count_can_pay_for() {
    for (lands, spell, can) in [
        ("Forest; Gaea's Cradle", "Craw Wurm", false),
        ("Forest; Gaea's Cradle; 5 Memnite", "Craw Wurm", true),
        ("Forest; Gaea's Cradle; 5 Memnite", "Serra Angel", false),
        ("Mine", "Icy Manipulator", false),
        ("Mine; Swamp", "Shock", false),
        ("Mine; Tower; Plant", "Icy Manipulator", true),
    ] {
        let s = scene().battlefield(A, lands).hand(A, spell).start(A, PrecombatMain);
        assert_eq!(s.offers(spell), can, "{lands}: {spell}");
    }
}
// A turn-based action like that of the player whose step it is. [CR 504.1]
#[test]
fn drawing_in_the_steps_of_others() {
    let mut s =
        scene().hand(A, "Sunset").library(A, "9 Eft").library(B, "9 Eft").start(A, PrecombatMain);
    s.cast(A, "Sunset").resolve();
    s.to_turn(B, Draw);
    assert!(s.stack().is_empty());
    assert_eq!(s.names(A, Zone::Hand), ["Eft"]);
    s.to_turn(A, PrecombatMain);
    assert_eq!(s.names(A, Zone::Hand).len(), 2, "one of their own");
}
// The emblem is made before its maker is there, and works after that has left. [CR 607.2b, 114.4]
#[test]
fn an_emblem_that_knows_what_is_exiled_later() {
    let s = scene().battlefield(A, "2 Swamp").hand(A, "Impostor").library(B, "Green Bear; 9 Eft");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Impostor").resolve();
    assert!(!s.offers("Green Bear"));
    s.activate_nth("Impostor", 0).resolve();
    assert!(s.offers("Green Bear"));
    s.activate_nth("Impostor", 1).resolve();
    assert!(s.offers("Green Bear"));
}
// Mana abilities are activated abilities, too. [CR 602.2, 605.3, 601.2f]
#[test]
fn the_first_ability_of_a_turn() {
    let start = || scene().battlefield(A, "Betrayer; Ring; Engine").start(A, PrecombatMain);
    let mut s = start();
    s.activate("Engine").resolve();
    assert_eq!(s.life(A), 21);
    let mut s = start();
    s.activate("Ring");
    assert!(!s.options().iter().any(|c| matches!(c, Choice::Activate { .. })));
}
// "You may play lands and cast spells from that player's hand." [CR 601.3]
#[test]
fn from_the_hand_of_another() {
    let s = scene().hand(A, "Triplets").hand(B, "Newt; Forest");
    let mut s = s.start(A, PrecombatMain);
    assert!(!s.offers("Newt"));
    s.cast(A, "Triplets").resolve();
    assert!(s.offers("Newt") && s.offers("Forest"));
    s.cast(A, "Newt").resolve();
    assert_eq!(s.names(A, Zone::Battlefield), ["Newt"]);
}
// "During that player's next turn", which this one isn't. [CR 508.1d]
#[test]
fn only_in_their_next_turn() {
    let ways = |cast: bool, later: bool| {
        let s = scene().hand(A, "Rowan").battlefield(B, "Memnite");
        let mut s = s.library(A, "9 Eft").library(B, "9 Eft").start(B, PrecombatMain);
        if cast {
            s.pass();
            s.cast(A, "Rowan").resolve();
        }
        if later {
            s.to_turn(B, PrecombatMain);
        }
        s.legal().len()
    };
    assert_eq!((ways(false, false), ways(false, true)), (2, 2));
    assert_eq!((ways(true, false), ways(true, true)), (2, 1));
}
// Only the kicked spell can be paid for. [CR 601.2b, 601.2g, 702.33a]
#[test]
fn mana_for_kicked_spells_alone() {
    let s = scene().battlefield(A, "Throne").hand(A, "Kick Bear; Newt").start(A, PrecombatMain);
    assert!(s.offers("Kick Bear"));
}
// It is another object once it has been shuffled in, and none of the milled cards. [CR 400.7, 701.17d]
#[test]
fn a_milled_card_that_is_shuffled_in() {
    let s = scene().hand(A, "Locke").library(A, "Progenitus; 9 Eft").library(B, "Newt; 9 Eft");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Locke").resolve();
    assert_eq!(s.names(A, Zone::Library).len(), 10);
    assert!(s.offers("Newt") && !s.offers("Progenitus"));
}
