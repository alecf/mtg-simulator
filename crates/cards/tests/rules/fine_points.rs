//! Details that nothing else noticed: these tests were written after changing the engine in
//! small ways and seeing which changes no test caught.

use Step::*;
use mtg_cards::scenario::*;
use mtg_engine::card::{Keyword, Phase};

const CARDS: &str = r#"[
  (name: "Open Book", types: [Enchantment], abilities: [Shows(what: Top(of: Players))]),
  (name: "Take Over", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Move(what: Top(of: Opponents), to: Battlefield, under: You,
      face_down: (manifest: true))])]),
  (name: "Turn Over", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [TurnFaceDown(Target(0))])]),
  (name: "Make a Bird", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Create(token: New(colors: [White], types: [Creature], subtypes: ["Bird"],
      power: N(1), toughness: N(1)))])]),
  (name: "Heavy Tread", types: [Enchantment], abilities: [
    Replace(would: Enter(what: [Type(Creature), Power(Ge, N(4))]), does: [Tapped])]),
  (name: "Grower", mana_cost: "{0}", types: [Creature], power: 2, toughness: 2, abilities: [
    Replace(would: Enter(what: [This]), does: [Counters(kind: "+1/+1", count: N(2))])]),
  (name: "Grounded", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [
      Lasting(what: Target(0), does: [Lose([Flying, Trample])], until: Forever)])]),
  (name: "Add Flying", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [PutCounters(kind: "flying", on: Target(0))])]),
  (name: "Add Trample", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [PutCounters(kind: "trample", on: Target(0))])]),
  (name: "Fight On", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [Extra(what: [Combat])])]),
  (name: "Think", mana_cost: "{0}", types: [Instant], abilities: [Spell(effects: [Draw(who: You)])]),
  (name: "No Gifts", types: [Enchantment], abilities: [
    Replace(would: Draw(who: Opponents, but_first: true), does: [Do([GainLife(who: You, amount: N(1))])])]),
  (name: "Big for Now", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [
      Lasting(what: Target(0), does: [Boost(power: N(2), toughness: N(2))], until: Forever,
        end: [Mana("{0}")])])]),
  (name: "Accuse", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Lasting(what: All([Type(Creature)]), does: [Become(Suspected), Gain([Keyword(Menace)])], until: Forever)])]),
  (name: "Clear", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [NoLonger(what: Target(0), is: Suspected)])]),
  (name: "Echoing Bear", mana_cost: "{0}", types: [Creature], power: 2, toughness: 2, abilities: [
    Triggered(when: Moves(what: [This], to: Battlefield), only_if: WasCast(You),
      body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Hand Bear", mana_cost: "{0}", types: [Creature], power: 2, toughness: 2, abilities: [
    Triggered(when: Moves(what: [This], to: Battlefield), only_if: WasCastFrom(Hand),
      body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Twin", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [In(Stack), Type(Creature)])], effects: [Copy(what: Target(0))])]),
  (name: "Fours", mana_cost: "{4}", types: [Creature], power: 1, toughness: 1, abilities: [
    Static(what: [Type(Creature)], does: [Base(power: N(4), toughness: N(4))])]),
  (name: "Sixes", mana_cost: "{6}", types: [Creature], power: 1, toughness: 1, abilities: [
    Static(what: [Type(Creature)], does: [Base(power: N(6), toughness: N(6))])]),
  (name: "Return All", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Move(what: All([In(Graveyard), OwnedBy(You), Type(Creature)]), to: Battlefield)])]),
  (name: "Bury Alive", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Move(what: All([In(Graveyard), OwnedBy(You), Type(Creature)]), to: Battlefield,
      face_down: (manifest: true))])]),
  (name: "Bird Now", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [Create(token: New(colors: [White], types: [Creature], subtypes: ["Bird"],
      power: N(1), toughness: N(1)))])]),
  (name: "Slow", types: [Enchantment], abilities: [
    Replace(would: Enter(what: [Type(Creature)]), does: [Tapped])]),
  (name: "Slower", types: [Enchantment], abilities: [
    Replace(would: Enter(what: [Type(Creature)]), does: [Counters(kind: "stun")])]),
  (name: "Pyre", types: [Enchantment], abilities: [
    Replace(would: Move(what: [Type(Creature)], from: Battlefield, to: Graveyard), does: [To(zone: Exile)])]),
  (name: "Kill All", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Destroy(All([Type(Creature)]))])]),
  (name: "Kill", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [Destroy(Target(0))])]),
  (name: "Nothing", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [GainLife(who: You, amount: N(0)), Mill(who: You, count: N(0))])]),
  (name: "Something", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [GainLife(who: You, amount: N(1)), Mill(who: You, count: N(1))])]),
  (name: "Dig Up", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [Search(zones: [Graveyard], what: [Type(Creature)], slot: "it"), Move(what: Slot("it"), to: Hand)])]),
  (name: "Dig Down", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [Search(what: [Type(Creature)], slot: "it"), Move(what: Slot("it"), to: Hand)])]),
  (name: "Taxes", types: [Enchantment], abilities: [
    Replace(would: GainLife(who: You), does: [Do([LoseLife(who: Opponents, amount: N(1))])]),
    Replace(would: Mill(who: You), does: [Do([LoseLife(who: Opponents, amount: N(2))])]),
    Replace(would: Search(who: You), does: [Do([LoseLife(who: Opponents, amount: N(4))])])]),
  (name: "Padding", types: [Enchantment], abilities: [
    Replace(would: Damage(to: [Player]), does: [Do([GainLife(who: TriggeringPlayer, amount: TriggeringAmount)])]),
    Replace(would: Damage(to: [Type(Creature)]), does: [Do([
      PutCounters(kind: "+1/+1", count: TriggeringAmount, on: TriggeringOther)])])]),
  (name: "Marked Lands", types: [Enchantment], abilities: [
    Replace(would: Mana(from: [Type(Land)]), does: [Also([PutCounters(kind: "charge", on: Triggering)])])]),
  (name: "Less Than Nothing", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [LoseLife(who: You, amount: N(0)), PutCounters(kind: "charge", count: N(0), on: All([Type(Enchantment)])),
      Create(count: N(0), token: New(colors: [White], types: [Creature], subtypes: ["Bird"], power: N(1), toughness: N(1)))])]),
  (name: "More Than Nothing", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [LoseLife(who: You, amount: N(1)), PutCounters(kind: "charge", count: N(1), on: All([Type(Enchantment)])),
      Create(count: N(1), token: New(colors: [White], types: [Creature], subtypes: ["Bird"], power: N(1), toughness: N(1)))])]),
  (name: "Other Taxes", types: [Enchantment], abilities: [
    Replace(would: LoseLife(who: You), does: [Do([LoseLife(who: Opponents, amount: N(1))])]),
    Replace(would: PutCounters(on: [Type(Enchantment)]), does: [Do([LoseLife(who: Opponents, amount: N(2))])]),
    Replace(would: CreateTokens(who: You), does: [Do([LoseLife(who: Opponents, amount: N(4))])])]),
  (name: "Venom", types: [Enchantment], abilities: [
    Replace(would: PutCounters(on: [Player], kind: Some("poison")), does: [Do([LoseLife(who: TriggeringPlayer, amount: N(3))])]),
    Replace(would: PutCounters(on: [Type(Creature)], kind: Some("charge")), does: [Do([Destroy(Triggering)])])]),
  (name: "Poison All", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [PutCounters(kind: "poison", on: Opponents)])]),
  (name: "Charge Up", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [PutCounters(kind: "charge", on: Target(0))])]),
  (name: "Sharp Stick", types: [Artifact], abilities: [
    Cant(what: PreventDamage(by: [This])),
    Activated(cost: [Tap], body: (targets: [(what: [AnyTarget])],
      effects: [Damage(to: Target(0), amount: N(3))]))]),
  (name: "Not Now", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [Rules(rules: [Replace(would: Damage(to: [Among(You)]), next: Time,
      does: [Prevent(None), Also([GainLife(who: You, amount: Stored("prevented"))])])])])]),
  (name: "Sponge", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [Rules(rules: [Replace(would: Damage(by: [Type(Sorcery)]), next: Time,
      does: [Prevent(None), Also([GainLife(who: You, amount: TriggeringAmount)])])])])]),
  (name: "Rumble", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Damage(to: All([Type(Creature)]), amount: N(2))])]),
  (name: "Instead of Drawing", types: [Enchantment], abilities: [
    Replace(would: Step(step: Draw, whose: You), does: [Do([GainLife(who: You, amount: N(1))])])]),
  (name: "Instead of Fighting", types: [Enchantment], abilities: [
    Replace(would: Phase(phase: Combat, whose: You), does: [Do([GainLife(who: You, amount: N(1))])])]),
  (name: "Drowsy Field", types: [Enchantment], abilities: [
    Static(what: [Type(Creature)], does: [Gain([Replace(would: Enter(), does: [Tapped])])])]),
  (name: "Relief", types: [Enchantment], abilities: [
    Triggered(when: Prevented(to: [Among(You)]), body: (effects: [Draw(who: You)]))]),
  (name: "Toss", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [Discard(who: You)])]),
  (name: "Tuck Openly", types: [Enchantment], abilities: [
    Replace(would: Move(what: [], from: Hand, to: Graveyard), does: [To(zone: Library, bottom: true, reveal: true)])]),
  (name: "Tuck Away", types: [Enchantment], abilities: [
    Replace(would: Move(what: [], from: Hand, to: Graveyard), does: [To(zone: Library, bottom: true)])]),
  (name: "Glad", types: [Enchantment], abilities: [
    Triggered(when: GainsLife(who: You), body: (effects: [Draw(who: You)]))]),
  (name: "Sad", types: [Enchantment], abilities: [
    Triggered(when: LosesLife(who: You), body: (effects: [Draw(who: You)]))]),
  (name: "Everybody Up", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Move(what: All([In(Graveyard), Type(Creature)]), to: Battlefield, under: Owner)])]),
  (name: "Twin Token", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(targets: [(what: [])], effects: [Create(token: CopyOf(of: Target(0)))])]),
  (name: "Sage", types: [Planeswalker], subtypes: ["Chandra"], loyalty: 4),
  (name: "Black Ox", mana_cost: "{1}{B}", types: [Creature], power: 2, toughness: 2),
  (name: "Red Ox", mana_cost: "{1}{R}", types: [Creature], power: 3, toughness: 3),
]"#;

fn scene() -> Scenario {
    Scenario::new().define(CARDS).library(A, "9 Forest").library(B, "9 Forest")
}
fn power(s: &Play, name: &str) -> i32 {
    s.game.chars(s.permanent(name)).power.unwrap()
}
fn has(s: &Play, name: &str, k: Keyword) -> bool {
    s.game.chars(s.permanent(name)).has(k)
}
/// What this player is told a face-down permanent really is.
fn face(s: &Play, viewer: PlayerId, id: ObjId) -> Option<String> {
    let all = s.game.observe(viewer).battlefield;
    let it = all.into_iter().find(|o| o.id == id).unwrap();
    assert!(it.face_down);
    it.face.as_ref().map(|c| c.name.to_string())
}
fn only_creature(s: &Play) -> ObjId {
    let all = s.game.zone(Zone::Battlefield, A).to_vec();
    all.into_iter().find(|o| s.game.chars(*o).name.is_empty()).unwrap()
}

// The top card of another player's library: only who controls it may look, unless everybody
// had seen it already. [CR 708.5, 701.40a, 401.5]
#[test]
fn manifesting_what_was_the_top_card() {
    for (field, theirs) in [("Memnite", None), ("Open Book", Some("Island".to_string()))] {
        let s = Scenario::new()
            .define(CARDS)
            .library(B, "Island; Forest")
            .battlefield(A, field)
            .hand(A, "Take Over");
        let mut s = s.start(A, PrecombatMain);
        s.cast_and_resolve(A, "Take Over");
        let it = only_creature(&s);
        assert_eq!((face(&s, A, it), face(&s, B, it)), (Some("Island".into()), theirs), "{field}");
    }
}

// The top card is known to everybody, but not that it is the one that was found.
// [CR 401.5, 701.23a]
#[test]
fn finding_the_top_card_unseen() {
    let s = Scenario::new()
        .define(CARDS)
        .library(A, "Island; Forest")
        .battlefield(A, "Open Book; 4 Swamp");
    let mut s = s.hand(A, "Diabolic Tutor").start(A, PrecombatMain);
    assert_eq!(s.game.observe(B).players[0].library.len(), 1, "the top card");
    s.cast(A, "Diabolic Tutor").pay().pass().pass().select(&["Island"]);
    assert_eq!(s.names(A, Zone::Hand), ["Island"]);
    assert!(s.game.observe(B).players[0].hand.is_empty());
}

// Everybody saw the token, and keeps knowing what it is. [CR 708.2a, 708.5]
#[test]
fn a_token_turned_face_down() {
    let s = scene().hand(A, "Make a Bird; Turn Over");
    let mut s = s.start(A, PrecombatMain);
    s.cast_and_resolve(A, "Make a Bird");
    s.cast_at(A, "Turn Over", "Bird Token").pay().resolve();
    let it = only_creature(&s);
    assert_eq!(face(&s, B, it), Some("Bird Token".into()));
}

// The counters it will enter with count for what else applies to it. [CR 614.12, 616.1]
#[test]
fn entering_with_counters_and_so_tapped() {
    let s = scene().battlefield(A, "Heavy Tread").hand(A, "Grower; Hill Giant; 4 Mountain");
    let mut s = s.start(A, PrecombatMain);
    s.cast_and_resolve(A, "Grower");
    assert!(s.tapped("Grower") && power(&s, "Grower") == 4);
}

// Each kind of keyword counter has a timestamp of its own. [CR 613.7c]
#[test]
fn two_kinds_of_keyword_counters() {
    let s = scene().battlefield(A, "Memnite").hand(A, "Grounded; Add Flying; Add Trample");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Add Trample", "Memnite").pay().resolve();
    s.cast_at(A, "Grounded", "Memnite").pay().resolve();
    s.cast_at(A, "Add Flying", "Memnite").pay().resolve();
    assert!(has(&s, "Memnite", Keyword::Flying) && !has(&s, "Memnite", Keyword::Trample));
    let s = scene().battlefield(A, "Memnite").hand(A, "Grounded; Add Flying; Add Trample");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Grounded", "Memnite").pay().resolve();
    s.cast_at(A, "Add Flying", "Memnite").pay().resolve();
    s.cast_at(A, "Add Trample", "Memnite").pay().resolve();
    assert!(has(&s, "Memnite", Keyword::Flying) && has(&s, "Memnite", Keyword::Trample));
}

// A phase added in an added phase comes right after it, before the ending phase.
// [CR 500.8]
#[test]
fn an_extra_phase_in_an_extra_phase() {
    let mut s = scene().hand(A, "2 Fight On").start(A, PostcombatMain);
    s.cast_and_resolve(A, "Fight On");
    s.to(BeginCombat).cast_and_resolve(A, "Fight On");
    s.to(End);
    let combats = s.steps().iter().filter(|x| **x == BeginCombat).count();
    assert_eq!(combats, 2, "{:?}", s.steps());
}

// Only the first draw of the draw step is spared. [CR 614.6, 121.2]
#[test]
fn the_first_draw_of_the_draw_step() {
    let mut s = scene().battlefield(A, "No Gifts").hand(B, "2 Think").start(A, End);
    s.to_turn(B, Draw);
    assert_eq!((s.life(A), s.names(B, Zone::Hand).len()), (20, 3));
    s.priority(B).cast_and_resolve(B, "Think");
    assert_eq!((s.life(A), s.names(B, Zone::Hand).len()), (21, 2));
}

// Paying ends that effect and no other. [CR 116.2c]
#[test]
fn ending_one_effect_of_two() {
    let s = scene().battlefield(A, "Memnite; Gray Ogre").hand(A, "2 Big for Now");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Big for Now", "Memnite").pay().resolve();
    s.cast_at(A, "Big for Now", "Gray Ogre").pay().resolve();
    assert_eq!((power(&s, "Memnite"), power(&s, "Gray Ogre")), (3, 4));
    let end = s.options().into_iter().find(|c| matches!(c, Choice::EndEffect { .. })).unwrap();
    s.choose(end);
    let mut now = [power(&s, "Memnite") - 1, power(&s, "Gray Ogre") - 2];
    now.sort();
    assert_eq!(now, [0, 2]);
}

// One of those that one effect was about. [CR 701.60b, 701.60c]
#[test]
fn only_one_is_no_longer_suspected() {
    let s = scene().battlefield(A, "Memnite; Gray Ogre").hand(A, "Accuse; Clear; Big for Now");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Big for Now", "Memnite").pay().resolve();
    s.cast_and_resolve(A, "Accuse");
    assert!(has(&s, "Memnite", Keyword::Menace) && has(&s, "Gray Ogre", Keyword::Menace));
    s.cast_at(A, "Clear", "Memnite").pay().resolve();
    assert!(!has(&s, "Memnite", Keyword::Menace) && has(&s, "Gray Ogre", Keyword::Menace));
    assert_eq!(power(&s, "Memnite"), 3, "other effects stay");
}

// A copy of a spell isn't cast. [CR 707.10]
#[test]
fn the_copy_was_not_cast() {
    // Nor was it cast from anywhere.
    for bear in ["Echoing Bear", "Hand Bear"] {
        let mut s = scene().hand(A, bear).hand(A, "Twin").start(A, PrecombatMain);
        s.cast(A, bear).pay().cast_at(A, "Twin", bear).pay().resolve();
        s.resolve();
        assert!(s.stack() == [bear] && s.names(A, Zone::Battlefield).len() == 1);
        s.resolve();
        assert_eq!(s.stack().len(), 1);
        s.resolve();
        assert_eq!(s.life(A), 21);
    }
}

// What enters face down has no abilities, so it doesn't matter in which order they get their
// timestamps. [CR 613.7m, 708.2a]
#[test]
fn the_order_of_face_down_cards() {
    let s = scene().graveyard(A, "Fours; Sixes").hand(A, "Bury Alive; Return All");
    let s = s.start(A, PrecombatMain);
    let mut t = s.clone();
    t.cast(A, "Return All").pass().pass().expects(A, Reason::TimestampOrder);
    let mut s = s;
    s.cast(A, "Bury Alive").resolve();
    assert_eq!(s.game.zone(Zone::Battlefield, A).len(), 2);
}
// One that enters as a copy has the abilities of what it copies. [CR 613.7m, 614.12, 707.5]
#[test]
fn the_order_of_a_copy() {
    let s = scene().graveyard(A, "Clone; Sixes").battlefield(B, "Fours").hand(A, "Return All");
    let s = s.start(A, PrecombatMain);
    for (first, second, power_then) in [("Clone", "Sixes", 6), ("Sixes", "Clone", 4)] {
        let mut s = s.clone();
        s.cast(A, "Return All").pass().pass().select(&["Fours"]);
        s.expects(A, Reason::TimestampOrder).select(&[first, second]);
        assert_eq!(power(&s, "Sixes"), power_then);
    }
}

// Who would control a token, or controls what would leave, chooses among replacement effects,
// not the active player. [CR 616.1, 111.2]
#[test]
fn who_chooses_among_replacement_effects() {
    let s = scene().battlefield(A, "Slow; Slower").hand(B, "Bird Now");
    let mut s = s.start(A, PrecombatMain);
    s.cast(B, "Bird Now").pass().pass().expects(B, Reason::Replacement);
    let s = scene().battlefield(A, "2 Pyre").battlefield(B, "Memnite").hand(A, "Kill");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Kill", "Memnite").pass().pass().expects(B, Reason::Replacement);
}
// Gaining no life and milling no cards isn't an event that could be replaced, and searching
// another zone isn't searching a library. [CR 119.10, 614.6, 701.23f]
#[test]
fn what_does_not_happen_is_not_replaced() {
    for (spell, lost) in [("Nothing", 0), ("Something", 3), ("Dig Up", 0), ("Dig Down", 4)] {
        let s = scene().battlefield(A, "Taxes").graveyard(A, "Memnite").hand(A, spell);
        let mut s = s.start(A, PrecombatMain);
        s.cast(A, spell).pass().pass();
        assert_eq!(s.life(B), 20 - lost, "{spell}");
    }
}

// What an effect that replaces damage or mana says about who would be dealt it, or what would
// make it. [CR 614.6, 615.5, 106.12b]
#[test]
fn what_a_replacement_effect_is_about() {
    let s = scene().battlefield(A, "Padding; 2 Mountain; Marked Lands");
    let mut s = s.battlefield(B, "Gray Ogre").hand(A, "2 Shock").start(A, PrecombatMain);
    s.cast_at(A, "Shock", "B").resolve();
    assert_eq!((s.life(A), s.life(B)), (20, 22));
    s.cast_at(A, "Shock", "Gray Ogre").resolve();
    assert_eq!(power(&s, "Gray Ogre"), 4);
    for land in ["Mountain#1", "Mountain#2"] {
        let it = s.game.object(s.permanent(land)).unwrap();
        assert_eq!(it.counters.values().sum::<u32>(), 1);
    }
}
// The same for losing no life, putting no counters, and creating no tokens. [CR 614.6, 119.10]
#[test]
fn nothing_else_is_replaced_either() {
    for (spell, lost) in [("Less Than Nothing", 0), ("More Than Nothing", 7)] {
        let s = scene().battlefield(A, "Other Taxes").hand(A, spell).start(A, PrecombatMain);
        let mut s = s;
        s.cast(A, spell).pass().pass();
        assert_eq!((s.life(A), s.life(B)), (20, 20 - lost), "{spell}");
    }
}
// What would get the counters. [CR 614.6]
#[test]
fn who_would_get_counters() {
    let s = scene().battlefield(A, "Venom; Memnite; Gray Ogre").hand(A, "Poison All; Charge Up");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Poison All").resolve();
    assert_eq!((s.life(A), s.life(B)), (20, 17));
    s.cast_at(A, "Charge Up", "Memnite").resolve();
    let mine = s.names(A, Zone::Battlefield);
    assert!(!mine.contains(&"Memnite".into()) && mine.contains(&"Gray Ogre".into()));
}
// Damage that can't be prevented doesn't use up an effect about the next time, and no life is
// gained for it. [CR 615.8, 615.12, 119.10]
#[test]
fn the_next_time_it_can_be_prevented() {
    let s = scene().battlefield(A, "Glad; Relief").battlefield(B, "Sharp Stick; Mountain");
    let mut s = s.hand(A, "Not Now").hand(B, "Shock").start(A, PrecombatMain);
    s.cast(A, "Not Now").resolve();
    s.priority(B).activate("Sharp Stick").target(&["A"]).resolve();
    assert_eq!((s.life(A), s.stack().len()), (17, 0));
    s.cast_at(B, "Shock", "A").resolve();
    while s.decision().reason == Reason::TriggerOrder {
        s.answer(Answer::Choose(0));
    }
    assert_eq!((s.life(A), s.stack().len()), (19, 2));
}
// All damage from one source at one time counts together. [CR 615.8, 615.13]
#[test]
fn all_that_one_source_would_deal() {
    let s = scene().battlefield(A, "Memnite; Gray Ogre; Hill Giant").hand(A, "Sponge; Rumble");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Sponge").resolve().cast(A, "Rumble").resolve();
    assert_eq!((s.life(A), s.damage("Hill Giant")), (26, 0));
}
// Life gained only if the source has some quality is a part of the damage event as well: at 2
// life, 2 damage is prevented for 2 life and 3 is dealt, so Worship isn't needed.
// [CR 120.4b, 120.4d, 120.4d#2]
#[test]
fn worship_and_shadowbane() {
    let s = scene().battlefield(A, "Black Ox; Red Ox").battlefield(B, "Worship; Memnite; 2 Plains");
    let mut s = s.hand(B, "Shadowbane").life(B, 2).start(A, BeginCombat);
    s.attack(&["Black Ox", "Red Ox"]);
    s.cast(B, "Shadowbane").pay().pass().pass().select(&["Black Ox"]);
    s.block(&[]).to(CombatDamage);
    assert_eq!(s.life(B), 1);
}
// Losing no life because of Worship isn't losing life. [CR 119.10, 614.6]
#[test]
fn worship_at_one_life() {
    for (life, triggers) in [(1, 0), (2, 1)] {
        let s = scene().battlefield(A, "Worship; Memnite; Sad").battlefield(B, "Mountain");
        let mut s = s.hand(B, "Shock").life(A, life).start(A, PrecombatMain);
        s.cast_at(B, "Shock", "A").resolve();
        assert_eq!((s.life(A), s.stack().len()), (1, triggers));
    }
}
// A shield that can take exactly all of it leaves nothing to choose. [CR 615.7]
#[test]
fn a_shield_that_is_just_enough() {
    let s = scene().battlefield(A, "Gray Ogre; Runeclaw Bear").battlefield(B, "Plains");
    let mut s = s.hand(B, "Mending Hands").start(A, BeginCombat);
    s.attack(&["Gray Ogre", "Runeclaw Bear"]);
    s.cast_at(B, "Mending Hands", "B").resolve();
    s.block(&[]).to(PostcombatMain);
    assert_eq!(s.life(B), 20);
}
// The active player chooses first, whatever the order of the events; which object a choice is
// about is said only if there are several. [CR 101.4, 616.1]
#[test]
fn who_chooses_first_among_replacement_effects() {
    let shown = |s: &Play| {
        let on = |c: &Choice| matches!(c, Choice::Replace { on: Some(_), .. });
        s.options().iter().filter(|c| on(c)).count()
    };
    for (active, other) in [(A, B), (B, A)] {
        let s = scene().battlefield(A, "Slow; Slower").graveyard(A, "Memnite");
        let s = s.graveyard(B, "Memnite").hand(active, "Everybody Up");
        let mut s = s.start(active, PrecombatMain);
        s.cast(active, "Everybody Up").pass().pass().expects(active, Reason::Replacement);
        assert_eq!((s.options().len(), shown(&s)), (2, 0));
        s.answer(Answer::Choose(0)).expects(other, Reason::Replacement);
    }
    // With two that ask something, the player chooses where to begin. [CR 101.4c, 101.4d]
    let s = scene().battlefield(A, "Memnite").graveyard(A, "2 Clone");
    let mut s = s.hand(A, "Everybody Up").start(A, PrecombatMain);
    s.cast(A, "Everybody Up").pass().pass().expects(A, Reason::Replacement);
    assert_eq!((s.options().len(), shown(&s)), (2, 2));
}
// Whichever of two creatures that die together was there first. [CR 101.4, 616.1]
#[test]
fn who_chooses_first_whatever_is_older() {
    for (active, other) in [(A, B), (B, A)] {
        for (older, newer) in [(A, B), (B, A)] {
            let s = scene().battlefield(older, "Memnite").battlefield(newer, "Memnite");
            let s = s.battlefield(A, "2 Pyre").hand(active, "Kill All");
            let mut s = s.start(active, PrecombatMain);
            s.cast(active, "Kill All").pass().pass().expects(active, Reason::Replacement);
            s.answer(Answer::Choose(0)).expects(other, Reason::Replacement);
        }
    }
}
// Once a player has decided to have it enter as a copy, they choose of what before anything else
// is done about how it enters. [CR 614.12a, 616.1f]
#[test]
fn what_is_copied_is_chosen_at_once() {
    let s = scene().battlefield(A, "5 Island; Slow; Slower").battlefield(B, "Grower");
    let mut s = s.hand(A, "Clone").start(A, PrecombatMain);
    s.cast(A, "Clone").pay().pass().pass();
    while s.decision().reason == Reason::Replacement {
        s.replace(A, "Clone");
    }
    if s.decision().reason == Reason::May {
        s.yes_no(A, Reason::May, true);
    }
    s.expects(A, Reason::ChooseObjects).select(&["Grower"]);
    // Its own counters come with the other two effects now.
    s.expects(A, Reason::Replacement);
    assert_eq!(s.options().len(), 3);
}
// A token that is a copy of a planeswalker enters with loyalty counters. [CR 306.5b, 614.12]
#[test]
fn a_token_with_loyalty() {
    let s = scene().battlefield(A, "Sage").hand(A, "Twin Token").start(A, PrecombatMain);
    let mut s = s;
    s.cast_at(A, "Twin Token", "Sage").resolve();
    let all = s.game.zone(Zone::Battlefield, A).to_vec();
    let sages = all.iter().map(|o| s.game.object(*o).unwrap().counters.values().sum::<u32>());
    assert_eq!(sages.collect::<Vec<_>>(), [4, 4]);
}
// Whether everybody sees what goes to a library instead depends on whether the effect says so.
// [CR 614.6, 701.20a]
#[test]
fn seeing_what_is_put_into_a_library_instead() {
    for (with, seen) in [("Tuck Openly", 1), ("Tuck Away", 0)] {
        let s = scene().battlefield(A, with).hand(A, "Toss; Memnite").start(A, PrecombatMain);
        let mut s = s;
        s.cast(A, "Toss").resolve();
        assert_eq!(s.game.zone(Zone::Library, A).len(), 10);
        let players = s.game.observe(B).players;
        assert_eq!(players.iter().map(|p| p.library.len()).sum::<usize>(), seen, "{with}");
    }
}
// What is done instead of a step or a phase is the first thing in the next one. [CR 614.10b]
#[test]
fn what_is_done_instead_of_a_step_or_phase() {
    for (with, step) in [("Drawing", PrecombatMain), ("Fighting", PostcombatMain)] {
        let s = scene().battlefield(A, &format!("Instead of {with}")).start(A, Upkeep);
        let mut s = s;
        s.to(End);
        assert_eq!(s.life(A), 21);
        let all: Vec<_> = s.batches().flatten().cloned().collect();
        let gain = all.iter().position(|e| matches!(e, Event::GainLife { .. })).unwrap();
        let begins = |e: &&Event| matches!(e, Event::StepBegins { .. } | Event::PhaseBegins { .. });
        let before = all[..gain].iter().rfind(begins).unwrap();
        let begun = match before {
            Event::StepBegins { step, .. } => *step,
            // The whole phase was skipped, so it comes before the first step of the next.
            e => {
                assert_eq!(with, "Fighting", "{e:?}");
                assert!(matches!(e, Event::PhaseBegins { kind: Phase::Main, .. }));
                PostcombatMain
            }
        };
        assert_eq!(begun, step);
    }
}
// An ability that something would be given on the battlefield, about how it enters. [CR 614.12]
#[test]
fn entering_with_an_ability_from_something_else() {
    let s = scene().battlefield(A, "Drowsy Field").hand(A, "Memnite").start(A, PrecombatMain);
    let mut s = s;
    s.cast(A, "Memnite").resolve();
    assert!(s.tapped("Memnite"));
}
