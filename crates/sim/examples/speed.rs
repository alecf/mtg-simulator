//! Games per second of random players, on one thread: `cargo run --release --example speed`.

use mtg_cards::CardDb;
use mtg_engine::state::Config;
use mtg_sim::{AgentKind, Matchup};
use std::time::Instant;

fn main() {
    let db = CardDb::fixtures();
    let deck = |list: &[(usize, &str)]| db.deck(list).unwrap();
    let bears = deck(&[(17, "Forest"), (12, "Runeclaw Bear"), (11, "Centaur Courser")]);
    let anthems = deck(&[
        (17, "Plains"),
        (10, "Savannah Lions"),
        (6, "Serra Angel"),
        (4, "Glorious Anthem"),
        (3, "Honor of the Pure"),
    ]);
    for (name, deck) in [("vanilla creatures", bears), ("with anthems", anthems)] {
        let m = Matchup {
            decks: vec![deck.clone().into(), deck.into()],
            agents: vec![AgentKind::Random; 2],
            config: Config::default(),
            alternate_first: false,
            reference: CardDb::reference(),
        };
        let start = Instant::now();
        let n = 1000;
        m.play_many(1, n, Some(1)).unwrap();
        println!("{name}: {:.0} games per second", n as f64 / start.elapsed().as_secs_f64());
    }
}
