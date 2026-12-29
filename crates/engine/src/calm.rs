//! When the layers needn't be applied again, because nothing that they look at has changed.
//!
//! `Objects` knows whether anything about an object has changed since they were applied: whatever
//! changes one makes that open, except what goes through `Objects::aside`. What else the effects at work
//! look at is collected here. Whatever isn't listed here as looking at certain things only may look at
//! anything, and then the layers are always applied. `Game::check_invariants` applies them in any case.

use crate::{
    card::{Condition, Filter, Modify, Ref, Stat, Value},
    mix::Mixer,
    state::{Game, Zone},
    types::PlayerId,
};
use std::hash::{Hash, Hasher};

/// What the effects at work look at besides objects.
#[derive(Clone, Copy, PartialEq, Eq, Debug, Default)]
pub(crate) struct Looks(u16);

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
    /// The counters of players alone.
    pub const COUNTERS: Looks = Looks(64);
    /// What effects of resolved spells and abilities know: what was chosen or counted for them.
    pub const KNOWN: Looks = Looks(128);
    pub const ANYTHING: Looks = Looks(u16::MAX);

    pub fn and(self, other: Looks) -> Looks {
        Looks(self.0 | other.0)
    }
    pub fn at(self, what: Looks) -> bool {
        self.0 & what.0 != 0
    }
    fn all(each: impl IntoIterator<Item = Looks>) -> Looks {
        each.into_iter().fold(Looks::NOTHING, Looks::and)
    }

    pub fn of_all(does: &[Modify]) -> Looks {
        Looks::all(does.iter().map(Looks::of))
    }
    fn of(m: &Modify) -> Looks {
        match m {
            Modify::Control(r) => Looks::of_ref(r),
            Modify::Base { power, toughness } => {
                Looks::all([power, toughness].into_iter().flatten().map(Looks::of_value))
            }
            Modify::Boost { power, toughness } => {
                Looks::all([power, toughness].map(Looks::of_value))
            }
            Modify::GainLike { from, .. }
            | Modify::GainActivated(from)
            | Modify::GainActivatedOnce(from)
            | Modify::GainTriggered(from)
            | Modify::GainNonmana(from)
            | Modify::GainLoyalty(from) => Looks::of_ref(from),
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
            Filter::Among(r)
            | Filter::OwnedBy(r)
            | Filter::ControlledBy(r)
            | Filter::SharesColor(r)
            | Filter::SharesCardType(r)
            | Filter::SharesPermanentType(r)
            | Filter::SharesCreatureType(r)
            | Filter::SharesLandType(r) => Looks::of_ref(r),
            Filter::Power(_, v)
            | Filter::Toughness(_, v)
            | Filter::BasePower(_, v)
            | Filter::BaseToughness(_, v)
            | Filter::PowerAndToughness(_, v)
            | Filter::ManaValue(_, v)
            | Filter::ColorCount(_, v) => Looks::of_value(v),
            Filter::Life(_, v) => Looks::PLAYERS.and(Looks::of_value(v)),
            Filter::CounterCount(_, _, v) => Looks::COUNTERS.and(Looks::of_value(v)),
            Filter::Controls(what, _, v) => Looks::of_filters(what).and(Looks::of_value(v)),
            Filter::HasCards(Zone::Hand, _, v) => Looks::HANDS.and(Looks::of_value(v)),
            Filter::HasCards(_, _, v) => Looks::ELSEWHERE.and(Looks::of_value(v)),
            Filter::HasCounter(_) => Looks::COUNTERS,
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
            | Filter::NoAbilities
            | Filter::Nameless
            | Filter::FaceDown
            | Filter::TougherThanStrong
            | Filter::Paired
            | Filter::Player
            | Filter::Opponent
            | Filter::Historic
            | Filter::Outlaw
            | Filter::Commander => Looks::NOTHING,
            Filter::In(_) | Filter::Spell => Looks::ELSEWHERE,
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
            Ref::Host(r)
            | Ref::PairedWith(r)
            | Ref::Controller(r)
            | Ref::Owner(r)
            | Ref::AttachedTo(r)
            | Ref::OpponentsOf(r)
            | Ref::Last(r) => Looks::of_ref(r),
            // They can be anywhere.
            Ref::TiedTo(r) => Looks::ELSEWHERE.and(Looks::of_ref(r)),
            Ref::Linked(_) => Looks::ELSEWHERE,
            Ref::Slot(_) | Ref::Target(_) => Looks::ELSEWHERE.and(Looks::KNOWN),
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
            Value::Half { of: v, .. } | Value::Share { of: v, .. } | Value::Times(_, v) => {
                Looks::of_value(v)
            }
            Value::Sum(v) | Value::Product(v) | Value::Max(v) | Value::Min(v) => {
                Looks::all(v.iter().map(Looks::of_value))
            }
            Value::Count(r)
            | Value::DifferentNames(r)
            | Value::Power(r)
            | Value::Toughness(r)
            | Value::ManaValue(r)
            | Value::Level(r)
            | Value::ColorCount(r)
            | Value::ColorsAmong(r)
            | Value::TypesAmong(r)
            | Value::PermanentTypesAmong(r)
            | Value::BasicLandTypes(r)
            | Value::CreatureTypesAmong(r)
            | Value::PlaneswalkerTypesAmong(r)
            | Value::MostOfOneType(r)
            | Value::BasePower(r)
            | Value::BaseToughness(r)
            | Value::ManaSymbols(_, r)
            | Value::Party(r) => Looks::of_ref(r),
            // A color that was chosen is linked to it.
            Value::Devotion { chosen, who, .. } => {
                let of = if chosen.is_some() { Looks::ELSEWHERE } else { Looks::NOTHING };
                of.and(Looks::of_ref(who))
            }
            Value::Highest(stat, r) | Value::Lowest(stat, r) | Value::Different(stat, r) => {
                let of = match stat {
                    Stat::Life | Stat::Speed => Looks::PLAYERS,
                    _ => Looks::NOTHING,
                };
                of.and(Looks::of_ref(r))
            }
            Value::Most { of, each } => Looks::of_ref(of).and(Looks::of_value(each)),
            Value::Stored(_) => Looks::ELSEWHERE.and(Looks::KNOWN),
            Value::CardsIn(_, r) => Looks::ELSEWHERE.and(Looks::of_ref(r)),
            Value::HandSize(r) => Looks::HANDS.and(Looks::of_ref(r)),
            Value::Life(r) | Value::Speed(r) | Value::DungeonsCompleted(r) => {
                Looks::PLAYERS.and(Looks::of_ref(r))
            }
            Value::Counters(_, r) | Value::AllCounters(r) => Looks::COUNTERS.and(Looks::of_ref(r)),
            _ => Looks::ANYTHING,
        }
    }
    pub fn of_condition(c: &Condition) -> Looks {
        match c {
            Condition::Paid(_) => Looks::NOTHING,
            Condition::Compare(a, _, b) => Looks::of_value(a).and(Looks::of_value(b)),
            Condition::Exists(what) => Looks::of_filters(what),
            Condition::Is(r, what) => Looks::of_ref(r).and(Looks::of_filters(what)),
            Condition::Chose(..) => Looks::ELSEWHERE,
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

impl Game {
    /// Stands for all that effects which look at this depend on besides objects.
    pub(crate) fn seen(&self, looks: Looks) -> u64 {
        let mut mark = Mixer::default();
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
                (p.life, p.speed, p.designations, &p.completed).hash(&mut mark);
            }
        }
        if looks.at(Looks::COUNTERS) {
            self.players.iter().for_each(|p| p.counters.hash(&mut mark));
        }
        if looks.at(Looks::KNOWN) {
            for e in self.lasting.iter().filter(|e| e.has_layers()) {
                (&e.scope.targets, &e.scope.slots, &e.scope.numbers).hash(&mut mark);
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
