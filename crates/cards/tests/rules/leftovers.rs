//! Rules about single cards, and what few cards do: CR 400.7, 702.158, 702.161, 702.167c, 702.184c,
//! 707.13, 707.14, 729.1a.

use Step::*;
use mtg_cards::scenario::*;
use mtg_engine::{
    decision::{Kind, Reason},
    keywords::Keyword,
    state::ObjKind,
    types::{CardType, Sector},
};

const CARDS: &str = r#"[
  (name: "Kill", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [In(Battlefield)])], effects: [Destroy(Target(0))])]),
  (name: "Twin", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [Create(token: CopyOf(of: Target(0)))])]),
  (name: "Bolt Self", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [Damage(to: Target(0), amount: N(1))])]),
  (name: "Pain", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [LoseLife(who: You, amount: N(2))])]),
  (name: "Glow", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [PutCounters(kind: "rad", count: N(2), on: You)])]),
  (name: "Hush", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [In(Battlefield)])], effects: [Lasting(what: Target(0), does: [LoseAbilities])])]),
  (name: "Dig Up", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [In(Exile)])], effects: [Move(what: Target(0), to: Graveyard)])]),
  (name: "Rex", mana_cost: "{0}", types: [Creature], subtypes: ["Dinosaur"], power: 5, toughness: 5),
  (name: "Hatchling", mana_cost: "{0}", types: [Creature], subtypes: ["Dinosaur"], power: 2, toughness: 1),
  (name: "Hull", types: [Artifact], subtypes: ["Spacecraft"], abilities: [Keyword(Station)]),
]"#;

fn scene() -> Scenario {
    Scenario::new().define(CARDS)
}
fn is_creature(s: &Play, name: &str) -> bool {
    s.game.chars(s.permanent(name)).is(CardType::Creature)
}
fn counters(s: &Play, name: &str) -> u32 {
    s.game.object(s.permanent(name)).unwrap().counters.values().sum()
}
/// The mode with this name, of those Garth One-Eye can still choose.
fn garth(s: &mut Play, name: &str) {
    let all = ["Disenchant", "Braingeyser", "Terror", "Shivan Dragon", "Regrowth", "Black Lotus"];
    s.expects(A, Reason::ChooseWord).mode(all.iter().position(|n| *n == name).unwrap());
}

// ---- Copies of cards by name ----

// The card needn't be in the game. Its copy is cast for what it costs, and if it isn't, it ceases
// to exist. [CR 707.13, 704.5e]
#[test]
fn garth_one_eye() {
    let s = scene().battlefield(A, "Garth One-Eye; 6 Mountain; Hill Giant").hand(A, "Shock");
    let mut s = s.start(A, PrecombatMain);
    s.activate("Garth One-Eye").pass().pass();
    assert_eq!(s.options().len(), 6);
    garth(&mut s, "Shivan Dragon");
    s.expects(A, Reason::CastNow);
    assert_eq!(s.candidates(), ["Shivan Dragon"]);
    s.select(&["Shivan Dragon"]).pay();
    assert_eq!(s.stack(), ["Shivan Dragon"]);
    s.pass().pass();
    // It became a token.
    let dragon = s.permanent("Shivan Dragon");
    assert!(matches!(s.game.object(dragon).unwrap().kind, ObjKind::Token(_)));
    assert!(s.tapped("Mountain") && s.tapped("Mountain#6"));
}
// Each name once, for this one Garth. [CR 707.13, 607.2d]
#[test]
fn garth_chooses_each_name_once() {
    let s = scene().battlefield(A, "Garth One-Eye").library(A, "9 Swamp").library(B, "9 Swamp");
    let mut s = s.start(A, PrecombatMain);
    s.activate("Garth One-Eye").pass().pass();
    garth(&mut s, "Black Lotus");
    // Not cast, so it is gone.
    s.select(&[]).expects(A, Reason::Priority);
    assert!(s.game.observe(A).players[0].sideboard.is_empty());
    s.to_turn(A, PrecombatMain).activate("Garth One-Eye").pass().pass();
    assert_eq!(s.options().len(), 5);
    assert!(!s.options().contains(&Choice::Mode(5)));
    // Without the mana for it, it can't be cast.
    garth(&mut s, "Shivan Dragon");
    s.expects(A, Reason::Priority);
}
// The card is noted as it was in the graveyard. A copy is cast for nothing, and the creature is
// exiled instead of leaving in another way. [CR 707.14]
#[test]
fn magar_of_the_magic_strings() {
    let s = scene()
        .battlefield(A, "Magar of the Magic Strings; 2 Mountain; Swamp")
        .graveyard(A, "Divination");
    let s = s.hand(A, "Kill").library(A, "9 Swamp").library(B, "9 Swamp");
    let mut s = s.start(A, PrecombatMain);
    s.activate("Magar of the Magic Strings").target(&["Divination"]).pay().pass().pass();
    let puppet = *s.game.battlefield().last().unwrap();
    let c = s.game.chars(puppet);
    assert_eq!((&*c.name, c.power, c.toughness), ("", Some(3), Some(3)));
    // Everybody has seen which card it is.
    assert!(s.game.observe(B).battlefield.iter().any(|o| o.face.is_some()));
    s.to_turn(A, DeclareAttackers).answer(Answer::Attack(vec![(puppet, B.into())]));
    s.block(&[]).pass().pass();
    assert_eq!(s.life(B), 17);
    s.pass().pass().yes_no(A, Reason::May, true);
    s.select(&["Divination"]);
    assert_eq!(s.stack(), ["Divination"]);
    let hand = s.names(A, Zone::Hand).len();
    s.pass().pass();
    assert_eq!(s.names(A, Zone::Hand).len(), hand + 2);
    s.begin_cast(A, "Kill").answer(Answer::Select(vec![puppet.into()])).pay().pass().pass();
    assert_eq!(s.names(A, Zone::Exile), ["Divination"]);
}

// ---- Sectors ----

/// The sector chosen for the creature that is asked about.
fn assign(s: &mut Play, p: PlayerId, name: &str, to: Sector) {
    s.expects(p, Reason::AssignSector);
    assert_eq!(s.name(s.decision().about.unwrap()), name);
    s.choose(Choice::Sector(to));
}
fn sector(s: &Play, name: &str) -> Option<Sector> {
    let id = s.permanent(name);
    s.game.observe(B).battlefield.iter().find(|o| o.id == id).unwrap().sector
}
/// Space Beleren with creatures of both players in all sectors.
fn divided() -> Play {
    let s = scene().battlefield(A, "Space Beleren (5 loyalty); Hill Giant; Gray Ogre");
    let s = s.battlefield(B, "Memnite; Walking Corpse").hand(A, "2 Kill; Twin; Hush; Memnite");
    let mut s = s.library(A, "9 Swamp").library(B, "9 Swamp").start(A, PrecombatMain);
    // The other player first.
    assign(&mut s, B, "Memnite", Sector::Alpha);
    assign(&mut s, B, "Walking Corpse", Sector::Gamma);
    assign(&mut s, A, "Hill Giant", Sector::Alpha);
    assign(&mut s, A, "Gray Ogre", Sector::Beta);
    s
}

// Opponents assign first, before anyone has priority, and also what enters later. A copy has no
// sector of its own yet. [CR 702.158a, 702.158b, 702.158c, 704.5u]
#[test]
fn assigning_creatures_to_sectors() {
    let mut s = divided();
    s.expects(A, Reason::Priority);
    let all = ["Memnite", "Walking Corpse", "Hill Giant", "Gray Ogre", "Space Beleren"];
    let [alpha, beta, gamma] = Sector::ALL.map(Some);
    assert_eq!(all.map(|n| sector(&s, n)), [alpha, gamma, alpha, beta, None]);
    s.cast_at(A, "Twin", "Hill Giant").pass().pass();
    assign(&mut s, A, "Hill Giant", Sector::Beta);
    assert_eq!(s.options().len(), 1 + s.options().iter().filter(|c| **c != Choice::Pass).count());
    // They stay as they are until there is no space sculptor any more.
    s.cast_at(A, "Kill", "Space Beleren").pass().pass();
    assert_eq!(all[..4].iter().filter(|n| sector(&s, n).is_some()).count(), 0);
}
// An ability of a space sculptor on the stack is enough. [CR 702.158b]
#[test]
fn sectors_while_an_ability_waits() {
    let mut s = divided();
    s.activate_nth("Space Beleren", 1);
    s.cast_at(A, "Kill", "Space Beleren").pass().pass();
    assert_eq!(sector(&s, "Hill Giant"), Some(Sector::Alpha));
    s.pass().pass().expects(A, Reason::ChooseWord).choose(Choice::Sector(Sector::Alpha));
    assert_eq!(["Hill Giant", "Memnite", "Gray Ogre"].map(|n| counters(&s, n)), [1, 1, 0]);
    assert_eq!(sector(&s, "Hill Giant"), None);
}
// [CR 702.158d]
#[test]
fn destroying_a_sector() {
    let mut s = divided();
    s.activate_nth("Space Beleren", 2).pass().pass().choose(Choice::Sector(Sector::Alpha));
    assert_eq!(s.names(A, Zone::Battlefield), ["Gray Ogre"]);
    assert_eq!(s.names(B, Zone::Battlefield), ["Walking Corpse"]);
}
// Only from within the same sector. [CR 702.158e]
#[test]
fn blocking_within_a_sector() {
    let mut s = divided();
    s.activate("Space Beleren").pass().pass().attack(&["Hill Giant", "Gray Ogre"]);
    s.to(DeclareBlockers);
    assert_eq!(s.can_block("Memnite"), ["Hill Giant"]);
    assert!(s.can_block("Walking Corpse").is_empty());
    // Only this turn.
    let mut s = divided();
    s.attack(&["Hill Giant", "Gray Ogre"]).to(DeclareBlockers);
    assert_eq!(s.can_block("Memnite").len(), 2);
}

// ---- Living metal ----

// A creature only during its controller's turn. [CR 702.161a]
#[test]
fn living_metal() {
    let s = scene().battlefield(A, "Optimus Prime, Hero (transformed); Hill Giant");
    let s = s.library(A, "9 Swamp").library(B, "9 Swamp");
    let mut s = s.start(A, PrecombatMain);
    let name = "Optimus Prime, Autobot Leader";
    assert!(is_creature(&s, name) && s.game.chars(s.permanent(name)).is(CardType::Artifact));
    s.attack(&["Hill Giant"]).pass().pass().select(&["Hill Giant"]);
    assert_eq!(counters(&s, "Hill Giant"), 2);
    assert!(s.game.chars(s.permanent("Hill Giant")).with(Keyword::Trample));
    s.block(&[]).pass().pass();
    // It dealt combat damage to a player.
    s.pass().pass();
    assert!(is_creature(&s, "Optimus Prime, Hero"));
    let s = scene().battlefield(A, "Optimus Prime, Hero (transformed)").library(B, "9 Swamp");
    let mut s = s.start(A, PrecombatMain);
    s.to_turn(B, Upkeep);
    assert!(!is_creature(&s, name));
}

// ---- Craft ----

// It knows which card was exiled to craft it, as long as that is in exile. [CR 702.167c]
#[test]
fn what_was_used_to_craft() {
    let s = scene().battlefield(A, "Jade Seedstones; 7 Forest; Hill Giant").hand(A, "Dig Up");
    let mut s = s.start(A, PrecombatMain);
    s.activate("Jade Seedstones");
    s.pay().pass().pass();
    assert_eq!(s.names(A, Zone::Exile), ["Hill Giant"]);
    assert_eq!(s.stack(), ["Jadeheart Attendant ability"]);
    s.pass().pass();
    assert_eq!(s.life(A), 24);
    let s = scene().battlefield(A, "Jade Seedstones; 7 Forest; Hill Giant").hand(A, "Dig Up");
    let mut s = s.start(A, PrecombatMain);
    s.activate("Jade Seedstones");
    s.pay().pass().pass().cast_at(A, "Dig Up", "Hill Giant").pass().pass().pass().pass();
    assert_eq!(s.life(A), 20);
}

// "One or more", and they no longer count once they are gone from exile. [CR 702.167a, 702.167c]
#[test]
fn crafting_with_one_or_more() {
    let s = scene().battlefield(A, "Saheeli's Lattice; 5 Mountain; Rex; Hill Giant");
    let mut s = s.graveyard(A, "Hatchling").hand(A, "Dig Up").start(A, PrecombatMain);
    s.activate("Saheeli's Lattice").pay().expects(A, Reason::PayCost);
    let Kind::Select { from, min, max, .. } = &s.decision().kind else { panic!("which ones") };
    assert_eq!((from.len(), *min, *max), (2, 1, 2));
    s.select(&["Rex", "Hatchling"]).pass().pass();
    let size = |s: &Play| {
        let c = s.game.chars(s.permanent("Mastercraft Raptor"));
        (c.power, c.toughness)
    };
    assert_eq!(size(&s), (Some(7), Some(4)));
    s.cast_at(A, "Dig Up", "Rex").pass().pass();
    assert_eq!(size(&s), (Some(2), Some(4)));
}

// ---- Double-faced cards that are hidden ----

// Who may look at it sees both faces, and the others nothing. [CR 712.4, 712.14]
#[test]
fn a_double_faced_card_exiled_face_down() {
    let s = scene().library(A, "Optimus Prime, Hero; Hill Giant; Opt; Shock; 5 Swamp");
    let s = s.battlefield(A, "2 Island").hand(A, "Watcher for Tomorrow");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Watcher for Tomorrow").pass().pass().pass().pass();
    s.select(&["Optimus Prime, Hero"]);
    let seen = |p| s.game.observe(p).exile[0].face.clone();
    let face = seen(A).expect("A may look at it");
    assert_eq!(&*face.name, "Optimus Prime, Hero");
    let other = face.other.as_ref().expect("the back face too");
    assert_eq!(&*other.each[0].name, "Optimus Prime, Autobot Leader");
    assert!(seen(B).is_none());
    assert_eq!(&*s.game.observe(B).exile[0].chars.name, "");
}

// ---- Toughness instead of power ----

// [CR 702.184c, 702.184c#1, 510.1a]
#[test]
fn tapestry_warden() {
    let s =
        scene().battlefield(A, "Tapestry Warden; Hull; Hill Giant").battlefield(B, "Hull; Memnite");
    let mut s = s.start(A, PrecombatMain);
    s.activate("Hull").select(&["Tapestry Warden"]).pass().pass();
    // Its toughness is 4, and that of the other creature isn't greater than its power.
    assert_eq!(counters(&s, "Hull"), 4);
    s.activate("Hull");
    s.pass().pass();
    assert_eq!(counters(&s, "Hull"), 7);
    let mut s = scene().battlefield(A, "Tapestry Warden; Hill Giant").start(A, PrecombatMain);
    s.attack(&["Tapestry Warden", "Hill Giant"]).block(&[]).pass().pass();
    assert_eq!(s.life(B), 13);
}

// ---- Radiation ----

// Only what the ability of rad counters makes the player lose. [CR 729.1a]
#[test]
fn life_lost_from_radiation() {
    let s = scene().battlefield(A, "Strong, the Brutish Thespian").hand(A, "Pain; Glow");
    let mut s = s.library(A, "9 Shock").library(B, "9 Swamp").start(A, Upkeep);
    s.cast(A, "Pain").pass().pass();
    assert_eq!(s.life(A), 18);
    s.cast(A, "Glow").pass().pass().to(PrecombatMain).pass().pass();
    if let Kind::Select { from, .. } = s.decision().kind.clone() {
        s.answer(Answer::Select(from));
    }
    assert_eq!((s.life(A), s.names(A, Zone::Graveyard).len()), (20, 4));
}
