//! Keyword abilities that work while the card is in a hand or a graveyard: ninjutsu, dredge,
//! transmute, forecast, recover, transfigure, reinforce, unearth, scavenge, embalm, eternalize,
//! harmonize, mayhem, and web-slinging. CR 702.

use Step::*;
use mtg_cards::scenario::*;
use mtg_engine::{
    card::Keyword,
    types::{Color, ColorSet, Designation},
};

const CARDS: &str = r#"[
  (name: "Toss", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [Discard(who: You)])]),
  (name: "Think", mana_cost: "{0}", types: [Instant], abilities: [Spell(effects: [Draw(who: You)])]),
  (name: "Think Twice Over", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [Draw(who: You, count: N(2))])]),
  (name: "Kill", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [Destroy(Target(0))])]),
  (name: "Kill All", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(effects: [Destroy(All([Type(Creature)]))])]),
  (name: "Bounce", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [Move(what: Target(0), to: Hand)])]),
  (name: "Dig Out", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [In(Graveyard)])], effects: [Move(what: Target(0), to: Exile)])]),
  (name: "Blank", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [
      Lasting(what: Target(0), does: [LoseAbilities], until: Forever)])]),
  (name: "Twin", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Creature)])], effects: [Create(token: CopyOf(of: Target(0)))])]),
  (name: "Negate It", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [In(Stack)])], effects: [Counter(Target(0))])]),
  (name: "Kill Walker", mana_cost: "{0}", types: [Instant], abilities: [
    Spell(targets: [(what: [Type(Planeswalker)])], effects: [Destroy(Target(0))])]),
  (name: "Relic", mana_cost: "{4}", types: [Artifact]),
  (name: "Free", types: [Creature], power: 1, toughness: 1),
  (name: "Walker", types: [Planeswalker], loyalty: 5),
  (name: "Blue Bird", types: [Creature], power: 1, toughness: 1, mana_cost: "{U}"),
  (name: "White Bird", types: [Creature], power: 1, toughness: 1, mana_cost: "{W}"),
  (name: "Weakling", types: [Creature], power: -2, toughness: 1, mana_cost: "{G}"),
  (name: "Giant X", types: [Creature], power: 3, toughness: 3, mana_cost: "{X}{G}"),
]"#;

fn scene() -> Scenario {
    Scenario::new().define(CARDS).library(A, "9 Forest").library(B, "9 Forest")
}
fn size(s: &Play, name: &str) -> (i32, i32) {
    let c = s.game.chars(s.permanent(name));
    (c.power.unwrap(), c.toughness.unwrap())
}
fn hand(s: &Play, p: PlayerId) -> Vec<String> {
    s.names(p, Zone::Hand)
}
fn untapped(s: &Play, p: PlayerId, land: &str) -> usize {
    let all = s.game.zone(Zone::Battlefield, p).iter();
    let all = all.map(|o| (s.game.object(*o).unwrap(), s.game.chars(*o)));
    all.filter(|(o, c)| o.controller == Some(p) && !o.tapped && &*c.name == land).count()
}
/// Whether an ability of this can be activated now, wherever it is.
fn usable(s: &Play, name: &str) -> bool {
    let is =
        |c: &Choice| matches!(c, Choice::Activate { obj, .. } if &*s.game.chars(*obj).name == name);
    s.options().iter().any(is)
}
/// Put cards into graveyards in whatever order they are named. [CR 404.3]
fn in_any_order(s: &mut Play) {
    while s.decision().reason == Reason::GraveyardOrder {
        let Kind::Select { from, .. } = s.decision().kind.clone() else { unreachable!() };
        s.answer(Answer::Select(from));
    }
}

// ---- Ninjutsu ----

// "[Cost], Reveal this card from your hand, Return an unblocked attacking creature you control to
// its owner's hand: Put this card onto the battlefield from your hand tapped and attacking."
// [CR 702.49a, 702.49b, 702.49c]
#[test]
fn ninjutsu() {
    let s = scene().battlefield(A, "Memnite; Gray Ogre; 2 Island").battlefield(B, "Hill Giant");
    let mut s = s.hand(A, "Ninja of the Deep Hours").start(A, BeginCombat);
    s.attack(&["Memnite", "Gray Ogre"]);
    // Before blocks, nothing is unblocked.
    assert!(!usable(&s, "Ninja of the Deep Hours"));
    s.block(&[("Hill Giant", "Gray Ogre")]);
    s.priority(A).activate("Ninja of the Deep Hours").pay();
    // Only the one that isn't blocked could be returned. The Ninja is still in the hand, and
    // the opponent knows it.
    assert_eq!(hand(&s, A), ["Ninja of the Deep Hours", "Memnite"]);
    let seen = s.game.observe(B).players[0].hand.len();
    assert_eq!(seen, 2, "both came from where everybody saw them");
    s.resolve();
    assert!(s.tapped("Ninja of the Deep Hours"));
    s.to(CombatDamage);
    assert_eq!(s.life(B), 18);
    s.pass().pass().yes_no(A, Reason::May, true);
    assert_eq!(hand(&s, A), ["Memnite", "Forest"]);
}
// It attacks what the returned creature was attacking, even a planeswalker, and wasn't declared
// as an attacker. If that planeswalker is gone, it doesn't attack. [CR 702.49c, 508.4, 508.4a]
#[test]
fn ninjutsu_and_a_planeswalker() {
    for gone in [false, true] {
        let s = scene().battlefield(A, "Memnite; 3 Island").battlefield(B, "Walker");
        let s = s.hand(A, "Moonsnare Specialist; Kill Walker");
        let mut s = s.start(A, BeginCombat);
        s.attack_at(&[("Memnite", "Walker")]).to(DeclareBlockers);
        s.priority(A).activate("Moonsnare Specialist").pay();
        if gone {
            s.cast_at(A, "Kill Walker", "Walker").resolve();
        }
        s.pass().pass().target(&[]).resolve();
        s.to(PostcombatMain);
        assert_eq!(s.life(B), 20);
        if !gone {
            let walker = s.game.object(s.permanent("Walker")).unwrap();
            assert_eq!(walker.counters.values().sum::<u32>(), 3);
        }
    }
}
// If the card has left the hand, nothing happens. [CR 702.49a, 400.7]
#[test]
fn ninjutsu_without_the_card() {
    let s = scene().battlefield(A, "Memnite; 2 Island");
    let mut s = s.hand(A, "Ninja of the Deep Hours; Toss").start(A, BeginCombat);
    s.attack(&["Memnite"]).to(DeclareBlockers);
    s.priority(A).activate("Ninja of the Deep Hours").pay();
    s.cast(A, "Toss").pass().pass().select(&["Ninja of the Deep Hours"]).resolve();
    assert!(s.names(A, Zone::Graveyard).contains(&"Ninja of the Deep Hours".into()));
    s.to(PostcombatMain);
    assert_eq!(s.life(B), 20);
}

// ---- Dredge ----

// "As long as you have at least N cards in your library, if you would draw a card, you may
// instead mill N cards and return this card from your graveyard to your hand." [CR 702.52a]
#[test]
fn dredge() {
    for yes in [true, false] {
        let s = scene().graveyard(A, "Shambling Shell").hand(A, "Think").start(A, PrecombatMain);
        let mut s = s;
        s.cast(A, "Think").pass().pass().yes_no(A, Reason::May, yes);
        in_any_order(&mut s);
        let (card, left) = if yes { ("Shambling Shell", 6) } else { ("Forest", 8) };
        assert_eq!(hand(&s, A), [card]);
        assert_eq!(s.game.zone(Zone::Library, A).len(), left);
    }
}
// Not with fewer cards. [CR 702.52b]
#[test]
fn dredge_with_a_small_library() {
    for (library, can) in [("2 Forest", false), ("3 Forest", true)] {
        let s = Scenario::new().define(CARDS).library(A, library).library(B, "Forest");
        let s = s.graveyard(A, "Darkblast").hand(A, "Think").start(A, PrecombatMain);
        let mut s = s;
        s.cast(A, "Think").pass().pass();
        assert_eq!(s.decision().reason == Reason::May, can, "{library}");
    }
}
// Each card is drawn on its own, so a card milled for the first can replace the second. For one
// draw, only one of several can be used. [CR 702.52a, 121.2, 614.11a, 616.1]
#[test]
fn dredging_twice() {
    let s = Scenario::new().define(CARDS).library(B, "Forest");
    let s = s.library(A, "Island; Dakmor Salvage; 6 Forest").graveyard(A, "Darkblast");
    let mut s = s.hand(A, "Think Twice Over").start(A, PrecombatMain);
    s.cast(A, "Think Twice Over").pass().pass().yes_no(A, Reason::May, true);
    in_any_order(&mut s);
    s.yes_no(A, Reason::May, true);
    in_any_order(&mut s);
    assert_eq!(hand(&s, A), ["Darkblast", "Dakmor Salvage"]);
    assert_eq!(s.game.zone(Zone::Library, A).len(), 3);

    let s = scene().graveyard(A, "Darkblast; Dakmor Salvage").hand(A, "Think");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Think").pass().pass().expects(A, Reason::Replacement);
}
// Only its owner's draws, and only from the graveyard. [CR 702.52a]
#[test]
fn dredge_elsewhere() {
    let s = scene().graveyard(B, "Darkblast").exile(A, "Darkblast").hand(A, "Think; Darkblast");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Think").resolve();
    assert_eq!(hand(&s, A), ["Darkblast", "Forest"]);
}

// ---- Searching for the same mana value ----

// "[Cost], Discard this card: Search your library for a card with the same mana value as the
// discarded card, reveal that card, and put it into your hand. Then shuffle your library.
// Activate only as a sorcery." [CR 702.53a]
#[test]
fn transmute() {
    let s = Scenario::new().define(CARDS).library(B, "Forest");
    let s = s.library(A, "Forest; Runeclaw Bear; Gray Ogre; Goblin Piker");
    let mut s = s.battlefield(A, "2 Island; Swamp").hand(A, "Dimir Infiltrator").start(A, Upkeep);
    assert!(!usable(&s, "Dimir Infiltrator"));
    s.to(PrecombatMain).activate("Dimir Infiltrator").pay();
    assert_eq!(s.names(A, Zone::Graveyard), ["Dimir Infiltrator"]);
    s.pass().pass().expects(A, Reason::Search);
    assert_eq!(s.candidates(), ["Goblin Piker", "Runeclaw Bear"]);
    s.select(&["Runeclaw Bear"]);
    let drawn = hand(&s, A);
    assert!(drawn.contains(&"Runeclaw Bear".into()));
    let known = &s.game.observe(B).players[0].hand;
    assert_eq!(known.len(), 1, "it was revealed");
}
// A land has a mana value of 0. [CR 702.53a, 202.3a]
#[test]
fn transmuting_a_land() {
    let s =
        Scenario::new().define(CARDS).library(B, "Forest").library(A, "Forest; Gray Ogre; Memnite");
    let mut s = s.battlefield(A, "3 Island").hand(A, "Tolaria West").start(A, PrecombatMain);
    s.activate("Tolaria West").pay().pass().pass();
    assert_eq!(s.candidates(), ["Memnite", "Forest"]);
}
// The ability is there wherever the card is, though it can be activated only from a hand.
// [CR 702.53b, 702.77b]
#[test]
fn they_have_it_on_the_battlefield_too() {
    let s = scene().battlefield(A, "Dimir Infiltrator; Mosquito Guard; 2 Island; Swamp; 4 Plains");
    let s = s.start(A, PrecombatMain);
    for (name, word) in
        [("Dimir Infiltrator", Keyword::Transmute), ("Mosquito Guard", Keyword::Reinforce)]
    {
        assert!(s.game.chars(s.permanent(name)).with(word));
        assert!(!usable(&s, name));
        assert!(s.game.chars(s.permanent(name)).activated().count() == 1);
    }
}
// "[Cost], Sacrifice this permanent: Search your library for a creature card with the same mana
// value as this permanent and put it onto the battlefield." [CR 702.71a]
#[test]
fn transfigure() {
    let s = Scenario::new().define(CARDS).library(B, "Forest");
    let s = s.library(A, "Hill Giant; Gray Ogre; Relic; Forest");
    let mut s = s.battlefield(A, "Fleshwrither (sick); 3 Swamp").start(A, PrecombatMain);
    s.activate("Fleshwrither").pay().pass().pass();
    assert_eq!(s.candidates(), ["Hill Giant"]);
    s.select(&["Hill Giant"]);
    assert_eq!(size(&s, "Hill Giant"), (3, 3));
    assert_eq!(s.names(A, Zone::Graveyard), ["Fleshwrither"]);
}

// ---- Forecast ----

// "An activated ability that can be activated only from a player's hand", "only during the
// upkeep step of the card's owner and only once each turn", revealing the card.
// [CR 702.57a, 702.57b]
#[test]
fn forecast() {
    let s = scene().battlefield(A, "6 Island").hand(A, "Skyscribing").start(A, Upkeep);
    let mut s = s;
    assert!(s.game.observe(B).players[0].hand.is_empty());
    s.activate("Skyscribing").pay();
    let known = s.game.observe(B).players[0].hand.len();
    assert_eq!((hand(&s, A).len(), known), (1, 1));
    s.resolve();
    assert_eq!((hand(&s, A).len(), hand(&s, B).len()), (2, 1));
    // Only once each turn.
    assert!(!usable(&s, "Skyscribing"));
    // Now it is only a sorcery.
    s.to(PrecombatMain);
    assert!(s.offers("Skyscribing") && !usable(&s, "Skyscribing"));
    // Not in another player's upkeep, but in the next one of theirs.
    s.to_turn(B, Upkeep).priority(A);
    assert!(!usable(&s, "Skyscribing"));
    s.to_turn(A, Upkeep);
    assert!(usable(&s, "Skyscribing"));
}
// What else it costs. [CR 702.57a]
#[test]
fn forecast_with_creatures() {
    for (creatures, can) in [("Blue Bird; White Bird", true), ("Blue Bird; Memnite", false)] {
        let s = scene().battlefield(A, creatures).hand(A, "Sky Hussar").start(A, Upkeep);
        let mut s = s;
        assert_eq!(usable(&s, "Sky Hussar"), can, "{creatures}");
        if can {
            s.activate("Sky Hussar").resolve();
            assert!(s.tapped("Blue Bird") && s.tapped("White Bird"));
            assert_eq!(hand(&s, A).len(), 2);
        }
    }
}

// ---- Recover ----

// "When a creature is put into your graveyard from the battlefield, you may pay [cost]. If you
// do, return this card from your graveyard to your hand. Otherwise, exile this card."
// [CR 702.59a]
#[test]
fn recover() {
    let on = |lands: &str| {
        let s =
            scene().battlefield(A, lands).battlefield(A, "Memnite").graveyard(A, "Sun's Bounty");
        let mut s = s.hand(A, "Kill").start(A, PrecombatMain);
        s.cast_at(A, "Kill", "Memnite").resolve();
        assert_eq!(s.stack().len(), 1);
        s
    };
    let mut s = on("2 Plains");
    s.pass().pass().yes_no(A, Reason::MayPay, true).pay();
    assert_eq!(hand(&s, A), ["Sun's Bounty"]);
    let mut s = on("2 Plains");
    s.pass().pass().yes_no(A, Reason::MayPay, false);
    assert_eq!(s.names(A, Zone::Exile), ["Sun's Bounty"]);
    // Without the mana there is no choice.
    let mut s = on("Plains");
    s.resolve();
    assert_eq!(s.names(A, Zone::Exile), ["Sun's Bounty"]);
}
// Not for an opponent's graveyard, nor for a card from elsewhere, nor for itself.
// [CR 702.59a, 603.2]
#[test]
fn what_recover_is_about() {
    let s = scene().battlefield(B, "Memnite").graveyard(A, "Sun's Bounty");
    let mut s = s.hand(A, "Kill; Toss; Memnite").start(A, PrecombatMain);
    s.cast_at(A, "Kill", "Memnite").resolve();
    assert!(s.stack().is_empty());
    s.cast(A, "Toss").resolve();
    assert!(s.stack().is_empty());
}
// It functions only in the graveyard, and what is there is looked for as it was before the event.
// So a creature with recover doesn't see itself die. [CR 702.59a, 603.10a]
#[test]
fn recover_on_what_dies() {
    let s = scene().battlefield(A, "Garza's Assassin; Memnite").hand(A, "2 Kill");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Kill", "Garza's Assassin").resolve();
    assert!(s.stack().is_empty());
    s.cast_at(A, "Kill", "Memnite").resolve();
    assert_eq!(s.stack().len(), 1);
}
// "Half your life, rounded up". [CR 702.59a, 107.1a]
#[test]
fn garzas_assassin() {
    let s = scene().battlefield(A, "Memnite").graveyard(A, "Garza's Assassin").life(A, 7);
    let mut s = s.hand(A, "Kill").start(A, PrecombatMain);
    s.cast_at(A, "Kill", "Memnite").resolve().pass().pass().yes_no(A, Reason::MayPay, true);
    assert_eq!((s.life(A), hand(&s, A)), (3, vec!["Garza's Assassin".to_string()]));
}

// ---- Reinforce ----

// "[Cost], Discard this card: Put N +1/+1 counters on target creature", at any time. [CR 702.77a]
#[test]
fn reinforce() {
    let s = scene().battlefield(A, "4 Forest; Memnite").hand(A, "Hunting Triad");
    let mut s = s.start(B, Upkeep);
    s.priority(A).activate("Hunting Triad").target(&["Memnite"]).pay();
    assert_eq!(s.names(A, Zone::Graveyard), ["Hunting Triad"]);
    s.resolve();
    assert_eq!(size(&s, "Memnite"), (4, 4));
}
#[test]
fn reinforce_x() {
    let s = scene().battlefield(A, "5 Plains; Memnite").hand(A, "Swell of Courage");
    let mut s = s.start(A, BeginCombat);
    s.activate("Swell of Courage").x(3).target(&["Memnite"]).pay().resolve();
    assert_eq!(size(&s, "Memnite"), (4, 4));
}

// ---- Unearth ----

// "[Cost]: Return this card from your graveyard to the battlefield. It gains haste. Exile it at
// the beginning of the next end step. If it would leave the battlefield, exile it instead of
// putting it anywhere else. Activate only as a sorcery." [CR 702.84a]
#[test]
fn unearth() {
    let on = || {
        let s = scene().battlefield(A, "Swamp").graveyard(A, "Dregscape Zombie");
        let s = s.hand(A, "Kill; Bounce; Blank").start(A, PrecombatMain);
        let mut s = s;
        s.activate("Dregscape Zombie").pay().resolve();
        s
    };
    let mut s = on();
    s.attack(&["Dregscape Zombie"]).to(PostcombatMain);
    assert_eq!(s.life(B), 18);
    s.to(End);
    assert_eq!(s.stack().len(), 1);
    s.resolve();
    assert_eq!(s.names(A, Zone::Exile), ["Dregscape Zombie"]);
    // Whatever makes it leave.
    for spell in ["Kill", "Bounce"] {
        let mut s = on();
        s.cast_at(A, spell, "Dregscape Zombie").resolve();
        assert_eq!(s.names(A, Zone::Exile), ["Dregscape Zombie"], "{spell}");
    }
    // These aren't abilities of the creature.
    let mut s = on();
    s.cast_at(A, "Blank", "Dregscape Zombie").resolve().cast_at(A, "Kill", "Dregscape Zombie");
    s.resolve();
    assert_eq!(s.names(A, Zone::Exile), ["Dregscape Zombie"]);
}
// Only as a sorcery; and if the card is gone, nothing happens. [CR 702.84a, 602.5d]
#[test]
fn unearthing_nothing() {
    let s = scene().battlefield(A, "2 Mountain").graveyard(A, "Vithian Stinger").hand(B, "Dig Out");
    let mut s = s.start(A, Upkeep);
    assert!(!usable(&s, "Vithian Stinger"));
    s.to(PrecombatMain).activate("Vithian Stinger").pay();
    s.cast_at(B, "Dig Out", "Vithian Stinger").resolve().resolve();
    assert_eq!(s.names(A, Zone::Exile), ["Vithian Stinger"]);
    assert!(!s.names(A, Zone::Battlefield).contains(&"Vithian Stinger".into()));
}

// ---- Scavenge ----

// "[Cost], Exile this card from your graveyard: Put a number of +1/+1 counters equal to the power
// of the card you exiled on target creature. Activate only as a sorcery." [CR 702.97a]
#[test]
fn scavenge() {
    let s = scene().battlefield(A, "6 Forest").battlefield(B, "Memnite");
    let mut s = s.graveyard(A, "Drudge Beetle; Slitherhead").start(A, PrecombatMain);
    s.activate("Drudge Beetle").target(&["Memnite"]).pay();
    assert_eq!(s.names(A, Zone::Exile), ["Drudge Beetle"]);
    s.resolve().activate("Slitherhead").target(&["Memnite"]).resolve();
    assert_eq!(size(&s, "Memnite"), (4, 4));
}
// "Each creature card in your graveyard has scavenge. The scavenge cost is equal to its mana
// cost": {2}{R} for Gray Ogre, and with {X} as 0. A card without a mana cost can't be scavenged.
// [CR 702.1a, 702.1a#1, 702.97a, 107.3g, 118.6]
#[test]
fn varolz() {
    let s = scene().battlefield(A, "Varolz, the Scar-Striped; 2 Forest; 2 Mountain");
    let mut s = s.graveyard(A, "Gray Ogre; Giant X; Free; Shock").start(A, PrecombatMain);
    assert!(usable(&s, "Gray Ogre"));
    assert!(!usable(&s, "Free"));
    assert!(!usable(&s, "Shock"));
    s.activate("Gray Ogre").target(&["Varolz, the Scar-Striped"]).pay();
    assert_eq!(untapped(&s, A, "Forest") + untapped(&s, A, "Mountain"), 1);
    s.resolve();
    assert_eq!(size(&s, "Varolz, the Scar-Striped"), (4, 4));
    assert_eq!(s.names(A, Zone::Exile), ["Gray Ogre"]);

    let s = scene().battlefield(A, "Varolz, the Scar-Striped; Forest").graveyard(A, "Giant X");
    let mut s = s.start(A, PrecombatMain);
    s.activate("Giant X").target(&["Varolz, the Scar-Striped"]).pay().resolve();
    assert_eq!(size(&s, "Varolz, the Scar-Striped"), (5, 5));
    // {2}{R} without red mana.
    let s = scene().battlefield(A, "Varolz, the Scar-Striped; 3 Forest").graveyard(A, "Gray Ogre");
    assert!(!usable(&s.start(A, PrecombatMain), "Gray Ogre"));
}

// ---- Tokens that are copies ----

// "[Cost], Exile this card from your graveyard: Create a token that's a copy of this card, except
// it's white, it has no mana cost, and it's a Zombie in addition to its other types."
// [CR 702.128a]
#[test]
fn embalm() {
    let s = scene().battlefield(A, "Plains").graveyard(A, "Sacred Cat").hand(A, "Twin");
    let mut s = s.start(A, PrecombatMain);
    s.activate("Sacred Cat").pay();
    assert_eq!(s.names(A, Zone::Exile), ["Sacred Cat"]);
    s.resolve();
    // Those are copiable values. [CR 707.9b]
    s.cast_at(A, "Twin", "Sacred Cat").resolve();
    for name in ["Sacred Cat#1", "Sacred Cat#2"] {
        let c = s.game.chars(s.permanent(name));
        assert!(c.mana_cost.is_none(), "{:?}", c.mana_cost);
        assert!(c.has(Keyword::Lifelink), "{:?}", c.abilities);
        assert!(c.with(Keyword::Embalm));
        assert_eq!(c.colors, ColorSet::from_iter([Color::White]));
        let types: Vec<_> = c.subtypes.iter().map(|t| t.name()).collect();
        assert_eq!(types, ["Cat", "Zombie"]);
    }
}
// "Embalmed" is only what an embalm ability creates, not a copy of that. Vizier of Many Faces
// asks. [CR 702.128b]
#[test]
fn embalmed() {
    let s = scene().battlefield(A, "5 Island; Gray Ogre").graveyard(A, "Vizier of Many Faces");
    let mut s = s.hand(A, "Twin").start(A, PrecombatMain);
    s.activate("Vizier of Many Faces").pay().pass().pass().select(&["Gray Ogre"]);
    let c = s.game.chars(s.permanent("Gray Ogre#2"));
    assert!(c.mana_cost.is_none());
    assert_eq!(c.colors, ColorSet::from_iter([Color::White]));
    let types: Vec<_> = c.subtypes.iter().map(|t| t.name()).collect();
    assert_eq!(types, ["Ogre", "Zombie"]);
    let embalmed = |s: &Play, name| {
        s.game.chars(s.permanent(name)).designations.contains(Designation::Embalmed)
    };
    assert!(embalmed(&s, "Gray Ogre#2") && !embalmed(&s, "Gray Ogre"));
    s.cast_at(A, "Twin", "Gray Ogre#2").resolve();
    assert!(!embalmed(&s, "Gray Ogre#3"));

    // From a hand it isn't embalmed.
    let s = scene().battlefield(A, "4 Island; Gray Ogre").hand(A, "Vizier of Many Faces");
    let mut s = s.start(A, PrecombatMain);
    s.cast(A, "Vizier of Many Faces").pass().pass().select(&["Gray Ogre"]);
    let c = s.game.chars(s.permanent("Gray Ogre#2"));
    assert_eq!((c.colors, c.mana_cost.is_some()), (ColorSet::from_iter([Color::Red]), true));
}
// The same, but black and 4/4. A second cost is paid with the first. [CR 702.129a]
#[test]
fn eternalize() {
    let s = scene().battlefield(A, "6 Island").graveyard(A, "Proven Combatant");
    let mut s = s.start(A, PrecombatMain);
    s.activate("Proven Combatant").pay().resolve();
    let c = s.game.chars(s.permanent("Proven Combatant"));
    assert_eq!((c.power, c.toughness), (Some(4), Some(4)));
    assert!(c.mana_cost.is_none());
    assert_eq!(c.colors, ColorSet::from_iter([Color::Black]));
    let types: Vec<_> = c.subtypes.iter().map(|t| t.name()).collect();
    assert_eq!(types, ["Human", "Warrior", "Zombie"]);

    for (cards, can) in [("", false), ("Forest", true)] {
        let s = scene().battlefield(A, "4 Plains").graveyard(A, "Sunscourge Champion");
        let mut s = s.hand(A, cards).start(A, PrecombatMain);
        assert_eq!(usable(&s, "Sunscourge Champion"), can);
        if can {
            s.activate("Sunscourge Champion").pay().resolve().resolve();
            assert_eq!((s.life(A), hand(&s, A).len()), (24, 0));
        }
    }
}

// ---- Harmonize ----

// "You may cast this card from your graveyard by paying [cost] and tapping up to one untapped
// creature you control rather than paying this spell's mana cost", "its total cost is reduced by
// an amount of generic mana equal to the tapped creature's power", and it is exiled when it
// leaves the stack. [CR 702.180a, 702.180b]
#[test]
fn harmonize() {
    // {5}{R}{R} less 3 for Hill Giant. With 1 for Blue Bird it is too much.
    let s = scene().battlefield(A, "4 Mountain; Hill Giant (sick); Blue Bird");
    let mut s = s.graveyard(A, "Channeled Dragonfire").start(A, PrecombatMain);
    s.begin_cast(A, "Channeled Dragonfire").target(&["B"]);
    assert!(!s.tapped("Hill Giant"), "only as the cost is paid");
    s.pay();
    assert!(s.tapped("Hill Giant") && !s.tapped("Blue Bird"));
    assert_eq!(untapped(&s, A, "Mountain"), 0);
    s.resolve();
    assert_eq!(s.life(B), 18);
    assert_eq!(s.names(A, Zone::Exile), ["Channeled Dragonfire"]);
}
#[test]
fn harmonize_with_or_without_a_creature() {
    let on = || {
        let s = scene().battlefield(A, "7 Mountain; Hill Giant; Weakling; Gray Ogre (tapped)");
        let s = s.hand(B, "Negate It").graveyard(A, "Channeled Dragonfire");
        let mut s = s.start(A, PrecombatMain);
        s.begin_cast(A, "Channeled Dragonfire").expects(A, Reason::PayCost);
        s
    };
    let mut s = on();
    assert_eq!(s.candidates(), ["Hill Giant", "Weakling"]);
    s.select(&["Hill Giant"]).target(&["B"]).pay();
    assert_eq!(untapped(&s, A, "Mountain"), 3);
    // Countered, it is exiled as well.
    s.cast_at(B, "Negate It", "Channeled Dragonfire").resolve();
    assert_eq!(s.names(A, Zone::Exile), ["Channeled Dragonfire"]);
    let mut s = on();
    s.select(&[]).target(&["B"]).pay();
    assert_eq!(untapped(&s, A, "Mountain"), 0);
    // Negative power doesn't make it cost more. [CR 107.1b]
    let mut s = on();
    s.select(&["Weakling"]).target(&["B"]).pay();
    assert!(s.tapped("Weakling") && untapped(&s, A, "Mountain") == 0);
    // From a hand it costs {R}, and goes to the graveyard.
    let s = scene().battlefield(A, "Mountain; Hill Giant").hand(A, "Channeled Dragonfire");
    let mut s = s.start(A, PrecombatMain);
    s.cast_at(A, "Channeled Dragonfire", "B").resolve();
    assert_eq!(s.names(A, Zone::Graveyard), ["Channeled Dragonfire"]);
}

// ---- Mayhem ----

// "As long as you discarded this card this turn, you may cast it from your graveyard by paying
// [cost] rather than paying its mana cost." [CR 702.187a, 702.187b]
#[test]
fn mayhem() {
    let s = scene().battlefield(A, "2 Mountain").graveyard(A, "Spider-Islanders");
    let mut s = s.hand(A, "Toss; Spider-Islanders").start(A, PrecombatMain);
    // The one that was there wasn't discarded.
    assert!(!s.offers("Spider-Islanders"));
    s.cast(A, "Toss").resolve();
    assert!(s.offers("Spider-Islanders"));
    let mut later = s.clone();
    s.cast(A, "Spider-Islanders").resolve();
    assert_eq!(size(&s, "Spider-Islanders"), (4, 3));
    assert!(!s.offers("Spider-Islanders"));
    later.to_turn(B, Upkeep).to_turn(A, PrecombatMain);
    assert!(!later.offers("Spider-Islanders"));
}
// It doesn't change when it can be cast. [CR 702.187b, 601.3]
#[test]
fn mayhem_at_another_time() {
    let s = scene().battlefield(A, "Mountain; Swamp").battlefield(B, "Hill Giant");
    let s = s.hand(A, "2 Toss; Spider-Islanders; Sadistic Slash").start(B, Upkeep);
    let mut s = s;
    s.priority(A).cast(A, "Toss").pass().pass().select(&["Spider-Islanders"]);
    s.priority(A).cast(A, "Toss").resolve();
    s.priority(A);
    assert!(!s.offers("Spider-Islanders") && s.offers("Sadistic Slash"));
    s.cast_at(A, "Sadistic Slash", "Hill Giant").resolve();
    assert_eq!(s.names(B, Zone::Graveyard), ["Hill Giant"]);
}
// "You may play this card from your graveyard if you discarded it this turn": also a land, for
// the land play of the turn. [CR 702.187c, 305.2]
#[test]
fn mayhem_on_a_land() {
    let s = scene().hand(A, "Toss; Oscorp Industries").start(A, PrecombatMain);
    let mut s = s;
    s.cast(A, "Toss").resolve();
    s.play_land(A, "Oscorp Industries").resolve();
    assert_eq!((s.life(A), s.tapped("Oscorp Industries")), (18, true));
    // Not if it wasn't discarded.
    let s = scene().graveyard(A, "Oscorp Industries").start(A, PrecombatMain);
    assert!(!s.offers("Oscorp Industries"));
}

// ---- Web-slinging ----

// "You may cast this spell by paying [cost] and returning a tapped creature you control to its
// owner's hand rather than paying its mana cost." [CR 702.188a]
#[test]
fn web_slinging() {
    for (creatures, can) in [("Memnite (tapped)", true), ("Memnite", false)] {
        let s = scene().battlefield(A, creatures).battlefield(A, "Plains");
        let mut s = s.hand(A, "Spider-Man, Web-Slinger").start(A, PrecombatMain);
        assert_eq!(s.offers("Spider-Man, Web-Slinger"), can, "{creatures}");
        if can {
            s.cast(A, "Spider-Man, Web-Slinger");
            assert_eq!(hand(&s, A), ["Memnite"]);
            s.resolve();
            assert_eq!(size(&s, "Spider-Man, Web-Slinger"), (3, 3));
        }
    }
}
// "If they were cast using web-slinging". [CR 702.188a, 607.2]
#[test]
fn spiders_man() {
    for (choice, life) in [(0, 20), (1, 23)] {
        let s = scene().battlefield(A, "6 Forest; Memnite (tapped)");
        let mut s = s.hand(A, "Spiders-Man, Heroic Horde").start(A, PrecombatMain);
        s.begin_cast(A, "Spiders-Man, Heroic Horde").expects(A, Reason::WhichCost);
        let c = s.options()[choice];
        s.choose(c).pay().resolve();
        if choice == 1 {
            s.resolve();
        }
        assert_eq!(s.life(A), life);
    }
}
