//! Instants and sorceries: targets, resolution, modes, X, copies.
//! CR 107.3, 115, 601.2, 608, 700.2, 707.10.

use Step::*;
use mtg_cards::scenario::*;

fn bolts() -> Play {
    Scenario::new()
        .hand(A, "Lightning Bolt; Shock")
        .hand(B, "Unsummon; Counterspell; Cloudshift; Shock")
        .battlefield(A, "9 Mountain; Runeclaw Bear")
        .battlefield(B, "4 Island; 2 Plains; Mountain; Hill Giant; Forest")
        .start(A, PrecombatMain)
}

// "Any target" is a creature, player, planeswalker, or battle: not a land.
// [CR 115.1a, 115.4, 601.2c, 120.3a, 120.3e, 608.2n, 304.4]
#[test]
fn any_target() {
    let mut s = bolts();
    s.begin_cast(A, "Lightning Bolt").expects(A, Reason::Targets);
    assert_eq!(s.candidates(), ["A", "B", "Runeclaw Bear", "Hill Giant"]);
    s.target(&["B"]).pay();
    assert_eq!(s.stack(), ["Lightning Bolt"]);
    assert_eq!(s.life(B), 20, "nothing happens before it resolves");
    s.resolve();
    assert_eq!(s.life(B), 17);
    assert_eq!(s.names(A, Zone::Graveyard), ["Lightning Bolt"]);
    s.cast_at(A, "Shock", "Hill Giant").resolve();
    assert_eq!((s.damage("Hill Giant"), s.life(B)), (2, 17));
}

// The last spell cast resolves first, and the players may respond in between.
// [CR 405.5, 405.2, 608.1, 117.3b, 117.3c, 117.7, 304.1, 304.5]
#[test]
fn responding() {
    let mut s = bolts();
    s.cast_at(A, "Lightning Bolt", "Hill Giant").expects(A, Reason::Priority);
    s.cast_at(B, "Shock", "Runeclaw Bear");
    assert_eq!(s.stack(), ["Lightning Bolt", "Shock"]);
    s.resolve();
    assert_eq!(s.names(A, Zone::Graveyard), ["Runeclaw Bear"]);
    assert_eq!(s.stack(), ["Lightning Bolt"]);
    s.expects(A, Reason::Priority);
    s.resolve();
    assert_eq!(s.names(B, Zone::Graveyard), ["Shock", "Hill Giant"]);
}

// All targets illegal: the spell doesn't resolve but goes to the graveyard.
// [CR 608.2b, 115.6, 400.7]
#[test]
fn the_only_target_is_gone() {
    let mut s = bolts();
    s.cast_at(A, "Lightning Bolt", "Hill Giant");
    s.cast_at(B, "Unsummon", "Hill Giant").resolve();
    assert_eq!(s.names(B, Zone::Hand).last().unwrap(), "Hill Giant");
    s.resolve();
    assert_eq!(s.names(A, Zone::Graveyard), ["Lightning Bolt"]);
    assert!(!s.batches().flatten().any(|e| matches!(e, Event::Damage { .. })));
}

// A creature that left and came back is a new object, not the target.
// [CR 400.7, 608.2b, 115.10]
#[test]
fn a_returned_creature_is_not_the_target() {
    let mut s = bolts();
    s.cast_at(A, "Lightning Bolt", "Hill Giant");
    s.cast_at(B, "Cloudshift", "Hill Giant").resolve().resolve();
    assert_eq!(s.damage("Hill Giant"), 0);
    assert_eq!(s.names(A, Zone::Graveyard), ["Lightning Bolt"]);
}

// Only a spell can be the target of Counterspell. It goes to its owner's
// graveyard without having any effect, and nobody gets the costs back.
// [CR 405.1, 701.6a, 701.6b, 115.5]
#[test]
fn countering_a_spell() {
    let mut s = bolts();
    s.priority(B);
    assert!(!s.offers("Counterspell"), "there is nothing to target");
    s.to(PostcombatMain).cast_at(A, "Shock", "B").priority(B);
    s.begin_cast(B, "Counterspell");
    assert_eq!(s.candidates(), ["Shock"], "it can't target itself");
    s.target(&["Shock"]).pay().resolve();
    assert_eq!(s.names(A, Zone::Graveyard), ["Shock"]);
    assert_eq!((s.life(B), s.stack().len()), (20, 0));
    assert!(s.tapped("Mountain") && s.mana(A).is_empty());
}

// Without a legal target a spell can't be cast at all.
// [CR 601.2c, 601.2e, 115.1]
#[test]
fn no_target_no_spell() {
    let start = |mine| {
        Scenario::new()
            .hand(A, "Raise Dead; Hex")
            .battlefield(A, "7 Swamp")
            .battlefield(B, "5 Memnite")
            .graveyard(A, mine)
            .graveyard(B, "Hill Giant")
            .start(A, PrecombatMain)
    };
    let mut s = start("Shock");
    assert!(!s.offers("Raise Dead"), "an instant, and another player's creature");
    assert!(!s.offers("Hex"), "it needs six");
    s = start("Shock; Craw Wurm");
    s.begin_cast(A, "Raise Dead");
    assert_eq!(s.candidates(), ["Craw Wurm"]);
}

// [CR 601.2c, 115.3]
#[test]
fn exactly_six_different_targets() {
    let mut s = Scenario::new()
        .hand(A, "Hex")
        .battlefield(A, "6 Swamp; Memnite")
        .battlefield(B, "5 Memnite; Hill Giant")
        .start(A, PrecombatMain);
    s.begin_cast(A, "Hex");
    let Kind::Select { from, min, max, .. } = s.decision().kind.clone() else { panic!() };
    assert_eq!((from.len(), min, max), (7, 6, 6));
    s.refuses(Answer::Select(from[..5].to_vec()));
    s.refuses(Answer::Select(vec![from[0]; 6]));
    s.answer(Answer::Select(from[1..].to_vec())).pay().resolve();
    assert_eq!(s.names(A, Zone::Battlefield).iter().filter(|n| *n == "Memnite").count(), 1);
    assert!(s.names(B, Zone::Battlefield).is_empty());
}

// The legal target is affected although the other has become illegal.
// [CR 608.2b, 601.2c]
#[test]
fn one_of_two_targets_is_gone() {
    let mut s = Scenario::new()
        .hand(A, "Arc Trail")
        .hand(B, "Unsummon")
        .battlefield(A, "2 Mountain")
        .battlefield(B, "Island; Hill Giant; Centaur Courser")
        .start(A, PrecombatMain);
    s.begin_cast(A, "Arc Trail").target(&["Hill Giant"]);
    assert_eq!(s.candidates(), ["A", "B", "Centaur Courser"], "any *other* target");
    s.target(&["Centaur Courser"]).pay();
    s.cast_at(B, "Unsummon", "Hill Giant").resolve().resolve();
    assert_eq!(s.damage("Centaur Courser"), 1);
}

// "Exile target creature. Its controller gains life equal to its power": both are
// known from how it last existed.
// [CR 608.2h, 608.2c, 113.7a, 406.1, 701.13a]
#[test]
fn last_known_information() {
    let mut s = Scenario::new()
        .hand(A, "Swords to Plowshares")
        .battlefield(A, "Plains")
        .battlefield(B, "Craw Wurm")
        .start(A, PrecombatMain);
    s.cast_at(A, "Swords to Plowshares", "Craw Wurm").resolve();
    assert_eq!((s.life(A), s.life(B)), (20, 26));
    assert_eq!(s.names(A, Zone::Exile).len() + s.names(B, Zone::Exile).len(), 1);
}

// The target became illegal, so nobody gains life, and no card is drawn.
// [CR 608.2b]
#[test]
fn nothing_else_happens_without_a_legal_target() {
    let mut s = Scenario::new()
        .hand(A, "Bone to Ash")
        .hand(B, "Memnite; Counterspell")
        .library(A, "Forest")
        .battlefield(A, "4 Island")
        .battlefield(B, "2 Island")
        .start(B, PrecombatMain);
    s.cast(B, "Memnite").priority(A).cast_at(A, "Bone to Ash", "Memnite").priority(B);
    s.cast_at(B, "Counterspell", "Memnite").resolve().resolve();
    assert_eq!(s.names(A, Zone::Graveyard), ["Bone to Ash"]);
    assert!(s.names(A, Zone::Hand).is_empty());
}

// Everything destroyed by one instruction dies at the same time.
// [CR 608.2f, 701.8a]
#[test]
fn destroying_all_creatures() {
    let mut s = Scenario::new()
        .hand(A, "Day of Judgment")
        .battlefield(A, "4 Plains; Memnite")
        .battlefield(B, "Hill Giant; Craw Wurm")
        .start(A, PrecombatMain);
    s.cast_and_resolve(A, "Day of Judgment");
    let deaths = |b: &&Vec<Event>| b.iter().any(|e| matches!(e, Event::Destroy { .. }));
    let batch: Vec<_> = s.batches().filter(deaths).collect();
    assert_eq!(batch.len(), 1);
    let moves = batch[0].iter().filter(|e| matches!(e, Event::Move(_))).count();
    assert_eq!(moves, 3);
    // The sorcery is put there last.
    assert_eq!(s.names(A, Zone::Graveyard), ["Memnite", "Day of Judgment"]);
}

// Each player chooses in turn order; then all creatures are sacrificed at once.
// [CR 101.4, 101.4#1, 101.4b, 608.2e, 701.21a, 101.3]
#[test]
fn each_player_sacrifices() {
    let start = |b| {
        Scenario::new()
            .hand(B, "Innocent Blood")
            .battlefield(A, "Memnite; Hill Giant")
            .battlefield(B, "Swamp")
            .battlefield(B, b)
            .start(B, PrecombatMain)
    };
    let mut s = start("Craw Wurm; Gray Ogre");
    s.cast(B, "Innocent Blood").pass().pass();
    s.expects(B, Reason::Sacrifice);
    assert_eq!(s.candidates(), ["Craw Wurm", "Gray Ogre"]);
    let ogre = s.permanent("B's Gray Ogre");
    s.select(&["Gray Ogre"]).expects(A, Reason::Sacrifice);
    assert_eq!(s.game.observe(A).chosen, [ogre], "A knows what B chose");
    assert_eq!(s.names(B, Zone::Battlefield).len(), 3, "not yet");
    s.select(&["Memnite"]);
    assert_eq!(s.names(A, Zone::Battlefield), ["Hill Giant"]);
    assert_eq!(s.names(B, Zone::Graveyard), ["Gray Ogre", "Innocent Blood"]);
    let gone = |b: &&Vec<Event>| b.iter().filter(|e| matches!(e, Event::Move(_))).count() == 2;
    assert_eq!(s.batches().filter(gone).count(), 1);

    // A player without creatures does as much as possible: nothing.
    let mut s = start("");
    s.cast(B, "Innocent Blood").pass().pass();
    s.expects(A, Reason::Sacrifice);
}

// [CR 701.9a, 701.9b, 101.3, 402.3, 609.3, 609.3#1]
#[test]
fn discarding() {
    let start = |hand| {
        let mut s = Scenario::new()
            .hand(A, "Mind Rot")
            .hand(B, hand)
            .battlefield(A, "3 Swamp")
            .start(A, PrecombatMain);
        s.cast_at(A, "Mind Rot", "B").pass().pass();
        s
    };
    let mut s = start("Forest; Shock; Memnite");
    s.expects(B, Reason::Discard).select(&["Memnite", "Forest"]);
    s.priority(A);
    assert_eq!(s.names(B, Zone::Hand), ["Shock"]);
    // Fewer than two: all of them, with nothing to choose.
    let mut s = start("Forest");
    s.expects(A, Reason::Priority);
    assert_eq!(s.names(B, Zone::Graveyard), ["Forest"]);
}

// Cards chosen in a hand stay face down: later players know only that a choice was
// made. Then all are discarded at once. [CR 101.4a, 701.9b]
#[test]
fn everyone_discards() {
    let mut s = Scenario::new()
        .hand(A, "Delirium Skeins; Forest; Island; Memnite; Shock")
        .hand(B, "4 Plains")
        .battlefield(A, "3 Swamp")
        .start(A, PrecombatMain);
    s.cast(A, "Delirium Skeins").pass().pass().expects(A, Reason::Discard);
    let mut other = s.clone();
    s.select(&["Forest", "Island", "Memnite"]).expects(B, Reason::Discard);
    other.select(&["Forest", "Memnite", "Shock"]);
    assert_eq!(s.game.observe(B), other.game.observe(B));
    assert_eq!(s.game.observe(A).chosen.len(), 3);
    assert_eq!(s.names(A, Zone::Hand).len(), 4, "not yet");
    s.select(&["Plains", "Plains#2", "Plains#3"]).priority(A);
    assert_eq!((s.names(A, Zone::Hand), s.names(B, Zone::Hand).len()), (vec!["Shock".into()], 1));
}

// Cards are drawn one at a time, all of the active player's first.
// [CR 121.2, 121.2c, 120.1]
#[test]
fn everyone_draws() {
    let mut s = Scenario::new()
        .hand(B, "Vision Skeins")
        .library(A, "Forest; Island; Swamp")
        .library(B, "Plains; Mountain")
        .battlefield(B, "2 Island")
        .start(A, PrecombatMain);
    s.cast(B, "Vision Skeins").resolve();
    assert_eq!(s.names(A, Zone::Hand), ["Forest", "Island"]);
    assert_eq!(s.names(B, Zone::Hand), ["Plains", "Mountain"]);
    let draws = |e: &Event| if let Event::Draw { player } = e { Some(*player) } else { None };
    let all: Vec<_> = s.batches().flatten().filter_map(draws).collect();
    assert_eq!(all, [A, A, B, B]);
}

// "Then put two cards from your hand on top of your library in any order."
// The first chosen goes there first, so it ends up below the other.
// [CR 608.2c, 608.2d, 401.4]
#[test]
fn putting_cards_back() {
    let mut s = Scenario::new()
        .hand(A, "Brainstorm; Memnite")
        .library(A, "Forest; Island; Swamp; Plains")
        .battlefield(A, "Island")
        .start(A, PrecombatMain);
    s.cast(A, "Brainstorm").pass().pass();
    s.expects(A, Reason::ChooseObjects);
    assert_eq!(s.candidates(), ["Memnite", "Forest", "Island", "Swamp"]);
    s.select(&["Memnite", "Forest"]);
    assert_eq!(s.names(A, Zone::Library), ["Plains", "Memnite", "Forest"]);
    let seen = |s: &Play, p| {
        let known = s.game.observe(p).players[0].library.clone();
        known.iter().map(|(i, c)| (*i, c.chars.name.to_string())).collect::<Vec<_>>()
    };
    assert_eq!(seen(&s, A), [(0, "Forest".into()), (1, "Memnite".into())]);
    assert!(seen(&s, B).is_empty());
}

// ---- Dividing ----

// Each target gets at least 1, decided on casting. If one becomes illegal its
// share is lost; the others get no more than before.
// [CR 601.2d, 608.2b, 608.2d]
#[test]
fn divided_damage() {
    let mut s = Scenario::new()
        .hand(A, "Arc Lightning")
        .hand(B, "Unsummon")
        .battlefield(A, "3 Mountain")
        .battlefield(B, "Island; Hill Giant; Craw Wurm; Centaur Courser")
        .start(A, PrecombatMain);
    s.begin_cast(A, "Arc Lightning");
    let Kind::Select { min, max, .. } = s.decision().kind else { panic!() };
    assert_eq!((min, max), (1, 3));
    s.target(&["Hill Giant", "Craw Wurm"]).expects(A, Reason::DivideAmongTargets);
    s.refuses(Answer::Divide(vec![3, 0]));
    s.refuses(Answer::Divide(vec![1, 1]));
    s.divide(&[("Hill Giant", 2), ("Craw Wurm", 1)]).pay();
    s.cast_at(B, "Unsummon", "Hill Giant").resolve().resolve();
    assert_eq!(s.damage("Craw Wurm"), 1);
}

// With X = 2 there can't be more than two targets, as each must get 1.
// [CR 601.2d, 107.3a, 107.3i, 115.6]
#[test]
fn dividing_x() {
    let mut s = Scenario::new()
        .hand(A, "2 Rolling Thunder")
        .battlefield(A, "8 Mountain")
        .battlefield(B, "3 Memnite")
        .start(A, PrecombatMain);
    s.begin_cast(A, "Rolling Thunder").expects(A, Reason::X);
    s.x(2);
    let Kind::Select { min, max, .. } = s.decision().kind else { panic!() };
    assert_eq!((min, max), (0, 2));
    s.target(&["Memnite", "Memnite#2"]).divide(&[("Memnite", 1), ("Memnite#2", 1)]).pay();
    s.resolve();
    assert_eq!(s.names(B, Zone::Battlefield), ["Memnite"]);
    // No targets at all: it resolves and does nothing.
    s.begin_cast(A, "Rolling Thunder").x(2).target(&[]).pay().resolve();
    assert_eq!(s.names(B, Zone::Battlefield), ["Memnite"]);
}

// ---- X ----

// [CR 107.3a, 107.3g, 202.3e, 601.2b]
#[test]
fn choosing_x() {
    let mut s =
        Scenario::new().hand(A, "Blaze").battlefield(A, "5 Mountain").start(A, PrecombatMain);
    let value = |s: &Play| {
        let id = *s.game.stack().last().unwrap();
        let x = s.game.object(id).unwrap().announced.as_ref().unwrap().x.unwrap();
        s.game.chars(id).mana_value(x as u32)
    };
    s.begin_cast(A, "Blaze");
    let Kind::Number { min, max } = s.decision().kind else { panic!() };
    assert_eq!((min, max), (0, 4), "one Mountain is needed for {{R}}");
    s.x(3).target(&["B"]).pay();
    assert_eq!(value(&s), 4);
    assert_eq!(
        s.game.battlefield().iter().filter(|o| s.game.object(**o).unwrap().tapped).count(),
        4
    );
    s.resolve();
    assert_eq!(s.life(B), 17);
}

// ---- Modes ----

fn charm() -> Play {
    Scenario::new()
        .hand(A, "Izzet Charm; Forest; Swamp")
        .library(A, "Plains; Island; Wastes")
        .battlefield(A, "Island; Mountain")
        .battlefield(B, "Memnite")
        .start(A, PrecombatMain)
}

// A mode without a legal target can't be chosen.
// [CR 700.2, 700.2a, 601.2b, 601.2c]
#[test]
fn choosing_a_mode() {
    let mut s = charm();
    s.begin_cast(A, "Izzet Charm").expects(A, Reason::Mode);
    assert_eq!(s.options(), [Choice::Mode(1), Choice::Mode(2)]);
    s.mode(1);
    assert_eq!(s.candidates(), ["Memnite"], "only the targets of this mode");
    s.target(&["Memnite"]).pay().resolve();
    assert_eq!(s.names(B, Zone::Graveyard), ["Memnite"]);
    assert_eq!(s.names(A, Zone::Hand).len(), 2, "the other modes do nothing");

    let mut s = charm();
    s.begin_cast(A, "Izzet Charm").mode(2).pay().pass().pass();
    s.expects(A, Reason::Discard);
    assert_eq!(s.candidates(), ["Forest", "Swamp", "Plains", "Island"], "after drawing two");
}

// Two different modes, carried out in printed order, each with its own target.
// [CR 700.2d, 700.2, 608.2c]
#[test]
fn choosing_two_modes() {
    let mut s = Scenario::new()
        .hand(A, "Cryptic Command")
        .library(A, "Forest")
        .battlefield(A, "4 Island")
        .battlefield(B, "Hill Giant; Memnite; Mountain")
        .start(A, PrecombatMain);
    s.begin_cast(A, "Cryptic Command").mode(2);
    assert_eq!(s.options(), [Choice::Mode(1), Choice::Mode(3)]);
    s.mode(1).target(&["Hill Giant"]).pay().resolve();
    assert_eq!(s.names(B, Zone::Hand), ["Hill Giant"]);
    assert!(s.tapped("Memnite") && !s.tapped("Mountain"));
    let kind = |e: &Event| match e {
        Event::Tap { obj, .. } if s.name(*obj) == "Memnite" => Some("tap"),
        Event::Move(m) if m.to == Zone::Hand => Some("return"),
        _ => None,
    };
    let order: Vec<_> = s.batches().flatten().filter_map(kind).collect();
    assert_eq!(order, ["return", "tap"]);
}

// The same mode may be chosen three times, with the same target or not.
// [CR 700.2d, 115.3]
#[test]
fn repeating_a_mode() {
    let mut s = Scenario::new()
        .hand(A, "Mystic Confluence")
        .library(A, "3 Forest")
        .battlefield(A, "5 Island")
        .battlefield(B, "Hill Giant")
        .start(A, PrecombatMain);
    s.begin_cast(A, "Mystic Confluence").mode(1).mode(2).mode(1);
    s.target(&["Hill Giant"]).target(&["Hill Giant"]).pay().resolve();
    assert_eq!(s.names(B, Zone::Hand), ["Hill Giant"]);
    assert_eq!(s.names(A, Zone::Hand), ["Forest"]);
}

// "Choose one or both". [CR 700.2, 601.2b]
#[test]
fn one_or_both_modes() {
    let mut s = Scenario::new()
        .hand(A, "2 Fissure Vent")
        .battlefield(A, "9 Mountain; Mountain")
        .battlefield(B, "Sol Ring; City of Brass; Manalith; Mountain")
        .start(A, PrecombatMain);
    s.begin_cast(A, "Fissure Vent").mode(0);
    assert_eq!(s.options(), [Choice::Mode(1), Choice::Done]);
    s.choose(Choice::Done).target(&["Manalith"]).pay().resolve();
    s.begin_cast(A, "Fissure Vent").mode(1).mode(0).target(&["Sol Ring"]);
    assert_eq!(s.candidates(), ["City of Brass"], "the only nonbasic land");
    s.target(&["City of Brass"]).pay().resolve();
    assert_eq!(s.names(B, Zone::Battlefield), ["Mountain"]);
}

// ---- "Unless" ----

// [CR 118.12, 118.12a, 608.2g]
#[test]
fn counter_unless_they_pay() {
    let start = |lands: &str| {
        let mut s = Scenario::new()
            .hand(A, "Memnite")
            .hand(B, "Mana Leak")
            .battlefield(A, lands)
            .battlefield(B, "2 Island")
            .start(A, PrecombatMain);
        s.cast(A, "Memnite").cast_at(B, "Mana Leak", "Memnite").pass().pass();
        s
    };
    let mut s = start("3 Forest");
    s.yes_no(A, Reason::MayPay, true).expects(A, Reason::ManaAbilities);
    s.pay().resolve();
    assert_eq!(s.names(A, Zone::Battlefield).last().unwrap(), "Memnite");

    let mut s = start("3 Forest");
    s.yes_no(A, Reason::MayPay, false);
    assert_eq!(s.names(A, Zone::Graveyard), ["Memnite"]);

    // Two lands are not enough, so there is no choice.
    let s = start("2 Forest");
    assert_eq!(s.names(A, Zone::Graveyard), ["Memnite"]);
}

// X in what they have to pay is the value chosen for Clash of Wills.
// [CR 107.3a, 107.3i, 118.12a]
#[test]
fn counter_unless_they_pay_x() {
    let mut s = Scenario::new()
        .hand(A, "Memnite")
        .hand(B, "Clash of Wills")
        .battlefield(A, "3 Forest")
        .battlefield(B, "3 Island")
        .start(A, PrecombatMain);
    s.cast(A, "Memnite").begin_cast(B, "Clash of Wills").x(2).target(&["Memnite"]).pay();
    s.pass().pass().yes_no(A, Reason::MayPay, true).pay();
    assert_eq!(
        s.game.battlefield().iter().filter(|o| s.game.object(**o).unwrap().tapped).count(),
        5
    );
    assert_eq!(s.stack(), ["Memnite"]);
}

// ---- Copies and changing targets ----

fn forked() -> Play {
    let mut s = Scenario::new()
        .hand(A, "Lightning Bolt; Arc Lightning")
        .hand(B, "Twincast; Redirect; Deflection; Counterspell")
        .battlefield(A, "9 Mountain; Hill Giant")
        .battlefield(B, "8 Island; Craw Wurm")
        .start(A, PrecombatMain);
    s.cast_at(A, "Lightning Bolt", "B");
    s
}

// The copy is put on the stack, not cast; its new controller chooses its targets
// and it is not a card, so it goes nowhere afterwards.
// [CR 707.10, 707.10a, 707.10c, 707.10#1, 704.5e, 115.7d, 112.1a]
#[test]
fn copying_a_spell() {
    let mut s = forked();
    s.cast_at(B, "Twincast", "Lightning Bolt").pass().pass();
    s.expects(B, Reason::NewTargets);
    assert_eq!(s.candidates(), ["A", "B", "Hill Giant", "Craw Wurm"]);
    assert_eq!(s.stack().len(), 2, "the copy isn't on the stack yet");
    s.target(&["Hill Giant"]);
    assert_eq!(s.stack(), ["Lightning Bolt", "Lightning Bolt"]);
    let top = s.game.object(s.game.stack()[1]).unwrap();
    assert_eq!((top.owner, top.controller), (B, Some(B)));
    let casts = |e: &&Event| matches!(e, Event::SpellCast { .. });
    assert_eq!(s.batches().flatten().filter(casts).count(), 2);
    s.resolve();
    assert_eq!(s.names(A, Zone::Graveyard), ["Hill Giant"]);
    assert_eq!(s.life(B), 20);
    s.resolve();
    assert_eq!(s.life(B), 17, "the original is unaffected");
    assert_eq!(s.names(B, Zone::Graveyard), ["Twincast"]);
}

// A copy keeps the division and the number of targets. [CR 115.7f, 707.10, 601.2d]
#[test]
fn a_copy_keeps_the_division() {
    let mut s = Scenario::new()
        .hand(A, "Arc Lightning")
        .hand(B, "Twincast")
        .battlefield(A, "3 Mountain; Hill Giant; Craw Wurm")
        .battlefield(B, "2 Island; Centaur Courser")
        .start(A, PrecombatMain);
    s.begin_cast(A, "Arc Lightning").target(&["B", "Centaur Courser"]);
    s.divide(&[("B", 1), ("Centaur Courser", 2)]).pay();
    s.cast_at(B, "Twincast", "Arc Lightning").pass().pass();
    let Kind::Select { min, max, ordered, .. } = s.decision().kind else { panic!() };
    assert_eq!((min, max, ordered), (2, 2, true));
    s.target(&["Craw Wurm", "Hill Giant"]).resolve();
    assert_eq!((s.damage("Craw Wurm"), s.damage("Hill Giant")), (1, 2));
}

// "Change the target": it has to be a different one. [CR 115.7a, 115.7]
#[test]
fn changing_the_target() {
    let mut s = forked();
    s.cast_at(B, "Deflection", "Lightning Bolt").pass().pass();
    assert_eq!(s.candidates(), ["A", "Hill Giant", "Craw Wurm"]);
    s.target(&["A"]).resolve();
    assert_eq!((s.life(A), s.life(B)), (17, 20));
}

// "Choose new targets": they may stay as they are. [CR 115.7d]
#[test]
fn keeping_the_target() {
    let mut s = forked();
    s.cast_at(B, "Redirect", "Lightning Bolt").pass().pass();
    s.target(&["B"]).resolve();
    assert_eq!(s.life(B), 17);
}

// If the only other target is not legal, nothing changes. [CR 115.7a]
#[test]
fn no_other_legal_target() {
    let mut s = Scenario::new()
        .hand(A, "Murder")
        .hand(B, "Deflection")
        .battlefield(A, "3 Swamp")
        .battlefield(B, "4 Island; Hill Giant")
        .start(A, PrecombatMain);
    s.cast_at(A, "Murder", "Hill Giant").cast_at(B, "Deflection", "Murder").resolve();
    assert_eq!(s.stack(), ["Murder"]);
    s.resolve();
    assert_eq!(s.names(B, Zone::Graveyard), ["Deflection", "Hill Giant"]);
}

// Only the final set of targets counts, so two targets can be exchanged.
// [CR 115.7e, 115.7e#1]
#[test]
fn exchanging_two_targets() {
    let mut s = Scenario::new()
        .hand(A, "Arc Trail; Redirect")
        .battlefield(A, "2 Mountain; 2 Island")
        .battlefield(B, "Runeclaw Bear; Llanowar Elves")
        .start(A, PrecombatMain);
    s.begin_cast(A, "Arc Trail").target(&["Runeclaw Bear"]).target(&["Llanowar Elves"]).pay();
    s.cast_at(A, "Redirect", "Arc Trail").pass().pass();
    s.target(&["Llanowar Elves"]).target(&["Runeclaw Bear"]).resolve();
    assert_eq!(s.names(B, Zone::Graveyard), ["Llanowar Elves"]);
    assert_eq!(s.damage("Runeclaw Bear"), 1);
}

// Countering the Deflection's target leaves Deflection without one.
// [CR 115.9a]
#[test]
fn a_single_target() {
    let mut s = Scenario::new()
        .hand(A, "Arc Trail")
        .hand(B, "Deflection; Redirect")
        .battlefield(A, "2 Mountain; Memnite")
        .battlefield(B, "4 Island")
        .start(A, PrecombatMain);
    s.begin_cast(A, "Arc Trail").target(&["A"]).target(&["B"]).pay().priority(B);
    assert!(!s.offers("Deflection"), "Arc Trail has two targets");
    assert!(s.offers("Redirect"));
}

// "Change a target": any one of them, if the new target is legal for it.
// [CR 115.7b, 115.7e, 118.13]
#[test]
fn changing_one_of_several_targets() {
    let start = || {
        let mut s = Scenario::new()
            .hand(A, "Arc Trail")
            .battlefield(A, "2 Mountain")
            .battlefield(B, "Spellskite; Hill Giant; Craw Wurm")
            .start(A, PrecombatMain);
        s.begin_cast(A, "Arc Trail");
        s
    };
    let skite = |s: &mut Play| {
        s.pay().priority(B).activate("Spellskite").target(&["Arc Trail"]);
        assert_eq!(s.life(B), 18, "there is no blue mana");
        s.pass().pass();
    };
    let mut s = start();
    s.target(&["Hill Giant"]).target(&["Craw Wurm"]);
    skite(&mut s);
    s.expects(B, Reason::WhichTarget);
    let now = s.game.abilities_behind(B).targets;
    let now: Vec<_> = now.iter().map(|e| s.name(e.object().unwrap())).collect();
    assert_eq!(now, ["Hill Giant", "Craw Wurm"], "in the order of the choices");
    assert!(s.game.abilities_behind(A).targets.is_empty());
    s.choose(Choice::ChangeTarget { part: 0, target: 1, nth: 0 }).resolve();
    assert_eq!((s.damage("Hill Giant"), s.damage("Spellskite"), s.damage("Craw Wurm")), (2, 1, 0));

    // It says "any other target", so Spellskite can't become the first target too.
    let mut s = start();
    s.target(&["Hill Giant"]).target(&["Spellskite"]);
    skite(&mut s);
    s.expects(A, Reason::Priority).resolve();
    assert_eq!((s.damage("Hill Giant"), s.damage("Spellskite")), (2, 1));
}

// Nothing changes if the new target isn't legal. [CR 115.7b, 115.7a]
#[test]
fn a_target_that_cannot_be_changed_to_that() {
    let mut s = Scenario::new()
        .hand(A, "Lava Spike")
        .battlefield(A, "Mountain")
        .battlefield(B, "Spellskite")
        .start(A, PrecombatMain);
    s.cast_at(A, "Lava Spike", "B");
    s.priority(B).activate("Spellskite").target(&["Lava Spike"]);
    s.resolve().resolve();
    assert_eq!(s.life(B), 15);
}

// A copy uses the objects used to pay for the original. [CR 707.10, 707.10#2]
#[test]
fn a_copy_refers_to_what_was_sacrificed() {
    let mut s = Scenario::new()
        .hand(A, "Fling")
        .hand(B, "Twincast")
        .battlefield(A, "2 Mountain; Hill Giant")
        .battlefield(B, "2 Island")
        .start(A, PrecombatMain);
    s.cast_at(A, "Fling", "B");
    s.cast_at(B, "Twincast", "Fling").pass().pass();
    s.target(&["A"]).resolve();
    assert_eq!(s.life(A), 17);
}

// Mana isn't an object, so none was spent on a copy. X is copied, though.
// [CR 707.10, 707.10#3, 107.3]
#[test]
fn a_copy_had_no_mana_spent_on_it() {
    let mut s = Scenario::new()
        .hand(A, "Dawnglow Infusion")
        .hand(B, "Twincast")
        .battlefield(A, "2 Forest; Plains")
        .battlefield(B, "2 Island")
        .start(A, PrecombatMain);
    s.begin_cast(A, "Dawnglow Infusion").x(2).choose(Choice::PayMana(ManaType::Green)).pay();
    s.cast_at(B, "Twincast", "Dawnglow Infusion").resolve();
    assert_eq!(s.stack().len(), 2);
    s.resolve();
    assert_eq!((s.life(A), s.life(B)), (20, 20));
    s.resolve();
    // Both {G} and {W} were spent on the original: the white one for X.
    assert_eq!(s.life(A), 24);
}

// Being black as well doesn't matter. [CR 608.2j, 105.2]
#[test]
fn destroying_all_white_creatures() {
    let mut s = Scenario::new()
        .hand(A, "Virtue's Ruin")
        .battlefield(A, "3 Swamp; Isshin, Two Heavens as One")
        .battlefield(B, "Soul Warden; Mayhem Devil; Memnite")
        .start(A, PrecombatMain);
    s.cast_and_resolve(A, "Virtue's Ruin");
    assert_eq!(s.names(B, Zone::Battlefield), ["Mayhem Devil", "Memnite"]);
    assert!(s.names(A, Zone::Graveyard).contains(&"Isshin, Two Heavens as One".into()));
}
