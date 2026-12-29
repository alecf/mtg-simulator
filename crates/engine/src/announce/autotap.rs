//! Paying mana costs as MTG Arena's auto-tapper does, as far as that is known: see "Automations" in
//! docs/DECISIONS.md for what is documented about it and what is a judgment. For people. Simulations
//! use `payment_advice`, which is much faster and doesn't look at the hand.

use super::*;
use crate::decision::Next;
use std::{cmp::Reverse, collections::BTreeSet};

/// Losing this is worse than what is sacrificed for two Treasures, and better than three.
const STAYS_TAPPED: i32 = 5;
/// Nothing is worse than losing the game for it.
const DEADLY: i32 = 1000;
/// First what is given up, such as a Treasure or a card, and what doesn't untap. Then life and
/// counters: whatever can be used again is used before what can't, also if that hurts.
#[derive(Clone, Copy, Default, PartialEq, Eq, PartialOrd, Ord, Hash, Debug)]
struct Harm {
    gives_up: i32,
    hurts: i32,
}
impl std::ops::Add for Harm {
    type Output = Harm;
    fn add(self, x: Harm) -> Harm {
        Harm { gives_up: self.gives_up + x.gives_up, hurts: self.hurts + x.hurts }
    }
}
/// How many copies of the game may be tried out for one answer, with those that show what a source
/// makes: on a full board, that is nearly all of the time.
const TRIES: usize = 1000;

/// One thing that a source can do for a cost.
#[derive(Clone)]
struct Way {
    /// Which of the options does it, unless that is only decided when the mana is spent.
    act: Option<usize>,
    /// What each mana it makes can be.
    mana: Vec<Vec<Mana>>,
    helper: Option<Helper>,
    /// What it costs for good, besides being tapped.
    harm: Harm,
    /// How much its permanent would be missed until it untaps.
    burden: i32,
}
struct Source {
    obj: ObjId,
    ways: Vec<Way>,
    /// Sources with the same number are interchangeable.
    class: usize,
}
impl Source {
    /// Any one of its ways can be used, so this can be more than it really makes.
    fn any(&self) -> Vec<Vec<Mana>> {
        let most = self.ways.iter().map(|w| w.mana.len()).max().unwrap_or(0);
        let all: Vec<Mana> =
            self.ways.iter().flat_map(|w| w.mana.iter().flatten().cloned()).collect();
        vec![all; most]
    }
    fn worst(&self) -> (Harm, i32) {
        let each = self.ways.iter().map(|w| (w.harm, w.burden));
        each.min().unwrap_or_default()
    }
}

/// Some sources, and which way each is used.
type Plan = Vec<(usize, usize)>;
/// Less is better, the first part first: harm, cards that can still be cast, burdens, mana that can
/// still be made, its colors, and how flexible what is used was.
type Score = (Harm, Reverse<usize>, i32, Reverse<usize>, Reverse<usize>, usize);

/// Everything there is to know for choosing how to pay.
struct Purse<'a> {
    game: &'a Game,
    player: PlayerId,
    scope: &'a Scope,
    needs: Vec<Need>,
    /// Mana that is there already.
    pool: Vec<Vec<Mana>>,
    /// Cards that can be exiled to pay. They are used first, like mana that is there.
    exiles: Vec<Helper>,
    sources: Vec<Source>,
    /// Other cards the player could cast with what is left, and what they cost.
    wants: Vec<(Scope, Vec<Cost>)>,
    /// There are abilities that this can't plan with.
    unclear: bool,
    /// How many copies of the game it took to find out what the sources make.
    copies: usize,
}

impl Purse<'_> {
    fn covered(&self, mana: Vec<Vec<Mana>>, helpers: Vec<Helper>) -> bool {
        let mana: Vec<_> = self.pool.iter().cloned().chain(mana).collect();
        let helpers: Vec<_> = self.exiles.iter().cloned().chain(helpers).collect();
        covers(&self.needs, &mana, &helpers)
    }
    fn covers(&self, plan: &[(usize, usize)]) -> bool {
        let ways = || plan.iter().map(|(s, w)| &self.sources[*s].ways[*w]);
        let mana = ways().flat_map(|w| w.mana.iter().cloned()).collect();
        self.covered(mana, ways().filter_map(|w| w.helper.clone()).collect())
    }
    /// Whether these ways are enough together with any of what these sources can do.
    fn might_cover(&self, plan: &[(usize, usize)], more: &[usize]) -> bool {
        let ways = || plan.iter().map(|(s, w)| &self.sources[*s].ways[*w]);
        let rest = || more.iter().map(|s| &self.sources[*s]);
        let mana = ways().flat_map(|w| w.mana.iter().cloned());
        let mana = mana.chain(rest().flat_map(Source::any)).collect();
        let helpers = ways().chain(rest().flat_map(|s| &s.ways)).filter_map(|w| w.helper.clone());
        self.covered(mana, helpers.collect())
    }

    /// Settle in which way each of these is used, the least harmful one that will do.
    fn settle(&self, plan: &mut Plan, left: &[usize], tries: &mut usize) -> bool {
        let Some((&s, rest)) = left.split_first() else { return self.covers(plan) };
        let mut ways: Vec<usize> = (0..self.sources[s].ways.len()).collect();
        ways.sort_by_key(|w| (self.sources[s].ways[*w].harm, self.sources[s].ways[*w].burden));
        for w in ways {
            if *tries == 0 {
                return false;
            }
            *tries -= 1;
            plan.push((s, w));
            if self.might_cover(plan, rest) && self.settle(plan, rest, tries) {
                return true;
            }
            plan.pop();
        }
        false
    }

    /// Without what isn't needed, beginning with what would be missed most.
    fn trim(&self, plan: &mut Plan) {
        plan.sort_by_key(|(s, w)| {
            (self.sources[*s].ways[*w].harm, self.sources[*s].ways[*w].burden)
        });
        for i in (0..plan.len()).rev() {
            let one = plan.remove(i);
            if !self.covers(plan) {
                plan.insert(i, one);
            }
        }
    }

    /// The best plan that small changes lead to. For sources of one mana each, that is the best one
    /// there is as far as harm and burdens go.
    fn plan(&self, means: &mut Means) -> Option<(Plan, Score)> {
        if self.covers(&[]) {
            let score = self.score(&[], None, means)?;
            return Some((vec![], score));
        }
        let mut all: Vec<usize> = (0..self.sources.len()).collect();
        if !self.might_cover(&[], &all) {
            return None;
        }
        let mut best: Option<(Plan, Score)> = None;
        for by_mana in [false, true] {
            all.sort_by_key(|s| {
                let (harm, burden) = self.sources[*s].worst();
                let n = if by_mana { self.sources[*s].any().len().max(1) as i32 } else { 1 };
                (harm.gives_up * 100 / n, harm.hurts * 100 / n, burden * 100 / n, *s)
            });
            let mut left = all.clone();
            for i in (0..left.len()).rev() {
                let one = left.remove(i);
                if !self.might_cover(&[], &left) {
                    left.insert(i, one);
                }
            }
            let mut plan = vec![];
            if !self.settle(&mut plan, &left, &mut 200) && !self.settle(&mut plan, &all, &mut 2000)
            {
                continue;
            }
            self.trim(&mut plan);
            let score = self.score(&plan, None, means)?;
            if best.as_ref().is_none_or(|b| score < b.1) {
                best = Some((plan, score));
            }
        }
        let mut best = best?;
        while let Some(better) = self.improve(&best, means) {
            best = better;
        }
        Some(best)
    }
    fn improve(&self, now: &(Plan, Score), means: &mut Means) -> Option<(Plan, Score)> {
        let mut tried = BTreeSet::new();
        for s in 0..self.sources.len() {
            let at = now.0.iter().position(|(x, _)| *x == s);
            // One like it has been tried.
            if at.is_none() && !tried.insert(self.sources[s].class) {
                continue;
            }
            for w in 0..self.sources[s].ways.len() {
                let mut without = now.0.clone();
                if let Some(i) = at {
                    without.remove(i);
                }
                // Each of the others could be the one that isn't needed then.
                for first in 0..without.len().max(1) {
                    let mut plan = without.clone();
                    if first < plan.len() {
                        let one = plan.remove(first);
                        plan.push((s, w));
                        if !self.covers(&plan) {
                            plan.push(one);
                        }
                    } else {
                        plan.push((s, w));
                    }
                    if plan == now.0 || !self.covers(&plan) {
                        continue;
                    }
                    self.trim(&mut plan);
                    if let Some(score) = self.score(&plan, Some(&now.1), means)
                        && score < now.1
                    {
                        return Some((plan, score));
                    }
                }
            }
        }
        None
    }

    /// `None` if it does more harm than another one with this score, which is quick to see.
    fn score(
        &self,
        plan: &[(usize, usize)],
        than: Option<&Score>,
        means: &mut Means,
    ) -> Option<Score> {
        let ways = || plan.iter().map(|(s, w)| &self.sources[*s].ways[*w]);
        let mut harm = ways().map(|w| w.harm).fold(Harm::default(), std::ops::Add::add);
        harm.gives_up += self.game.deadly(self.player, harm);
        if than.is_some_and(|t| harm > t.0) {
            return None;
        }
        let kinds = |v: &[Mana]| {
            let kinds: BTreeSet<_> = v.iter().map(|m| m.kind).collect();
            kinds.len()
        };
        let flexible =
            plan.iter().map(|(s, _)| self.sources[*s].any().first().map_or(0, |v| kinds(v)));
        let flexible = flexible.sum();
        let used: BTreeSet<ObjId> = plan.iter().map(|(s, _)| self.sources[*s].obj).collect();
        let rest = self.sources.iter().filter(|s| !used.contains(&s.obj));
        let mut left: Vec<Vec<Mana>> = rest.flat_map(Source::any).collect();
        let amount = left.len();
        let colors: BTreeSet<_> =
            left.iter().flatten().map(|m| m.kind).filter(|k| *k != ManaType::Colorless).collect();
        left.extend(self.change(plan));
        means.sources = Sources::pool(left);
        let castable =
            |(s, cost): &&(Scope, Vec<Cost>)| self.game.could_pay_with(self.player, cost, s, means);
        let castable = self.wants.iter().filter(castable).count();
        let burden = ways().map(|w| w.burden).sum();
        let left = (Reverse(amount), Reverse(colors.len()));
        Some((harm, Reverse(castable), burden, left.0, left.1, flexible))
    }
    /// The mana that will be there once the cost has been paid.
    fn change(&self, plan: &[(usize, usize)]) -> Vec<Vec<Mana>> {
        let ways = || plan.iter().map(|(s, w)| &self.sources[*s].ways[*w]);
        let made = ways().flat_map(|w| w.mana.iter().cloned());
        let mut mana: Vec<_> = self.pool.iter().cloned().chain(made).collect();
        if mana.len() <= self.needs.len() {
            return vec![];
        }
        let help = ways().filter_map(|w| w.helper.clone());
        let helpers: Vec<_> = self.exiles.iter().cloned().chain(help).collect();
        let mut change = vec![];
        for i in (0..mana.len()).rev() {
            let one = mana.remove(i);
            if covers(&self.needs, &mana, &helpers) {
                change.push(one);
            } else {
                mana.insert(i, one);
            }
        }
        change
    }
}

/// What is tried out when a plan can't say how to pay.
#[derive(Clone, Copy)]
struct Search {
    /// Only which abilities that cost mana to use, and not every order of everything.
    guided: bool,
    /// Only what gives up nothing.
    keeps: bool,
}
/// Whether this costs more than what comes back by itself, and life.
fn gives_up(cost: &[Cost]) -> bool {
    !cost.iter().all(|c| matches!(c, Cost::Tap | Cost::Mana(_) | Cost::Life(_)))
}

fn offers_life(d: &Decision) -> bool {
    matches!(&d.kind, Kind::Choose { options, .. } if options.contains(&Choice::PayLife))
}

impl Game {
    /// What a player who doesn't want to think about paying would answer now, if this is about paying
    /// mana and is clear: `None` if something has to be decided that isn't only about mana. It uses
    /// only what the player who pays can see, and never a source without which the cost couldn't be
    /// paid any more. [CR 601.2g, 602.2b, 605.3a]
    pub fn autotap(&self) -> Option<Answer> {
        let d = self.decision()?;
        let window = |f: &Frame| match f {
            Frame::Pay(f) => matches!(f.stage, PayStage::Window) && f.player == d.player,
            _ => false,
        };
        // Which mana is left is the point of it, so that isn't for others to say.
        let pays = [Reason::ManaAbilities, Reason::SpendMana].contains(&d.reason);
        let several = matches!(&d.kind, Kind::Choose { options, .. } if options.len() > 1);
        if pays && several && !self.player(d.player).mana.is_empty() && self.counts_what_is_left() {
            return None;
        }
        // The lowest is what all of this is for.
        let base = self.frames.iter().position(window).map(|i| i + 1);
        match d.reason {
            Reason::ManaAbilities => {
                let base = base?;
                let found = if self.frames.len() == base { self.next_source() } else { Err(true) };
                // Before anything is given up, such as a Treasure, abilities that cost mana are
                // tried: a filter land, or a Signet.
                let saves = |i: usize| self.next_source_counted(&mut { usize::MAX }, true) != Ok(i);
                let keeps = match found {
                    Ok(i) if saves(i) => self.look_ahead(base, true),
                    Err(true) => self.look_ahead(base, true),
                    _ => None,
                };
                let answer = match found {
                    _ if keeps.is_some() => keeps,
                    Ok(i) => Some(Answer::Choose(i)),
                    Err(unclear) => {
                        let ahead = unclear.then(|| self.look_ahead(base, false)).flatten();
                        // A mana ability that was chosen by hand, though all of it can't be paid.
                        let own = || self.next_source().ok().map(Answer::Choose);
                        let ahead =
                            ahead.or_else(|| if self.frames.len() > base { own() } else { None });
                        ahead.or_else(|| self.as_advised(d))
                    }
                };
                answer.filter(|a| !self.goes_in_circles(d, a))
            }
            // Life is only paid by those who say so.
            Reason::HowToPay if offers_life(d) => None,
            Reason::HowToPay if base.is_none() => self.best_symbol(d),
            Reason::ManaColor | Reason::HowToPay => {
                let base = base?;
                let Kind::Choose { options, .. } = &d.kind else { return None };
                let best = |i: usize| {
                    let after = self.outcomes(base, Answer::Choose(i))?;
                    let scores = after.into_iter().filter_map(|mut g| {
                        g.run();
                        let harm = self.harm(&g, d.player);
                        // Mana that has to be turned into other mana again is worse than any other.
                        let (plan, score) = g.purse()?.0.plan(&mut g.no_means())?;
                        Some((harm + score.0, plan.len(), score))
                    });
                    Some((scores.min()?, i))
                };
                let best = (0..options.len()).filter_map(best).min();
                let best = best.map(|b| Answer::Choose(b.1));
                let best = best.or_else(|| self.look_ahead(base, true));
                let best = best.or_else(|| self.look_ahead(base, false));
                let color = d.reason == Reason::ManaColor;
                best.or_else(|| {
                    (0..options.len()).find(|i| color && self.is_in_sight(*i)).map(Answer::Choose)
                })
            }
            Reason::SpendMana => {
                let coin = self.next_coin()?;
                let Kind::Choose { options, .. } = &d.kind else { return None };
                // Mana that is spent on making mana may be what the rest needs.
                let other = self.pays_for_mana() && !self.is_in_sight(coin);
                let other = other.then(|| (0..options.len()).find(|i| self.is_in_sight(*i)));
                let coin = other.flatten().unwrap_or(coin);
                let spare = |i: &usize| self.leaves_more(options, *i, coin) && self.is_in_sight(*i);
                let spare = (0..options.len()).find(spare);
                Some(Answer::Choose(spare.unwrap_or(coin)))
            }
            _ => None,
        }
    }

    /// Whether spending the `i`th of these on making mana leaves more of what the rest needs than
    /// spending that `other` one.
    fn leaves_more(&self, options: &[Choice], i: usize, other: usize) -> bool {
        if i == other || !self.pays_for_mana() {
            return false;
        }
        let Some((needs, p)) = self.frames.iter().find_map(|f| match f {
            Frame::Pay(f) => Some((&f.mana, f.player)),
            _ => None,
        }) else {
            return false;
        };
        let met = |i: usize| {
            let mut pool = self.player(p).mana.clone();
            if let Choice::Spend { .. } = options[i] {
                pool.iter().position(|m| spending(m) == options[i]).map(|at| pool.remove(at));
            }
            let mut met = 0;
            for need in needs.iter().filter(|n| **n != Need::Any) {
                if let Some(at) = pool.iter().position(|m| need.met_by(m)) {
                    pool.remove(at);
                    met += 1;
                }
            }
            met
        };
        met(i) > met(other)
    }
    /// Whether this would only turn mana into other mana again and again: the same source has done it
    /// more often than there is mana to pay.
    fn goes_in_circles(&self, d: &Decision, a: &Answer) -> bool {
        let (Kind::Choose { options, .. }, Answer::Choose(i)) = (&d.kind, a) else { return false };
        let Some(Choice::Activate { obj, .. }) = options.get(*i) else { return false };
        let journals = self.frames.iter().filter_map(|f| match f {
            Frame::Announce(f) => Some(&f.journal),
            _ => None,
        });
        let used: BTreeSet<u64> =
            journals.flatten().filter(|e| e.source == *obj).map(|e| e.serial).collect();
        let needs = self.frames.iter().map(|f| match f {
            Frame::Pay(f) => f.mana.len(),
            _ => 0,
        });
        used.len() > needs.sum::<usize>() + 1
    }
    /// Whether this pays for an ability that makes as much mana as there is then: "double the amount
    /// of each type of unspent mana you have". [CR 701.10f]
    fn counts_what_is_left(&self) -> bool {
        let mut frames = self.frames.iter().rev().skip_while(|f| !matches!(f, Frame::Pay(_)));
        let Some(Frame::ManaAbility(m)) = frames.nth(1) else { return false };
        m.ability.body.effects.iter().any(
            |e| matches!(e, Effect::AddManaOf { count: Value::Unspent(_, who), .. } if *who == Ref::You),
        )
    }
    /// Whether what is being paid for could still be paid for after this answer.
    fn is_in_sight(&self, i: usize) -> bool {
        let mut then = self.clone();
        then.submit(Answer::Choose(i)).is_ok() && {
            then.run();
            // If it gives up, that says nothing.
            let mut left = 40;
            then.leads_to_payment(&mut left) && left > 0
        }
    }
    /// What `payment_advice` finds by several mana abilities that cost mana, if nothing is given up
    /// for it but mana, and permanents that are tapped.
    fn as_advised(&self, d: &Decision) -> Option<Answer> {
        let c = self.payment_advice()?;
        let Kind::Choose { options, .. } = &d.kind else { return None };
        if let Choice::Activate { obj, ability } = c {
            let cost = &self.activated(obj, ability as usize).cost;
            if !cost.iter().all(|c| matches!(c, Cost::Tap | Cost::Mana(_))) {
                return None;
            }
        }
        options.iter().position(|o| *o == c).map(Answer::Choose)
    }

    fn no_means(&self) -> Means {
        let changers = self.cost_changers();
        Means { abilities: vec![], sources: Sources::pool(vec![]), changers }
    }

    /// The option to take while mana abilities can be activated, or whether it is worth trying out
    /// what these can do together.
    fn next_source(&self) -> Result<usize, bool> {
        let mut left = usize::MAX;
        self.next_source_counted(&mut left, false)
    }
    /// The same, taking the copies this needs from those that are left. If it `keeps` everything, only
    /// ways to pay count that give up nothing.
    fn next_source_counted(&self, left: &mut usize, keeps: bool) -> Result<usize, bool> {
        let (purse, pay) = self.purse().ok_or(false)?;
        *left = left.saturating_sub(purse.copies);
        let Some((plan, score)) = purse.plan(&mut self.no_means()) else {
            return Err(purse.unclear);
        };
        if keeps && score.0.gives_up > 0 {
            return Err(true);
        }
        let Some(Frame::Pay(f)) = self.frames.last() else { return Err(false) };
        let ways = || plan.iter().map(|(s, w)| (s, &purse.sources[*s].ways[*w]));
        // Something else that has to be paid needs one of these as well.
        let taken = self.taken_by_others(f);
        if ways().any(|(s, _)| taken.contains(&purse.sources[*s].obj)) {
            return Err(true);
        }
        if let Some(i) = ways().find_map(|(_, w)| w.act) {
            return Ok(i);
        }
        // There is enough mana, but the rest of the cost might not be payable yet.
        let payable = self.can_pay_others(f.player, &f.others, &f.scope);
        if payable { Ok(pay) } else { Err(true) }
    }
    /// What might be needed for the other costs.
    fn taken_by_others(&self, f: &Pay) -> Vec<ObjId> {
        let each = f.others.iter().flat_map(|c| match c {
            Cost::Tap => vec![f.scope.source],
            Cost::TapUntapped(pick)
            | Cost::Sacrifice(pick)
            | Cost::Discard(pick)
            | Cost::Exile(pick)
            | Cost::PutInGraveyard(pick)
            | Cost::Return(pick) => self.payment_candidates(f.player, c, pick, &f.scope),
            _ => vec![],
        });
        each.collect()
    }

    /// What there is to pay with, and the option that pays, while mana abilities can be activated.
    fn purse(&self) -> Option<(Purse<'_>, usize)> {
        let d = self.decision().filter(|d| d.reason == Reason::ManaAbilities)?;
        let (Kind::Choose { options, .. }, Some(Frame::Pay(f))) = (&d.kind, self.frames.last())
        else {
            return None;
        };
        if !matches!(f.stage, PayStage::Window) {
            return None;
        }
        let p = f.player;
        let mut needs = f.mana.clone();
        if let Some(by) = f.assisted_by {
            without_generic(&mut needs, self.usable(&self.pool(by), &f.scope).len());
        }
        let changes = self.more_mana_than_it_says();
        let (taken, about) = (self.taken_by_others(f), self.what_it_is_about(f));
        let mut unclear = !taken.is_empty();
        let mut copies = 0;
        let mut sources: Vec<Source> = vec![];
        let mut known = Producers::new();
        for (i, c) in options.iter().enumerate() {
            let Choice::Activate { obj, ability } = *c else { continue };
            let a = self.activated(obj, ability as usize);
            // `mana_made` doesn't tell what else it does, such as damage.
            let only_mana = |e: &Effect| {
                matches!(
                    e,
                    Effect::AddMana(_) | Effect::AddManaTo { .. } | Effect::AddManaOf { .. }
                )
            };
            let simple = a.cost == [Cost::Tap]
                && !changes
                && a.body.effects.iter().all(only_mana)
                && self.chars(obj).triggered().next().is_none();
            let made = simple.then(|| self.mana_made(obj, p, a, &mut known)).flatten();
            let found = match made {
                Some(made) => vec![(made, Harm::default())],
                None => match self.outcomes(self.frames.len(), Answer::Choose(i)) {
                    Some(all) => {
                        copies += all.len();
                        let before = &self.player(p).mana;
                        let one = |g: &Game| {
                            let mut made = g.player(p).mana.clone();
                            for m in before {
                                made.iter().position(|x| x == m).map(|i| made.remove(i));
                            }
                            (made.into_iter().map(|m| vec![m]).collect(), self.harm(g, p))
                        };
                        all.iter().map(one).collect()
                    }
                    None => {
                        copies += 1;
                        unclear = true;
                        continue;
                    }
                },
            };
            let fixed = |e: &Effect| match e {
                Effect::AddManaOf { count, .. } => matches!(count, Value::N(_)),
                _ => true,
            };
            let varies = i32::from(!a.body.effects.iter().all(fixed));
            for (made, harm) in found {
                let mana = self.usable(&made, &f.scope).into_owned();
                if mana.is_empty() {
                    continue;
                }
                let way = Way { act: Some(i), mana, helper: None, harm, burden: varies };
                match sources.iter_mut().find(|s| s.obj == obj) {
                    // Its abilities might not be alternatives, but this doesn't count on it.
                    Some(s) => {
                        unclear = true;
                        s.ways.push(way);
                    }
                    None => sources.push(Source { obj, ways: vec![way], class: 0 }),
                }
            }
        }
        let mut exiles = vec![];
        for h in self.helpers(p, &f.cost, &f.scope) {
            if h.exile {
                exiles.push(h);
            } else if !sources.iter().any(|s| s.obj == h.obj) {
                let obj = h.obj;
                let way = Way {
                    act: None,
                    mana: vec![],
                    helper: Some(h),
                    harm: Harm::default(),
                    burden: 0,
                };
                sources.push(Source { obj, ways: vec![way], class: 0 });
            }
        }
        let cants: Vec<_> = self.cants().collect();
        let mut classes = BTreeMap::new();
        for s in &mut sources {
            let stuck = cants.iter().any(|(scope, c)| {
                matches!(c, Cant::UntapInStep(what) if self.has_qualities(s.obj.into(), what, scope))
            });
            let mut burden = self.burden(s.obj, p);
            if taken.contains(&s.obj) || about.contains(&s.obj) {
                burden += 60;
            }
            let hurts = s.ways.iter().any(|w| w.harm > Harm::default());
            for w in &mut s.ways {
                let colorless = w.mana.iter().flatten().all(|m| m.kind == ManaType::Colorless);
                w.burden += burden - i32::from(hurts && w.harm == Harm::default() && colorless);
                w.harm.gives_up += self.deadly(p, w.harm);
                w.harm.gives_up += if stuck { STAYS_TAPPED } else { 0 };
            }
            let ways: Vec<_> = s
                .ways
                .iter()
                .map(|w| {
                    let mana = w.mana.iter().map(|v| {
                        let one = |m: &Mana| (m.kind, m.snow, m.rider.is_some());
                        v.iter().map(one).collect::<Vec<_>>()
                    });
                    (mana.collect::<Vec<_>>(), w.harm, w.burden, w.helper.is_some())
                })
                .collect();
            let key = (self.chars(s.obj).name.clone(), ways);
            let n = classes.len();
            s.class = *classes.entry(key).or_insert(n);
        }
        let purse = Purse {
            game: self,
            player: p,
            scope: &f.scope,
            needs,
            pool: self.usable(&self.pool(p), &f.scope).into_owned(),
            exiles,
            sources,
            wants: vec![],
            unclear,
            copies,
        };
        Some((Purse { wants: self.wanted(&purse), ..purse }, options.len() - 1))
    }

    /// The other cards that this player could cast soon and pay for now: those that something depends
    /// on. Later in the turn, or in somebody else's, that is only what can be cast then.
    fn wanted(&self, purse: &Purse) -> Vec<(Scope, Vec<Cost>)> {
        let p = purse.player;
        let main = self.turn.active == p && self.turn.step <= Step::PostcombatMain;
        let mut means = self.no_means();
        let all = purse.sources.iter().flat_map(Source::any).chain(purse.pool.iter().cloned());
        means.sources = Sources::pool(all.collect());
        let leaders = self.command.iter().filter(|o| self.obj(**o).owner == p);
        let leaders = leaders.filter(|o| self.is_commander(**o));
        let mut names = BTreeSet::new();
        let mut out = vec![];
        for o in self.player(p).hand.iter().chain(leaders).copied() {
            let c = self.chars(o);
            let now = c.is(CardType::Instant) || c.has(Keyword::Flash);
            let Some(cost) = c.mana_cost.clone().filter(|_| main || now) else { continue };
            if o == purse.scope.source || c.is(CardType::Land) || !names.insert(c.name.clone()) {
                continue;
            }
            let scope = Scope::new(o, p).paying(Paying::Cast);
            let cost = vec![Cost::Mana(cost)];
            if self.could_pay_with(p, &cost, &scope, &means) {
                out.push((scope, cost));
            }
        }
        out
    }

    /// How much a permanent would be missed until its controller's next untap step.
    fn burden(&self, o: ObjId, p: PlayerId) -> i32 {
        let c = self.chars(o);
        let mut n = 1;
        if c.is(CardType::Creature) {
            // It could attack or block, until blockers have been declared in another player's turn.
            let over = self.turn.active != p && self.turn.step >= Step::DeclareBlockers;
            n += if over { 4 } else { 20 };
        } else if !c.is(CardType::Land) {
            n += 3;
        }
        let other = |a: &Activated| a.zone == Zone::Battlefield && !a.is_mana_ability();
        if c.activated().any(|(_, a)| other(a)) {
            n += 6;
        }
        let on_it = |x: &&ObjId| self.obj(**x).attached == Some(o.into());
        n + if self.battlefield.iter().any(|x| on_it(&x)) { 5 } else { 0 }
    }
    /// The source of the ability that is being paid for, and what the spell or ability targets: a
    /// land that is about to become a creature isn't tapped for that.
    fn what_it_is_about(&self, f: &Pay) -> Vec<ObjId> {
        let mut out = vec![f.scope.source];
        for x in &self.frames {
            if let Frame::Announce(a) = x {
                let targets = a.announced.parts.iter().flat_map(|p| p.targets.iter().flatten());
                out.extend(targets.filter_map(|e| e.object()));
            }
        }
        out
    }

    /// What a player has lost for good since this, apart from what was tapped: life, permanents,
    /// cards, and counters.
    fn harm(&self, after: &Game, p: PlayerId) -> Harm {
        let less = |a: usize, b: usize| a.saturating_sub(b) as i32;
        let (was, is) = (self.player(p), after.player(p));
        let mut hurts = (was.life - is.life).max(0);
        for q in self.opponents_of(p) {
            hurts += (after.player(q).life - self.player(q).life).max(0);
        }
        let cards = |x: &Player| x.hand.len();
        let mut gives_up = 6 * less(cards(was), cards(is));
        let energy = |g: &Game| g.counters_on(p.into(), &ENERGY) as usize;
        gives_up += less(energy(self), energy(after));
        for o in self.controlled_by(p) {
            if !after.battlefield.contains(&o) {
                gives_up += if self.obj(o).kind.is_token() { 2 } else { 4 };
                continue;
            }
            let (a, b) = (&self.obj(o).counters, &after.obj(o).counters);
            let kinds: BTreeSet<_> = a.keys().chain(b.keys()).collect();
            let count = |c: &crate::types::Counters, k| c.get(k).copied().unwrap_or(0);
            let changed = kinds.iter().map(|k| count(a, *k).abs_diff(count(b, *k)) as i32);
            hurts += 2 * changed.sum::<i32>();
        }
        // Whatever triggers from it is rarely good.
        let waits = |g: &Game| g.triggered.len() + g.stack.len();
        Harm { gives_up, hurts: hurts + less(waits(after), waits(self)) }
    }

    fn deadly(&self, p: PlayerId, harm: Harm) -> i32 {
        if harm.hurts > 0 && harm.hurts >= self.player(p).life { DEADLY } else { 0 }
    }

    /// A copy that asks about every choice, even if there is only one option: it would go on paying
    /// by itself after the last source.
    fn to_try_out(&self) -> Game {
        let mut g = self.clone();
        if g.config.auto_forced {
            Arc::make_mut(&mut g.config).auto_forced = false;
        }
        g
    }
    /// Answer, and whatever comes then with a single answer that isn't about mana.
    fn answer_and_go_on(&mut self, a: Answer) -> Option<()> {
        self.answer_until(a, |_| false).map(|_| ())
    }
    /// The same, but whether it stopped where this `is_at_window`.
    fn answer_up_to(&mut self, base: usize, a: Answer) -> Option<bool> {
        self.answer_until(a, |g| g.is_at_window(base))
    }
    fn answer_until(&mut self, mut a: Answer, enough: impl Fn(&Game) -> bool) -> Option<bool> {
        loop {
            self.submit(a).ok()?;
            if self.run_until(&enough) {
                return Some(true);
            }
            let d = self.decision()?;
            match d.next(&[]) {
                Next::Done(only) if !matches!(d.reason, Reason::ManaAbilities) => a = only,
                _ => return Some(false),
            }
        }
    }

    /// How to pay for a hybrid symbol of what is being announced: what comes before the payment,
    /// such as targets, is answered in any way to find out. [CR 601.2b]
    fn best_symbol(&self, d: &Decision) -> Option<Answer> {
        let Kind::Choose { options, .. } = &d.kind else { return None };
        let mut left = 60;
        let mut best: Option<(Score, usize)> = None;
        for i in 0..options.len() {
            let mut open = vec![(self.to_try_out(), Answer::Choose(i))];
            while let Some((mut g, answer)) = open.pop() {
                if left == 0 {
                    return None;
                }
                left -= 1;
                if g.answer_and_go_on(answer).is_none() {
                    continue;
                }
                let now = g.decision()?.clone();
                match (&now.kind, now.reason) {
                    _ if now.player != d.player => {}
                    (_, Reason::Priority | Reason::UndoMana) => {}
                    (_, Reason::ManaAbilities) => {
                        let Some((purse, _)) = g.purse() else { continue };
                        let Some((_, score)) = purse.plan(&mut g.no_means()) else { continue };
                        if best.as_ref().is_none_or(|b| (&score, i) < (&b.0, b.1)) {
                            best = Some((score, i));
                        }
                    }
                    (Kind::Choose { options, .. }, Reason::HowToPay) if !offers_life(&now) => {
                        let each = (0..options.len()).map(Answer::Choose);
                        open.extend(each.map(|a| (g.clone(), a)));
                    }
                    _ => {
                        let mut picks = vec![];
                        let any = loop {
                            match now.next(&picks) {
                                Next::Done(a) => break a,
                                Next::Pick(_) => picks.push(0),
                            }
                        };
                        open.push((g, any));
                    }
                }
            }
        }
        best.map(|b| Answer::Choose(b.1))
    }

    /// Whether the next step is to ask which mana ability to activate for the payment that is this deep,
    /// and nothing can come in between.
    fn is_at_window(&self, base: usize) -> bool {
        let Some(Frame::Pay(f)) = self.frames.last() else { return false };
        self.frames.len() == base
            && matches!(f.stage, PayStage::Window)
            && !f.mana.is_empty()
            && self.answer.is_none()
            && self.unseen.is_empty()
            && self.first_drawn.is_empty()
            && self.stand_in.is_none()
            && self.players.iter().all(Player::is_playing)
            && self.decisions < self.config.decision_limit
    }
    /// The games in which paying goes on once this has been answered, one for each choice of mana.
    /// `None` if something else has to be chosen. They are left just before the question which mana
    /// ability comes next: to find out what all of them could do takes longer than all the rest.
    fn outcomes(&self, base: usize, first: Answer) -> Option<Vec<Game>> {
        let (mut open, mut out) = (vec![(self.to_try_out(), first)], vec![]);
        while let Some((mut g, answer)) = open.pop() {
            if g.answer_up_to(base, answer)? {
                out.push(g);
                continue;
            }
            let d = g.decision().filter(|d| d.player == self.decision().unwrap().player)?;
            match (&d.kind, d.reason) {
                (_, Reason::ManaAbilities) if g.frames.len() == base => out.push(g),
                (Kind::Choose { options, .. }, Reason::ManaColor | Reason::HowToPay) => {
                    if offers_life(d) || open.len() + out.len() + options.len() > 200 {
                        return None;
                    }
                    let each = (0..options.len()).map(Answer::Choose);
                    open.extend(each.map(|a| (g.clone(), a)));
                }
                _ => return None,
            }
        }
        Some(out)
    }

    // ---- Abilities that cost mana, and others that a plan can't include ----

    /// Try what leads to paying in the fewest steps. First only which abilities that cost mana to
    /// use, whose own costs are paid like any other; then everything.
    /// If it `keeps` everything, only the former, and only what gives up nothing.
    fn look_ahead(&self, base: usize, keeps: bool) -> Option<Answer> {
        if self.frames.len() == base && !self.enough_at_best(keeps) {
            return None;
        }
        for (guided, tries) in [(true, TRIES), (false, TRIES)] {
            if keeps && !guided {
                return None;
            }
            let how = Search { guided, keeps };
            let mut tries = tries;
            'deeper: for depth in 1..=if guided { 4 } else { 6 } {
                for a in self.steps(base, how, &mut tries) {
                    if self.leads_there(a.clone(), base, depth, how, &mut tries) {
                        return Some(a);
                    }
                    if tries == 0 {
                        break 'deeper;
                    }
                }
            }
        }
        None
    }
    /// Whether something changes what permanents make, or adds to it.
    fn more_mana_than_it_says(&self) -> bool {
        let on_field = self.battlefield.iter().filter(|o| self.has_kind(**o, Has::Triggered));
        let on_field = on_field.flat_map(|o| self.chars(*o).triggered()).map(|(_, a)| a);
        let mut triggers = on_field.chain(self.delayed.iter().map(|d| &d.ability));
        self.may_change_mana() || triggers.any(|a| a.is_mana_ability())
    }
    /// Whether the mana would do if every source made all it can, whatever that costs. True as well
    /// if there is no telling.
    fn enough_at_best(&self, keeps: bool) -> bool {
        let (Some(d), Some(Frame::Pay(f))) = (self.decision(), self.frames.last()) else {
            return true;
        };
        let Kind::Choose { options, .. } = &d.kind else { return true };
        if self.more_mana_than_it_says() || f.assisted_by.is_some() {
            return true;
        }
        let mut known = Producers::new();
        let mut made: BTreeMap<ObjId, (usize, Vec<Mana>)> = BTreeMap::new();
        for c in options {
            let Choice::Activate { obj, ability } = *c else { continue };
            let a = self.activated(obj, ability as usize);
            if keeps && gives_up(&a.cost) {
                continue;
            }
            let all = self.mana_made(obj, f.player, a, &mut known);
            let Some(all) = all.filter(|_| a.cost.contains(&Cost::Tap)) else { return true };
            let most = made.entry(obj).or_default();
            most.0 = most.0.max(all.len());
            most.1.extend(all.into_iter().flatten());
        }
        let made = made.into_values().flat_map(|(n, any)| vec![any; n]);
        let all: Vec<_> = self.pool(f.player).into_iter().chain(made).collect();
        covers(&f.mana, &self.usable(&all, &f.scope), &self.helpers(f.player, &f.cost, &f.scope))
    }
    fn leads_there(
        &self,
        a: Answer,
        base: usize,
        depth: usize,
        how: Search,
        tries: &mut usize,
    ) -> bool {
        if *tries == 0 {
            return false;
        }
        *tries -= 1;
        let mut g = self.to_try_out();
        if g.answer_and_go_on(a).is_none() {
            return false;
        }
        let Some(d) = g.decision() else { return false };
        if d.player != self.decision().unwrap().player || g.frames.len() < base {
            return false;
        }
        let paying = d.reason == Reason::ManaAbilities;
        // It can be paid with what there is, or it is clear how to go on.
        if paying && g.frames.len() == base && g.next_source_counted(tries, how.keeps).is_ok() {
            return true;
        }
        let costs = usize::from(paying && (!how.guided || g.frames.len() == base));
        let steps = if depth > costs { g.steps(base, how, tries) } else { vec![] };
        steps.into_iter().any(|a| g.leads_there(a, base, depth - costs, how, tries))
    }
    /// The answers that are worth trying: the options that differ, the least missed first.
    fn steps(&self, base: usize, how: Search, tries: &mut usize) -> Vec<Answer> {
        let Some(d) = self.decision() else { return vec![] };
        let Kind::Choose { options, reverses } = &d.kind else { return vec![] };
        let known = [Reason::ManaAbilities, Reason::ManaColor, Reason::SpendMana, Reason::HowToPay];
        if !known.contains(&d.reason) || offers_life(d) {
            return vec![];
        }
        let guided = how.guided && d.reason == Reason::ManaAbilities;
        if guided && self.frames.len() > base {
            let next = self.next_source_counted(tries, how.keeps);
            return next.ok().map(Answer::Choose).into_iter().collect();
        }
        let costs_mana = |o: ObjId, n: u32| {
            let cost = &self.activated(o, n as usize).cost;
            cost.iter().any(|c| matches!(c, Cost::Mana(_)))
        };
        let mut seen = BTreeSet::new();
        let mut out = vec![];
        for (i, c) in options.iter().enumerate().filter(|(i, _)| Some(*i) != *reverses) {
            let burden = match c {
                Choice::Activate { obj, ability } => {
                    if guided && !costs_mana(*obj, *ability) {
                        continue;
                    }
                    if how.keeps && gives_up(&self.activated(*obj, *ability as usize).cost) {
                        continue;
                    }
                    let burden = self.burden(*obj, d.player);
                    if !seen.insert((self.chars(*obj).name.clone(), *ability, burden)) {
                        continue;
                    }
                    burden
                }
                Choice::Pay if guided => continue,
                _ => 0,
            };
            out.push((burden, i));
        }
        out.sort_unstable();
        out.into_iter().map(|(_, i)| Answer::Choose(i)).collect()
    }

    /// Which mana to spend on the next part of the cost, or what to tap instead: what is there
    /// already, then what leaves the most to do. Which card to exile is only decided here if all of
    /// them have to go or they are alike.
    fn next_coin(&self) -> Option<usize> {
        let d = self.decision()?;
        let (Kind::Choose { options, .. }, Some(Frame::Pay(f))) = (&d.kind, self.frames.last())
        else {
            return None;
        };
        let PayStage::Mana { chosen, .. } = &f.stage else { return None };
        let p = f.player;
        let exiles = |c: &Choice| match c {
            Choice::Instead(o) => self.obj(*o).zone != Zone::Battlefield,
            _ => false,
        };
        if options.iter().all(exiles) {
            let name = |c: &Choice| match c {
                Choice::Instead(o) => Some(self.chars(*o).name.clone()),
                _ => None,
            };
            let alike = options.iter().all(|c| name(c) == name(&options[0]));
            let all = options.len() + chosen.len() <= f.mana.len();
            return (alike || all).then_some(0);
        }
        let mut pool = self.player(p).mana.clone();
        for c in chosen {
            if let Coin::Mana(m) = c {
                pool.iter().position(|x| x == m).map(|i| pool.remove(i));
            }
        }
        let mut means = self.no_means();
        let more = self.means(p).sources.simple(self.player(p).mana.len());
        let purse = Purse {
            game: self,
            player: p,
            scope: &f.scope,
            needs: vec![],
            pool: pool.iter().map(|m| vec![m.clone()]).chain(more.iter().cloned()).collect(),
            exiles: vec![],
            sources: vec![],
            wants: vec![],
            unclear: false,
            copies: 0,
        };
        let wants = self.wanted(&purse);
        let mut score = |c: &Choice| match c {
            Choice::Spend { kind, special, snow, .. } => {
                let mut rest = pool.clone();
                let like =
                    |m: &Mana| (m.kind, m.snow, m.rider.is_some()) == (*kind, *snow, *special);
                rest.iter().position(like).map(|i| rest.remove(i));
                let same = rest.iter().filter(|m| m.kind == *kind).count();
                let rest = rest.into_iter().map(|m| vec![m]);
                means.sources = Sources::pool(rest.chain(more.iter().cloned()).collect());
                let castable = |(s, c): &&(Scope, Vec<Cost>)| self.could_pay_with(p, c, s, &means);
                let castable = wants.iter().filter(castable).count();
                (0, Reverse(castable), !special, *snow, Reverse(same))
            }
            Choice::Instead(o) => {
                let missed = 1 + self.burden(*o, p) - i32::from(self.is_summoning_sick(*o));
                (missed, Reverse(0), false, false, Reverse(0))
            }
            _ => (i32::MAX, Reverse(0), false, false, Reverse(0)),
        };
        (0..options.len()).min_by_key(|i| score(&options[*i]))
    }
}
