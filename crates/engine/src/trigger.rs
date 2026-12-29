//! Noticing that abilities trigger (CR 603.2–603.8, 603.10).

use crate::{
    actions::Act,
    bounds::Capped,
    card::{Ability, Cant, Filter, Ref, Triggered, When},
    eval::Scope,
    event::{Event, Joins, Move, MoveCause},
    frame::Frame,
    kinds::Has,
    limits::Ban,
    resolve::Run,
    state::*,
    types::{Entity, ManaType, ObjId, PlayerId},
    view::{AbilityId, Chars},
};
use std::sync::Arc;

/// Whether `new` more creatures bring their number to `least` or beyond. For a single one,
/// it matters whether there were none `before` in this combat. [CR 509.3e]
fn reaches(least: u32, now: usize, new: usize, before: bool) -> bool {
    let least = least as usize;
    new > 0 && now >= least && if least <= 1 { before } else { now - new < least }
}

impl When {
    /// The trigger conditions it consists of.
    pub(crate) fn parts(&self) -> &[When] {
        if let When::AnyOf(v) = self { v } else { std::slice::from_ref(self) }
    }
    /// Whether one of these events is of a kind that this can be about. Most events are about nothing
    /// that is being waited for, so this saves looking closer.
    pub(crate) fn could_be_one_of(&self, events: &[Event]) -> bool {
        events.iter().any(|e| match self {
            When::Step { step, .. } => matches!(e, Event::StepBegins { step: s, .. } if s == step),
            When::MainPhase { .. } => matches!(e, Event::StepBegins { step, .. } if step.is_main()),
            When::Moves { .. } => {
                matches!(e, Event::Move(_) | Event::Leave { .. } | Event::CreateToken { .. })
            }
            When::Damage { .. } => matches!(e, Event::Damage { .. }),
            When::LosesLife { .. } => matches!(e, Event::LoseLife { .. }),
            When::Takes { .. } => matches!(e, Event::Take { .. }),
            When::RollsPlanarDie { .. } => matches!(e, Event::PlanarDie { .. }),
            When::Casts { .. } => matches!(e, Event::SpellCast { .. }),
            When::Copies { .. } => {
                matches!(e, Event::PutOnStack { kind: ObjKind::Copy(_), .. })
            }
            When::TargetsChosen { .. } => {
                matches!(e, Event::PutOnStack { .. } | Event::Announce { .. })
            }
            When::Attacks { .. } | When::AttacksWith { .. } => matches!(e, Event::Attack { .. }),
            When::GainsLife { .. } => matches!(e, Event::GainLife { .. }),
            When::Draws { what, .. } if what.is_empty() => matches!(e, Event::Draw { .. }),
            When::Draws { .. } => matches!(e, Event::Move(_)),
            When::Discards { .. } | When::Mills { .. } | When::Sacrifices { .. } => {
                matches!(e, Event::Move(_))
            }
            When::Does { .. } => matches!(e, Event::Did { .. }),
            When::UpkeepPaid { .. } => matches!(e, Event::UpkeepPaid { .. }),
            When::Activates { .. } => matches!(e, Event::Activated { .. }),
            When::PlaysLand { .. } => matches!(e, Event::Move(_)),
            When::CountersPut { .. } => matches!(e, Event::PutCounters { .. }),
            When::CountersRemoved { .. } => matches!(e, Event::RemoveCounters { .. }),
            _ => true,
        })
    }
    /// "When you cycle this card", "when you discard this card": that works wherever the card is
    /// then. [CR 702.29c]
    fn is_discarded(&self) -> bool {
        matches!(self, When::Does { act: Act::Cycle, what, .. } | When::Discards { what, .. }
            if what[..] == [Filter::This])
    }
    /// "When the creature it haunts dies": that works in exile. [CR 702.55c]
    fn is_tied(&self) -> bool {
        matches!(self, When::Moves { what, .. }
            if what.iter().any(|f| matches!(f, Filter::Among(crate::card::Ref::TiedTo(_)))))
    }
    /// Whether the ability is looked for as things were before the event.
    /// [CR 603.10, 603.10a, 603.10b, 603.10c, 603.10e, 603.10f]
    fn looks_back(&self) -> bool {
        match self {
            // "When this enters from a graveyard" is about what is there now. [CR 603.6a]
            When::Moves { from: Some(Zone::Graveyard), to: Some(Zone::Battlefield), .. } => false,
            When::Moves { from: Some(Zone::Battlefield | Zone::Graveyard), .. }
            | When::Sacrifices { .. }
            | When::Countered { .. }
            | When::Unattached { .. }
            | When::PhasesOut { .. }
            | When::LosesControl { .. }
            | When::Loses { .. }
            // What sacrifices itself has exploited itself. [CR 702.110b]
            | When::Does { act: Act::Exploit, .. }
            // [CR 603.10g]
            | When::Does { act: Act::PlaneswalkAway, .. } => true,
            // Of something everybody could see.
            When::Moves { from: Some(from), to: Some(Zone::Hand | Zone::Library), .. } => {
                !from.is_hidden()
            }
            _ => false,
        }
    }
}

/// What triggers that look back ask about: the objects that had triggered abilities, as they were,
/// and what made abilities trigger additional times. [CR 603.10]
pub(crate) struct Before {
    sources: Vec<(ObjId, Arc<Chars>)>,
    again: Vec<(Option<When>, Vec<Filter>, Scope)>,
    /// The attacking creatures that are blocked, each with the blocking ones.
    blocks: Vec<(ObjId, Vec<ObjId>)>,
    silence: Silence,
}
/// What doesn't make abilities trigger, and those of what. [CR 603.2f]
type Silence = Vec<(When, Vec<Filter>, Scope)>;

impl Game {
    /// Find everything that triggers from a batch just committed. `before` is what there was
    /// beforehand. Mana abilities don't trigger `again`.
    // They wait until a player would receive priority. Nothing here asks whether abilities
    // can be activated. [CR 117.2a, 603.2, 603.2a, 603.7]
    pub(crate) fn notice_triggers(&mut self, events: &[Event], before: &Before, again: bool) {
        let mut now = self.trigger_sources();
        let silence = self.silence();
        let silence = [&before.silence, &silence];
        now.extend(self.revealed_planes(events));
        // With the events that made them trigger, and whether they look back.
        let mut found: Vec<(Vec<usize>, Pending, bool)> = vec![];
        let old = before.sources.iter().map(|(o, c)| (*o, Some(c)));
        let mut known: Vec<_> = before.sources.iter().map(|x| x.0).collect();
        known.sort_unstable();
        let new = now.iter().filter(|o| known.binary_search(o).is_err()).map(|o| (*o, None));
        for (source, then) in old.chain(new) {
            let o = self.obj(source);
            // The abilities it has now, and those that it had until then. [CR 603.10]
            let has = self.chars(source);
            let had = then.filter(|c| !std::ptr::eq(&***c, has));
            // Most of the time none of them is about any of this.
            let about = |c: &Chars| {
                let mut parts = c.triggered().flat_map(|(_, a)| a.when.parts());
                parts.any(|w| w.could_be_one_of(events))
            };
            if !about(has) && !had.is_some_and(|c| about(c)) {
                continue;
            }
            let still = |c: &Chars, id: AbilityId| c.position(id).is_some();
            let is_now = now.contains(&source);
            let was = then.is_some();
            let lost = had.into_iter().flat_map(|c| {
                let all = c.triggered().map(move |(i, a)| (c.ability_id(i), i, a));
                all.filter(|(id, ..)| !still(has, *id)).map(|(id, i, a)| (id, i, a, true, false))
            });
            let kept = has.triggered().map(|(i, a)| {
                let id = has.ability_id(i);
                (id, i, a, was && had.is_none_or(|c| still(c, id)), is_now)
            });
            for (id, index, a, was, is_now) in kept.chain(lost) {
                let there = |w: &&When| if w.looks_back() { was } else { is_now };
                let when: Vec<_> = a.when.parts().iter().filter(there).collect();
                let tied = o.zone == Zone::Exile && when.iter().any(|w| w.is_tied());
                let revealed = o.zone == Zone::Planes;
                let works = o.works_in(a.zone) || revealed || tied;
                let works = works || when.iter().any(|w| w.is_discarded());
                if !works || !when.iter().any(|w| w.could_be_one_of(events)) {
                    continue;
                }
                if !self.chapter_can_trigger(source, index) {
                    continue;
                }
                // [CR 603.3a, 109.4b, 113.8]
                // [CR 603.10d]
                let lost = events.iter().find_map(|e| match e {
                    Event::ControlChanged { obj, from } if *obj == source => Some(*from),
                    _ => None,
                });
                let lost = lost.filter(|_| when.iter().all(|w| w.looks_back()));
                let controller = lost.or(o.controller).unwrap_or(o.owner);
                let scope = Scope::new(source, controller).given(id);
                let back = when.iter().all(|w| w.looks_back());
                // [CR 107.3m]
                let to_field = |w| matches!(w, &&When::Moves { to: Some(Zone::Battlefield), .. });
                let enters = when.iter().any(to_field);
                // [CR 702.37f, 702.168e]
                let turned = events.iter().find_map(|e| match e {
                    Event::TurnFaceUp { obj, x, .. } if *obj == source => *x,
                    _ => None,
                });
                let x = |c: &Cause| {
                    if turned.is_some() && c.objects == [source] {
                        return turned;
                    }
                    let this = o.zone == Zone::Stack || enters && c.objects == [source];
                    o.announced.as_ref().filter(|_| this).and_then(|a| a.x)
                };
                if self.is_mute(source, index) {
                    continue;
                }
                let causes = self.all_causes(a, &when, events, &scope, &x, silence);
                found.extend(causes.into_iter().map(|(from, cause)| {
                    let x = x(&cause);
                    let ability = StackAbility::triggered(source, a, Some(id));
                    (from, Pending { x, ..Pending::new(controller, ability, cause) }, back)
                }));
                if found.len() > self.config.object_limit {
                    return self.too_much.note();
                }
            }
        }
        found.extend(self.notice_numbers(&now, before).into_iter().map(|p| (vec![], p, false)));
        // Those that nothing has. [CR 702.179d]
        let rules = self.chars_arc(Object::RULES);
        let could = |a: &Triggered| a.when.parts().iter().any(|w| w.could_be_one_of(events));
        let could: Vec<_> = rules.triggered().filter(|(_, a)| could(a)).collect();
        for you in self.apnap().collect::<Vec<_>>() {
            for &(index, a) in &could {
                let id = rules.ability_id(index);
                let scope = Scope::new(Object::RULES, you).given(id);
                let when: Vec<_> = a.when.parts().iter().collect();
                let causes = self.all_causes(a, &when, events, &scope, &|_| None, silence);
                found.extend(causes.into_iter().map(|(from, cause)| {
                    let ability = StackAbility::triggered(Object::RULES, a, Some(id));
                    (from, Pending::new(you, ability, cause), false)
                }));
            }
        }
        // Delayed ones trigger once, unless they have a duration. [CR 603.7b]
        let lasting = &self.lasting;
        let goes_on = |with: u64| lasting.iter().any(|e| e.timestamp == with);
        self.delayed.retain(|d| d.with.is_none_or(goes_on));
        let mut i = 0;
        while i < self.delayed.len() {
            let d = &self.delayed[i];
            if d.in_phase.is_some_and(|phase| phase != self.turn.phase) {
                i += 1;
                continue;
            }
            let scope = Scope {
                slots: d.slots.clone(),
                numbers: d.numbers.clone(),
                words: d.words.clone(),
                given: d.given,
                ..Scope::new(d.source, d.controller)
            };
            let when: Vec<_> = d.ability.when.parts().iter().collect();
            if !when.iter().any(|w| w.could_be_one_of(events)) {
                i += 1;
                continue;
            }
            let mut causes = self.all_causes(&d.ability, &when, events, &scope, &|_| d.x, silence);
            let pending = |cause, or| {
                let ability = StackAbility::triggered(d.source, &d.ability, None);
                let ability = StackAbility { given: d.given, created: Some(d.created), ..ability };
                Pending {
                    or,
                    slots: d.slots.clone(),
                    numbers: d.numbers.clone(),
                    words: d.words.clone(),
                    x: d.x,
                    ..Pending::new(d.controller, ability, cause)
                }
            };
            if (d.this_turn || d.always || d.with.is_some()) && !d.next {
                let each = causes.into_iter().map(|(from, c)| (from, pending(c, vec![]), false));
                found.extend(each);
                i += 1;
            } else if causes.is_empty() {
                i += 1;
            } else {
                let (from, first) = causes.remove(0);
                let or = causes.into_iter().map(|(_, c)| c).collect();
                found.push((from, pending(first, or), false));
                self.delayed.remove(i);
            }
        }
        // "Triggers only once each turn", "do this only once each turn". [CR 603.2h]
        found.retain(|(_, p, _)| {
            let (source, Some(index)) = (p.ability.source, p.ability.index) else { return true };
            let c = self.chars(source);
            let limit = match c.position(index).map(|i| &c.abilities[i]) {
                Some(Ability::Triggered(a)) => a.per_turn,
                _ => None,
            };
            if p.ability.do_once && self.has_done(source, index, p.controller) {
                return false;
            }
            let once = c
                .position(index)
                .is_some_and(|i| matches!(&c.abilities[i], Ability::Triggered(a) if a.once));
            if once {
                let spent = &mut self.objects.aside(source).spent;
                let first = !spent.contains(&index);
                spent.extend(first.then_some(index));
                return first;
            }
            let Some(limit) = limit else { return true };
            let ok = self.times_used(source, index) < limit;
            if ok {
                self.count_use(source, index);
            }
            ok
        });
        // [CR 603.2d]
        for (from, p, back) in std::mem::take(&mut found) {
            let n = self.additional_times(&from, &p, events, before, back);
            if self.has_no_room(found.len() + n) {
                return;
            }
            found.extend(vec![(from, p, back); n + 1]);
        }
        for (_, p, _) in &mut found {
            p.id = self.new_id();
        }
        // Those that trigger from abilities triggering. [CR 603.3b]
        let mut second = vec![];
        for &source in now.iter().filter(|_| !found.is_empty()) {
            let o = self.obj(source);
            let controller = o.controller.unwrap_or(o.owner);
            let scope = Scope::new(source, controller);
            let which = |i| self.chars(source).ability_id(i);
            for (index, a) in self.chars(source).triggered() {
                let (by, own) = match &a.when {
                    When::Triggers(by) => (by, false),
                    When::TriggersOwn(by) => (by, true),
                    When::FinalChapterTriggers { of } => {
                        let is = |p: &&Pending| {
                            let saga = p.ability.source.into();
                            self.is_final_chapter(&p.ability)
                                && self.has_qualities(saga, of, &scope)
                        };
                        let all = found.iter().map(|(_, p, _)| p).filter(is);
                        for p in all.filter(|_| o.works_in(a.zone)) {
                            let ability = StackAbility::triggered(source, a, Some(which(index)));
                            let cause = Cause { objects: vec![p.id], ..Cause::default() };
                            let new = Pending::new(controller, ability, cause);
                            let new = Pending { second: true, ..new };
                            let n = self.additional_times(&[], &new, events, before, false);
                            second.extend(vec![new; n + 1]);
                        }
                        continue;
                    }
                    _ => continue,
                };
                let hit = found.iter().filter(|(from, p, _)| {
                    let (it, about) = (p.ability.source, &p.cause.objects);
                    // Another one that did the same at the same time isn't what caused it.
                    let itself = |c: &Cause| {
                        c.objects.contains(&it) && (about.is_empty() || about.contains(&it))
                    };
                    let causes = |i: &usize| self.causes(by, &events[*i], events, &scope);
                    let relevant = |i: &usize| causes(i).iter().any(|c| !own || itself(c));
                    from.iter().any(relevant)
                });
                for (_, p, _) in hit.filter(|_| o.works_in(a.zone)) {
                    let ability = StackAbility::triggered(source, a, Some(which(index)));
                    let cause = Cause { objects: vec![p.id], ..Cause::default() };
                    let p = Pending { second: true, ..Pending::new(controller, ability, cause) };
                    let n = self.additional_times(&[], &p, events, before, false);
                    second.extend(vec![p; n + 1]);
                }
            }
        }
        for mut p in second {
            p.id = self.new_id();
            found.push((vec![], p, false));
        }
        // Triggered mana abilities don't use the stack. [CR 605.4, 605.4a]
        for (_, p, _) in found {
            // Those that trigger on a permanent being tapped for mana, delayed or not.
            // [CR 605.1b]
            let mana = !p.cause.mana.is_empty()
                && !p.ability.body.requires_target()
                && p.ability.body.adds_mana();
            if mana && again {
                continue;
            } else if mana {
                let scope = Scope {
                    cause: p.cause,
                    slots: p.slots,
                    x: p.x.unwrap_or(0),
                    given: p.ability.given,
                    ..Scope::new(p.ability.source, p.controller)
                };
                let run = Run::unstacked(scope, p.ability.body);
                self.frames.push(Frame::Run(Box::new(run)));
            } else {
                self.triggered.push(p);
            }
        }
        self.notice_states(&now, before);
    }

    /// Whether some of this mana is of the chosen color.
    fn is_of_chosen(&self, slot: &crate::card::Slot, kinds: &[ManaType], s: &Scope) -> bool {
        self.palette(&crate::card::Palette::Chosen(slot.clone()), s)
            .iter()
            .any(|k| kinds.contains(k))
    }
    /// Whether this is like that, whatever it is if nothing is said.
    fn has_all(&self, e: Entity, what: &[Filter], s: &Scope) -> bool {
        what.is_empty() || self.has_qualities(e, what, s)
    }

    /// The abilities that trigger as `p` taps this for mana of this type, with what they are about.
    /// [CR 106.12a, 605.1b]
    pub(crate) fn triggered_by_mana(
        &self,
        p: PlayerId,
        obj: ObjId,
        kind: ManaType,
    ) -> Vec<(&Triggered, Scope)> {
        let kinds = vec![kind];
        let e = [Event::TappedForMana { player: p, obj, kinds, otherwise: false, ability: true }];
        let silence = self.silence();
        let on_field = self.battlefield.iter().filter(|o| self.has_kind(**o, Has::Triggered));
        let on_field = on_field.flat_map(|&o| {
            let c = self.chars(o);
            let you = self.obj(o).controller.unwrap_or(p);
            c.triggered().map(move |(i, a)| (&**a, Scope::new(o, you).given(c.ability_id(i))))
        });
        let delayed = self.delayed.iter().map(|d| {
            let scope = Scope {
                slots: d.slots.clone(),
                numbers: d.numbers.clone(),
                ..Scope::new(d.source, d.controller)
            };
            let scope = Scope { words: d.words.clone(), given: d.given, ..scope };
            (&*d.ability, scope)
        });
        let mut out = vec![];
        for (a, s) in on_field.chain(delayed).filter(|(a, _)| a.is_mana_ability()) {
            let when: Vec<_> = a.when.parts().iter().collect();
            for (_, cause) in self.all_causes(a, &when, &e, &s, &|_| None, [&silence, &silence]) {
                out.push((a, Scope { cause, ..s.clone() }));
            }
        }
        out
    }

    /// What is asked about later, once events have changed it. [CR 603.10]
    pub(crate) fn before_events(&self) -> Before {
        let sources = self.trigger_sources().into_iter().map(|o| (o, self.chars_arc(o)));
        let again = self.working(&[Has::TriggersAgain]).filter_map(|w| match w.ability {
            Ability::TriggersAgain { when, of } => {
                Some((when.clone(), of.clone(), w.scope().into_owned()))
            }
            _ => None,
        });
        let blocks = self.turn.attackers.iter().filter(|a| !a.blockers.is_empty());
        Before {
            sources: sources.collect(),
            again: again.collect(),
            blocks: blocks.map(|a| (a.obj, a.blockers.clone())).collect(),
            silence: self.silence(),
        }
    }
    /// "Ward abilities of those creatures don't trigger." [CR 603.2f]
    fn is_mute(&self, source: ObjId, index: usize) -> bool {
        let word = self.chars(source).keyword_of(index);
        let says = |(s, c): Ban| {
            matches!(c, Cant::TriggerWord { word: w, of }
                if word == Some(*w) && self.has_qualities(source.into(), of, &s))
        };
        word.is_some() && self.cants().any(says)
    }
    fn silence(&self) -> Silence {
        let all = self.cants().filter_map(|(s, c)| match c {
            Cant::Trigger { when, of } => Some((when.clone(), of.clone(), s.into_owned())),
            _ => None,
        });
        all.collect()
    }

    /// What triggers when something blocks, or is blocked by, exactly so many creatures: that is so
    /// now, and wasn't until now, because one has been added or removed. [CR 509.3e]
    fn notice_numbers(&self, sources: &[ObjId], before: &Before) -> Vec<Pending> {
        let mut out = vec![];
        let after = self.turn.attackers.iter().filter(|a| !a.blockers.is_empty());
        let after: Vec<_> = after.map(|a| (a.obj, a.blockers.clone())).collect();
        if after == before.blocks {
            return out;
        }
        type Blocks = [(ObjId, Vec<ObjId>)];
        for &source in sources {
            let (o, c) = (self.obj(source), self.chars(source));
            let you = o.controller.unwrap_or(o.owner);
            for (index, a) in c.triggered().filter(|(_, a)| o.works_in(a.zone)) {
                let id = c.ability_id(index);
                let s = Scope::new(source, you).given(id);
                let is = |o: ObjId, what: &[Filter]| self.has_qualities(o.into(), what, &s);
                for w in a.when.parts() {
                    // Each of them, with how many there are for it.
                    let count = |all: &Blocks, who: ObjId| match w {
                        When::Blocks { whom, .. } => {
                            let theirs = all.iter().filter(|(_, by)| by.contains(&who));
                            theirs.filter(|(a, _)| is(*a, whom)).count()
                        }
                        When::BecomesBlocked { by, .. } => {
                            let theirs = all.iter().filter(|(a, _)| *a == who);
                            theirs.flat_map(|(_, b)| b).filter(|b| is(**b, by)).count()
                        }
                        _ => 0,
                    };
                    let (what, n, mut who) = match w {
                        When::Blocks { what, exactly: Some(n), .. } => (
                            what,
                            *n,
                            after.iter().flat_map(|(_, b)| b.clone()).collect::<Vec<_>>(),
                        ),
                        When::BecomesBlocked { what, exactly: Some(n), .. } => {
                            (what, *n, after.iter().map(|(a, _)| *a).collect())
                        }
                        _ => continue,
                    };
                    who.sort();
                    who.dedup();
                    let n = n as usize;
                    who.retain(|x| {
                        is(*x, what) && count(&after, *x) == n && count(&before.blocks, *x) != n
                    });
                    for x in who {
                        let objects = vec![x];
                        let cause = Cause { objects, amount: n as i32, ..Cause::default() };
                        let scope = Scope { cause: cause.clone(), ..s.clone() };
                        let asked = [&a.only_if, &a.provided];
                        if asked.into_iter().flatten().all(|c| self.holds(c, &scope)) {
                            let ability = StackAbility::triggered(source, a, Some(id));
                            out.push(Pending::new(you, ability, cause));
                        }
                    }
                }
            }
        }
        out
    }

    /// Objects in public zones that have triggered abilities. [CR 113.6k, 603.2f]
    pub(crate) fn trigger_sources(&self) -> Vec<ObjId> {
        let graveyards = self.players.iter().flat_map(|p| &p.graveyard);
        let all = [&self.battlefield, &self.stack, &self.exile, &self.command];
        let all = all.into_iter().flatten().chain(graveyards);
        all.copied().filter(|o| self.has_kind(*o, Has::Triggered)).collect()
    }

    /// How often effects make an ability that has triggered do so again. That is about
    /// abilities the object has, not about delayed or reflexive ones. [CR 603.2d]
    /// Those that look `back` look at what there was `before`. [CR 603.10a]
    fn additional_times(
        &self,
        from: &[usize],
        p: &Pending,
        events: &[Event],
        before: &Before,
        back: bool,
    ) -> usize {
        if p.ability.index.is_none() {
            return 0;
        }
        let again = |when: &Option<When>, of: &[Filter], s: &Scope| {
            let causes =
                |w: &When| from.iter().any(|i| !self.causes(w, &events[*i], events, s).is_empty());
            self.has_qualities(p.ability.source.into(), of, s) && when.as_ref().is_none_or(causes)
        };
        if back {
            return before.again.iter().filter(|(when, of, s)| again(when, of, s)).count();
        }
        let now = self.working(&[Has::TriggersAgain]).filter(|w| match w.ability {
            Ability::TriggersAgain { when, of } => again(when, of, &w.scope()),
            _ => false,
        });
        now.count()
    }

    /// What makes an ability trigger, each with the positions of its events. One for
    /// each occurrence, or a single one for "one or more". [CR 603.2c, 603.4]
    fn all_causes(
        &self,
        a: &Triggered,
        when: &[&When],
        events: &[Event],
        s: &Scope,
        x: &dyn Fn(&Cause) -> Option<i32>,
        silence: [&Silence; 2],
    ) -> Vec<(Vec<usize>, Cause)> {
        // Those that look back ask what there was. [CR 603.10]
        let silent = |w: &When, e: &Event| {
            let [before, now] = silence;
            let all = if w.looks_back() { before } else { now };
            all.iter().any(|(when, of, theirs)| {
                (of.is_empty() || self.has_qualities(s.source.into(), of, theirs))
                    && !self.causes(when, e, events, theirs).is_empty()
            })
        };
        // What left at the same time, for those that look back. The others, and "if", are about what
        // there is now. [CR 603.4, 603.10a]
        let left = |e: &Event| match e {
            Event::Move(m) if self.obj(m.obj).zone == Zone::Battlefield => Some(m.obj),
            _ => None,
        };
        let back = a.provided.is_some() && when.iter().any(|w| w.looks_back());
        let along: Vec<_> = events.iter().filter(|_| back).filter_map(left).collect();
        let holds = |cause: &Cause| {
            let x = x(cause).unwrap_or(s.x);
            let scope = Scope { cause: cause.clone(), x, ..s.clone() };
            let was = Scope { along: along.clone(), ..scope.clone() };
            a.only_if.as_ref().is_none_or(|c| self.holds(c, &scope))
                && a.provided.as_ref().is_none_or(|c| self.holds(c, &was))
        };
        let of = |e| {
            let heard = when.iter().filter(move |w| !silent(w, e));
            heard.flat_map(move |w| self.causes(w, e, events, s))
        };
        let each = events.iter().enumerate().flat_map(|(i, e)| of(e).map(move |c| (vec![i], c)));
        let mut all: Vec<_> = each.filter(|(_, c)| holds(c)).collect();
        // The step of several players. [CR 805.4d]
        let of_steps = |w: &&When| matches!(w, When::Step { .. } | When::MainPhase { .. });
        if self.config.shared_turns && all.len() > 1 && when.iter().any(of_steps) {
            let text = format!("{:?} {:?}", a.only_if, a.body);
            if !text.contains("TriggeringPlayer") {
                all.dedup_by_key(|(i, _)| i.clone());
            }
        }
        // However many kinds of counters are put on it, that is once. [CR 603.2c]
        let any_kind =
            |w: &&When| matches!(w, When::CountersPut { kind: None, nth: None, each: false, .. });
        if !a.together && all.len() > 1 && when.iter().all(any_kind) {
            let mut merged: Vec<(Vec<usize>, Cause)> = vec![];
            for (i, c) in all {
                let same =
                    |m: &Cause| (&m.objects, m.player, m.other) == (&c.objects, c.player, c.other);
                match merged.iter_mut().find(|(_, m)| same(m)) {
                    Some((from, m)) => {
                        from.extend(i);
                        m.amount = m.amount.saturating_add(c.amount);
                        m.counters.extend(c.counters);
                    }
                    None => merged.push((i, c)),
                }
            }
            all = merged;
        }
        if a.together && all.len() > 1 {
            // "One or more creatures deal damage to a player": once for each of these players. "This
            // deals damage": once for each that deals it. "A creature is dealt damage": once for each
            // that is dealt it. [CR 603.2c]
            let hit = when.iter().all(|w| matches!(w, When::Damage { .. })) && !a.to_all;
            let no_source =
                |w: &&When| matches!(w, When::Damage { source, .. } if source.is_empty());
            let no_target = |w: &&When| matches!(w, When::Damage { to, .. } if to.is_empty());
            let (taking, dealing) = (when.iter().all(no_source), when.iter().all(no_target));
            let whose = |c: &Cause| {
                let first = c.objects.first().filter(|_| a.by_controller);
                let one_each = hit && !dealing || a.by_player;
                let which = match (hit, taking, dealing) {
                    (true, true, false) => c.other,
                    (true, false, true) => c.objects.first().map(|o| Entity::Object(*o)),
                    _ => None,
                };
                (first.map(|o| self.obj(*o).controller), c.player.filter(|_| one_each), which)
            };
            let mut merged: Vec<(Vec<usize>, Cause)> = vec![];
            for (i, c) in all {
                match merged.iter_mut().find(|(_, m)| whose(m) == whose(&c)) {
                    Some((from, m)) => {
                        from.extend(i);
                        m.objects.extend(c.objects);
                        m.most = Some(m.most.unwrap_or(m.amount).max(c.amount));
                        m.amount = m.amount.saturating_add(c.amount);
                        m.counters.extend(c.counters);
                        // [CR 603.2c]
                        if a.to_all {
                            m.players.extend(c.player.filter(|p| !m.players.contains(p)));
                        }
                    }
                    None => {
                        let players = c.player.filter(|_| a.to_all).into_iter().collect();
                        merged.push((i, Cause { players, ..c }));
                    }
                }
            }
            all = merged;
        }
        // Of all that was dealt at once. [CR 603.2c]
        if let Some(n) = a.least {
            all.retain(|(_, c)| c.amount >= n as i32);
        }
        all
    }

    /// Those of these players whose step begins. [CR 805.4d]
    fn whose_step(&self, whose: &Ref, s: &Scope) -> Vec<Cause> {
        let whose = self.ref_players(whose, s);
        let theirs = self.active_players().into_iter().filter(|p| whose.contains(p));
        theirs.map(|p| Cause { player: Some(p), ..Cause::default() }).collect()
    }
    /// How often this was crewed, for example, this turn.
    fn times_worked(&self, act: Act, what: ObjId) -> usize {
        self.turn.worked.iter().filter(|(a, o, _)| (*a, *o) == (act, what)).count()
    }
    pub(crate) fn times_used(&self, obj: ObjId, index: AbilityId) -> u32 {
        self.obj(obj).used.iter().find(|(i, _)| *i == index).map_or(0, |(_, n)| *n)
    }
    /// Whether this player has done what an ability says to do only once each turn. [CR 603.2h]
    pub(crate) fn has_done(&self, obj: ObjId, index: AbilityId, player: PlayerId) -> bool {
        self.turn.done_once.contains(&(obj, index, player))
    }
    pub(crate) fn count_use(&mut self, obj: ObjId, index: AbilityId) {
        let used = &mut self.objects.aside(obj).used;
        match used.iter_mut().find(|(i, _)| *i == index) {
            Some((_, n)) => *n += 1,
            None => used.push((index, 1)),
        }
    }

    /// Who controls the spell or ability that moves this, also if another effect has changed where
    /// it goes. Nobody does if it pays for something, or if the rules move it.
    /// [CR 109.5, 118.1, 614.6, 704.1]
    fn moved_by(&self, m: &Move) -> Option<PlayerId> {
        use MoveCause::{Destroy, Discard, Effect, Followed, Mill, Sacrifice};
        let one = !m.as_cost
            && matches!(m.cause, Destroy | Discard | Effect | Followed | Mill | Sacrifice);
        m.caused_by.or_else(|| self.present(self.resolving.filter(|_| one)?)?.controller)
    }

    /// What in this event is what the ability triggers on. The rest of the batch is there for
    /// what triggers once for several events.
    pub(crate) fn causes(&self, when: &When, e: &Event, batch: &[Event], s: &Scope) -> Vec<Cause> {
        let mut out = vec![];
        let object = |o: ObjId| Cause { objects: vec![o], ..Cause::default() };
        let is = |o: ObjId, what: &[_]| self.has_qualities(Entity::Object(o), what, s);
        match (when, e) {
            (When::Moves { what, from, to, resolving, unplayed, by, put_by }, Event::Move(m))
                if (!resolving || m.cause == MoveCause::Done)
                    && (!unplayed || m.cause != MoveCause::PlayLand)
                    && by.as_ref().is_none_or(|r| {
                        self.moved_by(m).is_some_and(|p| self.ref_players(r, s).contains(&p))
                    })
                    && put_by.as_ref().is_none_or(|r| {
                        m.putter().is_some_and(|p| self.ref_players(r, s).contains(&p))
                    }) =>
            {
                let player = m.putter().filter(|_| put_by.is_some());
                let old = self.obj(m.obj);
                let fits = |new: &ObjId| {
                    from.is_none_or(|z| z == old.zone)
                        && to.is_none_or(|z| z == self.obj(*new).zone)
                };
                let new: Vec<_> = m.all_new().filter(fits).collect();
                // Whichever object the ability is about, before or after. One permanent leaves, but
                // it can be several cards that are put somewhere. [CR 713.8, 713.8e]
                let about = if when.looks_back() { vec![old.id; new.len().min(1)] } else { new };
                let about = about.into_iter().filter(|o| is(*o, what));
                out.extend(about.map(|o| Cause { player, ..object(o) }));
            }
            // Also what leaves with its owner. [CR 603.6c, 800.4a]
            (
                When::Moves { what, from: Some(Zone::Battlefield), to: None, .. },
                Event::Leave { gone, .. },
            ) => out.extend(gone.iter().filter(|o| is(**o, what)).copied().map(object)),
            // Whatever the reason. [CR 603.9]
            (When::Loses { who }, Event::LoseGame { player, .. }) => {
                if self.has_qualities(Entity::Player(*player), who, s) {
                    out.push(Cause { player: Some(*player), ..Cause::default() });
                }
            }
            // [CR 701.9a]
            (
                When::Discards { who, what, .. } | When::Mills { who, what },
                Event::Move(m @ Move { obj, became, cause, .. }),
            ) if *cause
                == if matches!(when, When::Mills { .. }) {
                    MoveCause::Mill
                } else {
                    MoveCause::Discard
                } =>
            {
                let (by, now) = (self.obj(*obj).owner, became.unwrap_or(*obj));
                let because = match when {
                    When::Discards { caused_by: Some(r), .. } => self.is_caused_by(m, r, s),
                    _ => true,
                };
                if because && self.ref_players(who, s).contains(&by) && is(now, what) {
                    // "That player" is who controls what caused it.
                    let other = m.caused_by.filter(|_| m.cause == MoveCause::Discard);
                    let other = other.map(Entity::Player);
                    out.push(Cause { player: Some(by), other, ..object(now) });
                }
            }
            (When::Sacrifices { who, what }, Event::Move(m)) if m.cause == MoveCause::Sacrifice => {
                let by = self.obj(m.obj).controller;
                if by.is_some_and(|p| self.ref_players(who, s).contains(&p)) && is(m.obj, what) {
                    out.push(Cause { player: by, ..object(m.obj) });
                }
            }
            (When::Destroyed { what, by }, Event::Move(m))
                if m.cause == MoveCause::Destroy
                    && is(m.obj, what)
                    && by.as_ref().is_none_or(|r| self.is_caused_by(m, r, s)) =>
            {
                out.push(Cause { player: m.caused_by, ..object(m.obj) });
            }
            (When::Countered { what, by }, Event::Counter { obj, by: who, .. })
                if is(*obj, what)
                    && by.as_ref().is_none_or(|r| {
                        who.is_some_and(|p| self.ref_players(r, s).contains(&p))
                    }) =>
            {
                out.push(object(*obj));
            }
            // Being attached to what it is attached to already does nothing. [CR 701.3b]
            (When::Attached { what, to }, Event::Attach { obj, to: host, from })
                if *from != Some(*host) && is(*obj, what) && self.has_all(*host, to, s) =>
            {
                out.push(Cause { other: Some(*host), ..object(*obj) });
            }
            (
                When::Attached { what, to },
                Event::Move(Move { to: Zone::Battlefield, became: Some(id), .. }),
            ) => {
                let host = self.obj(*id).attached;
                if let Some(host) = host.filter(|h| is(*id, what) && self.has_all(*h, to, s)) {
                    out.push(Cause { other: Some(host), ..object(*id) });
                }
            }
            // [CR 603.10c, 701.3d]
            (
                When::Unattached { what },
                Event::Unattach { obj, .. }
                | Event::Attach { obj, .. }
                | Event::Move(Move { obj, .. }),
            ) => {
                let from = match e {
                    Event::Unattach { from, .. } | Event::Attach { from, .. } => *from,
                    _ if self.obj(*obj).zone == Zone::Battlefield => self.obj(*obj).attached,
                    _ => None,
                };
                if from.is_some() && is(*obj, what) {
                    out.push(Cause { other: from, ..object(*obj) });
                }
            }
            // [CR 701.22d, 701.44b, 701.44c]
            // The card is where it was discarded to by now. [CR 702.29c]
            (
                When::Does { act: Act::Cycle, who, what, .. },
                Event::Did { act: Act::Cycle, player, what: it, amount: x, .. },
            ) if self.ref_players(who, s).contains(player) => {
                let now = it
                    .iter()
                    .map(|o| self.obj(*o).departed.as_ref().and_then(|d| d.became).unwrap_or(*o));
                let objects: Vec<_> = now.collect();
                if what.is_empty() || objects.iter().any(|o| is(*o, what)) {
                    let (player, amount) = (Some(*player), *x as i32);
                    out.push(Cause { objects, player, amount, ..Cause::default() });
                }
            }
            (
                When::Does { act, who, what, to: onto, first },
                Event::Did { act: done, player, what: it, amount, to },
            ) if act == done
                && self.ref_players(who, s).contains(player)
                && (what.is_empty() || it.iter().any(|o| is(*o, what)))
                && (onto.is_empty() || to.is_some_and(|o| is(o, onto)))
                && !(*first && it.iter().any(|o| self.times_worked(*act, *o) > 1)) =>
            {
                let objects = it.clone();
                let (player, amount) = (Some(*player), *amount as i32);
                let other = to.map(Entity::Object);
                out.push(Cause { objects, player, amount, other, ..Cause::default() });
            }
            (
                When::Activates { who, what, word, loyalty, mana, tap },
                Event::Activated { player, source, word: w, loyalty: l, tap: t, on_stack },
            ) if word.is_none_or(|word| w.is_some_and(|w| w.is(word)))
                && (*l || !loyalty)
                && tap.is_none_or(|tap| tap == *t)
                // A mana ability doesn't go on the stack. [CR 605.3b]
                && (*mana || on_stack.is_some())
                && self.ref_players(who, s).contains(player)
                && is(*source, what) =>
            {
                let other = on_stack.map(Entity::Object);
                out.push(Cause { player: Some(*player), other, ..object(*source) });
            }
            // A token enters without having been anywhere. [CR 111.1, 603.6a]
            (
                When::Moves {
                    what, from: None, to: None | Some(Zone::Battlefield), put_by, ..
                },
                Event::CreateToken { became: Some(o), by, .. },
            ) if is(*o, what)
                && put_by.as_ref().is_none_or(|r| self.ref_players(r, s).contains(by)) =>
            {
                // Whoever creates one puts it there. [CR 701.7a]
                let player = put_by.as_ref().map(|_| *by);
                out.push(Cause { player, ..object(*o) });
            }
            // [CR 122.6, 122.7]
            (
                When::CountersRemoved { kind, what, each, by },
                Event::RemoveCounters { from, kind: taken, count, by: who },
            ) => {
                let theirs = |r| who.is_some_and(|p| self.ref_players(r, s).contains(&p));
                if kind.as_ref().is_none_or(|k| k == taken)
                    && by.as_ref().is_none_or(theirs)
                    && *count > 0
                    && self.has_qualities(*from, what, s)
                {
                    let objects = from.object().into_iter().collect();
                    let (times, amount) = if *each { (*count, 1) } else { (1, *count) };
                    let (player, amount) = (from.player(), amount as i32);
                    let one = Cause { objects, player, amount, ..Cause::default() };
                    out.extend(std::iter::repeat_n(one, self.so_often(times as usize)));
                }
            }
            (
                When::LastCounterRemoved { kind, what, by },
                Event::RemoveCounters { from, kind: taken, count, by: who },
            ) => {
                let theirs = |r| who.is_some_and(|p| self.ref_players(r, s).contains(&p));
                if kind == taken
                    && *count > 0
                    && self.counters_on(*from, kind) == 0
                    && by.as_ref().is_none_or(theirs)
                    && self.has_qualities(*from, what, s)
                {
                    let objects = from.object().into_iter().collect();
                    out.push(Cause { objects, player: from.player(), ..Cause::default() });
                }
            }
            (
                When::CountersPut { kind, what, by, nth, each },
                Event::PutCounters { on, kind: put, count, by: putter, had, .. },
            ) => {
                if kind.as_ref().is_none_or(|k| k == put)
                    && by.as_ref().is_none_or(|r| self.ref_players(r, s).contains(putter))
                    && nth.is_none_or(|n| *had < n && had + count >= n)
                    && self.has_qualities(*on, what, s)
                {
                    let (times, amount) = if *each { (*count, 1) } else { (1, *count) };
                    let one = Cause {
                        objects: on.object().into_iter().collect(),
                        player: on.player(),
                        other: Some((*putter).into()),
                        amount: amount as i32,
                        counters: vec![(put.clone(), amount)],
                        ..Cause::default()
                    };
                    out.extend(std::iter::repeat_n(one, self.so_often(times as usize)));
                }
            }
            (When::Regenerates { what }, Event::Regenerated { obj }) if is(*obj, what) => {
                out.push(object(*obj));
            }
            (When::Voted, Event::Voted { votes }) => {
                out.push(Cause { votes: votes.clone(), ..Cause::default() });
            }
            (When::Resolves { what }, Event::Cease { obj, resolved: true }) if is(*obj, what) => {
                let source = match &self.obj(*obj).kind {
                    ObjKind::Ability(a) => Some(a.source.into()),
                    _ => None,
                };
                out.push(Cause { other: source, ..object(*obj) });
            }
            (When::BecomesLevel { what, n }, Event::Level { obj, to }) if n == to => {
                if is(*obj, what) {
                    out.push(object(*obj));
                }
            }
            // [CR 732.1a]
            (When::TimeChanges, Event::TimeOfDay { was: Some(_), .. }) => {
                out.push(Cause::default())
            }
            (When::Takes { who, title }, Event::Take { player, title: taken })
                if title == taken =>
            {
                if self.ref_players(who, s).contains(player) {
                    out.push(Cause { player: Some(*player), ..Cause::default() });
                }
            }
            // [CR 309.4c]
            (When::Room { name, .. }, e) => {
                let into = match e {
                    Event::EnterDungeon { became: Some(d), .. } => Some((*d, 0)),
                    Event::EnterRoom { dungeon, room, .. } => Some((*dungeon, *room)),
                    _ => None,
                };
                if let Some((d, room)) = into.filter(|(d, _)| *d == s.source)
                    && self.chars(d).room_name(room) == Some(name)
                {
                    out.push(Cause::default());
                }
            }
            (When::CompletesDungeon { who }, Event::CompleteDungeon { player, .. }) => {
                if self.ref_players(who, s).contains(player) {
                    out.push(Cause { player: Some(*player), ..Cause::default() });
                }
            }
            // [CR 709.5h]
            (When::UnlocksThis { half }, e) => {
                if let Some((obj, doors, by)) = self.unlocks(e)
                    && (obj, by) == (s.source, s.you)
                    && doors & 1 << half != 0
                {
                    out.push(Cause { player: Some(by), ..object(obj) });
                }
            }
            (When::UnlocksDoor { who }, e) => {
                if let Some((obj, _, by)) = self.unlocks(e)
                    && self.ref_players(who, s).contains(&by)
                {
                    out.push(Cause { player: Some(by), ..object(obj) });
                }
            }
            // [CR 709.5i]
            (When::FullyUnlocks { who, what }, e) => {
                if let Some((obj, _, by)) = self.unlocks(e)
                    && self.obj(obj).doors == 3
                    && self.ref_players(who, s).contains(&by)
                    && is(obj, what)
                {
                    out.push(Cause { player: Some(by), ..object(obj) });
                }
            }
            // Not if it has begun already. [CR 511.2, 513.2]
            (When::Step { step, whose, first }, Event::StepBegins { step: now, .. })
                if step == now =>
            {
                let times = self.turn.begun.iter().filter(|s| s.step == *step).count();
                if !first || times == 1 {
                    out.extend(self.whose_step(whose, s));
                }
            }
            (When::MainPhase { whose, nth }, Event::StepBegins { step, .. }) if step.is_main() => {
                let times = self.turn.begun.iter().filter(|s| s.step.is_main()).count();
                if times == *nth {
                    out.extend(self.whose_step(whose, s));
                }
            }
            (When::Casts { who, what }, Event::SpellCast { spell }) => {
                let by = self.obj(*spell).controller;
                if by.is_some_and(|p| self.ref_players(who, s).contains(&p)) && is(*spell, what) {
                    // How much its mana value is can be added up afterwards. [CR 202.3]
                    let amount = self.mana_value(*spell);
                    out.push(Cause { player: by, amount, ..object(*spell) });
                }
            }
            // It is the copying player's from the start. [CR 707.10]
            (
                When::Copies { who, what },
                Event::PutOnStack {
                    kind: ObjKind::Copy(_), controller, became: Some(copy), ..
                },
            ) if self.ref_players(who, s).contains(controller) && is(*copy, what) => {
                out.push(Cause { player: Some(*controller), ..object(*copy) });
            }
            (
                When::TargetsChosen { what, new_but_by },
                Event::Announce { obj, targets, changed, .. },
            ) if !targets.is_empty() && is(*obj, what) => {
                let by_that = |not: &Vec<Filter>| {
                    let by = self.resolving.and_then(|o| match &self.present(o)?.kind {
                        ObjKind::Ability(a) => Some(a.source),
                        _ => Some(o),
                    });
                    by.is_some_and(|o| is(o, not))
                };
                if !changed || new_but_by.as_ref().is_some_and(|not| !by_that(not)) {
                    out.push(object(*obj));
                }
            }
            // A copy has them from the start. [CR 707.10]
            (
                When::TargetsChosen { what, new_but_by },
                Event::PutOnStack { announced, became: Some(copy), .. },
            ) if announced.parts.iter().any(|p| p.targets.iter().any(|t| !t.is_empty()))
                && (new_but_by.is_none()
                    || announced.numbers.contains_key(crate::resolve::NEW_TARGETS))
                && is(*copy, what) =>
            {
                out.push(object(*copy));
            }
            // [CR 601.2c, 115.7]
            (When::Targeted { what, by }, Event::Announce { obj, targets, .. }) => {
                if self.has_qualities(Entity::Object(*obj), by, s) {
                    // Once each, even if it is several of the targets.
                    let mut each = targets.clone();
                    each.sort();
                    each.dedup();
                    for t in each.iter().filter(|t| self.has_qualities(**t, what, s)) {
                        out.push(Cause {
                            objects: t.object().into_iter().collect(),
                            player: t.player(),
                            other: Some(Entity::Object(*obj)),
                            ..Cause::default()
                        });
                    }
                }
            }
            // [CR 603.10d]
            (When::LosesControl { who, what }, Event::Move(m))
                if self.obj(m.obj).zone == Zone::Battlefield =>
            {
                let by = self.obj(m.obj).controller;
                if by.is_some_and(|p| self.ref_players(who, s).contains(&p)) && is(m.obj, what) {
                    out.push(Cause { player: by, ..object(m.obj) });
                }
            }
            (When::LosesControl { who, what }, Event::ControlChanged { obj, from })
                if self.ref_players(who, s).contains(from) && is(*obj, what) =>
            {
                out.push(Cause { player: Some(*from), ..object(*obj) });
            }
            (When::GainsControl { who, what }, Event::ControlChanged { obj, from }) => {
                let now = self.obj(*obj).controller.filter(|p| p != from);
                if now.is_some_and(|p| self.ref_players(who, s).contains(&p)) && is(*obj, what) {
                    out.push(Cause { player: now, ..object(*obj) });
                }
            }
            // [CR 708.8]
            (When::TurnedFaceUp { what, by: whose }, Event::TurnFaceUp { obj, by, .. })
                if is(*obj, what)
                    && whose.as_ref().is_none_or(|r| {
                        by.is_some_and(|p| self.ref_players(r, s).contains(&p))
                    }) =>
            {
                out.push(object(*obj));
            }
            // [CR 702.140d]
            (When::Mutates { what }, Event::Merge { onto, .. }) if is(*onto, what) => {
                out.push(object(*onto));
            }
            (When::Transforms { what }, Event::Transform { obj }) if is(*obj, what) => {
                out.push(object(*obj));
            }
            // [CR 702.24a]
            (When::UpkeepPaid { what, paid }, Event::UpkeepPaid { obj, player, spent })
                if is(*obj, what) && spent.is_some() == *paid =>
            {
                let mana = spent.clone().unwrap_or_default();
                out.push(Cause { player: Some(*player), mana, ..object(*obj) });
            }
            // Once, however many instructions added mana. [CR 106.12a, 603.2c]
            (
                When::TappedForMana { what, kind, chosen },
                Event::TappedForMana { player, obj, kinds, otherwise: false, .. },
            ) if is(*obj, what)
                && kind.is_none_or(|k| kinds.contains(&k))
                && chosen.as_ref().is_none_or(|slot| self.is_of_chosen(slot, kinds, s)) =>
            {
                let mana = kinds.clone();
                out.push(Cause { player: Some(*player), mana, ..object(*obj) });
            }
            // [CR 605.1b]
            (
                When::AddsMana { who, what, kind, chosen, ability: only },
                Event::TappedForMana { player, obj, kinds, ability, .. },
            ) if is(*obj, what)
                && (*ability || !only)
                && self.ref_players(who, s).contains(player)
                && kind.is_none_or(|k| kinds.contains(&k))
                && chosen.as_ref().is_none_or(|slot| self.is_of_chosen(slot, kinds, s)) =>
            {
                let mana = kinds.clone();
                out.push(Cause { player: Some(*player), mana, ..object(*obj) });
            }
            // [CR 305.1, 601.1a]
            (
                When::PlaysLand { who, what, from },
                Event::Move(Move { obj, cause: MoveCause::PlayLand, became: Some(id), .. }),
            ) => {
                let player = self.obj(*id).controller;
                let place = from.is_empty() || from.contains(&self.obj(*obj).zone);
                if place
                    && is(*id, what)
                    && player.is_some_and(|p| self.ref_players(who, s).contains(&p))
                {
                    out.push(Cause { player, ..object(*id) });
                }
            }
            // [CR 506.5, 506.6, 508.1m, 508.2a, 508.3, 508.3a, 508.3c]
            (
                When::Attacks { what, whom, alone, first, with: others },
                Event::Attack { attackers, .. },
            ) => {
                for (o, target) in attackers.iter().filter(|(o, _)| is(*o, what)) {
                    let with = |(_, t): &&(ObjId, Entity)| whom.is_empty() || t == target;
                    let times = self.turn.attacked.iter().filter(|a| a.obj == *o).count();
                    if (whom.is_empty() || self.has_qualities(*target, whom, s))
                        && (!alone || attackers.iter().filter(with).count() == 1)
                        && (!first || times == 1)
                        && (others.is_empty()
                            || attackers.iter().any(|(x, _)| x != o && is(*x, others)))
                    {
                        let (player, other) = (self.defended_by(*target), Some(*target));
                        out.push(Cause { player, other, ..object(*o) });
                    }
                }
            }
            // [CR 508.3b, 508.3d, 508.3e]
            (
                When::AttacksWith { who, what, whom, least, power },
                Event::Attack { attackers, .. },
            ) => {
                // Each attacking player attacks with their own creatures. [CR 805.10c]
                let who = self.ref_players(who, s);
                for active in self.active_players().into_iter().filter(|p| who.contains(p)) {
                    let by = |o| self.obj(o).controller == Some(active);
                    let all = attackers.iter().filter(|(o, _)| is(*o, what) && by(*o));
                    let mut groups: Vec<(Option<Entity>, Vec<ObjId>)> = vec![];
                    for (o, target) in all {
                        if !whom.is_empty() && !self.has_qualities(*target, whom, s) {
                            continue;
                        }
                        let key = (!whom.is_empty()).then_some(*target);
                        match groups.iter_mut().find(|g| g.0 == key) {
                            Some((_, objects)) => objects.push(*o),
                            None => groups.push((key, vec![*o])),
                        }
                    }
                    for (other, objects) in groups {
                        let sum =
                            || objects.iter().filter_map(|o| self.chars(*o).power).capped_sum();
                        if objects.len() >= *least as usize && power.is_none_or(|n| sum() >= n) {
                            let (player, amount) = (Some(active), objects.len() as i32);
                            out.push(Cause { objects, player, other, amount, ..Cause::default() });
                        }
                    }
                }
            }
            // That is about how many there are, whatever has happened: see `notice_numbers`.
            (
                When::Blocks { exactly: Some(_), .. }
                | When::BecomesBlocked { exactly: Some(_), .. },
                _,
            ) => {}
            (When::Blocks { what, whom, each, least, alone, .. }, _) => {
                // Those declared, and one that an effect has block. Not what enters the
                // battlefield blocking. [CR 509.1i, 509.3, 509.3a, 509.3b, 509.3e, 509.3f, 509.4]
                let (blocks, before): (Vec<_>, _) = match e {
                    // Which one blocks alone is known once every defending player has declared
                    // blocks. [CR 506.5, 802.4]
                    Event::Block { last: false, .. } if *alone => return out,
                    Event::Block { .. } if *alone => {
                        let all = self.turn.attackers.iter();
                        (all.flat_map(|a| a.blockers.iter().map(|b| (*b, a.obj))).collect(), true)
                    }
                    Event::Block { blocks, .. } => (blocks.clone(), true),
                    Event::Join { obj, joins: Some(Joins::Block { attacker, fresh, .. }) } => {
                        let band = self.band(attacker.expect("it blocks something"));
                        (band.into_iter().map(|a| (*obj, a)).collect(), *fresh)
                    }
                    _ => return out,
                };
                let mut blockers: Vec<_> = blocks.iter().map(|x| x.0).collect();
                blockers.sort();
                blockers.dedup();
                if *alone && (blockers.len() != 1 || !matches!(e, Event::Block { .. })) {
                    return out;
                }
                for b in blockers.into_iter().filter(|b| is(*b, what)) {
                    let new = blocks.iter().filter(|x| x.0 == b).map(|x| x.1);
                    // As for "becomes blocked" below. [CR 801.7]
                    let any = !each && whom.is_empty() && *least == 1;
                    let new: Vec<_> = new.filter(|a| any || is(*a, whom)).collect();
                    if *each {
                        let one = |a: ObjId| Cause { other: Some(a.into()), ..object(b) };
                        out.extend(new.into_iter().map(one));
                        continue;
                    }
                    let now = self.turn.attackers.iter().filter(|a| a.blockers.contains(&b));
                    let now = now.filter(|a| any || is(a.obj, whom)).count();
                    if reaches(*least, now, new.len(), before) {
                        out.push(Cause { amount: now as i32, ..object(b) });
                    }
                }
            }
            (When::BecomesBlocked { what, by, each, least, .. }, _) => {
                // [CR 509.3c, 509.3d, 509.3e]
                let (blocks, before): (Vec<_>, _) = match e {
                    Event::Block { blocks, .. } => (blocks.clone(), true),
                    Event::BecomeBlocked { obj } => {
                        if !each && by.is_empty() && *least == 1 && is(*obj, what) {
                            out.push(object(*obj));
                        }
                        return out;
                    }
                    Event::Move(Move { became: Some(b), joins: Some(j), .. })
                    | Event::CreateToken { became: Some(b), joins: Some(j), .. }
                    | Event::Join { obj: b, joins: Some(j) } => match j {
                        Joins::Block { attacker: Some(a), unblocked, .. } => {
                            let band = self.band(*a);
                            (band.into_iter().map(|a| (*b, a)).collect(), *unblocked)
                        }
                        _ => return out,
                    },
                    _ => return out,
                };
                // If it says nothing about the blockers, they can be out of range. [CR 801.7]
                let any = !each && by.is_empty() && *least == 1;
                for a in self.turn.attackers.iter().filter(|a| is(a.obj, what)) {
                    let new = blocks.iter().filter(|x| x.1 == a.obj).map(|x| x.0);
                    let new: Vec<_> = new.filter(|b| any || is(*b, by)).collect();
                    if *each {
                        let one = |b: ObjId| Cause { other: Some(b.into()), ..object(a.obj) };
                        out.extend(new.into_iter().map(one));
                        continue;
                    }
                    let now = a.blockers.iter().filter(|b| any || is(**b, by)).count();
                    if reaches(*least, now, new.len(), before) {
                        out.push(Cause { amount: now as i32, ..object(a.obj) });
                    }
                }
            }
            // [CR 508.3f, 509.3g]
            (When::Unblocked { what }, Event::Block { by, .. }) => {
                let of =
                    |a: &&Attacker| a.blocked == Some(false) && self.same_side(a.defender, *by);
                let free = self.turn.attackers.iter().filter(of);
                for a in free.filter(|a| is(a.obj, what)) {
                    let (player, other) = (Some(a.defender), a.target);
                    out.push(Cause { player, other, ..object(a.obj) });
                }
            }
            (
                When::Damage { source, to, combat_only, combat: asked },
                Event::Damage { source: by, target, amount, combat },
            ) => {
                // What it doesn't mention can be out of range. [CR 801.7]
                if (*combat || !combat_only)
                    && asked.is_none_or(|c| c == *combat)
                    && self.is_source_like(*by, source, s)
                    && (to.is_empty() || self.has_qualities(*target, to, s))
                {
                    out.push(Cause {
                        player: target.player(),
                        other: Some(*target),
                        amount: *amount as i32,
                        ..object(*by)
                    });
                }
            }
            (When::Excess { what, combat }, Event::Excess { obj, amount, combat: now }) => {
                if is(*obj, what) && combat.is_none_or(|c| c == *now) {
                    out.push(Cause { amount: *amount as i32, ..object(*obj) });
                }
            }
            (When::Prevented { to }, Event::Prevented { target, .. }) => {
                let Event::Prevented { by, .. } = e else { return out };
                // Once for what one effect prevents at the same time. [CR 615.13]
                let same = |x: &&Event| {
                    matches!(x, Event::Prevented { target: t, by: b, .. }
                        if t == target && b == by)
                };
                let all: Vec<_> = batch.iter().filter(same).collect();
                if self.has_qualities(*target, to, s) && std::ptr::eq(all[0], e) {
                    let of = |x: &&Event| match x {
                        Event::Prevented { source, amount, .. } => (*source, *amount as i32),
                        _ => unreachable!(),
                    };
                    let (objects, amounts): (Vec<_>, Vec<_>) = all.iter().map(of).unzip();
                    let (player, other) = (target.player(), Some(*target));
                    let amount = amounts.into_iter().capped_sum();
                    out.push(Cause { objects, player, other, amount, ..Cause::default() });
                }
            }
            (When::LosesLife { paid: true, .. }, Event::LoseLife { paid: false, .. }) => {}
            (When::GainsLife { by: Some(by), .. }, Event::GainLife { .. })
                if !self.at_work().is_some_and(|w| w.0.is_some_and(|o| is(o, by))) => {}
            (When::GainsLife { who, .. }, Event::GainLife { player, amount, .. })
            | (When::LosesLife { who, .. }, Event::LoseLife { player, amount, .. }) => {
                if self.ref_players(who, s).contains(player) {
                    let amount = *amount as i32;
                    out.push(Cause { player: Some(*player), amount, ..Cause::default() });
                }
            }
            (When::Draws { who, what, .. }, Event::Move(m)) if !what.is_empty() => {
                let card = m.became.filter(|o| m.cause == MoveCause::Draw && is(*o, what));
                let owner = self.obj(m.obj).owner;
                if card.is_some() && self.ref_players(who, s).contains(&owner) {
                    let objects = card.into_iter().collect();
                    out.push(Cause { objects, player: Some(owner), ..Cause::default() });
                }
            }
            (When::Draws { who, but_first, only_first, what }, Event::Draw { player })
                if what.is_empty() =>
            {
                // It has been counted already.
                let first = self.turn.step == Step::Draw
                    && self.is_active(*player)
                    && self.player(*player).drawn_in_step == 1;
                let asked = !(*but_first && first || *only_first && !first);
                if asked && self.ref_players(who, s).contains(player) {
                    out.push(Cause { player: Some(*player), ..Cause::default() });
                }
            }
            // Heads or tails is neither won nor lost. [CR 705.2]
            (When::Flips { who, won: asked }, Event::Coin { player, won, called }) => {
                let fits = asked.is_none_or(|a| *called && a == *won);
                if fits && self.ref_players(who, s).contains(player) {
                    out.push(Cause { player: Some(*player), ..Cause::default() });
                }
            }
            // [CR 706.2]
            (
                When::Rolls { who, result: asked, highest, natural: shown },
                Event::Die { player, result, natural, sides },
            ) => {
                let fits = asked.is_none_or(|a| a == *result)
                    && (!highest || natural == sides)
                    && shown.is_none_or(|n| n == *natural);
                if fits && self.ref_players(who, s).contains(player) {
                    let amount = *result;
                    out.push(Cause { player: Some(*player), amount, ..Cause::default() });
                }
            }
            // It has no numerical result. [CR 706.7, 901.9d]
            (
                When::Rolls { who, result: None, highest: false, natural: None },
                Event::PlanarDie { player, .. },
            ) if self.ref_players(who, s).contains(player) => {
                out.push(Cause { player: Some(*player), ..Cause::default() });
            }
            (When::RollsPlanarDie { who, face: asked }, Event::PlanarDie { player, face, .. })
                if asked.is_none_or(|a| a == *face)
                    && self.ref_players(who, s).contains(player) =>
            {
                out.push(Cause { player: Some(*player), ..Cause::default() });
            }
            (When::PutsSticker { who, kind, on }, Event::PutSticker { obj, sticker, by, .. }) => {
                let what = self.player(*by).stickers[*sticker].what.kind();
                let fits = kind.is_none_or(|k| k == what) && is(*obj, on);
                if fits && self.ref_players(who, s).contains(by) {
                    out.push(Cause { player: Some(*by), ..object(*obj) });
                }
            }
            // [CR 700.14]
            (When::Expends { who, n }, Event::Expend { player, before, now })
                if before < n && n <= now && self.ref_players(who, s).contains(player) =>
            {
                out.push(Cause { player: Some(*player), ..Cause::default() });
            }
            // [CR 603.12a]
            (When::PlaysThisWay { who }, Event::UsePermission { player, source, .. })
                if *source == s.source && self.ref_players(who, s).contains(player) =>
            {
                out.push(Cause { player: Some(*player), ..Cause::default() });
            }
            // [CR 701.24a, 701.24e]
            (When::Shuffles { who, own }, Event::Shuffle { player, by, .. }) => {
                if self.ref_players(who, s).contains(player) && (!own || *by == Some(*player)) {
                    out.push(Cause { player: Some(*player), ..Cause::default() });
                }
            }
            (When::Searches { who }, Event::Search { player, whose, zones, .. }) => {
                let own = player == whose && zones.contains(&Zone::Library);
                if own && self.ref_players(who, s).contains(player) {
                    out.push(Cause { player: Some(*player), ..Cause::default() });
                }
            }
            (When::PhasesOut { what }, Event::PhaseOut { obj, .. })
            | (When::PhasesIn { what }, Event::PhaseIn { obj, .. })
                if is(*obj, what) =>
            {
                out.push(object(*obj));
            }
            (When::Tapped { what, by }, Event::Tap { obj, by: who })
                if is(*obj, what)
                    && by.as_ref().is_none_or(|r| {
                        who.is_some_and(|p| self.ref_players(r, s).contains(&p))
                    }) =>
            {
                out.push(Cause { player: *who, ..object(*obj) });
            }
            (When::Untapped { what }, Event::Untap { obj }) if is(*obj, what) => {
                out.push(object(*obj));
            }
            _ => {}
        }
        out
    }

    /// State triggers. Not again while one is waiting or on the stack. [CR 603.8]
    fn notice_states(&mut self, sources: &[ObjId], before: &Before) {
        for &source in sources {
            let waits = |(_, a): (usize, &Arc<Triggered>)| {
                matches!(a.when, When::State(_) | When::StateOf(_))
            };
            if !self.chars(source).triggered().any(waits) {
                continue;
            }
            let chars = self.chars_arc(source);
            let which = |i| chars.ability_id(i);
            for (index, a) in chars.triggered() {
                let o = self.obj(source);
                if !o.works_in(a.zone) {
                    continue;
                }
                let controller = o.controller.unwrap_or(o.owner);
                let s = Scope::new(source, controller).given(which(index));
                // Each of these states for itself.
                let states: Vec<Vec<ObjId>> = match &a.when {
                    When::State(condition) if self.holds(condition, &s) => vec![vec![]],
                    When::StateOf(what) => {
                        let all = self.find(what, &s).into_iter();
                        all.filter_map(Entity::object).map(|o| vec![o]).collect()
                    }
                    _ => continue,
                };
                let same = |x: &StackAbility, c: Option<&Cause>, of: &[ObjId]| {
                    x.source == source
                        && x.index == Some(which(index))
                        && c.map_or(&[][..], |c| &c.objects) == of
                };
                let there = |of: &Vec<ObjId>| {
                    let on_stack = self.stack.iter().map(|o| self.obj(*o)).any(|o| match &o.kind {
                        ObjKind::Ability(x) => {
                            same(x, o.announced.as_ref().and_then(|a| a.cause.as_ref()), of)
                        }
                        _ => false,
                    });
                    on_stack || self.triggered.iter().any(|p| same(&p.ability, Some(&p.cause), of))
                };
                let new: Vec<_> = states.into_iter().filter(|of| !there(of)).collect();
                for objects in new {
                    let ability = StackAbility::triggered(source, a, Some(which(index)));
                    let cause = Cause { objects, ..Cause::default() };
                    let p = Pending::new(controller, ability, cause);
                    // [CR 603.2d]
                    for _ in 0..=self.additional_times(&[], &p, &[], before, false) {
                        let id = self.new_id();
                        self.triggered.push(Pending { id, ..p.clone() });
                    }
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
        // Those of turns to come, too.
        let waiting = || self.delayed.iter().chain(self.turn.extra.iter().flat_map(|t| &t.with));
        waiting().for_each(|d| slots(&d.slots));
        self.objects.iter().flat_map(|o| o.linked.values()).for_each(|l| slots(&l.things));
        for o in self.objects.iter() {
            o.announced.iter().for_each(|a| slots(&a.slots));
        }
        // What a spell that has left had targeted, if a copy of it is still to be made.
        let gone = self.objects.iter().filter(|o| o.departed.is_some());
        let parts = gone.flat_map(|o| &o.announced).flat_map(|a| &a.parts);
        out.extend(parts.flat_map(|p| p.targets.iter().flatten()).filter_map(|e| e.object()));
        out.extend(self.objects.iter().filter_map(|o| o.tied));
        // What a permanent was before several cards became one. [CR 713.5c]
        out.extend(self.objects.iter().flat_map(|o| self.parts(o)).map(|p| p.was));
        for p in &self.triggered {
            out.push(p.ability.source);
            for c in p.or.iter().chain([&p.cause]) {
                out.extend(&c.objects);
                out.extend(c.other.and_then(Entity::object));
            }
        }
        out.extend(waiting().map(|d| d.source));
        let away = self.turns_away().map(|(_, a)| &a.turn);
        let turns = std::iter::once(&self.turn).chain(away);
        let postponed = turns.flat_map(|t| &t.postponed).map(|(_, a)| &a.scope);
        let lasting = self.lasting.iter().chain(self.turn.extra.iter().flat_map(|t| &t.rules));
        for s in lasting.map(|e| &e.scope).chain(postponed) {
            out.push(s.source);
            let all = s.targets.iter().chain(s.slots.values()).flatten();
            out.extend(all.filter_map(|e| e.object()).chain(s.cause.objects.iter().copied()));
        }
        // What players had when they left. [CR 800.4i]
        out.extend(self.players.iter().filter_map(|p| p.left.as_ref()).flat_map(|l| &l.had));
        // An effect can find what something became. [CR 400.7]
        let mut i = 0;
        while let Some(o) = out.get(i) {
            let gone = self.objects.get(*o).and_then(|o| o.departed.as_ref());
            let became = gone.into_iter().flat_map(|d| d.became.iter().chain(&d.also));
            let new: Vec<_> = became.filter(|o| !out.contains(o)).copied().collect();
            out.extend(new);
            i += 1;
        }
        out
    }
}
