//! Whether several creatures with trample can together assign lethal damage to all that needs it.
//! They assign one after the other, but only the total has to be right. [CR 510.1e, 702.19b]

use serde::{Deserialize, Serialize};

/// Something that may have to be assigned lethal damage.
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
pub struct Need {
    /// As in `Rank`: 0 for blockers, 1 for a planeswalker.
    pub rank: u32,
    /// How much more damage is lethal to it, after what has been assigned.
    pub amount: u32,
    /// Whether an earlier creature assigned damage beyond it.
    pub owed: bool,
}

/// A creature that assigns its damage later.
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
pub struct Later {
    pub power: u32,
    pub deathtouch: bool,
    /// Whom it can assign damage to, as positions in `Shared::needs`.
    pub to: Vec<usize>,
}

/// What a creature can leave to those that assign damage after it.
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
pub struct Shared {
    /// Whether the creature assigning now has deathtouch.
    pub deathtouch: bool,
    /// How many of `needs` it divides its damage among: the first ones, in the same order.
    pub own: usize,
    pub needs: Vec<Need>,
    pub later: Vec<Later>,
}

impl Shared {
    /// Whether the others can do the rest after this division.
    pub(crate) fn allows(&self, given: &[u32]) -> bool {
        self.works(given, self.reached(given), &self.later)
    }
    /// Whether that is so for some way to divide `left` among the rest of its own, if the first
    /// ones are given this much.
    pub(crate) fn can_finish(&self, given: &[u32], left: u32) -> bool {
        if left == 0 {
            return self.allows(given);
        }
        let so_far = self.reached(given);
        let rest = given.len()..self.own;
        // For each distance it can go beyond its blockers, it is like one of the others.
        let mut reaches: Vec<_> = rest.clone().map(|i| self.needs[i].rank.max(so_far)).collect();
        reaches.sort();
        reaches.dedup();
        reaches.into_iter().any(|reached| {
            let to = rest.clone().filter(|i| self.needs[*i].rank <= reached).collect();
            let this = Later { power: left, deathtouch: self.deathtouch, to };
            self.works(given, reached, &[&self.later[..], &[this]].concat())
        })
    }

    /// The highest rank of what is given any.
    fn reached(&self, given: &[u32]) -> u32 {
        let any = self.needs.iter().zip(given).filter(|(_, n)| **n > 0);
        any.map(|(need, _)| need.rank).max().unwrap_or(0)
    }
    /// Whether `by` can do the rest if the creature assigning now goes as far as `reached`.
    fn works(&self, given: &[u32], reached: u32, by: &[Later]) -> bool {
        let left = |(i, need): (usize, &Need)| match given.get(i) {
            // [CR 702.2c]
            Some(n) if *n > 0 && self.deathtouch && need.rank == 0 => 0,
            Some(n) => need.amount.saturating_sub(*n),
            None => need.amount,
        };
        let left: Vec<u32> = self.needs.iter().enumerate().map(left).collect();
        let required = |(i, need): (usize, &Need)| {
            left[i] > 0 && (need.owed || i < self.own && need.rank < reached)
        };
        let required: Vec<bool> = self.needs.iter().enumerate().map(required).collect();
        self.beyond(&left, required, by, 0, &mut vec![false; by.len()])
    }
    /// Decide for each from the `n`th on whether it goes beyond its blockers for the sake of a
    /// planeswalker. If so, those need lethal damage too. [CR 702.19c]
    fn beyond(
        &self,
        left: &[u32],
        required: Vec<bool>,
        by: &[Later],
        n: usize,
        goes: &mut Vec<bool>,
    ) -> bool {
        let Some(one) = by.get(n) else {
            let can =
                |j: usize, i: usize| by[j].to.contains(&i) && (self.needs[i].rank == 0 || goes[j]);
            let power = by.iter().map(|l| l.power).collect();
            let need = (0..left.len()).map(|i| if required[i] { left[i] } else { 0 }).collect();
            return self.touch(need, power, by, &can, 0);
        };
        let could = one.to.iter().any(|i| self.needs[*i].rank > 0 && required[*i]);
        goes[n] = false;
        if self.beyond(left, required.clone(), by, n + 1, goes) {
            return true;
        }
        if !could {
            return false;
        }
        let mut more = required;
        for i in &one.to {
            more[*i] |= self.needs[*i].rank == 0 && left[*i] > 0;
        }
        goes[n] = true;
        self.beyond(left, more, by, n + 1, goes)
    }
    /// Decide for each blocker from the `i`th on whether 1 damage from a creature with deathtouch
    /// deals with it. [CR 702.2c]
    fn touch(
        &self,
        mut need: Vec<u32>,
        power: Vec<u32>,
        by: &[Later],
        can: &dyn Fn(usize, usize) -> bool,
        i: usize,
    ) -> bool {
        if i == need.len() {
            return supply(&mut need, power, can);
        }
        // For the last 1 it makes no difference.
        if need[i] > 1 && self.needs[i].rank == 0 {
            for j in (0..by.len()).filter(|j| by[*j].deathtouch && power[*j] > 0 && can(*j, i)) {
                let (mut need, mut power) = (need.clone(), power.clone());
                need[i] = 0;
                power[j] -= 1;
                if self.touch(need, power, by, can, i + 1) {
                    return true;
                }
            }
        }
        self.touch(need, power, by, can, i + 1)
    }
}

/// Whether creatures with this much power can give each of these as much as it needs, where
/// `can(j, i)` says whether the `j`th can assign damage to the `i`th.
fn supply(need: &mut [u32], mut power: Vec<u32>, can: &dyn Fn(usize, usize) -> bool) -> bool {
    let mut gives = vec![vec![0; need.len()]; power.len()];
    for (i, need) in need.iter_mut().enumerate() {
        while *need > 0 {
            let n = give(i, *need, &mut power, &mut gives, can, &mut vec![]);
            if n == 0 {
                return false;
            }
            *need -= n;
        }
    }
    true
}
/// Give the `i`th up to `n`, if necessary by letting somebody else give others what they get now.
/// Returns how much it was.
fn give(
    i: usize,
    n: u32,
    power: &mut [u32],
    gives: &mut [Vec<u32>],
    can: &dyn Fn(usize, usize) -> bool,
    tried: &mut Vec<usize>,
) -> u32 {
    for j in 0..power.len() {
        if !can(j, i) || tried.contains(&j) {
            continue;
        }
        tried.push(j);
        if power[j] > 0 {
            let n = n.min(power[j]);
            power[j] -= n;
            gives[j][i] += n;
            return n;
        }
        for k in 0..gives[j].len() {
            if k == i || gives[j][k] == 0 {
                continue;
            }
            let n = give(k, n.min(gives[j][k]), power, gives, can, tried);
            if n > 0 {
                gives[j][k] -= n;
                gives[j][i] += n;
                return n;
            }
        }
    }
    0
}
