//! Costs of spells and abilities. CR 107.4, 118, 601.2b, 601.2f-h.

use Step::*;
use mtg_cards::scenario::*;
use mtg_engine::types::ManaType::{Black, Green, Red, White};

fn tapped(s: &Play, p: PlayerId) -> usize {
    let all = s.game.battlefield().iter().map(|o| s.game.object(*o).unwrap());
    all.filter(|o| o.tapped && o.controller == Some(p)).count()
}

// ---- Additional costs ----

// The creature is sacrificed as part of casting; its power is last-known.
// [CR 118.8, 601.2f, 601.2h, 608.2h, 701.21a, 118.8d, 604.5]
#[test]
fn sacrificing_a_creature_to_cast() {
    let mut s = Scenario::new()
        .hand(A, "Fling")
        .battlefield(A, "2 Mountain; Hill Giant; Memnite")
        .battlefield(B, "Craw Wurm")
        .start(A, PrecombatMain);
    s.begin_cast(A, "Fling").target(&["B"]).pay();
    s.expects(A, Reason::PayCost);
    assert_eq!(s.candidates(), ["Hill Giant", "Memnite"], "only what they control");
    s.select(&["Hill Giant"]);
    assert_eq!(s.names(A, Zone::Graveyard), ["Hill Giant"], "before anyone can respond");
    assert_eq!(s.stack(), ["Fling"]);
    assert_eq!(s.game.chars(s.game.stack()[0]).mana_value(0), 2);
    s.resolve();
    assert_eq!(s.life(B), 17);
}

// A mandatory additional cost that can't be paid.
// [CR 118.3, 118.8, 601.2h]
#[test]
fn nothing_to_sacrifice() {
    let mut s = Scenario::new()
        .hand(A, "Altar's Reap; Cathartic Reunion; Forest")
        .battlefield(A, "2 Swamp; 2 Mountain")
        .battlefield(B, "Memnite")
        .start(A, PrecombatMain);
    s.priority(A);
    assert!(!s.offers("Altar's Reap"), "the opponent's creature is no help");
    assert!(s.offers("Cathartic Reunion"), "two other cards can be discarded");
    let s = Scenario::new()
        .hand(A, "Cathartic Reunion; Forest")
        .battlefield(A, "2 Mountain")
        .start(A, PrecombatMain);
    assert!(!s.offers("Cathartic Reunion"), "the card being cast can't be discarded for itself");
}

// [CR 118.8, 701.9a, 601.2a]
#[test]
fn discarding_to_cast() {
    let mut s = Scenario::new()
        .hand(A, "Cathartic Reunion; Forest; Shock; Memnite")
        .library(A, "Island; Island; Island; Swamp")
        .battlefield(A, "2 Mountain")
        .start(A, PrecombatMain);
    s.cast(A, "Cathartic Reunion").expects(A, Reason::PayCost);
    assert_eq!(s.candidates(), ["Forest", "Shock", "Memnite"]);
    // Both go to the graveyard at once, in an order its owner chooses. [CR 404.3]
    s.select(&["Shock", "Forest"]).select(&["Forest", "Shock"]);
    assert_eq!(s.names(A, Zone::Hand), ["Memnite"]);
    s.resolve();
    assert_eq!(s.names(A, Zone::Hand), ["Memnite", "Island", "Island", "Island"]);
}

// ---- Alternative costs ----

// [CR 118.9, 118.9a, 118.9b, 118.9c, 601.2b]
#[test]
fn an_alternative_cost() {
    let start = |lands| {
        Scenario::new()
            .hand(A, "Fireblast")
            .battlefield(A, lands)
            .battlefield(B, "Memnite")
            .start(A, PrecombatMain)
    };
    // Either is affordable: the player chooses.
    let mut s = start("6 Mountain");
    s.begin_cast(A, "Fireblast").expects(A, Reason::WhichCost);
    assert_eq!(s.options(), [Choice::NormalCost, Choice::AlternativeCost(0)]);
    s.choose(Choice::NormalCost).target(&["B"]).pay();
    assert_eq!((tapped(&s, A), s.names(A, Zone::Battlefield).len()), (6, 6));

    let mut s = start("6 Mountain");
    s.begin_cast(A, "Fireblast").choose(Choice::AlternativeCost(0)).target(&["B"]);
    s.expects(A, Reason::PayCost)
        .select(&["Mountain", "Mountain#2"])
        .select(&["Mountain", "Mountain#2"]);
    assert_eq!((tapped(&s, A), s.names(A, Zone::Battlefield).len()), (0, 4));
    // Its mana cost is still {4}{R}{R}.
    assert_eq!(s.game.chars(s.game.stack()[0]).mana_value(0), 6);
    s.resolve();
    assert_eq!(s.life(B), 16);

    // Only one of them can be paid, so there is no choice; tapped lands will do.
    let mut s = start("2 Mountain");
    s.begin_cast(A, "Fireblast").target(&["B"]).resolve();
    assert_eq!((s.life(B), s.names(A, Zone::Battlefield).len()), (16, 0));
    let s = start("Mountain; 4 Swamp");
    assert!(!s.offers("Fireblast"));
}

// [CR 118.9, 118.3b, 118.3, 601.2h]
#[test]
fn exiling_a_blue_card() {
    let start = |hand: &str, life| {
        let mut s = Scenario::new()
            .hand(A, "Memnite")
            .hand(B, "Force of Will")
            .hand(B, hand)
            .life(B, life)
            .start(A, PrecombatMain);
        s.cast(A, "Memnite").priority(B);
        s
    };
    let mut s = start("Unsummon; Shock; Divination", 20);
    s.begin_cast(B, "Force of Will").target(&["Memnite"]);
    assert_eq!(s.candidates(), ["Unsummon", "Divination"], "blue, and not the spell itself");
    s.select(&["Divination"]);
    assert_eq!((s.life(B), s.names(B, Zone::Exile)), (19, vec!["Divination".into()]));
    s.resolve();
    assert_eq!(s.names(A, Zone::Graveyard), ["Memnite"]);
    assert!(!start("Shock", 20).offers("Force of Will"));
    // Paying the last life is possible, though it loses the game.
    let mut s = start("Unsummon", 1);
    s.begin_cast(B, "Force of Will").target(&["Memnite"]);
    assert_eq!(s.result(), Some(&GameResult::Win(A)));
}

// ---- Optional costs ----

// [CR 118.8a, 118.8b, 601.2b, 400.7d, 603.4]
#[test]
fn an_optional_cost() {
    let start = |lands| {
        Scenario::new()
            .hand(A, "Kor Sanctifiers")
            .battlefield(A, lands)
            .battlefield(B, "Sol Ring; Phyrexian Arena; Memnite")
            .start(A, PrecombatMain)
    };
    let mut s = start("4 Plains");
    s.begin_cast(A, "Kor Sanctifiers").expects(A, Reason::OptionalCosts);
    assert_eq!(s.options(), [Choice::OptionalCost(1), Choice::Done]);
    s.choose(Choice::OptionalCost(1)).pay();
    assert_eq!(tapped(&s, A), 4);
    // When the creature enters, its ability triggers and targets.
    s.pass().pass().expects(A, Reason::Targets);
    assert_eq!(s.candidates(), ["Sol Ring", "Phyrexian Arena", "Memnite"]);
    s.target(&["Phyrexian Arena"]).resolve();
    assert_eq!(s.names(B, Zone::Battlefield), ["Sol Ring", "Memnite"]);

    // Not paid: it doesn't trigger.
    let mut s = start("4 Plains");
    s.begin_cast(A, "Kor Sanctifiers").choose(Choice::Done).pay().resolve();
    assert_eq!((tapped(&s, A), s.stack().len()), (3, 0));

    // Unaffordable, so not offered.
    let mut s = start("3 Plains");
    s.cast(A, "Kor Sanctifiers").resolve();
    assert_eq!((tapped(&s, A), s.stack().len()), (3, 0));
}

// ---- Symbols that can be paid in several ways ----

// The example of 107.4e: {B/G}{B/G} is {B}{B}, {B}{G}, or {G}{G}.
// [CR 107.4e, 107.4e#1, 118.13, 118.13a, 601.2b]
#[test]
fn hybrid_mana() {
    for (lands, first) in [
        ("3 Wastes; Swamp; Forest", [Black, Green].as_slice()),
        ("3 Wastes; 2 Swamp", &[Black]),
        ("3 Wastes; 2 Forest", &[Green]),
    ] {
        let mut s = Scenario::new()
            .hand(A, "Golgari Longlegs")
            .battlefield(A, lands)
            .start(A, PrecombatMain);
        s.begin_cast(A, "Golgari Longlegs");
        if first.len() > 1 {
            s.expects(A, Reason::HowToPay);
            assert_eq!(s.options(), [Choice::PayMana(Black), Choice::PayMana(Green)]);
            // Having announced green, black is all that is left for the other.
            s.choose(Choice::PayMana(Green));
        }
        s.pay().resolve();
        assert_eq!(s.names(A, Zone::Battlefield).last().unwrap(), "Golgari Longlegs");
    }
    let s = Scenario::new()
        .hand(A, "Golgari Longlegs")
        .battlefield(A, "4 Wastes; Swamp")
        .start(A, PrecombatMain);
    assert!(!s.offers("Golgari Longlegs"));
}

// {2/R} is {R} or two mana of any type. [CR 107.4e, 202.3f]
#[test]
fn monocolored_hybrid_mana() {
    let start = |lands| {
        Scenario::new().hand(A, "Flame Javelin").battlefield(A, lands).start(A, PrecombatMain)
    };
    let mut s = start("Mountain; 4 Forest");
    s.begin_cast(A, "Flame Javelin").expects(A, Reason::HowToPay);
    assert_eq!(s.options(), [Choice::PayMana(Red), Choice::PayGeneric(2)]);
    s.choose(Choice::PayMana(Red)).target(&["B"]).pay();
    assert_eq!(tapped(&s, A), 5);
    assert_eq!(s.game.chars(s.game.stack()[0]).mana_value(0), 6);
    assert!(start("6 Forest").offers("Flame Javelin"));
    assert!(!start("Mountain; 3 Forest").offers("Flame Javelin"));
}

// [CR 107.4f, 118.3b, 119.4, 118.13a]
#[test]
fn phyrexian_mana() {
    let start = |lands, life| {
        Scenario::new()
            .hand(A, "Gut Shot")
            .battlefield(A, lands)
            .life(A, life)
            .start(A, PrecombatMain)
    };
    let mut s = start("Mountain", 20);
    s.begin_cast(A, "Gut Shot").expects(A, Reason::HowToPay);
    assert_eq!(s.options(), [Choice::PayMana(Red), Choice::PayLife]);
    s.choose(Choice::PayLife).target(&["B"]);
    assert_eq!((s.life(A), tapped(&s, A)), (18, 0));
    s.resolve();
    assert_eq!(s.life(B), 19);
    // Without red mana, only life; with 1 life, not even that.
    let mut s = start("", 20);
    s.begin_cast(A, "Gut Shot").target(&["B"]).expects(A, Reason::Priority);
    assert_eq!(s.life(A), 18);
    assert!(!start("", 1).offers("Gut Shot"));
}

// {S} is paid with mana of any type from a snow source.
// [CR 107.4h, 106.3]
#[test]
fn snow_mana() {
    let start = |lands| {
        Scenario::new().hand(A, "Icehide Golem").battlefield(A, lands).start(A, PrecombatMain)
    };
    assert!(!start("5 Forest").offers("Icehide Golem"));
    let mut s = start("Snow-Covered Forest; Forest");
    // With both kinds of green mana floating, only the snow mana qualifies.
    s.activate("Forest").activate("Snow-Covered Forest");
    assert_eq!(s.mana(A), [Green, Green]);
    s.cast(A, "Icehide Golem");
    let left = &s.game.player(A).mana;
    assert_eq!((left.len(), left[0].snow), (1, false));
}

// ---- Zero and no cost at all ----

// A spell that costs {0} is still cast, and can be responded to.
// [CR 118.5, 118.5a, 118.3a, 107.4d]
#[test]
fn a_cost_of_zero() {
    let mut s = Scenario::new().hand(A, "Memnite").start(A, PrecombatMain);
    s.begin_cast(A, "Memnite").expects(A, Reason::Priority);
    assert_eq!(s.stack(), ["Memnite"]);
}

// One creature can't pay for two abilities. [CR 118.10]
#[test]
fn one_payment_one_ability() {
    let mut s = Scenario::new()
        .hand(A, "2 Altar's Reap")
        .battlefield(A, "4 Swamp; Memnite")
        .library(A, "9 Forest")
        .start(A, PrecombatMain);
    s.cast(A, "Altar's Reap").priority(A);
    assert!(!s.offers("Altar's Reap"));
    assert_eq!(s.names(A, Zone::Graveyard), ["Memnite"]);
}

// Mana abilities don't have to be used even if it means not paying: the player
// may back out, and everything returns to how it was.
// [CR 118.3c, 601.2, 734.1]
#[test]
fn backing_out() {
    let mut s = Scenario::new()
        .hand(A, "Fling")
        .battlefield(A, "2 Mountain; Memnite")
        .start(A, PrecombatMain);
    s.begin_cast(A, "Fling").target(&["B"]).expects(A, Reason::ManaAbilities);
    s.choose(Choice::Pay).expects(A, Reason::Priority);
    assert_eq!(s.names(A, Zone::Hand), ["Fling"]);
    assert_eq!((s.names(A, Zone::Battlefield).len(), s.stack().len()), (3, 0));
}

// ---- Costs while resolving ----

// The choice how to pay for a symbol is made just before paying, and mana
// abilities may be activated then. [CR 608.2g, 605.3a, 118.12, 117.1d, 117.2e]
#[test]
fn mana_abilities_during_resolution() {
    let mut s = Scenario::new()
        .hand(A, "Memnite")
        .hand(B, "Mana Leak")
        .battlefield(A, "2 Plains; Blood Pet")
        .battlefield(B, "2 Island")
        .start(A, PrecombatMain);
    s.cast(A, "Memnite").cast_at(B, "Mana Leak", "Memnite").pass().pass();
    s.yes_no(A, Reason::MayPay, true).expects(A, Reason::ManaAbilities);
    s.activate("Blood Pet").activate("Plains").activate("Plains#2");
    assert_eq!(s.mana(A), [Black, White, White]);
    s.pay();
    assert!(s.mana(A).is_empty());
    assert_eq!(s.stack(), ["Memnite"]);
}

// Paying 2 life for the only symbol leaves a cost of {0}, not of nothing: the game
// can be saved and loaded at this point. [CR 107.4f, 118.5]
#[test]
fn saving_after_choosing_to_pay_life() {
    let mut s =
        Scenario::new().hand(A, "Gut Shot").battlefield(A, "Mountain").start(A, PrecombatMain);
    s.begin_cast(A, "Gut Shot").choose(Choice::PayLife).expects(A, Reason::Targets);
    let saved = serde_json::to_string(&s.game).unwrap();
    let loaded: Game = serde_json::from_str(&saved).unwrap();
    assert_eq!(loaded.state_hash(), s.game.state_hash());
}

// The parts of a cost can be paid in any order. [CR 601.2h]
#[test]
fn the_order_of_payments() {
    for mana_first in [true, false] {
        let mut s = Scenario::with(|c| c.ask_payment_order = true)
            .hand(A, "Fling")
            .battlefield(A, "2 Mountain; Memnite")
            .start(A, PrecombatMain);
        s.begin_cast(A, "Fling").target(&["B"]).activate("Mountain").activate("Mountain#2");
        s.choose(Choice::Pay).expects(A, Reason::PaymentOrder);
        assert_eq!(s.options(), [Choice::PayPart(0), Choice::PayPart(1)]);
        s.choose(Choice::PayPart(if mana_first { 0 } else { 1 }));
        assert_eq!(s.names(A, Zone::Graveyard).is_empty(), mana_first);
        while s.decision().reason == Reason::SpendMana {
            s.answer(Answer::Choose(0));
        }
        s.expects(A, Reason::Priority);
        assert_eq!((s.names(A, Zone::Graveyard), s.mana(A)), (vec!["Memnite".into()], vec![]));
    }
}

// Without a creature there is nothing to choose. (This is the text of the example.)
// [CR 608.2d, 608.2d#1]
#[test]
fn an_impossible_option_during_resolution() {
    let start = |field: &str| {
        let mut s = Scenario::new()
            .define(
                r#"[(name: "Tribute", mana_cost: "{B}", types: [Sorcery], abilities: [
                    Spell(effects: [MayPay(
                        cost: [Sacrifice(what: [Type(Creature)])],
                        or_else: [LoseLife(who: You, amount: N(4))],
                    )]),
                ])]"#,
            )
            .hand(A, "Tribute")
            .battlefield(A, field)
            .battlefield(B, "Memnite")
            .start(A, PrecombatMain);
        s.cast(A, "Tribute").pass().pass();
        s
    };
    let mut s = start("Swamp");
    s.expects(A, Reason::Priority);
    assert_eq!(s.life(A), 16);
    let mut s = start("Swamp; Hill Giant");
    s.yes_no(A, Reason::MayPay, true).pay().expects(A, Reason::Priority);
    assert_eq!((s.life(A), s.names(A, Zone::Graveyard).contains(&"Hill Giant".into())), (20, true));
}
