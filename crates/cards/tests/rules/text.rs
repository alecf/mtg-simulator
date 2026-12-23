//! Text-changing effects. CR 612, 613.1c, 701.12h.

use Step::*;
use mtg_cards::scenario::*;
use mtg_engine::{
    card::Keyword,
    types::{CardType, Color},
    words::Word,
};

/// Free spells that change text, and some that don't.
const CARDS: &str = r#"[
    (name: "Growth", mana_cost: "{0}", types: [Instant], abilities: [Spell(
        targets: [(what: [Type(Creature)])],
        effects: [Lasting(what: Target(0), does: [Gain([Static(
            what: [Other, Subtype("Goblin")], does: [Boost(power: N(5))],
        )])])],
    )]),
    (name: "Zombify", mana_cost: "{0}", types: [Instant], abilities: [Spell(
        targets: [(what: [Type(Creature)])],
        effects: [Lasting(what: Target(0), does: [Subtypes(types: ["Zombie"])], until: Forever)],
    )]),
    (name: "Muzzle", mana_cost: "{0}", types: [Instant], abilities: [Spell(
        targets: [(what: [Type(Creature)])],
        effects: [Lasting(what: Target(0), does: [LoseAbilities])],
    )]),
    (name: "Zombie King", types: [Creature], subtypes: ["Zombie"], power: 1, toughness: 1, abilities: [
        Static(what: [Other, Subtype("Zombie")], does: [Boost(power: N(1), toughness: N(1))]),
    ]),
]"#;

fn scene(mine: &str, theirs: &str) -> Scenario {
    Scenario::new().define(CARDS).battlefield(A, mine).battlefield(B, theirs)
}
fn pt(s: &Play, name: &str) -> (i32, i32) {
    let c = s.game.chars(s.permanent(name));
    (c.power.unwrap(), c.toughness.unwrap())
}
fn types(s: &Play, name: &str) -> Vec<String> {
    s.game.chars(s.permanent(name)).subtypes.iter().map(ToString::to_string).collect()
}
/// Cast one of the cards that change words.
fn hack(s: &mut Play, card: &str, target: &str, from: &str, to: &str) {
    s.cast_at(A, card, target).pass().pass().words(from, to);
}

// Its type line and rules text both change, but neither its name nor other cards. An
// effect on its type isn't part of its text.
// [CR 612.1, 612.2, 613.1c, 611.2a]
#[test]
fn artificial_evolution() {
    let mut s = scene("Goblin King; Mons's Goblin Raiders; Zombie King; 9 Island", "3 Forest")
        .hand(A, "3 Artificial Evolution")
        .library(A, "9 Forest")
        .library(B, "9 Forest")
        .start(A, PrecombatMain);
    assert_eq!(pt(&s, "Mons's Goblin Raiders"), (2, 2));
    hack(&mut s, "Artificial Evolution", "Goblin King", "Goblin", "Zombie");
    assert_eq!(types(&s, "Goblin King"), ["Zombie"]);
    assert_eq!(pt(&s, "Mons's Goblin Raiders"), (1, 1));
    // Each other Zombie gets +1/+1.
    assert_eq!(pt(&s, "Goblin King"), (3, 3));
    assert_eq!(pt(&s, "Zombie King"), (2, 2));
    // It lasts, and both changes add up.
    s.to_turn(A, PrecombatMain);
    hack(&mut s, "Artificial Evolution", "Goblin King", "Zombie", "Elf");
    assert_eq!(types(&s, "Goblin King"), ["Elf"]);
    assert_eq!(pt(&s, "Zombie King"), (1, 1));
}

// The new word can't be the old one, or Wall; anything else will do, whether or not the
// text contains the old one. [CR 612.1, 608.2d]
#[test]
fn which_words() {
    let mut s = scene("Runeclaw Bear; 3 Island", "")
        .hand(A, "Artificial Evolution; Crystal Spray")
        .start(A, PrecombatMain);
    s.cast_at(A, "Artificial Evolution", "Runeclaw Bear").pass().pass();
    s.expects(A, Reason::OldWord);
    let words = |s: &Play| {
        let word = |c: &Choice| match c {
            Choice::Word(Word::Subtype(t)) => t.to_string(),
            Choice::Word(Word::Color(c)) => format!("{c:?}"),
            c => panic!("{c:?}"),
        };
        s.options().iter().map(word).collect::<Vec<_>>()
    };
    let has = |s: &Play, w: &str| words(s).contains(&w.to_string());
    assert!(has(&s, "Elf") && has(&s, "Wall") && !has(&s, "Forest"));
    s.choose(Choice::Word(Word::Subtype("Elf".parse().unwrap())));
    s.expects(A, Reason::NewWord);
    assert!(!has(&s, "Elf") && !has(&s, "Wall") && has(&s, "Bear"));
    s.choose(Choice::Word(Word::Subtype("Merfolk".parse().unwrap())));
    assert_eq!(types(&s, "Runeclaw Bear"), ["Bear"]);
    // One color word with another, or one basic land type with another.
    let mut s = scene("Runeclaw Bear; 3 Island", "")
        .hand(A, "Crystal Spray")
        .library(A, "Forest")
        .start(A, PrecombatMain);
    s.cast_at(A, "Crystal Spray", "Runeclaw Bear").pass().pass();
    assert_eq!(words(&s).len(), 10);
    s.choose(Choice::Word(Word::Subtype("Swamp".parse().unwrap())));
    assert_eq!(words(&s), ["Forest", "Island", "Mountain", "Plains"].map(String::from).to_vec());
}

// A land's type is a word on it, and its mana ability goes with it; mana symbols aren't
// words. [CR 612.2, 305.6, 611.2a]
#[test]
fn magical_hack_on_a_land() {
    let mut s = scene("2 Island; Forest; Llanowar Elves", "Karma")
        .hand(A, "2 Magical Hack; Gnat Miser; Giant Growth")
        .library(A, "2 Plains")
        .library(B, "2 Plains")
        .start(A, PrecombatMain);
    hack(&mut s, "Magical Hack", "Forest", "Forest", "Swamp");
    assert_eq!(types(&s, "Forest"), ["Swamp"]);
    let c = s.game.chars(s.permanent("Forest"));
    assert_eq!((&*c.name, c.abilities.len()), ("Forest", 1));
    // It makes black mana now, and the elves still make green mana.
    s.cast_and_resolve(A, "Gnat Miser");
    assert!(s.tapped("Forest"));
    hack(&mut s, "Magical Hack", "Llanowar Elves", "Forest", "Swamp");
    s.cast_at(A, "Giant Growth", "Llanowar Elves").resolve();
    assert!(s.tapped("Llanowar Elves"));
}

// "Damage equal to the number of Forests", now. [CR 612.2]
#[test]
fn karma() {
    let mut s =
        scene("2 Forest; Swamp; Karma; Island", "").hand(A, "Magical Hack").start(A, Upkeep);
    assert_eq!(s.stack().len(), 1);
    hack(&mut s, "Magical Hack", "Karma", "Swamp", "Forest");
    // The ability on the stack is on its own already. [CR 113.7a]
    s.resolve();
    assert_eq!(s.life(A), 19);
    let mut s = scene("2 Forest; Swamp; Karma; Island", "")
        .hand(A, "Magical Hack")
        .library(A, "4 Plains")
        .library(B, "4 Plains")
        .start(A, PrecombatMain);
    hack(&mut s, "Magical Hack", "Karma", "Swamp", "Forest");
    s.to_turn(A, Upkeep).resolve();
    assert_eq!(s.life(A), 18);
}

// Changing the text of a spell can make its target illegal, or let it do something else.
// Its targets stay as they are. [CR 612.1, 612.2, 612.2a, 608.2b]
#[test]
fn changing_a_spell() {
    let start = || {
        scene("5 Island; 3 Swamp; 2 Mountain", "Runeclaw Bear; Hill Giant")
            .hand(A, "Deathmark; Sleight of Mind; Krenko's Command; Artificial Evolution")
            .start(A, PrecombatMain)
    };
    let mut s = start();
    s.cast_at(A, "Deathmark", "Runeclaw Bear");
    hack(&mut s, "Sleight of Mind", "Deathmark", "green", "red");
    s.resolve();
    assert!(s.names(B, Zone::Battlefield).contains(&"Runeclaw Bear".into()));
    let mut s = start();
    s.cast_at(A, "Deathmark", "Runeclaw Bear");
    hack(&mut s, "Sleight of Mind", "Deathmark", "white", "red");
    s.resolve();
    assert!(!s.names(B, Zone::Battlefield).contains(&"Runeclaw Bear".into()));
    // The creature type defines the names of the tokens as well.
    let mut s = start();
    s.cast(A, "Krenko's Command").pay();
    hack(&mut s, "Artificial Evolution", "Krenko's Command", "Goblin", "Pirate");
    s.resolve();
    assert_eq!(types(&s, "Pirate Token"), ["Pirate"]);
    assert_eq!(s.names(A, Zone::Battlefield).iter().filter(|n| *n == "Pirate Token").count(), 2);
}

// The text of a permanent spell is still changed when it has become a permanent.
// [CR 400.7a, 612.1]
#[test]
fn changing_a_permanent_spell() {
    let mut s = scene("Mons's Goblin Raiders; Zombie King; 2 Island; 3 Mountain", "")
        .hand(A, "Goblin King; Artificial Evolution")
        .start(A, PrecombatMain);
    s.cast(A, "Goblin King").pay();
    hack(&mut s, "Artificial Evolution", "Goblin King", "Goblin", "Zombie");
    s.resolve();
    assert_eq!(pt(&s, "Zombie King"), (2, 2));
    assert_eq!(pt(&s, "Mons's Goblin Raiders"), (1, 1));
}

// A token's subtypes and rules text come from what created it, and can be changed. Its
// name can't. [CR 612.4, 612.2]
#[test]
fn changing_a_token() {
    let mut s = scene("Zombie King; 2 Island; 2 Mountain", "")
        .hand(A, "Krenko's Command; Artificial Evolution")
        .start(A, PrecombatMain);
    s.cast_and_resolve(A, "Krenko's Command");
    hack(&mut s, "Artificial Evolution", "Goblin Token", "Goblin", "Zombie");
    let changed = s.names(A, Zone::Battlefield).into_iter().filter(|n| n == "Goblin Token");
    assert_eq!(changed.count(), 2);
    let sizes = ["Goblin Token#1", "Goblin Token#2"].map(|n| pt(&s, n));
    assert!(sizes.contains(&(2, 2)) && sizes.contains(&(1, 1)));
}

// Neither abilities that effects have given it nor types they have given it are part of
// its text. [CR 612.3, 613.1c, 613.1d]
#[test]
fn what_effects_have_given() {
    let mut s = scene("Runeclaw Bear; Mons's Goblin Raiders; Zombie King; Island", "")
        .hand(A, "Growth; Artificial Evolution; Zombify")
        .start(A, PrecombatMain);
    s.cast_at(A, "Growth", "Runeclaw Bear").resolve();
    assert_eq!(pt(&s, "Mons's Goblin Raiders"), (6, 1));
    hack(&mut s, "Artificial Evolution", "Runeclaw Bear", "Goblin", "Zombie");
    assert_eq!(pt(&s, "Mons's Goblin Raiders"), (6, 1));
    assert_eq!(pt(&s, "Zombie King"), (1, 1));
    let mut s = scene("Runeclaw Bear; Island", "")
        .hand(A, "Zombify; Artificial Evolution")
        .start(A, PrecombatMain);
    s.cast_at(A, "Zombify", "Runeclaw Bear").resolve();
    hack(&mut s, "Artificial Evolution", "Runeclaw Bear", "Zombie", "Elf");
    assert_eq!(types(&s, "Runeclaw Bear"), ["Zombie"]);
}

// A copy has the text as it was printed. [CR 707.2, 613.2c]
#[test]
fn copies_are_not_changed() {
    let mut s = scene("Goblin King; 5 Island", "")
        .hand(A, "Artificial Evolution; Rite of Replication")
        .start(A, PrecombatMain);
    hack(&mut s, "Artificial Evolution", "Goblin King", "Goblin", "Zombie");
    s.cast_at(A, "Rite of Replication", "Goblin King").resolve();
    let mut both = [types(&s, "Goblin King#1"), types(&s, "Goblin King#2")];
    both.sort();
    assert_eq!(both, [["Goblin"], ["Zombie"]]);
}

// Control and text change at once, and only one word is chosen. [CR 612.1, 613.1b, 613.1c]
#[test]
fn new_blood() {
    let vampire =
        r#"[(name: "Vlad", types: [Creature], subtypes: ["Vampire"], power: 1, toughness: 1)]"#;
    let mut s = Scenario::new()
        .define(vampire)
        .battlefield(A, "Vlad; 4 Swamp")
        .battlefield(B, "Goblin King; Mons's Goblin Raiders")
        .hand(A, "New Blood")
        .start(A, PrecombatMain);
    s.cast_at(A, "New Blood", "Goblin King").pay().pass().pass();
    s.expects(A, Reason::OldWord);
    s.choose(Choice::Word(Word::Subtype("Goblin".parse().unwrap())));
    assert_eq!(types(&s, "Goblin King"), ["Vampire"]);
    assert_eq!(s.game.object(s.permanent("Goblin King")).unwrap().controller, Some(A));
    assert_eq!((pt(&s, "Vlad"), pt(&s, "B's Mons's Goblin Raiders")), ((2, 2), (1, 1)));
}

// Each has the rules text of the other, whatever has happened to its abilities, while
// abilities that effects have given it stay. Nothing else about them changes.
// [CR 612.5, 701.12h, 612.3]
#[test]
fn exchange_of_words() {
    let start = |more: &str| {
        scene(&format!("Goblin King; Zombie King; Serra Angel; 9 Island; {more}"), "")
            .define(
                r#"[(name: "Farewell", mana_cost: "{0}", types: [Instant], abilities: [
                    Spell(targets: [(what: [Not(Player)])], effects: [Destroy(Target(0))]),
                ])]"#,
            )
            .hand(A, "Exchange of Words; Muzzle; Farewell; Growth")
            .start(A, PrecombatMain)
    };
    let mut s = start("");
    s.cast_at(A, "Growth", "Serra Angel").resolve();
    s.cast(A, "Exchange of Words").pay().resolve();
    s.target(&["Goblin King", "Serra Angel"]).resolve();
    let flies = |s: &Play, n: &str| s.game.chars(s.permanent(n)).has(Keyword::Flying);
    assert!(flies(&s, "Goblin King") && !flies(&s, "Serra Angel"));
    assert_eq!(types(&s, "Serra Angel"), ["Angel"]);
    // From the text of Goblin King, and from what the angel had been given.
    assert_eq!(pt(&s, "Goblin King"), (8, 3));
    // It is over when the enchantment is gone, but not when one of the creatures is.
    s.cast_at(A, "Farewell", "Exchange of Words").resolve();
    assert!(!flies(&s, "Goblin King") && flies(&s, "Serra Angel"));
    // The text is there even if the abilities have been lost.
    let mut s = start("");
    s.cast_at(A, "Muzzle", "Serra Angel").resolve();
    s.cast(A, "Exchange of Words").pay().resolve();
    s.target(&["Goblin King", "Serra Angel"]).resolve();
    assert!(flies(&s, "Goblin King"));
    s.cast_at(A, "Farewell", "Serra Angel").resolve();
    assert!(flies(&s, "Goblin King"));
    // All or nothing. [CR 701.12a]
    let mut s = start("");
    s.cast(A, "Exchange of Words").pay().resolve();
    s.target(&["Goblin King", "Serra Angel"]);
    s.cast_at(A, "Farewell", "Goblin King").resolve().resolve();
    assert!(flies(&s, "Serra Angel"));
}

// The mana ability of a basic land type isn't in the text box. [CR 612.5, 305.6]
#[test]
fn exchanging_with_a_land() {
    let mut s = scene("Dryad Arbor; Serra Angel; 3 Island", "")
        .hand(A, "Exchange of Words")
        .start(A, PrecombatMain);
    s.cast(A, "Exchange of Words").pay().resolve();
    s.target(&["Dryad Arbor", "Serra Angel"]).resolve();
    let c = s.game.chars(s.permanent("Dryad Arbor"));
    assert!(c.has(Keyword::Flying) && c.abilities.len() == 3);
    assert!(s.game.chars(s.permanent("Serra Angel")).abilities.is_empty());
}

// It has everything that the card has, and its ability, for as long as that card is on
// top. [CR 612.6, 613.1c]
#[test]
fn volraths_shapeshifter() {
    let mut s = scene("Volrath's Shapeshifter; 4 Island", "")
        .hand(A, "Serra Angel; Forest")
        .start(A, PrecombatMain);
    let it = s.permanent("Volrath's Shapeshifter");
    s.activate("Volrath's Shapeshifter").pay().pass().pass().select(&["Serra Angel"]);
    let c = s.game.chars(it);
    assert_eq!((&*c.name, c.power, c.toughness), ("Serra Angel", Some(4), Some(4)));
    assert_eq!(c.colors.iter().collect::<Vec<_>>(), [Color::White]);
    assert_eq!(c.mana_cost.as_ref().unwrap().to_string(), "{3}{W}{W}");
    assert!(c.has(Keyword::Flying) && c.has(Keyword::Vigilance));
    s.activate("Serra Angel").pay().resolve();
    // No longer a creature card.
    let c = s.game.chars(it);
    assert_eq!((&*c.name, c.power, c.toughness), ("Volrath's Shapeshifter", Some(0), Some(1)));
    assert_eq!(c.colors.iter().collect::<Vec<_>>(), [Color::Blue]);
}

// It loses its other names, types, and colors. [CR 612.8, 205.1a, 105.3]
#[test]
fn witness_protection() {
    let mut s = scene("Goblin King; Mons's Goblin Raiders; Island", "")
        .hand(A, "Witness Protection")
        .start(A, PrecombatMain);
    let king = s.permanent("Goblin King");
    s.cast_at(A, "Witness Protection", "Goblin King").resolve();
    let c = s.game.chars(king);
    assert_eq!(&*c.name, "Legitimate Businessperson");
    assert_eq!((c.power, c.toughness, c.abilities.len()), (Some(1), Some(1), 0));
    assert_eq!(c.subtypes.iter().map(ToString::to_string).collect::<Vec<_>>(), ["Citizen"]);
    assert!(c.is(CardType::Creature));
    assert_eq!(c.colors.iter().collect::<Vec<_>>(), [Color::White, Color::Green]);
    assert_eq!(pt(&s, "Mons's Goblin Raiders"), (1, 1));
}
