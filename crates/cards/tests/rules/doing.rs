//! Keyword actions with code of their own. CR 701.

use Step::*;
use mtg_cards::scenario::*;
use mtg_engine::types::{CounterKind, ManaType};

const CARDS: &str = r#"[
  (name: "Weaken", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [
      Lasting(what: Target(0), does: [Boost(power: N(-5), toughness: N(0))])])]),
  (name: "Double", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [
      Lasting(what: Target(0), does: [Multiply(power: 2, toughness: 2)])])]),
  (name: "Triple", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [
      Lasting(what: Target(0), does: [Multiply(power: 3, toughness: 3)])])]),
  (name: "Fight Yourself", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [Fight(Target(0), Target(0))])]),
  (name: "Kill", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [])], effects: [Destroy(Target(0))])]),
  (name: "Animate", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Land)])], effects: [
      Lasting(what: Target(0), does: [
        CardTypes(types: [Creature], keep: true), Base(power: N(3), toughness: N(3))])])]),
  (name: "No Longer Creatures", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [
      Lasting(what: Target(0), does: [CardTypes(types: [Artifact])])])]),
  (name: "Swap", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [ExchangeCards(
      what: All([In(Exile), OwnedBy(Players)]), from: Exile,
      with: All([In(Hand), OwnedBy(You)]), in_zone: Hand)])]),
  (name: "Goad", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [
      Lasting(what: Target(0), does: [Goaded], until: NextTurn(You))])]),
  (name: "Watcher", types: [Enchantment], abilities: [
    Triggered(when: Searches(who: Players), body: (effects: [GainLife(who: You, amount: N(1))]))]),
]"#;

fn scene(a: [&str; 3], b: [&str; 3]) -> Scenario {
    Scenario::new()
        .define(CARDS)
        .battlefield(A, a[0])
        .hand(A, a[1])
        .library(A, a[2])
        .battlefield(B, b[0])
        .hand(B, b[1])
        .library(B, b[2])
}
fn play(a: [&str; 3], b: [&str; 3]) -> Play {
    scene(a, b).start(A, PrecombatMain)
}
const NOBODY: [&str; 3] = ["", "", "Forest"];

fn size(s: &Play, name: &str) -> (i32, i32) {
    let c = s.game.chars(s.permanent(name));
    (c.power.unwrap(), c.toughness.unwrap())
}
fn sorted(mut v: Vec<String>) -> Vec<String> {
    v.sort();
    v
}

// ---- Double and triple ----

// +X/+0, where X is its power on resolution. [CR 701.10a, 701.10b]
#[test]
fn unleash_fury() {
    let mut s = play(["2 Mountain; Forest; Hill Giant", "Unleash Fury; Giant Growth", ""], NOBODY);
    s.cast_at(A, "Unleash Fury", "Hill Giant").resolve();
    assert_eq!(size(&s, "Hill Giant"), (6, 3));
    s.cast_at(A, "Giant Growth", "Hill Giant").resolve();
    assert_eq!(size(&s, "Hill Giant"), (9, 6), "not doubled again");
    s.to_turn(B, PrecombatMain);
    assert_eq!(size(&s, "Hill Giant"), (3, 3));
}
// [CR 701.10b, 701.10c]
#[test]
fn doubling_less_than_nothing() {
    let mut s = play(["Hill Giant", "Weaken; Double", ""], NOBODY);
    s.cast_at(A, "Weaken", "Hill Giant").resolve();
    s.cast_at(A, "Double", "Hill Giant").resolve();
    assert_eq!(size(&s, "Hill Giant"), (-4, 6));
}
#[test]
fn choose_your_weapon() {
    let mut s = play(["3 Forest; Craw Wurm", "Choose Your Weapon", ""], NOBODY);
    s.begin_cast(A, "Choose Your Weapon").mode(0).target(&["Craw Wurm"]).pay().resolve();
    assert_eq!(size(&s, "Craw Wurm"), (12, 8));
    let mut s = play(["3 Forest", "Choose Your Weapon", ""], ["Wind Drake", "", "Forest"]);
    s.begin_cast(A, "Choose Your Weapon").mode(1).target(&["Wind Drake"]).pay().resolve();
    assert_eq!(s.names(B, Zone::Graveyard), ["Wind Drake"]);
}
// [CR 701.11a, 701.11b, 701.11c]
#[test]
fn tripling() {
    let mut s = play(["Hill Giant; Craw Wurm", "Weaken; 2 Triple", ""], NOBODY);
    s.cast_at(A, "Triple", "Craw Wurm").resolve();
    assert_eq!(size(&s, "Craw Wurm"), (18, 12));
    s.cast_at(A, "Weaken", "Hill Giant").resolve();
    s.cast_at(A, "Triple", "Hill Giant").resolve();
    assert_eq!(size(&s, "Hill Giant"), (-6, 9));
}
// As gaining or losing life. [CR 701.10d]
#[test]
fn beacon_of_immortality() {
    let mut s = scene(["6 Plains", "Beacon of Immortality", "Memnite"], NOBODY)
        .life(A, 13)
        .start(A, PrecombatMain);
    s.cast_at(A, "Beacon of Immortality", "A").resolve();
    assert_eq!((s.life(A), s.names(A, Zone::Library).len()), (26, 2));
    assert!(s.batches().flatten().any(|e| matches!(e, Event::GainLife { amount: 13, .. })));
    let mut s = scene(["6 Plains; Platinum Angel", "Beacon of Immortality", ""], NOBODY)
        .life(A, -4)
        .start(A, PrecombatMain);
    s.cast_at(A, "Beacon of Immortality", "A").resolve();
    assert_eq!(s.life(A), -8);
}
// [CR 701.10e]
#[test]
fn vorel() {
    let mut s = play(
        ["Vorel of the Hull Clade; Forest; Island; Hill Giant (3 +1/+1, 1 charge)", "", ""],
        NOBODY,
    );
    s.activate("Vorel of the Hull Clade").target(&["Hill Giant"]).pay().resolve();
    let on = &s.game.object(s.permanent("Hill Giant")).unwrap().counters;
    let of = |k| on.get(&CounterKind::new(k)).copied();
    assert_eq!((of("+1/+1"), of("charge")), (Some(6), Some(2)));
}
// It is a mana ability. [CR 701.10f, 605.1a]
#[test]
fn doubling_cube() {
    let mut s = play(["Doubling Cube; 3 Forest; Island; 2 Mountain", "", ""], NOBODY);
    for land in ["Forest#1", "Forest#2", "Forest#3", "Island", "Mountain#1", "Mountain#2"] {
        s.activate(land);
    }
    s.activate("Doubling Cube");
    while s.decision().reason != Reason::Priority {
        // Three of the six are paid; keep the red mana.
        let options = s.options();
        let keep = |c: &&Choice| !matches!(c, Choice::Spend { kind: ManaType::Red, .. });
        let c = *options.iter().find(keep).unwrap();
        s.choose(c);
    }
    let red = s.mana(A).iter().filter(|m| **m == ManaType::Red).count();
    assert_eq!((red, s.mana(A).len(), s.stack().len()), (4, 6, 0));
}
// [CR 701.10g]
#[test]
fn furnace_of_rath() {
    let mut s = play(["Furnace of Rath; Mountain", "Shock", ""], NOBODY);
    s.cast_at(A, "Shock", "B").resolve();
    assert_eq!(s.life(B), 16);
}

// ---- Exchange ----

// Even with an empty zone. The cards aren't discarded. [CR 701.12d, 701.12f]
#[test]
fn harness_infinity() {
    for (hand, graveyard) in [("Memnite; Shock", "Opt"), ("", "Opt; Shock"), ("Memnite", "")] {
        let mut s = scene(["Swamp; 3 Forest; 3 Swamp", "Harness Infinity", ""], NOBODY)
            .hand(A, hand)
            .graveyard(A, graveyard)
            .start(A, PrecombatMain);
        let before = |z| {
            let all = sorted(s.names(A, z));
            all.into_iter().filter(|n| n != "Harness Infinity").collect::<Vec<_>>()
        };
        let (h, g) = (before(Zone::Hand), before(Zone::Graveyard));
        s.cast(A, "Harness Infinity").pay().pass().pass();
        while s.decision().reason == Reason::GraveyardOrder {
            let Kind::Select { from, .. } = s.decision().kind.clone() else { panic!() };
            s.answer(Answer::Select(from));
        }
        assert_eq!((sorted(s.names(A, Zone::Hand)), sorted(s.names(A, Zone::Graveyard))), (g, h));
        assert_eq!(s.names(A, Zone::Exile), ["Harness Infinity"]);
    }
}
#[test]
fn morality_shift() {
    let mut s = scene(["7 Swamp", "Morality Shift", "Memnite"], NOBODY)
        .graveyard(A, "Opt; Shock")
        .start(A, PrecombatMain);
    s.cast_and_resolve(A, "Morality Shift");
    assert_eq!(sorted(s.names(A, Zone::Library)), ["Opt", "Shock"]);
    assert_eq!(sorted(s.names(A, Zone::Graveyard)), ["Memnite", "Morality Shift"]);
}
// All the cards have to have the same owner. [CR 701.12d]
#[test]
fn cards_of_two_players() {
    let swap = |b| {
        let mut s = scene(["", "Swap; Memnite", ""], NOBODY)
            .exile(A, "Opt")
            .exile(B, b)
            .start(A, PrecombatMain);
        s.cast_and_resolve(A, "Swap");
        s.names(A, Zone::Hand)
    };
    assert_eq!((swap(""), swap("Shock")), (vec!["Opt".into()], vec!["Memnite".into()]));
}
// [CR 701.12g, 119.7, 119.8, 613.4b]
#[test]
fn tree_of_perdition() {
    let start = || {
        let mut s = scene(["Tree of Perdition", "", ""], NOBODY).life(B, 7).start(A, PrecombatMain);
        s.activate("Tree of Perdition").target(&["B"]);
        s
    };
    let mut s = start();
    s.resolve();
    assert_eq!((s.life(B), size(&s, "Tree of Perdition")), (13, (0, 7)));
    // B can't gain life, so nothing is exchanged.
    let mut s = scene(["Tree of Perdition", "", ""], NOBODY)
        .define(r#"[(name: "No Gain", types: [Enchantment], abilities: [Cant(what: GainLife(Players))])]"#)
        .battlefield(A, "No Gain")
        .life(B, 7)
        .start(A, PrecombatMain);
    s.activate("Tree of Perdition").target(&["B"]).resolve();
    assert_eq!((s.life(B), size(&s, "Tree of Perdition")), (7, (0, 13)));
}

// ---- Fight ----

// Each deals damage equal to its power, all of it at once and not as combat damage.
// [CR 701.14a, 701.14d]
#[test]
fn prey_upon() {
    let mut s = play(["Forest; Hill Giant", "Prey Upon", ""], ["Gray Ogre", "", "Forest"]);
    s.begin_cast(A, "Prey Upon").target(&["Hill Giant"]).target(&["Gray Ogre"]).pay().resolve();
    assert_eq!((s.damage("Hill Giant"), s.names(B, Zone::Graveyard).len()), (2, 1));
    let hits = |b: &&Vec<Event>| {
        b.iter().filter(|e| matches!(e, Event::Damage { combat: false, .. })).count() == 2
    };
    assert_eq!(s.batches().filter(hits).count(), 1);
}
// [CR 701.14b]
#[test]
fn nobody_to_fight() {
    for spell in ["Kill", "No Longer Creatures"] {
        for gone in ["Hill Giant", "Gray Ogre"] {
            let mut s =
                play(["Forest; Hill Giant", "Prey Upon", ""], ["Gray Ogre", spell, "Forest"]);
            s.begin_cast(A, "Prey Upon").target(&["Hill Giant"]).target(&["Gray Ogre"]).pay();
            s.cast_at(B, spell, gone).resolve();
            s.resolve();
            assert!(!s.batches().flatten().any(|e| matches!(e, Event::Damage { .. })));
        }
    }
}
// [CR 701.14c]
#[test]
fn fighting_itself() {
    let mut s = play(["Craw Wurm; Hill Giant (3 +1/+1)", "Fight Yourself", ""], NOBODY);
    s.cast_at(A, "Fight Yourself", "Hill Giant").resolve();
    let amount = s.batches().flatten().find_map(|e| match e {
        Event::Damage { amount, .. } => Some(*amount),
        _ => None,
    });
    assert_eq!(amount, Some(12));
}
#[test]
fn foe_razer_regent() {
    let mut s = play(["7 Forest", "Foe-Razer Regent", ""], ["Gray Ogre", "", "Forest"]);
    s.cast(A, "Foe-Razer Regent").pay().resolve().target(&["Gray Ogre"]).pass().pass();
    s.yes_no(A, Reason::May, true);
    assert_eq!(s.stack(), ["Foe-Razer Regent ability"]);
    s.resolve().to(End).resolve();
    assert_eq!(size(&s, "Foe-Razer Regent"), (6, 7));
}

// ---- Goad ----

// Until the next turn of the player who goaded it. [CR 701.15a, 701.15b, 500.4]
#[test]
fn jeering_homunculus() {
    let mut s =
        play(["2 Island", "Jeering Homunculus", "4 Forest"], ["Hill Giant", "", "4 Forest"]);
    s.cast(A, "Jeering Homunculus").pay().resolve().target(&["Hill Giant"]).pass().pass();
    s.yes_no(A, Reason::May, true);
    s.to_turn(B, DeclareAttackers);
    s.refuses(Answer::Attack(vec![]));
    s.attack(&["Hill Giant"]);
    s.to_turn(A, PrecombatMain);
    s.to_turn(B, DeclareAttackers).attack(&[]);
}
// Goading twice doesn't matter, for this player: there is a requirement to attack, and one to
// attack somebody else. The designation isn't an ability, and copies don't have it.
// [CR 701.15b, 701.15d, 707.2]
#[test]
fn goaded_twice() {
    let mut s = play(["", "2 Goad", "4 Forest"], ["Hill Giant", "", "4 Forest"]);
    s.cast_at(A, "Goad", "Hill Giant").resolve();
    let once = s.game.chars(s.permanent("Hill Giant")).clone();
    s.cast_at(A, "Goad", "Hill Giant").resolve();
    assert_eq!(*s.game.chars(s.permanent("Hill Giant")), once);
    assert!(once.goaded_by.contains(A) && !once.goaded_by.contains(B));
    assert!(once.abilities.is_empty());
}
// B's creature has to attack somebody other than B as well, and attacking a planeswalker of
// A's is not that. [CR 701.15b, 701.15c]
#[test]
fn goaded_by_both() {
    let start = |by_b| {
        let mut s = play(
            ["Chandra Nalaar (3 loyalty)", "Goad", "4 Forest"],
            ["Hill Giant", "Goad", "4 Forest"],
        );
        s.cast_at(A, "Goad", "Hill Giant").resolve();
        s.to_turn(B, PrecombatMain);
        if by_b {
            s.cast_at(B, "Goad", "Hill Giant").resolve();
        }
        let by = s.game.chars(s.permanent("Hill Giant")).goaded_by;
        assert_eq!((by.contains(A), by.contains(B)), (true, by_b));
        s.to(DeclareAttackers).refuses(Answer::Attack(vec![]));
        s
    };
    let (giant, chandra) = {
        let s = start(false);
        (s.permanent("Hill Giant"), s.permanent("Chandra Nalaar"))
    };
    let at_her = || Answer::Attack(vec![(giant, chandra.into())]);
    start(false).answer(at_her());
    start(true).refuses(at_her()).attack(&["Hill Giant"]);
}
#[test]
fn bothersome_quasit() {
    let mut s = play(
        ["Bothersome Quasit; Mountain; Hill Giant", "Shock", "4 Forest"],
        ["Gray Ogre; Craw Wurm", "", "Forest"],
    );
    s.cast_at(A, "Shock", "B").target(&["Craw Wurm"]).resolve().resolve();
    s.to(DeclareAttackers).attack(&["Hill Giant"]).to(DeclareBlockers);
    assert_eq!((s.can_block("Craw Wurm").len(), s.can_block("Gray Ogre").len()), (0, 1));
}

// ---- Mill ----

// [CR 701.17c]
#[test]
fn seed_of_hope() {
    let mut s = play(["Forest", "Seed of Hope", "Memnite; Shock; Opt"], NOBODY);
    s.cast(A, "Seed of Hope").pay().pass().pass();
    while s.decision().reason == Reason::GraveyardOrder {
        s.select(&["Memnite", "Shock"]);
    }
    s.expects(A, Reason::ChooseObjects);
    assert_eq!(s.candidates(), ["Memnite"]);
    s.select(&["Memnite"]);
    assert_eq!((s.names(A, Zone::Hand), s.life(A)), (vec!["Memnite".to_string()], 22));
}
// "The milled card" is then two cards, and the answer is the sum. [CR 701.17d, 701.17c]
#[test]
fn mindshrieker_and_bruvac() {
    let mill = |mine: &str| {
        let mine = format!("Mindshrieker; 2 Island; {mine}");
        let mut s = play([&mine, "", ""], ["", "", "Hill Giant; Gray Ogre; Forest"]);
        s.activate("Mindshrieker").target(&["B"]).pay().pass().pass();
        if s.decision().reason == Reason::GraveyardOrder {
            s.select(&["Hill Giant", "Gray Ogre"]);
        }
        (size(&s, "Mindshrieker"), s.names(B, Zone::Graveyard).len())
    };
    assert_eq!(mill(""), ((5, 5), 1));
    assert_eq!(mill("Bruvac the Grandiloquent"), ((8, 8), 2));
}
// If nobody can see where it went, its mana value isn't known. [CR 701.17c]
#[test]
fn milled_but_exiled() {
    let mut s = play(["Mindshrieker; 2 Island", "", ""], ["Leyline of the Void", "", "Hill Giant"]);
    s.activate("Mindshrieker").target(&["A"]).pay().resolve();
    let mut s =
        play(["Mindshrieker; 2 Island; Leyline of the Void", "", ""], ["", "", "Hill Giant"]);
    s.activate("Mindshrieker").target(&["B"]).pay().resolve();
    assert_eq!(size(&s, "Mindshrieker"), (5, 5), "exile is public");
}

// ---- Search ----

// Only the top four cards, but it is a search of the library, and all of it is shuffled.
// [CR 701.23f, 701.23h]
#[test]
fn aven_mindcensor() {
    let search = |theirs: &str| {
        let mut s = play(
            ["Krosan Verge; 2 Island; Watcher", "", "2 Memnite; Forest; Opt; Plains; Forest"],
            [theirs, "", "Forest"],
        );
        s.activate("Krosan Verge").pay();
        s.pass().pass().expects(A, Reason::Search);
        s
    };
    let mut s = search("Aven Mindcensor");
    assert_eq!(s.candidates(), ["Forest"]);
    s.select(&["Forest"]).resolve();
    assert_eq!((s.names(A, Zone::Library).len(), s.life(A)), (5, 21));
    assert!(s.tapped("Forest"));
    let shuffles = s.batches().flatten().filter(|e| matches!(e, Event::Shuffle { .. })).count();
    assert_eq!(shuffles, 1);
    // Two cards in one search, so the ability triggers once.
    let mut s = search("");
    s.select(&["Forest#1"]).expects(A, Reason::Search).select(&["Plains"]).resolve();
    assert_eq!((s.names(A, Zone::Library).len(), s.life(A)), (4, 21));
}

// [CR 701.23f#1]
#[test]
fn veteran_explorer() {
    let mut s = play(
        ["Veteran Explorer; Aven Mindcensor", "Kill", "4 Opt; 2 Forest"],
        ["", "", "Forest; 3 Opt; Island"],
    );
    s.cast_at(A, "Kill", "Veteran Explorer").resolve().pass().pass();
    s.yes_no(A, Reason::May, true).yes_no(B, Reason::May, true);
    s.expects(A, Reason::Search).select(&["Forest#1", "Forest#2"]);
    s.expects(B, Reason::Search);
    assert_eq!(s.candidates(), ["Forest"]);
    s.select(&["Forest"]);
    assert_eq!((s.names(B, Zone::Library).len(), s.names(B, Zone::Battlefield).len()), (4, 1));
    let shuffled = |p| {
        let is = |e: &&Event| matches!(e, Event::Shuffle { player, .. } if *player == p);
        s.batches().flatten().filter(is).count()
    };
    assert_eq!((shuffled(A), shuffled(B)), (1, 1));
}

// ---- Behold ----

// A permanent, or a card in hand, which is revealed. It only matters that it was one then.
// [CR 701.4a, 701.4b, 701.20c]
#[test]
fn osseous_exhale() {
    let attacked = |field: &str, hand: &str| {
        let field = format!("2 Plains; {field}");
        let hand = format!("Osseous Exhale; Memnite; {hand}");
        let mut s = scene(["Hill Giant", "Kill", "Forest"], [&field, &hand, "Forest"])
            .start(A, PrecombatMain);
        s.to(DeclareAttackers).attack(&["Hill Giant"]).pass();
        s.begin_cast(B, "Osseous Exhale");
        s
    };
    for (field, hand) in [("Flameblast Dragon", ""), ("", "Flameblast Dragon")] {
        let mut s = attacked(field, hand);
        s.expects(B, Reason::OptionalCosts)
            .choose(Choice::OptionalCost(0))
            .target(&["Hill Giant"])
            .pay();
        let seen = s.game.observe(A).players[1].hand.len();
        assert_eq!(seen, usize::from(field.is_empty()), "revealed");
        if hand.is_empty() {
            s.pass().cast_at(A, "Kill", "Flameblast Dragon").resolve();
        }
        s.resolve();
        assert_eq!(
            (s.life(B), s.names(A, Zone::Graveyard).contains(&"Hill Giant".into())),
            (22, true)
        );
    }
    let mut s = attacked("", "");
    s.target(&["Hill Giant"]).pay().resolve();
    assert_eq!(s.life(B), 20, "there is no Dragon");
}

// ---- Discarding, creating, destroying, tapping ----

// [CR 701.9b]
#[test]
fn hymn_to_tourach() {
    let discard = |seed| {
        let mut s = Scenario::with(|c| c.seed = seed)
            .hand(A, "Hymn to Tourach")
            .battlefield(A, "2 Swamp")
            .hand(B, "Memnite; Shock; Opt")
            .start(A, PrecombatMain);
        s.cast_at(A, "Hymn to Tourach", "B").pass().pass();
        // The owner orders the cards, but doesn't choose them. (CR 404.3)
        s.expects(B, Reason::GraveyardOrder);
        let Kind::Select { from, .. } = s.decision().kind.clone() else { panic!() };
        s.answer(Answer::Select(from)).priority(A);
        s.names(B, Zone::Hand)
    };
    let mut left: Vec<_> = (0..30).map(discard).collect();
    left.sort();
    left.dedup();
    assert_eq!(left, [["Memnite"], ["Opt"], ["Shock"]]);
}
// Another player chooses. [CR 701.9b]
#[test]
fn coercion() {
    let mut s = play(["3 Swamp", "Coercion", ""], ["", "Memnite; Shock", "Forest"]);
    s.cast_at(A, "Coercion", "B").pass().pass().expects(A, Reason::ChooseObjects);
    s.select(&["Shock"]);
    assert_eq!(
        (s.names(B, Zone::Hand), s.names(B, Zone::Graveyard)),
        (vec!["Memnite".to_string()], vec!["Shock".to_string()],)
    );
}
// If there was nothing to choose, there is no name to look for. [CR 701.23c, 701.23c#1]
#[test]
fn lobotomy() {
    let start = |hand| {
        let mut s =
            play(["Island; 3 Swamp", "Lobotomy", ""], ["", hand, "Memnite; Shock; Memnite"]);
        s.cast_at(A, "Lobotomy", "B").pass().pass();
        s
    };
    let mut s = start("Memnite; Forest");
    s.expects(A, Reason::ChooseObjects);
    assert_eq!(s.candidates(), ["Memnite"], "not a basic land");
    s.select(&["Memnite"]).expects(A, Reason::Search);
    assert_eq!(s.candidates(), ["Memnite"; 3]);
    s.select(&["Memnite#1", "Memnite#2", "Memnite#3"]);
    assert_eq!(
        (s.names(B, Zone::Exile).len(), s.names(B, Zone::Library)),
        (3, vec!["Shock".into()])
    );
    let s = start("");
    let is = |e: &&Event| matches!(e, Event::Search { .. } | Event::Shuffle { .. });
    assert_eq!(s.batches().flatten().filter(is).count(), 2);
    assert!(s.names(B, Zone::Exile).is_empty());
}
// The artifact token isn't a creature token as it is created, although it enters as one.
// What applies to creatures that enter does apply to it. [CR 701.7a, 701.7b]
#[test]
fn divine_visitation() {
    let mut s =
        scene(["Divine Visitation; 4 Plains", "Raise the Alarm; Thraben Inspector", ""], NOBODY)
            .define(
                r#"[
      (name: "Animator", types: [Enchantment], abilities: [Static(
        what: [Type(Artifact)],
        does: [CardTypes(types: [Creature], keep: true), Base(power: N(2), toughness: N(2))])]),
      (name: "Slow Creatures", types: [Enchantment], abilities: [
        Replace(would: Enter(what: [Type(Creature)]), does: [Tapped])]),
    ]"#,
            )
            .battlefield(A, "Animator; Slow Creatures")
            .start(A, PrecombatMain);
    s.cast_and_resolve(A, "Raise the Alarm");
    let angels =
        |s: &Play| s.names(A, Zone::Battlefield).iter().filter(|n| *n == "Angel Token").count();
    assert_eq!((angels(&s), size(&s, "Angel Token")), (2, (4, 4)));
    s.cast_and_resolve(A, "Thraben Inspector").resolve();
    assert_eq!((angels(&s), size(&s, "Clue Token")), (2, (2, 2)));
    assert!(s.tapped("Clue Token"));
}
// Regeneration helps only against being destroyed. [CR 701.8b, 701.8c, 701.21a, 704.5f]
#[test]
fn not_destroyed() {
    let gone = |effect: &str| {
        let def = format!(
            r#"[(name: "Test", mana_cost: "{{0}}", types: [Instant], abilities: [
              Spell(targets: [(what: [Type(Creature)])], effects: [Regenerate(Target(0)), {effect}])])]"#
        );
        let mut s = Scenario::new()
            .define(&def)
            .battlefield(A, "Hill Giant")
            .hand(A, "Test")
            .start(A, PrecombatMain);
        s.cast_at(A, "Test", "Hill Giant").resolve();
        s.names(A, Zone::Graveyard).contains(&"Hill Giant".to_string())
    };
    assert!(!gone("Destroy(Target(0))"));
    assert!(!gone("Damage(to: Target(0), amount: N(3))"));
    assert!(gone("Sacrifice(who: You, what: [Type(Creature)])"));
    assert!(gone("Lasting(what: Target(0), does: [Boost(power: N(0), toughness: N(-3))])"));
}
// What is tapped already can't be tapped, nor untapped what is untapped. [CR 701.26a, 701.26b]
#[test]
fn tapped_already() {
    let defs = r#"[
      (name: "Tap All", mana_cost: "{0}", types: [Instant], abilities: [
        Spell(effects: [Tap(All([Type(Creature)]))])]),
      (name: "Untap All", mana_cost: "{0}", types: [Instant], abilities: [
        Spell(effects: [Untap(All([Type(Creature)]))])]),
    ]"#;
    for (card, name) in [("Tap All", "Hill Giant"), ("Untap All", "Gray Ogre")] {
        let mut s = Scenario::new()
            .define(defs)
            .battlefield(A, "Hill Giant; Gray Ogre (tapped)")
            .hand(A, card)
            .start(A, PrecombatMain);
        s.cast_and_resolve(A, card);
        let changed = s.batches().flatten().filter_map(|e| match e {
            Event::Tap { obj, .. } | Event::Untap { obj } => Some(s.name(*obj)),
            _ => None,
        });
        assert_eq!(changed.collect::<Vec<_>>(), [name]);
    }
}

// ---- Shuffling ----

// One is shuffled into the library while the other is put on top of it, at the same time.
// [CR 701.24g, 701.24g#1]
#[test]
fn on_top_of_a_shuffled_library() {
    let position = |seed| {
        let mut s = Scenario::with(|c| c.seed = seed)
            .define(
                r#"[(name: "All Gone", mana_cost: "{0}", types: [Sorcery], abilities: [
              Spell(effects: [Destroy(All([Not(Type(Land))]))])])]"#,
            )
            .battlefield(A, "Legacy Weapon; Gravebane Zombie")
            .hand(A, "All Gone")
            .library(A, "8 Forest")
            .start(A, PrecombatMain);
        s.cast_and_resolve(A, "All Gone");
        let library = s.names(A, Zone::Library);
        assert_eq!((library.len(), library.last().unwrap().as_str()), (10, "Gravebane Zombie"));
        library.iter().position(|n| n == "Legacy Weapon").unwrap()
    };
    let mut all: Vec<_> = (0..60).map(position).collect();
    all.sort_unstable();
    all.dedup();
    assert!(all.len() > 6, "{all:?}");
}
// Whatever is put at the bottom stays there. [CR 701.24g]
#[test]
fn at_the_bottom_of_a_shuffled_library() {
    for seed in 0..10 {
        let mut s = Scenario::with(|c| c.seed = seed)
            .define(
                r#"[(name: "All Gone", mana_cost: "{0}", types: [Sorcery], abilities: [
              Spell(effects: [Destroy(All([Not(Type(Land))]))])])]"#,
            )
            .battlefield(A, "Legacy Weapon; Gravebane Zombie; Nissa's Chosen")
            .hand(A, "All Gone")
            .library(A, "8 Forest")
            .start(A, PrecombatMain);
        s.cast_and_resolve(A, "All Gone");
        let library = s.names(A, Zone::Library);
        assert_eq!(library.len(), 11);
        assert_eq!((&*library[0], &*library[10]), ("Nissa's Chosen", "Gravebane Zombie"));
    }
}
// [CR 701.24f]
#[test]
fn shuffled_twice_at_once() {
    let mut s = Scenario::new()
        .define(
            r#"[(name: "All Gone", mana_cost: "{0}", types: [Sorcery], abilities: [
          Spell(effects: [Destroy(All([Type(Artifact)]))])]),
          (name: "Other Weapon", types: [Artifact], abilities: [Replace(
            would: Move(what: [This], to: Graveyard),
            does: [To(zone: Library, reveal: true, shuffle: true)])])]"#,
        )
        .battlefield(A, "Cosi's Trickster")
        .battlefield(B, "Legacy Weapon; Other Weapon")
        .hand(A, "All Gone")
        .start(A, PrecombatMain);
    s.cast_and_resolve(A, "All Gone").trigger("Cosi's Trickster");
    assert_eq!(s.stack(), ["Cosi's Trickster ability"; 2]);
}

// ---- Becoming unattached ----

// The Equipment moves to another creature, or it leaves, or the creature is no longer one, or
// all of it leaves at once. [CR 701.3d, 603.10c, 301.5c]
#[test]
fn grafted_wargear() {
    let start = || {
        let defs = r#"[(name: "All Gone", mana_cost: "{0}", types: [Instant], abilities: [
          Spell(effects: [Destroy(All([Not(Type(Land))]))])])]"#;
        let mut s = Scenario::new()
            .define(CARDS)
            .define(defs)
            .battlefield(A, "Grafted Wargear; Hill Giant; Gray Ogre")
            .hand(A, "Kill; No Longer Creatures; All Gone")
            .start(A, PrecombatMain);
        s.activate("Grafted Wargear").target(&["Hill Giant"]).pay().resolve();
        assert_eq!((size(&s, "Hill Giant"), s.stack().len()), ((6, 5), 0));
        s
    };
    let gone = |s: &Play| sorted(s.names(A, Zone::Graveyard));
    // Equipping the same creature again does nothing. [CR 701.3b]
    let mut s = start();
    s.activate("Grafted Wargear").target(&["Hill Giant"]).pay().resolve();
    assert!(s.stack().is_empty());
    s.activate("Grafted Wargear").target(&["Gray Ogre"]).pay().resolve();
    assert_eq!(s.stack(), ["Grafted Wargear ability"]);
    s.resolve();
    assert_eq!((size(&s, "Gray Ogre"), gone(&s)), ((5, 4), vec!["Hill Giant".to_string()]));
    let mut s = start();
    s.cast_at(A, "Kill", "Grafted Wargear").resolve();
    assert_eq!(s.stack(), ["Grafted Wargear ability"]);
    s.resolve();
    assert_eq!(gone(&s), ["Grafted Wargear", "Hill Giant", "Kill"]);
    let mut s = start();
    s.cast_at(A, "No Longer Creatures", "Hill Giant").resolve();
    assert_eq!(s.stack(), ["Grafted Wargear ability"]);
    s.resolve();
    assert_eq!(gone(&s), ["Hill Giant", "No Longer Creatures"]);
    // Nothing is left to sacrifice, but it triggers.
    for (spell, at) in [("Kill", Some("Hill Giant")), ("All Gone", None)] {
        let mut s = start();
        match at {
            Some(at) => s.cast_at(A, spell, at).resolve(),
            None => s.cast_and_resolve(A, spell),
        };
        assert_eq!(s.stack(), ["Grafted Wargear ability"], "{spell}");
        s.resolve().priority(A);
        assert_eq!(s.names(A, Zone::Battlefield).contains(&"Gray Ogre".into()), at.is_some());
    }
}

// ---- Playing ----

// Lands an effect puts onto the battlefield aren't played. [CR 305.4, 701.18a]
#[test]
fn playing_and_putting() {
    let mut s = Scenario::new()
        .battlefield(A, "Krosan Verge; 2 Island; Courser of Kruphix")
        .hand(A, "Forest")
        .library(A, "2 Plains; Forest")
        .start(A, PrecombatMain);
    s.activate("Krosan Verge").pay().pass().pass();
    s.select(&["Forest"]).select(&["Plains#1"]);
    s.trigger("Courser of Kruphix").priority(A).resolve().resolve();
    let played = |s: &Play| s.game.player(A).lands_played;
    assert_eq!(played(&s), 0);
    assert_eq!(s.life(A), 22, "Courser of Kruphix saw them enter");
    s.play_land(A, "Forest");
    assert_eq!((played(&s), s.stack().len()), (1, 1));
}
