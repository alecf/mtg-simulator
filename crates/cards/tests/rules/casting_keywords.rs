//! Keyword abilities about what a spell is cast for and where it is cast from: buyback, kicker,
//! flashback, jump-start, retrace, escape, evoke, dash, blitz, spectacle, surge, rebound.
//! CR 702.

use Step::*;
use mtg_cards::scenario::*;
use mtg_engine::card::Keyword;

const CARDS: &str = r#"[
  (name: "Lose One", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [LoseLife(who: You, amount: N(1))])]),
  (name: "Sting", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [LoseLife(who: Opponents, amount: N(1))])]),
  (name: "Kill", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [Destroy(Target(0))])]),
  (name: "Stop", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [In(Stack), Spell])], effects: [Counter(Target(0))])]),
  (name: "Again", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [In(Stack), Spell])], effects: [Copy(what: Target(0))])]),
  (name: "Yard", types: [Enchantment], abilities: [
    Static(what: [In(Graveyard), OwnedBy(You)],
      does: [Gain([Named(word: Flashback, cost: [Mana("{0}")])])])]),
  (name: "Cheap Idea", mana_cost: "{9}", types: [Instant], abilities: [
    AlternativeCost(cost: [Life(N(3))]), Keyword(JumpStart),
    Spell(effects: [GainLife(who: You, amount: N(10))])]),
  (name: "Double Blitz", mana_cost: "{9}", types: [Creature], power: 1, toughness: 1, abilities: [
    Named(word: Blitz, cost: [Life(N(1))], name: "one"),
    Named(word: Blitz, cost: [Life(N(2))], name: "two")]),
  (name: "Bouncy", mana_cost: "{0}", types: [Sorcery], abilities: [
    Keyword(Rebound), Keyword(Rebound), Spell(effects: [GainLife(who: You, amount: N(1))])]),
  (name: "Flier", mana_cost: "{9}", types: [Creature], power: 1, toughness: 1, abilities: [
    Named(word: Escape, cost: [Mana("{0}")]),
    Static(what: [This], only_if: Paid("Escape"), does: [Gain([Keyword(Flying)])])]),
]"#;

fn scene() -> Scenario {
    Scenario::new().define(CARDS).library(A, "9 Forest").library(B, "9 Forest")
}
/// Cast it for its alternative cost (the only one there is), or for its mana cost.
#[track_caller]
fn way(s: &mut Play, alternative: bool) {
    let p = s.decision().player;
    s.expects(p, Reason::WhichCost);
    let is = |c: &Choice| matches!(c, Choice::AlternativeCost(_)) == alternative;
    let c = s.options().into_iter().find(is).expect("there is such a cost");
    s.choose(c);
}
/// Pay the optional cost this many times.
#[track_caller]
fn extra(s: &mut Play, times: usize) {
    for _ in 0..times {
        let p = s.decision().player;
        s.expects(p, Reason::OptionalCosts);
        let c = s.options()[0];
        s.choose(c);
    }
    if s.decision().reason == Reason::OptionalCosts {
        s.choose(Choice::Done);
    }
}
fn size(s: &Play, name: &str) -> (i32, i32) {
    let c = s.game.chars(s.permanent(name));
    (c.power.unwrap(), c.toughness.unwrap())
}
fn has(s: &Play, name: &str, k: Keyword) -> bool {
    s.game.chars(s.permanent(name)).has(k)
}
fn hand(s: &Play, p: PlayerId) -> usize {
    s.names(p, Zone::Hand).len()
}

// ---- Buyback ----

// "If the buyback cost was paid, put this spell into its owner's hand instead of into that
// player's graveyard as it resolves." [CR 702.27a]
#[test]
fn buyback() {
    for paid in [0, 1] {
        let s = scene().battlefield(A, "5 Mountain; Memnite").hand(A, "Shattering Pulse");
        let mut s = s.start(A, PrecombatMain);
        s.begin_cast(A, "Shattering Pulse");
        extra(&mut s, paid);
        s.target(&["Memnite"]).pay().resolve();
        assert_eq!(s.names(A, Zone::Hand).len(), paid);
        assert_eq!(s.names(A, Zone::Graveyard).len(), 2 - paid);
        let tapped = (1..=5).filter(|n| s.tapped(&format!("Mountain#{n}"))).count();
        assert_eq!(tapped, 2 + 3 * paid);
    }
}
// It doesn't resolve if it is countered or has no legal target. [CR 702.27a, 608.2b]
#[test]
fn no_buyback_without_resolving() {
    for answer in ["Stop", "Kill"] {
        let s = scene().battlefield(A, "5 Mountain; Memnite").hand(A, "Shattering Pulse");
        let mut s = s.hand(B, answer).start(A, PrecombatMain);
        s.begin_cast(A, "Shattering Pulse");
        extra(&mut s, 1);
        s.target(&["Memnite"]).pay();
        s.cast_at(B, answer, if answer == "Stop" { "Shattering Pulse" } else { "Memnite" });
        s.resolve();
        if answer == "Kill" {
            s.resolve();
        }
        assert!(s.names(A, Zone::Hand).is_empty(), "{answer}");
        assert!(s.names(A, Zone::Graveyard).contains(&"Shattering Pulse".into()));
    }
}

// ---- Kicker ----

// "You may pay an additional [cost] as you cast this spell." A copy is kicked too.
// [CR 702.33a, 702.33d, 702.33e, 707.10]
#[test]
fn kicker() {
    for paid in [0, 1] {
        let s = scene().battlefield(A, "5 Mountain").hand(A, "Burst Lightning; Again");
        let mut s = s.start(A, PrecombatMain);
        s.begin_cast(A, "Burst Lightning");
        extra(&mut s, paid);
        s.target(&["B"]).pay().cast_at(A, "Again", "Burst Lightning").resolve();
        let each = 2 + 2 * paid as i32;
        s.resolve();
        assert_eq!(s.life(B), 20 - each);
        s.resolve();
        assert_eq!(s.life(B), 20 - 2 * each);
    }
}
// The targets of the part about being kicked are chosen only if it was, and it can't be kicked
// if there would be none. [CR 702.33g, 601.2c]
#[test]
fn targets_of_a_kicked_spell() {
    let lands = "2 Island; 2 Mountain";
    let s = scene().battlefield(A, lands).battlefield(B, "Hill Giant; Gray Ogre").hand(A, "Jilt");
    let mut s = s.start(A, PrecombatMain);
    let mut t = s.clone();
    s.begin_cast(A, "Jilt");
    extra(&mut s, 1);
    s.target(&["Hill Giant"]);
    assert_eq!(s.candidates(), ["Gray Ogre"]);
    s.target(&["Gray Ogre"]).pay().resolve();
    assert_eq!(s.names(B, Zone::Hand), ["Hill Giant"]);
    assert_eq!(s.names(B, Zone::Graveyard), ["Gray Ogre"]);
    t.begin_cast(A, "Jilt");
    extra(&mut t, 0);
    t.target(&["Hill Giant"]).pay().resolve();
    assert_eq!(t.names(B, Zone::Battlefield), ["Gray Ogre"]);
    let s = scene().battlefield(A, lands).battlefield(B, "Hill Giant").hand(A, "Jilt");
    let mut s = s.start(A, PrecombatMain);
    s.begin_cast(A, "Jilt").expects(A, Reason::Targets);
}
// A spell whose only target comes with being kicked can be cast, but then only kicked.
// [CR 601.2b, 601.2c, 702.33g]
#[test]
fn targets_only_if_kicked() {
    let run = |lands: &str, other: &str| {
        let s = Scenario::new().define(
            r#"[(name: "Tear", mana_cost: "{G}", types: [Instant], abilities: [
                Named(word: Kicker, cost: [Mana("{1}{G}")]),
                Spell(targets: [
                    (what: [Type(Artifact)], min: Sum([N(1), Times(-1, TimesPaid("Kicker"))]),
                     max: Sum([N(1), Times(-1, TimesPaid("Kicker"))])),
                    (what: [Type(Creature)], min: TimesPaid("Kicker"), max: TimesPaid("Kicker")),
                ], effects: [Destroy(Target(0)), Destroy(Target(1))]),
            ])]"#,
        );
        s.hand(A, "Tear").battlefield(A, lands).battlefield(B, other).start(A, PrecombatMain)
    };
    assert!(!run("2 Forest", "Hill Giant").offers("Tear"));
    assert!(!run("3 Forest", "Glorious Anthem").offers("Tear"));
    assert!(run("Forest", "Sol Ring").offers("Tear"));
    let mut s = run("3 Forest", "Hill Giant");
    s.begin_cast(A, "Tear");
    if s.decision().reason == Reason::OptionalCosts {
        assert!(!s.options().contains(&Choice::Done));
        let kicked = s.options()[0];
        s.choose(kicked);
    }
    s.target(&["Hill Giant"]).pay().resolve();
    assert_eq!(s.names(B, Zone::Graveyard), ["Hill Giant"]);
}
// Each kicker is asked about by itself. [CR 702.33b, 702.33f]
#[test]
fn two_kickers() {
    let s = scene().battlefield(A, "3 Mountain; Swamp; Forest; Glorious Anthem");
    let s = s.hand(A, "Thunderscape Battlemage").hand(B, "2 Forest");
    let s = s.start(A, PrecombatMain);
    for which in [0, 1] {
        let mut s = s.clone();
        s.begin_cast(A, "Thunderscape Battlemage").expects(A, Reason::OptionalCosts);
        let options = s.options();
        // {2}{R} and {1}{B}, or {2}{R} and {G}: there is only enough for one of them with five.
        s.choose(options[which]);
        if s.decision().reason == Reason::OptionalCosts {
            s.choose(Choice::Done);
        }
        s.pay().resolve();
        s.target(&[["B", "Glorious Anthem"][which]]).resolve();
        assert_eq!(hand(&s, B), 2 * which);
        assert_eq!(s.names(A, Zone::Graveyard).len(), which);
    }
}
// "You may pay an additional [cost] any number of times." [CR 702.33c, 702.33d]
#[test]
fn multikicker() {
    for times in 0..=2 {
        let s = scene().battlefield(A, "7 Forest").hand(A, "Gnarlid Pack");
        let mut s = s.start(A, PrecombatMain);
        s.begin_cast(A, "Gnarlid Pack");
        extra(&mut s, times);
        s.pay().resolve();
        let n = 2 + times as i32;
        assert_eq!(size(&s, "Gnarlid Pack"), (n, n));
    }
    // Seven lands aren't enough for a third time.
    let s = scene().battlefield(A, "7 Forest").hand(A, "Gnarlid Pack");
    let mut s = s.start(A, PrecombatMain);
    s.begin_cast(A, "Gnarlid Pack");
    for _ in 0..2 {
        let c = s.options()[0];
        s.choose(c);
    }
    assert_ne!(s.decision().reason, Reason::OptionalCosts);
}
#[test]
fn everflowing_chalice() {
    let s = scene().battlefield(A, "4 Forest").hand(A, "Everflowing Chalice");
    let mut s = s.start(A, PrecombatMain);
    s.begin_cast(A, "Everflowing Chalice");
    extra(&mut s, 2);
    s.pay().resolve().activate("Everflowing Chalice");
    assert_eq!(s.mana(A).len(), 2);
}
// As many targets as it was kicked, and one more; not more often than there are targets.
// [CR 702.33c, 702.33g]
#[test]
fn a_target_for_each_kick() {
    let s = scene().battlefield(A, "6 Mountain").battlefield(B, "Hill Giant");
    let mut s = s.hand(A, "Comet Storm").start(A, PrecombatMain);
    s.begin_cast(A, "Comet Storm");
    extra(&mut s, 2);
    s.x(2).target(&["A", "B", "Hill Giant"]).pay().resolve();
    assert_eq!((s.life(A), s.life(B), s.damage("Hill Giant")), (18, 18, 2));
    let s = scene().battlefield(A, "9 Mountain").hand(A, "Comet Storm");
    let mut s = s.start(A, PrecombatMain);
    s.begin_cast(A, "Comet Storm");
    let c = s.options()[0];
    s.choose(c);
    assert_ne!(s.decision().reason, Reason::OptionalCosts, "there are two targets");
}

// ---- Flashback ----

// From the graveyard for the flashback cost, and then exiled. [CR 702.34a]
#[test]
fn flashback() {
    let s = scene().battlefield(A, "5 Island").hand(A, "Think Twice").start(A, PrecombatMain);
    let mut s = s;
    s.cast(A, "Think Twice").resolve();
    assert_eq!((hand(&s, A), s.names(A, Zone::Graveyard)), (1, vec!["Think Twice".into()]));
    s.cast(A, "Think Twice");
    assert!((1..=5).all(|n| s.tapped(&format!("Island#{n}"))));
    s.resolve();
    assert_eq!((hand(&s, A), s.names(A, Zone::Exile)), (2, vec!["Think Twice".into()]));
    // The mana cost isn't enough there.
    let s = scene().battlefield(A, "2 Island").graveyard(A, "Think Twice").start(A, PrecombatMain);
    assert!(!s.offers("Think Twice"));
}
// "Instead of putting it anywhere else any time it would leave the stack". [CR 702.34a]
#[test]
fn flashback_when_countered() {
    for spell in ["Stop", "Remand", "Memory Lapse"] {
        let s = scene().battlefield(A, "3 Island").graveyard(A, "Think Twice");
        let mut s = s.battlefield(B, "2 Island").hand(B, spell).start(A, PrecombatMain);
        s.cast(A, "Think Twice").cast_at(B, spell, "Think Twice").pass().pass();
        if s.decision().reason == Reason::Replacement {
            let c = s.options()[0];
            s.choose(c);
        }
        assert_eq!(s.names(A, Zone::Exile), ["Think Twice"], "{spell}");
    }
}
// The spell keeps an ability that something gave the card so that it can be cast. The cost is
// its mana cost, with X. Kicking it is still possible. [CR 400.7g, 702.34a, 118.9d]
#[test]
fn gained_flashback() {
    let s = scene().battlefield(A, "Island; 6 Mountain").graveyard(A, "Burst Lightning; Shock");
    let mut s = s.hand(A, "Snapcaster Mage").start(A, PrecombatMain);
    assert!(!s.offers("Burst Lightning"));
    s.cast(A, "Snapcaster Mage").resolve().target(&["Burst Lightning"]).resolve();
    assert!(s.offers("Burst Lightning") && !s.offers("Shock"));
    let mut t = s.clone();
    s.begin_cast(A, "Burst Lightning");
    extra(&mut s, 1);
    s.target(&["B"]).pay().resolve();
    assert_eq!((s.life(B), s.names(A, Zone::Exile)), (16, vec!["Burst Lightning".into()]));
    t.to_turn(B, Upkeep).priority(A);
    assert!(!t.offers("Burst Lightning"), "until end of turn");

    let s = scene()
        .battlefield(A, "9 Mountain")
        .graveyard(A, "Comet Storm; Asmoranomardicadaistinaculdacar");
    let mut s = s.hand(A, "Past in Flames; Shock").start(A, PrecombatMain);
    s.cast(A, "Past in Flames").resolve();
    s.begin_cast(A, "Comet Storm");
    extra(&mut s, 0);
    s.x(3).target(&["B"]).pay();
    s.resolve();
    assert_eq!((s.life(B), s.names(A, Zone::Exile)), (17, vec!["Comet Storm".into()]));
    assert!(!s.offers("Past in Flames"), "there is no more mana");
}
// "If the resulting spell is an instant or sorcery spell" [CR 702.34a]
#[test]
fn flashback_only_for_instants_and_sorceries() {
    let s = scene().battlefield(A, "Yard").graveyard(A, "Hill Giant; Lose One");
    let s = s.start(A, PrecombatMain);
    assert!(s.offers("Lose One") && !s.offers("Hill Giant"));
}

// ---- Jump-start and retrace ----

// "By discarding a card as an additional cost", and then exiled. [CR 702.133a]
#[test]
fn jump_start() {
    let s = scene().battlefield(A, "2 Island").graveyard(A, "Radical Idea");
    assert!(!s.clone().start(A, PrecombatMain).offers("Radical Idea"));
    let mut s = s.hand(A, "Shock").start(A, PrecombatMain);
    s.cast(A, "Radical Idea").resolve();
    assert_eq!(s.names(A, Zone::Hand), ["Forest"]);
    assert_eq!(s.names(A, Zone::Graveyard), ["Shock"]);
    assert_eq!(s.names(A, Zone::Exile), ["Radical Idea"]);
}
// An additional cost can go with an alternative one. [CR 118.9d, 702.133a]
#[test]
fn jump_start_for_an_alternative_cost() {
    let s = scene().graveyard(A, "Cheap Idea").hand(A, "Shock");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Cheap Idea").resolve();
    assert_eq!(s.life(A), 20 - 3 + 10);
    assert_eq!((hand(&s, A), s.names(A, Zone::Exile)), (0, vec!["Cheap Idea".into()]));
}
// "By discarding a land card as an additional cost". It goes to the graveyard again.
// [CR 702.81a]
#[test]
fn retrace() {
    let s = scene().battlefield(A, "2 Swamp").graveyard(A, "Raven's Crime").hand(B, "2 Shock");
    let mut s = s.hand(A, "Shock; 2 Forest").start(A, PrecombatMain);
    for left in [1, 0] {
        s.begin_cast(A, "Raven's Crime").target(&["B"]).pay();
        if left == 1 {
            assert_eq!(s.candidates(), ["Forest", "Forest"]);
            s.select(&["Forest#1"]).pay();
        }
        assert_eq!(s.names(A, Zone::Hand).iter().filter(|n| *n == "Forest").count(), left);
        s.pass().pass();
        if left == 1 {
            s.select(&["Shock#1"]);
        }
        assert_eq!(hand(&s, B), left);
        assert!(s.names(A, Zone::Graveyard).contains(&"Raven's Crime".into()));
    }
    let s = scene().battlefield(A, "Swamp").graveyard(A, "Raven's Crime").hand(A, "Shock");
    assert!(!s.start(A, PrecombatMain).offers("Raven's Crime"));
}

// ---- Escape ----

// "You may cast this card from your graveyard by paying [cost]", and what it does if it
// escaped. [CR 702.138a, 702.138b, 702.138c]
#[test]
fn escape() {
    let three = "Loathsome Chimera; Shock; Memnite; Forest";
    let s = scene().battlefield(A, "5 Forest").graveyard(A, three).start(A, PrecombatMain);
    let mut s = s;
    s.cast(A, "Loathsome Chimera");
    s.resolve();
    assert_eq!(size(&s, "Loathsome Chimera"), (5, 2));
    assert_eq!((s.names(A, Zone::Exile).len(), s.names(A, Zone::Graveyard).len()), (3, 0));
    let two = "Loathsome Chimera; Shock; Memnite";
    let s = scene().battlefield(A, "5 Forest").graveyard(A, two).start(A, PrecombatMain);
    assert!(!s.offers("Loathsome Chimera"), "it isn't another card itself");
    let s = scene().battlefield(A, "5 Forest").hand(A, "Loathsome Chimera");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Loathsome Chimera").resolve();
    assert_eq!(size(&s, "Loathsome Chimera"), (4, 1));
}
#[test]
fn an_aura_escapes() {
    let s = scene().battlefield(A, "3 Swamp; Hill Giant").graveyard(A, "Mogis's Favor; 2 Forest");
    let mut s = s.start(A, PrecombatMain);
    s.begin_cast(A, "Mogis's Favor").target(&["Hill Giant"]).pay().resolve();
    assert_eq!(size(&s, "Hill Giant"), (5, 2));
}
// "This permanent escapes with [ability]" [CR 702.138d]
#[test]
fn escaping_with_an_ability() {
    let s = scene().graveyard(A, "Flier").battlefield(A, "9 Forest").hand(A, "Flier");
    let mut s = s.start(A, PrecombatMain);
    let escaping = s.find(Zone::Graveyard, A, "Flier");
    s.choose(Choice::Cast(escaping)).pay().resolve();
    assert!(has(&s, "Flier", Keyword::Flying));
    s.cast(A, "Flier").resolve();
    assert_eq!(
        (has(&s, "Flier#1", Keyword::Flying), has(&s, "Flier#2", Keyword::Flying)),
        (true, false)
    );
}
// Given by a static ability; the cards go back to the graveyard. [CR 702.138a, 400.7g]
#[test]
fn underworld_breach() {
    let s = scene().battlefield(A, "Underworld Breach; Mountain");
    let mut s = s.graveyard(A, "Shock; 3 Forest").start(A, PrecombatMain);
    assert!(!s.offers("Forest"));
    s.begin_cast(A, "Shock").target(&["B"]).pay().resolve();
    assert_eq!((s.life(B), s.names(A, Zone::Graveyard)), (18, vec!["Shock".into()]));
    s.to(End).resolve();
    assert!(!s.names(A, Zone::Battlefield).contains(&"Underworld Breach".into()));
}

// ---- Evoke, dash, blitz ----

// "When this permanent enters, if its evoke cost was paid, its controller sacrifices it."
// [CR 702.74a]
#[test]
fn evoke() {
    let s = scene().battlefield(A, "5 Island").hand(A, "Mulldrifter").start(A, PrecombatMain);
    let mut t = s.clone();
    let mut s = s;
    s.begin_cast(A, "Mulldrifter");
    way(&mut s, true);
    s.pay().resolve().expects(A, Reason::TriggerOrder);
    s.answer(Answer::Choose(0)).resolve().resolve();
    assert_eq!((hand(&s, A), s.names(A, Zone::Graveyard)), (2, vec!["Mulldrifter".into()]));
    t.begin_cast(A, "Mulldrifter");
    way(&mut t, false);
    t.pay().resolve().resolve();
    assert!(hand(&t, A) == 2 && t.stack().is_empty());
    t.permanent("Mulldrifter");
}
// Haste, and back to its owner's hand at the beginning of the next end step.
// [CR 608.3g, 702.109a]
#[test]
fn dash() {
    let s = scene().battlefield(A, "2 Mountain").hand(A, "Mardu Scout").start(A, PrecombatMain);
    for dashed in [true, false] {
        let mut s = s.clone();
        s.begin_cast(A, "Mardu Scout");
        way(&mut s, dashed);
        s.pay().resolve();
        assert_eq!(has(&s, "Mardu Scout", Keyword::Haste), dashed);
        if dashed {
            s.attack(&["Mardu Scout"]).to(End).resolve();
            assert_eq!((s.life(B), hand(&s, A)), (17, 1));
        } else {
            s.to(End);
            assert!(s.stack().is_empty());
        }
    }
}
// Only what the spell became is returned, and a copy of it wasn't dashed. [CR 702.109a, 400.7]
#[test]
fn dash_and_dying_or_copying() {
    let s = scene().battlefield(A, "2 Mountain; 4 Island").hand(A, "Mardu Scout; Clone; Kill");
    let mut s = s.start(A, PrecombatMain);
    s.begin_cast(A, "Mardu Scout");
    way(&mut s, true);
    s.pay().resolve();
    s.cast(A, "Clone").pass().pass();
    s.select(&["Mardu Scout"]);
    assert!(has(&s, "Mardu Scout#1", Keyword::Haste) && !has(&s, "Mardu Scout#2", Keyword::Haste));
    s.begin_cast(A, "Kill").target(&["Mardu Scout#1"]).pay().resolve();
    s.to(End).resolve();
    assert_eq!((hand(&s, A), s.names(A, Zone::Battlefield).len()), (0, 7));
}
// Haste, a card when it dies, and sacrificed at the beginning of the next end step.
// [CR 608.3g, 702.152a]
#[test]
fn blitz() {
    let s = scene().battlefield(A, "4 Forest").hand(A, "Riveteers Decoy; Kill");
    let mut s = s.start(A, PrecombatMain);
    s.begin_cast(A, "Riveteers Decoy");
    way(&mut s, true);
    s.pay().resolve();
    assert!(has(&s, "Riveteers Decoy", Keyword::Haste));
    let mut t = s.clone();
    s.to(End).resolve().resolve();
    assert_eq!((hand(&s, A), s.names(A, Zone::Graveyard)), (2, vec!["Riveteers Decoy".into()]));
    t.cast_at(A, "Kill", "Riveteers Decoy").resolve().resolve();
    assert_eq!(hand(&t, A), 1);
}
// Each instance refers only to payments made for it. [CR 702.152b]
#[test]
fn blitz_twice() {
    let mut s = scene().hand(A, "Double Blitz; Kill").start(A, PrecombatMain);
    s.begin_cast(A, "Double Blitz").expects(A, Reason::WhichCost);
    let c = s.options()[1];
    s.choose(c).pay().resolve();
    assert_eq!(s.life(A), 18);
    s.cast_at(A, "Kill", "Double Blitz").resolve().resolve();
    assert!(s.stack().is_empty() && hand(&s, A) == 1);
}

// ---- Spectacle and surge ----

// "If an opponent lost life this turn." [CR 702.137a]
#[test]
fn spectacle() {
    let s = scene().battlefield(A, "Mountain").hand(A, "Skewer the Critics; Lose One; Sting");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Lose One").resolve();
    assert!(!s.offers("Skewer the Critics"));
    s.cast(A, "Sting").resolve();
    let mut t = s.clone();
    s.begin_cast(A, "Skewer the Critics").target(&["B"]).pay().resolve();
    assert_eq!(s.life(B), 16);
    t.to_turn(B, Upkeep).to_turn(A, PrecombatMain);
    assert!(!t.offers("Skewer the Critics"), "it was another turn");
}
// Damage makes them lose life. [CR 702.137a, 120.3a]
#[test]
fn spectacle_after_damage() {
    let s = scene().battlefield(A, "2 Mountain").hand(A, "Skewer the Critics; Shock");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Shock", "B").resolve();
    assert!(s.offers("Skewer the Critics"));
}
// "If you or one of your teammates has cast another spell this turn." [CR 702.117a]
#[test]
fn surge() {
    let s = scene().battlefield(A, "3 Island").hand(A, "Comparative Analysis; Sting");
    let mut s = s.hand(B, "Sting").start(A, PrecombatMain);
    s.cast(B, "Sting").resolve();
    s.priority(A);
    assert!(!s.offers("Comparative Analysis"), "the opponent did");
    s.cast(A, "Sting");
    s.cast_at(A, "Comparative Analysis", "A").resolve();
    assert_eq!(hand(&s, A), 2);
}

// ---- Rebound ----

// "If this spell was cast from your hand, instead of putting it into your graveyard as it
// resolves, exile it and, at the beginning of your next upkeep, you may cast this card from
// exile without paying its mana cost." [CR 702.88a, 702.88b]
#[test]
fn rebound() {
    let s = scene().battlefield(A, "3 Mountain").hand(A, "Staggershock").start(A, PrecombatMain);
    let mut s = s;
    s.cast_at(A, "Staggershock", "B").resolve();
    assert_eq!((s.life(B), s.names(A, Zone::Exile)), (18, vec!["Staggershock".into()]));
    s.to_turn(B, Upkeep);
    assert!(s.stack().is_empty());
    s.to_turn(A, Upkeep).pass().pass().expects(A, Reason::CastNow).select(&["Staggershock"]);
    s.target(&["B"]).pay().resolve();
    assert_eq!((s.life(B), s.names(A, Zone::Graveyard)), (16, vec!["Staggershock".into()]));
    assert!(!s.tapped("Mountain#1"));
}
// Not if it was cast from elsewhere, or doesn't resolve. [CR 702.88a, 608.2b]
#[test]
fn no_rebound() {
    let s = scene().battlefield(A, "3 Mountain; Yard").graveyard(A, "Staggershock");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Staggershock", "B").resolve();
    assert_eq!(s.names(A, Zone::Exile), ["Staggershock"], "because of flashback");
    s.to_turn(B, Upkeep).to_turn(A, Upkeep);
    assert!(s.stack().is_empty());
    let s = scene().battlefield(A, "3 Mountain").battlefield(B, "Memnite").hand(B, "Kill");
    let mut s = s.hand(A, "Staggershock").start(A, PrecombatMain);
    s.cast_at(A, "Staggershock", "Memnite").cast_at(B, "Kill", "Memnite").resolve().resolve();
    assert_eq!(s.names(A, Zone::Graveyard), ["Staggershock"]);
}
// Several instances are redundant. [CR 702.88c]
#[test]
fn rebound_twice() {
    let mut s = scene().hand(A, "Bouncy").start(A, PrecombatMain);
    s.cast(A, "Bouncy").pass().pass();
    if s.decision().reason == Reason::Replacement {
        s.answer(Answer::Choose(0));
    }
    s.to_turn(B, Upkeep).to_turn(A, Upkeep);
    assert_eq!(s.stack().len(), 1);
}
