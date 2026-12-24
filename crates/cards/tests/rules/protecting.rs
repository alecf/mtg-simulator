//! What can't be done to something, and what damage does. CR 702.11, 702.12, 702.15, 702.16,
//! 702.18, 702.80, 702.90, 702.164.

use Step::*;
use mtg_cards::scenario::*;
use mtg_engine::card::Keyword;

const CARDS: &str = r#"[
  // Sources of abilities with a color.
  (name: "Black Finger", types: [Artifact], color_indicator: [Black], abilities: [
    Activated(cost: [Tap], body: (targets: [(what: [AnyTarget])],
      effects: [Damage(to: Target(0), amount: N(1))]))]),
  (name: "Red Finger", types: [Artifact], color_indicator: [Red], abilities: [
    Activated(cost: [Tap], body: (targets: [(what: [AnyTarget])],
      effects: [Damage(to: Target(0), amount: N(1))]))]),
  // Damage without targets.
  (name: "Black Wave", mana_cost: "{0}", color_indicator: [Black], types: [Sorcery], abilities: [
    Spell(effects: [Damage(to: Each([All([Type(Creature)]), Players]), amount: N(2))])]),
  (name: "Red Wave", mana_cost: "{0}", color_indicator: [Red], types: [Sorcery], abilities: [
    Spell(effects: [Damage(to: Each([All([Type(Creature)]), Players]), amount: N(2))])]),
  (name: "Black Bear", mana_cost: "{0}", color_indicator: [Black], types: [Creature], power: 2, toughness: 2),
  (name: "Black Curse", mana_cost: "{0}", color_indicator: [Black], types: [Enchantment],
   subtypes: ["Aura"], abilities: [Enchant([Type(Creature)])]),
  (name: "White Sash", mana_cost: "{0}", color_indicator: [White], types: [Enchantment],
   subtypes: ["Aura"], abilities: [Enchant([Type(Creature)])]),
  (name: "Black Blade", types: [Artifact], color_indicator: [Black], subtypes: ["Equipment"], abilities: [
    Named(word: Equip, cost: [Mana("{0}")])]),
  (name: "Bare", mana_cost: "{0}", types: [Enchantment], abilities: [
    Static(what: [Type(Creature)], does: [Lose([Hexproof])])]),
  (name: "Seeker", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Destroy(All([Type(Creature), Has(Hexproof)]))])]),
  (name: "Both", types: [Creature], power: 1, toughness: 1, abilities: [
    Named(word: HexproofFrom, what: [Color(Black)]),
    Named(word: HexproofFrom, what: [Color(Red)])]),
  (name: "Fatal Kiss", mana_cost: "{0}", types: [Instant], abilities: [
    Keyword(Lifelink), Keyword(Lifelink),
    Spell(targets: [(what: [AnyTarget])], effects: [Damage(to: Target(0), amount: N(3))])]),
  (name: "Martyr", types: [Creature], power: 1, toughness: 1, abilities: [
    Keyword(Lifelink), Keyword(Wither),
    Activated(cost: [Sacrifice(what: [This])], body: (targets: [(what: [AnyTarget])],
      effects: [Damage(to: Target(0), amount: N(2))]))]),
  (name: "Plaguer", types: [Creature], power: 1, toughness: 1, abilities: [
    Keyword(Infect),
    Activated(cost: [Sacrifice(what: [This])], body: (targets: [(what: [AnyTarget])],
      effects: [Damage(to: Target(0), amount: N(2))]))]),
  (name: "Ghost", types: [Creature], power: 1, toughness: 1, abilities: [
    Keyword(Lifelink),
    Activated(cost: [], zone: Graveyard, body: (targets: [(what: [Player])],
      effects: [Damage(to: Target(0), amount: N(2))]))]),
  (name: "Linker", types: [Creature], power: 2, toughness: 2, abilities: [Keyword(Lifelink)]),
  (name: "Tough Trampler", types: [Creature], power: 5, toughness: 5, abilities: [
    Keyword(Lifelink), Keyword(Trample)]),
  (name: "Withering Linker", types: [Creature], power: 3, toughness: 3, abilities: [
    Keyword(Wither), Keyword(Lifelink)]),
  (name: "Iron Hater", types: [Creature], power: 1, toughness: 1, abilities: [
    Named(word: Protection, what: [Type(Artifact)])]),
  (name: "Rival", types: [Creature], power: 1, toughness: 1, abilities: [
    Named(word: Protection, what: [Color(Black)]),
    Named(word: Protection, what: [Color(Red)])]),
  (name: "Sickening", mana_cost: "{0}", types: [Instant], abilities: [Keyword(Infect),
    Spell(targets: [(what: [AnyTarget])], effects: [Damage(to: Target(0), amount: N(2))])]),
  (name: "Toxic Twice", types: [Creature], power: 1, toughness: 1, abilities: [
    Named(word: Toxic, n: N(1)), Named(word: Toxic, n: N(2)),
    Activated(cost: [], body: (targets: [(what: [Player])],
      effects: [Damage(to: Target(0), amount: N(1))]))]),
  (name: "Weakness Field", mana_cost: "{0}", types: [Enchantment], abilities: [
    Static(what: [Type(Creature)], does: [Boost(power: N(0), toughness: N(-1))])]),
  (name: "Small Shield", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [Rules(rules: [Replace(
      would: Damage(to: [Among(Target(0))]), next: Damage(N(2)), does: [Prevent(None)])])])]),
  (name: "Walker", types: [Creature], power: 2, toughness: 2, abilities: [
    Landwalk([Subtype("Island")]), Named(word: Protection, what: [Color(Green)])]),
  (name: "Shield Bearer", types: [Creature], power: 1, toughness: 1, abilities: [
    Named(word: Protection, what: [Color(Red)])]),
]"#;

fn scene() -> Scenario {
    Scenario::new().define(CARDS).library(A, "8 Forest").library(B, "8 Forest")
}
fn size(s: &Play, name: &str) -> (i32, i32) {
    let c = s.game.chars(s.permanent(name));
    (c.power.unwrap(), c.toughness.unwrap())
}
fn minus(s: &Play, name: &str) -> u32 {
    let o = s.game.object(s.permanent(name)).unwrap();
    o.counters.get(&CounterKind::new("-1/-1")).copied().unwrap_or(0)
}
fn poison(s: &Play, p: PlayerId) -> u32 {
    s.game.player(p).counters.get(&CounterKind::new("poison")).copied().unwrap_or(0)
}
fn there(s: &Play, p: PlayerId, name: &str) -> bool {
    s.names(p, Zone::Battlefield).iter().any(|n| n == name)
}
fn host(s: &Play, name: &str) -> Option<String> {
    let host = s.game.object(s.permanent(name)).unwrap().attached?;
    host.object().map(|o| s.name(o))
}

// ---- Hexproof ----

// "This permanent can't be the target of spells or abilities your opponents control."
// [CR 702.11a, 702.11b]
#[test]
fn hexproof() {
    let field = "Slippery Bogle; Gray Ogre; Red Finger; Mountain";
    let s = scene().battlefield(B, field).battlefield(A, "Red Finger; Mountain; Memnite");
    let mut s = s.hand(A, "Lightning Bolt").hand(B, "Lightning Bolt").start(A, PrecombatMain);
    s.begin_cast(A, "Lightning Bolt");
    assert!(!s.candidates().contains(&"Slippery Bogle".into()));
    assert!(s.candidates().contains(&"Gray Ogre".into()));
    s.target(&["Memnite"]).pay().resolve();
    s.activate("A's Red Finger");
    assert!(!s.candidates().contains(&"Slippery Bogle".into()));
    s.target(&["Gray Ogre"]).resolve();
    s.priority(B).begin_cast(B, "Lightning Bolt");
    assert!(s.candidates().contains(&"Slippery Bogle".into()));
}

// "You can't be the target of spells or abilities your opponents control."
// [CR 113.1b, 613.10, 702.11c]
#[test]
fn a_player_with_hexproof() {
    let s = scene().battlefield(B, "Leyline of Sanctity; Mountain").battlefield(A, "Mountain");
    let mut s = s.hand(A, "Lightning Bolt").hand(B, "Lightning Bolt").start(A, PrecombatMain);
    s.begin_cast(A, "Lightning Bolt");
    assert_eq!(s.candidates(), ["A"]);
    s.target(&["A"]).pay().resolve();
    s.priority(B).begin_cast(B, "Lightning Bolt");
    assert_eq!(s.candidates().len(), 2);
}

// "This permanent can't be the target of [quality] spells your opponents control or abilities
// your opponents control from [quality] sources." [CR 702.11d]
#[test]
fn hexproof_from_black() {
    let s = scene().battlefield(B, "Knight of Grace; Black Finger; Gray Ogre");
    let s = s.battlefield(A, "Black Finger; Red Finger; 3 Swamp").hand(A, "Murder");
    let mut s = s.start(A, PrecombatMain);
    let knight = "Knight of Grace".to_string();
    s.begin_cast(A, "Murder");
    assert!(!s.candidates().contains(&knight));
    s.target(&["Gray Ogre"]).pay().resolve();
    s.activate("A's Black Finger");
    assert!(!s.candidates().contains(&knight));
    s.target(&["B"]).resolve();
    s.activate("Red Finger");
    assert!(s.candidates().contains(&knight));
    s.target(&["B"]).resolve();
    s.priority(B).activate("B's Black Finger");
    assert!(s.candidates().contains(&knight));
}

// What loses hexproof loses hexproof from a quality, and what looks for one finds the other.
// [CR 702.11e]
#[test]
fn variants_of_hexproof() {
    let s = scene().battlefield(B, "Knight of Grace; Slippery Bogle; Gray Ogre");
    let mut s = s.battlefield(A, "3 Swamp").hand(A, "Bare; Murder").start(A, PrecombatMain);
    s.cast_and_resolve(A, "Bare");
    s.begin_cast(A, "Murder");
    assert_eq!(s.candidates(), ["Knight of Grace", "Slippery Bogle", "Gray Ogre"]);

    let s = scene().battlefield(B, "Knight of Grace; Slippery Bogle; Gray Ogre");
    let mut s = s.hand(A, "Seeker").start(A, PrecombatMain);
    s.cast_and_resolve(A, "Seeker");
    assert_eq!(s.names(B, Zone::Battlefield), ["Gray Ogre"]);
}

// "As though they didn't have hexproof" is about hexproof from a quality as well, and about
// nothing else that stops targeting. [CR 609.4, 702.11e, 702.11h]
#[test]
fn glaring_spotlight() {
    let field = "Knight of Grace; Slippery Bogle; White Knight; Leyline of Sanctity";
    let s =
        scene().battlefield(B, field).battlefield(A, "Glaring Spotlight; Black Finger; 3 Forest");
    let mut s = s.start(A, PrecombatMain);
    s.activate("Black Finger");
    assert_eq!(s.candidates(), ["A", "Knight of Grace", "Slippery Bogle"]);
    s.target(&["Slippery Bogle"]);
    // Without it, the target has become illegal. [CR 608.2b]
    s.activate("Glaring Spotlight").pay().resolve();
    s.resolve();
    assert!(there(&s, B, "Slippery Bogle"));
}

// Its effect is about players too. [CR 702.11c, 702.11e]
#[test]
fn detection_tower() {
    let field = "Leyline of Sanctity; Slippery Bogle";
    let s = scene().battlefield(B, field).battlefield(A, "Detection Tower; Forest; Red Finger");
    let mut s = s.start(A, PrecombatMain);
    s.activate("Detection Tower");
    s.pay().resolve();
    s.activate("Red Finger");
    assert_eq!(s.candidates(), ["A", "B", "Slippery Bogle"]);
}

// "Hexproof from [A] and from [B]" is two abilities. [CR 702.11f, 702.11g]
#[test]
fn hexproof_from_two_colors() {
    let s = scene()
        .battlefield(B, "Both")
        .battlefield(A, "Black Finger; Red Finger; Prodigal Sorcerer");
    let mut s = s.start(A, PrecombatMain);
    for (from, can) in [("Black Finger", false), ("Red Finger", false), ("Prodigal Sorcerer", true)]
    {
        s.activate(from);
        assert_eq!(s.candidates().contains(&"Both".into()), can, "{from}");
        s.target(&["A"]).resolve();
    }
}

// ---- Shroud ----

// Not even by its controller. [CR 702.18a, 702.18b]
#[test]
fn shroud() {
    let field = "Lightning Greaves; Gray Ogre; Memnite; Red Finger; Ivory Mask";
    let mut s = scene().battlefield(A, field).battlefield(B, "Red Finger").start(A, PrecombatMain);
    s.activate("Lightning Greaves").target(&["Gray Ogre"]).pay().resolve();
    s.activate("A's Red Finger");
    assert_eq!(s.candidates(), ["B", "Memnite"]);
    s.target(&["B"]).resolve();
    // So they can't be moved to the creature that has them, but to another.
    s.activate("Lightning Greaves");
    assert_eq!(s.candidates(), ["Memnite"]);
    s.target(&["Memnite"]).pay().resolve();
    s.priority(B).activate("B's Red Finger");
    assert_eq!(s.candidates(), ["B", "Gray Ogre"]);
}

// ---- Indestructible ----

// It can't be destroyed, and lethal damage is ignored, but not toughness 0.
// [CR 702.12a, 702.12b, 702.12c, 704.5f]
#[test]
fn indestructible() {
    let s = scene().battlefield(B, "Darksteel Myr").battlefield(A, "3 Swamp; Vampire Nighthawk");
    let mut s = s.hand(A, "Murder; Red Wave; Weakness Field").start(A, PrecombatMain);
    s.cast_at(A, "Murder", "Darksteel Myr").pay().resolve();
    s.cast_and_resolve(A, "Red Wave");
    assert_eq!(s.damage("Darksteel Myr"), 2);
    assert!(there(&s, B, "Darksteel Myr"));
    s.cast_and_resolve(A, "Weakness Field");
    assert!(!there(&s, B, "Darksteel Myr"));
}

// ---- Lifelink ----

// Its controller gains that much life, whatever is dealt damage, and only once.
// [CR 120.3f, 702.15a, 702.15b, 702.15d, 702.15f]
#[test]
fn lifelink() {
    let s = scene().battlefield(A, "Linker").battlefield(B, "Gray Ogre").hand(A, "Fatal Kiss");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Fatal Kiss", "Gray Ogre").pay().resolve();
    assert_eq!((s.life(A), s.life(B)), (23, 20));
    s.to(DeclareAttackers).attack(&["Linker"]).to(EndCombat);
    assert_eq!((s.life(A), s.life(B)), (25, 18));
}

// Last-known information says whether it had lifelink, and wither. [CR 702.15c, 702.80b]
#[test]
fn lifelink_after_it_has_left() {
    let mut s =
        scene().battlefield(A, "Martyr").battlefield(B, "Hill Giant").start(A, PrecombatMain);
    s.activate("Martyr").target(&["Hill Giant"]).pay().resolve();
    assert_eq!(s.life(A), 22);
    assert_eq!((minus(&s, "Hill Giant"), s.damage("Hill Giant")), (2, 0));
}

// [CR 702.90d]
#[test]
fn infect_after_it_has_left() {
    let s = scene().battlefield(A, "Plaguer").battlefield(B, "Hill Giant");
    let mut s = s.start(A, PrecombatMain);
    s.activate("Plaguer").target(&["B"]).pay().resolve();
    assert_eq!((s.life(B), poison(&s, B)), (20, 2));
}

// Its owner gains the life if it has no controller. [CR 702.15b, 702.15d]
#[test]
fn lifelink_from_a_graveyard() {
    let mut s = scene().graveyard(A, "Ghost").start(A, PrecombatMain);
    s.activate("Ghost").target(&["B"]).resolve();
    assert_eq!((s.life(A), s.life(B)), (22, 18));
}

// Two sources are two events, but all the damage that one of them deals is one.
// [CR 119.9, 702.15e, 702.15e#1]
#[test]
fn lifelink_events() {
    let s = scene().battlefield(A, "Ajani's Pridemate; Linker; Vampire Nighthawk");
    let mut s = s.start(A, BeginCombat);
    s.to(DeclareAttackers).attack(&["Linker", "Vampire Nighthawk"]);
    s.to(DeclareBlockers).block(&[]).pass().pass().answer(Answer::Choose(0)).to(EndCombat);
    assert_eq!(s.life(A), 24);
    assert_eq!(size(&s, "Ajani's Pridemate"), (4, 4));

    let s = scene().battlefield(A, "Ajani's Pridemate; Tough Trampler").battlefield(B, "Memnite");
    let mut s = s.start(A, BeginCombat);
    s.to(DeclareAttackers).attack(&["Tough Trampler"]).to(DeclareBlockers);
    s.block(&[("Memnite", "Tough Trampler")]).pass().pass();
    s.divide(&[("Memnite", 1), ("B", 4)]).to(EndCombat);
    assert_eq!((s.life(A), s.life(B)), (25, 16));
    assert_eq!(size(&s, "Ajani's Pridemate"), (3, 3));
}

// Of 3 damage, 2 is prevented. The life gained for the other 1 is doubled.
// [CR 120.3d, 120.4d#1, 702.80a]
#[test]
fn boon_reflection_wither_and_lifelink() {
    let s = scene().battlefield(A, "Boon Reflection; Withering Linker");
    let mut s = s.battlefield(B, "Black Bear").hand(B, "Small Shield").start(A, BeginCombat);
    s.to(DeclareAttackers).attack(&["Withering Linker"]).to(DeclareBlockers);
    s.block(&[("Black Bear", "Withering Linker")]);
    s.priority(B).cast_at(B, "Small Shield", "Black Bear").pay().resolve();
    s.to(EndCombat);
    assert_eq!((minus(&s, "Black Bear"), s.damage("Black Bear")), (1, 0));
    assert_eq!(s.life(A), 22);
    assert_eq!((minus(&s, "Withering Linker"), s.damage("Withering Linker")), (0, 2));
}

// ---- Protection ----

// Damage, enchanting and equipping, blocking, targeting.
// [CR 702.16a, 702.16b, 702.16c, 702.16e, 702.16f, 702.16m]
#[test]
fn protection_from_black() {
    let s = scene().battlefield(A, "White Knight; Black Finger; Red Finger; Gray Ogre");
    let s = s.battlefield(B, "Black Bear; Hill Giant").hand(A, "Black Curse; Black Wave");
    let mut s = s.start(A, PrecombatMain);
    let knight = "White Knight".to_string();
    // Not even by what its controller controls.
    s.activate("Black Finger");
    assert!(!s.candidates().contains(&knight));
    s.target(&["B"]).resolve();
    s.activate("Red Finger");
    assert!(s.candidates().contains(&knight));
    s.target(&["B"]).resolve();
    s.begin_cast(A, "Black Curse");
    assert!(!s.candidates().contains(&knight));
    s.target(&["Hill Giant"]).pay().resolve();
    s.cast_and_resolve(A, "Black Wave");
    assert_eq!(
        s.names(A, Zone::Battlefield),
        ["White Knight", "Black Finger", "Red Finger", "Black Curse"]
    );
    assert_eq!(s.damage("White Knight"), 0);
}

// [CR 702.16f]
#[test]
fn black_creatures_cant_block_it() {
    let s =
        scene().battlefield(A, "White Knight; Gray Ogre").battlefield(B, "Black Bear; Hill Giant");
    let mut s = s.start(A, BeginCombat);
    s.to(DeclareAttackers).attack(&["White Knight", "Gray Ogre"]).to(DeclareBlockers);
    assert_eq!(s.can_block("Black Bear"), ["Gray Ogre"]);
    assert_eq!(s.can_block("Hill Giant"), ["White Knight", "Gray Ogre"]);
}

// Auras go to the graveyard, and Equipment stays on the battlefield.
// [CR 702.16c, 702.16d, 704.5m, 704.5n]
#[test]
fn mother_of_runes() {
    let s = scene()
        .battlefield(A, "Mother of Runes; Gray Ogre; Black Blade")
        .hand(A, "Black Curse; White Sash");
    let mut s = s.battlefield(B, "Mountain").hand(B, "Lightning Bolt").start(A, PrecombatMain);
    s.cast_at(A, "Black Curse", "Gray Ogre").pay().resolve();
    s.cast_at(A, "White Sash", "Gray Ogre").pay().resolve();
    s.activate("Black Blade").target(&["Gray Ogre"]).pay().resolve();
    s.activate("Mother of Runes").target(&["Gray Ogre"]).pass().pass();
    s.word(A, "black");
    assert!(!there(&s, A, "Black Curse"));
    assert_eq!(host(&s, "White Sash").as_deref(), Some("Gray Ogre"));
    assert_eq!(host(&s, "Black Blade"), None);
    // It can be activated, but not for that creature.
    s.activate("Black Blade");
    assert_eq!(s.candidates(), ["Mother of Runes"]);
}

// In response to a spell. [CR 608.2b, 702.16b]
#[test]
fn protection_in_response() {
    let s = scene().battlefield(A, "Mother of Runes; Gray Ogre").battlefield(B, "Mountain");
    let mut s = s.hand(B, "Lightning Bolt").start(B, PrecombatMain);
    s.cast_at(B, "Lightning Bolt", "Gray Ogre").pay();
    s.priority(A).activate("Mother of Runes").target(&["Gray Ogre"]).pass().pass();
    s.word(A, "red").resolve();
    assert_eq!(s.damage("Gray Ogre"), 0);
    assert!(there(&s, A, "Gray Ogre"));
    // Until end of turn.
    s.to_turn(A, Upkeep);
    assert!(!s.game.chars(s.permanent("Gray Ogre")).with(Keyword::Protection));
}

// A card type means sources that are permanents of that type, and other sources of it.
// [CR 702.16a, 702.16e]
#[test]
fn protection_from_artifacts() {
    let s = scene().battlefield(B, "Iron Hater").battlefield(A, "Red Finger; Memnite; Gray Ogre");
    let mut s = s.start(A, PrecombatMain);
    s.activate("Red Finger");
    assert!(!s.candidates().contains(&"Iron Hater".into()));
    s.target(&["B"]).resolve();
    s.to(DeclareAttackers).attack(&["Memnite"]).to(DeclareBlockers);
    s.block(&[("Iron Hater", "Memnite")]).to(EndCombat);
    assert!(there(&s, B, "Iron Hater") && !there(&s, A, "Memnite"));
}

// "From black and from red" is two abilities. [CR 702.16g, 702.16h, 702.16i]
#[test]
fn protection_from_two_colors() {
    let s = scene()
        .battlefield(B, "Rival")
        .battlefield(A, "Black Finger; Red Finger; Prodigal Sorcerer");
    let mut s = s.start(A, PrecombatMain);
    for (from, can) in [("Black Finger", false), ("Red Finger", false), ("Prodigal Sorcerer", true)]
    {
        s.activate(from);
        assert_eq!(s.candidates().contains(&"Rival".into()), can, "{from}");
        s.target(&["A"]).resolve();
    }
    let of = s.game.chars(s.permanent("Rival")).abilities.iter();
    assert_eq!(of.filter(|a| a.is(Keyword::Protection)).count(), 2);
}

// [CR 702.16j]
#[test]
fn protection_from_everything() {
    let s = scene()
        .battlefield(A, "Progenitus; Prodigal Sorcerer")
        .battlefield(B, "Hill Giant; Memnite");
    let mut s = s.hand(A, "Red Wave").start(A, PrecombatMain);
    s.activate("Prodigal Sorcerer");
    assert!(!s.candidates().contains(&"Progenitus".into()));
    s.target(&["B"]).resolve();
    s.cast_and_resolve(A, "Red Wave");
    assert_eq!(s.damage("Progenitus"), 0);
    s.to(DeclareAttackers).attack(&["Progenitus"]).to(DeclareBlockers);
    assert!(s.can_block("Hill Giant").is_empty());
}

// A player has it: no targeting, no damage. Life can still be lost. [CR 702.16b, 702.16e, 702.16j]
#[test]
fn the_one_ring() {
    let s = scene()
        .battlefield(A, "4 Forest")
        .battlefield(B, "Hill Giant; Mountain; Red Finger; Black Finger");
    let mut s = s.hand(A, "The One Ring").hand(B, "Red Wave").start(A, PrecombatMain);
    s.cast(A, "The One Ring").pay().resolve();
    s.resolve();
    s.activate("The One Ring").resolve();
    s.to_turn(B, PrecombatMain).activate("Red Finger");
    assert_eq!(s.candidates(), ["B", "Hill Giant"]);
    s.target(&["B"]).resolve();
    s.cast_and_resolve(B, "Red Wave");
    s.to(DeclareAttackers).attack(&["Hill Giant"]).to(EndCombat);
    assert_eq!((s.life(A), s.life(B)), (20, 17));
    // It is over when A's next turn begins, and the ring costs its first life.
    s.to_turn(A, Upkeep).resolve();
    assert_eq!(s.life(A), 19);
    s.priority(B).activate("Black Finger");
    assert_eq!(s.candidates(), ["A", "B", "Hill Giant"]);
}

// [CR 702.16k]
#[test]
fn protection_from_a_player() {
    let s = scene().battlefield(A, "3 Island").hand(A, "True-Name Nemesis");
    let s = s.battlefield(B, "Red Finger; Hill Giant").hand(B, "Red Wave").hand(A, "White Sash");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "True-Name Nemesis").pay().pass().pass().select(&["B"]);
    s.begin_cast(A, "White Sash");
    assert!(s.candidates().contains(&"True-Name Nemesis".into()));
    s.target(&["Hill Giant"]).pay().resolve();
    s.to_turn(B, PrecombatMain).activate("Red Finger");
    assert!(!s.candidates().contains(&"True-Name Nemesis".into()));
    s.target(&["A"]).resolve();
    s.cast_and_resolve(B, "Red Wave");
    assert_eq!(s.damage("True-Name Nemesis"), 0);
    s.to_turn(A, DeclareAttackers).attack(&["True-Name Nemesis"]).to(DeclareBlockers);
    assert!(s.can_block("Hill Giant").is_empty());
}

// "This effect doesn't remove this Aura", but others. [CR 702.16n]
#[test]
fn flickering_ward() {
    let s = scene().battlefield(A, "Gray Ogre; Plains").hand(A, "Flickering Ward; White Sash");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "White Sash", "Gray Ogre").pay().resolve();
    s.cast_at(A, "Flickering Ward", "Gray Ogre").pay().pass().pass().word(A, "white");
    assert!(there(&s, A, "Flickering Ward"));
    assert!(!there(&s, A, "White Sash"));
}

// "This effect doesn't remove Auras", but another protection does, and no Aura of these colors
// can be put on it. [CR 702.16n]
#[test]
fn spectra_ward() {
    let s = scene().battlefield(A, "Gray Ogre; 5 Plains; Mother of Runes");
    let mut s = s.hand(A, "Spectra Ward; White Sash; Black Curse").start(A, PrecombatMain);
    s.cast_at(A, "White Sash", "Gray Ogre").pay().resolve();
    s.cast_at(A, "Spectra Ward", "Gray Ogre").pay().resolve();
    assert!(there(&s, A, "Spectra Ward") && there(&s, A, "White Sash"));
    s.begin_cast(A, "Black Curse");
    assert_eq!(s.candidates(), ["Mother of Runes"]);

    let s = scene().battlefield(A, "Rival; 5 Plains").hand(A, "Spectra Ward; White Sash");
    let mut s = s.battlefield(B, "Black Bear").start(A, PrecombatMain);
    s.cast_at(A, "Spectra Ward", "Rival").pay().resolve();
    assert_eq!(size(&s, "Rival"), (3, 3));
}

// Only what was attached before stays, and only what its controller controls. [CR 702.16p]
#[test]
fn benevolent_blessing() {
    let s = scene().battlefield(A, "Gray Ogre; 2 Plains; Black Blade");
    let s = s.hand(A, "Black Curse; Benevolent Blessing").hand(B, "Black Curse");
    let mut s = s.start(B, PrecombatMain);
    s.cast_at(B, "Black Curse", "Gray Ogre").pay().resolve();
    s.to_turn(A, PrecombatMain);
    s.cast_at(A, "Black Curse", "Gray Ogre").pay().resolve();
    s.cast_at(A, "Benevolent Blessing", "Gray Ogre").pay().pass().pass().word(A, "black");
    assert!(there(&s, A, "Black Curse") && there(&s, A, "Benevolent Blessing"));
    assert!(!there(&s, B, "Black Curse"));
    // Nothing else that is black can be attached any more.
    assert!(!s.can_activate("Black Blade"));
}

// Each landwalk and protection ability is given. [CR 702.1c, 702.1c#1]
#[test]
fn concerted_effort() {
    let field = "Concerted Effort; Walker; Shield Bearer; Wind Drake; Gray Ogre";
    let mut s = scene().battlefield(A, field).battlefield(B, "Hill Giant").start(A, Upkeep);
    s.resolve();
    for name in ["Walker", "Shield Bearer", "Wind Drake", "Gray Ogre"] {
        let c = s.game.chars(s.permanent(name));
        assert!(c.has(Keyword::Flying) && c.with(Keyword::Landwalk), "{name}");
        assert!(!c.with(Keyword::Trample), "{name}");
        let protection = c.abilities.iter().filter(|a| a.is(Keyword::Protection)).count();
        assert_eq!(protection, if ["Walker", "Shield Bearer"].contains(&name) { 3 } else { 2 });
    }
    assert!(!s.game.chars(s.permanent("Hill Giant")).with(Keyword::Protection));
}

// The color is chosen for the token as it is created. [CR 614.12#1, 616.1g#1]
#[test]
fn tokens_of_voice_of_all() {
    let copying = r#"[(name: "Copying", mana_cost: "{0}", types: [Sorcery], abilities: [
      Spell(targets: [(what: [])], effects: [Create(token: CopyOf(of: Target(0)))])])]"#;
    let s = scene().define(copying).battlefield(A, "3 Plains; Doubling Season; Plains");
    let s = s.battlefield(B, "Black Finger; Red Finger").hand(A, "Voice of All; Copying");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Voice of All").pay().pass().pass().word(A, "white");
    s.cast_at(A, "Copying", "Voice of All")
        .pay()
        .pass()
        .pass()
        .expects(A, Reason::Replacement)
        .answer(Answer::Choose(0))
        .word(A, "black")
        .word(A, "red");
    s.priority(B).activate("Black Finger");
    assert_eq!(s.candidates().iter().filter(|n| *n == "Voice of All").count(), 2);
    s.target(&["B"]).resolve();
    s.priority(B).activate("Red Finger");
    assert_eq!(s.candidates().iter().filter(|n| *n == "Voice of All").count(), 2);
}

// No color was ever chosen for it. [CR 607.5a, 607.5a#1]
#[test]
fn unstable_shapeshifter_and_voice_of_all() {
    let s = scene()
        .battlefield(A, "4 Plains; Unstable Shapeshifter")
        .battlefield(B, "Black Finger; Red Finger");
    let mut s = s.hand(A, "Voice of All").start(A, PrecombatMain);
    s.cast(A, "Voice of All").pay().pass().pass().word(A, "black").resolve();
    assert!(!there(&s, A, "Unstable Shapeshifter"));
    for (from, n) in [("Black Finger", 1), ("Red Finger", 2)] {
        s.priority(B).activate(from);
        assert_eq!(s.candidates().iter().filter(|n| *n == "Voice of All").count(), n, "{from}");
        s.target(&["B"]).resolve();
    }
}

// ---- Wither, infect, and toxic ----

// Counters instead of marked damage, and nothing else changes for players.
// [CR 120.3a, 120.3d, 702.80a, 702.80d]
#[test]
fn wither() {
    let s = scene().battlefield(A, "Boggart Ram-Gang").battlefield(B, "Craw Wurm");
    let mut s = s.start(A, BeginCombat);
    s.to(DeclareAttackers).attack(&["Boggart Ram-Gang"]).to(DeclareBlockers);
    s.block(&[("Craw Wurm", "Boggart Ram-Gang")]).to(EndCombat);
    assert_eq!((minus(&s, "Craw Wurm"), s.damage("Craw Wurm")), (3, 0));
    assert_eq!(size(&s, "Craw Wurm"), (3, 1));

    let mut s = scene().battlefield(A, "Boggart Ram-Gang").start(A, BeginCombat);
    s.to(DeclareAttackers).attack(&["Boggart Ram-Gang"]).to(EndCombat);
    assert_eq!((s.life(B), poison(&s, B)), (17, 0));
}

// From wherever the damage is dealt, and as though it had wither. [CR 609.4, 702.80c]
#[test]
fn everlasting_torment() {
    let s = scene()
        .battlefield(A, "Everlasting Torment; White Knight; Linker")
        .battlefield(B, "Hill Giant");
    let mut s = s.hand(A, "Black Wave").start(A, PrecombatMain);
    s.cast_and_resolve(A, "Black Wave");
    assert_eq!((minus(&s, "Hill Giant"), s.damage("Hill Giant")), (2, 0));
    // Protection doesn't prevent damage that can't be prevented. [CR 615.12]
    assert_eq!(s.names(A, Zone::Battlefield), ["Everlasting Torment"]);
    assert_eq!(s.life(B), 18);
}

// [CR 120.3b, 120.3d, 702.90a, 702.90b, 702.90c, 702.90e, 702.90f]
#[test]
fn infect() {
    let s = scene().battlefield(A, "Glistener Elf").battlefield(B, "Hill Giant");
    let mut s = s.hand(A, "2 Sickening").start(A, PrecombatMain);
    s.cast_at(A, "Sickening", "Hill Giant").pay().resolve();
    assert_eq!((minus(&s, "Hill Giant"), s.damage("Hill Giant")), (2, 0));
    s.cast_at(A, "Sickening", "B").pay().resolve();
    assert_eq!((s.life(B), poison(&s, B)), (20, 2));
    s.to(DeclareAttackers).attack(&["Glistener Elf"]).to(EndCombat);
    assert_eq!((s.life(B), poison(&s, B)), (20, 3));
}

// The total of its toxic abilities, for combat damage to a player only.
// [CR 120.3g, 702.164a, 702.164b, 702.164c]
#[test]
fn toxic() {
    let mut s = scene().battlefield(A, "Toxic Twice").start(A, PrecombatMain);
    s.activate("Toxic Twice").target(&["B"]).resolve();
    assert_eq!((s.life(B), poison(&s, B)), (19, 0));
    s.to(DeclareAttackers).attack(&["Toxic Twice"]).to(EndCombat);
    assert_eq!((s.life(B), poison(&s, B)), (18, 3));
}
#[test]
fn venerated_rotpriest() {
    let s =
        scene().battlefield(A, "Venerated Rotpriest; Red Finger; Forest").hand(A, "Giant Growth");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Giant Growth", "Venerated Rotpriest").pay().target(&["B"]).resolve();
    assert_eq!(poison(&s, B), 1);
    s.resolve();
    s.activate("Red Finger").target(&["Venerated Rotpriest"]).resolve();
    assert_eq!(poison(&s, B), 1);
}

// ---- Having them twice, and two enchant abilities ----

// [CR 702.8b, 702.10d, 702.17c, 702.20c]
#[test]
fn twice_is_the_same() {
    let twice = r#"[(name: "Twice", mana_cost: "{0}", types: [Creature], power: 1, toughness: 9,
      abilities: [Keyword(Flash), Keyword(Flash), Keyword(Haste), Keyword(Haste), Keyword(Reach),
        Keyword(Reach), Keyword(Vigilance), Keyword(Vigilance)])]"#;
    let s = Scenario::new().define(twice).library(A, "8 Forest").library(B, "8 Forest");
    let mut s = s.battlefield(B, "Wind Drake").hand(A, "Twice").start(A, BeginCombat);
    s.cast_and_resolve(A, "Twice");
    s.to(DeclareAttackers).attack(&["Twice"]);
    assert!(!s.tapped("Twice"));
    s.to_turn(B, DeclareAttackers).attack(&["Wind Drake"]).to(DeclareBlockers);
    assert_eq!(s.can_block("Twice"), ["Wind Drake"]);
}

// Both apply, for targeting and for staying attached. [CR 702.5c]
#[test]
fn two_enchant_abilities() {
    let both = r#"[(name: "Bond", mana_cost: "{0}", types: [Enchantment], subtypes: ["Aura"],
      abilities: [Enchant([Type(Creature)]), Enchant([Type(Artifact)])]),
      (name: "Melt", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [Lasting(
        what: All([Type(Creature)]), does: [CardTypes(types: [Creature])])])])]"#;
    let s = Scenario::new().define(both).library(A, "8 Forest").library(B, "8 Forest");
    let s = s.battlefield(A, "Gray Ogre; Memnite; Glaring Spotlight").hand(A, "Bond; Melt");
    let mut s = s.start(A, PrecombatMain);
    s.begin_cast(A, "Bond");
    assert_eq!(s.candidates(), ["Memnite"]);
    s.target(&["Memnite"]).pay().resolve();
    assert!(there(&s, A, "Bond"));
    s.cast_and_resolve(A, "Melt");
    assert!(!there(&s, A, "Bond"));
}
