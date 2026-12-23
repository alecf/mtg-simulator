//! Noticing that abilities trigger (CR 603.2–603.8, 603.10).

use crate::{
    card::{Ability, Triggered, When},
    eval::Scope,
    event::{Event, Move},
    frame::Frame,
    resolve::Run,
    state::*,
    types::{Entity, ObjId},
};
use std::sync::Arc;

impl When {
    /// Whether the ability is looked for as things were before the event. [CR 603.10a]
    fn looks_back(&self) -> bool {
        matches!(self, When::Moves { from: Some(Zone::Battlefield | Zone::Graveyard), .. })
    }
}

impl Game {
    /// Find everything that triggers from a batch just committed. `before` lists
    /// the objects that had triggered abilities beforehand.
    pub(crate) fn notice_triggers(&mut self, events: &[Event], before: &[ObjId]) {
        let now = self.trigger_sources();
        let mut found = vec![];
        for e in events {
            let sources = before.iter().chain(now.iter().filter(|o| !before.contains(o)));
            for &source in sources {
                let o = self.obj(source);
                for (index, a) in self.chars(source).triggered() {
                    let there = if a.when.looks_back() { before } else { &now };
                    if a.zone != o.zone || !there.contains(&source) {
                        continue;
                    }
                    // [CR 603.3a, 113.8]
                    let controller = o.controller.unwrap_or(o.owner);
                    let scope = Scope::new(source, controller);
                    for cause in self.causes(a, e, &scope) {
                        // [CR 107.3m]
                        let enters =
                            matches!(&a.when, When::Moves { to: Some(Zone::Battlefield), .. })
                                && cause.object == Some(source);
                        let x = if o.zone == Zone::Stack || enters {
                            o.announced.as_ref().and_then(|a| a.x)
                        } else {
                            None
                        };
                        found.push(Pending {
                            or: vec![],
                            controller,
                            ability: StackAbility::new(
                                source,
                                a.body.clone(),
                                a.only_if.clone(),
                                Some(index),
                            ),
                            cause,
                            slots: Slots::new(),
                            x,
                        });
                    }
                }
            }
        }
        // Delayed ones trigger once, unless they have a duration. [CR 603.7b]
        let mut i = 0;
        while i < self.delayed.len() {
            let d = &self.delayed[i];
            let scope = Scope { slots: d.slots.clone(), ..Scope::new(d.source, d.controller) };
            let mut causes: Vec<_> =
                events.iter().flat_map(|e| self.causes(&d.ability, e, &scope)).collect();
            let pending = |cause, or| {
                let (body, only_if) = (d.ability.body.clone(), d.ability.only_if.clone());
                Pending {
                    controller: d.controller,
                    ability: StackAbility::new(d.source, body, only_if, None),
                    cause,
                    or,
                    slots: d.slots.clone(),
                    x: d.x,
                }
            };
            if d.this_turn {
                found.extend(causes.into_iter().map(|c| pending(c, vec![])));
                i += 1;
            } else if causes.is_empty() {
                i += 1;
            } else {
                let first = causes.remove(0);
                found.push(pending(first, causes));
                self.delayed.remove(i);
            }
        }
        // Triggered mana abilities don't use the stack. [CR 605.4a]
        for p in found {
            let mana = match p.ability.index {
                Some(i) => match &self.chars(p.ability.source).abilities[i] {
                    Ability::Triggered(a) => a.is_mana_ability(),
                    _ => false,
                },
                None => false,
            };
            if mana {
                let scope = Scope { cause: p.cause, ..Scope::new(p.ability.source, p.controller) };
                let run = Run::mana_ability(scope, p.ability.body);
                self.frames.push(Frame::Run(Box::new(run)));
            } else {
                self.triggered.push(p);
            }
        }
        self.notice_states(&now);
    }

    /// Objects in public zones that have triggered abilities. [CR 603.2f]
    pub(crate) fn trigger_sources(&self) -> Vec<ObjId> {
        let graveyards = self.players.iter().flat_map(|p| &p.graveyard);
        let all = self.battlefield.iter().chain(&self.stack).chain(&self.exile).chain(graveyards);
        all.copied().filter(|o| self.chars(*o).triggered().next().is_some()).collect()
    }

    /// One cause for each time the event makes the ability trigger. [CR 603.2c, 603.4]
    fn causes(&self, a: &Triggered, e: &Event, s: &Scope) -> Vec<Cause> {
        let mut out = vec![];
        let object = |o: ObjId| Cause { object: Some(o), ..Cause::default() };
        let is = |o: ObjId, what: &[_]| self.has_qualities(Entity::Object(o), what, s);
        match (&a.when, e) {
            (When::Moves { what, from, to }, Event::Move(Move { obj, became: Some(new), .. })) => {
                let (old, new) = (self.obj(*obj), self.obj(*new));
                if from.is_none_or(|z| z == old.zone) && to.is_none_or(|z| z == new.zone) {
                    // Whichever object the ability is about, before or after.
                    let o = if a.when.looks_back() { old.id } else { new.id };
                    if is(o, what) {
                        out.push(object(o));
                    }
                }
            }
            (When::Step { step, whose }, Event::StepBegins { step: now }) if step == now => {
                if self.ref_players(whose, s).contains(&self.turn.active) {
                    out.push(Cause { player: Some(self.turn.active), ..Cause::default() });
                }
            }
            (When::Casts { who, what }, Event::SpellCast { spell }) => {
                let by = self.obj(*spell).controller;
                if by.is_some_and(|p| self.ref_players(who, s).contains(&p)) && is(*spell, what) {
                    out.push(Cause { player: by, ..object(*spell) });
                }
            }
            // [CR 601.2c, 115.7]
            (When::Targeted { what, by }, Event::Announce { obj, targets, .. }) => {
                if self.has_qualities(Entity::Object(*obj), by, s) {
                    for t in targets.iter().filter(|t| self.has_qualities(**t, what, s)) {
                        out.push(Cause {
                            object: t.object(),
                            player: t.player(),
                            other: Some(Entity::Object(*obj)),
                            amount: 0,
                        });
                    }
                }
            }
            (When::TappedForMana { what }, Event::AddMana { player, tapped: Some(o), .. })
                if is(*o, what) =>
            {
                out.push(Cause { player: Some(*player), ..object(*o) });
            }
            (When::Attacks { what }, Event::Attack { attackers }) => {
                for (o, defender) in attackers.iter().filter(|(o, _)| is(*o, what)) {
                    out.push(Cause { player: Some(*defender), ..object(*o) });
                }
            }
            (
                When::Damage { source, to, combat_only },
                Event::Damage { source: by, target, amount, combat },
            ) => {
                if (*combat || !combat_only)
                    && is(*by, source)
                    && self.has_qualities(*target, to, s)
                {
                    out.push(Cause {
                        player: target.player(),
                        other: Some(*target),
                        amount: *amount as i32,
                        ..object(*by)
                    });
                }
            }
            (When::GainsLife { who }, Event::GainLife { player, amount })
            | (When::LosesLife { who }, Event::LoseLife { player, amount }) => {
                if self.ref_players(who, s).contains(player) {
                    let amount = *amount as i32;
                    out.push(Cause { player: Some(*player), amount, ..Cause::default() });
                }
            }
            (When::Draws { who }, Event::Draw { player }) => {
                if self.ref_players(who, s).contains(player) {
                    out.push(Cause { player: Some(*player), ..Cause::default() });
                }
            }
            (When::Tapped { what }, Event::Tap { obj }) if is(*obj, what) => {
                out.push(object(*obj));
            }
            _ => {}
        }
        out.retain(|cause| {
            let scope = Scope { cause: cause.clone(), ..s.clone() };
            a.only_if.as_ref().is_none_or(|c| self.holds(c, &scope))
        });
        out
    }

    /// State triggers. Not again while one is waiting or on the stack. [CR 603.8]
    fn notice_states(&mut self, sources: &[ObjId]) {
        for &source in sources {
            let chars = self.chars_arc(source);
            for (index, a) in chars.triggered() {
                let When::State(condition) = &a.when else { continue };
                let same = |x: &StackAbility| x.source == source && x.index == Some(index);
                let on_stack = self.stack.iter().any(|o| match &self.obj(*o).kind {
                    ObjKind::Ability(x) => same(x),
                    _ => false,
                });
                let o = self.obj(source);
                let controller = o.controller.unwrap_or(o.owner);
                if a.zone == o.zone
                    && !on_stack
                    && !self.triggered.iter().any(|p| same(&p.ability))
                    && self.holds(condition, &Scope::new(source, controller))
                {
                    self.triggered.push(Pending {
                        controller,
                        ability: StackAbility::new(source, Arc::clone(&a.body), None, Some(index)),
                        cause: Cause::default(),
                        or: vec![],
                        slots: Slots::new(),
                        x: None,
                    });
                }
            }
        }
    }

    /// Objects that something could still refer to although they have left.
    pub(crate) fn remembered(&self) -> Vec<ObjId> {
        let mut out = vec![];
        let mut slots = |slots: &Slots| {
            out.extend(slots.values().flatten().filter_map(|e| e.object()));
        };
        self.triggered.iter().for_each(|p| slots(&p.slots));
        self.delayed.iter().for_each(|d| slots(&d.slots));
        self.objects.iter().for_each(|o| slots(&o.linked));
        for o in self.objects.iter() {
            o.announced.iter().for_each(|a| slots(&a.slots));
        }
        for p in &self.triggered {
            out.push(p.ability.source);
            for c in p.or.iter().chain([&p.cause]) {
                out.extend(c.object);
                out.extend(c.other.and_then(Entity::object));
            }
        }
        out.extend(self.delayed.iter().map(|d| d.source));
        out
    }
}
