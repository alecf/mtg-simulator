//! Which attacks and blocks are legal: restrictions, requirements, costs, and evasion.
//! CR 508.1, 509.1, 702.

use Step::*;
use mtg_cards::scenario::*;

/// All legal attacks with these creatures against an opponent who has those permanents.
fn attacks(mine: &str, theirs: &str) -> Vec<String> {
    Scenario::new().battlefield(A, mine).battlefield(B, theirs).start(A, BeginCombat).legal()
}
/// All legal blocks after an attack with everything.
fn blocks(mine: &str, attackers: &[&str], theirs: &str) -> Vec<String> {
    blocks_with(mine, attackers, theirs).legal()
}
fn blocks_with(mine: &str, attackers: &[&str], theirs: &str) -> Play {
    let mut s = Scenario::new().battlefield(A, mine).battlefield(B, theirs).start(A, BeginCombat);
    s.attack(attackers);
    s
}

// ---- Restrictions on attacking ----

// [CR 508.1c, 508.1c#1, 506.5]
#[test]
fn two_that_cant_attack_alone() {
    let both = "Bonded Construct, Bonded Construct";
    assert_eq!(attacks("2 Bonded Construct", ""), ["", both]);
    assert_eq!(attacks("Bonded Construct", ""), [""]);
    assert_eq!(
        attacks("Bonded Construct; Memnite", ""),
        ["", "Bonded Construct, Memnite", "Memnite"]
    );
}

// Both need company: another creature, or one with greater power. [CR 508.1c, 509.1b]
#[test]
fn needing_a_stronger_companion() {
    assert_eq!(attacks("Okk; Craw Wurm", ""), ["", "Craw Wurm", "Okk, Craw Wurm"]);
    assert_eq!(attacks("2 Okk", ""), [""], "the other's power isn't greater");
    assert_eq!(
        blocks("Memnite", &["Memnite"], "Okk; Craw Wurm"),
        ["", "Craw Wurm > Memnite", "Okk > Memnite, Craw Wurm > Memnite"]
    );
    assert_eq!(
        blocks("Memnite", &["Memnite"], "Ember Beast; Goblin Piker"),
        ["", "Ember Beast > Memnite, Goblin Piker > Memnite", "Goblin Piker > Memnite"]
    );
}

// [CR 508.1c]
#[test]
fn a_limited_number_of_attackers() {
    let mine = "Memnite; Hill Giant; Craw Wurm";
    assert_eq!(attacks(mine, "Crawlspace").len(), 1 + 3 + 3);
    assert_eq!(attacks(mine, "Silent Arbiter").len(), 1 + 3);
    assert_eq!(attacks("Silent Arbiter; Memnite", "").len(), 1 + 2, "whoever controls it");
}

// The condition is about the defending player. [CR 508.1c, 508.5]
#[test]
fn only_against_someone_with_an_island() {
    assert_eq!(attacks("Sea Serpent; Island", "Forest"), [""]);
    assert_eq!(attacks("Sea Serpent; Island", "Forest; Island"), ["", "Sea Serpent"]);
}

// [CR 702.3b, 609.4]
#[test]
fn as_though_without_defender() {
    assert_eq!(attacks("Wall of Wood; Razorgrass Screen", ""), [""]);
    assert_eq!(attacks("Wall of Wood; Rolling Stones", ""), ["", "Wall of Wood"]);
    // It isn't without defender otherwise: a rule that asks still finds it.
    let s = Scenario::new().battlefield(A, "Wall of Wood; Rolling Stones").start(A, BeginCombat);
    assert!(s.game.chars(s.permanent("Wall of Wood")).has(mtg_engine::card::Keyword::Defender));
}

// ---- Requirements for attacking ----

// The example: one attacks if able, the other has no abilities, and only one can attack.
// [CR 508.1d, 508.1d#1]
#[test]
fn the_only_legal_attack() {
    assert_eq!(attacks("Juggernaut; Memnite", "Silent Arbiter"), ["Juggernaut"]);
    assert_eq!(attacks("Juggernaut; Memnite", ""), ["Juggernaut", "Juggernaut, Memnite"]);
    // Both can't, so either will do.
    assert_eq!(attacks("2 Juggernaut", "Silent Arbiter").len(), 2);
}

// "If able": not when it is tapped, just arrived, or restricted. [CR 508.1a, 508.1d]
#[test]
fn unable_to_attack() {
    assert_eq!(attacks("Juggernaut (tapped); Juggernaut (sick)", ""), [""]);
    let s = Scenario::new()
        .battlefield(A, "Bonded Construct")
        .battlefield(B, "Curse of the Nightly Hunt (on A)")
        .start(A, BeginCombat);
    assert_eq!(s.legal(), [""], "alone, a restriction stops it");
    let s = Scenario::new()
        .battlefield(A, "Bonded Construct; Memnite")
        .battlefield(B, "Curse of the Nightly Hunt (on A)")
        .start(A, BeginCombat);
    assert_eq!(s.legal(), ["Bonded Construct, Memnite"]);
}

// A legal attack is refused if another would obey more requirements. [CR 508.1, 508.1d]
#[test]
fn staying_home_is_illegal() {
    let mut s = Scenario::new().battlefield(A, "Juggernaut").start(A, DeclareAttackers);
    s.refuses(Answer::Attack(vec![]));
    s.attack(&["Juggernaut"]);
    assert!(s.tapped("Juggernaut"));
}

// ---- What is attacked ----

// [CR 506.2, 506.3, 508.1b, 306.6]
#[test]
fn attacking_planeswalkers() {
    let theirs = "Chandra Nalaar (6 loyalty); Forest";
    assert_eq!(attacks("Memnite", theirs), ["", "Memnite", "Memnite > Chandra Nalaar"]);
    let mine = "Memnite; Chandra Nalaar (6 loyalty)";
    assert_eq!(attacks(mine, ""), ["", "Memnite"], "not one's own");
}

// Attacking "you" isn't attacking a planeswalker. [CR 508.1c]
#[test]
fn limits_and_planeswalkers() {
    let theirs = "Crawlspace; Chandra Nalaar (6 loyalty)";
    let all = attacks("Memnite; Hill Giant; Craw Wurm", theirs);
    // Of the 27, only the one in which all three attack the player is illegal.
    assert_eq!(all.len(), 26);
}

// One creature has to attack the player or that player's planeswalker. [CR 508.1d]
#[test]
fn attacking_with_at_least_one() {
    let theirs = "Trove of Temptation; Chandra Nalaar (6 loyalty)";
    assert_eq!(attacks("Memnite", theirs), ["Memnite", "Memnite > Chandra Nalaar"]);
    assert_eq!(attacks("Memnite; Hill Giant", "Trove of Temptation").len(), 3);
    assert_eq!(attacks("Trove of Temptation; Memnite", "").len(), 2, "only opponents must");
}

// ---- Costs to attack ----

fn propaganda(lands: &str) -> Play {
    Scenario::new()
        .battlefield(A, "Memnite; Hill Giant")
        .battlefield(A, lands)
        .battlefield(B, "Propaganda")
        .start(A, BeginCombat)
}

// {2} for each of them, together, after they have been tapped.
// [CR 508.1f, 508.1h, 508.1i, 508.1j, 508.1k]
#[test]
fn paying_to_attack() {
    let mut s = propaganda("4 Forest");
    s.attack(&["Memnite", "Hill Giant"]).expects(A, Reason::ManaAbilities);
    assert!(s.tapped("Memnite"), "declared, but not attacking yet");
    assert!(s.game.turn().attackers.is_empty());
    s.pay().expects(A, Reason::Priority);
    assert_eq!(s.game.turn().attackers.len(), 2);
    assert!((1..=4).all(|n| s.tapped(&format!("Forest#{n}"))));
    s.to(EndCombat);
    assert_eq!(s.life(B), 16);
}

// Partial payments aren't allowed, so the whole declaration is taken back.
// [CR 508.1, 508.1j, 734.1]
#[test]
fn unable_to_pay_for_all() {
    let mut s = propaganda("3 Forest");
    s.attack(&["Memnite", "Hill Giant"]).choose(Choice::Pay).expects(A, Reason::Attackers);
    assert!(!s.tapped("Memnite") && !s.tapped("Forest"));
    s.attack(&["Memnite"]).pay().expects(A, Reason::Priority);
    assert_eq!(s.game.turn().attackers.len(), 1);
    // With one land, neither can.
    assert_eq!(propaganda("Forest").legal(), [""]);
}

// Nobody has to pay, not even to obey a requirement. [CR 508.1d]
#[test]
fn a_requirement_with_a_cost() {
    let with = |theirs: &str| attacks("Juggernaut; 2 Forest", theirs);
    assert_eq!(with("Propaganda"), ["", "Juggernaut"]);
    // The planeswalker can be attacked for free, so it has to attack.
    let walker = "Propaganda; Chandra Nalaar (6 loyalty)";
    assert_eq!(with(walker), ["Juggernaut", "Juggernaut > Chandra Nalaar"]);
}

// {W/P} can be paid with 2 life. [CR 508.1h, 118.13b]
#[test]
fn paying_life_to_attack() {
    let mut s = Scenario::new()
        .battlefield(A, "Memnite")
        .battlefield(B, "Norn's Annex")
        .start(A, BeginCombat);
    s.attack(&["Memnite"]).pay().expects(A, Reason::Priority);
    assert_eq!(s.life(A), 18);
}

// ---- Evasion ----

// [CR 702.111b, 702.111a, 509.1b]
#[test]
fn menace() {
    let brute = |theirs| blocks("Boggart Brute", &["Boggart Brute"], theirs);
    assert_eq!(brute("Memnite"), [""]);
    assert_eq!(
        brute("Memnite; Hill Giant"),
        ["", "Memnite > Boggart Brute, Hill Giant > Boggart Brute"]
    );
    assert_eq!(brute("3 Memnite").len(), 1 + 3 + 1, "two or more");
}

// [CR 702.28a, 702.28b, 609.4]
#[test]
fn shadow() {
    let s = blocks_with(
        "Dauthi Slayer; Memnite",
        &["Dauthi Slayer", "Memnite"],
        "Dauthi Slayer; Hill Giant; Heartwood Dryad",
    );
    assert_eq!(s.can_block("B's Dauthi Slayer"), ["Dauthi Slayer"]);
    assert_eq!(s.can_block("Hill Giant"), ["Memnite"]);
    assert_eq!(s.can_block("Heartwood Dryad"), ["Dauthi Slayer", "Memnite"]);
}

// A creature with flying and shadow isn't blocked by one with flying only: different
// evasion abilities are cumulative. [CR 509.1b, 509.1b#1, 702.9c]
#[test]
fn flying_and_shadow() {
    let s = blocks_with(
        "Dauthi Slayer (1 flying)",
        &["Dauthi Slayer"],
        "Wind Drake; Dauthi Slayer; Dauthi Slayer (1 flying)",
    );
    assert!(s.can_block("Wind Drake").is_empty());
    assert!(s.can_block("B's Dauthi Slayer").is_empty());
    assert_eq!(s.can_block("B's Dauthi Slayer#2"), ["Dauthi Slayer"]);
}

// As though the attacker didn't have shadow: the blocker still can't fly. (A real card
// that says this does more.) [CR 609.4]
#[test]
fn as_though_the_attacker_had_no_shadow() {
    let mut s = Scenario::new()
        .define(
            r#"[(name: "Lamp", types: [Creature], power: 0, toughness: 4, abilities: [
                BlockAsThough(
                    what: [This], whom: [Has(Shadow)], attackers: true, keyword: Shadow, has: false,
                ),
            ])]"#,
        )
        .battlefield(A, "Dauthi Slayer; Dauthi Slayer (1 flying); Memnite")
        .battlefield(B, "Lamp")
        .start(A, BeginCombat);
    s.attack(&["Dauthi Slayer", "Dauthi Slayer#2", "Memnite"]);
    assert_eq!(s.can_block("Lamp"), ["Dauthi Slayer", "Memnite"]);
}

// [CR 702.36a, 702.36b, 702.13a, 702.13b]
#[test]
fn fear_and_intimidate() {
    let s = blocks_with(
        "Severed Legion; Bladetusk Boar",
        &["Severed Legion", "Bladetusk Boar"],
        "Memnite; Walking Corpse; Hill Giant; Runeclaw Bear",
    );
    assert_eq!(s.can_block("Memnite"), ["Severed Legion", "Bladetusk Boar"], "an artifact");
    assert_eq!(s.can_block("Walking Corpse"), ["Severed Legion"], "black");
    assert_eq!(s.can_block("Hill Giant"), ["Bladetusk Boar"], "red as well");
    assert!(s.can_block("Runeclaw Bear").is_empty());
}

// [CR 702.31a, 702.31b, 702.118a, 702.118b]
#[test]
fn horsemanship_and_skulk() {
    let mine = "Shu Cavalry; Furtive Homunculus; Memnite";
    let all = ["Shu Cavalry", "Furtive Homunculus", "Memnite"];
    let s = blocks_with(mine, &all, "Shu Cavalry; Hill Giant; Runeclaw Bear");
    assert_eq!(s.can_block("B's Shu Cavalry"), all);
    assert_eq!(s.can_block("Hill Giant"), ["Memnite"], "its power is greater");
    assert_eq!(s.can_block("Runeclaw Bear"), ["Furtive Homunculus", "Memnite"], "it is equal");
}

// [CR 702.14a, 702.14b, 702.14c, 509.1b]
#[test]
fn landwalk() {
    let with = |theirs: &str| {
        let theirs = format!("Memnite; {theirs}");
        blocks_with("Zodiac Monkey; Forest", &["Zodiac Monkey"], &theirs).can_block("Memnite")
    };
    assert_eq!(with("Island"), ["Zodiac Monkey"]);
    assert!(with("Forest").is_empty());
}

// What the defending player controls. [CR 509.1b, 508.5]
#[test]
fn unblockable_on_a_condition() {
    let with =
        |theirs| blocks_with("Bouncing Beebles; Memnite", &["Bouncing Beebles"], theirs).legal();
    assert_eq!(with("Hill Giant").len(), 2);
    assert_eq!(with("Hill Giant; Millstone"), [""]);
}

// [CR 509.1b]
#[test]
fn other_blocking_restrictions() {
    let s = blocks_with("Dread Warlock", &["Dread Warlock"], "Memnite; Walking Corpse");
    assert_eq!((s.can_block("Memnite").len(), s.can_block("Walking Corpse").len()), (0, 1));
    let tiger = blocks("Stalking Tiger", &["Stalking Tiger"], "2 Memnite");
    assert_eq!(tiger, ["", "Memnite > Stalking Tiger", "Memnite > Stalking Tiger"]);
    let one = blocks("Memnite", &["Memnite"], "Silent Arbiter; Hill Giant");
    assert!(one.iter().all(|b| !b.contains(',')) && one.len() == 3, "{one:?}");
    let s = blocks_with("Memnite", &["Memnite"], "Gravecrawler; Wall of Wood");
    assert_eq!((s.can_block("Gravecrawler").len(), s.can_block("Wall of Wood").len()), (0, 1));
    let s = blocks_with("Juggernaut", &["Juggernaut"], "Memnite; Wall of Wood");
    assert_eq!((s.can_block("Memnite").len(), s.can_block("Wall of Wood").len()), (1, 0));
}

// Zero is even. [CR 509.1b, 202.3a, 601.3a, 601.3a#1]
#[test]
fn void_winnower() {
    let s = blocks_with("Void Winnower", &["Void Winnower"], "Memnite; Zodiac Monkey; Wind Drake");
    assert!(s.can_block("Memnite").is_empty() && s.can_block("Zodiac Monkey").is_empty());
    assert_eq!(s.can_block("Wind Drake"), ["Void Winnower"]);
    let mut s = Scenario::new()
        .hand(A, "Rolling Thunder; Memnite; Shock")
        .battlefield(A, "5 Mountain")
        .battlefield(B, "Void Winnower")
        .start(A, PrecombatMain);
    // With X = 0 it would be even. [CR 601.3a#1]
    assert!(s.offers("Rolling Thunder") && s.offers("Shock") && !s.offers("Memnite"));
    s.begin_cast(A, "Rolling Thunder").x(1).target(&["B"]).expects(A, Reason::DivideAmongTargets);
}

/// A 1/1 with these abilities attacks; what of `theirs` can block it, alone or not?
fn against(abilities: &str, theirs: &str) -> Vec<String> {
    let card = format!(
        r#"[(name: "Twice", types: [Creature], mana_cost: "{{B}}", power: 1, toughness: 1,
            abilities: [{abilities}])]"#
    );
    let mut s = Scenario::new()
        .define(&card)
        .battlefield(A, "Twice")
        .battlefield(B, theirs)
        .start(A, BeginCombat);
    s.attack(&["Twice"]);
    s.legal()
}

// Two instances do what one does.
// [CR 702.9c, 702.13c, 702.14e, 702.28c, 702.31c, 702.36c, 702.111c, 702.118c]
#[test]
fn evasion_twice_is_redundant() {
    let theirs =
        "Giant Spider; Dauthi Slayer; Shu Cavalry; Memnite; Walking Corpse; Forest; Island";
    let without = against("", theirs);
    for a in [
        "Keyword(Flying)",
        "Keyword(Intimidate)",
        "Keyword(Shadow)",
        "Keyword(Horsemanship)",
        "Keyword(Fear)",
        "Keyword(Menace)",
        "Keyword(Skulk)",
        "Landwalk([Subtype(\"Forest\")])",
        "Landwalk([Subtype(\"Island\")])",
    ] {
        let once = against(a, theirs);
        assert_eq!(once, against(&format!("{a}, {a}"), theirs), "{a}");
        assert!(once.len() < without.len(), "{a} does something: {once:?}");
    }
}

// The example, with another land type: the defender's own landwalk is no help.
// [CR 702.14d, 702.14d#1]
#[test]
fn landwalk_isnt_cancelled() {
    let s = blocks_with("Zodiac Monkey", &["Zodiac Monkey"], "Zodiac Monkey; Forest");
    assert_eq!(s.legal(), [""]);
}

// ---- Requirements for blocking ----

// The example: one blocks if able, the attacker has menace, so both have to block.
// [CR 509.1c, 509.1c#1]
#[test]
fn both_have_to_block() {
    let brute = |theirs| blocks("Boggart Brute", &["Boggart Brute"], theirs);
    assert_eq!(
        brute("Razorgrass Screen; Memnite"),
        ["Razorgrass Screen > Boggart Brute, Memnite > Boggart Brute"]
    );
    assert_eq!(brute("Razorgrass Screen"), [""]);
}

// [CR 509.1c]
#[test]
fn all_able_to_block_do() {
    let mine = "Prized Unicorn; Memnite";
    let all = ["Prized Unicorn", "Memnite"];
    let theirs = "Hill Giant; Craw Wurm; Goblin Piker (tapped)";
    let expected = ["Hill Giant > Prized Unicorn, Craw Wurm > Prized Unicorn"];
    assert_eq!(blocks(mine, &all, theirs), expected);
    // Those that can't aren't affected, and nothing stops them from blocking another.
    let mine = "Wind Drake; Lure (on Wind Drake); Memnite";
    let s = blocks_with(mine, &["Wind Drake", "Memnite"], "Giant Spider; Hill Giant");
    assert_eq!(
        s.legal(),
        ["Giant Spider > Wind Drake", "Giant Spider > Wind Drake, Hill Giant > Memnite"]
    );
}

// Two that ask for the same creature: whichever it blocks, one is obeyed. [CR 509.1c]
#[test]
fn competing_requirements() {
    let two = blocks(
        "Prized Unicorn; Gaea's Protector",
        &["Prized Unicorn", "Gaea's Protector"],
        "Hill Giant",
    );
    assert_eq!(two, ["Hill Giant > Gaea's Protector", "Hill Giant > Prized Unicorn"]);
    // With two creatures, three requirements can be obeyed only one way each.
    let three = blocks(
        "Prized Unicorn; Gaea's Protector",
        &["Prized Unicorn", "Gaea's Protector"],
        "Hill Giant; Craw Wurm",
    );
    assert_eq!(three.len(), 3, "both the Unicorn, or one each: {three:?}");
}

// One blocker is enough. [CR 509.1c]
#[test]
fn must_be_blocked() {
    let v = blocks("Gaea's Protector", &["Gaea's Protector"], "Hill Giant; Memnite");
    assert_eq!(v.len(), 3, "either or both, but not nobody: {v:?}");
}

// ---- Costs to block, and blocking several ----

// While the Archangel attacks, each blocker costs {1}, and nobody has to pay.
// [CR 509.1c, 509.1d, 509.1e, 509.1f, 509.1g]
#[test]
fn paying_to_block() {
    let start = |lands| {
        let theirs = format!("Hill Giant; Razorgrass Screen; {lands}");
        blocks_with("Archangel of Tithes; Memnite", &["Archangel of Tithes", "Memnite"], &theirs)
    };
    let mut s = start("2 Forest");
    assert!(s.legal().contains(&String::new()), "the Screen need not block");
    let both = [("Hill Giant", "Memnite"), ("Razorgrass Screen", "Memnite")];
    s.block(&both).expects(B, Reason::ManaAbilities);
    s.pay().expects(A, Reason::Priority);
    assert!(s.tapped("Forest") && s.tapped("Forest#2"));
    assert_eq!(s.game.turn().attackers[1].blockers.len(), 2);
    let mut s = start("Forest");
    s.block(&both).choose(Choice::Pay).expects(B, Reason::Blockers);
    assert!(!s.tapped("Forest"));
}

// It costs mana only while it is untapped; it isn't while it attacks. [CR 508.1h]
#[test]
fn a_cost_on_a_condition() {
    assert_eq!(attacks("Memnite", "Archangel of Tithes"), [""]);
    assert_eq!(attacks("Memnite", "Archangel of Tithes (tapped)"), ["", "Memnite"]);
}

// [CR 509.1a, 510.1d]
#[test]
fn blocking_several() {
    let mine = "Memnite; Hill Giant; Runeclaw Bear";
    let all = ["Memnite", "Hill Giant", "Runeclaw Bear"];
    assert_eq!(blocks(mine, &all, "Palace Guard").len(), 8);
    assert_eq!(blocks(mine, &all, "Craw Wurm; High Ground").len(), 1 + 3 + 3);
    assert_eq!(blocks(mine, &all, "Craw Wurm; 2 High Ground").len(), 8);
    let mut s = blocks_with(mine, &all, "Craw Wurm; High Ground");
    s.block(&[("Craw Wurm", "Memnite"), ("Craw Wurm", "Hill Giant")]);
    s.to(CombatDamage).expects(B, Reason::CombatDamage);
    s.divide(&[("Memnite", 1), ("Hill Giant", 5)]);
    let mut dead = s.names(A, Zone::Graveyard);
    dead.sort();
    assert_eq!(dead, ["Hill Giant", "Memnite"]);
    // 1 and 3 damage are lethal for it as well.
    assert_eq!((s.names(B, Zone::Graveyard), s.life(B)), (vec!["Craw Wurm".into()], 18));
}

// Tapping or untapping them later, or a restriction that arrives later, changes nothing.
// [CR 506.4a, 506.4b, 509.1b, 509.1h]
#[test]
fn too_late_to_stop_them() {
    let mut s = Scenario::new()
        .battlefield(A, "Hill Giant")
        .battlefield(B, "Craw Wurm; Icy Manipulator; Forest")
        .start(A, BeginCombat);
    s.attack(&["Hill Giant"]).block(&[("Craw Wurm", "Hill Giant")]);
    s.pass().activate("Icy Manipulator").target(&["Craw Wurm"]).pay().resolve();
    assert!(s.tapped("Craw Wurm"));
    s.to(CombatDamage);
    assert_eq!(s.names(A, Zone::Graveyard), ["Hill Giant"], "it still deals damage");
}
