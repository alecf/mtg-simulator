//! Mana with conditions, mana that depends on other things, and numbers. CR 106, 107.

use ManaType::*;
use Step::*;
use mtg_cards::scenario::*;

/// How many of the mana in the pool come with something. [CR 106.6]
fn special(s: &Play, p: PlayerId) -> Vec<ManaType> {
    s.game.player(p).mana.iter().filter(|m| m.rider.is_some()).map(|m| m.kind).collect()
}

// Meteor Crater without a colored permanent makes no mana. [CR 106.5, 106.5#1]
#[test]
fn mana_of_an_undefined_type() {
    let start = |more: &str| {
        let list = format!("Meteor Crater; {more}");
        Scenario::new().battlefield(A, &list).battlefield(B, "Hill Giant").start(A, PrecombatMain)
    };
    let mut s = start("Memnite");
    s.activate("Meteor Crater");
    assert_eq!((s.mana(A), s.tapped("Meteor Crater")), (vec![], true));
    let mut s = start("Runeclaw Bear; Eager Cadet");
    s.activate("Meteor Crater");
    assert_eq!(s.options(), [Choice::Mana(White), Choice::Mana(Green)]);
    s.choose(Choice::Mana(White));
    assert_eq!(s.mana(A), [White]);
    // It counts when finding out what could be cast.
    let mut s = Scenario::new()
        .hand(A, "Shock; Battlegrowth")
        .battlefield(A, "Meteor Crater; Hill Giant")
        .start(A, PrecombatMain);
    assert_eq!([s.offers("Shock"), s.offers("Battlegrowth")], [true, false]);
    s.cast_at(A, "Shock", "B").resolve();
    assert_eq!(s.life(B), 18);
}

// [CR 106.6]
#[test]
fn mana_that_can_be_spent_only_on_some_things() {
    let start = |more: &str| {
        Scenario::new()
            .hand(A, "Battlegrowth; Runeclaw Bear")
            .battlefield(A, &format!("Gwenna, Eyes of Gaea; {more}"))
            .start(A, PrecombatMain)
    };
    let mut s = start("Swamp");
    assert_eq!([s.offers("Battlegrowth"), s.offers("Runeclaw Bear")], [false, true]);
    s.activate("Gwenna, Eyes of Gaea").choose(Choice::Mana(Green)).choose(Choice::Mana(Green));
    assert_eq!((s.mana(A), special(&s, A)), (vec![Green, Green], vec![Green, Green]));
    assert_eq!([s.offers("Battlegrowth"), s.offers("Runeclaw Bear")], [false, true]);
    s.begin_cast(A, "Runeclaw Bear").spend();
    assert_eq!((s.stack(), s.mana(A)), (vec!["Runeclaw Bear".to_string()], vec![]));

    // Abilities of creatures are fine as well, and may make ordinary mana.
    let mut s = start("Pili-Pala (tapped)");
    assert!(s.offers("Battlegrowth"));
    s.activate("Gwenna, Eyes of Gaea").choose(Choice::Mana(Red)).choose(Choice::Mana(Red));
    s.activate("Pili-Pala").spend().choose(Choice::Mana(Green));
    assert_eq!((s.mana(A), special(&s, A)), (vec![Green], vec![]));
    s.begin_cast(A, "Battlegrowth").target(&["Pili-Pala"]).spend().resolve();
    assert_eq!(s.names(A, Zone::Graveyard), ["Battlegrowth"]);
}

// Paying for a noncreature spell doesn't offer such mana, though it is there.
// [CR 106.6, 601.2g]
#[test]
fn restricted_mana_is_not_offered() {
    let mut s = Scenario::new()
        .hand(A, "Battlegrowth")
        .battlefield(A, "Gwenna, Eyes of Gaea; Forest")
        .start(A, PrecombatMain);
    s.activate("Gwenna, Eyes of Gaea").choose(Choice::Mana(Green)).choose(Choice::Mana(Green));
    s.activate("Forest").begin_cast(A, "Battlegrowth").target(&["Gwenna, Eyes of Gaea"]);
    s.choose(Choice::Pay).expects(A, Reason::SpendMana);
    let source = s.permanent("Forest");
    let plain = Choice::Spend { kind: Green, source, snow: false, special: false };
    assert_eq!(s.options(), [plain]);
}

// The amount depends on what was exiled to pay for it. [CR 106.6, 608.2h, 602.2b]
#[test]
fn food_chain() {
    let mut s = Scenario::new()
        .hand(A, "Craw Wurm; Shock")
        .battlefield(A, "Food Chain; Hill Giant; Mountain")
        .start(A, PrecombatMain);
    s.activate("Food Chain").choose(Choice::Mana(Green));
    assert_eq!((s.mana(A).len(), s.names(A, Zone::Exile)), (5, vec!["Hill Giant".to_string()]));
    s.activate("Mountain");
    assert!(s.offers("Craw Wurm"), "{{4}}{{G}}{{G}} from five and one");
    s.cast_at(A, "Shock", "B");
    assert_eq!(s.mana(A), [Green; 5]);
}

// Doubling Cube's new mana has no restrictions. [CR 106.6#1, 106.6]
#[test]
fn doubling_restricted_mana() {
    let mut s = Scenario::new()
        .battlefield(A, "Gwenna, Eyes of Gaea; Doubling Cube; 3 Island")
        .start(A, PrecombatMain);
    s.activate("Gwenna, Eyes of Gaea").choose(Choice::Mana(Red)).choose(Choice::Mana(Green));
    s.activate("Island").activate("Island#2").activate("Island#3");
    s.activate("Doubling Cube").spend();
    let mut mana = s.mana(A);
    mana.sort();
    assert_eq!((mana, special(&s, A)), (vec![Red, Red, Green, Green], vec![Red, Green]));
}

// "When that mana is spent to cast a red instant or sorcery spell, copy that spell."
// [CR 106.6, 603.7a, 603.3]
#[test]
fn a_trigger_on_spending_mana() {
    let start = || {
        let mut s = Scenario::new()
            .hand(A, "Shock; Memnite; Raging Goblin")
            .battlefield(A, "Pyromancer's Goggles")
            .battlefield(B, "Runeclaw Bear")
            .start(A, PrecombatMain);
        s.activate("Pyromancer's Goggles");
        s
    };
    let mut s = start();
    s.begin_cast(A, "Shock").target(&["B"]).spend();
    assert_eq!(s.stack(), ["Shock", "Pyromancer's Goggles ability"]);
    s.pass().pass().expects(A, Reason::NewTargets).select(&["Runeclaw Bear"]);
    assert_eq!(s.stack(), ["Shock", "Shock"]);
    s.resolve().resolve();
    assert_eq!((s.names(B, Zone::Graveyard), s.life(B)), (vec!["Runeclaw Bear".into()], 18));
    // Nothing for a red creature spell.
    let mut s = start();
    s.begin_cast(A, "Raging Goblin").spend();
    assert_eq!(s.stack(), ["Raging Goblin"]);
}

// [CR 106.7, 106.7#1]
#[test]
fn what_a_land_could_produce() {
    let start = |mine: &str, theirs: &str| {
        Scenario::new().battlefield(A, mine).battlefield(B, theirs).start(A, PrecombatMain)
    };
    // The opponent has no lands, or nobody has another land.
    for (mine, theirs) in [
        ("Exotic Orchard", "Memnite"),
        ("Exotic Orchard", "Exotic Orchard"),
        ("Exotic Orchard", "Exotic Orchard; Reflecting Pool"),
    ] {
        let mut s = start(mine, theirs);
        s.activate("A's Exotic Orchard");
        assert_eq!((s.mana(A), s.tapped("A's Exotic Orchard")), (vec![], true), "{theirs}");
    }
    // With one Forest, both could produce {G}.
    let mut s = start("Forest; Exotic Orchard", "Exotic Orchard");
    s.activate("A's Exotic Orchard").priority(B);
    s.activate("B's Exotic Orchard");
    assert_eq!([s.mana(A), s.mana(B)], [[Green], [Green]]);
    // Costs don't matter, but only colors count for Exotic Orchard.
    let mut s = start("Exotic Orchard; Reflecting Pool; Wastes", "Aether Hub (tapped)");
    s.activate("Exotic Orchard");
    assert_eq!(s.options(), [White, Blue, Black, Red, Green].map(Choice::Mana));
    s.choose(Choice::Mana(Blue)).activate("Reflecting Pool");
    let all = [White, Blue, Black, Red, Green, Colorless].map(Choice::Mana);
    assert_eq!(s.options(), all);
    // Any type includes colorless.
    let mut s = start("Reflecting Pool; Wastes", "Forest");
    s.activate("Reflecting Pool");
    assert_eq!(s.mana(A), [Colorless]);
}

// Which source made the mana stays the same. [CR 106.13, 605.3a]
#[test]
fn drain_power() {
    let mut s = Scenario::new()
        .hand(A, "Drain Power")
        .battlefield(A, "2 Island")
        .battlefield(B, "Snow-Covered Forest; City of Brass; Swamp (tapped); Memnite; Manalith")
        .start(A, PrecombatMain);
    s.cast_at(A, "Drain Power", "B").pass().pass();
    // Bob activates them in any order, but only lands and all of them.
    s.expects(B, Reason::ManaAbilities);
    let of = ["Snow-Covered Forest", "City of Brass"].map(|n| s.permanent(n));
    assert_eq!(
        s.options(),
        of.map(|obj| Choice::Activate { obj, ability: 0 }).map(|c| match c {
            Choice::Activate { obj, .. } if obj == of[1] => Choice::Activate { obj, ability: 1 },
            c => c,
        })
    );
    s.answer(Answer::Choose(1)).expects(B, Reason::ManaColor).choose(Choice::Mana(White));
    s.expects(B, Reason::ManaAbilities).answer(Answer::Choose(0));
    assert_eq!((s.mana(A), s.mana(B)), (vec![White, Green], vec![]));
    let snow: Vec<_> = s.game.player(A).mana.iter().map(|m| (m.source, m.snow)).collect();
    assert_eq!(snow, [(of[1], false), (of[0], true)]);
    assert_eq!(s.stack(), ["City of Brass ability"]);
}

// The players may be the same. [CR 106.13]
#[test]
fn drain_your_own_power() {
    let mut s = Scenario::new()
        .hand(A, "Drain Power")
        .battlefield(A, "2 Island; Forest")
        .start(A, PrecombatMain);
    s.activate("Island").activate("Island#2").begin_cast(A, "Drain Power").target(&["A"]).spend();
    s.pass().pass().answer(Answer::Choose(0));
    assert_eq!(s.mana(A), [Green]);
}

// [CR 106.1a, 106.4a, 106.4b, 105.4]
#[test]
fn three_mana_of_one_color() {
    let mut s = Scenario::new()
        .hand(A, "Tune the Narrative")
        .battlefield(A, "Gilded Lotus")
        .start(A, PrecombatMain);
    s.activate("Gilded Lotus");
    assert_eq!(s.options(), [White, Blue, Black, Red, Green].map(Choice::Mana), "one question");
    s.choose(Choice::Mana(Blue));
    assert_eq!(s.mana(A), [Blue; 3]);
    // The other player sees it, and what is left after some is spent.
    assert_eq!(s.game.observe(B).players[0].mana, [Blue; 3]);
    s.begin_cast(A, "Tune the Narrative").spend();
    assert_eq!(s.game.observe(B).players[0].mana, [Blue; 2]);
}

// [CR 106.3, 608.2h]
#[test]
fn an_amount_of_mana() {
    let mut s = Scenario::new().battlefield(A, "Viridian Joiner (2 +1/+1)").start(A, PrecombatMain);
    s.activate("Viridian Joiner");
    assert_eq!(s.mana(A), [Green; 3]);
}

// {C} takes colorless mana; generic mana isn't the same. [CR 107.4c, 105.2b]
#[test]
fn colorless_mana_in_a_cost() {
    let start = |land| {
        Scenario::new()
            .hand(A, "Null Elemental Blast")
            .battlefield(A, land)
            .battlefield(B, "Hill Giant; Zaxara, the Exemplary")
            .start(A, PrecombatMain)
    };
    assert!(!start("5 Forest").offers("Null Elemental Blast"));
    let mut s = start("Wastes");
    s.begin_cast(A, "Null Elemental Blast").mode(1);
    assert_eq!(s.candidates(), ["Zaxara, the Exemplary"], "Hill Giant is monocolored");
    s.target(&["Zaxara, the Exemplary"]).pay().resolve();
    assert_eq!(s.names(B, Zone::Graveyard), ["Zaxara, the Exemplary"]);
}

// ---- Numbers ----

// [CR 107.1, 107.1a]
#[test]
fn half_rounded_up() {
    for (life, left) in [(20, 10), (7, 3), (1, 0)] {
        let mut s = Scenario::new()
            .hand(A, "Infernal Contract")
            .library(A, "5 Swamp")
            .life(A, life)
            .battlefield(A, "3 Swamp")
            .start(A, PrecombatMain);
        s.cast_and_resolve(A, "Infernal Contract");
        assert_eq!((s.life(A), s.names(A, Zone::Hand).len()), (left, 4));
    }
}

// Zaxara uses the X of the spell, once although it has {X}{X}. [CR 107.3e]
#[test]
fn the_x_of_another_object() {
    let mut s = Scenario::new()
        .hand(A, "Gelatinous Genesis; Runeclaw Bear")
        .battlefield(A, "7 Forest; Zaxara, the Exemplary")
        .start(A, PrecombatMain);
    s.begin_cast(A, "Gelatinous Genesis").x(2).pay();
    assert_eq!(s.stack(), ["Gelatinous Genesis", "Zaxara, the Exemplary ability"]);
    s.resolve();
    let c = s.game.chars(s.permanent("Hydra Token"));
    assert_eq!((c.power, c.toughness), (Some(2), Some(2)));
    s.resolve().cast(A, "Runeclaw Bear");
    assert_eq!(s.stack(), ["Runeclaw Bear"], "no {{X}} in its mana cost");
}

// Without paying the mana cost, X can only be 0. [CR 107.3b, 118.9, 608.2g]
#[test]
fn casting_a_spell_with_x_for_free() {
    let mut s = Scenario::new()
        .hand(A, "Gelatinous Genesis; Shock; Runeclaw Bear; Swamp")
        .battlefield(A, "3 Island; Omnispell Adept")
        .start(A, PrecombatMain);
    s.activate("Omnispell Adept").pay().pass().pass().expects(A, Reason::CastNow);
    assert_eq!(s.candidates(), ["Gelatinous Genesis", "Shock"]);
    let mut shock = s.clone();
    s.select(&["Gelatinous Genesis"]).expects(A, Reason::Priority);
    // It was cast while the ability resolved, which has finished since.
    assert_eq!(s.stack(), ["Gelatinous Genesis"]);
    s.resolve();
    assert_eq!(s.names(A, Zone::Battlefield).len(), 4);
    assert_eq!(s.names(A, Zone::Graveyard), ["Gelatinous Genesis"]);
    // It is optional.
    shock.answer(Answer::Select(vec![])).expects(A, Reason::Priority);
    assert!(shock.stack().is_empty());
}
