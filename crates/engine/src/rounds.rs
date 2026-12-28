//! Counting turns as players do: "turn 3" is the third one of each of them. No rule uses that,
//! only whether this is an extra turn.

use crate::{state::Game, types::PlayerId};
use serde::{Deserialize, Serialize};
use std::hash::{Hash, Hasher};

#[derive(Clone, PartialEq, Eq, Debug, Default, Serialize, Deserialize)]
pub struct Rounds {
    /// 1 from the first turn on, and one more whenever somebody who has had a turn in this round
    /// begins another. Extra turns belong to the round they are in.
    pub now: u32,
    /// Whether this is an extra turn. [CR 500.7]
    pub extra: bool,
    /// Who has had a turn in this round. One that was skipped counts. [CR 614.10]
    taken: Vec<PlayerId>,
}
/// How the game goes on doesn't depend on the rest.
impl Hash for Rounds {
    fn hash<H: Hasher>(&self, h: &mut H) {
        self.extra.hash(h);
    }
}

impl Rounds {
    /// Somebody's turn begins.
    pub(crate) fn begin(&mut self, player: PlayerId, extra: bool) {
        self.extra = extra;
        if extra {
            return;
        }
        if self.now == 0 || self.taken.contains(&player) {
            self.now += 1;
            self.taken.clear();
        }
        self.taken.push(player);
    }
}

impl Game {
    /// As if the turns so far had been taken one after the other, and this is turn `number`.
    pub(crate) fn round_at(&self, active: PlayerId, number: u32) -> Rounds {
        let takers = self.takers();
        let (number, n) = (number.max(1) as usize, takers.len());
        let at = takers.iter().position(|p| *p == self.side(active)[0]).unwrap_or(0);
        let taken = (0..=(number - 1) % n).rev().map(|back| takers[(at + n - back) % n]);
        Rounds { now: number.div_ceil(n) as u32, extra: false, taken: taken.collect() }
    }
}
