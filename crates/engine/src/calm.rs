//! When the layers needn't be applied again, because nothing that they look at has changed.
//!
//! `Objects` knows whether anything about an object has changed since they were applied: whatever
//! changes one makes that open, except what goes through `Objects::aside`. What else the effects at work
//! look at is collected here. Whatever isn't listed here as looking at certain things only may look at
//! anything, and then the layers are always applied. `Game::check_invariants` applies them in any case.

use crate::{
    card::{Condition, Filter, Modify, Ref, Value},
    state::{Game, Zone},
    types::PlayerId,
};
use std::hash::{Hash, Hasher};

/// What the effects at work look at besides objects.
#[derive(Clone, Copy, PartialEq, Eq, Debug, Default)]
pub(crate) struct Looks(u8);

impl Looks {
    /// Only at objects, but not at what `Objects::aside` changes, and at who is playing.
    pub const NOTHING: Looks = Looks(0);
    /// Whose turn it is, and which step.
    pub const TURN: Looks = Looks(1);
    /// The life totals and the counters of players, and what else they are and have but for cards.
    pub const PLAYERS: Looks = Looks(2);
    /// What is tapped.
    pub const TAPPED: Looks = Looks(4);
    /// Who attacks and blocks now, and whom.
    pub const COMBAT: Looks = Looks(8);
    /// What isn't on the battlefield.
    pub const ELSEWHERE: Looks = Looks(16);
    /// How many cards are in hands.
    pub const HANDS: Looks = Looks(32);
    pub const ANYTHING: Looks = Looks(255);

    pub fn and(self, other: Looks) -> Looks {
        Looks(self.0 | other.0)
    }
    pub fn at(self, what: Looks) -> bool {
        self.0 & what.0 != 0
    }
    fn all(each: impl IntoIterator<Item = Looks>) -> Looks {
        each.into_iter().fold(Looks::NOTHING, Looks::and)
    }

    pub fn of(m: &Modify) -> Looks {
        match m {
            Modify::Control(r) => Looks::of_ref(r),
            Modify::Base { power, toughness } => {
                Looks::all([power, toughness].into_iter().flatten().map(Looks::of_value))
            }
            Modify::Boost { power, toughness } => {
                Looks::all([power, toughness].map(Looks::of_value))
            }
            Modify::GainLike { from, .. } => Looks::of_ref(from),
            Modify::Name(_)
            | Modify::CreatureNames
            | Modify::Reword { .. }
            | Modify::EachTarget
            | Modify::NoBrackets
            | Modify::AddText(_)
            | Modify::Text(_)
            | Modify::CardTypes { .. }
            | Modify::LoseCardTypes(_)
            | Modify::Subtypes { .. }
            | Modify::ChosenName(_)
            | Modify::ChosenType { .. }
            | Modify::CreatureTypesOf(_)
            | Modify::CommanderColor
            | Modify::ChosenColor { .. }
            | Modify::EverySubtype(_)
            | Modify::LoseSubtypes(_)
            | Modify::Supertypes { .. }
            | Modify::Colors { .. }
            | Modify::Gain(_)
            | Modify::LoseAbilities
            | Modify::GainNonmana(_)
            | Modify::LoseButMana
            | Modify::LoseThis
            | Modify::LoseAbility(_)
            | Modify::Multiply { .. }
            | Modify::Goaded
            | Modify::Become(_)
            | Modify::Lose(_)
            | Modify::CantHave(_)
            | Modify::Switch => Looks::NOTHING,
            _ => Looks::ANYTHING,
        }
    }
    pub fn of_filters(all: &[Filter]) -> Looks {
        Looks::all(all.iter().map(Looks::of_filter))
    }
    fn of_filter(f: &Filter) -> Looks {
        match f {
            Filter::OneOf(v) | Filter::AllOf(v) | Filter::Bracketed(v) => Looks::of_filters(v),
            Filter::AttachedTo(v) => Looks::of_filters(v),
            Filter::Not(f) => Looks::of_filter(f),
            Filter::Among(r) | Filter::OwnedBy(r) | Filter::ControlledBy(r) => Looks::of_ref(r),
            Filter::Power(_, v) | Filter::Toughness(_, v) | Filter::ManaValue(_, v) => {
                Looks::of_value(v)
            }
            Filter::In(Zone::Outside) => Looks::ANYTHING,
            Filter::This
            | Filter::Other
            | Filter::In(Zone::Battlefield)
            | Filter::Type(_)
            | Filter::Supertype(_)
            | Filter::Subtype(_)
            | Filter::Color(_)
            | Filter::Colorless
            | Filter::Multicolored
            | Filter::Has(_)
            | Filter::Token
            | Filter::Named(_)
            | Filter::Chosen(_)
            | Filter::HasCounter(_)
            | Filter::Paired
            | Filter::Player
            | Filter::Opponent
            | Filter::Historic
            | Filter::Outlaw
            | Filter::Commander => Looks::NOTHING,
            Filter::In(_) => Looks::ELSEWHERE,
            Filter::Tapped | Filter::Untapped => Looks::TAPPED,
            Filter::ActivePlayer => Looks::TURN,
            Filter::Holds(_) | Filter::Designated(_) => Looks::PLAYERS,
            Filter::Attacking | Filter::Blocking => Looks::COMBAT,
            _ => Looks::ANYTHING,
        }
    }
    fn of_ref(r: &Ref) -> Looks {
        match r {
            Ref::This | Ref::You | Ref::Opponents | Ref::Team | Ref::Players => Looks::NOTHING,
            // The one it attacks, or the only one there is during combat.
            Ref::Defender => Looks::COMBAT.and(Looks::TURN),
            Ref::Host(r) | Ref::PairedWith(r) | Ref::Controller(r) | Ref::Owner(r) => {
                Looks::of_ref(r)
            }
            Ref::Each(v) => Looks::all(v.iter().map(Looks::of_ref)),
            Ref::All(what) => Looks::of_filters(what),
            Ref::Those(r, what) => Looks::of_ref(r).and(Looks::of_filters(what)),
            _ => Looks::ANYTHING,
        }
    }
    fn of_value(v: &Value) -> Looks {
        match v {
            Value::N(_) => Looks::NOTHING,
            Value::If(c, a, b) => {
                Looks::of_condition(c).and(Looks::of_value(a)).and(Looks::of_value(b))
            }
            Value::Half { of: v, .. } | Value::Times(_, v) => Looks::of_value(v),
            Value::Sum(v) | Value::Product(v) => Looks::all(v.iter().map(Looks::of_value)),
            Value::Count(r)
            | Value::DifferentNames(r)
            | Value::Power(r)
            | Value::Toughness(r)
            | Value::ManaValue(r)
            | Value::Level(r)
            | Value::ColorCount(r)
            | Value::ColorsAmong(r)
            | Value::TypesAmong(r) => Looks::of_ref(r),
            Value::CardsIn(_, r) => Looks::ELSEWHERE.and(Looks::of_ref(r)),
            Value::HandSize(r) => Looks::HANDS.and(Looks::of_ref(r)),
            Value::Life(r) | Value::Counters(_, r) | Value::DungeonsCompleted(r) => {
                Looks::PLAYERS.and(Looks::of_ref(r))
            }
            _ => Looks::ANYTHING,
        }
    }
    pub fn of_condition(c: &Condition) -> Looks {
        match c {
            Condition::Paid(_) => Looks::NOTHING,
            Condition::Compare(a, _, b) => Looks::of_value(a).and(Looks::of_value(b)),
            Condition::Exists(what) => Looks::of_filters(what),
            Condition::Is(r, what) => Looks::of_ref(r).and(Looks::of_filters(what)),
            Condition::TurnOf(r) => Looks::TURN.and(Looks::of_ref(r)),
            Condition::During(_) => Looks::TURN,
            Condition::Not(c) => Looks::of_condition(c),
            Condition::AnyOf(v) | Condition::AllOf(v) => {
                Looks::all(v.iter().map(Looks::of_condition))
            }
            _ => Looks::ANYTHING,
        }
    }
}

/// Numbers from a fast hash of a few small things.
#[derive(Default)]
struct Mark(u64);
impl Hasher for Mark {
    fn finish(&self) -> u64 {
        self.0 ^ self.0 >> 32
    }
    fn write(&mut self, bytes: &[u8]) {
        bytes.iter().for_each(|b| self.write_u64(u64::from(*b)));
    }
    fn write_u8(&mut self, n: u8) {
        self.write_u64(u64::from(n));
    }
    fn write_u32(&mut self, n: u32) {
        self.write_u64(u64::from(n));
    }
    fn write_usize(&mut self, n: usize) {
        self.write_u64(n as u64);
    }
    fn write_u64(&mut self, n: u64) {
        self.0 = (self.0.rotate_left(5) ^ n).wrapping_mul(0x9E37_79B9_7F4A_7C15);
    }
}

impl Game {
    /// Stands for all that effects which look at this depend on besides objects.
    pub(crate) fn seen(&self, looks: Looks) -> u64 {
        let mut mark = Mark::default();
        for e in self.lasting.iter().filter(|e| e.has_layers()) {
            (e.timestamp, e.does.len(), &e.on).hash(&mut mark);
        }
        for (i, _) in self.players.iter().enumerate() {
            self.is_playing(PlayerId(i as u8)).hash(&mut mark);
        }
        if looks.at(Looks::TURN) {
            let t = &self.turn;
            (t.number, t.active, t.step as u8).hash(&mut mark);
        }
        if looks.at(Looks::PLAYERS) {
            self.titles.hash(&mut mark);
            for p in &self.players {
                (p.life, &p.counters, p.designations, &p.completed).hash(&mut mark);
            }
        }
        if looks.at(Looks::HANDS) {
            self.players.iter().for_each(|p| self.hand_size(p).hash(&mut mark));
        }
        if looks.at(Looks::TAPPED) {
            for o in &self.battlefield {
                self.obj(*o).tapped.hash(&mut mark);
            }
        }
        if looks.at(Looks::COMBAT) {
            let t = &self.turn;
            (&t.attackers, &t.fell_attacking, &t.blockers).hash(&mut mark);
            (&t.defenders, t.defending).hash(&mut mark);
        }
        mark.finish()
    }
}
