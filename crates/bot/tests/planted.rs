//! What the referee relies on: leaks are found, and pilots can have random numbers of their own.

use mtg_bot::{
    decks::{self, Named},
    planted::{Fault, leaks},
    play::{Pilot, Terms, play_many, play_one},
};
use mtg_cards::CardDb;
use mtg_engine::types::PlayerId;
use mtg_sim::AgentKind;
use std::cell::Cell;

fn both() -> [Named; 2] {
    let creatures = "17 Forest\n8 Runeclaw Bear\n8 Centaur Courser\n7 Llanowar Elves";
    let spells = "17 Mountain\n8 Lightning Bolt\n8 Gray Ogre\n7 Hill Giant";
    [creatures, spells].map(|text| decks::read(CardDb::fixtures(), "a test", text).unwrap())
}

const HEURISTIC: Pilot = Pilot::Built(AgentKind::Heuristic);

#[test]
fn whoever_peeks_is_caught() {
    let found = |p| {
        let pairs = [(0, 1), (1, 0), (0, 0)];
        let terms = Terms::default();
        let out = leaks(&both(), &pairs, [p, p], &CardDb::reference(), terms, 4).unwrap();
        assert!(out["decisions"].as_u64().unwrap() > 100, "{out}");
        out["leaks"].as_u64().unwrap()
    };
    assert_eq!(found(Pilot::Planted(Fault::Hand)), 3);
    assert_eq!(found(Pilot::Planted(Fault::Library)), 3);
    for honest in [AgentKind::Heuristic, AgentKind::Random, AgentKind::MonteCarlo(2)] {
        assert_eq!(found(Pilot::Built(honest)), 0, "{honest:?}");
    }
}

#[test]
fn a_bot_that_breaks_down_or_answers_wrongly_is_noticed() {
    let play = |fault| {
        let pilots = [Pilot::Planted(fault), HEURISTIC];
        play_many(&both(), &[(0, 1); 4], pilots, &CardDb::reference(), Terms::default(), 4, false)
    };
    assert!(play(Fault::Crash).unwrap().iter().any(|g| g.1.broken));
    assert!(play(Fault::Illegal).err().unwrap().contains("illegal answer"));
}

/// Here every look at the clock takes a second, so that each answer does as well.
#[test]
fn time_is_that_of_the_pilot_who_thinks() {
    thread_local!(static NOW: Cell<f64> = const { Cell::new(0.0) });
    fn clock() -> f64 {
        NOW.with(|n| n.replace(n.get() + 1.0))
    }
    let terms = Terms { watch: true, clock: Some(clock), ..Terms::default() };
    let pilots = [Pilot::Built(AgentKind::Idle), HEURISTIC];
    let all = play_many(&both(), &[(0, 1)], pilots, &CardDb::reference(), terms, 4, false).unwrap();
    for (n, (_, g)) in all.iter().enumerate() {
        // In the second game, the pilots are exchanged.
        for pilot in 0..2 {
            let seat = PlayerId((pilot ^ n) as u8);
            let answers = g.watched.answers.iter().filter(|a| a.1 == seat).count();
            assert_eq!(g.watched.seconds[pilot], answers as f64);
            assert!((1..=answers).contains(&(g.watched.free[pilot] as usize)));
        }
    }
}

/// With random numbers that go with the seat, a bot against itself is a match that tests nothing.
#[test]
fn equal_pilots_can_play_differently() {
    let pairs: Vec<_> = (0..20).map(|n| (n % 2, 1)).collect();
    let results = |p, own| {
        let terms = Terms { own, ..Terms::default() };
        let all =
            play_many(&both(), &pairs, [p, p], &CardDb::reference(), terms, 4, false).unwrap();
        all.chunks(2).map(|g| (g[0].1.result[0] + g[1].1.result[0]) / 2.0).collect::<Vec<_>>()
    };
    // The heuristic player leaves so little to chance that it takes hundreds of pairs to see a difference.
    let random = Pilot::Built(AgentKind::Random);
    assert!(results(random, None).iter().all(|r| *r == 0.5));
    let own = results(random, Some([0, 1]));
    assert!(own.iter().any(|r| *r != 0.5), "{own:?}");
    assert_eq!(results(random, Some([0, 1])), own);
}

/// Only the pilots get other random numbers: the cards stay as they were dealt.
#[test]
fn own_random_numbers_change_no_cards() {
    let [a, b] = both();
    let idle = [Pilot::Built(AgentKind::Idle); 2];
    let answers = |own| {
        let terms = Terms { own, watch: true, ..Terms::default() };
        play_one([&a, &b], idle, &CardDb::reference(), terms, 4, 0).unwrap().watched.answers
    };
    let usual = answers(None);
    assert!(usual.len() > 50);
    assert_eq!(answers(Some([0, 1])), usual);
    assert_eq!(answers(Some([1, 0])), usual);
}
