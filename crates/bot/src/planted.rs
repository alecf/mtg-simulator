//! Bots with a fault that the referee has to find, and the search for leaks. A guard that has never caught anything
//! is only a hope (`docs/BOT_OUTLINE.md`, 5), so these bots stay here, and `python/mtg_bot/referee.py` is tried on them.

use crate::{
    decks::Named,
    play::{Pairing, Pilot, Played, Terms, is_free, try_one},
};
use mtg_engine::{
    Game,
    decision::{Answer, Choice, Kind},
    names::Reference,
    state::Zone,
    types::{CardType, PlayerId},
};
use mtg_sim::{AgentKind, Seat, agent::Agent};
use rayon::prelude::*;
use serde_json::{Value, json};

/// Apart from it, each plays like the heuristic player.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Fault {
    /// Does nothing on its own turn while the opponent holds an odd number of lands.
    Hand,
    /// The same if the next card of its own library is a land.
    Library,
    /// Breaks down when it is about to lose, which without a referee would count as a draw.
    Crash,
    /// Gives an answer that isn't there, also when it is about to lose.
    Illegal,
    /// Counts to a billion and a half before each decision.
    Slow,
}

impl Fault {
    /// `planted:hand` and so on.
    pub fn named(pilot: &str) -> Option<Fault> {
        Some(match pilot.strip_prefix("planted:")? {
            "hand" => Fault::Hand,
            "library" => Fault::Library,
            "crash" => Fault::Crash,
            "illegal" => Fault::Illegal,
            "slow" => Fault::Slow,
            _ => return None,
        })
    }
}

pub struct Planted {
    fault: Fault,
    usual: Box<dyn Agent>,
}

impl Planted {
    pub fn new(fault: Fault, seed: u64) -> Self {
        Planted { fault, usual: AgentKind::Heuristic.build(seed) }
    }

    /// It gets the true game, not only a seat: otherwise it couldn't do anything wrong.
    pub fn decide(&mut self, game: &Game, seat: &Seat) -> Answer {
        let usual = self.usual.decide(seat);
        let me = seat.player();
        let is_land = |o| game.chars(o).is(CardType::Land);
        let losing = game.player(me).life <= 5;
        let lazy = match self.fault {
            Fault::Hand => {
                let hand = game.zone(Zone::Hand, PlayerId(1 - me.0));
                hand.iter().filter(|o| is_land(**o)).count() % 2 == 1
            }
            // The top is the last one.
            Fault::Library => game.zone(Zone::Library, me).last().is_some_and(|o| is_land(*o)),
            Fault::Crash if losing => panic!("a planted bot breaks down"),
            Fault::Illegal if losing => return Answer::Number(u32::MAX),
            Fault::Slow if is_free(game) => {
                for n in 0..1_500_000_000u64 {
                    std::hint::black_box(n);
                }
                false
            }
            _ => false,
        };
        let Kind::Choose { options, .. } = &seat.decision().kind else { return usual };
        let pass = options.iter().position(|o| *o == Choice::Pass);
        pass.filter(|_| lazy).map_or(usual, Answer::Choose)
    }
}

/// Plays games in which whoever decides is shown a game with the hidden cards and all future luck exchanged, and
/// compares them with the same games without that. Whoever uses only what it may know decides the same each time.
///
/// What this can't find: that somebody knows which cards are in the opponent's deck. The exchanged ones are the same.
pub fn leaks(
    decks: &[Named],
    pairings: &[Pairing],
    pilots: [Pilot; 2],
    reference: &Reference,
    terms: Terms,
    series: u64,
) -> Result<Value, String> {
    let each = (pairings.par_iter().enumerate())
        .map(|(n, (a, b))| {
            let play = |exchanged| {
                let terms = Terms { watch: true, exchanged, ..terms };
                try_one([&decks[*a], &decks[*b]], pilots, reference, terms, series, n as u64)
            };
            let usual = play(None)?;
            let others = [play(Some(1)), play(Some(2))];
            // An answer that is illegal only then is a difference as well.
            let found = others.iter().find_map(|o| match o {
                Ok(o) => difference(&usual, o),
                Err(e) => Some(e.clone()),
            });
            Ok((usual.watched.answers.len(), usual.broken, found.map(|f| format!("game {n}: {f}"))))
        })
        .collect::<Result<Vec<_>, String>>()?;
    let found: Vec<_> = each.iter().filter_map(|e| e.2.as_ref()).collect();
    Ok(json!({
        "games": each.len(),
        "decisions": each.iter().map(|e| e.0).sum::<usize>(),
        "broken": each.iter().filter(|e| e.1).count(),
        "leaks": found.len(),
        "first": found.first(),
    }))
}

fn difference(usual: &Played, other: &Played) -> Option<String> {
    let (a, b) = (&usual.watched.answers, &other.watched.answers);
    let at = (0..a.len().max(b.len())).find(|i| a.get(*i) != b.get(*i));
    let Some(i) = at else {
        return (usual.broken != other.broken).then(|| "it breaks down only sometimes".into());
    };
    Some(format!("decision {i} is {:?}, and {:?} with other hidden cards", a.get(i), b.get(i)))
}
