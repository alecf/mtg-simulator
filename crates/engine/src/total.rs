//! What casting a spell or activating an ability costs in total (CR 118.7, 601.2f).

use crate::{
    announce::{Need, reduce, split_cost},
    card::{Ability, Adjust, Condition, Cost, CostChange, Filter, Priced, Value},
    eval::{Paying, Scope},
    state::Game,
    types::{Entity, ManaCost, ObjId, PlayerId},
};
use serde::{Deserialize, Serialize};
use std::sync::Arc;

/// An ability that changes costs: whose it is and which one.
pub(crate) type Changer = (ObjId, usize, Arc<CostChange>);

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

impl Game {
    /// The abilities on the battlefield that change costs.
    pub(crate) fn cost_changers(&self) -> Vec<Changer> {
        self.battlefield.iter().flat_map(|o| self.changes_of(*o)).collect()
    }
    fn changes_of(&self, o: ObjId) -> impl Iterator<Item = Changer> + '_ {
        self.chars(o).abilities.iter().enumerate().filter_map(move |(i, a)| match a {
            Ability::CostChange(c) => Some((o, i, c.clone())),
            _ => None,
        })
    }

    /// Those that apply to what is being paid for, and how many times. While the
    /// targets aren't chosen yet (`guess`), any reduction that depends on them might
    /// apply.
    fn changes_for(&self, all: &[Changer], s: &Scope, guess: bool) -> Vec<(Changer, usize)> {
        // Those of a spell itself work from wherever it is cast. [CR 113.6d]
        let own = (s.paying == Paying::Cast).then(|| self.changes_of(s.source));
        let own = own.into_iter().flatten().filter(|(_, _, c)| c.of == Priced::This);
        let others = all.iter().filter(|(_, _, c)| c.of != Priced::This).cloned();
        let applies = |(source, i, c): Changer| {
            let it = &self.obj(source);
            let you = if c.of == Priced::This { s.you } else { it.controller? };
            let scope = Scope::new(source, you);
            let maybe = guess && matches!(c.by, Adjust::Less { .. });
            let by = |r: &Option<_>| {
                r.as_ref().is_none_or(|r| self.ref_players(r, &scope).contains(&s.you))
            };
            let applies = match (&c.of, s.paying) {
                (Priced::This, Paying::Cast) => true,
                (Priced::Spells { cast_by, what }, Paying::Cast) => {
                    let known = |f: &&Filter| !(maybe && about_its_targets(f));
                    let what: Vec<_> = what.iter().filter(known).cloned().collect();
                    by(cast_by) && self.has_qualities(s.source.into(), &what, &scope)
                }
                (Priced::Abilities { activated_by, of, mana }, Paying::Activate { mana: m }) => {
                    let from = Entity::Object(s.source);
                    (*mana || !m)
                        && by(activated_by)
                        && (of.is_empty() || self.matches(from, of, &scope))
                }
                _ => false,
            };
            let holds = |c: &Condition| maybe && c.about_its_targets() || self.holds(c, &scope);
            if !applies || !c.only_if.as_ref().is_none_or(holds) {
                return None;
            }
            let n = self.count(&c.times, &scope);
            (n > 0).then_some(((source, i, c), n))
        };
        own.chain(others).filter_map(applies).collect()
    }

    /// The increases, as additional parts of the cost. [CR 601.2f]
    pub(crate) fn increases(&self, all: &[Changer], s: &Scope, guess: bool) -> Vec<Cost> {
        let mut out = vec![];
        for ((source, _, c), n) in self.changes_for(all, s, guess) {
            if let Adjust::More(more) = &c.by {
                // Fixed now: "you" in them is the one with the ability.
                let scope = Scope::new(source, s.you);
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
        let one = |((source, ability, c), n): (Changer, usize)| match &c.by {
            Adjust::Less { mana, colored_only, leaves_one } => {
                let mana = std::iter::repeat_n(&mana.0, n).flatten().copied().collect();
                let (colored_only, leaves_one) = (*colored_only, *leaves_one);
                Some(Reduction { source, ability, mana: ManaCost(mana), colored_only, leaves_one })
            }
            _ => None,
        };
        self.changes_for(all, s, guess).into_iter().filter_map(one).collect()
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

    /// The total cost at its cheapest, as far as it can be told.
    pub(crate) fn total_cost(
        &self,
        cost: &[Cost],
        all: &[Changer],
        s: &Scope,
    ) -> (Vec<Need>, Vec<Cost>) {
        if s.paying == Paying::Else {
            return split_cost(cost, s.x as usize);
        }
        let more = self.increases(all, s, true);
        let (mut mana, others) = split_cost(&[cost, &more].concat(), s.x as usize);
        cheapest(&mut mana, self.reductions(all, s, true));
        pad(&mut mana, self.least_mana(all, s, true));
        (mana, others)
    }

    /// Whether this player has cast that many spells this turn.
    pub(crate) fn spells_cast(&self, p: PlayerId) -> usize {
        self.turn.cast.iter().filter(|(by, _)| *by == p).count()
    }
}

pub(crate) fn pad(mana: &mut Vec<Need>, least: usize) {
    mana.resize(mana.len().max(least), Need::Any);
}

/// Whether it asks what a spell or ability targets.
fn about_its_targets(f: &Filter) -> bool {
    match f {
        Filter::Targets(_) | Filter::TargetCount(..) => true,
        Filter::Not(f) => about_its_targets(f),
        Filter::OneOf(v) => v.iter().any(about_its_targets),
        _ => false,
    }
}
impl Condition {
    fn about_its_targets(&self) -> bool {
        match self {
            Condition::Is(_, f) => f.iter().any(about_its_targets),
            Condition::Not(c) => c.about_its_targets(),
            _ => false,
        }
    }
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
