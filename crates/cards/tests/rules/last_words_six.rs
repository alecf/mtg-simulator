//! What the last single cards say of blocks that are exchanged, of damage that goes elsewhere, and of
//! what a spell would do.

use Step::*;
use mtg_cards::scenario::*;

const CARDS: &str = r#"[
  (name: "Bear", types: [Creature], power: 2, toughness: 2),
  (name: "Ogre", types: [Creature], power: 5, toughness: 5),
  (name: "Bird", types: [Creature], power: 1, toughness: 1, abilities: [Keyword(Flying)]),
  (name: "Wall", types: [Creature], subtypes: ["Wall"], power: 0, toughness: 9),
  (name: "Elf", types: [Creature], subtypes: ["Elf"], power: 1, toughness: 1),
  (name: "Many", types: [Creature], power: 0, toughness: 8, abilities: [MoreBlocks(what: [This], n: Some(1))]),
  (name: "Swap", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)], min: N(2), max: N(2))], effects: [SwapBlocks(Target(0))])]),
  (name: "Tap", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [In(Battlefield)])], effects: [Tap(Target(0))])]),
  (name: "Kill", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [Destroy(Target(0))])]),
  (name: "Cunning", types: [Creature], power: 4, toughness: 4, abilities: [AssignsElsewhere(what: [This])]),
  (name: "Orgg", types: [Creature], power: 6, toughness: 6, abilities: [AssignsElsewhere(what: [This], divided: true)]),
  (name: "Matrix", types: [Artifact], abilities: [
    UntapsOneOf(types: [Artifact, Creature, Land], only_if: Some(Is(This, [Untapped])))]),
  (name: "Golem", types: [Artifact, Creature], power: 1, toughness: 1),
  (name: "Rock", types: [Artifact]),
  (name: "Muse", types: [Enchantment], abilities: [AlsoUntaps([ControlledBy(You)])]),
  (name: "Sworn", types: [Land], abilities: [
    Activated(cost: [Tap], body: (targets: [(what: [In(Stack), Spell])], effects: [
      If(cond: WouldDestroy(spell: Target(0), which: [Type(Land), ControlledBy(You)]), then: [Counter(Target(0))])]))]),
  (name: "Field", types: [Land]),
  (name: "Hard Field", types: [Land], abilities: [Keyword(Indestructible)]),
  (name: "Raze", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(targets: [(what: [Type(Land)])], effects: [Destroy(Target(0))])]),
  (name: "Raze All", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [Destroy(All([Type(Land)]))])]),
  (name: "Choice", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Choose(from: [Type(Land)], slot: "it"), Destroy(Slot("it"))])]),
  (name: "Luck", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [FlipCoin(slot: "won"), Destroy(All([Type(Land)]))])]),
  (name: "Loss", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Sacrifice(who: Players, what: [Type(Land)], count: N(9))])]),
  (name: "Angel", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [AnyTarget])], effects: [Rules(rules: [Special(cost: [Mana("{1}")], when: AnyTime, zone: Battlefield,
      effects: [Rules(rules: [Replace(would: Damage(to: [Among(Target(0))]), next: Some(Damage(N(1))), does: [Prevent(None)])])])])])]),
  (name: "Bolt", mana_cost: "{0}", color_indicator: Some([Red]), types: [Instant], abilities: [
    Spell(targets: [(what: [AnyTarget])], effects: [Damage(to: Target(0), amount: N(3))])]),
  (name: "Quake", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [Damage(to: All([Type(Creature)]), amount: N(1))])]),
  (name: "Red Quake", mana_cost: "{0}", color_indicator: Some([Red]), types: [Instant], abilities: [
    Spell(effects: [Damage(to: All([Type(Creature)]), amount: N(1))])]),
  (name: "Brawl", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)]), (what: [Type(Creature)])], effects: [Fight(Target(0), Target(1))])]),
  (name: "Shade", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [Rules(rules: [Replace(would: Damage(to: [Among(Target(0))],
      caused_by: [Targets([Among(Target(0))])]), does: [Prevent(None)])])])]),
  (name: "Flame", types: [Enchantment], abilities: [
    ColorlessSources([OneOf([Color(Black), Color(Red)]), OneOf([In(Battlefield), Spell])])]),
  (name: "Pure", types: [Creature], power: 0, toughness: 2, abilities: [Named(word: Protection, what: [Color(Red)])]),
  (name: "Hears", types: [Enchantment], abilities: [
    Triggered(when: Damage(source: [Color(Red)]), body: (effects: [GainLife(who: You, amount: N(1))])),
    Triggered(when: Damage(source: [Color(Red), Spell]), body: (effects: [GainLife(who: You, amount: N(10))]))]),
  (name: "Kinds", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [ForEachKind(of: All([Type(Creature)]), slot: "kind", do: [
      Choose(from: [Type(Artifact)], slot: "it"), PutCounters(kind: "=kind", on: Slot("it"))])])]),
  (name: "Mother", types: [Enchantment], abilities: [
    Replace(would: Enter(what: [Subtype("Elf")]), does: [CountersLike(This)])]),
  (name: "New Elf", mana_cost: "{0}", types: [Creature], subtypes: ["Elf"], power: 1, toughness: 1),
  (name: "Elves", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
    Create(token: New(types: [Creature], subtypes: ["Elf"], power: N(1), toughness: N(1)))])]),
  (name: "Bind", types: [Enchantment], abilities: [Cant(what: Use(Abilities(of: [Type(Creature)], tap: true)))]),
  (name: "Both", types: [Creature], power: 1, toughness: 1, abilities: [
    Activated(cost: [Tap], body: (effects: [AddMana([Colorless])])),
    Activated(cost: [Tap], body: (effects: [GainLife(who: You, amount: N(1))])),
    Activated(cost: [], body: (effects: [GainLife(who: You, amount: N(2))]))]),
  (name: "Heed", types: [Enchantment], abilities: [
    Triggered(when: Activates(mana: true, tap: false), body: (effects: [LoseLife(who: You, amount: N(1))]))]),
  (name: "Shy", types: [Creature], power: 1, toughness: 1, abilities: [
    Cant(what: BeTargeted(what: [This], from: [CanTargetOnly([Type(Creature)])]))]),
  (name: "Either", mana_cost: "{0}", types: [Instant], abilities: [Spell(modes: (options: [
    (targets: [(what: [Type(Creature)])], effects: [Destroy(Target(0))]),
    (targets: [(what: [Type(Land)])], effects: [Destroy(Target(0))])]))]),
  (name: "Take", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(opponent: Some("they"), targets: [(what: [Type(Creature), ControlledBy(Slot("they"))], by: Some(Slot("they")))],
      effects: [Lasting(what: Target(0), does: [Control(You)], until: Forever)])]),
  (name: "Echo", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [In(Stack), Spell])], effects: [Copy(what: Target(0), new_targets: true)])]),
  (name: "Gem", types: [Enchantment], abilities: [
    Replace(would: Mana(from: [Type(Land)], who: Players), does: [ManaOf(of: These([Green]), rather_than: [White, Blue, Black, Red, Green])])]),
  (name: "Drain", types: [Enchantment], abilities: [
    Replace(would: Mana(from: [Type(Land)], who: Players), does: [ManaOf(of: These([Colorless]), rather_than: [Blue])])]),
  (name: "Isle", types: [Land], abilities: [Activated(cost: [Tap], body: (effects: [AddMana([Blue])]))]),
  (name: "Waste", types: [Land], abilities: [Activated(cost: [Tap], body: (effects: [AddMana([Colorless, Blue])]))]),
  (name: "Pool", types: [Land], abilities: [Activated(cost: [Tap], body: (effects: [
    AddManaOf(choices: CouldProduce(what: All([Type(Land), ControlledBy(You), Other])))]))]),
  (name: "Hunt", mana_cost: "{0}", types: [Creature], subtypes: ["Human"], abilities: [
    AdditionalCost([Do(does: [ChooseWord(from: Any(CreatureType), slot: "type")])]),
    Defines([Base(power: Some(Count(All([Type(Creature), Chosen("type")]))),
      toughness: Some(Count(All([Type(Creature), Chosen("type")]))))])], power: 0, toughness: 0),
  (name: "Colors", types: [Artifact], abilities: [
    Activated(cost: [], body: (targets: [(what: [In(Graveyard)])], effects: [AddManaCost(of: Target(0), colored: true)]))]),
  (name: "Costly", mana_cost: "{3}{U}{U}{R/G}{2/W}", types: [Artifact]),
  (name: "Ship", types: [Artifact], abilities: [
    Activated(cost: [], body: (effects: [GainLife(who: You, amount: Stickers(kind: Some(Name), on: This, at_least: 8))])),
    Activated(cost: [], body: (effects: [ChooseWord(from: Named(["A", "M"]), slot: "a"),
      GainLife(who: You, amount: Stickers(kind: Some(Name), on: This, begins: Some("a")))]))]),
  (name: "Glue", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [In(Battlefield)])], effects: [PutSticker(on: Target(0), kinds: [Name])])]),
  (name: "Loan", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
    Rules(rules: [TapsForMana(what: [Type(Land), Not(ControlledBy(You))], only: [Cast([])])])])]),
  (name: "Island Bear", mana_cost: "{U}", types: [Creature], subtypes: ["Bear"], power: 2, toughness: 2),
  (name: "Lab", types: [Land], abilities: [
    Activated(cost: [Tap], body: (effects: [AddManaOf(choices: These([Blue]), only: [Cast([Type(Creature)])])])),
    Activated(cost: [Tap], body: (effects: [GainLife(who: You, amount: N(5))]))]),
  (name: "Rod", types: [Artifact], abilities: [
    Activated(cost: [Mana("{1}")], body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Trick", mana_cost: "{U}", types: [Instant], abilities: [Spell(effects: [Draw(who: You)])]),
  // Their texts are those of the cards.
  (name: "Fight It", mana_cost: "{0}", types: [Enchantment], subtypes: ["Aura"], abilities: [Enchant([Type(Creature), ControlledBy(You)]), Triggered(when: Moves(what: [This], to: Battlefield), body: (effects: [PutSticker(on: This, kinds: [Name], optional: true, slot: "it"), If(cond: Exists([Among(Slot("it"))]), then: [Reflexive(body: (targets: [(what: [Type(Creature), Not(ControlledBy(You))], min: N(0), max: N(1), up_to: true)], effects: [Fight(Host(This), Target(0))]))])])), Static(what: [Among(Host(This))], does: [Boost(power: N(0), toughness: Product([N(2), Stickers(kind: Some(Name), on: This, at_least: 8)]))])]),
  (name: "Rocket", mana_cost: "{0}", types: [Artifact], subtypes: ["Vehicle"], power: 2, toughness: 3, abilities: [Keyword(Flying), Triggered(when: Moves(what: [This], to: Battlefield), body: (effects: [PutSticker(on: This, kinds: [Name], optional: true), PutSticker(on: This, kinds: [Name], optional: true)])), Triggered(when: Attacks(what: [This]), body: (effects: [ChooseWord(from: Named(["A", "B", "C", "D", "E", "F", "G", "H", "I", "J", "K", "L", "M", "N", "O", "P", "Q", "R", "S", "T", "U", "V", "W", "X", "Y", "Z"]), slot: "letter"), Remember(slot: "n", value: Stickers(kind: Some(Name), on: This, begins: Some("letter"))), Lasting(what: This, does: [Boost(power: Stored("n"), toughness: Stored("n"))])])), Named(word: Crew, n: N(2))]),
]"#;

fn scene() -> Scenario {
    Scenario::of(3).define(CARDS)
}
/// Everybody passes until something else is asked.
fn ask(s: &mut Play) -> &mut Play {
    while s.decision().reason == Reason::Priority {
        s.pass();
    }
    s
}
fn size(s: &Play, name: &str) -> (Option<i32>, Option<i32>) {
    let c = s.game.chars(s.permanent(name));
    (c.power, c.toughness)
}

// Each blocks what the other one blocked if both could, and attackers stay blocked.
// [CR 506.4, 509.1a, 509.1b, 509.1g, 509.1h]
#[test]
fn two_blocking_creatures_change_places() {
    let fight = |attackers: &[(&str, &str)], blocks: &[(&str, &str)], first: &str| {
        let s = scene().battlefield(A, "Bear; Ogre; Bird").battlefield(B, "Wall; Elf; Many");
        let mut s = s.battlefield(C, "Wall").hand(A, "Swap; Tap").start(A, BeginCombat);
        s.attack_at(attackers).block(blocks);
        if !first.is_empty() {
            s.cast_at(A, "Tap", first).resolve();
        }
        s.cast(A, "Swap").target(&["Wall", "Elf"]).resolve().to(PostcombatMain);
        let there = |x: &&str| s.names(B, Zone::Battlefield).iter().any(|n| n == *x);
        let left: Vec<_> = ["Wall", "Elf"].into_iter().filter(|x| there(x)).collect();
        (s.damage("Wall"), left.len(), s.life(B))
    };
    let both = [("Bear", "B"), ("Ogre", "B")];
    let blocks = [("Wall", "Bear"), ("Elf", "Ogre")];
    // The wall takes the ogre's damage, the elf the bear's.
    assert_eq!(fight(&both, &blocks, ""), (5, 1, 20));
    // A tapped creature couldn't block.
    assert_eq!(fight(&both, &blocks, "Elf"), (2, 1, 20));
    // The wall couldn't block the bird.
    let s = scene().battlefield(A, "Ogre; Bird").battlefield(B, "Wall; Bird").hand(A, "Swap");
    let mut s = s.start(A, BeginCombat);
    s.attack_at(&[("Ogre", "B"), ("Bird", "B")]).block(&[("Wall", "Ogre"), ("Bird#2", "Bird")]);
    s.cast(A, "Swap").target(&["Wall", "Bird#2"]).resolve().to(PostcombatMain);
    assert_eq!((s.damage("Wall"), s.life(B)), (5, 20));
}

// One that can block only one creature can't take the place of one that blocks two.
// [CR 509.1a]
#[test]
fn not_more_than_it_can_block() {
    let s = scene().battlefield(A, "Bear; 2 Ogre").battlefield(B, "Elf; Many").hand(A, "Swap");
    let mut s = s.start(A, BeginCombat);
    s.attack_at(&[("Bear", "B"), ("Ogre", "B"), ("Ogre#2", "B")]);
    s.block(&[("Elf", "Bear"), ("Many", "Ogre"), ("Many", "Ogre#2")]);
    s.cast(A, "Swap").target(&["Elf", "Many"]).resolve().to(PostcombatMain);
    // Both ogres still hit it.
    assert!(!s.names(B, Zone::Battlefield).contains(&"Many".to_string()));
    assert_eq!(s.life(B), 20);
}

// Those that block one of two attacking creatures block the other one, but what blocks both stays.
// [CR 509.1b, 509.1h]
#[test]
fn two_attacking_creatures_change_places() {
    let fight = |second: &str| {
        let s = scene().battlefield(A, "Bear; Ogre; Bird").battlefield(B, "Wall; Elf");
        let mut s = s.battlefield(C, "Elf").hand(A, "Swap").start(A, BeginCombat);
        s.attack_at(&[("Bear", "B"), ("Ogre", second)]);
        s.block(&[("Wall", "Bear")]);
        if second == "C" {
            s.block(&[("Elf#2", "Ogre")]);
        }
        s.cast(A, "Swap").target(&["Bear", "Ogre"]).resolve().to(PostcombatMain);
        (s.damage("Wall"), s.life(B), s.life(C))
    };
    // The ogre wasn't blocked, and the wall blocks it now. The bear stays blocked.
    assert_eq!(fight("B"), (5, 20, 20));
    // What blocks for one player couldn't block for another.
    assert_eq!(fight("C"), (2, 20, 20));
}

// To a creature of the defending player if it isn't blocked. [CR 510.1, 510.1b]
#[test]
fn damage_to_a_creature_instead() {
    let s = scene().battlefield(A, "2 Cunning; Bear").battlefield(B, "Wall; Elf");
    let mut s = s.battlefield(C, "Ogre").start(A, BeginCombat);
    s.attack_at(&[("Cunning", "B"), ("Cunning#2", "B")]).block(&[("Elf", "Cunning#2")]);
    ask(&mut s).expects(A, Reason::Elsewhere);
    assert_eq!(s.candidates(), ["Wall", "Elf"]);
    s.select(&["Wall"]).to(PostcombatMain);
    assert_eq!((s.damage("Wall"), s.life(B)), (4, 20));

    let mut s = scene().battlefield(A, "Cunning").battlefield(B, "Wall").start(A, BeginCombat);
    s.attack_at(&[("Cunning", "B")]);
    ask(s.block(&[])).select(&[]).to(PostcombatMain);
    assert_eq!((s.damage("Wall"), s.life(B)), (0, 16));
    // Nothing to choose without a creature.
    let mut s = scene().battlefield(A, "Cunning").battlefield(C, "Wall").start(A, BeginCombat);
    s.attack_at(&[("Cunning", "B")]).to(PostcombatMain);
    assert_eq!(s.life(B), 16);
}

// Among the player and any of their creatures, blocked or not, unless what blocked it is gone.
// [CR 510.1c]
#[test]
fn damage_divided_among_a_player_and_creatures() {
    let begin = |kill: bool| {
        let s = scene().battlefield(A, "Orgg").battlefield(B, "Wall; Elf; Bear").hand(A, "Kill");
        let mut s = s.battlefield(C, "Ogre").start(A, BeginCombat);
        s.attack_at(&[("Orgg", "B")]).block(&[("Bear", "Orgg")]);
        if kill {
            s.cast_at(A, "Kill", "Bear").resolve();
        }
        s
    };
    let mut s = begin(false);
    ask(&mut s).yes_no(A, Reason::Elsewhere, true).divide(&[("B", 3), ("Wall", 2), ("Elf", 1)]);
    s.to(PostcombatMain);
    assert_eq!((s.life(B), s.damage("Wall"), s.damage("Orgg")), (17, 2, 2));
    assert_eq!(s.names(B, Zone::Graveyard), ["Elf"]);
    let mut s = begin(false);
    ask(&mut s).yes_no(A, Reason::Elsewhere, false).to(PostcombatMain);
    assert_eq!((s.life(B), s.names(B, Zone::Graveyard)), (20, vec!["Bear".to_string()]));
    let mut s = begin(true);
    s.to(PostcombatMain);
    assert_eq!((s.life(B), s.damage("Wall")), (20, 0));
}

// Every untap step, for the player whose step it is only. [CR 502.3]
#[test]
fn permanents_of_one_type_untap() {
    let mine = "Golem (tapped); Bear (tapped); Rock (tapped); Field (tapped)";
    let run = |more: &str, choose: &[usize]| {
        let s = scene().battlefield(A, mine).battlefield(B, "Matrix; Muse; Elf (tapped)");
        let mut s = s.battlefield(C, more).start(C, End);
        while s.decision().reason == Reason::Priority {
            s.pass_or_decline();
        }
        for i in choose {
            s.expects(A, Reason::ChooseWord);
            let c = s.options()[*i];
            s.choose(c);
        }
        assert!(!s.tapped("Elf"));
        ["Golem", "Bear", "Rock", "Field"].map(|x| !s.tapped(x))
    };
    assert_eq!(run("Elf", &[0]), [true, false, true, false]);
    assert_eq!(run("Elf", &[1]), [true, true, false, false]);
    assert_eq!(run("Elf", &[2]), [false, false, false, true]);
    // Two of them: only what both allow.
    assert_eq!(run("Matrix", &[0, 1]), [true, false, false, false]);
    assert_eq!(run("Matrix (tapped)", &[0]), [true, false, true, false]);
}

// Only what the spell does by itself, without a choice or luck, and only to a land of theirs.
// [CR 701.8a]
#[test]
fn whether_it_would_destroy_a_land() {
    let countered = |spell: &str, at: &str, lands: &str| {
        let s = scene().battlefield(A, lands).battlefield(B, "Field").hand(B, spell);
        let mut s = s.battlefield(A, "Sworn").start(B, PrecombatMain);
        if at.is_empty() {
            s.cast(B, spell)
        } else {
            s.cast_at(B, spell, at)
        };
        s.priority(A).activate("Sworn").target(&[spell]).pay().resolve();
        !s.stack().contains(&spell.to_string())
    };
    assert!(countered("Raze", "Sworn", "Hard Field"));
    assert!(countered("Raze All", "", "Hard Field"));
    assert!(!countered("Raze", "Hard Field", "Hard Field"));
    assert!(!countered("Raze", "Field", "Hard Field"));
    for spell in ["Choice", "Luck", "Loss"] {
        assert!(!countered(spell, "", "Hard Field"), "{spell}");
    }
}

// As often as it is paid for, by whoever cast it, this turn. [CR 116.2c]
#[test]
fn something_to_pay_for_at_any_time() {
    let s = scene().battlefield(A, "3 Mountain; Bear").hand(A, "Angel").hand(B, "Bolt");
    let mut s = s.battlefield(B, "Mountain").start(A, PrecombatMain);
    let offer = |s: &Play| s.options().into_iter().find(|c| matches!(c, Choice::Offer { .. }));
    s.cast_at(A, "Angel", "Bear").resolve();
    for _ in 0..2 {
        let c = offer(&s).expect("it can be paid for");
        s.choose(c).pay();
        assert!(s.stack().is_empty());
    }
    s.priority(B);
    assert!(offer(&s).is_none());
    // Two of them, one after the other.
    s.cast_at(B, "Bolt", "Bear");
    ask(&mut s).expects(A, Reason::Replacement).answer(Answer::Choose(0));
    assert_eq!(s.damage("Bear"), 1);
    s.to_turn(B, Upkeep).priority(A);
    assert!(offer(&s).is_none());
}

// What a spell that has it as a target does to it, whatever deals the damage. [CR 609.7, 615.1]
#[test]
fn damage_that_a_spell_would_cause() {
    let s =
        scene().battlefield(A, "Ogre").battlefield(B, "Bear").hand(A, "Shade; Bolt; Quake; Brawl");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Shade", "Ogre").resolve();
    s.cast_at(A, "Bolt", "Ogre").resolve();
    assert_eq!(s.damage("Ogre"), 0);
    s.cast(A, "Brawl").target(&["Ogre"]).target(&["Bear"]).resolve();
    assert_eq!((s.damage("Ogre"), s.names(B, Zone::Graveyard)), (0, vec!["Bear".to_string()]));
    s.cast(A, "Quake").resolve();
    assert_eq!(s.damage("Ogre"), 1);
}

// The damage is from a colorless source, but the spell is still red. [CR 609.7, 702.16b, 702.16e]
#[test]
fn colorless_sources_of_damage() {
    for (flame, damage, life) in [("Flame", 1, 40), ("Rock", 0, 31)] {
        let s =
            scene().battlefield(A, flame).battlefield(B, "Pure; Hears").hand(A, "Red Quake; Bolt");
        let mut s = s.start(A, PrecombatMain);
        s.cast(A, "Red Quake").resolve();
        assert_eq!(s.damage("Pure"), damage);
        s.cast(A, "Bolt");
        assert!(!s.candidates().contains(&"Pure".to_string()));
        s.target(&["C"]);
        while !s.stack().is_empty() || s.decision().reason == Reason::TriggerOrder {
            match s.decision().reason {
                Reason::TriggerOrder => s.answer(Answer::Choose(0)),
                _ => s.resolve(),
            };
        }
        // One for each red source, and ten for each red spell.
        assert_eq!(s.life(B), life, "{flame}");
    }
}

// Every kind once, however many there are and wherever they are. [CR 122.1]
#[test]
fn for_each_kind_of_counter() {
    let s = scene().battlefield(A, "Bear (3 +1/+1, 1 flying); Rock; Rock (2 charge)");
    let mut s = s.battlefield(B, "Elf (1 +1/+1, 2 stun)").hand(A, "Kinds").start(A, PrecombatMain);
    s.cast(A, "Kinds");
    let of = |s: &Play, name: &str| {
        let all = &s.game.object(s.permanent(name)).unwrap().counters;
        all.iter().map(|(k, n)| (k.name().to_string(), *n)).collect::<Vec<_>>()
    };
    for it in ["Rock", "Rock#2", "Rock"] {
        ask(&mut s).select(&[it]);
    }
    assert_eq!(of(&s, "Rock"), [("+1/+1".into(), 1), ("stun".into(), 1)]);
    assert_eq!(of(&s, "Rock#2"), [("charge".into(), 2), ("flying".into(), 1)]);

    let s = scene().battlefield(A, "Mother (3 +1/+1, 1 flying)").hand(A, "New Elf; Elves");
    let mut s = s.start(A, PrecombatMain);
    s.cast_and_resolve(A, "New Elf").cast_and_resolve(A, "Elves");
    for elf in ["New Elf", "Elf Token"] {
        assert_eq!(of(&s, elf), [("+1/+1".into(), 1), ("flying".into(), 1)], "{elf}");
    }
}

// Mana abilities too. [CR 602.1b, 602.5]
#[test]
fn abilities_with_a_tap_symbol() {
    let ways = |s: &Play| {
        let all = s.options().into_iter().filter(|c| matches!(c, Choice::Activate { .. }));
        all.count()
    };
    let s = scene().battlefield(A, "Both; Heed").start(A, PrecombatMain);
    assert_eq!(ways(&s), 3);
    let mut s = scene().battlefield(A, "Both; Bind").battlefield(B, "Heed").start(A, PrecombatMain);
    assert_eq!(ways(&s), 1);
    s.activate("Both").resolve().resolve();
    assert_eq!((s.life(A), s.life(B)), (22, 19));
    let mut s = scene().battlefield(A, "Both").battlefield(B, "Heed").start(A, PrecombatMain);
    s.activate("Both").resolve();
    assert_eq!((s.stack().len(), s.life(A), s.life(B)), (0, 21, 20));
}

// What it can target in each of its modes. [CR 115.4, 700.2]
#[test]
fn spells_that_can_target_only_some() {
    let s = scene().battlefield(B, "Shy; Bear; Field").hand(A, "Kill; Either; Bolt");
    let mut s = s.start(A, PrecombatMain);
    s.begin_cast(A, "Kill");
    assert_eq!(s.candidates(), ["Bear"]);
    s.target(&["Bear"]).resolve();
    s.begin_cast(A, "Either").mode(0);
    assert_eq!(s.candidates(), ["Shy"]);
}

// Its controller chooses the opponent, who chooses among their own. A copy is about the same one.
// [CR 601.2c, 601.7a, 707.10]
#[test]
fn a_target_of_an_opponents_choice() {
    let s = scene().battlefield(B, "Bear; Ogre").battlefield(C, "Elf; Bird").hand(A, "Take; Echo");
    let mut s = s.start(A, PrecombatMain);
    s.begin_cast(A, "Take").expects(A, Reason::Opponent).choose(Choice::Player(C));
    assert_eq!((s.decision().player, s.candidates()), (C, vec!["Elf".to_string(), "Bird".into()]));
    s.target(&["Bird"]).resolve();
    assert_eq!(s.names(A, Zone::Battlefield), ["Bird"]);
    // Without a creature of an opponent it can't be cast.
    let s = scene().battlefield(A, "Bear").hand(A, "Take").start(A, PrecombatMain);
    assert!(!s.offers("Take"));
}

// Colored mana only, also for what could be produced. [CR 106.7, 106.12b]
#[test]
fn another_color_instead_of_any_other() {
    let s = scene().battlefield(A, "Isle; Waste; Pool").battlefield(B, "Gem");
    let mut s = s.start(A, PrecombatMain);
    s.activate("Isle").activate("Waste");
    assert_eq!(s.mana(A), [ManaType::Green, ManaType::Colorless, ManaType::Green]);
    // Any of green and colorless, and colorless stays so.
    s.activate("Pool");
    let types = s.options();
    assert_eq!(types.len(), 2);
    s.choose(Choice::Mana(ManaType::Colorless));
    assert_eq!(s.mana(A).iter().filter(|m| **m == ManaType::Colorless).count(), 2);
}

// Blue becomes green, or it becomes colorless first and then stays so. [CR 106.7, 616.1]
#[test]
fn colors_replaced_in_either_order() {
    let s = scene().battlefield(A, "Isle; Pool").battlefield(B, "Gem; Drain");
    let mut s = s.start(A, PrecombatMain);
    s.activate("Pool");
    assert_eq!(s.options().len(), 2);
}

// Chosen as it is cast, and remembered while it is on the battlefield. [CR 601.2b, 601.2h, 604.3]
#[test]
fn a_creature_type_chosen_as_a_cost() {
    let s = scene().battlefield(A, "Elf").battlefield(B, "2 Elf; Wall").hand(A, "Hunt; Kill");
    let mut s = s.start(A, PrecombatMain);
    s.begin_cast(A, "Hunt").word(A, "Elf").resolve();
    assert_eq!(size(&s, "Hunt"), (Some(3), Some(3)));
    s.cast_at(A, "Kill", "Elf").resolve();
    assert_eq!(size(&s, "Hunt"), (Some(2), Some(2)));
}

// A hybrid symbol gives one mana, and generic mana doesn't count. [CR 107.4, 107.4e]
#[test]
fn mana_for_each_colored_symbol() {
    let s = scene().battlefield(A, "Colors").graveyard(B, "Costly").start(A, PrecombatMain);
    let mut s = s;
    s.activate("Colors").target(&["Costly"]);
    ask(&mut s).expects(A, Reason::ManaColor);
    s.choose(Choice::PayMana(ManaType::Green));
    assert_eq!(s.mana(A), [ManaType::Blue, ManaType::Blue, ManaType::Green, ManaType::White]);
}

// Letters count, not spaces, and only the first word begins it. [CR 123.6]
#[test]
fn name_stickers_that_begin_with_a_letter() {
    let s = scene().stickers(A, "Ancestral Hot Dog Minotaur").battlefield(A, "Ship");
    let mut s = s.hand(A, "2 Glue").start(A, PrecombatMain);
    for (word, name) in [("Ancestral", "Ship"), ("Hot Dog", "Ship Ancestral")] {
        s.cast_at(A, "Glue", name);
        ask(&mut s).sticker(word);
        if s.decision().reason == Reason::WhereInName {
            s.after_words(name.split(' ').count() as u32);
        }
    }
    let name = "Ship Ancestral Hot Dog";
    s.activate(name).resolve();
    assert_eq!(s.life(A), 21);
    for (letter, life) in [("A", 22), ("M", 22)] {
        s.activate_nth(name, 1);
        ask(&mut s).pick_name(A, letter);
        assert_eq!(s.life(A), life);
    }
}

// Mana abilities only, for whoever may do it, and what the land says of its mana still counts.
// [CR 106.6, 106.12, 605.1a]
#[test]
fn tapping_the_lands_of_others_for_mana() {
    let s = scene().battlefield(A, "Rod").battlefield(B, "Isle").battlefield(C, "Lab");
    let s = s.hand(A, "Loan; Trick; Island Bear").library(A, "9 Wastes");
    let mut s = s.start(A, PrecombatMain);
    assert!(!s.can_activate("Isle") && !s.offers("Trick"));
    s.cast(A, "Loan").resolve();
    // The one ability of the lab that isn't a mana ability isn't theirs.
    let ways = s.options().into_iter().filter(|c| matches!(c, Choice::Activate { .. }));
    assert_eq!(ways.count(), 2);
    assert!(!s.can_activate("Rod"));
    // The mana of the lab is for creature spells.
    s.activate("Isle").activate("Lab");
    assert_eq!(s.mana(A).len(), 2);
    // Neither is for abilities, and that of the lab not for an instant either.
    assert!(!s.can_activate("Rod"));
    s.cast(A, "Trick").resolve();
    assert!(s.offers("Island Bear"));
    s.cast(A, "Island Bear").resolve();
    assert_eq!(s.names(A, Zone::Battlefield).len(), 2);
    assert!(s.tapped("Lab") && s.tapped("Isle"));
    // Only this turn, and nobody else.
    let mut s = scene()
        .battlefield(B, "Isle")
        .battlefield(C, "Isle")
        .hand(A, "Loan")
        .start(A, PrecombatMain);
    s.cast(A, "Loan").resolve().priority(B);
    assert!(s.can_activate("Isle") && !s.can_activate("Isle#2"));
    s.to_turn(B, Upkeep).priority(A);
    assert!(!s.can_activate("Isle"));
}

// "When you do" only if one was put on it, and up to two on the other one. [CR 123.3, 123.6a, 603.12]
#[test]
fn stickers_as_it_enters() {
    let fought = |sticker: &str| {
        let s = scene().stickers(A, "Ancestral Hot Dog Minotaur").battlefield(A, "Many");
        let s = s.battlefield(B, "Ogre").hand(A, "Fight It").start(A, PrecombatMain);
        let mut s = s;
        s.cast_at(A, "Fight It", "Many");
        ask(&mut s).sticker_on(if sticker.is_empty() { "" } else { "Fight It" });
        if !sticker.is_empty() {
            s.sticker(sticker).after_words(0);
            ask(&mut s).target(&["Ogre"]);
            s.pass().pass().pass();
        }
        assert!(s.stack().is_empty());
        (s.damage("Many"), size(&s, "Many"))
    };
    assert_eq!(fought(""), (0, (Some(0), Some(8))));
    assert_eq!(fought("Hot Dog"), (5, (Some(0), Some(8))));
    // Nine letters.
    assert_eq!(fought("Ancestral"), (5, (Some(0), Some(10))));

    let s = scene().stickers(A, "Ancestral Hot Dog Minotaur").battlefield(A, "Bear");
    let s = [A, B, C].into_iter().fold(s, |s, p| s.library(p, "9 Wastes"));
    let mut s = s.hand(A, "Rocket").start(A, PrecombatMain);
    s.cast(A, "Rocket");
    ask(&mut s).sticker_on("Rocket").sticker("Ancestral").after_words(0);
    s.sticker_on("Ancestral Rocket").sticker("Minotaur").after_words(0);
    let name = "Minotaur Ancestral Rocket";
    s.to_turn(B, Upkeep).to_turn(C, Upkeep).to_turn(A, PrecombatMain);
    s.activate(name).select(&["Bear"]).resolve().to(BeginCombat);
    s.attack_at(&[(name, "B")]);
    ask(&mut s).pick_name(A, "M");
    assert_eq!(size(&s, name), (Some(3), Some(4)));
}
