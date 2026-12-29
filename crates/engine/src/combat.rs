//! The turn-based actions of the combat phase (CR 508.1, 509.1, 510.1, 510.2).

use crate::{
    bounds::Capped,
    card::{
        Ability, Body, Cant, Condition, Cost, Filter, HasteUse, Keyword, Must, PowerUse, Ref, Value,
    },
    decision::{Answer, Kind, Rank, Reason},
    eval::Scope,
    event::{Event, Joins},
    frame::Frame,
    kinds::Has,
    lethal::{Later, Need, Shared},
    limits::Working,
    pairing::{If, Least, Most, Pair, Pairing, Want},
    state::*,
    types::{CardType, Entity, ObjId, PlayerId},
};
use serde::{Deserialize, Serialize};
use std::sync::Arc;

/// Declaring attackers or blockers.
#[derive(Clone, Hash, Debug, Serialize, Deserialize)]
pub enum Declare<T> {
    Choose,
    /// Blockers are among these pairs, and all of them block that can. [CR 509.1]
    Among(Vec<(ObjId, T)>),
    /// Bands are formed one after the other, each by adding creatures to one of `left`,
    /// last first, while its last member is still to be decided if `open`. [CR 508.1e]
    Band {
        chosen: Vec<(ObjId, T)>,
        bands: Vec<Vec<ObjId>>,
        left: Vec<ObjId>,
        open: bool,
    },
    /// Which of the optional costs `left` are paid is asked about, last first. [CR 508.1g]
    Options {
        chosen: Vec<(ObjId, T)>,
        with: With,
        costs: Vec<ToPay>,
        left: Vec<ToPay>,
        before: Arc<Game>,
    },
    /// These have been chosen. The cost is still to be paid.
    Pay {
        chosen: Vec<(ObjId, T)>,
        with: With,
        /// Being paid now. If that isn't possible, go back to `before`.
        now: Option<ToPay>,
        /// To be paid after that, last first.
        costs: Vec<ToPay>,
        before: Arc<Game>,
    },
    Finish {
        chosen: Vec<(ObjId, T)>,
        with: With,
    },
}

/// What else there is to know about a declaration of attackers.
#[derive(Clone, PartialEq, Eq, Default, Hash, Debug, Serialize, Deserialize)]
pub struct With {
    /// Those that had to attack. [CR 506.7]
    pub had_to: Vec<ObjId>,
    pub bands: Vec<Vec<ObjId>>,
}

/// A cost to attack or block.
#[derive(Clone, Hash, Debug, Serialize, Deserialize)]
pub struct ToPay {
    of: ObjId,
    cost: Vec<Cost>,
    /// "When you do", for an optional one. [CR 603.11, 607.2h]
    then: Option<Arc<Body>>,
}

#[derive(Clone, Hash, Debug, Serialize, Deserialize)]
pub struct CombatDamage {
    /// Creatures still to assign damage, last first.
    pub(crate) left: Vec<ObjId>,
    pub(crate) events: Vec<Event>,
    /// What has to be assigned lethal damage in the end, since some was assigned beyond it.
    pub(crate) owed: Vec<(Entity, u32)>,
    /// Whether the one assigning now does so as though it weren't blocked, once settled.
    pub(crate) through: Option<bool>,
    /// Among whom it divides its damage rather than among those it fights, once settled. None of
    /// them if it doesn't.
    #[serde(default)]
    pub(crate) elsewhere: Option<Vec<Entity>>,
}

/// An ability that is about who can, must, or has to pay to attack or block.
struct Rule<'a> {
    scope: Scope,
    ability: &'a Ability,
    /// The keyword it is part of.
    of: Option<Keyword>,
}

impl Rule<'_> {
    /// The same about creatures attacking this player, as far as the keyword it comes from
    /// isn't disregarded.
    fn scope(&self, defender: PlayerId, though: &[(ObjId, Keyword, bool)]) -> Option<Scope> {
        let lacks = |(o, k, has): &(ObjId, Keyword, bool)| {
            !has && *o == self.scope.source && Some(*k) == self.of
        };
        (!though.iter().any(lacks)).then(|| Scope {
            defender: Some(defender),
            as_though: though.to_vec(),
            ..self.scope.clone()
        })
    }
}

impl Game {
    /// "Defending player" for what this scope is about. [CR 508.5, 508.5a, 802.2a]
    pub(crate) fn defender_of(&self, s: &Scope) -> Option<PlayerId> {
        let of = |o: &ObjId| self.turn.defenders.iter().rev().find(|x| x.0 == *o).map(|x| x.1);
        let attacked = || s.cause.objects.iter().chain([&s.source]).find_map(of);
        let mut all = self.apnap().filter(|p| self.is_defending(*p));
        let only = all.next().filter(|_| all.next().is_none());
        s.defender.or_else(attacked).or(self.turn.defending).or(only)
    }
    /// Whether somebody is a defending player now. [CR 506.2, 506.2a, 802.2]
    pub(crate) fn is_defending(&self, p: PlayerId) -> bool {
        self.turn.step.is_combat() && self.is_playing(p) && self.may_be_attacked(p)
    }

    /// What the active player's creatures could attack, and who defends it.
    /// [CR 506.2, 508.1b, 306.6, 310.5, 802.1, 802.2, 802.3]
    pub(crate) fn attackable(&self) -> Vec<(Entity, PlayerId)> {
        let defending = |p: &PlayerId| self.may_be_attacked(*p);
        let players = self.apnap().filter(defending).map(|p| (p.into(), p));
        let permanents = self.battlefield.iter().map(|o| Entity::Object(*o));
        let permanents = permanents.filter_map(|e| Some((e, self.defended_by(e)?)));
        players.chain(permanents.filter(|(_, p)| defending(p))).collect()
    }
    /// Who defends this if it is attacked, if it can be. [CR 506.3, 508.5]
    pub(crate) fn defended_by(&self, e: Entity) -> Option<PlayerId> {
        match e {
            Entity::Player(p) => Some(p).filter(|p| self.is_playing(*p)),
            Entity::Object(o) => {
                let there = self.present(o).filter(|o| o.zone == Zone::Battlefield)?;
                let c = self.chars(o);
                // [CR 310.5, 310.9b, 310.9c, 310.9d]
                if c.is(CardType::Battle) {
                    return there.protector.filter(|p| self.is_playing(*p));
                }
                c.is(CardType::Planeswalker).then_some(there.controller?)
            }
        }
    }

    fn rules(&self) -> Vec<Rule<'_>> {
        let mut out = vec![];
        for w in self.working(&[
            Has::Keyword,
            Has::Must,
            Has::Cant,
            Has::AttackCost,
            Has::BlockCost,
            Has::MoreBlocks,
            Has::AttackAsThough,
            Has::BlockAsThough,
            Has::Landwalk,
        ]) {
            let (ability, scope) = (w.ability, || w.scope().into_owned());
            match ability {
                Ability::Keyword(k) => {
                    let rule = |ability| Rule { scope: scope(), ability, of: Some(*k) };
                    out.extend(k.expands().iter().map(rule));
                }
                Ability::Must { .. }
                | Ability::Cant { .. }
                | Ability::AttackCost { .. }
                | Ability::BlockCost { .. }
                | Ability::MoreBlocks { .. }
                | Ability::AttackAsThough { .. }
                | Ability::BlockAsThough { .. } => {
                    out.push(Rule { scope: scope(), ability, of: None })
                }
                Ability::Landwalk(_) => {
                    out.push(Rule { scope: scope(), ability, of: Some(Keyword::Landwalk) })
                }
                _ => {}
            }
        }
        out
    }
    fn is_like(&self, o: ObjId, what: &[Filter], s: &Scope) -> bool {
        self.has_qualities(o.into(), what, s)
    }
    /// Whether that is one of these, if it says whom.
    fn is_whom(&self, target: Entity, whom: Option<&Ref>, s: &Scope) -> bool {
        whom.is_none_or(|r| self.refs(r, s).contains(&target))
    }

    // ---- Attacking ----

    /// The attacks there are to choose from.
    /// Those of a team that shares its turn are one attack.
    // Restrictions and requirements of all kinds.
    // [CR 506.2b, 508.1a, 508.1b, 508.1c, 508.1d, 802.3a, 805.10, 805.10a, 805.10b, 810.7]
    fn attacks(&self) -> Pairing {
        let team = self.active_players();
        let able = |o: &ObjId| {
            let c = self.chars(*o);
            c.is(CardType::Creature) && !c.is(CardType::Battle) && !self.obj(*o).tapped
        };
        let rules = self.rules();
        let mut p = Pairing::default();
        let mut defenders = vec![];
        for c in team.iter().flat_map(|p| self.controlled_by(*p)).filter(able) {
            let active = self.pays_for(c);
            for (target, defender) in self.attackable() {
                if self.is_held_back(c, HasteUse::Attack, Some(target)) {
                    continue;
                }
                let though = self.attacks_as_though(&rules, c, target);
                if self.cant_attack(&rules, (c, target), defender, &though) {
                    continue;
                }
                let cost = self.attack_cost(&rules, (c, target), defender);
                if !cost.is_empty() {
                    if !self.could_pay(active, &cost, &Scope::new(c, active)) {
                        continue;
                    }
                    p.costly.push(p.pairs.len());
                }
                p.pairs.push((c, target));
                defenders.push(defender);
            }
        }
        let all = || (0..p.pairs.len()).collect::<Vec<_>>();
        let creatures = || {
            let mut v: Vec<_> = p.pairs.iter().map(|x| x.0).collect();
            v.dedup();
            v
        };
        // Those that satisfy both, one after the other. If the rule has a condition that is about the
        // defending player, it is about that of each attack. [CR 508.5a]
        let matching = |r: &Rule, what: &dyn Fn(ObjId, &Scope) -> bool, whom: Option<&Ref>| {
            let only_if = match r.ability {
                Ability::Cant { only_if, .. } | Ability::Must { only_if, .. } => only_if.as_ref(),
                _ => None,
            };
            let mut v = all();
            v.retain(|i| {
                let s = Scope { defender: Some(defenders[*i]), ..r.scope.clone() };
                let (c, target) = p.pairs[*i];
                what(c, &s)
                    && self.is_whom(target, whom, &s)
                    && only_if.is_none_or(|c| self.holds(c, &s))
            });
            v
        };
        let (mut most, mut least, mut wants, mut ifs) = (vec![], vec![], vec![], vec![]);
        for r in &rules {
            let holds = |c: &Option<Condition>| {
                let whoever = |d: &PlayerId| Scope { defender: Some(*d), ..r.scope.clone() };
                c.as_ref().is_none_or(|c| defenders.iter().any(|d| self.holds(c, &whoever(d))))
            };
            match r.ability {
                Ability::Cant { what, only_if, .. } if holds(only_if) => match what {
                    Cant::AttackMoreThan { n, each_turn, what, whom } => {
                        let like = |c, s: &Scope| self.is_like(c, what, s);
                        // Those that have attacked this turn count as well.
                        let earlier = self.turn.attacked.iter().filter(|a| {
                            *each_turn
                                && self.is_like(a.obj, what, &r.scope)
                                && self.is_whom(a.target, whom.as_ref(), &r.scope)
                        });
                        let mut earlier: Vec<_> = earlier.map(|a| a.obj).collect();
                        earlier.sort();
                        earlier.dedup();
                        let mut pairs = matching(r, &like, whom.as_ref());
                        pairs.retain(|i| !earlier.contains(&p.pairs[*i].0));
                        most.push(Most { pairs, n: n.saturating_sub(earlier.len() as u32) });
                    }
                    // At most one of it and any other.
                    Cant::AttackBeside(what) => {
                        let all = creatures();
                        for c in all.iter().filter(|c| self.is_like(**c, what, &r.scope)) {
                            for other in all.iter().filter(|x| *x != c) {
                                let either = |x, _: &Scope| x == *c || x == *other;
                                most.push(Most { pairs: matching(r, &either, None), n: 1 });
                            }
                        }
                    }
                    Cant::AttackWithout { what, others, n } => {
                        let with = |s: &Scope| {
                            let is = |c: &ObjId| self.is_like(*c, what, s);
                            creatures().into_iter().filter(is).collect::<Vec<_>>()
                        };
                        for c in with(&r.scope) {
                            let if_any = matching(r, &|x, _| x == c, None);
                            let other = |x, s: &Scope| x != c && self.is_like(x, others, s);
                            least.push(Least { if_any, of: matching(r, &other, None), n: *n });
                        }
                    }
                    _ => {}
                },
                Ability::Must { what: Must::Attack { what, whom, if_attacks }, only_if }
                    if holds(only_if) =>
                {
                    for c in creatures() {
                        let like = |x, s: &Scope| x == c && self.is_like(x, what, s);
                        let want = Want::from(matching(r, &like, whom.as_ref()));
                        if if_attacks.is_empty() {
                            wants.push(want);
                            continue;
                        }
                        let trigger = |x, _: &Scope| self.starts(r, x, if_attacks, c);
                        ifs.push(If { if_any: matching(r, &trigger, None), wants: vec![want] });
                    }
                }
                Ability::Must { what: Must::AttackWithOne { who, whom }, only_if }
                    if holds(only_if) =>
                {
                    let who = self.ref_players(who, &r.scope);
                    for p in team.iter().filter(|p| who.contains(p)) {
                        let theirs = |c, _: &Scope| self.controls(*p, c);
                        wants.push(matching(r, &theirs, whom.as_ref()).into());
                    }
                }
                _ => {}
            }
        }
        // Each player who has goaded it adds two requirements, also one who has left since, until
        // their next turn would have begun. [CR 701.15b, 701.15c, 701.15d, 800.4m]
        for c in creatures() {
            let by = self.chars(c).goaded_by;
            for goader in self.each_seat().filter(|p| by.contains(*p)) {
                let mut attacks = all();
                attacks.retain(|i| p.pairs[*i].0 == c);
                let mut elsewhere = attacks.clone();
                elsewhere.retain(|i| p.pairs[*i].1.player().is_some_and(|p| p != goader));
                wants.extend([attacks.into(), elsewhere.into()]);
            }
        }
        p = Pairing { most, least, wants, ifs, ..p };
        p.settle();
        p
    }
    /// Whether the attack of `x` makes this rule ask that `c` attacks. [CR 508.1d]
    fn starts(&self, r: &Rule, x: ObjId, if_attacks: &[Filter], c: ObjId) -> bool {
        let mut s = r.scope.clone();
        s.slots.insert("it".into(), vec![c.into()]);
        self.is_like(x, if_attacks, &s)
    }
    /// [CR 609.4]
    fn attacks_as_though(
        &self,
        rules: &[Rule],
        c: ObjId,
        target: Entity,
    ) -> Vec<(ObjId, Keyword, bool)> {
        let though = |r: &Rule| match r.ability {
            Ability::AttackAsThough { what, lacks, whom }
                if self.is_like(c, what, &r.scope)
                    && self.is_whom(target, whom.as_ref(), &r.scope) =>
            {
                Some((c, *lacks, false))
            }
            _ => None,
        };
        rules.iter().filter_map(though).collect()
    }
    /// Whether a restriction stops this by itself.
    fn cant_attack(
        &self,
        rules: &[Rule],
        (c, target): Pair,
        defender: PlayerId,
        though: &[(ObjId, Keyword, bool)],
    ) -> bool {
        rules.iter().any(|r| {
            let Ability::Cant { what: Cant::Attack { what, whom }, only_if, .. } = r.ability else {
                return false;
            };
            r.scope(defender, though).is_some_and(|s| {
                self.is_like(c, what, &s)
                    && self.is_whom(target, whom.as_ref(), &s)
                    && only_if.as_ref().is_none_or(|c| self.holds(c, &s))
            })
        })
    }
    /// [CR 508.1h]
    fn attack_cost(&self, rules: &[Rule], (c, target): Pair, defender: PlayerId) -> Vec<Cost> {
        let mut out = vec![];
        for r in rules {
            let Ability::AttackCost { what, whom, cost, times, only_if } = r.ability else {
                continue;
            };
            let mut s = Scope { defender: Some(defender), ..r.scope.clone() };
            if self.is_like(c, what, &s) && self.is_whom(target, whom.as_ref(), &s) {
                s.slots.insert("it".into(), vec![c.into()]);
                out.extend(self.cost_if(cost, times, only_if.as_ref(), &s));
            }
        }
        out
    }
    fn cost_if(
        &self,
        cost: &[Cost],
        times: &Value,
        only_if: Option<&Condition>,
        s: &Scope,
    ) -> Vec<Cost> {
        if only_if.is_none_or(|c| self.holds(c, s)) {
            // "{X}, where X is ..." is known by now. [CR 508.1h, 509.1d]
            let known = self.concrete(cost, s);
            vec![known.as_deref().unwrap_or(cost); self.so_often(self.count(times, s))].concat()
        } else {
            vec![]
        }
    }

    // It stays that way whatever happens to what allowed it. [CR 506.4a, 506.4b]
    // [CR 508.1, 508.1a, 508.1f, 508.1h, 508.1i, 508.1j, 508.1k, 508.1m, 734.1, 302.5, 703.4i]
    pub(crate) fn step_attack(&mut self, f: Declare<Entity>) {
        let active = self.turn.active;
        match f {
            Declare::Choose => {
                let answer = self.answer.take();
                self.frames.push(Frame::Attack(Declare::Choose));
                let Some(answer) = answer else {
                    let could = self.attacks();
                    if self.notes_attackers {
                        let mut all = could.pairs.iter().map(|p| p.0).collect::<Vec<_>>();
                        all.append(&mut self.turn.could_attack);
                        all.sort();
                        all.dedup();
                        self.turn.could_attack = all;
                    }
                    let kind = Kind::Attack(could);
                    return self.ask(active, Reason::Attackers, kind);
                };
                let Answer::Attack(chosen) = answer else { unreachable!() };
                self.frames.pop();
                let left = self.band_leaders(&chosen);
                if left.is_empty() {
                    return self.attack_with(chosen, vec![]);
                }
                let first = Declare::Band { chosen, bands: vec![], left, open: false };
                self.frames.push(Frame::Attack(first));
            }
            Declare::Band { chosen, mut bands, mut left, mut open } => {
                if !open {
                    // The next one that isn't in a band yet can begin one.
                    let taken = |o: &ObjId| bands.iter().flatten().any(|x| x == o);
                    let Some(leader) = left.pop() else {
                        bands.retain(|b| b.len() > 1);
                        return self.attack_with(chosen, bands);
                    };
                    if !taken(&leader) {
                        bands.push(vec![leader]);
                        open = true;
                    }
                    let next = Declare::Band { chosen, bands, left, open };
                    return self.frames.push(Frame::Attack(next));
                }
                let now = bands.last().expect("it is open").clone();
                let target = |o: ObjId| chosen.iter().find(|x| x.0 == o).map(|x| x.1);
                // [CR 702.22c, 702.22d, 802.3b]
                let could = |o: &ObjId| {
                    let in_one = |b: &Vec<ObjId>| b.contains(o) && b.len() > 1;
                    target(*o) == target(now[0])
                        && !now.contains(o)
                        && !bands.iter().any(in_one)
                        && self.is_band(&[&now[..], &[*o]].concat())
                };
                let from: Vec<Entity> =
                    chosen.iter().map(|x| x.0).filter(could).map(Entity::Object).collect();
                let more = if from.is_empty() { Some(vec![]) } else { self.take_entities() };
                let asks = more.is_none();
                if let Some(more) = more {
                    let more: Vec<_> = more.into_iter().filter_map(Entity::object).collect();
                    open = !more.is_empty();
                    // Not one that was asked about before and stayed alone.
                    bands.retain(|b| !more.contains(&b[0]));
                    bands.last_mut().expect("it is open").extend(more);
                }
                self.frames.push(Frame::Attack(Declare::Band { chosen, bands, left, open }));
                if asks {
                    let kind = Kind::Select { from, min: 0, max: 1, ordered: false };
                    self.ask_about(active, Reason::Band, kind, Some(now[0]));
                }
            }
            // [CR 508.1g, 701.43d]
            Declare::Options { chosen, with, mut costs, mut left, before } => {
                let Some(one) = left.last() else {
                    // Now that they are tapped, the total is determined. [CR 508.1f, 508.1h]
                    costs.splice(0..0, self.required_attack_costs(&chosen));
                    let next = Declare::Pay { chosen, with, now: None, costs, before };
                    return self.frames.push(Frame::Attack(next));
                };
                let of = one.of;
                let active = self.pays_for(of);
                let can = self.could_pay(active, &one.cost, &Scope::new(of, active));
                let yes = if can { self.take_yes() } else { Some(false) };
                if yes.is_some() {
                    costs.extend(left.pop().filter(|_| yes == Some(true)));
                }
                self.frames.push(Frame::Attack(Declare::Options {
                    chosen,
                    with,
                    costs,
                    left,
                    before,
                }));
                if yes.is_none() {
                    self.ask_about(active, Reason::MayPay, Kind::YesNo, Some(of));
                }
            }
            Declare::Pay { chosen, with, now, mut costs, before } => {
                let payer = now.as_ref().map_or(active, |x| self.pays_for(x.of));
                if !self.has_paid(payer, now) {
                    return self.go_back_to(before);
                }
                let now = costs.pop();
                let next = match now.clone() {
                    None => Declare::Finish { chosen, with },
                    now => Declare::Pay { chosen, with, now, costs, before },
                };
                self.frames.push(Frame::Attack(next));
                if let Some(now) = now {
                    let active = self.pays_for(now.of);
                    self.pay(active, &now.cost, Scope::new(now.of, active));
                }
            }
            Declare::Among(_) => unreachable!("only for blocking"),
            Declare::Finish { mut chosen, with } => {
                let team = self.active_players();
                chosen.retain(|(o, _)| team.iter().any(|p| self.controls(*p, *o)));
                // Whom it was to attack may have left while the costs were paid. [CR 800.4e]
                chosen.retain(|(_, whom)| self.defended_by(*whom).is_some());
                self.propose(vec![Event::Attack { attackers: chosen, with }]);
            }
        }
    }
    /// The rest of declaring these attackers. [CR 508.1f, 508.1g, 508.1h]
    fn attack_with(&mut self, chosen: Vec<(ObjId, Entity)>, bands: Vec<Vec<ObjId>>) {
        self.frames.push(Frame::Attack(Declare::Choose));
        let rules = self.rules();
        let had_to = chosen.iter().map(|x| x.0).filter(|o| self.has_to_attack(&rules, *o, &chosen));
        let had_to = had_to.collect();
        let with = With { had_to, bands };
        let left = self.optional_attack_costs(&chosen);
        let free = !rules.iter().any(|r| matches!(r.ability, Ability::AttackCost { .. }));
        let next = if free && left.is_empty() {
            Declare::Finish { chosen: chosen.clone(), with }
        } else {
            let (before, chosen) = (self.snapshot(), chosen.clone());
            Declare::Options { chosen, with, costs: vec![], left, before }
        };
        self.frames.pop();
        if chosen.is_empty() {
            return;
        }
        self.frames.push(Frame::Attack(next));
        // [CR 702.20b]
        let taps = chosen
            .iter()
            .filter(|(o, _)| !self.chars(*o).has(Keyword::Vigilance) && !self.attacks_untapped(*o));
        let by = Some(self.turn.active);
        self.propose(taps.map(|(obj, _)| Event::Tap { obj: *obj, by }).collect());
    }
    /// Whether an effect says that attacking doesn't cause it to tap. [CR 508.1f]
    fn attacks_untapped(&self, o: ObjId) -> bool {
        self.working(&[Has::AttacksUntapped]).any(|w| {
            let Ability::AttacksUntapped { what, only_if } = w.ability else { return false };
            self.has_qualities(o.into(), what, &w.scope())
                && only_if.as_ref().is_none_or(|c| self.holds(c, &w.scope()))
        })
    }
    /// What these creatures can't attack without, for each player who pays any. [CR 508.1h]
    fn required_attack_costs(&self, chosen: &[(ObjId, Entity)]) -> Vec<ToPay> {
        let rules = self.rules();
        let cost = chosen.iter().filter_map(|x| {
            let defender = self.defended_by(x.1)?;
            Some((x.0, self.attack_cost(&rules, *x, defender)))
        });
        self.for_each_payer(cost.collect())
    }
    /// Who pays for what this creature does in combat: its controller, if a team attacks or blocks.
    /// Otherwise there is only one who does either, and they pay for all of it. [CR 508.1j, 509.1f]
    fn pays_for(&self, o: ObjId) -> PlayerId {
        self.present(o).and_then(|o| o.controller).unwrap_or(self.turn.active)
    }
    /// The costs for these creatures together, for each player who pays any.
    fn for_each_payer(&self, all: Vec<(ObjId, Vec<Cost>)>) -> Vec<ToPay> {
        let mut out: Vec<(PlayerId, ToPay)> = vec![];
        let first = all.first().map(|x| x.0);
        for (of, cost) in all.into_iter().filter(|x| !x.1.is_empty()) {
            let by = self.pays_for(of);
            match out.iter_mut().find(|x| x.0 == by) {
                Some((_, x)) => x.cost.extend(cost),
                None => {
                    let of = first.filter(|_| !self.config.shared_turns).unwrap_or(of);
                    out.push((by, ToPay { of, cost, then: None }));
                }
            }
        }
        out.into_iter().rev().map(|x| x.1).collect()
    }
    /// Those of these that can begin a band, last first. Whether one has the ability twice
    /// makes no difference. [CR 702.22a, 702.22c, 702.22m]
    fn band_leaders(&self, chosen: &[(ObjId, Entity)]) -> Vec<ObjId> {
        let can = |o: &ObjId| self.chars(*o).with(Keyword::Banding);
        chosen.iter().rev().map(|x| x.0).filter(can).collect()
    }
    /// Whether these could be a band as far as what they are matters: all but one with
    /// banding, or all of a quality and one that bands with others like that. [CR 702.22c]
    fn is_band(&self, these: &[ObjId]) -> bool {
        let lack = these.iter().filter(|o| !self.chars(**o).has(Keyword::Banding)).count();
        lack <= 1 && lack < these.len() || self.band_with_others(these)
    }
    /// Whether one of these "bands with other" creatures like all of them.
    fn band_with_others(&self, these: &[ObjId]) -> bool {
        these.iter().any(|o| {
            self.chars(*o).abilities.iter().any(|a| {
                let Ability::Named(n) = a else { return false };
                let s = Scope::new(*o, self.obj(*o).controller.unwrap_or(self.turn.active));
                n.word == Keyword::BandsWithOther
                    && these.iter().all(|x| self.is_like(*x, &n.what, &s))
            })
        })
    }
    /// The creatures in the same attacking band as this one, itself included.
    pub(crate) fn band(&self, attacker: ObjId) -> Vec<ObjId> {
        let all = &self.turn.attackers;
        let of = all.iter().find(|a| a.obj == attacker).and_then(|a| a.band);
        let same = |a: &&Attacker| a.obj == attacker || of.is_some() && a.band == of;
        all.iter().filter(same).map(|a| a.obj).collect()
    }
    /// What may be paid as these attack, for the last attacker first. [CR 508.1g]
    fn optional_attack_costs(&self, chosen: &[(ObjId, Entity)]) -> Vec<ToPay> {
        let mut out = vec![];
        for (of, _) in chosen.iter().rev() {
            let all = self.working(&[Has::MayAsAttacks]).filter(|w| w.source == *of);
            out.extend(all.filter_map(|w| match w.ability {
                Ability::MayAsAttacks { only_if: Some(c), .. } if !self.holds(c, &w.scope()) => {
                    None
                }
                Ability::MayAsAttacks { cost, body, .. } => {
                    Some(ToPay { of: *of, cost: cost.clone(), then: Some(body.clone()) })
                }
                _ => None,
            }));
        }
        out
    }
    /// Whether it is among the creatures of an attack that is still being paid for.
    pub(crate) fn is_chosen_to_attack(&self, id: ObjId) -> bool {
        self.frames.iter().any(|f| {
            let Frame::Attack(d) = f else { return false };
            let (Declare::Options { chosen, .. }
            | Declare::Pay { chosen, .. }
            | Declare::Finish { chosen, .. }) = d
            else {
                return false;
            };
            chosen.iter().any(|(o, _)| *o == id)
        })
    }
    /// The same for blocks. [CR 509.1d]
    pub(crate) fn is_chosen_to_block(&self, id: ObjId) -> bool {
        self.turn.blockers.contains(&id)
            || self.frames.iter().any(|f| match f {
                Frame::Block(
                    _,
                    Declare::Options { chosen, .. }
                    | Declare::Pay { chosen, .. }
                    | Declare::Finish { chosen, .. },
                ) => chosen.iter().any(|(o, _)| *o == id),
                _ => false,
            })
    }
    /// Whether that has just been paid. "When you do" triggers now, and goes on the stack
    /// together with what triggers from attacking. [CR 508.1i, 508.2, 603.11]
    fn has_paid(&mut self, player: PlayerId, now: Option<ToPay>) -> bool {
        let Some(ToPay { of, then, .. }) = now else { return true };
        let Some(receipt) = self.paid.take() else { return false };
        if let Some(body) = then.filter(|b| **b != Body::default()) {
            let ability = StackAbility::new(of, body, None, None);
            let cause = Cause { objects: vec![of], ..Cause::default() };
            let slots = receipt.slots;
            let now = Pending { id: self.new_id(), slots, ..Pending::new(player, ability, cause) };
            self.triggered.push(now);
        }
        true
    }
    /// Whether some effect requires it to attack. [CR 506.7]
    fn has_to_attack(&self, rules: &[Rule], o: ObjId, chosen: &[(ObjId, Entity)]) -> bool {
        self.chars(o).goaded_by != PlayerSet::NONE
            || rules.iter().any(|r| {
                let Ability::Must { what: Must::Attack { what, if_attacks, .. }, only_if } =
                    r.ability
                else {
                    return false;
                };
                let mut others = chosen.iter().map(|x| x.0);
                only_if.as_ref().is_none_or(|c| self.holds(c, &r.scope))
                    && self.is_like(o, what, &r.scope)
                    && (if_attacks.is_empty() || others.any(|x| self.starts(r, x, if_attacks, o)))
            })
    }
    /// Find out what something that enters combat by an effect attacks or blocks. False if
    /// a question has been asked. [CR 508.4, 509.4]
    pub(crate) fn settle_join(&mut self, e: &mut Event) -> bool {
        let (obj, controller, joins) = match e {
            Event::Move(m) => (Some(m.obj), m.controller, &mut m.joins),
            Event::CreateToken { by, joins, .. } => (None, Some(*by), joins),
            // Nothing to ask then.
            Event::Join { obj, joins } if !self.can_join(*obj) => {
                *joins = None;
                return true;
            }
            Event::Join { obj, joins } => (Some(*obj), self.obj(*obj).controller, joins),
            _ => return true,
        };
        let (Some(you), Some(join)) = (controller, joins.as_ref()) else { return true };
        let (from, reason): (Vec<Entity>, _) = match join {
            Joins::Attack(None) if self.is_active(you) && self.turn.step.is_combat() => {
                (self.attackable().into_iter().map(|x| x.0).collect(), Reason::AttackWhat)
            }
            Joins::AttackNear(p) if self.is_active(you) && self.turn.step.is_combat() => {
                let theirs = |(e, by): &(Entity, PlayerId)| {
                    let battle = |o| self.chars(o).is(CardType::Battle);
                    by == p && !e.object().is_some_and(battle)
                };
                let all = self.attackable().into_iter().filter(theirs);
                (all.map(|x| x.0).collect(), Reason::AttackWhat)
            }
            Joins::AttackNear(_) => {
                *joins = None;
                return true;
            }
            Joins::Block { attacker: None, .. } => {
                let against = self.turn.attackers.iter();
                let against = against.filter(|a| self.same_side(a.defender, you));
                (against.map(|a| a.obj.into()).collect(), Reason::BlockWhat)
            }
            _ => return true,
        };
        let chosen = match (from.len(), self.take_entities()) {
            (_, Some(v)) => v[0],
            (0, None) => {
                *joins = None;
                return true;
            }
            (1, None) => from[0],
            _ => {
                let kind = Kind::Select { from, min: 1, max: 1, ordered: false };
                self.ask_about(you, reason, kind, obj);
                return false;
            }
        };
        *joins = Some(match joins {
            Some(Joins::Attack(_) | Joins::AttackNear(_)) => Joins::Attack(Some(chosen)),
            _ => Joins::Block { attacker: chosen.object(), unblocked: false, fresh: false },
        });
        true
    }
    /// Whether it is a creature and not a battle as well. [CR 506.3a, 506.3f, 506.3g]
    pub(crate) fn can_join(&self, obj: ObjId) -> bool {
        let c = self.chars(obj);
        c.is(CardType::Creature) && !c.is(CardType::Battle)
    }
    /// It becomes an attacking or blocking creature if it can; `joins` is removed if not.
    // [CR 506.3a, 506.3b, 506.3c, 506.3d, 506.3e, 508.4, 508.4a, 508.4b, 508.4c, 508.4d]
    // [CR 509.4, 509.4a, 509.4b]
    pub(crate) fn join_combat(&mut self, obj: ObjId, joins: &mut Option<Joins>) {
        let Some(join) = joins else { return };
        let you = self.present(obj).and_then(|o| o.controller);
        let active = you.is_some_and(|p| self.is_active(p));
        let step = self.turn.step;
        let there = |g: &Game| g.turn.attackers.iter().any(|a| a.obj == obj);
        let done = match join {
            _ if !self.can_join(obj) || !step.is_combat() => false,
            // Not known yet, while it is only considered how it would enter.
            Joins::AttackNear(_) | Joins::For(_) => false,
            Joins::Attack(target) => {
                let target = target.filter(|t| {
                    let by = self.defended_by(*t);
                    let still = |p| matches!(t, Entity::Player(_)) || self.may_be_attacked(p);
                    by.zip(you).is_some_and(|(p, you)| self.are_opponents(you, p) && still(p))
                });
                match target {
                    Some(target) if active && !there(self) => {
                        let blocked = (step > Step::DeclareAttackers).then_some(false);
                        self.now_attacks(obj, target, blocked);
                        true
                    }
                    _ => false,
                }
            }
            Joins::Block { attacker, unblocked, fresh } => {
                *fresh = !self.turn.blockers.contains(&obj);
                let found = self.turn.attackers.iter().find(|a| {
                    Some(a.obj) == *attacker
                        && you.is_some_and(|p| self.same_side(a.defender, p))
                        && !a.blockers.contains(&obj)
                });
                if let Some(a) = found {
                    *unblocked = a.blocked != Some(true);
                    // The others of its band as well. [CR 702.22h]
                    let band = self.band(a.obj);
                    for a in self.turn.attackers.iter_mut().filter(|a| band.contains(&a.obj)) {
                        a.blocked = Some(true);
                        a.blockers.push(obj);
                        if !a.blocked_by.contains(&obj) {
                            a.blocked_by.push(obj);
                        }
                    }
                    let now = self.clock;
                    if *fresh {
                        self.turn.blockers.push(obj);
                        self.objects.aside(obj).blocked_at = now;
                    }
                    for a in band {
                        self.objects.aside(a).was_blocked_at = now;
                    }
                    true
                } else {
                    false
                }
            }
        };
        if !done {
            *joins = None;
        }
    }
    /// Whether that is still a permanent of theirs.
    fn controls(&self, p: PlayerId, o: ObjId) -> bool {
        self.present(o).is_some_and(|o| o.zone == Zone::Battlefield && o.controller == Some(p))
    }

    // ---- Blocking ----

    /// The blocks `player` can choose from: those of a team that shares its turns are one block.
    /// [CR 509.1a, 509.1b, 509.1c, 805.10d, 805.10e]
    /// If pairs are `given`, only those are possible, and each of them blocks if able.
    fn blocks(&self, player: PlayerId, given: Option<&[(ObjId, ObjId)]>) -> Pairing {
        let against = |a: &&Attacker| self.same_side(a.defender, player);
        let against: Vec<_> = self.turn.attackers.iter().filter(against).collect();
        let attackers: Vec<_> = against.iter().map(|a| a.obj).collect();
        // The one whom a creature attacks, if it is about that creature.
        let whom = |o: ObjId| against.iter().find(|a| a.obj == o).map_or(player, |a| a.defender);
        let able = |o: &ObjId| {
            let c = self.chars(*o);
            c.is(CardType::Creature) && !c.is(CardType::Battle) && self.is_up_to_block(*o)
        };
        let rules = self.rules();
        let mut p = Pairing::default();
        let team = self.side(player);
        for b in team.iter().flat_map(|p| self.controlled_by(*p)).filter(able) {
            for &a in &attackers {
                if given.is_some_and(|given| !given.contains(&(b, a)))
                    || self.cant_block(&rules, b, a, whom(a))
                {
                    continue;
                }
                let cost = self.block_cost(&rules, b, &[(a, whom(a))]);
                if !cost.is_empty() {
                    let player = self.pays_for(b);
                    if !self.could_pay(player, &cost, &Scope::new(b, player)) {
                        continue;
                    }
                    p.costly.push(p.pairs.len());
                }
                p.pairs.push((b, a.into()));
            }
        }
        let mut blockers: Vec<_> = p.pairs.iter().map(|x| x.0).collect();
        blockers.dedup();
        for &b in &blockers {
            let n = self.most_blocks(&rules, b);
            if n > 1 {
                p.several.push((b, n));
            }
        }
        let matching = |f: &dyn Fn(ObjId, ObjId) -> bool| {
            let ok = |(_, (b, a)): &(usize, &Pair)| f(*b, a.object().expect("an attacker"));
            p.pairs.iter().enumerate().filter(ok).map(|(i, _)| i).collect::<Vec<_>>()
        };
        let (mut most, mut least, mut wants) = (vec![], vec![], vec![]);
        for r in &rules {
            let s = Scope { defender: Some(whom(r.scope.source)), ..r.scope.clone() };
            let holds = |c: &Option<Condition>| c.as_ref().is_none_or(|c| self.holds(c, &s));
            let like = |o: ObjId, what: &[Filter]| self.is_like(o, what, &s);
            let attacks = |what| attackers.iter().copied().filter(move |a| like(*a, what));
            match r.ability {
                Ability::Cant { what, only_if, .. } if holds(only_if) => match what {
                    Cant::BlockMoreThan { n, what } => {
                        most.push(Most { pairs: matching(&|b, _| like(b, what)), n: *n });
                    }
                    Cant::BlockWithout { what, others, n } => {
                        for b in blockers.iter().copied().filter(|b| like(*b, what)) {
                            let if_any = matching(&|x, _| x == b);
                            let of = matching(&|x, _| x != b && like(x, others));
                            least.push(Least { if_any, of, n: *n });
                        }
                    }
                    Cant::BeBlockedByMoreThan { n, what } => {
                        let one = |a| Most { pairs: matching(&|_, x| x == a), n: *n };
                        most.extend(attacks(&what[..]).map(one));
                    }
                    // Also by those that are tapped or can't block at all.
                    Cant::BeBlockedByFewerThanAll(what) => {
                        for a in attacks(&what[..]) {
                            let theirs = self.controlled_by(whom(a));
                            let n = theirs.filter(|c| self.chars(*c).is(CardType::Creature));
                            let (of, n) = (matching(&|_, x| x == a), n.count() as u32);
                            least.push(Least { if_any: of.clone(), of, n });
                        }
                    }
                    Cant::BeBlockedByFewerThan { n, what } => {
                        for a in attacks(&what[..]) {
                            let of = matching(&|_, x| x == a);
                            least.push(Least { if_any: of.clone(), of, n: *n });
                        }
                    }
                    _ => {}
                },
                Ability::Must { what, only_if } if holds(only_if) => match what {
                    Must::Block { what, whom } => {
                        for b in blockers.iter().copied().filter(|b| like(*b, what)) {
                            wants.push(Want::from(matching(&|x, a| x == b && like(a, whom))));
                        }
                    }
                    Must::BeBlocked { what, by, least, exactly } => {
                        wants.extend(attacks(&what[..]).map(|a| Want {
                            of: matching(&|b, x| x == a && like(b, by)),
                            least: *least,
                            most: exactly.then_some(*least),
                        }));
                    }
                    _ => {}
                },
                _ => {}
            }
        }
        if given.is_some() {
            wants = (0..p.pairs.len()).map(|i| Want::from(vec![i])).collect();
        }
        p = Pairing { most, least, wants, ..p };
        p.settle();
        p
    }
    /// How many attacking creatures this one can block. [CR 509.1a]
    fn most_blocks(&self, rules: &[Rule], b: ObjId) -> u32 {
        let more = rules.iter().map(|r| match r.ability {
            Ability::MoreBlocks { what, n, times } if self.is_like(b, what, &r.scope) => {
                let times = self.count(times, &r.scope) as u32;
                n.map_or(u32::MAX, |n| n.saturating_mul(times))
            }
            _ => 0,
        });
        more.fold(1, u32::saturating_add)
    }
    /// The piles that creatures can be put into, whether or not they can block: for each creature that
    /// attacks this player or their team one, which that creature stands for.
    fn block_piles(&self, player: PlayerId) -> Pairing {
        let against = self.turn.attackers.iter().filter(|a| self.same_side(a.defender, player));
        let against: Vec<_> = against.map(|a| a.obj).collect();
        let rules = self.rules();
        let mut p = Pairing::default();
        let team = self.side(player);
        let all = team.iter().flat_map(|p| self.controlled_by(*p));
        for b in all.filter(|o| self.chars(*o).is(CardType::Creature)) {
            p.pairs.extend(against.iter().map(|a| (b, (*a).into())));
            let n = self.most_blocks(&rules, b);
            if n > 1 {
                p.several.push((b, n));
            }
        }
        p.settle();
        p
    }
    /// Whether it is untapped, or can block as though it were. [CR 509.1a, 609.4]
    fn is_up_to_block(&self, o: ObjId) -> bool {
        !self.obj(o).tapped
            || self.working(&[Has::BlockTapped]).any(|w| {
                matches!(w.ability, Ability::BlockTapped(what) if self.is_like(o, what, &w.scope()))
            })
    }
    /// Which untapped creatures of this player could block which of these creatures, each pair by
    /// itself, whether or not these are attacking. [CR 509.1a, 509.1b]
    pub fn possible_blocks(&self, attackers: &[ObjId], by: PlayerId) -> Vec<Pair> {
        let able = |o: &ObjId| self.chars(*o).is(CardType::Creature) && self.is_up_to_block(*o);
        let rules = self.rules();
        let blockers = self.controlled_by(by).filter(able);
        let with = |b| attackers.iter().map(move |a| (b, *a));
        let could = |x: &(ObjId, ObjId)| !self.cant_block(&rules, x.0, x.1, by);
        blockers.flat_map(with).filter(could).map(|(b, a)| (b, a.into())).collect()
    }
    /// Whether a restriction stops this by itself, evasion abilities included.
    fn cant_block(&self, rules: &[Rule], b: ObjId, a: ObjId, defender: PlayerId) -> bool {
        // [CR 609.4]
        let though = |r: &Rule| match r.ability {
            Ability::BlockAsThough { what, whom, attackers, keyword, has, land }
                if land.is_empty()
                    && self.is_like(b, what, &r.scope)
                    && self.is_like(a, whom, &r.scope) =>
            {
                Some((if *attackers { a } else { b }, *keyword, *has))
            }
            _ => None,
        };
        let though: Vec<_> = rules.iter().filter_map(though).collect();
        // "As though they didn't have islandwalk".
        let without = |walk: &[Filter]| {
            rules.iter().any(|r| {
                matches!(r.ability, Ability::BlockAsThough { what, whom, land, has: false, .. }
                    if land[..] == *walk
                        && self.is_like(b, what, &r.scope)
                        && self.is_like(a, whom, &r.scope))
            })
        };
        rules.iter().any(|r| {
            let Some(s) = r.scope(defender, &though) else { return false };
            let s = Scope { attacker: self.obj(a).controller, ..s };
            match r.ability {
                Ability::Cant { what: Cant::Block { what, whom }, only_if, .. } => {
                    self.is_like(b, what, &s)
                        && self.is_like(a, whom, &s)
                        && only_if.as_ref().is_none_or(|c| self.holds(c, &s))
                }
                // [CR 702.158e]
                Ability::Cant { what: Cant::BlockAcrossSectors, .. } => {
                    self.obj(a).sector.is_some() && self.obj(a).sector != self.obj(b).sector
                }
                // [CR 702.14c, 702.14d, 702.14e]
                Ability::Landwalk(land) => {
                    let is = |o| self.is_like(o, land, &s) && self.chars(o).is(CardType::Land);
                    a == s.source && self.controlled_by(defender).any(is) && !without(land)
                }
                _ => false,
            }
        })
    }
    /// [CR 509.1d]
    /// What it costs that this creature blocks all of these. Each effect asks for it once,
    /// whichever of them it is about. [CR 509.1d]
    fn block_cost(&self, rules: &[Rule], b: ObjId, all: &[(ObjId, PlayerId)]) -> Vec<Cost> {
        let mut out = vec![];
        for r in rules {
            let Ability::BlockCost { what, whom, cost, times, only_if } = r.ability else {
                continue;
            };
            let costs = all.iter().find_map(|&(a, defender)| {
                let attacker = self.obj(a).controller;
                let s = Scope { defender: Some(defender), attacker, ..r.scope.clone() };
                let is = self.is_like(b, what, &s) && self.is_like(a, whom, &s);
                let s = || {
                    let mut s = s.clone();
                    s.slots.insert("it".into(), vec![b.into()]);
                    s
                };
                is.then(|| self.cost_if(cost, times, only_if.as_ref(), &s()))
                    .filter(|c| !c.is_empty())
            });
            out.extend(costs.into_iter().flatten());
        }
        out
    }

    // [CR 509.1, 509.1d, 509.1e, 509.1f, 509.1g, 509.1h, 509.1i, 734.1, 703.4j]
    /// Each player whose attackers there are, in turn order, or each team that shares its turns.
    /// [CR 802.4, 802.4a, 802.4b, 805.10d]
    pub(crate) fn begin_blocks(&mut self) {
        let each = self.turn.attackers.iter().map(|a| self.primary(a.defender));
        let mut each: Vec<_> = each.collect();
        let (n, active) = (self.players.len(), self.turn.active.index());
        each.sort_by_key(|p| (p.index() + n - active) % n);
        each.dedup();
        for p in each.into_iter().rev() {
            self.frames.push(Frame::Block(p, Declare::Choose));
        }
    }
    pub(crate) fn step_block(&mut self, player: PlayerId, f: Declare<ObjId>) {
        if !self.is_playing(player) {
            return self.blocks_are(player, vec![]);
        }
        match f {
            Declare::Choose if self.working(&[Has::BlocksInPiles]).next().is_some() => {
                let Some(answer) = self.answer.take() else {
                    self.frames.push(Frame::Block(player, Declare::Choose));
                    return self.ask(
                        player,
                        Reason::BlockPiles,
                        Kind::Block(self.block_piles(player)),
                    );
                };
                let Answer::Block(mut chosen) = answer else { unreachable!() };
                let against = self.turn.attackers.iter();
                let against = against.filter(|a| self.same_side(a.defender, player));
                let piles: Vec<_> = against.map(|a| a.obj).collect();
                let mut dealt = piles.clone();
                self.rng.shuffle(&mut dealt);
                for (_, a) in &mut chosen {
                    *a = dealt[piles.iter().position(|x| x == a).expect("one of the piles")];
                }
                self.frames.push(Frame::Block(player, Declare::Among(chosen)));
            }
            f @ (Declare::Choose | Declare::Among(_)) => {
                let answer = self.answer.take();
                let given = if let Declare::Among(given) = &f { Some(&given[..]) } else { None };
                let Some(answer) = answer else {
                    let can = self.blocks(player, given);
                    // Nothing is left to choose if all of them can block together, or none can.
                    let all = |(b, a): &Pair| (*b, a.object().expect("an attacker"));
                    let all: Vec<_> = can.pairs.iter().map(all).collect();
                    let settled = match given.is_some() && can.costly.is_empty() {
                        true if can.check(&can.pairs).is_ok() => Some(all),
                        true if can.needed == 0 => Some(vec![]),
                        _ => None,
                    };
                    self.frames.push(Frame::Block(player, f));
                    if let Some(blocks) = settled {
                        self.answer = Some(Answer::Block(blocks));
                        return;
                    }
                    return self.ask(player, Reason::Blockers, Kind::Block(can));
                };
                self.frames.push(Frame::Block(player, f));
                let Answer::Block(chosen) = answer else { unreachable!() };
                let rules = self.rules();
                // For each creature that blocks, even if it blocks several.
                let mut each: Vec<_> = chosen.iter().map(|x| x.0).collect();
                each.sort();
                each.dedup();
                let whom = |a: ObjId| {
                    let of = self.turn.attackers.iter().find(|x| x.obj == a);
                    (a, of.map_or(player, |a| a.defender))
                };
                let cost = each.iter().map(|b| {
                    let blocked = chosen.iter().filter(|x| x.0 == *b).map(|x| whom(x.1));
                    (*b, self.block_cost(&rules, *b, &blocked.collect::<Vec<_>>()))
                });
                let costs = self.for_each_payer(cost.collect());
                let with = With::default();
                let next = if costs.is_empty() {
                    Declare::Finish { chosen, with }
                } else {
                    Declare::Pay { chosen, with, now: None, costs, before: self.snapshot() }
                };
                *self.frames.last_mut().expect("just pushed") = Frame::Block(player, next);
            }
            Declare::Band { .. } | Declare::Options { .. } => unreachable!("only for attacking"),
            Declare::Pay { chosen, with, now, mut costs, before } => {
                let payer = now.as_ref().map_or(player, |x| self.pays_for(x.of));
                if !self.has_paid(payer, now) {
                    return self.go_back_to(before);
                }
                let now = costs.pop();
                let next = match now.clone() {
                    None => Declare::Finish { chosen, with },
                    now => Declare::Pay { chosen, with, now, costs, before },
                };
                self.frames.push(Frame::Block(player, next));
                if let Some(now) = now {
                    let player = self.pays_for(now.of);
                    self.pay(player, &now.cost, Scope::new(now.of, player));
                }
            }
            Declare::Finish { mut chosen, .. } => {
                let team = self.side(player);
                chosen.retain(|(o, _)| team.iter().any(|p| self.controls(*p, *o)));
                self.blocks_are(player, chosen);
            }
        }
    }
    fn blocks_are(&mut self, by: PlayerId, blocks: Vec<(ObjId, ObjId)>) {
        let last = !self.frames.iter().any(|f| matches!(f, Frame::Block(..)));
        self.propose(vec![Event::Block { by, last, blocks }]);
    }

    // ---- Damage ----

    /// Begin the combat damage step. If a creature has first or double strike as it
    /// begins, only those deal damage in it, and there is a second one for the others and
    /// for those with double strike.
    // [CR 510.1, 510.4, 702.4b, 702.4c, 702.4d, 702.4e, 702.7b, 702.7c, 702.7d, 703.4k, 703.4m]
    pub(crate) fn begin_combat_damage(&mut self) {
        let before = self.turn.struck.take();
        let has = |o: &ObjId, k| self.chars(*o).has(k);
        // The active player's creatures first, and of those the ones with trample last,
        // since they have to know what the others assign.
        let mut all: Vec<_> = self.turn.attackers.iter().map(|a| a.obj).collect();
        all.sort_by_key(|o| {
            let has = |k| has(o, k) && self.divided_by_other(*o).is_none();
            (has(Keyword::TrampleOverPlaneswalkers), has(Keyword::Trample))
        });
        // [CR 802.5, 805.10f]
        let mut blockers = self.turn.blockers.clone();
        let turn: Vec<_> = self.apnap().map(Some).collect();
        blockers.sort_by_key(|o| turn.iter().position(|p| *p == self.obj(*o).controller));
        all.extend(blockers);
        if let Some(before) = before {
            all.retain(|o| !before.contains(o) || has(o, Keyword::DoubleStrike));
        } else {
            let early = |o: &ObjId| has(o, Keyword::FirstStrike) || has(o, Keyword::DoubleStrike);
            let first: Vec<_> = all.iter().copied().filter(early).collect();
            if !first.is_empty() {
                let phase = self.turn.phase;
                self.turn.queue.push_front(Planned { step: Step::CombatDamage, phase });
                self.turn.struck = Some(first.clone());
                all = first;
            }
        }
        let assigning = all.clone();
        all.reverse();
        self.frames.push(Frame::CombatDamage(CombatDamage {
            left: all,
            events: vec![],
            owed: vec![],
            through: None,
            elsewhere: None,
        }));
        if self.may_change_assigning() {
            let does = |o: &ObjId| self.to_assign(*o) > 0 && !self.recipients(*o, false).is_empty();
            let each = assigning.into_iter().filter(does).map(|obj| Event::Assigns { obj });
            let each = each.collect();
            self.propose(each);
        }
    }

    /// Whom this creature can assign combat damage to, each with its rank. Those of lower
    /// rank have to be assigned lethal damage before any is assigned to those of higher.
    // [CR 510.1b, 510.1c, 510.1d, 702.19a, 702.19b, 702.19c, 702.19d, 702.19e, 702.19f, 702.19g]
    fn recipients(&self, source: ObjId, through: bool) -> Vec<(Entity, u32)> {
        let Some(a) = self.turn.attackers.iter().find(|a| a.obj == source) else {
            let blocked = |a: &&Attacker| a.blockers.contains(&source);
            let blocked = self.turn.attackers.iter().filter(blocked);
            return blocked.map(|a| (a.obj.into(), 0)).collect();
        };
        let has = |k| self.chars(source).has(k);
        let over = has(Keyword::TrampleOverPlaneswalkers);
        let mut out = vec![];
        if a.blocked == Some(true) && !through {
            out.extend(a.blockers.iter().map(|b| ((*b).into(), 0)));
            // [CR 702.22j]
            if !over && !has(Keyword::Trample) || self.divided_by_other(source).is_some() {
                return out;
            }
        }
        match a.target {
            Some(Entity::Object(o)) if over && self.chars(o).is(CardType::Planeswalker) => {
                let controller = self.obj(o).controller.expect("it is a permanent");
                out.extend([(o.into(), 1), (controller.into(), 2)]);
            }
            Some(target) => out.push((target, 1)),
            // Not if it was a battle. [CR 506.4c, 702.19e]
            None if over && a.walker => out.push((a.defender.into(), 1)),
            None => {}
        }
        out
    }
    /// How much more damage would be lethal to it, after what others assign now. A
    /// planeswalker's loyalty stands for that. [CR 702.19b, 702.19c, 702.2c]
    fn needs(&self, (e, rank): (Entity, u32), assigned: &[Event]) -> u32 {
        let Entity::Object(o) = e else { return 0 };
        let mut there = 0;
        for event in assigned {
            let Event::Damage { source, target, amount, .. } = event else { continue };
            if *target == e {
                // However often it has it. [CR 702.2c, 702.2f]
                if rank == 0 && self.chars(*source).has(Keyword::Deathtouch) {
                    return 0;
                }
                there = u32::saturating_add(there, *amount);
            }
        }
        let c = self.chars(o);
        if rank == 0 {
            return self.lethal_to(o).saturating_sub(there.saturating_add(self.obj(o).damage));
        }
        (c.loyalty.unwrap_or(0).max(0) as u32).saturating_sub(there)
    }
    /// How much damage in all is lethal to a creature: its toughness, unless something says that its
    /// power counts instead. No damage at all never is. [CR 120.4a, 510.1c, 704.5g]
    pub(crate) fn lethal_to(&self, o: ObjId) -> u32 {
        let by_power = self.working(&[Has::LethalByPower]).any(|w| match w.ability {
            Ability::LethalByPower(what) => self.is_like(o, what, &w.scope()),
            _ => false,
        });
        let c = self.chars(o);
        if by_power {
            return c.power.unwrap_or(0).max(1) as u32;
        }
        c.toughness.unwrap_or(0).max(0) as u32
    }
    /// The limits on how this creature's damage is divided. The damage of all of them together
    /// has to be lethal, not that of each, so it can leave some to others. [CR 510.1e, 702.19b]
    fn limits(
        &self,
        source: ObjId,
        to: &[(Entity, u32)],
        f: &CombatDamage,
    ) -> (Vec<Rank>, Option<Shared>) {
        let highest = to.iter().map(|(_, rank)| *rank).max().unwrap_or(0);
        if highest == 0 && f.owed.is_empty() {
            return (vec![], None);
        }
        // Blockers assign last, and to others. The rest of the attackers have trample.
        let mut later = vec![];
        for o in &f.left[..f.left.len() - 1] {
            // It might not assign any to those that block it.
            let attacks = self.turn.attackers.iter().any(|a| a.obj == *o);
            if !attacks || self.may_assign_as_unblocked(*o) || !self.elsewhere(*o).0.is_empty() {
                continue;
            }
            let power = self.to_assign(*o);
            later.push((
                power,
                self.chars(*o).has(Keyword::Deathtouch),
                self.recipients(*o, false),
            ));
        }
        let mut all = to.to_vec();
        all.extend(f.owed.iter().filter(|e| !to.contains(e)));
        later.retain(|(power, _, whom)| *power > 0 && whom.iter().any(|e| all.contains(e)));
        // One that is to help with a planeswalker has to deal with its own blockers first.
        for e in later.iter().flat_map(|l| &l.2).filter(|(_, rank)| *rank == 0) {
            if !all.contains(e) {
                all.push(*e);
            }
        }
        let need = |e: &(Entity, u32)| Need {
            rank: e.1,
            amount: self.needs(*e, &f.events),
            owed: f.owed.contains(e),
        };
        let needs: Vec<_> = all.iter().map(need).collect();
        let at = |e: &(Entity, u32)| all.iter().position(|x| x == e);
        let later: Vec<_> = later
            .into_iter()
            .map(|(power, deathtouch, whom)| {
                let to = whom.iter().filter_map(at).filter(|i| needs[*i].amount > 0).collect();
                Later { power, deathtouch, to }
            })
            .filter(|l| !l.to.is_empty())
            .collect();
        let deathtouch = self.chars(source).has(Keyword::Deathtouch);
        // What the others can't do even if they do nothing else.
        let least = |(i, need): (usize, &Need)| {
            let others = later.iter().filter(|l| l.to.contains(&i));
            let by = |l: &Later| if l.deathtouch && need.rank == 0 { u32::MAX } else { l.power };
            let left = others.fold(need.amount, |n, l| n.saturating_sub(by(l)));
            let least = if deathtouch && need.rank == 0 { left.min(1) } else { left };
            Rank {
                rank: need.rank,
                lethal: if need.rank < highest { least } else { 0 },
                least: if need.owed { least } else { 0 },
            }
        };
        let mut ranks: Vec<_> = needs[..to.len()].iter().enumerate().map(least).collect();
        // To get to a planeswalker that needs it, it has to go beyond the blockers. [CR 702.19c]
        let goes = ranks.iter().filter(|r| r.least > 0).map(|r| r.rank).max().unwrap_or(0);
        for r in ranks.iter_mut().filter(|r| r.rank < goes) {
            r.least = r.lethal;
        }
        let shared = Shared { deathtouch, own: to.len(), needs, later };
        (ranks, Some(shared).filter(|s| !s.later.is_empty()))
    }
    /// The player who assigns the combat damage of this creature that attacks them, if an effect
    /// says so. [CR 510.1c]
    fn assigned_by_attacked(&self, source: ObjId) -> Option<PlayerId> {
        let mut all = self.working(&[Has::AssignsForAttackers]);
        let a = self.turn.attackers.iter().find(|a| a.obj == source)?;
        all.find(|w| a.target == Some(w.you.into())).map(|w| w.you)
    }
    /// Who chooses how this creature's combat damage is divided, if that isn't its controller
    /// because of banding: the player whose creatures it fights. [CR 702.22j, 702.22k]
    fn divided_by_other(&self, source: ObjId) -> Option<PlayerId> {
        if let Some(p) = self.assigned_by_attacked(source) {
            return Some(p);
        }
        let bands = |o: &ObjId| self.chars(*o).has(Keyword::Banding);
        let any = |these: &[ObjId]| {
            these.iter().any(bands)
                || these
                    .iter()
                    .enumerate()
                    .any(|(i, a)| these[i + 1..].iter().any(|b| self.band_with_others(&[*a, *b])))
        };
        match self.turn.attackers.iter().find(|a| a.obj == source) {
            Some(a) => any(&a.blockers).then_some(a.defender),
            None => {
                let blocked = self.turn.attackers.iter().filter(|a| a.blockers.contains(&source));
                let blocked: Vec<_> = blocked.map(|a| a.obj).collect();
                any(&blocked).then(|| self.pays_for(blocked[0]))
            }
        }
    }
    /// How much combat damage it assigns in all. [CR 510.1a]
    fn to_assign(&self, o: ObjId) -> u32 {
        let none = self
            .cants()
            .into_iter()
            .any(|(s, c)| matches!(c, Cant::AssignCombatDamage(what) if self.is_like(o, what, &s)));
        if none {
            return 0;
        }
        let n = self.strength(o, PowerUse::AssignDamage);
        let turned = |w: Working| matches!(w.ability, Ability::AssignsNegative(what) if self.is_like(o, what, &w.scope()));
        if n < 0 && self.working(&[Has::AssignsNegative]).any(turned) {
            return n.unsigned_abs();
        }
        n.max(0) as u32
    }
    /// Its power, or its toughness if it uses that instead. [CR 510.1a, 702.184c]
    pub(crate) fn strength(&self, o: ObjId, to: PowerUse) -> i32 {
        let tough = self.working(&[Has::UsesToughness]).any(|w| {
            let Ability::UsesToughness { what, to: uses } = w.ability else { return false };
            uses.contains(&to) && self.is_like(o, what, &w.scope())
        });
        let c = self.chars(o);
        if tough {
            return c.toughness.unwrap_or(0);
        }
        // [CR 609.4]
        let more = self.working(&[Has::StrongerFor]).map(|w| match w.ability {
            Ability::StrongerFor { what, to: uses, by } if uses.contains(&to) => {
                let s = w.scope();
                if self.is_like(o, what, &s) { self.value(by, &s, None) } else { 0 }
            }
            _ => 0,
        });
        c.power.unwrap_or(0).saturating_add(more.capped_sum())
    }
    /// Whether the "summoning sickness" rule stops it doing this, or attacking this. [CR 302.6, 609.4]
    pub(crate) fn is_held_back(&self, o: ObjId, from: HasteUse, target: Option<Entity>) -> bool {
        self.is_summoning_sick(o)
            && !self.working(&[Has::AsThoughHaste]).any(|w| {
                let Ability::AsThoughHaste { what, to, whom } = w.ability else { return false };
                let s = w.scope();
                let there = |t| self.is_whom(t, whom.as_ref(), &s);
                to.contains(&from)
                    && self.is_like(o, what, &s)
                    && target.map_or(whom.is_none(), there)
            })
    }
    /// Whom this attacking creature could deal its combat damage to instead of those it fights, and
    /// whether to several of them. [CR 510.1c]
    fn elsewhere(&self, o: ObjId) -> (Vec<Entity>, bool) {
        let Some(a) = self.turn.attackers.iter().find(|a| a.obj == o) else {
            return (vec![], false);
        };
        let theirs = || {
            let all = self.controlled_by(a.defender);
            all.filter(|o| self.chars(*o).is(CardType::Creature)).map(Entity::Object)
        };
        for w in self.working(&[Has::AssignsElsewhere]) {
            let Ability::AssignsElsewhere { what, divided } = w.ability else { continue };
            if !self.is_like(o, what, &w.scope()) {
                continue;
            }
            let blocked = a.blocked == Some(true);
            // Without a blocker that is left, a blocked creature assigns none at all.
            if *divided && !(blocked && a.blockers.is_empty()) {
                return ([a.defender.into()].into_iter().chain(theirs()).collect(), true);
            }
            if !divided && !blocked && theirs().next().is_some() {
                return (theirs().collect(), false);
            }
        }
        (vec![], false)
    }
    /// How two attacking or two blocking creatures exchange what they are blocked by or what they
    /// block, if each could. See `Effect::SwapBlocks`. [CR 506.4, 509.1b, 509.1g]
    pub(crate) fn swapped_blocks(&self, a: ObjId, b: ObjId) -> Vec<Event> {
        let join = |obj: ObjId, attacker: ObjId| {
            let joins = Joins::Block { attacker: Some(attacker), unblocked: false, fresh: false };
            Event::Join { obj, joins: Some(joins) }
        };
        let all = &self.turn.attackers;
        let blockers = |o| all.iter().find(|x| x.obj == o).map(|x| x.blockers.clone());
        if let (Some(of_a), Some(of_b)) = (blockers(a), blockers(b)) {
            let could = |o, by: &[ObjId]| by.iter().all(|x| self.could_block(*x, &[o]));
            if !could(a, &of_b) || !could(b, &of_a) {
                return vec![];
            }
            let mut events = vec![];
            for (from, by, to, others) in [(a, &of_a, b, &of_b), (b, &of_b, a, &of_a)] {
                for &blocker in by.iter().filter(|x| !others.contains(x)) {
                    events.push(Event::StopsBlocking { blocker, attacker: from });
                    events.push(join(blocker, to));
                }
            }
            return events;
        }
        let blocks = |o: ObjId| {
            let those = all.iter().filter(|x| x.blockers.contains(&o));
            those.map(|x| x.obj).collect::<Vec<_>>()
        };
        let (by_a, by_b) = (blocks(a), blocks(b));
        let blocking = |o| self.turn.blockers.contains(&o);
        if !blocking(a)
            || !blocking(b)
            || !self.could_block(a, &by_b)
            || !self.could_block(b, &by_a)
        {
            return vec![];
        }
        let out = [a, b].map(|obj| Event::RemoveFromCombat { obj, unblocks: false });
        let now = by_b.into_iter().map(|x| join(a, x)).chain(by_a.into_iter().map(|x| join(b, x)));
        out.into_iter().chain(now).collect()
    }
    /// Whether this creature could block all of these attacking creatures together. [CR 509.1a,
    /// 509.1b]
    fn could_block(&self, b: ObjId, attackers: &[ObjId]) -> bool {
        let Some(p) = self.obj(b).controller else { return false };
        let rules = self.rules();
        let each = |o: &ObjId| {
            let mut all = self.turn.attackers.iter();
            all.find(|x| x.obj == *o).is_some_and(|x| {
                self.same_side(x.defender, p) && !self.cant_block(&rules, b, *o, x.defender)
            })
        };
        self.is_up_to_block(b)
            && attackers.len() <= self.most_blocks(&rules, b) as usize
            && attackers.iter().all(each)
    }
    fn may_assign_as_unblocked(&self, o: ObjId) -> bool {
        self.turn.attackers.iter().any(|a| a.obj == o && a.blocked == Some(true))
            && self.working(&[Has::AssignsAsUnblocked]).any(|w| {
                let Ability::AssignsAsUnblocked(what) = w.ability else { return false };
                self.is_like(o, what, &w.scope())
            })
    }

    // [CR 510.1, 510.1a, 510.1c, 510.1d, 510.1e, 510.2, 302.4a]
    pub(crate) fn step_combat_damage(&mut self, mut f: CombatDamage) {
        // Somebody may have left with them.
        f.left.retain(|o| self.present(*o).is_some());
        let Some(&source) = f.left.last() else {
            if !f.events.is_empty() {
                self.propose(f.events);
            }
            return;
        };
        let amount = self.to_assign(source);
        let settled = f.elsewhere.clone();
        let (others, divided) =
            if settled.is_none() && amount > 0 { self.elsewhere(source) } else { (vec![], false) };
        if !others.is_empty() {
            // An answer says whether it does, or whom it is to be dealt to.
            f.elsewhere = if divided {
                self.take_yes().map(|yes| if yes { others.clone() } else { vec![] })
            } else {
                self.take_entities()
            };
            let asks = f.elsewhere.is_none();
            self.frames.push(Frame::CombatDamage(f));
            if asks {
                let player = self.obj(source).controller.expect("it is a permanent");
                let kind = if divided {
                    Kind::YesNo
                } else {
                    Kind::Select { from: others, min: 0, max: 1, ordered: false }
                };
                self.ask_about(player, Reason::Elsewhere, kind, Some(source));
            }
            return;
        }
        let elsewhere = settled.unwrap_or_default();
        let through = match f.through {
            Some(through) => through,
            None if !elsewhere.is_empty() => false,
            None if amount == 0 || !self.may_assign_as_unblocked(source) => false,
            None => {
                f.through = self.take_yes();
                let asks = f.through.is_none();
                self.frames.push(Frame::CombatDamage(f));
                if asks {
                    let own = self.obj(source).controller.expect("it is a permanent");
                    let player = self.assigned_by_attacked(source).unwrap_or(own);
                    let (why, kind) = (Reason::AsUnblocked, Kind::YesNo);
                    self.ask_about(player, why, kind, Some(source));
                }
                return;
            }
        };
        let to = if !elsewhere.is_empty() {
            elsewhere.iter().map(|e| (*e, 0)).collect()
        } else if amount > 0 {
            self.recipients(source, through)
        } else {
            vec![]
        };
        let (ranks, shared) =
            if elsewhere.is_empty() { self.limits(source, &to, &f) } else { (vec![], None) };
        let amounts = match to.len() {
            0 => vec![],
            1 => vec![amount],
            _ => match self.take_division() {
                Some(v) => v,
                None => {
                    let own = self.obj(source).controller.expect("it is a permanent");
                    let other = self.divided_by_other(source).filter(|_| elsewhere.is_empty());
                    let player = other.unwrap_or(own);
                    self.frames.push(Frame::CombatDamage(f));
                    let among = to.into_iter().map(|(e, _)| e).collect();
                    let kind = Kind::Divide {
                        total: amount,
                        among,
                        min_each: 0,
                        ranks,
                        most: vec![],
                        shared,
                    };
                    return self.ask_about(player, Reason::CombatDamage, kind, Some(source));
                }
            },
        };
        // Whatever this one passed over has to get lethal damage in the end.
        let reached = to.iter().zip(&amounts).filter(|(_, n)| **n > 0).map(|((_, r), _)| *r);
        let reached = reached.max().unwrap_or(0);
        for e in to.iter().filter(|(_, rank)| *rank < reached) {
            if !f.owed.contains(e) {
                f.owed.push(*e);
            }
        }
        let each = to.into_iter().zip(amounts).filter(|(_, n)| *n > 0);
        f.events.extend(each.map(|((target, _), amount)| Event::Damage {
            source,
            target,
            amount,
            combat: true,
        }));
        f.left.pop();
        f.through = None;
        f.elsewhere = None;
        self.frames.push(Frame::CombatDamage(f));
    }

    // ---- When ----

    /// Which phase of the turn was the first combat phase, if there has been one.
    pub(crate) fn first_combat(&self) -> Option<u32> {
        self.turn.begun.iter().find(|s| s.step.is_combat()).map(|s| s.phase)
    }
    /// "Before [the beginning of] this step" of this combat phase if it is `during` combat,
    /// or else of the first one of the turn. If the step is skipped, the time ends with the
    /// declare attackers step; if the phase is, with the precombat main phase.
    // [CR 506.8, 506.8a, 506.8b, 506.8c, 506.8d, 506.8e, 506.8g]
    pub(crate) fn is_before(&self, step: Step, during: bool) -> bool {
        let (now, phase) = (self.turn.step, self.turn.phase);
        match self.first_combat() {
            None => !during && now <= Step::PrecombatMain,
            Some(first) => now.is_combat() && now < step && (during || first == phase),
        }
    }
    /// "After [the beginning of] this step", in the same way. A step that is skipped has
    /// no time after it.
    // [CR 506.8, 506.8a, 506.8b, 506.8c, 506.8d, 506.8f, 506.8g]
    pub(crate) fn is_after(&self, step: Step, during: bool) -> bool {
        let phase = if during { Some(self.turn.phase) } else { self.first_combat() };
        let of = |s: &&Planned| Some(s.phase) == phase;
        if !step.is_combat() {
            // "After combat": when the first combat phase has ended.
            return phase.is_some_and(|p| p != self.turn.phase);
        }
        self.turn.begun.iter().filter(of).any(|s| s.step == step)
    }
}
