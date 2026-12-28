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
    pub wants: Vec<Want>,
    /// How many requirements have to be obeyed.
    pub needed: u32,
    /// Requirements that there are only if something is chosen.
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub ifs: Vec<If>,
    /// For each set of `ifs` that apply, as bits: how many of those requirements and `wants` have
    /// to be obeyed then.
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub needed_if: Vec<u32>,
    /// Those that a cost has to be paid for. Nobody has to choose them.
    pub costly: Vec<usize>,
}

/// A requirement. It is obeyed if at least `least`, and at most `most`, of these pairs are chosen.
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
pub struct Want {
    pub of: Vec<usize>,
    pub least: u32,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub most: Option<u32>,
}

/// Any one of these.
impl From<Vec<usize>> for Want {
    fn from(of: Vec<usize>) -> Want {
        Want { of, least: 1, most: None }
    }
}

impl Want {
    fn is_met_by(&self, n: u32) -> bool {
        n >= self.least && self.most.is_none_or(|most| n <= most)
    }
    /// More than this many make no difference.
    fn enough(&self) -> u32 {
        self.most.map_or(self.least, |most| self.least.max(most + 1))
    }
}

/// "If a creature attacks, all of them do if able." The requirements are there, and count, only
/// if any of the pairs `if_any` is chosen. [CR 508.1d]
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
pub struct If {
    pub if_any: Vec<usize>,
    pub wants: Vec<Want>,
}
/// Every set of `ifs` is looked at, so there can't be many. The last one stands for all that are
/// beyond that.
const MOST_IFS: usize = 6;
/// How many situations may have to be looked at for a whole answer, or a player would wait for
/// seconds. If there are more, requirements are left out, and only restrictions count.
const MOST_WORK: usize = 20_000_000;

/// At most `n` creatures can be in these pairs: "no more than one creature can attack".
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
pub struct Most {
    pub pairs: Vec<usize>,
    pub n: u32,
}

/// If any of the pairs `if_any` is chosen, at least `n` creatures have to be in the pairs
/// `of`: menace, "can't attack alone". It is so in any case if there is no `if_any`.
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
    /// How many pairs of each requirement there are.
    met: Vec<u32>,
}

/// Follows what is possible from pair to pair.
struct Solver<'a> {
    of: &'a Pairing,
    /// For each pair, the capacity of its creature, and whether it is the last one of
    /// that creature.
    info: Vec<(u32, bool)>,
    /// For each of `most`, both lists of `least`, and `wants`: the last pair in it.
    last: [Vec<Option<usize>>; 4],
    /// For each pair, which of `most`, `least` and `wants` it can make a difference to: those that
    /// have it in one of their lists. The others stay as they are.
    concerns: Vec<[Vec<usize>; 3]>,
    /// The same for the last pair of a creature: those that have any of its pairs.
    ending: BTreeMap<usize, [Vec<usize>; 3]>,
    /// Attackers that make no difference to each other, and so can change places: for each of
    /// them, which of `most`, `least` and `wants` are about it alone.
    alike: Vec<Vec<[Vec<usize>; 3]>>,
}

impl Pairing {
    /// Whether anything matters but each pair by itself.
    fn is_free(&self) -> bool {
        self.most.is_empty()
            && self.least.is_empty()
            && self.wants.is_empty()
            && self.ifs.is_empty()
    }

    fn capacity(&self, creature: ObjId) -> u32 {
        self.several.iter().find(|(c, _)| *c == creature).map_or(1, |(_, n)| *n)
    }

    /// If all that restricts anything is menace and the like, so that no pair counts for two of
    /// `least`: for each pair, which of them it is in.
    fn separate_groups(&self) -> Option<Vec<Option<usize>>> {
        let mut groups = vec![None; self.pairs.len()];
        for (k, l) in self.least.iter().enumerate() {
            for i in &l.of {
                if groups[*i].replace(k).is_some() {
                    return None;
                }
            }
        }
        let same =
            |l: &Least| l.if_any.iter().all(|i| l.of.contains(i)) && l.of.len() == l.if_any.len();
        (self.most.is_empty() && self.least.iter().all(same)).then_some(groups)
    }

    /// Which attackers (or what is attacked) are alike: the same creatures can be in a pair with
    /// them, and what is about any of them is about it alone or about all of them.
    fn alike(&self) -> Vec<Vec<[Vec<usize>; 3]>> {
        // What there is about one: its creatures, and each rule about it alone, with where it is.
        type About = (Vec<ObjId>, Vec<(u32, u32)>, Vec<(u32, u32)>, Vec<(u32, Option<u32>)>);
        let mut targets: Vec<Entity> = self.pairs.iter().map(|p| p.1).collect();
        targets.sort_unstable();
        targets.dedup();
        if targets.len() < 3 {
            return vec![];
        }
        let of = |t: Entity| (0..self.pairs.len()).filter(|i| self.pairs[*i].1 == t).collect();
        let whole: Vec<(Entity, Vec<usize>)> = targets.into_iter().map(|t| (t, of(t))).collect();
        // The one that these pairs are all the pairs of.
        let only = |v: &[usize]| {
            let mut v = v.to_vec();
            v.sort_unstable();
            whole.iter().position(|(_, all)| !v.is_empty() && *all == v)
        };
        let mut at: Vec<[Vec<usize>; 3]> = vec![<[Vec<usize>; 3]>::default(); whole.len()];
        let mut about: Vec<About> = whole
            .iter()
            .map(|(_, all)| {
                let creatures = all.iter().map(|i| self.pairs[*i].0).collect();
                (creatures, vec![], vec![], vec![])
            })
            .collect();
        // Those that some of a rule's pairs are with, but not all of theirs: each is like no other.
        let mut apart = std::collections::BTreeSet::new();
        for (k, m) in self.most.iter().enumerate() {
            let Some(t) = only(&m.pairs) else {
                if m.pairs.len() < self.pairs.len() {
                    apart.extend(m.pairs.iter().map(|i| self.pairs[*i].1));
                }
                continue;
            };
            at[t][0].push(k);
            about[t].1.push((m.n, 0));
        }
        for (k, l) in self.least.iter().enumerate() {
            let Some(t) = only(&l.of).filter(|t| only(&l.if_any) == Some(*t)) else {
                apart.extend(l.of.iter().chain(&l.if_any).map(|i| self.pairs[*i].1));
                continue;
            };
            at[t][1].push(k);
            about[t].2.push((l.n, 0));
        }
        let mut in_it = vec![false; self.pairs.len()];
        for (k, w) in self.wants.iter().enumerate() {
            let Some(t) = only(&w.of) else {
                // "This creature blocks if able" is about all attackers alike.
                w.of.iter().for_each(|i| in_it[*i] = true);
                let whole = w.of.iter().all(|i| {
                    let same = |j: &usize| self.pairs[*j].0 == self.pairs[*i].0;
                    (*i..in_it.len()).take_while(same).all(|j| in_it[j])
                        && (0..*i).rev().take_while(same).all(|j| in_it[j])
                });
                w.of.iter().for_each(|i| in_it[*i] = false);
                if !whole {
                    apart.extend(w.of.iter().map(|i| self.pairs[*i].1));
                }
                continue;
            };
            at[t][2].push(k);
            about[t].3.push((w.least, w.most));
        }
        let mut groups: Vec<(About, Vec<[Vec<usize>; 3]>)> = vec![];
        for ((what, at), (target, _)) in about.into_iter().zip(at).zip(&whole) {
            if at.iter().all(Vec::is_empty) || apart.contains(target) {
                continue;
            }
            match groups.iter_mut().find(|g| g.0 == what) {
                Some(g) => g.1.push(at),
                None => groups.push((what, vec![at])),
            }
        }
        groups.into_iter().map(|g| g.1).filter(|g| g.len() > 1).collect()
    }

    /// Leave out restrictions and requirements that can't matter, and find out how many
    /// requirements have to be obeyed.
    pub(crate) fn settle(&mut self) {
        let possible = |w: &Want| w.of.len() >= w.least as usize;
        self.wants.retain(possible);
        self.ifs.iter_mut().for_each(|x| x.wants.retain(possible));
        self.ifs.retain(|x| !x.if_any.is_empty() && !x.wants.is_empty());
        self.join_ifs();
        self.most.retain(|m| m.pairs.len() > m.n as usize);
        self.least.retain(|l| !l.if_any.is_empty() && l.n > 0);
        if self.takes_too_long() {
            self.wants.clear();
            self.ifs.clear();
        }
        let most_wants = |p: &Pairing| {
            if p.wants.is_empty() {
                return 0;
            }
            let mut cheap = p.clone();
            if !p.costly.is_empty() {
                cheap.most.push(Most { pairs: p.costly.clone(), n: 0 });
            }
            cheap.most_wants().expect("doing nothing is legal")
        };
        self.needed = most_wants(self);
        if self.ifs.is_empty() {
            return;
        }
        let sets = 0..1 << self.ifs.len();
        self.needed_if = sets.clone().map(|set| most_wants(&self.with_ifs(set))).collect();
        // If what a requirement asks for makes another go away, there may be no answer to all of
        // that. Then as many are obeyed as is possible at all.
        let legal = |p: &Pairing, set| {
            let case = p.case(set);
            case.most_wants().is_some_and(|n| n >= case.needed)
        };
        while !sets.clone().any(|set| legal(self, set)) {
            self.needed_if.iter_mut().for_each(|n| *n = n.saturating_sub(1));
        }
    }

    /// Whether there is too much to look at to find out how many requirements can be obeyed. That is
    /// done for each pair again as the answer is built.
    fn takes_too_long(&self) -> bool {
        let sets = 1 << self.ifs.len();
        (!self.wants.is_empty() || sets > 1)
            && (0..sets).any(|set| {
                let all = self.with_ifs(set);
                all.parts().iter().any(|creatures| {
                    let part = all.part(creatures);
                    let s = Solver::new(&part);
                    let most = MOST_WORK / sets / part.pairs.len();
                    s.best_within(0, s.start(), most).is_err()
                })
            })
    }

    /// Those with the same condition are one, and there are at most `MOST_IFS`.
    fn join_ifs(&mut self) {
        let mut all: Vec<If> = vec![];
        for x in self.ifs.drain(..) {
            let full = all.len() == MOST_IFS;
            if let Some(same) = all.iter_mut().find(|y| y.if_any == x.if_any) {
                same.wants.extend(x.wants);
            } else if let Some(last) = all.last_mut().filter(|_| full) {
                last.if_any.extend(x.if_any);
                last.if_any.sort_unstable();
                last.if_any.dedup();
                let new: Vec<_> = x.wants.into_iter().filter(|w| !last.wants.contains(w)).collect();
                last.wants.extend(new);
            } else {
                all.push(x);
            }
        }
        self.ifs = all;
    }

    /// The same if the requirements of this set of `ifs` were always there, and no others of them.
    fn with_ifs(&self, set: usize) -> Pairing {
        let mut p = Pairing { ifs: vec![], needed_if: vec![], ..self.clone() };
        for (k, x) in self.ifs.iter().enumerate() {
            if set >> k & 1 == 1 {
                p.wants.extend(x.wants.iter().cloned());
            }
        }
        p
    }

    /// What is left if exactly this set of `ifs` applies.
    fn case(&self, set: usize) -> Pairing {
        let mut p = self.with_ifs(set);
        p.needed = self.needed_if[set];
        for (k, x) in self.ifs.iter().enumerate() {
            let pairs = x.if_any.clone();
            if set >> k & 1 == 1 {
                p.least.push(Least { if_any: vec![], of: pairs, n: 1 });
            } else {
                p.most.push(Most { pairs, n: 0 });
            }
        }
        p
    }

    /// The highest number of requirements that can be obeyed, if there is a legal choice.
    fn most_wants(&self) -> Option<u32> {
        let best = |p: &Pairing| {
            let s = Solver::new(p);
            s.best(0, s.start())
        };
        match self.parts() {
            v if v.len() < 2 => best(self),
            v => v.iter().map(|creatures| best(&self.part(creatures))).sum(),
        }
    }

    /// The creatures, in groups that no restriction and no requirement is about several of. What some
    /// of them do makes no difference to the others.
    fn parts(&self) -> Vec<Vec<ObjId>> {
        let mut at: BTreeMap<ObjId, usize> = BTreeMap::new();
        for (c, _) in &self.pairs {
            let n = at.len();
            at.entry(*c).or_insert(n);
        }
        // For each, another one of its group, or itself.
        let mut with: Vec<usize> = (0..at.len()).collect();
        fn find(with: &[usize], mut i: usize) -> usize {
            while with[i] != i {
                i = with[i];
            }
            i
        }
        let mut join = |pairs: &mut dyn Iterator<Item = &usize>| {
            let mut first = None;
            for i in pairs {
                let i = find(&with, at[&self.pairs[*i].0]);
                let first = *first.get_or_insert(i);
                with[i] = find(&with, first);
            }
        };
        self.most.iter().for_each(|m| join(&mut m.pairs.iter()));
        self.least.iter().for_each(|l| join(&mut l.of.iter().chain(&l.if_any)));
        self.wants.iter().for_each(|w| join(&mut w.of.iter()));
        let mut parts: BTreeMap<usize, Vec<ObjId>> = BTreeMap::new();
        for (c, i) in &at {
            parts.entry(find(&with, *i)).or_default().push(*c);
        }
        parts.into_values().collect()
    }

    /// Only what there is about these creatures, one of the `parts`.
    fn part(&self, creatures: &[ObjId]) -> Pairing {
        let mine = |i: &usize| creatures.contains(&self.pairs[*i].0);
        let kept: Vec<usize> = (0..self.pairs.len()).filter(mine).collect();
        let new = |v: &[usize]| -> Vec<usize> {
            v.iter().filter_map(|i| kept.binary_search(i).ok()).collect()
        };
        let is_here = |v: &[usize]| v.first().is_some_and(mine);
        let most = self.most.iter().filter(|m| is_here(&m.pairs));
        let least = self.least.iter().filter(|l| is_here(&l.of) || is_here(&l.if_any));
        let wants = self.wants.iter().filter(|w| is_here(&w.of));
        Pairing {
            pairs: kept.iter().map(|i| self.pairs[*i]).collect(),
            several: self.several.clone(),
            most: most.map(|m| Most { pairs: new(&m.pairs), n: m.n }).collect(),
            least: least
                .map(|l| Least { if_any: new(&l.if_any), of: new(&l.of), n: l.n })
                .collect(),
            wants: wants.map(|w| Want { of: new(&w.of), ..w.clone() }).collect(),
            ..Pairing::default()
        }
    }

    /// If the next step is about a creature that isn't connected with all others: only what matters
    /// for it, and the steps that were about that. Together as many requirements have to be obeyed as
    /// in each part, unless a cost is paid to obey more in one of them.
    fn part_of_next(&self, taken: &[Option<Pair>]) -> Option<(Pairing, Vec<Option<Pair>>)> {
        if self.wants.is_empty() || !self.costly.is_empty() {
            return None;
        }
        let parts = self.parts();
        if parts.len() < 2 {
            return None;
        }
        let (mut next, mut whose) = (0, vec![]);
        let mut mine = 0;
        for t in taken {
            let creature = self.pairs[next].0;
            whose.push(creature);
            let all = self.pairs[next..].iter().take_while(|p| p.0 == creature).count();
            let at = t.and_then(|t| self.pairs[next..next + all].iter().position(|p| *p == t));
            next += at.map_or(all, |i| i + 1);
            mine = if at.is_some() { mine + 1 } else { 0 };
            if mine >= self.capacity(creature) {
                next += self.pairs[next..].iter().take_while(|p| p.0 == creature).count();
            }
            if self.pairs.get(next).is_none_or(|p| p.0 != creature) {
                mine = 0;
            }
        }
        let creature = self.pairs.get(next)?.0;
        let creatures = parts.into_iter().find(|v| v.contains(&creature))?;
        let mut part = self.part(&creatures);
        part.needed = part.most_wants().expect("doing nothing is legal");
        let about = taken.iter().zip(whose).filter(|(_, c)| creatures.contains(c));
        Some((part, about.map(|(t, _)| *t).collect()))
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
        let applies = |l: &Least| l.if_any.is_empty() || creatures(&l.if_any) > 0;
        if self.least.iter().any(|l| applies(l) && creatures(&l.of) < l.n) {
            return Err("too few creatures");
        }
        let mut set = 0;
        for (k, x) in self.ifs.iter().enumerate() {
            set |= usize::from(x.if_any.iter().any(|i| picked.contains(i))) << k;
        }
        let now = self.ifs.iter().enumerate().filter(|(k, _)| set >> k & 1 == 1);
        let wants = self.wants.iter().chain(now.flat_map(|(_, x)| &x.wants));
        let count = |w: &Want| w.of.iter().filter(|i| picked.contains(i)).count() as u32;
        let met = wants.filter(|w| w.is_met_by(count(w))).count() as u32;
        let needed = self.needed_if.get(set).unwrap_or(&self.needed);
        if met < *needed { Err("more requirements can be obeyed") } else { Ok(()) }
    }

    /// Building an answer step by step: each step takes a pair, or is done with a
    /// creature (`None`). The steps there can be next, all of which lead to a legal
    /// answer, or nothing if it is complete.
    pub fn steps(&self, taken: &[Option<Pair>]) -> Vec<(ObjId, Option<Pair>)> {
        if self.ifs.is_empty() {
            let steps = match self.part_of_next(taken) {
                Some((part, taken)) => part.steps_of_one(&taken),
                None => self.steps_of_one(taken),
            };
            return steps.expect("it was offered");
        }
        let cases = (0..1 << self.ifs.len()).filter_map(|set| self.case(set).steps_of_one(taken));
        let mut out: Vec<_> = cases.flatten().collect();
        let at = |x: &(ObjId, Option<Pair>)| {
            x.1.map(|p| self.pairs.iter().position(|q| *q == p).expect("one of them"))
        };
        out.sort_by_key(at);
        out.dedup();
        out
    }
    /// The same without `ifs`. Nothing if these can't have been taken.
    fn steps_of_one(&self, taken: &[Option<Pair>]) -> Option<Vec<(ObjId, Option<Pair>)>> {
        let s = Solver::new(self);
        let groups = self.separate_groups();
        // The first pair not decided yet, and what there is so far.
        let (mut next, mut state, mut met) = (0, s.start(), 0);
        for t in taken {
            let creature = self.pairs[next].0;
            let mut more = true;
            while more && self.pairs.get(next).is_some_and(|x| x.0 == creature) {
                let take = *t == Some(self.pairs[next]);
                met += s.decide(next, &mut state, take)?;
                next += 1;
                // If it can be in more, there is another step about it.
                more = !take || state.mine >= self.capacity(creature);
            }
        }
        let Some(&(creature, _)) = self.pairs.get(next) else { return Some(vec![]) };
        let mine = self.pairs[next..].iter().take_while(|p| p.0 == creature).count();
        let enough = |i, state, met| match &groups {
            _ if self.is_free() => true,
            Some(groups) if met >= self.needed => s.can_complete(i, &state, groups),
            _ => s.best(i, state).is_some_and(|b| met + b >= self.needed),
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
            let Some(gained) = s.decide(i, &mut state, false) else { return Some(out) };
            met += gained;
        }
        if enough(next + mine, state, met) {
            out.insert(0, (creature, None));
        }
        Some(out)
    }
}

impl<'a> Solver<'a> {
    fn new(of: &'a Pairing) -> Self {
        let info = |i: usize| {
            let c = of.pairs[i].0;
            (of.capacity(c), of.pairs.get(i + 1).is_none_or(|p| p.0 != c))
        };
        let last = |v: &Vec<usize>| v.iter().max().copied();
        let mut concerns = vec![<[Vec<usize>; 3]>::default(); of.pairs.len()];
        let mut add = |kind: usize, k: usize, pairs: &mut dyn Iterator<Item = usize>| {
            for i in pairs {
                if concerns[i][kind].last() != Some(&k) {
                    concerns[i][kind].push(k);
                }
            }
        };
        // What is about nothing is looked at once.
        let first = |v: &[usize]| (v.is_empty() && !of.pairs.is_empty()).then_some(0);
        for (k, m) in of.most.iter().enumerate() {
            add(0, k, &mut m.pairs.iter().copied());
        }
        for (k, l) in of.least.iter().enumerate() {
            add(1, k, &mut l.of.iter().chain(&l.if_any).copied().chain(first(&l.of)));
        }
        for (k, w) in of.wants.iter().enumerate() {
            add(2, k, &mut w.of.iter().copied());
        }
        let info: Vec<_> = (0..of.pairs.len()).map(info).collect();
        let mut ending = BTreeMap::new();
        let mut mine = <[Vec<usize>; 3]>::default();
        for (i, all) in concerns.iter().enumerate() {
            mine.iter_mut().zip(all).for_each(|(mine, all)| mine.extend(all));
            if info[i].1 {
                for v in &mut mine {
                    v.sort_unstable();
                    v.dedup();
                }
                ending.insert(i, std::mem::take(&mut mine));
            }
        }
        Solver {
            info,
            concerns,
            ending,
            last: [
                of.most.iter().map(|m| last(&m.pairs)).collect(),
                of.least.iter().map(|l| last(&l.if_any)).collect(),
                of.least.iter().map(|l| last(&l.of)).collect(),
                of.wants.iter().map(|w| last(&w.of)).collect(),
            ],
            alike: of.alike(),
            of,
        }
    }
    fn start(&self) -> State {
        State {
            mine: 0,
            most: vec![(0, false); self.of.most.len()],
            least: self.of.least.iter().map(|l| (0, false, l.if_any.is_empty())).collect(),
            met: vec![0; self.of.wants.len()],
        }
    }

    /// Take the `i`th pair or don't. Returns how many more requirements are met, or
    /// `None` if that can't be legal.
    fn decide(&self, i: usize, s: &mut State, take: bool) -> Option<u32> {
        let (capacity, ends) = self.info[i];
        let over = |last: Option<usize>| last.is_none_or(|l| l <= i);
        let [most, least, wants] = &self.concerns[i];
        s.mine += u32::from(take);
        if s.mine > capacity {
            return None;
        }
        for &k in most {
            let (n, mine) = &mut s.most[k];
            if take && !*mine && self.of.most[k].pairs.contains(&i) {
                (*n, *mine) = (*n + 1, true);
                if *n > self.of.most[k].n {
                    return None;
                }
            }
            if over(self.last[0][k]) {
                *n = 0;
            }
        }
        for &k in least {
            let (n, mine, applies) = &mut s.least[k];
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
        }
        let mut gained = 0;
        for &k in wants {
            let met = &mut s.met[k];
            let w = &self.of.wants[k];
            let before = *met;
            if take && w.of.contains(&i) {
                *met = w.enough().min(*met + 1);
            }
            if over(self.last[3][k]) {
                // It is known now. One that can't be lost again counts at once.
                let counts = if w.most.is_some() {
                    self.last[3][k] == Some(i) && w.is_met_by(*met)
                } else {
                    before < w.least && *met >= w.least
                };
                gained += u32::from(counts);
                *met = 0;
            } else if w.most.is_none() && before < w.least && *met >= w.least {
                gained += 1;
            }
        }
        if ends {
            s.mine = 0;
            let [most, least, _] = &self.ending[&i];
            most.iter().for_each(|k| s.most[*k].1 = false);
            least.iter().for_each(|k| s.least[*k].1 = false);
        }
        Some(gained)
    }

    /// Of all that differ only in which of several attackers that are alike is blocked by whom,
    /// one stands for all.
    fn in_order(&self, s: &mut State) {
        for group in &self.alike {
            let get = |[most, least, wants]: &[Vec<usize>; 3]| {
                (
                    most.iter().map(|k| s.most[*k]).collect::<Vec<_>>(),
                    least.iter().map(|k| s.least[*k]).collect::<Vec<_>>(),
                    wants.iter().map(|k| s.met[*k]).collect::<Vec<_>>(),
                )
            };
            let mut all: Vec<_> = group.iter().map(get).collect();
            all.sort_unstable();
            for ([most, least, wants], (a, b, c)) in group.iter().zip(all) {
                most.iter().zip(a).for_each(|(k, x)| s.most[*k] = x);
                least.iter().zip(b).for_each(|(k, x)| s.least[*k] = x);
                wants.iter().zip(c).for_each(|(k, x)| s.met[*k] = x);
            }
        }
    }

    /// Whether what is missing for each of these `groups` can be found among the pairs from the
    /// `i`th on. Following every possibility takes far too long if there are many of both.
    fn can_complete(&self, i: usize, s: &State, groups: &[Option<usize>]) -> bool {
        if s.least.iter().zip(&self.of.least).all(|((n, _, applies), l)| !applies || *n >= l.n) {
            return true;
        }
        // For each creature, how many more pairs it can be in, and the groups of those.
        let mut left: Vec<(u32, Vec<usize>)> = vec![];
        for (j, pair) in self.of.pairs.iter().enumerate().skip(i) {
            if j == i || self.of.pairs[j - 1].0 != pair.0 {
                left.push((self.info[j].0, vec![]));
            }
            // The one that was being decided about may be in some already.
            let now = left.len() == 1;
            if let Some(k) = groups[j].filter(|k| !(now && s.least[*k].1)) {
                let in_it = &mut left.last_mut().expect("there is one").1;
                if !in_it.contains(&k) {
                    in_it.push(k);
                }
            }
        }
        if let Some(first) = left.first_mut() {
            first.0 = first.0.saturating_sub(s.mine);
        }
        let mut used = vec![vec![]; left.len()];
        s.least.iter().zip(&self.of.least).enumerate().all(|(k, ((n, _, applies), l))| {
            let missing = if *applies { l.n.saturating_sub(*n) } else { 0 };
            (0..missing).all(|_| find_one(k, &left, &mut used, &mut vec![false; left.len()]))
        })
    }

    /// The highest number of requirements that can still be met beginning with the `i`th
    /// pair, or `None` if there is no legal way to go on.
    fn best(&self, i: usize, s: State) -> Option<u32> {
        self.best_within(i, s, usize::MAX).expect("there is no limit")
    }
    /// The same if no more than so many situations have to be looked at.
    fn best_within(&self, i: usize, s: State, most: usize) -> Result<Option<u32>, TooMany> {
        let mut all = BTreeMap::from([(s, 0)]);
        let mut left = most;
        for i in i..self.info.len() {
            left = left.checked_sub(all.len()).ok_or(TooMany)?;
            let mut next = BTreeMap::new();
            for (s, n) in all {
                for take in [false, true] {
                    let mut s = s.clone();
                    if let Some(gained) = self.decide(i, &mut s, take) {
                        if self.info[i].1 {
                            self.in_order(&mut s);
                        }
                        let best = next.entry(s).or_insert(0);
                        *best = (n + gained).max(*best);
                    }
                }
            }
            all = next;
        }
        Ok(all.into_values().max())
    }
}
#[derive(Debug)]
struct TooMany;

/// One more creature for a group. Others may have to change to another group for that.
fn find_one(
    group: usize,
    left: &[(u32, Vec<usize>)],
    used: &mut [Vec<usize>],
    seen: &mut [bool],
) -> bool {
    for (c, (capacity, can)) in left.iter().enumerate() {
        if seen[c] || !can.contains(&group) || used[c].contains(&group) || *capacity == 0 {
            continue;
        }
        seen[c] = true;
        if used[c].len() < *capacity as usize {
            used[c].push(group);
            return true;
        }
        for at in 0..used[c].len() {
            if find_one(used[c][at], left, used, seen) {
                used[c][at] = group;
                return true;
            }
        }
    }
    false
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
            let count =
                |w: &&Want| w.is_met_by(w.of.iter().filter(|i| v.contains(i)).count() as u32);
            let met = p.wants.iter().filter(count).count() as u32;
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
            p.wants = (0..4).map(|_| some(3).into()).collect();
            p.wants[1].least = 2;
            p.wants[2].most = Some(1);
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

    // With menace and a requirement for each creature. [CR 509.1c]
    #[test]
    fn a_limit_for_large_boards() {
        for (n, limited) in [(8, false), (60, true)] {
            let mut p = grid(n, n);
            let of = |f: &dyn Fn(usize) -> bool| (0..n * n).filter(|i| f(*i)).collect::<Vec<_>>();
            for j in 0..n {
                let on = of(&|i| i % n == j);
                p.least.push(Least { if_any: on.clone(), of: on, n: 2 });
                p.wants.push(of(&|i| i / n == j).into());
            }
            p.settle();
            assert_eq!(p.needed, if limited { 0 } else { n as u32 });
            assert_eq!(p.wants.is_empty(), limited);
            assert_eq!(p.least.len(), n);
        }
    }

    // The same if there is nothing but menace, for which there is a shorter way. [CR 509.1b, 702.111b]
    #[test]
    fn menace_agrees_with_trying_everything() {
        let mut rng = Rng::new(2, 1);
        for _ in 0..400 {
            let (n, m) = (1 + rng.below(4), 1 + rng.below(3));
            let mut p = grid(n, m);
            p.pairs.retain(|_| rng.below(5) > 0);
            for j in 0..m {
                let of: Vec<_> = (0..p.pairs.len()).filter(|i| p.pairs[*i].1 == at(j)).collect();
                let need = rng.below(4) as u32;
                p.least.push(Least { if_any: of.clone(), of: of.clone(), n: need });
                if rng.below(4) == 0 {
                    p.wants.push(of.into());
                }
            }
            p.several = vec![(c(0), 2), (c(1), 1 + rng.below(3) as u32)];
            p.settle();
            assert!(p.separate_groups().is_some());
            let all = all(&p);
            let best = all.iter().map(|x| x.1).max().unwrap();
            let legal: BTreeSet<_> = all.into_iter().filter(|x| x.1 == best).map(|x| x.0).collect();
            let found = reached(&p);
            assert_eq!(found.len(), legal.len(), "each once: {p:?}");
            assert_eq!(found.into_iter().collect::<BTreeSet<_>>(), legal, "{p:?}");
        }
    }

    // "Must be blocked by exactly one if able", some by one, and some by two of them; all attackers
    // of a kind are alike. [CR 509.1c]
    #[test]
    fn attackers_that_are_alike_agree_with_trying_everything() {
        let mut rng = Rng::new(3, 1);
        let mut alike = 0;
        for _ in 0..300 {
            let (n, m) = (1 + rng.below(3), 3 + rng.below(2));
            let mut p = grid(n, m);
            if rng.below(3) == 0 {
                p.pairs.retain(|_| rng.below(6) > 0);
            }
            let kinds = [(1, Some(1)), (1, None), (2, None), (2, Some(2))];
            for j in 0..m {
                let of: Vec<_> = (0..p.pairs.len()).filter(|i| p.pairs[*i].1 == at(j)).collect();
                let (least, most) = kinds[rng.below(2) + rng.below(3)];
                p.wants.push(Want { of: of.clone(), least, most });
                if rng.below(3) == 0 {
                    p.least.push(Least { if_any: of.clone(), of, n: 2 });
                }
            }
            for i in 0..n {
                let of: Vec<_> = (0..p.pairs.len()).filter(|k| p.pairs[*k].0 == c(i)).collect();
                match rng.below(4) {
                    0 => p.wants.push(of.into()),
                    // "All creatures able to block this do so."
                    1 => p.wants.push(of[..of.len().min(1)].to_vec().into()),
                    _ => {}
                }
            }
            p.several = vec![(c(0), 1 + rng.below(3) as u32)];
            p.settle();
            alike += usize::from(!p.alike().is_empty());
            let all = all(&p);
            let best = all.iter().map(|x| x.1).max().unwrap();
            assert_eq!(p.needed, best, "{p:?}");
            let legal: BTreeSet<_> = all.into_iter().filter(|x| x.1 == best).map(|x| x.0).collect();
            assert_eq!(reached(&p).into_iter().collect::<BTreeSet<_>>(), legal, "{p:?}");
        }
        assert!(alike > 100, "{alike}");
    }

    // A requirement with a condition counts if that is so in this declaration. [CR 508.1d]
    #[test]
    fn conditions_agree_with_trying_everything() {
        let mut rng = Rng::new(4, 1);
        for _ in 0..300 {
            let (n, m) = (1 + rng.below(4), 1 + rng.below(2));
            let mut p = grid(n, m);
            let all_pairs = p.pairs.len();
            let mut some = |one_in: usize| -> Vec<usize> {
                (0..all_pairs).filter(|_| rng.below(one_in) == 0).collect()
            };
            p.wants = vec![some(4).into()];
            p.ifs = (0..2)
                .map(|_| If { if_any: some(3), wants: vec![some(3).into(), some(2).into()] })
                .collect();
            p.most = vec![Most { pairs: some(2), n: 1 }];
            p.settle();
            let sets = subsets(&(0..all_pairs).collect::<Vec<_>>());
            let free =
                Pairing { most: p.most.clone(), pairs: p.pairs.clone(), ..Pairing::default() };
            let named = |v: &Vec<usize>| v.iter().map(|i| p.pairs[*i]).collect::<Vec<_>>();
            let sets: Vec<_> = sets.into_iter().filter(|v| free.check(&named(v)).is_ok()).collect();
            let any = |v: &[usize], of: &[usize]| of.iter().any(|i| v.contains(i));
            // How many of those that count for `v` are obeyed by `w`.
            let obeyed = |v: &Vec<usize>, w: &Vec<usize>| {
                let ifs = p.ifs.iter().filter(|x| any(v, &x.if_any)).flat_map(|x| &x.wants);
                p.wants.iter().chain(ifs).filter(|x| any(w, &x.of)).count()
            };
            let legal = sets.iter().filter(|v| {
                let most = sets.iter().map(|w| obeyed(v, w)).max().unwrap();
                obeyed(v, v) == most
            });
            let legal: BTreeSet<_> = legal.map(named).collect();
            let found = reached(&p);
            assert!(!found.is_empty() && found.iter().all(|v| p.check(v).is_ok()), "{p:?}");
            if !legal.is_empty() {
                assert_eq!(found.len(), legal.len(), "each once: {p:?}");
                assert_eq!(found.into_iter().collect::<BTreeSet<_>>(), legal, "{p:?}");
            }
        }
    }

    // One "attacks if able", one without abilities, and only one can attack.
    // [CR 508.1d#1]
    #[test]
    fn only_the_one_that_has_to() {
        let mut p = grid(2, 1);
        p.most = vec![Most { pairs: vec![0, 1], n: 1 }];
        p.wants = vec![vec![0].into()];
        p.settle();
        assert_eq!(reached(&p), [vec![(c(0), at(0))]]);
    }

    // Nobody has to pay in order to attack, but they may. [CR 508.1d]
    #[test]
    fn costs_are_not_required() {
        let mut p = grid(2, 1);
        p.wants = vec![vec![0].into(), vec![1].into()];
        p.costly = vec![0];
        p.settle();
        assert_eq!(p.needed, 1);
        assert_eq!(reached(&p).len(), 3, "either one or both");
    }

    #[test]
    fn many_creatures_are_no_problem() {
        let mut p = grid(60, 3);
        p.most = vec![Most { pairs: (0..180).collect(), n: 20 }];
        p.wants = (0..60).map(|i| (3 * i..3 * i + 3).collect::<Vec<_>>().into()).collect();
        p.settle();
        assert_eq!(p.needed, 20);
        // Every one of six attackers has menace and has to be blocked.
        let mut p = grid(15, 6);
        let of = |j: usize| (0..15).map(|i| 6 * i + j).collect::<Vec<_>>();
        p.least = (0..6).map(|j| Least { if_any: of(j), of: of(j), n: 2 }).collect();
        p.wants = (0..6).map(|j| of(j).into()).collect();
        p.settle();
        assert_eq!(p.needed, 6);
        // 30 attackers with menace and 30 blockers. This went through 3 to the power of 30 cases.
        let mut p = grid(30, 30);
        let of = |j: usize| (0..30).map(|i| 30 * i + j).collect::<Vec<_>>();
        p.least = (0..30).map(|j| Least { if_any: of(j), of: of(j), n: 2 }).collect();
        p.settle();
        let blocks = |n: usize| (0..n).map(|i| Some((c(i), at(i / 2)))).collect::<Vec<_>>();
        assert_eq!(p.steps(&blocks(15)).len(), 31);
        assert_eq!(p.steps(&blocks(29)), [(c(29), Some((c(29), at(14))))], "the second one");
        // Twelve that must be blocked by exactly one of eleven each.
        let mut p = grid(11, 12);
        let of = |j: usize| (0..11).map(|i| 12 * i + j).collect::<Vec<_>>();
        p.wants = (0..12).map(|j| Want { of: of(j), least: 1, most: Some(1) }).collect();
        p.settle();
        assert_eq!(p.needed, 11);
        assert_eq!(p.steps(&[]).len(), 12, "it has to block one of them");
        // One creature that can and must block any of 60.
        let mut p = grid(1, 60);
        p.several = vec![(c(0), 60)];
        p.wants = (0..60).map(|i| vec![i].into()).collect();
        p.settle();
        assert_eq!(p.needed, 60);
        assert_eq!(p.steps(&[]), [(c(0), Some((c(0), at(0))))]);
    }
}
