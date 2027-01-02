//! The learned judge of bot 2.

use mtg_bot::{
    decks,
    judge::{FACTS, Judge, facts, names},
};
use mtg_cards::CardDb;
use mtg_engine::{decision::Answer, names::Reference, state::GameResult, types::PlayerId};
use mtg_sim::{AgentKind, Matchup, Seat, agent::Agent, heuristic::Heuristic};
use serde_json::json;

/// The same trees and numbers as in `python/mtg_bot/test_judge.py`: both languages have to read them in the same way.
#[test]
fn trees_are_read_as_python_writes_them() {
    let trees = json!([[[[0, 5.5, 1, -1], [17, 3.0, -2, -3]], [0.5, -1.0, 2.0]], [[], [0.25]],]);
    let text = |facts| json!({"facts": facts, "base": 0.0, "trees": trees}).to_string();
    let judge = Judge::read(&text(names())).unwrap();
    for (mine, theirs, chance) in
        [(6.0, 0.0, 0.679_178_7), (5.0, 3.0, 0.320_821_3), (5.0, 4.0, 0.904_650_5)]
    {
        let mut x = vec![0.0; FACTS];
        (x[0], x[17]) = (mine, theirs);
        assert!((judge.of(&x) - chance).abs() < 1e-6, "{mine} {theirs}: {}", judge.of(&x));
    }
    let mut other = names();
    other.swap(0, 1);
    assert!(Judge::read(&text(other)).is_err(), "facts in another order");
}

/// Facts are in the order of their names, finished games are certain, and life is worth something.
#[test]
fn positions_are_judged() {
    let db = CardDb::fixtures();
    let deck = decks::read(db, "a test", "17 Forest\n23 Runeclaw Bear").unwrap().deck;
    let m = Matchup::new(vec![deck; 2], vec![AgentKind::Heuristic; 2], Reference::default());
    let (mut g, _) = m.game(3, 0).unwrap();
    let mut players = [0, 1].map(Heuristic::new);
    let names = names();
    let (me, they) = (PlayerId(0), PlayerId(1));
    while g.run().is_some() {
        let (mine, theirs) = (facts(&g, me), facts(&g, they));
        assert_eq!((mine.len(), names.len()), (FACTS, FACTS));
        let side = (FACTS - 2) / 2;
        assert_eq!(
            (&mine[..side], &mine[side..2 * side]),
            (&theirs[side..2 * side], &theirs[..side])
        );
        let fact = |name: &str| mine[names.iter().position(|n| n == name).unwrap()];
        assert_eq!(fact("me: life"), g.player(me).life as f32);
        assert_eq!(fact("my turn") == 1.0, g.is_active(me));
        // With the hand-written score changed as well, as it would be in a game.
        let with = |life: i32| {
            let points =
                |n: f32| n.min(5.0) + (n - 5.0).clamp(0.0, 5.0) * 0.6 + (n - 10.0).max(0.0) * 0.35;
            let mut x = mine.clone();
            x[FACTS - 1] += points(life as f32) - points(x[0].max(0.0));
            x[0] = life as f32;
            Judge::learned().of(&x)
        };
        assert!(with(20) > with(1));
        let seat = Seat::deciding(&g).unwrap();
        let answer: Answer = players[seat.player().index()].decide(&seat);
        g.submit(answer).unwrap();
    }
    let Some(GameResult::Win(who)) = g.result() else { panic!("somebody wins") };
    let sure = [me, they].map(|p| Judge::learned().chance(&g, p));
    assert_eq!(sure, if *who == me { [1.0, 0.0] } else { [0.0, 1.0] });
}
