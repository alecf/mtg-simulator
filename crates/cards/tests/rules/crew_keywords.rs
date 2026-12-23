//! Keyword abilities of Equipment, Vehicles, Mounts, and Auras, those that create more creatures,
//! and those that add rules to an activated ability. CR 702.

use Step::*;
use mtg_cards::scenario::*;
use mtg_engine::types::{CardType, Color, ColorSet, Designation};

const CARDS: &str = r#"[
  (name: "Kill", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [Destroy(Target(0))])]),
  (name: "Smash", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Artifact)])], effects: [Destroy(Target(0))])]),
  (name: "Wreck", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Land)])], effects: [Destroy(Target(0))])]),
  (name: "Blank", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Artifact)])], effects: [
      Lasting(what: Target(0), does: [LoseAbilities], until: Forever)])]),
  (name: "Poke", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [
      Lasting(what: Target(0), does: [Boost(toughness: N(1))])])]),
  (name: "Twin", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [Create(token: CopyOf(of: Target(0)))])]),
  (name: "Twice", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [
      Damage(to: Target(0), amount: N(3)), Damage(to: Target(0), amount: N(3))])]),
  (name: "Flicker", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [
      Move(what: Target(0), to: Exile, slot: "it"),
      Move(what: Slot("it"), to: Battlefield, under: Owner)])]),
  (name: "Shrink", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [
      Lasting(what: Target(0), does: [Boost(toughness: N(-5))])])]),
  (name: "Weakling", types: [Creature], power: 0, toughness: 1, mana_cost: "{G}"),
  (name: "Moving Mirror", mana_cost: "{1}", types: [Artifact, Creature], subtypes: ["Equipment"],
    power: 1, toughness: 1, abilities: [Named(word: Equip, cost: [Mana("{0}")])]),
  (name: "Horde Leader", mana_cost: "{W}", types: [Creature], power: 1, toughness: 1, abilities: [
    Named(word: Mobilize, n: N(3))]),
  (name: "Double Squad", mana_cost: "{0}", types: [Creature], power: 1, toughness: 1, abilities: [
    Named(word: Squad, cost: [Mana("{G}")], name: "one"),
    Named(word: Squad, cost: [Mana("{1}")], name: "two")]),
  (name: "Double Offspring", mana_cost: "{0}", types: [Creature], power: 3, toughness: 3,
    abilities: [
      Named(word: Offspring, cost: [Mana("{G}")], name: "one"),
      Named(word: Offspring, cost: [Mana("{1}")], name: "two")]),
]"#;

fn scene() -> Scenario {
    Scenario::new().define(CARDS).library(A, "9 Forest").library(B, "9 Forest")
}
fn size(s: &Play, name: &str) -> (i32, i32) {
    let c = s.game.chars(s.permanent(name));
    (c.power.unwrap(), c.toughness.unwrap())
}
fn is_creature(s: &Play, name: &str) -> bool {
    s.game.chars(s.permanent(name)).is(CardType::Creature)
}
fn has_type(s: &Play, name: &str, subtype: &str) -> bool {
    s.game.chars(s.permanent(name)).subtypes.iter().any(|t| t.name() == subtype)
}
fn host(s: &Play, name: &str) -> Option<String> {
    let on = s.game.object(s.permanent(name)).unwrap().attached?;
    Some(s.name(on.object().unwrap()))
}
fn hand(s: &Play, p: PlayerId) -> usize {
    s.game.zone(Zone::Hand, p).len()
}
fn count(s: &Play, name: &str) -> usize {
    s.names(A, Zone::Battlefield).iter().filter(|n| *n == name).count()
}

// ---- Absorb ----

// "If a source would deal damage to this creature, prevent N of that damage", from any one source
// at any one time. Several instances apply separately. [CR 702.64a, 702.64b, 702.64c]
#[test]
fn absorb() {
    // Two sources at once, and one source twice.
    let s = scene().battlefield(A, "Memnite; Gray Ogre").battlefield(B, "Lymph Sliver");
    let mut s = s.hand(A, "Twice").start(A, BeginCombat);
    s.attack(&["Memnite", "Gray Ogre"]);
    s.block(&[("Lymph Sliver", "Gray Ogre")]).to(CombatDamage);
    assert_eq!(s.damage("Lymph Sliver"), 1);
    let s = scene().battlefield(B, "Lymph Sliver").hand(A, "Twice").start(A, PrecombatMain);
    let mut s = s;
    s.cast_at(A, "Twice", "Lymph Sliver").pass().pass();
    // 2 and 2 are enough for a 3/3.
    assert_eq!(s.names(B, Zone::Graveyard), ["Lymph Sliver"]);
    // With two of them, each has two instances.
    let s = scene().battlefield(B, "2 Lymph Sliver").hand(A, "Twice").start(A, PrecombatMain);
    let mut s = s;
    s.cast_at(A, "Twice", "Lymph Sliver").pass().pass();
    while s.decision().reason == Reason::Replacement {
        s.answer(Answer::Choose(0));
    }
    assert_eq!(s.damage("Lymph Sliver"), 2);
}

// ---- Fortify ----

// "Attach this Fortification to target land you control. Activate only as a sorcery."
// [CR 702.67a, 702.67c, 301.6]
#[test]
fn fortify() {
    let s = scene().battlefield(A, "Darksteel Garrison; 3 Forest; Plains; Memnite");
    let s = s.battlefield(B, "Island").hand(A, "Wreck").start(A, Upkeep);
    let mut s = s;
    assert!(!s.can_activate("Darksteel Garrison"));
    s.to(PrecombatMain).activate("Darksteel Garrison");
    assert_eq!(s.candidates(), ["Forest", "Forest", "Forest", "Plains"]);
    s.target(&["Plains"]).pay().resolve();
    assert_eq!(host(&s, "Darksteel Garrison").unwrap(), "Plains");
    s.cast_at(A, "Wreck", "Plains").resolve();
    assert_eq!(count(&s, "Plains"), 1);
    s.activate("Plains").target(&["Memnite"]).resolve();
    assert_eq!(size(&s, "Memnite"), (2, 2));
}

// ---- Umbra armor ----

// "If enchanted permanent would be destroyed, instead remove all damage marked on it and destroy
// this Aura." [CR 702.89a]
#[test]
fn umbra_armor() {
    let s = scene().battlefield(A, "Runeclaw Bear; Hyena Umbra (on Runeclaw Bear)");
    let mut s = s.hand(B, "Shock; 2 Kill").battlefield(B, "Mountain").start(A, Upkeep);
    assert_eq!(size(&s, "Runeclaw Bear"), (3, 3));
    s.cast_at(B, "Shock", "Runeclaw Bear").resolve();
    assert_eq!(s.damage("Runeclaw Bear"), 2);
    s.cast_at(B, "Kill", "Runeclaw Bear").resolve();
    assert_eq!((s.damage("Runeclaw Bear"), size(&s, "Runeclaw Bear")), (0, (2, 2)));
    assert_eq!(s.names(A, Zone::Graveyard), ["Hyena Umbra"]);
    s.cast_at(B, "Kill", "Runeclaw Bear").resolve();
    assert_eq!(s.names(A, Zone::Graveyard), ["Hyena Umbra", "Runeclaw Bear"]);
}
// Lethal damage too, but not when it is put into the graveyard otherwise. [CR 702.89a, 704.5f]
#[test]
fn umbra_armor_and_damage() {
    let s = scene().battlefield(A, "Memnite; Hyena Umbra (on Memnite)").hand(B, "Twice");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(B, "Twice", "Memnite").resolve();
    assert_eq!((s.damage("Memnite"), size(&s, "Memnite")), (0, (1, 1)));
    let s = scene().battlefield(A, "Memnite; Hyena Umbra (on Memnite)");
    let mut s = s.hand(B, "Shrink").start(A, PrecombatMain);
    s.cast_at(B, "Shrink", "Memnite").pass().pass();
    while s.decision().reason == Reason::GraveyardOrder {
        let Kind::Select { from, .. } = s.decision().kind.clone() else { unreachable!() };
        s.answer(Answer::Select(from));
    }
    assert!(s.names(A, Zone::Graveyard).contains(&"Memnite".into()));
}

// ---- Equipment that comes with a creature ----

// "When this Equipment enters, create a 0/0 black Phyrexian Germ", "a 2/2 red Rebel", "a 1/1
// colorless Hero creature token, then attach this Equipment to it."
// [CR 702.92a, 702.163a, 702.182a]
#[test]
fn equipment_with_a_creature() {
    let cases = [
        ("Flayer Husk", "Phyrexian Germ Token", (1, 1), Some(Color::Black)),
        ("Bladehold War-Whip", "Rebel Token", (2, 2), Some(Color::Red)),
        ("Dragoon's Lance", "Hero Token", (2, 1), None),
    ];
    for (card, token, pt, color) in cases {
        let s = scene().battlefield(A, "2 Plains; Mountain").hand(A, card);
        let mut s = s.start(A, PrecombatMain);
        s.cast(A, card).resolve().resolve();
        assert_eq!(host(&s, card).as_deref(), Some(token));
        assert_eq!(size(&s, token), pt, "{card}");
        let c = s.game.chars(s.permanent(token));
        assert_eq!(c.colors, ColorSet::from_iter(color), "{card}");
        // Without it, the Germ dies.
        s.game.chars(s.permanent(card));
        assert!(c.is(CardType::Creature));
    }
}
#[test] // [CR 702.92a, 704.5f]
fn a_germ_without_its_equipment() {
    let s = scene().battlefield(A, "Plains").hand(A, "Flayer Husk; Smash");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Flayer Husk").resolve().resolve();
    s.cast_at(A, "Smash", "Flayer Husk").resolve();
    assert_eq!(count(&s, "Phyrexian Germ Token"), 0);
}

// ---- Crew ----

// "Tap any number of other untapped creatures you control with total power N or greater: This
// permanent becomes an artifact creature until end of turn." Until then it has no power or
// toughness. [CR 702.122a, 301.7, 301.7a, 301.7b, 302.6]
#[test]
fn crew() {
    let s = scene().battlefield(A, "Bomat Bazaar Barge; Memnite (sick); Gray Ogre; Weakling");
    let s = s.battlefield(A, "Hill Giant (tapped)").battlefield(B, "Hill Giant");
    let mut s = s.start(A, PrecombatMain);
    let c = s.game.chars(s.permanent("Bomat Bazaar Barge"));
    assert_eq!((c.power, c.toughness), (None, None));
    s.activate("Bomat Bazaar Barge").expects(A, Reason::PayCost);
    assert_eq!(s.candidates(), ["Memnite", "Gray Ogre", "Weakling"]);
    s.select(&["Memnite", "Gray Ogre"]);
    assert!(s.tapped("Memnite") && s.tapped("Gray Ogre") && !s.tapped("Weakling"));
    assert!(!is_creature(&s, "Bomat Bazaar Barge"));
    s.resolve();
    assert_eq!(size(&s, "Bomat Bazaar Barge"), (5, 5));
    let c = s.game.chars(s.permanent("Bomat Bazaar Barge"));
    assert!(c.is(CardType::Artifact) && has_type(&s, "Bomat Bazaar Barge", "Vehicle"));
    s.attack(&["Bomat Bazaar Barge"]).to(PostcombatMain);
    assert_eq!(s.life(B), 15);
    s.to_turn(B, Upkeep);
    assert!(!is_creature(&s, "Bomat Bazaar Barge"));
}
// Not with too little power, and not by itself once it is a creature. [CR 702.122a]
#[test]
fn crew_without_enough() {
    let on = |creatures: &str| {
        let s = scene().battlefield(A, "Bomat Bazaar Barge").battlefield(A, creatures);
        s.start(A, PrecombatMain)
    };
    assert!(!on("Gray Ogre; Weakling").can_activate("Bomat Bazaar Barge"));
    let mut s = on("Hill Giant");
    s.activate("Bomat Bazaar Barge").select(&["Hill Giant"]).resolve();
    assert!(is_creature(&s, "Bomat Bazaar Barge"));
    assert!(!s.can_activate("Bomat Bazaar Barge"));
}
// "Whenever this creature crews a Vehicle": when it is tapped for that. The bonus is there before
// the Vehicle is a creature. [CR 702.122b, 208.3a#1]
#[test]
fn veteran_motorist() {
    let s = scene().battlefield(A, "Bomat Bazaar Barge; Veteran Motorist; Brass Squire");
    let mut s = s.battlefield(A, "Rabbit Battery").start(A, PrecombatMain);
    s.activate("Bomat Bazaar Barge").select(&["Veteran Motorist"]);
    assert_eq!(s.stack().len(), 2);
    s.resolve();
    assert!(!is_creature(&s, "Bomat Bazaar Barge"));
    s.resolve();
    assert_eq!(size(&s, "Bomat Bazaar Barge"), (6, 6));
    // Tapped for something else, it doesn't crew.
    let s = scene().battlefield(A, "Quilled Charger; Veteran Motorist").start(A, PrecombatMain);
    let mut s = s;
    s.activate("Quilled Charger").select(&["Veteran Motorist"]);
    assert_eq!(s.stack().len(), 1);
}
// "Target creature that crewed it this turn". [CR 702.122c]
#[test]
fn getaway_car() {
    let s = scene().battlefield(A, "Getaway Car; Memnite; Gray Ogre").start(A, PrecombatMain);
    let mut s = s;
    s.activate("Getaway Car").select(&["Memnite"]).resolve();
    s.attack(&["Getaway Car"]);
    assert_eq!(s.candidates(), ["Memnite"]);
    s.target(&["Memnite"]).resolve();
    assert_eq!(s.names(A, Zone::Hand), ["Memnite"]);
}
// Only this turn. [CR 702.122c]
#[test]
fn getaway_car_later() {
    let s = scene().battlefield(A, "Getaway Car; Memnite; Gray Ogre").start(A, PrecombatMain);
    let mut s = s;
    s.activate("Getaway Car").select(&["Memnite"]).resolve();
    s.to_turn(B, Upkeep).to_turn(A, PrecombatMain);
    s.activate("Getaway Car").select(&["Gray Ogre"]).resolve();
    s.attack(&["Getaway Car"]);
    assert_eq!(s.candidates(), ["Gray Ogre"]);
}
// It can't be tapped for the cost. [CR 702.122d]
#[test]
fn revoke_privileges() {
    let s = scene()
        .battlefield(A, "Getaway Car; Quilled Charger; Hill Giant")
        .battlefield(B, "Revoke Privileges (on Hill Giant)");
    let mut s = s.start(A, PrecombatMain);
    assert!(s.can_activate("Quilled Charger"), "saddling is allowed");
    assert!(!s.can_attack().contains(&"Hill Giant".into()));
    s.activate("Getaway Car");
    assert_eq!(s.candidates(), ["Quilled Charger"]);
}
// "Whenever this Vehicle becomes crewed for the first time each turn, if it was crewed by exactly
// two creatures": as the ability resolves, and only those that paid for it. [CR 702.122e]
#[test]
fn becoming_crewed() {
    let on = || {
        let s = scene().battlefield(A, "Mighty Servant of Leuk-o; Hill Giant; Gray Ogre; Memnite");
        s.battlefield(A, "Runeclaw Bear; Goblin Piker; 3 Weakling").start(A, PrecombatMain)
    };
    let mut s = on();
    s.activate("Mighty Servant of Leuk-o").select(&["Hill Giant", "Memnite"]);
    assert_eq!(s.stack().len(), 1);
    s.pass().pass();
    assert_eq!(s.stack().len(), 1, "now it has triggered");
    // Crewed again in response: this one is about the first time.
    s.activate("Mighty Servant of Leuk-o").select(&["Gray Ogre", "Runeclaw Bear"]).pass().pass();
    assert_eq!(s.stack().len(), 1);
    s.resolve().attack(&["Mighty Servant of Leuk-o"]).to(CombatDamage).resolve();
    assert_eq!((s.life(B), hand(&s, A)), (14, 2));
    // With three creatures the first time, not even with two the second time.
    let mut s = on();
    s.activate("Mighty Servant of Leuk-o").select(&["Hill Giant", "Memnite", "Weakling"]);
    s.resolve();
    assert!(s.stack().is_empty());
    s.activate("Mighty Servant of Leuk-o").select(&["Gray Ogre", "Runeclaw Bear"]).resolve();
    assert!(s.stack().is_empty());
}

// ---- Saddle ----

// "Tap any number of other untapped creatures you control with total power N or greater: This
// permanent becomes saddled until end of turn. Activate only as a sorcery."
// [CR 702.171a, 702.171b, 702.171c]
#[test]
fn saddle() {
    let s = scene().battlefield(A, "Giant Beaver; Hill Giant; Gray Ogre").hand(A, "Twin");
    let mut s = s.start(A, Upkeep);
    assert!(!s.can_activate("Giant Beaver"));
    s.to(PrecombatMain).activate("Giant Beaver").select(&["Hill Giant"]).resolve();
    let saddled = |s: &Play, name| {
        s.game.chars(s.permanent(name)).designations.contains(Designation::Saddled)
    };
    assert!(saddled(&s, "Giant Beaver"));
    // That isn't copied.
    s.cast_at(A, "Twin", "Giant Beaver").resolve();
    assert!(!saddled(&s, "Giant Beaver#2"));
    s.attack(&["Giant Beaver"]);
    assert_eq!(s.candidates(), ["Hill Giant"]);
    s.target(&["Hill Giant"]).resolve();
    assert_eq!(size(&s, "Hill Giant"), (4, 4));
    s.to_turn(B, Upkeep);
    assert!(!saddled(&s, "Giant Beaver"));
}
// Without it, nothing triggers. [CR 702.171b]
#[test]
fn attacking_while_saddled() {
    for (saddled, pt) in [(true, (5, 5)), (false, (4, 3))] {
        let s = scene().battlefield(A, "Quilled Charger; Gray Ogre").start(A, PrecombatMain);
        let mut s = s;
        if saddled {
            s.activate("Quilled Charger").select(&["Gray Ogre"]).resolve();
        }
        s.attack(&["Quilled Charger"]).to(DeclareBlockers);
        assert_eq!(size(&s, "Quilled Charger"), pt);
    }
}

// ---- Reconfigure ----

// "Attach this permanent to another target creature you control" and "Unattach this permanent.
// Activate only if this permanent is attached to a creature". While it is attached it isn't a
// creature. [CR 702.151a, 702.151b, 301.5c]
#[test]
fn reconfigure() {
    let s = scene().battlefield(A, "Rabbit Battery; Memnite; 2 Mountain").start(A, PrecombatMain);
    let mut s = s;
    s.activate("Rabbit Battery");
    assert_eq!(s.candidates(), ["Memnite"]);
    s.target(&["Memnite"]).pay().resolve();
    assert_eq!(host(&s, "Rabbit Battery").as_deref(), Some("Memnite"));
    assert_eq!((size(&s, "Memnite"), is_creature(&s, "Rabbit Battery")), ((2, 2), false));
    // Its creature types go too. [CR 205.1a]
    assert!(!has_type(&s, "Rabbit Battery", "Rabbit"));
    // Now both could be activated.
    s.activate_nth("Rabbit Battery", 1).pay().resolve();
    assert_eq!((host(&s, "Rabbit Battery"), is_creature(&s, "Rabbit Battery")), (None, true));
    assert_eq!(size(&s, "Memnite"), (1, 1));
}
// However it is attached, and even if it loses its abilities after that. It is a creature again
// when what it is attached to has left. [CR 702.151b]
#[test]
fn reconfigure_without_abilities() {
    let s = scene().battlefield(A, "Rabbit Battery; Memnite; Brass Squire");
    let mut s = s.hand(A, "Blank; Kill").start(A, PrecombatMain);
    s.activate("Brass Squire").target(&["Rabbit Battery"]).target(&["Memnite"]).resolve();
    assert!(!is_creature(&s, "Rabbit Battery"));
    s.cast_at(A, "Blank", "Rabbit Battery").resolve();
    assert!(!is_creature(&s, "Rabbit Battery"));
    assert_eq!(host(&s, "Rabbit Battery").as_deref(), Some("Memnite"));
    s.cast_at(A, "Kill", "Memnite").resolve();
    assert!(is_creature(&s, "Rabbit Battery"));
}
// Another Equipment that is a creature can't equip anything. [CR 301.5c]
#[test]
fn an_equipment_creature_without_reconfigure() {
    let s = scene().battlefield(A, "Moving Mirror; Memnite").start(A, PrecombatMain);
    let mut s = s;
    s.activate("Moving Mirror").target(&["Memnite"]).resolve();
    assert_eq!(host(&s, "Moving Mirror"), None);
}

// ---- More creatures ----

// "Whenever this creature attacks, create N 1/1 red Warrior creature tokens. Those tokens enter
// tapped and attacking. Sacrifice them at the beginning of the next end step." [CR 702.181a]
#[test]
fn mobilize() {
    let s = scene().battlefield(A, "Horde Leader").start(A, BeginCombat);
    let mut s = s;
    s.attack(&["Horde Leader"]).resolve();
    assert_eq!(count(&s, "Warrior Token"), 3);
    assert!(s.tapped("Warrior Token") && size(&s, "Warrior Token") == (1, 1));
    s.to(PostcombatMain);
    assert_eq!(s.life(B), 16);
    s.to(End).resolve();
    assert_eq!(count(&s, "Warrior Token"), 0);
    // It is only its controller's sacrifice of those.
    assert_eq!(count(&s, "Horde Leader"), 1);
}
// One that has gone doesn't make another be sacrificed. [CR 702.181a]
#[test]
fn mobilize_with_one_gone() {
    let s = scene().battlefield(A, "Horde Leader; Memnite").hand(A, "Kill").start(A, BeginCombat);
    let mut s = s;
    s.attack(&["Horde Leader"]).resolve();
    s.cast_at(A, "Kill", "Warrior Token").resolve();
    s.to(End).resolve();
    assert_eq!((count(&s, "Warrior Token"), count(&s, "Memnite")), (0, 1));
}

// "As an additional cost to cast this spell, you may pay [cost] any number of times" and "When
// this creature enters, if its squad cost was paid, create a token that's a copy of it for each
// time". [CR 702.157a]
#[test]
fn squad() {
    let s = scene().battlefield(A, "8 Plains").hand(A, "Ultramarines Honour Guard; Twin");
    let mut s = s.start(A, PrecombatMain);
    s.begin_cast(A, "Ultramarines Honour Guard").expects(A, Reason::OptionalCosts);
    let paid = *s.options().iter().find(|c| !matches!(c, Choice::Done)).unwrap();
    s.choose(paid).choose(paid).pay().resolve();
    assert_eq!(s.stack().len(), 1);
    s.resolve();
    // The copies weren't cast.
    assert!(s.stack().is_empty());
    assert_eq!(count(&s, "Ultramarines Honour Guard"), 3);
    assert_eq!(size(&s, "Ultramarines Honour Guard"), (4, 4));
}
// Each instance is paid for separately, and triggers for its own payments. [CR 702.157b, 702.175b]
#[test]
fn several_instances() {
    for card in ["Double Squad", "Double Offspring"] {
        let s = scene().battlefield(A, "2 Forest").hand(A, card).start(A, PrecombatMain);
        let mut s = s;
        s.begin_cast(A, card).expects(A, Reason::OptionalCosts);
        let first = s.options()[0];
        s.choose(first);
        while s.decision().reason == Reason::OptionalCosts {
            s.choose(Choice::Done);
        }
        s.pay().resolve();
        assert_eq!(s.stack().len(), 1, "{card}");
        s.resolve();
        assert_eq!(count(&s, card), 2);
    }
}

// "You may pay an additional [cost] as you cast this spell" and "When this permanent enters, if
// its offspring cost was paid, create a token that's a copy of it, except it's 1/1."
// [CR 702.175a]
#[test]
fn offspring() {
    let s = scene().battlefield(A, "3 Plains").hand(A, "Flowerfoot Swordmaster; Twin; 2 Poke");
    let mut s = s.start(A, PrecombatMain);
    s.begin_cast(A, "Flowerfoot Swordmaster").expects(A, Reason::OptionalCosts);
    let paid = *s.options().iter().find(|c| !matches!(c, Choice::Done)).unwrap();
    s.choose(paid).pay().resolve().resolve();
    assert_eq!(size(&s, "Flowerfoot Swordmaster#1"), (1, 2));
    assert_eq!(size(&s, "Flowerfoot Swordmaster#2"), (1, 1));
    // Being 1/1 is copiable. [CR 707.9b]
    s.cast_at(A, "Twin", "Flowerfoot Swordmaster#2").resolve().resolve();
    assert_eq!(size(&s, "Flowerfoot Swordmaster#3").1, 1);
}
// Not if it wasn't paid, and not for the new object if it leaves and comes back.
// [CR 702.175a, 400.7]
#[test]
fn offspring_not_paid() {
    let s = scene().battlefield(A, "3 Plains").hand(A, "2 Flowerfoot Swordmaster; Flicker");
    let mut s = s.start(A, PrecombatMain);
    s.begin_cast(A, "Flowerfoot Swordmaster").choose(Choice::Done).pay().resolve();
    assert!(s.stack().is_empty());
    let first = s.permanent("Flowerfoot Swordmaster");
    // It also triggers because it is the target.
    s.cast_at(A, "Flicker", "Flowerfoot Swordmaster").resolve().resolve();
    assert_ne!(s.permanent("Flowerfoot Swordmaster"), first);
    assert!(s.stack().is_empty());
    assert_eq!(count(&s, "Flowerfoot Swordmaster"), 1);
}

// ---- Impending ----

// "You may choose to pay [cost] rather than pay this spell's mana cost", "it enters with N time
// counters on it", "As long as [it] was paid and it has a time counter on it, it's not a
// creature", and "At the beginning of your end step, ... remove a time counter from it."
// [CR 702.176a]
#[test]
fn impending() {
    let s = scene().battlefield(A, "4 Mountain").hand(A, "Overlord of the Boilerbilges; Twin");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Overlord of the Boilerbilges");
    // It is a creature spell all the same.
    assert!(s.game.chars(s.game.zone(Zone::Stack, A)[0]).is(CardType::Creature));
    s.pass().pass().target(&["B"]).resolve();
    assert_eq!(s.life(B), 16);
    let name = "Overlord of the Boilerbilges";
    let time = |s: &Play| s.game.object(s.permanent(name)).unwrap().counters.values().sum::<u32>();
    assert_eq!((time(&s), is_creature(&s, name)), (4, false));
    for left in [3, 2, 1, 0] {
        s.to(End).resolve();
        assert_eq!((time(&s), is_creature(&s, name)), (left, left == 0));
        // Only in its controller's end step.
        s.to_turn(B, End).to_turn(A, PrecombatMain);
        assert_eq!(time(&s), left);
    }
    // A copy is a creature from the start, without counters.
    s.cast_at(A, "Twin", name).pass().pass().target(&["B"]).resolve();
    let copy = s.permanent("Overlord of the Boilerbilges#2");
    assert!(s.game.chars(copy).is(CardType::Creature));
    assert!(s.game.object(copy).unwrap().counters.is_empty());
}
// Cast for its mana cost, it is a creature with no counters. [CR 702.176a]
#[test]
fn not_impending() {
    let s = scene().battlefield(A, "6 Mountain").hand(A, "Overlord of the Boilerbilges");
    let mut s = s.start(A, PrecombatMain);
    s.begin_cast(A, "Overlord of the Boilerbilges").expects(A, Reason::WhichCost);
    s.choose(Choice::NormalCost).pay().pass().pass().target(&["B"]).resolve();
    assert_eq!(size(&s, "Overlord of the Boilerbilges"), (5, 5));
}

// ---- Boast ----

// "Activate only if this creature attacked this turn and only once each turn." [CR 702.142a]
#[test]
fn boast() {
    let s = scene().battlefield(A, "Dragonkin Berserker; 5 Mountain; 4 Mountain; Memnite");
    let mut s = s.start(A, PrecombatMain);
    assert!(!s.can_activate("Dragonkin Berserker"));
    s.attack(&["Dragonkin Berserker"]);
    s.activate("Dragonkin Berserker").pay().resolve();
    assert_eq!(size(&s, "Dragon Token"), (5, 5));
    assert!(!s.can_activate("Dragonkin Berserker"));
    // Next turn it costs {1} less. [CR 702.142b]
    s.to_turn(B, Upkeep).to_turn(A, PrecombatMain);
    assert!(!s.can_activate("Dragonkin Berserker"));
    s.attack(&["Dragonkin Berserker"]).activate("Dragonkin Berserker").pay();
    let untapped = |s: &Play| {
        let all = s.game.zone(Zone::Battlefield, A).iter().map(|o| s.game.object(*o).unwrap());
        all.filter(|o| !o.tapped && &*s.game.chars(o.id).name == "Mountain").count()
    };
    assert_eq!(untapped(&s), 5);
}
// "Whenever you activate a boast ability". [CR 702.142b, 602.2b]
#[test]
fn frenzied_raider() {
    let s = scene().battlefield(A, "Dragonkin Berserker; 6 Mountain; Frenzied Raider");
    let mut s = s.battlefield(A, "Draconautics Engineer").start(A, BeginCombat);
    s.attack(&["Dragonkin Berserker"]).activate("Dragonkin Berserker").pay();
    assert_eq!(s.stack().len(), 2);
    s.resolve();
    assert_eq!(size(&s, "Frenzied Raider"), (3, 3));
    s.resolve().activate("Draconautics Engineer").pay();
    assert_eq!(s.stack().len(), 1, "that isn't boasting");
}

// ---- Exhaust ----

// "Activate only once": not each turn, but at all. Another exhaust ability of the same object is
// another ability, and a new object can activate it again. [CR 702.177a, 400.7]
#[test]
fn exhaust() {
    let s = scene().battlefield(A, "Draconautics Engineer; 6 Mountain").hand(A, "Flicker");
    let mut s = s.start(A, PrecombatMain);
    let abilities = |s: &Play| {
        let it = s.permanent("Draconautics Engineer");
        let is = |c: &&Choice| matches!(c, Choice::Activate { obj, .. } if *obj == it);
        s.options().iter().filter(is).count()
    };
    assert_eq!(abilities(&s), 2);
    s.activate("Draconautics Engineer").pay().resolve();
    assert_eq!(size(&s, "Draconautics Engineer"), (3, 3));
    assert_eq!(abilities(&s), 1);
    s.to_turn(B, Upkeep).to_turn(A, PrecombatMain);
    assert_eq!(abilities(&s), 1);
    s.activate("Draconautics Engineer").pay().resolve();
    assert_eq!((count(&s, "Dinosaur Dragon Token"), abilities(&s)), (1, 0));
    s.to_turn(B, Upkeep).to_turn(A, PrecombatMain);
    s.cast_at(A, "Flicker", "Draconautics Engineer").resolve();
    assert_eq!(abilities(&s), 2);
}
// "During your turn, as long as you haven't activated an exhaust ability this turn, you may
// activate exhaust abilities as though they haven't been activated." Once the player has begun to
// activate the Refueler's, Loot's mana ability can't be used to pay for it. [CR 702.177b#1]
#[test]
fn elvish_refueler() {
    let s = scene().battlefield(A, "Elvish Refueler; Loot, the Pathfinder; 4 Forest");
    let mut s = s.start(A, PrecombatMain);
    let loot = "Loot, the Pathfinder";
    // Both are activated in one turn. The second is allowed because it hasn't been before.
    let mana = Choice::Activate { obj: s.permanent(loot), ability: 4 };
    s.choose(mana).pay();
    assert!(s.can_activate("Elvish Refueler"));
    s.activate("Elvish Refueler").pay().resolve();
    assert!(!s.can_activate("Elvish Refueler"));
    // Not in another player's turn, though Loot has untapped by the next one of theirs.
    s.to_turn(B, Upkeep).priority(A);
    assert!(!s.can_activate("Elvish Refueler"));
    s.to_turn(A, PrecombatMain);
    assert!(s.can_activate("Elvish Refueler") && s.options().contains(&mana));
    s.activate("Elvish Refueler").expects(A, Reason::ManaAbilities);
    assert!(!s.options().contains(&mana), "it has begun to activate another");
    s.pay().resolve();
    assert_eq!(size(&s, "Elvish Refueler"), (4, 5));
    assert!(!s.can_activate("Elvish Refueler") && !s.options().contains(&mana));
}
