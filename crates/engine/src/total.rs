//! What casting a spell or activating an ability costs in total (CR 118.7, 601.2f).

use crate::{
    announce::{Need, reduce, split_cost},
    card::{
        Ability, Activated, Adjust, Affected, Chosen, Condition, Cost, CostChange, Slot, Value,
    },
    eval::{Paying, Scope},
    kinds::Has,
    state::{Game, Zone, is_paid_as, paid_as},
    types::{
        Color, ColorSet, Entity, EnumSet, Flag, ManaCost, ManaSymbol, ManaType, ObjId, PlayerId,
    },
    words::{Word, about_targets},
};
use serde::{Deserialize, Serialize};
use std::{collections::BTreeMap, sync::Arc};

/// An ability or effect that changes costs: its scope and which one it is.
pub(crate) type Changer = (Scope, usize, Arc<CostChange>);

/// What changes the costs of other things, collected once for many costs.
#[derive(Clone, Default)]
pub(crate) struct Changers {
    pub(crate) costs: Vec<Changer>,
    /// Some ability lets mana be spent as though it were something else.
    pub(crate) any_mana: bool,
}

/// One cost reduction about to be applied. [CR 601.2f]
#[derive(Clone, PartialEq, Hash, Debug, Serialize, Deserialize)]
pub struct Reduction {
    pub(crate) source: ObjId,
    pub(crate) ability: usize,
    mana: ManaCost,
    colored_only: bool,
    leaves_one: bool,
}

impl Reduction {
    /// The first symbol of which the player still chooses a half, and the halves that would take
    /// something off, or the first one if neither would. [CR 118.7e]
    pub(crate) fn halves(&self, mana: &[Need]) -> Option<(usize, Vec<ManaSymbol>)> {
        let mut all = self.mana.0.iter().enumerate().map(|(i, m)| (i, m.as_reduction()));
        let (i, mut halves) = all.find(|(_, halves)| halves.len() > 1)?;
        let first = halves[0];
        halves.retain(|half| {
            let mut left = mana.to_vec();
            reduce(&mut left, &ManaCost(vec![*half]), self.colored_only, 0);
            left.len() < mana.len()
        });
        Some((i, if halves.is_empty() { vec![first] } else { halves }))
    }
    pub(crate) fn settle(&mut self, i: usize, half: ManaSymbol) {
        self.mana.0[i] = half;
    }
    pub(crate) fn apply(&self, mana: &mut Vec<Need>) {
        let least = if self.leaves_one { mana.len().min(1) } else { 0 };
        reduce(mana, &self.mana, self.colored_only, least);
    }
}

/// Apply reductions in the order that saves the most: first those that can't reduce
/// everything.
pub(crate) fn cheapest(mana: &mut Vec<Need>, mut left: Vec<Reduction>) {
    left.sort_by_key(|r| !(r.colored_only || r.leaves_one));
    left.iter().for_each(|r| r.apply(mana));
}

/// Whether it matters which of these is applied first. [CR 601.2f]
pub(crate) fn order_matters(mana: &[Need], left: &[Reduction]) -> bool {
    let (mut best, mut worst) = (mana.to_vec(), mana.to_vec());
    cheapest(&mut best, left.to_vec());
    let mut last = left.to_vec();
    last.sort_by_key(|r| r.colored_only || r.leaves_one);
    last.iter().for_each(|r| r.apply(&mut worst));
    best != worst
}

/// The least that can be left, whichever halves of hybrid symbols are chosen. If that can be
/// different mana, as much of any type. [CR 118.7e]
fn least_left(mana: &[Need], left: Vec<Reduction>) -> Vec<Need> {
    let open = left.iter().enumerate().find_map(|(n, r)| Some((n, r.halves(mana)?)));
    let Some((n, (i, halves))) = open else {
        let mut mana = mana.to_vec();
        cheapest(&mut mana, left);
        return mana;
    };
    let each = halves.into_iter().map(|half| {
        let mut left = left.clone();
        left[n].settle(i, half);
        least_left(mana, left)
    });
    let mut each: Vec<_> = each.collect();
    let least = each.iter().map(Vec::len).min().unwrap_or(0);
    each.retain(|m| m.len() == least);
    each.dedup();
    if each.len() == 1 { each.remove(0) } else { vec![Need::Any; least] }
}

impl Game {
    /// The abilities that change costs of other things.
    pub(crate) fn cost_changers(&self) -> Changers {
        let mut out = Changers::default();
        for w in self.working(&[Has::AnyMana, Has::CostChange]) {
            out.any_mana |= matches!(w.ability, Ability::AnyMana { .. });
            let c = changer(w.ability, w.index, || w.scope().into_owned());
            out.costs.extend(c.filter(|(_, _, c)| c.of != Affected::This));
        }
        out
    }

    /// Those that apply to what is being paid for, how many times, and the scope for
    /// their values. While the targets aren't chosen yet (`guess`), any reduction that
    /// depends on them might apply.
    fn changes_for(&self, all: &[Changer], s: &Scope, guess: bool) -> Vec<(Changer, usize)> {
        // With what is taken to be paid with.
        let c = self.chars(s.source);
        let own_scope = |o, i| {
            let (slots, assumed) = (s.slots.clone(), s.assumed.clone());
            Scope {
                you: s.you,
                slots,
                assumed,
                modes: s.modes,
                ..self.own_scope(o).given(c.ability_id(i))
            }
        };
        let own = self.abilities_of(s.source);
        let own = own.filter_map(|(o, i, a)| changer(a, i, || own_scope(o, i)));
        let own = own.filter(|(_, _, c)| c.of == Affected::This);
        let applies = |(from, i, c): Changer| {
            let open = guess && matches!(c.by, Adjust::Less { .. } | Adjust::LessLike(_));
            let scope = self.affects(&c.of, &from, s, open)?;
            let holds = |c: &Condition| {
                open && self.is_open_condition(c, s.source) || self.holds(c, &scope)
            };
            if !c.only_if.as_ref().is_none_or(holds) {
                return None;
            }
            let n = match &c.times {
                Value::ActivationSymbols(of) => self.symbols_to_activate(of, s),
                times => self.count(times, &scope),
            };
            (n > 0).then_some(((from, i, c), n))
        };
        let of_ability = self.changes_said(s).into_iter().filter_map(|(from, i, c)| {
            // While its targets aren't chosen, whatever they could make it cost less.
            let hopeful = guess && !matches!(c.by, Adjust::More(_));
            let holds = |c: &Condition| hopeful && about_targets(c) || self.holds(c, &from);
            if !c.only_if.as_ref().is_none_or(holds) {
                return None;
            }
            let n = if hopeful && about_targets(&c.times) {
                MANY_TIMES
            } else {
                self.count(&c.times, &from)
            };
            (n > 0).then_some(((from, i, c), n))
        });
        let mut found: Vec<_> = own.chain(all.iter().cloned()).filter_map(applies).collect();
        found.extend(of_ability);
        found
    }

    /// The activated ability that is being paid for.
    pub(crate) fn activating(&self, s: &Scope) -> Option<&Activated> {
        let (Paying::Activate { .. }, Some(this)) = (s.paying, s.this) else { return None };
        let c = self.chars(s.source);
        let i = c.position(this)?;
        c.activated().find(|(n, _)| *n == i).map(|(_, a)| &**a)
    }
    /// How many mana symbols of these colors its activation cost has. [CR 107.4, 602.1a]
    fn symbols_to_activate(&self, of: &[Color], s: &Scope) -> usize {
        let cost = self.activating(s).map_or(&[][..], |a| &a.cost);
        let of = EnumSet::of(of);
        let symbols = cost.iter().map(|c| match c {
            Cost::Mana(m) | Cost::Waterbend(m) => m.symbols_of(of),
            _ => 0,
        });
        symbols.sum()
    }
    /// What the ability that is being activated says about its own cost. [CR 601.2f, 602.2b]
    fn changes_said(&self, s: &Scope) -> Vec<Changer> {
        let (Paying::Activate { .. }, Some(this)) = (s.paying, s.this) else { return vec![] };
        let c = self.chars(s.source);
        let Some(i) = c.position(this) else { return vec![] };
        let said = c.activated().find(|(n, _)| *n == i).map(|(_, a)| &a.costs[..]);
        said.unwrap_or_default().iter().map(|c| (s.clone(), i, c.clone())).collect()
    }

    pub(crate) fn pays_life_for_mana(&self) -> bool {
        self.working(&[Has::LifeFor]).next().is_some()
    }
    /// With the choice to pay life for some of the mana. [CR 118.9]
    pub(crate) fn with_life_for_mana(&self, p: PlayerId, cost: &mut Vec<Cost>) {
        let mut colors = ColorSet::EMPTY;
        for w in self.working(&[Has::LifeFor]).filter(|w| w.you == p) {
            if let Ability::LifeFor(v) = w.ability {
                colors = colors.union(EnumSet::of(v));
            }
        }
        if colors != ColorSet::EMPTY {
            life_for_mana(cost, colors);
        }
    }

    /// The increases, as additional parts of the cost. [CR 601.2f]
    pub(crate) fn increases(&self, all: &[Changer], s: &Scope, guess: bool) -> Vec<Cost> {
        let mut out = vec![];
        if s.paying == Paying::Cast {
            // The "commander tax". [CR 903.8]
            let tax = self.chars(s.source).abilities.iter().find_map(|a| match a {
                Ability::CommanderTax(cost) => Some(cost.clone()),
                _ => None,
            });
            let two = || vec![Cost::Mana(ManaCost(vec![ManaSymbol::Generic(2)]))];
            let tax = tax.unwrap_or_else(two);
            out.extend(std::iter::repeat_n(tax, self.times_led(s.you, s.source)).flatten());
        }
        for ((from, _, c), n) in self.changes_for(all, s, guess) {
            if let Adjust::More(more) = &c.by {
                // Fixed now: "you" in them is the one with the ability.
                let scope = Scope { you: s.you, ..from };
                let fixed = more.iter().map(|c| match c {
                    Cost::Life(v) => Cost::Life(Value::N(self.value(v, &scope, None))),
                    other => other.clone(),
                });
                let fixed: Vec<_> = fixed.collect();
                out.extend(std::iter::repeat_n(fixed, n).flatten());
            }
        }
        out
    }
    /// [CR 118.7, 601.2f]
    pub(crate) fn reductions(&self, all: &[Changer], s: &Scope, guess: bool) -> Vec<Reduction> {
        // "Buyback costs cost {2} less" takes nothing from the rest, nor does "flashback costs"
        // from what else is added to these. [CR 118.7, 118.7a]
        let mut generic: BTreeMap<Slot, u32> = BTreeMap::new();
        let one = |((from, ability, c), n): (Changer, usize)| match &c.by {
            Adjust::Less { mana, colored_only, leaves_one } => {
                let mut mana: Vec<_> = std::iter::repeat_n(&mana.0, n).flatten().copied().collect();
                if let Affected::Spells { paid: Some(name), .. } = &c.of
                    && let Some(all) = self.generic_in(name, s)
                {
                    let left = generic.entry(name.clone()).or_insert(all);
                    for m in &mut mana {
                        if let ManaSymbol::Generic(n) = m {
                            *n = (*n).min(*left);
                            *left -= *n;
                        }
                    }
                }
                let (colored_only, leaves_one) = (*colored_only, *leaves_one);
                let source = from.source;
                Some(Reduction { source, ability, mana: ManaCost(mana), colored_only, leaves_one })
            }
            Adjust::LessLike(r) => {
                let costs = self.refs(r, &from).into_iter().filter_map(Entity::object);
                let costs = costs.filter_map(|o| self.chars(o).mana_cost.clone());
                let one = |m: ManaSymbol| match m.as_reduction()[..] {
                    [only] => only,
                    _ => m,
                };
                let mana = costs.flat_map(|c| c.0).map(one).collect();
                let (source, mana) = (from.source, ManaCost(mana));
                Some(Reduction { source, ability, mana, colored_only: false, leaves_one: false })
            }
            _ => None,
        };
        self.changes_for(all, s, guess).into_iter().filter_map(one).collect()
    }
    /// The generic mana in this additional or alternative cost of a spell, as often as it is paid.
    /// `None` if the spell has no such cost.
    fn generic_in(&self, name: &Slot, s: &Scope) -> Option<u32> {
        let c = self.chars(s.source);
        let paid = self.obj(s.source).announced.as_ref().map(|a| &a.paid);
        let of_one = c.abilities.iter().enumerate().filter_map(|(i, a)| {
            let (own, cost) = match a {
                Ability::OptionalCost { name, cost, .. } => (name, cost),
                Ability::AlternativeCost { name: Some(name), cost, .. }
                | Ability::MayCastFrom { name: Some(name), paying: Some(cost), .. } => (name, cost),
                _ => return None,
            };
            let own = paid_as(own, c.ability_id(i).link);
            is_paid_as(&own, name).then(|| {
                let times = paid.and_then(|p| p.get(&own)).copied().unwrap_or(0);
                let times = times + u32::from(times == 0 && s.assumed.contains(&own));
                let each =
                    cost.iter().flat_map(|c| if let Cost::Mana(m) = c { &m.0[..] } else { &[] });
                times
                    * each
                        .map(|m| match m {
                            ManaSymbol::Generic(n) => *n,
                            ManaSymbol::X => s.x.max(0) as u32,
                            _ => 0,
                        })
                        .sum::<u32>()
            })
        });
        of_one.fold(None, |sum, n| Some(sum.unwrap_or(0) + n))
    }
    /// "Each spell that would cost less than N mana costs N mana". Applied to the total
    /// cost after everything else. [CR 601.2f]
    pub(crate) fn least_mana(&self, all: &[Changer], s: &Scope, guess: bool) -> usize {
        let least = |((_, _, c), _): (Changer, usize)| match c.by {
            Adjust::AtLeast(n) => n as usize,
            _ => 0,
        };
        self.changes_for(all, s, guess).into_iter().map(least).max().unwrap_or(0)
    }

    /// The total cost at its cheapest, as far as it can be told. `more` is what makes it cost more.
    pub(crate) fn total_cost(
        &self,
        cost: &[Cost],
        more: &[Cost],
        changers: &Changers,
        s: &Scope,
    ) -> (Vec<Need>, Vec<Cost>) {
        let all = &changers.costs;
        if s.paying == Paying::Else {
            let (mut mana, others) = split_cost(cost, s.x as usize);
            self.settle_x_mana(&mut mana, s);
            if changers.any_mana || self.is_lenient(s) {
                self.loosen(&mut mana, s);
            }
            return (mana, others);
        }
        let (mut mana, others) = split_cost(&[cost, more].concat(), s.x as usize);
        self.settle_x_mana(&mut mana, s);
        mana = least_left(&mana, self.reductions(all, s, true));
        pad(&mut mana, self.least_mana(all, s, true));
        self.only_chosen(&mut mana, s);
        if changers.any_mana || self.is_lenient(s) {
            self.loosen(&mut mana, s);
        }
        (mana, others)
    }

    /// Mana spent as though it were of any color or type. This changes only what can be
    /// spent, so what was spent remains what it was. [CR 609.4b, 118.14]
    pub(crate) fn loosen(&self, mana: &mut [Need], s: &Scope) {
        if let Some(colors_only) = self.spends_any_mana(s) {
            for need in mana.iter_mut() {
                if let Need::Type(t) = need
                    && (*t != ManaType::Colorless || !colors_only)
                {
                    *need = Need::Like(*t);
                }
            }
        }
        if self.spends_colorless(s) {
            for need in mana.iter_mut() {
                if let Need::Type(t) = need {
                    *need = Need::Of(*t, EnumSet::of(&[*t, ManaType::Colorless]));
                }
            }
        }
        let mut rest_colorless = None;
        for w in self.working(&[Has::AnyMana]) {
            let Ability::AnyMana { of, colors_only, spent, like, others_colorless } = w.ability
            else {
                continue;
            };
            let applies = w.you == s.you
                && of.as_ref().is_none_or(|of| self.affects(of, &w.scope(), s, false).is_some());
            for need in mana.iter_mut().filter(|_| applies) {
                let color = |t: ManaType| t != ManaType::Colorless || !colors_only;
                let meant = |t: ManaType| color(t) && (like.is_empty() || like.contains(&t));
                match *need {
                    Need::Type(t) | Need::Of(t, _) if meant(t) && spent.is_empty() => {
                        *need = Need::Like(t);
                    }
                    Need::Type(t) if meant(t) => {
                        *need = Need::Of(t, EnumSet::of(spent).union(EnumSet::of(&[t])));
                    }
                    Need::Of(t, any) if meant(t) => {
                        *need = Need::Of(t, any.union(EnumSet::of(spent)));
                    }
                    _ => {}
                }
            }
            if applies && *others_colorless {
                rest_colorless.get_or_insert(EnumSet::of(spent));
            }
        }
        if self.spends_snow(s) {
            for need in mana.iter_mut() {
                match *need {
                    Need::Type(t) if t != ManaType::Colorless => {
                        *need = Need::OrSnow(t, EnumSet::of(&[t]));
                    }
                    Need::Of(t, any) if t != ManaType::Colorless => *need = Need::OrSnow(t, any),
                    _ => {}
                }
            }
        }
        // "Only" is stronger than whatever says "may". [CR 101.2, 609.4b]
        let Some(spent) = rest_colorless else { return };
        let others = <ManaType as Flag>::ALL.iter().copied().filter(|t| !spent.contains(*t));
        let others: EnumSet<ManaType> = others.collect();
        for need in mana.iter_mut() {
            match *need {
                Need::Type(ManaType::Colorless) => {
                    *need = Need::Of(ManaType::Colorless, others);
                }
                Need::Type(t) | Need::Of(t, _) | Need::Like(t) | Need::OrSnow(t, _)
                    if t != ManaType::Colorless =>
                {
                    *need = Need::Of(t, spent);
                }
                _ => {}
            }
        }
    }

    /// "Spend only mana of the chosen color to activate this ability": what is generic in what it
    /// costs in the end has to be that. [CR 602.1b, 107.4]
    pub(crate) fn only_chosen(&self, mana: &mut [Need], s: &Scope) {
        let (Paying::Activate { .. }, Some(this)) = (s.paying, s.this) else { return };
        let c = self.chars(s.source);
        let Some(Ability::Activated(a)) = c.position(this).map(|i| &c.abilities[i]) else {
            return;
        };
        let Some(slot) = &a.only_mana else { return };
        let only = match self.chosen(slot, &s.clone().given(this)) {
            Some(Chosen::Word(Word::Color(c))) => Need::Type((*c).into()),
            _ => Need::Nothing,
        };
        for need in mana.iter_mut().filter(|n| **n == Need::Any || only == Need::Nothing) {
            *need = only;
        }
    }

    /// See `allows_any_mana`. [CR 609.4b]
    fn spends_any_mana(&self, s: &Scope) -> Option<bool> {
        if s.paying != Paying::Cast {
            return None;
        }
        match self.obj(s.source) {
            o if o.zone == Zone::Stack => o.any_mana,
            o => self.allows_any_mana(s.you, o.id),
        }
    }
    /// The same for colorless mana as though it were of any color.
    fn spends_colorless(&self, s: &Scope) -> bool {
        s.paying == Paying::Cast
            && match self.obj(s.source) {
                o if o.zone == Zone::Stack => o.colorless_as_any,
                o => self.allows_colorless(s.you, o.id),
            }
    }
    /// The same for mana from snow sources.
    fn spends_snow(&self, s: &Scope) -> bool {
        s.paying == Paying::Cast
            && match self.obj(s.source) {
                o if o.zone == Zone::Stack => o.snow_as_any,
                o => self.allows_snow(s.you, o.id),
            }
    }
    fn is_lenient(&self, s: &Scope) -> bool {
        self.spends_any_mana(s).is_some() || self.spends_colorless(s) || self.spends_snow(s)
    }
    /// "Spend only [black] mana on X." [CR 107.3a]
    pub(crate) fn settle_x_mana(&self, mana: &mut [Need], s: &Scope) {
        let only = self.chars(s.source).abilities.iter().find_map(|a| match a {
            Ability::XOnly(kind) => Some(Need::Type(*kind)),
            Ability::XOnlyAmong(kinds) => Some(Need::Of(*kinds.first()?, EnumSet::of(kinds))),
            _ => None,
        });
        let Some(need_of_x) = only.filter(|_| s.x > 0 && s.paying.is_total()) else { return };
        let mut left = s.x;
        for need in mana.iter_mut().filter(|n| **n == Need::Any) {
            if left > 0 {
                *need = need_of_x;
                left -= 1;
            }
        }
        // The most particular ones come first.
        mana.sort_by_key(|n| *n == Need::Any);
    }

    /// Whether this player has cast that many spells this turn.
    pub(crate) fn spells_cast(&self, p: PlayerId) -> usize {
        self.turn.cast.iter().filter(|(by, _)| *by == p).count()
    }
}

/// More than any cost has mana.
const MANY_TIMES: usize = 99;

fn life_for_mana(cost: &mut Vec<Cost>, colors: ColorSet) {
    let mut either = vec![];
    for c in cost.iter_mut() {
        match c {
            Cost::Mana(m) => m.0.retain(|symbol| {
                let one = Cost::Mana(ManaCost(vec![*symbol]));
                let can = one_of(*symbol, colors);
                if can {
                    either.push(Cost::OneOf(vec![vec![one], vec![Cost::Life(Value::N(2))]]));
                }
                !can
            }),
            Cost::OneOf(v) => v.iter_mut().for_each(|part| life_for_mana(part, colors)),
            _ => {}
        }
    }
    cost.extend(either);
}
/// Whether this symbol is one of these colors, or a hybrid one with one of them in it. What life
/// can be paid for anyway doesn't need this.
fn one_of(symbol: ManaSymbol, colors: ColorSet) -> bool {
    use ManaSymbol::*;
    !matches!(symbol, Phyrexian(_) | HybridPhyrexian(..) | LikePhyrexian(_))
        && symbol.colors().intersects(colors)
}

pub(crate) fn pad(mana: &mut Vec<Need>, least: usize) {
    mana.resize(mana.len().max(least), Need::Any);
}

fn changer(a: &Ability, i: usize, scope: impl FnOnce() -> Scope) -> Option<Changer> {
    if let Ability::CostChange(c) = a { Some((scope(), i, c.clone())) } else { None }
}

#[cfg(test)]
mod tests {
    use super::*;

    // "The player may apply them in any order." [CR 601.2f]
    #[test]
    fn the_order_of_reductions() {
        let less = |mana: &str, colored_only, leaves_one| Reduction {
            source: ObjId(1),
            ability: 0,
            mana: mana.parse().unwrap(),
            colored_only,
            leaves_one,
        };
        let cost = |s: &str| split_cost(&[Cost::Mana(s.parse().unwrap())], 0).0;
        let check = |from: &str, by: [Reduction; 2], matters, best: &str| {
            let mut mana = cost(from);
            assert_eq!(order_matters(&mana, &by), matters);
            cheapest(&mut mana, by.to_vec());
            assert_eq!(mana, cost(best));
        };
        // {3} to {1} to {0}, or {3} to {1} to {1}.
        check("{3}", [less("{2}", false, false), less("{2}", false, true)], true, "{0}");
        check("{5}", [less("{2}", false, false), less("{2}", false, true)], false, "{1}");
        // The {W} is taken off by one and generic mana by the other, or {W} by both.
        check("{1}{W}", [less("{W}", false, false), less("{W}", true, false)], true, "{0}");
        check("{1}{W}", [less("{1}", false, false), less("{W}", true, false)], false, "{0}");
    }
}
