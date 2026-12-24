//! Keyword abilities about modes and their costs: entwine, escalate, spree, tiered; about text
//! that depends on what is paid: overload, awaken; about costs that depend on what is
//! sacrificed or has happened: emerge, offering, prowl, freerunning; and madness. CR 702.

use Step::*;
use mtg_cards::scenario::*;
use mtg_engine::{card::Keyword, types::CardType};

const CARDS: &str = r#"[
  (name: "Toss", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [Discard(who: You)])]),
  (name: "Gift", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [CastFree(what: All([In(Hand), OwnedBy(You)]))])]),
  (name: "Again", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [In(Stack), Spell])], effects: [Copy(what: Target(0))])]),
  (name: "Kill", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [Destroy(Target(0))])]),
  (name: "Ping", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [AnyTarget])], effects: [Damage(to: Target(0), amount: N(1))])]),
  (name: "Unmake", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [
      Lasting(what: Target(0), does: [Subtypes(types: ["Bear"])])])]),
  (name: "Three Ways", mana_cost: "{0}", types: [Instant], abilities: [
    Named(word: Entwine, cost: [Life(N(3))]),
    Spell(modes: (options: [
      (effects: [LoseLife(who: Opponents, amount: N(1))]),
      (targets: [(what: [Type(Creature)])], effects: [Destroy(Target(0))]),
      (effects: [LoseLife(who: Opponents, amount: Life(Opponents))]),
    ]))]),
  (name: "Hidden", types: [Artifact, Creature], power: 1, toughness: 1, abilities: [
    Keyword(Hexproof)]),
  (name: "Colossus", mana_cost: "{9}", types: [Creature], power: 9, toughness: 9),
  (name: "Scrap Beast", mana_cost: "{8}", types: [Creature], power: 4, toughness: 4, abilities: [
    Named(word: EmergeFrom, what: [Type(Artifact)], cost: [Mana("{6}")])]),
  (name: "Relic", mana_cost: "{4}", types: [Artifact]),
  (name: "Stalker", types: [Creature], subtypes: ["Faerie"], power: 1, toughness: 1),
  (name: "Phyrexian Goblin", mana_cost: "{R/P}{R/P}", types: [Creature], subtypes: ["Goblin"],
    power: 1, toughness: 1),
  (name: "Snow Goblin", mana_cost: "{S}", types: [Creature], subtypes: ["Goblin"],
    power: 1, toughness: 1),
  (name: "Twofold Goblin", mana_cost: "{2/W}", types: [Creature], subtypes: ["Goblin"],
    power: 1, toughness: 1),
  (name: "Magpie", types: [Enchantment], abilities: [
    Triggered(when: Discards(who: You), body: (effects: [
      Move(what: Those(Triggering, [In(Graveyard)]), to: Hand)]))]),
]"#;

fn scene() -> Scenario {
    Scenario::new().define(CARDS).library(A, "9 Forest").library(B, "9 Forest")
}
fn hand(s: &Play, p: PlayerId) -> usize {
    s.game.zone(Zone::Hand, p).len()
}
fn size(s: &Play, name: &str) -> (i32, i32) {
    let c = s.game.chars(s.permanent(name));
    (c.power.unwrap(), c.toughness.unwrap())
}
fn modes(s: &mut Play) -> Vec<Choice> {
    let p = s.decision().player;
    s.expects(p, Reason::Mode);
    s.options()
}
/// Put cards into graveyards in whatever order they are named. [CR 404.3]
fn in_any_order(s: &mut Play) {
    while s.decision().reason == Reason::GraveyardOrder {
        let Kind::Select { from, .. } = s.decision().kind.clone() else { unreachable!() };
        s.answer(Answer::Select(from));
    }
}
/// Choose this one among the alternatives: 0 is the mana cost.
#[track_caller]
fn way(s: &mut Play, i: usize) {
    let p = s.decision().player;
    s.expects(p, Reason::WhichCost);
    let c = s.options()[i];
    s.choose(c);
}

// ---- Modes ----

// "You may choose all modes of this spell instead of just the number specified. If you do, you
// pay an additional [cost]." [CR 702.42a]
#[test]
fn entwine() {
    // There is only enough for {U}, and then for {1}{U}.
    let one = scene().battlefield(A, "Island; Memnite").hand(A, "Dream's Grip");
    let mut s = one.start(A, PrecombatMain);
    s.begin_cast(A, "Dream's Grip");
    assert_eq!(modes(&mut s), [Choice::Mode(0), Choice::Mode(1)]);

    let s = scene().battlefield(A, "2 Island; Memnite; Hill Giant (tapped)");
    let mut s = s.hand(A, "Dream's Grip").start(A, PrecombatMain);
    s.begin_cast(A, "Dream's Grip");
    assert_eq!(modes(&mut s), [Choice::Mode(0), Choice::Mode(1), Choice::AllModes]);
    s.choose(Choice::AllModes).target(&["Memnite"]).target(&["Hill Giant"]).pay();
    assert!(s.tapped("Island") && s.tapped("Island#2"));
    s.resolve();
    assert!(s.tapped("Memnite") && !s.tapped("Hill Giant"));
}
// The modes are followed in the order written. The third counts what the first one left.
// [CR 702.42b]
#[test]
fn entwined_modes_in_order() {
    let mut s = scene().battlefield(B, "Memnite").hand(A, "Three Ways").start(A, PrecombatMain);
    s.begin_cast(A, "Three Ways").choose(Choice::AllModes).target(&["Memnite"]).pay();
    assert_eq!((s.life(A), s.life(B)), (17, 20));
    s.pass().pass();
    assert_eq!(s.life(B), 0);
    let lost: Vec<u32> = s
        .batches()
        .flatten()
        .filter_map(|e| match e {
            Event::LoseLife { player: B, amount, .. } => Some(*amount),
            _ => None,
        })
        .collect();
    assert_eq!(lost, [1, 19]);
}
// Every mode has to be legal: one of them has no target here. [CR 702.42a, 601.2c]
#[test]
fn entwine_needs_targets_for_every_mode() {
    let mut s = scene().hand(A, "Three Ways").start(A, PrecombatMain);
    s.begin_cast(A, "Three Ways");
    assert_eq!(modes(&mut s), [Choice::Mode(0), Choice::Mode(2)]);
}
// "For each mode you choose beyond the first as you cast this spell, you pay an additional
// [cost]." [CR 702.120a]
#[test]
fn escalate() {
    let s = scene().battlefield(A, "Swamp; Memnite").hand(A, "Borrowed Malevolence");
    let mut s = s.start(A, PrecombatMain);
    s.begin_cast(A, "Borrowed Malevolence").mode(0);
    s.expects(A, Reason::Targets).target(&["Memnite"]).pay().resolve();
    assert_eq!(size(&s, "Memnite"), (2, 2));

    let s = scene().battlefield(A, "3 Swamp; Memnite; Hill Giant");
    let mut s = s.hand(A, "Borrowed Malevolence").start(A, PrecombatMain);
    s.begin_cast(A, "Borrowed Malevolence").mode(1).mode(0);
    s.target(&["Hill Giant"]).target(&["Memnite"]).pay();
    assert!(s.tapped("Swamp#3"));
    s.resolve();
    assert_eq!(size(&s, "Hill Giant"), (4, 4));
    assert!(s.names(A, Zone::Graveyard).contains(&"Memnite".to_string()));
}
// It is paid as often as there are modes beyond the first, and with different cards.
// [CR 702.120a, 118.3]
#[test]
fn escalate_by_discarding() {
    let s = scene().battlefield(A, "2 Swamp").battlefield(B, "Runeclaw Bear");
    let s = s.hand(A, "Collective Brutality; Memnite; Forest").hand(B, "Shock; Hill Giant");
    let mut s = s.start(A, PrecombatMain);
    s.begin_cast(A, "Collective Brutality").mode(0).mode(1).mode(2);
    s.target(&["B"]).target(&["Runeclaw Bear"]).target(&["B"]).pay();
    in_any_order(&mut s);
    assert_eq!(hand(&s, A), 0);
    s.pass().pass().expects(A, Reason::ChooseObjects).select(&["Shock"]);
    assert_eq!((s.life(A), s.life(B)), (22, 18));
    assert_eq!(s.names(B, Zone::Hand), ["Hill Giant"]);
    assert_eq!(s.names(B, Zone::Graveyard).len(), 2);

    // With only one other card, there can't be a third mode.
    let s = scene().battlefield(A, "2 Swamp").battlefield(B, "Runeclaw Bear");
    let mut s = s.hand(A, "Collective Brutality; Memnite").start(A, PrecombatMain);
    s.begin_cast(A, "Collective Brutality").mode(1).mode(2);
    s.expects(A, Reason::Targets);
}
// It is an additional cost, so it has to be paid without the mana cost too. [CR 118.9d, 702.120a]
#[test]
fn escalate_for_free() {
    for (lands, most) in [("", 1), ("2 Swamp", 2)] {
        let s = scene().battlefield(A, lands).battlefield(B, "Hill Giant");
        let mut s = s.hand(A, "Gift; Borrowed Malevolence").start(A, PrecombatMain);
        s.cast(A, "Gift").pass().pass();
        s.expects(A, Reason::CastNow).select(&["Borrowed Malevolence"]).mode(1);
        assert_eq!(s.decision().reason == Reason::Mode, most == 2, "{lands}");
    }
}
// "Choose one or more modes. As an additional cost to cast this spell, pay the costs associated
// with those modes." [CR 702.172a, 700.2h]
#[test]
fn spree() {
    // At least one, so {R} isn't enough.
    let on = |lands: &str| {
        let s = scene().battlefield(A, lands).battlefield(B, "Hill Giant; Relic");
        s.hand(A, "Explosive Derailment").start(A, PrecombatMain)
    };
    assert!(!on("2 Mountain").offers("Explosive Derailment"));

    // {R} and {2}: only one of them.
    let mut s = on("4 Mountain");
    s.begin_cast(A, "Explosive Derailment");
    assert_eq!(modes(&mut s), [Choice::Mode(0), Choice::Mode(1)]);
    s.mode(1).target(&["Relic"]).pay().resolve();
    assert_eq!(s.names(B, Zone::Graveyard), ["Relic"]);

    let mut s = on("5 Mountain");
    s.begin_cast(A, "Explosive Derailment").mode(0).mode(1);
    s.target(&["Hill Giant"]).target(&["Relic"]).pay();
    assert!((1..=5).all(|i| s.tapped(&format!("Mountain#{i}"))));
    s.resolve();
    assert_eq!(s.names(B, Zone::Graveyard).len(), 2);
}
// A mode that has no target can't be the one. [CR 702.172a, 700.2a]
#[test]
fn spree_with_three_modes() {
    let s = scene().battlefield(A, "2 Plains; Memnite; Hill Giant");
    let mut s = s.hand(A, "Requisition Raid").start(A, PrecombatMain);
    s.begin_cast(A, "Requisition Raid");
    assert_eq!(modes(&mut s), [Choice::Mode(0), Choice::Mode(2)]);
    s.mode(2).target(&["A"]).pay().resolve();
    assert_eq!((size(&s, "Memnite"), size(&s, "Hill Giant")), ((2, 2), (4, 4)));
}
// "Choose one. As an additional cost to cast this spell, pay the cost associated with that
// mode." [CR 702.183a, 700.2h]
#[test]
fn tiered() {
    for (lands, n) in [(1, 1), (3, 1), (4, 2), (7, 3)] {
        let s = scene().battlefield(A, &format!("{lands} Mountain")).battlefield(B, "Colossus");
        let mut s = s.hand(A, "Thunder Magic").start(A, PrecombatMain);
        s.begin_cast(A, "Thunder Magic");
        assert_eq!(modes(&mut s).len(), n, "{lands} lands");
        s.mode(n - 1).target(&["Colossus"]).pay().resolve();
        assert_eq!(s.damage("Colossus"), [2, 4, 8][n - 1]);
    }
}

// "Choose up to five {P} worth of modes": any number whose pawprints aren't more than that.
// [CR 107.18, 700.2i, 700.2d]
#[test]
fn pawprints() {
    let on = || {
        let s = scene().battlefield(A, "5 Plains").battlefield(B, "Hill Giant");
        s.graveyard(A, "Memnite").hand(A, "Season of the Burrow").start(A, PrecombatMain)
    };
    let mut s = on();
    s.begin_cast(A, "Season of the Burrow").mode(2);
    // Two are left.
    let (one, two) = (Choice::Mode(0), Choice::Mode(1));
    assert_eq!(modes(&mut s), [one, two, Choice::Done]);
    s.mode(0);
    assert_eq!(modes(&mut s), [one, Choice::Done]);
    s.mode(0).target(&["Memnite"]).pay().resolve();
    let mine = s.names(A, Zone::Battlefield);
    assert_eq!(mine.iter().filter(|n| *n == "Rabbit Token").count(), 2);
    assert!(mine.contains(&"Memnite".to_string()));

    let mut s = on();
    s.begin_cast(A, "Season of the Burrow").mode(1).mode(1);
    assert_eq!(modes(&mut s), [one, Choice::Done]);
    // None at all.
    let mut s = on();
    s.begin_cast(A, "Season of the Burrow").choose(Choice::Done).pay().resolve();
    assert_eq!(s.names(A, Zone::Graveyard).len(), 2);
}

// ---- Text ----

// "You may choose to pay [cost] rather than pay this spell's mana cost" and "if you chose to pay
// this spell's overload cost, change its text by replacing all instances of the word 'target'
// with the word 'each.'" It needs no targets, and affects what couldn't be one.
// [CR 702.96a, 702.96b, 702.96c]
#[test]
fn overload() {
    let on = |lands: &str| {
        let s = scene().battlefield(A, lands).battlefield(A, "Relic");
        let s = s.battlefield(B, "Alpha Myr; Hidden; Hill Giant");
        s.hand(A, "Vandalblast").start(A, PrecombatMain)
    };
    // Without it, Hidden can't be the target.
    let mut s = on("Mountain");
    s.begin_cast(A, "Vandalblast").expects(A, Reason::Targets);
    assert_eq!(s.candidates(), ["Alpha Myr"]);

    let mut s = on("5 Mountain");
    s.begin_cast(A, "Vandalblast");
    way(&mut s, 1);
    s.pay().resolve();
    assert_eq!(s.names(B, Zone::Graveyard).len(), 2);
    assert!(s.names(A, Zone::Battlefield).contains(&"Relic".to_string()));
    assert_eq!(s.names(A, Zone::Graveyard), ["Vandalblast"]);
}
// It can be cast for that when there is no target. [CR 702.96b, 601.2c]
#[test]
fn overload_without_any_target() {
    for (lands, can) in [("4 Mountain", false), ("5 Mountain", true)] {
        let s = scene().battlefield(A, lands).battlefield(B, "Hidden").hand(A, "Vandalblast");
        let mut s = s.start(A, PrecombatMain);
        assert_eq!(s.offers("Vandalblast"), can);
        if can {
            s.cast(A, "Vandalblast").resolve();
            assert_eq!(s.names(B, Zone::Graveyard), ["Hidden"]);
        }
    }
}
// "Each player discards two cards", the caster as well. [CR 702.96a]
#[test]
fn overload_with_players() {
    let s = scene().battlefield(A, "2 Swamp").hand(A, "Mind Rake; 3 Forest").hand(B, "3 Forest");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Mind Rake").pass().pass();
    for p in [A, B] {
        s.expects(p, Reason::Discard);
        s.select(&["Forest", "Forest#2"]);
    }
    in_any_order(&mut s);
    assert_eq!((hand(&s, A), hand(&s, B)), (1, 1));
}
// A copy was overloaded too, and something cast for free can't be: only one alternative cost
// can be paid. [CR 702.96a, 707.10, 118.9a]
#[test]
fn overload_copied_and_free() {
    let s = scene().battlefield(A, "3 Mountain; 2 Memnite").hand(A, "Dynacharge; Again");
    let mut s = s.start(A, PrecombatMain);
    s.begin_cast(A, "Dynacharge");
    way(&mut s, 1);
    s.pay().cast_at(A, "Again", "Dynacharge").resolve().resolve();
    assert_eq!((size(&s, "Memnite"), size(&s, "Memnite#2")), ((3, 1), (3, 1)));
    s.resolve();
    assert_eq!((size(&s, "Memnite"), size(&s, "Memnite#2")), ((5, 1), (5, 1)));

    let s = scene().battlefield(A, "3 Mountain; 2 Memnite").hand(A, "Dynacharge; Gift");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Gift").pass().pass().select(&["Dynacharge"]);
    s.expects(A, Reason::Targets);
}
// "If this spell's awaken cost was paid, put N +1/+1 counters on target land you control. That
// land becomes a 0/0 Elemental creature with haste. It's still a land." The target is chosen
// only then. [CR 702.113a, 702.113b]
#[test]
fn awaken() {
    let on = || {
        let s = scene().battlefield(A, "6 Island; Forest").battlefield(B, "Mountain");
        s.hand(A, "Coastal Discovery").start(A, PrecombatMain)
    };
    let mut s = on();
    s.begin_cast(A, "Coastal Discovery");
    way(&mut s, 0);
    s.pay().resolve();
    assert_eq!(hand(&s, A), 2);

    let mut s = on();
    s.begin_cast(A, "Coastal Discovery");
    way(&mut s, 1);
    s.expects(A, Reason::Targets);
    assert!(!s.candidates().contains(&"Mountain".to_string()));
    s.target(&["Forest"]).pay().resolve();
    assert_eq!((hand(&s, A), size(&s, "Forest")), (2, (4, 4)));
    let c = s.game.chars(s.permanent("Forest"));
    assert!(c.is(CardType::Land) && c.is(CardType::Creature) && c.has(Keyword::Haste));
    assert_eq!(c.subtypes.iter().map(|t| t.name()).collect::<Vec<_>>(), ["Forest", "Elemental"]);
    // Not only for the turn.
    s.to_turn(B, PrecombatMain);
    assert_eq!(size(&s, "Forest"), (4, 4));
}
// The spell still resolves if only one of its targets is illegal. [CR 702.113a, 608.2b]
#[test]
fn awaken_with_another_target() {
    let s = scene().battlefield(A, "5 Plains; Forest").battlefield(B, "Hill Giant (tapped)");
    let mut s = s.hand(A, "Sheer Drop; Kill").start(A, PrecombatMain);
    s.begin_cast(A, "Sheer Drop");
    way(&mut s, 1);
    s.target(&["Hill Giant"]).target(&["Forest"]).pay();
    s.cast_at(A, "Kill", "Hill Giant").resolve().resolve();
    assert_eq!(size(&s, "Forest"), (3, 3));
}

// ---- What is sacrificed ----

// "You may cast this spell by paying [cost] and sacrificing a creature rather than paying its
// mana cost" and "if you chose to pay this spell's emerge cost, its total cost is reduced by an
// amount of generic mana equal to the sacrificed creature's mana value." [CR 702.119a]
#[test]
fn emerge() {
    // {5}{U} less {4}.
    let s = scene().battlefield(A, "2 Island; Hill Giant; Memnite").hand(A, "Wretched Gryff");
    let mut s = s.start(A, PrecombatMain);
    // Memnite would leave {5}{U}, so there is nothing to choose.
    s.cast(A, "Wretched Gryff");
    assert_eq!(s.names(A, Zone::Graveyard), ["Hill Giant"]);
    assert!(s.tapped("Island") && s.tapped("Island#2"));
    s.resolve().resolve();
    assert_eq!((hand(&s, A), size(&s, "Wretched Gryff")), (1, (3, 4)));
}
// Which one is chosen with the cost, and sacrificed as it is paid. [CR 702.119c, 601.2b, 601.2h]
#[test]
fn emerge_chooses_early() {
    let s = scene().battlefield(A, "7 Island; Hill Giant; Memnite").hand(A, "Wretched Gryff");
    let mut s = s.start(A, PrecombatMain);
    s.begin_cast(A, "Wretched Gryff");
    way(&mut s, 1);
    s.expects(A, Reason::PayCost);
    assert_eq!(s.candidates(), ["Hill Giant", "Memnite"]);
    s.select(&["Memnite"]);
    assert!(s.names(A, Zone::Graveyard).is_empty());
    s.pay();
    assert_eq!(s.names(A, Zone::Graveyard), ["Memnite"]);
    assert!(s.tapped("Island#6") && !s.tapped("Island#7"));
}
// Only generic mana is taken off. [CR 702.119a, 118.7a]
#[test]
fn emerge_leaves_colored_mana() {
    for (lands, can) in [("2 Forest", false), ("Island", true)] {
        let s = scene().battlefield(A, lands).battlefield(A, "Colossus");
        let s = s.hand(A, "Wretched Gryff").start(A, PrecombatMain);
        assert_eq!(s.offers("Wretched Gryff"), can, "{lands}");
    }
}
// "Emerge from [quality]". [CR 702.119b]
#[test]
fn emerge_from_artifact() {
    let s = scene().battlefield(A, "2 Island; Relic; Colossus").hand(A, "Scrap Beast");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Scrap Beast");
    assert_eq!(s.names(A, Zone::Graveyard), ["Relic"]);
    let s = scene().battlefield(A, "2 Island; Colossus").hand(A, "Scrap Beast");
    assert!(!s.start(A, PrecombatMain).offers("Scrap Beast"));
}
// "As an additional cost to cast this spell, you may sacrifice a [quality] permanent. If you
// chose to pay the additional cost, this spell's total cost is reduced by the sacrificed
// permanent's mana cost, and you may cast this spell any time you could cast an instant."
// [CR 702.48a]
#[test]
fn offering() {
    let s = scene().battlefield(A, "4 Mountain; Goblin Piker; Memnite");
    let mut s = s.hand(A, "Patron of the Akki").start(B, End);
    s.priority(A);
    // {4}{R}{R} less {1}{R}.
    s.begin_cast(A, "Patron of the Akki").expects(A, Reason::OptionalCosts);
    // It is the only reason that it can be cast now.
    assert_eq!(s.options().len(), 1);
    let c = s.options()[0];
    s.choose(c).pay();
    assert_eq!(s.names(A, Zone::Graveyard), ["Goblin Piker"]);
    assert!(s.tapped("Mountain#4"));
    s.resolve();
    assert_eq!(size(&s, "Patron of the Akki"), (5, 5));

    // Without a Goblin, it can't.
    let s = scene().battlefield(A, "9 Mountain; Memnite").hand(A, "Patron of the Akki");
    let mut s = s.start(B, End);
    assert!(!s.priority(A).offers("Patron of the Akki"));
}
// In a main phase it is optional, unless there is too little mana. [CR 702.48a, 702.48b]
#[test]
fn offering_is_optional() {
    for (lands, options) in [("6 Mountain", 2), ("5 Mountain", 1)] {
        let s = scene().battlefield(A, lands).battlefield(A, "2 Goblin Piker");
        let mut s = s.hand(A, "Patron of the Akki").start(A, PrecombatMain);
        s.begin_cast(A, "Patron of the Akki").expects(A, Reason::OptionalCosts);
        assert_eq!(s.options().len(), options);
        if options == 2 {
            s.choose(Choice::Done).pay().resolve();
            assert!(s.names(A, Zone::Graveyard).is_empty());
        }
    }
}
// Colored mana that the spell doesn't cost reduces generic mana. Of hybrid mana, one half is
// chosen, and Phyrexian mana is mana of its color. Snow mana reduces generic mana.
// [CR 702.48c, 118.7b, 118.7c, 118.7e, 118.7f, 118.7g]
#[test]
fn offering_with_other_costs() {
    // {B}: {3}{R}{R} is left. {R/W}{R/W}{R/W}: {3} is left.
    for (goblin, lands, can) in [
        ("Prickly Boggart", "4 Mountain", false),
        ("Prickly Boggart", "5 Mountain", true),
        ("Prickly Boggart", "4 Swamp; Mountain", false),
        ("Hearthfire Hobgoblin", "2 Swamp", false),
        ("Hearthfire Hobgoblin", "3 Swamp", true),
        // {4} is left: two of its mana are red.
        ("Phyrexian Goblin", "3 Swamp", false),
        ("Phyrexian Goblin", "4 Swamp", true),
        // {3}{R}{R} is left.
        ("Snow Goblin", "4 Mountain", false),
        ("Snow Goblin", "5 Mountain", true),
        // {2}{R}{R} is left if two generic mana are chosen.
        ("Twofold Goblin", "3 Mountain", false),
        ("Twofold Goblin", "4 Mountain", true),
    ] {
        let s = scene().battlefield(A, lands).battlefield(A, goblin);
        let s = s.hand(A, "Patron of the Akki").start(A, PrecombatMain);
        assert_eq!(s.offers("Patron of the Akki"), can, "{goblin}, {lands}");
    }
}

// ---- What has happened ----

/// Alice's creature has hit Bob, and it is her second main phase.
fn after_hitting(with: &str, lands: &str, cards: &str) -> Play {
    let s = scene().battlefield(A, with).battlefield(A, lands).hand(A, cards);
    let mut s = s.start(A, PrecombatMain);
    s.attack(&[with]).to(PostcombatMain);
    s
}
// "You may pay [cost] rather than pay this spell's mana cost if a player was dealt combat damage
// this turn by a source that, at the time it dealt that damage, was under your control and had
// any of this spell's creature types." [CR 702.76a]
#[test]
fn prowl() {
    for (with, can) in [("Prickly Boggart", true), ("Stalker", true), ("Hill Giant", false)] {
        let mut s = after_hitting(with, "3 Island", "Latchkey Faerie");
        assert_eq!(s.offers("Latchkey Faerie"), can, "{with}");
        if can {
            s.cast(A, "Latchkey Faerie").resolve().resolve();
            assert_eq!(hand(&s, A), 1);
        }
    }
    // For its mana cost: no card.
    let mut s = after_hitting("Stalker", "4 Island", "Latchkey Faerie");
    s.begin_cast(A, "Latchkey Faerie");
    way(&mut s, 0);
    s.pay().resolve();
    assert_eq!((hand(&s, A), s.stack().len()), (0, 0));
}
// A spell that isn't a creature can have creature types as well. [CR 702.76a, 308.1]
#[test]
fn prowl_on_a_sorcery() {
    let mut s = after_hitting("Prickly Boggart", "2 Swamp", "Morsel Theft");
    s.begin_cast(A, "Morsel Theft").target(&["B"]).pay().resolve();
    assert_eq!((s.life(A), s.life(B), hand(&s, A)), (23, 16, 1));
}
// What it was as it dealt the damage counts, not what has become of it, and not other damage or
// what another player's creatures did. [CR 702.76a]
#[test]
fn prowl_looks_back() {
    // It has died, or isn't a Faerie any more.
    for spell in ["Kill", "Unmake"] {
        let mut s = after_hitting("Stalker", "3 Island", &format!("Latchkey Faerie; {spell}"));
        s.cast_at(A, spell, "Stalker").resolve();
        assert!(s.offers("Latchkey Faerie"), "{spell}");
    }
    // It wasn't one then.
    let s = scene().battlefield(A, "Stalker; 3 Island").hand(A, "Unmake; Latchkey Faerie");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Unmake", "Stalker").resolve().attack(&["Stalker"]).to(PostcombatMain);
    assert_eq!(s.life(B), 19);
    assert!(!s.offers("Latchkey Faerie"));
    // Not combat damage.
    let mut s =
        scene().battlefield(A, "2 Swamp").hand(A, "Ping; Morsel Theft").start(A, PrecombatMain);
    s.cast_at(A, "Ping", "B").resolve();
    assert!(!s.offers("Morsel Theft"));
    // Not in a later turn.
    let mut s = after_hitting("Stalker", "3 Island", "Latchkey Faerie");
    s.to_turn(B, Upkeep).to_turn(A, PrecombatMain);
    assert!(!s.offers("Latchkey Faerie"));
}
// "... by a creature that, at the time it dealt that damage, was an Assassin creature or a
// commander under your control." [CR 702.173a]
#[test]
fn freerunning() {
    for (with, can) in [("Hired Poisoner", true), ("Prickly Boggart", false)] {
        let mut s = after_hitting(with, "4 Swamp", "Brotherhood Ambushers");
        assert_eq!(s.offers("Brotherhood Ambushers"), can, "{with}");
        if can {
            s.cast(A, "Brotherhood Ambushers").resolve();
            assert_eq!(size(&s, "Brotherhood Ambushers"), (6, 3));
        }
    }
}

// ---- Madness ----

// "If a player would discard this card, that player discards it, but exiles it instead of putting
// it into their graveyard" and "when this card is exiled this way, its owner may cast it by
// paying [cost] rather than paying its mana cost. If that player doesn't, they put this card into
// their graveyard." [CR 702.35a, 702.35b]
#[test]
fn madness() {
    let on = |lands: &str| {
        let s = scene().battlefield(A, lands).hand(A, "Toss; Fiery Temper");
        let mut s = s.start(A, PrecombatMain);
        s.cast(A, "Toss").resolve();
        assert_eq!(s.names(A, Zone::Exile), ["Fiery Temper"]);
        assert_eq!(s.stack().len(), 1);
        s
    };
    let mut s = on("Mountain");
    s.pass().pass().expects(A, Reason::CastNow).select(&["Fiery Temper"]);
    s.target(&["B"]).pay().resolve();
    assert_eq!(s.life(B), 17);
    assert_eq!(s.names(A, Zone::Graveyard), ["Toss", "Fiery Temper"]);

    let mut s = on("Mountain");
    s.pass().pass().select(&[]);
    assert_eq!(s.names(A, Zone::Graveyard), ["Toss", "Fiery Temper"]);
    // There is no choice if it can't be paid.
    let mut s = on("Forest");
    s.resolve();
    assert_eq!(s.names(A, Zone::Graveyard), ["Toss", "Fiery Temper"]);
}
// It is cast while the ability resolves, so the type of the card doesn't matter, nor whose turn
// it is; and why it was discarded doesn't either. [CR 702.35a, 608.2g]
#[test]
fn madness_whenever_it_is_discarded() {
    let s = scene().battlefield(A, "Swamp").hand(A, "Toss; Kitchen Imp");
    let mut s = s.start(B, Upkeep);
    s.priority(A).cast(A, "Toss").resolve().pass().pass().select(&["Kitchen Imp"]);
    s.pay().resolve();
    assert_eq!(size(&s, "Kitchen Imp"), (2, 2));

    // As a cost: the ability goes on the stack above the spell.
    let s = scene().battlefield(A, "3 Swamp").battlefield(B, "Memnite");
    let s = s.hand(A, "Collective Brutality; Kitchen Imp");
    let mut s = s.start(A, PrecombatMain);
    s.begin_cast(A, "Collective Brutality").mode(1).mode(2);
    s.target(&["Memnite"]).target(&["B"]).pay();
    assert_eq!(s.stack().len(), 2);
    s.pass().pass().select(&["Kitchen Imp"]).pay().resolve();
    assert_eq!((size(&s, "Kitchen Imp"), s.life(B)), ((2, 2), 20));
    s.resolve();
    assert_eq!(s.life(B), 18);
}
// Only from a hand: milled or destroyed it goes to the graveyard. [CR 702.35a]
#[test]
fn madness_is_about_discarding() {
    let s = scene().battlefield(A, "Kitchen Imp").hand(A, "Kill").start(A, PrecombatMain);
    let mut s = s;
    s.cast_at(A, "Kill", "Kitchen Imp").resolve();
    assert_eq!(s.names(A, Zone::Graveyard), ["Kitchen Imp", "Kill"]);
}
// "If the exiled card wasn't cast and was moved to a public zone, effects referencing the
// discarded card can find that card." [CR 702.35c, 400.7k]
#[test]
fn madness_and_what_refers_to_the_card() {
    for cast in [false, true] {
        let s = scene().battlefield(A, "Magpie; Island").hand(A, "Toss; Obsessive Search");
        let mut s = s.start(A, PrecombatMain);
        s.cast(A, "Toss").pass().pass();
        // Magpie's ability is put on the stack first, so that it resolves last.
        s.trigger("Magpie").pass().pass();
        s.select(if cast { &["Obsessive Search"] } else { &[] });
        if cast {
            s.pay().resolve();
        }
        s.resolve();
        // The spell is another object, even if it is in the graveyard by now.
        let expected = if cast { "Forest" } else { "Obsessive Search" };
        assert_eq!(s.names(A, Zone::Hand), [expected]);
    }
}
#[test]
fn anjes_ravager() {
    let s = scene().battlefield(A, "Anje's Ravager; 2 Mountain").hand(A, "Anje's Ravager; Forest");
    let mut s = s.start(A, PrecombatMain);
    s.attack(&["Anje's Ravager"]).resolve();
    assert_eq!(s.stack().len(), 1);
    s.pass().pass().select(&["Anje's Ravager"]).pay().resolve();
    assert_eq!((hand(&s, A), size(&s, "Anje's Ravager#2")), (3, (3, 3)));
}

// [CR 701.11b, 702.183a]
#[test]
fn tifas_limit_break() {
    let s = Scenario::new().battlefield(A, "8 Forest; Hill Giant");
    let mut s = s.hand(A, "Tifa's Limit Break").start(A, Step::PrecombatMain);
    s.begin_cast(A, "Tifa's Limit Break").mode(2).target(&["Hill Giant"]).pay().resolve();
    let c = s.game.chars(s.permanent("Hill Giant"));
    assert_eq!((c.power, c.toughness), (Some(9), Some(9)));
}
