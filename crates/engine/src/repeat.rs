//! Noticing that the game is in a loop nobody can get out of (CR 104.4b, 733.4).
//!
//! States are compared by a hash that doesn't depend on which ids and timestamps
//! were given out. It is computed by "serialising" everything reachable from the
//! zones: an object id is replaced by the order in which it was first met, and
//! timestamps by their rank.

use crate::{
    card::Ability,
    decision::{Answer, Choice, Decision, Next, Reason},
    kinds::{Has, Kinds},
    mix::Mixer,
    state::*,
    types::{ObjId, PlayerId},
};
use serde::{
    Deserialize, Serialize,
    ser::{self, Serializer},
};
use std::{
    collections::BTreeMap,
    fmt,
    hash::{Hash, Hasher},
};

/// Checks for priority without a choice before states are compared.
const PATIENCE: u32 = 50;
/// The same state this many times is a loop. Players who passed although they
/// could have done something get a second chance.
const TIMES: u32 = 3;
/// The same if something in it is up to chance: if there is a way out that chance can take, it has
/// practically always been taken by then. [CR 104.4b, 733.5]
const TIMES_WITH_CHANCE: u32 = 1000;

/// What is counted for a turn, such as the life a player lost, grows in a loop, although nothing
/// may care. From here on it is just a lot.
const PLENTY: u64 = 30;

/// What has happened since a player last had a choice, other than passing.
#[derive(Clone, PartialEq, Eq, Hash, Debug, Default, Serialize, Deserialize)]
pub(crate) struct Quiet {
    checks: u32,
    /// Who controlled what was on the stack since it began to look like a loop.
    who: PlayerSet,
    seen: BTreeMap<u64, u32>,
    #[serde(default)]
    tops: Tops,
    /// How often the states came round although there was a way out.
    #[serde(default)]
    tries: u32,
    /// Somebody had to choose something.
    chose: bool,
    /// Something was up to chance.
    chance: bool,
    /// The question is whether to pay so that something else doesn't happen.
    pub(crate) unless: bool,
    /// This is a copy of the game, made to find out where choices lead.
    exploring: bool,
}

/// States without what lies under the top of the stack, for loops that leave more there each time.
/// Those since which the stack was never lower: until then, what lies there can't matter.
#[derive(Clone, PartialEq, Eq, Hash, Debug, Default, Serialize, Deserialize)]
struct Tops(BTreeMap<u64, (usize, u32)>);

impl Tops {
    /// How many times this state has been there now.
    fn see(&mut self, g: &Game) -> u32 {
        let height = g.stack.len();
        self.0.retain(|_, (was, _)| *was <= height);
        if height < 2 {
            return 0;
        }
        let (_, n) = self.0.entry(g.shape(false, true)).or_insert((height, 0));
        *n += 1;
        *n
    }
    /// Whether one of them has come round.
    fn again(&self) -> bool {
        self.0.values().any(|(_, n)| *n > 1)
    }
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

/// Actions of players in one turn before states are compared to see whether they go round in
/// circles.
const STIR: usize = 40;

/// What players have done with priority this turn, to notice when they keep undoing each
/// other's actions. [CR 733.3]
#[derive(Clone, PartialEq, Eq, Hash, Debug, Default, Serialize, Deserialize)]
pub(crate) struct Stir {
    /// Who took an action, each time.
    acts: Vec<PlayerId>,
    seen: BTreeMap<u64, Been>,
    /// The state in which a player is choosing.
    now: Option<u64>,
}
/// A state in which a player had priority before.
#[derive(Clone, PartialEq, Eq, Hash, Debug, Default, Serialize, Deserialize)]
struct Been {
    /// After this many actions.
    after: usize,
    /// What they did then, by its position among everything they could do.
    did: Option<usize>,
    /// What they can't do in this state again.
    over: Vec<usize>,
}

/// The most states to look at to see whether choices lead out of a loop, the first time. If it goes
/// on, there is more reason to look further.
const HORIZON: usize = 300;

impl Game {
    /// Someone made a choice. Passing isn't an action, so it doesn't end a loop. Nor does
    /// a choice that has to be made, unless it can lead out of it.
    pub(crate) fn note_choice(&mut self, d: &Decision, answer: &Answer) {
        if let (Reason::Priority, Answer::Choose(i)) = (d.reason, answer) {
            self.note_act(d.player, *i);
        }
        let passed = d.reason == Reason::Priority && *answer == Answer::Choose(0);
        // Nobody has to pay to end a loop, so not doing it is like passing. [CR 733.6]
        let refused =
            self.quiet.unless && d.reason == Reason::MayPay && *answer == Answer::YesNo(false);
        if passed || refused || matches!(d.next(&[]), Next::Done(_)) {
        } else if is_forced(d.reason) {
            self.quiet.chose = true;
        } else {
            let exploring = self.quiet.exploring;
            self.quiet = Quiet { exploring, ..Quiet::default() };
        }
    }

    /// Coins, dice, or the order of a library decide what happens next.
    pub(crate) fn note_chance(&mut self) {
        self.quiet.chance = true;
    }

    /// Remember what a player does with priority.
    fn note_act(&mut self, p: PlayerId, i: usize) {
        let act = (i != 0).then_some(i);
        if let Some(been) = self.stir.now.take().and_then(|state| self.stir.seen.get_mut(&state)) {
            // Among all options, with those that weren't offered.
            been.did = act.map(|i| {
                been.over.sort_unstable();
                been.over.iter().fold(i, |i, over| i + usize::from(*over <= i))
            });
        }
        if act.is_some() {
            self.stir.acts.push(p);
        }
    }
    /// If the actions of several players have led back to a state in which `p` had priority, and
    /// `p` is the first of them in turn order, they can't do the same thing in it again.
    /// [CR 733.3]
    pub(crate) fn leave_the_circle(&mut self, p: PlayerId, options: &mut Vec<Choice>) {
        self.stir.now = None;
        if self.stir.acts.len() < STIR || self.quiet.exploring {
            return;
        }
        let state = self.shape_for(options.len());
        let mut been = self.stir.seen.remove(&state).unwrap_or_default();
        if let Some(did) = been.did.take() {
            let since = &self.stir.acts[been.after..];
            let first = self.apnap().find(|q| since.contains(q));
            if first == Some(p) && since.iter().any(|q| *q != p) {
                been.over.push(did);
            }
        }
        been.after = self.stir.acts.len();
        let mut i = 0;
        options.retain(|_| {
            i += 1;
            !been.over.contains(&(i - 1))
        });
        self.stir.seen.insert(state, been);
        self.stir.now = Some(state);
    }
    /// The state for a player with so many options, and the effects that aren't seen on any
    /// object. Those that are don't matter: gaining and losing an ability again and again leaves
    /// many of them. Nor does how often an ability was used, unless that changes the options.
    fn shape_for(&self, options: usize) -> u64 {
        let mut h = Mixer::default();
        h.write_u64(self.shape(true, false));
        h.write_usize(options);
        self.lasting.rules_marks().for_each(|mark| h.write_u64(mark));
        h.finish()
    }

    /// Whether so much has happened without anything new that it could go on forever.
    pub(crate) fn may_be_loop(&self) -> bool {
        self.quiet.checks > PATIENCE
    }
    /// The more often there was a way out, the later it is worth looking for one again.
    fn patience(&self) -> u32 {
        PATIENCE << self.quiet.tries.min(6)
    }

    /// The game is a draw if the state keeps coming round with only mandatory actions
    /// in between. To be called whenever a player would get priority.
    /// [CR 104.4b, 733.4, 733.6]
    pub(crate) fn check_for_loop(&mut self) {
        self.quiet.checks += 1;
        if self.quiet.checks > self.patience() && !self.quiet.exploring {
            let state = self.shape(false, false);
            let mut tops = std::mem::take(&mut self.quiet.tops);
            let top = tops.see(self);
            let again = tops.again();
            self.quiet.tops = tops;
            let next = self.stack.last().and_then(|o| self.obj(*o).controller);
            let n = self.quiet.seen.entry(state).or_default();
            *n = top.max(*n + 1);
            // Whatever is part of the loop is the next thing to resolve at some time. [CR 801.16]
            if *n > 1 || again {
                self.quiet.who = next.into_iter().fold(self.quiet.who, PlayerSet::and);
            }
            if *n >= if self.quiet.chance { TIMES_WITH_CHANCE } else { TIMES } {
                if self.quiet.chose && !self.no_way_out() {
                    self.quiet = Quiet { tries: self.quiet.tries + 1, ..Quiet::default() };
                } else {
                    // [CR 801.16]
                    let who: Vec<_> =
                        self.apnap().filter(|p| self.quiet.who.contains(*p)).collect();
                    self.quiet = Quiet::default();
                    self.propose(self.drawn_for(&who));
                }
            }
        }
    }

    /// Whether every way to make the choices that have to be made leads back to states
    /// already seen, with nobody getting to decide anything else but to pass.
    fn no_way_out(&self) -> bool {
        let mut start = self.clone();
        start.log.clear();
        let config = std::sync::Arc::make_mut(&mut start.config);
        config.record_log = false;
        // The game itself is checked, and this one looks at hundreds of states.
        config.check_invariants = false;
        // Otherwise it would go round without stopping anywhere.
        config.auto_forced = false;
        start.quiet.exploring = true;
        start.run();
        let mut seen = std::collections::BTreeSet::new();
        let mut todo = vec![start];
        while let Some(g) = todo.pop() {
            let Some(d) = g.decision().cloned() else { return false };
            if !seen.insert((g.shape(false, true), g.waiting())) {
                continue;
            }
            let answers = match d.reason {
                _ if let Next::Done(a) = d.next(&[]) => vec![a],
                Reason::Priority => vec![Answer::Choose(0)],
                Reason::MayPay if g.quiet.unless => vec![Answer::YesNo(false)],
                r if is_forced(r) => match d.all_answers(HORIZON) {
                    Some(v) => v,
                    None => return false,
                },
                _ => return false,
            };
            if seen.len() + todo.len() + answers.len() > HORIZON << self.quiet.tries.min(3) {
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

    /// What waits on the stack below its top, but not how often or in which order. If abilities can be
    /// put there in any order, those that wait pile up in ever new ways.
    fn waiting(&self) -> std::collections::BTreeSet<u64> {
        let below = self.stack.split_last().map_or(&[][..], |(_, below)| below);
        let what = |id: &ObjId| {
            let (o, mut h) = (self.object(*id)?, Mixer::default());
            match &o.kind {
                ObjKind::Ability(a) => (o.controller, &a.body, &a.only_if, &a.whole).hash(&mut h),
                _ => (o.controller, self.chars(*id)).hash(&mut h),
            }
            Some(h.finish())
        };
        below.iter().filter_map(what).collect()
    }

    /// The same for two states that differ only in ids, times, and turn number, and with `ignore_uses`
    /// in how often abilities were used this turn. With `only_top`, whatever is on the stack below its top doesn't
    /// count.
    fn shape(&self, ignore_uses: bool, only_top: bool) -> u64 {
        let mut s = Shape {
            hash: Mixer::default(),
            next: Number::Plain,
            others: Number::Plain,
            ignore_uses,
            ids: vec![],
            met: 0,
            todo: Default::default(),
            far: 0,
            times: vec![],
            names: BTreeMap::new(),
        };
        let t = &self.turn;
        // Phases are numbered as they are created. Only where one ends matters.
        let before = std::iter::once(t.phase).chain(t.queue.iter().map(|s| s.phase));
        let queue = t.queue.iter().zip(before).map(|(s, last)| (s.step, s.phase != last));
        let queue: Vec<_> = queue.collect();
        let stack = &self.stack[if only_top { self.stack.len().saturating_sub(1) } else { 0 }..];
        (&self.players, &self.battlefield, stack, &self.exile, &self.command, &self.frames)
            .serialize(&mut s)
            .and_then(|()| self.phased_out.serialize(&mut s))
            .and_then(|()| (t.active, t.step, queue, &t.attackers, &t.blockers).serialize(&mut s))
            .and_then(|()| (&t.struck, t.regular, &t.extra).serialize(&mut s))
            .and_then(|()| (&self.markers, &self.owed, &self.titles, self.time).serialize(&mut s))
            .and_then(|()| (&self.triggered, &self.delayed).serialize(&mut s))
            .expect("hashing can't fail");
        // How much is left of what is used up, which ends some day. [CR 104.4b, 615.7]
        let rules = self.lasting.with(Some(Kinds::these(&[Has::Replace]))).flat_map(|e| &e.rules);
        let shields = rules.filter_map(|a| match a {
            Ability::Replace(r) => r.next.as_ref(),
            _ => None,
        });
        shields.for_each(|next| next.hash(&mut s.hash));
        // Those nearest to what is still there first, so that it is known how far each is.
        while let Some(far) = s.todo.iter().position(|ids| !ids.is_empty()) {
            let id = s.todo[far].pop().expect("it isn't empty");
            let gone = self.object(id).is_none_or(|o| o.departed.is_some());
            if gone && far == FAR {
                continue;
            }
            s.far = if gone { far + 1 } else { 0 };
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
    /// It only tells some things apart, such as the abilities that one effect has given.
    Name,
    /// How much of something there was this turn.
    SoFar,
}

/// How many objects that have left can lead to another one, for that to matter. One remembers what
/// it became, which has left as well, and so on up to the present: in a loop, there are always more.
const FAR: usize = 3;

struct Shape {
    hash: Mixer,
    next: Number,
    /// What the numbers after that are.
    others: Number,
    ignore_uses: bool,
    /// For each object met, one more than how many were met before it, or 0.
    ids: Vec<u32>,
    met: u32,
    /// Objects met but not looked at, by how many that have left lead to them.
    todo: [Vec<ObjId>; FAR + 1],
    /// How far those are that are met now.
    far: usize,
    times: Vec<u64>,
    names: BTreeMap<u64, usize>,
}

impl Shape {
    fn number(&mut self, n: u64) {
        match std::mem::replace(&mut self.next, self.others) {
            Number::Plain => self.hash.write_u64(n),
            Number::Id => {
                let id = ObjId(n as u32);
                if self.ids.len() <= id.0 as usize {
                    self.ids.resize(id.0 as usize + 1, 0);
                }
                let i = &mut self.ids[id.0 as usize];
                if *i == 0 {
                    self.met += 1;
                    *i = self.met;
                    self.todo[self.far].push(id);
                }
                self.hash.write_u32(*i);
            }
            Number::Time => self.times.push(n),
            // 0 is what an object has of its own.
            Number::Name if n == 0 => self.hash.write_usize(0),
            Number::Name => {
                let new = self.names.len() + 1;
                self.hash.write_usize(*self.names.entry(n).or_insert(new));
            }
            Number::SoFar => self.hash.write_u64(n.min(PLENTY)),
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

impl<'a> Serializer for &'a mut Shape {
    type Ok = ();
    type Error = Never;
    type SerializeSeq = Self;
    type SerializeTuple = Self;
    type SerializeTupleStruct = Self;
    type SerializeTupleVariant = Self;
    type SerializeMap = Self;
    type SerializeStruct = Fields<'a>;
    type SerializeStructVariant = Fields<'a>;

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
    fn serialize_struct(self, of: &'static str, _: usize) -> Result<Fields<'a>, Never> {
        Ok(Fields { shape: self, of })
    }
    fn serialize_struct_variant(
        self,
        of: &'static str,
        i: u32,
        _: &str,
        _: usize,
    ) -> Result<Fields<'a>, Never> {
        self.hash.write_u32(i);
        Ok(Fields { shape: self, of })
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

/// The fields of a struct with this name.
struct Fields<'a> {
    shape: &'a mut Shape,
    of: &'static str,
}

/// The fields with a number that isn't plain, whatever they belong to: times, and how much of something
/// there was this turn.
const WHEN: &[&str] = &[
    "timestamp",
    "at",
    "controlled_since",
    "world_since",
    "arrived",
    "attacked_at",
    "blocked_at",
    "was_blocked_at",
    "turned_at",
    "created",
    "turn_began",
    "upkeep_began",
    "last_upkeep_began",
];
const SO_FAR: &[&str] =
    &["drawn", "drawn_in_step", "hurt", "life_lost", "expended", "descended", "dilemmas", "turns"];
/// Those for which it depends on that.
const SOME: &[&str] = &["link", "of", "given", "linked", "stamps", "phased", "with"];

/// The first letters that the names of these fields have, for each length: nearly all others can be told
/// apart by that.
const LETTERS: [u32; 32] = {
    let (mut out, lists, mut i) = ([0; 32], [WHEN, SO_FAR, SOME], 0);
    while i < lists.len() {
        let mut j = 0;
        while j < lists[i].len() {
            let name = lists[i][j].as_bytes();
            out[name.len()] |= 1 << (name[0] - b'a');
            j += 1;
        }
        i += 1;
    }
    out
};

/// What the first number in a field is, and what the others are.
fn numbers_in(of: &str, field: &str) -> (Number, Number) {
    use Number::*;
    let first = field.as_bytes().first().map_or(31, |b| b.wrapping_sub(b'a').min(31));
    if LETTERS.get(field.len()).is_none_or(|all| all >> first & 1 == 0) {
        return (Plain, Plain);
    }
    match (of, field) {
        ("AbilityId", "link" | "of") | ("Scope" | "Delayed", "given") => (Name, Plain),
        ("Links", "of") | ("Object", "linked") => (Name, Name),
        ("Object", "stamps") | ("Return", "phased") => (Time, Time),
        ("Delayed", "with") => (Time, Plain),
        _ if WHEN.contains(&field) => (Time, Plain),
        _ if SO_FAR.contains(&field) => (SoFar, Plain),
        _ => (Plain, Plain),
    }
}

impl Fields<'_> {
    fn field<T: Serialize + ?Sized>(&mut self, name: &str, v: &T) -> Result<(), Never> {
        let shape = &mut *self.shape;
        if name == "used" && shape.ignore_uses {
            return Ok(());
        }
        let (next, others) = numbers_in(self.of, name);
        let before = std::mem::replace(&mut shape.others, others);
        shape.next = next;
        v.serialize(&mut *shape)?;
        // Perhaps there was no number.
        (shape.others, shape.next) = (before, before);
        Ok(())
    }
}

macro_rules! structs {
    ($($trait:ident),*) => {$(
        impl ser::$trait for Fields<'_> {
            type Ok = ();
            type Error = Never;
            fn serialize_field<T: Serialize + ?Sized>(
                &mut self,
                name: &'static str,
                v: &T,
            ) -> Result<(), Never> {
                self.field(name, v)
            }
            fn end(self) -> Result<(), Never> {
                Ok(())
            }
        }
    )*};
}
structs!(SerializeStruct, SerializeStructVariant);
