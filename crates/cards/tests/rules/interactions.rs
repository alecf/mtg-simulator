//! Clauses of the rules on replacement and prevention effects that show only when several
//! effects meet, or when something changes in between. CR 119, 120.4, 609.7, 614-616.

use Step::*;
use mtg_cards::scenario::*;
use mtg_engine::types::{CounterKind, ManaType::Red};

const CARDS: &str = r#"[
  (name: "Pillarfield Ox", mana_cost: "{3}{W}", types: [Creature], power: 2, toughness: 4),
  (name: "Bleach", mana_cost: "{0}", types: [Instant], abilities: [Spell(targets: [(what: [])],
    effects: [Lasting(what: Target(0), does: [Colors(colors: [White])])])]),
  (name: "Redden", mana_cost: "{0}", types: [Instant], abilities: [Spell(targets: [(what: [])],
    effects: [Lasting(what: Target(0), does: [Colors(colors: [Red])])])]),
  (name: "Stiffen", mana_cost: "{0}", types: [Instant], abilities: [Spell(targets: [(what: [])],
    effects: [Lasting(what: Target(0), does: [LoseCardTypes([Creature])])])]),
  (name: "Kill", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [])], effects: [Destroy(Target(0))])]),
  (name: "Rise", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [In(Graveyard)])], effects: [Move(what: Target(0), to: Battlefield)])]),
  (name: "One", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [Draw(who: You)])]),
  (name: "Sip", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [GainLife(who: You, amount: N(1))])]),
  (name: "Sip or Think", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [If(cond: Exists([Type(Artifact), ControlledBy(You)]),
      then: [Draw(who: You)], or_else: [GainLife(who: You, amount: N(3))])])]),
  (name: "Blast", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Damage(to: Players, amount: N(3))])]),
  (name: "Dry Well", types: [Enchantment], abilities: [Cant(what: GainLife(You))]),
  (name: "Deep Well", types: [Enchantment], abilities: [Cant(what: LoseLife(You))]),
  (name: "Honey", types: [Enchantment], abilities: [
    Replace(would: GainLife(who: You), does: [Amount(Sum([TriggeringAmount, N(1)]))])]),
  (name: "Thin Skin", types: [Enchantment], abilities: [
    Replace(would: Damage(to: [Among(You)]), does: [Amount(Times(2, TriggeringAmount))])]),
  (name: "Life to Cards", types: [Enchantment], abilities: [
    Replace(would: GainLife(who: You), does: [Do([Draw(who: You, count: TriggeringAmount)])])]),
  (name: "Cards to Bones", types: [Enchantment], abilities: [
    Replace(would: Draw(who: You), does: [Do([
      Choose(from: [In(Graveyard), OwnedBy(You)], slot: "it"),
      Move(what: Slot("it"), to: Hand)])])]),
  (name: "Nurse", types: [Enchantment], abilities: [
    Triggered(when: Damage(source: [], to: [Type(Creature)]),
              body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Thanks", types: [Enchantment], abilities: [
    Triggered(when: Prevented(to: [Among(You)]),
              body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Mourner", types: [Enchantment], abilities: [
    Replace(would: Move(what: [Type(Creature)], from: Battlefield, to: Graveyard),
            does: [Also([Draw(who: You)])])]),
  (name: "Shrine", types: [Enchantment], abilities: [
    Activated(cost: [Sacrifice(what: [Type(Creature)]), Discard(what: [Type(Artifact)])],
              body: (effects: [GainLife(who: You, amount: N(1))]))]),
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
fn counters(s: &Play, on: &str, kind: &str) -> u32 {
    let of = &s.game.object(s.permanent(on)).unwrap().counters;
    of.get(&CounterKind::new(kind)).copied().unwrap_or(0)
}
fn cards(s: &Play, p: PlayerId) -> usize {
    s.names(p, Zone::Hand).len()
}

// ---- Sources of damage ----

// The source of an ability on the stack can be chosen though it is gone. [CR 609.7a]
#[test]
fn a_source_that_was_sacrificed() {
    let mut s = scene(["Circle of Protection: Red; Plains", ""], ["Mogg Fanatic", ""]);
    s.priority(B).activate("Mogg Fanatic").target(&["A"]).priority(A);
    s.activate("Circle of Protection: Red").pay().pass().pass();
    s.expects(A, Reason::DamageSource);
    assert_eq!(s.candidates(), ["Mogg Fanatic"]);
    s.select(&["Mogg Fanatic"]).resolve();
    assert_eq!(s.life(A), 20);
}

// A shield that didn't apply, since the source was white, is still there when it is red again.
// [CR 609.7b, 615.9]
#[test]
fn a_shield_that_waits() {
    let mut s = begin(
        ["Boros Swiftblade", ""],
        ["Circle of Protection: Red; Plains", "Bleach; Redden"],
        BeginCombat,
    );
    s.attack(&["Boros Swiftblade"]);
    s.priority(B).activate("Circle of Protection: Red").pay().pass().pass();
    s.select(&["Boros Swiftblade"]).cast_at(B, "Bleach", "Boros Swiftblade").resolve();
    s.to(CombatDamage);
    assert_eq!(s.life(B), 19);
    s.cast_at(B, "Redden", "Boros Swiftblade").resolve();
    s.to(PostcombatMain);
    assert_eq!(s.life(B), 19);
}

// ---- Shields ----

// Damage that can't be prevented still uses up a counter. Lethal damage isn't an effect that
// destroys, so the other counter doesn't help. [CR 122.1c, 615.12, 704.5g]
#[test]
fn shield_counters_and_lethal_damage() {
    let mut s = scene(["Gray Ogre (2 shield)", ""], ["3 Mountain", "Skullcrack; Lightning Bolt"]);
    s.cast_at(B, "Skullcrack", "A").resolve();
    s.cast_at(B, "Lightning Bolt", "Gray Ogre").resolve();
    assert_eq!(count(&s, A, "Gray Ogre"), 0);
    let removed = |e: &&Event| matches!(e, Event::RemoveCounters { .. });
    assert_eq!(s.batches().flatten().filter(removed).count(), 1);
}

// They are one prevention effect: all damage at the same time costs one counter. [CR 122.1c]
#[test]
fn shield_counters_and_two_attackers() {
    let mut s = begin(["Hill Giant; Gray Ogre", ""], ["Craw Wurm (2 shield)", ""], BeginCombat);
    s.attack(&["Hill Giant"]).block(&[("Craw Wurm", "Hill Giant")]).to(PostcombatMain);
    let left = |s: &Play| counters(s, "Craw Wurm", "shield");
    assert_eq!((s.damage("Craw Wurm"), left(&s)), (0, 1));
    let mut s = begin(["Craw Wurm (2 shield)", ""], ["Hill Giant; Gray Ogre", ""], BeginCombat);
    s.attack(&["Craw Wurm"]);
    s.block(&[("Hill Giant", "Craw Wurm"), ("Gray Ogre", "Craw Wurm")]);
    s.to(CombatDamage).answer(Answer::Divide(vec![6, 0])).to(PostcombatMain);
    assert_eq!((s.damage("Craw Wurm"), left(&s)), (0, 1));
}

// "If this creature would be dealt damage" is about all of it, and "if a source would deal
// damage to you" about each source. [CR 615.1a, 615.5]
#[test]
fn all_the_damage_or_that_of_each_source() {
    let mut s =
        begin(["Unbreathing Horde (3 +1/+1)", ""], ["Hill Giant; Gray Ogre", ""], BeginCombat);
    s.attack(&["Unbreathing Horde"]);
    s.block(&[("Hill Giant", "Unbreathing Horde"), ("Gray Ogre", "Unbreathing Horde")]);
    s.to(CombatDamage).answer(Answer::Divide(vec![3, 0])).to(PostcombatMain);
    assert_eq!(counters(&s, "Unbreathing Horde", "+1/+1"), 2);
    let mut s = begin(["Hill Giant; Gray Ogre", ""], ["Urza's Armor", ""], BeginCombat);
    s.attack(&["Hill Giant", "Gray Ogre"]).to(PostcombatMain);
    assert_eq!(s.life(B), 17);
}

// What color creatures are later doesn't matter. [CR 615.11, 615.11#1]
#[test]
fn colors_after_the_shields() {
    let mut s = scene(
        ["Wojek Apothecary; 2 Pillarfield Ox; Hill Giant; 2 Mountain", "Pyroclasm; Bleach; Redden"],
        ["", ""],
    );
    s.activate("Wojek Apothecary").target(&["Pillarfield Ox#1"]).resolve();
    s.cast_at(A, "Bleach", "Hill Giant").resolve();
    s.cast_at(A, "Redden", "Pillarfield Ox#2").resolve();
    s.cast(A, "Pyroclasm").pay().resolve();
    assert_eq!((s.damage("Hill Giant"), s.damage("Pillarfield Ox#2")), (2, 1));
}

// It triggers for each prevention effect that did something. [CR 615.13]
#[test]
fn prevented_by_two_effects() {
    let mut s =
        scene(["Thanks; Urza's Armor; Plains", "Mending Hands"], ["Mountain", "Lightning Bolt"]);
    s.cast_at(A, "Mending Hands", "A").resolve();
    s.cast_at(B, "Lightning Bolt", "A").pass().pass().replace(A, "Urza's Armor");
    s.expects(A, Reason::TriggerOrder).answer(Answer::Choose(0)).resolve().resolve();
    assert_eq!(s.life(A), 22);
}

// Something that has stopped being a creature can't be dealt the damage instead. [CR 614.9]
#[test]
fn redirecting_to_what_was_a_creature() {
    for stiff in [true, false] {
        let mut s = Scenario::new()
            .define(CARDS)
            .battlefield(A, "Pillarfield Ox; Plains")
            .hand(A, "Harm's Way; Stiffen")
            .battlefield(B, "2 Mountain; Hill Giant")
            .hand(B, "Pyroclasm")
            .start(B, PrecombatMain);
        s.cast(B, "Pyroclasm").pay();
        s.cast_at(A, "Harm's Way", "Hill Giant").pass().pass().select(&["Pyroclasm"]);
        if stiff {
            s.cast_at(A, "Stiffen", "Hill Giant").resolve();
        }
        s.resolve();
        assert_eq!(s.damage("Pillarfield Ox"), if stiff { 2 } else { 0 });
        assert_eq!(count(&s, B, "Hill Giant"), usize::from(stiff));
    }
}

// A planeswalker can be dealt it: it loses loyalty. [CR 614.9, 120.3c]
#[test]
fn redirecting_to_a_planeswalker() {
    let mut s = Scenario::new()
        .define(CARDS)
        .battlefield(A, "Pillarfield Ox; Plains")
        .hand(A, "Harm's Way")
        .battlefield(B, "2 Mountain; Chandra Nalaar (6 loyalty)")
        .hand(B, "Pyroclasm")
        .start(B, PrecombatMain);
    s.cast(B, "Pyroclasm").pay();
    s.cast_at(A, "Harm's Way", "Chandra Nalaar").pass().pass().select(&["Pyroclasm"]).resolve();
    assert_eq!((s.damage("Pillarfield Ox"), counters(&s, "Chandra Nalaar", "loyalty")), (0, 4));
}

// ---- Order ----

// What a spell says about its own effect comes before anything else, and nobody has a choice.
// [CR 614.15, 616.1a]
#[test]
fn countered_and_put_somewhere_else() {
    let counter = |with: &str, field: &str| {
        let mut s = scene(["7 Forest", "Legacy Weapon"], [&format!("3 Island; {field}"), with]);
        s.cast(A, "Legacy Weapon").pay();
        s.cast_at(B, with, "Legacy Weapon").resolve();
        assert_eq!(s.decision().reason, Reason::Priority);
        let at = |z| s.names(A, z).contains(&"Legacy Weapon".to_string());
        (at(Zone::Exile), at(Zone::Hand), s.names(A, Zone::Library).last().cloned())
    };
    let forest = Some("Forest".to_string());
    assert_eq!(counter("Dissipate", ""), (true, false, forest.clone()));
    assert_eq!(counter("Remand", "Rest in Peace"), (false, true, forest));
    let lapse = counter("Memory Lapse", "Rest in Peace");
    assert_eq!(lapse, (false, false, Some("Legacy Weapon".to_string())));
}

// If it can't be countered, it doesn't go anywhere, but the rest happens. [CR 101.2, 614.15]
#[test]
fn not_countered_this_way() {
    let mut s = scene(["Mountain", "Cavern of Souls; Goblin Piker"], ["2 Island", "Remand"]);
    s.play_land(A, "Cavern of Souls").word(A, "Goblin");
    s.activate_nth("Cavern of Souls", 1).choose(Choice::Mana(Red)).activate("Mountain");
    s.begin_cast(A, "Goblin Piker").spend();
    s.cast_at(B, "Remand", "Goblin Piker").resolve();
    assert_eq!((s.stack(), cards(&s, B)), (vec!["Goblin Piker".to_string()], 1));
}

// An event that can't happen can still be replaced by the effect it is part of. [CR 614.17c]
#[test]
fn replacing_its_own_impossible_effect() {
    let mut s = scene(["Memnite; Dry Well; Honey", "Sip or Think"], ["", ""]);
    s.cast_and_resolve(A, "Sip or Think");
    assert_eq!((cards(&s, A), s.life(A)), (1, 20));
    let mut s = scene(["Dry Well; Life to Cards", "Sip or Think"], ["", ""]);
    s.cast_and_resolve(A, "Sip or Think");
    assert_eq!((cards(&s, A), s.life(A)), (0, 20), "another effect can't do that");
}

// First the excess goes to the player, and then each part is doubled. [CR 120.4a, 120.4b]
#[test]
fn excess_damage_before_doubling() {
    let mut s = scene(["3 Mountain; Furnace of Rath", "Flame Spill"], ["Wind Drake", ""]);
    s.cast_at(A, "Flame Spill", "Wind Drake").resolve();
    assert_eq!((s.life(B), count(&s, B, "Wind Drake")), (16, 0));
}

// "Draw two cards instead" is something that can be replaced in turn. [CR 616.2, 121.2a]
#[test]
fn one_card_becomes_two_becomes_one() {
    let mut s = scene(["Thought Reflection", "One"], ["Alms Collector", ""]);
    s.cast_and_resolve(A, "One");
    assert_eq!((cards(&s, A), cards(&s, B)), (1, 1));
}

// The controller of what is affected chooses, not its owner. [CR 616.1]
#[test]
fn the_controller_chooses() {
    let mut s =
        scene(["3 Mountain; Rest in Peace", "Act of Treason; Kill"], ["Nissa's Chosen", ""]);
    s.cast_at(A, "Act of Treason", "Nissa's Chosen").resolve();
    s.cast_at(A, "Kill", "Nissa's Chosen").pass().pass().replace(A, "Rest in Peace");
    assert_eq!(s.names(B, Zone::Exile), ["Nissa's Chosen"]);
}
// Several players choose in turn order, starting with the active player. [CR 616.1, 101.4]
#[test]
fn each_player_chooses() {
    let mut s = scene(["Thin Skin; Urza's Armor", "Blast"], ["Thin Skin; Urza's Armor", ""]);
    s.cast(A, "Blast").pass().pass();
    s.replace(A, "Urza's Armor").replace(B, "Thin Skin");
    assert_eq!((s.life(A), s.life(B)), (16, 15));
}

// ---- What was replaced is an effect after all ----

// Doubling Season asks for an effect, and that is what replaces combat damage or the draw in
// the draw step. [CR 614.16]
#[test]
fn a_replacement_counts_as_an_effect() {
    let mut s = begin(["Runeclaw Bear", ""], ["Phytohydra; Doubling Season", ""], BeginCombat);
    s.attack(&["Runeclaw Bear"]).block(&[("Phytohydra", "Runeclaw Bear")]).to(PostcombatMain);
    assert_eq!(counters(&s, "Phytohydra", "+1/+1"), 4);
    let mut s = begin(["Words of Wilding; Forest; Doubling Season", ""], ["", ""], Upkeep);
    s.activate("Words of Wilding").pay().resolve().to(PrecombatMain);
    assert_eq!((count(&s, A, "Bear Token"), cards(&s, A)), (2, 0));
}

// ---- Entering ----

// Humility already applies to what enters, so its own abilities don't. [CR 614.12]
#[test]
fn entering_under_humility() {
    let mut s = Scenario::new()
        .define(CARDS)
        .battlefield(A, "Humility; Hill Giant; 4 Island")
        .hand(A, "Rise; Clone")
        .graveyard(A, "Scarwood Treefolk")
        .start(A, PrecombatMain);
    s.cast_at(A, "Rise", "Scarwood Treefolk").resolve();
    assert!(!s.tapped("Scarwood Treefolk"));
    s.cast_and_resolve(A, "Clone");
    let c = s.game.chars(s.permanent("Clone"));
    assert_eq!((c.power, c.toughness), (Some(1), Some(1)));
}

// Under its owner's control, though somebody else had it. [CR 610.3c]
#[test]
fn back_to_its_owner() {
    let mut s = Scenario::new()
        .define(CARDS)
        .battlefield(A, "3 Mountain")
        .hand(A, "Act of Treason; Kill")
        .battlefield(B, "Gray Ogre")
        .hand(B, "Rise")
        .graveyard(B, "Banisher Priest")
        .start(A, PrecombatMain);
    s.cast_at(A, "Act of Treason", "Gray Ogre").resolve();
    assert_eq!(count(&s, A, "Gray Ogre"), 1);
    s.cast_at(B, "Rise", "Banisher Priest").resolve();
    s.target(&["Gray Ogre"]).resolve();
    assert_eq!((count(&s, A, "Gray Ogre"), s.names(B, Zone::Exile).len()), (0, 1));
    s.cast_at(A, "Kill", "Banisher Priest").resolve();
    assert_eq!((count(&s, A, "Gray Ogre"), count(&s, B, "Gray Ogre")), (0, 1));
}

// ---- Regeneration ----

// The damage was dealt, so abilities trigger on it. [CR 614.8]
#[test]
fn damage_to_what_regenerates() {
    let mut s = begin(["Hill Giant", ""], ["Drudge Skeletons; Swamp; Nurse", ""], BeginCombat);
    s.attack(&["Hill Giant"]).block(&[("Drudge Skeletons", "Hill Giant")]).priority(B);
    s.activate("Drudge Skeletons").pay().resolve().to(CombatDamage);
    s.expects(B, Reason::TriggerOrder).answer(Answer::Choose(0)).resolve().resolve();
    assert_eq!((s.life(B), count(&s, B, "Drudge Skeletons")), (22, 1));
}

// The shield is for this turn only. [CR 701.19a]
#[test]
fn a_regeneration_shield_ends() {
    let mut s = scene(["Drudge Skeletons; Swamp", ""], ["", "Kill"]);
    s.activate("Drudge Skeletons").pay().resolve();
    s.to_turn(B, Upkeep).cast_at(B, "Kill", "Drudge Skeletons").resolve();
    assert_eq!(count(&s, A, "Drudge Skeletons"), 0);
}

// ---- Life ----

// Only an exchange that would do what is forbidden doesn't happen. [CR 119.7, 119.8]
#[test]
fn exchanging_life_one_way() {
    let after = |mine, theirs, field: &str| {
        let mut s = Scenario::new()
            .define(CARDS)
            .battlefield(A, &format!("Soul Conduit; 6 Forest; {field}"))
            .life(A, mine)
            .life(B, theirs)
            .start(A, PrecombatMain);
        s.activate("Soul Conduit").target(&["A", "B"]).pay().resolve();
        (s.life(A), s.life(B))
    };
    assert_eq!(after(13, 5, "Dry Well"), (5, 13));
    assert_eq!(after(5, 13, "Dry Well"), (5, 13));
    assert_eq!(after(13, 5, "Deep Well"), (13, 5));
    assert_eq!(after(5, 13, "Deep Well"), (13, 5));
}

// No life is no life gain, so there is nothing to add to. [CR 119.10]
#[test]
fn gaining_no_life() {
    for (x, life) in [(0, 20), (1, 22)] {
        let mut s = scene(["2 Forest; Honey", "Dawnglow Infusion"], ["", ""]);
        s.cast(A, "Dawnglow Infusion").x(x).pay().resolve();
        assert_eq!(s.life(A), life);
    }
}

// What replaces an event may be impossible. Then nothing happens. [CR 614.6]
#[test]
fn replaced_with_something_impossible() {
    let mut s = scene(["Life to Cards; Cards to Bones", "Sip"], ["", ""]);
    s.cast_and_resolve(A, "Sip");
    assert_eq!((s.life(A), cards(&s, A)), (20, 0));
    assert_eq!(s.names(A, Zone::Graveyard), ["Sip"]);
}

// ---- Mana and cards ----

// What the mana can be spent on holds for all of it. [CR 106.6a]
#[test]
fn restrictions_on_replaced_mana() {
    let mut s = scene(
        ["Mana Reflection; Mountain", "Cavern of Souls; Goblin Piker; Gray Ogre; Shock"],
        ["", ""],
    );
    s.play_land(A, "Cavern of Souls").word(A, "Goblin");
    s.activate_nth("Cavern of Souls", 1).choose(Choice::Mana(Red));
    assert_eq!(s.mana(A), [Red; 2]);
    assert!(s.offers("Goblin Piker"));
    s.begin_cast(A, "Goblin Piker").spend().resolve();
    let mut s = scene(["Mana Reflection", "Cavern of Souls; Gray Ogre; Shock"], ["", ""]);
    s.play_land(A, "Cavern of Souls").word(A, "Goblin");
    s.activate_nth("Cavern of Souls", 1).choose(Choice::Mana(Red));
    assert!(!s.offers("Shock"));
}

// A card drawn while an ability is being activated isn't known until that is done. [CR 121.8]
#[test]
fn a_card_drawn_while_activating() {
    let mut s = Scenario::new()
        .define(CARDS)
        .battlefield(A, "Mourner; Shrine; Memnite")
        .hand(A, "Sol Ring; Welding Jar")
        .library(A, "Memnite; 4 Forest")
        .start(A, PrecombatMain);
    s.activate("Shrine").expects(A, Reason::PayCost);
    assert_eq!(s.names(A, Zone::Graveyard), ["Memnite"]);
    assert_eq!(s.candidates(), ["Sol Ring", "Welding Jar"]);
    let seen = s.game.observe(A);
    assert_eq!((seen.players[0].hand_size, seen.players[0].hand.len()), (3, 2));
    s.select(&["Sol Ring"]).expects(A, Reason::Priority);
    assert_eq!(s.game.observe(A).players[0].hand.len(), 2);
    assert_eq!(s.stack(), ["Shrine ability"]);
}
