//! Games with decks drawn from all cards of `library.ron`:
//! `cargo run --release -p mtg-sim --example library -- heuristic 100`. It prints what stands for all
//! final states, which a change that only makes things faster leaves alone, and the processor time.

use mtg_cards::CardDb;
use mtg_engine::{Deck, names::Reference, rng::Rng, types::CardType};
use mtg_sim::{AgentKind, Matchup, play};
use std::{sync::Arc, time::Instant};

#[global_allocator]
static GLOBAL: mimalloc::MiMalloc = mimalloc::MiMalloc;

const LAND: &str = r#"[(name: "Any Land", types: [Land],
    abilities: [Activated(cost: [Tap], body: (effects: [AddManaOf(choices: AnyColor)]))])]"#;

fn main() {
    let args: Vec<_> = std::env::args().skip(1).collect();
    let agent = match args.first().map(String::as_str) {
        Some("heuristic") => AgentKind::Heuristic,
        _ => AgentKind::Random,
    };
    let games: u64 = args.get(1).map_or(100, |n| n.parse().expect("a number"));
    let from: u64 = args.get(2).map_or(0, |n| n.parse().expect("a number"));
    let (mut db, mut reference) = (CardDb::default(), Reference::default());
    let path = concat!(env!("CARGO_MANIFEST_DIR"), "/../../python/mtg_sim/library.ron");
    let text: Arc<str> = std::fs::read_to_string(path).expect("the library").into();
    db.add_lines(&text, true, &mut reference);
    db.add_ron(LAND).unwrap();
    let names: Vec<_> = db.names().cloned().collect();
    let land = db.get("Any Land").unwrap().clone();
    let odd = [CardType::Land, CardType::Dungeon, CardType::Plane, CardType::Conspiracy];
    let (mut ends, mut turns, start) = (0u64, 0, Instant::now());
    for seed in from..from + games {
        let mut rng = Rng::new(seed, 7);
        let mut deck = || {
            let mut cards = vec![land.clone(); 24];
            while cards.len() < 60 {
                let c = db.get(&names[rng.below(names.len())]).unwrap();
                if !odd.iter().any(|t| c.types.contains(*t)) {
                    cards.push(c.clone());
                }
            }
            Deck::from(cards)
        };
        let m = Matchup::new(vec![deck(), deck()], vec![agent; 2], reference.clone());
        let (mut game, mut agents) = m.game(1, seed).unwrap();
        play(&mut game, &mut agents);
        turns += game.turn().number;
        ends ^= game.state_hash().rotate_left(seed as u32 % 64);
        if args.len() > 3 {
            println!("{seed} {:016x} {:.1}", game.state_hash(), start.elapsed().as_secs_f64());
        }
    }
    println!("ENDS {ends:016x}, {turns} turns, {:.2} s", start.elapsed().as_secs_f64());
}
