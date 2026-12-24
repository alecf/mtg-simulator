//! Permanents represented by more than one card: melded ones (CR 713, 701.42).

use std::sync::Arc;

use serde::{Deserialize, Serialize};

use crate::{
    card::Other,
    event::{Event, Move},
    state::{Game, ObjKind, Object, Zone},
    types::{ObjId, PlayerId},
    view::Chars,
};

/// What a permanent that several cards represent is, and which cards those are. [CR 713.5c]
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
pub struct Merged {
    pub chars: Arc<Chars>,
    pub parts: Vec<Part>,
}
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
pub struct Part {
    /// What it was before, which stands for it when its owner arranges the parts.
    pub was: ObjId,
    pub kind: ObjKind,
}

impl Move {
    /// All that it became: several objects if it was represented by several cards.
    /// [CR 713.8, 713.8c]
    pub(crate) fn all_new(&self) -> impl Iterator<Item = ObjId> {
        self.became.into_iter().chain(self.also.iter().copied())
    }
}

impl Game {
    /// Whether it is a meld card, or represented by meld cards. [CR 713.1]
    pub(crate) fn is_meld_card(&self, kind: &ObjKind) -> bool {
        match kind {
            ObjKind::Card(c) => {
                matches!(self.card(*c).def.other.as_deref(), Some(Other::Meld { .. }))
            }
            ObjKind::Merged(m) => m.parts.iter().any(|p| self.is_meld_card(&p.kind)),
            _ => false,
        }
    }
    /// What two objects are together: nothing, unless they are the two cards of a meld pair.
    /// [CR 701.42b, 713.1a]
    pub(crate) fn melded(&self, a: ObjId, b: ObjId) -> Option<Merged> {
        let half = |o: ObjId| {
            let kind = self.present(o)?.kind.clone();
            let ObjKind::Card(c) = kind else { return None };
            let def = &self.card(c).def;
            let Some(Other::Meld { with, into }) = def.other.as_deref() else { return None };
            Some((def.name.clone(), with.clone(), into.clone(), Part { was: o, kind }))
        };
        let ((a, with_a, into_a, first), (b, with_b, into_b, second)) = (half(a)?, half(b)?);
        let into = into_a.or(into_b).filter(|_| a == with_b && b == with_a)?;
        Some(Merged { chars: Arc::new(Chars::of_card(&into)), parts: vec![first, second] })
    }
    /// The cards that represent it, if there are several.
    pub(crate) fn parts<'a>(&self, o: &'a Object) -> &'a [Part] {
        match &o.kind {
            ObjKind::Merged(m) => &m.parts,
            _ => &[],
        }
    }
    /// What stands for this in a choice of an order: itself, or each of the cards.
    pub(crate) fn each_part(&self, obj: ObjId) -> Vec<ObjId> {
        match self.parts(self.obj(obj)) {
            [] => vec![obj],
            parts => parts.iter().map(|p| p.was).collect(),
        }
    }
    /// The permanents whose owners arrange the cards apart from what else is put into a graveyard.
    /// [CR 713.8a, 713.8b]
    pub(crate) fn to_arrange(&self, events: &[Event]) -> Vec<(PlayerId, Vec<ObjId>)> {
        let mut out = vec![];
        for e in events {
            let Event::Move(m) = e else { continue };
            let asks = match m.to {
                Zone::Library => !m.random,
                Zone::Exile => self.config.ask_timestamp_order,
                _ => false,
            };
            if asks && let parts @ [_, _, ..] = &self.each_part(m.obj)[..] {
                let o = self.obj(m.obj);
                // Whoever exiles it. As a cost, that is who controls it.
                let by = m.by.or(o.controller).filter(|_| m.to == Zone::Exile);
                out.push((by.unwrap_or(o.owner), parts.to_vec()));
            }
        }
        out
    }
    /// The parts leave in this order. They all do so in one event, so what replaces it applies to
    /// all of them. [CR 713.8d]
    pub(crate) fn arrange_parts(&self, events: &mut [Event], chosen: &[ObjId]) {
        for e in events {
            let Event::Move(m) = e else { continue };
            let parts = self.each_part(m.obj);
            if parts.len() > 1 && parts.iter().all(|p| chosen.contains(p)) {
                m.order = chosen.iter().filter(|o| parts.contains(o)).copied().collect();
            }
        }
    }
    /// Cards of a melded permanent need not lie next to each other in a graveyard.
    /// [CR 404.3, 713.8a]
    pub(crate) fn interleave(&mut self, chosen: &[ObjId]) {
        let mut new = vec![];
        for old in chosen {
            let moved = self.committed.iter().find_map(|e| match e {
                Event::Move(m) if m.to != Zone::Graveyard => None,
                Event::Move(m) if m.obj == *old => m.became,
                Event::Move(m) => {
                    let kind = &self.parts(self.obj(m.obj)).iter().find(|p| p.was == *old)?.kind;
                    m.all_new().find(|o| self.obj(*o).kind == *kind)
                }
                _ => None,
            });
            new.extend(moved);
        }
        let Some(owner) = new.first().map(|o| self.obj(*o).owner) else { return };
        let mut next = new.iter();
        for slot in self.zone_mut(Zone::Graveyard, owner) {
            if new.contains(slot) {
                *slot = *next.next().expect("each of them is there once");
            }
        }
    }
}
