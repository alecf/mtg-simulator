//! What hardly more than one card asks of the game.

use crate::{
    actions::Act,
    announce::{covers, every_way, split_cost},
    card::{Ability, Cost, Filter, Ref, Slot, Spending},
    eval::Scope,
    event::{Event, Move},
    state::{Game, Mana, ObjKind, Rider, Zone},
    types::{Flag, ManaType, ObjId, PlayerId},
};
use std::sync::Arc;

/// Under which name it is kept how much mana of this type was noted.
fn of_type(slot: &Slot, kind: ManaType) -> Slot {
    format!("{slot}#{kind:?}").as_str().into()
}

impl Game {
    /// Whatever is resolving has made this player put things into a pile. [CR 700.3]
    pub(crate) fn grouped(&self, player: PlayerId) -> Vec<Event> {
        let what = self.resolving.into_iter().collect();
        vec![Event::Did { act: Act::Pile, player, what, to: None, amount: 1 }]
    }

    /// Have what was there already note the mana value of each card that has just been exiled. One
    /// that is face down has none. [CR 202.3, 406.3a]
    pub(crate) fn note_exiled(&mut self, events: &[Event]) {
        let value = |m: &Move| {
            let cards = m.all_new().filter(|o| matches!(self.obj(*o).kind, ObjKind::Card(_)));
            cards.filter(|o| self.obj(*o).face_down.is_none()).map(|o| self.mana_value(o)).max()
        };
        let exiled = events.iter().filter_map(|e| match e {
            Event::Move(m) if m.to == Zone::Exile => value(m),
            _ => None,
        });
        let Some(most) = exiled.max() else { return };
        let turn = self.turn.number;
        for id in self.battlefield.clone() {
            let before = self.obj(id).arrived < self.clock;
            if before && self.chars(id).abilities.contains(&Ability::NotesExiled) {
                let noted = &mut self.objects.get_mut(id).noted;
                let same_turn = noted.filter(|(t, _)| *t == turn).map_or(0, |(_, n)| n);
                *noted = Some((turn, same_turn.max(most)));
            }
        }
    }

    /// How much of each type that was, for the source of the ability.
    pub(crate) fn note_mana_spent(&self, slot: &Slot, s: &Scope) -> Vec<Event> {
        let note = |kind: &ManaType| Event::Link {
            obj: s.source,
            given: s.given,
            slot: of_type(slot, *kind),
            what: vec![],
            number: Some(self.spent_now().iter().filter(|m| m.kind == *kind).count() as i32),
            word: None,
            anew: true,
            also: false,
        };
        ManaType::ALL.iter().map(note).collect()
    }
    /// The same with the cards that the source knows now, which it may not when the mana is spent.
    /// As one is cast it becomes a new object. [CR 106.6, 400.7]
    fn on_these(&self, on: Spending, s: &Scope) -> Spending {
        let Spending::Cast(mut filters) = on else { return on };
        for f in &mut filters {
            if let Filter::Among(cards) = f {
                let each = self.ref_objects(cards, s).into_iter().map(Ref::Maker);
                let each = each.flat_map(|o| [o.clone(), Ref::Now(Box::new(o))]);
                *cards = Ref::Each(each.collect());
            }
        }
        Spending::Cast(filters)
    }
    /// As much of each type as was noted last.
    pub(crate) fn noted_mana(&self, slot: &Slot, only: &[Spending], s: &Scope) -> Vec<Mana> {
        let links = self.object(s.source).and_then(|o| o.linked.get(&s.given));
        let rider = (!only.is_empty()).then(|| {
            let only = self.settled_spending(only, s).into_iter();
            let only = only.map(|on| self.on_these(on, s)).collect();
            Arc::new(Rider { controller: s.you, only, when_spent: None })
        });
        let of = |kind: &ManaType| {
            let n = links.and_then(|l| l.numbers.get(&of_type(slot, *kind))).copied().unwrap_or(0);
            let one = Mana { rider: rider.clone(), ..self.mana_from(*kind, s.source) };
            vec![one; n.max(0) as usize]
        };
        ManaType::ALL.iter().flat_map(of).collect()
    }

    /// Whether its mana cost could be paid with some of the mana that was spent on {X} for what is
    /// resolving. If more was spent than X, any of it can have been for something else.
    /// [CR 107.3g, 118.6, 202.1a]
    pub(crate) fn is_paid_by_x(&self, card: ObjId) -> bool {
        let Some(cost) = self.chars(card).mana_cost.clone() else { return false };
        let x = self
            .resolving
            .filter(|o| self.present(*o).is_some())
            .map_or(0, |o| self.x_of(o))
            .max(0) as usize;
        let spent: Vec<_> = self.spent_now().iter().map(|m| vec![m.clone()]).collect();
        every_way(vec![Cost::Mana(cost)]).iter().any(|way| {
            let (needs, others) = split_cost(way, 0);
            others.is_empty() && needs.len() <= x && covers(&needs, &spent, &[])
        })
    }
}
