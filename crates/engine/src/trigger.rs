//! Noticing that abilities trigger (CR 603.2–603.8, 603.10).

use crate::{
    card::{Triggered, When},
    eval::Scope,
    event::Event,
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
                        found.push(Pending {
                            controller,
                            ability: StackAbility::new(
                                source,
                                a.body.clone(),
                                a.only_if.clone(),
                                Some(index),
                            ),
                            cause,
                            slots: Slots::new(),
                            x: o.announced.as_ref().and_then(|a| a.x),
                        });
                    }
                }
            }
            // Delayed ones trigger once. [CR 603.7b]
            let mut i = 0;
            while i < self.delayed.len() {
                let d = &self.delayed[i];
                let scope = Scope { slots: d.slots.clone(), ..Scope::new(d.source, d.controller) };
                match self.causes(&d.ability, e, &scope).into_iter().next() {
                    Some(cause) => {
                        let d = self.delayed.remove(i);
                        let (body, only_if) = (d.ability.body.clone(), d.ability.only_if.clone());
                        found.push(Pending {
                            controller: d.controller,
                            ability: StackAbility::new(d.source, body, only_if, None),
                            cause,
                            slots: d.slots,
                            x: d.x,
                        });
                    }
                    None => i += 1,
                }
            }
        }
        self.triggered.extend(found);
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
            (When::Moves { what, from, to }, Event::Move { obj, became: Some(new), .. }) => {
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
                        amount: *amount as i32,
                        ..object(*by)
                    });
                }
            }
            (When::GainsLife { who }, Event::GainLife { player, amount })
            | (When::LosesLife { who }, Event::LoseLife { player, amount }) => {
                if self.ref_players(who, s).contains(player) {
                    let amount = *amount as i32;
                    out.push(Cause { player: Some(*player), amount, object: None });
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
                        slots: Slots::new(),
                        x: None,
                    });
                }
            }
        }
    }

    /// Objects that waiting abilities still refer to.
    pub(crate) fn remembered(&self) -> Vec<ObjId> {
        let waiting = self.triggered.iter().map(|p| (p.ability.source, p.cause.object, &p.slots));
        let delayed = self.delayed.iter().map(|d| (d.source, None, &d.slots));
        let mut out = vec![];
        for (source, object, slots) in waiting.chain(delayed) {
            out.push(source);
            out.extend(object);
            out.extend(slots.values().flatten().filter_map(|e| e.object()));
        }
        out
    }
}
