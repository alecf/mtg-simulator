//! Reading the game through the effect language: references, values, conditions,
//! and filters. Nothing here changes anything.

use crate::actions::Act;
use crate::bounds::Capped;
use crate::card::{Body, Cost, Instead, Pick, Would};
use crate::kinds::Has;
use crate::stickers::StickerKind;
use crate::view::{AbilityId, Chars, Layout};
use crate::{
    card::{
        Ability, Activated, Chosen, Condition, Effect, Filter, Keyword, Palette, PowerUse, Ref,
        Slot, SoFar, Spending, Stat, Value,
    },
    state::*,
    types::{
        CardType, CardTypes, Color, ColorSet, CounterKind, Counters, Entity, EnumSet, Flag,
        ManaSymbol, ManaType, ObjId, POISON, PlayerId, SubtypeKind, Supertype,
    },
    words::Word,
};
use serde::{Deserialize, Serialize};
use std::{collections::BTreeMap, sync::Arc};

/// What the words of a spell or ability refer to.
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
pub struct Scope {
    /// "This": the spell, or the source of the ability. [CR 113.7]
    pub source: ObjId,
    /// [CR 109.5, 109.4a]
    pub you: PlayerId,
    /// The timestamp of the effect that gave its source the ability, or 0 if it is its
    /// own. Abilities given by the same effect are linked. [CR 607.5, 707.7]
    pub given: u64,
    /// Which ability of its source it is, if it is one. [CR 113.7]
    pub this: Option<AbilityId>,
    /// It is about a triggered ability on the stack. [CR 113.3c]
    #[serde(default, skip_serializing_if = "crate::card::is_false")]
    pub triggered: bool,
    pub x: i32,
    /// The player who has the ability, if it is one that a player has. `Filter::This` is them.
    /// [CR 702.11c, 702.16b]
    pub bearer: Option<PlayerId>,
    pub cause: Cause,
    pub slots: Slots,
    /// Numbers remembered while resolving.
    pub numbers: BTreeMap<Slot, i32>,
    /// Words chosen while resolving.
    pub words: BTreeMap<Slot, Chosen>,
    pub targets: Vec<Vec<Entity>>,
    pub divided: Vec<Vec<u32>>,
    /// Which of the targets include one that has become illegal. [CR 608.2b]
    pub lost: Vec<usize>,
    pub paying: Paying,
    /// It belongs to a static ability, which can't use last-known information. [CR 604.7]
    pub of_static: bool,
    /// What left the battlefield together with what made an ability trigger, while it is asked
    /// whether it does. [CR 603.10a]
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub along: Vec<ObjId>,
    /// What has been revealed while resolving, so that everybody can follow where it
    /// goes.
    pub shown: Vec<ObjId>,
    /// The defending player, while someone declares attackers or blockers.
    pub defender: Option<PlayerId>,
    /// Who controls the creature that somebody considers to block. [CR 805.10c]
    pub attacker: Option<PlayerId>,
    /// Objects that are treated as though they had a keyword, or didn't. [CR 609.4]
    pub as_though: Vec<(ObjId, Keyword, bool)>,
    /// Costs of the source that are treated as paid, to find out whether there would be
    /// targets then. [CR 702.33g]
    pub assumed: Vec<Slot>,
    /// The same for how many modes are chosen.
    pub modes: Option<u32>,
    /// Range of influence doesn't matter for this. [CR 801.5c]
    pub beyond: bool,
    /// What life can be paid for in the cost is settled, or offered as a choice already.
    #[serde(default, skip_serializing_if = "crate::card::is_false")]
    pub settled: bool,
    /// The cost that is being paid contains {C}. [CR 106.6]
    #[serde(default, skip_serializing_if = "crate::card::is_false")]
    pub colorless: bool,
}

/// What is known about the mana that permanents could produce. [CR 106.7]
pub(crate) type Producers = BTreeMap<ObjId, Producer>;

pub(crate) struct Producer {
    makes: EnumSet<ManaType>,
    /// As much as any of these could, or only some of that.
    from: Vec<(Vec<ObjId>, Kept)>,
}

type Types = EnumSet<ManaType>;
/// How many different effects say what is produced instead of some types.
const MOST_STEPS: usize = 5;

/// Which of the mana that something else could produce counts, and what is produced instead of it:
/// one of the second types instead of any of the first.
#[derive(Clone, Default)]
pub(crate) struct Kept {
    colors_only: bool,
    instead: Vec<(Types, Types)>,
}
impl Kept {
    fn colors(only: bool) -> Self {
        Kept { colors_only: only, instead: vec![] }
    }
}

/// What this type can become when each of these applies once, in any order. [CR 616.1]
fn become_of(t: ManaType, instead: &[(Types, Types)]) -> Types {
    let mut out = Types::EMPTY;
    let applies = |i: &usize| instead[*i].0.contains(t);
    if !(0..instead.len()).any(|i| applies(&i)) {
        out.extend([t]);
    }
    for i in (0..instead.len()).filter(applies) {
        let mut rest = instead.to_vec();
        let (_, to) = rest.remove(i);
        out.extend(to.iter().flat_map(|t| become_of(t, &rest).iter().collect::<Vec<_>>()));
    }
    out
}

/// What any of these could produce, as far as it is known.
fn could_be(from: &[ObjId], kept: &Kept, known: &Producers) -> Types {
    let mut all = Types::EMPTY;
    let fits = |t: &ManaType| !kept.colors_only || *t != ManaType::Colorless;
    all.extend(from.iter().flat_map(|o| known[o].makes.iter()).filter(fits));
    let mut out = Types::EMPTY;
    all.iter().for_each(|t| out.extend(become_of(t, &kept.instead).iter()));
    out
}

/// What a cost is paid for. [CR 106.6]
#[derive(Clone, Copy, PartialEq, Eq, Hash, Debug, Default, Serialize, Deserialize)]
pub enum Paying {
    /// Casting the scope's source.
    Cast,
    /// Activating an ability of it, and whether that is a mana ability or a loyalty ability.
    /// And which keyword ability, if it is one.
    Activate {
        mana: bool,
        loyalty: bool,
        word: Option<Keyword>,
        /// Whether there is an {X} in its cost.
        #[serde(default, skip_serializing_if = "crate::card::is_false")]
        x: bool,
        /// Whether {T} is a part of its cost.
        #[serde(default, skip_serializing_if = "crate::card::is_false")]
        tap: bool,
    },
    /// A special action with it.
    Special(crate::card::SpecialCost),
    /// Cumulative upkeep of it. [CR 702.24a]
    Upkeep,
    #[default]
    Else,
}

impl Paying {
    pub(crate) const MANA: Self =
        Paying::Activate { mana: true, loyalty: false, word: None, x: false, tap: false };
    /// The ability at `i` of something that is like this.
    pub(crate) fn activating(a: &Activated, c: &Chars, i: Option<usize>) -> Self {
        let word = i.and_then(|i| c.keyword_of(i));
        let x = a.cost.iter().any(crate::announce::uses_x);
        let tap = a.cost.contains(&Cost::Tap);
        Paying::Activate { mana: a.is_mana_ability(), loyalty: a.is_loyalty(), word, x, tap }
    }
    /// Whether this is a cost that is totaled: others can be added to it, and it can be
    /// reduced. [CR 601.2f, 602.2b, 118.7]
    pub(crate) fn is_total(self) -> bool {
        self != Paying::Else
    }
}

/// Under which name `Ability::NotesAsCast` remembers something.
pub(crate) const AS_CAST: &str = "#as cast ";
pub(crate) fn noted_as_cast(name: &str) -> crate::card::Slot {
    format!("{AS_CAST}{name}").as_str().into()
}

/// Where it is kept what a player has chosen secretly.
pub(crate) fn own_choice(slot: &crate::card::Slot, p: PlayerId) -> crate::card::Slot {
    format!("{slot}#{}", p.index()).as_str().into()
}
/// Where it is kept how many votes this has got, or which share.
pub(crate) fn amount_for(slot: &crate::card::Slot, e: Entity) -> crate::card::Slot {
    match e {
        Entity::Player(p) => format!("{slot}#for p{}", p.index()).as_str().into(),
        Entity::Object(o) => format!("{slot}#for {}", o.0).as_str().into(),
    }
}

impl Scope {
    pub fn new(source: ObjId, you: PlayerId) -> Self {
        Scope {
            source,
            you,
            given: 0,
            this: None,
            triggered: false,
            x: 0,
            bearer: None,
            cause: Cause::default(),
            slots: Slots::new(),
            numbers: BTreeMap::new(),
            words: BTreeMap::new(),
            targets: vec![],
            divided: vec![],
            lost: vec![],
            paying: Paying::Else,
            of_static: false,
            along: vec![],
            shown: vec![],
            defender: None,
            attacker: None,
            as_though: vec![],
            assumed: vec![],
            modes: None,
            beyond: false,
            settled: false,
            colorless: false,
        }
    }
    pub(crate) fn paying(self, paying: Paying) -> Self {
        Scope { paying, ..self }
    }
    /// In which "it" is this.
    pub(crate) fn about(&self, it: Entity) -> Self {
        let mut s = self.clone();
        s.slots.insert(crate::layers::IT.into(), vec![it]);
        s
    }
    pub(crate) fn of_static(self) -> Self {
        Scope { of_static: true, ..self }
    }
    pub(crate) fn given(self, by: AbilityId) -> Self {
        Scope { given: by.link, this: Some(by), ..self }
    }
    /// For the instructions and targets of a spell ability that something gave the spell.
    pub(crate) fn for_body(mut self, b: &crate::card::Body) -> Self {
        if b.given != 0 {
            self.given = b.given;
        }
        self
    }
    /// Whether a number depends on information about an illegal target, so that whatever
    /// needs it won't happen. [CR 608.2b]
    pub(crate) fn unknown(&self, v: &Value) -> bool {
        match v {
            Value::Power(r)
            | Value::Toughness(r)
            | Value::BasePower(r)
            | Value::BaseToughness(r)
            | Value::ManaValue(r)
            | Value::ColorCount(r)
            | Value::Highest(_, r)
            | Value::Lowest(_, r)
            | Value::Different(_, r)
            | Value::MostOfOneType(r)
            | Value::MostOfOneName(r)
            | Value::TurnsTaken(r)
            | Value::SoFar(r, _)
            | Value::ManaSymbols(_, r)
            | Value::TimesMutated(r)
            | Value::ColorsAmong(r)
            | Value::TypesAmong(r)
            | Value::PermanentTypesAmong(r)
            | Value::BasicLandTypes(r)
            | Value::CreatureTypesAmong(r)
            | Value::PlaneswalkerTypesAmong(r)
            | Value::AmountFor(_, r)
            | Value::DifferentCosts(r)
            | Value::TotalToxic(r)
            | Value::Counters(_, r)
            | Value::CounterKinds(r)
            | Value::KeywordNumber(_, r)
            | Value::TimesPaidFor(_, r)
            | Value::ModesOf(r)
            | Value::WordsNoted(_, r)
            | Value::CommanderCastsOf(r)
            | Value::AllCounters(r)
            | Value::XOf(r)
            | Value::Life(r)
            | Value::HandSize(r)
            | Value::AsTurnBegan(_, r)
            | Value::CardsIn(_, r)
            | Value::Stickers { on: r, .. }
            | Value::StickerLetters { on: r, .. }
            | Value::StickerPower(r)
            | Value::StickerToughness(r)
            | Value::Visited(r)
            | Value::TimesLed(r)
            | Value::StationPower(r)
            | Value::Devotion { who: r, .. }
            | Value::Party(r)
            | Value::Descended(r)
            | Value::Dilemmas(r)
            | Value::PaidOn(r, _)
            | Value::SpentOn(r)
            | Value::Level(r)
            | Value::FinalChapter(r)
            | Value::Speed(r)
            | Value::TimesTempted(r)
            | Value::DungeonsCompleted(r)
            | Value::CastBefore(r)
            | Value::EarlierCasts { of: r, .. }
            | Value::ColorsSpentOn(r)
            | Value::DamageTaken(r)
            | Value::LifeLost(r)
            | Value::AttackedWith(r)
            | Value::Activations { who: r, .. }
            | Value::NumberOf(_, r)
            | Value::Unspent(_, r) => self.about_lost(r),
            Value::OrMore(v) => self.unknown(v),
            Value::Product(all) => all.iter().any(|v| self.unknown(v)),
            Value::If(c, a, b) => self.is_unknown(c) || self.unknown(a) && self.unknown(b),
            Value::Half { of, .. } | Value::Share { of, .. } | Value::Times(_, of) => {
                self.unknown(of)
            }
            Value::Most { of, .. } | Value::SpentFrom { of, .. } => self.about_lost(of),
            Value::Sum(v) | Value::Max(v) | Value::Min(v) => v.iter().any(|v| self.unknown(v)),
            Value::Quotient(a, b) => self.unknown(a) || self.unknown(b),
            // It couldn't be worked out before.
            Value::Stored(slot) => !self.numbers.contains_key(slot) && !self.lost.is_empty(),
            // It isn't there, and that can be counted.
            Value::Count(_)
            | Value::UnlockedDoors(_)
            | Value::DoorNames(_)
            | Value::DifferentNames(_) => false,
            // About no target.
            Value::N(_)
            | Value::Noted(_)
            | Value::X
            | Value::AsCast(_)
            | Value::UniqueVowels(_)
            | Value::MostStoredAlike
            | Value::Rolled(..)
            | Value::Given
            | Value::TimesPaid(_)
            | Value::ModesChosen
            | Value::StartingLife
            | Value::CommanderColors
            | Value::CommanderCasts
            | Value::PlayersLost
            | Value::TimesActivated
            | Value::Targets
            | Value::GreatestNoted
            | Value::TriggeringMana(_)
            | Value::ActivationSymbols(_)
            | Value::ManaSpent(_)
            | Value::SpentOnX(_)
            | Value::PaidWithLife
            | Value::TimesResolved
            | Value::Buried
            | Value::ColorsSpent
            | Value::TurnNumber
            | Value::TriggeringAmount
            | Value::TriggeringMost
            | Value::LifeOtherwise
            | Value::HowOften { .. }
            | Value::HowMany { .. }
            | Value::HowMuch { .. }
            | Value::TotalOf { .. }
            | Value::Divided => false,
        }
    }
    /// Whether what a number depends on can't be told either.
    fn is_unknown(&self, c: &Condition) -> bool {
        match c {
            Condition::Is(r, _) => self.about_lost(r),
            Condition::Compare(a, _, b) => self.unknown(a) || self.unknown(b),
            Condition::Not(c) => self.is_unknown(c),
            _ => false,
        }
    }
    fn about_lost(&self, r: &Ref) -> bool {
        match r {
            Ref::Target(i) => self.lost.contains(i),
            Ref::Controller(r)
            | Ref::Owner(r)
            | Ref::OpponentsOf(r)
            | Ref::LeftOf(r)
            | Ref::RightOf(r)
            | Ref::Toward(_, r)
            | Ref::ChosenBy(_, r)
            | Ref::DefenderFor(r)
            | Ref::Now(r)
            | Ref::AttachedTo(r)
            | Ref::Last(r)
            | Ref::SourceOf(r)
            | Ref::PairedWith(r)
            | Ref::TargetsOf(r)
            | Ref::TiedTo(r)
            | Ref::Top { of: r, .. }
            | Ref::Bottom { of: r, .. }
            | Ref::TopUntil { of: r, .. }
            | Ref::TopOf(_, r)
            | Ref::TopCards { of: r, .. }
            | Ref::Those(r, _)
            | Ref::WhomAttacked(r)
            | Ref::ControllerThen { of: r, .. }
            | Ref::Host(r) => self.about_lost(r),
            Ref::Each(v) => v.iter().any(|r| self.about_lost(r)),
            Ref::This
            | Ref::You
            | Ref::Opponents
            | Ref::Team
            | Ref::Players
            | Ref::Commanders
            | Ref::CraftedWith
            | Ref::All(_)
            | Ref::Triggering
            | Ref::Latest { .. }
            | Ref::PaidWith(_)
            | Ref::TriggeringPlayer
            | Ref::TriggeringPlayers
            | Ref::Defender
            | Ref::AttackingPlayer
            | Ref::TriggeringOther
            | Ref::Past { .. }
            | Ref::Giver
            | Ref::Maker(_)
            | Ref::Known(_)
            | Ref::Linked(_)
            | Ref::Slot(_) => false,
        }
    }
    /// This recipient's share of a divided amount.
    fn share(&self, of: Entity) -> i32 {
        let each = self.targets.iter().zip(&self.divided);
        let mut shares = each.flat_map(|(t, d)| t.iter().zip(d));
        shares.find(|(t, _)| **t == of).map_or(0, |(_, n)| *n as i32)
    }
}

/// Zones a filter names. None means the battlefield. [CR 109.2, 115.2, 403.2]
fn zones(filters: &[Filter], out: &mut Vec<Zone>) {
    for f in filters {
        match f {
            Filter::In(z) if !out.contains(z) => out.push(*z),
            Filter::OneOf(v) | Filter::AllOf(v) => zones(v, out),
            _ => {}
        }
    }
}

/// Everything chosen as a target of something on the stack. [CR 115.9a]
fn targets_of(o: &Object) -> impl Iterator<Item = Entity> {
    let parts = o.announced.iter().flat_map(|a| &a.parts);
    parts.flat_map(|p| p.targets.iter().flatten().copied())
}

impl Game {
    /// Only `Ref::Target` and the like are about targets. Everything else is looked up
    /// when it is needed. [CR 115.10, 115.10a]
    pub(crate) fn refs(&self, r: &Ref, s: &Scope) -> Vec<Entity> {
        let mut out = self.all_refs(r, s);
        // Cards of a library that was shuffled or arranged since are other objects now. [CR 701.20d]
        out.retain(|e| e.object().is_none_or(|o| self.object(o).is_some()));
        for e in &mut out {
            if let Entity::Object(o) = e {
                *o = self.follow(*o);
            }
        }
        // Not cards that were shuffled since, or put back in an order that others don't know.
        out.retain(|e| e.object().is_none_or(|o| self.object(o).is_some()));
        // [CR 604.7] What it is an ability of may still be entering. [CR 614.12]
        // But how something was cast is about the past. [CR 608.2i, 702.51c]
        fn is_past(r: &Ref) -> bool {
            matches!(r, Ref::PaidWith(_)) || matches!(r, Ref::Those(r, _) if is_past(r))
        }
        if s.of_static && !is_past(r) {
            let there = |o| o == s.source || self.present(o).is_some();
            out.retain(|e| e.object().is_none_or(there));
        }
        // [CR 801.10, 801.11]
        if !s.beyond && self.is_limited(s.you) && !self.reaches_all(s.source) {
            out.retain(|e| self.in_range(s.you, *e));
        }
        out
    }
    /// Where effects that refer to this find it. [CR 400.7k]
    fn follow(&self, mut o: ObjId) -> ObjId {
        while let Some(d) = self.object(o).and_then(|o| o.departed.as_ref()).filter(|d| d.followed)
            && let Some(now) = d.became
        {
            o = now;
        }
        o
    }
    fn all_refs(&self, r: &Ref, s: &Scope) -> Vec<Entity> {
        let players = |v: Vec<Entity>, f: &dyn Fn(&Object) -> Option<PlayerId>| {
            let mut out = vec![];
            for e in v {
                let p = match e {
                    Entity::Object(o) => self.object(o).and_then(f),
                    Entity::Player(p) => Some(p),
                };
                out.extend(p.map(Entity::Player).filter(|p| !out.contains(p)));
            }
            out
        };
        match r {
            Ref::This => vec![s.source.into()],
            Ref::You if self.config.shared_turns => {
                self.you(s).into_iter().map(Entity::Player).collect()
            }
            Ref::You => vec![Entity::Player(s.you)],
            Ref::Opponents => self.opponents_of(s.you).map(Entity::Player).collect(),
            // [CR 102.4]
            Ref::Team => self.team(s.you).map(Entity::Player).collect(),
            Ref::LeftOf(r) => {
                let of = self.ref_players(r, s);
                of.into_iter().map(|p| Entity::Player(self.beside(p, false))).collect()
            }
            Ref::Toward(slot, r) => match self.chosen(slot, s) {
                Some(Chosen::Named(w)) if &**w == "left" => self.refs(&Ref::LeftOf(r.clone()), s),
                Some(Chosen::Named(w)) if &**w == "right" => self.refs(&Ref::RightOf(r.clone()), s),
                _ => vec![],
            },
            Ref::RightOf(r) => {
                let of = self.ref_players(r, s);
                of.into_iter().map(|p| Entity::Player(self.beside(p, true))).collect()
            }
            Ref::OpponentsOf(r) => {
                let of = self.ref_players(r, s);
                let against = |p: &PlayerId| of.iter().any(|q| self.are_opponents(*q, *p));
                self.apnap().filter(against).map(Entity::Player).collect()
            }
            Ref::Players => self.apnap().map(Entity::Player).collect(),
            Ref::Target(i) => s.targets.get(*i).cloned().unwrap_or_default(),
            // Its owner if it has none. [CR 109.4, 108.4a]
            Ref::Controller(r) => {
                players(self.refs(r, s), &|o| Some(o.controller.unwrap_or(o.owner)))
            }
            Ref::Owner(r) => players(self.refs(r, s), &|o| Some(o.owner)),
            Ref::All(f) => {
                let mut out = self.find(f, s);
                // What looks back sees what left together as it was. [CR 603.10a]
                if !s.along.is_empty() && !f.iter().any(|f| matches!(f, Filter::In(_))) {
                    let along = s.along.iter().map(|o| Entity::Object(*o));
                    let along = along.filter(|e| !out.contains(e) && self.has_qualities(*e, f, s));
                    out.extend(along.collect::<Vec<_>>());
                }
                out
            }
            Ref::Each(v) => {
                let mut out = vec![];
                for e in v.iter().flat_map(|r| self.refs(r, s)) {
                    if !out.contains(&e) {
                        out.push(e);
                    }
                }
                out
            }
            Ref::Those(r, f) => {
                let mut v = self.refs(r, s);
                v.retain(|e| self.has_qualities(*e, f, s));
                v
            }
            Ref::TopOf(deck, of) => {
                let top = |p| self.zone(*deck, p).last().map(|o| Entity::Object(*o));
                self.ref_players(of, s).into_iter().filter_map(top).collect()
            }
            Ref::TopCards { deck, of, count, until } => {
                let n = self.count(count, s);
                let mut out = vec![];
                for p in self.ref_players(of, s) {
                    let mut left = n;
                    for o in self.zone(*deck, p).iter().rev() {
                        if left == 0 {
                            break;
                        }
                        out.push(Entity::Object(*o));
                        left -= usize::from(self.has_qualities((*o).into(), until, s));
                    }
                }
                out
            }
            Ref::Top { of, count } => {
                let n = self.count(count, s);
                let top = |p| self.cards_from_top(p).take(n);
                let of = self.ref_players(of, s).into_iter();
                of.flat_map(top).map(Entity::Object).collect()
            }
            Ref::Bottom { of, count } => {
                let n = self.count(count, s);
                let there = |o: &&ObjId| self.is_card_there(**o);
                let bottom = |p| self.player(p).library.iter().filter(there).take(n);
                let of = self.ref_players(of, s).into_iter();
                of.flat_map(bottom).map(|o| Entity::Object(*o)).collect()
            }
            Ref::TopUntil { of, what, count } => {
                let mut out = vec![];
                for p in self.ref_players(of, s) {
                    let mut left = self.count(count, s);
                    for o in self.cards_from_top(p) {
                        if left == 0 {
                            break;
                        }
                        out.push(Entity::Object(o));
                        left -= usize::from(self.has_qualities(o.into(), what, s));
                    }
                }
                out
            }
            Ref::Triggering => s.cause.objects.iter().map(|o| Entity::Object(*o)).collect(),
            Ref::Latest { when, during, to } => self.latest(when, during, *to, s),
            Ref::Now(r) => {
                let now = |e: Entity| match e {
                    Entity::Player(_) => vec![e],
                    // Only in the first zone it went to. [CR 400.7e, 400.7f, 400.7h, 400.7j, 603.6c]
                    // Every card that it was. [CR 713.8c]
                    Entity::Object(o) => match &self.obj(o).departed {
                        Some(d) => d.became.iter().chain(&d.also).map(|o| (*o).into()).collect(),
                        None => vec![e],
                    },
                };
                // Where something went isn't last-known information. [CR 604.7]
                let s = &Scope { of_static: false, ..s.clone() };
                self.refs(r, s).into_iter().flat_map(now).collect()
            }
            // Whatever kind of permanent it is. [CR 301.5f, 303.4b, 303.4m]
            Ref::Host(r) => {
                let objects = self.refs(r, s).into_iter().filter_map(Entity::object);
                objects.filter_map(|o| self.obj(o).attached).collect()
            }
            Ref::Last(r) => self.refs(r, s).into_iter().next_back().into_iter().collect(),
            Ref::SourceOf(r) => {
                let objects = self.refs(r, s).into_iter().filter_map(Entity::object);
                let source = |o: ObjId| match &self.obj(o).kind {
                    ObjKind::Ability(a) => Some(Entity::Object(a.source)),
                    _ => None,
                };
                objects.filter_map(source).collect()
            }
            Ref::Past { when, during } => self.happened_to(when, during, s),
            Ref::ControllerThen { of, when } => {
                let objects = self.refs(of, s).into_iter().filter_map(Entity::object);
                let who = objects.filter_map(|o| self.controller_then(o, when, s));
                who.map(Entity::Player).collect()
            }
            Ref::AttachedTo(r) => {
                let objects = self.refs(r, s).into_iter().filter_map(Entity::object);
                objects.flat_map(|o| self.attached_to(o)).map(Entity::Object).collect()
            }
            Ref::PairedWith(r) => {
                let objects = self.refs(r, s).into_iter().filter_map(Entity::object);
                objects.filter_map(|o| self.obj(o).paired).map(Entity::Object).collect()
            }
            Ref::TargetsOf(r) => {
                let objects = self.refs(r, s).into_iter().filter_map(Entity::object);
                let parts = objects.filter_map(|o| self.obj(o).announced.as_ref());
                let mut out = vec![];
                for t in parts.flat_map(|a| &a.parts).flat_map(|p| p.targets.iter().flatten()) {
                    if !out.contains(t) {
                        out.push(*t);
                    }
                }
                out
            }
            Ref::TiedTo(r) => {
                let objects = self.refs(r, s).into_iter().filter_map(Entity::object);
                objects.filter_map(|o| self.obj(o).tied).map(Entity::Object).collect()
            }
            Ref::WhomAttacked(r) => {
                let by = |o: &ObjId| self.turn.defenders.iter().rev().find(|x| x.0 == *o);
                // About the past, so this is no last-known information. [CR 702.190b]
                let s = &Scope { of_static: false, ..s.clone() };
                self.refs(r, s)
                    .iter()
                    .filter_map(|e| e.object())
                    .filter_map(|o| by(&o))
                    .map(|x| x.2)
                    .collect()
            }
            Ref::TriggeringOther => s.cause.other.into_iter().collect(),
            Ref::Giver => {
                let by = s.this.map(|t| t.by).filter(|o| *o != ObjId(0));
                vec![by.unwrap_or(s.source).into()]
            }
            Ref::Maker(o) => self.objects.get(*o).map(|o| o.id.into()).into_iter().collect(),
            Ref::Known(p) => vec![(*p).into()],
            // Each of them, if there are several. [CR 607.3]
            Ref::Linked(name) => {
                let Some(own) = self.links(s) else { return vec![] };
                let mut all = own.things.get(name).cloned().unwrap_or_default();
                let Some((maker, given)) = own.of else { return all };
                // What made it as it entered is the permanent by now.
                let entered = self.objects.get(maker).and_then(|o| o.departed.as_ref()?.became);
                for o in [Some(maker), entered].into_iter().flatten() {
                    let links = self.objects.get(o).and_then(|o| o.linked.get(&given));
                    let more = links.and_then(|l| l.things.get(name)).into_iter().flatten();
                    let more: Vec<_> = more.filter(|e| !all.contains(e)).copied().collect();
                    all.extend(more);
                }
                all
            }
            Ref::Commanders => self.commanders_of(s.you).map(Entity::Object).collect(),
            // Only as long as they are in exile. [CR 702.167c]
            Ref::CraftedWith => {
                let used = self.links(s).and_then(|l| l.things.get("#crafted"));
                let there = |e: &&Entity| {
                    e.object()
                        .is_some_and(|o| self.present(o).is_some_and(|o| o.zone == Zone::Exile))
                };
                used.into_iter().flatten().filter(there).copied().collect()
            }
            Ref::PaidWith(name) => {
                let announced = self.obj(s.source).announced.as_ref();
                // Not if it was the cost of another ability with that name. [CR 607.5]
                let costs = announced.iter().flat_map(|a| a.paid.keys()).chain(&s.assumed);
                let costs: Vec<_> = costs.filter(|p| is_paid_as(p, name)).collect();
                if !costs.is_empty() && !costs.contains(&&paid_as(name, s.given)) {
                    return vec![];
                }
                let paid = announced.and_then(|a| a.slots.get(name));
                paid.or_else(|| s.slots.get(name)).cloned().unwrap_or_default()
            }
            Ref::Defender => self.defender_of(s).map(Entity::Player).into_iter().collect(),
            Ref::DefenderFor(r) => {
                let against = |e: Entity| {
                    let cause = Cause { objects: vec![e.object()?], ..Cause::default() };
                    self.defender_of(&Scope { cause, defender: None, ..s.clone() })
                };
                let all = self.refs(r, s).into_iter().filter_map(against);
                all.fold(vec![], |mut out, p| {
                    if !out.contains(&p.into()) {
                        out.push(p.into());
                    }
                    out
                })
            }
            Ref::AttackingPlayer => s.attacker.map(Entity::Player).into_iter().collect(),
            Ref::TriggeringPlayer => s.cause.player.map(Entity::Player).into_iter().collect(),
            Ref::TriggeringPlayers => {
                let one = s.cause.player.filter(|_| s.cause.players.is_empty());
                s.cause.players.iter().copied().chain(one).map(Entity::Player).collect()
            }
            Ref::ChosenBy(slot, by) => {
                let by = self.ref_players(by, s).into_iter();
                let linked = |x: &_| self.links(s).and_then(|l| l.things.get(x));
                let theirs = by.map(|p| own_choice(slot, p));
                let theirs = theirs.filter_map(|x| s.slots.get(&x).or_else(|| linked(&x)));
                theirs.flatten().copied().collect()
            }
            Ref::Slot(name) => s.slots.get(name).cloned().unwrap_or_default(),
        }
    }
    /// What the source knows from abilities linked to this one. [CR 607.1, 607.1b, 607.5, 406.6]
    pub(crate) fn links(&self, s: &Scope) -> Option<&Links> {
        self.obj(s.source).linked.get(&s.given)
    }
    /// The word chosen, if there is one. [CR 607.2d, 607.5a]
    pub(crate) fn chosen<'a>(&'a self, slot: &Slot, s: &'a Scope) -> Option<&'a Chosen> {
        // As it was cast, a cost could be to choose it. [CR 601.2b]
        let paid = || self.obj(s.source).announced.as_ref()?.words.get(slot);
        s.words.get(slot).or_else(|| self.links(s)?.words.get(slot)).or_else(paid)
    }
    /// Those chosen before the last one, if all of them count.
    pub(crate) fn chosen_before<'a>(&'a self, slot: &Slot, s: &'a Scope) -> &'a [Chosen] {
        self.links(s).and_then(|l| l.older.get(slot)).map_or(&[], |v| v)
    }
    pub(crate) fn has_chosen(&self, s: &Scope) -> bool {
        !s.words.is_empty() || self.links(s).is_some_and(|l| !l.words.is_empty())
    }
    /// What has the chosen quality. Nothing has it if there is none. [CR 607.5a]
    pub(crate) fn chosen_quality(&self, slot: &Slot, s: &Scope) -> Filter {
        let quality = |word: Option<&Chosen>| match word {
            Some(Chosen::Word(Word::Subtype(t))) => Filter::Subtype(*t),
            Some(Chosen::Word(Word::Color(c))) => Filter::Color(*c),
            Some(Chosen::Word(Word::CardType(t))) => Filter::Type(*t),
            Some(Chosen::Named(name)) => Filter::Named(name.clone()),
            Some(Chosen::Copy(_) | Chosen::Sector(_)) | None => Filter::OneOf(vec![]),
        };
        let last = quality(self.chosen(slot, s));
        match self.chosen_before(slot, s) {
            [] => last,
            older => Filter::OneOf(older.iter().map(|w| quality(Some(w))).chain([last]).collect()),
        }
    }
    pub(crate) fn ref_players(&self, r: &Ref, s: &Scope) -> Vec<PlayerId> {
        self.refs(r, s).into_iter().filter_map(Entity::player).collect()
    }
    /// The objects referred to that are still where they were.
    pub(crate) fn ref_objects(&self, r: &Ref, s: &Scope) -> Vec<ObjId> {
        let objects = self.refs(r, s).into_iter().filter_map(Entity::object);
        objects.filter(|o| self.present(*o).is_some()).collect()
    }

    /// `it` is the recipient, for amounts that differ between recipients. What can't be
    /// determined is 0.
    // [CR 608.2h, 107.1b, 107.2]
    pub(crate) fn value(&self, v: &Value, s: &Scope, it: Option<Entity>) -> i32 {
        let objects = |r: &Ref, f: &dyn Fn(ObjId) -> i32| {
            self.refs(r, s).into_iter().filter_map(Entity::object).map(f).capped_sum()
        };
        let players = |r: &Ref, f: &dyn Fn(&Player) -> i32| {
            self.ref_players(r, s).into_iter().map(|p| f(self.player(p))).capped_sum()
        };
        match v {
            Value::N(n) => *n,
            Value::StartingLife => self.starting_life(s.you),
            Value::OrMore(n) => self.value(n, s, it),
            Value::CommanderColors => self.identity(s.you).map_or(0, |c| c.len() as i32),
            Value::CommanderCasts => self.player(s.you).casts.values().sum::<u32>() as i32,
            Value::CommanderCastsOf(r) => players(r, &|p| p.casts.values().sum::<u32>() as i32),
            Value::PlayersLost => self.players.iter().filter(|p| p.lost.is_some()).count() as i32,
            // [CR 702.45b]
            Value::KeywordNumber(k, r) => objects(r, &|o| {
                let of = self.own_scope(o);
                let all = crate::keywords::written(&self.chars(o).abilities);
                let numbers = all.iter().filter_map(|a| match a {
                    Ability::Named(a) if a.word == *k => a.n.as_ref(),
                    _ => None,
                });
                numbers.map(|n| self.value(n, &of, None)).capped_sum()
            }),
            Value::TimesPaidFor(name, r) => objects(r, &|o| {
                let paid = self.obj(o).announced.iter().flat_map(|a| &a.paid);
                paid.filter(|(k, _)| is_paid_as(k, name)).map(|(_, n)| *n as i32).sum()
            }),
            Value::WordsNoted(slot, r) => objects(r, &|o| {
                let all = self.obj(o).linked.values();
                let noted = |l: &Links| {
                    let older = l.older.get(slot).map_or(0, Vec::len);
                    older + usize::from(l.words.contains_key(slot))
                };
                all.map(noted).sum::<usize>() as i32
            }),
            Value::ModesOf(r) => {
                objects(r, &|o| self.obj(o).announced.as_ref().map_or(0, |a| a.modes.len() as i32))
            }
            Value::TimesActivated => {
                s.this.map_or(0, |this| self.times_used(s.source, this) as i32)
            }

            Value::TotalOf { stat, when, during } => self.total_of(*stat, (when, during), s),
            Value::TimesLed(r) => {
                let all = self.ref_objects(r, s).into_iter();
                all.map(|o| self.led_so_far(s.you, o)).sum::<u32>() as i32
            }
            Value::Given => unreachable!("only in templates"),
            // One value for the whole object. [CR 107.3i, 107.3k]
            Value::X => s.x,
            Value::CardsIn(zone, r) => {
                let owners = self.ref_players(r, s);
                owners.into_iter().map(|p| self.zone(*zone, p).len() as i32).sum()
            }
            Value::GreatestNoted => self
                .object(s.source)
                .and_then(|o| o.noted.filter(|(turn, _)| *turn == self.turn.number))
                .map_or(0, |(_, n)| n),
            Value::Targets => self.object(s.source).map_or(0, |o| targets_of(o).count() as i32),
            Value::XOf(r) => objects(r, &|o| self.x_of(o)),
            // Whatever has become of them. [CR 608.2i]
            Value::AttackedWith(r) => {
                let who = self.ref_players(r, s);
                let theirs = self.turn.attacked.iter().filter(|a| who.contains(&a.by));
                let mut all: Vec<_> = theirs.map(|a| a.obj).collect();
                all.sort();
                all.dedup();
                all.len() as i32
            }
            Value::Activations { who, what } => {
                let who = self.ref_players(who, s);
                let like = |(p, o): &&(PlayerId, ObjId)| {
                    who.contains(p) && self.has_qualities((*o).into(), what, s)
                };
                self.turn.activations.iter().filter(like).count() as i32
            }
            Value::HowOften { when, during } => self.times_happened(when, during, s),
            Value::HowMany { when, during } => self.different_ones(when, during, s),
            Value::HowMuch { when, during, of_one, to_one } => {
                self.amount_happened(when, (during, *of_one, *to_one), s)
            }
            Value::Half { of, up } => {
                let n = self.value(of, s, it);
                (n + i32::from(*up)).div_euclid(2)
            }
            Value::Share { of, parts, up } => {
                let (n, parts) = (self.value(of, s, it), (*parts).max(1) as i32);
                (n + if *up { parts - 1 } else { 0 }).div_euclid(parts)
            }
            Value::Quotient(of, by) => {
                self.value(of, s, it).div_euclid(self.value(by, s, it).max(1))
            }
            Value::NumberOf(slot, r) => {
                let all = self.ref_players(r, s).into_iter();
                all.filter_map(|p| s.numbers.get(&own_choice(slot, p))).copied().capped_sum()
            }
            // "Double the amount of mana" adds as much as there is. [CR 701.10f]
            Value::Unspent(kind, r) => {
                players(r, &|p| p.mana.iter().filter(|m| m.kind == *kind).count() as i32)
            }
            Value::Count(r) => {
                let mut all = self.refs(r, s);
                // [CR 800.4i]
                if let Ref::All(what) = r {
                    let had = self.had_by_the_departed(what, s).into_iter().map(Entity::Object);
                    all.extend(had.filter(|o| !all.contains(o)).collect::<Vec<_>>());
                }
                all.len() as i32
            }
            Value::UnlockedDoors(r) => objects(r, &|o| self.unlocked_names(o).len() as i32),
            Value::DoorNames(r) => {
                let all = self.refs(r, s).into_iter().filter_map(Entity::object);
                let names: std::collections::BTreeSet<_> =
                    all.flat_map(|o| self.unlocked_names(o)).collect();
                names.len() as i32
            }
            Value::DifferentNames(r) => {
                let all = self.refs(r, s).into_iter().filter_map(Entity::object);
                let names = all.map(|o| self.chars(o).names().collect::<Vec<_>>());
                crate::names::different(&names.filter(|n| !n.is_empty()).collect::<Vec<_>>())
            }
            Value::AsCast(name) => {
                let noted = self.obj(s.source).announced.as_ref();
                noted.and_then(|a| a.numbers.get(&noted_as_cast(name)).copied()).unwrap_or(0)
            }
            Value::Power(r) => objects(r, &|o| self.chars(o).power.unwrap_or(0)),
            Value::BasePower(r) => {
                objects(r, &|o| self.chars(o).base_power_toughness().0.unwrap_or(0))
            }
            Value::BaseToughness(r) => {
                objects(r, &|o| self.chars(o).base_power_toughness().1.unwrap_or(0))
            }
            Value::Toughness(r) => objects(r, &|o| self.chars(o).toughness.unwrap_or(0)),
            Value::ManaValue(r) => objects(r, &|o| self.mana_value(o)),
            Value::ColorsAmong(r) => {
                let all = self.refs(r, s).into_iter().filter_map(Entity::object);
                let mut colors = crate::types::ColorSet::EMPTY;
                colors.extend(all.flat_map(|o| self.chars(o).colors.iter()));
                colors.len() as i32
            }
            Value::PermanentTypesAmong(r) => {
                let all = self.refs(r, s).into_iter().filter_map(Entity::object);
                let types =
                    all.map(|o| self.chars(o).types).fold(CardTypes::EMPTY, CardTypes::union);
                types.iter().filter(|t| CardTypes::of(&[*t]).is_permanent()).count() as i32
            }
            Value::TypesAmong(r) => {
                let all = self.refs(r, s).into_iter().filter_map(Entity::object);
                let types = all.map(|o| self.chars(o).types);
                types.fold(CardTypes::EMPTY, CardTypes::union).len() as i32
            }
            Value::BasicLandTypes(r) => {
                let all = self.refs(r, s).into_iter().filter_map(Entity::object);
                let types = all.flat_map(|o| self.chars(o).subtypes.iter());
                let colors = types.filter_map(|t| t.basic_land_color());
                colors.fold(ColorSet::EMPTY, |all, c| all.union(EnumSet::of(&[c]))).len() as i32
            }
            Value::CreatureTypesAmong(r) | Value::PlaneswalkerTypesAmong(r) => {
                let kind = match v {
                    Value::CreatureTypesAmong(_) => SubtypeKind::Creature,
                    _ => SubtypeKind::Planeswalker,
                };
                let all = self.refs(r, s).into_iter().filter_map(Entity::object);
                let types = all.flat_map(|o| self.chars(o).subtypes.iter());
                let types = types.filter(|t| t.kind() == kind);
                types.collect::<std::collections::BTreeSet<_>>().len() as i32
            }
            Value::AmountFor(slot, r) => {
                let all = self.refs(r, s).into_iter();
                all.filter_map(|e| s.numbers.get(&amount_for(slot, e))).copied().capped_sum()
            }
            Value::CounterKinds(r) => {
                let all = self.refs(r, s).into_iter();
                let kinds = all.flat_map(|e| self.kinds_of_counters(e));
                kinds.collect::<std::collections::BTreeSet<_>>().len() as i32
            }
            Value::DifferentCosts(r) => {
                let all = self.refs(r, s).into_iter().filter_map(Entity::object);
                let mut costs = vec![];
                for cost in all.filter_map(|o| self.chars(o).mana_cost.as_ref()) {
                    if !costs.contains(&cost) {
                        costs.push(cost);
                    }
                }
                costs.len() as i32
            }
            Value::TotalToxic(r) => {
                let all = self.refs(r, s).into_iter().filter_map(Entity::object);
                all.map(|o| self.total_toxic(o) as i32).sum()
            }
            Value::Highest(stat, r) => self.stats(*stat, r, s).max().unwrap_or(0),
            Value::Lowest(stat, r) => self.stats(*stat, r, s).min().unwrap_or(0),
            Value::Different(stat, r) => {
                let all: std::collections::BTreeSet<_> = self.stats(*stat, r, s).collect();
                all.len() as i32
            }
            Value::Most { of, each } => {
                let one = |e: Entity| {
                    let mut s = s.clone();
                    s.slots.insert(crate::layers::IT.into(), vec![e]);
                    self.value(each, &s, Some(e))
                };
                self.refs(of, s).into_iter().map(one).max().unwrap_or(0)
            }
            Value::MostOfOneType(r) => {
                let all = self.refs(r, s).into_iter().filter_map(Entity::object);
                let mut each = std::collections::BTreeMap::new();
                for o in all {
                    let types = self.chars(o).subtypes.iter();
                    for t in types.filter(|t| t.kind() == SubtypeKind::Creature) {
                        *each.entry(*t).or_insert(0) += 1;
                    }
                }
                each.into_values().max().unwrap_or(0)
            }
            Value::ManaSymbols(of, r) => {
                let of = crate::types::EnumSet::of(of);
                objects(r, &|o| {
                    self.chars(o).mana_cost.as_ref().map_or(0, |c| c.symbols_of(of) as i32)
                })
            }
            Value::TimesMutated(r) => {
                objects(r, &|o| self.merged_parts(self.obj(o)).len().saturating_sub(1) as i32)
            }
            Value::ColorCount(r) => objects(r, &|o| self.chars(o).colors.len() as i32),
            Value::Life(r) => players(r, &|p| p.life),
            Value::HandSize(r) => players(r, &|p| self.hand_size(p) as i32),
            Value::AsTurnBegan(what, r) => {
                let all = self.ref_players(r, s).into_iter();
                all.filter_map(|p| self.turn.dawn.get(p.index()))
                    .map(|p| p.total(*what))
                    .capped_sum()
            }
            // Those that a team shares count once. [CR 810.10a]
            Value::Counters(kind, r) if self.config.shares_poison() && *kind == *POISON => {
                let teams = self.pools(&self.ref_players(r, s));
                teams.iter().map(|v| self.counters_on(v[0].into(), kind) as i32).capped_sum()
            }
            Value::Counters(kind, r) => {
                let Some(kind) = self.chosen_kind(kind, s) else { return 0 };
                let all = self.refs(r, s).into_iter();
                all.map(|e| self.counters_on(e, &kind) as i32).capped_sum()
            }
            Value::AllCounters(r) => {
                let all = self.refs(r, s).into_iter();
                let of = |e| match e {
                    Entity::Object(o) => &self.obj(o).counters,
                    Entity::Player(p) => &self.player(p).counters,
                };
                all.flat_map(|e| of(e).values().map(|n| *n as i32)).capped_sum()
            }
            Value::Stickers { letters: Some(n), on, .. } => {
                objects(on, &|o| self.short_names(o, *n))
            }
            Value::Stickers { kind, on, letters: None, at_least: 0, begins: None } => {
                objects(on, &|o| {
                    let of = |k: &StickerKind| {
                        self.stickers_on(o).filter(|s| s.what.kind() == *k).count()
                    };
                    kind.as_ref().map_or(self.obj(o).stickers.len(), of) as i32
                })
            }
            Value::Stickers { on, at_least, begins, .. } => {
                let first = begins.as_ref().map(|slot| match self.chosen(slot, s) {
                    Some(Chosen::Named(letter)) => letter.to_lowercase(),
                    _ => String::new(),
                });
                objects(on, &|o| self.names_like(o, *at_least as usize, first.as_deref()))
            }
            Value::StickerLetters { letters, on } => objects(on, &|o| self.letters_on(o, letters)),
            Value::UniqueVowels(slot) => {
                s.numbers.get(slot).map_or(0, |n| self.unique_vowels(s.you, *n as usize))
            }
            Value::StickerPower(on) => objects(on, &|o| self.sticker_size(o).0),
            Value::StickerToughness(on) => objects(on, &|o| self.sticker_size(o).1),
            Value::Noted(card) => self.highest_noted(s.you, card),
            Value::Visited(r) => {
                let who = self.ref_players(r, s);
                let theirs = self.turn.visited.iter().filter(|(p, _)| who.contains(p));
                theirs.map(|(_, o)| o).collect::<std::collections::BTreeSet<_>>().len() as i32
            }
            // [CR 607.2e, 706.8c]
            Value::Rolled(slot, rolls) => {
                let each = (1..).map_while(|i| s.numbers.get(&*format!("{slot} {i}")));
                let shows = |n: &&i32| match rolls {
                    crate::card::Rolls::Even => *n % 2 == 0,
                    crate::card::Rolls::Odd => *n % 2 != 0,
                    crate::card::Rolls::Is(cmp, x) => cmp.holds(**n, *x),
                };
                each.filter(shows).count() as i32
            }
            Value::MostStoredAlike => {
                let dice = self.links(s).map_or(&[][..], |l| &l.dice);
                let alike = |n: i32| dice.iter().filter(|d| d.1 == n).count();
                dice.iter().map(|d| alike(d.1)).max().unwrap_or(0) as i32
            }
            Value::Stored(name) => {
                let linked = || self.links(s)?.numbers.get(name);
                s.numbers.get(name).or_else(linked).copied().unwrap_or(0)
            }
            Value::TimesPaid(name) => self.times_paid(name, s),
            Value::ManaSpent(kind) => self
                .paid_costs(s, |a| Some(a.spent.iter().filter(|m| m.kind == *kind).count() as u32)),
            Value::SpentOnX(kind) => {
                self.paid_costs(s, |a| Some(a.on_x.iter().filter(|k| *k == kind).count() as u32))
            }
            Value::SpentOn(r) => {
                let of = self.refs(r, s).into_iter().filter_map(Entity::object);
                let spent = |o| self.obj(o).announced.as_ref().map_or(0, |a| a.spent.len());
                of.map(spent).sum::<usize>() as i32
            }
            Value::PaidOn(r, what) => {
                let of = self.refs(r, s).into_iter().filter_map(Entity::object);
                let paid = of.filter_map(|o| self.obj(o).announced.as_ref());
                paid.filter_map(|a| a.numbers.get(&what.slot())).sum()
            }
            Value::TriggeringMana(of) => {
                s.cause.mana.iter().filter(|m| of.contains(m)).count() as i32
            }
            // `changes_for` sees to it.
            Value::ActivationSymbols(_) => 0,
            // [CR 702.179f]
            Value::Level(r) => {
                let all = self.ref_objects(r, s).into_iter();
                all.map(|o| self.obj(o).level.max(1) as i32).sum()
            }
            Value::FinalChapter(r) => {
                // Also of one that is just entering.
                let all = self.refs(r, s).into_iter().filter_map(Entity::object);
                all.map(|o| self.chars(o).final_chapter() as i32).sum()
            }
            Value::Speed(who) => {
                let who = self.ref_players(who, s).into_iter();
                who.map(|p| self.player(p).speed.unwrap_or(0) as i32).sum()
            }
            Value::TimesTempted(who) => {
                let who = self.ref_players(who, s).into_iter();
                who.map(|p| self.player(p).tempted as i32).sum()
            }
            Value::DungeonsCompleted(who) => {
                let who = self.ref_players(who, s).into_iter();
                let names = who.flat_map(|p| &self.player(p).completed);
                names.collect::<std::collections::BTreeSet<_>>().len() as i32
            }
            Value::TimesResolved => {
                let all = &self.turn.resolutions;
                let this =
                    |(o, a, _): &&(ObjId, AbilityId, u32)| (*o, Some(*a)) == (s.source, s.this);
                all.iter().find(this).map_or(0, |(_, _, n)| *n as i32)
            }
            Value::PaidWithLife => self.paid_costs(s, |a| Some(a.for_life)),
            Value::ColorsSpent => self.paid_costs(s, |a| {
                let spent = |c: &Color| a.spent.iter().any(|m| m.kind == (*c).into());
                Some(Color::ALL.iter().filter(|c| spent(c)).count() as u32)
            }),
            Value::ColorsSpentOn(r) => {
                let of = self.refs(r, s).into_iter().filter_map(Entity::object);
                let colors = |o| {
                    let a = self.obj(o).announced.as_ref();
                    let spent = |c: &&Color| {
                        a.is_some_and(|a| a.spent.iter().any(|m| m.kind == (**c).into()))
                    };
                    Color::ALL.iter().filter(spent).count()
                };
                of.map(colors).sum::<usize>() as i32
            }
            Value::DamageTaken(who) => {
                self.ref_players(who, s).iter().map(|p| self.player(*p).hurt as i32).capped_sum()
            }
            Value::LifeLost(who) => self
                .ref_players(who, s)
                .iter()
                .map(|p| self.player(*p).life_lost as i32)
                .capped_sum(),
            Value::CastBefore(r) => {
                let place = |o| self.turn.cast.iter().position(|(_, c)| *c == o);
                let of = self.refs(r, s).into_iter().filter_map(Entity::object);
                of.filter_map(place).sum::<usize>() as i32
            }
            Value::EarlierCasts { of, who, what } => {
                let who = self.ref_players(who, s);
                let like = |(p, o): &&(PlayerId, ObjId)| {
                    who.contains(p)
                        && self.object(*o).is_some()
                        && self.has_qualities((*o).into(), what, s)
                };
                let of = self.refs(of, s).into_iter().filter_map(Entity::object);
                let cast = &self.turn.cast;
                let places = of.filter_map(|o| cast.iter().position(|(_, c)| *c == o));
                places.map(|n| cast[..n].iter().filter(like).count()).sum::<usize>() as i32
            }
            Value::ModesChosen => {
                let chosen = || self.paid_costs(s, |a| Some(a.modes.len() as u32));
                s.modes.map_or_else(chosen, |n| n as i32)
            }
            Value::StationPower(r) => objects(r, &|o| self.strength(o, PowerUse::Station)),
            Value::Devotion { to, chosen, who } => {
                let of = match chosen.as_ref().and_then(|slot| self.chosen(slot, s)) {
                    Some(Chosen::Word(Word::Color(c))) => vec![*c],
                    _ => to.clone(),
                };
                let of = crate::types::EnumSet::of(&of);
                self.ref_players(who, s).iter().map(|p| self.devotion(*p, of)).sum()
            }
            Value::Party(who) => self.ref_players(who, s).iter().map(|p| self.party(*p)).sum(),
            Value::Descended(who) => {
                self.ref_players(who, s).iter().map(|p| self.player(*p).descended as i32).sum()
            }
            Value::Dilemmas(who) => {
                self.ref_players(who, s).iter().map(|p| self.player(*p).dilemmas as i32).sum()
            }
            Value::Buried => self.turn.buried as i32,
            Value::TurnNumber => self.turn.number as i32,
            Value::TurnsTaken(who) => {
                self.ref_players(who, s).iter().map(|p| self.player(*p).turns as i32).sum()
            }
            Value::SoFar(who, what) => {
                let of = |names: &BTreeMap<Arc<str>, u32>, n: &str| names.get(n).copied();
                let count = |p: &Player| match what {
                    SoFar::Casts => p.cast_names.values().sum::<u32>() + p.cast_nameless,
                    SoFar::CastsOf(n) => of(&p.cast_names, n).unwrap_or(0),
                    SoFar::Cycled(n) => of(&p.cycled_names, n).unwrap_or(0),
                    SoFar::ExtraTurns => p.extra_turns,
                };
                self.ref_players(who, s).iter().map(|p| count(self.player(*p)) as i32).sum()
            }
            Value::SpentFrom { of, from, snow, colors_of } => {
                let colors = colors_of.as_ref().map(|r| {
                    let of = self.refs(r, s).into_iter().filter_map(Entity::object);
                    of.fold(ColorSet::EMPTY, |all, o| all.union(self.chars(o).colors))
                });
                let like = |m: &&Mana| {
                    (m.snow || !snow)
                        && colors.is_none_or(|all| all.iter().any(|c| m.kind == c.into()))
                        && (from.is_empty()
                            || self.object(m.source).is_some()
                                && self.has_qualities(m.source.into(), from, s))
                };
                let of = self.refs(of, s).into_iter().filter_map(Entity::object);
                let spent = of.filter_map(|o| self.obj(o).announced.as_ref());
                spent.map(|a| a.spent.iter().filter(like).count()).sum::<usize>() as i32
            }
            Value::MostOfOneName(r) => {
                let all: Vec<ObjId> =
                    self.refs(r, s).into_iter().filter_map(Entity::object).collect();
                let names = all.iter().flat_map(|o| self.chars(*o).names());
                let alike = |n: &str| {
                    all.iter().filter(|o| self.has_name(self.chars(**o), n)).count() as i32
                };
                names.map(alike).max().unwrap_or(0)
            }
            Value::TriggeringAmount => s.cause.amount,
            Value::TriggeringMost => s.cause.most.unwrap_or(s.cause.amount),
            Value::LifeOtherwise => s.cause.life,
            Value::Divided => it.map_or(0, |it| s.share(it)),
            Value::Sum(v) => v.iter().map(|v| self.value(v, s, it)).fold(0, i32::saturating_add),
            Value::If(c, a, b) => self.value(if self.holds(c, s) { a } else { b }, s, it),
            Value::Max(v) => v.iter().map(|v| self.value(v, s, it)).max().unwrap_or(0),
            Value::Min(v) => v.iter().map(|v| self.value(v, s, it)).min().unwrap_or(0),
            Value::Times(n, v) => self.value(v, s, it).saturating_mul(*n),
            Value::Product(all) => {
                all.iter().map(|v| self.value(v, s, it)).fold(1, i32::saturating_mul)
            }
        }
    }
    /// A number in what something has to be like, which can be about that itself: `Slot("candidate")`.
    /// "With mana value less than or equal to the number of cards in its controller's graveyard."
    fn own_value(&self, v: &Value, s: &Scope, candidate: ObjId) -> i32 {
        if matches!(v, Value::N(_) | Value::X | Value::Stored(_) | Value::TriggeringAmount) {
            return self.value(v, s, None);
        }
        let mut s = s.clone();
        s.slots.insert("candidate".into(), vec![candidate.into()]);
        self.value(v, &s, None)
    }
    fn times_paid(&self, name: &Slot, s: &Scope) -> i32 {
        let name = paid_as(name, s.given);
        let more = s.assumed.iter().filter(|n| **n == name).count() as i32;
        self.paid_costs(s, |a| a.paid.get(&name).copied()) + more
    }
    /// Something about how the source was cast. [CR 607.2i, 607.2j, 400.7d]
    fn paid_costs(&self, s: &Scope, f: impl Fn(&Announced) -> Option<u32>) -> i32 {
        self.obj(s.source).announced.as_deref().and_then(f).unwrap_or(0) as i32
    }
    /// The game with this source as it was when it dealt damage.
    fn with_past(&self, h: &Hit) -> Game {
        let mut g = self.clone();
        let it = g.objects.get_mut(h.source);
        it.departed = None;
        it.controller = Some(h.by);
        it.current = Some(h.chars.clone());
        g
    }
    /// A number of things, which can't be negative. [CR 107.1b]
    pub(crate) fn count(&self, v: &Value, s: &Scope) -> usize {
        self.value(v, s, None).max(0) as usize
    }

    /// Counters on a player or object; with last-known information if it has left.
    pub fn counters(&self, on: Entity) -> &Counters {
        match on {
            Entity::Player(p) => &self.player(p).counters,
            Entity::Object(o) => &self.obj(o).counters,
        }
    }
    pub(crate) fn counters_on(&self, on: Entity, kind: &CounterKind) -> u32 {
        self.counters(on).get(kind).copied().unwrap_or(0)
    }

    /// Whether it entered the battlefield this turn.
    pub(crate) fn entered_now(&self, o: &Object) -> bool {
        o.zone == Zone::Battlefield && o.arrived >= self.player(self.turn.active).turn_began
    }
    /// The value of X of something on the stack. Anywhere else it is 0.
    /// [CR 107.3e, 107.3g]
    pub(crate) fn x_of(&self, id: ObjId) -> i32 {
        let on_stack = |o: &&Object| o.zone == Zone::Stack;
        let announced = Some(self.obj(id)).filter(on_stack).and_then(|o| o.announced.as_ref());
        announced.and_then(|a| a.x).unwrap_or(0)
    }
    /// [CR 202.3e, 107.3g]
    pub fn mana_value(&self, id: ObjId) -> i32 {
        // Of its front face, unless it is a copy of something. [CR 202.3b, 712.6d]
        let o = self.obj(id);
        // [CR 202.3c, 713.5c, 731.2a]
        if let ObjKind::Merged(m) = &o.kind
            && o.face_down.is_none()
            && o.copiable.is_none()
        {
            return self.merged_mana_value(m) as i32;
        }
        if o.face_down.is_none()
            && o.copiable.is_none()
            && let Some(front) = self.front_of_back(o)
        {
            return front.mana_value(self.x_of(id) as u32) as i32;
        }
        self.chars(id).mana_value(self.x_of(id) as u32) as i32
    }

    // ---- Mana ----

    // [CR 106.3, 107.4h]
    pub(crate) fn mana_from(&self, kind: ManaType, source: ObjId) -> Mana {
        let snow = self.chars(source).supertypes.contains(Supertype::Snow);
        Mana { kind, source, snow, rider: None, keep: None }
    }

    /// With "the chosen type" filled in, since the mana can outlast its source. [CR 106.6]
    pub(crate) fn settled_spending(&self, on: &[Spending], s: &Scope) -> Vec<Spending> {
        let settle = |f: &Filter| match f {
            Filter::Chosen(slot) => self.chosen_quality(slot, s),
            f => f.clone(),
        };
        let all = |v: &Vec<Filter>| v.iter().map(settle).collect();
        on.iter()
            .map(|on| match on {
                Spending::Cast(v) => Spending::Cast(all(v)),
                Spending::Activate(v) => Spending::Activate(all(v)),
                Spending::Word(k) => Spending::Word(*k),
                Spending::ForX
                | Spending::ForColorless
                | Spending::Upkeep
                | Spending::NotGeneric => on.clone(),
                Spending::AnyOf(v) => Spending::AnyOf(self.settled_spending(v, s)),
                Spending::AllOf(v) => Spending::AllOf(self.settled_spending(v, s)),
                Spending::Special { of, what } => Spending::Special { of: *of, what: all(what) },
                Spending::Except(e) => {
                    let one = self.settled_spending(std::slice::from_ref(e), s);
                    Spending::Except(Box::new(one.into_iter().next().expect("there is one")))
                }
            })
            .collect()
    }
    /// Whether this is what mana from `source` is about. [CR 106.6]
    pub(crate) fn is_spent_on(&self, on: &Spending, m: &Mana, s: &Scope) -> bool {
        let filters = match (on, s.paying) {
            (Spending::Except(not), _) => return !self.is_spent_on(not, m, s),
            (Spending::NotGeneric, _) => return true,
            (Spending::AnyOf(v), _) => return v.iter().any(|on| self.is_spent_on(on, m, s)),
            (Spending::AllOf(v), _) => return v.iter().all(|on| self.is_spent_on(on, m, s)),
            (Spending::Word(k), Paying::Activate { word, .. }) => {
                return word.is_some_and(|w| w.is(*k));
            }
            // Also what is paid while a keyword's triggered ability resolves, as for cumulative
            // upkeep. [CR 702.24a]
            (Spending::Word(k), Paying::Else | Paying::Upkeep) => {
                let c = self.object(s.source).map(|_| self.chars(s.source));
                let word = c.and_then(|c| c.keyword_of(c.position(s.this?)?));
                return word.is_some_and(|w| w.is(*k));
            }
            (Spending::ForX, Paying::Cast) => &vec![Filter::HasX],
            (Spending::ForX, Paying::Activate { x, .. }) => return x,
            (Spending::ForColorless, _) => return s.colorless,
            (Spending::Upkeep, now) => return now == Paying::Upkeep,
            (Spending::Special { of, what }, Paying::Special(now)) if of.covers(now) => what,
            (Spending::Cast(f), Paying::Cast)
            | (Spending::Activate(f), Paying::Activate { .. }) => f,
            _ => return false,
        };
        // Costs that are only being considered count as paid. [CR 601.2b]
        fn paid(f: &Filter, s: &Scope) -> Filter {
            let all = |v: &[Filter]| v.iter().map(|f| paid(f, s)).collect();
            match f {
                Filter::PaidFor(n) if s.assumed.iter().any(|p| is_paid_as(p, n)) => {
                    Filter::AllOf(vec![])
                }
                Filter::OneOf(v) => Filter::OneOf(all(v)),
                Filter::AllOf(v) => Filter::AllOf(all(v)),
                f => f.clone(),
            }
        }
        let scope = Scope::new(m.source, s.you);
        if s.assumed.is_empty() {
            return self.has_qualities(s.source.into(), filters, &scope);
        }
        let filters: Vec<_> = filters.iter().map(|f| paid(f, s)).collect();
        self.has_qualities(s.source.into(), &filters, &scope)
    }
    /// What mana has to be from, if the alternative cost that is being paid says so.
    pub(crate) fn only_from(&self, s: &Scope) -> Option<&[Filter]> {
        self.chars(s.source).abilities.iter().find_map(|a| match a {
            Ability::AlternativeCost { name: Some(name), only_from, .. }
                if !only_from.is_empty() =>
            {
                (self.times_paid(name, s) > 0).then_some(&only_from[..])
            }
            _ => None,
        })
    }
    /// What has to have produced the mana for this spell, if it says so.
    pub(crate) fn makers_of(&self, s: &Scope) -> Option<&Vec<Filter>> {
        if s.paying != Paying::Cast {
            return None;
        }
        self.chars(s.source).abilities.iter().find_map(|a| match a {
            Ability::OnlyManaFrom(what) => Some(what),
            _ => None,
        })
    }
    /// "You can't spend mana to cast this spell." [CR 118.14, 601.2h]
    pub(crate) fn takes_no_mana(&self, s: &Scope) -> bool {
        s.paying == Paying::Cast
            && self.chars(s.source).abilities.contains(&Ability::CastWithoutMana)
    }
    /// Whether it may be spent on this. [CR 106.6]
    pub(crate) fn may_spend(&self, m: &Mana, s: &Scope) -> bool {
        // "Spend only mana produced by Treasures to cast it this way."
        if self.takes_no_mana(s)
            || s.paying == Paying::Cast
                && self.only_from(s).is_some_and(|only| {
                    let of = m.source;
                    self.object(of).is_none() || !self.has_qualities(of.into(), only, s)
                })
        {
            return false;
        }
        let from = |what: &Vec<Filter>| {
            self.object(m.source).is_some() && self.has_qualities(m.source.into(), what, s)
        };
        self.makers_of(s).is_none_or(from)
            && m.rider.as_ref().is_none_or(|r| {
                r.only.is_empty() || r.only.iter().any(|on| self.is_spent_on(on, m, s))
            })
    }

    /// The types there are to choose among. [CR 106.5]
    pub(crate) fn palette(&self, p: &Palette, s: &Scope) -> Vec<ManaType> {
        self.palette_with(p, s, &mut Producers::new())
    }
    /// The same, going on from what has been worked out before in this state.
    pub(crate) fn palette_with(
        &self,
        p: &Palette,
        s: &Scope,
        known: &mut Producers,
    ) -> Vec<ManaType> {
        let colors = || <Color as Flag>::ALL.iter().copied();
        match p {
            Palette::These(v) => v.clone(),
            Palette::AnyColor => colors().map(ManaType::from).collect(),
            Palette::CommanderIdentity => {
                let all = self.identity(s.you).unwrap_or_default();
                all.iter().map(ManaType::from).collect()
            }
            Palette::Chosen(slot) => match self.chosen(slot, s) {
                Some(Chosen::Word(Word::Color(c))) => vec![(*c).into()],
                // See `Words::ManaSpent`.
                Some(Chosen::Named(w)) => {
                    let all = <ManaType as Flag>::ALL.iter().copied();
                    all.filter(|k| format!("{k:?}") == **w).collect()
                }
                _ => vec![],
            },
            Palette::Circled => self.chars(s.source).circled.iter().map(|c| (*c).into()).collect(),
            Palette::Noted(card) => {
                let is = |c: &Color| self.words_noted(s.you, card).any(|w| format!("{c:?}") == **w);
                colors().filter(is).map(ManaType::from).collect()
            }
            Palette::Triggering => {
                let made = |k: &ManaType| s.cause.mana.contains(k);
                <ManaType as Flag>::ALL.iter().copied().filter(made).collect()
            }
            Palette::ColorsOf(r) => {
                let objects: Vec<_> =
                    self.refs(r, s).into_iter().filter_map(Entity::object).collect();
                let some = |c: &Color| objects.iter().any(|o| self.chars(*o).colors.contains(*c));
                colors().filter(some).map(ManaType::from).collect()
            }
            Palette::CouldProduce { what, colors_only } => {
                let from: Vec<_> =
                    self.refs(what, s).into_iter().filter_map(Entity::object).collect();
                self.find_producers(&from, known);
                could_be(&from, &Kept::colors(*colors_only), known).iter().collect()
            }
            Palette::AnyOf(v) => {
                let mut out = vec![];
                for k in v.iter().flat_map(|p| self.palette_with(p, s, known)) {
                    if !out.contains(&k) {
                        out.push(k);
                    }
                }
                out
            }
        }
    }

    /// Whether a permanent could produce mana of this type. [CR 106.7]
    fn could_produce(&self, id: ObjId, kind: ManaType) -> bool {
        let mut known = Producers::new();
        self.find_producers(&[id], &mut known);
        known[&id].makes.contains(kind)
    }
    /// Work out what these permanents could produce, and those they depend on. Begin
    /// with what each makes by itself, and go on until nothing changes, so that those
    /// that depend only on each other make nothing. [CR 106.7]
    fn find_producers(&self, ids: &[ObjId], known: &mut Producers) {
        let mut todo = ids.to_vec();
        let mut changed = false;
        while let Some(id) = todo.pop() {
            if !known.contains_key(&id) {
                let p = self.producer(id, known);
                todo.extend(p.from.iter().flat_map(|(from, _)| from));
                known.insert(id, p);
                changed = true;
            }
        }
        while changed {
            changed = false;
            for id in known.keys().copied().collect::<Vec<_>>() {
                let mut makes = known[&id].makes;
                for (from, kept) in &known[&id].from {
                    makes.extend(could_be(from, kept, known).iter());
                }
                changed |= makes != known[&id].makes;
                known.get_mut(&id).expect("it is there").makes = makes;
            }
        }
    }
    /// The abilities of a permanent, whatever they cost.
    fn producer(&self, id: ObjId, known: &mut Producers) -> Producer {
        let c = self.chars(id);
        let o = self.obj(id);
        let s = Scope::new(id, o.controller.unwrap_or(o.owner));
        let mut out = Producer { makes: EnumSet::EMPTY, from: vec![] };
        let activated = c.activated().map(|(_, a)| (&a.body, &a.cost[..]));
        for (body, cost) in activated.chain(c.triggered().map(|(_, a)| (&a.body, &[][..]))) {
            let s = self.as_if_paid(cost, s.clone());
            let (mut one, count) = self.produced_by(body, &s, known);
            if cost.contains(&Cost::Tap) && count > 0 {
                self.replace_what_is_produced(&mut one, id, &s, count, known);
            }
            out.makes.extend(one.makes.iter());
            out.from.extend(one.from);
        }
        out
    }
    /// The same scope, with what could be untapped as this cost: "one mana of any type that land
    /// could produce" is asked before it has been paid. [CR 106.7]
    pub(crate) fn as_if_paid(&self, cost: &[Cost], mut s: Scope) -> Scope {
        for c in cost {
            if let Cost::UntapTapped(pick) = c
                && let Pick { what, slot: Some(slot), .. } = &**pick
            {
                let tapped = |e: &Entity| e.object().is_some_and(|o| self.obj(o).tapped);
                let all = self.find(what, &s).into_iter().filter(tapped).collect();
                s.slots.insert(slot.clone(), all);
            }
        }
        s
    }
    /// The effects that say what is produced instead when this is tapped for that much mana. All of
    /// them apply, in any order, and what the last one says is what is produced. [CR 106.7, 106.12b]
    fn replace_what_is_produced(
        &self,
        made: &mut Producer,
        id: ObjId,
        s: &Scope,
        mut count: usize,
        known: &mut Producers,
    ) {
        let mut all = vec![];
        for w in self.working(&[Has::Replace]) {
            let Ability::Replace(r) = w.ability else { continue };
            let (from, who, at_least) = match &r.would {
                Would::Mana { from, who, at_least } => (&from[..], who, at_least),
                Would::AddsMana { who } => (&[][..], who, &1),
                _ => continue,
            };
            let scope = w.scope();
            let applies = self.ref_players(who, &scope).contains(&s.you)
                && self.has_qualities(id.into(), from, &scope)
                && r.only_if.as_ref().is_none_or(|c| self.holds(c, &scope));
            if applies {
                for does in &r.does {
                    if let Instead::ManaTimes(n) = does {
                        count *= *n as usize;
                    }
                }
                all.push((*at_least, &r.does, scope));
            }
        }
        let mut instead: Option<Producer> = None;
        for (_, does, scope) in all.iter().filter(|x| count >= x.0 as usize) {
            for (palette, chosen) in does.iter().flat_map(Instead::mana_instead) {
                let new = Producer { makes: EnumSet::EMPTY, from: vec![] };
                let to = instead.get_or_insert(new);
                match palette {
                    _ if chosen => to.makes.extend(self.palette(&Palette::AnyColor, scope)),
                    _ => self.may_make(palette, scope, known, to),
                }
            }
        }
        // "Instead of any other color". The same twice does nothing more.
        let mut steps: Vec<(Types, Types)> = vec![];
        for (_, does, scope) in all.iter().filter(|x| count >= x.0 as usize) {
            for does in does.iter() {
                let Instead::ManaOf { of, rather_than, .. } = does else { continue };
                let to = self.palette(of, scope).into_iter().collect();
                let step = (Types::of(rather_than), to);
                if !rather_than.is_empty() && !steps.contains(&step) && steps.len() < MOST_STEPS {
                    steps.push(step);
                }
            }
        }
        // What replaces all of it may be the last one.
        let last = instead.is_some();
        if let Some(instead) = instead {
            *made = instead;
        }
        if steps.is_empty() {
            return;
        }
        let mut makes = if last { made.makes } else { Types::EMPTY };
        made.makes.iter().for_each(|t| makes.extend(become_of(t, &steps).iter()));
        let mut from = if last { made.from.clone() } else { vec![] };
        for (of, kept) in &made.from {
            let mut kept = kept.clone();
            kept.instead.extend(steps.iter().copied());
            from.push((of.clone(), kept));
        }
        *made = Producer { makes, from };
    }
    /// Add what one of these types can be, or what that depends on. [CR 106.7]
    fn may_make(&self, of: &Palette, s: &Scope, known: &mut Producers, out: &mut Producer) {
        match of {
            Palette::CouldProduce { what, colors_only } => {
                let from = self.refs(what, s).into_iter().filter_map(Entity::object);
                out.from.push((from.collect(), Kept::colors(*colors_only)));
            }
            Palette::AnyOf(v) => v.iter().for_each(|p| self.may_make(p, s, known, out)),
            _ => out.makes.extend(self.palette_with(of, s, known)),
        }
    }
    /// What this adds and how much, before anything replaces it.
    fn produced_by(&self, body: &Body, s: &Scope, known: &mut Producers) -> (Producer, usize) {
        let mut todo: Vec<&Effect> = body.all_effects().collect();
        let mut out = Producer { makes: EnumSet::EMPTY, from: vec![] };
        let mut n = 0;
        while let Some(e) = todo.pop() {
            match e {
                Effect::AddMana(v) | Effect::AddManaTo { mana: v, .. } => {
                    n += v.len();
                    out.makes.extend(v.iter().copied());
                }
                Effect::AddManaOf { choices, count, .. } if self.count(count, s) > 0 => {
                    n += self.count(count, s);
                    self.may_make(choices, s, known, &mut out);
                }
                Effect::If { cond, then, or_else } => {
                    todo.extend(if self.holds(cond, s) { &**then } else { &**or_else });
                }
                _ => todo.extend(e.nested()),
            }
        }
        (out, n)
    }

    pub(crate) fn holds(&self, c: &Condition, s: &Scope) -> bool {
        match c {
            Condition::Compare(a, cmp, b) => {
                cmp.holds(self.value(a, s, None), self.value(b, s, None))
            }
            Condition::Exists(f) => !self.find(f, s).is_empty(),
            Condition::Is(r, f) => {
                let v = self.refs(r, s);
                !v.is_empty() && v.iter().all(|e| self.has_qualities(*e, f, s))
            }
            Condition::HasActivated(r, word) => {
                let who = self.ref_players(r, s);
                self.turn.activated.iter().any(|(p, w)| who.contains(p) && w.is(*word))
            }
            Condition::Discarded(r) => {
                self.ref_players(r, s).into_iter().any(|p| self.player(p).discarded)
            }
            // [CR 607.2i, 607.4]
            Condition::Paid(name) => self.times_paid(name, s) > 0,
            Condition::Ignores(who) => {
                let who = self.ref_players(who, s);
                self.turn.ignored.iter().any(|(p, obj, _)| *obj == s.source && who.contains(p))
            }
            Condition::IsResolving(what) => {
                let now = self.resolving.filter(|o| self.present(*o).is_some());
                now.is_some_and(|o| self.ref_objects(what, s).contains(&o))
            }
            Condition::Announcing { who, what, word } => {
                self.announcing().is_some_and(|(by, of, with)| {
                    let fits = word.map_or(with.is_none(), |k| with.is_some_and(|w| w.is(k)));
                    fits && self.ref_players(who, s).contains(&by)
                        && self.has_qualities(of.into(), what, s)
                })
            }
            Condition::SoAsCast(name) => {
                let noted = self.obj(s.source).announced.as_ref();
                noted.is_some_and(|a| a.numbers.contains_key(&noted_as_cast(name)))
            }
            Condition::NotedWord(card, word) => self.words_noted(s.you, card).any(|w| w == word),
            Condition::WholePool => self.player(s.you).whole_pool,
            Condition::CanSearchLibrary => self.holds(&Condition::CanSearchTheirs(Ref::You), s),
            Condition::CanSearchTheirs(who) => {
                let may = |p| !self.zones_to_search(p, p, &[Zone::Library], s.you).is_empty();
                self.ref_players(who, s).into_iter().any(may)
            }
            Condition::WouldDestroy { spell, which } => {
                let spell = self.ref_objects(spell, s).first().copied();
                spell.is_some_and(|o| self.would_destroy(o, which, s))
            }
            Condition::WasCast(by) => {
                let by = self.ref_players(by, s);
                let of = self.obj(s.source).announced.as_deref().and_then(|a| a.cast_by);
                of.is_some_and(|p| by.contains(&p))
            }
            Condition::Happened { when, during } => self.times_happened(when, during, s) > 0,
            Condition::HasHit(what) => self.turn.hits.iter().any(|h| {
                h.by == s.you && self.with_past(h).has_qualities(h.source.into(), what, s)
            }),
            // [CR 307.5a]
            Condition::CastAtOwnTime => {
                self.obj(s.source).announced.as_ref().is_some_and(|a| a.own_time)
            }
            Condition::WasCastFrom(z) => {
                let o = self.obj(s.source);
                // It isn't a spell yet, but would be cast from there.
                let about_to = s.paying == Paying::Cast && o.zone != Zone::Stack;
                let from = o.announced.as_deref().and_then(|a| a.cast_from);
                from.or(about_to.then_some(o.zone)) == Some(*z)
            }
            Condition::Chose(slot, word) => {
                let is = |name: &str| name.eq_ignore_ascii_case(word);
                match self.chosen(slot, s) {
                    Some(Chosen::Named(w)) => w == word,
                    Some(Chosen::Word(Word::Color(c))) => is(&format!("{c:?}")),
                    Some(Chosen::Word(Word::CardType(t))) => is(&format!("{t:?}")),
                    _ => false,
                }
            }
            Condition::TurnOf(r) => self.ref_players(r, s).into_iter().any(|p| self.has_turn(p)),
            Condition::During(step) => self.turn.step == *step,
            Condition::Combat { during, before, after } => {
                before.is_none_or(|step| self.is_before(step, *during))
                    && after.is_none_or(|step| self.is_after(step, *during))
                    && (!during || self.turn.step.is_combat())
            }
            Condition::SorceryTime(who) => {
                self.ref_players(who, s).into_iter().any(|p| self.is_sorcery_time(p))
            }
            Condition::Was(d) => {
                let a = self.obj(s.source).announced.as_deref();
                a.is_some_and(|a| a.was.contains(*d))
            }
            Condition::HasDone(who, acts) => {
                let who = self.ref_players(who, s);
                let done = |p, act: &Act| self.turn.done.contains(&(p, *act));
                who.into_iter().any(|p| acts.iter().all(|a| done(p, a)))
            }
            Condition::FirstOfItsName => {
                let c = self.chars(s.source);
                self.player(s.you).resolved.get(c.same_as.as_ref().unwrap_or(&c.name))
                    == Some(&false)
            }
            Condition::LeftNow { except } => {
                self.turn.left.iter().any(|t| except.iter().all(|x| !t.contains(x)))
            }
            Condition::CastNow(k) => self.turn.cast_for.iter().any(|w| w.is(*k)),
            Condition::After(step) => {
                let begun = &self.turn.begun;
                begun.iter().position(|s| s.step == *step).is_some_and(|i| i + 1 < begun.len())
            }
            Condition::Completed(r, name) => {
                self.ref_players(r, s).iter().any(|p| self.player(*p).completed.contains(name))
            }
            Condition::Time(t) => self.time == Some(*t),
            Condition::FirstCombat => {
                self.turn.step.is_combat() && self.first_combat() == Some(self.turn.phase)
            }
            Condition::ExtraTurn => self.turn.rounds.extra,
            Condition::Held(r, title) => {
                let held = self.turn.titles_before.get(title);
                held.is_some_and(|p| self.ref_players(r, s).contains(p))
            }
            Condition::AnyOf(v) => v.iter().any(|c| self.holds(c, s)),
            Condition::AllOf(v) => v.iter().all(|c| self.holds(c, s)),
            Condition::Not(c) => !self.holds(c, s),
        }
    }

    /// This number of each of them that has it.
    fn stats(&self, stat: Stat, r: &Ref, s: &Scope) -> impl Iterator<Item = i32> {
        self.stats_of(stat, self.refs(r, s))
    }
    pub(crate) fn stats_of(&self, stat: Stat, all: Vec<Entity>) -> impl Iterator<Item = i32> {
        all.into_iter().filter_map(move |e| match (stat, e) {
            (Stat::Life, Entity::Player(p)) => Some(self.player(p).life),
            (Stat::Speed, Entity::Player(p)) => Some(self.player(p).speed.unwrap_or(0) as i32),
            (Stat::Power, Entity::Object(o)) => self.chars(o).power,
            (Stat::Toughness, Entity::Object(o)) => self.chars(o).toughness,
            (Stat::ManaValue, Entity::Object(o)) => Some(self.mana_value(o)),
            (Stat::Symbols(kind), Entity::Object(o)) => Some(self.symbols(o, kind)),
            _ => None,
        })
    }

    /// All players and objects matching, players first.
    pub(crate) fn find(&self, filters: &[Filter], s: &Scope) -> Vec<Entity> {
        // What something happened to can be a spell that has resolved since. [CR 608.2i]
        if let [Filter::Among(r @ Ref::Past { .. }), rest @ ..] = filters {
            let mut all = self.refs(r, s);
            all.retain(|e| rest.iter().all(|f| self.quality(*e, f, s)));
            return all;
        }
        // Who these are doesn't depend on who is asked about: "equipped creature", for example.
        let (among, rest) = match filters {
            [Filter::Among(r), rest @ ..] => (Some(self.refs(r, s)), rest),
            _ => (None, filters),
        };
        let is = |e: &Entity| {
            among.as_ref().is_none_or(|v| v.contains(e))
                && self.may_have_qualities(*e, filters, s)
                && rest.iter().all(|f| self.quality(*e, f, s))
        };
        let mut out: Vec<Entity> = self.apnap().map(Entity::Player).filter(is).collect();
        let mut look = vec![];
        zones(filters, &mut look);
        if look.is_empty() {
            look.push(Zone::Battlefield);
        }
        for z in look {
            let lists: Vec<&[ObjId]> = match z {
                Zone::Library
                | Zone::Hand
                | Zone::Graveyard
                | Zone::Outside
                | Zone::Attractions
                | Zone::Schemes => self.apnap().map(|p| self.zone(z, p)).collect(),
                // There may be only one. [CR 901.15c]
                Zone::Planes => {
                    let mut decks: Vec<_> = self.apnap().map(|p| self.planar_deck_of(p)).collect();
                    decks.dedup();
                    decks.into_iter().map(|p| self.zone(z, p)).collect()
                }
                _ => vec![self.zone(z, s.you)],
            };
            let is_one = |o: &&ObjId| z != Zone::Exile || !self.is_only_a_copy(**o);
            let ids = lists.into_iter().flatten().filter(is_one);
            let ids = ids.map(|o| Entity::Object(*o));
            out.extend(ids.filter(is));
        }
        out
    }

    /// Whether a present object or player matches, zone included.
    pub(crate) fn matches(&self, e: Entity, filters: &[Filter], s: &Scope) -> bool {
        if let Entity::Player(p) = e
            && !self.is_playing(p)
        {
            return false;
        }
        if let Entity::Object(o) = e {
            let mut ok = vec![];
            zones(filters, &mut ok);
            let Some(o) = self.present(o) else { return false };
            if ok.is_empty() && o.zone != Zone::Battlefield || self.is_only_a_copy(o.id) {
                return false;
            }
        }
        self.has_qualities(e, filters, s)
    }
    /// What is looked for in exile is a card, which the copy of a prepare spell isn't.
    /// [CR 108.2, 723.3c]
    fn is_only_a_copy(&self, o: ObjId) -> bool {
        let o = self.obj(o);
        o.zone == Zone::Exile && matches!(o.kind, ObjKind::Copy(_))
    }

    /// Whether it matches, whatever zone it is in unless one is named. Uses
    /// last-known information for objects that have left.
    pub(crate) fn has_qualities(&self, e: Entity, filters: &[Filter], s: &Scope) -> bool {
        self.may_have_qualities(e, filters, s) && filters.iter().all(|f| self.quality(e, f, s))
    }
    /// Whether these filters can speak of it at all.
    fn may_have_qualities(&self, e: Entity, filters: &[Filter], s: &Scope) -> bool {
        // A player matches only filters that speak of players.
        fn about_players(f: &Filter) -> bool {
            match f {
                Filter::Player
                | Filter::Opponent
                | Filter::Teammate
                | Filter::ActivePlayer
                | Filter::Defending
                | Filter::AnyTarget
                | Filter::This
                | Filter::Among(..)
                | Filter::Life(..)
                | Filter::Controls(..)
                | Filter::HasCards(..)
                | Filter::LostLife(..)
                | Filter::ChoseNumber(..)
                | Filter::ChoseWord(..)
                | Filter::CounterCount(..)
                | Filter::AttackedBy(..)
                | Filter::AttackedLastTurn(..)
                | Filter::Happened {
                    to: crate::card::Party::Player | crate::card::Party::Other,
                    ..
                }
                | Filter::Holds(..)
                | Filter::HurtBy(..)
                | Filter::HurtByNamed(..)
                | Filter::VotedLike(..)
                | Filter::VotedUnlike(..)
                | Filter::SpellsCast(..)
                | Filter::SpellsCastLastTurn(..)
                | Filter::Designated(
                    crate::types::Designation::CitysBlessing
                    | crate::types::Designation::EnduringStory,
                ) => true,
                Filter::OneOf(v) | Filter::AllOf(v) => v.iter().any(about_players),
                _ => false,
            }
        }
        if e.player().is_some() && !filters.iter().any(about_players) {
            return false;
        }
        // For targets, choices, effects, and what triggers or is replaced alike.
        // [CR 801.4, 801.5a, 801.7, 801.7a, 801.8, 801.9, 801.10, 801.11, 801.13b]
        s.beyond || self.reaches(s.you, s.source, e)
    }

    /// Whether any of these has dealt damage to that, a player or a planeswalker.
    fn has_hurt(&self, by: &Ref, whom: Entity, s: &Scope) -> bool {
        let mut by = self.refs(by, s).into_iter().filter_map(Entity::object);
        by.any(|o| self.obj(o).has_hurt.contains(&whom))
    }
    /// The kinds of the counters on this.
    fn kinds_of_counters(&self, e: Entity) -> Vec<CounterKind> {
        let all = match e {
            Entity::Player(p) => &self.player(p).counters,
            Entity::Object(o) => &self.obj(o).counters,
        };
        all.iter().filter(|(_, n)| **n > 0).map(|(k, _)| k.clone()).collect()
    }

    fn is_spell_named(&self, o: ObjId, name: &str) -> bool {
        self.obj(o).zone == Zone::Stack && self.has_name(self.chars(o), name)
    }
    /// How it attacks, or did when it left the battlefield. [CR 603.10a, 608.2h]
    fn attacks_of(&self, id: ObjId) -> impl Iterator<Item = &Attacker> {
        let all = self.turn.attackers.iter().chain(&self.turn.fell_attacking);
        all.filter(move |a| a.obj == id)
    }

    /// Whether this permanent or player could have what a filter says attached to it.
    /// [CR 303.4j, 702.16c, 702.16d]
    fn could_host(&self, host: Entity, f: &Filter, s: &Scope) -> bool {
        let (Filter::HostFor(what) | Filter::HostForAll(what)) = f else { return false };
        // "Enchant creature you control" is about whoever controls the Aura. [CR 109.5]
        let by = |o| self.present(o).and_then(|o| o.controller).unwrap_or(s.you);
        let can = |o: ObjId| self.can_attach(o, host, by(o));
        let mut each = self.refs(what, s).into_iter().filter_map(Entity::object);
        match f {
            Filter::HostFor(_) => each.any(can),
            _ => each.all(can),
        }
    }
    fn quality(&self, e: Entity, f: &Filter, s: &Scope) -> bool {
        match f {
            Filter::Where(c) => {
                let mut s = s.clone();
                s.slots.insert("candidate".into(), vec![e]);
                return self.holds(c, &s);
            }
            Filter::OneOf(v) => return v.iter().any(|f| self.quality(e, f, s)),
            Filter::Happened { when, during, to } => {
                return self.it_happened_to(e, (when, during, *to), s);
            }
            Filter::AllOf(v) | Filter::Bracketed(v) => {
                return v.iter().all(|f| self.quality(e, f, s));
            }
            Filter::Not(f) => return !self.quality(e, f, s),
            Filter::Among(r) => return self.refs(r, s).contains(&e),
            _ => {}
        }
        let id = match e {
            Entity::Player(p) => {
                return match f {
                    Filter::Player | Filter::AnyTarget => true,
                    // It has the ability itself. [CR 702.11c]
                    Filter::This => s.bearer == Some(p),
                    Filter::Life(cmp, v) => cmp.holds(self.player(p).life, self.value(v, s, None)),
                    Filter::NotedPlayer(card) => self.noted_player(s.you, card, p),
                    Filter::Controls(what, cmp, v) => {
                        let theirs = self.controlled_by(p);
                        let n = theirs.filter(|o| self.has_qualities((*o).into(), what, s)).count();
                        cmp.holds(n as i32, self.value(v, s, None))
                    }
                    Filter::ChoseNumber(slot, cmp, v) => {
                        let theirs = s.numbers.get(&own_choice(slot, p));
                        theirs.is_some_and(|n| cmp.holds(*n, self.value(v, s, None)))
                    }
                    Filter::ChoseWord(slot, word) => {
                        let theirs = s.words.get(&own_choice(slot, p));
                        matches!(theirs, Some(Chosen::Named(w)) if w == word)
                    }
                    Filter::LostLife(cmp, v) => {
                        cmp.holds(self.player(p).life_lost as i32, self.value(v, s, None))
                    }
                    Filter::HasCards(zone, cmp, v) => {
                        let n = match zone {
                            Zone::Hand => self.hand_size(self.player(p)),
                            zone => self.zone(*zone, p).len(),
                        };
                        cmp.holds(n as i32, self.value(v, s, None))
                    }
                    Filter::HostFor(_) | Filter::HostForAll(_) => self.could_host(e, f, s),
                    // Those that a team shares count for each of them. [CR 810.10a]
                    Filter::CounterCount(kind, cmp, v) => {
                        cmp.holds(self.counters_on(p.into(), kind) as i32, self.value(v, s, None))
                    }
                    Filter::HasCounter(None) => !self.player(p).counters.is_empty(),
                    Filter::HasCounter(Some(kind)) => self.player(p).counters.contains_key(kind),
                    Filter::Designated(d) => self.player(p).designations.contains(*d),
                    Filter::SpellsCast(cmp, n) => cmp.holds(self.spells_cast(p) as i32, *n),
                    Filter::SpellsCastLastTurn(cmp, n) => {
                        let theirs = self.turn.cast_before.iter().filter(|by| **by == p);
                        cmp.holds(theirs.count() as i32, *n)
                    }
                    // [CR 102.2, 102.3]
                    Filter::Opponent => self.are_opponents(s.you, p),
                    Filter::Teammate => self.are_teammates(s.you, p),
                    Filter::ActivePlayer => self.is_active(p),
                    // [CR 506.2, 802.2]
                    Filter::Defending => self.is_defending(p),
                    Filter::HurtBy(r) => self.has_hurt(r, e, s),
                    Filter::HurtByNamed(name) => self.player(p).hurt_by.contains(name),
                    // [CR 701.38d]
                    Filter::VotedLike(r) | Filter::VotedUnlike(r) => {
                        let who = self.ref_players(r, s);
                        let votes = &s.cause.votes;
                        let theirs =
                            |i: &u32| votes.iter().any(|v| v.1 == *i && who.contains(&v.0));
                        let like = matches!(f, Filter::VotedLike(_));
                        votes.iter().any(|v| v.0 == p && theirs(&v.1) == like)
                    }
                    // [CR 726.5]
                    Filter::Holds(title) => self.titles.get(title) == Some(&p),
                    // [CR 506.1, 608.2i]
                    Filter::AttackedLastCombat(r) => {
                        let you = self.player(s.you);
                        let now = self.turn.step.is_combat() && self.is_active(s.you);
                        let all = if now { &you.attacks_before } else { &you.attacks };
                        let by = self.ref_objects(r, s);
                        all.iter().any(|(o, whom)| *whom == p && by.contains(o))
                    }
                    // [CR 702.121a]
                    Filter::AttackedBy(r) => {
                        let by = self.ref_players(r, s);
                        self.turn.attacked.iter().any(|a| {
                            a.phase == self.turn.phase
                                && a.target == Entity::Player(p)
                                && by.contains(&a.by)
                        })
                    }
                    Filter::AttackedLastTurn(r) => {
                        self.attacked_last_turn(p, &self.ref_players(r, s))
                    }
                    _ => false,
                };
            }
            Entity::Object(id) => id,
        };
        let (o, c) = (self.obj(id), self.chars(id));
        let is_ability = matches!(o.kind, ObjKind::Ability(_));
        match f {
            Filter::OneOf(_)
            | Filter::AllOf(_)
            | Filter::Bracketed(_)
            | Filter::Happened { .. }
            | Filter::Not(_)
            | Filter::Among(_)
            | Filter::Where(_)
            | Filter::AttackedLastCombat(_)
            | Filter::Player
            | Filter::Opponent
            | Filter::Teammate
            | Filter::ActivePlayer
            | Filter::Defending
            | Filter::Life(..)
            | Filter::Controls(..)
            | Filter::HasCards(..)
            | Filter::LostLife(..)
            | Filter::ChoseNumber(..)
            | Filter::ChoseWord(..)
            | Filter::SpellsCast(..)
            | Filter::SpellsCastLastTurn(..)
            | Filter::AttackedBy(..)
            | Filter::AttackedLastTurn(..)
            | Filter::Holds(..)
            | Filter::HurtByNamed(..)
            | Filter::VotedLike(..)
            | Filter::VotedUnlike(..)
            | Filter::NotedPlayer(_)
            | Filter::Spared => false,
            // [CR 115.4]
            Filter::AnyTarget => {
                o.zone == Zone::Battlefield
                    && [CardType::Creature, CardType::Planeswalker, CardType::Battle]
                        .into_iter()
                        .any(|t| c.is(t))
            }
            Filter::In(Zone::Outside) => o.zone == Zone::Outside && self.may_come_in(o),
            Filter::In(z) => o.zone == *z,
            // [CR 205.2b, 205.2c, 300.2]
            Filter::Type(t) => c.is(*t),
            // [CR 205.4c, 205.4g, 305.8]
            Filter::Supertype(t) => c.supertypes.contains(*t),
            Filter::Subtype(t) => c.subtypes.contains(t),
            // Other colors don't matter. [CR 608.2j]
            Filter::Color(x) => c.colors.contains(*x),
            Filter::Colorless => c.colors.is_empty(),
            Filter::SharesColor(r) => {
                let with = self.refs(r, s).into_iter().filter_map(Entity::object);
                let mut with = with.map(|o| self.chars(o).colors);
                with.any(|colors| colors.iter().any(|x| c.colors.contains(x)))
            }
            Filter::SharesColorWithLastSpell => c.colors.intersects(self.turn.last_colors),
            Filter::PhyrexianCost => {
                use crate::types::ManaSymbol::{HybridPhyrexian, Phyrexian};
                let is = |m: &_| matches!(m, Phyrexian(_) | HybridPhyrexian(..));
                c.mana_cost.as_ref().is_some_and(|c| c.0.iter().any(is))
            }
            Filter::SharesCardType(r) | Filter::SharesPermanentType(r) => {
                let any = matches!(f, Filter::SharesCardType(_));
                let mut with = self.refs(r, s).into_iter().filter_map(Entity::object);
                let mine = || {
                    let permanent = |t: &CardType| CardTypes::of(&[*t]).is_permanent();
                    c.types.iter().filter(move |t| any || permanent(t))
                };
                with.any(|o| mine().any(|t| self.chars(o).is(t)))
            }
            Filter::SourceIs(like) => match &o.kind {
                ObjKind::Ability(a) => self.has_qualities(a.source.into(), like, s),
                _ => false,
            },
            Filter::DrawnNow => {
                o.zone == Zone::Hand && o.drawn.is_some_and(|turn| turn == self.turn.number)
            }
            Filter::LastDrawn => {
                let last = self.player(o.owner).last_drawn;
                o.zone == Zone::Hand && last == Some((self.turn.number, o.id))
            }
            Filter::WasCast(by) => {
                let by = self.ref_players(by, s);
                o.announced.as_ref().and_then(|a| a.cast_by).is_some_and(|p| by.contains(&p))
            }
            Filter::PaidFor(name) => o
                .announced
                .as_ref()
                .is_some_and(|a| a.paid.iter().any(|(k, n)| *n > 0 && is_paid_as(k, name))),
            Filter::WasCastFrom(z) => o.announced.as_ref().and_then(|a| a.cast_from) == Some(*z),
            Filter::CostIs(all) => c.mana_cost.as_ref().is_some_and(|m| all.contains(m)),
            Filter::OutsideIdentity => {
                self.identity(s.you).is_some_and(|all| c.colors.iter().any(|x| !all.contains(x)))
            }
            Filter::Pumped => {
                let base = c.base_power_toughness().0;
                c.power.is_some_and(|p| base.is_some_and(|b| p > b))
            }
            Filter::SharesCreatureType(r) | Filter::SharesLandType(r) => {
                let kind = match f {
                    Filter::SharesLandType(_) => SubtypeKind::Land,
                    _ => SubtypeKind::Creature,
                };
                let with = self.refs(r, s).into_iter().filter_map(Entity::object);
                let mut with = with.map(|o| self.chars(o));
                let mine = || c.subtypes.iter().filter(|t| t.kind() == kind);
                with.any(|o| mine().any(|t| o.subtypes.contains(t)))
            }
            Filter::CanGetCounters => self.can_get(id.into()),
            Filter::Has(k) => {
                let though = s.as_though.iter().find(|(o, x, _)| (o, x) == (&id, k));
                though.map_or_else(|| c.with(*k), |t| t.2)
            }
            Filter::Multicolored => c.colors.len() > 1,
            Filter::ColorCount(cmp, n) => cmp.holds(c.colors.len() as i32, self.value(n, s, None)),
            Filter::DoubleFaced => self.back(o.id).is_some(),
            Filter::HasDealtDamage => o.harmed,
            Filter::HasDealtCombatDamage => o.fought,
            Filter::HurtBy(r) => self.has_hurt(r, e, s),
            Filter::NthSpell(n) => {
                n.checked_sub(1).and_then(|i| self.turn.cast.get(i)).is_some_and(|x| x.1 == id)
            }
            Filter::FinalChapter => match &o.kind {
                ObjKind::Ability(a) => self.is_final_chapter(a),
                _ => false,
            },
            Filter::HasExactly(a) => c.abilities.contains(a),
            // An object without a name shares it with nothing. [CR 201.2a]
            // "Effects from spells named [name] count it as a card named [name]."
            Filter::Named(name) => {
                self.has_name(c, name)
                    || o.zone == Zone::Graveyard
                        && c.abilities
                            .iter()
                            .any(|a| matches!(a, Ability::CountsAs(n) if n == name))
                        && self.is_spell_named(s.source, name)
            }
            Filter::FirstPrintedIn(set) => c.names().any(|n| set.has(n)),
            Filter::HostFor(_) | Filter::HostForAll(_) => self.could_host(e, f, s),
            Filter::CouldEnchant(r) => {
                c.is_aura() && self.refs(r, s).into_iter().any(|e| self.could_enchant(id, e, s.you))
            }
            Filter::Chosen(slot) => {
                let is = |word: &Chosen| match word {
                    Chosen::Word(Word::Color(x)) => c.colors.contains(*x),
                    Chosen::Word(Word::Subtype(t)) => c.subtypes.contains(t),
                    Chosen::Word(Word::CardType(t)) => c.is(*t),
                    Chosen::Named(name) => c.is_named(name),
                    Chosen::Copy(_) | Chosen::Sector(_) => false,
                };
                self.chosen(slot, s).is_some_and(is) || self.chosen_before(slot, s).iter().any(is)
            }
            Filter::OtherNameThan(r) => {
                let mut others = self.refs(r, s).into_iter().filter_map(Entity::object);
                let same = |o| self.chars(o).names().any(|n| c.names().any(|m| m == n));
                c.names().next().is_some() && !others.any(same)
            }
            Filter::NamedAsSplicedOnto(r) => {
                let of = self.ref_objects(r, s).into_iter();
                let mut of = of.filter_map(|o| self.obj(o).announced.as_ref());
                of.any(|a| c.names().any(|n| a.spliced_names.iter().any(|m| **m == *n)))
            }
            Filter::NameOf(r) => {
                let names = self.refs(r, s).into_iter().filter_map(Entity::object);
                names.into_iter().any(|o| self.chars(o).names().any(|n| c.names().any(|m| m == n)))
            }
            Filter::ManaSpent(cmp, n) => {
                let spent = o.announced.as_ref().map_or(0, |a| a.spent.len());
                cmp.holds(spent as i32, *n)
            }
            Filter::Emblem => matches!(o.kind, ObjKind::Emblem(_)) && !o.this_turn,
            Filter::Nameless => c.names().next().is_none(),
            Filter::CanBecome(d) => self.can_become(id.into(), *d),
            // [CR 508.4, 509.4]
            Filter::SinceUpkeep { attacked, blocked, was_blocked } => {
                let last = self.player(s.you).last_upkeep_began;
                *attacked && o.attacked_at > last
                    || *blocked && o.blocked_at > last
                    || *was_blocked && o.was_blocked_at > last
            }
            Filter::Spell => o.zone == Zone::Stack && !is_ability,
            Filter::TriggeredAbility => matches!(&o.kind, ObjKind::Ability(a) if a.triggered),
            Filter::LoyaltyAbility => {
                let loyalty = |a: &Option<Ability>| matches!(a, Some(Ability::Activated(a)) if a.is_loyalty());
                matches!(&o.kind, ObjKind::Ability(a) if loyalty(&a.whole))
            }
            Filter::ActivatedAbility => matches!(&o.kind, ObjKind::Ability(a) if !a.triggered),
            Filter::ControlledBy(r) => {
                o.controller.is_some_and(|p| self.ref_players(r, s).contains(&p))
            }
            Filter::OwnedBy(r) => self.ref_players(r, s).contains(&o.owner),
            Filter::Tapped => o.tapped,
            Filter::Untapped => !o.tapped,
            Filter::Goaded => c.goaded_by != PlayerSet::NONE,
            Filter::EnteredNow => self.entered_now(o),
            Filter::Designated(d) => c.designations.contains(*d),
            Filter::BasePower(cmp, v) => {
                c.base_power_toughness().0.is_some_and(|p| cmp.holds(p, self.value(v, s, None)))
            }
            Filter::BaseToughness(cmp, v) => {
                c.base_power_toughness().1.is_some_and(|t| cmp.holds(t, self.value(v, s, None)))
            }
            Filter::FaceDown => o.face_down.is_some(),
            Filter::Bestowed => o.is_bestowed(),
            Filter::HasMorph => {
                c.abilities.iter().any(|a| matches!(a, Ability::Morph { disguise: false, .. }))
            }
            Filter::Printed(like) => self.like_with(id, self.own_chars(o).clone(), like, s),
            Filter::Copiable(like) => self.like_with(id, self.base_chars(o).clone(), like, s),
            Filter::BandedWith(r) => self
                .refs(r, s)
                .into_iter()
                .filter_map(Entity::object)
                .any(|o| o != id && self.band(o).contains(&id)),
            Filter::AttackingAlone => {
                matches!(&self.turn.attackers[..], [only] if only.obj == id)
                    || self.turn.fell_alone.contains(&id) && !self.turn.fell_blocking.contains(&id)
            }
            // [CR 506.5]
            Filter::BlockingAlone => {
                self.turn.blockers == [id]
                    || self.turn.fell_alone.contains(&id) && self.turn.fell_blocking.contains(&id)
            }
            Filter::Attacking => self.attacks_of(id).next().is_some(),
            Filter::Blocking => {
                self.turn.blockers.contains(&id) || self.turn.fell_blocking.contains(&id)
            }
            Filter::PaidByX => self.is_paid_by_x(id),
            Filter::ChosenToAttack => self.is_chosen_to_attack(id),
            Filter::ChosenToBlock => self.is_chosen_to_block(id),
            Filter::SummoningSick => self.is_summoning_sick(id),
            Filter::NewlyControlled => self.is_newly_controlled(id),
            Filter::HasManaAbility => c.abilities.iter().any(|a| match a {
                Ability::Activated(a) => a.is_mana_ability(),
                Ability::Triggered(t) => t.is_mana_ability(),
                _ => false,
            }),
            Filter::HasActivatedAbility { but_mana, tap, another } => {
                let like = |a: &Activated| {
                    (!but_mana || !a.is_mana_ability()) && (!tap || a.cost.contains(&Cost::Tap))
                };
                c.activated().filter(|(_, a)| like(a)).count() > usize::from(*another)
            }
            Filter::CouldTarget(r) => {
                self.ref_objects(r, s).into_iter().any(|spell| self.could_be_aimed(spell, id))
            }
            Filter::Paired => o.paired.is_some(),
            Filter::AttackingWhom(r) => {
                let whom = self.refs(r, s);
                let at = |t: Entity| whom.contains(&t);
                self.attacks_of(id).any(|a| a.target.is_some_and(at))
            }
            Filter::AttackingSideOf(r) => {
                let whose = |e: Entity| match e {
                    Entity::Player(p) => Some(p),
                    Entity::Object(o) => self.obj(o).controller,
                };
                let whose: Vec<_> = self.refs(r, s).into_iter().filter_map(whose).collect();
                self.attacks_of(id).any(|a| whose.iter().any(|p| self.same_side(a.defender, *p)))
            }
            Filter::Blocked | Filter::Unblocked => {
                let blocked = Some(*f == Filter::Blocked);
                self.attacks_of(id).any(|a| a.blocked == blocked)
            }
            Filter::BlockedByWhat(r) => {
                let what = self.refs(r, s);
                let mut all = self.turn.attackers.iter().filter(|a| a.obj == id);
                all.any(|a| a.blockers.iter().any(|b| what.contains(&(*b).into())))
                    // As it was when one of the two left. [CR 603.10a, 608.2h]
                    || self.turn.last_blocks.iter().any(|(a, b)| {
                        *a == id && what.contains(&(*b).into())
                    })
            }
            Filter::MadeFor(r) => {
                let who = self.ref_players(r, s);
                self.turn.made_for.iter().any(|(o, p)| *o == id && who.contains(p))
            }
            Filter::BlockingWhat(r) => {
                let what = self.refs(r, s);
                let mut all = self.turn.attackers.iter();
                all.any(|a| a.blockers.contains(&id) && what.contains(&a.obj.into()))
                    || self
                        .turn
                        .last_blocks
                        .iter()
                        .any(|(a, b)| *b == id && what.contains(&(*a).into()))
            }
            Filter::BeganTurnUntapped => self.turn.untapped_then.contains(&id),
            Filter::Attacked => self.turn.attacked.iter().any(|a| a.obj == id),
            Filter::CouldAttack => self.turn.could_attack.contains(&id),
            Filter::AttackedWhom(r) => {
                let whom = self.refs(r, s);
                self.turn.attacked.iter().any(|a| a.obj == id && whom.contains(&a.target))
            }
            Filter::ProtectedBy(r) => {
                o.protector.is_some_and(|p| self.ref_players(r, s).contains(&p))
            }
            Filter::Topmost(like) => {
                let last = self.zone(o.zone, o.owner).iter().rev().find(|x| {
                    self.matches(
                        Entity::Object(**x),
                        &[&[Filter::In(o.zone)][..], like].concat(),
                        s,
                    )
                });
                last == Some(&id)
            }
            Filter::ExiledBy(r) => o.exiled_by.is_some_and(|p| self.ref_players(r, s).contains(&p)),
            // The last one is the top one.
            Filter::Above { of, next } => {
                let pile = match o.zone {
                    Zone::Graveyard | Zone::Library => self.zone(o.zone, o.owner),
                    _ => return false,
                };
                let place = |x: ObjId| pile.iter().position(|y| *y == x);
                let Some(mine) = place(id) else { return false };
                let of = self.refs(of, s).into_iter().filter_map(Entity::object);
                of.filter_map(place).any(|at| if *next { mine == at + 1 } else { mine > at })
            }
            Filter::NewSinceUpkeep => {
                o.controller.is_some_and(|p| o.controlled_since > self.player(p).last_upkeep_began)
            }
            Filter::Given => unreachable!("only in templates"),
            Filter::TappedFor(act, r) => {
                let to = self.refs(r, s);
                let mut all = self.turn.worked.iter();
                all.any(|(a, o, x)| {
                    a == act && *o == id && x.is_some_and(|x| to.contains(&x.into()))
                })
            }
            Filter::DiscardedNow => {
                let mut all = self.turn.discarded.iter();
                all.any(|d| self.follow(*d) == id)
            }
            Filter::HadToAttack => {
                let phase = self.turn.phase;
                self.turn.attacked.iter().any(|a| a.obj == id && a.had_to && a.phase == phase)
            }
            Filter::NoAbilities => c.abilities.is_empty(),
            Filter::Power(cmp, v) => {
                c.power.is_some_and(|p| cmp.holds(p, self.own_value(v, s, id)))
            }
            Filter::PowerAndToughness(cmp, v) => {
                let both = c.power.zip(c.toughness);
                both.is_some_and(|(p, t)| cmp.holds(p.saturating_add(t), self.own_value(v, s, id)))
            }
            Filter::Toughness(cmp, v) => {
                c.toughness.is_some_and(|t| cmp.holds(t, self.own_value(v, s, id)))
            }
            Filter::WordsInName(cmp, v) => {
                cmp.holds(crate::stickers::words(&c.name) as i32, self.value(v, s, None))
            }
            Filter::TougherThanStrong => c.toughness.unwrap_or(0) > c.power.unwrap_or(0),
            Filter::InSector(slot) => match self.chosen(slot, s) {
                Some(Chosen::Sector(x)) => o.sector == Some(*x),
                _ => false,
            },
            // The source may have left: then as it was. [CR 608.2h]
            Filter::OfWord(word) => {
                let ObjKind::Ability(a) = &o.kind else { return false };
                let of = self.chars(a.source);
                let place = a.index.and_then(|id| of.position(id));
                place.and_then(|i| of.keyword_of(i)) == Some(*word)
            }
            Filter::Historic => c.is_historic(),
            Filter::Outlaw => c.is_outlaw(),
            Filter::SetAsideFor(name) => o.owner == s.you && o.set_aside.as_ref() == Some(name),
            Filter::NotedColor(card) => self
                .words_noted(s.you, card)
                .any(|w| c.colors.iter().any(|x| format!("{x:?}") == **w)),
            Filter::NotedName(card) => self.words_noted(s.you, card).any(|w| self.has_name(c, w)),
            Filter::NotedType(card) => {
                let is = |w: &std::sync::Arc<str>| c.subtypes.iter().any(|t| t.to_string() == **w);
                self.words_noted(s.you, card).any(is)
            }
            Filter::Worthy => c.is_worthy(),
            Filter::Modified => self.is_modified(id),
            Filter::ActivatedNow => self.turn.sources.contains(&id),
            Filter::Stickered(None) => !o.stickers.is_empty(),
            Filter::Stickered(Some(k)) => self.stickers_on(id).any(|s| s.what.kind() == *k),
            Filter::LitUp(v) => {
                let n = self.value(v, s, None);
                c.lights.iter().any(|l| i32::from(*l) == n)
            }
            Filter::ManaValue(cmp, v) => cmp.holds(self.mana_value(id), self.own_value(v, s, id)),
            Filter::EvenManaValue => self.mana_value(id) % 2 == 0,
            Filter::RepeatedSymbol => c.mana_cost.as_ref().is_some_and(|m| {
                // {2} is one symbol. [CR 107.4, 107.4b]
                let all = m.0.iter().enumerate();
                all.clone().any(|(i, x)| m.0[..i].contains(x))
            }),
            Filter::CouldProduce(kind) => self.could_produce(id, *kind),
            Filter::HasX => match &o.kind {
                // [CR 107.3a, 602.1a]
                ObjKind::Ability(a) => {
                    matches!(&a.whole, Some(Ability::Activated(a)) if a.cost.iter().any(|c| {
                        matches!(c, Cost::Mana(m) if m.0.contains(&ManaSymbol::X))
                    }))
                }
                _ => c.mana_cost.as_ref().is_some_and(|m| m.0.contains(&ManaSymbol::X)),
            },
            Filter::CounterCount(kind, cmp, v) => {
                cmp.holds(self.counters_on(o.id.into(), kind) as i32, self.value(v, s, None))
            }
            Filter::HasCounter(None) => !o.counters.is_empty(),
            Filter::HasCounter(Some(kind)) => o.counters.contains_key(kind),
            Filter::Token => o.kind.is_token(),
            Filter::Commander => !self.commanders_in(o).is_empty(),
            Filter::CastFrom(z) => o.announced.as_deref().and_then(|a| a.cast_from) == Some(*z),
            Filter::HasAdventure => self.has_inset(o, c, Layout::Adventure, "Adventure"),
            Filter::HasOmen => self.has_inset(o, c, Layout::Omen, "Omen"),
            Filter::HasPrepareSpell => self.has_inset(o, c, Layout::Prepare, ""),
            Filter::PrepareSpell => o.zone == Zone::Stack && c.prepare,
            Filter::Prepared => o.zone == Zone::Battlefield && o.prepared.is_some(),
            Filter::Transformed => self.is_transformed(o),
            Filter::SpellCopy => matches!(o.kind, ObjKind::Copy(_)),
            Filter::TargetCount(cmp, n) => {
                o.zone == Zone::Stack && cmp.holds(targets_of(o).count() as i32, *n)
            }
            Filter::Targets(f) => {
                let there = |e: &Entity| e.object().is_none_or(|o| self.present(o).is_some());
                o.zone == Zone::Stack
                    && targets_of(o).any(|t| there(&t) && self.has_qualities(t, f, s))
            }
            Filter::CanTargetOnly(those) => {
                let mut out = vec![];
                match &o.kind {
                    ObjKind::Ability(a) => a.body.all_targets(&mut out),
                    _ => c.abilities.iter().for_each(|a| match a {
                        Ability::Spell(b) => b.all_targets(&mut out),
                        // [CR 303.4a]
                        Ability::Enchant(what) if c.is_a("Aura") => out.push(what),
                        _ => {}
                    }),
                }
                o.zone == Zone::Stack && crate::card::all_say(&out, those)
            }
            // [CR 115.9c]
            Filter::TargetsOnly(f) => {
                let mut all: Vec<_> = targets_of(o).collect();
                all.sort();
                all.dedup();
                let there = |e: Entity| e.object().is_none_or(|o| self.present(o).is_some());
                o.zone == Zone::Stack
                    && matches!(all[..], [t] if there(t) && self.has_qualities(t, f, s))
            }
            Filter::AttachedTo(f) => o.attached.is_some_and(|h| self.has_qualities(h, f, s)),
            Filter::This => id == s.source && s.bearer.is_none(),
            // [CR 702.16k]
            Filter::BelongsTo(r) => {
                self.ref_players(r, s).contains(&o.controller.unwrap_or(o.owner))
            }
            // [CR 613.7e, 701.3c, 702.16p]
            Filter::OlderThan(r) => {
                let mut than = self.refs(r, s).into_iter().filter_map(Entity::object);
                than.any(|x| o.timestamp <= self.obj(x).timestamp)
            }
            Filter::Other => id != s.source,
        }
    }
}
