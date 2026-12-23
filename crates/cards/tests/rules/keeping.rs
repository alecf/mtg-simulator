//! Keeping permanents tapped, losing control, ending effects, Roles, and Junk.
//! CR 502.3, 603.10d, 116.2c, 303.7, 111.10, 613.7m, 704.5r, 704.5y, 704.5z.

use Step::*;
use mtg_cards::scenario::*;
use mtg_engine::{card::Keyword, types::CardType};

fn pt(s: &Play, name: &str) -> (i32, i32) {
    let c = s.game.chars(s.permanent(name));
    (c.power.unwrap(), c.toughness.unwrap())
}
fn has(s: &Play, name: &str, k: Keyword) -> bool {
    s.game.chars(s.permanent(name)).has(k)
}
fn is(s: &Play, name: &str, t: CardType) -> bool {
    s.game.chars(s.permanent(name)).is(t)
}
fn controller(s: &Play, name: &str) -> PlayerId {
    s.game.object(s.permanent(name)).unwrap().controller.unwrap()
}
/// From the end step into the next turn, up to its first choice or its upkeep.
fn next_turn(s: &mut Play) -> &mut Play {
    s.to(End).pass().pass()
}

// ---- What doesn't untap ----

// It keeps only its creature from untapping, and only as long as it is there.
// [CR 502.3]
#[test]
fn claustrophobia() {
    let mut s = Scenario::new()
        .battlefield(A, "3 Island")
        .battlefield(B, "Hill Giant; Runeclaw Bear (tapped); 2 Forest (tapped)")
        .hand(A, "Claustrophobia")
        .hand(B, "Naturalize")
        .library(A, "3 Island")
        .library(B, "3 Island")
        .start(A, PrecombatMain);
    s.cast_at(A, "Claustrophobia", "Hill Giant").resolve().resolve();
    assert!(s.tapped("Hill Giant"));
    s.to_turn(B, PrecombatMain);
    assert!(s.tapped("Hill Giant") && !s.tapped("Runeclaw Bear"));
    s.cast_at(B, "Naturalize", "Claustrophobia").resolve();
    assert!(s.tapped("Hill Giant"));
    s.to_turn(A, Upkeep).to_turn(B, Upkeep);
    assert!(!s.tapped("Hill Giant"));
}

// Which land untaps is the active player's choice; what isn't a land isn't affected.
// Everything untaps at once. [CR 502.3]
#[test]
fn winter_orb() {
    let mut s = Scenario::new()
        .battlefield(B, "Winter Orb")
        .battlefield(A, "Forest (tapped); Island (tapped); Plains; Gray Ogre (tapped)")
        .library(A, "3 Island")
        .start(B, PrecombatMain);
    next_turn(&mut s).expects(A, Reason::Untap);
    assert_eq!(s.candidates(), ["Forest", "Island"]);
    assert!(s.tapped("Gray Ogre"));
    s.select(&["Island"]);
    assert!(s.tapped("Forest") && !s.tapped("Island") && !s.tapped("Gray Ogre"));
    let untaps = |b: &&Vec<Event>| b.iter().any(|e| matches!(e, Event::Untap { .. }));
    assert_eq!(s.batches().filter(untaps).last().unwrap().len(), 2);
}

// "If Winter Orb is tapped as your untap step begins, your lands will all untap."
// (Ruling) [CR 502.3]
#[test]
fn a_tapped_winter_orb() {
    let mut s = Scenario::new()
        .battlefield(A, "Winter Orb (tapped); 3 Forest (tapped)")
        .library(A, "3 Island")
        .start(B, PrecombatMain);
    s.to_turn(A, Upkeep);
    assert!(!s.tapped("Forest") && !s.tapped("Forest#3") && !s.tapped("Winter Orb"));
}

// "Untapping an animated land will count as the one creature and the one land you can
// untap." (Ruling on Smoke) [CR 502.3]
#[test]
fn a_land_that_is_a_creature_and_smoke() {
    let scene = || {
        let mut s = Scenario::new()
            .battlefield(B, "Winter Orb; Smoke; Living Plane")
            .battlefield(A, "Forest (tapped); Island (tapped); Gray Ogre (tapped)")
            .library(A, "3 Island")
            .start(B, PrecombatMain);
        next_turn(&mut s).expects(A, Reason::Untap);
        assert_eq!(s.candidates(), ["Forest", "Island", "Gray Ogre"]);
        s
    };
    for one in ["Forest", "Gray Ogre"] {
        let mut s = scene();
        s.select(&[one]).to(Upkeep);
        let tapped = ["Forest", "Island", "Gray Ogre"].map(|n| s.tapped(n));
        assert_eq!(tapped, ["Forest", "Island", "Gray Ogre"].map(|n| n != one));
    }
}

// Two of them don't add up. (Ruling on Static Orb) [CR 502.3]
#[test]
fn two_static_orbs() {
    let mut s = Scenario::new()
        .battlefield(B, "2 Static Orb")
        .battlefield(A, "3 Forest (tapped); Gray Ogre (tapped)")
        .library(A, "3 Island")
        .start(B, PrecombatMain);
    next_turn(&mut s).expects(A, Reason::Untap).select(&["Gray Ogre"]);
    s.expects(A, Reason::Untap).select(&["Forest#2"]).to(Upkeep);
    assert!(!s.tapped("Gray Ogre") && !s.tapped("Forest#2"));
    assert!(s.tapped("Forest") && s.tapped("Forest#3"));
}

// She keeps the creature while she stays tapped, which is up to her controller.
// [CR 502.3, 611.2b, 611.1]
#[test]
fn rubinia() {
    let mut s = Scenario::new()
        .battlefield(A, "Rubinia Soulsinger; Forest (tapped)")
        .battlefield(B, "Hill Giant")
        .library(A, "5 Island")
        .library(B, "5 Island")
        .start(A, PrecombatMain);
    s.activate("Rubinia Soulsinger").target(&["Hill Giant"]).resolve();
    assert_eq!(controller(&s, "Hill Giant"), A);
    s.to_turn(B, PrecombatMain);
    next_turn(&mut s).expects(A, Reason::StayTapped);
    assert_eq!(s.candidates(), ["Rubinia Soulsinger"]);
    s.select(&["Rubinia Soulsinger"]).to(PrecombatMain);
    assert!(s.tapped("Rubinia Soulsinger") && !s.tapped("Forest"));
    assert_eq!(controller(&s, "Hill Giant"), A);
    s.to_turn(B, PrecombatMain);
    next_turn(&mut s).expects(A, Reason::StayTapped).select(&[]);
    assert!(!s.tapped("Rubinia Soulsinger"));
    assert_eq!(controller(&s, "Hill Giant"), B);
}

// ---- Control ----

// Its effects end during the cleanup step. The one who has lost control controls the
// trigger. [CR 603.10d, 514.3a]
#[test]
fn ray_of_command() {
    let mut s = Scenario::new()
        .battlefield(A, "4 Island")
        .battlefield(B, "Hill Giant (tapped)")
        .hand(A, "Ray of Command")
        .library(B, "3 Island")
        .start(A, PrecombatMain);
    s.cast_at(A, "Ray of Command", "Hill Giant").resolve();
    assert!(!s.tapped("Hill Giant") && has(&s, "Hill Giant", Keyword::Haste));
    next_turn(&mut s);
    assert_eq!(s.game.turn().step, Cleanup);
    assert_eq!(controller(&s, "Hill Giant"), B);
    let trigger = s.game.stack()[0];
    assert_eq!(s.game.object(trigger).unwrap().controller, Some(A));
    s.resolve();
    assert!(s.tapped("Hill Giant"));
    s.to_turn(B, Upkeep);
    assert!(!s.tapped("Hill Giant"));
}

// A creature that dies isn't controlled anymore either. Abilities about losing control of
// their own source work the same way, for whoever had it. [CR 603.10d]
#[test]
fn losing_control() {
    let mut s = Scenario::new()
        .define(
            r#"[
            (name: "Traitor", types: [Creature], power: 1, toughness: 1, abilities: [
                Triggered(when: LosesControl(who: You, what: [This]), body: (effects: [
                    GainLife(who: You, amount: N(2)),
                ])),
            ]),
            (name: "Swipe", mana_cost: "{0}", types: [Instant], abilities: [
                Spell(targets: [(what: [Type(Creature)])], effects: [
                    Lasting(what: Target(0), does: [Control(You)], until: Forever),
                ]),
            ]),
        ]"#,
        )
        .battlefield(A, "Traitor; Mountain")
        .hand(A, "Shock")
        .hand(B, "Swipe")
        .start(A, PrecombatMain);
    s.cast_at(B, "Swipe", "Traitor").resolve();
    assert_eq!(s.stack(), ["Traitor ability"]);
    s.resolve();
    assert_eq!((s.life(A), s.life(B)), (22, 20));
    s.cast_at(A, "Shock", "Traitor").resolve().resolve();
    assert_eq!((s.life(A), s.life(B)), (22, 22));
}

// [CR 608.2f, 611.2c]
#[test]
fn blatant_thievery() {
    let mut s = Scenario::new()
        .battlefield(A, "7 Island")
        .battlefield(B, "Hill Giant; Forest")
        .hand(A, "Blatant Thievery")
        .library(A, "3 Island")
        .library(B, "3 Island")
        .start(A, PrecombatMain);
    s.cast_at(A, "Blatant Thievery", "Forest").resolve();
    assert_eq!((controller(&s, "Forest"), controller(&s, "Hill Giant")), (A, B));
    s.to_turn(A, Upkeep);
    assert_eq!(controller(&s, "Forest"), A);
}

// ---- Battles and combat ----

const ODDITIES: &str = r#"[
    (name: "Invasion", types: [Battle], subtypes: ["Siege"], defense: 4),
    (name: "Golem Walker", types: [Creature, Planeswalker], power: 0, toughness: 9, loyalty: 9),
    (name: "War Walker", types: [Battle, Planeswalker], subtypes: ["Siege"], loyalty: 9, defense: 9),
    (name: "Swipe", mana_cost: "{0}", types: [Instant], abilities: [
        Spell(targets: [(what: [Not(Player)])], effects: [
            Lasting(what: Target(0), does: [Control(You)], until: Forever),
        ]),
    ]),
    (name: "No Creature", mana_cost: "{0}", types: [Instant], abilities: [
        Spell(targets: [(what: [Not(Player)])], effects: [
            Lasting(what: Target(0), does: [LoseCardTypes([Creature])]),
        ]),
    ]),
    (name: "No Walker", mana_cost: "{0}", types: [Instant], abilities: [
        Spell(targets: [(what: [Not(Player)])], effects: [
            Lasting(what: Target(0), does: [LoseCardTypes([Planeswalker])]),
        ]),
    ]),
    (name: "No Battle", mana_cost: "{0}", types: [Instant], abilities: [
        Spell(targets: [(what: [Not(Player)])], effects: [
            Lasting(what: Target(0), does: [LoseCardTypes([Battle])]),
        ]),
    ]),
    (name: "Make Battle", mana_cost: "{0}", types: [Instant], abilities: [
        Spell(targets: [(what: [Not(Player)])], effects: [
            Lasting(what: Target(0), does: [CardTypes(types: [Battle], keep: true)]),
        ]),
    ]),
    (name: "Mirror Battle", mana_cost: "{0}", types: [Instant], abilities: [
        Spell(targets: [(what: [Not(Player)]), (what: [Not(Player)])], effects: [
            BecomeCopy(what: Target(0), of: Target(1), until: Forever),
        ]),
    ]),
]"#;

fn oddities() -> Scenario {
    Scenario::new().define(ODDITIES)
}
fn protector(s: &Play, name: &str) -> Option<PlayerId> {
    s.game.object(s.permanent(name)).unwrap().protector
}
/// What an attacking creature attacks.
fn attacks(s: &Play, name: &str) -> Option<Entity> {
    let id = s.permanent(name);
    s.game.turn().attackers.iter().find(|a| a.obj == id).expect("it attacks").target
}

// Its controller can't be its protector, so an opponent of theirs is chosen. A new
// controller also removes it from combat. [CR 310.9f, 310.11, 704.5y, 506.4, 506.4c]
#[test]
fn the_protector_takes_the_siege() {
    let mut s =
        oddities().battlefield(A, "Invasion; Hill Giant").hand(B, "Swipe").start(A, PrecombatMain);
    s.attack_at(&[("Hill Giant", "Invasion")]);
    assert_eq!(protector(&s, "Invasion"), Some(B));
    s.cast_at(B, "Swipe", "Invasion").resolve();
    assert_eq!((controller(&s, "Invasion"), protector(&s, "Invasion")), (B, Some(A)));
    assert_eq!(attacks(&s, "Hill Giant"), None);
    s.to(EndCombat);
    assert_eq!(s.game.chars(s.permanent("Invasion")).defense, Some(4));
    assert_eq!(s.life(B), 20);
}

// [CR 310.9g]
#[test]
fn a_battle_changes() {
    let mut s = oddities().battlefield(A, "Invasion").hand(A, "No Battle").start(A, PrecombatMain);
    s.cast(A, "No Battle").target(&["Invasion"]).resolve();
    assert!(!is(&s, "Invasion", CardType::Battle));
    assert_eq!(protector(&s, "Invasion"), Some(B));

    let mut s = oddities()
        .define(r#"[(name: "Raid", types: [Battle], subtypes: ["Siege"], defense: 3)]"#)
        .battlefield(A, "Invasion; Raid")
        .hand(A, "Mirror Battle")
        .start(A, PrecombatMain);
    s.cast(A, "Mirror Battle").target(&["Invasion"]).target(&["Raid"]).resolve();
    assert_eq!(protector(&s, "Raid#2"), Some(B));
}

// It blocks and is attacked at the same time, and stops doing either on its own.
// [CR 506.4, 506.4d]
#[test]
fn a_blocking_planeswalker() {
    let scene = |hand: &str| {
        let mut s = oddities()
            .battlefield(A, "Hill Giant; Gray Ogre")
            .battlefield(B, "Golem Walker")
            .hand(A, hand)
            .start(A, PrecombatMain);
        s.attack_at(&[("Hill Giant", "Golem Walker"), ("Gray Ogre", "B")]);
        s.to(DeclareBlockers).block(&[("Golem Walker", "Gray Ogre")]);
        s
    };
    let blockers = |s: &Play| -> Vec<_> {
        s.game.turn().attackers.iter().flat_map(|a| a.blockers.clone()).collect()
    };
    let mut s = scene("No Creature; No Walker");
    let walker = s.permanent("Golem Walker");
    assert_eq!(blockers(&s), [walker]);
    s.cast_at(A, "No Creature", "Golem Walker").resolve();
    assert_eq!((blockers(&s).len(), attacks(&s, "Hill Giant")), (0, Some(walker.into())));
    s.cast_at(A, "No Walker", "Golem Walker").resolve();
    assert_eq!(attacks(&s, "Hill Giant"), None);

    let mut s = scene("No Walker");
    s.cast_at(A, "No Walker", "Golem Walker").resolve();
    assert_eq!((blockers(&s).len(), attacks(&s, "Hill Giant")), (1, None));
}

// A Siege is never controlled by its protector, so it is removed from combat when it is
// only a planeswalker, but not when it is only a battle. [CR 506.4e]
#[test]
fn a_battle_that_is_a_planeswalker() {
    let scene = |hand: &str| {
        let mut s = oddities()
            .battlefield(A, "War Walker; Gray Ogre")
            .hand(A, hand)
            .start(A, PrecombatMain);
        s.attack_at(&[("Gray Ogre", "War Walker")]);
        s
    };
    let mut s = scene("No Walker");
    let walker = s.permanent("War Walker");
    s.cast_at(A, "No Walker", "War Walker").resolve();
    assert_eq!(attacks(&s, "Gray Ogre"), Some(walker.into()));
    let mut s = scene("No Battle");
    s.cast_at(A, "No Battle", "War Walker").resolve();
    assert_eq!(attacks(&s, "Gray Ogre"), None);
}

// [CR 506.4, 310.9c]
#[test]
fn an_attacker_becomes_a_battle() {
    let mut s = oddities()
        .battlefield(A, "Hill Giant; Gray Ogre")
        .hand(A, "Make Battle")
        .start(A, PrecombatMain);
    s.attack(&["Hill Giant", "Gray Ogre"]);
    s.cast_at(A, "Make Battle", "Hill Giant").resolve();
    let ogre = s.permanent("Gray Ogre");
    assert_eq!(s.game.turn().attackers.iter().map(|a| a.obj).collect::<Vec<_>>(), [ogre]);
}

// The effect lasts until the end of combat; the ability triggers as that step begins. It
// still affects what isn't a creature by then. [CR 608.2k, 608.2k#1, 511.2]
#[test]
fn wall_of_tears() {
    let mut s = Scenario::new()
        .battlefield(A, "3 Forest; Living Plane")
        .battlefield(B, "Wall of Tears")
        .hand(A, "Naturalize")
        .start(A, PrecombatMain);
    s.attack(&["Forest"]).to(DeclareBlockers).block(&[("Wall of Tears", "Forest")]);
    assert_eq!(s.stack(), ["Wall of Tears ability"]);
    s.cast_at(A, "Naturalize", "Living Plane").resolve();
    assert!(!is(&s, "Forest", CardType::Creature));
    s.resolve().to(EndCombat);
    assert_eq!(s.stack(), ["Wall of Tears ability"]);
    s.resolve();
    assert_eq!(s.names(A, Zone::Hand), ["Forest"]);
}

// ---- Characteristics ----

// Only those on the battlefield, and from the moment they are there.
// [CR 609.2, 609.2#1, 603.6b, 603.6b#1, 604.2, 611.1]
#[test]
fn living_plane() {
    let mut s = Scenario::new()
        .battlefield(A, "Living Plane; Soul Warden")
        .hand(A, "Forest")
        .graveyard(A, "Island")
        .start(A, PrecombatMain);
    let creature = |s: &Play, z, name| s.game.chars(s.find(z, A, name)).is(CardType::Creature);
    assert!(!creature(&s, Zone::Graveyard, "Island") && !creature(&s, Zone::Hand, "Forest"));
    s.play_land(A, "Forest");
    assert_eq!(s.stack(), ["Soul Warden ability"]);
    assert_eq!(pt(&s, "Forest"), (1, 1));
}

// [CR 603.6b, 603.6b#1]
#[test]
fn entering_without_abilities() {
    let mut s = Scenario::new()
        .battlefield(A, "Humility; 2 Plains; Swamp")
        .hand(A, "Spiteful Hexmage")
        .start(A, PrecombatMain);
    s.cast_and_resolve(A, "Spiteful Hexmage");
    assert_eq!(s.stack(), [""; 0]);
    assert_eq!(pt(&s, "Spiteful Hexmage"), (1, 1));
}

// Counters and effects that add to them don't matter, effects that set them do.
// [CR 208.4a, 208.4b, 613.4b]
#[test]
fn base_power_and_toughness() {
    let mut s = Scenario::new()
        .define(
            r#"[(name: "Bearify", mana_cost: "{0}", types: [Instant], abilities: [
                Spell(targets: [(what: [Type(Creature)])], effects: [
                    Lasting(what: Target(0), does: [Base(power: N(2), toughness: N(2))]),
                ]),
            ])]"#,
        )
        .battlefield(A, "Mountain; Forest; Plains; 3 Forest; Runeclaw Bear; Hill Giant")
        .battlefield(A, "Memnite (1 +1/+1); Gray Ogre")
        .hand(A, "Duskana, the Rage Mother; Giant Growth; Bearify")
        .library(A, "5 Island")
        .start(A, PrecombatMain);
    s.cast_at(A, "Giant Growth", "Runeclaw Bear").resolve();
    s.cast_at(A, "Bearify", "Hill Giant").resolve();
    assert_eq!((pt(&s, "Runeclaw Bear"), pt(&s, "Memnite")), ((5, 5), (2, 2)));
    s.cast(A, "Duskana, the Rage Mother").resolve().resolve();
    // Runeclaw Bear, Gray Ogre, and Hill Giant.
    assert_eq!(s.names(A, Zone::Hand).len(), 3);
    s.attack(&["Runeclaw Bear", "Memnite"]);
    assert_eq!(s.stack().len(), 1);
    s.resolve();
    assert_eq!((pt(&s, "Runeclaw Bear"), pt(&s, "Memnite")), ((8, 8), (2, 2)));
}

// [CR 107.3p, 107.3i]
#[test]
fn aspect_of_wolf() {
    let mut s = Scenario::new()
        .battlefield(A, "5 Forest; Gray Ogre")
        .battlefield(B, "4 Forest")
        .hand(A, "Aspect of Wolf")
        .start(A, PrecombatMain);
    s.cast_at(A, "Aspect of Wolf", "Gray Ogre").resolve();
    assert_eq!(pt(&s, "Gray Ogre"), (4, 5));
}

// ---- Ending an effect ----

// [CR 116.2c, 303.4a]
#[test]
fn gliding_licid() {
    let mut s = Scenario::new()
        .battlefield(A, "3 Island; Gliding Licid; Gray Ogre")
        .battlefield(B, "Island")
        .library(A, "5 Island")
        .library(B, "5 Island")
        .start(A, PrecombatMain);
    s.activate("Gliding Licid").target(&["Gray Ogre"]).pay().resolve();
    assert!(has(&s, "Gray Ogre", Keyword::Flying));
    assert!(is(&s, "Gliding Licid", CardType::Enchantment));
    assert!(!is(&s, "Gliding Licid", CardType::Creature));
    assert!(!s.can_activate("Gliding Licid"));
    s.to_turn(B, Upkeep);
    assert!(!s.can_activate("Gliding Licid")); // It lost the ability.

    // Whenever they have priority, but only its controller.
    s.priority(B);
    assert!(!s.options().iter().any(|c| matches!(c, Choice::EndEffect(_))));
    s.priority(A);
    let end = s.options().into_iter().find(|c| matches!(c, Choice::EndEffect(_))).unwrap();
    s.choose(end).pay();
    // It didn't use the stack.
    assert_eq!(s.stack(), [""; 0]);
    s.expects(A, Reason::Priority);
    assert!(is(&s, "Gliding Licid", CardType::Creature));
    assert_eq!(s.game.object(s.permanent("Gliding Licid")).unwrap().attached, None);
    assert!(!has(&s, "Gray Ogre", Keyword::Flying));
    assert!(!s.options().iter().any(|c| matches!(c, Choice::EndEffect(_))));
    s.to_turn(A, PrecombatMain);
    assert!(s.can_activate("Gliding Licid"));
}

// Without a target nothing happens. As an Aura it goes where Auras go without a host.
// [CR 116.2c, 704.5m]
#[test]
fn a_licid_loses_its_creature() {
    let scene = || {
        Scenario::new()
            .battlefield(A, "Island; 2 Mountain; Gliding Licid; Gray Ogre")
            .hand(A, "Shock")
            .start(A, PrecombatMain)
    };
    let mut s = scene();
    s.activate("Gliding Licid").target(&["Gray Ogre"]).pay();
    s.cast_at(A, "Shock", "Gray Ogre").resolve().resolve();
    assert!(is(&s, "Gliding Licid", CardType::Creature) && s.can_attack().is_empty());
    let mut s = scene();
    s.activate("Gliding Licid").target(&["Gray Ogre"]).pay().resolve();
    s.cast_at(A, "Shock", "Gray Ogre").resolve();
    assert!(s.names(A, Zone::Graveyard).contains(&"Gliding Licid".into()));
}

// ---- Roles ----

// The new one replaces the old one, if the same player controls both.
// [CR 303.7, 303.7a, 704.5z, 111.10j, 111.10k]
#[test]
fn roles_of_the_same_player() {
    let mut s = Scenario::new()
        .battlefield(A, "Swamp; Mountain; Hill Giant")
        .battlefield(B, "Mountain")
        .hand(A, "Spiteful Hexmage; Monstrous Rage")
        .hand(B, "Monstrous Rage")
        .library(B, "3 Island")
        .start(A, PrecombatMain);
    s.cast_and_resolve(A, "Spiteful Hexmage").target(&["Hill Giant"]).resolve();
    assert_eq!(pt(&s, "Hill Giant"), (1, 1));
    assert!(is(&s, "Cursed", CardType::Enchantment));
    s.cast_at(B, "Monstrous Rage", "Hill Giant").resolve();
    assert_eq!((controller(&s, "Cursed"), controller(&s, "Monster")), (A, B));
    assert_eq!(pt(&s, "Hill Giant"), (4, 2));
    s.cast_at(A, "Monstrous Rage", "Hill Giant").resolve();
    // 3/3 with two Monsters and two times +2/+0.
    assert_eq!(pt(&s, "Hill Giant"), (9, 5));
    assert!(has(&s, "Hill Giant", Keyword::Trample));
    assert!(!s.names(A, Zone::Battlefield).contains(&"Cursed".into()));
    s.to_turn(B, Upkeep);
    assert_eq!(pt(&s, "Hill Giant"), (5, 5));
}

// One token for each creature. [CR 111.10j, 303.4i]
#[test]
fn asinine_antics() {
    let mut s = Scenario::new()
        .battlefield(A, "6 Island; Gray Ogre")
        .battlefield(B, "Hill Giant; Craw Wurm; Forest")
        .hand(A, "Asinine Antics")
        .start(B, PrecombatMain);
    s.cast(A, "Asinine Antics").resolve();
    assert_eq!((pt(&s, "Hill Giant"), pt(&s, "Craw Wurm")), ((1, 1), (1, 1)));
    assert_eq!(pt(&s, "Gray Ogre"), (2, 2));
    assert_eq!(s.names(A, Zone::Battlefield).iter().filter(|n| *n == "Cursed").count(), 2);
}

// "You" is the controller of the Role. It counts itself. [CR 111.10p]
#[test]
fn ellivere() {
    let mut s = Scenario::new()
        .battlefield(A, "Ellivere of the Wild Court; Gray Ogre; Smoke")
        .library(A, "3 Island")
        .start(A, PrecombatMain);
    s.attack(&["Ellivere of the Wild Court", "Gray Ogre"]).target(&["Gray Ogre"]).resolve();
    assert_eq!(pt(&s, "Gray Ogre"), (4, 4));
    s.to(CombatDamage);
    // Only the Ogre is enchanted.
    assert_eq!((s.life(B), s.stack().len()), (12, 1));
    s.resolve();
    assert_eq!(s.names(A, Zone::Hand).len(), 1);
}

// [CR 111.10q]
#[test]
fn a_wicked_role() {
    let mut s = Scenario::new()
        .battlefield(A, "2 Swamp; 2 Mountain; Gray Ogre")
        .hand(A, "Lord Skitter's Blessing; Shock; Shock")
        .library(A, "5 Island")
        .library(B, "5 Island")
        .start(A, PrecombatMain);
    s.cast_and_resolve(A, "Lord Skitter's Blessing").target(&["Gray Ogre"]).resolve();
    assert_eq!(pt(&s, "Gray Ogre"), (3, 3));
    s.cast_at(A, "Shock", "Gray Ogre").resolve().cast_at(A, "Shock", "Gray Ogre").resolve();
    assert_eq!(s.stack(), ["Wicked ability"]);
    s.resolve();
    assert_eq!((s.life(A), s.life(B)), (20, 19));
}

// The creature's controller controls its ability. [CR 111.10r, 603.4]
#[test]
fn a_young_hero() {
    let mut s = Scenario::new()
        .battlefield(A, "Mountain; Protective Parents; Gray Ogre")
        .hand(A, "Shock")
        .library(A, "5 Island")
        .library(B, "5 Island")
        .start(A, PrecombatMain);
    s.cast_at(A, "Shock", "Protective Parents").resolve();
    s.expects(A, Reason::Targets).target(&["Gray Ogre"]).resolve();
    for size in [3, 4] {
        s.attack(&["Gray Ogre"]).resolve();
        assert_eq!(pt(&s, "Gray Ogre"), (size, size));
        s.to_turn(B, Upkeep).to_turn(A, PrecombatMain);
    }
    s.attack(&["Gray Ogre"]);
    assert_eq!(s.stack(), [""; 0]);
}

// Without something to enchant there is no token; if nothing says what, its controller
// chooses. An Equipment is created all the same.
// [CR 303.4f, 303.4g, 303.4h, 303.4i, 301.5e]
#[test]
fn tokens_that_are_attached() {
    let mut s = Scenario::new()
        .define(
            r#"[
            (name: "Curse Nothing", mana_cost: "{0}", types: [Instant], abilities: [
                Spell(targets: [(what: [Not(Player)])], effects: [
                    Move(what: Target(0), to: Exile),
                    Create(token: Named(CursedRole), attached: Target(0)),
                ]),
            ]),
            (name: "Curse Something", mana_cost: "{0}", types: [Instant], abilities: [
                Spell(effects: [Create(token: Named(CursedRole))]),
            ]),
            (name: "Arm", mana_cost: "{0}", types: [Instant], abilities: [
                Spell(targets: [(what: [Not(Player)])], effects: [
                    Create(attached: Target(0), token: New(
                        name: "Sword", types: [Artifact], subtypes: ["Equipment"],
                    )),
                ]),
            ]),
            (name: "Hang", mana_cost: "{0}", types: [Instant], abilities: [
                Spell(targets: [(what: [Not(Player)])], effects: [
                    Create(attached: Target(0), token: New(name: "Rock", types: [Artifact])),
                    Choose(from: [In(Hand), OwnedBy(You), Type(Artifact)], slot: "it"),
                    Move(what: Slot("it"), to: Battlefield, attached: Target(0)),
                ]),
            ]),
        ]"#,
        )
        .battlefield(A, "Gray Ogre; Hill Giant; Forest")
        .hand(A, "2 Curse Nothing; Curse Something; 2 Arm; Hang; Memnite")
        .start(A, PrecombatMain);
    let host = |s: &Play, name| s.game.object(s.permanent(name)).unwrap().attached;
    s.cast(A, "Curse Something").pass().pass().expects(A, Reason::Enchant);
    assert_eq!(s.candidates(), ["Gray Ogre", "Hill Giant"]);
    s.select(&["Hill Giant"]);
    assert_eq!(pt(&s, "Hill Giant"), (1, 1));

    s.cast_at(A, "Arm", "Gray Ogre").resolve().cast_at(A, "Arm", "Forest").resolve();
    assert_eq!(host(&s, "Sword"), Some(s.permanent("Gray Ogre").into()));
    assert_eq!(host(&s, "Sword#2"), None);
    s.cast_at(A, "Hang", "Gray Ogre").pass().pass().select(&["Memnite"]);
    assert_eq!((host(&s, "Rock"), host(&s, "Memnite")), (None, None));

    s.cast_at(A, "Curse Nothing", "Gray Ogre").resolve();
    s.cast_at(A, "Curse Nothing", "Hill Giant").resolve();
    assert!(!s.names(A, Zone::Battlefield).contains(&"Cursed".into()));
}

// ---- Junk ----

// The card can be played this turn, following the usual rules for that. [CR 111.10t]
#[test]
fn junk() {
    let mut s = Scenario::new()
        .battlefield(A, "7 Forest; Winter Orb; Smoke")
        .hand(A, "Break Down; Break Down")
        .library(A, "Island; Runeclaw Bear; 3 Swamp")
        .library(B, "3 Swamp")
        .start(A, PrecombatMain);
    s.cast_at(A, "Break Down", "Winter Orb").resolve();
    s.cast_at(A, "Break Down", "Smoke");
    assert!(!s.can_activate("Junk Token")); // Only as a sorcery.
    s.resolve();
    s.activate("Junk Token").resolve().activate("Junk Token").resolve();
    let exiled = |s: &Play| s.game.exile().iter().map(|o| s.name(*o)).collect::<Vec<_>>();
    assert_eq!(exiled(&s), ["Island", "Runeclaw Bear"]);
    assert!(s.offers("Island"));
    assert!(!s.offers("Runeclaw Bear")); // One Forest is left.
    s.play_land(A, "Island");
    s.cast_and_resolve(A, "Runeclaw Bear");
    assert!(exiled(&s).is_empty());
}

// [CR 111.10t, 611.2a]
#[test]
fn junk_from_yesterday() {
    let mut s = Scenario::new()
        .battlefield(A, "3 Forest; Winter Orb")
        .battlefield(B, "Swamp")
        .hand(A, "Break Down")
        .library(A, "Memnite; 3 Swamp")
        .library(B, "3 Swamp")
        .start(A, PrecombatMain);
    s.cast_at(A, "Break Down", "Winter Orb").resolve();
    s.activate("Junk Token").resolve();
    assert!(s.offers("Memnite"));
    s.to_turn(B, Upkeep).to_turn(A, PrecombatMain);
    assert!(!s.offers("Memnite"));
}

// ---- Counters and timestamps ----

// [CR 122.4, 704.5r]
#[test]
fn a_limit_on_counters() {
    let mut s = Scenario::new()
        .define(
            r#"[
            (name: "Weaver", types: [Creature], power: 4, toughness: 1, abilities: [
                MaxCounters(kind: "dream", n: 3),
            ]),
            (name: "Dream", mana_cost: "{0}", types: [Instant], abilities: [
                Spell(targets: [(what: [Type(Creature)])], effects: [
                    PutCounters(kind: "dream", count: N(5), on: Target(0)),
                    PutCounters(kind: "charge", count: N(5), on: Target(0)),
                ]),
            ]),
        ]"#,
        )
        .battlefield(A, "Weaver; Gray Ogre")
        .hand(A, "2 Dream")
        .start(A, PrecombatMain);
    let on = |s: &Play, name: &str| {
        let counters = &s.game.object(s.permanent(name)).unwrap().counters;
        ["dream", "charge"].map(|k| counters.get(&CounterKind::new(k)).copied().unwrap_or(0))
    };
    s.cast_at(A, "Dream", "Weaver").resolve().cast_at(A, "Dream", "Gray Ogre").resolve();
    assert_eq!((on(&s, "Weaver"), on(&s, "Gray Ogre")), ([3, 5], [5, 5]));
}

const RAISING: &str = r#"[
    (name: "Ones", types: [Enchantment], abilities: [
        Static(what: [Type(Creature)], does: [Base(power: N(1), toughness: N(1))]),
    ]),
    (name: "Threes", types: [Enchantment], abilities: [
        Static(what: [Type(Creature)], does: [Base(power: N(3), toughness: N(3))]),
    ]),
    (name: "Shy", types: [Creature], power: 5, toughness: 5, abilities: [
        Static(does: [Base(power: N(1), toughness: N(1))]),
    ]),
    (name: "Raise", mana_cost: "{0}", types: [Instant], abilities: [Spell(effects: [
        Move(what: All([In(Graveyard), Type(Enchantment)]), to: Battlefield, under: Owner),
    ])]),
    (name: "Grow", mana_cost: "{0}", types: [Instant], abilities: [Spell(effects: [
        Move(what: All([In(Graveyard), Type(Creature)]), to: Battlefield, under: Owner, being: [
            Base(power: N(4), toughness: N(4)),
        ]),
    ])]),
]"#;

// The active player's objects are older than those of others. Each player orders their
// own. [CR 613.7m]
#[test]
fn entering_at_the_same_time() {
    for (first, last, size) in [("Ones", "Threes", 3), ("Threes", "Ones", 1)] {
        let mut s = Scenario::new()
            .define(RAISING)
            .battlefield(B, "Gray Ogre")
            .graveyard(A, "Ones; Threes")
            .hand(A, "Raise")
            .start(A, PrecombatMain);
        s.cast(A, "Raise").pass().pass().expects(A, Reason::TimestampOrder);
        s.select(&[first, last]);
        assert_eq!(pt(&s, "Gray Ogre"), (size, size));
    }
    for (active, size) in [(A, 3), (B, 1)] {
        let mut s = Scenario::new()
            .define(RAISING)
            .battlefield(B, "Gray Ogre")
            .graveyard(A, "Ones")
            .graveyard(B, "Threes")
            .hand(A, "Raise")
            .start(active, PrecombatMain);
        s.cast(A, "Raise").resolve();
        assert_eq!(pt(&s, "Gray Ogre"), (size, size));
    }
}

// The effect that puts it there comes after its own. [CR 613.7n, 611.2e]
#[test]
fn an_effect_on_what_enters() {
    let mut s =
        Scenario::new().define(RAISING).graveyard(A, "Shy").hand(A, "Grow").start(A, PrecombatMain);
    s.cast(A, "Grow").resolve();
    assert_eq!(pt(&s, "Shy"), (4, 4));
}
