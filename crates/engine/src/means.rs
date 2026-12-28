//! What a player could pay with: the mana there is, and what mana abilities could add to it.
//!
//! What is offered has to be what can be paid for, so each source is known by itself: what its mana
//! can be, what that can be spent on, and what it takes to make it. [CR 601.2g, 605.3a]

use crate::{
    announce::{Helper, MANY, Need, covers, every_way, has_mana, uses_x},
    card::{Activated, Chosen, Cost, Effect, Filter, Ref, Slot, Value, Words},
    eval::Scope,
    state::{Game, Mana},
    total::Changers,
    types::{Color, ENERGY, Flag, ManaType, ObjId},
    words::{Word, WordKind},
};
use std::collections::BTreeMap;

/// How many arrangements of the sources are tried before it is taken to be possible.
const TRIES: u32 = 2000;
/// A cost with more mana than this is only counted.
const LONG: usize = 40;
/// When the cost itself is paid: after everything that mana was made with.
const LAST: usize = usize::MAX;

/// Mana a player could spend.
#[derive(Default)]
pub(crate) struct Sources {
    /// One mana each, which can be any one of these.
    sure: Vec<Vec<Mana>>,
    /// What is used up for each of them.
    by: Vec<Option<By>>,
    /// What takes mana, makes an uncertain amount, or can do one thing or another.
    others: Vec<Group>,
}
/// Something that can be used up only once.
#[derive(Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Debug)]
struct Used {
    obj: ObjId,
    /// By tapping it, rather than by sacrificing, exiling or discarding it. A creature can be tapped
    /// for mana and then be sacrificed for more.
    tapped: bool,
}
/// What is used up for a mana, and whose ability makes it.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
struct By {
    used: Used,
    maker: ObjId,
}
/// Mana abilities that use up the same thing, so that only one of them can be used.
#[derive(Clone)]
struct Group {
    /// `None` if nothing is used up.
    used: Option<Used>,
    ways: Vec<Making>,
}
/// What a mana ability does.
#[derive(Clone)]
pub(crate) struct Making {
    pub maker: ObjId,
    pub ability: u32,
    /// It needs {T}, so that no other one that does can be used as well.
    taps: bool,
    needs: Vec<Need>,
    /// For what that mana would be spent.
    scope: Option<Box<Scope>>,
    made: Vec<Vec<Mana>>,
    /// If that isn't certain: no more than this many like these.
    more: Option<(usize, Vec<Mana>)>,
    times: usize,
    /// Each time, one of these is used up besides.
    with: Vec<Used>,
}
impl Making {
    /// No more mana than this.
    fn most(&self) -> usize {
        let more = self.more.as_ref().map_or(0, |m| m.0);
        self.made.len().saturating_add(more).saturating_mul(self.times)
    }
    /// Everything that it could make.
    pub fn mana(&self) -> impl Iterator<Item = &Mana> {
        self.made.iter().flatten().chain(self.more.iter().flat_map(|m| &m.1))
    }
    /// How much more mana than it takes, each time.
    fn gain(&self) -> usize {
        let more = self.more.as_ref().map_or(0, |m| m.0);
        self.made.len().saturating_add(more).saturating_sub(self.needs.len())
    }
    fn is_simple(&self) -> bool {
        self.needs.is_empty() && self.more.is_none() && self.times == 1 && self.with.is_empty()
    }
    /// All its mana, but not more than `cap` of what there could be any number of.
    fn all(&self, times: usize, cap: usize) -> impl Iterator<Item = &Vec<Mana>> {
        let times = times.min(cap.div_ceil(self.made.len().max(1)));
        let made = std::iter::repeat_n(&self.made, times).flatten();
        let more = self.more.iter();
        made.chain(
            more.flat_map(move |(n, any)| {
                std::iter::repeat_n(any, n.saturating_mul(times).min(cap))
            }),
        )
    }
    fn is_like(&self, other: &Making) -> bool {
        let kinds = |m: &Making| -> Vec<Vec<ManaType>> {
            m.made.iter().map(|v| v.iter().map(|m| m.kind).collect()).collect()
        };
        let plain = |m: &Making| {
            m.more.is_none() && m.made.iter().flatten().all(|m| m.rider.is_none() && !m.snow)
        };
        self.needs == other.needs
            && self.times == other.times
            && self.with == other.with
            && plain(self)
            && plain(other)
            && kinds(self) == kinds(other)
    }
}

impl Sources {
    /// Mana that is there already.
    pub fn pool(pool: Vec<Vec<Mana>>) -> Self {
        Sources { by: vec![None; pool.len()], sure: pool, others: vec![] }
    }
    /// With what these can make.
    pub fn with<'a>(mut self, makers: impl Iterator<Item = &'a [Making]>) -> Self {
        let mut groups: Vec<Group> = vec![];
        let mut at = BTreeMap::new();
        let makers: Vec<&Making> = makers.flatten().filter(|m| m.most() > 0).collect();
        // A Treasure is tapped and sacrificed: the second matters if something else could do that.
        let matters = |maker: ObjId, w: &Used| {
            w.obj != maker || makers.iter().any(|o| o.maker != w.obj && o.with.contains(w))
        };
        for m in &makers {
            let used = match &m.with[..] {
                _ if m.taps => Some(Used { obj: m.maker, tapped: true }),
                [one] if m.times == 1 => Some(*one),
                _ => None,
            };
            let mut m = Making::clone(m);
            if m.taps {
                let maker = m.maker;
                m.with.retain(|w| matters(maker, w));
            } else if used.is_some() {
                m.with.clear();
            }
            match used.and_then(|u| at.get(&u)) {
                Some(i) => {
                    let group: &mut Group = &mut groups[*i];
                    group.ways.push(m);
                }
                None => {
                    at.extend(used.map(|u| (u, groups.len())));
                    groups.push(Group { used, ways: vec![m] });
                }
            }
        }
        for g in groups {
            let short = g.ways.len() == 1 || g.ways.iter().all(|m| m.made.len() == 1);
            let maker = g.ways[0].maker;
            let one_maker = g.ways.iter().all(|m| m.maker == maker);
            let used = g.used.filter(|_| short && one_maker);
            let Some(used) = used.filter(|_| g.ways.iter().all(Making::is_simple)) else {
                self.others.push(g);
                continue;
            };
            if let [one] = &g.ways[..] {
                self.sure.extend(one.made.iter().cloned());
            } else {
                self.sure.push(g.ways.iter().flat_map(|m| m.made[0].iter().cloned()).collect());
            }
            self.by.resize(self.sure.len(), Some(By { used, maker }));
        }
        self
    }
    /// No more mana than this can be left for a cost.
    pub fn most(&self) -> usize {
        let gain = |m: &Making| m.gain().saturating_mul(m.times);
        let most = |g: &Group| g.ways.iter().map(gain).max().unwrap_or(0);
        self.others.iter().map(most).fold(self.sure.len(), usize::saturating_add)
    }
    /// What takes no mana and is certain, after so many that are there already.
    pub fn simple(self, there: usize) -> Vec<Vec<Mana>> {
        self.sure.into_iter().skip(there).collect()
    }
    /// Without what this permanent would be used up for.
    fn without(&self, obj: ObjId) -> Option<Sources> {
        if !self.uses(obj) {
            return None;
        }
        let kept = self.sure.iter().zip(&self.by).filter(|(_, by)| !is_by(by, obj));
        let (sure, by) = kept.map(|(v, by)| (v.clone(), *by)).unzip();
        let others = self.others.iter().filter(|g| !g.used.is_some_and(|u| u.obj == obj));
        Some(Sources { sure, by, others: others.cloned().collect() })
    }
    /// Whether it could be used up for mana.
    fn uses(&self, obj: ObjId) -> bool {
        self.by.iter().any(|by| is_by(by, obj))
            || self.others.iter().any(|g| g.used.is_some_and(|u| u.obj == obj))
    }
    /// What it would first be used up for.
    fn first_use(&self, obj: ObjId) -> Option<Used> {
        let all = self.by.iter().flatten().map(|by| by.used);
        let all = all.chain(self.others.iter().filter_map(|g| g.used));
        all.filter(|u| u.obj == obj).max_by_key(|u| u.tapped)
    }
}
fn is_by(by: &Option<By>, obj: ObjId) -> bool {
    by.is_some_and(|by| by.used.obj == obj)
}

/// Something that a mana can come from while an arrangement is tried.
struct Item<'a> {
    mana: &'a [Mana],
    help: Option<&'a Helper>,
    /// For what is paid from here on.
    from: usize,
    used: Option<Used>,
    /// Whose ability it is, and which one if that is settled.
    by: Option<(ObjId, Option<u32>)>,
}
/// One of these for each thing that is used up.
struct Options<'a> {
    used: Option<Used>,
    ways: Vec<&'a Making>,
    help: Option<&'a Helper>,
}
/// Whether an arrangement pays for everything.
enum Match {
    All(Plan),
    /// But with more it could.
    NotYet,
    Never,
}
/// What to do for paying.
pub(crate) struct Plan {
    /// Permanents, which of their abilities if that is settled, and for what the mana is.
    pub steps: Vec<(ObjId, Option<u32>, Need)>,
    /// Nothing about it is uncertain.
    pub certain: bool,
}
struct Search<'a> {
    game: &'a Game,
    cost: &'a [Need],
    scope: &'a Scope,
    all: Vec<Options<'a>>,
    items: Vec<Item<'a>>,
    /// What the mana abilities used so far take, in order.
    paid: Vec<&'a Making>,
    times: Vec<usize>,
    /// What was used up besides, for some of them.
    taken: Vec<Used>,
    left: u32,
}
impl<'a> Search<'a> {
    /// Use this ability, as often as possible if it takes no mana, and go on.
    fn using(
        &mut self,
        way: &'a Making,
        used: Option<Used>,
        then: &mut dyn FnMut(&mut Self) -> Option<Plan>,
    ) -> Option<Plan> {
        let cap = self.cost.len() + 2;
        let (from, by) = (self.paid.len(), Some((way.maker, Some(way.ability))));
        let once = if way.needs.is_empty() { way.times } else { 1 };
        let at = self.items.len();
        let new = way.all(once, cap).map(|v| Item { mana: v, help: None, from, used, by });
        self.items.extend(new);
        let found = if way.with.is_empty() || once > 1 {
            then(self)
        } else {
            let mut found = None;
            for with in &way.with {
                if found.is_none() && !self.taken.contains(with) && Some(*with) != used {
                    self.taken.push(*with);
                    found = then(self);
                    self.taken.pop();
                }
            }
            found
        };
        self.items.truncate(at);
        found
    }
    /// With one of the abilities that take no mana, or none, of each from the `i`th on.
    fn free(&mut self, i: usize) -> Option<Plan> {
        let Some(it) = self.all.get(i) else { return self.chain() };
        let (used, help) = (it.used, it.help);
        let ways = it.ways.clone();
        self.times[i] = 1;
        for way in ways.iter().filter(|w| w.needs.is_empty()) {
            let found = self.using(way, used, &mut |s| s.free(i + 1));
            if found.is_some() {
                return found;
            }
        }
        if help.is_some() {
            self.items.push(Item { mana: &[], help, from: 0, used, by: None });
            let found = self.free(i + 1);
            self.items.pop();
            if found.is_some() {
                return found;
            }
        }
        self.times[i] = 0;
        // Doing nothing is worse than anything that takes nothing else.
        let rest = ways.iter().any(|w| !w.needs.is_empty() || !w.with.is_empty());
        if rest { self.free(i + 1) } else { None }
    }
    /// With abilities that take mana, one after the other.
    fn chain(&mut self) -> Option<Plan> {
        if self.left == 0 {
            return Some(Plan { steps: vec![], certain: false });
        }
        self.left -= 1;
        match self.matched() {
            Match::All(plan) => return Some(plan),
            // Whatever comes later is too late for what these take.
            Match::Never => return None,
            Match::NotYet => {}
        }
        if self.paid.len() >= self.cost.len() + 2 {
            return None;
        }
        // With as much more as the others can add at best.
        let more = self.all.iter().zip(&self.times).map(|(o, used)| {
            let left = |w: &&&Making| !w.needs.is_empty() && *used < w.times;
            let gain = |w: &&Making| w.gain().saturating_mul(w.times - used);
            o.ways.iter().filter(left).map(gain).max().unwrap_or(0)
        });
        let most = more.fold(self.items.len(), usize::saturating_add);
        let taken: usize = self.paid.iter().map(|w| w.needs.len()).sum();
        if most < self.cost.len() + taken {
            return None;
        }
        let mut tried: Vec<&Making> = vec![];
        for i in 0..self.all.len() {
            let used = self.all[i].used;
            for way in self.all[i].ways.clone() {
                if way.needs.is_empty() || self.times[i] >= way.times {
                    continue;
                }
                let any = self.game.makers_of(self.scope).is_none();
                if tried.iter().any(|t| t.is_like(way) && (any || t.maker == way.maker)) {
                    continue;
                }
                tried.push(way);
                self.paid.push(way);
                self.times[i] += 1;
                let found = self.using(way, used, &mut |s| s.chain());
                self.times[i] -= 1;
                self.paid.pop();
                if found.is_some() {
                    return found;
                }
            }
        }
        None
    }
    /// Whether everything can be paid for, each with something of its own.
    fn matched(&self) -> Match {
        let made = self.paid.iter().enumerate();
        let made = made.flat_map(|(i, way)| {
            let scope = way.scope.as_deref().unwrap_or(self.scope);
            way.needs.iter().map(move |n| (*n, i, scope))
        });
        let mut needs: Vec<_> = made.collect();
        let first = needs.len();
        needs.extend(self.cost.iter().map(|n| (*n, LAST, self.scope)));
        let fits = |(need, when, s): (Need, usize, &Scope), x: &Item| {
            x.from <= when
                && !x.used.is_some_and(|u| self.taken.contains(&u))
                && (x.help.is_some_and(|h| when == LAST && h.pays_for(need))
                    || x.mana.iter().any(|m| need.met_by(m) && self.game.may_spend(m, s)))
        };
        let table: Vec<Vec<usize>> = needs
            .iter()
            .map(|n| (0..self.items.len()).filter(|i| fits(*n, &self.items[*i])).collect())
            .collect();
        let mut used = vec![None; self.items.len()];
        let mut fails =
            |n: &usize| !place(*n, &table, &mut used, &mut vec![false; self.items.len()]);
        if let Some(n) = (0..needs.len()).find(|n| fails(n)) {
            return if n < first { Match::Never } else { Match::NotYet };
        }
        Match::All({
            let mut steps: Vec<(ObjId, Option<u32>, Need)> = vec![];
            for (x, n) in self.items.iter().zip(&used).filter(|(x, _)| x.from == 0) {
                if let (Some((obj, which)), Some(n)) = (x.by, n) {
                    steps.push((obj, which, needs[*n].0));
                }
            }
            steps.extend(self.paid.iter().map(|way| (way.maker, Some(way.ability), Need::Any)));
            let unsure = |w: &&Making| w.more.is_some();
            let unsure: Vec<_> =
                self.all.iter().flat_map(|o| &o.ways).copied().filter(unsure).collect();
            let certain = steps.iter().all(|(obj, which, _)| {
                !unsure.iter().any(|w| w.maker == *obj && Some(w.ability) == *which)
            });
            Plan { steps, certain }
        })
    }
}
/// Find something for the `n`th, moving others if necessary. (Bipartite matching.)
fn place(n: usize, table: &[Vec<usize>], used: &mut [Option<usize>], seen: &mut [bool]) -> bool {
    // What nothing uses yet is taken before others have to change theirs, which takes longer.
    if let Some(i) = table[n].iter().find(|i| used[**i].is_none()) {
        used[*i] = Some(n);
        return true;
    }
    table[n].iter().any(|i| {
        if std::mem::replace(&mut seen[*i], true) {
            return false;
        }
        let free = used[*i].is_none_or(|other| place(other, table, used, seen));
        if free {
            used[*i] = Some(n);
        }
        free
    })
}

impl Game {
    /// What a mana ability takes and makes, in each way that its mana can be paid.
    pub(crate) fn makings(
        &self,
        (obj, ability): (ObjId, u32),
        a: &Activated,
        s: &Scope,
        made: Option<Vec<Vec<Mana>>>,
        extra: usize,
        changers: &Changers,
    ) -> Vec<Making> {
        let taps = a.cost.contains(&Cost::Tap);
        // What is used up besides, and how often that could be done.
        let mut times = if taps || a.once { 1 } else { a.per_turn.map_or(MANY, |n| n as usize) };
        let mut with: Option<Vec<Used>> = None;
        let (mut goes, mut slot) = (false, None);
        for c in &a.cost {
            match c {
                Cost::Loyalty(_) => times = times.min(1),
                Cost::Energy(Value::N(n)) if *n > 0 => {
                    let has = self.counters_on(s.you.into(), &ENERGY) as usize;
                    times = times.min(has / *n as usize);
                }
                Cost::RemoveCounters { kinds, count: Value::N(n), from, among: false, .. }
                    if *n > 0 && from[..] == [Filter::This] =>
                {
                    let has = self.obj(obj).counters.iter();
                    let has = has.filter(|(k, _)| kinds.is_empty() || kinds.contains(k));
                    times = times.min(has.map(|(_, has)| (*has / *n as u32) as usize).sum());
                }
                _ => {}
            }
            let Some(pick) = c.pick() else { continue };
            let there = self.payment_candidates(s.you, c, pick, s);
            let tapped = match c {
                Cost::TapUntapped(_) => true,
                Cost::Sacrifice(_) | Cost::Exile(_) | Cost::Discard(_) => false,
                Cost::Return(_) | Cost::PutInGraveyard(_) => false,
                _ => continue,
            };
            goes = true;
            let Value::N(n @ 1..) = pick.count else { continue };
            times = times.min(there.len() / n as usize);
            if n == 1 && with.is_none() {
                with = Some(there.into_iter().map(|obj| Used { obj, tapped }).collect());
                slot = pick.slot.clone();
            }
        }
        let with = with.unwrap_or_default();
        // What it counts may be different once something has left.
        let steady = !goes || a.body.effects.iter().all(is_constant);
        let made = made.filter(|_| steady);
        // It counts what is used up.
        let by_with = slot.filter(|_| !steady && !taps && with.len() < LONG).and_then(|slot| {
            let made = with.iter().map(|w| {
                let mut s = s.clone();
                s.slots.insert(slot.clone(), vec![w.obj.into()]);
                self.made_with(&a.body.effects, &slot, &s)
            });
            made.collect::<Option<Vec<_>>>()
        });
        // "Choose a color. Add an amount of mana of that color": each of them for itself.
        let sure = steady && (!taps || extra == 0) && made.is_none();
        let by_color = sure.then(|| self.made_by_color(&a.body.effects, s)).flatten();
        let more = (made.is_none() && by_with.is_none() && by_color.is_none()).then(|| {
            let n = a.body.mana_added().or_else(|| self.most_removed(a, s)).unwrap_or(MANY);
            let n = n.saturating_add(if taps { extra } else { 0 });
            // Something else may be added, or it may be changed.
            let any = if taps && extra > 0 { None } else { self.could_be(&a.body.effects, s) };
            (n, any.unwrap_or_else(|| anything(obj)))
        });
        let mut base = vec![Making {
            maker: obj,
            ability,
            taps,
            scope: None,
            needs: vec![],
            made: made.unwrap_or_default(),
            more,
            times,
            with,
        }];
        // "Of any one color": each of them for itself.
        if let [Effect::AddManaOf { same: true, .. }] = &a.body.effects[..]
            && let one = &base[0].made
            && one.len() > 1
            && one[0].len() > 1
        {
            let like = one.iter().take_while(|v| **v == one[0]).count();
            let of = |m: &Mana| {
                let mut made = one.clone();
                made[..like].fill(vec![m.clone()]);
                Making { made, ..base[0].clone() }
            };
            base = one[0].iter().map(of).collect();
        }
        if let Some(by_color) = by_color {
            let one = base.swap_remove(0);
            base = by_color.into_iter().map(|made| Making { made, ..one.clone() }).collect();
        }
        if let Some(by_with) = by_with {
            let one = base.swap_remove(0);
            let each = one.with.iter().zip(by_with);
            let each =
                each.map(|(w, made)| Making { made, times: 1, with: vec![*w], ..one.clone() });
            base = each.collect();
        } else if !taps && base[0].with.len() == base[0].times && !a.once {
            // Each of them is something that only one ability can use.
            let each = |m: &Making| {
                let one = |w: &Used| Making { times: 1, with: vec![*w], ..m.clone() };
                m.with.iter().map(one).collect::<Vec<_>>()
            };
            base = base.iter().flat_map(each).collect();
        }
        if !a.cost.iter().any(has_mana) || a.cost.iter().any(uses_x) {
            return base;
        }
        let extra = self.increases(&changers.costs, s, true);
        let extra = every_way(extra).swap_remove(0);
        let mut out: Vec<Making> = vec![];
        for cost in every_way(a.cost.clone()) {
            let (needs, _) = self.total_cost(&cost, &extra, changers, s);
            if !out.iter().any(|m| m.needs == needs) {
                let scope = (!needs.is_empty()).then(|| Box::new(s.clone()));
                let one =
                    |m: &Making| Making { needs: needs.clone(), scope: scope.clone(), ..m.clone() };
                out.extend(base.iter().map(one));
            }
        }
        out
    }
    /// What each mana can be if it depends on nothing but what is in this slot.
    fn made_with(&self, effects: &[Effect], slot: &Slot, s: &Scope) -> Option<Vec<Vec<Mana>>> {
        let [Effect::AddManaOf { who: Ref::You, choices, count, only, .. }] = effects else {
            return None;
        };
        let of_it = |v: &Value| match v {
            Value::N(_) => true,
            Value::ManaValue(r) | Value::Power(r) => *r == Ref::Slot(slot.clone()),
            _ => false,
        };
        let known = match count {
            Value::Sum(v) => v.iter().all(of_it),
            v => of_it(v),
        };
        let any = self.mana_among(choices, only, s, &mut Default::default());
        (known && !any.is_empty()).then(|| vec![any; self.count(count, s)])
    }
    /// What it makes for each color that can be chosen, if that is certain.
    fn made_by_color(&self, effects: &[Effect], s: &Scope) -> Option<Vec<Vec<Vec<Mana>>>> {
        let [Effect::ChooseWord { who: Ref::You, from, slot, .. }, rest @ ..] = effects else {
            return None;
        };
        if *from != Words::Any(WordKind::Color) {
            return None;
        }
        let of = |color: Color| {
            let mut s = s.clone();
            s.words.insert(slot.clone(), Chosen::Word(Word::Color(color)));
            self.mana_of(rest, s.you, &s, &mut Default::default())
        };
        Color::ALL.iter().map(|c| of(*c)).collect()
    }
    /// How much mana it could add at most if that is as many as the counters removed.
    fn most_removed(&self, a: &Activated, s: &Scope) -> Option<usize> {
        let [Effect::AddManaOf { count: Value::X, .. }] = &a.body.effects[..] else { return None };
        a.cost.iter().find_map(|c| match c {
            Cost::RemoveCounters { kinds, count: Value::X, from, among: false, .. }
                if from[..] == [Filter::This] =>
            {
                let has = self.obj(s.source).counters.iter();
                has.filter(|(k, _)| kinds.contains(k)).map(|(_, has)| *has as usize).max()
            }
            _ => None,
        })
    }
    /// What mana from these effects could be, if that can be told.
    fn could_be(&self, effects: &[Effect], s: &Scope) -> Option<Vec<Mana>> {
        let mut out = vec![];
        for e in effects {
            match e {
                Effect::AddMana(v) | Effect::AddManaTo { mana: v, .. } => {
                    out.extend(v.iter().map(|k| self.mana_from(*k, s.source)));
                }
                Effect::AddManaOf { choices, only, .. } => {
                    out.extend(self.mana_among(choices, only, s, &mut Default::default()));
                }
                Effect::If { then, or_else, .. } => {
                    out.extend(self.could_be(then, s)?);
                    out.extend(self.could_be(or_else, s)?);
                }
                Effect::Damage { .. } | Effect::LoseLife { .. } | Effect::GainLife { .. } => {}
                _ => return None,
            }
        }
        (!out.is_empty()).then_some(out)
    }

    /// Whether this mana can be paid with these. It must never wrongly say no.
    pub(crate) fn could_cover(
        &self,
        cost: &[Need],
        sources: &Sources,
        helpers: &[Helper],
        s: &Scope,
        taps: bool,
    ) -> bool {
        if taps && let Some(sources) = sources.without(s.source) {
            return self.could_cover(cost, &sources, helpers, s, false);
        }
        let sure = self.usable(&sources.sure, s);
        // Tapped for mana, it can't help as well.
        let double = helpers.iter().any(|h| sources.uses(h.obj));
        if covers(cost, &sure, helpers) {
            if !double {
                return true;
            }
        } else if sources.others.is_empty()
            || sources.most().saturating_add(helpers.len()) < cost.len()
        {
            return false;
        } else {
            // With everything that each could make.
            if cost.len() > LONG {
                return true;
            }
            let mut all = sure.into_owned();
            for g in &sources.others {
                let most = g.ways.iter().map(Making::most).max().unwrap_or(0).min(cost.len());
                let any = g.ways.iter().flat_map(|w| w.all(1, 1 + w.made.len())).flatten();
                let any: Vec<Mana> = any.filter(|m| self.may_spend(m, s)).cloned().collect();
                if !any.is_empty() {
                    all.extend(vec![any; most]);
                }
            }
            if !covers(cost, &all, helpers) {
                return false;
            }
        }
        cost.len() > LONG || self.plan(cost, sources, helpers, s).is_some()
    }
    /// How this mana can be paid with these.
    pub(crate) fn plan(
        &self,
        cost: &[Need],
        sources: &Sources,
        helpers: &[Helper],
        s: &Scope,
    ) -> Option<Plan> {
        let first = |used: Used| sources.first_use(used.obj) == Some(used);
        let help = |used: Used| helpers.iter().find(|h| h.obj == used.obj && first(used));
        let mut items: Vec<Item> = vec![];
        let mut alone: Vec<(Used, Making)> = vec![];
        for (i, (v, by)) in sources.sure.iter().zip(&sources.by).enumerate() {
            let several = by.is_some() && sources.by.iter().filter(|x| *x == by).count() > 1;
            let helps = by.and_then(|by| help(by.used));
            if let (true, Some(_), Some(By { used, maker })) = (several, helps, *by) {
                // Either all of its mana, or its help.
                if !sources.by[..i].contains(by) {
                    let made = sources.sure.iter().zip(&sources.by).filter(|(_, x)| *x == by);
                    let made = made.map(|(v, _)| v.clone()).collect();
                    let (needs, scope, more, with) = (vec![], None, None, vec![]);
                    let (ability, taps, times) = (0, true, 1);
                    let m = Making { maker, ability, taps, needs, scope, made, more, times, with };
                    alone.push((used, m));
                }
                continue;
            }
            let (used, by) = (by.map(|by| by.used), by.map(|by| (by.maker, None)));
            items.push(Item { mana: v, help: helps, from: 0, used, by });
        }
        let more = helpers.iter().filter(|h| !sources.uses(h.obj));
        items.extend(more.map(|h| {
            let used = (!h.exile).then_some(Used { obj: h.obj, tapped: true });
            Item { mana: &[], help: Some(h), from: 0, used, by: None }
        }));
        let others = sources.others.iter().map(|g| Options {
            used: g.used,
            ways: g.ways.iter().collect(),
            help: g.used.and_then(help),
        });
        let alone = alone.iter().map(|(used, m)| Options {
            used: Some(*used),
            ways: vec![m],
            help: help(*used),
        });
        let all: Vec<_> = others.chain(alone).collect();
        let times = vec![0; all.len()];
        let mut search = Search {
            game: self,
            cost,
            scope: s,
            all,
            items,
            paid: vec![],
            times,
            taken: vec![],
            left: TRIES,
        };
        search.free(0)
    }
}

/// Mana that could be spent on everything.
fn anything(source: ObjId) -> Vec<Mana> {
    ManaType::ALL
        .iter()
        .map(|kind| Mana { kind: *kind, source, snow: true, rider: None, keep: None })
        .collect()
}
/// Whether it adds the same whatever happens before.
fn is_constant(e: &Effect) -> bool {
    match e {
        Effect::AddManaOf { count, .. } => matches!(count, Value::N(_)),
        Effect::If { .. } => false,
        _ => true,
    }
}
