//! What has happened: every event of this turn and of the one before it, with the objects that it
//! was about as they were then. Cards ask about it in the words of triggers: whatever an ability
//! can trigger on, something can look back at. [CR 608.2i]

use std::{collections::BTreeMap, sync::Arc};

use serde::{Deserialize, Deserializer, Serialize};

use crate::{
    card::{During, Filter, Party, Total, When},
    eval::Scope,
    event::Event,
    state::{Attacker, Cause, Game, Object, Step},
    types::{CardType, Entity, ObjId, PlayerId},
};

/// Events that happened at the same time.
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
pub struct Past {
    pub(crate) events: Vec<Event>,
    /// What they were about, as it was directly afterwards; what left, as it last was.
    pub(crate) objects: Vec<Arc<Object>>,
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub(crate) attackers: Vec<Attacker>,
}

/// What a player had as the turn began.
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
pub struct Dawn {
    life: i32,
    hand: u32,
    untapped_lands: u32,
}

impl Dawn {
    pub(crate) fn total(&self, what: Total) -> i32 {
        match what {
            Total::Life => self.life,
            Total::Hand => self.hand as i32,
            Total::UntappedLands => self.untapped_lands as i32,
        }
    }
}

impl Event {
    /// Whether nothing can ever ask about it: it is only how something is done, or what leads to
    /// other events that say what happened. Whatever is new is remembered unless it is added here.
    fn is_bookkeeping(&self) -> bool {
        matches!(
            self,
            Event::ShuffleDeck { .. }
                | Event::Reveal { .. }
                | Event::EndEffect { .. }
                | Event::AddMana { .. }
                | Event::SpendMana { .. }
                | Event::EmptyMana { .. }
                | Event::DrawCards { .. }
                | Event::Assigns { .. }
                | Event::SeeDrawn { .. }
                | Event::CreateTokens { .. }
                | Event::Find { .. }
                | Event::UsePermission { .. }
                | Event::Do { .. }
                | Event::PutOnStack { .. }
                | Event::Link { .. }
                | Event::Arrange { .. }
                | Event::ReverseTurnOrder
                | Event::Cease { .. }
                | Event::Voted { .. }
                | Event::Used { .. }
                | Event::CreateDelayed(_)
                | Event::CreateReturn(_)
                | Event::MarkDamage { .. }
                | Event::HealDamage { .. }
                | Event::UseShield { .. }
                | Event::CleanupEffects
                | Event::CombatEnds
                | Event::Lasting(_)
        )
    }
    /// The objects that it is about.
    fn involves(&self, out: &mut Vec<ObjId>) {
        let entity = |e: &Entity| e.object();
        match self {
            Event::Move(m) => {
                out.push(m.obj);
                out.extend(m.all_new());
            }
            Event::CreateToken { became, .. }
            | Event::EnterDungeon { became, .. }
            | Event::CopyCard { became, .. }
            | Event::CopyNamedCard { became, .. } => out.extend(became),
            Event::TurnFaceUp { obj, .. }
            | Event::TurnFaceDown { obj, .. }
            | Event::Transform { obj }
            | Event::ControlChanged { obj, .. }
            | Event::PutSticker { obj, .. }
            | Event::Tap { obj, .. }
            | Event::Untap { obj }
            | Event::TappedForMana { obj, .. }
            | Event::Flip { obj }
            | Event::Door { obj, .. }
            | Event::Level { obj, .. }
            | Event::Prepare { obj, .. }
            | Event::Counter { obj, .. }
            | Event::PhaseOut { obj, .. }
            | Event::PhaseIn { obj, .. }
            | Event::Regenerated { obj }
            | Event::Destroy { obj, .. }
            | Event::Excess { obj, .. }
            | Event::BecomeBlocked { obj }
            | Event::Join { obj, .. }
            | Event::EnterRoom { dungeon: obj, .. }
            | Event::CompleteDungeon { dungeon: obj, .. }
            | Event::Activated { source: obj, .. }
            | Event::SpellCast { spell: obj } => out.push(*obj),
            Event::Merge { spell, onto, .. } => out.extend([spell, onto]),
            Event::Damage { source, target, .. } | Event::Prevented { source, target, .. } => {
                out.push(*source);
                out.extend(entity(target));
            }
            Event::PutCounters { on, .. } | Event::RemoveCounters { from: on, .. } => {
                out.extend(entity(on))
            }
            Event::Attach { obj, to, from } => {
                out.push(*obj);
                out.extend(entity(to).into_iter().chain(from.as_ref().and_then(entity)));
            }
            Event::Unattach { obj, from } => {
                out.push(*obj);
                out.extend(from.as_ref().and_then(entity));
            }
            Event::Did { what, to, .. } => out.extend(what.iter().chain(to)),
            Event::Announce { obj, targets, .. } => {
                out.push(*obj);
                out.extend(targets.iter().filter_map(entity));
            }
            Event::Leave { gone, .. } => out.extend(gone),
            Event::Attack { attackers, .. } => {
                for (o, target) in attackers {
                    out.push(*o);
                    out.extend(entity(target));
                }
            }
            Event::Block { blocks, .. } => out.extend(blocks.iter().flat_map(|(b, a)| [b, a])),
            _ => {}
        }
    }
}

impl When {
    /// Whether it can be asked of the past. What counts how often something has happened by then,
    /// or isn't about an event, can't.
    fn can_be_past(&self) -> bool {
        match self {
            When::AnyOf(v) => v.iter().all(When::can_be_past),
            When::Attacks { first, .. } | When::Does { first, .. } => !first,
            When::Draws { but_first, only_first, what, .. } => {
                !but_first && !only_first && what.is_empty()
            }
            When::Blocks { exactly, .. } | When::BecomesBlocked { exactly, .. } => {
                exactly.is_none()
            }
            When::Step { .. }
            | When::MainPhase { .. }
            | When::State(_)
            | When::StateOf(_)
            | When::GainsLife { by: Some(_), .. }
            | When::PlaysThisWay { .. }
            | When::Triggers(_)
            | When::TriggersOwn(_)
            | When::FinalChapterTriggers { .. }
            | When::Resolves { .. }
            | When::Voted
            | When::Room { .. }
            | When::UnlocksThis { .. } => false,
            _ => true,
        }
    }
}

/// Refuse what `can_be_past` does, as the card is read.
pub(crate) fn read<'a, D: Deserializer<'a>>(from: D) -> Result<Box<When>, D::Error> {
    let when = Box::<When>::deserialize(from)?;
    if when.can_be_past() {
        return Ok(when);
    }
    Err(serde::de::Error::custom(format!("this can't be asked of the past: {when:?}")))
}

impl Game {
    /// Remember what effects ask about the beginning of a turn, whether or not anything is there
    /// yet that asks. [CR 608.2i]
    pub(crate) fn remember_dawn(&mut self) {
        let untapped = |o: &ObjId| !self.obj(*o).tapped;
        let then: Vec<_> = self.battlefield.iter().copied().filter(untapped).collect();
        let mut dawn: Vec<_> = self
            .players
            .iter()
            .map(|p| Dawn { life: p.life, hand: self.hand_size(p) as u32, untapped_lands: 0 })
            .collect();
        for o in then.iter().filter(|o| self.chars(**o).is(CardType::Land)) {
            if let Some(p) = self.obj(*o).controller {
                dawn[p.index()].untapped_lands += 1;
            }
        }
        self.turn.dawn = dawn;
        self.turn.untapped_then = then;
    }
    /// Remember these events before anything else sees what they have led to, so that what asks
    /// about them as it applies is right. The objects are still as they are. [CR 611.3a]
    pub(crate) fn begin_past(&mut self, events: &[Event]) {
        let events: Vec<_> = events.iter().filter(|e| !e.is_bookkeeping()).cloned().collect();
        self.turn.past.push(Arc::new(Past { events, objects: vec![], attackers: vec![] }));
    }
    /// The same batch once everything is settled, with what else happened after the first `known`.
    pub(crate) fn settle_past(&mut self, events: &[Event], known: usize) {
        let Some(mut past) = self.turn.past.pop() else { return };
        let more = events[known..].iter().filter(|e| !e.is_bookkeeping());
        let it = Arc::make_mut(&mut past);
        it.events.extend(more.cloned());
        if it.events.is_empty() {
            return;
        }
        let mut about = vec![];
        it.events.iter().for_each(|e| e.involves(&mut about));
        about.sort();
        about.dedup();
        it.objects = about.into_iter().filter_map(|o| self.objects.shared(o)).collect();
        it.attackers = self.turn.attackers.clone();
        self.turn.past.push(past);
    }

    /// The game with everything that a batch was about as it was then.
    fn back_then(&self, past: &Past) -> Game {
        let mut g = self.clone();
        for o in &past.objects {
            g.objects.restore(o.clone());
        }
        g.turn.attackers = past.attackers.clone();
        g
    }

    /// How often this player has ventured into the dungeon this turn. [CR 701.49a, 701.49b, 701.49c]
    pub(crate) fn times_ventured(&self, p: PlayerId) -> usize {
        let by = |e: &&Event| {
            matches!(e, Event::EnterDungeon { player, .. } | Event::EnterRoom { player, .. }
                if *player == p)
        };
        self.turn.past.iter().map(|x| x.events.iter().filter(by).count()).sum()
    }
    /// Whether this player has activated an ability this turn that targeted something like this, as
    /// it was then. [CR 602.2b]
    pub(crate) fn has_aimed_at(&self, p: PlayerId, what: &[Filter], s: &Scope) -> bool {
        let all =
            || self.turn.past.iter().flat_map(|past| past.events.iter().map(move |e| (past, e)));
        // Not the one that is being activated.
        let done: Vec<_> = all()
            .filter_map(|(_, e)| match e {
                Event::Activated { player, on_stack, .. } if *player == p => *on_stack,
                _ => None,
            })
            .collect();
        all().any(|(past, e)| match e {
            Event::Announce { obj, targets, .. } if !targets.is_empty() && done.contains(obj) => {
                let then = self.back_then(past);
                targets.iter().any(|t| then.has_qualities(*t, what, s))
            }
            _ => false,
        })
    }
    /// Whether this player attacked one of these during their own last turn. [CR 508.6]
    pub(crate) fn attacked_last_turn(&self, p: PlayerId, whom: &[PlayerId]) -> bool {
        // [CR 805.2, 805.4]
        let turn = self.turn.past_of.iter().rfind(|(q, _)| *q == self.primary(p));
        turn.is_some_and(|(_, past)| {
            past.iter().any(|then| {
                let by = |id: ObjId| {
                    let as_it_was = then.objects.iter().find(|o| o.id == id).map(|o| &**o);
                    as_it_was.or_else(|| self.object(id)).and_then(|o| o.controller)
                };
                then.events.iter().any(|e| match e {
                    Event::Attack { attackers, .. } => attackers.iter().any(|(id, at)| {
                        at.player().is_some_and(|q| whom.contains(&q)) && by(*id) == Some(p)
                    }),
                    _ => false,
                })
            })
        })
    }

    /// Each time that this happened, as it would have been for an ability that triggers on it.
    /// [CR 608.2i]
    fn times(&self, when: &When, during: &During, s: &Scope) -> Vec<(Cause, &Past)> {
        let (now, of) = (&self.turn.past, &self.turn.past_of);
        let whose = self.primary(s.you); // [CR 805.2, 805.4]
        let all: Vec<&Arc<Past>> = match during {
            During::LastTurnOf(r) => {
                let whose: Vec<_> =
                    self.ref_players(r, s).into_iter().map(|p| self.primary(p)).collect();
                let theirs = of.iter().rfind(|(p, _)| whose.contains(p));
                theirs.map_or(vec![], |(_, past)| past.iter().collect())
            }
            During::LastTurn => self.turn.past_before.iter().collect(),
            During::Turn => now.iter().collect(),
            During::YourLastTurn => {
                let mine = of.iter().rfind(|(p, _)| *p == whose);
                mine.map_or(vec![], |(_, past)| past.iter().collect())
            }
            During::SinceYourLastTurn => {
                let from = of.iter().rposition(|(p, _)| *p == whose).map_or(0, |i| i + 1);
                of[from..].iter().flat_map(|(_, past)| past.iter()).chain(now.iter()).collect()
            }
            During::Earlier => {
                now.split_last().map_or(vec![], |(_, before)| before.iter().collect())
            }
            During::Combat => {
                let begins =
                    |e: &Event| matches!(e, Event::StepBegins { step: Step::BeginCombat, .. });
                let from = now.iter().rposition(|p| p.events.iter().any(begins));
                now[from.unwrap_or(now.len())..].iter().collect()
            }
        };
        let mut out = vec![];
        for past in all {
            let parts = when.parts().iter().filter(|w| w.could_be_one_of(&past.events));
            let parts: Vec<_> = parts.collect();
            if parts.is_empty() {
                continue;
            }
            // Nothing has changed since if that isn't settled yet.
            let then = (!past.objects.is_empty()).then(|| self.back_then(past));
            let then = then.as_ref().unwrap_or(self);
            for e in &past.events {
                // Once, even if it is several of these.
                let causes = parts.iter().map(|w| then.causes(w, e, &past.events, s));
                let first = causes.into_iter().find(|c| !c.is_empty());
                out.extend(first.into_iter().flatten().map(|c| (c, &**past)));
            }
        }
        out
    }
    /// This number of all that it happened to, as they were then.
    pub(crate) fn total_of(
        &self,
        stat: crate::card::Stat,
        (when, during): (&When, &During),
        s: &Scope,
    ) -> i32 {
        let all = self.times(when, during, s);
        let one = |(c, past): &(Cause, &Past)| {
            let then = self.back_then(past);
            let objects = c.objects.iter().map(|o| (*o).into()).collect();
            then.stats_of(stat, objects).sum::<i32>()
        };
        all.iter().map(one).fold(0, i32::saturating_add)
    }
    /// Who or what had this part in it the last time. [CR 608.2i]
    pub(crate) fn latest(&self, when: &When, during: &During, to: Party, s: &Scope) -> Vec<Entity> {
        let all = self.times(when, during, s);
        let Some((c, _)) = all.last() else { return vec![] };
        match to {
            Party::It => c.objects.iter().map(|o| (*o).into()).collect(),
            Party::Player => c.player.map(Entity::Player).into_iter().collect(),
            Party::Other => c.other.into_iter().collect(),
        }
    }
    pub(crate) fn times_happened(&self, when: &When, during: &During, s: &Scope) -> i32 {
        self.times(when, during, s).len() as i32
    }
    pub(crate) fn different_ones(&self, when: &When, during: &During, s: &Scope) -> i32 {
        let all = self.times(when, during, s);
        let mut all: Vec<_> = all.iter().flat_map(|(c, _)| c.objects.iter().copied()).collect();
        all.sort();
        all.dedup();
        all.len() as i32
    }
    /// What it happened to, each once and in this order.
    pub(crate) fn happened_to(&self, when: &When, during: &During, s: &Scope) -> Vec<Entity> {
        let mut out: Vec<Entity> = vec![];
        for (c, _) in self.times(when, during, s) {
            for o in c.objects {
                if !out.contains(&o.into()) {
                    out.push(o.into());
                }
            }
        }
        out
    }
    /// Who controlled this when that last happened to it this turn.
    pub(crate) fn controller_then(&self, o: ObjId, when: &When, s: &Scope) -> Option<PlayerId> {
        let all = self.times(when, &During::Turn, s);
        let (_, past) = all.iter().rfind(|(c, _)| c.objects.contains(&o))?;
        let then = past.objects.iter().find(|x| x.id == o).map(|x| &**x);
        then.or_else(|| self.object(o))?.controller
    }
    /// `of_one`: only what the one that did the most of it did, and `to_one`: to one other.
    pub(crate) fn amount_happened(
        &self,
        when: &When,
        (during, of_one, to_one): (&During, bool, bool),
        s: &Scope,
    ) -> i32 {
        let all = self.times(when, during, s);
        if !of_one && !to_one {
            return all.iter().map(|(c, _)| c.amount).sum();
        }
        let mut each: BTreeMap<(ObjId, Option<Entity>), i32> = BTreeMap::new();
        for (c, _) in &all {
            let to = c.other.or(c.player.map(Entity::Player)).filter(|_| to_one);
            c.objects.iter().for_each(|o| *each.entry((*o, to)).or_default() += c.amount);
        }
        each.into_values().max().unwrap_or(0)
    }
    /// Whether this is what it happened to. A card that was put somewhere then is still what it
    /// happened to while it is there. [CR 400.7]
    pub(crate) fn it_happened_to(
        &self,
        e: Entity,
        (when, during, to): (&When, &During, Party),
        s: &Scope,
    ) -> bool {
        self.times(when, during, s).iter().any(|(c, past)| match to {
            Party::It => c.objects.iter().any(|o| {
                let became = |x: &Event| {
                    matches!(x, Event::Move(m) if m.obj == *o
                        && m.all_new().any(|new| e == new.into()))
                };
                e == (*o).into() || past.events.iter().any(became)
            }),
            Party::Player => c.player.is_some_and(|p| e == p.into()),
            Party::Other => c.other == Some(e),
        })
    }
}
