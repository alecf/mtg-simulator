//! What hardly more than one card asks of the game.

use crate::{
    actions::Act,
    card::Ability,
    event::{Event, Move},
    state::{Game, ObjKind, Zone},
    types::PlayerId,
};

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
}
