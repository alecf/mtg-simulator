//! Noticing that the game is in a loop nobody can get out of (CR 104.4b, 733.4).
//!
//! States are compared by a hash that doesn't depend on which ids and timestamps
//! were given out. It is computed by "serialising" everything reachable from the
//! zones: an object id is replaced by the order in which it was first met, and
//! timestamps by their rank.

use crate::{
    decision::{Answer, Decision, Next, Reason},
    event::Event,
    state::*,
    types::ObjId,
};
use serde::{
    Deserialize, Serialize,
    ser::{self, Serializer},
};
use std::{collections::BTreeMap, fmt, hash::Hasher};

/// Checks for priority without a choice before states are compared.
const PATIENCE: u32 = 50;
/// The same state this many times is a loop. Players who passed although they
/// could have done something get a second chance.
const TIMES: u32 = 3;

/// What has happened since a player last had a choice, other than passing.
#[derive(Clone, PartialEq, Eq, Hash, Debug, Default, Serialize, Deserialize)]
pub(crate) struct Quiet {
    checks: u32,
    seen: BTreeMap<u64, u32>,
    /// Somebody had to choose something.
    chose: bool,
    /// This is a copy of the game, made to find out where choices lead.
    exploring: bool,
}

/// Choices that are part of a mandatory action. Whatever else a player decides is, or may
/// be, an action of their own accord.
fn is_forced(r: Reason) -> bool {
    use Reason::*;
    matches!(
        r,
        Targets
            | TriggerOrder
            | GraveyardOrder
            | PartsOrder
            | WhichEvent
            | Mode
            | DivideAmongTargets
            | ChooseObjects
            | AttackWhat
            | BlockWhat
            | Discard
            | Sacrifice
            | HandSize
            | LegendRule
            | StayTapped
            | Untap
            | TimestampOrder
            | Protector
            | Enchant
            | ManaColor
            | OldWord
            | Dungeon
            | Room
            | NewWord
            | Vote
            | VillainousChoice
            | ChooseWord
            | CopyOrder
            | Replacement
            | WhichDamage
            | DamageSource
    )
}

/// The most states to look at to see whether choices lead out of a loop.
const HORIZON: usize = 300;

impl Game {
    /// Someone made a choice. Passing isn't an action, so it doesn't end a loop. Nor does
    /// a choice that has to be made, unless it can lead out of it.
    pub(crate) fn note_choice(&mut self, d: &Decision, answer: &Answer) {
        let passed = d.reason == Reason::Priority && *answer == Answer::Choose(0);
        if passed || matches!(d.next(&[]), Next::Done(_)) {
        } else if is_forced(d.reason) {
            self.quiet.chose = true;
        } else {
            let exploring = self.quiet.exploring;
            self.quiet = Quiet { exploring, ..Quiet::default() };
        }
    }

    /// The game is a draw if the state keeps coming round with only mandatory actions
    /// in between. To be called whenever a player would get priority.
    /// [CR 104.4b, 733.4]
    pub(crate) fn check_for_loop(&mut self) {
        self.quiet.checks += 1;
        if self.quiet.checks > PATIENCE && !self.quiet.exploring {
            let state = self.shape();
            let n = self.quiet.seen.entry(state).or_default();
            *n += 1;
            if *n == TIMES {
                if self.quiet.chose && !self.no_way_out() {
                    self.quiet = Quiet::default();
                } else {
                    self.propose(vec![Event::DrawGame]);
                }
            }
        }
    }

    /// Whether every way to make the choices that have to be made leads back to states
    /// already seen, with nobody getting to decide anything else but to pass.
    fn no_way_out(&self) -> bool {
        let mut start = self.clone();
        start.log.clear();
        std::sync::Arc::make_mut(&mut start.config).record_log = false;
        start.quiet.exploring = true;
        start.run();
        let mut seen = std::collections::BTreeSet::new();
        let mut todo = vec![start];
        while let Some(g) = todo.pop() {
            let Some(d) = g.decision().cloned() else { return false };
            if !seen.insert(g.shape()) {
                continue;
            }
            let answers = match d.reason {
                Reason::Priority => vec![Answer::Choose(0)],
                r if is_forced(r) => match d.all_answers(HORIZON) {
                    Some(v) => v,
                    None => return false,
                },
                _ => return false,
            };
            if seen.len() + todo.len() + answers.len() > HORIZON {
                return false;
            }
            for a in answers {
                let mut g = g.clone();
                g.submit(a).expect("it was offered");
                g.run();
                todo.push(g);
            }
        }
        true
    }

    /// The same for two states that differ only in ids, times, and turn number.
    fn shape(&self) -> u64 {
        let mut s = Shape {
            hash: StableHasher::default(),
            next: Number::Plain,
            ids: BTreeMap::new(),
            todo: vec![],
            times: vec![],
        };
        let t = &self.turn;
        // Phases are numbered as they are created. Only where one ends matters.
        let before = std::iter::once(t.phase).chain(t.queue.iter().map(|s| s.phase));
        let queue = t.queue.iter().zip(before).map(|(s, last)| (s.step, s.phase != last));
        let queue: Vec<_> = queue.collect();
        (&self.players, &self.battlefield, &self.stack, &self.exile, &self.command, &self.frames)
            .serialize(&mut s)
            .and_then(|()| self.phased_out.serialize(&mut s))
            .and_then(|()| (t.active, t.step, queue, &t.attackers, &t.blockers).serialize(&mut s))
            .and_then(|()| (&t.struck, t.regular, &t.extra).serialize(&mut s))
            .and_then(|()| (&self.triggered, &self.delayed).serialize(&mut s))
            .expect("hashing can't fail");
        while let Some(id) = s.todo.pop() {
            self.object(id).serialize(&mut s).expect("hashing can't fail");
        }
        let mut order = s.times.clone();
        order.sort_unstable();
        order.dedup();
        for t in &s.times {
            s.hash.write_usize(order.partition_point(|x| x < t));
        }
        s.hash.finish()
    }
}

/// What the next number is.
#[derive(Clone, Copy, PartialEq)]
enum Number {
    Plain,
    Id,
    Time,
}

struct Shape {
    hash: StableHasher,
    next: Number,
    ids: BTreeMap<u64, usize>,
    /// Objects met but not looked at.
    todo: Vec<ObjId>,
    times: Vec<u64>,
}

impl Shape {
    fn number(&mut self, n: u64) {
        match std::mem::replace(&mut self.next, Number::Plain) {
            Number::Plain => self.hash.write_u64(n),
            Number::Id => {
                let new = self.ids.len();
                let i = *self.ids.entry(n).or_insert(new);
                if i == new {
                    self.todo.push(ObjId(n as u32));
                }
                self.hash.write_usize(i);
            }
            Number::Time => self.times.push(n),
        }
    }
}

#[derive(Debug)]
struct Never;
impl fmt::Display for Never {
    fn fmt(&self, _: &mut fmt::Formatter<'_>) -> fmt::Result {
        Ok(())
    }
}
impl std::error::Error for Never {}
impl ser::Error for Never {
    fn custom<T: fmt::Display>(_: T) -> Self {
        Never
    }
}

macro_rules! numbers {
    ($($f:ident $t:ty),*) => {$(
        fn $f(self, v: $t) -> Result<(), Never> {
            self.number(v as u64);
            Ok(())
        }
    )*};
}

impl Serializer for &mut Shape {
    type Ok = ();
    type Error = Never;
    type SerializeSeq = Self;
    type SerializeTuple = Self;
    type SerializeTupleStruct = Self;
    type SerializeTupleVariant = Self;
    type SerializeMap = Self;
    type SerializeStruct = Self;
    type SerializeStructVariant = Self;

    numbers!(serialize_bool bool, serialize_i8 i8, serialize_i16 i16, serialize_i32 i32,
        serialize_i64 i64, serialize_u8 u8, serialize_u16 u16, serialize_u32 u32,
        serialize_u64 u64, serialize_char char);

    fn serialize_f32(self, _: f32) -> Result<(), Never> {
        unreachable!("the state has no fractions")
    }
    fn serialize_f64(self, _: f64) -> Result<(), Never> {
        unreachable!("the state has no fractions")
    }
    fn serialize_str(self, v: &str) -> Result<(), Never> {
        self.hash.write(v.as_bytes());
        self.hash.write_u8(0xff);
        Ok(())
    }
    fn serialize_bytes(self, v: &[u8]) -> Result<(), Never> {
        self.hash.write(v);
        Ok(())
    }
    fn serialize_none(self) -> Result<(), Never> {
        self.hash.write_u8(0);
        Ok(())
    }
    fn serialize_some<T: Serialize + ?Sized>(self, v: &T) -> Result<(), Never> {
        self.hash.write_u8(1);
        v.serialize(self)
    }
    fn serialize_unit(self) -> Result<(), Never> {
        Ok(())
    }
    fn serialize_unit_struct(self, _: &'static str) -> Result<(), Never> {
        Ok(())
    }
    fn serialize_unit_variant(self, _: &str, i: u32, _: &str) -> Result<(), Never> {
        self.hash.write_u32(i);
        Ok(())
    }
    fn serialize_newtype_struct<T: Serialize + ?Sized>(
        self,
        name: &'static str,
        v: &T,
    ) -> Result<(), Never> {
        if name == "ObjId" {
            self.next = Number::Id;
        }
        v.serialize(self)
    }
    fn serialize_newtype_variant<T: Serialize + ?Sized>(
        self,
        _: &str,
        i: u32,
        _: &str,
        v: &T,
    ) -> Result<(), Never> {
        self.hash.write_u32(i);
        v.serialize(self)
    }
    fn serialize_seq(self, n: Option<usize>) -> Result<Self, Never> {
        self.hash.write_usize(n.unwrap_or(usize::MAX));
        Ok(self)
    }
    fn serialize_tuple(self, _: usize) -> Result<Self, Never> {
        Ok(self)
    }
    fn serialize_tuple_struct(self, _: &str, _: usize) -> Result<Self, Never> {
        Ok(self)
    }
    fn serialize_tuple_variant(self, _: &str, i: u32, _: &str, _: usize) -> Result<Self, Never> {
        self.hash.write_u32(i);
        Ok(self)
    }
    fn serialize_map(self, n: Option<usize>) -> Result<Self, Never> {
        self.serialize_seq(n)
    }
    fn serialize_struct(self, _: &str, _: usize) -> Result<Self, Never> {
        Ok(self)
    }
    fn serialize_struct_variant(self, _: &str, i: u32, _: &str, _: usize) -> Result<Self, Never> {
        self.hash.write_u32(i);
        Ok(self)
    }
}

macro_rules! lists {
    ($($trait:ident $f:ident),*) => {$(
        impl ser::$trait for &mut Shape {
            type Ok = ();
            type Error = Never;
            fn $f<T: Serialize + ?Sized>(&mut self, v: &T) -> Result<(), Never> {
                v.serialize(&mut **self)
            }
            fn end(self) -> Result<(), Never> {
                Ok(())
            }
        }
    )*};
}
lists!(SerializeSeq serialize_element, SerializeTuple serialize_element,
    SerializeTupleStruct serialize_field, SerializeTupleVariant serialize_field);

impl ser::SerializeMap for &mut Shape {
    type Ok = ();
    type Error = Never;
    fn serialize_key<T: Serialize + ?Sized>(&mut self, v: &T) -> Result<(), Never> {
        v.serialize(&mut **self)
    }
    fn serialize_value<T: Serialize + ?Sized>(&mut self, v: &T) -> Result<(), Never> {
        v.serialize(&mut **self)
    }
    fn end(self) -> Result<(), Never> {
        Ok(())
    }
}

macro_rules! structs {
    ($($trait:ident),*) => {$(
        impl ser::$trait for &mut Shape {
            type Ok = ();
            type Error = Never;
            fn serialize_field<T: Serialize + ?Sized>(
                &mut self,
                name: &'static str,
                v: &T,
            ) -> Result<(), Never> {
                if matches!(
                    name,
                    "timestamp"
                        | "at"
                        | "controlled_since"
                        | "world_since"
                        | "arrived"
                        | "turned_at"
                        | "created"
                        | "turn_began"
                        | "upkeep_began"
                        | "last_upkeep_began"
                ) {
                    self.next = Number::Time;
                }
                v.serialize(&mut **self)
            }
            fn end(self) -> Result<(), Never> {
                Ok(())
            }
        }
    )*};
}
structs!(SerializeStruct, SerializeStructVariant);
