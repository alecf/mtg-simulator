//! Copying objects and exchanging control of them. CR 707, 701.12, 613.2.

use Step::*;
use mtg_cards::scenario::*;
use mtg_engine::{
    card::{Ability, Keyword},
    types::{CardType, Color, Supertype},
    view::Chars,
};

/// A free way to destroy anything, a creature to come at any time, and an artifact with
/// linked abilities.
const TOOLS: &str = r#"[
    (name: "Farewell", mana_cost: "{0}", types: [Instant], abilities: [
        Spell(targets: [(what: [Not(Player)])], effects: [Destroy(Target(0))]),
    ]),
    (name: "Quick Newt", mana_cost: "{0}", types: [Creature], power: 1, toughness: 3, abilities: [
        Keyword(Flash),
    ]),
    (name: "Jar", mana_cost: "{0}", types: [Artifact], abilities: [
        Activated(cost: [Mana("{0}")], body: (
            targets: [(what: [Type(Creature)])],
            effects: [Move(what: Target(0), to: Exile, slot: "kept"), Link("kept")],
        )),
        Activated(cost: [Mana("{0}")], body: (
            effects: [Move(what: Linked("kept"), to: Battlefield, under: Owner)],
        )),
    ]),
    (name: "Pick Off", mana_cost: "{0}", types: [Instant], abilities: [
        Spell(
            targets: [(what: [Type(Creature), OneOf([Has(Flying), Supertype(Legendary)])])],
            effects: [Destroy(Target(0))],
        ),
    ]),
    (name: "Listener", types: [Enchantment], abilities: [
        Triggered(when: Casts(who: You), body: (effects: [GainLife(who: You, amount: N(1))])),
    ]),
    (name: "Workshop", mana_cost: "{0}", types: [Enchantment], abilities: [
        Activated(cost: [Sacrifice(what: [Type(Creature)], slot: "it")], body: (
            effects: [Create(token: CopyOf(of: Slot("it")))],
        )),
    ]),
]"#;

fn scene(mine: &str, theirs: &str) -> Scenario {
    Scenario::new().define(TOOLS).battlefield(A, mine).battlefield(B, theirs)
}
fn of(s: &Play, id: ObjId) -> &Chars {
    s.game.chars(id)
}
fn pt(s: &Play, id: ObjId) -> (i32, i32) {
    (of(s, id).power.expect("a creature"), of(s, id).toughness.expect("a creature"))
}
fn subtypes(s: &Play, id: ObjId) -> Vec<String> {
    of(s, id).subtypes.iter().map(|t| t.to_string()).collect()
}

// ---- Becoming a copy ----

// The examples: it still gets +3/+3, and it has this ability. [CR 707.4, 707.4#1, 707.9a, 613.2]
// [CR 613.2a, 707.2a]
#[test]
fn unstable_shapeshifter() {
    let mut s = scene("Unstable Shapeshifter; 5 Forest; 4 Mountain; 4 Island", "")
        .hand(A, "Giant Growth; Runeclaw Bear; Hill Giant; Rite of Replication")
        .start(A, PrecombatMain);
    let it = s.permanent("Unstable Shapeshifter");
    s.cast_at(A, "Giant Growth", "Unstable Shapeshifter").resolve();
    assert_eq!(pt(&s, it), (3, 4));
    s.cast(A, "Runeclaw Bear").resolve();
    assert_eq!(s.stack().len(), 1);
    s.resolve();
    assert_eq!((&*of(&s, it).name, pt(&s, it)), ("Runeclaw Bear", (5, 5)));
    assert_eq!((subtypes(&s, it), of(&s, it).abilities.len()), (vec!["Bear".to_string()], 1));
    assert_eq!(of(&s, it).colors.iter().collect::<Vec<_>>(), [Color::Green]);
    s.cast(A, "Hill Giant").resolve().resolve();
    assert_eq!((&*of(&s, it).name, pt(&s, it)), ("Hill Giant", (6, 6)));
    // A copy of it also has the ability, and neither the bonus nor anything else.
    s.begin_cast(A, "Rite of Replication").target(&["Hill Giant#1"]);
    s.pay().resolve();
    let token = *s.game.zone(Zone::Battlefield, A).last().unwrap();
    assert_eq!((&*of(&s, token).name, pt(&s, token)), ("Hill Giant", (3, 3)));
    assert_eq!(of(&s, token).abilities, of(&s, it).abilities);
}

// Only what the text on it says is copied, not what an ability has made of it, that it is
// tapped, or its counters. [CR 707.2, 613.2c]
#[test]
fn a_copy_of_an_animated_staff() {
    let mut s = scene("Chimeric Staff (1 +1/+1, tapped); 9 Island", "")
        .hand(A, "Rite of Replication")
        .start(A, PrecombatMain);
    s.activate("Chimeric Staff").x(5).pay().resolve();
    assert_eq!(pt(&s, s.permanent("Chimeric Staff")), (6, 6));
    s.cast_at(A, "Rite of Replication", "Chimeric Staff").resolve();
    let copy = s.permanent("Chimeric Staff#2");
    assert!(!of(&s, copy).is(CardType::Creature) && of(&s, copy).is(CardType::Artifact));
    let o = s.game.object(copy).unwrap();
    assert!(!o.tapped && o.counters.is_empty());
    assert_eq!(of(&s, copy).abilities.len(), 1);
}

// What it copies is settled when it begins, whatever becomes of the original. When the
// effect ends, it is itself again. [CR 707.2b, 707.3, 611.2a]
#[test]
fn mirage_mirror() {
    let mut s = scene("Mirage Mirror; Unstable Shapeshifter; 9 Island", "")
        .hand(A, "2 Quick Newt")
        .hand(B, "Farewell")
        .library(B, "Forest")
        .start(A, PrecombatMain);
    let it = s.permanent("Mirage Mirror");
    s.cast(A, "Quick Newt").resolve().resolve(); // The Shapeshifter is a Newt.
    s.activate("Mirage Mirror").target(&["Quick Newt#1"]).pay().resolve();
    assert_eq!((&*of(&s, it).name, pt(&s, it)), ("Quick Newt", (1, 3)));
    assert_eq!(of(&s, it).abilities.len(), 2, "flash, and the Shapeshifter's");
    assert!(!of(&s, it).is(CardType::Artifact));
    s.cast_at(B, "Farewell", "Quick Newt#2").resolve();
    assert_eq!(of(&s, it).name.as_ref(), "Quick Newt");
    s.to_turn(B, Upkeep);
    assert_eq!(of(&s, it).name.as_ref(), "Mirage Mirror");
}

// [CR 707.2, 611.2c]
#[test]
fn mirrorweave() {
    let mut s = scene("Runeclaw Bear; Hill Giant; 4 Plains", "Craw Wurm; Olivia Voldaren")
        .hand(A, "Mirrorweave")
        .library(B, "Forest")
        .start(A, PrecombatMain);
    s.begin_cast(A, "Mirrorweave");
    assert!(!s.candidates().contains(&"Olivia Voldaren".to_string()));
    s.target(&["Runeclaw Bear"]).pay().resolve();
    assert_eq!(s.names(A, Zone::Battlefield).iter().filter(|n| *n == "Runeclaw Bear").count(), 2);
    assert_eq!(s.names(B, Zone::Battlefield), ["Runeclaw Bear", "Runeclaw Bear"]);
    s.to_turn(B, Upkeep);
    assert_eq!(s.names(B, Zone::Battlefield), ["Craw Wurm", "Olivia Voldaren"]);
}

// The creature to copy is chosen as it resolves, and isn't a target. [CR 707.2, 608.2d]
#[test]
fn cytoshape() {
    let mut s = scene("Runeclaw Bear; Forest; 2 Island", "Craw Wurm")
        .hand(A, "Cytoshape")
        .library(B, "Forest")
        .start(A, PrecombatMain);
    let bear = s.permanent("Runeclaw Bear");
    s.cast_at(A, "Cytoshape", "Runeclaw Bear").pass().pass();
    s.select(&["Craw Wurm"]);
    assert_eq!(pt(&s, bear), (6, 4));
    s.to_turn(B, Upkeep);
    assert_eq!(pt(&s, bear), (2, 2));
}

// A card that isn't on the battlefield can be copied too. [CR 707.1, 707.9a]
#[test]
fn dimir_doppelganger() {
    let mut s = scene("Dimir Doppelganger; 4 Island; 4 Swamp", "")
        .graveyard(B, "Craw Wurm; Runeclaw Bear")
        .start(A, PrecombatMain);
    let it = s.permanent("Dimir Doppelganger");
    s.activate("Dimir Doppelganger").target(&["Craw Wurm"]).pay().resolve();
    assert_eq!((&*of(&s, it).name, pt(&s, it)), ("Craw Wurm", (6, 4)));
    s.activate("Craw Wurm").target(&["Runeclaw Bear"]).pay().resolve();
    assert_eq!((&*of(&s, it).name, pt(&s, it)), ("Runeclaw Bear", (2, 2)));
    assert_eq!(s.names(B, Zone::Exile).len(), 2);
}

// The example: the ability tracks the permanent, whatever it is by then. [CR 707.11, 201.5, 707.11#1]
#[test]
fn a_shapeshifter_as_olivia() {
    let mut s = scene("Unstable Shapeshifter; 2 Mountain", "2 Swamp; 2 Mountain; Hill Giant")
        .hand(B, "Olivia Voldaren")
        .hand(A, "Quick Newt")
        .start(B, PrecombatMain);
    let it = s.permanent("Unstable Shapeshifter");
    s.cast(B, "Olivia Voldaren").resolve().resolve();
    assert_eq!(&*of(&s, it).name, "Olivia Voldaren");
    s.priority(A).activate("A's Olivia Voldaren").target(&["Hill Giant"]).pay();
    s.cast(A, "Quick Newt").resolve().resolve();
    assert_eq!((&*of(&s, it).name, pt(&s, it)), ("Quick Newt", (1, 3)));
    s.resolve();
    assert_eq!((pt(&s, it), s.damage("Hill Giant")), ((2, 4), 1));
    let giant = s.permanent("Hill Giant");
    assert_eq!(subtypes(&s, giant), ["Giant", "Vampire"]);
}

// The abilities it gets later aren't linked to those it had before, though they say the
// same. [CR 607.5, 707.7]
#[test]
fn linked_abilities_of_a_copy() {
    let mut s =
        scene("Mirage Mirror; Jar; 4 Island", "Hill Giant; Craw Wurm").start(A, PrecombatMain);
    s.activate("Mirage Mirror").target(&["Jar"]).pay().resolve();
    s.activate_nth("Jar#1", 0).target(&["Hill Giant"]).resolve();
    let mut other = s.clone();
    s.activate_nth("Jar#1", 1).resolve();
    assert_eq!(s.names(B, Zone::Battlefield), ["Craw Wurm", "Hill Giant"]);
    // The Jar it copies knows nothing of it.
    other.activate_nth("Jar#2", 1).resolve();
    assert_eq!(other.names(B, Zone::Battlefield), ["Craw Wurm"]);
}

// [CR 607.5, 707.7]
#[test]
fn linked_abilities_of_a_new_copy() {
    let card = r#"[(name: "Mask", types: [Artifact], abilities: [
        Activated(cost: [Mana("{0}")], body: (
            targets: [(what: [Type(Artifact), Other])],
            effects: [BecomeCopy(of: Target(0), except: [ThisAbility])],
        )),
    ])]"#;
    let mut s = Scenario::new()
        .define(TOOLS)
        .define(card)
        .battlefield(A, "Mask; Jar")
        .battlefield(B, "Hill Giant")
        .start(A, PrecombatMain);
    s.activate("Mask").target(&["Jar"]).resolve();
    s.activate_nth("Jar#1", 0).target(&["Hill Giant"]).resolve();
    s.activate_nth("Jar#1", 1).target(&["Jar"]).resolve();
    s.activate_nth("Jar#1", 0).resolve();
    assert!(s.names(B, Zone::Battlefield).is_empty());
}

// The abilities it copied are its own, so they go when its land type changes; the effect
// that makes it a copy comes first, whenever it began. [CR 305.7, 613.1a, 613.2]
#[test]
fn a_mirror_under_a_blood_moon() {
    let mut s = scene("Mirage Mirror; Blood Moon; Mutavault; 2 Island", "").start(A, PrecombatMain);
    let it = s.permanent("Mirage Mirror");
    s.activate("Mirage Mirror").target(&["Mutavault"]).pay().resolve();
    assert_eq!((&*of(&s, it).name, subtypes(&s, it)), ("Mutavault", vec!["Mountain".to_string()]));
    let [Ability::Activated(a)] = &of(&s, it).abilities[..] else { panic!() };
    assert!(a.is_mana_ability());
}

// ---- Tokens ----

// [CR 111.12, 707.2, 707.9a]
#[test]
fn heat_shimmer_and_second_harvest() {
    let mut s = scene("3 Mountain; 4 Forest", "Hill Giant")
        .hand(A, "Heat Shimmer; Second Harvest")
        .start(A, PrecombatMain);
    s.cast_at(A, "Heat Shimmer", "Hill Giant").resolve();
    s.cast(A, "Second Harvest").resolve();
    let giants: Vec<_> =
        s.game.controlled_by(A).filter(|o| of(&s, *o).is(CardType::Creature)).collect();
    assert_eq!(giants.len(), 2);
    assert!(giants.iter().all(|o| of(&s, *o).has(Keyword::Haste)));
    s.attack(&["A's Hill Giant#1", "A's Hill Giant#2"]).to(End);
    s.trigger("Hill Giant").resolve().resolve();
    assert_eq!((s.life(B), s.names(B, Zone::Battlefield).len()), (14, 1));
    assert!(s.game.controlled_by(A).all(|o| of(&s, o).is(CardType::Land)));
}

// [CR 111.12, 603.7c]
#[test]
fn kiki_jiki() {
    let mut s = scene("Kiki-Jiki, Mirror Breaker; Runeclaw Bear", "").start(A, PrecombatMain);
    s.activate("Kiki-Jiki, Mirror Breaker");
    assert_eq!(s.candidates(), ["Runeclaw Bear"]);
    s.target(&["Runeclaw Bear"]).resolve();
    assert_eq!(s.names(A, Zone::Battlefield).len(), 3);
    s.attack(&["Runeclaw Bear#2"]).to(End).resolve();
    assert_eq!((s.life(B), s.names(A, Zone::Battlefield).len()), (18, 2));
}

// It doesn't copy the ability that defines what the exception sets, but the one that
// defines types to which it adds. [CR 707.9b, 707.9d]
#[test]
fn soul_separator() {
    let run = |card: &str| {
        let mut s = scene("Soul Separator; 5 Island", "")
            .graveyard(A, &format!("{card}; Memnite; Shock"))
            .start(A, PrecombatMain);
        s.activate("Soul Separator").target(&[card]).pay().resolve();
        s
    };
    // Artifact, creature, and instant cards are left in the graveyard.
    let s = run("Tarmogoyf");
    let (token, zombie) = (s.permanent("Tarmogoyf"), s.permanent("Zombie Token"));
    assert_eq!((pt(&s, token), pt(&s, zombie)), ((1, 1), (3, 4)));
    assert_eq!(subtypes(&s, token), ["Lhurgoyf", "Spirit"]);
    assert_eq!(of(&s, token).abilities, [Ability::Keyword(Keyword::Flying)]);
    let s = run("Mistform Ultimus");
    let token = s.permanent("Mistform Ultimus");
    assert_eq!(pt(&s, token), (1, 1));
    assert!(subtypes(&s, token).contains(&"Goblin".to_string()));
}

// The last known copiable values count, not the color or size it had. [CR 608.2h, 707.2]
#[test]
fn a_copy_of_a_sacrificed_creature() {
    let mut s = scene("Workshop; Hill Giant (2 +1/+1); Forest", "")
        .hand(A, "Giant Growth")
        .start(A, PrecombatMain);
    s.cast_at(A, "Giant Growth", "Hill Giant").resolve();
    s.activate("Workshop").pay().resolve();
    assert_eq!(pt(&s, s.permanent("Hill Giant")), (3, 3));
    assert_eq!(s.names(A, Zone::Graveyard).len(), 2);
}

// ---- Spells and cards ----

// The examples: the copy is red and has the same mode; and it uses what was sacrificed for
// the original. [CR 707.9, 707.10, 707.10c, 707.9b]
#[test]
fn fork() {
    let mut s =
        scene("Forest; 2 Mountain", "Hill Giant (tapped); Glorious Anthem; Honor of the Pure")
            .hand(A, "Emerald Charm; Fork")
            .start(A, PrecombatMain);
    s.begin_cast(A, "Emerald Charm").mode(1).target(&["Glorious Anthem"]).pay();
    s.cast_at(A, "Fork", "Emerald Charm").pass().pass();
    assert_eq!(s.candidates(), ["Glorious Anthem", "Honor of the Pure"]);
    s.target(&["Honor of the Pure"]);
    let copy = *s.game.zone(Zone::Stack, A).last().unwrap();
    assert_eq!(of(&s, copy).colors.iter().collect::<Vec<_>>(), [Color::Red]);
    s.resolve().resolve();
    assert_eq!(s.names(B, Zone::Battlefield), ["Hill Giant"]);

    let mut s = scene("4 Mountain; Hill Giant", "").hand(A, "Fling; Fork").start(A, PrecombatMain);
    s.cast_at(A, "Fling", "B").cast_at(A, "Fork", "Fling").pass().pass();
    s.target(&["B"]).resolve().resolve();
    assert_eq!(s.life(B), 14);
}

// [CR 707.10f, 707.9b, 704.5j]
#[test]
fn double_major() {
    let mut s = scene("4 Mountain; 4 Swamp; Forest; Island", "")
        .hand(A, "Olivia Voldaren; Double Major")
        .start(A, PrecombatMain);
    s.cast(A, "Olivia Voldaren").cast_at(A, "Double Major", "Olivia Voldaren");
    s.resolve().resolve().resolve();
    let all: Vec<_> =
        s.game.controlled_by(A).filter(|o| of(&s, *o).name.starts_with('O')).collect();
    let legendary = |o: &&ObjId| of(&s, **o).supertypes.contains(Supertype::Legendary);
    assert_eq!((all.len(), all.iter().filter(legendary).count()), (2, 1));
}

// The copy is cast, unlike one put onto the stack; and if it isn't, it ceases to exist.
// [CR 707.12, 707.10a, 704.5e, 112.1b, 112.2a]
#[test]
fn isochron_scepter() {
    let start = || {
        let mut s = scene("Isochron Scepter; Runeclaw Bear; 4 Island; Listener", "")
            .hand(A, "Giant Growth; Island; Isochron Scepter")
            .start(A, PrecombatMain);
        s.cast(A, "Isochron Scepter").resolve().resolve().pass().pass();
        s.yes_no(A, Reason::May, true).select(&["Giant Growth"]);
        s.activate("Isochron Scepter#2").pay().pass().pass().yes_no(A, Reason::May, true);
        s
    };
    let mut s = start();
    s.select(&["Giant Growth"]).target(&["Runeclaw Bear"]);
    assert_eq!(s.stack(), ["Giant Growth", "Listener ability"]);
    s.resolve().resolve();
    assert_eq!(pt(&s, s.permanent("Runeclaw Bear")), (5, 5));
    assert_eq!(s.names(A, Zone::Exile), ["Giant Growth"]);
    assert!(s.names(A, Zone::Graveyard).is_empty());
    let mut s = start();
    s.select(&[]);
    assert_eq!((s.names(A, Zone::Exile).len(), s.stack().len()), (1, 0));
}

// One for each creature it could target, in any order. [CR 707.10d]
#[test]
fn zada() {
    let mine = "Zada, Hedron Grinder; Runeclaw Bear; Hill Giant; Wind Drake; 2 Plains; Forest";
    let mut s = scene(mine, "Craw Wurm")
        .hand(A, "Moment of Triumph; Pick Off; Giant Growth")
        .start(A, PrecombatMain);
    s.cast_at(A, "Moment of Triumph", "Zada, Hedron Grinder").pass().pass();
    s.expects(A, Reason::CopyOrder);
    let (bear, giant) = (s.permanent("Runeclaw Bear"), s.permanent("Hill Giant"));
    let drake = s.permanent("Wind Drake");
    s.answer(Answer::Select(vec![drake.into(), bear.into(), giant.into()]));
    assert_eq!(s.stack().len(), 4);
    s.resolve(); // The last one of them.
    assert_eq!((pt(&s, giant), pt(&s, bear)), ((5, 5), (2, 2)));
    s.resolve().resolve().resolve();
    assert_eq!((pt(&s, bear), pt(&s, drake), s.life(A)), ((4, 4), (4, 4), 28));
    // This one could target only one of the others.
    s.cast_at(A, "Pick Off", "Zada, Hedron Grinder").resolve();
    assert_eq!(s.stack().len(), 2);
    s.resolve();
    assert!(s.game.object(drake).unwrap().departed.is_some());
}

// The token it creates is the target; a spell that can't target it isn't copied.
// [CR 707.10e]
#[test]
fn frontline_heroism() {
    let start = || {
        scene("Frontline Heroism; Wind Drake; Plains", "")
            .hand(A, "Moment of Triumph; Pick Off")
            .start(A, PrecombatMain)
    };
    let mut s = start();
    s.cast_at(A, "Moment of Triumph", "Wind Drake").resolve();
    assert_eq!(s.stack().len(), 2);
    s.resolve();
    assert_eq!(pt(&s, s.permanent("Soldier Token")), (3, 3));
    assert_eq!(pt(&s, s.permanent("Wind Drake")), (2, 2));
    let mut s = start();
    s.cast_at(A, "Pick Off", "Wind Drake").resolve();
    assert_eq!(s.stack().len(), 1);
}

// It keeps its color, even if what it copies has an ability that defines its own.
// [CR 707.9c, 707.9d]
#[test]
fn keeping_its_color() {
    let card = r#"[(name: "Painted Mimic", mana_cost: "{U}", types: [Creature], power: 1, toughness: 1, abilities: [
        Activated(cost: [Mana("{0}")], body: (
            targets: [(what: [Type(Creature), Other])],
            effects: [BecomeCopy(of: Target(0), except: [KeepsColor])],
        )),
    ])]"#;
    for name in ["Hill Giant", "Transguild Courier"] {
        let mut s = Scenario::new()
            .define(card)
            .battlefield(A, &format!("Painted Mimic; {name}"))
            .start(A, PrecombatMain);
        let it = s.permanent("Painted Mimic");
        s.activate("Painted Mimic").target(&[name]).resolve();
        assert_eq!((&*of(&s, it).name, pt(&s, it)), (name, (3, 3)));
        assert_eq!(of(&s, it).colors.iter().collect::<Vec<_>>(), [Color::Blue]);
        assert!(of(&s, it).abilities.is_empty());
    }
}

// Nothing was chosen, so there is nothing to copy. [CR 111.12]
#[test]
fn a_copy_of_nothing() {
    let card = r#"[(name: "Gate", types: [Artifact], abilities: [
        Activated(cost: [Mana("{0}")], body: (effects: [
            Choose(from: [Type(Creature)], slot: "it"),
            Create(token: CopyOf(of: Slot("it"))),
            BecomeCopy(of: Slot("it")),
        ])),
    ])]"#;
    let mut s = Scenario::new().define(card).battlefield(A, "Gate").start(A, PrecombatMain);
    s.activate("Gate").resolve();
    assert_eq!(s.names(A, Zone::Battlefield), ["Gate"]);
}

// ---- Exchanging control ----

// Both or neither, and only between two players. [CR 701.12a, 701.12b, 110.2]
#[test]
fn switcheroo() {
    let start = |a: &str, b: &str| {
        let mut s = scene("Runeclaw Bear; Memnite; 5 Island", "Hill Giant")
            .hand(A, "Switcheroo")
            .hand(B, "Farewell")
            .start(A, PrecombatMain);
        s.begin_cast(A, "Switcheroo").target(&[a, b]).pay();
        s
    };
    let control = |s: &Play, name| s.game.object(s.permanent(name)).unwrap().controller;
    let mut s = start("Runeclaw Bear", "Hill Giant");
    let mut other = s.clone();
    s.resolve();
    assert_eq!((control(&s, "Runeclaw Bear"), control(&s, "Hill Giant")), (Some(B), Some(A)));
    // The example.
    other.cast_at(B, "Farewell", "Hill Giant").resolve().resolve();
    assert_eq!(control(&other, "Runeclaw Bear"), Some(A));
    let mut s = start("Runeclaw Bear", "Memnite");
    s.resolve();
    assert_eq!(control(&s, "Memnite"), Some(A));
}

// The permanent stays under the control of whoever controlled the spell. [CR 110.2b, 112.4]
// [CR 400.7a]
#[test]
fn aethersnatch() {
    let mut s = scene("4 Mountain", "6 Island")
        .hand(A, "Hill Giant")
        .hand(B, "Aethersnatch")
        .library(B, "Forest")
        .start(A, PrecombatMain);
    s.cast(A, "Hill Giant").cast_at(B, "Aethersnatch", "Hill Giant").resolve().resolve();
    let giant = s.permanent("Hill Giant");
    let o = s.game.object(giant).unwrap();
    assert_eq!((o.controller, o.owner), (Some(B), A));
    s.to_turn(B, PrecombatMain);
    assert_eq!(s.game.object(giant).unwrap().controller, Some(B));
}

// ---- A spell that is put on the stack again ----

/// "Target spell's controller exiles it with [two] delay counters on it. At the beginning of each of
/// that player's upkeeps, if that card is exiled, remove a delay counter from it. If the card has no
/// delay counters on it, the player puts it onto the stack as a copy of the original spell."
const DELAYED: &str = r#"[
    (name: "Meddle", mana_cost: "{0}", types: [Instant], abilities: [
        Spell(targets: [(what: [In(Stack)])], effects: [
            Note(what: Controller(Target(0)), slot: "they"),
            Note(what: Target(0), slot: "spell"),
            Move(what: Target(0), to: Exile, slot: "card"),
            PutCounters(kind: "delay", count: N(2), on: Slot("card")),
            Delayed(always: true, ability: (
                when: Step(step: Upkeep, whose: Slot("they")),
                only_if: Exists([In(Exile), Among(Slot("card"))]),
                body: (effects: [
                    RemoveCounters(kind: "delay", count: N(1), from: Slot("card")),
                    If(cond: Is(Slot("card"), [Not(HasCounter("delay"))]), then: [Move(
                        what: Slot("card"), to: Stack, as_spell: Slot("spell"),
                        under: Player(Slot("they")),
                    )]),
                ]),
            )),
        ]),
    ]),
    (name: "Bolt", mana_cost: "{0}", types: [Sorcery], abilities: [
        Spell(targets: [(what: [Type(Creature)])], effects: [Destroy(Target(0))]),
    ]),
    (name: "Growth", mana_cost: "{X}", types: [Sorcery], abilities: [
        OptionalCost(name: "kicked", cost: [Life(N(1))]),
        Spell(effects: [
            GainLife(who: You, amount: X),
            If(cond: Paid("kicked"), then: [GainLife(who: You, amount: N(10))]),
        ]),
    ]),
    (name: "Again", mana_cost: "{G}", types: [Sorcery], abilities: [
        Named(word: Flashback, cost: [Mana("{0}")]),
        Spell(effects: [GainLife(who: You, amount: N(1))]),
    ]),
    (name: "Lurker", mana_cost: "{G}", types: [Creature], power: 5, toughness: 5, abilities: [
        Keyword(Flying), Morph(cost: [Mana("{G}")]),
    ]),
]"#;
fn delayed() -> Scenario {
    Scenario::new()
        .define(TOOLS)
        .define(DELAYED)
        .library(A, "9 Forest")
        .library(B, "9 Forest")
        .hand(B, "Meddle; Meddle")
}
/// To A's turn after the next one, where the second counter has been removed.
fn wait(s: &mut Play) {
    for _ in 0..2 {
        s.to_turn(B, Upkeep).to_turn(A, Upkeep);
        assert_eq!(s.stack().len(), 1);
        s.resolve();
    }
}

// It has the targets, the value of X and the costs that were paid, but isn't cast.
// [CR 707.2, 707.10]
#[test]
fn a_spell_goes_onto_the_stack_again() {
    let s = delayed().hand(A, "Bolt").battlefield(A, "Listener").battlefield(B, "Jar; Quick Newt");
    let mut s = s.start(A, PrecombatMain);
    let life = s.life(A) + 1; // Only for casting it the first time.
    s.cast_at(A, "Bolt", "Quick Newt");
    s.cast_at(B, "Meddle", "Bolt").resolve();
    let card = s.find(Zone::Exile, A, "Bolt");
    assert_eq!(s.game.object(card).unwrap().counters[&CounterKind::new("delay")], 2);
    wait(&mut s);
    assert_eq!(s.stack(), ["Bolt"]);
    assert_eq!(s.life(A), life);
    s.resolve();
    assert_eq!(s.names(B, Zone::Graveyard), ["Meddle", "Quick Newt"]);
    assert_eq!(s.names(A, Zone::Graveyard), ["Bolt"]);
    // Only once.
    s.to_turn(B, Upkeep).to_turn(A, Upkeep);
    assert!(s.stack().is_empty());
}
// A target that has left long ago isn't one any more. [CR 400.7, 608.2b]
#[test]
fn a_spell_put_there_again_without_its_target() {
    let s = delayed().hand(A, "Bolt; Farewell").battlefield(B, "Jar; Quick Newt");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Bolt", "Quick Newt").cast_at(B, "Meddle", "Bolt").resolve();
    s.cast_at(A, "Farewell", "Quick Newt").resolve();
    wait(&mut s);
    assert_eq!(s.stack(), ["Bolt"]);
    s.resolve();
    assert_eq!(s.names(A, Zone::Graveyard), ["Farewell", "Bolt"]);
}
// [CR 707.2, 707.10]
#[test]
fn a_spell_put_there_again_as_it_was_announced() {
    let s = delayed().hand(A, "Growth").battlefield(A, "3 Forest");
    let mut s = s.start(A, PrecombatMain);
    let life = s.life(A);
    s.begin_cast(A, "Growth").expects(A, Reason::OptionalCosts).choose(Choice::OptionalCost(0));
    s.x(3).pay();
    s.cast_at(B, "Meddle", "Growth").resolve();
    wait(&mut s);
    // It can be delayed again, and countered.
    s.cast_at(B, "Meddle", "Growth").resolve();
    wait(&mut s);
    s.resolve();
    assert_eq!(s.life(A), life - 1 + 13);
}
// It still knows that its flashback cost was paid. [CR 702.34a]
#[test]
fn a_flashed_back_spell_put_there_again() {
    let mut s = delayed().graveyard(A, "Again").start(A, PrecombatMain);
    s.cast(A, "Again");
    s.cast_at(B, "Meddle", "Again").resolve();
    wait(&mut s);
    assert_eq!(s.stack(), ["Again"]);
    s.resolve();
    assert_eq!(s.names(A, Zone::Exile), ["Again"]);
    assert_eq!(s.life(A), 21);
}
// A copy of a face-down spell is a nameless 2/2, but not face down. [CR 707.2, 708.2]
#[test]
fn a_face_down_spell_put_there_again() {
    let s = delayed().hand(A, "Lurker").battlefield(A, "3 Forest");
    let mut s = s.start(A, PrecombatMain);
    s.cast_face_down(A, "Lurker").pay();
    s.begin_cast(B, "Meddle");
    let spell = s.game.stack()[0];
    s.answer(Answer::Select(vec![spell.into()])).pay().resolve();
    wait(&mut s);
    s.resolve();
    let it = *s.game.battlefield().last().expect("it has resolved");
    assert_eq!(pt(&s, it), (2, 2));
    assert!(!s.game.object(it).unwrap().is_face_down() && of(&s, it).abilities.is_empty());
    assert_eq!(&*of(&s, it).name, "");
}
