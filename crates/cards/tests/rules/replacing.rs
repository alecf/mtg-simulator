//! Replacement effects other than those for damage and for entering the battlefield, and
//! regeneration. CR 614, 616, 701.19.

use Step::*;
use mtg_cards::scenario::*;

const CARDS: &str = r#"[
  (name: "Life to Cards", types: [Enchantment], abilities: [
    Replace(would: GainLife(who: You), does: [Do([Draw(who: You, count: TriggeringAmount)])])]),
  (name: "Cards to Bones", types: [Enchantment], abilities: [
    Replace(would: Draw(who: You), does: [Do([
      Choose(from: [In(Graveyard), OwnedBy(You)], slot: "it"),
      Move(what: Slot("it"), to: Hand)])])]),
  (name: "Pillarfield Ox", mana_cost: "{3}{W}", types: [Creature], power: 2, toughness: 4),
  (name: "Undying Troll", types: [Creature], power: 2, toughness: 2, abilities: [
    Replace(would: Destroy(what: [This]), does: [Regenerate])]),
  (name: "Sip", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [GainLife(who: You, amount: N(1))])]),
  (name: "Doom", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [])], effects: [PutCounters(kind: "finality", on: Target(0))])]),
  (name: "Growth", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [])], effects: [PutCounters(kind: "+1/+1", on: Target(0))])]),
  (name: "Grow Itself", types: [Creature], power: 1, toughness: 1, abilities: [
    Activated(cost: [PutCounters(kind: "+1/+1")], body: (effects: []))]),
  (name: "Awaken", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [])], effects: [Untap(Target(0))])]),
  (name: "Kill", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [])], effects: [Destroy(Target(0))])]),
]"#;

fn scene(a: [&str; 2], b: [&str; 2]) -> Play {
    begin(a, b, PrecombatMain)
}
fn begin(a: [&str; 2], b: [&str; 2], step: Step) -> Play {
    Scenario::new()
        .define(CARDS)
        .battlefield(A, a[0])
        .hand(A, a[1])
        .library(A, "9 Forest")
        .battlefield(B, b[0])
        .hand(B, b[1])
        .library(B, "9 Forest")
        .start(A, step)
}
fn count(s: &Play, p: PlayerId, name: &str) -> usize {
    s.names(p, Zone::Battlefield).iter().filter(|n| *n == name).count()
}
fn cards(s: &Play, p: PlayerId) -> usize {
    s.names(p, Zone::Hand).len()
}

// ---- Drawing cards ----

// "Skip" is a replacement with nothing. [CR 614.1b, 614.10, 121.6]
#[test]
fn may_skip_a_draw() {
    let mut s = scene(["Obstinate Familiar; 3 Island", "Divination"], ["", ""]);
    s.cast(A, "Divination").pay().pass().pass();
    s.yes_no(A, Reason::May, true).yes_no(A, Reason::May, false);
    assert_eq!(cards(&s, A), 1);
}

// Only the next one, and it is done before the second card is drawn.
// [CR 614.11, 614.11a, 121.6b, 614.3]
#[test]
fn a_draw_in_a_sequence() {
    let mut s = scene(["Words of Wilding; 3 Island; Forest", "Divination"], ["", ""]);
    s.activate("Words of Wilding").pay().resolve();
    s.cast_and_resolve(A, "Divination");
    assert_eq!((cards(&s, A), count(&s, A, "Bear Token")), (1, 1));
    let order = s.batches().flatten().filter_map(|e| match e {
        Event::Draw { .. } => Some("draw"),
        Event::CreateToken { .. } => Some("token"),
        _ => None,
    });
    assert_eq!(order.collect::<Vec<_>>(), ["token", "draw"]);
}

// Even if there is no card to draw. [CR 614.11, 121.6a]
#[test]
fn drawing_from_an_empty_library() {
    let mut s = Scenario::new()
        .battlefield(A, "Words of Worship; 2 Plains; 3 Island")
        .hand(A, "Divination")
        .library(A, "")
        .start(A, PrecombatMain);
    s.activate("Words of Worship").pay().resolve();
    s.activate("Words of Worship").pay().resolve();
    s.cast(A, "Divination").pay().pass().pass();
    // Either of the two for the first card.
    s.expects(A, Reason::Replacement).answer(Answer::Choose(0));
    assert_eq!((s.life(A), s.result()), (30, None));
}

// Each of them applies to each card once: 1 becomes 2, and each of those 2.
// [CR 614.5, 614.11, 616.1f]
#[test]
fn drawing_twice_as_many() {
    let mut s = scene(["Thought Reflection; 3 Island", "Divination"], ["", ""]);
    s.cast_and_resolve(A, "Divination");
    assert_eq!(cards(&s, A), 4);
    let mut s = begin(["2 Thought Reflection", ""], ["", ""], Upkeep);
    s.to(Draw).expects(A, Reason::Replacement).answer(Answer::Choose(0));
    assert_eq!(cards(&s, A), 4);
}

// Except the first one in each draw step. [CR 614.11]
#[test]
fn notion_thief() {
    let mut s = begin(["3 Island", "Divination"], ["Notion Thief", ""], Upkeep);
    s.to(PrecombatMain);
    assert_eq!((cards(&s, A), cards(&s, B)), (2, 0));
    s.cast_and_resolve(A, "Divination");
    assert_eq!((cards(&s, A), cards(&s, B)), (1, 2));
}

// Each can be applied to the draw only once, so in the end the player draws. [CR 614.5]
#[test]
fn a_thief_each() {
    let mut s = scene(["3 Island; Notion Thief", "Divination"], ["Notion Thief", ""]);
    s.cast_and_resolve(A, "Divination");
    assert_eq!((cards(&s, A), cards(&s, B)), (2, 0));
}

// ---- Life ----

// [CR 614.1, 614.1a, 614.6, 119.10]
#[test]
fn losing_life_instead() {
    let mut s = scene(["4 Plains; Ajani's Pridemate", "Angel's Mercy"], ["Tainted Remedy", ""]);
    s.cast_and_resolve(A, "Angel's Mercy");
    assert_eq!(s.life(A), 13);
    assert!(s.stack().is_empty(), "no life was gained");
}

// The player who would gain life chooses the order. [CR 616.1, 616.1f]
#[test]
fn twice_as_much_life() {
    for (first, life) in [("Boon Reflection", 6), ("Tainted Remedy", 13)] {
        let mut s = scene(["4 Plains; Boon Reflection", "Angel's Mercy"], ["Tainted Remedy", ""]);
        s.cast(A, "Angel's Mercy").pay().pass().pass().replace(A, first);
        assert_eq!(s.life(A), life, "{first} first");
    }
}

// What can't happen can't be replaced. [CR 614.17, 614.17a, 614.17c]
#[test]
fn what_cant_happen() {
    let mut s = scene(["4 Plains", "Angel's Mercy"], ["Tainted Remedy; 2 Mountain", "Skullcrack"]);
    s.cast_at(B, "Skullcrack", "A").resolve();
    s.cast_and_resolve(A, "Angel's Mercy");
    assert_eq!(s.life(A), 17);
}

// [CR 616.2, 616.2#1]
#[test]
fn one_makes_the_other_apply() {
    let mut s = Scenario::new()
        .define(CARDS)
        .battlefield(A, "Cards to Bones; Life to Cards")
        .hand(A, "Sip")
        .graveyard(A, "Gray Ogre; Hill Giant")
        .start(A, PrecombatMain);
    s.cast(A, "Sip").pay().pass().pass();
    s.expects(A, Reason::ChooseObjects).select(&["Hill Giant"]);
    assert_eq!(s.names(A, Zone::Hand), ["Hill Giant"]);
    assert_eq!(s.life(A), 20);
}

// The damage is dealt, but doesn't take the last life. Losing life isn't damage.
// [CR 120.4c, 614.1a]
#[test]
fn worship() {
    let mut s = Scenario::new()
        .battlefield(A, "Worship; Gray Ogre; 2 Swamp")
        .hand(A, "Night's Whisper")
        .library(A, "9 Forest")
        .battlefield(B, "2 Mountain")
        .hand(B, "2 Lightning Bolt")
        .life(A, 2)
        .start(A, PrecombatMain);
    s.cast_at(B, "Lightning Bolt", "A").resolve();
    assert_eq!(s.life(A), 1);
    let dealt = s.batches().flatten().any(|e| matches!(e, Event::Damage { amount: 3, .. }));
    assert!(dealt, "all of it");
    s.cast_at(B, "Lightning Bolt", "A").resolve();
    assert_eq!(s.life(A), 1);
    s.cast(A, "Night's Whisper").pay().pass().pass();
    assert!(s.result().is_some());
    // Without a creature it does nothing.
    let mut s = Scenario::new()
        .battlefield(A, "Worship")
        .battlefield(B, "Mountain")
        .hand(B, "Lightning Bolt")
        .life(A, 2)
        .start(A, PrecombatMain);
    s.cast_at(B, "Lightning Bolt", "A").pass().pass();
    assert!(s.result().is_some());
}

// ---- Regeneration ----

// [CR 614.8, 701.19a, 614.4, 614.6]
#[test]
fn regenerating() {
    let mut s = scene(["2 Drudge Skeletons; 2 Swamp", ""], ["", "3 Kill"]);
    s.activate("Drudge Skeletons").pay().resolve();
    s.cast_at(B, "Kill", "Drudge Skeletons").resolve();
    assert!(s.tapped("Drudge Skeletons#1") && !s.tapped("Drudge Skeletons#2"));
    assert_eq!(count(&s, A, "Drudge Skeletons"), 2);
    // Only the next time.
    s.cast_at(B, "Kill", "Drudge Skeletons").resolve();
    assert_eq!(count(&s, A, "Drudge Skeletons"), 1);
}

// In response it works; afterwards it is too late. [CR 614.4, 614.4#1]
#[test]
fn too_late_to_regenerate() {
    let mut s = scene(["Drudge Skeletons; Swamp", ""], ["", "Kill"]);
    s.cast_at(B, "Kill", "Drudge Skeletons").priority(A);
    s.activate("Drudge Skeletons").pay().resolve().resolve();
    assert_eq!(count(&s, A, "Drudge Skeletons"), 1);
    let mut s = scene(["Drudge Skeletons; Swamp", ""], ["", "Kill"]);
    s.cast_at(B, "Kill", "Drudge Skeletons").resolve();
    assert_eq!(count(&s, A, "Drudge Skeletons"), 0);
}

// All damage is removed, and it leaves combat, but the damage was dealt. One shield is used up
// for each time. [CR 506.4, 701.19a, 614.8]
#[test]
fn regenerating_in_combat() {
    let mut s = begin(["Hill Giant", ""], ["Drudge Skeletons; 2 Swamp", "Kill"], BeginCombat);
    s.attack(&["Hill Giant"]).block(&[("Drudge Skeletons", "Hill Giant")]).priority(B);
    s.activate("Drudge Skeletons").pay().resolve();
    s.priority(B).activate("Drudge Skeletons").pay().resolve();
    s.to(CombatDamage).expects(B, Reason::Replacement).answer(Answer::Choose(0));
    assert_eq!((s.damage("Drudge Skeletons"), s.tapped("Drudge Skeletons")), (0, true));
    assert_eq!(s.damage("Hill Giant"), 1);
    let left = |e: &Event| matches!(e, Event::RemoveFromCombat { .. });
    assert!(s.batches().flatten().any(left));
    // The second shield is left.
    s.cast_at(B, "Kill", "Drudge Skeletons").resolve();
    assert_eq!(count(&s, B, "Drudge Skeletons"), 1);
}

// Shields can be made, but aren't applied. [CR 701.19c]
#[test]
fn cant_be_regenerated() {
    let mut s = scene(["Drudge Skeletons; Swamp; 4 Plains", "Wrath of God"], ["", ""]);
    s.activate("Drudge Skeletons").pay().resolve();
    s.cast_and_resolve(A, "Wrath of God");
    assert_eq!(count(&s, A, "Drudge Skeletons"), 0);
    let mut s = scene(["Drudge Skeletons; Swamp", ""], ["2 Mountain", "Incinerate"]);
    s.activate("Drudge Skeletons").pay().resolve();
    s.cast_at(B, "Incinerate", "Drudge Skeletons").resolve();
    assert_eq!(count(&s, A, "Drudge Skeletons"), 0);
    // Damage that wasn't dealt doesn't matter.
    let mut s = scene(
        ["Drudge Skeletons; Swamp; Plains", "Mending Hands"],
        ["2 Mountain", "Incinerate; Kill"],
    );
    s.activate("Drudge Skeletons").pay().resolve();
    s.cast_at(A, "Mending Hands", "Drudge Skeletons").resolve();
    s.cast_at(B, "Incinerate", "Drudge Skeletons").resolve();
    s.cast_at(B, "Kill", "Drudge Skeletons").resolve();
    assert_eq!(count(&s, A, "Drudge Skeletons"), 1);
}

// "If this creature would be destroyed, regenerate it": each time. [CR 701.19b, 701.19c]
#[test]
fn always_regenerating() {
    let mut s =
        scene(["Undying Troll; 4 Plains", "Wrath of God"], ["2 Mountain", "2 Kill; Incinerate"]);
    for _ in 0..2 {
        s.cast_at(B, "Kill", "Undying Troll").resolve();
        assert!(s.tapped("Undying Troll"));
    }
    s.cast_and_resolve(A, "Wrath of God");
    assert_eq!(count(&s, A, "Undying Troll"), 0);
}

// Something else, and more besides. [CR 701.19a, 614.8]
#[test]
fn regenerating_others() {
    let mut s = scene(["Welding Jar; Memnite", ""], ["", "Kill"]);
    s.activate("Welding Jar").target(&["Memnite"]).resolve();
    s.cast_at(B, "Kill", "Memnite").resolve();
    assert_eq!(count(&s, A, "Memnite"), 1);
    let mut s = scene(["3 Plains", "Debt of Loyalty"], ["Gray Ogre", "Kill"]);
    s.cast_at(A, "Debt of Loyalty", "Gray Ogre").resolve();
    assert_eq!(count(&s, A, "Gray Ogre"), 0);
    s.cast_at(B, "Kill", "Gray Ogre").resolve();
    assert_eq!(count(&s, A, "Gray Ogre"), 1);
    assert!(s.tapped("Gray Ogre"));
}

// ---- Changing zones ----

// [CR 614.6, 614.1a, 603.6c]
#[test]
fn rest_in_peace() {
    let mut s =
        scene(["Rest in Peace; Blood Artist; Gray Ogre", ""], ["2 Plains", "Kill; Disenchant"]);
    s.cast_at(B, "Kill", "Gray Ogre").resolve();
    assert_eq!(s.names(A, Zone::Exile), ["Gray Ogre"]);
    assert!(s.stack().is_empty(), "nothing has died");
    assert_eq!(s.names(B, Zone::Exile), ["Kill"]);
    // It exiles itself, and then no longer works for the spell.
    s.cast_at(B, "Disenchant", "Rest in Peace").resolve();
    assert_eq!(s.names(A, Zone::Exile), ["Gray Ogre", "Rest in Peace"]);
    assert_eq!(s.names(B, Zone::Graveyard), ["Disenchant"]);
}

// The controller of the creature chooses; the other one then does nothing.
// [CR 616.1, 616.1f#1, 614.7]
#[test]
fn exile_or_library() {
    for (first, zone) in [("Rest in Peace", Zone::Exile), ("Nissa's Chosen", Zone::Library)] {
        let mut s = scene(["Nissa's Chosen", ""], ["Rest in Peace", "Kill"]);
        s.cast_at(B, "Kill", "Nissa's Chosen").pass().pass().replace(A, first);
        assert!(s.names(A, zone).contains(&"Nissa's Chosen".to_string()), "{first} first");
    }
}

// On top, or on the bottom. [CR 614.6]
#[test]
fn into_the_library() {
    let mut s = scene(["Nissa's Chosen; Gravebane Zombie", ""], ["", "2 Kill"]);
    s.cast_at(B, "Kill", "Nissa's Chosen").resolve();
    s.cast_at(B, "Kill", "Gravebane Zombie").resolve();
    let library = &s.game.player(A).library;
    assert_eq!(s.name(library[0]), "Nissa's Chosen");
    assert_eq!(s.name(*library.last().unwrap()), "Gravebane Zombie");
}

// From anywhere: the hand, the stack, and the battlefield. [CR 614.1a, 113.6]
#[test]
fn from_anywhere() {
    let gone = |s: &Play| {
        s.names(A, Zone::Graveyard).iter().all(|n| n != "Legacy Weapon")
            && s.names(A, Zone::Library).iter().any(|n| n == "Legacy Weapon")
    };
    let mut s = scene(["Legacy Weapon", ""], ["", "Kill"]);
    s.cast_at(B, "Kill", "Legacy Weapon").resolve();
    assert!(gone(&s));
    let shuffled = |s: &Play| s.batches().flatten().any(|e| matches!(e, Event::Shuffle { .. }));
    assert!(shuffled(&s));
    let mut s = scene(["3 Swamp", "Delirium Skeins; Legacy Weapon"], ["", ""]);
    s.cast_and_resolve(A, "Delirium Skeins");
    assert!(gone(&s) && shuffled(&s));
    let mut s = scene(["7 Swamp", "Legacy Weapon"], ["2 Island", "Counterspell"]);
    s.cast(A, "Legacy Weapon").pay();
    s.cast_at(B, "Counterspell", "Legacy Weapon").resolve();
    assert!(gone(&s) && shuffled(&s));
}

// Only cards, and only those of opponents. [CR 614.1a]
#[test]
fn leyline_of_the_void() {
    let mut s = scene(
        ["Leyline of the Void; Gray Ogre", "2 Kill"],
        ["Hill Giant; 2 Plains", "Raise the Alarm; Kill"],
    );
    s.cast_at(A, "Kill", "Hill Giant").resolve();
    assert_eq!(s.names(B, Zone::Exile), ["Hill Giant"]);
    s.cast_at(A, "Kill", "Gray Ogre").resolve();
    assert_eq!(s.names(A, Zone::Graveyard), ["Kill", "Gray Ogre", "Kill"]);
}

// For the rest of the turn. [CR 614.3, 614.1a]
#[test]
fn if_it_would_die_this_turn() {
    let mut s = scene(["Mountain", "Magma Spray"], ["Hill Giant; Gray Ogre", "2 Kill"]);
    s.cast_at(A, "Magma Spray", "Hill Giant").resolve();
    s.cast_at(B, "Kill", "Hill Giant").resolve();
    s.cast_at(B, "Kill", "Gray Ogre").resolve();
    assert_eq!(s.names(B, Zone::Exile), ["Hill Giant"]);
    // Only what was dealt damage.
    let mut s = scene(
        ["3 Mountain", "Anger of the Gods"],
        ["Hill Giant; Pillarfield Ox; Plains", "Mending Hands; 2 Kill"],
    );
    s.cast_at(B, "Mending Hands", "Pillarfield Ox").resolve();
    s.cast_and_resolve(A, "Anger of the Gods");
    s.cast_at(B, "Kill", "Pillarfield Ox").resolve();
    assert_eq!(s.names(B, Zone::Exile), ["Hill Giant"]);
}

// ---- Counters and tokens ----

// [CR 614.16, 614.5]
#[test]
fn twice_as_many_tokens() {
    let mut s = scene(["Doubling Season; 2 Plains", "Raise the Alarm"], ["", ""]);
    s.cast_and_resolve(A, "Raise the Alarm");
    assert_eq!(count(&s, A, "Soldier Token"), 4);
    let mut s = scene(["2 Doubling Season; 2 Plains", "Raise the Alarm"], ["", ""]);
    s.cast(A, "Raise the Alarm").pay().pass().pass();
    s.expects(A, Reason::Replacement).answer(Answer::Choose(0));
    assert_eq!(count(&s, A, "Soldier Token"), 8);
}

// [CR 614.16, 616.1f]
#[test]
fn twice_as_many_counters() {
    let power = |s: &Play, name: &str| s.game.chars(s.permanent(name)).power.unwrap();
    for (first, n) in [("Doubling Season", 3), ("Hardened Scales", 4)] {
        let mut s = scene(["Doubling Season; Hardened Scales; Gray Ogre", "Growth"], ["", ""]);
        s.cast_at(A, "Growth", "Gray Ogre").pass().pass().replace(A, first);
        assert_eq!(power(&s, "Gray Ogre"), 2 + n, "{first} first");
    }
    // Paying a cost isn't an effect.
    let mut s = scene(["Doubling Season; Grow Itself", ""], ["", ""]);
    s.activate("Grow Itself").resolve();
    assert_eq!(power(&s, "Grow Itself"), 2);
    let mut s = scene(["Hardened Scales; Grow Itself", ""], ["", ""]);
    s.activate("Grow Itself").resolve();
    assert_eq!(power(&s, "Grow Itself"), 3, "but this doesn't ask for an effect");
}

// Two counters are still one effect. [CR 122.1c]
#[test]
fn shield_counters() {
    let mut s =
        scene(["Gray Ogre (2 shield); Mountain", ""], ["Mountain", "Lightning Bolt; 2 Kill"]);
    s.cast_at(B, "Lightning Bolt", "Gray Ogre").resolve();
    assert_eq!(s.damage("Gray Ogre"), 0);
    s.cast_at(B, "Kill", "Gray Ogre").resolve();
    assert_eq!(count(&s, A, "Gray Ogre"), 1);
    s.cast_at(B, "Kill", "Gray Ogre").resolve();
    assert_eq!(count(&s, A, "Gray Ogre"), 0);
    let mut s = scene(["Gray Ogre; Hill Giant; 2 Plains", "Protection Magic"], ["", "Kill"]);
    s.begin_cast(A, "Protection Magic").target(&["Gray Ogre", "Hill Giant"]).pay().resolve();
    s.cast_at(B, "Kill", "Hill Giant").resolve();
    assert_eq!(count(&s, A, "Hill Giant"), 1);
}

// [CR 122.1d]
#[test]
fn stun_counters() {
    let mut s = scene(["2 Island", "Cryogenic Stasis"], ["Gray Ogre", "Awaken"]);
    s.cast_at(A, "Cryogenic Stasis", "Gray Ogre").resolve();
    s.to_turn(B, Upkeep);
    assert!(s.tapped("Gray Ogre"));
    assert_eq!(s.game.object(s.permanent("Gray Ogre")).unwrap().counters.len(), 0);
    s.cast_at(B, "Awaken", "Gray Ogre").resolve();
    assert!(!s.tapped("Gray Ogre"));
    let mut s = scene(["Gray Ogre (tapped, 1 stun)", "2 Awaken"], ["", ""]);
    s.cast_at(A, "Awaken", "Gray Ogre").resolve();
    assert!(s.tapped("Gray Ogre"), "an effect doesn't untap it either");
    s.cast_at(A, "Awaken", "Gray Ogre").resolve();
    assert!(!s.tapped("Gray Ogre"));
}

// [CR 122.1h]
#[test]
fn finality_counters() {
    let mut s = scene(["Gray Ogre; Blood Artist", "Doom; Kill"], ["", ""]);
    s.cast_at(A, "Doom", "Gray Ogre").resolve();
    s.cast_at(A, "Kill", "Gray Ogre").resolve();
    assert_eq!(s.names(A, Zone::Exile), ["Gray Ogre"]);
    assert!(s.stack().is_empty());
}
