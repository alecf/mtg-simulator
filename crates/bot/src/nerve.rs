//! Does a network attack too little, or too much? The twins and controls (`twins.rs`) ask that in endgames that hardly ever occur.
//! This asks it in positions from its own games: each of several attacks is played on to the end, with the network on both sides.

use crate::{
    cards::Book,
    decks::Named,
    mind::Net,
    play::NetAgent,
    scripts::everything,
    search::{Doubles, cost, is_trick, untapped_lands},
};
use mtg_engine::{
    Game,
    decision::{Answer, Kind},
    names::Reference,
    rng::Rng,
    state::{GameResult, Zone},
    types::PlayerId,
};
use mtg_sim::{AgentKind, Matchup, Seat, agent::Agent};
use rayon::prelude::*;

/// What is compared with what the network does.
pub const OTHERS: [&str; 4] = ["nobody", "doubles", "everything", "the best of these"];

/// One attack.
pub struct Case {
    /// Whether the opponent has the mana for the cheapest trick in their deck, and a card in hand.
    pub warned: bool,
    /// How many attackers the network and `doubles` send, and how many there could be.
    pub sent: [usize; 3],
    /// How likely the network is to win after its own attack, and how much more after the others. The last one is picked in
    /// half of the games and measured in the other half, or luck would make it look better than it is.
    pub wins: f64,
    pub more: [f64; 4],
}

fn attackers(a: &Answer) -> usize {
    if let Answer::Attack(v) = a { v.len() } else { 0 }
}

/// Whether the opponent could answer with a trick, as far as everybody can see.
fn is_warned(g: &Game, me: PlayerId, tricks: &[Option<usize>; 2]) -> bool {
    let they = PlayerId(1 - me.0);
    let cheapest = tricks[they.index()];
    !g.zone(Zone::Hand, they).is_empty() && cheapest.is_some_and(|n| untapped_lands(g, they) >= n)
}

/// One attack from each of so many games of the network against itself, each answer played on `truth` times.
pub fn look(
    net: &Net,
    book: &Book,
    decks: &[Named],
    reference: &Reference,
    cases: u64,
    truth: u32,
    seed: u64,
) -> Vec<Case> {
    let one = |index: u64| {
        let mut rng = Rng::new(seed ^ index, 14);
        let two = [0, 1].map(|_| &decks[rng.below(decks.len())]);
        let both = two.iter().map(|d| d.deck.clone()).collect();
        let m = Matchup::new(both, vec![AgentKind::Random; 2], reference.clone());
        let (mut g, _) = m.game(seed, index).expect("the decks can be played");
        let pilots =
            |rng: &mut Rng| [0, 1].map(|i| NetAgent::new(net, book, two[i], rng.next_u64()));
        let mut players = pilots(&mut rng);
        // One of the first twelve attacks.
        let mut wait = rng.below(12);
        let tricks = [0, 1].map(|i| {
            let p = PlayerId(i);
            let all = [Zone::Hand, Zone::Library].into_iter().flat_map(|z| g.zone(z, p).iter());
            all.filter(|o| is_trick(&g, **o)).map(|o| cost(&g, *o)).min()
        });
        while g.run().is_some() && g.decisions() < 5_000 {
            let seat = Seat::deciding(&g).expect("a decision is pending");
            let me = seat.player();
            let answer = players[me.index()].decide(&seat);
            let d = seat.decision();
            if matches!(d.kind, Kind::Attack(_)) && attackers(&everything(d)) > 0 {
                if wait > 0 {
                    wait -= 1;
                } else {
                    let all = everything(d);
                    let simple = Doubles::new(rng.next_u64()).decide(&seat);
                    let sent = [&answer, &simple, &all].map(attackers);
                    let tries = [answer, Answer::Attack(vec![]), simple, all];
                    let mut sums = [[0.0; 4]; 2];
                    for n in 0..truth {
                        let (world, luck) = (rng.next_u64(), rng.next_u64());
                        for (i, a) in tries.iter().enumerate() {
                            // The same answer needs to be played only once.
                            let same = (0..i).find(|k| tries[*k] == *a);
                            if same.is_none() {
                                let mut luck = Rng::new(luck, 15);
                                sums[n as usize % 2][i] +=
                                    to_the_end(seat.sample(world), me, a, pilots(&mut luck));
                            }
                        }
                    }
                    let half = f64::from(truth / 2);
                    let mut wins = sums.map(|s| s.map(|x| x / half));
                    for i in 1..4 {
                        if let Some(k) = (0..i).find(|k| tries[*k] == tries[i]) {
                            wins.iter_mut().for_each(|w| w[i] = w[k]);
                        }
                    }
                    let best = (0..4).fold(0, |b, i| if wins[0][i] > wins[0][b] { i } else { b });
                    let mean = |i: usize| f64::midpoint(wins[0][i], wins[1][i]);
                    let own = mean(0);
                    let picked = wins[1][best] - wins[1][0];
                    return Some(Case {
                        warned: is_warned(&g, me, &tricks),
                        sent,
                        wins: own,
                        more: [mean(1) - own, mean(2) - own, mean(3) - own, picked],
                    });
                }
            }
            if g.submit(answer).is_err() {
                break;
            }
        }
        None
    };
    (0..cases).into_par_iter().filter_map(one).collect()
}

fn to_the_end(mut g: Game, me: PlayerId, first: &Answer, mut players: [NetAgent; 2]) -> f64 {
    if g.submit(first.clone()).is_err() {
        return 0.0;
    }
    while g.run().is_some() && g.decisions() < 8_000 {
        let seat = Seat::deciding(&g).expect("a decision is pending");
        let answer = players[seat.player().index()].decide(&seat);
        if g.submit(answer).is_err() {
            break;
        }
    }
    match g.result() {
        Some(GameResult::Win(p)) => f64::from(u8::from(*p == me)),
        _ => 0.5,
    }
}

/// Mean and 95% interval, in points.
pub fn points(all: impl Iterator<Item = f64> + Clone) -> [f64; 2] {
    let n = all.clone().count() as f64;
    let mean = all.clone().sum::<f64>() / n;
    let spread = all.map(|x| (x - mean).powi(2)).sum::<f64>() / (n - 1.0);
    [100.0 * mean, 196.0 * (spread / n).sqrt()]
}
