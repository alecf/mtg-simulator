//! Which creatures attack or block what: the choices there are, and which of them are
//! legal together (CR 508.1c, 508.1d, 509.1b, 509.1c).
//!
//! Restrictions must all be obeyed. Requirements needn't be, but as many of them as the
//! restrictions allow. That maximum is found by going through the pairs one by one. What
//! matters about those already decided is only how far each group restriction is used up
//! and which requirements have been met, so equal situations are followed only once.

use crate::types::{Entity, ObjId};
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;

/// A creature and what it attacks or blocks.
pub type Pair = (ObjId, Entity);

/// The possible attacks or blocks. Numbers are positions in `pairs`.
#[derive(Clone, PartialEq, Eq, Hash, Debug, Default, Serialize, Deserialize)]
pub struct Pairing {
    /// Those that are possible by themselves. All pairs of a creature are together.
    pub pairs: Vec<Pair>,
    /// Creatures that can be in this many pairs instead of one.
    pub several: Vec<(ObjId, u32)>,
    pub most: Vec<Most>,
    pub least: Vec<Least>,
    /// Requirements. Each is obeyed if any one of its pairs is chosen.
    pub wants: Vec<Vec<usize>>,
    /// How many requirements have to be obeyed.
    pub needed: u32,
    /// Those that a cost has to be paid for. Nobody has to choose them.
    pub costly: Vec<usize>,
}

/// At most `n` creatures can be in these pairs: "no more than one creature can attack".
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
pub struct Most {
    pub pairs: Vec<usize>,
    pub n: u32,
}

/// If any of the pairs `if_any` is chosen, at least `n` creatures have to be in the pairs
/// `of`: menace, "can't attack alone".
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
pub struct Least {
    pub if_any: Vec<usize>,
    pub of: Vec<usize>,
    pub n: u32,
}

/// What matters about the pairs already decided. It forgets what can't matter any more.
#[derive(Clone, PartialEq, Eq, PartialOrd, Ord)]
struct State {
    /// How many pairs the current creature is in.
    mine: u32,
    /// Creatures so far for each of `most`, and whether the current one is among them.
    most: Vec<(u32, bool)>,
    /// The same for each of `least`, and whether it applies.
    least: Vec<(u32, bool, bool)>,
    /// Which requirements have been met.
    met: Vec<bool>,
}

/// Follows what is possible from pair to pair.
struct Solver<'a> {
    of: &'a Pairing,
    /// For each pair, the capacity of its creature, and whether it is the last one of
    /// that creature.
    info: Vec<(u32, bool)>,
    /// For each of `most`, both lists of `least`, and `wants`: the last pair in it.
    last: [Vec<Option<usize>>; 4],
}

impl Pairing {
    /// Whether anything matters but each pair by itself.
    fn is_free(&self) -> bool {
        self.most.is_empty() && self.least.is_empty() && self.wants.is_empty()
    }

    fn capacity(&self, creature: ObjId) -> u32 {
        self.several.iter().find(|(c, _)| *c == creature).map_or(1, |(_, n)| *n)
    }

    /// Leave out restrictions and requirements that can't matter, and find out how many
    /// requirements have to be obeyed.
    pub(crate) fn settle(&mut self) {
        self.wants.retain(|w| !w.is_empty());
        self.most.retain(|m| m.pairs.len() > m.n as usize);
        self.least.retain(|l| !l.if_any.is_empty() && l.n > 0);
        self.needed = if self.wants.is_empty() {
            0
        } else if self.costly.is_empty() {
            self.most_wants()
        } else {
            let mut cheap = self.clone();
            cheap.most.push(Most { pairs: self.costly.clone(), n: 0 });
            cheap.most_wants()
        };
    }

    /// The highest number of requirements that can be obeyed.
    fn most_wants(&self) -> u32 {
        let s = Solver::new(self);
        s.best(0, s.start()).expect("doing nothing is legal")
    }

    /// Whether these pairs can be chosen, all of them and nothing else.
    pub fn check(&self, chosen: &[Pair]) -> Result<(), &'static str> {
        let at = |p: &Pair| self.pairs.iter().position(|x| x == p);
        let picked: Option<Vec<usize>> = chosen.iter().map(at).collect();
        let Some(mut picked) = picked else { return Err("that isn't possible") };
        picked.sort_unstable();
        if picked.windows(2).any(|w| w[0] == w[1]) {
            return Err("the same pair twice");
        }
        for same in picked.chunk_by(|a, b| self.pairs[*a].0 == self.pairs[*b].0) {
            if same.len() > self.capacity(self.pairs[same[0]].0) as usize {
                return Err("too much for one creature");
            }
        }
        let creatures = |of: &[usize]| {
            let mut v: Vec<_> =
                picked.iter().filter(|i| of.contains(i)).map(|i| self.pairs[*i].0).collect();
            v.dedup();
            v.len() as u32
        };
        if self.most.iter().any(|m| creatures(&m.pairs) > m.n) {
            return Err("too many creatures");
        }
        if self.least.iter().any(|l| creatures(&l.if_any) > 0 && creatures(&l.of) < l.n) {
            return Err("too few creatures");
        }
        let met = self.wants.iter().filter(|w| w.iter().any(|i| picked.contains(i))).count();
        if (met as u32) < self.needed { Err("more requirements can be obeyed") } else { Ok(()) }
    }

    /// Building an answer step by step: each step takes a pair, or is done with a
    /// creature (`None`). The steps there can be next, all of which lead to a legal
    /// answer, or nothing if it is complete.
    pub fn steps(&self, taken: &[Option<Pair>]) -> Vec<(ObjId, Option<Pair>)> {
        let s = Solver::new(self);
        // The first pair not decided yet, and what there is so far.
        let (mut next, mut state, mut met) = (0, s.start(), 0);
        for t in taken {
            let creature = self.pairs[next].0;
            let mut more = true;
            while more && self.pairs.get(next).is_some_and(|x| x.0 == creature) {
                let take = *t == Some(self.pairs[next]);
                met += s.decide(next, &mut state, take).expect("it was offered");
                next += 1;
                // If it can be in more, there is another step about it.
                more = !take || state.mine >= self.capacity(creature);
            }
        }
        let Some(&(creature, _)) = self.pairs.get(next) else { return vec![] };
        let mine = self.pairs[next..].iter().take_while(|p| p.0 == creature).count();
        let enough = |i, state, met| {
            self.is_free() || s.best(i, state).is_some_and(|b| met + b >= self.needed)
        };
        // Go through its pairs, skipping one after the other.
        let mut out = vec![];
        for (i, pair) in self.pairs.iter().enumerate().skip(next).take(mine) {
            let mut with = state.clone();
            if let Some(gained) = s.decide(i, &mut with, true)
                && enough(i + 1, with, met + gained)
            {
                out.push((creature, Some(*pair)));
            }
            let Some(gained) = s.decide(i, &mut state, false) else { return out };
            met += gained;
        }
        if enough(next + mine, state, met) {
            out.insert(0, (creature, None));
        }
        out
    }
}

impl<'a> Solver<'a> {
    fn new(of: &'a Pairing) -> Self {
        let info = |i: usize| {
            let c = of.pairs[i].0;
            (of.capacity(c), of.pairs.get(i + 1).is_none_or(|p| p.0 != c))
        };
        let last = |v: &Vec<usize>| v.iter().max().copied();
        Solver {
            info: (0..of.pairs.len()).map(info).collect(),
            last: [
                of.most.iter().map(|m| last(&m.pairs)).collect(),
                of.least.iter().map(|l| last(&l.if_any)).collect(),
                of.least.iter().map(|l| last(&l.of)).collect(),
                of.wants.iter().map(last).collect(),
            ],
            of,
        }
    }
    fn start(&self) -> State {
        State {
            mine: 0,
            most: vec![(0, false); self.of.most.len()],
            least: vec![(0, false, false); self.of.least.len()],
            met: vec![false; self.of.wants.len()],
        }
    }

    /// Take the `i`th pair or don't. Returns how many more requirements are met, or
    /// `None` if that can't be legal.
    fn decide(&self, i: usize, s: &mut State, take: bool) -> Option<u32> {
        let (capacity, ends) = self.info[i];
        let over = |last: Option<usize>| last.is_none_or(|l| l <= i);
        s.mine += u32::from(take);
        if s.mine > capacity {
            return None;
        }
        for (k, (n, mine)) in s.most.iter_mut().enumerate() {
            if take && !*mine && self.of.most[k].pairs.contains(&i) {
                (*n, *mine) = (*n + 1, true);
                if *n > self.of.most[k].n {
                    return None;
                }
            }
            if over(self.last[0][k]) {
                *n = 0;
            }
            *mine &= !ends;
        }
        for (k, (n, mine, applies)) in s.least.iter_mut().enumerate() {
            let l = &self.of.least[k];
            if take && !*mine && l.of.contains(&i) {
                (*n, *mine) = (l.n.min(*n + 1), true);
            }
            *applies |= take && l.if_any.contains(&i);
            if *applies && *n < l.n && over(self.last[2][k]) {
                return None;
            }
            if !*applies && over(self.last[1][k]) {
                *n = 0; // It never will.
            }
            *mine &= !ends;
        }
        let mut gained = 0;
        for (k, met) in s.met.iter_mut().enumerate() {
            if take && !*met && self.of.wants[k].contains(&i) {
                (gained, *met) = (gained + 1, true);
            }
            *met &= !over(self.last[3][k]);
        }
        if ends {
            s.mine = 0;
        }
        Some(gained)
    }

    /// The highest number of requirements that can still be met beginning with the `i`th
    /// pair, or `None` if there is no legal way to go on.
    fn best(&self, i: usize, s: State) -> Option<u32> {
        let mut all = BTreeMap::from([(s, 0)]);
        for i in i..self.info.len() {
            let mut next = BTreeMap::new();
            for (s, n) in all {
                for take in [false, true] {
                    let mut s = s.clone();
                    if let Some(gained) = self.decide(i, &mut s, take) {
                        let best = next.entry(s).or_insert(0);
                        *best = (n + gained).max(*best);
                    }
                }
            }
            all = next;
        }
        all.into_values().max()
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::rng::Rng;
    use std::collections::BTreeSet;

    fn c(i: usize) -> ObjId {
        ObjId(i as u32 + 1)
    }
    fn at(i: usize) -> Entity {
        ObjId(i as u32 + 100).into()
    }
    /// All ways to pick some of these.
    fn subsets(of: &[usize]) -> Vec<Vec<usize>> {
        let mut out = vec![vec![]];
        for i in of {
            let with: Vec<_> = out.iter().map(|v| [&v[..], &[*i]].concat()).collect();
            out.extend(with);
        }
        out
    }
    /// `n` creatures with the same `m` choices.
    fn grid(n: usize, m: usize) -> Pairing {
        let pairs = (0..n).flat_map(|i| (0..m).map(move |j| (c(i), at(j)))).collect();
        Pairing { pairs, ..Pairing::default() }
    }

    /// All answers that `steps` leads to.
    fn reached(p: &Pairing) -> Vec<Vec<Pair>> {
        let (mut out, mut todo) = (vec![], vec![vec![]]);
        while let Some(taken) = todo.pop() {
            let steps = p.steps(&taken);
            if steps.is_empty() {
                out.push(taken.iter().copied().flatten().collect());
            }
            for (_, s) in steps {
                todo.push([&taken[..], &[s]].concat());
            }
        }
        out
    }

    /// Everything that obeys the restrictions, with how many requirements it obeys, by
    /// trying all sets of pairs.
    fn all(p: &Pairing) -> Vec<(Vec<Pair>, u32)> {
        let lax = Pairing { needed: 0, ..p.clone() };
        let sets = subsets(&(0..p.pairs.len()).collect::<Vec<_>>());
        let sets = sets.into_iter().map(|v| {
            let met = p.wants.iter().filter(|w| w.iter().any(|i| v.contains(i))).count() as u32;
            (v.into_iter().map(|i| p.pairs[i]).collect::<Vec<_>>(), met)
        });
        sets.filter(|(v, _)| lax.check(v).is_ok()).collect()
    }

    // The same as trying everything. [CR 508.1c, 508.1d, 509.1b, 509.1c]
    #[test]
    fn agrees_with_trying_everything() {
        let mut rng = Rng::new(1, 1);
        let mut kinds = BTreeSet::new();
        for _ in 0..400 {
            let (n, m) = (1 + rng.below(4), 1 + rng.below(2));
            let mut p = grid(n, m);
            p.pairs.retain(|_| rng.below(5) > 0);
            let all_pairs = p.pairs.len();
            let mut some = |one_in: usize| -> Vec<usize> {
                (0..all_pairs).filter(|_| rng.below(one_in) == 0).collect()
            };
            p.most = vec![Most { pairs: some(1), n: 2 }, Most { pairs: some(2), n: 1 }];
            p.least = vec![
                Least { if_any: some(3), of: some(2), n: 2 },
                Least { if_any: some(3), of: some(1), n: 3 },
            ];
            p.wants = (0..4).map(|_| some(3)).collect();
            p.several = vec![(c(0), 2)];
            let keep = |rng: &mut Rng| rng.below(2) == 0;
            p.most.retain(|_| keep(&mut rng));
            p.least.retain(|_| keep(&mut rng));
            p.settle();
            let all = all(&p);
            let best = all.iter().map(|x| x.1).max().unwrap();
            assert_eq!(p.needed, best, "{p:?}");
            let legal: BTreeSet<_> = all.into_iter().filter(|x| x.1 == best).map(|x| x.0).collect();
            let found = reached(&p);
            let n = found.len();
            let found: BTreeSet<_> = found.into_iter().collect();
            assert_eq!(found.len(), n, "each once: {p:?}");
            assert_eq!(found, legal, "{p:?}");
            assert!(found.iter().all(|v| p.check(v).is_ok()));
            kinds.insert((best, found.len().min(5)));
        }
        assert!(kinds.len() > 10, "{kinds:?}");
    }

    // One "attacks if able", one without abilities, and only one can attack.
    // [CR 508.1d#1]
    #[test]
    fn only_the_one_that_has_to() {
        let mut p = grid(2, 1);
        p.most = vec![Most { pairs: vec![0, 1], n: 1 }];
        p.wants = vec![vec![0]];
        p.settle();
        assert_eq!(reached(&p), [vec![(c(0), at(0))]]);
    }

    // Nobody has to pay in order to attack, but they may. [CR 508.1d]
    #[test]
    fn costs_are_not_required() {
        let mut p = grid(2, 1);
        p.wants = vec![vec![0], vec![1]];
        p.costly = vec![0];
        p.settle();
        assert_eq!(p.needed, 1);
        assert_eq!(reached(&p).len(), 3, "either one or both");
    }

    #[test]
    fn many_creatures_are_no_problem() {
        let mut p = grid(60, 3);
        p.most = vec![Most { pairs: (0..180).collect(), n: 20 }];
        p.wants = (0..60).map(|i| (3 * i..3 * i + 3).collect()).collect();
        p.settle();
        assert_eq!(p.needed, 20);
        // Every one of six attackers has menace and has to be blocked.
        let mut p = grid(15, 6);
        let of = |j: usize| (0..15).map(|i| 6 * i + j).collect::<Vec<_>>();
        p.least = (0..6).map(|j| Least { if_any: of(j), of: of(j), n: 2 }).collect();
        p.wants = (0..6).map(of).collect();
        p.settle();
        assert_eq!(p.needed, 6);
        // One creature that can and must block any of 60.
        let mut p = grid(1, 60);
        p.several = vec![(c(0), 60)];
        p.wants = (0..60).map(|i| vec![i]).collect();
        p.settle();
        assert_eq!(p.needed, 60);
        assert_eq!(p.steps(&[]), [(c(0), Some((c(0), at(0))))]);
    }
}
