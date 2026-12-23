//! What spells and abilities cost in total. CR 118.6, 118.7, 601.2f, 602.2b.

use Step::*;
use mtg_cards::scenario::*;

/// Lands `p` controls that are still untapped.
fn untapped(s: &Play, p: PlayerId) -> usize {
    let all = s.game.battlefield().iter().map(|o| s.game.object(*o).unwrap());
    all.filter(|o| {
        !o.tapped
            && o.controller == Some(p)
            && s.game.chars(o.id).is(mtg_engine::types::CardType::Land)
    })
    .count()
}

fn main_phase(hand: &str, field: &str) -> Play {
    Scenario::new().hand(A, hand).battlefield(A, field).start(A, PrecombatMain)
}

// ---- Increases ----

// "Noncreature spells cost {1} more to cast." It is for everybody's spells.
// [CR 118.7, 601.2f, 118.8d]
#[test]
fn costing_more() {
    let s = main_phase("Shock; Memnite", "Thorn of Amethyst; Mountain");
    assert!(!s.offers("Shock"));
    assert!(s.offers("Memnite"));
    let mut s = main_phase("Shock", "Thorn of Amethyst; 3 Mountain");
    s.cast_at(A, "Shock", "B");
    assert_eq!(untapped(&s, A), 1);
    assert_eq!(s.game.chars(s.game.stack()[0]).mana_value(0), 1, "only the cost to cast changes");
    let mut s = Scenario::new()
        .battlefield(A, "Thorn of Amethyst")
        .hand(B, "Shock")
        .battlefield(B, "Mountain")
        .start(A, PrecombatMain);
    s.pass().priority(B);
    assert!(!s.offers("Shock"));
}

// Colored mana, and only for one's own white spells. [CR 601.2f]
#[test]
fn costing_more_colored_mana() {
    let s = main_phase("Alabaster Leech; Shock", "Alabaster Leech; Plains; Mountain");
    assert!(!s.offers("Alabaster Leech"), "the Mountain can't pay {{W}}");
    assert!(s.offers("Shock"));
    let s = main_phase("Alabaster Leech", "Alabaster Leech; 2 Plains");
    assert!(s.offers("Alabaster Leech"));
    let s = Scenario::new()
        .hand(A, "Alabaster Leech")
        .battlefield(A, "Plains")
        .battlefield(B, "Alabaster Leech")
        .start(A, PrecombatMain);
    assert!(s.offers("Alabaster Leech"), "the opponent's is no hindrance");
}

// Increases apply to an alternative cost too, even one without mana.
// [CR 118.9d, 601.2f]
#[test]
fn an_alternative_cost_increased() {
    let mut s = main_phase("Fireblast", "Thorn of Amethyst; 2 Mountain");
    s.begin_cast(A, "Fireblast").target(&["B"]);
    s.expects(A, Reason::ManaAbilities);
    s.activate("Mountain").spend().resolve();
    assert_eq!(s.life(B), 16);
}

// The number of targets matters, and is known by then.
// [CR 601.2c, 601.2f]
#[test]
fn more_for_each_target() {
    let start = || {
        Scenario::new()
            .hand(A, "Nature's Panoply")
            .battlefield(A, "7 Forest; Memnite; Hill Giant; Craw Wurm")
            .start(A, PrecombatMain)
    };
    let mut s = start();
    s.begin_cast(A, "Nature's Panoply").target(&["Memnite", "Hill Giant", "Craw Wurm"]).pay();
    assert_eq!(untapped(&s, A), 0, "{{G}} and twice {{2}}{{G}}");
    s.resolve();
    assert_eq!(s.game.chars(s.permanent("Hill Giant")).power, Some(4));
    let mut s = start();
    s.begin_cast(A, "Nature's Panoply").target(&["Memnite"]).pay();
    assert_eq!(untapped(&s, A), 6);
    let mut s = start();
    s.begin_cast(A, "Nature's Panoply").target(&[]).pay();
    assert_eq!(untapped(&s, A), 6, "no targets don't make it cheaper");
}

// Something other than mana as the increase. [CR 118.3, 601.2f, 601.2h, 120.2b]
#[test]
fn costing_life() {
    let start = |life| {
        Scenario::new()
            .hand(B, "Murder; Murder")
            .battlefield(B, "6 Swamp; Hill Giant")
            .life(B, life)
            .battlefield(A, "Terror of the Peaks")
            .start(B, PrecombatMain)
    };
    let mut s = start(4);
    s.cast_at(B, "Murder", "Terror of the Peaks");
    assert_eq!(s.life(B), 1);
    let mut s = start(4);
    s.cast_at(B, "Murder", "Hill Giant");
    assert_eq!(s.life(B), 4, "only for spells that target it");
    // It can be begun, but not paid for. [CR 601.2, 734.1]
    let mut s = start(2);
    s.begin_cast(B, "Murder").target(&["Terror of the Peaks"]);
    for _ in 0..3 {
        let tap = s.expects(B, Reason::ManaAbilities).options()[0];
        s.choose(tap);
    }
    s.choose(Choice::Pay);
    for _ in 0..3 {
        let undo = s.expects(B, Reason::UndoMana).options()[0];
        s.choose(undo);
    }
    assert!(s.stack().is_empty());
    assert_eq!(s.life(B), 2);
}

// The creature's power counts as it last was if it is gone. [CR 603.10, 608.2h]
#[test]
fn terror_of_the_peaks() {
    let mut s = Scenario::new()
        .hand(A, "Memnite; Hill Giant; Shock")
        .battlefield(A, "Terror of the Peaks; 5 Mountain")
        .start(A, PrecombatMain);
    s.cast(A, "Hill Giant").resolve().target(&["B"]);
    s.cast_at(A, "Shock", "Hill Giant").resolve().resolve();
    assert_eq!(s.life(B), 17);
}

// Lands' mana abilities aren't affected, others are. [CR 602.2b, 602.1e, 118.7]
#[test]
fn abilities_costing_more() {
    let mut s = main_phase("", "Suppression Field; Prodigal Sorcerer; 3 Island");
    s.activate("Prodigal Sorcerer").target(&["B"]).pay();
    assert_eq!(untapped(&s, A), 1);
    let s = main_phase("", "Suppression Field; Prodigal Sorcerer; Island");
    assert!(!s.can_activate("Prodigal Sorcerer"));
    assert!(s.can_activate("Island"));
}

// ---- Reductions ----

// Only the generic part of the cost. [CR 118.2, 118.7, 118.7a, 118.5]
#[test]
fn costing_less() {
    let mut s = main_phase("Divination", "Helm of Awakening; 3 Island");
    s.cast(A, "Divination");
    assert_eq!(untapped(&s, A), 1);
    let mut s = main_phase("Divination", "3 Helm of Awakening; Island");
    s.cast(A, "Divination");
    assert_eq!(s.stack(), ["Divination"], "{{U}} is left");
    let s = main_phase("Divination; Shock", "3 Helm of Awakening; Mountain");
    assert!(!s.offers("Divination"));
    assert!(s.offers("Shock"));
    // {2} becomes {0}, which still has to be cast. [CR 118.7]
    let mut s = main_phase("Helm of Awakening", "2 Helm of Awakening");
    s.cast(A, "Helm of Awakening");
    assert_eq!(s.stack(), ["Helm of Awakening"]);
}

// The value of X isn't changed, but part of it need not be paid.
// [CR 107.3a, 118.7a]
#[test]
fn paying_less_than_x() {
    let mut s = main_phase("Blaze", "Helm of Awakening; 3 Mountain");
    s.begin_cast(A, "Blaze");
    assert_eq!(s.decision().kind, Kind::Number { min: 0, max: 3 });
    s.x(3).target(&["B"]).pay().resolve();
    assert_eq!(s.life(B), 17);
}

// A Cleric for {1}{W}{B}, with an effect that takes {W}{B} off. More of the same don't
// touch the generic mana. [CR 118.7, 601.2f]
#[test]
fn less_colored_mana_only() {
    let mut s = main_phase("Edgewalker", "Edgewalker; 2 Island");
    s.cast(A, "Edgewalker");
    assert_eq!(untapped(&s, A), 1);
    let s = main_phase("Edgewalker", "2 Edgewalker");
    assert!(!s.offers("Edgewalker"));
    let mut s = main_phase("Edgewalker", "Edgewalker; Helm of Awakening");
    s.cast(A, "Edgewalker");
    assert_eq!(s.stack(), ["Edgewalker"], "nothing is left to pay");
}

// "This effect can't reduce the mana in that cost to less than one mana." It comes
// after increases. [CR 601.2f, 602.2b]
#[test]
fn abilities_costing_less() {
    let mut s = main_phase("", "Training Grounds; Salvaged Manaworker; 2 Island");
    s.activate("Salvaged Manaworker").pay();
    assert_eq!(untapped(&s, A), 1, "{{1}} stays {{1}}");
    let mut s = main_phase("", "Training Grounds; Suppression Field; Prodigal Sorcerer; 3 Island");
    s.activate("Prodigal Sorcerer").target(&["B"]).pay();
    assert_eq!(untapped(&s, A), 2, "{{2}} more, and then no less than {{1}}");
    let mut s = main_phase("", "Training Grounds; Prodigal Sorcerer; Island");
    s.activate("Prodigal Sorcerer").target(&["B"]);
    assert_eq!(untapped(&s, A), 1, "it doesn't add mana to a cost without any");
}

// [CR 113.6d, 601.2f]
#[test]
fn less_for_each_card() {
    let start = |graveyard| {
        Scenario::new()
            .hand(A, "Cryptic Serpent")
            .graveyard(A, graveyard)
            .graveyard(B, "2 Shock")
            .battlefield(A, "4 Island")
            .start(A, PrecombatMain)
    };
    assert!(!start("2 Shock").offers("Cryptic Serpent"), "{{3}}{{U}}{{U}} with four lands");
    let mut s = start("2 Shock; Divination; Memnite");
    s.cast(A, "Cryptic Serpent");
    assert_eq!(untapped(&s, A), 0);
    let mut s = start("8 Shock");
    s.cast(A, "Cryptic Serpent");
    assert_eq!(untapped(&s, A), 2, "never less than {{U}}{{U}}");
}

// Whether it is cheaper is known only once the target is chosen, so it may be
// begun with less mana than the other targets take.
// [CR 601.2c, 601.2f, 601.5, 734.1]
#[test]
fn cheaper_for_some_targets() {
    let start = || {
        let mut s = Scenario::new()
            .hand(A, "Luminous Rebuke; Dragon's Prey")
            .battlefield(A, "Plains; Island")
            .battlefield(B, "Llanowar Elves; Hill Giant")
            .start(B, PrecombatMain);
        s.activate("Llanowar Elves");
        s.pass().priority(A);
        s
    };
    let mut s = start();
    s.begin_cast(A, "Luminous Rebuke").target(&["Llanowar Elves"]).pay().resolve();
    assert_eq!(s.names(B, Zone::Graveyard), ["Llanowar Elves"]);
    let mut s = start();
    s.begin_cast(A, "Luminous Rebuke").target(&["Hill Giant"]);
    s.activate("Plains").activate("Island").choose(Choice::Pay);
    s.expects(A, Reason::UndoMana);
    // And the other way round.
    let mut s = Scenario::new()
        .hand(A, "2 Dragon's Prey")
        .battlefield(A, "8 Swamp")
        .battlefield(B, "Terror of the Peaks; Hill Giant")
        .start(A, PrecombatMain);
    s.cast_at(A, "Dragon's Prey", "Hill Giant");
    assert_eq!(untapped(&s, A), 5);
    s.cast_at(A, "Dragon's Prey", "Terror of the Peaks");
    assert_eq!((untapped(&s, A), s.life(A)), (0, 17));
}

// "If an opponent cast two or more spells this turn." [CR 118.7, 601.2f, 601.2i]
#[test]
fn cheaper_after_two_spells() {
    let mut s = Scenario::new()
        .hand(A, "Ertai's Scorn")
        .battlefield(A, "2 Island")
        .hand(B, "3 Memnite")
        .start(B, PrecombatMain);
    s.cast(B, "Memnite").pass();
    assert!(!s.offers("Ertai's Scorn"));
    s.pass().cast(B, "Memnite").pass();
    assert!(s.offers("Ertai's Scorn"), "for {{1}}{{U}}");
    s.cast_at(A, "Ertai's Scorn", "Memnite").resolve();
    assert_eq!(s.names(B, Zone::Graveyard), ["Memnite"]);
}

// The total is "locked in" before anything is paid. [CR 601.2f, 601.2h]
#[test]
fn the_total_is_locked_in() {
    let mut s = main_phase("Fling", "Goblin Electromancer; 2 Mountain");
    s.begin_cast(A, "Fling").target(&["B"]).pay();
    assert_eq!(s.names(A, Zone::Graveyard), ["Goblin Electromancer"]);
    assert_eq!(s.stack(), ["Fling"]);
    assert_eq!(untapped(&s, A), 1, "{{R}}, although the Electromancer is gone");
}

// What sets a minimum comes after everything else.
// [CR 601.2f]
#[test]
fn at_least_three_mana() {
    let cost = |hand: &str, field: &str| {
        let mut s = main_phase(hand, &format!("{field}; 2 Mountain; 3 Island"));
        s.begin_cast(A, hand);
        if s.decision().reason == Reason::Targets {
            s.target(&["B"]);
        }
        5 - untapped(s.pay(), A)
    };
    assert_eq!(cost("Shock", "Trinisphere"), 3);
    assert_eq!(cost("Memnite", "Trinisphere"), 3);
    assert_eq!(cost("Divination", "Trinisphere"), 3);
    assert_eq!(cost("Divination", "Trinisphere; Thorn of Amethyst"), 4);
    assert_eq!(cost("Divination", "Trinisphere; Helm of Awakening"), 3);
    assert_eq!(cost("Shock", "2 Trinisphere"), 3);
    assert!(!main_phase("Memnite", "Trinisphere; 2 Island").offers("Memnite"));
}

// Without paying the mana cost is an alternative cost, so increases apply.
// [CR 118.9, 118.9d]
#[test]
fn a_free_spell_costing_more() {
    let start = |islands| {
        let field = format!("Omnispell Adept; Thorn of Amethyst; {islands} Island");
        let mut s = main_phase("Shock", &field);
        s.activate("Omnispell Adept").pay().pass().pass();
        s
    };
    let mut s = start(4);
    s.expects(A, Reason::CastFree).select(&["Shock"]).target(&["B"]).pay();
    assert_eq!((s.stack(), untapped(&s, A)), (vec!["Shock".to_string()], 0));
    let mut s = start(3);
    s.expects(A, Reason::Priority);
    assert_eq!(s.names(A, Zone::Hand), ["Shock"]);
}

// What changes costs doesn't affect what is on the stack already. [CR 601.8]
#[test]
fn too_late_to_cost_more() {
    let mut s = main_phase("Shock; Thorn of Amethyst", "3 Mountain");
    s.cast(A, "Thorn of Amethyst");
    assert!(s.offers("Shock"), "it works only on the battlefield");
    s.cast_at(A, "Shock", "B").resolve();
    assert_eq!(s.life(B), 18);
}
