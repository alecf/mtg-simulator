//! What X is, and abilities that work outside the battlefield.

use ManaType::*;
use Step::*;
use mtg_cards::scenario::*;

// "X is the number of cards in an opponent's hand": nobody is asked.
// [CR 107.3c, 602.2b]
#[test]
fn x_defined_by_the_ability() {
    let start = |hand: &str| {
        Scenario::new()
            .battlefield(A, "Bargaining Table; 2 Forest")
            .hand(B, hand)
            .library(A, "2 Memnite")
            .start(A, PrecombatMain)
    };
    let mut s = start("2 Swamp");
    s.activate("Bargaining Table").pay();
    assert!(s.tapped("Forest") && s.tapped("Forest#2"));
    s.resolve();
    assert_eq!(s.names(A, Zone::Hand), ["Memnite"]);
    assert!(!start("3 Swamp").can_activate("Bargaining Table"), "it would cost {{3}}");
    // It costs nothing if the hand is empty.
    let mut s = start("");
    s.activate("Bargaining Table").pay().resolve();
    assert!(!s.tapped("Forest"));
}

// X depends on the target, which is chosen before the cost is determined.
// [CR 107.3c, 601.2c, 601.2f, 115.7a]
#[test]
fn x_defined_by_the_target() {
    let mut s = Scenario::new()
        .hand(B, "Lava Spike; Divination")
        .battlefield(A, "Reflecting Mirror; 4 Forest")
        .battlefield(B, "4 Mountain; 3 Island")
        .start(B, PrecombatMain);
    s.cast_at(B, "Lava Spike", "A").pass();
    s.activate("Reflecting Mirror").target(&["Lava Spike"]).pay();
    let untapped = |s: &Play| {
        let forests = ["Forest", "Forest#2", "Forest#3", "Forest#4"];
        forests.iter().filter(|f| !s.tapped(f)).count()
    };
    assert_eq!(untapped(&s), 2, "twice its mana value of 1");
    s.pass().pass().target(&["B"]);
    s.resolve();
    assert_eq!((s.life(A), s.life(B)), (20, 17));
}

// X only in the text: it is chosen while resolving, here up to the amount.
// [CR 107.3f, 118.12]
#[test]
fn x_chosen_on_resolution() {
    let start = || {
        let mut s = Scenario::new()
            .hand(A, "Angel's Mercy")
            .library(A, "9 Memnite")
            .battlefield(A, "Well of Lost Dreams; 13 Plains")
            .start(A, PrecombatMain);
        s.cast_and_resolve(A, "Angel's Mercy").pass().pass();
        s
    };
    let mut s = start();
    s.yes_no(A, Reason::MayPay, true).expects(A, Reason::X);
    assert!(
        matches!(s.decision().kind, Kind::Number { min: 0, max: 7 }),
        "7 life were gained, though 9 mana could be paid"
    );
    s.x(3).pay();
    assert_eq!(s.names(A, Zone::Hand).len(), 3);
    let mut s = start();
    s.yes_no(A, Reason::MayPay, false).priority(A);
    assert!(s.names(A, Zone::Hand).is_empty());
}

// The target is chosen when the ability goes on the stack, X when it resolves.
// [CR 107.3f, 603.3d]
#[test]
fn a_target_before_x() {
    let mut s = Scenario::new()
        .battlefield(A, "Flameblast Dragon; 4 Mountain")
        .battlefield(B, "Hill Giant")
        .start(A, DeclareAttackers);
    s.attack(&["Flameblast Dragon"]).expects(A, Reason::Targets).target(&["Hill Giant"]);
    s.pass().pass().yes_no(A, Reason::MayPay, true).expects(A, Reason::X);
    assert!(matches!(s.decision().kind, Kind::Number { min: 0, max: 3 }), "and {{R}}");
    s.x(3).pay();
    assert_eq!(s.names(B, Zone::Graveyard), ["Hill Giant"]);
}

// "Its mana cost" with {X} as 0. Only generic mana is reduced.
// [CR 107.3h, 118.12, 118.6]
#[test]
fn paying_another_objects_mana_cost() {
    let start = |card: &str| {
        let mut s = Scenario::new()
            .hand(A, "Flash")
            .hand(A, card)
            .battlefield(A, "2 Island; Forest; Plains")
            .start(A, PrecombatMain);
        s.begin_cast(A, "Flash");
        s.activate("Island").activate("Island#2").spend();
        s.pass().pass().select(&[card]);
        s
    };
    // {X}{G}{W}
    let mut s = start("Farmer Cotton");
    s.yes_no(A, Reason::MayPay, true).pay().resolve();
    assert_eq!(s.names(A, Zone::Battlefield).len(), 5, "no tokens, for X is 0");
    assert!(s.tapped("Forest") && s.tapped("Plains"));
    // {3}{G} costs {1}{G}.
    let mut s = start("Rumbling Baloth");
    s.expects(A, Reason::Priority);
    assert_eq!(s.names(A, Zone::Graveyard).len(), 2, "{{2}}{{G}}{{G}} is too much");
    let mut s = start("Centaur Courser");
    s.yes_no(A, Reason::MayPay, true).pay();
    assert_eq!(s.names(A, Zone::Graveyard), ["Flash"]);
    // Without a mana cost it can't be paid.
    let mut s = start("Dryad Arbor");
    s.expects(A, Reason::Priority);
    assert_eq!(s.names(A, Zone::Graveyard).len(), 2);
}

// Each activation has its own X. The cards go back in the order chosen, which the
// other player doesn't see.
// [CR 107.3k, 107.3a, 401.4]
#[test]
fn two_activations_with_different_x() {
    let mut s = Scenario::new()
        .battlefield(A, "Soothsaying; 5 Island")
        .library(A, "Memnite; Shock; Forest; Swamp")
        .start(A, PrecombatMain);
    s.activate_nth("Soothsaying", 1).x(3).pay();
    s.activate("Soothsaying").x(2).pay();
    s.pass().pass().expects(A, Reason::ChooseObjects);
    assert_eq!(s.candidates().len(), 2, "the second one");
    s.select(&["Shock", "Memnite"]);
    s.pass().pass();
    assert_eq!(s.candidates().len(), 3, "the first one");
    s.select(&["Forest", "Shock", "Memnite"]);
    assert_eq!(s.names(A, Zone::Library), ["Swamp", "Memnite", "Shock", "Forest"]);
    let top = s.game.player(A).library[3];
    let known = s.game.object(top).unwrap().known_by;
    assert!(known.contains(A) && !known.contains(B));
}

// The delayed ability has the X of the spell that made it. It triggers once.
// [CR 107.3n, 603.7b, 603.7c, 707.10]
#[test]
fn x_of_a_delayed_trigger() {
    let mut s = Scenario::new()
        .hand(A, "Storm King's Thunder; 2 Shock")
        .battlefield(A, "7 Mountain")
        .start(A, PrecombatMain);
    s.begin_cast(A, "Storm King's Thunder").x(2).pay().resolve();
    s.cast_at(A, "Shock", "B").pass().pass();
    for _ in 0..2 {
        s.expects(A, Reason::NewTargets).target(&["B"]);
    }
    assert_eq!(s.stack().len(), 3);
    s.resolve().resolve().resolve();
    assert_eq!(s.life(B), 14);
    s.cast_at(A, "Shock", "B");
    assert_eq!(s.stack(), ["Shock"], "only the next one");
}

// "When you next cast ... this turn" doesn't last longer. [CR 603.7b]
#[test]
fn a_delayed_trigger_that_never_triggers() {
    let mut s = Scenario::new()
        .hand(A, "Storm King's Thunder; Shock")
        .battlefield(A, "4 Mountain")
        .library(A, "3 Forest")
        .library(B, "3 Forest")
        .start(A, PrecombatMain);
    s.begin_cast(A, "Storm King's Thunder").x(1).pay().resolve();
    s.to_turn(B, Upkeep).to_turn(A, PrecombatMain).cast_at(A, "Shock", "B");
    assert_eq!(s.stack(), ["Shock"]);
}

// Its mana value can't be determined without a card, so it is 0. [CR 107.2]
#[test]
fn a_number_that_cannot_be_determined() {
    let start = |library: &str| {
        let mut s =
            Scenario::new().battlefield(A, "Dark Confidant").library(A, library).start(A, Upkeep);
        s.resolve();
        s
    };
    let s = start("Hill Giant; Forest");
    assert_eq!((s.life(A), s.names(A, Zone::Hand)), (16, vec!["Hill Giant".to_string()]));
    assert_eq!(start("Forest; Forest").life(A), 20);
    let s = start("");
    assert_eq!((s.life(A), s.result()), (20, None));
}

// ---- Zones and controllers ----

// It triggers in its owner's graveyard, whoever controlled it before, and only there.
// [CR 113.6b, 108.3, 108.4a, 113.8, 603.2f, 603.3a]
#[test]
fn a_trigger_in_the_graveyard() {
    let mut s = Scenario::new()
        .hand(A, "Bribery; Shock")
        .battlefield(A, "5 Island; Mountain")
        .library(A, "4 Forest")
        .library(B, "Squee, Goblin Nabob; 4 Forest")
        .start(A, PrecombatMain);
    s.cast_at(A, "Bribery", "B").pass().pass().select(&["Squee, Goblin Nabob"]);
    let squee = s.permanent("Squee, Goblin Nabob");
    assert_eq!(s.game.object(squee).unwrap().controller, Some(A));
    s.cast_at(A, "Shock", "Squee, Goblin Nabob").resolve();
    assert_eq!(s.names(B, Zone::Graveyard), ["Squee, Goblin Nabob"]);
    let card = s.find(Zone::Graveyard, B, "Squee, Goblin Nabob");
    assert_eq!(s.game.object(card).unwrap().controller, None);
    s.to_turn(B, Upkeep);
    let ability = s.game.object(s.game.stack()[0]).unwrap();
    assert_eq!(ability.controller, Some(B), "its owner");
    s.pass().pass().yes_no(B, Reason::May, true);
    assert_eq!(s.names(B, Zone::Hand), ["Squee, Goblin Nabob"]);
    // Not in the hand, where not everybody can see it. [CR 603.2f]
    s.to_turn(A, Upkeep).priority(A);
    s.to_turn(B, Upkeep).priority(B);
    assert!(s.stack().is_empty());
}

// The ability of something that has left is controlled by whoever controlled it then.
// [CR 109.4b, 113.8, 108.4]
#[test]
fn who_controls_a_waiting_trigger() {
    let mut s = Scenario::new()
        .hand(A, "Bribery; Shock")
        .battlefield(A, "5 Island; Mountain")
        .library(B, "Doomed Traveler")
        .start(A, PrecombatMain);
    s.cast_at(A, "Bribery", "B").pass().pass().select(&["Doomed Traveler"]);
    s.cast_at(A, "Shock", "Doomed Traveler").resolve().resolve();
    assert_eq!(s.names(B, Zone::Graveyard), ["Doomed Traveler"]);
    assert!(s.names(A, Zone::Battlefield).contains(&"Spirit Token".to_string()));
}

// It can't trigger from the battlefield, so it works in the graveyard. [CR 113.6k]
#[test]
fn a_trigger_on_being_milled() {
    let mut s = Scenario::new()
        .hand(A, "Mind Rot")
        .battlefield(A, "Millstone; 5 Swamp")
        .library(B, "Narcomoeba; Forest")
        .hand(B, "Narcomoeba")
        .start(A, PrecombatMain);
    s.activate("Millstone").target(&["B"]).pay().pass().pass();
    s.expects(B, Reason::GraveyardOrder).select(&["Narcomoeba", "Forest"]);
    assert_eq!(s.stack(), ["Narcomoeba ability"]);
    s.pass().pass().yes_no(B, Reason::May, true);
    assert_eq!(s.names(B, Zone::Battlefield), ["Narcomoeba"]);
    // Discarded, it doesn't trigger.
    s.cast_at(A, "Mind Rot", "B").resolve();
    assert!(s.names(B, Zone::Graveyard).contains(&"Narcomoeba".to_string()));
    assert!(s.stack().is_empty());
}

// Its cost can be paid only from the hand, so it works there. [CR 113.6j, 605.1a]
#[test]
fn an_ability_in_the_hand() {
    let mut s = Scenario::new()
        .hand(A, "Elvish Spirit Guide")
        .hand(B, "Elvish Spirit Guide")
        .battlefield(A, "Elvish Spirit Guide")
        .start(A, PrecombatMain);
    let guide = s.find(Zone::Hand, A, "Elvish Spirit Guide");
    let offered: Vec<_> = s.options().into_iter().filter(|c| *c != Choice::Pass).collect();
    assert_eq!(offered, [Choice::Activate { obj: guide, ability: 0 }]);
    s.choose(offered[0]);
    assert_eq!(s.mana(A), [Green]);
    assert_eq!(s.names(A, Zone::Exile), ["Elvish Spirit Guide"]);
}

// It has the name it is given, and is legendary. [CR 111.9, 111.4, 704.5j]
#[test]
fn a_legendary_token() {
    let mut s = Scenario::new()
        .hand(A, "2 Tuktuk the Explorer; 2 Shock")
        .battlefield(A, "8 Mountain")
        .start(A, PrecombatMain);
    for _ in 0..2 {
        s.cast_and_resolve(A, "Tuktuk the Explorer");
        s.cast_at(A, "Shock", "Tuktuk the Explorer").resolve().pass().pass();
    }
    s.expects(A, Reason::LegendRule);
    assert_eq!(s.candidates(), ["Tuktuk the Returned", "Tuktuk the Returned"]);
}

const NEED_AN_X: &str = r#"[
  (name: "Exact Blast", mana_cost: "{X}{U}", types: [Instant], abilities: [
    Spell(targets: [(what: [In(Stack), Spell, ManaValue(Eq, X)])],
      effects: [Counter(Target(0))])]),
  (name: "Exact Choice", mana_cost: "{X}{U}", types: [Instant], abilities: [
    Spell(modes: (options: [
      (targets: [(what: [Type(Creature), ManaValue(Eq, X)])], effects: [Destroy(Target(0))]),
      (targets: [(what: [Type(Artifact), ManaValue(Eq, X)])], effects: [Destroy(Target(0))])]))]),
  (name: "Exact Machine", types: [Artifact], abilities: [
    Activated(cost: [Mana("{X}"), Tap], body: (
      targets: [(what: [Type(Creature), ManaValue(Eq, X)])], effects: [Destroy(Target(0))]))]),
  (name: "Last Resort", mana_cost: "{B}", types: [Instant], abilities: [
    AdditionalCost([Discard(what: [], count: HandSize(You))]),
    Spell(effects: [GainLife(who: You, amount: N(5))])]),
]"#;

// Whether there is a target depends on the X that will be chosen, and only as much as can be paid
// for counts. [CR 107.3a, 601.2b, 601.2c]
#[test]
fn a_target_for_some_x() {
    let start = |lands: &str| {
        let mut s = Scenario::new()
            .define(NEED_AN_X)
            .hand(A, "Craw Wurm")
            .battlefield(A, "6 Forest")
            .hand(B, "Exact Blast")
            .battlefield(B, lands)
            .start(A, PrecombatMain);
        s.cast(A, "Craw Wurm").pass();
        s
    };
    assert!(!start("6 Island").offers("Exact Blast"), "its mana value is 6");
    let mut s = start("7 Island");
    assert!(s.offers("Exact Blast"));
    s.begin_cast(B, "Exact Blast").x(6).target(&["Craw Wurm"]).pay().resolve();
    assert_eq!(s.names(A, Zone::Graveyard), ["Craw Wurm"]);
}

// The same for the modes of a spell and for an activated ability. [CR 601.2b, 602.2b, 700.2a]
#[test]
fn a_mode_and_an_ability_for_some_x() {
    let start = |lands: &str| {
        Scenario::new()
            .define(NEED_AN_X)
            .hand(A, "Exact Choice")
            .battlefield(A, "Exact Machine")
            .battlefield(A, lands)
            .battlefield(B, "Craw Wurm")
            .start(A, PrecombatMain)
    };
    let s = start("5 Island");
    assert!(!s.can_activate("Exact Machine"));
    let mut s = start("7 Island");
    s.activate("Exact Machine").x(6).target(&["Craw Wurm"]).pay().resolve();
    assert_eq!(s.names(B, Zone::Graveyard), ["Craw Wurm"]);
    let mut s = start("7 Island");
    s.begin_cast(A, "Exact Choice").mode(0).x(6).target(&["Craw Wurm"]).pay().resolve();
    assert_eq!(s.names(B, Zone::Graveyard), ["Craw Wurm"]);
}

// A card that is being cast isn't in the hand that has to be discarded. [CR 601.2a, 601.2h]
#[test]
fn discarding_the_rest_of_the_hand() {
    for others in ["", "2 Memnite"] {
        let mut s = Scenario::new()
            .define(NEED_AN_X)
            .hand(A, "Last Resort")
            .hand(A, others)
            .battlefield(A, "Swamp")
            .start(A, PrecombatMain);
        assert!(s.offers("Last Resort"), "{others}");
        s.cast(A, "Last Resort").resolve();
        assert_eq!((s.life(A), s.names(A, Zone::Hand).len()), (25, 0));
    }
}

// "Exile this card from your graveyard" as a cost. [CR 113.6m, 602.2]
#[test]
fn exiling_itself_from_the_graveyard() {
    let mut s = Scenario::new()
        .define(
            r#"[(name: "Last Words", types: [Creature], power: 1, toughness: 1, abilities: [
                Activated(cost: [Mana("{1}"), Exile(what: [This])], zone: Graveyard,
                  body: (effects: [GainLife(who: You, amount: N(1))]))])]"#,
        )
        .graveyard(A, "Last Words")
        .battlefield(A, "Swamp")
        .start(A, PrecombatMain);
    let card = s.find(Zone::Graveyard, A, "Last Words");
    s.choose(Choice::Activate { obj: card, ability: 0 }).pay().resolve();
    assert_eq!((s.life(A), s.names(A, Zone::Exile)), (21, vec!["Last Words".to_string()]));
}
