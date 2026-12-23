//! Prevention effects, and other effects that change damage. CR 615, 609.7, 614.9.

use Step::*;
use mtg_cards::scenario::*;

const CARDS: &str = r#"[
  (name: "Sharp Stick", types: [Artifact], abilities: [
    Cant(what: PreventDamage(by: [This])),
    Activated(cost: [Tap], body: (targets: [(what: [AnyTarget])],
      effects: [Damage(to: Target(0), amount: N(3))]))]),
  (name: "Pillarfield Ox", mana_cost: "{3}{W}", types: [Creature], power: 2, toughness: 4),
  (name: "Bleach", mana_cost: "{0}", types: [Instant], abilities: [Spell(targets: [(what: [])],
    effects: [Lasting(what: Target(0), does: [Colors(colors: [White])])])]),
  (name: "Nothing", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [AnyTarget])], effects: [Damage(to: Target(0), amount: N(0))])]),
  (name: "Watcher", types: [Enchantment], abilities: [
    Triggered(when: Damage(source: []), body: (effects: [GainLife(who: You, amount: N(1))]))]),
]"#;

/// A has the first list, and the second in hand; B the same with the others.
fn scene(a: [&str; 2], b: [&str; 2]) -> Play {
    begin(a, b, PrecombatMain)
}
fn begin(a: [&str; 2], b: [&str; 2], step: Step) -> Play {
    Scenario::new()
        .define(CARDS)
        .battlefield(A, a[0])
        .hand(A, a[1])
        .library(A, "9 Forest")
        .battlefield(B, b[0])
        .hand(B, b[1])
        .library(B, "9 Forest")
        .start(A, step)
}
fn count(s: &Play, p: PlayerId, name: &str) -> usize {
    s.names(p, Zone::Battlefield).iter().filter(|n| *n == name).count()
}

// Each 1 damage reduces the shield by 1; how many events it takes doesn't matter.
// [CR 615.1, 615.1a, 615.7, 615.3]
#[test]
fn the_next_damage() {
    let mut s = scene(["Plains", "Mending Hands"], ["3 Mountain", "3 Lightning Bolt"]);
    s.cast_at(A, "Mending Hands", "A").resolve();
    for life in [20, 18, 15] {
        s.cast_at(B, "Lightning Bolt", "A").resolve();
        assert_eq!(s.life(A), life);
    }
}

// [CR 615.7]
#[test]
fn a_shield_lasts_for_the_turn() {
    let mut s = scene(["Plains", "Mending Hands"], ["Mountain", "Lightning Bolt"]);
    s.cast_at(A, "Mending Hands", "A").resolve();
    s.to_turn(B, Upkeep).cast_at(B, "Lightning Bolt", "A").resolve();
    assert_eq!(s.life(A), 17);
}

// Once the damage is dealt, it is too late. [CR 615.4, 615.4#1]
#[test]
fn too_late_to_prevent() {
    let mut s = scene(["Samite Healer"; 2], ["Mountain", "Lightning Bolt"]);
    s.cast_at(B, "Lightning Bolt", "A").priority(A);
    s.activate("Samite Healer").target(&["A"]).resolve();
    s.resolve();
    assert_eq!(s.life(A), 18);
    let mut s = scene(["Samite Healer"; 2], ["Mountain", "Lightning Bolt"]);
    s.cast_at(B, "Lightning Bolt", "A").resolve();
    s.priority(A).activate("Samite Healer").target(&["A"]).resolve();
    assert_eq!(s.life(A), 17);
}

// Damage from several sources at once: the player chooses how much of each is prevented.
// [CR 615.7]
#[test]
fn dividing_a_shield() {
    let mut s = begin(["Gray Ogre; Hill Giant", ""], ["Plains", "Mending Hands"], BeginCombat);
    s.attack(&["Gray Ogre", "Hill Giant"]);
    s.cast_at(B, "Mending Hands", "B").resolve();
    s.to(CombatDamage).expects(B, Reason::WhichDamage);
    assert_eq!(s.candidates(), ["Gray Ogre", "Hill Giant"]);
    s.refuses(Answer::Divide(vec![3, 1])).refuses(Answer::Divide(vec![2, 1]));
    s.answer(Answer::Divide(vec![1, 3]));
    assert_eq!(s.life(B), 19);
    // Nobody is asked if it can take all of it.
    let mut s = begin(["Gray Ogre; Memnite", ""], ["Plains", "Mending Hands"], BeginCombat);
    s.attack(&["Gray Ogre", "Memnite"]);
    s.cast_at(B, "Mending Hands", "B").resolve();
    s.to(PostcombatMain);
    assert_eq!(s.life(B), 20);
}

// The second mode. [CR 615.7]
#[test]
fn a_mode_that_prevents() {
    let mut s = scene(["Plains; Gray Ogre", "Healing Salve"], ["2 Mountain", "2 Shock"]);
    s.begin_cast(A, "Healing Salve").mode(1).target(&["Gray Ogre"]).pay().resolve();
    s.cast_at(B, "Shock", "Gray Ogre").resolve();
    assert_eq!(s.damage("Gray Ogre"), 0);
    s.cast_at(B, "Shock", "Gray Ogre").resolve();
    assert_eq!(s.damage("Gray Ogre"), 1);
}

// Only combat damage. [CR 615.1]
#[test]
fn fog() {
    let mut s = begin(["Hill Giant; Forest", "Fog"], ["Gray Ogre; Mountain", "Shock"], BeginCombat);
    s.attack(&["Hill Giant"]).block(&[("Gray Ogre", "Hill Giant")]);
    s.cast(A, "Fog").pay().resolve();
    s.cast_at(B, "Shock", "Hill Giant").resolve();
    s.to(PostcombatMain);
    assert_eq!((s.damage("Hill Giant"), s.damage("Gray Ogre")), (2, 0));
}

// Each creature that shares a color then gets a shield of its own; not what comes later.
// [CR 615.11, 615.11#1]
#[test]
fn a_shield_for_each() {
    let mut s = scene(
        [
            "Wojek Apothecary; 2 Pillarfield Ox; Hill Giant; 4 Mountain; 2 Plains",
            "Pyroclasm; Raise the Alarm",
        ],
        ["", ""],
    );
    s.activate("Wojek Apothecary").target(&["Pillarfield Ox"]).resolve();
    s.cast(A, "Raise the Alarm").pay().resolve();
    s.cast(A, "Pyroclasm").pay().resolve();
    assert_eq!((s.damage("Pillarfield Ox#1"), s.damage("Pillarfield Ox#2")), (1, 1));
    assert_eq!(s.damage("Hill Giant"), 2);
    assert_eq!(count(&s, A, "Soldier Token"), 0);
    assert_eq!(count(&s, A, "Wojek Apothecary"), 0, "1 damage is enough");
}

// "For each 1 damage prevented this way", directly afterwards. [CR 615.5]
#[test]
fn what_else_it_does() {
    let mut s =
        scene(["Gray Ogre; 2 Plains", "Test of Faith"], ["2 Mountain", "Shock; Lightning Bolt"]);
    s.cast_at(A, "Test of Faith", "Gray Ogre").resolve();
    s.cast_at(B, "Shock", "Gray Ogre").resolve();
    assert_eq!(s.damage("Gray Ogre"), 0);
    // It is 4/4, and 1 more is prevented. The 2 that are dealt don't destroy it.
    s.cast_at(B, "Lightning Bolt", "Gray Ogre").resolve();
    assert_eq!(s.damage("Gray Ogre"), 2);
    let o = s.permanent("Gray Ogre");
    let c = s.game.chars(o);
    assert_eq!((c.power, c.toughness), (Some(5), Some(5)));
}

// All that the creature would deal at the same time is prevented, and counts together.
// [CR 615.8, 615.5]
#[test]
fn the_next_time() {
    let mut s = begin(
        ["Hill Giant", ""],
        ["2 Gray Ogre; Ajani's Pridemate; Plains", "Awe Strike"],
        BeginCombat,
    );
    s.attack(&["Hill Giant"]);
    s.block(&[("Gray Ogre#1", "Hill Giant"), ("Gray Ogre#2", "Hill Giant")]);
    s.cast_at(B, "Awe Strike", "Hill Giant").resolve();
    s.divide(&[("Gray Ogre#1", 1), ("Gray Ogre#2", 2)]);
    assert_eq!(s.life(B), 23);
    s.expects(A, Reason::Priority);
    assert_eq!(s.stack(), ["Ajani's Pridemate ability"], "life was gained once");
    assert_eq!(count(&s, B, "Gray Ogre"), 2);
    assert_eq!(count(&s, A, "Hill Giant"), 0);
}

// Only the first time. [CR 615.8]
#[test]
fn only_the_next_time() {
    let mut s = scene(["Prodigal Sorcerer; Plains", "Awe Strike"], ["", ""]);
    s.cast_at(A, "Awe Strike", "Prodigal Sorcerer").resolve();
    s.activate("Prodigal Sorcerer").target(&["B"]).resolve();
    assert_eq!((s.life(A), s.life(B)), (21, 20));
    let mut s = begin(["Boros Swiftblade; Plains", "Awe Strike"], ["", ""], BeginCombat);
    s.attack(&["Boros Swiftblade"]).cast_at(A, "Awe Strike", "Boros Swiftblade").resolve();
    s.to(PostcombatMain);
    assert_eq!((s.life(A), s.life(B)), (21, 19), "the second time, damage is dealt");
}

// [CR 609.7, 609.7a, 615.2]
#[test]
fn a_source_of_your_choice() {
    let start = |attacker: &str| {
        let mut s = begin([attacker, ""], ["2 Plains; Gray Ogre", "Shadowbane"], BeginCombat);
        s.attack(&[attacker]).cast(B, "Shadowbane").pay().pass().pass();
        s.expects(B, Reason::DamageSource).select(&[attacker]);
        s.to(PostcombatMain);
        s.life(B)
    };
    assert_eq!(start("Scathe Zombies"), 22, "from a black source");
    assert_eq!(start("Hill Giant"), 20);
}

// Red sources only: permanents, and spells on the stack. [CR 120.7, 609.7a]
#[test]
fn which_sources_can_be_chosen() {
    let mut s = scene(
        ["Circle of Protection: Red; Plains; Hill Giant; Runeclaw Bear", "Shock"],
        ["2 Mountain", "2 Lightning Bolt"],
    );
    s.cast_at(B, "Lightning Bolt", "A").cast_at(B, "Lightning Bolt", "A").priority(A);
    s.activate("Circle of Protection: Red").pay().pass().pass();
    s.expects(A, Reason::DamageSource);
    assert_eq!(s.candidates(), ["Hill Giant", "Lightning Bolt", "Lightning Bolt"]);
    s.select(&["Lightning Bolt#1"]).resolve().resolve();
    assert_eq!(s.life(A), 17, "one of them");
}

// The source is checked again when it would deal damage. If it isn't red any more, the shield
// isn't used up. [CR 609.7b, 615.9]
#[test]
fn checked_again() {
    let mut s =
        begin(["Hill Giant", ""], ["Circle of Protection: Red; Plains", "Bleach"], BeginCombat);
    s.attack(&["Hill Giant"]);
    s.priority(B).activate("Circle of Protection: Red").pay().pass().pass();
    s.select(&["Hill Giant"]).cast_at(B, "Bleach", "Hill Giant").resolve();
    s.to(PostcombatMain);
    assert_eq!(s.life(B), 17);
}

// A permanent spell that was chosen is still the source once it is a permanent. [CR 609.7a]
#[test]
fn a_chosen_spell_becomes_a_permanent() {
    let mut s = scene(["4 Mountain", "Raging Goblin"], ["Circle of Protection: Red; Plains", ""]);
    s.cast(A, "Raging Goblin").pay().priority(B);
    s.activate("Circle of Protection: Red").pay().pass().pass().select(&["Raging Goblin"]);
    s.resolve().attack(&["Raging Goblin"]).to(PostcombatMain);
    assert_eq!(s.life(B), 20);
}

// 1 of the damage from each source each time, not 1 in all. [CR 615.10]
#[test]
fn an_amount_each_time() {
    let mut s = begin(["Gray Ogre; Hill Giant; Memnite", ""], ["Urza's Armor", ""], BeginCombat);
    s.attack(&["Gray Ogre", "Hill Giant", "Memnite"]).to(PostcombatMain);
    assert_eq!(s.life(B), 17);
}

// [CR 615.10#1]
#[test]
fn daunting_defender() {
    let mut s = scene(
        ["Daunting Defender; Samite Healer; Hill Giant; 2 Mountain", "Pyroclasm"],
        ["Daunting Defender; Battletide Alchemist", ""],
    );
    s.cast(A, "Pyroclasm").pay().resolve();
    assert_eq!(s.damage("A's Daunting Defender"), 1);
    assert_eq!(s.damage("Hill Giant"), 2);
    assert_eq!(count(&s, A, "Samite Healer"), 0);
    assert_eq!(s.damage("Battletide Alchemist"), 1);
}

// "You may": its controller decides, each time. [CR 615.1]
#[test]
fn may_prevent() {
    for (yes, life) in [(true, 19), (false, 17)] {
        let mut s =
            scene(["Battletide Alchemist; Samite Healer", ""], ["Mountain", "Lightning Bolt"]);
        s.cast_at(B, "Lightning Bolt", "A").pass().pass();
        s.yes_no(A, Reason::May, yes);
        assert_eq!(s.life(A), life);
    }
}

// [CR 615.5, 615.6]
#[test]
fn swans() {
    let mut s = scene(["Swans of Bryn Argoll; Watcher", ""], ["Mountain", "Lightning Bolt"]);
    s.cast_at(B, "Lightning Bolt", "Swans of Bryn Argoll").resolve();
    assert_eq!((s.damage("Swans of Bryn Argoll"), s.names(B, Zone::Hand).len()), (0, 3));
    assert_eq!(s.life(A), 20, "damage that is prevented never happens");
}

// The effect is applied, but prevents nothing. What it does besides that happens, with 0.
// [CR 615.12, 615.12a]
#[test]
fn damage_that_cant_be_prevented() {
    let mut s = scene(
        ["Swans of Bryn Argoll; Plains", "Mending Hands"],
        ["3 Mountain", "Skullcrack; Lightning Bolt"],
    );
    s.cast_at(A, "Mending Hands", "A").resolve();
    s.cast_at(B, "Skullcrack", "A").resolve();
    assert_eq!(s.life(A), 17);
    s.cast_at(B, "Lightning Bolt", "Swans of Bryn Argoll").resolve();
    assert_eq!(count(&s, A, "Swans of Bryn Argoll"), 0);
    assert!(s.names(B, Zone::Hand).is_empty());
}

// [CR 615.12]
#[test]
fn a_shield_that_isnt_reduced() {
    let mut s =
        scene(["Plains", "Mending Hands"], ["Sharp Stick; 2 Mountain", "Lightning Bolt; Shock"]);
    s.cast_at(A, "Mending Hands", "A").resolve();
    s.priority(B).activate("Sharp Stick").target(&["A"]).resolve();
    assert_eq!(s.life(A), 17);
    s.cast_at(B, "Lightning Bolt", "A").resolve();
    assert_eq!(s.life(A), 17, "all 4 are left");
    s.cast_at(B, "Shock", "A").resolve();
    assert_eq!(s.life(A), 16);
}

// Noncombat damage. [CR 615.5]
#[test]
fn stormwild_capridor() {
    let mut s = begin(["Stormwild Capridor", ""], ["Narcomoeba; Mountain", "Shock"], BeginCombat);
    s.cast_at(B, "Shock", "Stormwild Capridor").resolve();
    s.attack(&["Stormwild Capridor"]).block(&[("Narcomoeba", "Stormwild Capridor")]);
    s.to(PostcombatMain);
    assert_eq!(s.damage("Stormwild Capridor"), 1);
    let c = s.game.chars(s.permanent("Stormwild Capridor"));
    assert_eq!((c.power, c.toughness), (Some(3), Some(5)));
}

// Once for what one effect prevents at the same time. [CR 615.13]
#[test]
fn when_damage_is_prevented() {
    let mut s = begin(["Gray Ogre; Hill Giant", ""], ["4 Plains", "Selfless Squire"], BeginCombat);
    s.attack(&["Gray Ogre", "Hill Giant"]).cast(B, "Selfless Squire").pay().resolve().resolve();
    s.to(CombatDamage);
    assert_eq!(s.stack(), ["Selfless Squire ability"]);
    s.resolve();
    assert_eq!(s.life(B), 20);
    let c = s.game.chars(s.permanent("Selfless Squire"));
    assert_eq!((c.power, c.toughness), (Some(6), Some(6)));
}

// ---- Changing damage ----

// Whoever would be dealt the damage chooses the order. [CR 616.1, 616.1e, 616.1f]
#[test]
fn doubling_and_preventing() {
    for (first, life) in [("Furnace of Rath", 18), ("Mending Hands", 20)] {
        let mut s =
            scene(["Plains; Furnace of Rath", "Mending Hands"], ["Mountain", "Lightning Bolt"]);
        s.cast_at(A, "Mending Hands", "A").resolve();
        s.cast_at(B, "Lightning Bolt", "A").pass().pass().replace(A, first);
        assert_eq!(s.life(A), life, "{first} first");
    }
}

// 2 becomes 8: each of them applies once. [CR 614.5, 614.5#1, 614.1a]
#[test]
fn doubled_twice() {
    let mut s = begin(["2 Gratuitous Violence; Gray Ogre", ""], ["", ""], BeginCombat);
    s.attack(&["Gray Ogre"]).to(CombatDamage);
    assert_eq!(s.life(B), 20);
    s.replace(B, "Gratuitous Violence");
    assert_eq!(s.life(B), 12);
}

// The source has to be a red instant or sorcery spell. [CR 614.2, 609.7]
#[test]
fn damage_from_some_sources() {
    let mut s =
        scene(["Fire Servant; 3 Mountain", "Lightning Bolt"], ["Mountain", "Lightning Bolt"]);
    s.cast_at(A, "Lightning Bolt", "B").resolve();
    assert_eq!(s.life(B), 14);
    s.cast_at(B, "Lightning Bolt", "A").resolve();
    assert_eq!(s.life(A), 17, "it isn't controlled by the same player");
    s.attack(&["Fire Servant"]).to(PostcombatMain);
    assert_eq!(s.life(B), 10);
}

// 0 damage is no damage: there is nothing to double, replace, or redirect. [CR 614.7a, 614.7]
#[test]
fn no_damage_at_all() {
    let mut s = scene(["Furnace of Rath; Phytohydra; Watcher", "2 Nothing"], ["", ""]);
    s.cast_at(A, "Nothing", "Phytohydra").resolve();
    s.cast_at(A, "Nothing", "B").resolve();
    assert_eq!((s.life(A), s.life(B)), (20, 20));
    assert_eq!(s.game.chars(s.permanent("Phytohydra")).power, Some(1));
}

// [CR 614.1a, 614.6]
#[test]
fn counters_instead_of_damage() {
    let mut s = scene(["Phytohydra; Watcher", ""], ["Mountain", "Lightning Bolt"]);
    s.cast_at(B, "Lightning Bolt", "Phytohydra").resolve();
    assert_eq!(s.damage("Phytohydra"), 0);
    assert_eq!(s.game.chars(s.permanent("Phytohydra")).toughness, Some(4));
    assert_eq!(s.life(A), 20, "no damage was dealt");
}

// Redirected combat damage is still combat damage by the same source. [CR 614.9]
#[test]
fn pariah() {
    let mut s = begin(["Hill Giant", ""], ["Gray Ogre; Pariah (on Gray Ogre)", ""], BeginCombat);
    s.attack(&["Hill Giant"]).to(CombatDamage);
    assert_eq!((s.life(B), count(&s, B, "Gray Ogre")), (20, 0));
    let to = s.batches().flatten().find_map(|e| match e {
        Event::Damage { combat, amount, target, .. } => Some((*combat, *amount, target.object())),
        _ => None,
    });
    let (combat, amount, target) = to.unwrap();
    assert!(combat && amount == 3 && target.is_some());
}

// Each of them applies once, so the one that is applied first gets nothing in the end.
// [CR 614.9, 614.5, 616.1f]
#[test]
fn two_giants() {
    let mut s =
        scene(["Palisade Giant; Palisade Giant (tapped)", ""], ["Mountain", "Lightning Bolt"]);
    s.cast_at(B, "Lightning Bolt", "A").pass().pass();
    s.expects(A, Reason::Replacement).answer(Answer::Choose(0));
    assert_eq!((s.damage("Palisade Giant#1"), s.damage("Palisade Giant#2")), (0, 3));
}

// To a player instead of a creature. [CR 614.9, 609.7a]
#[test]
fn jade_monolith() {
    let mut s =
        scene(["Jade Monolith; Gray Ogre; Plains", ""], ["2 Mountain", "Lightning Bolt; Shock"]);
    s.cast_at(B, "Lightning Bolt", "Gray Ogre").priority(A);
    s.activate("Jade Monolith").target(&["Gray Ogre"]).pay().pass().pass();
    s.select(&["Lightning Bolt"]).resolve();
    assert_eq!((s.life(A), s.damage("Gray Ogre")), (17, 0));
    s.cast_at(B, "Shock", "Gray Ogre").resolve();
    assert_eq!(count(&s, A, "Gray Ogre"), 0);
}

/// B casts Pyroclasm, and A has Harm's Way deal some of that to this instead.
fn harms_way(mine: &str, target: &str) -> Play {
    let mut s = Scenario::new()
        .define(CARDS)
        .battlefield(A, &format!("{mine}; Plains"))
        .hand(A, "Harm's Way")
        .battlefield(B, "4 Mountain; Hill Giant")
        .hand(B, "Pyroclasm; Shock")
        .library(A, "9 Forest")
        .start(B, PrecombatMain);
    s.cast(B, "Pyroclasm").pay();
    s.cast_at(A, "Harm's Way", target).pass().pass();
    s.select(&["Pyroclasm"]);
    s
}
// 2 of the damage in all, divided as A likes. [CR 614.9, 615.7]
#[test]
fn redirecting_an_amount() {
    let mut s = harms_way("Hill Giant; Pillarfield Ox", "B");
    s.pass().pass().expects(A, Reason::WhichDamage);
    assert_eq!(s.candidates(), ["Hill Giant", "Pillarfield Ox"]);
    s.answer(Answer::Divide(vec![1, 1]));
    assert_eq!((s.damage("A's Hill Giant"), s.damage("Pillarfield Ox")), (1, 1));
    assert_eq!((s.life(B), s.damage("B's Hill Giant")), (18, 2));
}
// If that can't be dealt damage any more, nothing changes. [CR 614.9]
#[test]
fn nowhere_to_redirect() {
    let mut s = harms_way("Pillarfield Ox", "B's Hill Giant");
    s.pass().pass();
    assert_eq!((s.damage("Pillarfield Ox"), count(&s, B, "Hill Giant")), (0, 0));
    let mut s = Scenario::new()
        .define(CARDS)
        .battlefield(A, "Pillarfield Ox; Plains; Swamp; 2 Swamp")
        .hand(A, "Harm's Way; Murder")
        .battlefield(B, "4 Mountain; Hill Giant")
        .hand(B, "Pyroclasm")
        .start(B, PrecombatMain);
    s.cast(B, "Pyroclasm").pay();
    s.cast_at(A, "Harm's Way", "Hill Giant").pass().pass().select(&["Pyroclasm"]);
    s.cast_at(A, "Murder", "Hill Giant").resolve();
    s.resolve();
    assert_eq!(s.damage("Pillarfield Ox"), 2);
}
