//! What abilities say about their own costs, life instead of mana of a color, and what was in
//! combat with something that has left.

use Step::*;
use mtg_cards::scenario::*;
use mtg_engine::{commanders::CommanderGame, decision::Reason};

const CARDS: &str = r#"[
  // What else an effect says about a card that it lets a player cast.
  (name: "Thief", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [
      Move(what: Target(0), to: Exile, slot: "it"),
      Rules(rules: [MayPlay(what: Slot("it")),
        AnyMana(of: Spells(cast_by: You, what: [Among(Slot("it"))]))], until: Forever)])]),
  (name: "Tax", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [
      Move(what: Target(0), to: Exile, slot: "it"),
      Rules(rules: [MayPlay(what: Slot("it"), by_owner: true),
        CostChange(of: Spells(what: [Among(Slot("it"))]), by: More([Mana("{2}")]))],
        until: Forever)])]),
  (name: "Once More", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(targets: [(what: [In(Graveyard)])], effects: [
      Move(what: Target(0), to: Exile, slot: "it"),
      Rules(rules: [MayPlay(what: Slot("it"))]),
      Rules(rules: [Replace(would: Move(what: [Among(Slot("it"))], from: Stack, to: Graveyard),
        does: [To(zone: Exile)])])])]),
  (name: "Vault", mana_cost: "{0}", types: [Artifact], abilities: [
    Activated(cost: [], body: (targets: [(what: [Type(Creature)])], effects: [
      Move(what: Target(0), to: Exile, slot: "it"), Link("it")])),
    MayPlay(what: Linked("it")),
    AnyMana(of: Spells(cast_by: You, what: [Among(Linked("it"))]))]),
  (name: "Take Back", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [Move(what: Target(0), to: Hand)])]),
  (name: "Flames", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Damage(to: All([Type(Creature)]), amount: N(1))])]),
  (name: "Sympathy", types: [Enchantment], abilities: [
    Triggered(when: Damage(source: [], to: [Type(Creature)]), together: true,
      body: (effects: [GainLife(who: You, amount: TriggeringAmount)]))]),
  // Abilities that cost less.
  (name: "Channel Land", types: [Land], abilities: [
    Activated(cost: [Mana("{3}"), Discard(what: [This])], zone: Hand,
      costs: [(by: Less(mana: "{1}"), times: Count(All([Type(Creature), ControlledBy(You)])))],
      body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Heavy Blade", types: [Artifact], subtypes: ["Equipment"], abilities: [
    Named(word: Equip, cost: [Mana("{3}")],
      costs: [(by: Less(mana: "{2}"), only_if: Is(Target(0), [Color(Green)]))])]),
  (name: "Weigh", types: [Artifact], abilities: [
    Activated(cost: [Mana("{4}")],
      costs: [(by: Less(mana: "{1}"), times: Power(Target(0)))],
      body: (targets: [(what: [Type(Creature)])], effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Two Abilities", types: [Artifact], abilities: [
    Activated(cost: [Mana("{1}")], costs: [(by: Less(mana: "{1}"))],
      body: (effects: [GainLife(who: You, amount: N(1))])),
    Activated(cost: [Mana("{1}")], body: (effects: [GainLife(who: You, amount: N(10))]))]),
  (name: "Fitting", types: [Enchantment], abilities: [
    CostChange(of: Abilities(activated_by: You, word: Equip, targets: [This]), by: Less(mana: "{3}"))]),
  (name: "Champion", types: [Creature], power: 1, toughness: 1, abilities: [
    CostChange(of: Abilities(activated_by: You, word: Equip, targets: [This]), by: Less(mana: "{3}"))]),
  (name: "Protected Folk", types: [Creature], power: 1, toughness: 1, abilities: [
    CostChange(of: Abilities(activated_by: Opponents, targets: [This]), by: More([Mana("{1}")]))]),
  (name: "Prod", types: [Artifact], abilities: [
    Activated(cost: [Mana("{0}")], body: (targets: [(what: [Type(Creature)])],
      effects: [GainLife(who: You, amount: N(1))]))]),
  // What is being cast.
  (name: "By Its Power", types: [Enchantment], abilities: [
    CostChange(of: Spells(cast_by: You, what: [Type(Creature)]), by: Less(mana: "{1}"), times: Power(Triggering))]),
  (name: "Four Four", mana_cost: "{5}", types: [Creature], power: 4, toughness: 4),
  (name: "Tower", types: [Land], subtypes: ["Urza's", "Tower"]),
  (name: "Bear Walk", types: [Enchantment], abilities: [
    Activated(cost: [Mana("{0}")], body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "March", mana_cost: "{4}", types: [Sorcery], abilities: [
    AdditionalCost([Exile(what: [In(Hand), OwnedBy(You), Color(White), Other], count: OrMore(N(0)), early: true, slot: "exiled")]),
    CostChange(by: Less(mana: "{2}"), times: Count(PaidWith("exiled"))),
    Spell(effects: [GainLife(who: You, amount: N(1))])]),
  (name: "Ur", mana_cost: "{9}", types: [Creature], supertypes: [Legendary], power: 9, toughness: 9, abilities: [
    CostChange(of: Spells(cast_by: You, what: [Type(Creature), Other]), by: Less(mana: "{1}"), in_command_zone: true)]),
  (name: "One More", mana_cost: "{2}", types: [Creature], power: 1, toughness: 1),
  // Life for mana.
  (name: "Krrik", types: [Enchantment], abilities: [LifeFor([Black])]),
  (name: "Dark One", mana_cost: "{1}{B}{B}", types: [Artifact]),
  (name: "Half Dark", mana_cost: "{W/B}", types: [Artifact]),
  (name: "Dark Work", types: [Artifact], abilities: [
    Activated(cost: [Mana("{B}")], body: (effects: [GainLife(who: You, amount: N(10))]))]),
  (name: "Dark Tax", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [MayPay(cost: [Mana("{B}")], then: [GainLife(who: You, amount: N(10))])])]),
  // Combat that was.
  (name: "Bitter End", types: [Creature], power: 0, toughness: 1, abilities: [
    Triggered(when: Moves(what: [This], from: Battlefield, to: Graveyard), body: (effects: [
      Destroy(All([Type(Creature), OneOf([BlockingWhat(This), BlockedByWhat(This)])]))]))]),
  (name: "Claws", types: [Creature], power: 5, toughness: 4, abilities: [
    Triggered(when: Moves(what: [Type(Creature), BlockingWhat(This)], from: Battlefield, to: Graveyard), body: (
      effects: [LoseLife(who: Controller(Triggering), amount: N(1))])),
    Triggered(when: Moves(what: [Type(Creature), BlockedByWhat(This)], from: Battlefield, to: Graveyard), body: (
      effects: [LoseLife(who: Controller(Triggering), amount: N(2))]))]),
  (name: "Last Stand", types: [Creature], power: 0, toughness: 1, abilities: [
    Activated(cost: [Sacrifice(what: [This])], body: (
      targets: [(what: [Type(Creature), BlockedByWhat(This)])], effects: [Destroy(Target(0))]))]),
  (name: "Domain", types: [Creature], abilities: [
    Defines([Base(power: BasicLandTypes(All([Type(Land), ControlledBy(You)])), toughness: N(9))])]),
  // Damage and shields.
  (name: "Each Its Own", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Damage(source: All([Type(Creature)]), to: Controller(Slot("source")), amount: N(1))])]),
  (name: "Remedy", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [AnyTarget], min: N(1), max: N(5), divide: N(5))], effects: [
      Rules(each: Target(0), rules: [Replace(would: Damage(to: [Among(Slot("it"))]),
        next: Damage(Divided), does: [Prevent(None)])])])]),
  (name: "Six To All", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Damage(to: Players, amount: N(6))])]),
  (name: "Hush", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [In(Stack), SourceIs([Type(Artifact)])])], effects: [Counter(Target(0))])]),
  (name: "Postpone", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [In(Stack), Spell])], effects: [
      CounterTo(what: Target(0), to: Exile),
      PutCounters(kind: "time", count: N(3), on: Those(Now(Target(0)), [In(Exile)]))])]),
]"#;
fn scene() -> Scenario {
    Scenario::new().define(CARDS).library(A, "9 Forest").library(B, "9 Forest")
}
fn has(s: &Play, p: PlayerId, name: &str) -> usize {
    s.names(p, Zone::Battlefield).iter().filter(|n| *n == name).count()
}
fn tapped(s: &Play) -> usize {
    let all = s.game.observe(A).battlefield;
    all.iter().filter(|o| o.tapped).count()
}

// ---- Abilities that cost less ----

// "This ability costs {1} less to activate for each creature you control", from a hand too, and
// not less than nothing. [CR 118.7c, 601.2f, 602.2b]
#[test]
fn an_ability_that_costs_less_for_each() {
    for (creatures, lands) in [(0, 3), (2, 1), (5, 0)] {
        let s = scene().hand(A, "Channel Land").battlefield(A, &format!("{creatures} Memnite"));
        let play = |n: usize| {
            let s = s.clone().battlefield(A, &format!("{n} Forest"));
            s.start(A, PrecombatMain)
        };
        let mut can = play(lands);
        can.activate("Channel Land").pay().resolve();
        assert_eq!((can.life(A), tapped(&can)), (21, lands));
        if lands > 0 {
            let few = play(lands - 1);
            let it = few.find(Zone::Hand, A, "Channel Land");
            let of = |c: &Choice| matches!(c, Choice::Activate { obj, .. } if *obj == it);
            assert!(!few.options().iter().any(of));
        }
    }
}
// "This ability costs {2} less to activate if it targets a green creature": it can be activated
// for that, and costs the whole sum with another target. [CR 601.2c, 601.2f, 702.6a]
#[test]
fn an_equip_ability_that_costs_less_for_some_targets() {
    let with = |lands: &str| {
        let s = scene().battlefield(A, "Heavy Blade; Llanowar Elves (tapped); Memnite");
        s.battlefield(A, lands).start(A, PrecombatMain)
    };
    let mut s = with("3 Island");
    s.activate("Heavy Blade").target(&["Llanowar Elves"]).pay().resolve();
    assert_eq!(tapped(&s), 2); // One land, and the Elves were.
    let mut s = with("3 Island");
    s.activate("Heavy Blade").target(&["Memnite"]).pay().resolve();
    assert_eq!(tapped(&s), 4);
    assert!(with("Island").can_activate("Heavy Blade"));
}
// "Where X is the power of the creature it targets." [CR 601.2f]
#[test]
fn an_ability_that_costs_less_by_a_targets_power() {
    let s = scene().battlefield(A, "Weigh; Hill Giant; Island");
    let mut s = s.start(A, PrecombatMain);
    s.activate("Weigh").target(&["Hill Giant"]).pay().resolve();
    assert_eq!((s.life(A), tapped(&s)), (21, 1));
}
// It is about this one ability only. [CR 601.2f]
#[test]
fn only_the_ability_that_says_so() {
    let s = scene().battlefield(A, "Two Abilities");
    let s = s.start(A, PrecombatMain);
    let options = s.options();
    let abilities = options.iter().filter_map(|c| match c {
        Choice::Activate { ability, .. } => Some(*ability),
        _ => None,
    });
    assert_eq!(abilities.collect::<Vec<_>>(), [0]);
}
// "Equip abilities you activate that target this creature cost {3} less", and "abilities your
// opponents activate that target this creature cost {1} more". [CR 601.2f]
#[test]
fn abilities_that_target_this() {
    let s = scene().battlefield(A, "Heavy Blade; Champion; Memnite; Forest");
    let mut s = s.start(A, PrecombatMain);
    s.activate("Heavy Blade").target(&["Champion"]).pay().resolve();
    assert_eq!(tapped(&s), 0);
    let s = scene().battlefield(A, "2 Prod; Forest").battlefield(B, "Protected Folk; Memnite");
    let mut s = s.start(A, PrecombatMain);
    s.activate("Prod#1").target(&["Memnite"]).pay().resolve();
    assert_eq!(tapped(&s), 0);
    s.activate("Prod#2").target(&["Protected Folk"]).pay().resolve();
    assert_eq!(tapped(&s), 1);
}
// [CR 601.2f]
#[test]
fn less_by_what_is_being_cast() {
    let s = scene().battlefield(A, "By Its Power; Forest").hand(A, "Four Four");
    let mut s = s.start(A, PrecombatMain);
    s.cast_and_resolve(A, "Four Four");
    assert_eq!(has(&s, A, "Four Four"), 1);
    assert!(
        !scene()
            .battlefield(A, "Forest")
            .hand(A, "Four Four")
            .start(A, PrecombatMain)
            .offers("Four Four")
    );
}

// "You may exile any number of white cards from your hand. This spell costs {2} less to cast for
// each card exiled this way": they are chosen before the total cost is known, and exiled as it is
// paid. [CR 601.2b, 601.2f, 601.2h]
#[test]
fn less_for_each_card_exiled_to_cast_it() {
    let s = scene().battlefield(A, "2 Forest").hand(A, "March; 3 Glory Seeker; Memnite");
    let mut s = s.start(A, PrecombatMain);
    s.begin_cast(A, "March").select(&["Glory Seeker"]).pay().resolve();
    assert_eq!((s.life(A), tapped(&s), s.names(A, Zone::Hand).len()), (21, 2, 3));
    // More than it takes.
    let mut s = scene().hand(A, "March; 3 Glory Seeker").start(A, PrecombatMain);
    s.begin_cast(A, "March")
        .select(&["Glory Seeker#1", "Glory Seeker#2", "Glory Seeker#3"])
        .pay()
        .resolve();
    assert_eq!((s.life(A), s.names(A, Zone::Hand).len()), (21, 0));
    // None at all, with enough mana, and not with too few.
    let mut s =
        scene().battlefield(A, "4 Forest").hand(A, "March; Glory Seeker").start(A, PrecombatMain);
    s.begin_cast(A, "March").select(&[]).pay().resolve();
    assert_eq!((s.life(A), tapped(&s)), (21, 4));
    assert!(
        !scene()
            .battlefield(A, "Forest")
            .hand(A, "March; Glory Seeker")
            .start(A, PrecombatMain)
            .offers("March")
    );
}

// "Eminence — As long as this is in the command zone or on the battlefield, other creature spells
// you cast cost {1} less to cast." [CR 113.6b, 207.2c, 601.2f]
#[test]
fn less_from_the_command_zone() {
    let s = Scenario::with(|c| c.commander = Some(CommanderGame::Commander))
        .define(CARDS)
        .commander(A, "Ur");
    let s = s.hand(A, "One More").battlefield(A, "Forest");
    let mut s = s.start(A, PrecombatMain);
    s.cast_and_resolve(A, "One More");
    assert_eq!(has(&s, A, "One More"), 1);
    let s = scene().battlefield(A, "Ur; Forest").hand(A, "One More");
    assert!(s.start(A, PrecombatMain).offers("One More"));
    // In no other zone.
    let s = scene().graveyard(A, "Ur").battlefield(A, "Forest").hand(A, "One More");
    assert!(!s.start(A, PrecombatMain).offers("One More"));
}

// ---- Life for mana ----

// "For each {B} in a cost, you may pay 2 life rather than pay that mana": for each of them by
// itself, for hybrid mana with black in it, and not for generic mana. [CR 107.4e, 118.9]
#[test]
fn life_for_black_mana() {
    let s = scene().battlefield(A, "Krrik; Swamp; Forest").hand(A, "Dark One; Half Dark");
    let mut s = s.start(A, PrecombatMain);
    s.begin_cast(A, "Dark One");
    while s.decision().reason == Reason::HowToPay {
        s.answer(Answer::Choose(1));
    }
    s.pay().resolve();
    assert_eq!((has(&s, A, "Dark One"), s.life(A)), (1, 16));
    // Nothing generic can be paid for like this.
    let s = scene().battlefield(A, "Krrik").hand(A, "Dark One; Half Dark");
    let mut s = s.start(A, PrecombatMain);
    assert!(!s.offers("Dark One") && s.offers("Half Dark"));
    s.cast(A, "Half Dark").resolve();
    assert_eq!(s.life(A), 18);
    // Only for the one who has it.
    let s = scene().battlefield(B, "Krrik").hand(A, "Half Dark");
    assert!(!s.start(A, PrecombatMain).offers("Half Dark"));
}
// Any cost: of an ability, and what a spell asks for as it resolves. [CR 118.1, 118.9, 119.4]
#[test]
fn life_for_black_mana_in_other_costs() {
    let s = scene().battlefield(A, "Krrik; Dark Work").hand(A, "Dark Tax").life(A, 5);
    let mut s = s.start(A, PrecombatMain);
    s.activate("Dark Work").resolve();
    assert_eq!(s.life(A), 13);
    s.cast(A, "Dark Tax").pass().pass();
    s.answer(Answer::YesNo(true));
    assert_eq!(s.life(A), 21);
    // With 1 life left, 2 can't be paid.
    let s = scene().battlefield(A, "Krrik; Dark Work").life(A, 1);
    assert!(!s.start(A, PrecombatMain).can_activate("Dark Work"));
}

// "The number of basic land types among lands you control": each once, and other land types don't
// count. [CR 205.3i, 305.6]
#[test]
fn basic_land_types() {
    let s = scene().battlefield(A, "Domain; 2 Forest; Watery Grave; Tower");
    let s = s.battlefield(B, "Mountain").start(A, PrecombatMain);
    assert_eq!(s.game.chars(s.permanent("Domain")).power, Some(3));
}

// ---- Combat that was ----

// "When this creature dies, destroy all creatures blocking or blocked by it": as it was then.
// [CR 608.2h, 603.10a]
#[test]
fn what_it_fought_as_it_died() {
    let s = scene().battlefield(A, "Bitter End; Hill Giant").battlefield(B, "2 Craw Wurm");
    let mut s = s.start(A, PrecombatMain);
    s.attack(&["Bitter End", "Hill Giant"]);
    s.block(&[("B's Craw Wurm#1", "Bitter End")]);
    s.to(CombatDamage).pass().pass();
    assert_eq!((has(&s, A, "Bitter End"), has(&s, B, "Craw Wurm")), (0, 1));
}
// "Whenever a creature blocking this creature dies": as it was before, also if both die.
// [CR 603.10a, 608.2h]
#[test]
fn what_blocked_it_dies() {
    for (blocker, left) in [("Memnite", 1), ("Craw Wurm", 0)] {
        let s = scene().battlefield(A, "Claws; Hill Giant").battlefield(B, "Memnite; Craw Wurm");
        let mut s = s.start(A, PrecombatMain);
        s.attack(&["Claws"]).block(&[(blocker, "Claws")]).to(EndCombat);
        assert_eq!((has(&s, A, "Claws"), s.life(B), s.life(A)), (left, 19, 20), "{blocker}");
    }
    let s = scene().battlefield(A, "Memnite").battlefield(B, "Claws");
    let mut s = s.start(A, PrecombatMain);
    s.attack(&["Memnite"]).block(&[("Claws", "Memnite")]).to(EndCombat);
    assert_eq!((has(&s, A, "Memnite"), s.life(A), s.life(B)), (0, 18, 20));
}
// A target that this creature blocked, for an ability whose cost was to sacrifice it.
// [CR 608.2b, 608.2h]
#[test]
fn what_it_blocked_as_it_was_sacrificed() {
    let s = scene().battlefield(A, "Hill Giant; Memnite").battlefield(B, "Last Stand");
    let mut s = s.start(A, PrecombatMain);
    s.attack(&["Hill Giant", "Memnite"]).block(&[("Last Stand", "Hill Giant")]);
    s.priority(B).activate("Last Stand").target(&["Hill Giant"]).pay();
    s.resolve();
    assert_eq!((has(&s, A, "Hill Giant"), has(&s, A, "Memnite")), (0, 1));
}

// ---- Damage, shields, and abilities ----

// "Each creature deals 1 damage to its controller." [CR 120.1]
#[test]
fn each_to_its_own_controller() {
    let s =
        scene().battlefield(A, "2 Memnite").battlefield(B, "Hill Giant").hand(A, "Each Its Own");
    let mut s = s.start(A, PrecombatMain);
    s.cast_and_resolve(A, "Each Its Own");
    assert_eq!((s.life(A), s.life(B)), (18, 19));
}
// "Prevent the next 5 damage that would be dealt this turn to any number of targets, divided as
// you choose." [CR 601.2d, 615.7]
#[test]
fn prevention_that_is_divided() {
    let s = scene().hand(A, "Remedy; Six To All");
    let mut s = s.start(A, PrecombatMain);
    s.begin_cast(A, "Remedy").target(&["A", "B"]);
    s.answer(Answer::Divide(vec![4, 1]));
    s.pay().resolve();
    s.cast_and_resolve(A, "Six To All");
    assert_eq!((s.life(A), s.life(B)), (18, 15));
}
// "Counter target activated ability from an artifact source." [CR 113.7]
#[test]
fn abilities_by_their_source() {
    let s = scene().battlefield(B, "Prod; Memnite; Bear Walk").hand(A, "2 Hush");
    let mut s = s.start(B, PrecombatMain);
    s.activate("Prod").target(&["Memnite"]).pay().pass();
    assert!(s.offers("Hush"));
    s.begin_cast(A, "Hush").target(&["Prod ability"]).resolve();
    assert_eq!(s.life(B), 20);
    s.priority(B).activate("Bear Walk").pass();
    assert!(!s.offers("Hush"));
}
// "If the spell is countered this way, exile it with three time counters on it instead of putting
// it into its owner's graveyard." [CR 122.1, 614.15]
#[test]
fn countered_and_put_off() {
    let s = scene().hand(A, "Memnite").hand(B, "Postpone");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Memnite").pass().cast_at(B, "Postpone", "Memnite").resolve();
    let there = s.game.observe(A).exile;
    let of = |name: &str| there.iter().find(|o| o.chars.name.as_ref() == name).expect("exiled");
    assert_eq!(of("Memnite").counters.values().copied().sum::<u32>(), 3);
}

// ---- What else is said about a card that may be cast ----

// "You may cast that card, and mana of any type can be spent to cast it." [CR 400.7h, 609.4b]
#[test]
fn mana_of_any_type_for_the_card_that_was_exiled() {
    for thief in ["Thief", "Vault"] {
        let s =
            Scenario::new().define(CARDS).battlefield(A, "4 Forest").battlefield(B, "Hill Giant");
        let mut s = match thief {
            "Vault" => s.battlefield(A, "Vault").start(A, PrecombatMain),
            _ => s.hand(A, "Thief").start(A, PrecombatMain),
        };
        match thief {
            "Vault" => s.activate("Vault").target(&["Hill Giant"]).resolve(),
            _ => s.cast_at(A, "Thief", "Hill Giant").resolve(),
        };
        assert!(s.offers("Hill Giant"), "{thief}");
        s.cast(A, "Hill Giant").resolve();
        assert!(s.names(A, Zone::Battlefield).contains(&"Hill Giant".to_string()), "{thief}");
        assert!(s.tapped("Forest#4"), "{thief}");
    }
}
// "Its owner may cast it. It costs {2} more to cast": only from there. [CR 400.7h, 601.2f]
#[test]
fn a_card_that_costs_more_from_exile() {
    let offered = |lands: usize| {
        let s = Scenario::new().define(CARDS).hand(A, "Tax").battlefield(A, "Hill Giant");
        let mut s = s.battlefield(A, &format!("{lands} Mountain")).start(A, PrecombatMain);
        s.cast_at(A, "Tax", "Hill Giant").resolve();
        (s.offers("Hill Giant"), s)
    };
    assert!(!offered(5).0);
    let (now, mut s) = offered(6);
    assert!(now);
    s.cast(A, "Hill Giant").resolve();
    assert!(s.tapped("Mountain#1") && s.tapped("Mountain#6"));
    assert!(s.names(A, Zone::Battlefield).contains(&"Hill Giant".to_string()));
}
// Once it is another object again, the effect doesn't find it. [CR 400.7, 400.7h]
#[test]
fn a_card_that_costs_more_no_longer() {
    let s = Scenario::new().define(CARDS).hand(A, "Tax; Take Back");
    let mut s = s.battlefield(A, "Memnite; 2 Mountain").start(A, PrecombatMain);
    s.cast_at(A, "Tax", "Memnite").resolve();
    s.cast(A, "Memnite").resolve();
    assert!(s.tapped("Mountain#1") && s.tapped("Mountain#2"));
    s.cast_at(A, "Take Back", "Memnite").resolve();
    s.cast(A, "Memnite").resolve();
    assert!(s.names(A, Zone::Battlefield).contains(&"Memnite".to_string()));
}
// "If that spell would be put into a graveyard, exile it instead", by an effect that begins
// together with the one that lets it be cast. [CR 400.7h, 614.1a]
#[test]
fn a_spell_that_is_exiled_after_it_was_cast() {
    let s = Scenario::new().define(CARDS).hand(A, "Once More").graveyard(A, "Take Back; Flames");
    let mut s = s.battlefield(A, "Memnite").start(A, PrecombatMain);
    s.cast_at(A, "Once More", "Take Back").resolve();
    s.cast_at(A, "Take Back", "Memnite").resolve();
    assert_eq!(s.names(A, Zone::Exile), ["Take Back"]);
    assert_eq!(s.names(A, Zone::Graveyard).len(), 2);
}

// "Whenever a creature is dealt damage": once for each of them, however many deal it. [CR 603.2c]
#[test]
fn each_creature_that_is_dealt_damage() {
    let start = |hand: &str| {
        let s = Scenario::new().define(CARDS).battlefield(A, "Sympathy; Craw Wurm").hand(A, hand);
        s.battlefield(B, "2 Hill Giant").start(A, PrecombatMain)
    };
    let triggered = |s: &mut Play| {
        while s.decision().reason == Reason::TriggerOrder {
            s.answer(Answer::Choose(0));
        }
        s.stack().len()
    };
    let mut s = start("Flames");
    s.cast_and_resolve(A, "Flames");
    assert_eq!(triggered(&mut s), 3);
    // Two blockers deal damage to one creature, which deals it to one of them: twice, not three
    // times, and all of the damage counts.
    let mut s = start("");
    s.attack(&["Craw Wurm"]);
    s.block(&[("Hill Giant#1", "Craw Wurm"), ("Hill Giant#2", "Craw Wurm")]);
    while s.decision().reason != Reason::CombatDamage {
        s.pass();
    }
    s.divide(&[("Hill Giant#1", 6), ("Hill Giant#2", 0)]);
    assert_eq!(triggered(&mut s), 2);
    s.resolve().resolve();
    assert_eq!(s.life(A), 20 + 6 + 6);
}
