//! Choices that depend on each other: modes (CR 700.2) and things that have to be like something
//! together, such as cards with different names.

use crate::{
    announce::Announce,
    bounds::Capped,
    card::{Body, Cmp, Filter, Fresh, Modes, Stat, Together},
    eval::Scope,
    state::Game,
    types::{Color, Entity, ObjId, PlayerId, Subtype, SubtypeKind},
};
use std::{
    collections::{BTreeMap, BTreeSet},
    sync::Arc,
};

impl Game {
    // ---- Modes ----

    /// How many modes are chosen: at least and at most. [CR 601.2b, 603.3c, 700.2]
    pub(crate) fn how_many_modes(&self, m: &Modes, s: &Scope) -> (u32, u32) {
        if let Some(other) = m.if_so.as_ref().filter(|o| self.holds(&o.cond, s)) {
            return (other.min, other.max);
        }
        match &m.number {
            Some((min, max)) => (self.count(min, s) as u32, self.count(max, s) as u32),
            None => (m.min, m.max),
        }
    }
    /// Whether this mode has been chosen before, if that matters, by the same ability of the same
    /// object. [CR 400.7, 700.2]
    pub(crate) fn is_used_mode(&self, m: &Modes, i: usize, s: &Scope) -> bool {
        let (Some(fresh), Some(this)) = (m.fresh, s.this) else { return false };
        self.obj(s.source).modes_chosen.iter().any(|(by, mode, turn)| {
            (*by, *mode) == (this, i) && (fresh == Fresh::Ever || *turn == self.turn.number)
        })
    }
    pub(crate) fn note_modes(&mut self, m: &Modes, chosen: &[usize], s: &Scope) {
        let (Some(_), Some(this)) = (m.fresh, s.this) else { return };
        let turn = self.turn.number;
        let o = self.objects.get_mut(s.source);
        for i in chosen {
            o.modes_chosen.retain(|(by, mode, _)| (*by, *mode) != (this, *i));
            o.modes_chosen.push((this, *i, turn));
        }
    }
    /// Whether each of these modes can have a player of its own as a target, if it targets one.
    /// [CR 601.2c, 700.2c]
    pub(crate) fn can_spread(
        &self,
        modes: &[&Body],
        taken: &[PlayerId],
        s: &Scope,
        not: Option<ObjId>,
    ) -> bool {
        let Some((first, rest)) = modes.split_first() else { return true };
        let own = s.clone().for_body(first);
        let players = first.targets.iter().filter(|t| self.count(&t.min, &own) > 0);
        let players = players.map(|t| {
            let all = self.possible_targets(t, &own, not).into_iter();
            all.filter_map(Entity::player).collect::<Vec<_>>()
        });
        let Some(from) = players.into_iter().find(|v| !v.is_empty()) else {
            return self.can_spread(rest, taken, s, not);
        };
        from.into_iter().filter(|p| !taken.contains(p)).any(|p| {
            let taken = [taken, &[p]].concat();
            self.can_spread(rest, &taken, s, not)
        })
    }
    /// Those of these that can be a target of this mode if each mode has to target another player.
    pub(crate) fn spread_out(
        &self,
        f: &Announce,
        obj: ObjId,
        p: usize,
        from: &mut Vec<Entity>,
        s: &Scope,
    ) {
        let modal = self.modal(obj);
        if !modal.is_some_and(|b| b.modes.as_ref().is_some_and(|m| m.other_players)) {
            return;
        }
        let parts = &f.announced.parts;
        let before = parts[..p].iter().flat_map(|part| part.targets.iter().flatten());
        let taken: Vec<_> = before.filter_map(|e| e.player()).collect();
        let later: Vec<Arc<Body>> = parts[p + 1..].iter().map(|part| part.body.clone()).collect();
        let later: Vec<&Body> = later.iter().map(|b| &**b).collect();
        from.retain(|e| {
            e.player().is_none_or(|q| {
                !taken.contains(&q)
                    && self.can_spread(&later, &[&taken[..], &[q]].concat(), s, Some(obj))
            })
        });
    }

    // ---- Several things together ----

    /// How many symbols of this kind are in its mana cost. [CR 107.4]
    pub(crate) fn symbols(&self, o: ObjId, kind: Color) -> i32 {
        let kinds = crate::types::EnumSet::of(&[kind]);
        self.chars(o).mana_cost.as_ref().map_or(0, |c| c.symbols_of(kinds) as i32)
    }
    fn stat_of(&self, stat: Stat, e: Entity) -> Option<i32> {
        match (stat, e) {
            (Stat::Life, Entity::Player(p)) => Some(self.player(p).life),
            (Stat::Speed, Entity::Player(p)) => Some(self.player(p).speed.unwrap_or(0) as i32),
            (Stat::Power, Entity::Object(o)) => self.chars(o).power,
            (Stat::Toughness, Entity::Object(o)) => self.chars(o).toughness,
            (Stat::ManaValue, Entity::Object(o)) => Some(self.mana_value(o)),
            (Stat::Symbols(kind), Entity::Object(o)) => Some(self.symbols(o, kind)),
            _ => None,
        }
    }
    /// Whether these are like that together.
    pub(crate) fn go_together(&self, all: &[Entity], rules: &[Together], s: &Scope) -> bool {
        let objects: Vec<ObjId> = all.iter().filter_map(|e| e.object()).collect();
        let whose = |o: &ObjId| {
            let o = self.obj(*o);
            o.controller.unwrap_or(o.owner)
        };
        fn differ<T: Ord>(all: impl IntoIterator<Item = T>, n: usize) -> bool {
            all.into_iter().collect::<BTreeSet<_>>().len() == n
        }
        let subtypes = |kind: SubtypeKind| {
            let of = |o: &ObjId| {
                let all = self.chars(*o).subtypes.iter().copied();
                all.filter(|t| t.kind() == kind).collect::<BTreeSet<Subtype>>()
            };
            share(objects.iter().map(of))
        };
        rules.iter().all(|r| match r {
            // [CR 201.2b]
            Together::DifferentNames => {
                let names = |o: &ObjId| self.chars(*o).names().collect::<Vec<_>>();
                let each: Vec<_> = objects.iter().map(names).collect();
                let apart = |i: usize| {
                    each[..i].iter().all(|other| other.iter().all(|n| !each[i].contains(n)))
                };
                each.len() == 1 && !each[0].is_empty()
                    || (0..each.len()).all(|i| !each[i].is_empty() && apart(i))
            }
            // [CR 201.2a]
            Together::SameName => {
                let names = |o: &ObjId| self.chars(*o).names().collect();
                share(objects.iter().map(names))
            }
            Together::DifferentPlayers => differ(objects.iter().map(whose), objects.len()),
            Together::SamePlayer => objects.is_empty() || differ(objects.iter().map(whose), 1),
            Together::Different(stat) => {
                let each: Vec<_> = all.iter().filter_map(|e| self.stat_of(*stat, *e)).collect();
                each.len() == all.len() && differ(each, all.len())
            }
            Together::Same(stat) => {
                let each: Vec<_> = all.iter().filter_map(|e| self.stat_of(*stat, *e)).collect();
                each.len() == all.len() && (all.is_empty() || differ(each, 1))
            }
            Together::Total(stat, cmp, n) => {
                let total: i32 = all.iter().filter_map(|e| self.stat_of(*stat, *e)).capped_sum();
                debug_assert!(matches!(cmp, Cmp::Le | Cmp::Lt), "more can't make it right again");
                cmp.holds(total, self.value(n, s, None))
            }
            Together::ShareCreatureType => subtypes(SubtypeKind::Creature),
            Together::ShareLandType => subtypes(SubtypeKind::Land),
            Together::ShareCardType => {
                share(objects.iter().map(|o| self.chars(*o).types.iter().collect()))
            }
            Together::ShareColor => {
                share(objects.iter().map(|o| self.chars(*o).colors.iter().collect()))
            }
            Together::OneEach(kinds) => self.one_each(all, kinds, s),
        })
    }
    fn one_each(&self, all: &[Entity], kinds: &[Vec<Filter>], s: &Scope) -> bool {
        let Some((first, rest)) = all.split_first() else { return true };
        (0..kinds.len()).any(|i| {
            self.has_qualities(*first, &kinds[i], s) && {
                let mut others = kinds.to_vec();
                others.remove(i);
                self.one_each(rest, &others, s)
            }
        })
    }
    /// These and others with which there are at least `min`, or none if there can't be so many.
    pub(crate) fn complete(
        &self,
        now: &[Entity],
        from: &[Entity],
        min: usize,
        rules: &[Together],
        s: &Scope,
    ) -> Option<Vec<Entity>> {
        if now.len() + from.len() < min || !self.go_together(now, rules, s) {
            return None;
        }
        if now.len() >= min {
            return Some(now.to_vec());
        }
        let mut tries = (0..from.len()).filter(|i| !now.contains(&from[*i])).map(|i| {
            let now = [now, &[from[i]]].concat();
            self.complete(&now, &from[i + 1..], min, rules, s)
        });
        // Usually the first will do. If not, perhaps nothing can, and there are too many
        // combinations to go through all of them.
        if let Some(found) = tries.next().flatten() {
            return Some(found);
        }
        let mut left = from.to_vec();
        left.retain(|e| !now.contains(e) && self.go_together(&[now, &[*e]].concat(), rules, s));
        let enough = |r: &Together| now.len() + self.how_many_fit(now, &left, r, s) >= min;
        rules.iter().all(enough).then(|| tries.flatten().next()).flatten()
    }
    /// No more than this many of `left` can be chosen as well as `now`.
    fn how_many_fit(&self, now: &[Entity], left: &[Entity], rule: &Together, s: &Scope) -> usize {
        // What must be different for all of them, or the same.
        let what = |e: &Entity| -> Vec<String> {
            let o = e.object();
            let stat = |stat| self.stat_of(stat, *e).map(|n| n.to_string()).into_iter().collect();
            let types = |kind: SubtypeKind| {
                let all = o.into_iter().flat_map(|o| self.chars(o).subtypes.iter());
                all.filter(|t| t.kind() == kind).map(|t| format!("{t:?}")).collect()
            };
            match rule {
                Together::DifferentNames | Together::SameName => {
                    let names = o.into_iter().flat_map(|o| self.chars(o).names());
                    names.map(|n| n.to_string()).collect()
                }
                Together::DifferentPlayers | Together::SamePlayer => {
                    let whose = |o| self.obj(o).controller.unwrap_or(self.obj(o).owner);
                    o.map(|o| format!("{:?}", whose(o))).into_iter().collect()
                }
                Together::Different(of) | Together::Same(of) | Together::Total(of, ..) => stat(*of),
                Together::ShareCreatureType => types(SubtypeKind::Creature),
                Together::ShareLandType => types(SubtypeKind::Land),
                Together::ShareCardType => {
                    let types = o.into_iter().flat_map(|o| self.chars(o).types.iter());
                    types.map(|t| format!("{t:?}")).collect()
                }
                Together::ShareColor => {
                    let colors = o.into_iter().flat_map(|o| self.chars(o).colors.iter());
                    colors.map(|c| format!("{c:?}")).collect()
                }
                Together::OneEach(kinds) => {
                    let is = |k: &usize| self.has_qualities(*e, &kinds[*k], s);
                    (0..kinds.len()).filter(is).map(|k| k.to_string()).collect()
                }
            }
        };
        let mut among: BTreeMap<String, usize> = BTreeMap::new();
        left.iter().flat_map(what).for_each(|w| *among.entry(w).or_default() += 1);
        match rule {
            Together::DifferentNames | Together::DifferentPlayers | Together::Different(_) => {
                among.len().min(left.len())
            }
            Together::OneEach(kinds) => among.len().min(kinds.len() - now.len()),
            // The smallest first.
            Together::Total(of, cmp, most) => {
                let mut all: Vec<i32> =
                    left.iter().map(|e| self.stat_of(*of, *e).unwrap_or(0)).collect();
                all.sort_unstable();
                let so_far = now.iter().filter_map(|e| self.stat_of(*of, *e)).capped_sum();
                let most = self.value(most, s, None);
                let mut sum = so_far;
                let sums = all.iter().map(|n| {
                    sum = sum.saturating_add(*n);
                    cmp.holds(sum, most)
                });
                let fits: Vec<bool> = sums.collect();
                fits.iter().rposition(|fits| *fits).map_or(0, |i| i + 1)
            }
            _ => among.into_values().max().unwrap_or(0),
        }
    }
    /// Those of these that can be chosen next, after `now`, so that there can still be `min`.
    pub(crate) fn next_together(
        &self,
        now: &[Entity],
        from: &[Entity],
        min: usize,
        rules: &[Together],
        s: &Scope,
    ) -> Vec<Entity> {
        let left: Vec<_> = from.iter().copied().filter(|e| !now.contains(e)).collect();
        let fits = |e: &Entity| {
            let others: Vec<_> = left.iter().copied().filter(|x| x != e).collect();
            self.complete(&[now, &[*e]].concat(), &others, min, rules, s).is_some()
        };
        left.iter().copied().filter(fits).collect()
    }
}

/// Whether there is something that all of these have.
fn share<T: Ord + Clone>(mut each: impl Iterator<Item = BTreeSet<T>>) -> bool {
    let Some(first) = each.next() else { return true };
    let all = each.fold(first, |all, one| all.intersection(&one).cloned().collect());
    !all.is_empty()
}
