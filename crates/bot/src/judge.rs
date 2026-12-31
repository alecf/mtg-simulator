//! The judge of bot 2: how likely a position is to be won, learned from who won. It judges the ends of imagined games, where
//! nothing is hidden, so it may look at both hands. `worth` is the hand-written one of bot 1.
//!
//! `positions` writes down what it learns from, `python -m mtg_bot.judge` makes the trees, and `agree` is its exam: does
//! a search with this judge choose what wins in games that are played to the end?

use crate::{
    decks::Named,
    search::{Doubles, Search, Setup},
};
use mtg_engine::{
    Game,
    card::Keyword,
    decision::{Answer, Kind},
    names::Reference,
    rng::Rng,
    state::{GameResult, Zone},
    types::{CardType, PlayerId},
};
use mtg_sim::{AgentKind, Matchup, Seat, agent::Agent, worth::worth};
use rayon::prelude::*;
use serde::Deserialize;
use std::sync::LazyLock;

/// What is counted for each side.
const SIDE: [&str; 17] = [
    "life",
    "library",
    "hand",
    "lands in hand",
    "tricks in hand",
    "creatures in hand",
    "power in hand",
    "lands",
    "untapped lands",
    "creatures",
    "power",
    "toughness",
    "highest power",
    "highest toughness",
    "ready creatures",
    "ready power",
    "power in the air",
];
/// And for the game: who is to move, and what `worth` says.
const GAME: [&str; 2] = ["my turn", "worth"];
pub const FACTS: usize = 2 * SIDE.len() + GAME.len();

/// The names of all facts, in their order.
pub fn names() -> Vec<String> {
    let side = |who: &str| SIDE.iter().map(|n| format!("{who}: {n}")).collect::<Vec<_>>();
    [side("me"), side("they"), GAME.map(String::from).to_vec()].concat()
}

fn side(g: &Game, p: PlayerId, out: &mut Vec<f32>) {
    let hand = g.zone(Zone::Hand, p);
    let (mut lands, mut tricks, mut creatures, mut power) = (0, 0, 0, 0);
    for o in hand {
        let c = g.chars(*o);
        lands += i32::from(c.is(CardType::Land));
        tricks += i32::from(c.is(CardType::Instant) || c.has(Keyword::Flash));
        if c.is(CardType::Creature) {
            creatures += 1;
            power += c.power.unwrap_or(0);
        }
    }
    let hand = [hand.len() as i32, lands, tricks, creatures, power];
    let (mut lands, mut ready_lands) = (0, 0);
    // Number, power, toughness, the highest of both, how many are untapped, their power, and power in the air.
    let mut all = [0; 8];
    for o in g.controlled_by(p) {
        let (c, ready) = (g.chars(o), g.object(o).is_some_and(|o| !o.tapped));
        if c.is(CardType::Creature) {
            let (power, toughness) = (c.power.unwrap_or(0), c.toughness.unwrap_or(0));
            all[0] += 1;
            all[1] += power;
            all[2] += toughness;
            all[3] = all[3].max(power);
            all[4] = all[4].max(toughness);
            all[5] += i32::from(ready);
            all[6] += if ready { power } else { 0 };
            all[7] += if c.has(Keyword::Flying) { power } else { 0 };
        } else if c.is(CardType::Land) {
            lands += 1;
            ready_lands += i32::from(ready);
        }
    }
    let library = g.zone(Zone::Library, p).len() as i32;
    let numbers = [g.player(p).life, library].into_iter().chain(hand).chain([lands, ready_lands]);
    out.extend(numbers.chain(all).map(|x| x as f32));
}

/// A position as this player sees it, if they could see everything. For two players.
pub fn facts(g: &Game, me: PlayerId) -> Vec<f32> {
    let mut out = Vec::with_capacity(FACTS);
    side(g, me, &mut out);
    side(g, PlayerId(1 - me.0), &mut out);
    out.extend([f32::from(u8::from(g.is_active(me))), worth(g, me) as f32]);
    out
}

/// Which fact, up to which number it goes on with the first node and not with the second one; under 0 are leaves.
type Node = (usize, f32, i32, i32);

#[derive(Deserialize)]
pub struct Judge {
    facts: Vec<String>,
    base: f32,
    trees: Vec<(Vec<Node>, Vec<f32>)>,
}

impl Judge {
    pub fn read(text: &str) -> Result<Judge, String> {
        let j: Judge = serde_json::from_str(text).map_err(|e| e.to_string())?;
        if j.facts != names() { Err("it was made with other facts".into()) } else { Ok(j) }
    }
    /// The one in `data/judge.json`.
    pub fn learned() -> &'static Judge {
        static LEARNED: LazyLock<Judge> = LazyLock::new(|| {
            Judge::read(include_str!("../data/judge.json")).expect("the judge can be read")
        });
        &LEARNED
    }

    pub fn of(&self, facts: &[f32]) -> f64 {
        let mut sum = self.base;
        for (nodes, leaves) in &self.trees {
            let mut at = if nodes.is_empty() { -1 } else { 0 };
            while at >= 0 {
                let (fact, most, left, right) = nodes[at as usize];
                at = if facts[fact] <= most { left } else { right };
            }
            sum += leaves[(-1 - at) as usize];
        }
        f64::from(1.0 / (1.0 + (-sum).exp()))
    }
    /// How likely this player is to win.
    pub fn chance(&self, g: &Game, me: PlayerId) -> f64 {
        match g.result() {
            Some(GameResult::Win(p)) => f64::from(u8::from(*p == me)),
            Some(_) => 0.5,
            None => self.of(&facts(g, me)),
        }
    }
}

/// A game between two players as they are inside of the search.
fn game(
    decks: &[Named],
    reference: &Reference,
    seed: u64,
    index: u64,
    mut see: impl FnMut(&Game, &Seat),
) -> Game {
    let both = decks.iter().map(|d| d.deck.clone()).collect();
    let m = Matchup::new(both, vec![AgentKind::Random; 2], reference.clone());
    let (mut g, _) = m.game(seed, index).expect("the decks can be played");
    let mut players = [0, 1].map(|i| Doubles::new(2 * index + i).thrifty());
    while g.run().is_some() && g.decisions() < 5_000 {
        let seat = Seat::deciding(&g).expect("a decision is pending");
        see(&g, &seat);
        let answer = players[seat.player().index()].decide(&seat);
        if g.submit(answer).is_err() {
            break;
        }
    }
    g
}

/// The beginning of each turn in so many games, seen by one of the two players, and whether they won: rows of `FACTS + 2`
/// numbers, the last two being the number of the game and the result.
pub fn positions(decks: &[Named], reference: &Reference, games: u64, seed: u64) -> Vec<f32> {
    let one = |index: u64| {
        let (mut rows, mut turn) = (vec![], 0);
        let mut rng = Rng::new(seed ^ index, 11);
        let g = game(decks, reference, seed, index, |g, _| {
            if g.turn().number > turn {
                turn = g.turn().number;
                let me = PlayerId(rng.below(2) as u8);
                rows.push((me, facts(g, me)));
            }
        });
        let Some(GameResult::Win(who)) = g.result() else { return vec![] };
        let row = |(me, mut row): (PlayerId, Vec<f32>)| {
            row.extend([index as f32, f32::from(u8::from(me == *who))]);
            row
        };
        rows.into_iter().flat_map(row).collect()
    };
    (0..games).into_par_iter().flat_map_iter(one).collect()
}

/// Attacks and blocks from games that nobody learned from. Each search in turn says how good the answers are, and so do
/// `truth` games to the end. For each search, in points: how much its choice gains in truth, with the standard error; how much
/// more that is than for the first search, with its own; and how much it promised.
pub fn agree(
    decks: &[Named],
    reference: &Reference,
    setups: &[Setup],
    cases: u64,
    truth: u32,
    seed: u64,
) -> Vec<[f64; 5]> {
    let one = |index: u64| {
        let mut rng = Rng::new(seed ^ index, 12);
        // One of the first forty such decisions with a choice.
        let mut wait = rng.below(40);
        let mut found: Option<Vec<[f64; 2]>> = None;
        game(decks, reference, seed, index, |_, seat| {
            let asks = matches!(seat.decision().kind, Kind::Attack(_) | Kind::Block(_));
            if !asks || found.is_some() {
                return;
            }
            let (_, tries) = Search::new(setups[0], index).candidates(seat);
            if tries.len() < 2 {
                return;
            }
            if wait > 0 {
                wait -= 1;
                return;
            }
            let mut averages = |how: Setup, times: u32| average(how, seat, &tries, times, &mut rng);
            let to_end = Setup { turns: [10_000, 0], ..setups[0] };
            let real = averages(to_end, truth);
            let results = setups.iter().map(|how| {
                let says = averages(*how, (how.playouts / tries.len() as u32).max(2));
                let best = (0..says.len()).fold(0, |b, i| if says[i] > says[b] { i } else { b });
                [real[best] - real[0], says[best] - says[0]]
            });
            found = Some(results.collect());
        });
        found
    };
    let all: Vec<_> = (0..cases).into_par_iter().filter_map(one).collect();
    let n = all.len() as f64;
    let average = |f: &dyn Fn(&Vec<[f64; 2]>) -> f64| {
        let mean = all.iter().map(f).sum::<f64>() / n;
        let spread = all.iter().map(|c| (f(c) - mean).powi(2)).sum::<f64>() / (n - 1.0);
        [mean, (spread / n).sqrt()]
    };
    let of = |i: usize| {
        let [gain, error] = average(&|c| c[i][0]);
        let [more, its_error] = average(&|c| c[i][0] - c[0][0]);
        [gain, error, more, its_error, average(&|c| c[i][1])[0]].map(|x| 100.0 * x)
    };
    (0..setups.len()).map(of).collect()
}

/// How often each answer wins, in the same worlds with the same luck.
fn average(how: Setup, seat: &Seat, tries: &[Answer], times: u32, rng: &mut Rng) -> Vec<f64> {
    let search = Search::new(how, 0);
    let mut sums = vec![0.0; tries.len()];
    for _ in 0..times {
        let (world, luck) = (rng.next_u64(), rng.next_u64());
        for (sum, a) in sums.iter_mut().zip(tries) {
            *sum += search.imagine(seat, a, world, luck);
        }
    }
    sums.iter().map(|s| s / f64::from(times)).collect()
}
