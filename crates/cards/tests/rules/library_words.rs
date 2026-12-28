//! Words for libraries, graveyards, exile and hands: the order of a graveyard, who exiled what,
//! what is seen and drawn from where, what may be played from exile and at what cost.

use Step::*;
use mtg_cards::scenario::*;

const CARDS: &str = r#"[
  // The order of a graveyard.
  (name: "Dig Above", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(targets: [(what: [In(Graveyard)])], effects: [Move(what: All([In(Graveyard), Above(of: Target(0))]), to: Hand)])]),
  (name: "Dig Next", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(targets: [(what: [In(Graveyard)])], effects: [
      Move(what: All([In(Graveyard), Above(of: Target(0), next: true)]), to: Hand)])]),
  // What cards have in common with others.
  (name: "Ornithopter", mana_cost: "{0}", types: [Artifact, Creature], power: 0, toughness: 2),
  (name: "Bayou", types: [Land], subtypes: ["Swamp", "Forest"]),
  (name: "Same Land", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(targets: [(what: [Type(Land)])], effects: [Destroy(All([Type(Land), SharesLandType(Target(0)), Not(Among(Target(0)))]))])]),
  (name: "Seek Aura", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [Search(what: [CouldEnchant(Target(0))], slot: "it"),
      Move(what: Slot("it"), to: Hand), Shuffle()])]),
  (name: "Red Coat", mana_cost: "{0}", types: [Enchantment], subtypes: ["Aura"], abilities: [
    Enchant([Type(Creature), Color(Red)])]),
  (name: "Any Coat", mana_cost: "{0}", types: [Enchantment], subtypes: ["Aura"], abilities: [Enchant([Type(Creature)])]),
  (name: "Land Coat", mana_cost: "{0}", types: [Enchantment], subtypes: ["Aura"], abilities: [Enchant([Type(Land)])]),
  (name: "Count Costs", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [GainLife(who: You, amount: DifferentCosts(All([In(Graveyard), OwnedBy(You)])))])]),
  (name: "Toxin", types: [Creature], power: 1, toughness: 1, abilities: [
    Named(word: Toxic, n: N(2)), Named(word: Toxic, n: N(1))]),
  (name: "Count Toxic", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [GainLife(who: You, amount: TotalToxic(Target(0)))])]),
  // Who exiled it.
  (name: "Banish", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [In(Graveyard)])], effects: [Move(what: Target(0), to: Exile)])]),
  (name: "Keeper", types: [Artifact], abilities: [
    MayPlayFrom(from: Exile, what: [ExiledBy(You)], whose: Players)]),
  // The turn order.
  (name: "Backwards", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [ReverseTurnOrder])]),
  // Casting while something resolves, at another cost.
  (name: "Pay More", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [CastPaying(what: All([In(Hand), OwnedBy(You), Type(Creature)]), plus: [Mana("{1}")])])]),
  (name: "Hurry Up", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [CastPaying(what: All([In(Hand), OwnedBy(You), Has(Suspend)]), word: Some(Suspend))])]),
  (name: "Slow", mana_cost: "{9}", types: [Sorcery], abilities: [
    Named(word: Suspend, n: N(4), cost: [Mana("{R}")]), Spell(effects: [LoseLife(who: Opponents, amount: N(5))])]),
  // Playing from exile.
  (name: "Commons", types: [Enchantment], abilities: [
    Triggered(when: Step(step: Upkeep, whose: You), body: (effects: [
      Move(what: Top(count: N(3)), to: Exile, slot: "exiled"), Link("exiled")])),
    MayPlayFrom(from: Exile, what: [Among(Linked("exiled"))], whose: Players, who: Players, once: true,
      any_mana: true, colors_only: true),
    Triggered(when: PlaysThisWay(who: Players), body: (effects: [GainLife(who: TriggeringPlayer, amount: N(1))]))]),
  (name: "Colorful", mana_cost: "{R}", types: [Creature], power: 1, toughness: 1),
  (name: "Colorless", mana_cost: "{C}", types: [Creature], power: 1, toughness: 1),
  (name: "Two Of Them", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Move(what: Top(count: N(3)), to: Exile, slot: "it"),
      Rules(rules: [MayPlay(what: Slot("it"), most: Some(2))])])]),
  (name: "Until Combat", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Move(what: Top(), to: Exile, slot: "it"),
      Rules(rules: [MayPlay(what: Slot("it"))], until: EndOfCombatNextTurn(You))])]),
  // Drawing.
  (name: "Show Off", types: [Artifact], abilities: [
    RevealsFirstDrawn(may: true, body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Upside Down", types: [Artifact], abilities: [DrawsFromBottom]),
  (name: "Draw", mana_cost: "{0}", types: [Instant], abilities: [Spell(effects: [Draw(who: You)])]),
  (name: "Scry Three", mana_cost: "{0}", types: [Instant], abilities: [Spell(effects: [Act(act: Scry, count: N(3))])]),
  (name: "Astray", types: [Artifact], abilities: [
    Triggered(when: Does(act: ScryAway, who: You), body: (effects: [GainLife(who: You, amount: TriggeringAmount)]))]),
  // Rules of creatures and planeswalkers.
  (name: "Weakling", types: [Creature], power: -2, toughness: 4),
  (name: "Turned Around", types: [Enchantment], abilities: [AssignsNegative([Type(Creature), ControlledBy(You)])]),
  (name: "Lasting", mana_cost: "{0}", types: [Creature], power: 1, toughness: 1, abilities: [KeepsCounters]),
  (name: "Kill", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [Destroy(Target(0))])]),
  (name: "Lift", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [Move(what: Target(0), to: Hand)])]),
  (name: "Return", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature), In(Graveyard)])], effects: [Move(what: Target(0), to: Battlefield)])]),
  (name: "Walker", types: [Planeswalker], loyalty: 3, abilities: [
    Activated(cost: [Loyalty(N(-3))], body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Preserver", types: [Artifact], abilities: [
    Cant(what: DieWithoutLoyalty([Type(Planeswalker), ControlledBy(You)]))]),
  // Names and costs.
  (name: "Burst", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [GainLife(who: You, amount: Count(All([In(Graveyard), Named("Burst")])))])]),
  (name: "Other Burst", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [GainLife(who: You, amount: Count(All([In(Graveyard), Named("Burst")])))])]),
  (name: "Burst Too", types: [Creature], power: 1, toughness: 1, abilities: [CountsAs("Burst")]),
  (name: "Unbought", mana_cost: "{1}", types: [Creature], power: 1, toughness: 1, abilities: [
    CastWithoutMana, Keyword(Convoke)]),
  // Countering, and what happens while something is announced.
  (name: "No", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [In(Stack), Spell])], effects: [Counter(Target(0))])]),
  (name: "Politer", types: [Artifact], abilities: [
    Replace(would: Counter(what: [Spell], by: You), does: [Do([Move(what: Triggering, to: Exile)])])]),
  (name: "Fodder", types: [Creature], power: 1, toughness: 1, abilities: [
    Triggered(when: Sacrifices(who: You, what: [This]), provided: Announcing(what: [Type(Sorcery)]), body: (effects: [
      GainLife(who: You, amount: N(1))]))]),
  (name: "Bloody", mana_cost: "{0}", types: [Sorcery], abilities: [
    AdditionalCost([Sacrifice(what: [Type(Creature)])]), Spell(effects: [])]),
  (name: "Altar", types: [Artifact], abilities: [
    Activated(cost: [Sacrifice(what: [Type(Creature)])], body: (effects: []))]),
  // Abilities of others.
  (name: "Healer", types: [Creature], power: 1, toughness: 1, abilities: [
    Activated(cost: [Mana("{0}")], body: (effects: [GainLife(who: You, amount: N(1))])),
    Triggered(when: Step(step: End, whose: You), body: (effects: [GainLife(who: You, amount: N(5))]))]),
  (name: "Student", types: [Artifact], abilities: [
    Static(what: [This], does: [GainActivatedOnce(All([Named("Healer")]))])]),
  (name: "Listener", types: [Artifact], abilities: [
    Static(what: [This], does: [GainTriggered(All([Named("Healer")]))])]),
  (name: "Rewarder", types: [Artifact], abilities: [
    Activated(cost: [Mana("{0}")], body: (effects: [
      GainLife(who: You, amount: Count(All([Type(Creature), HasActivatedAbility(another: true)])))]))]),
  (name: "Handy", types: [Creature], power: 1, toughness: 1, abilities: [
    Activated(cost: [Tap], body: (effects: [])), Activated(cost: [Mana("{0}")], body: (effects: []))]),
  // Counters, and echo.
  (name: "Timed", types: [Artifact], abilities: [
    Activated(cost: [Mana("{0}")], body: (effects: [RemoveCounters(kind: "time", count: N(1), from: This)])),
    Triggered(when: CountersRemoved(kind: Some("time"), what: [This], by: Some(You)), body: (effects: [
      GainLife(who: You, amount: N(1))]))]),
  (name: "Echoing", mana_cost: "{0}", types: [Creature], power: 1, toughness: 1, abilities: [
    Named(word: Echo, cost: [Mana("{R}")]),
    Triggered(when: Does(act: Echo, what: [This]), body: (effects: [GainLife(who: You, amount: N(1))]))]),
]"#;
fn scene() -> Scenario {
    Scenario::new().define(CARDS).library(A, "9 Forest").library(B, "9 Forest")
}
/// The same with these on top of my library.
fn above(top: &str) -> Scenario {
    let top = format!("{top}; 9 Forest");
    Scenario::new().define(CARDS).library(A, &top).library(B, "9 Forest")
}
/// Keep these in the order they are in, if it is asked.
fn keep_order(s: &mut Play) {
    while s.decision().reason != Reason::Priority {
        let Kind::Select { from, .. } = &s.decision().kind else { panic!("{:?}", s.decision()) };
        let all = from.clone();
        s.answer(Answer::Select(all));
    }
}
fn settle(s: &mut Play) {
    while !s.stack().is_empty() {
        s.pass();
    }
}
/// Whether this card, in exile, can be cast or played now.
fn playable(s: &Play, owner: PlayerId, name: &str) -> bool {
    let card = s.find(Zone::Exile, owner, name);
    s.options().iter().any(|c| matches!(c, Choice::Cast(o) | Choice::PlayLand(o) if *o == card))
}

// A new card goes on top, and "directly above" is only the next one. [CR 404.2]
#[test]
fn above_in_a_graveyard() {
    for (spell, found) in [("Dig Above", &["Opt", "Shock"][..]), ("Dig Next", &["Shock"])] {
        let s = scene().graveyard(A, "Forest; Memnite; Shock; Opt").graveyard(B, "Burst");
        let mut s = s.hand(A, spell).start(A, PrecombatMain);
        s.cast_at(A, spell, "Memnite").resolve();
        let mut hand = s.names(A, Zone::Hand);
        hand.sort();
        assert_eq!(hand, found, "{spell}");
        assert_eq!(s.names(B, Zone::Graveyard), ["Burst"]);
    }
}
// [CR 205.3i]
#[test]
fn sharing_a_land_type() {
    let s = scene()
        .hand(A, "Same Land")
        .battlefield(A, "Bayou; Island")
        .battlefield(B, "Forest; Wastes");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Same Land", "Bayou").resolve();
    assert_eq!(s.names(A, Zone::Battlefield), ["Bayou", "Island"]);
    assert_eq!(s.names(B, Zone::Battlefield), ["Wastes"]);
}
// [CR 303.4f]
#[test]
fn an_aura_that_could_enchant_it() {
    for (on, n) in [("Memnite", 1), ("Hill Giant", 2)] {
        let s = above("Red Coat; Any Coat; Land Coat; Shock").battlefield(A, on);
        let mut s = s.hand(A, "Seek Aura").start(A, PrecombatMain);
        s.cast_at(A, "Seek Aura", on).pass().pass();
        assert_eq!(s.candidates().len(), n, "{on}");
    }
}
// What has no mana cost isn't counted, and {1}{R} isn't {2}. [CR 202.1b]
#[test]
fn different_costs() {
    let s = scene().graveyard(A, "Forest; Memnite; Ornithopter; Shock; Lightning Bolt; Opt");
    let mut s = s.hand(A, "Count Costs").start(A, PrecombatMain);
    s.cast_and_resolve(A, "Count Costs");
    assert_eq!(s.life(A), 23);
}
// [CR 702.164b]
#[test]
fn total_toxic() {
    let mut s = scene().battlefield(A, "Toxin").hand(A, "Count Toxic").start(A, PrecombatMain);
    s.cast_at(A, "Count Toxic", "Toxin").resolve();
    assert_eq!(s.life(A), 23);
}
// Only what a spell or ability of theirs exiled. [CR 109.5, 406.2]
#[test]
fn who_exiled_it() {
    let s = scene().battlefield(A, "Keeper").hand(A, "Banish").hand(B, "Banish");
    let mut s = s.graveyard(B, "Memnite; Ornithopter").start(A, PrecombatMain);
    s.cast_at(A, "Banish", "Memnite").resolve();
    s.priority(B).cast_at(B, "Banish", "Ornithopter").resolve();
    s.to_turn(A, PrecombatMain);
    assert!(playable(&s, B, "Memnite"));
    assert!(!playable(&s, B, "Ornithopter"));
}
// [CR 103.8, 500.1]
#[test]
fn turns_the_other_way() {
    let s = Scenario::of(3).define(CARDS).hand(A, "Backwards").library(A, "9 Forest");
    let mut s = s.library(B, "9 Forest").library(C, "9 Forest").start(A, PrecombatMain);
    s.cast(A, "Backwards").resolve();
    for p in [C, B, A, C] {
        s.to(Upkeep);
        assert_eq!(s.game.turn().active, p);
    }
}

// [CR 118.8]
#[test]
fn paying_more_for_it() {
    for (lands, can) in [("Forest", true), ("", false)] {
        let s = scene().battlefield(A, lands).hand(A, "Pay More; Memnite");
        let mut s = s.start(A, PrecombatMain);
        s.cast(A, "Pay More").pass().pass();
        if can {
            s.select(&["Memnite"]).pay();
        }
        settle(&mut s);
        assert_eq!(s.names(A, Zone::Hand).is_empty(), can);
        assert!(!can || s.tapped("Forest"));
    }
}
// [CR 118.9, 702.62a]
#[test]
fn paying_the_suspend_cost() {
    let mut s =
        scene().battlefield(A, "Mountain").hand(A, "Hurry Up; Slow").start(A, PrecombatMain);
    s.cast(A, "Hurry Up").pass().pass();
    s.select(&["Slow"]).pay();
    settle(&mut s);
    assert_eq!(s.life(B), 15);
    assert!(s.tapped("Mountain"));
}

// Each player plays one in each of their turns, with mana as though of any color, which doesn't
// pay {C}. [CR 107.4c, 601.3, 609.4b]
#[test]
fn everybody_plays_them() {
    let s = above("Colorful; Colorless; Memnite").battlefield(A, "Commons; 2 Forest");
    let mut s = s.battlefield(B, "2 Forest").start(A, Upkeep);
    settle(&mut s);
    s.to(PrecombatMain);
    assert!(playable(&s, A, "Colorful") && !playable(&s, A, "Colorless"));
    let it = s.find(Zone::Exile, A, "Colorful");
    s.choose(Choice::Cast(it)).pay();
    settle(&mut s);
    assert_eq!((s.life(A), s.life(B)), (21, 20));
    assert!(!playable(&s, A, "Memnite"), "only one each turn");
    s.to_turn(B, PrecombatMain);
    let it = s.find(Zone::Exile, A, "Memnite");
    s.choose(Choice::Cast(it));
    settle(&mut s);
    assert_eq!((s.life(A), s.life(B)), (21, 21));
}
// "You may play up to two of those cards": a land is one of them. [CR 305.1, 601.3]
#[test]
fn up_to_two_of_those() {
    let s = above("Forest; Memnite; Ornithopter").hand(A, "Two Of Them");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Two Of Them").resolve();
    let land = s.find(Zone::Exile, A, "Forest");
    s.choose(Choice::PlayLand(land));
    assert!(playable(&s, A, "Memnite") && playable(&s, A, "Ornithopter"));
    let it = s.find(Zone::Exile, A, "Memnite");
    s.choose(Choice::Cast(it));
    settle(&mut s);
    assert!(!playable(&s, A, "Ornithopter"));
}
// [CR 511.3, 514.2]
#[test]
fn until_combat_on_the_next_turn() {
    let s = above("Memnite").hand(A, "Until Combat");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Until Combat").resolve();
    s.to(PostcombatMain);
    assert!(playable(&s, A, "Memnite"), "it isn't the next turn yet");
    s.to_turn(A, PrecombatMain);
    assert!(playable(&s, A, "Memnite"));
    s.to(PostcombatMain);
    assert!(!playable(&s, A, "Memnite"));
}

// [CR 121.1, 121.6]
#[test]
fn may_reveal_the_first() {
    for yes in [true, false] {
        let mut s = scene().battlefield(A, "Show Off").hand(A, "2 Draw").start(A, PrecombatMain);
        s.cast(A, "Draw").pass().pass();
        s.yes_no(A, Reason::RevealDrawn, yes);
        settle(&mut s);
        assert_eq!(s.life(A), 20 + i32::from(yes));
        s.cast(A, "Draw");
        settle(&mut s);
        assert_eq!(s.life(A), 20 + i32::from(yes), "only the first");
    }
}
// [CR 121.1]
#[test]
fn from_the_bottom() {
    let s = Scenario::new().define(CARDS).library(A, "Memnite; Shock; Opt");
    let s = s.library(B, "Memnite; Shock; Opt").battlefield(A, "Upside Down");
    let mut s = s.hand(A, "Draw").hand(B, "Draw").start(A, PrecombatMain);
    s.cast(A, "Draw").resolve();
    s.priority(B).cast(B, "Draw").resolve();
    assert_eq!(s.names(A, Zone::Hand), ["Opt"]);
    assert_eq!(s.names(B, Zone::Hand), ["Memnite"]);
}
// It triggers once for the instruction, with how many, and not without one. [CR 701.22a]
#[test]
fn scried_away() {
    for (gone, life) in [(&["Memnite#1", "Memnite#2"][..], 22), (&[], 20)] {
        let s = above("3 Memnite").battlefield(A, "Astray").hand(A, "Scry Three");
        let mut s = s.start(A, PrecombatMain);
        s.cast(A, "Scry Three").pass().pass();
        s.expects(A, Reason::ChooseObjects).select(gone);
        keep_order(&mut s);
        settle(&mut s);
        assert_eq!(s.life(A), life);
    }
}

// Otherwise a creature with negative power deals no damage. [CR 510.1a]
#[test]
fn negative_power() {
    for (with, life) in [("Weakling; Turned Around", 18), ("Weakling", 20)] {
        let mut s = scene().battlefield(A, with).start(A, PrecombatMain);
        s.attack(&["Weakling"]).to(PostcombatMain);
        assert_eq!((s.life(A), s.life(B)), (20, life));
    }
}
// Not in a hand, and what comes back from a graveyard still has them. [CR 122.2]
#[test]
fn counters_stay_on_it() {
    let s = scene().battlefield(A, "Lasting (2 +1/+1)").hand(A, "Kill; Return; Lift");
    let mut s = s.start(A, PrecombatMain);
    let n =
        |s: &Play| s.game.object(s.permanent("Lasting")).unwrap().counters.values().sum::<u32>();
    assert_eq!(n(&s), 2);
    s.cast_at(A, "Kill", "Lasting").resolve();
    s.cast_at(A, "Return", "Lasting").resolve();
    assert_eq!(n(&s), 2);
    s.cast_at(A, "Lift", "Lasting").resolve();
    s.cast(A, "Lasting").resolve();
    assert_eq!(n(&s), 0);
}
// [CR 704.5i]
#[test]
fn without_loyalty() {
    for (with, stays) in [("Walker (3 loyalty); Preserver", true), ("Walker (3 loyalty)", false)] {
        let mut s = scene().battlefield(A, with).start(A, PrecombatMain);
        s.activate("Walker").resolve();
        assert_eq!(s.names(A, Zone::Graveyard).is_empty(), stays);
    }
}

// In a graveyard it counts for effects of spells of that name. [CR 201.2]
#[test]
fn counted_under_another_name() {
    for (with, life) in [("Burst", 22), ("Other Burst", 21)] {
        let s = scene().hand(A, with).graveyard(A, "Burst; Memnite").graveyard(B, "Burst Too");
        let mut s = s.start(A, Upkeep);
        s.cast(A, with).resolve();
        assert_eq!(s.life(A), life, "only for spells of that name");
    }
}
// Convoke isn't mana. [CR 118.14, 702.51a]
#[test]
fn cast_without_mana() {
    for (with, can) in [("2 Forest", false), ("Memnite", true)] {
        let s = scene().battlefield(A, with).hand(A, "Unbought").start(A, PrecombatMain);
        assert_eq!(s.offers("Unbought"), can, "{with}");
    }
}

// Only what they counter, and the spell isn't countered then. [CR 614.1a, 701.6a]
#[test]
fn instead_of_countering() {
    for (who, zone) in [(A, Zone::Exile), (B, Zone::Graveyard)] {
        let s = scene().battlefield(A, "Politer").hand(A, "Burst; No").hand(B, "No");
        let mut s = s.start(A, PrecombatMain);
        s.cast(A, "Burst").priority(who).cast_at(who, "No", "Burst").resolve();
        assert!(s.names(A, zone).contains(&"Burst".to_string()));
        assert_eq!(s.life(A), 20);
    }
}
// [CR 601.2h, 602.2b]
#[test]
fn while_casting() {
    let s = scene().battlefield(A, "2 Fodder; Altar").hand(A, "Bloody");
    let mut s = s.start(A, PrecombatMain);
    s.activate("Altar").select(&["Fodder#1"]);
    settle(&mut s);
    assert_eq!(s.life(A), 20);
    s.cast(A, "Bloody");
    settle(&mut s);
    assert_eq!(s.life(A), 21);
}

// Each of them once, whichever object has them. [CR 602.5b]
#[test]
fn gained_abilities() {
    let mut s = scene().battlefield(A, "Healer; Student; Listener").start(A, PrecombatMain);
    s.activate("Student").resolve();
    assert!(!s.can_activate("Student"));
    s.activate("Healer").resolve();
    assert!(s.can_activate("Healer") && !s.can_activate("Listener"));
    assert_eq!(s.life(A), 22);
    // The Healer's own and the Listener's. [CR 603.1]
    s.to(End).trigger("Healer");
    settle(&mut s);
    assert_eq!(s.life(A), 32);
    s.to_turn(A, PrecombatMain);
    assert!(s.can_activate("Student"));
}
// [CR 602.1]
#[test]
fn another_activated_ability() {
    let mut s = scene().battlefield(A, "Rewarder; Healer; Handy").start(A, PrecombatMain);
    s.activate("Rewarder").resolve();
    assert_eq!(s.life(A), 21);
}

// [CR 122.1]
#[test]
fn removing_counters() {
    let mut s = scene().battlefield(A, "Timed (2 time)").start(A, PrecombatMain);
    s.activate("Timed");
    settle(&mut s);
    assert_eq!(s.life(A), 21);
}
// Not if it is sacrificed instead. [CR 702.30a]
#[test]
fn echo_paid() {
    for (lands, life) in [("Mountain", 21), ("Forest", 20)] {
        let mut s = scene().battlefield(A, lands).hand(A, "Echoing").start(A, PrecombatMain);
        s.cast(A, "Echoing").resolve();
        s.to_turn(A, Upkeep);
        s.pass().pass();
        if life > 20 {
            s.yes_no(A, Reason::MayPay, true).pay();
        }
        settle(&mut s);
        assert_eq!((s.life(A), s.names(A, Zone::Graveyard).is_empty()), (life, life > 20));
    }
}
