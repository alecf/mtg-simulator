//! Reading the game through the effect language: references, values, conditions,
//! and filters. Nothing here changes anything.

use crate::{
    card::{Condition, Filter, Ref, Slot, Value},
    state::*,
    types::{CardType, CounterKind, Counters, Entity, ObjId, PlayerId},
};
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;

/// What the words of a spell or ability refer to.
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
pub struct Scope {
    /// "This": the spell, or the source of the ability. [CR 113.7]
    pub source: ObjId,
    pub you: PlayerId,
    pub x: i32,
    pub cause: Cause,
    pub slots: Slots,
    /// Numbers remembered while resolving.
    pub numbers: BTreeMap<Slot, i32>,
    pub targets: Vec<Vec<Entity>>,
    pub divided: Vec<Vec<u32>>,
}

impl Scope {
    pub fn new(source: ObjId, you: PlayerId) -> Self {
        Scope {
            source,
            you,
            x: 0,
            cause: Cause::default(),
            slots: Slots::new(),
            numbers: BTreeMap::new(),
            targets: vec![],
            divided: vec![],
        }
    }
    /// This recipient's share of a divided amount.
    fn share(&self, of: Entity) -> i32 {
        let each = self.targets.iter().zip(&self.divided);
        let mut shares = each.flat_map(|(t, d)| t.iter().zip(d));
        shares.find(|(t, _)| **t == of).map_or(0, |(_, n)| *n as i32)
    }
}

/// Zones a filter names. None means the battlefield. [CR 109.2, 115.2]
fn zones(filters: &[Filter], out: &mut Vec<Zone>) {
    for f in filters {
        match f {
            Filter::In(z) if !out.contains(z) => out.push(*z),
            Filter::OneOf(v) => zones(v, out),
            _ => {}
        }
    }
}

/// Everything chosen as a target of something on the stack. [CR 115.9a]
fn targets_of(o: &Object) -> impl Iterator<Item = Entity> {
    let parts = o.announced.iter().flat_map(|a| &a.parts);
    parts.flat_map(|p| p.targets.iter().flatten().copied())
}

impl Game {
    pub(crate) fn refs(&self, r: &Ref, s: &Scope) -> Vec<Entity> {
        let players = |v: Vec<Entity>, f: &dyn Fn(&Object) -> Option<PlayerId>| {
            let mut out = vec![];
            for e in v {
                let p = match e {
                    Entity::Object(o) => self.object(o).and_then(f),
                    Entity::Player(p) => Some(p),
                };
                out.extend(p.map(Entity::Player).filter(|p| !out.contains(p)));
            }
            out
        };
        match r {
            Ref::This => vec![s.source.into()],
            Ref::You => vec![Entity::Player(s.you)],
            Ref::Opponents => self.apnap().filter(|p| *p != s.you).map(Entity::Player).collect(),
            Ref::Players => self.apnap().map(Entity::Player).collect(),
            Ref::Target(i) => s.targets.get(*i).cloned().unwrap_or_default(),
            // [CR 109.4]
            Ref::Controller(r) => players(self.refs(r, s), &|o| o.controller),
            Ref::Owner(r) => players(self.refs(r, s), &|o| Some(o.owner)),
            Ref::All(f) => self.find(f, s),
            Ref::Each(v) => {
                let mut out = vec![];
                for e in v.iter().flat_map(|r| self.refs(r, s)) {
                    if !out.contains(&e) {
                        out.push(e);
                    }
                }
                out
            }
            Ref::Triggering => s.cause.objects.iter().map(|o| Entity::Object(*o)).collect(),
            Ref::TriggeringNow => {
                let now = |o: &ObjId| match &self.obj(*o).departed {
                    Some(d) => d.became,
                    None => Some(*o),
                };
                // Only in the first zone it went to. [CR 400.7e, 603.6c]
                s.cause.objects.iter().filter_map(now).map(Entity::Object).collect()
            }
            Ref::TriggeringOther => s.cause.other.into_iter().collect(),
            Ref::Linked(name) => self.obj(s.source).linked.get(name).cloned().unwrap_or_default(),
            Ref::TriggeringPlayer => s.cause.player.map(Entity::Player).into_iter().collect(),
            Ref::Slot(name) => s.slots.get(name).cloned().unwrap_or_default(),
        }
    }
    pub(crate) fn ref_players(&self, r: &Ref, s: &Scope) -> Vec<PlayerId> {
        self.refs(r, s).into_iter().filter_map(Entity::player).collect()
    }
    /// The objects referred to that are still where they were.
    pub(crate) fn ref_objects(&self, r: &Ref, s: &Scope) -> Vec<ObjId> {
        let objects = self.refs(r, s).into_iter().filter_map(Entity::object);
        objects.filter(|o| self.present(*o).is_some()).collect()
    }

    /// `it` is the recipient, for amounts that differ between recipients.
    // [CR 608.2h, 107.1b]
    pub(crate) fn value(&self, v: &Value, s: &Scope, it: Option<Entity>) -> i32 {
        let objects = |r: &Ref, f: &dyn Fn(ObjId) -> i32| {
            self.refs(r, s).into_iter().filter_map(Entity::object).map(f).sum()
        };
        let players = |r: &Ref, f: &dyn Fn(&Player) -> i32| {
            self.ref_players(r, s).into_iter().map(|p| f(self.player(p))).sum()
        };
        match v {
            Value::N(n) => *n,
            Value::X => s.x,
            Value::Count(r) => self.refs(r, s).len() as i32,
            Value::Power(r) => objects(r, &|o| self.chars(o).power.unwrap_or(0)),
            Value::Toughness(r) => objects(r, &|o| self.chars(o).toughness.unwrap_or(0)),
            Value::ManaValue(r) => objects(r, &|o| self.mana_value(o)),
            Value::ColorCount(r) => objects(r, &|o| self.chars(o).colors.len() as i32),
            Value::Life(r) => players(r, &|p| p.life),
            Value::HandSize(r) => players(r, &|p| p.hand.len() as i32),
            Value::Counters(kind, r) => {
                let all = self.refs(r, s).into_iter();
                all.map(|e| self.counters_on(e, kind) as i32).sum()
            }
            Value::Stored(name) => s.numbers.get(name).copied().unwrap_or(0),
            Value::TimesPaid(name) => self.paid_costs(s, |a| a.paid.get(name).copied()),
            Value::ManaSpent(kind) => self
                .paid_costs(s, |a| Some(a.spent.iter().filter(|m| m.kind == *kind).count() as u32)),
            Value::TriggeringAmount => s.cause.amount,
            Value::Divided => it.map_or(0, |it| s.share(it)),
            Value::Sum(v) => v.iter().map(|v| self.value(v, s, it)).sum(),
            Value::Times(n, v) => n * self.value(v, s, it),
        }
    }
    /// Something about how the source was cast. [CR 607.2p, 400.7d]
    fn paid_costs(&self, s: &Scope, f: impl Fn(&Announced) -> Option<u32>) -> i32 {
        self.obj(s.source).announced.as_deref().and_then(f).unwrap_or(0) as i32
    }
    /// A number of things, which can't be negative. [CR 107.1b]
    pub(crate) fn count(&self, v: &Value, s: &Scope) -> usize {
        self.value(v, s, None).max(0) as usize
    }

    /// Counters on a player or object; with last-known information if it has left.
    pub fn counters(&self, on: Entity) -> &Counters {
        match on {
            Entity::Player(p) => &self.player(p).counters,
            Entity::Object(o) => &self.obj(o).counters,
        }
    }
    pub(crate) fn counters_on(&self, on: Entity, kind: &CounterKind) -> u32 {
        self.counters(on).get(kind).copied().unwrap_or(0)
    }

    /// X counts only on the stack. [CR 202.3e, 107.3g]
    pub(crate) fn mana_value(&self, id: ObjId) -> i32 {
        let on_stack = |o: &&Object| o.zone == Zone::Stack;
        let announced = Some(self.obj(id)).filter(on_stack).and_then(|o| o.announced.as_ref());
        let x = announced.and_then(|a| a.x).unwrap_or(0);
        self.chars(id).mana_value(x as u32) as i32
    }

    pub(crate) fn holds(&self, c: &Condition, s: &Scope) -> bool {
        match c {
            Condition::Compare(a, cmp, b) => {
                cmp.holds(self.value(a, s, None), self.value(b, s, None))
            }
            Condition::Exists(f) => !self.find(f, s).is_empty(),
            Condition::Is(r, f) => {
                let v = self.refs(r, s);
                !v.is_empty() && v.iter().all(|e| self.has_qualities(*e, f, s))
            }
            Condition::Paid(name) => self.paid_costs(s, |a| a.paid.get(name).copied()) > 0,
            Condition::TurnOf(r) => self.ref_players(r, s).contains(&self.turn.active),
            Condition::Not(c) => !self.holds(c, s),
        }
    }

    /// All players and objects matching, players first.
    pub(crate) fn find(&self, filters: &[Filter], s: &Scope) -> Vec<Entity> {
        let mut out: Vec<Entity> = self
            .apnap()
            .map(Entity::Player)
            .filter(|p| self.has_qualities(*p, filters, s))
            .collect();
        let mut look = vec![];
        zones(filters, &mut look);
        if look.is_empty() {
            look.push(Zone::Battlefield);
        }
        for z in look {
            let lists: Vec<&[ObjId]> = match z {
                Zone::Library | Zone::Hand | Zone::Graveyard => {
                    self.apnap().map(|p| self.zone(z, p)).collect()
                }
                _ => vec![self.zone(z, s.you)],
            };
            let ids = lists.into_iter().flatten().map(|o| Entity::Object(*o));
            out.extend(ids.filter(|e| self.has_qualities(*e, filters, s)));
        }
        out
    }

    /// Whether a present object or player matches, zone included.
    pub(crate) fn matches(&self, e: Entity, filters: &[Filter], s: &Scope) -> bool {
        if let Entity::Object(o) = e {
            let mut ok = vec![];
            zones(filters, &mut ok);
            let Some(o) = self.present(o) else { return false };
            if ok.is_empty() && o.zone != Zone::Battlefield {
                return false;
            }
        }
        self.has_qualities(e, filters, s)
    }

    /// Whether it matches, whatever zone it is in unless one is named. Uses
    /// last-known information for objects that have left.
    pub(crate) fn has_qualities(&self, e: Entity, filters: &[Filter], s: &Scope) -> bool {
        // A player matches only filters that speak of players.
        fn about_players(f: &Filter) -> bool {
            match f {
                Filter::Player | Filter::Opponent | Filter::AnyTarget => true,
                Filter::OneOf(v) => v.iter().any(about_players),
                _ => false,
            }
        }
        if e.player().is_some() && !filters.iter().any(about_players) {
            return false;
        }
        filters.iter().all(|f| self.quality(e, f, s))
    }

    fn quality(&self, e: Entity, f: &Filter, s: &Scope) -> bool {
        match f {
            Filter::OneOf(v) => return v.iter().any(|f| self.quality(e, f, s)),
            Filter::Not(f) => return !self.quality(e, f, s),
            Filter::Among(r) => return self.refs(r, s).contains(&e),
            _ => {}
        }
        let id = match e {
            Entity::Player(p) => {
                return match f {
                    Filter::Player | Filter::AnyTarget => true,
                    Filter::Opponent => p != s.you,
                    _ => false,
                };
            }
            Entity::Object(id) => id,
        };
        let (o, c) = (self.obj(id), self.chars(id));
        let is_ability = matches!(o.kind, ObjKind::Ability(_));
        match f {
            Filter::OneOf(_)
            | Filter::Not(_)
            | Filter::Among(_)
            | Filter::Player
            | Filter::Opponent => false,
            // [CR 115.4]
            Filter::AnyTarget => {
                o.zone == Zone::Battlefield
                    && [CardType::Creature, CardType::Planeswalker, CardType::Battle]
                        .into_iter()
                        .any(|t| c.is(t))
            }
            Filter::In(z) => o.zone == *z,
            Filter::Type(t) => c.is(*t),
            Filter::Supertype(t) => c.supertypes.contains(*t),
            Filter::Subtype(t) => c.subtypes.contains(t),
            Filter::Color(x) => c.colors.contains(*x),
            Filter::Colorless => c.colors.is_empty(),
            Filter::Spell => o.zone == Zone::Stack && !is_ability,
            Filter::TriggeredAbility => matches!(&o.kind, ObjKind::Ability(a) if a.triggered),
            Filter::ActivatedAbility => matches!(&o.kind, ObjKind::Ability(a) if !a.triggered),
            Filter::ControlledBy(r) => {
                o.controller.is_some_and(|p| self.ref_players(r, s).contains(&p))
            }
            Filter::OwnedBy(r) => self.ref_players(r, s).contains(&o.owner),
            Filter::Tapped => o.tapped,
            Filter::Untapped => !o.tapped,
            Filter::Attacking => self.turn.attackers.iter().any(|a| a.obj == id),
            Filter::Blocking => self.turn.attackers.iter().any(|a| a.blockers.contains(&id)),
            Filter::Power(cmp, v) => c.power.is_some_and(|p| cmp.holds(p, self.value(v, s, None))),
            Filter::ManaValue(cmp, v) => cmp.holds(self.mana_value(id), self.value(v, s, None)),
            Filter::HasCounter(None) => !o.counters.is_empty(),
            Filter::HasCounter(Some(kind)) => o.counters.contains_key(kind),
            Filter::Token => matches!(o.kind, ObjKind::Token(_)),
            Filter::TargetCount(cmp, n) => {
                o.zone == Zone::Stack && cmp.holds(targets_of(o).count() as i32, *n)
            }
            Filter::Targets(f) => {
                let there = |e: &Entity| e.object().is_none_or(|o| self.present(o).is_some());
                o.zone == Zone::Stack
                    && targets_of(o).any(|t| there(&t) && self.has_qualities(t, f, s))
            }
            Filter::This => id == s.source,
            Filter::Other => id != s.source,
        }
    }
}
