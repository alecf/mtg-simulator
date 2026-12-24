//! What effects forbid, and when they allow casting. CR 101.2, 601.3, 601.6, 602.5,
//! 614.17.

use Step::*;
use mtg_cards::scenario::*;

fn main_phase(hand: &str, field: &str) -> Play {
    Scenario::new().hand(A, hand).battlefield(A, field).start(A, PrecombatMain)
}

// ---- Casting ----

// Spells cast before the effect began count, also ones that were countered.
// [CR 101.2, 601.3, 601.2i]
#[test]
fn one_spell_each_turn() {
    let mut s = main_phase("Rule of Law; Memnite; Forest", "3 Plains");
    assert!(s.offers("Memnite"));
    s.cast_and_resolve(A, "Rule of Law");
    assert!(!s.offers("Memnite"));
    s.play_land(A, "Forest"); // That isn't casting a spell.
    let mut s = Scenario::new()
        .hand(A, "2 Memnite")
        .hand(B, "Counterspell; Shock")
        .battlefield(A, "Rule of Law")
        .battlefield(B, "2 Island; Mountain")
        .library(B, "Forest")
        .start(A, PrecombatMain);
    s.cast(A, "Memnite").pass();
    s.cast_at(B, "Counterspell", "Memnite");
    s.priority(B);
    assert!(!s.offers("Shock"), "each player has a limit of their own");
    s.resolve().priority(A);
    assert!(!s.offers("Memnite"));
    s.to_turn(B, PrecombatMain);
    assert!(s.offers("Shock"));
}

// Casting without paying is casting all the same. [CR 601.3, 608.2g]
#[test]
fn a_free_spell_forbidden() {
    let mut s = main_phase("Shock; Memnite", "Rule of Law; Omnispell Adept; 3 Island");
    s.cast(A, "Memnite").resolve();
    s.activate("Omnispell Adept").pay().pass().pass();
    s.expects(A, Reason::Priority);
    assert_eq!(s.names(A, Zone::Hand), ["Shock"]);
}

// The value of X decides whether the spell is forbidden, so a player may begin to
// cast it. If it turns out forbidden, everything is undone.
// [CR 601.2e, 601.3a, 601.6, 734.1]
#[test]
fn forbidden_for_some_x() {
    let start = || {
        Scenario::new()
            .hand(A, "Blaze; Divination; Shock; Craw Wurm")
            .battlefield(A, "2 Mountain; 4 Llanowar Elves; Gilded Lotus")
            .battlefield(B, "Lavinia, Azorius Renegade")
            .start(A, PrecombatMain)
    };
    let mut s = start();
    assert!(s.offers("Blaze"));
    assert!(s.offers("Shock"), "a mana value of 1, with two lands");
    assert!(!s.offers("Divination"), "nothing can change its mana value of 3");
    assert!(s.offers("Craw Wurm"), "a creature");
    s.begin_cast(A, "Blaze").x(1).target(&["B"]).expects(A, Reason::ManaAbilities);
    let mut s = start();
    s.begin_cast(A, "Blaze").x(2).target(&["B"]).expects(A, Reason::Priority);
    assert_eq!(s.names(A, Zone::Hand).len(), 4);
}

// A spell that no mana was spent on. [CR 603.4, 601.2h, 118.5]
#[test]
fn no_mana_was_spent() {
    let mut s = Scenario::new()
        .hand(A, "Memnite; Llanowar Elves")
        .battlefield(A, "Forest")
        .battlefield(B, "Lavinia, Azorius Renegade")
        .start(A, PrecombatMain);
    s.cast(A, "Memnite");
    assert_eq!(s.stack(), ["Memnite", "Lavinia, Azorius Renegade ability"]);
    s.resolve();
    assert_eq!(s.names(A, Zone::Graveyard), ["Memnite"]);
    s.cast(A, "Llanowar Elves");
    assert_eq!(s.stack(), ["Llanowar Elves"]);
}

// "Cast this spell only during your end step." [CR 601.3, 113.6e, 118.8, 119.4]
#[test]
fn only_at_some_time() {
    let mut s = Scenario::new()
        .hand(A, "Necrologia")
        .battlefield(A, "5 Swamp")
        .library(A, "4 Forest")
        .library(B, "Forest")
        .start(A, PrecombatMain);
    assert!(!s.offers("Necrologia"));
    s.to(End);
    assert!(s.offers("Necrologia"));
    let mut other = s.clone();
    other.to_turn(B, End).priority(A);
    assert!(!other.offers("Necrologia"), "not in the opponent's end step");
    s.begin_cast(A, "Necrologia").x(3).pay();
    assert_eq!(s.life(A), 17);
    s.resolve();
    assert_eq!(s.names(A, Zone::Hand).len(), 3);
}

// ---- As though it had flash ----

// Sliver spells, for any player, while the Quick Sliver is on the battlefield.
// [CR 601.3b, 601.3d, 702.8a]
#[test]
fn as_though_they_had_flash() {
    let at_upkeep = |field: &str| {
        let mut s = Scenario::new()
            .hand(B, "Quick Sliver; Metallic Sliver; Llanowar Elves")
            .battlefield(A, field)
            .battlefield(B, "2 Forest")
            .start(A, Upkeep);
        s.priority(B);
        s
    };
    let s = at_upkeep("");
    assert!(s.offers("Quick Sliver"), "it has flash itself");
    assert!(!s.offers("Metallic Sliver"));
    let s = at_upkeep("Quick Sliver");
    assert!(s.offers("Metallic Sliver"));
    assert!(!s.offers("Llanowar Elves"));
}

// The permission depends on X, which is chosen later. [CR 601.3b, 601.2e, 601.6]
#[test]
fn flash_if_x_is_small() {
    let start = |step| {
        Scenario::new()
            .hand(A, "Silver Scrutiny")
            .battlefield(A, "6 Island")
            .library(A, "9 Forest")
            .start(A, step)
    };
    let mut s = start(Upkeep);
    s.begin_cast(A, "Silver Scrutiny").x(3).pay().resolve();
    assert_eq!(s.names(A, Zone::Hand).len(), 3);
    let mut s = start(Upkeep);
    s.begin_cast(A, "Silver Scrutiny").x(4).expects(A, Reason::Priority);
    assert_eq!(s.names(A, Zone::Hand), ["Silver Scrutiny"]);
    let mut s = start(PrecombatMain);
    s.begin_cast(A, "Silver Scrutiny").x(4).pay().resolve();
    assert_eq!(s.names(A, Zone::Hand).len(), 4, "any X at the usual time");
}

// [CR 601.3c]
#[test]
fn flash_for_two_more() {
    let start = |lands: &str, step| {
        Scenario::new().hand(A, "Ghitu Fire").battlefield(A, lands).start(A, step)
    };
    let mut s = start("5 Mountain", Upkeep);
    s.begin_cast(A, "Ghitu Fire");
    assert_eq!(s.decision().kind, Kind::Number { min: 0, max: 2 });
    s.x(2).target(&["B"]).pay();
    assert_eq!(s.tapped("Mountain") as i32 + s.life(B), 21);
    s.resolve();
    assert_eq!(s.life(B), 18);
    assert!(!start("2 Mountain", Upkeep).offers("Ghitu Fire"));
    let mut s = start("5 Mountain", PrecombatMain);
    s.begin_cast(A, "Ghitu Fire");
    assert_eq!(s.decision().kind, Kind::Number { min: 0, max: 4 }, "not needed now");
}

// ---- Activating ----

// [CR 602.5, 101.2, 605.3a]
#[test]
fn abilities_that_cant_be_activated() {
    let s = main_phase("", "Null Rod; Sol Ring; Prodigal Sorcerer");
    assert!(!s.can_activate("Sol Ring"), "not even a mana ability");
    assert!(s.can_activate("Prodigal Sorcerer"));
    let s = main_phase("", "Damping Matrix; Sol Ring; Prodigal Sorcerer; Llanowar Elves");
    assert!(s.can_activate("Sol Ring"));
    assert!(s.can_activate("Llanowar Elves"));
    assert!(!s.can_activate("Prodigal Sorcerer"));
    let s = main_phase("Divination", "Null Rod; Island; Sol Ring");
    assert!(!s.offers("Divination"), "so there isn't enough mana");
}

// ---- Being countered ----

// It can be targeted, but it isn't countered.
// [CR 101.2, 113.6g, 608.2c, 604.5]
#[test]
fn a_spell_that_cant_be_countered() {
    let mut s = Scenario::new()
        .hand(A, "Shock")
        .battlefield(A, "Mountain")
        .hand(B, "Last Word")
        .battlefield(B, "4 Island")
        .hand(A, "Counterspell; Shock")
        .battlefield(A, "2 Island")
        .start(A, PrecombatMain);
    s.cast_at(A, "Shock", "B").pass();
    s.cast_at(B, "Last Word", "Shock").priority(A);
    s.cast_at(A, "Counterspell", "Last Word").resolve();
    assert_eq!(s.stack(), ["Shock", "Last Word"]);
    s.resolve();
    assert!(s.stack().is_empty());
    assert_eq!(s.life(B), 20);
}

// ---- Life ----

// Damage is still dealt; it only doesn't change the life total. Costs that include
// life can't be paid, except 0. [CR 119.8, 119.4b, 120.3a, 614.17b, 101.2, 101.3]
#[test]
fn a_life_total_that_cant_change() {
    let mut s = Scenario::new()
        .hand(A, "Shock; 2 Gut Shot; Infernal Contract")
        .battlefield(A, "Platinum Emperion; Mountain")
        .start(A, PrecombatMain);
    s.cast_at(A, "Shock", "A").resolve();
    assert_eq!(s.life(A), 20);
    assert!(!s.offers("Gut Shot"), "2 life can't be paid");
    let mut s = Scenario::new()
        .hand(A, "Blessed Wind")
        .battlefield(A, "9 Plains")
        .battlefield(B, "Platinum Emperion")
        .life(B, 5)
        .start(A, PrecombatMain);
    s.cast_at(A, "Blessed Wind", "B").resolve();
    assert_eq!(s.life(B), 5);
}

// [CR 119.5]
#[test]
fn setting_a_life_total() {
    for (before, field) in [(5, ""), (33, ""), (20, "")] {
        let mut s = Scenario::new()
            .hand(A, "Blessed Wind")
            .battlefield(A, &format!("9 Plains; Ajani's Pridemate; {field}"))
            .life(A, before)
            .start(A, PrecombatMain);
        s.cast_at(A, "Blessed Wind", "A").resolve();
        assert_eq!(s.life(A), 20);
        // Going up is gaining life.
        assert_eq!(s.stack().len(), usize::from(before < 20));
    }
}

// [CR 119.7, 119.8, 701.12a, 701.12c]
#[test]
fn exchanging_life_totals() {
    let start = |mine, theirs, field: &str| {
        let mut s = Scenario::new()
            .battlefield(A, "Soul Conduit; 6 Forest")
            .battlefield(B, field)
            .life(A, mine)
            .life(B, theirs)
            .start(A, PrecombatMain);
        s.activate("Soul Conduit").target(&["A", "B"]).pay().resolve();
        (s.life(A), s.life(B))
    };
    assert_eq!(start(5, 13, ""), (13, 5));
    assert_eq!(start(5, 13, "Platinum Emperion"), (5, 13), "neither changes");
    assert_eq!(start(13, 5, "Platinum Emperion"), (13, 5));
}

// ---- Drawing ----

// [CR 121.2b, 101.2, 614.17a]
#[test]
fn one_card_each_turn() {
    let start = |step| {
        Scenario::new()
            .hand(A, "Divination")
            .battlefield(A, "Spirit of the Labyrinth; 3 Island")
            .library(A, "9 Forest")
            .start(A, step)
    };
    let mut s = start(PrecombatMain);
    s.cast_and_resolve(A, "Divination");
    assert_eq!(s.names(A, Zone::Hand), ["Forest"], "the first of the two");
    let mut s = start(Upkeep);
    s.to(PrecombatMain).cast_and_resolve(A, "Divination");
    assert_eq!(s.names(A, Zone::Hand), ["Forest"], "from the draw step");
}

// If they can't draw, they can't choose to. An empty library is no obstacle.
// [CR 121.3, 121.2b]
#[test]
fn choosing_to_draw() {
    let start = |library, step| {
        let mut s = Scenario::new()
            .hand(A, "Shock")
            .battlefield(A, "Windrider Wizard; Mountain; Spirit of the Labyrinth")
            .library(A, library)
            .start(A, step);
        if step == Upkeep {
            s.to(PrecombatMain);
        }
        s.cast_at(A, "Shock", "B").pass().pass();
        s
    };
    let mut s = start("2 Forest", Upkeep);
    s.expects(A, Reason::Priority);
    assert_eq!(s.names(A, Zone::Hand), ["Forest"], "not asked, and no discard");
    let mut s = start("Forest", PrecombatMain);
    s.yes_no(A, Reason::May, true);
    assert_eq!(s.names(A, Zone::Graveyard), ["Forest"]);
    let mut s = start("", PrecombatMain);
    s.yes_no(A, Reason::May, true);
    assert_eq!(s.result(), Some(&GameResult::Win(B)));
}

// ---- Winning and losing ----

// [CR 104.3e, 104.4a, 700.2b]
#[test]
fn an_effect_says_someone_loses() {
    let start = |a, b| {
        let mut s = Scenario::new()
            .battlefield(A, "Triskaidekaphobia")
            .life(A, a)
            .life(B, b)
            .start(A, Upkeep);
        s.mode(0).pass().pass();
        s
    };
    assert_eq!(start(20, 13).result(), Some(&GameResult::Win(A)));
    assert_eq!(start(13, 13).result(), Some(&GameResult::Draw));
    assert_eq!(start(12, 14).life(A), 13);
}

// Nothing makes that player lose but conceding. What would have doesn't come back
// later, except that they still have 0 life.
// [CR 101.1, 101.2, 104.3a, 704.5a, 704.5b]
#[test]
fn a_player_who_cant_lose() {
    let start = || {
        let mut s = Scenario::new()
            .battlefield(A, "Platinum Angel")
            .battlefield(B, "Mountain; 6 Swamp; Near-Death Experience")
            .hand(B, "Shock; Murder")
            .life(A, 2)
            .life(B, 1)
            .library(B, "9 Forest")
            .start(A, PrecombatMain);
        s.priority(B).cast_at(B, "Shock", "A").resolve();
        assert_eq!(s.life(A), 0);
        s
    };
    let mut s = start();
    s.to_turn(B, PrecombatMain);
    assert!(s.result().is_none(), "the opponent can't win either");
    s.cast_at(B, "Murder", "Platinum Angel").pass().pass();
    assert_eq!(s.result(), Some(&GameResult::Win(B)));
    let mut s = start();
    s.game.concede(A);
    assert_eq!(s.result(), Some(&GameResult::Win(B)));
    // Without life in the way: drawing from an empty library is forgotten.
    let mut s = Scenario::new()
        .battlefield(A, "Platinum Angel")
        .battlefield(B, "3 Swamp")
        .hand(B, "Murder")
        .start(A, Upkeep);
    s.to(PrecombatMain).priority(B).cast_at(B, "Murder", "Platinum Angel").resolve();
    assert!(s.result().is_none());
}

// [CR 104.2b, 603.4]
#[test]
fn an_effect_says_someone_wins() {
    let start = |life| {
        let mut s =
            Scenario::new().battlefield(A, "Near-Death Experience").life(A, life).start(A, Upkeep);
        if !s.stack().is_empty() {
            s.pass().pass();
        }
        s.result().cloned()
    };
    assert_eq!(start(1), Some(GameResult::Win(A)));
    assert_eq!(start(2), None);
}

// What lets it be cast now may be gone before it is paid for. [CR 601.6, 601.6a]
#[test]
fn flash_that_is_gone_while_casting() {
    let mut s = Scenario::new()
        .hand(B, "Metallic Sliver")
        .battlefield(B, "Quick Sliver; Food Chain")
        .start(A, Upkeep);
    s.begin_cast(B, "Metallic Sliver").activate("Food Chain").choose(Choice::Mana(ManaType::Red));
    assert_eq!(s.names(B, Zone::Exile), ["Quick Sliver"]);
    s.spend().resolve();
    assert!(s.names(B, Zone::Battlefield).contains(&"Metallic Sliver".to_string()));
}

// The condition is about who casts it, not about who owns it. It was met when they began, so it
// doesn't matter that the card has left their hand since. [CR 601.3d, 601.6a, 109.5]
#[test]
fn flash_under_a_condition() {
    let scene = |hand: &str, field: &str| {
        Scenario::new()
            .define(
                r#"[(name: "Rush", mana_cost: "{0}", types: [Sorcery], abilities: [
                    AsThoughFlash(of: This, only_if: Compare(HandSize(You), Ge, N(2))),
                    Spell(effects: [GainLife(who: You, amount: N(1))])]),
                (name: "Rush On", mana_cost: "{0}", types: [Sorcery], abilities: [
                    AsThoughFlash(of: This, only_if: Exists([Type(Artifact), ControlledBy(You)])),
                    Spell(effects: [GainLife(who: You, amount: N(1))])]),
                (name: "Thief", types: [Enchantment], abilities: [
                    MayPlay(what: All([In(Exile)]))])]"#,
            )
            .hand(A, hand)
            .exile(B, "Rush On")
            .battlefield(A, field)
            .start(A, Upkeep)
    };
    assert!(!scene("Rush", "Island").offers("Rush"));
    let mut s = scene("Rush; Shock", "Island");
    s.cast(A, "Rush").resolve();
    assert_eq!(s.life(A), 21);
    assert!(!scene("", "Thief").offers("Rush On"));
    assert!(scene("", "Thief; Millstone").offers("Rush On"));
}
