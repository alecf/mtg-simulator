//! What effects do to characteristics and abilities, in odd corners.
//! CR 107.1b, 107.3j, 110.3, 110.4c, 112.3, 113.10a, 113.12, 301.5d, 303.4d, 602.4, 604.7, 607.1a.

use Step::*;
use mtg_cards::scenario::*;
use mtg_engine::types::CardType;

fn pt(s: &Play, name: &str) -> (i32, i32) {
    let c = s.game.chars(s.permanent(name));
    (c.power.unwrap(), c.toughness.unwrap())
}

const CARDS: &str = r#"[
    (name: "Newt", types: [Creature], power: 3, toughness: 4),
    (name: "Colossus", types: [Creature], power: 4, toughness: 4, abilities: [
        Activated(cost: [Mana("{0}")], body: (effects: [
            Lasting(what: This, does: [Boost(power: Power(This), toughness: Power(This))]),
        ])),
    ]),
    (name: "Weaken", mana_cost: "{X}", types: [Instant], abilities: [
        Spell(targets: [(what: [Type(Creature)])], effects: [
            Lasting(what: Target(0), does: [Boost(power: Times(-1, X))]),
        ]),
    ]),
    (name: "Total", mana_cost: "{0}", types: [Instant], abilities: [
        Spell(targets: [(what: [Type(Creature)])], effects: [
            GainLife(who: You, amount: Sum([Power(Target(0)), Toughness(Target(0))])),
        ]),
    ]),
    (name: "Trebuchet", types: [Artifact], subtypes: ["Equipment"], abilities: [
        Static(what: [Among(Host(This))], does: [Gain([
            Activated(cost: [Mana("{0}")], per_turn: 1, body: (effects: [
                GainLife(who: You, amount: N(1)),
            ])),
        ])]),
        Activated(cost: [Mana("{0}")], sorcery_speed: true, body: (
            targets: [(what: [Type(Creature)])],
            effects: [Attach(what: This, to: Target(0))],
        )),
    ]),
]"#;

fn scene() -> Scenario {
    Scenario::new().define(CARDS)
}

// [CR 107.1b, 107.1b#1, 110.3, 510.1a]
#[test]
fn power_below_zero() {
    let mut s = scene()
        .battlefield(A, "Newt; 5 Forest; Forest")
        .hand(A, "Weaken; Total; Giant Growth; Total")
        .start(A, PrecombatMain);
    s.cast(A, "Weaken").x(5).target(&["Newt"]).pay().resolve();
    assert_eq!(pt(&s, "Newt"), (-2, 4));
    s.cast_at(A, "Total", "Newt").resolve();
    assert_eq!(s.life(A), 22);
    s.attack(&["Newt"]).to(EndCombat);
    assert_eq!(s.life(B), 20);
    s.cast_at(A, "Giant Growth", "Newt").resolve();
    assert_eq!(pt(&s, "Newt"), (1, 7));
}

// [CR 107.1b, 107.1b#2]
#[test]
fn a_weak_viridian_joiner() {
    let mut s = scene()
        .battlefield(A, "Viridian Joiner; 2 Forest")
        .hand(A, "Weaken; Craw Wurm")
        .start(A, PrecombatMain);
    s.cast(A, "Weaken").x(2).target(&["Viridian Joiner"]).pay().resolve();
    assert_eq!(pt(&s, "Viridian Joiner"), (-1, 2));
    assert!(s.mana(A).is_empty());
    let id = s.permanent("Viridian Joiner");
    let tap =
        s.options().into_iter().find(|c| matches!(c, Choice::Activate { obj, .. } if *obj == id));
    if let Some(tap) = tap {
        s.choose(tap);
    }
    assert!(s.mana(A).is_empty());
}

// It doesn't become 4/-2 or -4/2. [CR 107.1b, 107.1b#3, 107.3i]
#[test]
fn a_weak_colossus() {
    let mut s =
        scene().battlefield(A, "Colossus; 6 Forest").hand(A, "Weaken").start(A, PrecombatMain);
    s.cast(A, "Weaken").x(6).target(&["Colossus"]).pay().resolve();
    s.activate("Colossus").resolve();
    assert_eq!(pt(&s, "Colossus"), (-2, 4));
}

// The X of the spell isn't that of the ability it gives. [CR 107.3j]
#[test]
fn x_in_an_ability_given() {
    let mut s = Scenario::new()
        .define(
            r#"[(name: "Teach", mana_cost: "{X}", types: [Instant], abilities: [
                Spell(targets: [(what: [Type(Creature)])], effects: [
                    GainLife(who: You, amount: X),
                    Lasting(what: Target(0), does: [Gain([
                        Activated(cost: [Mana("{0}")], body: (effects: [
                            GainLife(who: You, amount: X),
                            GainLife(who: You, amount: N(1)),
                        ])),
                    ])]),
                ]),
            ])]"#,
        )
        .battlefield(A, "Gray Ogre; 3 Forest")
        .hand(A, "Teach")
        .start(A, PrecombatMain);
    s.cast(A, "Teach").x(3).target(&["Gray Ogre"]).pay().resolve();
    assert_eq!(s.life(A), 23);
    s.activate("Gray Ogre").resolve();
    assert_eq!(s.life(A), 24);
}

// [CR 110.4c]
#[test]
fn a_permanent_without_types() {
    let mut s = Scenario::new()
        .define(
            r#"[(name: "Blank", mana_cost: "{0}", types: [Instant], abilities: [
                Spell(targets: [(what: [Not(Player)])], effects: [
                    Lasting(what: Target(0), does: [LoseCardTypes([Artifact])]),
                    Lasting(what: All([Not(Player)]), does: [Colors(colors: [Red])]),
                ]),
            ])]"#,
        )
        .battlefield(A, "Smoke; Winter Orb")
        .hand(A, "Blank")
        .library(B, "Island")
        .start(A, PrecombatMain);
    s.cast_at(A, "Blank", "Winter Orb").resolve();
    let c = s.game.chars(s.permanent("Winter Orb"));
    assert!(!c.types.is_permanent());
    // Effects on permanents still apply to it.
    assert!(c.colors.contains(mtg_engine::types::Color::Red));
    s.to_turn(B, Upkeep);
    assert!(s.game.chars(s.permanent("Winter Orb")).is(CardType::Artifact));
}

// A spell is what its card says, as changed by effects. [CR 112.3, 613.1]
#[test]
fn a_spell_that_is_made_red() {
    let mut s = Scenario::new()
        .define(
            r#"[
            (name: "Paint", types: [Artifact], abilities: [
                Static(what: [In(Stack), Type(Creature)], does: [Colors(colors: [Red])]),
            ]),
            (name: "Douse", mana_cost: "{0}", types: [Instant], abilities: [
                Spell(targets: [(what: [In(Stack), Spell, Color(Red)])], effects: [Counter(Target(0))]),
            ]),
        ]"#,
        )
        .battlefield(A, "2 Forest; Forest")
        .battlefield(B, "Paint")
        .hand(A, "Runeclaw Bear; Giant Growth")
        .hand(B, "Douse")
        .battlefield(A, "Gray Ogre")
        .start(A, PrecombatMain);
    s.cast_at(A, "Giant Growth", "Gray Ogre").priority(B);
    assert!(!s.offers("Douse"));
    s.resolve().cast(A, "Runeclaw Bear");
    s.cast(B, "Douse").target(&["Runeclaw Bear"]).resolve();
    assert_eq!(s.names(A, Zone::Graveyard), ["Giant Growth", "Runeclaw Bear"]);
}

// Only "has flying" is an ability. [CR 113.12, 113.12#1]
#[test]
fn petroglyphs() {
    let aura = |ability: &str| {
        let define = format!(
            r#"[(name: "Badge", types: [Enchantment], subtypes: ["Aura"], abilities: [
                Enchant([Type(Creature)]), {ability},
            ])]"#
        );
        let s = Scenario::new()
            .define(&define)
            .battlefield(A, "Muraganda Petroglyphs; Runeclaw Bear; Badge (on Runeclaw Bear)")
            .start(A, PrecombatMain);
        pt(&s, "Runeclaw Bear")
    };
    let host = "Static(what: [Among(Host(This))], does:";
    assert_eq!(aura(&format!("{host} [Gain([Keyword(Flying)])])")), (2, 2));
    assert_eq!(aura(&format!("{host} [Colors(colors: [Red])])")), (4, 4));
    let unblockable = "Cant(what: Block(whom: [Among(Host(This))]))";
    assert_eq!(aura(unblockable), (4, 4));
}

// The instructions belong to the ability added. Each Trebuchet gives an ability of its
// own, with its own limit. [CR 113.10a, 602.5c]
#[test]
fn limits_of_abilities_given() {
    let mut s = scene()
        .battlefield(A, "Newt; Trebuchet (on Newt); Trebuchet (on Newt)")
        .start(A, PrecombatMain);
    s.activate("Newt").resolve();
    assert!(s.can_activate("Newt"));
    s.activate("Newt").resolve();
    assert!(!s.can_activate("Newt"));
    assert_eq!(s.life(A), 22);
}

// Its controller and the creature's controller each have their own ability to activate.
// [CR 301.5d]
#[test]
fn equipment_on_a_stolen_creature() {
    let mut s = scene()
        .battlefield(A, "Newt; Trebuchet (on Newt)")
        .battlefield(B, "7 Island")
        .hand(B, "Blatant Thievery")
        .start(B, PrecombatMain);
    s.cast_at(B, "Blatant Thievery", "Newt").resolve();
    let owner = |s: &Play, name| s.game.object(s.permanent(name)).unwrap().controller;
    assert_eq!((owner(&s, "Newt"), owner(&s, "Trebuchet")), (Some(B), Some(A)));
    assert!(s.can_activate("Newt") && !s.can_activate("Trebuchet"));
    s.priority(A);
    assert!(!s.can_activate("Newt"));
    s.priority(B).activate("Newt").resolve();
    assert_eq!((s.life(A), s.life(B)), (20, 21));
}

// [CR 303.4d]
#[test]
fn one_thing_to_enchant() {
    let mut s = Scenario::new()
        .define(
            r#"[
            (name: "Plaque", types: [Enchantment], subtypes: ["Aura"], abilities: [Enchant([])]),
            (name: "Loop", mana_cost: "{0}", types: [Instant], abilities: [
                Spell(targets: [(what: [Not(Player)])], effects: [
                    Attach(what: Target(0), to: Target(0)),
                ]),
            ]),
            (name: "Scatter", mana_cost: "{0}", types: [Instant], abilities: [
                Spell(targets: [(what: [Not(Player)])], effects: [
                    Attach(what: Target(0), to: All([Type(Land)])),
                ]),
            ]),
        ]"#,
        )
        .battlefield(A, "Gray Ogre; Plaque (on Gray Ogre)")
        .battlefield(B, "Forest; Island")
        .hand(B, "Loop; Scatter")
        .start(A, PrecombatMain);
    let host = |s: &Play| s.game.object(s.permanent("Plaque")).unwrap().attached;
    s.cast_at(B, "Loop", "Plaque").resolve();
    assert_eq!(host(&s), Some(s.permanent("Gray Ogre").into()));
    s.cast_at(B, "Scatter", "Plaque").pass().pass().expects(A, Reason::Enchant);
    assert_eq!(s.candidates(), ["Forest", "Island"]);
    s.select(&["Island"]);
    assert_eq!(host(&s), Some(s.permanent("Island").into()));
}

// [CR 602.4, 611.2c]
#[test]
fn a_tax_that_comes_too_late() {
    let mut s = Scenario::new()
        .define(
            r#"[(name: "Tollgate", types: [Artifact], abilities: [
                Activated(cost: [Mana("{0}")], body: (effects: [Rules(rules: [
                    CostChange(of: Spells(), by: More([Mana("{1}")])),
                ])])),
            ])]"#,
        )
        .battlefield(A, "Tollgate")
        .battlefield(B, "2 Mountain")
        .hand(B, "2 Shock")
        .start(B, PrecombatMain);
    s.cast_at(B, "Shock", "A").priority(A).activate("Tollgate").resolve().resolve();
    assert_eq!(s.life(A), 18);
    s.priority(B);
    assert!(!s.offers("Shock"));
}

// What was exiled is gone, so its power isn't known to a static ability. [CR 604.7]
#[test]
fn a_static_ability_about_something_gone() {
    let mut s = Scenario::new()
        .define(
            r#"[
            (name: "Mimic", mana_cost: "{0}", types: [Artifact, Creature], power: 0, toughness: 1, abilities: [
                Triggered(when: Moves(what: [This], to: Battlefield), body: (
                    targets: [(what: [In(Graveyard), Type(Creature)])],
                    effects: [Move(what: Target(0), to: Exile, slot: "it"), Link("it")],
                )),
                Static(does: [Boost(power: Power(Linked("it")))]),
            ]),
            (name: "Recall", mana_cost: "{0}", types: [Instant], abilities: [
                Spell(effects: [Move(what: All([In(Exile)]), to: Hand)]),
            ]),
        ]"#,
        )
        .graveyard(A, "Craw Wurm")
        .hand(A, "Mimic; Recall")
        .start(A, PrecombatMain);
    s.cast_and_resolve(A, "Mimic").target(&["Craw Wurm"]).resolve();
    assert_eq!(pt(&s, "Mimic"), (6, 1));
    s.cast_and_resolve(A, "Recall");
    assert_eq!(pt(&s, "Mimic"), (0, 1));
}

// The first ability is within another one of the same object, so it counts as printed on
// it. [CR 607.1a]
#[test]
fn an_ability_that_an_object_gives_itself() {
    let mut s = Scenario::new()
        .define(
            r#"[(name: "Vault", types: [Artifact], abilities: [
                Static(does: [Gain([
                    Activated(cost: [Mana("{0}")], per_turn: 1, body: (effects: [
                        Move(what: Top(), to: Exile, slot: "it"), Link("it"),
                    ])),
                ])]),
                Activated(cost: [Mana("{0}")], sorcery_speed: true, body: (effects: [
                    Move(what: Linked("it"), to: Hand),
                ])),
            ])]"#,
        )
        .battlefield(A, "Vault")
        .library(A, "Craw Wurm; Island")
        .start(A, PrecombatMain);
    s.activate_nth("Vault", 1).resolve();
    assert_eq!(s.game.exile().len(), 1);
    s.activate_nth("Vault", 0).resolve();
    assert_eq!(s.names(A, Zone::Hand), ["Craw Wurm"]);
}

// Until the first effect applies, there are no Islands, and the second doesn't depend on
// the third. After that it does. [CR 613.8, 613.8c]
#[test]
fn an_effect_that_comes_to_depend_on_another() {
    let s = Scenario::new()
        .define(
            r#"[
            (name: "Plot", types: [Land]),
            (name: "Flood", types: [Enchantment], abilities: [
                Static(what: [Named("Plot")], does: [Subtypes(types: ["Island"])]),
            ]),
            (name: "Quake", types: [Enchantment], abilities: [
                Static(what: [Subtype("Swamp")], does: [Subtypes(types: ["Mountain"])]),
            ]),
            (name: "Silt", types: [Enchantment], abilities: [
                Static(what: [Subtype("Island")], does: [Subtypes(types: ["Swamp"], keep: true)]),
            ]),
        ]"#,
        )
        .battlefield(A, "Plot; Flood; Quake; Silt")
        .start(A, PrecombatMain);
    let c = s.game.chars(s.permanent("Plot"));
    assert_eq!(c.subtypes.iter().map(|t| t.name()).collect::<Vec<_>>(), ["Mountain"]);
}

// [CR 208.5, 704.5f]
#[test]
fn a_creature_without_power_and_toughness() {
    let mut s = Scenario::new()
        .define(
            r#"[
            (name: "Wake", mana_cost: "{0}", types: [Instant], abilities: [
                Spell(targets: [(what: [Not(Player)])], effects: [
                    Lasting(what: Target(0), does: [CardTypes(types: [Creature], keep: true)]),
                ]),
            ]),
            (name: "Anthem", types: [Enchantment], abilities: [
                Static(what: [Type(Creature)], does: [Boost(power: N(1), toughness: N(1))]),
            ]),
        ]"#,
        )
        .battlefield(A, "Anthem; Forest")
        .hand(A, "2 Wake; Shock")
        .battlefield(A, "Mountain")
        .hand(B, "Disenchant")
        .battlefield(B, "2 Plains")
        .start(A, PrecombatMain);
    s.cast_at(A, "Wake", "Forest").resolve();
    assert_eq!(pt(&s, "Forest"), (1, 1));
    s.cast_at(B, "Disenchant", "Anthem").resolve();
    assert_eq!(s.names(A, Zone::Graveyard), ["Wake", "Anthem", "Forest"]);
}

// It attacked as a creature, which is what counts. [CR 608.2i, 608.2i#1]
#[test]
fn it_was_a_creature_when_it_attacked() {
    let mut s = Scenario::new()
        .define(
            r#"[(name: "Petrify", mana_cost: "{0}", types: [Instant], abilities: [
                Spell(targets: [(what: [Type(Creature)])], effects: [Lasting(what: Target(0), does: [
                    CardTypes(types: [Artifact]),
                ])]),
            ])]"#,
        )
        .hand(A, "Search Party Captain; Petrify")
        .library(A, "9 Island")
        .battlefield(A, "Hill Giant; Memnite; 2 Plains")
        .start(A, PrecombatMain);
    assert!(!s.offers("Search Party Captain")); // It costs {3}{W}.
    s.attack(&["Hill Giant", "Memnite"]).cast_at(A, "Petrify", "Hill Giant").resolve();
    s.to(PostcombatMain);
    assert!(!s.game.chars(s.permanent("Hill Giant")).is(CardType::Creature));
    s.cast(A, "Search Party Captain").resolve().resolve();
}

// Each copy is a choice of its own. [CR 707.12, 707.12a]
#[test]
fn casting_some_of_the_copies() {
    let mut s = Scenario::new()
        .define(
            r#"[(name: "Masterwork", mana_cost: "{0}", types: [Sorcery], abilities: [
                Spell(effects: [
                    CopyCard(what: All([In(Graveyard), OwnedBy(You)]), slot: "copies"),
                    CastFree(what: Slot("copies"), any_number: true),
                ]),
            ])]"#,
        )
        .graveyard(A, "Shock; Giant Growth; Lightning Bolt")
        .hand(A, "Masterwork")
        .battlefield(A, "Gray Ogre")
        .start(A, PrecombatMain);
    s.cast(A, "Masterwork").pass().pass();
    // Those cast first resolve last.
    s.select(&["Shock"]).target(&["B"]).select(&["Lightning Bolt"]).target(&["B"]).select(&[]);
    assert_eq!(s.stack(), ["Shock", "Lightning Bolt"]);
    s.resolve().resolve();
    assert_eq!(s.life(B), 15);
    assert_eq!(s.names(A, Zone::Graveyard).len(), 4);
}
