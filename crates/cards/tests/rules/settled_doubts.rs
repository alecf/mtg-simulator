//! What reading the cards again left in doubt: what was done "this way", targets that have to fit
//! together as they are checked again, what a spell could target, "since your last turn", costs with a
//! name that are less, and how much one source dealt.

use Step::*;
use mtg_cards::scenario::*;

const CARDS: &str = r#"[
  (name: "Small", types: [Creature], power: 1, toughness: 1),
  (name: "Other Small", types: [Creature], power: 1, toughness: 1),
  (name: "Large", types: [Creature], power: 5, toughness: 5),
  (name: "Watcher", types: [Creature], power: 1, toughness: 1, abilities: [
    Triggered(when: Targeted(what: [This], by: [Spell]),
      only_if: Exists([Type(Creature), Other, ControlledBy(You), CouldTarget(TriggeringOther)]),
      body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Shield", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [Regenerate(Target(0))])]),
  (name: "Guard", mana_cost: "{0}", types: [Enchantment], subtypes: ["Aura"], abilities: [
    Enchant([Type(Creature)]), Keyword(UmbraArmor)]),
  (name: "Wrath", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
    Destroy(All([Type(Creature)])), ThisWay("gone"),
    GainLife(who: You, amount: Count(Slot("gone")))])]),
  (name: "Bury", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
    Move(what: All([Type(Creature)]), to: Graveyard), ThisWay("gone"),
    GainLife(who: You, amount: Count(Slot("gone")))])]),
  (name: "No Graves", types: [Enchantment], abilities: [
    Replace(would: Move(what: [Named("Small")], to: Graveyard), does: [To(zone: Exile)])]),
  (name: "Both", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(
    targets: [(what: [Type(Creature)], min: N(2), max: N(2), together: [SamePlayer])],
    effects: [Destroy(Target(0))])]),
  (name: "Take", mana_cost: "{0}", types: [Instant], abilities: [Spell(
    targets: [(what: [Type(Creature)])], effects: [
      Lasting(what: Target(0), does: [Control(You)], until: Forever)])]),
  (name: "Shoot", mana_cost: "{0}", types: [Instant], abilities: [Spell(
    targets: [(what: [Type(Creature)])], effects: [Destroy(Target(0))])]),
  (name: "Weaken", mana_cost: "{0}", types: [Instant], abilities: [Spell(
    targets: [(what: [Type(Creature), Power(Le, N(2))])], effects: [Tap(Target(0))])]),
  (name: "Marauder", mana_cost: "{0}", types: [Creature], power: 1, toughness: 1, abilities: [
    Static(what: [This, In(Stack)], zone: Stack,
      only_if: Compare(Count(All([In(Graveyard), OwnedBy(You)])), Ge, N(1)),
      does: [Gain([Keyword(Cascade)])])]),
  (name: "Echo", mana_cost: "{5}", types: [Sorcery], abilities: [
    Spell(effects: [GainLife(who: You, amount: N(1))]),
    Named(word: Flashback, cost: [Mana("{G}")])]),
  (name: "Dear Echo", mana_cost: "{5}", types: [Sorcery], abilities: [
    Spell(effects: [GainLife(who: You, amount: N(1))]),
    Named(word: Flashback, cost: [Mana("{3}{G}")])]),
  (name: "Blitzer", mana_cost: "{9}", types: [Creature], power: 1, toughness: 1, abilities: [
    Named(word: Blitz, cost: [Mana("{1}{G}")])]),
  (name: "Stone", types: [Artifact], abilities: [
    CostChange(of: Spells(cast_by: You, paid: "Flashback"), by: Less(mana: "{2}")),
    CostChange(of: Spells(cast_by: You, paid: "Blitz"), by: Less(mana: "{2}"))]),
  (name: "Sphere", types: [Artifact], abilities: [
    CostChange(of: Spells(), by: More([Mana("{1}")]))]),
  (name: "Cult", types: [Enchantment], abilities: [
    Triggered(when: Step(step: End, whose: You),
      only_if: Compare(HowMuch(when: Damage(source: [ControlledBy(You)]), of_one: true), Ge, N(5)),
      body: (effects: [GainLife(who: You, amount: N(10))]))]),
  (name: "Peace", types: [Artifact], abilities: [Activated(cost: [], body: (effects: [
    If(cond: Compare(HowOften(when: Damage(source: [], to: [Among(You)], combat: true),
        during: SinceYourLastTurn), Eq, N(0)),
      then: [GainLife(who: You, amount: N(10))])]))]),
]"#;

fn scene() -> Scenario {
    Scenario::new().define(CARDS)
}

// What regenerates isn't destroyed, nor is what an Aura with umbra armor saves.
// [CR 614.6, 701.8b, 701.19a, 702.89a]
#[test]
fn destroyed_this_way() {
    let s = scene().battlefield(A, "Small; Large; Watcher").hand(A, "Shield; Guard; Wrath");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Shield", "Large").resolve();
    s.cast(A, "Wrath");
    let mut t = s.clone();
    s.resolve();
    assert_eq!((s.life(A), s.names(A, Zone::Battlefield)), (22, vec!["Large".to_string()]));
    t.resolve();
    assert_eq!(t.life(A), 22);

    let s = scene().battlefield(A, "Small; Large").hand(A, "Guard; Wrath");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Guard", "Large").resolve();
    s.cast(A, "Wrath").resolve();
    assert_eq!((s.life(A), s.names(A, Zone::Battlefield)), (21, vec!["Large".to_string()]));
}
// It is destroyed wherever it goes then, but it isn't put into a graveyard. [CR 614.6]
#[test]
fn it_went_elsewhere() {
    for (spell, life) in [("Wrath", 22), ("Bury", 21)] {
        let s = scene().battlefield(A, "Small; Large; No Graves").hand(A, spell);
        let mut s = s.start(A, PrecombatMain);
        s.cast(A, spell).resolve();
        assert_eq!((s.life(A), s.names(A, Zone::Exile).len()), (life, 1), "{spell}");
    }
}
// Neither of two creatures "controlled by the same player" is a legal target once they aren't,
// but one is if the other one is gone. [CR 608.2b]
#[test]
fn not_controlled_by_the_same_player_any_more() {
    for (response, left) in [("Take", 2), ("Shoot", 0), ("Weaken", 0)] {
        let s = scene().battlefield(B, "Small; Other Small").hand(A, "Both; Take; Shoot; Weaken");
        let mut s = s.start(A, PrecombatMain);
        s.begin_cast(A, "Both").target(&["Small"]).target(&["Other Small"]).pay();
        s.cast_at(A, response, "Small").resolve().resolve();
        let there = [A, B].map(|p| s.names(p, Zone::Battlefield).len());
        assert_eq!(there.iter().sum::<usize>(), left, "{response}");
    }
}
// A creature with power 5 is none that a spell for creatures with power 2 or less could target.
// [CR 115.1, 603.4, 707.10d]
#[test]
fn what_that_spell_could_target() {
    for (other, spell, life) in
        [("Small", "Weaken", 21), ("Large", "Weaken", 20), ("Large", "Shoot", 21)]
    {
        let s = scene().battlefield(A, &format!("Watcher; {other}")).hand(A, spell);
        let mut s = s.start(A, PrecombatMain);
        s.cast_at(A, spell, "Watcher").resolve();
        assert_eq!(s.life(A), life, "{other}, {spell}");
    }
}
// What happened during that turn doesn't count, all turns after it do. [CR 608.2i]
#[test]
fn since_your_last_turn() {
    let s = Scenario::of(3).define(CARDS).battlefield(A, "Peace").battlefield(B, "Small");
    let s = [A, B, C].into_iter().fold(s, |s, p| s.library(p, "9 Forest"));
    let mut s = s.start(A, PrecombatMain);
    s.activate("Peace").resolve();
    assert_eq!(s.life(A), 30);
    s.to_turn(B, PrecombatMain);
    s.attack_at(&[("Small", "A")]).to(PostcombatMain);
    assert_eq!(s.life(A), 29);
    s.to_turn(C, PrecombatMain);
    s.to_turn(A, PrecombatMain).activate("Peace").resolve();
    assert_eq!(s.life(A), 29);
    s.to_turn(B, PrecombatMain);
    s.to_turn(A, PrecombatMain).activate("Peace").resolve();
    assert_eq!(s.life(A), 39);
}
// The spell is what it says as it becomes cast, so that cascade triggers. [CR 601.2i, 702.85a]
#[test]
fn a_spell_that_gives_itself_cascade() {
    for (yard, stack) in [("", 1), ("Small", 2)] {
        let s = scene().graveyard(A, yard).hand(A, "Marauder").library(A, "3 Small");
        let mut s = s.start(A, PrecombatMain);
        s.cast(A, "Marauder");
        assert_eq!(s.stack().len(), stack, "{yard}");
    }
}
// It takes from the flashback cost, and there only from generic mana, not from what something else
// adds to it. [CR 118.7a, 118.9d, 601.2f]
#[test]
fn flashback_costs_less() {
    for (spell, sphere, lands) in
        [("Echo", false, 1), ("Echo", true, 2), ("Dear Echo", false, 2), ("Dear Echo", true, 3)]
    {
        for has in [lands - 1, lands] {
            let more = if sphere { "; Sphere" } else { "" };
            let s = scene().battlefield(A, &format!("Stone; {has} Forest{more}"));
            let s = s.graveyard(A, spell).start(A, PrecombatMain);
            assert_eq!(s.offers(spell), has == lands, "{spell}, {sphere}, {has} lands");
        }
        let more = if sphere { "; Sphere" } else { "" };
        let s = scene().battlefield(A, &format!("Stone; 4 Forest{more}"));
        let mut s = s.graveyard(A, spell).start(A, PrecombatMain);
        s.cast(A, spell).resolve();
        let tapped = (1..=4).filter(|n| s.tapped(&format!("Forest#{n}"))).count();
        assert_eq!((s.life(A), tapped), (21, lands), "{spell}, {sphere}");
    }
}
// The same for any other alternative cost. [CR 118.7a, 702.152a]
#[test]
fn blitz_costs_less() {
    for (lands, can) in [(1, false), (2, true)] {
        let s = scene().battlefield(A, &format!("Stone; Sphere; {lands} Forest"));
        let s = s.hand(A, "Blitzer").start(A, PrecombatMain);
        assert_eq!(s.offers("Blitzer"), can, "{lands}");
    }
}
// Two that dealt less don't count together, but all that one of them dealt does. [CR 608.2i]
#[test]
fn how_much_one_source_dealt() {
    for (attackers, life) in [(&["Large"][..], 30), (&["Middle One", "Middle Two"], 20)] {
        let s = scene().define(
            r#"[(name: "Middle One", types: [Creature], power: 3, toughness: 3),
              (name: "Middle Two", types: [Creature], power: 3, toughness: 3)]"#,
        );
        let s = s.battlefield(A, "Cult; Large; Middle One; Middle Two").library(B, "9 Forest");
        let mut s = s.start(A, PrecombatMain);
        s.attack(attackers).to(PostcombatMain).to(End);
        while !s.stack().is_empty() {
            s.resolve();
        }
        assert_eq!(s.life(A), life, "{attackers:?}");
    }
}

/// Spells that change targets, and some whose targets have to go together.
fn aims() -> Scenario {
    aims_with(0)
}
fn aims_with(seed: u64) -> Scenario {
    let change = |name, how| {
        format!(
            r#"(name: "{name}", mana_cost: "{{0}}", types: [Instant], abilities: [
                 Spell(targets: [(what: [In(Stack), Spell])], effects: [
                   ChangeTargets(what: Target(0), how: {how})])])"#
        )
    };
    let all = [("Any", "New"), ("Swap", "All"), ("One of Them", "One"), ("Chance", "Random")];
    let all = all.map(|(name, how)| change(name, how)).join(",");
    Scenario::with(|c| c.seed = seed).define(&format!(
        r#"[{all},
          (name: "Mine", types: [Creature], power: 1, toughness: 1),
          (name: "Mine Too", types: [Creature], power: 1, toughness: 1),
          (name: "Mine as Well", types: [Creature], power: 1, toughness: 1),
          (name: "Theirs", types: [Creature], power: 1, toughness: 1),
          (name: "Theirs Too", types: [Creature], power: 1, toughness: 1),
          (name: "Big", mana_cost: "{{7}}", types: [Creature], power: 7, toughness: 7),
          (name: "Both", mana_cost: "{{0}}", types: [Sorcery], abilities: [
            Spell(targets: [(what: [Type(Creature)], min: N(2), max: N(2), together: [SamePlayer])],
              effects: [Destroy(Target(0))])]),
          (name: "Split", mana_cost: "{{0}}", types: [Sorcery], abilities: [
            Spell(targets: [(what: [Type(Creature)], min: N(2), max: N(2), divide: N(3),
              together: [SamePlayer])], effects: [Damage(to: Target(0), amount: Divided)])]),
          (name: "Take", mana_cost: "{{0}}", types: [Instant], abilities: [
            Spell(targets: [(what: [Type(Creature)])], effects: [
              Lasting(what: Target(0), does: [Control(You)], until: Forever)])]),
          (name: "Six at Most", mana_cost: "{{0}}", types: [Sorcery], abilities: [
            Spell(targets: [(what: [Type(Creature)], min: N(0), max: N(9),
              together: [Total(ManaValue, Le, N(6))])], effects: [Destroy(Target(0))])]),
        ]"#
    ))
}
// New targets have to be "controlled by the same player" too. [CR 115.7d, 115.7e]
#[test]
fn new_targets_that_go_together() {
    let s = aims().battlefield(A, "Mine; Mine Too").battlefield(B, "Theirs; Theirs Too");
    let mut s = s.hand(A, "Both; Any").start(A, PrecombatMain);
    s.begin_cast(A, "Both").target(&["Mine"]).target(&["Mine Too"]).pay();
    s.cast_at(A, "Any", "Both").pass().pass().expects(A, Reason::NewTargets);
    assert_eq!(s.candidates().len(), 4);
    s.target(&["Theirs"]).expects(A, Reason::NewTargets);
    assert_eq!(s.candidates(), ["Theirs Too"]);
    s.target(&["Theirs Too"]).resolve();
    assert_eq!(s.names(A, Zone::Battlefield).len(), 2);
    assert!(s.names(B, Zone::Battlefield).is_empty());
}
// Leaving all of them as they are is possible even if they are illegal by now. [CR 115.7d]
#[test]
fn old_targets_that_no_longer_go_together() {
    let s = aims().battlefield(A, "Mine").battlefield(B, "Theirs; Theirs Too");
    let mut s = s.hand(A, "Both; Take; Any").start(A, PrecombatMain);
    s.begin_cast(A, "Both").target(&["Theirs"]).target(&["Theirs Too"]).pay();
    s.cast_at(A, "Take", "Theirs").resolve();
    s.cast_at(A, "Any", "Both").pass().pass().expects(A, Reason::NewTargets);
    // The other one can stay only if the first one does.
    let mut can = s.candidates();
    can.sort();
    assert_eq!(can, ["Mine", "Theirs"]);
    s.target(&["Theirs"]).expects(A, Reason::NewTargets);
    let mut can = s.candidates();
    can.sort();
    assert_eq!(can, ["Mine", "Theirs Too"]);
    s.target(&["Theirs Too"]).resolve();
    let there = [A, B].map(|p| s.names(p, Zone::Battlefield).len());
    assert_eq!(there, [2, 1], "it did nothing");
}
// Each share needs another target, and they still have to go together. [CR 115.7a, 115.7f]
#[test]
fn all_targets_changed_together() {
    let s = aims().battlefield(A, "Mine; Mine Too; Mine as Well").battlefield(B, "Theirs");
    let mut s = s.hand(A, "Split; Swap").start(A, PrecombatMain);
    s.begin_cast(A, "Split").target(&["Mine"]).target(&["Mine Too"]);
    s.divide(&[("Mine", 1), ("Mine Too", 2)]).pay();
    s.cast_at(A, "Swap", "Split").pass().pass().expects(A, Reason::NewTargets);
    let mut can = s.candidates();
    can.sort();
    assert_eq!(can, ["Mine Too", "Mine as Well"]);
    s.target(&["Mine as Well"]).expects(A, Reason::NewTargets);
    assert_eq!(s.candidates(), ["Mine"]);
    s.target(&["Mine"]).resolve();
    assert_eq!(s.names(A, Zone::Battlefield), ["Mine Too"]);
}
// Only one that leaves the targets together can be the new one. [CR 115.7b]
#[test]
fn one_target_changed_among_several() {
    let s = aims().battlefield(A, "Mine; Mine Too; Mine as Well").battlefield(B, "Theirs");
    let mut s = s.hand(A, "Both; One of Them").start(A, PrecombatMain);
    s.begin_cast(A, "Both").target(&["Mine"]).target(&["Mine Too"]).pay();
    s.cast_at(A, "One of Them", "Both").pass().pass().expects(A, Reason::WhichTarget);
    let first = s.options()[0];
    s.choose(first).expects(A, Reason::NewTargets);
    assert_eq!(s.candidates(), ["Mine as Well"]);
}
// [CR 115.7e]
#[test]
fn targets_at_random_that_go_together() {
    for seed in 0..12 {
        let s =
            aims_with(seed).battlefield(A, "Mine; Mine Too").battlefield(B, "Theirs; Theirs Too");
        let mut s = s.hand(A, "Both; Chance").start(A, PrecombatMain);
        s.begin_cast(A, "Both").target(&["Mine"]).target(&["Mine Too"]).pay();
        s.cast_at(A, "Chance", "Both").resolve().resolve();
        let mut there = [A, B].map(|p| s.names(p, Zone::Battlefield).len());
        there.sort();
        assert_eq!(there, [0, 2], "{seed}");
    }
}
// "With total mana value 6 or less" is about a single target too. [CR 115.7d]
#[test]
fn a_new_target_with_a_limited_total() {
    let s = aims().battlefield(A, "Mine").battlefield(B, "Theirs; Big");
    let mut s = s.hand(A, "Six at Most; Any").start(A, PrecombatMain);
    s.begin_cast(A, "Six at Most").target(&["Mine"]).target(&[]).pay();
    s.cast_at(A, "Any", "Six at Most").pass().pass().expects(A, Reason::NewTargets);
    let mut can = s.candidates();
    can.sort();
    assert_eq!(can, ["Mine", "Theirs"]);
}

const WAYS: &str = r#"[
  (name: "Zap", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [GainLife(who: You, amount: N(1))])]),
  (name: "Blue Zap", mana_cost: "{U}", types: [Instant], abilities: [
    Spell(effects: [GainLife(who: You, amount: N(1))])]),
  (name: "Bottomless Crypt", types: [Enchantment], abilities: [
    MayPlayFrom(from: Graveyard, what: [Type(Instant)])]),
  (name: "Daily Crypt", types: [Enchantment], abilities: [
    MayPlayFrom(from: Graveyard, what: [Type(Instant)], once: true)]),
  (name: "Once More", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(targets: [(what: [Type(Instant), In(Graveyard)])], effects: [
      Note(what: Target(0), slot: "it"),
      Rules(rules: [MayPlay(what: Slot("it"), from: Graveyard),
        Replace(would: Move(what: [Among(Now(Slot("it")))], from: Stack, to: Graveyard),
          does: [To(zone: Exile)])])])]),
  (name: "Any Way", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(targets: [(what: [Type(Instant), In(Graveyard)])], effects: [
      Note(what: Target(0), slot: "it"),
      Rules(rules: [MayPlay(what: Slot("it"), from: Graveyard),
        AnyMana(of: Some(Spells(cast_by: Some(You), what: [Among(Now(Slot("it")))])))])])]),
  (name: "One of Them", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Note(what: All([Type(Instant), In(Graveyard)]), slot: "all"),
      Rules(rules: [MayPlay(what: Slot("all"), from: Graveyard, once: true)])])]),
  (name: "Smash", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(targets: [(what: [Type(Enchantment)])], effects: [Destroy(Target(0))])]),
  (name: "Right Now", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(targets: [(what: [Type(Instant), In(Graveyard)])], effects: [
      CastFree(what: Target(0))])]),
]"#;
// Only what goes with the permission that is used applies to the spell. [CR 400.7h, 601.3]
#[test]
fn cast_because_of_one_of_two_effects() {
    for (by, zone, again) in
        [("Daily Crypt", Zone::Graveyard, false), ("Once More", Zone::Exile, true)]
    {
        let s = Scenario::new().define(WAYS).battlefield(A, "Daily Crypt").graveyard(A, "Zap; Zap");
        let mut s = s.hand(A, "Once More").start(A, PrecombatMain);
        let zap = s.find(Zone::Graveyard, A, "Zap");
        let source = s.find(Zone::Hand, A, "Once More");
        s.begin_cast(A, "Once More").answer(Answer::Select(vec![zap.into()])).pass().pass();
        s.choose(Choice::Cast(zap)).expects(A, Reason::Permission);
        let crypt = s.permanent("Daily Crypt");
        let because = |c: &Choice| matches!(c, Choice::Because { obj, .. } if (*obj == crypt) == (by == "Daily Crypt"));
        assert_ne!(source, crypt);
        let options = s.options();
        assert_eq!(options.len(), 2, "{options:?}");
        s.choose(*options.iter().find(|c| because(c)).unwrap()).pay().pass().pass();
        assert_eq!(s.life(A), 21);
        assert_eq!(
            s.names(A, zone).iter().filter(|n| *n == "Zap").count(),
            if again { 1 } else { 2 }
        );
        // The other Zap can be cast only if the enchantment hasn't been used.
        assert_eq!(s.offers("Zap"), again, "{by}");
    }
}
// One that lets them cast only one card isn't used up by what is cast because of another one.
// [CR 601.3]
#[test]
fn not_used_up() {
    for (by, left) in [("Bottomless Crypt", true), ("One of Them", false)] {
        let s = Scenario::new().define(WAYS).graveyard(A, "Zap; Blue Zap");
        let s = s.battlefield(A, "Bottomless Crypt; Island").hand(A, "One of Them; Smash");
        let mut s = s.start(A, PrecombatMain);
        s.cast(A, "One of Them").resolve();
        let zap = s.find(Zone::Graveyard, A, "Zap");
        s.choose(Choice::Cast(zap)).expects(A, Reason::Permission);
        let crypt = s.permanent("Bottomless Crypt");
        let options = s.options();
        let is = |c: &&Choice| matches!(c, Choice::Because { obj, .. } if (*obj == crypt) == left);
        s.choose(*options.iter().find(is).unwrap()).pay().pass().pass();
        // Without the enchantment it is only the other effect that can allow it.
        s.cast_at(A, "Smash", "Bottomless Crypt").resolve();
        assert_eq!(s.offers("Blue Zap"), left, "{by}");
    }
}
// Mana of any type can be spent only on what is cast because of the effect that says so, so
// nobody is asked if there is no other way to pay for it. [CR 400.7h, 609.4b]
#[test]
fn the_only_way_to_pay_for_it() {
    let s = Scenario::new().define(WAYS).battlefield(A, "Bottomless Crypt; Forest");
    let mut s = s.graveyard(A, "Blue Zap").hand(A, "Any Way").start(A, PrecombatMain);
    s.cast_at(A, "Any Way", "Blue Zap").resolve();
    s.cast(A, "Blue Zap").resolve();
    assert_eq!(s.life(A), 21);
}
// What another effect casts isn't cast "this way". [CR 400.7h, 608.2g]
#[test]
fn cast_as_an_effect_says() {
    let s = Scenario::new().define(WAYS).graveyard(A, "Zap").hand(A, "Once More; Right Now");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Once More", "Zap").resolve();
    s.cast_at(A, "Right Now", "Zap").pass().pass().expects(A, Reason::CastNow);
    s.select(&["Zap"]).resolve();
    assert_eq!(s.life(A), 21);
    assert!(s.names(A, Zone::Exile).is_empty());
}
