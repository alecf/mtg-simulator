//! How fast games are, on one thread: `cargo run --release -p mtg-sim --example speed`.

use mtg_cards::CardDb;
use mtg_engine::{Deck, Game, state::Config};
use mtg_sim::{AgentKind, Matchup, agent::random_answer};
use std::{hint::black_box, time::Instant};

#[global_allocator]
static GLOBAL: mimalloc::MiMalloc = mimalloc::MiMalloc;

fn main() {
    let db = CardDb::fixtures();
    let deck = |list: &[(usize, &str)]| Deck::from(db.deck(list).unwrap());
    let bears = deck(&[(17, "Forest"), (12, "Runeclaw Bear"), (11, "Centaur Courser")]);
    let anthems = deck(&[
        (17, "Plains"),
        (10, "Savannah Lions"),
        (6, "Serra Angel"),
        (4, "Glorious Anthem"),
        (3, "Honor of the Pure"),
    ]);
    let burn =
        deck(&[(17, "Mountain"), (8, "Lightning Bolt"), (8, "Gray Ogre"), (7, "Hill Giant")]);
    let matchup = |decks: [&Deck; 2], agents: [AgentKind; 2]| Matchup {
        decks: decks.map(Clone::clone).to_vec(),
        agents: agents.to_vec(),
        config: Config::default(),
        alternate_first: true,
        reference: CardDb::reference(),
    };
    for (name, deck) in [("vanilla creatures", &bears), ("anthems", &anthems), ("burn", &burn)] {
        for (agent, n) in [(AgentKind::Random, 2000), (AgentKind::Heuristic, 300)] {
            let m = matchup([deck, deck], [agent; 2]);
            let start = Instant::now();
            let games = m.play_many(1, n, Some(1)).unwrap();
            let per_second = n as f64 / start.elapsed().as_secs_f64();
            let turns: u32 = games.iter().map(|g| g.turns).sum();
            let turns = f64::from(turns) / n as f64;
            println!("{name}, {agent:?}: {per_second:.0} games per second, {turns:.1} turns each");
        }
    }

    // In the middle of a game.
    let (mut g, _) = matchup([&bears, &anthems], [AgentKind::Random; 2]).game(1, 0).unwrap();
    let mut rng = mtg_engine::rng::Rng::new(1, 1);
    while g.turn().number < 9 && g.run().is_some() {
        let answer = random_answer(g.decision().unwrap(), &mut rng);
        g.submit(answer).unwrap();
    }
    let each = |what: &str, f: &dyn Fn(u64) -> Game| {
        let (n, start) = (200_000, Instant::now());
        for i in 0..n {
            black_box(f(i));
        }
        println!("{what}: {:.0} per second", n as f64 / start.elapsed().as_secs_f64());
    };
    each("copies of a game", &|_| g.clone());
    each("sampled games", &|i| g.sample(mtg_engine::types::PlayerId(0), i));
}
