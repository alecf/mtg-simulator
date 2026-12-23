//! Random games with every promise checked, and statistics against exact values.

use mtg_cards::CardDb;
use mtg_engine::{state::*, types::PlayerId};
use mtg_sim::{AgentKind, Matchup, check::check_many};

const BEARS: &[(usize, &str)] =
    &[(17, "Forest"), (12, "Runeclaw Bear"), (11, "Centaur Courser"), (4, "Dryad Arbor")];
const ALL: &[(usize, &str)] = &[
    (5, "Plains"),
    (4, "Mountain"),
    (4, "Forest"),
    (2, "Island"),
    (2, "Swamp"),
    (4, "Memnite"),
    (3, "Phyrexian Walker"),
    (4, "Savannah Lions"),
    (4, "Watchwolf"),
    (4, "Goblin Piker"),
    (2, "Hill Giant"),
    (1, "Fusion Elemental"),
    (3, "Walking Corpse"),
];

// Every fixture card with an ability is in one of these decks. Those that need
// several colors rely on City of Brass, Manalith, and the like.
const BLUE_RED: &[(usize, &str)] = &[
    (7, "Island"),
    (7, "Mountain"),
    (3, "City of Brass"),
    (1, "Lightning Bolt"),
    (1, "Shock"),
    (1, "Lava Spike"),
    (1, "Divination"),
    (1, "Unsummon"),
    (2, "Counterspell"),
    (1, "Stifle"),
    (1, "Mana Leak"),
    (1, "Bone to Ash"),
    (1, "Fissure Vent"),
    (1, "Vision Skeins"),
    (1, "Arc Trail"),
    (1, "Arc Lightning"),
    (1, "Electrolyze"),
    (1, "Brainstorm"),
    (1, "Blaze"),
    (1, "Rolling Thunder"),
    (1, "Clash of Wills"),
    (1, "Izzet Charm"),
    (1, "Cryptic Command"),
    (1, "Mystic Confluence"),
    (2, "Twincast"),
    (1, "Redirect"),
    (1, "Deflection"),
    (1, "Fling"),
    (1, "Cathartic Reunion"),
    (1, "Fireblast"),
    (1, "Force of Will"),
    (1, "Gut Shot"),
    (1, "Flame Javelin"),
    (2, "Prodigal Pyromancer"),
    (1, "Mogg Fanatic"),
    (1, "Grim Lavamancer"),
    (1, "Cinder Elemental"),
    (1, "Strionic Resonator"),
    (1, "Flametongue Kavu"),
    (1, "Guttersnipe"),
    (2, "Phantasmal Bear"),
    (1, "Dahar Master"),
    (1, "Springleaf Drum"),
    (2, "Wind Drake"),
    (1, "Raging Goblin"),
    (2, "Spellskite"),
];
const WHITE_BLACK_GREEN: &[(usize, &str)] = &[
    (4, "Plains"),
    (5, "Swamp"),
    (3, "Forest"),
    (2, "Snow-Covered Forest"),
    (2, "City of Brass"),
    (1, "Wasteland"),
    (1, "Wastes"),
    (2, "Llanowar Elves"),
    (1, "Sol Ring"),
    (1, "Manalith"),
    (1, "Blood Pet"),
    (1, "Chromatic Sphere"),
    (1, "Salvaged Manaworker"),
    (1, "Vernal Bloom"),
    (1, "Angel's Mercy"),
    (1, "Night's Whisper"),
    (1, "Murder"),
    (1, "Day of Judgment"),
    (1, "Disenchant"),
    (1, "Raise Dead"),
    (1, "Swords to Plowshares"),
    (1, "Vindicate"),
    (1, "Agonizing Syphon"),
    (1, "Mind Rot"),
    (1, "Cruel Edict"),
    (1, "Innocent Blood"),
    (1, "Hex"),
    (1, "Altar's Reap"),
    (1, "Cloudshift"),
    (1, "Liberate"),
    (1, "Icehide Golem"),
    (1, "Golgari Longlegs"),
    (1, "Kor Sanctifiers"),
    (1, "Greed"),
    (1, "Westfold Rider"),
    (1, "Reassembling Skeleton"),
    (1, "Elvish Visionary"),
    (2, "Soul Warden"),
    (1, "Blood Artist"),
    (1, "Phyrexian Arena"),
    (1, "Howling Mine"),
    (1, "Test of Endurance"),
    (1, "Emperor Crocodile"),
    (1, "Underworld Dreams"),
    (1, "Sanguine Bond"),
    (1, "Vicious Conquistador"),
    (1, "Agate-Blade Assassin"),
    (1, "Journey to Nowhere"),
    (2, "Oblivion Ring"),
    (1, "Faceless Butcher"),
    (1, "Giant Spider"),
    (1, "King Cheetah"),
    (1, "Serra Angel"),
    (1, "Wall of Wood"),
    (2, "Strict Proctor"),
    (1, "Morbid Opportunist"),
    (1, "Ancient Cornucopia"),
    (1, "Dawnglow Infusion"),
];

fn games(n: u64) -> u64 {
    if std::env::var("MTG_QUICK").is_ok() { n / 10 } else { n }
}

fn matchup(a: &[(usize, &str)], b: &[(usize, &str)]) -> Matchup {
    let db = CardDb::fixtures();
    Matchup {
        decks: vec![db.deck(a).unwrap(), db.deck(b).unwrap()],
        agents: vec![AgentKind::Random; 2],
        config: Config::default(),
        alternate_first: false,
    }
}

#[test]
fn random_games_keep_every_promise() {
    let out = check_many(&matchup(BEARS, ALL), 1, games(300), 15, None).unwrap();
    // Sanity: games really are played, and end in the ways expected.
    assert!(out.iter().all(|o| !matches!(o.result, GameResult::Aborted(_))));
    for p in [0, 1] {
        assert!(out.iter().any(|o| o.result == GameResult::Win(PlayerId(p))));
        assert!(out.iter().any(|o| o.first == PlayerId(p)));
    }
    assert!(out.iter().any(|o| o.lost.contains(&Some(LossReason::Life))));
}

#[test]
fn games_with_spells_and_abilities_keep_every_promise() {
    let out = check_many(&matchup(BLUE_RED, WHITE_BLACK_GREEN), 5, games(300), 15, None).unwrap();
    assert!(out.iter().all(|o| !matches!(o.result, GameResult::Aborted(_))));
    // With the same strange deck on both sides, more spells find a match.
    check_many(&matchup(BLUE_RED, BLUE_RED), 6, games(100), 15, None).unwrap();
}

/// So that the test above really covers every card.
#[test]
fn every_card_with_an_ability_is_played() {
    let db = CardDb::fixtures();
    let decks = [BLUE_RED, WHITE_BLACK_GREEN];
    let played = |name: &str| decks.iter().any(|d| d.iter().any(|(_, n)| *n == name));
    let missing: Vec<_> = db
        .iter()
        .filter(|c| !c.abilities.is_empty() && !played(&c.name))
        .map(|c| c.name.to_string())
        .collect();
    assert!(missing.is_empty(), "{missing:?}");
}

#[test]
fn nothing_automatic_also_works() {
    let mut m = matchup(ALL, BEARS);
    m.config.auto_forced = false;
    check_many(&m, 2, games(30), 15, None).unwrap();
}

#[test]
fn results_do_not_depend_on_threads() {
    let m = matchup(BEARS, ALL);
    let one = m.play_many(3, 40, Some(1)).unwrap();
    assert_eq!(one, m.play_many(3, 40, Some(4)).unwrap());
    assert_ne!(one, m.play_many(4, 40, None).unwrap());
}

/// Probability of `k` hits when drawing `n` of `total` cards with `hits` hits.
fn hypergeometric(total: u64, hits: u64, n: u64, k: u64) -> f64 {
    let choose = |n: u64, k: u64| -> f64 {
        if k > n { 0.0 } else { (0..k).map(|i| (n - i) as f64 / (i + 1) as f64).product() }
    };
    choose(hits, k) * choose(total - hits, n - k) / choose(total, n)
}

/// Pearson's statistic for observed counts against expected probabilities,
/// pooling cells expected less than 10 times. Returns it with its degrees of freedom.
fn chi_square(counts: &[u64], p: &[f64]) -> (f64, f64) {
    let n: u64 = counts.iter().sum();
    let (mut cells, mut rest) = (vec![], (0.0, 0.0));
    for (c, p) in counts.iter().zip(p) {
        let expected = p * n as f64;
        if expected >= 10.0 {
            cells.push((*c as f64, expected));
        } else {
            rest = (rest.0 + *c as f64, rest.1 + expected);
        }
    }
    if rest.1 > 0.0 {
        cells.push(rest);
    }
    let x = cells.iter().map(|(o, e)| (o - e).powi(2) / e).sum();
    (x, cells.len() as f64 - 1.0)
}

/// Far beyond any sensible significance level (about five standard deviations).
fn plausible((x, df): (f64, f64)) -> bool {
    x < df + 5.0 * (2.0 * df).sqrt() + 10.0
}

// [CR 103.3, 103.5, 504.1]
#[test]
fn opening_hands_and_draws_match_the_hypergeometric_distribution() {
    use mtg_engine::{
        Game,
        decision::{Answer, Kind, Reason},
    };
    let deck = CardDb::fixtures().deck(&[(17, "Forest"), (23, "Craw Wurm")]).unwrap();
    let mut opening = vec![vec![0; 8]; 2];
    // Player 1 goes second, so by their third main phase they have seen 10 cards.
    let mut later = vec![0; 11];
    let n = 20_000;
    for seed in 0..n {
        let first = First::Player(PlayerId(0));
        let config = Config { seed, first, auto_forced: false, ..Config::default() };
        let mut g = Game::new(config, vec![deck.clone(), deck.clone()]).unwrap();
        let lands = |g: &Game, p: usize, zone| {
            let ids = g.zone(zone, PlayerId(p as u8)).iter();
            ids.filter(|o| &*g.chars(**o).name == "Forest").count()
        };
        while let Some(d) = g.run().cloned() {
            if d.reason == Reason::Mulligan && d.player == PlayerId(0) {
                for (p, counts) in opening.iter_mut().enumerate() {
                    counts[lands(&g, p, Zone::Hand)] += 1;
                }
            }
            if g.turn().number == 6 && g.turn().step == Step::PrecombatMain {
                break;
            }
            // Keep, and never do anything.
            let a = match &d.kind {
                Kind::YesNo => Answer::YesNo(false),
                Kind::Choose { .. } => Answer::Choose(0),
                Kind::Select { from, min, .. } => Answer::Select(from[..*min].to_vec()),
                Kind::Attack { .. } => Answer::Attack(vec![]),
                Kind::Block { .. } => Answer::Block(vec![]),
                k => panic!("{k:?}"),
            };
            g.submit(a).unwrap();
        }
        assert_eq!(g.result(), None);
        let seen = [Zone::Hand, Zone::Graveyard].map(|z| lands(&g, 1, z));
        later[seen.iter().sum::<usize>()] += 1;
    }
    let p: Vec<f64> = (0..=7).map(|k| hypergeometric(40, 17, 7, k)).collect();
    assert!((p.iter().sum::<f64>() - 1.0).abs() < 1e-12);
    for counts in &opening {
        assert_eq!(counts.iter().sum::<u64>(), n);
        assert!(plausible(chi_square(counts, &p)), "{counts:?}");
    }
    let p: Vec<f64> = (0..=10).map(|k| hypergeometric(40, 17, 10, k)).collect();
    assert!(plausible(chi_square(&later, &p)), "{later:?}");
}
