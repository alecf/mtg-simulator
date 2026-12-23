//! Replacement and prevention effects: what changes events before they happen.
//! CR 614, 615, 616. See docs/ARCHITECTURE.md §4.
//!
//! They are looked for when an event would happen, among those that exist then, wherever they
//! come from. [CR 614.1, 614.3, 614.4, 614.17a, 615.1, 615.3, 615.4]

use crate::{
    card::{Ability, Cant, Effects, Filter, Instead, Next, Ref, Replace, Value, Would},
    decision::{Choice, Kind, Reason},
    eval::Scope,
    event::{DestroyedBy, Event, EventsFrame, Move},
    frame::Frame,
    limits::Working,
    resolve::Run,
    state::*,
    types::{CardType, CounterKind, Entity, FINALITY, ObjId, PlayerId, SHIELD, STUN},
    view::AbilityId,
};
use serde::{Deserialize, Serialize};
use std::sync::{Arc, LazyLock};

/// A replacement or prevention effect that has been applied to an event, which it can't be
/// again. [CR 614.5]
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
pub struct Applied {
    source: ObjId,
    ability: AbilityId,
}

/// An event that may still change.
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
pub struct Item {
    pub event: Event,
    /// What has been applied to it, or to an event that it is part of.
    pub applied: Vec<Applied>,
    /// Nothing changes it any more, and the events it contains are separate items.
    pub done: bool,
}

/// What happens directly after some events, because of a replacement or prevention effect.
/// [CR 615.5]
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
pub struct Aftermath {
    does: Effects,
    scope: Scope,
    /// If it is what happens instead of an event, what has been applied to that.
    applied: Vec<Applied>,
}

/// A question that has been asked about events. Items are given by position.
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
pub enum Asked {
    /// Which of the effects that can be applied is applied to it.
    Which(usize),
    /// Whether this effect is applied to it.
    Whether(usize, Applied),
    /// How much of these events a shield is used for.
    Share(Vec<usize>, Applied),
}

/// Whether what else has to be known about an event is known.
pub(crate) enum Settled {
    Yes,
    /// It is another event now.
    Changed,
    /// It doesn't happen after all.
    Impossible,
    /// A player has been asked.
    Asked,
}

/// A replacement or prevention effect that exists.
#[derive(Clone)]
struct Shield {
    id: Applied,
    scope: Scope,
    what: Arc<Replace>,
    /// Which rule of which lasting effect it is.
    rule: Option<(u64, usize)>,
}

impl Shield {
    /// The most damage that it can still do something about. [CR 615.7]
    fn left(&self) -> Option<u32> {
        match self.what.next {
            Some(Next::Damage(Value::N(n))) => Some(n.max(0) as u32),
            _ => None,
        }
    }
}

/// The number under which an effect finds how much damage it has prevented.
const PREVENTED: &str = "prevented";

fn effect(would: Would, does: Vec<Instead>) -> Arc<Replace> {
    let (only_if, next) = (None, None);
    Arc::new(Replace { would, only_if, does, may: false, next, anywhere: false })
}
fn itself() -> Vec<Filter> {
    vec![Filter::This]
}

/// "The next time [it] would be destroyed this turn, instead remove all damage marked on it,
/// tap it, and remove it from combat." [CR 701.19a]
pub(crate) static REGENERATE: LazyLock<Arc<Replace>> = LazyLock::new(|| {
    let what = vec![Filter::Among(Ref::Slot(crate::layers::IT.into()))];
    let would = Would::Destroy { what, by_effect: false };
    let next = Some(Next::Time);
    Arc::new(Replace { next, ..(*effect(would, vec![Instead::Regenerate])).clone() })
});

/// What counters of some kinds do, however many there are. [CR 122.1c, 122.1d, 122.1h]
static COUNTERS: LazyLock<Vec<(CounterKind, Arc<Replace>)>> = LazyLock::new(|| {
    let remove = |kind: &CounterKind| -> Effects {
        let (kind, count) = (Some(kind.clone()), Some(Value::N(1)));
        [crate::card::Effect::RemoveCounters { kind, count, from: Ref::This }].into()
    };
    let destroyed = Would::Destroy { what: itself(), by_effect: true };
    let damaged = Would::Damage { by: vec![], to: itself(), combat: None };
    let died =
        Would::Move { what: itself(), from: Some(Zone::Battlefield), to: Some(Zone::Graveyard) };
    let exile = Instead::To { zone: Zone::Exile, reveal: false, bottom: false, shuffle: false };
    vec![
        (SHIELD.clone(), effect(destroyed, vec![Instead::Do(remove(&SHIELD))])),
        (
            SHIELD.clone(),
            effect(damaged, vec![Instead::Prevent(None), Instead::Also(remove(&SHIELD))]),
        ),
        (STUN.clone(), effect(Would::Untap { what: itself() }, vec![Instead::Do(remove(&STUN))])),
        (FINALITY.clone(), effect(died, vec![exile])),
    ]
});

impl Game {
    /// Apply replacement and prevention effects to events, find out what else has to be
    /// known, and take out the events they contain, until nothing is left to do. False if a
    /// player has been asked something. [CR 614.1, 614.6, 616.1]
    pub(crate) fn settle_items(&mut self, f: &mut EventsFrame) -> bool {
        'again: loop {
            if !self.replace_all(f) {
                return false;
            }
            let mut i = 0;
            while i < f.items.len() {
                if !f.items[i].done {
                    match self.settle_host(&mut f.items[i].event) {
                        Settled::Yes => {}
                        Settled::Changed => continue 'again,
                        Settled::Asked => return false,
                        Settled::Impossible => {
                            f.items.remove(i);
                            continue;
                        }
                    }
                }
                i += 1;
            }
            // What an event contains can only be replaced after the event. [CR 616.1g]
            let mut more = false;
            for mut item in std::mem::take(&mut f.items) {
                if item.done {
                    f.items.push(item);
                    continue;
                }
                let (stays, inner) = self.lower(&item.event);
                let applied = item.applied.clone();
                if stays {
                    item.done = true;
                    f.items.push(item);
                }
                more |= !inner.is_empty();
                let new = |event| Item { event, applied: applied.clone(), done: false };
                f.items.extend(inner.into_iter().map(new));
            }
            if !more {
                return true;
            }
        }
    }

    /// The effects that exist now. [CR 614.4, 615.4, 113.6]
    fn shields(&self) -> Vec<Shield> {
        let one = |w: Working| {
            let Ability::Replace(what) = w.ability else { return None };
            Some(Shield {
                id: Applied { source: w.source, ability: w.this },
                scope: w.scope(),
                what: what.clone(),
                rule: w.lasting.map(|e| (e.timestamp, w.index)),
            })
        };
        self.working().filter_map(one).collect()
    }
    /// Those that come with the object that an event is about.
    fn own_shields(&self, e: &Event) -> Vec<Shield> {
        let obj = match e {
            Event::Move(m) => m.obj,
            Event::Destroy { obj, .. } | Event::Untap { obj } => *obj,
            Event::Damage { target: Entity::Object(obj), .. } => *obj,
            _ => return vec![],
        };
        let Some(o) = self.present(obj) else { return vec![] };
        let mut out = vec![];
        let on_battlefield = o.zone == Zone::Battlefield;
        if on_battlefield {
            for (n, (kind, what)) in COUNTERS.iter().enumerate() {
                if o.counters.contains_key(kind) {
                    let ability = AbilityId::new(0, AbilityId::COUNTERS + n as u16);
                    out.push(Shield {
                        id: Applied { source: obj, ability },
                        scope: self.own_scope(obj),
                        what: what.clone(),
                        rule: None,
                    });
                }
            }
            return out; // The rest work anyway.
        }
        let c = self.chars(obj);
        for (i, a) in c.abilities.iter().enumerate() {
            if let Ability::Replace(what) = a
                && what.anywhere
            {
                let ability = c.ability_id(i);
                out.push(Shield {
                    id: Applied { source: obj, ability },
                    scope: self.own_scope(obj).given(ability).of_static(),
                    what: what.clone(),
                    rule: None,
                });
            }
        }
        out
    }

    /// Whose choice it is what is applied to an event: the player it affects, or the
    /// controller, or else owner, of the object. [CR 616.1]
    fn affected(&self, e: &Event) -> PlayerId {
        let of = |o: ObjId| {
            let o = self.obj(o);
            o.controller.unwrap_or(o.owner)
        };
        match e {
            Event::Draw { player }
            | Event::GainLife { player, .. }
            | Event::LoseLife { player, .. }
            | Event::CreateTokens { by: player, .. } => *player,
            Event::Damage { target: on, .. } | Event::PutCounters { on, .. } => match on {
                Entity::Player(p) => *p,
                Entity::Object(o) => of(*o),
            },
            Event::Move(m) => of(m.obj),
            Event::Destroy { obj, .. } | Event::Untap { obj } => of(*obj),
            _ => self.turn.active,
        }
    }

    /// What this effect would be applied to in an event, if it is about it at all. The source of
    /// damage has to fit now, whatever it was when it was chosen.
    /// [CR 614.2, 614.7, 614.7a, 609.7, 609.7b, 615.2, 615.9, 119.10, 614.11, 121.6, 121.6a]
    fn would(&self, w: &Would, e: &Event, s: &Scope) -> Option<Cause> {
        let is = |o: ObjId, what: &[Filter]| self.has_qualities(o.into(), what, s);
        let on = |e: Entity, what: &[Filter]| what.is_empty() || self.has_qualities(e, what, s);
        let object = |o: ObjId| Cause { objects: vec![o], ..Cause::default() };
        let theirs = |who: &Ref, p: PlayerId, amount: u32| {
            let amount = amount as i32;
            let cause = Cause { player: Some(p), amount, ..Cause::default() };
            self.ref_players(who, s).contains(&p).then_some(cause)
        };
        match (w, e) {
            (Would::Move { what, from, to }, Event::Move(m)) => {
                let now = self.present(m.obj)?.zone;
                let fits = from.is_none_or(|z| z == now) && to.is_none_or(|z| z == m.to);
                (fits && now != m.to && is(m.obj, what)).then(|| object(m.obj))
            }
            (Would::Destroy { what, by_effect }, Event::Destroy { obj, by }) => {
                let fits = !by_effect || *by != DestroyedBy::Damage;
                (fits && is(*obj, what)).then(|| object(*obj))
            }
            (
                Would::Damage { by, to, combat },
                Event::Damage { source, target, amount, combat: now },
            ) => {
                let fits = *amount > 0 && combat.is_none_or(|c| c == *now);
                (fits && on((*source).into(), by) && on(*target, to)).then(|| Cause {
                    player: target.player(),
                    other: Some(*target),
                    amount: *amount as i32,
                    ..object(*source)
                })
            }
            (Would::Draw { who, but_first }, Event::Draw { player }) => {
                let first = self.turn.step == Step::Draw
                    && self.turn.active == *player
                    && self.player(*player).drawn_in_step == 0;
                if *but_first && first { None } else { theirs(who, *player, 1) }
            }
            (Would::GainLife { who }, Event::GainLife { player, amount }) if *amount > 0 => {
                theirs(who, *player, *amount)
            }
            (Would::LoseLife { who, from_damage }, Event::LoseLife { player, amount, damage })
                if *amount > 0 && (*damage || !from_damage) =>
            {
                theirs(who, *player, *amount)
            }
            (
                Would::PutCounters { on: what, kind, by_effect },
                Event::PutCounters { on: target, kind: k, count, effect, .. },
            ) => {
                let fits = *count > 0
                    && (*effect || !by_effect)
                    && kind.as_ref().is_none_or(|kind| kind == k);
                (fits && self.has_qualities(*target, what, s)).then(|| Cause {
                    objects: target.object().into_iter().collect(),
                    player: target.player(),
                    amount: *count as i32,
                    ..Cause::default()
                })
            }
            (Would::CreateTokens { who }, Event::CreateTokens { by, count, .. }) if *count > 0 => {
                theirs(who, *by, *count)
            }
            (Would::Untap { what }, Event::Untap { obj }) => is(*obj, what).then(|| object(*obj)),
            _ => None,
        }
    }

    /// The effects that can be applied to this now, with what they are about filled in.
    fn applicable(&self, item: &Item, all: &[Shield]) -> Vec<Shield> {
        if item.done {
            return vec![];
        }
        let own = self.own_shields(&item.event);
        let fits = |s: &Shield| {
            if item.applied.contains(&s.id) || s.left() == Some(0) {
                return None;
            }
            let cause = self.would(&s.what.would, &item.event, &s.scope)?;
            let scope = Scope { cause, ..s.scope.clone() };
            if s.what.only_if.as_ref().is_some_and(|c| !self.holds(c, &scope)) {
                return None;
            }
            // [CR 701.19c]
            if s.what.does.contains(&Instead::Regenerate) && !self.can_regenerate(&item.event) {
                return None;
            }
            Some(Shield { scope, ..s.clone() })
        };
        own.iter().chain(all).filter_map(fits).collect()
    }
    fn can_regenerate(&self, e: &Event) -> bool {
        let Event::Destroy { obj, by } = e else { return false };
        let forbids = |(s, c): (Scope, &Cant)| {
            matches!(c, Cant::BeRegenerated(what)
                if self.has_qualities((*obj).into(), what, &s))
        };
        *by != DestroyedBy::ForGood && !self.cants().into_iter().any(forbids)
    }
    /// [CR 615.12]
    fn unpreventable(&self, source: ObjId, combat: bool) -> bool {
        self.cants().into_iter().any(|(s, c)| {
            matches!(c, Cant::PreventDamage { by, combat: when }
                if when.is_none_or(|w| w == combat)
                    && (by.is_empty() || self.has_qualities(source.into(), by, &s)))
        })
    }

    /// Apply what can be applied, one effect at a time, until there is nothing more. False if
    /// a player has been asked something. [CR 616.1, 616.1e, 616.1f, 616.2]
    fn replace_all(&mut self, f: &mut EventsFrame) -> bool {
        loop {
            let mut asked = f.asked.take();
            // Nobody has answered: ask the same again.
            if self.answer.is_none() {
                match asked.take() {
                    Some(Asked::Whether(i, id)) => {
                        let by = self.shield(&f.items[i], &id);
                        self.ask_whether(f, i, &by);
                        return false;
                    }
                    Some(Asked::Share(from, id)) => {
                        let by = self.shield(&f.items[from[0]], &id);
                        self.ask_shares(f, from, &by);
                        return false;
                    }
                    Some(Asked::Which(_)) | None => {}
                }
            }
            if asked.is_none() {
                f.items.retain(|i| i.done || !self.cant_happen(&i.event)); // [CR 614.17c]
            }
            let all = self.shields();
            let mut own = f.items.iter().filter(|i| !i.done);
            if all.is_empty() && own.all(|i| self.own_shields(&i.event).is_empty()) {
                return true; // As nearly always.
            }
            let (i, by) = match asked {
                Some(Asked::Whether(i, id)) => {
                    if !self.take_yes().expect("it was asked") {
                        f.items[i].applied.push(id);
                        continue;
                    }
                    let by = self.shield(&f.items[i], &id);
                    let shares = self.taken_together(f, i, &by);
                    self.apply_shield(f, shares, &by);
                    continue;
                }
                Some(Asked::Share(from, id)) => {
                    let by = self.shield(&f.items[from[0]], &id);
                    let shares = self.take_division().expect("it was asked");
                    self.apply_shield(f, from.into_iter().zip(shares).collect(), &by);
                    continue;
                }
                Some(Asked::Which(i)) => {
                    let n = self.take_choice().expect("it was asked");
                    (i, self.applicable(&f.items[i], &all).swap_remove(n))
                }
                None => {
                    // Players choose in APNAP order. [CR 101.4, 616.1]
                    let mut order: Vec<_> = (0..f.items.len()).collect();
                    order.retain(|i| !f.items[*i].done);
                    order.sort_by_key(|i| self.seat(self.affected(&f.items[*i].event)));
                    let can = order.iter().map(|i| (*i, self.applicable(&f.items[*i], &all)));
                    let first = can.into_iter().find(|(_, can)| !can.is_empty());
                    let Some((i, mut can)) = first else { return true };
                    if can.len() > 1 {
                        let options = can.iter().enumerate();
                        let options =
                            options.map(|(nth, s)| Choice::Replace { source: s.id.source, nth });
                        let kind = Kind::Choose { options: options.collect(), reverses: None };
                        f.asked = Some(Asked::Which(i));
                        self.ask(self.affected(&f.items[i].event), Reason::Replacement, kind);
                        return false;
                    }
                    (i, can.remove(0))
                }
            };
            if by.what.may {
                self.ask_whether(f, i, &by);
                return false;
            }
            let shares = self.taken_together(f, i, &by);
            let total = shares.iter().map(|(i, _)| amount_of(&f.items[*i].event)).sum();
            // If it can't take all of that, the player chooses. [CR 615.7]
            if by.left().is_some_and(|n| n < total) && shares.len() > 1 {
                self.ask_shares(f, shares.into_iter().map(|(i, _)| i).collect(), &by);
                return false;
            }
            self.apply_shield(f, shares, &by);
        }
    }
    /// The effect that a question about this event is about.
    fn shield(&self, item: &Item, id: &Applied) -> Shield {
        let mut can = self.applicable(item, &self.shields()).into_iter();
        can.find(|s| s.id == *id).expect("nothing has changed since it was asked")
    }
    fn ask_whether(&mut self, f: &mut EventsFrame, i: usize, by: &Shield) {
        f.asked = Some(Asked::Whether(i, by.id.clone()));
        self.ask_about(by.scope.you, Reason::May, Kind::YesNo, Some(by.id.source));
    }
    fn ask_shares(&mut self, f: &mut EventsFrame, from: Vec<usize>, by: &Shield) {
        let of = |i: &usize| match f.items[*i].event {
            Event::Damage { source, target, amount, .. } => (source.into(), target, amount),
            _ => unreachable!("only damage has such shields"),
        };
        let all: Vec<(Entity, Entity, u32)> = from.iter().map(of).collect();
        let one_source = all.iter().all(|e| e.0 == all[0].0);
        let among = all.iter().map(|e| if one_source { e.1 } else { e.0 }).collect();
        let most = all.iter().map(|e| e.2).collect();
        let total = by.left().expect("it is a shield for some amount");
        let player = self.affected(&f.items[from[0]].event);
        f.asked = Some(Asked::Share(from, by.id.clone()));
        let kind = Kind::Divide { total, among, min_each: 0, ranks: vec![], most };
        self.ask_about(player, Reason::WhichDamage, kind, Some(by.id.source));
    }
    /// The events that an effect applies to at the same time as to this one, each with the
    /// most damage it can do something about. All the damage dealt at the same time is dealt
    /// "the next time". [CR 615.7, 615.8]
    fn taken_together(&self, f: &EventsFrame, i: usize, by: &Shield) -> Vec<(usize, u32)> {
        if by.what.next.is_none() || !matches!(f.items[i].event, Event::Damage { .. }) {
            return vec![(i, u32::MAX)];
        }
        let own = std::slice::from_ref(by);
        let all = f.items.iter().enumerate();
        let all = all.filter(|(_, x)| {
            matches!(x.event, Event::Damage { .. })
                && self.applicable(x, own).iter().any(|s| s.id == by.id)
        });
        all.map(|(i, _)| (i, u32::MAX)).collect()
    }
    fn seat(&self, p: PlayerId) -> usize {
        self.apnap().position(|q| q == p).unwrap_or(usize::MAX)
    }
    /// Change events by an effect: of each of these, up to this much.
    fn apply_shield(&mut self, f: &mut EventsFrame, shares: Vec<(usize, u32)>, by: &Shield) {
        let begun = f.after.len();
        let mut used = 0;
        // What is before an item stays where it is.
        for (i, most) in shares.into_iter().rev().filter(|(_, n)| *n > 0) {
            let own = self.applicable(&f.items[i], std::slice::from_ref(by));
            let by = own.into_iter().find(|s| s.id == by.id).unwrap_or_else(|| by.clone());
            used += self.apply_to(f, i, &by, most);
        }
        // What else it does is about the whole of it.
        for a in f.after.split_off(begun) {
            match f.after[begun..].iter_mut().find(|b| b.does == a.does) {
                Some(b) => {
                    b.scope.cause.amount += a.scope.cause.amount;
                    let n = a.scope.numbers.get(PREVENTED).copied().unwrap_or(0);
                    *b.scope.numbers.entry(PREVENTED.into()).or_default() += n;
                }
                None => f.after.push(a),
            }
        }
        // At once, since other events may need it as well.
        if let (Some((at, rule)), true, true) = (by.rule, by.what.next.is_some(), used > 0) {
            self.commit(vec![Event::UseShield { at, rule, amount: used }]);
        }
    }
    /// How much damage the effect has done something about; 1 if it isn't about damage.
    /// [CR 614.6, 614.9, 615.6]
    fn apply_to(&self, f: &mut EventsFrame, i: usize, by: &Shield, most: u32) -> u32 {
        let mut item = f.items.remove(i);
        item.applied.push(by.id.clone());
        let applied = item.applied.clone();
        let left = by.left().unwrap_or(u32::MAX).min(most);
        let Shield { mut scope, what, .. } = by.clone();
        let amount = scope.cause.amount.max(0) as u32;
        let (mut stays, mut used) = (true, 0);
        let mut more: Vec<Item> = vec![];
        let open = |event| Item { event, applied: applied.clone(), done: false };
        for d in &what.does {
            match d {
                // [CR 614.1a, 614.6]
                Instead::Do(does) => {
                    (stays, used) = (false, 1);
                    if !does.is_empty() {
                        let (does, scope) = (does.clone(), scope.clone());
                        f.after.push(Aftermath { does, scope, applied: applied.clone() });
                    }
                }
                // [CR 615.5]
                Instead::Also(does) => {
                    let (does, scope) = (does.clone(), scope.clone());
                    f.after.push(Aftermath { does, scope, applied: vec![] });
                }
                Instead::Amount(v) => {
                    used = 1;
                    set_amount(&mut item.event, self.count(v, &scope) as u32);
                }
                // [CR 615.1a, 615.6, 615.10, 615.12, 615.12a]
                Instead::Prevent(most) => {
                    let Event::Damage { source, target, amount, combat } = &mut item.event else {
                        continue;
                    };
                    let most = most.as_ref().map_or(*amount, |v| self.count(v, &scope) as u32);
                    let mut n = most.min(*amount).min(left);
                    if self.unpreventable(*source, *combat) {
                        n = 0;
                    }
                    *amount -= n;
                    used = n;
                    scope.numbers.insert(PREVENTED.into(), n as i32);
                    if n > 0 {
                        let (source, target) = (*source, *target);
                        let event =
                            Event::Prevented { source, target, amount: n, by: by.id.clone() };
                        more.push(Item { done: true, ..open(event) });
                    }
                }
                // [CR 614.9]
                Instead::Redirect(to) => {
                    let to = self.refs(to, &scope).first().copied();
                    let to = to.filter(|e| self.can_be_dealt_damage(*e));
                    let (Some(to), Event::Damage { source, target, combat, .. }) =
                        (to, &mut item.event)
                    else {
                        continue;
                    };
                    used = amount.min(left);
                    if used == amount {
                        *target = to;
                    } else {
                        let (source, combat) = (*source, *combat);
                        let event = Event::Damage { source, target: to, amount: used, combat };
                        more.push(open(event));
                        set_amount(&mut item.event, amount - used);
                    }
                }
                Instead::To { zone, reveal, bottom, shuffle } => {
                    let Event::Move(m) = &mut item.event else { continue };
                    used = 1;
                    *m = Move {
                        cause: m.cause,
                        by: m.by,
                        shown: m.shown || *reveal,
                        bottom: *bottom,
                        ..Move::new(m.obj, *zone, m.cause)
                    };
                    if *shuffle {
                        // The card is another object after that, so not at the same time.
                        let who = Ref::Owner(Box::new(Ref::Triggering));
                        let does = [crate::card::Effect::Shuffle { who, except: None }].into();
                        f.after.push(Aftermath { does, scope: scope.clone(), applied: vec![] });
                    }
                }
                // [CR 614.8, 701.19, 701.19a, 701.19b]
                Instead::Regenerate => {
                    let Event::Destroy { obj, .. } = item.event else { continue };
                    (stays, used) = (false, 1);
                    more.push(open(Event::HealDamage { obj }));
                    if !self.obj(obj).tapped {
                        more.push(open(Event::Tap { obj }));
                    }
                    more.push(open(Event::RemoveFromCombat { obj }));
                    more.push(open(Event::Regenerated { obj }));
                }
            }
        }
        if stays {
            more.insert(0, item);
        }
        f.items.splice(i..i, more);
        used
    }
    /// [CR 614.9]
    fn can_be_dealt_damage(&self, e: Entity) -> bool {
        let Entity::Object(o) = e else { return true };
        let types = [CardType::Creature, CardType::Planeswalker, CardType::Battle];
        self.present(o).is_some_and(|o| o.zone == Zone::Battlefield)
            && types.iter().any(|t| self.chars(o).is(*t))
    }

    /// Part of carrying out an event.
    pub(crate) fn use_shield(&mut self, at: u64, rule: usize, amount: u32) {
        let Some(i) = self.lasting.iter().position(|e| e.timestamp == at) else { return };
        let e = &mut self.lasting[i];
        if let Some(Ability::Replace(r)) = e.rules.get_mut(rule) {
            let r = Arc::make_mut(r);
            let left = match &r.next {
                Some(Next::Damage(Value::N(n))) => n - amount as i32,
                _ => 0,
            };
            r.next = Some(Next::Damage(Value::N(left)));
        }
        let spent = |a: &Ability| matches!(a, Ability::Replace(r) if r.next == Some(Next::Damage(Value::N(0))));
        if e.rules.iter().all(spent) {
            self.lasting.remove(i);
        }
    }

    /// Carry out what comes directly after the events just committed, before anything else goes
    /// on: a sequence of draws, for one. [CR 614.11a, 121.6b]
    pub(crate) fn begin_aftermath(&mut self, after: Vec<Aftermath>) {
        if !after.is_empty() {
            // Whoever proposed the events still has to see them.
            self.frames.push(Frame::Committed(self.committed.clone()));
            self.frames.push(Frame::Aftermath(after));
        }
    }
    pub(crate) fn step_aftermath(&mut self, mut left: Vec<Aftermath>) {
        let Aftermath { does, scope, applied } = left.remove(0);
        if !left.is_empty() {
            self.frames.push(Frame::Aftermath(left));
        }
        if !applied.is_empty() {
            self.frames.push(Frame::Instead(applied));
        }
        let scope = Scope { of_static: false, ..scope };
        self.frames.push(Frame::Run(Box::new(Run::afterwards(scope, does))));
    }

    /// What could be chosen as a source of damage. [CR 120.7, 609.7a]
    pub(crate) fn damage_sources(&self, what: &[Filter], s: &Scope) -> Vec<Entity> {
        let mut all: Vec<Entity> = vec![];
        let mut add = |v: &mut dyn Iterator<Item = Entity>| {
            for e in v {
                if e.object().is_some() && !all.contains(&e) {
                    all.push(e);
                }
            }
        };
        let named = |s: &Scope| {
            let slots = s.slots.values().flatten().copied();
            let targets = s.targets.iter().flatten().copied();
            let cause = s.cause.objects.iter().map(|o| Entity::Object(*o)).chain(s.cause.other);
            let all = slots.chain(targets).chain(cause).chain([s.source.into()]);
            all.collect::<Vec<_>>()
        };
        add(&mut self.battlefield.iter().map(|o| Entity::Object(*o)));
        for o in &self.stack {
            let it = self.obj(*o);
            if !matches!(it.kind, ObjKind::Ability(_)) {
                add(&mut [Entity::Object(*o)].into_iter());
            }
            if let Some(a) = &it.announced {
                add(&mut named(&self.stack_scope(*o, a)).into_iter());
                let targets = a.parts.iter().flat_map(|p| p.targets.iter().flatten().copied());
                add(&mut targets.collect::<Vec<_>>().into_iter());
            }
        }
        let shields = self
            .lasting
            .iter()
            .filter(|e| e.rules.iter().any(|a| matches!(a, Ability::Replace(_))));
        shields.for_each(|e| add(&mut named(&e.scope).into_iter()));
        for d in &self.delayed {
            add(&mut d.slots.values().flatten().copied().chain([d.source.into()]));
        }
        let command = self.command.iter().filter(|o| self.obj(**o).face_down.is_none());
        add(&mut command.map(|o| Entity::Object(*o)));
        let ability = |e: &Entity| {
            let o = e.object().expect("only objects");
            matches!(self.obj(o).kind, ObjKind::Ability(_))
        };
        all.retain(|e| !ability(e) && self.has_qualities(*e, what, s));
        all
    }
}

fn amount_of(e: &Event) -> u32 {
    if let Event::Damage { amount, .. } = e { *amount } else { 0 }
}
fn set_amount(e: &mut Event, n: u32) {
    match e {
        Event::Damage { amount, .. }
        | Event::GainLife { amount, .. }
        | Event::LoseLife { amount, .. } => *amount = n,
        Event::PutCounters { count, .. } | Event::CreateTokens { count, .. } => *count = n,
        _ => {}
    }
}
