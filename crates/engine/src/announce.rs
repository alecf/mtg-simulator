//! Putting spells and abilities on the stack and paying costs
//! (CR 601.2, 602.2, 603.3c–d, 118, 605.3).

use crate::{
    card::{Ability, Activated, Body, Cost, Effect, Pick, Target},
    decision::{Choice, Kind, Reason},
    eval::Scope,
    event::{Event, MoveCause, simple_move},
    frame::Frame,
    resolve::Run,
    state::*,
    types::{CardType, Entity, ManaCost, ManaSymbol, ManaType, ObjId, PlayerId},
};
use serde::{Deserialize, Serialize};
use std::sync::Arc;

#[derive(Clone, Hash, Debug, Serialize, Deserialize)]
pub struct Announce {
    player: PlayerId,
    what: What,
    /// The spell or ability on the stack.
    obj: Option<ObjId>,
    stage: Stage,
    announced: Announced,
    /// The game just before, for casting and activating. [CR 734.1]
    before: Option<Arc<Game>>,
}

#[derive(Clone, Hash, Debug, Serialize, Deserialize)]
pub enum What {
    Cast(ObjId),
    Activate { source: ObjId, ability: usize },
    Trigger(Box<Pending>),
}

/// The lettered steps of CR 601.2.
#[derive(Clone, Copy, Hash, Debug, Serialize, Deserialize)]
enum Stage {
    Propose,
    Modes,
    X,
    /// The targets of one part, for one instance of the word "target".
    Targets(usize, usize),
    Divide(usize, usize),
    Cost,
    Paid,
}

/// Paying a cost. Sets `Game::paid`.
#[derive(Clone, Hash, Debug, Serialize, Deserialize)]
pub struct Pay {
    player: PlayerId,
    scope: Scope,
    /// Colored and colorless parts, then generic ones as `None`.
    mana: Vec<Option<ManaType>>,
    others: Vec<Cost>,
    stage: PayStage,
}

#[derive(Clone, Hash, Debug, Serialize, Deserialize)]
enum PayStage {
    /// Mana abilities may be activated. [CR 601.2g]
    Window,
    /// Mana picked so far for the first parts of the cost.
    Mana(Vec<Mana>),
    /// Position among the other costs.
    Others(usize),
}

#[derive(Clone, Hash, Debug, Serialize, Deserialize)]
pub struct ManaAbility {
    player: PlayerId,
    obj: ObjId,
    ability: u32,
    paying: bool,
}

impl ManaAbility {
    pub fn new(player: PlayerId, obj: ObjId, ability: u32) -> Self {
        ManaAbility { player, obj, ability, paying: false }
    }
}

impl Game {
    // ---- What can be begun ----

    fn activated(&self, obj: ObjId, ability: usize) -> &Arc<Activated> {
        let found = self.chars(obj).activated().find(|(i, _)| *i == ability);
        found.expect("the ability was offered").1
    }
    pub(crate) fn is_mana_ability(&self, obj: ObjId, ability: u32) -> bool {
        self.activated(obj, ability as usize).is_mana_ability()
    }

    /// What casting costs apart from choices. [CR 601.2f, 118.8]
    fn casting_cost(&self, card: ObjId) -> Option<Vec<Cost>> {
        let c = self.chars(card);
        let mut cost = vec![Cost::Mana(c.mana_cost.clone()?)]; // [CR 118.6]
        cost.extend(
            c.abilities
                .iter()
                .flat_map(|a| match a {
                    Ability::AdditionalCost(v) => &v[..],
                    _ => &[],
                })
                .cloned(),
        );
        Some(cost)
    }

    pub(crate) fn could_cast(&self, p: PlayerId, card: ObjId) -> bool {
        let scope = Scope::new(card, p);
        self.casting_cost(card).is_some_and(|c| self.could_pay(p, &c, &scope))
            && self.chars(card).spell().is_none_or(|b| self.can_announce(b, &scope))
    }

    /// Abilities other than mana abilities that `p` can activate. [CR 602.2, 602.5]
    pub(crate) fn activations(&self, p: PlayerId, sorcery_time: bool) -> Vec<Choice> {
        let mut out = vec![];
        for obj in self.usable_by(p) {
            for (i, a) in self.chars(obj).activated() {
                let scope = Scope::new(obj, p);
                if !a.is_mana_ability()
                    && (sorcery_time || !a.sorcery_speed)
                    && self.may_use(obj, i, a)
                    && self.could_pay(p, &a.cost, &scope)
                    && self.can_announce(&a.body, &scope)
                {
                    out.push(Choice::Activate { obj, ability: i as u32 });
                }
            }
        }
        out
    }

    /// Objects whose abilities `p` may activate if they work there. [CR 602.2]
    fn usable_by(&self, p: PlayerId) -> impl Iterator<Item = ObjId> + use<'_> {
        let own = [&self.player(p).hand, &self.player(p).graveyard];
        self.controlled_by(p).chain(own.into_iter().flatten().copied())
    }

    fn may_use(&self, obj: ObjId, index: usize, a: &Activated) -> bool {
        let o = self.obj(obj);
        let used = o.used.iter().find(|(i, _)| *i == index).map_or(0, |(_, n)| *n);
        a.zone == o.zone && a.per_turn.is_none_or(|limit| used < limit)
    }

    /// Whether there are enough legal targets, as far as can be told before X is
    /// chosen. [CR 601.2c, 700.2a]
    fn can_announce(&self, body: &Body, s: &Scope) -> bool {
        let targets = body
            .targets
            .iter()
            .all(|t| self.count(&t.min, s) <= self.legal_targets(t, s, None).len());
        targets
            && body.modes.as_ref().is_none_or(|m| {
                let legal = m.options.iter().filter(|b| self.can_announce(b, s)).count();
                legal >= if m.repeat { m.min.min(1) } else { m.min } as usize
            })
    }

    /// `not` is the spell or ability itself. [CR 115.5]
    pub(crate) fn legal_targets(&self, t: &Target, s: &Scope, not: Option<ObjId>) -> Vec<Entity> {
        let mut v = self.find(&t.what, s);
        v.retain(|e| not.is_none_or(|o| *e != Entity::Object(o)));
        v
    }

    // ---- Announcing ----

    pub(crate) fn announce(&mut self, player: PlayerId, what: What, before: Option<Arc<Game>>) {
        let announced = match &what {
            What::Trigger(t) => Announced {
                cause: Some(t.cause.clone()),
                slots: t.slots.clone(),
                x: t.x,
                ..Announced::default()
            },
            _ => Announced::default(),
        };
        let stage = Stage::Propose;
        self.frames.push(Frame::Announce(Box::new(Announce {
            player,
            what,
            obj: None,
            stage,
            announced,
            before,
        })));
    }

    /// The scope for choices about an object on the stack.
    pub(crate) fn stack_scope(&self, obj: ObjId, a: &Announced) -> Scope {
        let o = self.obj(obj);
        let source = match &o.kind {
            ObjKind::Ability(x) => x.source,
            _ => obj,
        };
        Scope {
            x: a.x.unwrap_or(0),
            cause: a.cause.clone().unwrap_or_default(),
            slots: a.slots.clone(),
            ..Scope::new(source, o.controller.unwrap_or(o.owner))
        }
    }

    pub(crate) fn step_announce(&mut self, mut f: Box<Announce>) {
        let Some(obj) = f.obj else { return self.propose_object(f) };
        let scope = self.stack_scope(obj, &f.announced);
        let player = f.player;
        match f.stage {
            Stage::Propose => unreachable!("done before there is an object"),
            // [CR 601.2b, 700.2, 700.2a, 700.2b, 700.2d]
            Stage::Modes => {
                let body = self.body_of(obj);
                let Some(m) = body.as_ref().and_then(|b| b.modes.as_ref()) else {
                    f.announced.parts = body.into_iter().map(part).collect();
                    f.stage = Stage::X;
                    return self.frames.push(Frame::Announce(f));
                };
                let chosen = &f.announced.modes;
                let mut options: Vec<_> = (0..m.options.len())
                    .filter(|i| m.repeat || !chosen.contains(i))
                    .filter(|i| self.can_announce(&m.options[*i], &scope))
                    .map(Choice::Mode)
                    .collect();
                let n = chosen.len() as u32;
                if n == m.max || (options.is_empty() && n >= m.min) {
                    // Carried out in printed order. [CR 700.2d, 608.2c]
                    f.announced.modes.sort_unstable();
                    let modes = f.announced.modes.iter();
                    f.announced.parts = modes.map(|i| part(m.options[*i].clone())).collect();
                    f.stage = Stage::X;
                    return self.frames.push(Frame::Announce(f));
                }
                if options.is_empty() {
                    return self.fail(*f);
                }
                if n >= m.min {
                    options.push(Choice::Done);
                }
                match self.take_choice().map(|i| options[i]) {
                    None => {
                        self.frames.push(Frame::Announce(f));
                        self.ask(player, Reason::Mode, Kind::Choose { options, reverses: None });
                    }
                    Some(Choice::Mode(i)) => {
                        f.announced.modes.push(i);
                        self.frames.push(Frame::Announce(f));
                    }
                    Some(_) => {
                        // Done: pretend this was the maximum.
                        f.announced.modes.sort_unstable();
                        let modes = f.announced.modes.iter();
                        f.announced.parts = modes.map(|i| part(m.options[*i].clone())).collect();
                        f.stage = Stage::X;
                        self.frames.push(Frame::Announce(f));
                    }
                }
            }
            // [CR 601.2b, 107.3a]
            Stage::X => {
                let cost = self.cost_of(&f);
                let symbols = cost.iter().map(x_symbols).sum::<usize>();
                if symbols > 0 && f.announced.x.is_none() {
                    let Some(x) = self.take_number() else {
                        let max = (self.mana_limit(player) / symbols) as u32;
                        self.frames.push(Frame::Announce(f));
                        return self.ask(player, Reason::X, Kind::Number { min: 0, max });
                    };
                    f.announced.x = Some(x as i32);
                }
                f.stage = Stage::Targets(0, 0);
                self.frames.push(Frame::Announce(f));
            }
            // [CR 601.2c, 603.3d, 115.3]
            Stage::Targets(p, t) => {
                let Some(part) = f.announced.parts.get(p) else {
                    f.stage = Stage::Cost;
                    let announced = Arc::new(f.announced.clone());
                    self.frames.push(Frame::Announce(f));
                    return self.propose(vec![Event::Announce { obj, announced }]);
                };
                let Some(spec) = part.body.targets.get(t).cloned() else {
                    f.stage = Stage::Targets(p + 1, 0);
                    return self.frames.push(Frame::Announce(f));
                };
                let scope = Scope { targets: part.targets.clone(), ..scope };
                let from = self.legal_targets(&spec, &scope, Some(obj));
                let min = self.count(&spec.min, &scope);
                let mut max = self.count(&spec.max, &scope).min(from.len());
                if let Some(total) = &spec.divide {
                    max = max.min(self.count(total, &scope)); // [CR 601.2d]
                }
                if min > max {
                    return self.fail(*f);
                }
                if max == 0 {
                    f.announced.parts[p].targets.push(vec![]);
                    f.announced.parts[p].divided.push(vec![]);
                    f.stage = Stage::Targets(p, t + 1);
                    return self.frames.push(Frame::Announce(f));
                }
                if let Some(chosen) = self.take_entities() {
                    f.announced.parts[p].targets.push(chosen);
                    f.stage = Stage::Divide(p, t);
                    self.frames.push(Frame::Announce(f));
                } else {
                    self.frames.push(Frame::Announce(f));
                    let kind = Kind::Select { from, min, max, ordered: false };
                    self.ask(player, Reason::Targets, kind);
                }
            }
            // [CR 601.2d]
            Stage::Divide(p, t) => {
                let part = &mut f.announced.parts[p];
                let among = part.targets[t].clone();
                let shares = match &part.body.targets[t].divide {
                    Some(total) if !among.is_empty() => match self.take_division() {
                        Some(shares) => shares,
                        None => {
                            let total = self.count(total, &scope) as u32;
                            self.frames.push(Frame::Announce(f));
                            let kind = Kind::Divide { total, among, min_each: 1 };
                            return self.ask(player, Reason::DivideAmongTargets, kind);
                        }
                    },
                    _ => vec![],
                };
                part.divided.push(shares);
                f.stage = Stage::Targets(p, t + 1);
                self.frames.push(Frame::Announce(f));
            }
            // [CR 601.2f]
            Stage::Cost => {
                if matches!(f.what, What::Trigger(_)) {
                    return; // It is on the stack.
                }
                let cost = self.cost_of(&f);
                f.stage = Stage::Paid;
                self.frames.push(Frame::Announce(f));
                self.pay(player, &cost, scope);
            }
            // [CR 601.2i]
            Stage::Paid => {
                if !self.paid {
                    return self.fail(*f);
                }
                match f.what {
                    What::Cast(_) => self.propose(vec![Event::SpellCast { spell: obj }]),
                    What::Activate { source, ability } => {
                        if self.present(source).is_some() {
                            self.propose(vec![Event::Used { obj: source, ability }]);
                        }
                    }
                    What::Trigger(_) => {}
                }
            }
        }
    }

    /// Create the object on the stack. [CR 601.2a, 602.2a, 603.3]
    fn propose_object(&mut self, mut f: Box<Announce>) {
        if let Stage::Propose = f.stage {
            let on_stack = |ability: StackAbility, announced: &Announced| Event::PutOnStack {
                kind: ObjKind::Ability(Arc::new(ability)),
                controller: f.player,
                announced: Arc::new(announced.clone()),
                became: None,
            };
            let event = match &f.what {
                What::Cast(card) => Event::Move {
                    obj: *card,
                    to: Zone::Stack,
                    bottom: false,
                    controller: Some(f.player),
                    cause: MoveCause::Cast,
                    became: None,
                },
                What::Activate { source, ability } => {
                    let body = self.activated(*source, *ability).body.clone();
                    let a = StackAbility::new(*source, body, None, Some(*ability));
                    on_stack(a, &f.announced)
                }
                What::Trigger(t) => on_stack(t.ability.clone(), &f.announced),
            };
            f.stage = Stage::Modes;
            self.frames.push(Frame::Announce(f));
            return self.propose(vec![event]);
        }
        f.obj = self.committed.iter().find_map(|e| match e {
            Event::Move { became, .. } | Event::PutOnStack { became, .. } => *became,
            _ => None,
        });
        assert!(f.obj.is_some(), "it was put on the stack");
        self.frames.push(Frame::Announce(f));
    }

    fn body_of(&self, obj: ObjId) -> Option<Arc<Body>> {
        match &self.obj(obj).kind {
            ObjKind::Ability(a) => Some(a.body.clone()),
            _ => self.chars(obj).spell().cloned(),
        }
    }

    /// The total cost, with X filled in. [CR 601.2f, 602.2b]
    fn cost_of(&self, f: &Announce) -> Vec<Cost> {
        match &f.what {
            What::Cast(_) => {
                // Only cards with a mana cost are offered.
                self.casting_cost(f.obj.unwrap()).unwrap_or_default()
            }
            What::Activate { source, ability } => self.activated(*source, *ability).cost.clone(),
            What::Trigger(_) => vec![],
        }
    }

    /// It can't go on. A spell or activated ability is undone; a triggered ability
    /// is removed from the stack. [CR 734.1, 603.3c, 603.3d]
    fn fail(&mut self, f: Announce) {
        let Some(before) = f.before else {
            return self.propose(vec![Event::Cease { obj: f.obj.unwrap() }]);
        };
        // Everything is undone, except that it took decisions. Random numbers are
        // not reused, and `sample` may have changed the cards.
        *self = Game {
            log: std::mem::take(&mut self.log),
            decisions: self.decisions,
            cards: self.cards.clone(),
            rng: self.rng.clone(),
            shufflers: std::mem::take(&mut self.shufflers),
            ..Arc::unwrap_or_clone(before)
        };
    }

    // ---- Paying ----

    /// Start paying; `Game::paid` says how it went once this is done.
    pub(crate) fn pay(&mut self, player: PlayerId, cost: &[Cost], scope: Scope) {
        let (mana, others) = split_cost(cost, scope.x as usize);
        let mana = mana.expect("only costs that are supported are offered");
        let stage = PayStage::Window;
        self.frames.push(Frame::Pay(Box::new(Pay { player, scope, mana, others, stage })));
    }

    // [CR 601.2g, 601.2h, 118.3, 118.3a, 118.3c]
    pub(crate) fn step_pay(&mut self, mut f: Box<Pay>) {
        let player = f.player;
        match &mut f.stage {
            PayStage::Window => {
                let payable = |g: &Game| g.can_pay_others(player, &f.others, &f.scope);
                if f.mana.is_empty() {
                    // Nothing to activate mana abilities for.
                    self.paid = false;
                    if payable(self) {
                        f.stage = PayStage::Others(0);
                        self.frames.push(Frame::Pay(f));
                    }
                    return;
                }
                let mut options = self.mana_abilities(player);
                options.push(Choice::Pay);
                let pool: Vec<_> = self.player(player).mana.iter().map(|m| vec![m.kind]).collect();
                let enough = covers(&f.mana, &pool) && payable(self);
                match self.take_choice().map(|i| options[i]) {
                    None => {
                        let reverses = (!enough).then_some(options.len() - 1);
                        self.frames.push(Frame::Pay(f));
                        let kind = Kind::Choose { options, reverses };
                        self.ask(player, Reason::ManaAbilities, kind);
                    }
                    Some(Choice::Activate { obj, ability }) => {
                        self.frames.push(Frame::Pay(f));
                        let a = ManaAbility::new(player, obj, ability);
                        self.frames.push(Frame::ManaAbility(a));
                    }
                    Some(_) if enough => {
                        f.stage = PayStage::Mana(vec![]);
                        self.frames.push(Frame::Pay(f));
                    }
                    Some(_) => self.paid = false,
                }
            }
            PayStage::Mana(chosen) => {
                // One option per type of mana left; mana of one type is interchangeable.
                let mut left = self.player(player).mana.clone();
                for m in chosen.iter() {
                    left.remove(left.iter().position(|x| x == m).unwrap());
                }
                let Some(part) = f.mana.get(chosen.len()) else {
                    let mana = std::mem::take(chosen);
                    f.stage = PayStage::Others(0);
                    self.frames.push(Frame::Pay(f));
                    return self.propose(vec![Event::SpendMana { player, mana }]);
                };
                left.retain(|m| part.is_none_or(|t| t == m.kind));
                left.sort();
                left.dedup_by_key(|m| m.kind);
                if let Some(i) = self.take_choice() {
                    chosen.push(left[i]);
                    self.frames.push(Frame::Pay(f));
                } else {
                    self.frames.push(Frame::Pay(f));
                    let options = left.into_iter().map(Choice::Spend).collect();
                    let kind = Kind::Choose { options, reverses: None };
                    self.ask(player, Reason::SpendMana, kind);
                }
            }
            PayStage::Others(i) => {
                let Some(cost) = f.others.get(*i).cloned() else {
                    self.paid = true;
                    return;
                };
                if !self.can_pay_one(player, &cost, &f.scope) {
                    self.paid = false; // An earlier payment used it up.
                    return;
                }
                let events = match &cost {
                    Cost::Mana(_) => unreachable!("split off"),
                    Cost::Tap => vec![Event::Tap { obj: f.scope.source }],
                    // [CR 118.3b, 119.4]
                    Cost::Life(v) => match self.count(v, &f.scope) as u32 {
                        0 => vec![],
                        amount => vec![Event::LoseLife { player, amount }],
                    },
                    Cost::Sacrifice(pick)
                    | Cost::Discard(pick)
                    | Cost::Exile(pick)
                    | Cost::TapUntapped(pick) => {
                        let n = self.count(&pick.count, &f.scope);
                        let from = self.payment_candidates(player, &cost, pick, &f.scope);
                        let chosen = if from.len() == n {
                            from
                        } else if let Some(v) = self.take_objects() {
                            v
                        } else {
                            self.frames.push(Frame::Pay(f));
                            let from = from.into_iter().map(Entity::Object).collect();
                            let kind = Kind::Select { from, min: n, max: n, ordered: false };
                            return self.ask(player, Reason::PayCost, kind);
                        };
                        let to = |z, cause| {
                            chosen.iter().map(|o| simple_move(*o, z, cause)).collect::<Vec<_>>()
                        };
                        match cost {
                            Cost::Sacrifice(_) => to(Zone::Graveyard, MoveCause::Sacrifice),
                            Cost::Discard(_) => to(Zone::Graveyard, MoveCause::Discard),
                            Cost::Exile(_) => to(Zone::Exile, MoveCause::Effect),
                            _ => chosen.iter().map(|obj| Event::Tap { obj: *obj }).collect(),
                        }
                    }
                };
                *i += 1;
                self.frames.push(Frame::Pay(f));
                if !events.is_empty() {
                    self.propose(events);
                }
            }
        }
    }

    fn payment_candidates(&self, p: PlayerId, cost: &Cost, pick: &Pick, s: &Scope) -> Vec<ObjId> {
        let ok = |o: &ObjId| self.has_qualities(Entity::Object(*o), &pick.what, s);
        match cost {
            Cost::Discard(_) => self.player(p).hand.iter().copied().filter(ok).collect(),
            // [CR 701.21a]
            Cost::Sacrifice(_) => self.controlled_by(p).filter(ok).collect(),
            Cost::TapUntapped(_) => {
                self.controlled_by(p).filter(|o| !self.obj(*o).tapped && ok(o)).collect()
            }
            _ => self.find(&pick.what, s).into_iter().filter_map(Entity::object).collect(),
        }
    }

    fn can_pay_one(&self, p: PlayerId, cost: &Cost, s: &Scope) -> bool {
        match cost {
            Cost::Mana(_) => true,
            // [CR 107.5, 118.3, 302.6, 602.5a]
            Cost::Tap => {
                let sick =
                    self.chars(s.source).is(CardType::Creature) && self.is_summoning_sick(s.source);
                self.present(s.source).is_some_and(|o| o.zone == Zone::Battlefield && !o.tapped)
                    && !sick
            }
            Cost::Life(v) => {
                let n = self.value(v, s, None);
                n <= 0 || self.player(p).life >= n
            }
            Cost::Sacrifice(pick)
            | Cost::Discard(pick)
            | Cost::Exile(pick)
            | Cost::TapUntapped(pick) => {
                self.payment_candidates(p, cost, pick, s).len() >= self.count(&pick.count, s)
            }
        }
    }
    fn can_pay_others(&self, p: PlayerId, costs: &[Cost], s: &Scope) -> bool {
        costs.iter().all(|c| self.can_pay_one(p, c, s))
    }

    /// Whether the player could pay with what they have and the mana they can make.
    /// Used to decide what to offer, so it must never wrongly say no.
    pub(crate) fn could_pay(&self, p: PlayerId, cost: &[Cost], s: &Scope) -> bool {
        let (mana, others) = split_cost(cost, 0);
        let Some(mana) = mana else { return false };
        self.can_pay_others(p, &others, s)
            && (mana.is_empty()
                || self.mana_sources(p).is_none_or(|sources| covers(&mana, &sources)))
    }

    /// The most mana the player might be able to spend.
    fn mana_limit(&self, p: PlayerId) -> usize {
        self.mana_sources(p).map_or(99, |v| v.len())
    }

    /// Mana available or producible: each entry is one mana that can be any one of
    /// these types. `None` if it is too complicated to say.
    fn mana_sources(&self, p: PlayerId) -> Option<Vec<Vec<ManaType>>> {
        let mut sources: Vec<Vec<ManaType>> =
            self.player(p).mana.iter().map(|m| vec![m.kind]).collect();
        let mut last = None;
        for c in self.mana_abilities(p) {
            let Choice::Activate { obj, ability } = c else { continue };
            let a = self.activated(obj, ability as usize);
            let makes = match &a.body.effects[..] {
                [Effect::AddMana(v)] if v.len() == 1 => v.clone(),
                [Effect::AddManaOf { choices, count: crate::card::Value::N(1) }] => choices.clone(),
                _ => return None,
            };
            if a.cost != [Cost::Tap] {
                return None;
            }
            // Abilities of one permanent that all need {T} are alternatives.
            if last == Some(obj) {
                sources.last_mut().unwrap().extend(makes);
            } else {
                sources.push(makes);
            }
            last = Some(obj);
        }
        Some(sources)
    }

    // ---- Mana abilities ----

    /// Mana abilities `p` can activate now. [CR 605.3a]
    pub(crate) fn mana_abilities(&self, p: PlayerId) -> Vec<Choice> {
        let mut out = vec![];
        for obj in self.usable_by(p) {
            for (i, a) in self.chars(obj).activated() {
                // Not again before it has resolved. [CR 605.3c]
                let busy = self.frames.iter().any(
                    |f| matches!(f, Frame::ManaAbility(m) if m.obj == obj && m.ability == i as u32),
                );
                if a.is_mana_ability()
                    && !busy
                    && self.may_use(obj, i, a)
                    && self.could_pay_simply(p, &a.cost, &Scope::new(obj, p))
                {
                    out.push(Choice::Activate { obj, ability: i as u32 });
                }
            }
        }
        out
    }
    /// Counts only mana already there, so that this doesn't go round in circles:
    /// other mana abilities can be activated first.
    fn could_pay_simply(&self, p: PlayerId, cost: &[Cost], s: &Scope) -> bool {
        let (mana, others) = split_cost(cost, 0);
        let pool: Vec<_> = self.player(p).mana.iter().map(|m| vec![m.kind]).collect();
        mana.is_some_and(|m| covers(&m, &pool)) && self.can_pay_others(p, &others, s)
    }

    // [CR 605.3b, 405.6c]
    pub(crate) fn step_mana_ability(&mut self, mut f: ManaAbility) {
        let scope = Scope::new(f.obj, f.player);
        // The ability exists independently of its source. [CR 113.7a]
        let a = self.activated(f.obj, f.ability as usize).clone();
        if !f.paying {
            f.paying = true;
            let player = f.player;
            self.frames.push(Frame::ManaAbility(f));
            return self.pay(player, &a.cost, scope);
        }
        if self.paid {
            self.frames.push(Frame::Run(Box::new(Run::mana_ability(scope, a.body.clone()))));
            if self.present(f.obj).is_some() && a.per_turn.is_some() {
                self.propose(vec![Event::Used { obj: f.obj, ability: f.ability as usize }]);
            }
        }
    }
}

fn part(body: Arc<Body>) -> Part {
    Part { body, targets: vec![], divided: vec![] }
}

fn x_symbols(c: &Cost) -> usize {
    match c {
        Cost::Mana(m) => m.0.iter().filter(|s| **s == ManaSymbol::X).count(),
        Cost::Life(crate::card::Value::X) => 1,
        _ => 0,
    }
}

type ManaParts = Vec<Option<ManaType>>;

/// Separate the mana from the rest. `None` if a symbol is unsupported.
fn split_cost(cost: &[Cost], x: usize) -> (Option<ManaParts>, Vec<Cost>) {
    let (mut mana, mut others) = (Some(vec![]), vec![]);
    for c in cost {
        match c {
            Cost::Mana(m) => match (&mut mana, cost_parts(m, x)) {
                (Some(all), Some(parts)) => all.extend(parts),
                _ => mana = None,
            },
            other => others.push(other.clone()),
        }
    }
    if let Some(m) = &mut mana {
        m.sort_by_key(|p| p.is_none());
    }
    (mana, others)
}

/// One entry per mana to pay, generic last; `None` if a symbol is unsupported.
fn cost_parts(cost: &ManaCost, x: usize) -> Option<ManaParts> {
    let mut parts = vec![];
    for s in &cost.0 {
        match *s {
            ManaSymbol::Generic(n) => parts.extend((0..n).map(|_| None)),
            ManaSymbol::X => parts.extend((0..x).map(|_| None)),
            ManaSymbol::Colored(c) => parts.push(Some(c.into())),
            ManaSymbol::Colorless => parts.push(Some(ManaType::Colorless)),
            _ => return None,
        }
    }
    parts.sort_by_key(|p| p.is_none());
    Some(parts)
}

/// Whether distinct sources can cover every part of the cost. A source is one
/// mana that may be any of several types. (Bipartite matching.) [CR 107.4a, 107.4b]
fn covers(cost: &[Option<ManaType>], sources: &[Vec<ManaType>]) -> bool {
    fn assign(
        part: usize,
        typed: &[ManaType],
        sources: &[Vec<ManaType>],
        used: &mut [Option<usize>],
        seen: &mut [bool],
    ) -> bool {
        for s in 0..sources.len() {
            if !seen[s] && sources[s].contains(&typed[part]) {
                seen[s] = true;
                if used[s].is_none_or(|other| assign(other, typed, sources, used, seen)) {
                    used[s] = Some(part);
                    return true;
                }
            }
        }
        false
    }
    if cost.len() > sources.len() {
        return false;
    }
    let typed: Vec<ManaType> = cost.iter().flatten().copied().collect();
    let mut used = vec![None; sources.len()];
    (0..typed.len()).all(|p| assign(p, &typed, sources, &mut used, &mut vec![false; sources.len()]))
}

#[cfg(test)]
mod tests {
    use super::*;
    use ManaType::*;

    // [CR 107.4a, 107.4b]
    #[test]
    fn covering_a_cost() {
        let cost = |s: &str| cost_parts(&s.parse().unwrap(), 2).unwrap();
        let dual = vec![Green, White];
        let g = vec![Green];
        assert!(covers(&cost("{0}"), &[]));
        assert!(covers(&cost("{1}{G}"), &[vec![Red], g.clone()]));
        assert!(!covers(&cost("{G}{G}"), &[vec![Red], g.clone()]));
        assert!(!covers(&cost("{1}{G}"), std::slice::from_ref(&g)));
        // The dual land has to move from green to white.
        assert!(covers(&cost("{G}{W}"), &[dual.clone(), g.clone()]));
        assert!(!covers(&cost("{W}{W}"), &[dual, g]));
        assert!(!covers(&cost("{C}"), &[vec![White]]), "colored mana can't pay {{C}}");
        assert!(covers(&cost("{1}"), &[vec![Colorless]]));
        assert!(covers(&cost("{X}"), &[vec![Red], vec![Red]]));
        assert!(!covers(&cost("{X}"), &[vec![Red]]));
    }
}
