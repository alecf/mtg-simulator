//! Secret choices, who chooses attackers and blockers, how something may be cast and paid for,
//! what enters by an effect, and mana that comes along with other mana.

use Step::*;
use mtg_cards::scenario::*;

const CARDS: &str = r#"[
  // Kicked spells, attacking alone, thirds, paying life.
  (name: "Kicker Bear", mana_cost: "{G}", types: [Creature], power: 2, toughness: 2, abilities: [
    Named(word: Kicker, cost: [Mana("{1}")])]),
  (name: "Roost", types: [Enchantment], abilities: [
    Triggered(when: Casts(who: You, what: [PaidFor("Kicker")]), body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Kicker Stone", types: [Artifact], abilities: [
    Activated(cost: [Tap], body: (effects: [AddManaOf(choices: These([Colorless]), only: [Cast([PaidFor("Kicker")])])]))]),
  (name: "Lone Wolf", types: [Enchantment], abilities: [
    Static(what: [Type(Creature), ControlledBy(You), AttackingAlone], does: [Boost(power: N(2), toughness: N(0))])]),
  (name: "Thirds", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [LoseLife(who: Opponents, amount: Share(of: Life(Slot("them")), parts: 3, up: true)),
      LoseLife(who: You, amount: Share(of: Life(You), parts: 3))])]),
  (name: "Blood Tithe", types: [Enchantment], abilities: [
    Triggered(when: LosesLife(who: You, paid: true), body: (effects: [
      LoseLife(who: Opponents, amount: TriggeringAmount)]))]),
  (name: "Pact", types: [Artifact], abilities: [
    Activated(cost: [Life(N(3))], body: (effects: [LoseLife(who: You, amount: N(1))]))]),
  // Becoming attached.
  (name: "Eager Blade", mana_cost: "{0}", types: [Artifact], subtypes: ["Equipment"], abilities: [
    Named(word: Equip, cost: [Mana("{0}")]),
    Triggered(when: Attached(what: [This], to: [Type(Creature)]), body: (effects: [
      PutCounters(kind: "+1/+1", on: TriggeringOther)]))]),
  (name: "Eager Halo", mana_cost: "{0}", types: [Enchantment], subtypes: ["Aura"], abilities: [
    Enchant([Type(Creature)]),
    Triggered(when: Attached(what: [This]), body: (effects: [GainLife(who: You, amount: N(1))]))]),
  // What happened in earlier turns, and how many did it.
  (name: "Nothing", mana_cost: "{0}", types: [Instant], abilities: [Spell(effects: [])]),
  (name: "Memory", types: [Artifact], abilities: [
    Activated(cost: [Mana("{0}")], body: (effects: [
      GainLife(who: You, amount: HowOften(when: Casts(who: You), during: YourLastTurn))]))]),
  (name: "Headcount", types: [Artifact], abilities: [
    Activated(cost: [Mana("{0}")], body: (effects: [
      GainLife(who: You, amount: HowMany(when: Damage(source: [Type(Creature), ControlledBy(You)])))]))]),
  // What enters by an effect, or because of a card in a graveyard.
  (name: "Bring Back", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(targets: [(what: [In(Graveyard)])], effects: [
      Rules(rules: [Replace(would: Enter(what: [Among(Target(0)), Type(Creature)]), does: [Counters(kind: "+1/+1", count: N(2))])]),
      Move(what: Target(0), to: Battlefield)])]),
  (name: "Departed", types: [Creature], power: 5, toughness: 5, abilities: [
    Replace(would: Enter(what: [Type(Creature), ControlledBy(You)]), does: [Counters(kind: "+1/+1")], zone: Graveyard)]),
  // Secrets.
  (name: "Auction", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [ChooseNumber(who: Players, max: N(9), secret: true, slot: "n"),
      LoseLife(who: All([Player, ChoseNumber("n", Eq, Most(of: Players, each: NumberOf("n", Slot("it"))))]),
        amount: NumberOf("n", Slot("them")))])]),
  (name: "Ballot", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [ChooseWord(who: Players, from: Named(["fame", "money"]), secret: true, slot: "w"),
      GainLife(who: All([Player, ChoseWord("w", "money")]), amount: N(4))])]),
  // Who decides.
  (name: "Puppets", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [Rules(rules: [ChoosesCombat(attacks: true, blocks: true)])])]),
  (name: "This Way", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [ChooseWord(from: Named(["left", "right"]), slot: "way"),
      LoseLife(who: Toward("way", You), amount: N(1))])]),
  // How something may be cast.
  (name: "Graverobber", types: [Creature], power: 1, toughness: 1, abilities: [
    MayPlayFrom(from: Graveyard, what: [Type(Creature)], any_mana: true)]),
  (name: "Dasher", mana_cost: "{G}", types: [Creature], power: 1, toughness: 1, abilities: [
    Named(word: Dash, cost: [Mana("{U}")])]),
  (name: "Dash Again", types: [Enchantment], abilities: [
    MayPlayFrom(from: Graveyard, what: [Type(Creature)], word: Dash)]),
  (name: "Quick Smith", types: [Creature], power: 1, toughness: 1, abilities: [
    AsThoughFlash(of: Abilities(activated_by: You, word: Equip))]),
  (name: "Black X", mana_cost: "{X}{1}", types: [Sorcery], abilities: [
    XOnly(Black), Spell(effects: [LoseLife(who: Opponents, amount: X)])]),
  (name: "Black X Rock", types: [Artifact], abilities: [
    XOnly(Black),
    Activated(cost: [Mana("{X}")], body: (effects: [LoseLife(who: Opponents, amount: X)]))]),
  (name: "Ornithopter", mana_cost: "{0}", types: [Artifact, Creature], power: 0, toughness: 2),
  // Who taps something, piles that are face down, and an alternative cost used up.
  (name: "Frost Queen", types: [Enchantment], abilities: [
    Triggered(when: Tapped(what: [Type(Creature), ControlledBy(Opponents)], by: You),
      body: (effects: [GainLife(who: You, amount: N(1))]))]),
  (name: "Freeze", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [Tap(Target(0))])]),
  (name: "Ransom", mana_cost: "{0}", types: [Sorcery], abilities: [
    Spell(effects: [Note(what: Top(count: N(3)), slot: "all"), Reveal(what: Slot("all"), to: Opponents),
      Piles(what: Slot("all"), by: Opponents, face_down: true, slot: "one", other: "two"),
      Move(what: Slot("one"), to: Hand), Move(what: Slot("two"), to: Graveyard)])]),
  (name: "Free Once", types: [Enchantment], abilities: [
    MayPlayFrom(from: Hand, what: [Type(Sorcery)], once: true, paying: [Life(N(1))])]),
  // Mana only for some costs.
  (name: "Stone Of X", types: [Artifact], abilities: [
    Activated(cost: [Tap], body: (effects: [AddManaOf(choices: These([Colorless]), count: N(2), only: [ForX])]))]),
  (name: "Turner", types: [Artifact], abilities: [
    Activated(cost: [Tap], body: (effects: [AddManaOf(choices: These([Green]), count: N(3),
      only: [Special(of: TurnFaceUp, what: [Type(Creature)])])]))]),
  (name: "Foreteller", types: [Artifact], abilities: [
    Activated(cost: [Tap], body: (effects: [AddManaOf(choices: These([Blue]), count: N(2), only: [Special(of: Foretell)])]))]),
  (name: "Hidden", mana_cost: "{5}", types: [Creature], power: 4, toughness: 4, abilities: [
    Morph(cost: [Mana("{2}{G}")])]),
  (name: "Seen Before", mana_cost: "{1}", types: [Sorcery], abilities: [
    Spell(effects: []), Named(word: Foretell, cost: [Mana("{1}")])]),
  (name: "X Rock", types: [Artifact], abilities: [
    Activated(cost: [Mana("{X}")], body: (effects: [LoseLife(who: Opponents, amount: X)])),
    Activated(cost: [Mana("{1}")], body: (effects: [LoseLife(who: Opponents, amount: N(9))]))]),
  // Mana that comes along.
  (name: "Sprawl", mana_cost: "{0}", types: [Enchantment], subtypes: ["Aura"], abilities: [
    Enchant([Subtype("Forest")]),
    Triggered(when: TappedForMana(what: [Among(Host(This))]), body: (effects: [
      AddManaOf(who: Controller(Triggering), choices: These([Red]))]))]),
  (name: "Two Dear", mana_cost: "{R}{G}", types: [Sorcery], abilities: [Spell(effects: [])]),
  (name: "Three", mana_cost: "{3}", types: [Sorcery], abilities: [Spell(effects: [])]),
  (name: "Part", types: [Land], abilities: [
    Activated(cost: [Tap], body: (effects: [If(cond: Exists([Type(Artifact), ControlledBy(You)]),
      then: [AddManaOf(choices: These([Colorless]), count: N(3))],
      or_else: [AddManaOf(choices: These([Colorless]))])]))]),
  (name: "Cradle", types: [Land], abilities: [
    Activated(cost: [Tap], body: (effects: [
      AddManaOf(choices: These([Green]), count: Count(All([Type(Creature), ControlledBy(You)])))]))]),
  (name: "Sun", types: [Artifact], abilities: [
    Replace(would: Enter(), does: [First([ChooseWord(from: Any(Color), slot: "color"), Link("color")])]),
    Triggered(when: TappedForMana(what: [Type(Land), ControlledBy(You)], chosen: "color"), body: (effects: [
      GainLife(who: You, amount: N(1))]))], mana_cost: "{0}"),
]"#;
fn scene() -> Scenario {
    Scenario::new().define(CARDS).library(A, "9 Forest").library(B, "9 Forest")
}
fn settle(s: &mut Play) {
    while !s.stack().is_empty() {
        s.pass();
    }
}
#[track_caller]
fn kick(s: &mut Play, kicked: bool) {
    s.expects(A, Reason::OptionalCosts);
    let paid = s.options()[0];
    s.choose(if kicked { paid } else { Choice::Done });
    if s.decision().reason == Reason::OptionalCosts {
        s.choose(Choice::Done);
    }
}
fn plus(s: &Play, name: &str) -> u32 {
    let all = &s.game.object(s.permanent(name)).unwrap().counters;
    all.values().sum()
}

// "Whenever you cast a kicked spell", "spend this mana only to cast kicked spells".
// [CR 106.6, 702.33d]
#[test]
fn kicked_spells() {
    for kicked in [true, false] {
        let s = scene().battlefield(A, "Roost; Forest; Island").hand(A, "Kicker Bear");
        let mut s = s.start(A, PrecombatMain);
        s.begin_cast(A, "Kicker Bear");
        kick(&mut s, kicked);
        s.pay();
        settle(&mut s);
        assert_eq!(s.life(A), 20 + i32::from(kicked));
    }
}
#[test]
fn mana_for_kicked_spells() {
    let s = scene().battlefield(A, "Kicker Stone; Forest").hand(A, "Kicker Bear");
    let mut s = s.start(A, PrecombatMain);
    s.activate("Kicker Stone");
    s.begin_cast(A, "Kicker Bear");
    kick(&mut s, true);
    s.pay().resolve();
    assert!(s.mana(A).is_empty());
}
// [CR 506.5]
#[test]
fn attacking_alone() {
    for (who, life) in [(&["Memnite"][..], 17), (&["Memnite", "Hill Giant"], 16)] {
        let s = scene().battlefield(A, "Lone Wolf; Memnite; Hill Giant");
        let mut s = s.start(A, PrecombatMain);
        s.attack(who).to(PostcombatMain);
        assert_eq!(s.life(B), life);
    }
}
// [CR 107.1a]
#[test]
fn a_third() {
    let mut s = scene().hand(A, "Thirds").start(A, PrecombatMain);
    s.cast_and_resolve(A, "Thirds");
    assert_eq!((s.life(A), s.life(B)), (14, 13));
}
// "Whenever you pay life": losing it otherwise isn't that. [CR 119.4]
#[test]
fn paying_life() {
    let mut s = scene().battlefield(A, "Blood Tithe; Pact").start(A, PrecombatMain);
    s.activate("Pact");
    settle(&mut s);
    assert_eq!((s.life(A), s.life(B)), (16, 17));
}
// Equipping the same creature again does nothing. [CR 301.5c, 701.3b]
#[test]
fn becoming_attached() {
    let s = scene().battlefield(A, "Eager Blade; Memnite; Hill Giant").hand(A, "Eager Halo");
    let mut s = s.start(A, PrecombatMain);
    for (on, memnite, giant) in [("Memnite", 1, 0), ("Memnite", 1, 0), ("Hill Giant", 1, 1)] {
        s.activate("Eager Blade").target(&[on]);
        settle(&mut s);
        assert_eq!((plus(&s, "Memnite"), plus(&s, "Hill Giant")), (memnite, giant));
    }
    s.cast_at(A, "Eager Halo", "Memnite");
    settle(&mut s);
    assert_eq!(s.life(A), 21);
}
// [CR 608.2i]
#[test]
fn your_last_turn() {
    let s = scene().battlefield(A, "Memory").hand(A, "2 Nothing").hand(B, "Nothing");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Nothing").resolve().cast(A, "Nothing").resolve();
    s.activate("Memory").resolve();
    assert_eq!(s.life(A), 20);
    s.to_turn(B, PrecombatMain);
    s.cast(B, "Nothing").resolve();
    s.to_turn(A, PrecombatMain).activate("Memory").resolve();
    assert_eq!(s.life(A), 22);
    s.to_turn(A, PrecombatMain).activate("Memory").resolve();
    assert_eq!(s.life(A), 22);
}
#[test]
fn how_many_dealt_damage() {
    let s = scene().battlefield(A, "Headcount; Memnite; Hill Giant; Ornithopter");
    let mut s = s.start(A, PrecombatMain);
    s.attack(&["Memnite", "Hill Giant"]).to(PostcombatMain);
    s.activate("Headcount").resolve();
    assert_eq!(s.life(A), 22);
}

// "If a creature enters this way, it enters with two +1/+1 counters". [CR 614.12]
#[test]
fn entering_this_way() {
    let s = scene().graveyard(A, "Memnite; Pact").hand(A, "2 Bring Back; Ornithopter");
    let mut s = s.start(A, PrecombatMain);
    for (name, n) in [("Memnite", 2), ("Pact", 0)] {
        s.cast_at(A, "Bring Back", name).resolve();
        assert_eq!(plus(&s, name), n, "{name}");
    }
    s.cast(A, "Ornithopter").resolve();
    assert_eq!(plus(&s, "Ornithopter"), 0);
}
// [CR 113.6b, 614.12]
#[test]
fn said_from_a_graveyard() {
    let s = scene().graveyard(A, "Departed").hand(A, "Memnite").hand(B, "Memnite");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Memnite").resolve();
    assert_eq!(plus(&s, "Memnite"), 1);
    s.to_turn(B, PrecombatMain).cast(B, "Memnite").resolve();
    assert_eq!(plus(&s, "Memnite#2"), 0);
}

// "Each player secretly chooses a number. The players with the highest lose that much life."
// [CR 608.2d]
#[test]
fn secret_numbers() {
    for (a, b, lives) in [(3, 5, (20, 15)), (4, 4, (16, 16)), (2, 0, (18, 20))] {
        let mut s = scene().hand(A, "Auction").start(A, PrecombatMain);
        s.cast(A, "Auction").pass().pass();
        s.expects(A, Reason::Amount).answer(Answer::Number(a));
        s.expects(B, Reason::Amount).answer(Answer::Number(b));
        assert_eq!((s.life(A), s.life(B)), lives);
    }
}
#[test]
fn secret_words() {
    let mut s = scene().hand(A, "2 Ballot").start(A, PrecombatMain);
    s.cast(A, "Ballot").pass().pass();
    s.expects(A, Reason::ChooseWord).answer(Answer::Choose(0));
    s.expects(B, Reason::ChooseWord).answer(Answer::Choose(1));
    assert_eq!((s.life(A), s.life(B)), (20, 24));
}

// "You choose which creatures attack this turn", and which block. [CR 508.1, 509.1]
#[test]
fn choosing_for_another() {
    let s = scene().battlefield(A, "Memnite").battlefield(B, "Hill Giant").hand(A, "Puppets");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Puppets").resolve();
    s.attack(&["Memnite"]);
    while s.decision().reason != Reason::Blockers {
        s.pass();
    }
    assert_eq!((s.decision().player, s.decision().decider), (B, A));
    s.answer(Answer::Block(vec![]));
    s.to(PostcombatMain);
    assert_eq!(s.life(B), 19);
    // Only this turn.
    s.to_turn(B, PrecombatMain).attack(&[]);
}
#[test]
fn another_chooses_the_attack() {
    let s = scene().battlefield(A, "Memnite").hand(B, "Puppets");
    let mut s = s.start(A, Upkeep);
    s.priority(B).cast(B, "Puppets").resolve();
    while s.decision().reason != Reason::Attackers {
        s.pass();
    }
    assert_eq!((s.decision().player, s.decision().decider), (A, B));
}
// [CR 103.8]
#[test]
fn in_a_chosen_direction() {
    for (n, who) in [(0, B), (1, C)] {
        let mut s = Scenario::of(3).define(CARDS).hand(A, "This Way").start(A, PrecombatMain);
        s.cast(A, "This Way").pass().pass().pass();
        s.answer(Answer::Choose(n));
        assert_eq!([B, C].map(|p| s.life(p) < 20), [who == B, who == C]);
    }
}

// "Mana of any type can be spent to cast those spells", and only those. [CR 609.4b]
#[test]
fn any_mana_for_those() {
    let s = scene().battlefield(A, "Graverobber; Island").graveyard(A, "Llanowar Elves");
    let mut s = s.hand(A, "Llanowar Elves").start(A, PrecombatMain);
    let elves = s.find(Zone::Graveyard, A, "Llanowar Elves");
    let held = s.find(Zone::Hand, A, "Llanowar Elves");
    assert!(s.options().contains(&Choice::Cast(elves)));
    assert!(!s.options().contains(&Choice::Cast(held)));
    s.choose(Choice::Cast(elves)).pay().resolve();
    s.permanent("Llanowar Elves");
}
// "Using their dash abilities." [CR 601.3, 702.109a]
#[test]
fn only_by_a_keyword() {
    for (land, can) in [("Island", true), ("Forest", false)] {
        let s = scene().battlefield(A, "Dash Again").battlefield(A, land);
        let mut s = s.graveyard(A, "Dasher; Llanowar Elves").start(A, PrecombatMain);
        assert!(!s.offers("Llanowar Elves"));
        assert_eq!(s.offers("Dasher"), can, "{land}");
        if can {
            s.cast(A, "Dasher").resolve();
            assert!(s.game.chars(s.permanent("Dasher")).has(mtg_engine::card::Keyword::Haste));
        }
    }
}
// "You may activate equip abilities any time you could cast an instant." [CR 602.5d]
#[test]
fn equipping_like_an_instant() {
    for (board, can) in [("Quick Smith", true), ("Memnite", false)] {
        let s = scene().battlefield(A, "Bonesplitter; Forest").battlefield(A, board);
        let s = s.start(A, Upkeep);
        assert_eq!(s.can_activate("Bonesplitter"), can, "{board}");
    }
}
// "Spend only black mana on X." [CR 107.3a, 601.2h]
#[test]
fn only_black_for_x() {
    let s = scene().battlefield(A, "3 Swamp; 2 Island").hand(A, "Black X");
    let mut s = s.start(A, PrecombatMain);
    s.begin_cast(A, "Black X").expects(A, Reason::X);
    let Kind::Number { max, .. } = s.decision().kind else { panic!() };
    assert_eq!(max, 3);
    s.x(3).pay().resolve();
    assert_eq!(s.life(B), 17);

    let s = scene().battlefield(A, "Swamp; 2 Island; Black X Rock");
    let mut s = s.start(A, PrecombatMain);
    s.activate("Black X Rock").expects(A, Reason::X);
    let Kind::Number { max, .. } = s.decision().kind else { panic!() };
    assert_eq!(max, 1);
}

// "Whenever you tap a creature an opponent controls": not when they do. [CR 701.26a]
#[test]
fn who_taps_it() {
    let s = scene().battlefield(A, "Frost Queen").hand(A, "Freeze").hand(B, "Freeze");
    let mut s = s.battlefield(B, "Memnite; Hill Giant; Ornithopter").start(A, PrecombatMain);
    s.cast_at(A, "Freeze", "Memnite");
    settle(&mut s);
    assert_eq!(s.life(A), 21);
    s.to_turn(B, PrecombatMain).cast_at(B, "Freeze", "Ornithopter");
    settle(&mut s);
    s.attack(&["Hill Giant"]);
    assert_eq!(s.life(A), 21);
}
// "Separates them into a face-down pile and a face-up pile." [CR 700.3]
#[test]
fn a_pile_that_is_face_down() {
    let s = Scenario::new().define(CARDS).library(A, "Memnite; Hill Giant; Nothing; 3 Forest");
    let mut s = s.hand(A, "Ransom").start(A, PrecombatMain);
    s.cast(A, "Ransom").pass().pass();
    s.expects(B, Reason::Separate).select(&["Hill Giant"]);
    s.expects(A, Reason::ChoosePile);
    let seen = |s: &Play, p| s.game.observe(p).piles.iter().map(Vec::len).collect::<Vec<_>>();
    assert_eq!((seen(&s, A), seen(&s, B)), (vec![1, 0], vec![1, 2]));
    s.choose(Choice::Pile(1));
    let mut hand = s.names(A, Zone::Hand);
    hand.sort();
    assert_eq!(hand, ["Memnite", "Nothing"]);
}
// "Once during each of your turns, you may cast a sorcery spell from your hand by paying 1 life
// rather than its mana cost." [CR 118.9a]
#[test]
fn another_cost_once() {
    let s = scene().battlefield(A, "Free Once").hand(A, "2 Three").start(A, PrecombatMain);
    let mut s = s;
    s.cast(A, "Three").resolve();
    assert_eq!(s.life(A), 19);
    assert!(!s.offers("Three"));
    s.to_turn(A, PrecombatMain);
    assert!(s.offers("Three"));
}

// "Spend this mana only on costs that contain {X}." [CR 106.6, 107.3]
#[test]
fn mana_for_x() {
    let s = scene().battlefield(A, "Stone Of X; X Rock").start(A, PrecombatMain);
    let rock = s.permanent("X Rock");
    let can = |i| s.options().contains(&Choice::Activate { obj: rock, ability: i });
    assert!(can(0) && !can(1));
    let mut s = s;
    s.activate("X Rock").x(2).pay().resolve();
    assert_eq!(s.life(B), 18);
}
// "Only to turn creatures face up", "only to foretell cards". [CR 106.6, 116.2b, 116.2h]
#[test]
fn mana_for_special_actions() {
    let s = scene().battlefield(A, "Turner; Foreteller; 3 Island").hand(A, "Hidden; Seen Before");
    let mut s = s.start(A, PrecombatMain);
    s.cast_face_down(A, "Hidden").pay().resolve();
    assert!(!s.offers("Seen Before") && s.allows_special("Seen Before"));
    let turns = |c: &Choice| matches!(c, Choice::TurnFaceUp { .. });
    let up = s.options().into_iter().find(turns).expect("it can be paid for");
    s.choose(up).pay();
    s.permanent("Hidden");
    s.special("Seen Before").pay();
    assert_eq!(s.names(A, Zone::Exile).len(), 1);
}

// What triggers as a land is tapped for mana pays for a spell as well. [CR 106.12a, 605.4a]
#[test]
fn mana_that_comes_along() {
    let mut s = scene().battlefield(A, "Forest").hand(A, "Sprawl; Two Dear");
    s = s.battlefield(B, "Memnite");
    let mut s = s.start(A, PrecombatMain);
    assert!(!s.offers("Two Dear"));
    s.cast_at(A, "Sprawl", "Forest").resolve();
    assert!(s.offers("Two Dear"));
    s.begin_cast(A, "Two Dear");
    let forest = s.permanent("Forest");
    let advice = s.game.payment_advice();
    assert!(matches!(advice, Some(Choice::Activate { obj, .. }) if obj == forest), "{advice:?}");
    s.pay().resolve();
}
// How much a land adds now is known, not what it could add. [CR 601.2g]
#[test]
fn as_much_mana_as_there_is() {
    for (board, can) in [
        ("Part", false),
        ("Part; Pact", true),
        ("Cradle; 3 Memnite", true),
        ("Cradle; Hill Giant", false),
    ] {
        let s = scene().battlefield(A, board).hand(A, "Three").start(A, PrecombatMain);
        assert_eq!(s.offers("Three"), can, "{board}");
    }
}
// "Whenever you tap a land for mana of the chosen color." [CR 106.12a]
#[test]
fn tapped_for_the_chosen_color() {
    let s = scene().battlefield(A, "Forest; Island").hand(A, "Sun");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Sun").pass().pass();
    s.word(A, "Green");
    s.activate("Island");
    assert_eq!((s.life(A), s.stack().len()), (20, 0));
    s.activate("Forest");
    settle(&mut s);
    assert_eq!(s.life(A), 21);
}
