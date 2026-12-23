use ManaType::*;
use Step::*;
use mtg_cards::scenario::*;

// The steps of casting, one by one.
// [CR 701.5a, 601.2, 601.2a, 601.2g, 601.2h, 601.2i, 117.3c, 405.1, 302.1, 302.2, 608.3a, 118.3a, 112.1]
#[test]
fn casting_a_creature() {
    let mut s =
        Scenario::new().hand(A, "Runeclaw Bear").battlefield(A, "2 Forest").start(A, PrecombatMain);
    s.begin_cast(A, "Runeclaw Bear");
    // On the stack already, before anything is paid.
    assert_eq!(s.names(A, Zone::Stack), ["Runeclaw Bear"]);
    assert!(s.names(A, Zone::Hand).is_empty());
    s.expects(A, Reason::ManaAbilities).activate("Forest");
    s.expects(A, Reason::ManaAbilities).activate("Forest#2");
    assert_eq!(s.mana(A), [Green, Green]);
    s.choose(Choice::Pay);
    // The generic part is asked for only where it matters; here all is green.
    while s.decision().reason == Reason::SpendMana {
        assert_eq!(s.options().len(), 1);
        s.answer(Answer::Choose(0));
    }
    assert!(s.mana(A).is_empty());
    s.expects(A, Reason::Priority).pass();
    s.expects(B, Reason::Priority);
    assert_eq!(s.names(A, Zone::Stack), ["Runeclaw Bear"], "B may still respond");
    s.pass();
    assert_eq!(s.names(A, Zone::Battlefield), ["Forest", "Forest", "Runeclaw Bear"]);
    assert!(s.game.stack().is_empty());
    s.expects(A, Reason::Priority);
}

// Even when the active player was the last to pass.
// [CR 117.3b]
#[test]
fn active_player_gets_priority_after_a_resolution() {
    let mut s = Scenario::new().hand(A, "Memnite").battlefield(B, "Island").start(A, PrecombatMain);
    s.cast(A, "Memnite").pass();
    s.expects(B, Reason::Priority).activate("Island").pass();
    s.expects(A, Reason::Priority).pass();
    assert_eq!(s.names(A, Zone::Battlefield), ["Memnite"]);
    s.expects(A, Reason::Priority);
    assert_eq!(s.game.turn().step, PrecombatMain);
}

// The stack is empty and it is a main phase, but not B's.
// [CR 302.1, 117.1a]
#[test]
fn no_creatures_on_the_opponents_turn() {
    let mut s = Scenario::new().hand(B, "Memnite").start(A, PrecombatMain);
    s.pass();
    s.expects(B, Reason::Priority);
    assert_eq!(s.options(), [Choice::Pass]);
}

// [CR 302.1, 117.1a, 505.6a, 305.1]
#[test]
fn creatures_and_lands_need_an_empty_stack_in_your_main_phase() {
    let mut s = Scenario::new()
        .hand(A, "2 Memnite; Forest")
        .hand(B, "Memnite; Forest")
        .library(A, "Island")
        .start(A, Upkeep);
    assert_eq!(s.options(), [Choice::Pass], "upkeep");
    s.to(PrecombatMain).cast(A, "Memnite");
    assert_eq!(s.options(), [Choice::Pass], "a spell is on the stack");
    s.pass();
    s.expects(B, Reason::Priority);
    assert_eq!(s.options(), [Choice::Pass], "B, on A's turn");
    s.pass();
    assert!(s.offers("Memnite") && s.offers("Forest"));
    s.to(BeginCombat);
    assert_eq!(s.options(), [Choice::Pass], "combat");
    s.to(PostcombatMain);
    assert!(s.offers("Memnite") && s.offers("Forest"));
    s.to(End);
    assert_eq!(s.options(), [Choice::Pass], "end step");
}

// The other kinds of spells as well, but an instant at any time. [CR 505.6a, 117.1a]
#[test]
fn what_needs_a_main_phase() {
    let slow = ["Millstone", "Propaganda", "Chandra Nalaar", "Relentless Assault"];
    let mut s = Scenario::new()
        .hand(A, "Millstone; Propaganda; Chandra Nalaar; Relentless Assault; Shock")
        .battlefield(A, "5 Mountain; Island")
        .library(A, "Island")
        .start(A, Upkeep);
    for (step, now) in [(Upkeep, false), (PrecombatMain, true), (BeginCombat, false)] {
        if step != Upkeep {
            s.to(step);
        }
        assert!(slow.iter().all(|c| s.offers(c) == now) && s.offers("Shock"), "{step:?}");
    }
}

// [CR 202.1a, 107.4a, 107.4b, 118.3]
#[test]
fn cards_that_cannot_be_paid_for_are_not_offered() {
    let offered = |lands: &str, card: &str| {
        let s = Scenario::new().hand(A, card).battlefield(A, lands).start(A, PrecombatMain);
        s.offers(card)
    };
    assert!(offered("Forest; Island", "Runeclaw Bear"), "{{1}}{{G}}: any mana for {{1}}");
    assert!(!offered("2 Island", "Runeclaw Bear"), "no green");
    assert!(!offered("Forest", "Runeclaw Bear"), "too little");
    assert!(!offered("Forest; Forest (tapped)", "Runeclaw Bear"));
    assert!(!offered("Forest; Island", "Elvish Warrior"), "{{G}}{{G}}");
    assert!(offered("Plains; Island; Swamp; Mountain; Forest", "Fusion Elemental"));
    assert!(!offered("2 Plains; Swamp; Mountain; Forest", "Fusion Elemental"));
    assert!(offered("", "Memnite"), "{{0}} can always be paid");
}

// Which mana pays the generic part is the player's choice.
// [CR 601.2h, 107.4b, 118.3a]
#[test]
fn choosing_which_mana_to_spend() {
    let mut s = Scenario::new()
        .hand(A, "Runeclaw Bear")
        .battlefield(A, "2 Forest; Island; Mountain")
        .start(A, PrecombatMain);
    for land in ["Forest", "Forest#2", "Island", "Mountain"] {
        s.activate(land);
    }
    s.begin_cast(A, "Runeclaw Bear").choose(Choice::Pay);
    let spend = |s: &mut Play, kind| {
        let i = s
            .options()
            .iter()
            .position(|c| matches!(c, Choice::Spend { kind: k, .. } if *k == kind));
        s.answer(Answer::Choose(i.expect("offered")));
    };
    // {G} first: only green will do.
    assert_eq!(s.options().len(), 1);
    spend(&mut s, Green);
    assert_eq!(s.options().len(), 3, "blue, red, or the other green");
    spend(&mut s, Red);
    let mut left = s.mana(A);
    left.sort();
    assert_eq!(left, [Blue, Green]);
}

// A player announces a spell but does not produce enough mana. Everything goes
// back, including the lands tapped for it.
// [CR 734.1, 601.2, 601.2h, 118.3]
#[test]
fn an_unpaid_spell_is_taken_back() {
    let mut s = Scenario::new()
        .hand(A, "Gray Ogre; Runeclaw Bear")
        .battlefield(A, "3 Mountain")
        .start(A, PrecombatMain);
    s.activate("Mountain");
    let before = s.game.observe(A);
    let in_play = s.permanent("Mountain#2");
    s.begin_cast(A, "Gray Ogre").activate("Mountain#2");
    assert_eq!(s.mana(A), [Red, Red]);
    // The player is told which option takes the spell back.
    let Kind::Choose { options, reverses } = &s.decision().kind else { panic!() };
    assert_eq!(options[reverses.unwrap()], Choice::Pay);
    s.choose(Choice::Pay).choose(Choice::Undo(in_play));
    s.expects(A, Reason::Priority);
    assert_eq!(s.game.observe(A), before);
    assert_eq!(s.mana(A), [Red], "from the ability activated beforehand");
    assert_eq!(s.permanent("Mountain#2"), in_play);
    // And it can be cast properly afterwards.
    s.cast_and_resolve(A, "Gray Ogre");
    assert_eq!(s.names(A, Zone::Hand), ["Runeclaw Bear"]);
}

// [CR 305.6, 107.5, 605.1a, 605.3b, 106.3, 107.4a]
#[test]
fn basic_lands_tap_for_mana() {
    let lands = [
        ("Plains", White),
        ("Island", Blue),
        ("Swamp", Black),
        ("Mountain", Red),
        ("Forest", Green),
    ];
    for (land, mana) in lands {
        let mut s = Scenario::new().battlefield(A, land).start(A, Upkeep);
        let source = s.permanent(land);
        s.activate(land);
        assert_eq!(s.mana(A), [mana]);
        assert_eq!(s.game.player(A).mana[0].source, source);
        assert!(s.tapped(land));
        // It happened at once, and a tapped land can't be tapped again.
        assert!(s.game.stack().is_empty());
        s.expects(A, Reason::Priority);
        assert_eq!(s.options(), [Choice::Pass]);
    }
}

// Dryad Arbor is a land creature.
// [CR 305.9, 302.6, 105.2, 202.2e, 305.8, 107.13]
#[test]
fn dryad_arbor() {
    let mut s = Scenario::new()
        .hand(A, "Dryad Arbor; Forest")
        .library(A, "9 Forest")
        .library(B, "9 Forest")
        .start(A, PrecombatMain);
    // Played as a land, not cast.
    let arbor = s.find(Zone::Hand, A, "Dryad Arbor");
    assert!(s.options().contains(&Choice::PlayLand(arbor)));
    assert!(!s.options().contains(&Choice::Cast(arbor)));
    s.play_land(A, "Dryad Arbor");
    assert!(!s.offers("Forest"), "that was the land for the turn");
    let c = s.game.chars(s.permanent("Dryad Arbor")).clone();
    assert_eq!(c.colors.iter().collect::<Vec<_>>(), [mtg_engine::types::Color::Green]);
    // Summoning sick: no attack, no {T}.
    assert_eq!(s.options(), [Choice::Pass]);
    assert!(s.can_attack().is_empty());
    s.to_turn(B, PrecombatMain).priority(A);
    assert_eq!(s.options(), [Choice::Pass], "A's own turn has to begin first");
    s.to_turn(A, Upkeep);
    s.activate("Dryad Arbor");
    assert_eq!(s.mana(A), [Green]);
}

// A noncreature land has no such problem.
// [CR 302.6]
#[test]
fn a_new_land_can_be_tapped_at_once() {
    let mut s = Scenario::new().hand(A, "Forest").start(A, PrecombatMain);
    s.play_land(A, "Forest").activate("Forest");
    assert_eq!(s.mana(A), [Green]);
}

// [CR 400.7, 109.4, 110.2, 110.2a, 109.5]
#[test]
fn a_new_object_in_every_zone() {
    let mut s = Scenario::new().hand(A, "Memnite").start(A, PrecombatMain);
    let card = s.find(Zone::Hand, A, "Memnite");
    assert_eq!(s.game.object(card).unwrap().controller, None);
    s.cast(A, "Memnite");
    let spell = s.game.stack()[0];
    assert_eq!(s.game.object(spell).unwrap().controller, Some(A));
    s.resolve();
    let creature = s.permanent("Memnite");
    assert!(card != spell && spell != creature && card != creature);
    assert_eq!(s.game.object(spell).unwrap().departed.as_ref().unwrap().became, Some(creature));
    assert_eq!(s.game.object(creature).unwrap().controller, Some(A));
}

// [CR 105.2, 105.2a, 105.2b, 105.2c, 202.2, 202.2a, 202.2b, 202.2c, 202.2e]
#[test]
fn colors_come_from_the_mana_cost() {
    use mtg_engine::{types::Color, view::Chars};
    let colors = |name| {
        let c = Chars::printed(mtg_cards::CardDb::fixtures().get(name).unwrap()).colors;
        c.iter().collect::<Vec<_>>()
    };
    assert_eq!(colors("Savannah Lions"), [Color::White]);
    assert_eq!(colors("Coral Eel"), [Color::Blue]);
    assert_eq!(colors("Walking Corpse"), [Color::Black]);
    assert_eq!(colors("Hill Giant"), [Color::Red]);
    assert_eq!(colors("Craw Wurm"), [Color::Green]);
    assert_eq!(colors("Watchwolf"), [Color::White, Color::Green]);
    assert_eq!(colors("Fusion Elemental").len(), 5);
    assert_eq!(colors("Memnite"), []);
    assert_eq!(colors("Forest"), []);
    assert_eq!(colors("Dryad Arbor"), [Color::Green]);
}
