//! Tokens. CR 111.

use Step::*;
use mtg_cards::scenario::*;
use mtg_engine::types::{CardType, Color};

fn tokens(s: &Play, p: PlayerId) -> Vec<String> {
    let all = s.game.controlled_by(p);
    let token = |o: &ObjId| matches!(s.game.object(*o).unwrap().kind, ObjKind::Token(_));
    all.filter(token).map(|o| s.name(o)).collect()
}

// [CR 111.1, 111.2, 111.3, 111.4]
#[test]
fn creating_tokens() {
    let mut s = Scenario::new()
        .hand(A, "Dragon Fodder")
        .battlefield(A, "2 Mountain")
        .start(A, PrecombatMain);
    s.cast_and_resolve(A, "Dragon Fodder");
    assert_eq!(tokens(&s, A), ["Goblin Token", "Goblin Token"]);
    let o = s.game.object(s.permanent("Goblin Token")).unwrap();
    assert_eq!((o.owner, o.controller), (A, Some(A)));
    let c = s.game.chars(o.id);
    assert_eq!((c.power, c.toughness, &c.mana_cost), (Some(1), Some(1), &None));
    assert_eq!(c.colors.iter().collect::<Vec<_>>(), [Color::Red]);
    assert!(c.is(CardType::Creature) && c.subtypes == ["Goblin".parse().unwrap()]);
    // They came this turn. [CR 302.6]
    assert!(s.game.is_summoning_sick(o.id));
}

// X is the value chosen for the spell, once and for all. [CR 107.3a, 111.3, 608.2h]
#[test]
fn tokens_of_variable_size() {
    let mut s = Scenario::new()
        .hand(A, "Gelatinous Genesis")
        .battlefield(A, "5 Forest")
        .start(A, PrecombatMain);
    s.begin_cast(A, "Gelatinous Genesis").x(2).pay().resolve();
    assert_eq!(tokens(&s, A), ["Ooze Token"; 2]);
    let c = s.game.chars(s.permanent("Ooze Token"));
    assert_eq!((c.power, c.toughness), (Some(2), Some(2)));
}

// "Whoever creates a token is its owner", here the opponent: the other
// player. [CR 102.2, 111.2, 111.10d]
#[test]
fn an_opponent_creates_tokens() {
    let mut s = Scenario::new().battlefield(A, "Hansk, Slayer Zealot").start(A, Upkeep);
    assert_eq!(s.candidates(), ["B"]);
    s.target(&["B"]).resolve();
    assert_eq!(tokens(&s, B), ["Walker"; 3]);
    let o = s.game.object(s.permanent("Walker")).unwrap();
    let c = s.game.chars(o.id);
    assert_eq!((o.owner, c.power, c.toughness), (B, Some(2), Some(2)));
    assert_eq!(c.subtypes, ["Zombie".parse().unwrap()]);
}

// A token that enters makes "whenever a creature enters" trigger, each for itself.
// [CR 603.6a, 111.6]
#[test]
fn tokens_entering() {
    let mut s = Scenario::new()
        .hand(A, "Dragon Fodder")
        .battlefield(A, "2 Mountain; Soul Warden")
        .start(A, PrecombatMain);
    s.cast_and_resolve(A, "Dragon Fodder");
    assert_eq!(s.decision().reason, Reason::TriggerOrder);
    s.trigger("Soul Warden").resolve().resolve();
    assert_eq!(s.life(A), 22);
}

// A token goes to the graveyard, where abilities see it arrive, and then ceases to
// exist. [CR 111.7, 704.5d, 603.6c]
#[test]
fn a_token_dies() {
    let mut s = Scenario::new()
        .hand(A, "Shock; Unsummon")
        .battlefield(A, "Mountain; Island; Doomed Traveler; Blood Artist")
        .start(A, PrecombatMain);
    s.cast_at(A, "Shock", "Doomed Traveler").resolve();
    s.trigger("Blood Artist").target(&["B"]).resolve().resolve();
    assert_eq!(tokens(&s, A), ["Spirit Token"]);
    s.cast_at(A, "Unsummon", "Spirit Token").resolve();
    assert!(tokens(&s, A).is_empty());
    assert_eq!(s.names(A, Zone::Hand), Vec::<String>::new());

    let mut s = Scenario::new()
        .hand(A, "Dragon Fodder; Shock")
        .battlefield(A, "3 Mountain; Blood Artist")
        .start(A, PrecombatMain);
    s.cast_and_resolve(A, "Dragon Fodder").cast_at(A, "Shock", "Goblin Token").resolve();
    assert_eq!(s.names(A, Zone::Graveyard), ["Dragon Fodder", "Shock"]);
    s.expects(A, Reason::Targets).target(&["B"]).resolve();
    assert_eq!(s.life(B), 19);
}

// A token that has left the battlefield can't come back. [CR 111.8]
#[test]
fn a_token_does_not_come_back() {
    let mut s = Scenario::new()
        .hand(A, "Dragon Fodder; Cloudshift")
        .battlefield(A, "2 Mountain; Plains")
        .start(A, PrecombatMain);
    s.cast_and_resolve(A, "Dragon Fodder").cast_at(A, "Cloudshift", "Goblin Token").resolve();
    assert_eq!(tokens(&s, A), ["Goblin Token"]);
    assert!(s.game.exile().is_empty());
}

// Not even to be asked how it would enter. [CR 111.8, 614.12]
#[test]
fn a_token_that_would_enter_specially_does_not_come_back() {
    let mut s = Scenario::new()
        .define(
            r#"[(name: "Slow", types: [Enchantment], abilities: [
            Replace(would: Enter(what: [Type(Creature)]), does: [Tapped])])]"#,
        )
        .hand(A, "Dragon Fodder; Cloudshift")
        .battlefield(A, "2 Mountain; Plains; Slow")
        .start(A, PrecombatMain);
    s.cast_and_resolve(A, "Dragon Fodder").cast_at(A, "Cloudshift", "Goblin Token").resolve();
    assert_eq!(tokens(&s, A), ["Goblin Token"]);
    assert!(s.game.exile().is_empty());
}

// [CR 111.10a, 111.10b, 111.10c, 605.1a]
#[test]
fn treasure_food_and_gold() {
    let mut s = Scenario::new()
        .hand(A, "2 Shock; Gild")
        .battlefield(A, "2 Mountain; 6 Swamp; Dire Fleet Hoarder; Mintstrosity")
        .battlefield(B, "Hill Giant")
        .start(A, PrecombatMain);
    s.cast_at(A, "Shock", "Dire Fleet Hoarder").resolve().resolve();
    s.cast_at(A, "Shock", "Mintstrosity").resolve().resolve();
    s.cast_at(A, "Gild", "Hill Giant").resolve();
    assert_eq!(tokens(&s, A), ["Treasure Token", "Food Token", "Gold Token"]);
    s.activate("Treasure Token").choose(Choice::Mana(ManaType::Blue));
    s.activate("Gold Token").choose(Choice::Mana(ManaType::White));
    assert!(s.mana(A).contains(&ManaType::Blue) && s.mana(A).contains(&ManaType::White));
    s.activate("Food Token").pay().resolve();
    assert_eq!((s.life(A), tokens(&s, A).len()), (23, 0));
}

// [CR 111.10f, 111.10g]
#[test]
fn clue_and_blood() {
    let mut s = Scenario::new()
        .hand(A, "Thraben Inspector; Blood Servitor; Craw Wurm")
        .library(A, "Forest; Island")
        .battlefield(A, "7 Plains")
        .start(A, PrecombatMain);
    s.cast_and_resolve(A, "Thraben Inspector").resolve();
    s.cast_and_resolve(A, "Blood Servitor").resolve();
    assert_eq!(tokens(&s, A), ["Clue Token", "Blood Token"]);
    s.activate("Clue Token").pay().resolve();
    s.activate("Blood Token").pay().select(&["Craw Wurm"]);
    assert_eq!(s.names(A, Zone::Graveyard), ["Craw Wurm"]);
    s.resolve();
    assert_eq!(
        (s.names(A, Zone::Hand), tokens(&s, A).len()),
        (vec!["Forest".into(), "Island".into()], 0)
    );
}

// [CR 111.10v, 602.5d]
#[test]
fn mutagen() {
    let mut s = Scenario::new()
        .hand(A, "Crustacean Commando")
        .battlefield(A, "3 Island")
        .start(A, PrecombatMain);
    s.cast_and_resolve(A, "Crustacean Commando").resolve();
    let mut later = s.clone();
    later.to(BeginCombat);
    assert!(!later.can_activate("Mutagen Token"), "only as a sorcery");
    s.activate("Mutagen Token").target(&["Crustacean Commando"]).pay().resolve();
    assert_eq!(s.game.chars(s.permanent("Crustacean Commando")).toughness, Some(4));
}

// [CR 111.10x, 110.5b]
#[test]
fn heartwood_tokens_enter_tapped() {
    let mut s = Scenario::new()
        .hand(A, "Tenured Tethermage")
        .library(A, "2 Forest")
        .library(B, "2 Forest")
        .battlefield(A, "City of Brass; Mountain; Forest")
        .start(A, PrecombatMain);
    s.activate("Mountain").activate("Forest").activate("City of Brass");
    s.choose(Choice::Mana(ManaType::Red)).resolve();
    s.begin_cast(A, "Tenured Tethermage").spend().resolve();
    s.pass().pass().yes_no(A, Reason::MayPay, true).select(&["Forest"]);
    assert_eq!(tokens(&s, A), ["Heartwood Token"; 2]);
    assert!(s.tapped("Heartwood Token") && s.tapped("Heartwood Token#2"));
    let c = s.game.chars(s.permanent("Heartwood Token"));
    assert_eq!(c.colors.iter().collect::<Vec<_>>(), [Color::Red, Color::Green]);
    s.to_turn(A, PrecombatMain);
    let mut other = s.clone();
    other.activate("Heartwood Token").choose(Choice::Mana(ManaType::Red));
    assert_eq!(other.mana(A), [ManaType::Red]);
    s.activate("Tenured Tethermage").resolve();
    assert_eq!(s.game.chars(s.permanent("Tenured Tethermage")).power, Some(3));
}

// [CR 111.1, 111.4]
#[test]
fn a_token_each_turn() {
    let mut s = Scenario::new()
        .library(A, "3 Forest")
        .library(B, "3 Forest")
        .battlefield(A, "Bitterblossom")
        .start(A, Upkeep);
    s.resolve().to_turn(A, Upkeep);
    s.resolve();
    assert_eq!((tokens(&s, A), s.life(A)), (vec!["Faerie Rogue Token".to_string(); 2], 18));
}

// [CR 111.10u, 701.23b]
#[test]
fn lander() {
    let mut s = Scenario::new()
        .hand(A, "Sami's Curiosity")
        .library(A, "Memnite; Island; Forest")
        .battlefield(A, "3 Forest")
        .start(A, PrecombatMain);
    s.cast_and_resolve(A, "Sami's Curiosity");
    assert_eq!(s.life(A), 22);
    s.activate("Lander Token").pay();
    assert_eq!(tokens(&s, A), [""; 0]);
    s.pass().pass().expects(A, Reason::Search).select(&["Island"]);
    assert!(s.tapped("Island"));
}

// Its mana can be spent on anything but a nonartifact spell. [CR 111.10h, 106.6]
#[test]
fn powerstone() {
    let mut s = Scenario::new()
        .hand(A, "Excavation Explosion; Divination; Shock; Sol Ring")
        .battlefield(A, "Mountain; 2 Island; Millstone")
        .library(A, "4 Memnite")
        .library(B, "4 Plains")
        .start(A, PrecombatMain);
    s.cast_at(A, "Excavation Explosion", "B").resolve();
    assert_eq!(s.life(B), 17);
    assert!(s.tapped("Powerstone Token"));
    s.to_turn(A, PrecombatMain);
    let mut other = s.clone();
    assert!(s.offers("Divination"));
    s.cast_at(A, "Shock", "B").resolve();
    assert!(!s.offers("Divination"), "two Islands and mana that can't be spent on it");
    assert!(s.offers("Sol Ring"));
    s.activate("Powerstone Token").activate("Island");
    s.activate("Millstone").target(&["B"]).spend().pass().pass();
    s.expects(B, Reason::GraveyardOrder);
    other.activate("Powerstone Token");
    other.begin_cast(A, "Sol Ring").spend().resolve();
    assert_eq!(other.mana(A), []);
}

// The X of the spell, for the ability that triggers when it enters. [CR 107.3m]
#[test]
fn an_entering_permanent_with_x() {
    let mut s = Scenario::new()
        .hand(A, "Farmer Cotton")
        .battlefield(A, "2 Forest; 2 Plains")
        .start(A, PrecombatMain);
    s.begin_cast(A, "Farmer Cotton").x(2).pay().resolve().resolve();
    assert_eq!(tokens(&s, A).len(), 4);
    let mut v = tokens(&s, A);
    v.dedup();
    assert_eq!(v, ["Halfling Token", "Food Token"]);
}

// The copy resolves first and becomes a token. It is owned by the player who put it
// on the stack, and keeps the X. It isn't created.
// [CR 111.13, 112.2, 608.3f, 707.10f, 107.3m]
#[test]
fn a_copy_of_a_permanent_spell() {
    let mut s = Scenario::new()
        .hand(A, "Farmer Cotton")
        .battlefield(A, "Lithoform Engine; 5 Forest; 4 Plains")
        .start(A, PrecombatMain);
    s.begin_cast(A, "Farmer Cotton").x(2).pay();
    s.activate("Lithoform Engine").target(&["Farmer Cotton"]).pay().resolve();
    assert_eq!(s.stack(), ["Farmer Cotton", "Farmer Cotton"]);
    assert_eq!(s.game.object(s.game.stack()[1]).unwrap().owner, A);
    s.resolve();
    assert_eq!(tokens(&s, A), ["Farmer Cotton"]);
    let made = |e: &&Event| matches!(e, Event::CreateToken { .. });
    assert_eq!(s.batches().flatten().filter(made).count(), 0);
    assert_eq!(s.stack(), ["Farmer Cotton", "Farmer Cotton ability"]);
    s.resolve();
    assert_eq!(tokens(&s, A).len(), 5, "X is 2 for the copy too");
}
