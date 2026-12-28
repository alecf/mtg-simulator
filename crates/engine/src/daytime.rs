//! Day and night, daybound and nightbound. CR 502.2, 702.145, 732.

use crate::{
    card::Keyword,
    event::Event,
    frame::Frame,
    kinds::{Has, Kinds},
    state::Game,
    types::{ObjId, PlayerId, TimeOfDay},
};

impl Game {
    /// Whether it is day or night, if it is either. [CR 732.1]
    pub fn time_of_day(&self) -> Option<TimeOfDay> {
        self.time
    }
    /// It becomes day or night, unless it is already.
    pub(crate) fn becomes(&self, to: TimeOfDay) -> Option<Event> {
        (self.time != Some(to)).then_some(Event::TimeOfDay { to, was: self.time })
    }
    /// The second part of the untap step. For a team that shares its turns, it matters how many
    /// spells any one of its players has cast. [CR 502.2, 502.2a, 732.2, 732.2a, 732.2b, 732.2c]
    pub(crate) fn check_time(&self) -> Option<Event> {
        let before = self.turn.active_before?;
        let by = |p: &PlayerId| self.turn.cast_before.iter().filter(|q| *q == p).count();
        let spells = self.side(before).iter().map(by).max().unwrap_or(0);
        match (self.time?, spells) {
            (TimeOfDay::Day, 0) => self.becomes(TimeOfDay::Night),
            (TimeOfDay::Night, 2..) => self.becomes(TimeOfDay::Day),
            _ => None,
        }
    }
    /// What daybound and nightbound do any time something is so, except where something is said about
    /// how it transforms: `turning_specially`. [CR 702.145c, 702.145d, 702.145f, 702.145g]
    pub(crate) fn day_and_night(&self) -> Vec<Event> {
        let mut all = self.due_to_the_time();
        all.retain(|e| !self.says_how_it_turns(e));
        all
    }
    /// "As this permanent transforms into [this], attach it to a player": somebody chooses while it
    /// does. Not again for what is on its way. [CR 701.27i, 702.145c, 702.145f]
    pub(crate) fn turning_specially(&self) -> Vec<Event> {
        let mut all = self.due_to_the_time();
        all.retain(|e| self.says_how_it_turns(e));
        let on_its_way =
            |e: &Event| self.frames.iter().any(|f| matches!(f, Frame::Events(f) if f.has(e)));
        all.retain(|e| !on_its_way(e));
        all
    }
    fn due_to_the_time(&self) -> Vec<Event> {
        if self.time.is_none() && !self.kinds_at_work().meets(Kinds::these(&[Has::Keyword])) {
            return vec![];
        }
        let with = |k| {
            let has = move |o: &ObjId| self.has_kind(*o, Has::Keyword) && self.chars(*o).has(k);
            self.battlefield.iter().copied().filter(has)
        };
        let turns = |k| with(k).filter(move |o| self.can_transform_by(*o, Some(k)));
        let is_back = |o: &ObjId| self.is_back_up(*o);
        let turn = |obj| Event::Transform { obj };
        match self.time {
            None if with(Keyword::Daybound).next().is_some() => {
                self.becomes(TimeOfDay::Day).into_iter().collect()
            }
            None if with(Keyword::Nightbound).next().is_some() => {
                self.becomes(TimeOfDay::Night).into_iter().collect()
            }
            None => vec![],
            Some(TimeOfDay::Night) => {
                turns(Keyword::Daybound).filter(|o| !is_back(o)).map(turn).collect()
            }
            Some(TimeOfDay::Day) => turns(Keyword::Nightbound).filter(is_back).map(turn).collect(),
        }
    }
}
