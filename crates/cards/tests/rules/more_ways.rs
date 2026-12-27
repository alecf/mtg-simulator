//! Costs that X or a number decides about, abilities in exile, what is dealt at once, places in a
//! library, and a few small questions about permanents.

use Step::*;
use mtg_cards::scenario::*;
use mtg_engine::types::CardType;

const CARDS: &str = r#"[
  // Abilities, but not spells; and mana abilities as well.
  (name: "Deadly Blade", mana_cost: "{1}{B}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [Destroy(Target(0))])]),
  (name: "Heir", types: [Creature], power: 2, toughness: 2, abilities: [
    Cant(what: BeTargeted(what: [This], of: Opponents, abilities: true))]),
  (name: "Pinger", types: [Artifact], abilities: [
    Activated(cost: [Tap], body: (targets: [(what: [Type(Creature)])], effects: [Destroy(Target(0))]))]),
  (name: "Spawn", types: [Creature], power: 0, toughness: 1, abilities: [
    Activated(cost: [Sacrifice(what: [This])], body: (effects: [AddMana([Colorless])]))]),
  (name: "Moon Reader", types: [Enchantment], abilities: [
    Triggered(when: Activates(who: You, what: [Type(Creature)], mana: true), body: (effects: [
      GainLife(who: You, amount: N(1))]))]),
  // What special actions cost, life that spells can't be paid with, even shares, counters from one permanent.
  (name: "Glimmer", types: [Enchantment], abilities: [CostChange(of: Special(of: Unlock, by: You), by: Less(mana: "{1}"))]),
  (name: "Doc", types: [Enchantment], abilities: [
    CostChange(of: Special(of: Plot, by: You, what: [In(Hand)]), by: Less(mana: "{2}"))]),
  (name: "Plotted Bear", mana_cost: "{1}{G}", types: [Creature], power: 2, toughness: 2, abilities: [
    Named(word: Plot, cost: [Mana("{2}{G}")])]),
  (name: "Sylex", types: [Artifact], abilities: [Cant(what: PayWith(life: true, but_mana: true))]),
  (name: "Hurting Land", types: [Land], abilities: [
    Activated(cost: [Tap, Life(N(1))], body: (effects: [AddManaOf(choices: AnyColor)]))]),
  (name: "Blood Draw", types: [Artifact], abilities: [
    Activated(cost: [Life(N(2))], body: (effects: [Draw(who: You, count: N(1))]))]),
  (name: "Even Fire", mana_cost: "{X}{R}", types: [Sorcery], abilities: [
    CostChange(by: More([Mana("{1}")]), times: Sum([Count(Target(0)), N(-1)])),
    Spell(targets: [(what: [AnyTarget], min: N(0), max: N(99))], effects: [Damage(to: Target(0), amount: Quotient(X, Count(Target(0))))])]),
  (name: "Refinery", types: [Artifact], abilities: [
    Activated(cost: [RemoveCounters(count: X, from: [Type(Artifact), ControlledBy(You)], among: true, single: true)],
      body: (effects: [GainLife(who: You, amount: X)]))]),
  (name: "Charmaw", mana_cost: "{3}{R}", types: [Creature], power: 4, toughness: 4, abilities: [
    CostChange(by: Less(mana: "{1}"), times: Count(All([Type(Land), ControlledBy(Opponents), CouldProduce(Colorless)])))]),
  // Mana that depends on something, that takes something, or that is for something.
  (name: "Tron Mine", types: [Land], subtypes: ["Urza's", "Mine"], abilities: [Activated(cost: [Tap], body: (effects: [
    If(cond: Exists([In(Battlefield), Subtype("Power-Plant"), ControlledBy(You)]),
      then: [AddMana([Colorless, Colorless])], or_else: [AddMana([Colorless])])]))]),
  (name: "Tron Plant", types: [Land], subtypes: ["Urza's", "Power-Plant"], abilities: [
    Activated(cost: [Tap], body: (effects: [AddMana([Colorless])]))]),
  (name: "Coffers", types: [Land], abilities: [Activated(cost: [Mana("{2}"), Tap], body: (effects: [
    AddManaOf(choices: These([Black]), count: Count(All([Subtype("Swamp"), ControlledBy(You)])))]))]),
  (name: "Signet", types: [Artifact], abilities: [
    Activated(cost: [Mana("{1}"), Tap], body: (effects: [AddMana([Red, White])]))]),
  (name: "Dark Signet", types: [Artifact], abilities: [
    Activated(cost: [Mana("{1}"), Tap], body: (effects: [AddMana([Black, Red])]))]),
  (name: "Prairie", types: [Land], abilities: [
    Activated(cost: [Tap], body: (effects: [AddMana([Colorless])])),
    Activated(cost: [Mana("{R/W}"), Tap], body: (effects: [AddManaOf(choices: These([Red, White]), count: N(2))]))]),
  (name: "Treasure Box", types: [Artifact], abilities: [
    Activated(cost: [Tap, Sacrifice(what: [This])], body: (effects: [AddManaOf(choices: AnyColor)]))]),
  (name: "Bone Altar", types: [Artifact], abilities: [
    Activated(cost: [Sacrifice(what: [Type(Creature)])], body: (effects: [AddManaOf(choices: AnyColor)]))]),
  (name: "Tapping Drum", types: [Artifact], abilities: [
    Activated(cost: [Tap, TapUntapped(what: [Type(Creature)])], body: (effects: [AddManaOf(choices: AnyColor)]))]),
  (name: "Elf Maid", types: [Creature], power: 1, toughness: 1, abilities: [
    Activated(cost: [Tap], body: (effects: [AddManaOf(choices: AnyColor)]))]),
  (name: "Three Flowers", types: [Artifact], abilities: [
    Activated(cost: [Tap], body: (effects: [AddManaOf(choices: AnyColor, count: N(3), same: true)]))]),
  (name: "Nest", types: [Enchantment], abilities: [
    Activated(cost: [Exile(what: [In(Graveyard), OwnedBy(You)])], body: (effects: [
      AddManaOf(choices: These([Colorless]), only: [Cast([Not(Colorless)])])]))]),
  (name: "Mill Land", types: [Land], abilities: [
    Activated(cost: [Tap], body: (effects: [AddMana([Colorless])])),
    Activated(cost: [Mana("{1}"), Tap], body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Helix", mana_cost: "{R}{W}", types: [Instant], abilities: [Spell(effects: [GainLife(who: You, amount: N(3))])]),
  (name: "Any Two", mana_cost: "{2}", types: [Artifact]),
  (name: "Together", mana_cost: "{1}{G}", types: [Sorcery], abilities: [Keyword(Convoke), Spell(effects: [GainLife(who: You, amount: N(1))])]),
  // Alternative costs that a card is given where it is, or uses from its graveyard.
  (name: "Night Dash", types: [Enchantment], abilities: [
    Static(what: [Type(Creature), In(Graveyard), OwnedBy(You)], does: [Gain([Named(word: Dash, cost: [Mana("{R}")])])]),
    MayPlayFrom(from: Graveyard, what: [Type(Creature)], word: Dash)]),
  (name: "Culler", mana_cost: "{5}", types: [Creature], power: 2, toughness: 2, abilities: [
    Named(word: Warp, cost: [Mana("{B}")]), MayCastFrom(zones: [Graveyard], word: Warp)]),
  // As many for each player as they have, colors spent on another spell, and an Aura that was a creature.
  (name: "Fancies", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
    Mill(who: Players, count: HandSize(Slot("them"))),
    Create(who: Players, count: CardsIn(Graveyard, Slot("them")), token: New(name: "Snake", types: [Creature], power: N(1), toughness: N(1)))])]),
  (name: "Archaic", types: [Enchantment], abilities: [
    Triggered(when: Casts(who: You, what: [Type(Creature)]), body: (effects: [
      GainLife(who: You, amount: ColorsSpentOn(Triggering))]))]),
  (name: "Lion", types: [Creature], power: 3, toughness: 3, abilities: [
    Triggered(when: Moves(what: [This], from: Battlefield, to: Graveyard), body: (effects: [
      Move(what: Now(This), to: Battlefield, being: [CardTypes(types: [Enchantment]), Subtypes(types: ["Aura"]), LoseAbilities,
        Gain([Enchant([Type(Creature), ControlledBy(You)]),
          Static(what: [Among(Host(This))], does: [Boost(power: N(2), toughness: N(2))])])])]))]),
  (name: "Confluence", mana_cost: "{X}{B}", types: [Sorcery], abilities: [Spell(
    modes: (number: (X, X), repeat: true, options: [
      (effects: [GainLife(who: You, amount: N(1))]), (effects: [GainLife(who: You, amount: N(10))])]))]),
  // What a token gives, what got a counter, more boasting, other face-down cards, and doors.
  (name: "Toggo", types: [Creature], power: 2, toughness: 2, abilities: [
    Activated(cost: [], body: (effects: [Create(token: New(name: "Rock", types: [Artifact], subtypes: ["Equipment"], abilities: [
      Static(what: [Among(Host(This))], does: [Gain([Activated(cost: [Sacrifice(what: [Among(Giver)])],
        body: (effects: [GainLife(who: You, amount: N(2))]))])]),
      Named(word: Equip, cost: [Mana("{0}")])]))]))]),
  (name: "Ripples", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
    Act(act: Proliferate, slot: "got"), Destroy(Slot("got"))])]),
  (name: "Boaster", types: [Creature], power: 1, toughness: 1, abilities: [
    Named(word: Boast, ability: Activated(cost: [], body: (effects: [GainLife(who: You, amount: N(1))])))]),
  (name: "Birgi", types: [Enchantment], abilities: [
    MoreActivations(what: [Type(Creature), ControlledBy(You)], word: Boast)]),
  (name: "Conversion", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(targets: [(what: [Type(Creature)])], effects: [
    TurnFaceDownAs(what: Target(0), being: [CardTypes(types: [Artifact, Creature]), Subtypes(types: ["Cyberman"]), Base(power: N(3), toughness: N(1))])])]),
  (name: "Hallway", mana_cost: "{0}", types: [Enchantment], subtypes: ["Room"], abilities: [],
    other: Room(name: "Attic", mana_cost: "{0}", types: [Enchantment], subtypes: ["Room"], abilities: [])),
  (name: "Count Doors", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
    GainLife(who: You, amount: Times(10, UnlockedDoors(All([ControlledBy(You)])))),
    GainLife(who: You, amount: DoorNames(All([ControlledBy(You)])))])]),
  // Tokens in a library, cards that were exiled face down, and cards that were milled.
  (name: "Aurora", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
    Move(what: All([Type(Creature)]), to: Library), Draw(who: You, count: N(2)), Move(what: Top(), to: Graveyard)])]),
  (name: "Pyxis", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
    Move(what: Top(count: N(2)), to: Exile, face_down: (), slot: "pile"),
    Move(what: Slot("pile"), to: Battlefield)])]),
  (name: "Open Pyxis", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
    Move(what: Top(count: N(2)), to: Exile, face_down: (), slot: "pile"), TurnFaceUp(Slot("pile")),
    GainLife(who: You, amount: Count(Those(Slot("pile"), [Type(Sorcery)])))])]),
  (name: "Locke", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
    Mill(who: Players, count: N(1), slot: "it"),
    Rules(rules: [MayPlay(what: Slot("it"), from: Graveyard, once: true, any_mana: true)], until: EndOfTurn)])]),
  (name: "Mine", types: [Land], subtypes: ["Mine"], abilities: [
    Activated(cost: [Tap], body: (effects: [If(
      cond: AllOf([Exists([Subtype("Power-Plant"), ControlledBy(You)]), Exists([Subtype("Tower"), ControlledBy(You)])]),
      then: [AddMana([Colorless, Colorless])], or_else: [AddMana([Colorless])])]))]),
  (name: "Tower", types: [Land], subtypes: ["Tower"], abilities: [
    Activated(cost: [Tap], body: (effects: [AddMana([Colorless])]))]),
  (name: "Plant", types: [Land], subtypes: ["Power-Plant"], abilities: [
    Activated(cost: [Tap], body: (effects: [AddMana([Colorless])]))]),
  // What the last planeswalkers need, and somebody else's hand.
  (name: "Sunset", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
    Emblem(name: "Sunset", abilities: [AlsoDraws(in_step_of: Opponents)])])]),
  (name: "Impostor", mana_cost: "{0}", types: [Artifact], abilities: [
    Replace(would: Enter(), does: [Also([Emblem(name: "Impostor", abilities: [
      MayPlay(what: Linked("exiled"), any_mana: true)])])]),
    Activated(cost: [Life(N(1))], body: (effects: [Move(what: Top(of: Opponents), to: Exile, slot: "exiled"), Link("exiled")])),
    Activated(cost: [Sacrifice(what: [This])], body: (effects: []))]),
  (name: "Betrayer", types: [Enchantment], abilities: [
    CostChange(of: Abilities(activated_by: You, of: [Type(Artifact)]), by: Less(mana: "{2}"),
      only_if: Compare(Activations(what: [Type(Artifact)]), Eq, N(0)))]),
  (name: "Ring", types: [Artifact], abilities: [
    Activated(cost: [Tap], body: (effects: [AddMana([Colorless])]))]),
  (name: "Engine", types: [Artifact], abilities: [
    Activated(cost: [Mana("{2}")], body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Triplets", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [
    Reveal(what: All([In(Hand), OwnedBy(Opponents)])),
    Rules(rules: [MayPlay(what: All([In(Hand), OwnedBy(Opponents)]), from: Hand)])])]),
  (name: "Rowan", mana_cost: "{0}", types: [Instant], abilities: [Spell(effects: [
    Rules(rules: [Must(what: Attack(what: [Type(Creature), ControlledBy(Opponents)]))], until: DuringNextTurn(Opponents))])]),
  // Mana that is only for one way to cast a spell.
  (name: "Throne", types: [Land], abilities: [
    Activated(cost: [Tap], body: (effects: [
      AddManaOf(choices: These([Green]), count: N(2), only: [Cast([PaidFor("Kicker")])])]))]),
  (name: "Kick Bear", mana_cost: "{G}", types: [Creature], power: 2, toughness: 2, abilities: [
    Named(word: Kicker, cost: [Mana("{1}")])]),
  // Costs.
  (name: "Vigor", mana_cost: "{5}", types: [Instant], abilities: [
    AlternativeCost(cost: [ChooseOpponent("who"), GainLife(who: Slot("who"), amount: N(3))]),
    Spell(effects: [LoseLife(who: You, amount: N(1))])]),
  (name: "Broodship", types: [Artifact], abilities: [
    MayPlayFrom(from: Graveyard, what: [Type(Creature)], once: true, plus: [Life(N(2))])]),
  (name: "Newt", mana_cost: "{0}", types: [Creature], power: 1, toughness: 1),
  (name: "Eft", mana_cost: "{0}", types: [Creature], power: 1, toughness: 1),
  (name: "Heavy Blade", mana_cost: "{2}", types: [Artifact], subtypes: ["Equipment"], abilities: [
    Named(word: Equip, cost: [Generic(ManaValue(This))])]),
  (name: "By Weight", types: [Enchantment], abilities: [
    MayPayFor(who: You, what: [Type(Creature)], from: [Hand], cost: [Generic(ManaValue(This))])]),
  (name: "Green Bear", mana_cost: "{1}{G}", types: [Creature], power: 2, toughness: 2),
  (name: "Shoal", mana_cost: "{X}{G}{G}", types: [Instant], abilities: [
    AlternativeCost(cost: [Exile(what: [Color(Green), In(Hand), Other, ManaValue(Eq, X)])]),
    Spell(effects: [GainLife(who: You, amount: X)])]),
  (name: "Distortion", types: [Artifact], abilities: [
    Activated(cost: [Discard(what: [ManaValue(Eq, X)])], body: (effects: [GainLife(who: You, amount: X)]))]),
  (name: "Soil", types: [Enchantment], abilities: [
    Activated(cost: [Exile(what: [Type(Creature), In(Graveyard)], count: N(2), together: [SamePlayer])],
      body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Nils", types: [Creature], power: 1, toughness: 1, abilities: [
    AttackCost(whom: You, what: [HasCounter(Some("+1/+1"))],
      cost: [Generic(Counters("+1/+1", Slot("it")))])]),
  // Where they work, and lands that cost nothing.
  (name: "Torrent", types: [Creature], power: 1, toughness: 1, abilities: [
    Activated(zone: Exile, cost: [Life(N(1))], body: (effects: [Move(what: This, to: Battlefield, tapped: true)]))]),
  (name: "Gift", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Move(what: Top(), to: Exile, slot: "it"),
      Rules(rules: [MayPlay(what: Slot("it"), paying: Some([]))], until: EndOfTurn)])]),
  // The chosen color.
  (name: "Second Sun", mana_cost: "{0}", types: [Artifact], abilities: [
    Replace(would: Enter(), does: [Also([ChooseWord(from: Any(Color), slot: "color"), Link("color")])]),
    Triggered(when: TappedForMana(what: [Type(Land)], kind: Some(Green)), only_if: Chose("color", "Green"),
      body: (effects: [GainLife(who: You, amount: N(1))]))]),
  // Faces.
  (name: "Pupil", types: [Creature], power: 1, toughness: 1, other: Back(
    name: "Master", types: [Planeswalker], loyalty: 4)),
  // Damage and scrying.
  (name: "Overflow", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [
      Damage(source: This, to: Target(0), amount: N(5), excess_to: Some(Controller(Target(0))), excess: Some("over")),
      GainLife(who: You, amount: Stored("over"))])]),
  (name: "Bystander", types: [Creature], power: 0, toughness: 9, abilities: [
    Triggered(when: Damage(source: [], to: [This]), together: true, least: 3, body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Watcher", types: [Creature], power: 1, toughness: 1, abilities: [
    Triggered(when: Does(act: Scry, who: You), body: (effects: [GainLife(who: You, amount: TriggeringAmount)]))]),
  (name: "Look", mana_cost: "{0}", types: [Sorcery], abilities: [Spell(effects: [Act(act: Scry, count: N(3))])]),
  // Places in a library.
  (name: "Cellar", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Move(what: Bottom(count: N(2)), to: Hand)])]),
  (name: "Absent", mana_cost: "{X}", types: [Sorcery], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [Move(what: Target(0), to: Library, beneath: X)])]),
  // Small questions.
  (name: "Ahau", types: [Enchantment], abilities: [
    Triggered(when: Step(step: BeginCombat, whose: You), body: (effects: [
      GainLife(who: You, amount: BasePower(All([Type(Creature)])))]))]),
  (name: "Key", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [LoseLife(who: You, amount: Count(All([Type(Artifact), HasManaAbility])))])]),
  (name: "Total", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [LoseLife(who: You, amount: Count(All([Type(Creature), NewlyControlled])))])]),
  (name: "Rock", types: [Artifact], abilities: [
    Activated(cost: [Tap], body: (effects: [AddManaOf(choices: These([Green]))]))]),
  (name: "Dasher", types: [Creature], power: 1, toughness: 1, abilities: [Keyword(Haste)]),
  (name: "Tempest", mana_cost: "{1}", types: [Sorcery], abilities: [
    Spell(effects: [GainLife(who: You, amount: HowMuch(when: Casts(who: You, what: [Other])))])]),
  (name: "No Walls", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [ChooseWord(from: Any(CreatureType), except: [Subtype("Wall")], slot: "type")])]),
  // Until it is cast from exile.
  (name: "Outlaw", mana_cost: "{1}", types: [Creature], power: 1, toughness: 1, abilities: [
    Activated(zone: Hand, cost: [Exile(what: [This, In(Hand)])], body: (
      targets: [(what: [Type(Creature)])], effects: [
        Lasting(what: Target(0), does: [Boost(power: N(3), toughness: N(0))], until: CastFromExile(Now(This))),
        Rules(rules: [MayPlay(what: Now(This))], until: Forever)]))]),
  // Dice, and a spell that can't be copied.
  (name: "Dice", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [RollDice(sides: 6, count: N(3), slot: "roll"),
      GainLife(who: You, amount: Rolled("roll", Even)), LoseLife(who: Opponents, amount: Rolled("roll", Is(Eq, 6)))])]),
  (name: "Single", mana_cost: "{0}", types: [Instant], abilities: [
    Cant(what: BeCopied([This])), Spell(effects: [GainLife(who: You, amount: N(1))])]),
  (name: "Common", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [GainLife(who: You, amount: N(1))])]),
  (name: "Fork", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [In(Stack), Spell])], effects: [Copy(what: Target(0))])]),
]"#;

fn scene() -> Scenario {
    Scenario::new().define(CARDS)
}
fn power(s: &Play, name: &str) -> i32 {
    s.game.chars(s.permanent(name)).power.unwrap()
}

// "You may have an opponent gain 3 life rather than pay this spell's mana cost."
// [CR 118.9, 601.2h]
#[test]
fn an_opponent_gains_life_as_a_cost() {
    let mut s = scene().hand(A, "Vigor").start(A, PrecombatMain);
    s.cast(A, "Vigor");
    assert_eq!(s.life(B), 23);
}
// "Once during each of your turns, you may cast a creature spell from your graveyard by paying 2
// life in addition to paying its other costs." [CR 601.3, 118.8]
#[test]
fn a_permission_with_another_cost_is_used_up() {
    let s = scene().battlefield(A, "Broodship").graveyard(A, "Newt; Eft");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Newt").resolve();
    assert_eq!(s.life(A), 18);
    assert!(!s.offers("Eft"));
}
// "Equip {X}, where X is its mana value." [CR 118.4, 602.2b]
#[test]
fn an_ability_that_costs_as_much_as_a_number() {
    for (lands, can) in [(1, false), (2, true)] {
        let board = format!("{lands} Forest; Heavy Blade; Memnite");
        let s = scene().battlefield(A, &board).start(A, PrecombatMain);
        assert_eq!(s.can_activate("Heavy Blade"), can);
    }
}
// "You may pay {X} rather than pay the mana cost, where X is that spell's mana value."
// [CR 118.9]
#[test]
fn as_much_as_its_mana_value() {
    for (board, can) in [("2 Island", false), ("2 Island; By Weight", true)] {
        let s = scene().battlefield(A, board).hand(A, "Green Bear").start(A, PrecombatMain);
        assert_eq!(s.offers("Green Bear"), can, "{board}");
    }
}
// "You may exile a green card with mana value X from your hand rather than pay this spell's mana
// cost." [CR 107.3a, 118.9, 601.2b]
#[test]
fn x_says_what_to_exile() {
    let s = scene().hand(A, "Shoal; Heavy Blade").start(A, PrecombatMain);
    assert!(!s.offers("Shoal"), "nothing green");
    let mut s = scene().hand(A, "Shoal; Green Bear").start(A, PrecombatMain);
    s.begin_cast(A, "Shoal").x(2).resolve();
    assert_eq!((s.life(A), s.names(A, Zone::Exile)), (22, vec!["Green Bear".to_string()]));
}
// The same for an ability. [CR 107.3a, 602.2b]
#[test]
fn x_says_what_to_discard() {
    let s = scene().battlefield(A, "Distortion").hand(A, "Green Bear; Outlaw");
    let mut s = s.start(A, PrecombatMain);
    s.activate("Distortion");
    let range = s.decision().kind.clone();
    assert!(matches!(range, Kind::Number { min: 1, max: 2 }), "{range:?}");
    s.x(1).resolve();
    assert_eq!((s.life(A), s.names(A, Zone::Graveyard)), (21, vec!["Outlaw".to_string()]));
}
// "Exile two creature cards from a single graveyard." [CR 601.2h, 118.3]
#[test]
fn cards_from_one_graveyard() {
    let s = scene().battlefield(A, "Soil").graveyard(A, "Newt").graveyard(B, "Eft");
    assert!(!s.start(A, PrecombatMain).can_activate("Soil"));
    let s = scene().battlefield(A, "Soil").graveyard(A, "Newt; Memnite");
    let mut s = s.graveyard(B, "Eft").start(A, PrecombatMain);
    s.activate("Soil").resolve();
    assert_eq!((s.life(A), s.names(B, Zone::Graveyard).len()), (21, 1));
    let s = scene().battlefield(A, "Soil").graveyard(A, "Newt; Memnite");
    let mut s = s.graveyard(B, "Eft; Outlaw").start(A, PrecombatMain);
    s.activate("Soil").select(&["Eft"]).resolve();
    assert_eq!(s.names(A, Zone::Graveyard).len(), 2);
    assert!(s.names(B, Zone::Graveyard).is_empty());
}
// "Can't attack you unless its controller pays {X}, where X is the number of counters on that
// creature." [CR 508.1h]
#[test]
fn each_attacker_costs_its_own() {
    for (lands, can) in [(1, false), (2, true)] {
        let board = format!("{lands} Forest; Hill Giant (2 +1/+1)");
        let s = scene().battlefield(A, &board).battlefield(B, "Nils");
        let s = s.start(A, PrecombatMain);
        assert_eq!(!s.can_attack().is_empty(), can);
    }
}

// An ability that works in exile. [CR 113.6b, 602.2]
#[test]
fn an_ability_in_exile() {
    let mut s = scene().exile(A, "Torrent").exile(B, "Torrent").start(A, PrecombatMain);
    let own =
        |s: &Play| s.options().iter().filter(|c| matches!(c, Choice::Activate { .. })).count();
    assert_eq!(own(&s), 1);
    let it = s.options().into_iter().find(|c| matches!(c, Choice::Activate { .. })).unwrap();
    s.choose(it).resolve();
    assert!(s.tapped("Torrent"));
}
// "You may play that card without paying its mana cost." [CR 305.1, 118.9]
#[test]
fn a_land_that_is_played_for_nothing() {
    let mut s = scene().hand(A, "Gift").library(A, "Forest").start(A, PrecombatMain);
    s.cast(A, "Gift").resolve();
    s.play_land(A, "Forest");
    s.permanent("Forest");
    let mut s = scene().hand(A, "Gift").library(A, "Green Bear").start(A, PrecombatMain);
    s.cast(A, "Gift").resolve();
    s.cast(A, "Green Bear").resolve();
}
// "If the chosen color is green." [CR 607.2d]
#[test]
fn whether_a_color_was_chosen() {
    for (color, life) in [("Green", 21), ("Red", 20)] {
        let s = scene().battlefield(A, "Forest").hand(A, "Second Sun");
        let mut s = s.start(A, PrecombatMain);
        s.cast(A, "Second Sun").pass().pass();
        s.word(A, color).activate("Forest");
        while !s.stack().is_empty() {
            s.pass();
        }
        assert_eq!(s.life(A), life, "{color}");
    }
}
// A position with a planeswalker on the back of a card. [CR 306.5b]
#[test]
fn loyalty_of_the_face_that_is_up() {
    let s = scene().battlefield(A, "Pupil (transformed)").start(A, PrecombatMain);
    assert_eq!(s.game.chars(s.permanent("Master")).loyalty, Some(4));
}

// "Excess damage is dealt to its controller instead." How much that was. [CR 120.4a, 120.10]
#[test]
fn excess_damage_dealt_elsewhere_counts() {
    let s = scene().battlefield(B, "Hill Giant").hand(A, "Overflow");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Overflow", "Hill Giant").resolve();
    assert_eq!((s.life(A), s.life(B)), (22, 18));
}
// "Whenever this creature is dealt 3 or more damage": by two at once as well. [CR 603.2c]
#[test]
fn enough_damage_at_once() {
    for (name, life) in [("Green Bear", 21), ("Memnite", 20)] {
        let s = scene().battlefield(A, "Bystander").battlefield(B, &format!("2 {name}"));
        let mut s = s.start(A, PrecombatMain);
        s.attack(&["Bystander"]);
        s.block(&[(name, "Bystander"), (&format!("{name}#2"), "Bystander")]);
        s.to(EndCombat);
        assert_eq!(s.life(A), life, "{name}");
    }
}
// "The number of cards looked at while scrying this way." [CR 701.22a, 701.22d]
#[test]
fn fewer_cards_to_scry() {
    let s = scene().battlefield(A, "Watcher").library(A, "2 Forest").hand(A, "Look");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Look").pass().pass();
    while s.decision().reason != Reason::Priority {
        let Kind::Select { from, min, .. } = s.decision().kind.clone() else { panic!() };
        let v = from.iter().take(min).copied().collect();
        s.answer(Answer::Select(v));
    }
    s.resolve();
    assert_eq!(s.life(A), 22);
}

// The bottom cards of a library. [CR 401.1]
#[test]
fn from_the_bottom() {
    let s = scene().library(A, "Newt; Eft; Forest").hand(A, "Cellar");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Cellar").resolve();
    let mut hand = s.names(A, Zone::Hand);
    hand.sort();
    assert_eq!(hand, ["Eft", "Forest"]);
}
// "Just beneath the top X cards of its owner's library." [CR 401.7]
#[test]
fn beneath_the_top_cards() {
    for (x, place) in [(0, 0), (2, 2), (9, 3)] {
        let s = scene().library(B, "3 Forest").battlefield(B, "Memnite");
        let mut s = s.battlefield(A, "9 Forest").hand(A, "Absent").start(A, PrecombatMain);
        s.begin_cast(A, "Absent").x(x).target(&["Memnite"]).pay().resolve();
        let from_top = s.names(B, Zone::Library).iter().rev().position(|n| n == "Memnite");
        assert_eq!(from_top, Some(place), "{x}");
    }
}

// Base power leaves counters out. [CR 208.4b]
#[test]
fn base_power_as_a_number() {
    let s = scene().battlefield(A, "Ahau; Hill Giant (2 +1/+1)").start(A, PrecombatMain);
    let mut s = s;
    s.to(BeginCombat);
    s.resolve();
    assert_eq!(s.life(A), 23);
}
// "With a mana ability", and "you haven't controlled continuously". [CR 605.1a, 302.6]
#[test]
fn small_questions() {
    let s = scene().battlefield(A, "Rock; Distortion; Memnite").hand(A, "Key");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Key").resolve();
    assert_eq!(s.life(A), 19);
    let s = scene().battlefield(A, "Dasher (sick); Memnite").hand(A, "Total");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Total").resolve();
    assert_eq!(s.life(A), 19);
}
// "The total mana value of other spells you've cast this turn." [CR 202.3, 608.2i]
#[test]
fn how_much_was_cast() {
    let s = scene().battlefield(A, "2 Forest; Mountain").hand(A, "Green Bear; Newt; Tempest");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Green Bear").resolve();
    s.cast(A, "Newt").resolve();
    s.cast(A, "Tempest").resolve();
    assert_eq!(s.life(A), 22);
}
// "Choose a creature type other than Wall." [CR 205.3m]
#[test]
fn any_type_but_one() {
    let mut s = scene().hand(A, "No Walls").start(A, PrecombatMain);
    s.cast(A, "No Walls").pass().pass();
    let has = |s: &Play, w: &str| {
        s.options().iter().any(|c| matches!(c, Choice::Word(x) if format!("{x:?}").contains(w)))
    };
    assert!(has(&s, "Goblin") && !has(&s, "Wall"));
}
// "Until this card is cast from exile." [CR 611.2a]
#[test]
fn until_it_is_cast() {
    let s = scene().battlefield(A, "Memnite; Forest").hand(A, "Outlaw");
    let mut s = s.start(A, PrecombatMain);
    let it = s.options().into_iter().find(|c| matches!(c, Choice::Activate { .. }));
    s.choose(it.expect("from the hand")).target(&["Memnite"]).resolve();
    assert_eq!(power(&s, "Memnite"), 4);
    s.cast(A, "Outlaw");
    assert_eq!(power(&s, "Memnite"), 1);
}
// "For each even result", "for each 6 you rolled". [CR 706.2]
#[test]
fn how_many_dice_show_that() {
    let mut s = scene().hand(A, "Dice").start(A, PrecombatMain);
    s.dice(6, &[6, 2, 3]);
    s.cast(A, "Dice").resolve();
    assert_eq!((s.life(A), s.life(B)), (22, 19));
}
// "This spell can't be copied." [CR 101.2, 113.6g]
#[test]
fn a_spell_that_cant_be_copied() {
    for (name, life) in [("Common", 22), ("Single", 21)] {
        let mut s = scene().hand(A, &format!("{name}; Fork")).start(A, PrecombatMain);
        s.cast(A, name);
        s.cast_at(A, "Fork", name);
        while !s.stack().is_empty() {
            s.pass();
        }
        assert_eq!(s.life(A), life, "{name}");
    }
}
// Tokens are no cards, and stay where they are until they cease to exist. [CR 111.7, 111.8]
#[test]
fn tokens_on_top_of_a_library() {
    let s = scene().battlefield(A, "2 Mountain").hand(A, "Dragon Fodder; Aurora");
    let mut s = s.library(A, "3 Newt; 9 Eft").start(A, PrecombatMain);
    s.cast_and_resolve(A, "Dragon Fodder").cast(A, "Aurora").resolve();
    assert_eq!(s.names(A, Zone::Hand), ["Newt", "Newt"]);
    assert_eq!(s.names(A, Zone::Library).len(), 9);
    assert!(s.names(A, Zone::Graveyard).contains(&"Newt".to_string()));
}
// Neither the player nor the game has to turn it up first; a sorcery stays. [CR 406.3, 307.4]
#[test]
fn from_a_pile_that_is_face_down() {
    let s = scene().hand(A, "Pyxis; Open Pyxis").library(A, "Newt; Look; Newt; Look; 9 Eft");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Pyxis").resolve();
    assert_eq!(s.names(A, Zone::Battlefield), ["Newt"]);
    s.cast(A, "Open Pyxis").resolve();
    assert_eq!(s.life(A), 21);
}
// "You may cast a spell from among those cards", from anybody's graveyard. [CR 601.3]
#[test]
fn cast_from_among_the_milled() {
    let s = scene().hand(A, "Locke").battlefield(A, "2 Swamp").graveyard(B, "Eft");
    let s = s.library(A, "Newt; 9 Eft").library(B, "Green Bear; 9 Eft");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Locke").resolve();
    assert!(s.offers("Green Bear") && s.offers("Newt") && !s.offers("Eft"));
    s.cast(A, "Green Bear").resolve();
    assert!(!s.offers("Newt"));
}
// What makes an amount that is certain now doesn't make other mana any better. [CR 601.2g, 605.3a]
#[test]
fn what_lands_that_count_can_pay_for() {
    for (lands, spell, can) in [
        ("Forest; Gaea's Cradle", "Craw Wurm", false),
        ("Forest; Gaea's Cradle; 5 Memnite", "Craw Wurm", true),
        ("Forest; Gaea's Cradle; 5 Memnite", "Serra Angel", false),
        ("Mine", "Icy Manipulator", false),
        ("Mine; Swamp", "Shock", false),
        ("Mine; Tower; Plant", "Icy Manipulator", true),
    ] {
        let s = scene().battlefield(A, lands).hand(A, spell).start(A, PrecombatMain);
        assert_eq!(s.offers(spell), can, "{lands}: {spell}");
    }
}
// A turn-based action like that of the player whose step it is. [CR 504.1]
#[test]
fn drawing_in_the_steps_of_others() {
    let mut s =
        scene().hand(A, "Sunset").library(A, "9 Eft").library(B, "9 Eft").start(A, PrecombatMain);
    s.cast(A, "Sunset").resolve();
    s.to_turn(B, Draw);
    assert!(s.stack().is_empty());
    assert_eq!(s.names(A, Zone::Hand), ["Eft"]);
    s.to_turn(A, PrecombatMain);
    assert_eq!(s.names(A, Zone::Hand).len(), 2, "one of their own");
}
// The emblem is made before its maker is there, and works after that has left. [CR 607.2b, 114.4]
#[test]
fn an_emblem_that_knows_what_is_exiled_later() {
    let s = scene().battlefield(A, "2 Swamp").hand(A, "Impostor").library(B, "Green Bear; 9 Eft");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Impostor").resolve();
    assert!(!s.offers("Green Bear"));
    s.activate_nth("Impostor", 0).resolve();
    assert!(s.offers("Green Bear"));
    s.activate_nth("Impostor", 1).resolve();
    assert!(s.offers("Green Bear"));
}
// Mana abilities are activated abilities, too. [CR 602.2, 605.3, 601.2f]
#[test]
fn the_first_ability_of_a_turn() {
    let start = || scene().battlefield(A, "Betrayer; Ring; Engine").start(A, PrecombatMain);
    let mut s = start();
    s.activate("Engine").resolve();
    assert_eq!(s.life(A), 21);
    let mut s = start();
    s.activate("Ring");
    assert!(!s.options().iter().any(|c| matches!(c, Choice::Activate { .. })));
}
// "You may play lands and cast spells from that player's hand." [CR 601.3]
#[test]
fn from_the_hand_of_another() {
    let s = scene().hand(A, "Triplets").hand(B, "Newt; Forest");
    let mut s = s.start(A, PrecombatMain);
    assert!(!s.offers("Newt"));
    s.cast(A, "Triplets").resolve();
    assert!(s.offers("Newt") && s.offers("Forest"));
    s.cast(A, "Newt").resolve();
    assert_eq!(s.names(A, Zone::Battlefield), ["Newt"]);
}
// "During that player's next turn", which this one isn't. [CR 508.1d]
#[test]
fn only_in_their_next_turn() {
    let ways = |cast: bool, later: bool| {
        let s = scene().hand(A, "Rowan").battlefield(B, "Memnite");
        let mut s = s.library(A, "9 Eft").library(B, "9 Eft").start(B, PrecombatMain);
        if cast {
            s.pass();
            s.cast(A, "Rowan").resolve();
        }
        if later {
            s.to_turn(B, PrecombatMain);
        }
        s.legal().len()
    };
    assert_eq!((ways(false, false), ways(false, true)), (2, 2));
    assert_eq!((ways(true, false), ways(true, true)), (2, 1));
}
// Only the kicked spell can be paid for. [CR 601.2b, 601.2g, 702.33a]
#[test]
fn mana_for_kicked_spells_alone() {
    let s = scene().battlefield(A, "Throne").hand(A, "Kick Bear; Newt").start(A, PrecombatMain);
    assert!(s.offers("Kick Bear"));
}
// It is another object once it has been shuffled in, and none of the milled cards. [CR 400.7, 701.17d]
#[test]
fn a_milled_card_that_is_shuffled_in() {
    let s = scene().hand(A, "Locke").library(A, "Progenitus; 9 Eft").library(B, "Newt; 9 Eft");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Locke").resolve();
    assert_eq!(s.names(A, Zone::Library).len(), 10);
    assert!(s.offers("Newt") && !s.offers("Progenitus"));
}
// What lets it be cast goes with it to the stack, and works from there. [CR 400.7g, 702.109a]
#[test]
fn an_alternative_cost_that_a_card_was_given() {
    let s = scene().battlefield(A, "Night Dash; Mountain").graveyard(A, "Hill Giant");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Hill Giant").resolve();
    assert_eq!(s.can_attack(), ["Hill Giant"], "haste, as its dash cost was paid");
    s.to(End).resolve();
    assert_eq!(s.names(A, Zone::Hand), ["Hill Giant"]);
}
// "You may cast this card from your graveyard using its warp ability." [CR 101.1, 702.185a]
#[test]
fn warp_from_a_graveyard() {
    let s = scene().battlefield(A, "Swamp").graveyard(A, "Culler").library(A, "9 Newt");
    let mut s = s.library(B, "9 Newt").start(A, PrecombatMain);
    s.cast(A, "Culler").resolve();
    assert!(s.names(A, Zone::Battlefield).contains(&"Culler".to_string()));
    s.to(End).resolve();
    assert_eq!(s.names(A, Zone::Exile), ["Culler"]);
    s.to_turn(B, PrecombatMain).to_turn(A, PrecombatMain);
    assert!(!s.offers("Culler"), "from exile it costs its mana cost");
}
// The Equipment gives the ability, not what made the Equipment. [CR 201.5a]
#[test]
fn what_a_token_gives() {
    let mut s = scene().battlefield(A, "Toggo; Memnite").start(A, PrecombatMain);
    s.activate("Toggo").resolve();
    s.activate("Rock").target(&["Memnite"]).resolve();
    s.activate("Memnite").resolve();
    assert_eq!(s.names(A, Zone::Battlefield), ["Toggo", "Memnite"]);
    assert_eq!(s.life(A), 22);
}
// Only those that a counter was put on. [CR 701.34a, 608.2h]
#[test]
fn what_got_counters_by_proliferating() {
    let s = scene().hand(A, "Ripples").battlefield(A, "Memnite (1 charge); Newt; Eft (1 charge)");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Ripples").pass().pass().select(&["Memnite"]);
    assert_eq!(s.names(A, Zone::Battlefield), ["Newt", "Eft"]);
}
// Twice rather than once, and not more. [CR 602.5b, 702.142a]
#[test]
fn boasting_twice() {
    for (with, times) in [("Boaster", 1), ("Boaster; Birgi", 2)] {
        let mut s = scene().battlefield(A, with).start(A, PrecombatMain);
        assert!(!s.can_activate("Boaster"));
        s.attack(&["Boaster"]);
        for _ in 0..times {
            s.activate("Boaster").resolve();
        }
        assert!(!s.can_activate("Boaster"), "{with}");
        assert_eq!(s.life(A), 20 + times);
    }
}
// With what is listed, and nothing else. [CR 708.2, 708.2a]
#[test]
fn turned_face_down_as_something() {
    let s = scene().hand(A, "Conversion").battlefield(B, "Serra Angel").start(A, PrecombatMain);
    let mut s = s;
    s.cast_at(A, "Conversion", "Serra Angel").resolve();
    let o = s.game.zone(Zone::Battlefield, B)[0];
    let c = s.game.chars(o);
    assert_eq!((c.power, c.toughness), (Some(3), Some(1)));
    assert!(c.is(CardType::Artifact) && c.is(CardType::Creature));
    assert!(c.abilities.is_empty() && c.colors.is_empty() && c.name.is_empty());
}
// Each unlocked half is a door, and has a name of its own. [CR 709.5c]
#[test]
fn doors_and_their_names() {
    let s = scene().hand(A, "2 Hallway; 2 Count Doors").start(A, PrecombatMain);
    let mut s = s;
    s.cast_side(A, "Hallway // Attic", 1).resolve();
    s.cast_side(A, "Hallway // Attic", 1).resolve();
    s.cast(A, "Count Doors").resolve();
    assert_eq!(s.life(A), 20 + 20 + 1);
    let obj = s.game.zone(Zone::Battlefield, A)[0];
    s.choose(Choice::Door { obj, half: 1 });
    s.cast(A, "Count Doors").resolve();
    assert_eq!(s.life(A), 41 + 30 + 2);
}
// Everybody by their own number, at the same time. [CR 608.2e, 701.17a, 111.2]
#[test]
fn as_many_for_each_player_as_they_have() {
    let s = scene().hand(A, "Fancies; Newt").hand(B, "3 Eft").library(A, "9 Eft");
    let mut s = s.library(B, "9 Eft").graveyard(B, "Newt").start(A, PrecombatMain);
    s.cast(A, "Fancies").resolve();
    let snakes = |s: &Play, p| {
        let all = s.names(p, Zone::Battlefield);
        all.iter().filter(|n| n.starts_with("Snake")).count()
    };
    assert_eq!((s.names(A, Zone::Library).len(), s.names(B, Zone::Library).len()), (8, 6));
    assert_eq!((snakes(&s, A), snakes(&s, B)), (1, 4));
}
// Of the spell that was cast, not of what counts them. [CR 702.44a]
#[test]
fn colors_spent_on_another_spell() {
    for (lands, n) in [("Forest; 5 Mountain", 2), ("6 Forest", 1)] {
        let spell = if n == 2 { "Hill Giant" } else { "Craw Wurm" };
        let lands = if n == 2 { "Forest; 3 Mountain" } else { lands };
        let s = scene().battlefield(A, "Archaic").battlefield(A, lands).hand(A, spell);
        let mut s = s.start(A, PrecombatMain);
        s.cast(A, spell).pay().resolve();
        assert_eq!(s.life(A), 20 + n, "{spell}");
    }
}
// It comes back as an Aura, so its controller chooses what it enchants. [CR 303.4f, 303.4g, 614.12]
#[test]
fn a_creature_that_comes_back_as_an_aura() {
    let back = |with: &str| {
        let s = scene().battlefield(A, "Lion").battlefield(A, with).hand(B, "Deadly Blade");
        let mut s = s.battlefield(B, "2 Swamp; Serra Angel").start(A, PrecombatMain);
        s.pass().cast_at(B, "Deadly Blade", "Lion").pay().resolve().pass().pass();
        s
    };
    let mut s = back("Memnite; Newt");
    s.select(&["Memnite"]);
    let c = s.game.chars(s.permanent("Memnite"));
    assert_eq!((c.power, c.toughness), (Some(3), Some(3)));
    assert!(!s.game.chars(s.permanent("Lion")).is(CardType::Creature));
    let s = back("Forest");
    assert_eq!(s.names(A, Zone::Graveyard), ["Lion"], "there is nothing that it could enchant");
}
// How many modes there are depends on X, and X on what can be paid. [CR 601.2b, 107.3a, 700.2d]
#[test]
fn as_many_modes_as_x() {
    let s = scene().hand(A, "Confluence").battlefield(A, "4 Swamp").start(A, PrecombatMain);
    let mut s = s;
    s.cast(A, "Confluence").expects(A, Reason::X);
    s.x(3).choose(Choice::Mode(0)).choose(Choice::Mode(1)).choose(Choice::Mode(1));
    s.pay().resolve();
    assert_eq!(s.life(A), 41);
    let all = s.game.zone(Zone::Battlefield, A).iter().map(|o| s.game.object(*o).unwrap());
    assert!(all.into_iter().all(|o| o.tapped));
}
/// Pay for what has been announced with the mana abilities that are advised. Of the colors that a mana
/// could be, the first is chosen with which there is advice again.
fn pay_as_advised(s: &mut Play) {
    for _ in 0..60 {
        let d = s.decision().clone();
        match (d.reason, &d.kind, s.game.payment_advice()) {
            (Reason::ManaAbilities, _, Some(c)) => s.choose(c),
            (Reason::ManaAbilities, ..) => panic!("no advice: {d:?}"),
            (Reason::SpendMana, ..) if !s.game.pays_for_mana() => s.answer(Answer::Choose(0)),
            (Reason::ManaColor | Reason::SpendMana, Kind::Choose { options, .. }, _) => {
                let works = |i: &usize| {
                    let mut then = s.clone();
                    then.answer(Answer::Choose(*i));
                    then.game.payment_in_sight()
                };
                let i = (0..options.len()).find(works);
                let i = i.unwrap_or_else(|| panic!("none of them is good: {d:?}"));
                s.answer(Answer::Choose(i))
            }
            (Reason::PayCost, Kind::Choose { .. }, _) => s.answer(Answer::Choose(0)),
            (Reason::PayCost, Kind::Select { from, min, .. }, _) => {
                s.answer(Answer::Select(from[..*min].to_vec()))
            }
            _ => return,
        };
    }
    panic!("it takes too long");
}
/// Whether `spell` is offered with these on the battlefield and in the graveyard of its owner. If it
/// is, it is also cast as advised.
fn is_paid_for(board: &str, graveyard: &str, spell: &str) -> bool {
    let s = scene().battlefield(A, board).graveyard(A, graveyard).hand(A, spell);
    let mut s = s.battlefield(B, "Hill Giant").start(A, PrecombatMain);
    if !s.offers(spell) {
        return false;
    }
    s.begin_cast(A, spell);
    if s.decision().reason == Reason::Targets {
        s.target(&["B"]);
    }
    pay_as_advised(&mut s);
    assert_eq!(s.stack(), [spell], "{board}");
    true
}
// What is offered can be paid for: how much mana a permanent makes now counts, what it is of, and what
// it takes to make it. [CR 601.2g, 601.2h, 605.3a]
#[test]
fn only_what_can_be_paid_for_is_offered() {
    for (board, spell, can) in [
        // As much as there are creatures.
        ("Forest; Gaea's Cradle", "Craw Wurm", false),
        ("Forest; Gaea's Cradle", "Serra Angel", false),
        ("Forest; Gaea's Cradle; 5 Memnite", "Craw Wurm", true),
        // Devotion to one color, for two mana.
        ("Swamp; Nykthos, Shrine to Nyx", "Craw Wurm", false),
        // Three lands that need each other.
        ("Tron Mine", "Icy Manipulator", false),
        ("Tron Mine; Swamp", "Shock", false),
        ("Mountain; Tron Mine", "Shock", true),
        ("Tron Mine; Tron Plant", "Icy Manipulator", false),
        ("Tron Mine; Tron Plant; Forest", "Icy Manipulator", true),
        ("Swamp; Coffers", "Icy Manipulator", false),
        // Mana for mana.
        ("Swamp; Signet", "Icy Manipulator", false),
        ("Swamp; Signet", "Shock", true),
        ("Swamp; Signet; Signet", "Helix", true),
        ("Signet; Signet", "Shock", false),
        // Two of the same color, and a Signet that makes one of them, or none.
        ("4 Forest; Signet", "Serra Angel", false),
        ("2 Forest; Plains; Signet", "Serra Angel", false),
        ("3 Forest; Plains; Signet", "Serra Angel", true),
        ("4 Forest; Plains; Dark Signet", "Serra Angel", false),
        ("2 Forest; 2 Plains; Dark Signet", "Serra Angel", true),
        ("Mountain; Prairie", "Helix", true),
        ("Forest; Prairie", "Helix", false),
        // Each is sacrificed only once, and tapped only once.
        ("Treasure Box; Swamp", "Helix", false),
        ("Treasure Box; Mountain", "Helix", true),
        ("2 Treasure Box", "Helix", true),
        ("2 Bone Altar; Memnite", "Helix", false),
        ("2 Bone Altar; 2 Memnite", "Helix", true),
        ("2 Tapping Drum; Memnite", "Helix", false),
        ("2 Tapping Drum; 2 Memnite", "Helix", true),
        ("Tapping Drum; Elf Maid", "Helix", false),
        ("Tapping Drum; Elf Maid; Memnite", "Any Two", true),
        // All of one color.
        ("Three Flowers", "Helix", false),
        ("Three Flowers; Plains", "Helix", true),
    ] {
        assert_eq!(is_paid_for(board, "", spell), can, "{spell} with {board}");
    }
}
// Mana that can't be spent on this is no way to pay for it, neither when it is offered nor in the
// advice. [CR 106.6]
#[test]
fn mana_for_something_else_is_not_offered() {
    let four = "Memnite; 3 Hill Giant";
    assert!(!is_paid_for("Forest; Nest", four, "Icy Manipulator"));
    assert!(is_paid_for("Mountain; Nest", "Memnite; 2 Hill Giant", "Hill Giant"));
    assert!(!is_paid_for("Forest; Nest", four, "Craw Wurm"));
}
// A creature that is tapped for mana can't be tapped for convoke as well, and a permanent whose own
// ability needs {T} can't pay for it. [CR 702.51a, 601.2h, 602.2b]
#[test]
fn nothing_is_tapped_twice_for_one_cost() {
    assert!(!is_paid_for("Elf Maid", "", "Together"));
    assert!(is_paid_for("Elf Maid; Memnite", "", "Together"));
    for (with, can) in [("Mill Land", false), ("Mill Land; Forest", true)] {
        let s = scene().battlefield(A, with).start(A, PrecombatMain);
        let second = |c: &Choice| matches!(c, Choice::Activate { ability: 1, .. });
        assert_eq!(s.options().iter().any(second), can, "{with}");
    }
}

// The cost of a special action can be reduced like others. [CR 116.2k, 118.7, 702.170a]
#[test]
fn plotting_costs_less() {
    for (with, can) in [("Forest", false), ("Doc; Forest", true)] {
        let s = scene().hand(A, "Plotted Bear").battlefield(A, with).start(A, PrecombatMain);
        assert_eq!(s.allows_special("Plotted Bear"), can, "{with}");
        if can {
            let mut s = s;
            s.special("Plotted Bear").pay();
            assert_eq!(s.names(A, Zone::Exile), ["Plotted Bear"]);
        }
    }
}
// [CR 101.2, 605.1a]
#[test]
fn life_only_for_mana_abilities() {
    let s = scene().battlefield(A, "Sylex; Hurting Land; Blood Draw").hand(A, "Shock");
    let mut s = s.start(A, PrecombatMain);
    assert!(!s.can_activate("Blood Draw"));
    s.begin_cast(A, "Shock").target(&["B"]);
    pay_as_advised(&mut s);
    s.resolve();
    assert_eq!((s.life(A), s.life(B)), (19, 18));
}
// It is divided as it resolves, among those that are still legal, so nobody chooses. [CR 107.1a, 608.2b]
#[test]
fn damage_divided_evenly() {
    let s = scene().hand(A, "Even Fire").battlefield(A, "7 Mountain");
    let mut s = s.battlefield(B, "Hill Giant; Craw Wurm").start(A, PrecombatMain);
    s.cast(A, "Even Fire").x(5).target(&["Hill Giant", "Craw Wurm"]).pay().resolve();
    assert_eq!((s.damage("Hill Giant"), s.damage("Craw Wurm")), (2, 2));
}
// Of whatever kinds, but all from the same. [CR 118.3, 601.2b]
#[test]
fn counters_of_several_kinds_from_one_permanent() {
    let s = scene().battlefield(A, "Refinery; Memnite (2 +1/+1, 1 charge); Memnite (2 charge)");
    let mut s = s.start(A, PrecombatMain);
    s.activate("Refinery").x(3).pay();
    s.resolve();
    assert_eq!(s.life(A), 23);
    let left: Vec<u32> = s
        .game
        .zone(Zone::Battlefield, A)
        .iter()
        .map(|o| s.game.counters((*o).into()).values().sum())
        .collect();
    assert_eq!(left.iter().sum::<u32>(), 2);
}
// [CR 106.7]
#[test]
fn lands_that_could_produce_colorless() {
    for (theirs, can) in
        [("2 Forest", false), ("Forest; Tron Mine", false), ("Prairie; Tron Mine", true)]
    {
        let s = scene().hand(A, "Charmaw").battlefield(A, "2 Mountain").battlefield(B, theirs);
        assert_eq!(s.start(A, PrecombatMain).offers("Charmaw"), can, "{theirs}");
    }
}
// [CR 116.2m, 118.7, 709.5e]
#[test]
fn unlocking_costs_less() {
    for (with, can) in [("5 Island", 0), ("Glimmer; 5 Island", 1)] {
        let s = scene().battlefield(A, with).hand(A, "Bottomless Pool");
        let mut s = s.start(A, PrecombatMain);
        // It has a trigger, which has no target here.
        s.cast_side(A, "Bottomless Pool // Locker Room", 1).pay().resolve().resolve();
        assert_eq!(s.doors().len(), can, "{with}");
    }
}
// [CR 115.4, 101.2]
#[test]
fn abilities_cant_target_it_but_spells_can() {
    let s = scene().battlefield(A, "Pinger; 3 Swamp").hand(A, "Deadly Blade");
    let mut s = s.battlefield(B, "Heir").start(A, PrecombatMain);
    assert!(!s.can_activate("Pinger"));
    s.cast_at(A, "Deadly Blade", "Heir").pay().resolve();
    assert_eq!(s.names(B, Zone::Graveyard), ["Heir"]);
}
// Mana abilities are activated abilities, and this isn't one itself: it goes on the stack.
// [CR 605.1a, 605.3b, 603.3]
#[test]
fn a_mana_ability_is_an_ability() {
    let s = scene().battlefield(A, "Moon Reader; Elf Maid; Spawn; Forest").start(A, PrecombatMain);
    let mut s = s;
    s.activate("Forest");
    assert!(s.stack().is_empty());
    s.activate("Elf Maid");
    let green = s.options()[0];
    s.choose(green);
    assert_eq!(s.stack(), ["Moon Reader ability"]);
    s.resolve();
    // It was a creature when that was activated.
    s.activate("Spawn").resolve();
    assert_eq!(s.life(A), 22);
}
