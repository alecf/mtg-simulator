//! Replacing words in the text of an object (CR 612).
//!
//! Abilities are trees of many types, and a word can be anywhere in them. Any of them can
//! be written out with serde, so that is how all of them are gone through at once: as a
//! `Node`, in which each word is recognizable, and back.

use crate::types::{CardType, Color, CounterKind, Flag, ObjId, PlayerId, Subtype, SubtypeKind};
use crate::{
    card::{Ability, Body, Cost, Effects, Filter, Modify, Ref, Slot},
    keywords::Written,
};
use serde::{
    Deserialize, Serialize,
    de::{self, DeserializeOwned, DeserializeSeed, IntoDeserializer, Visitor, value::Error},
    ser::{self, Error as _},
};
use std::sync::Arc;

/// A word used as a color word, or as the name of a land type or creature type. [CR 612.2, 612.2a]
#[derive(Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash, Debug, Serialize, Deserialize)]
pub enum Word {
    Color(Color),
    Subtype(Subtype),
    /// Only for "choose a card type": the text of a card isn't changed like that. [CR 205.2a]
    CardType(CardType),
}

#[derive(Clone, Copy, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
pub enum WordKind {
    Color,
    BasicLandType,
    /// Any land type, basic or not.
    LandType,
    CreatureType,
    /// "Choose a card type". [CR 205.2a]
    CardType,
    /// "Choose a planeswalker type". [CR 205.3j]
    PlaneswalkerType,
}

impl Word {
    pub fn all(kind: WordKind) -> Vec<Word> {
        let types = |kind| Subtype::all(kind);
        match kind {
            WordKind::Color => Color::ALL.iter().copied().map(Word::Color).collect(),
            WordKind::BasicLandType => types(SubtypeKind::Land)
                .filter(|s| s.basic_land_color().is_some())
                .map(Word::Subtype)
                .collect(),
            WordKind::LandType => types(SubtypeKind::Land).map(Word::Subtype).collect(),
            WordKind::CreatureType => types(SubtypeKind::Creature).map(Word::Subtype).collect(),
            WordKind::PlaneswalkerType => {
                types(SubtypeKind::Planeswalker).map(Word::Subtype).collect()
            }
            WordKind::CardType => CardType::ALL.iter().copied().map(Word::CardType).collect(),
        }
    }
}

/// `t` with each `from` in it changed to `to`. [CR 612.2]
pub(crate) fn replace<T: Serialize + DeserializeOwned>(t: &T, from: Word, to: Word) -> T {
    let node = |w| match w {
        Word::Color(c) => c.serialize(Writer),
        Word::Subtype(s) => s.serialize(Writer),
        Word::CardType(t) => t.serialize(Writer),
    };
    let written = "everything in an ability can be written";
    let (from, to) = (node(from).expect(written), node(to).expect(written));
    put_for(t, &from, &to)
}
fn swap<T: Serialize + DeserializeOwned>(t: &T, from: &Ref, to: &Ref) -> T {
    let node = |r: &Ref| r.serialize(Writer).expect("a reference can be written");
    put_for(t, &node(from), &node(to))
}
/// The same with one kind of counter changed to another. See `Effect::ForEachKind`.
pub(crate) fn swap_kind(all: &Effects, from: &CounterKind, to: &CounterKind) -> Effects {
    let node = |k: &CounterKind| k.serialize(Writer).expect("a kind can be written");
    put_for(all, &node(from), &node(to))
}
fn put_for<T: Serialize + DeserializeOwned>(t: &T, from: &Node, to: &Node) -> T {
    let mut all = t.serialize(Writer).expect("everything in an ability can be written");
    all.replace(from, to);
    T::deserialize(all).expect("it was one before")
}

/// A cost in an ability that `giver` gives, which can refer to it. [CR 201.5a]
pub(crate) fn given_by(cost: &Vec<Cost>, giver: ObjId) -> Vec<Cost> {
    swap(cost, &Ref::Giver, &Ref::Maker(giver))
}

/// The abilities of a token that `maker` creates, which can refer to it. [CR 607.1d]
pub(crate) fn made_by(all: &[Ability], maker: ObjId) -> Vec<Ability> {
    let plain = |a: &&Ability| matches!(a, Ability::Keyword(_) | Ability::Named(_));
    if all.iter().filter(|a| !plain(a)).count() == 0 {
        return all.to_vec();
    }
    let node = |r: Ref| r.serialize(Writer).expect("a reference can be written");
    let written = "everything in an ability can be written";
    let mut out = all.serialize(Writer).expect(written);
    // What the token gives to something else has it from the token. [CR 201.5a]
    let given = |n: &Node| matches!(n, Node::Variant { of: "Modify", name: "Gain", .. });
    out.replace_unless(&node(Ref::Giver), &node(Ref::Maker(maker)), &given);
    Vec::deserialize(out).expect("they were some before")
}

/// An ability with each `Filter::Chosen` in it changed to what was chosen, for giving it to
/// something that doesn't know that. [CR 607.2d]
pub(crate) fn bind(a: &Ability, chosen: &impl Fn(&str) -> Filter) -> Ability {
    let written = "everything in an ability can be written";
    let mut all = a.serialize(Writer).expect(written);
    let is = |n: &Node| matches!(n, Node::Variant { of: "Filter", name: "Chosen", .. });
    if !all.any(&is) {
        return a.clone();
    }
    all.bind(chosen);
    Ability::deserialize(all).expect("it was one before")
}

/// An ability that is about "the chosen player", given by an effect that knows who that is: what gets
/// it doesn't. [CR 607.2d, 702.16k]
pub(crate) fn knowing(a: &Ability, slot: &Slot, who: PlayerId) -> Ability {
    let node = |f: Filter| f.serialize(Writer).expect("a filter can be written");
    let (slot, known) = (Ref::Slot(slot.clone()), Ref::Known(who));
    let a =
        put_for(a, &node(Filter::BelongsTo(slot.clone())), &node(Filter::BelongsTo(known.clone())));
    put_for(&a, &node(Filter::Among(slot)), &node(Filter::Among(known)))
}

/// `t`, from the definition of a keyword, with what a card says in the place of each `Given`.
pub(crate) fn fill(t: &Ability, with: &Written) -> Result<Ability, String> {
    let nodes = |r: Result<Node, Error>| match r {
        Ok(Node::List(v)) => v,
        _ => unreachable!("it is a list"),
    };
    let name = with.name.clone().unwrap_or_else(|| format!("{:?}", with.word).into());
    // Without anything that it spares, it spares nothing.
    let spares = match &with.spares[..] {
        [] => vec![Filter::OneOf(vec![])],
        v => v.to_vec(),
    };
    let given = Given {
        spares: nodes(spares.serialize(Writer)),
        cost: nodes(with.cost.serialize(Writer)),
        what: nodes(with.what.serialize(Writer)),
        effects: match with.ability.as_deref() {
            Some(Ability::Spell(b)) => nodes(b.effects.serialize(Writer)),
            _ => vec![],
        },
        below: nodes(with.below.serialize(Writer)),
        ability: with.ability.as_ref().map(|a| a.serialize(Writer).expect("it can be written")),
        n: with.n.as_ref().map(|n| n.serialize(Writer).expect("a number can be written")),
        name: Node::Text(name.to_string()),
    };
    let mut all = t.serialize(Writer).map_err(|e| e.to_string())?;
    let missing = |what| format!("{:?} needs {what}", with.word);
    if all.any(&|n| n.is_given("Cost")) && given.cost.is_empty() {
        return Err(missing("a cost"));
    }
    if all.any(&|n| n.is_given("Value")) && given.n.is_none() {
        return Err(missing("a number"));
    }
    if all.any(&|n| n.is_given("Ability")) && given.ability.is_none() {
        return Err(missing("an ability"));
    }
    if all.any(&|n| n.is_given("Effect")) && given.effects.is_empty() {
        return Err(missing("effects"));
    }
    all.fill(&given);
    Ability::deserialize(all).map_err(|e| format!("{:?}: {e}", with.word))
}
/// Whether it refers to the keyword ability's own name.
pub(crate) fn is_named(t: &Ability) -> bool {
    let all = t.serialize(Writer).expect("everything in an ability can be written");
    all.any(&|n| matches!(n, Node::Text(s) if s == "#name"))
}
/// Whether this word is anywhere in it: no part of the language can be forgotten here.
fn says<T: Serialize>(t: &T, word: (&str, &str)) -> bool {
    let all = t.serialize(Writer).expect("everything in an ability can be written");
    all.any(&|n| matches!(n, Node::Variant { of, name, .. } if (*of, *name) == word))
}
/// Whether it depends on what the targets are.
pub(crate) fn about_targets<T: Serialize>(t: &T) -> bool {
    says(t, ("Ref", "Target"))
}
/// Whether X has to be chosen for it. [CR 107.3a]
pub(crate) fn has_x<T: Serialize>(t: &T) -> bool {
    says(t, ("Value", "X"))
}
struct Given {
    spares: Vec<Node>,
    cost: Vec<Node>,
    what: Vec<Node>,
    effects: Vec<Node>,
    below: Vec<Node>,
    ability: Option<Node>,
    n: Option<Node>,
    name: Node,
}

/// Anything that can be written with serde. Enums and their variants keep their names, so a
/// color can't be mistaken for a type of mana. What is written as text by `collect_str`,
/// which subtypes are, is kept apart from names and other strings.
#[derive(Clone, PartialEq, Debug)]
enum Node {
    Bool(bool),
    Int(i64),
    Natural(u64),
    Text(String),
    Displayed(String),
    Nothing,
    Some(Box<Node>),
    Newtype(Box<Node>),
    List(Vec<Node>),
    Fields(Vec<(&'static str, Node)>),
    Variant { of: &'static str, name: &'static str, with: Option<Box<Node>> },
}

impl Node {
    fn is_given(&self, what: &str) -> bool {
        matches!(self, Node::Variant { of, name: "Given", .. } if *of == what)
    }
    fn any(&self, is: &dyn Fn(&Node) -> bool) -> bool {
        is(self)
            || match self {
                Node::Some(n) | Node::Newtype(n) | Node::Variant { with: Some(n), .. } => n.any(is),
                Node::List(v) => v.iter().any(|n| n.any(is)),
                Node::Fields(v) => v.iter().any(|(_, n)| n.any(is)),
                _ => false,
            }
    }
    /// Costs and filters take their place among others in a list.
    fn fill(&mut self, given: &Given) {
        if self.is_given("Value") {
            *self = given.n.clone().expect("it has been checked");
            return;
        }
        if self.is_given("Ability") {
            *self = given.ability.clone().expect("it has been checked");
            return;
        }
        match self {
            Node::Text(s) if s == "#name" => *self = given.name.clone(),
            Node::Some(n) | Node::Newtype(n) | Node::Variant { with: Some(n), .. } => n.fill(given),
            Node::List(v) => {
                for mut n in std::mem::take(v) {
                    if n.is_given("Cost") {
                        v.extend(given.cost.iter().cloned());
                    } else if n.is_given("Filter") {
                        v.extend(given.what.iter().cloned());
                    } else if n.is_given("Effect") {
                        v.extend(given.effects.iter().cloned());
                    } else if matches!(n, Node::Variant { of: "Ability", name: "Below", .. }) {
                        v.extend(given.below.iter().cloned());
                    } else if matches!(n, Node::Variant { of: "Filter", name: "Spared", .. }) {
                        v.extend(given.spares.iter().cloned());
                    } else {
                        n.fill(given);
                        v.push(n);
                    }
                }
            }
            Node::Fields(v) => v.iter_mut().for_each(|(_, n)| n.fill(given)),
            _ => {}
        }
    }
    /// Remove everything in square brackets. [CR 702.148a]
    fn unbracket(&mut self) {
        match self {
            Node::Some(n) | Node::Newtype(n) | Node::Variant { with: Some(n), .. } => n.unbracket(),
            Node::List(v) => {
                v.retain(|n| !matches!(n, Node::Variant { of: "Filter", name: "Bracketed", .. }));
                v.iter_mut().for_each(Node::unbracket);
            }
            Node::Fields(v) => v.iter_mut().for_each(|(_, n)| n.unbracket()),
            _ => {}
        }
    }
    fn bind(&mut self, chosen: &impl Fn(&str) -> Filter) {
        if let Node::Variant { of: "Filter", name: "Chosen", with: Some(slot) } = self {
            let Node::Text(slot) = &**slot else { unreachable!("a slot is a name") };
            *self = chosen(slot).serialize(Writer).expect("a filter can be written");
            return;
        }
        match self {
            Node::Some(n) | Node::Newtype(n) | Node::Variant { with: Some(n), .. } => {
                n.bind(chosen);
            }
            Node::List(v) => v.iter_mut().for_each(|n| n.bind(chosen)),
            Node::Fields(v) => v.iter_mut().for_each(|(_, n)| n.bind(chosen)),
            _ => {}
        }
    }
    fn replace(&mut self, from: &Node, to: &Node) {
        self.replace_unless(from, to, &|_| false);
    }
    /// But not within what is like this.
    fn replace_unless(&mut self, from: &Node, to: &Node, skip: &dyn Fn(&Node) -> bool) {
        if self == from {
            *self = to.clone();
            return;
        }
        if skip(self) {
            return;
        }
        match self {
            Node::Some(n) | Node::Newtype(n) | Node::Variant { with: Some(n), .. } => {
                n.replace_unless(from, to, skip);
            }
            Node::List(v) => v.iter_mut().for_each(|n| n.replace_unless(from, to, skip)),
            Node::Fields(v) => v.iter_mut().for_each(|(_, n)| n.replace_unless(from, to, skip)),
            _ => {}
        }
    }
}

/// What a spell says when it has been changed like this.
pub(crate) fn changed(b: &Body, m: &Modify) -> Body {
    match m {
        Modify::EachTarget => each_target(b),
        Modify::NoBrackets => {
            let written = "everything in an ability can be written";
            let mut all = b.serialize(Writer).expect(written);
            all.unbracket();
            Body::deserialize(all).expect("it was one before")
        }
        _ => b.clone(),
    }
}
/// With "each" in the place of "target": what could have been a target is what it is about.
/// [CR 702.96a]
fn each_target(b: &Body) -> Body {
    let mut out = b.clone();
    for (i, t) in b.targets.iter().enumerate() {
        out = swap(&out, &Ref::Target(i), &Ref::All(t.what.clone()));
    }
    out.targets.clear();
    for m in out.modes.iter_mut().flat_map(|m| &mut m.options) {
        *m = Arc::new(each_target(m));
    }
    out
}

struct Writer;

/// Something with several parts, and the variant it is in.
struct Parts {
    variant: Option<(&'static str, &'static str)>,
    list: Vec<Node>,
    fields: Vec<(&'static str, Node)>,
}

impl Parts {
    fn new(variant: Option<(&'static str, &'static str)>) -> Self {
        Parts { variant, list: vec![], fields: vec![] }
    }
    fn wrap(variant: Option<(&'static str, &'static str)>, n: Node) -> Node {
        match variant {
            Some((of, name)) => Node::Variant { of, name, with: Some(Box::new(n)) },
            None => n,
        }
    }
    fn listed(self) -> Result<Node, Error> {
        Ok(Self::wrap(self.variant, Node::List(self.list)))
    }
    fn named(self) -> Result<Node, Error> {
        Ok(Self::wrap(self.variant, Node::Fields(self.fields)))
    }
}

macro_rules! numbers {
    ($($f:ident $t:ty => $node:ident,)*) => {$(
        fn $f(self, v: $t) -> Result<Node, Error> {
            Ok(Node::$node(v.into()))
        }
    )*};
}

impl ser::Serializer for Writer {
    type Ok = Node;
    type Error = Error;
    type SerializeSeq = Parts;
    type SerializeTuple = Parts;
    type SerializeTupleStruct = Parts;
    type SerializeTupleVariant = Parts;
    /// No ability has one in it.
    type SerializeMap = ser::Impossible<Node, Error>;
    type SerializeStruct = Parts;
    type SerializeStructVariant = Parts;

    numbers! {
        serialize_bool bool => Bool,
        serialize_i8 i8 => Int,
        serialize_i16 i16 => Int,
        serialize_i32 i32 => Int,
        serialize_i64 i64 => Int,
        serialize_u8 u8 => Natural,
        serialize_u16 u16 => Natural,
        serialize_u32 u32 => Natural,
        serialize_u64 u64 => Natural,
        serialize_str &str => Text,
        serialize_char char => Text,
    }
    fn serialize_f32(self, _: f32) -> Result<Node, Error> {
        Err(Error::custom("there are no fractions in abilities"))
    }
    fn serialize_f64(self, _: f64) -> Result<Node, Error> {
        Err(Error::custom("there are no fractions in abilities"))
    }
    fn serialize_bytes(self, _: &[u8]) -> Result<Node, Error> {
        Err(Error::custom("there are no bytes in abilities"))
    }
    fn collect_str<T: ?Sized + std::fmt::Display>(self, v: &T) -> Result<Node, Error> {
        Ok(Node::Displayed(v.to_string()))
    }
    fn serialize_none(self) -> Result<Node, Error> {
        Ok(Node::Nothing)
    }
    fn serialize_some<T: ?Sized + Serialize>(self, v: &T) -> Result<Node, Error> {
        Ok(Node::Some(Box::new(v.serialize(Writer)?)))
    }
    fn serialize_unit(self) -> Result<Node, Error> {
        Ok(Node::Nothing)
    }
    fn serialize_unit_struct(self, _: &'static str) -> Result<Node, Error> {
        Ok(Node::Nothing)
    }
    fn serialize_unit_variant(
        self,
        of: &'static str,
        _: u32,
        name: &'static str,
    ) -> Result<Node, Error> {
        Ok(Node::Variant { of, name, with: None })
    }
    fn serialize_newtype_struct<T: ?Sized + Serialize>(
        self,
        _: &'static str,
        v: &T,
    ) -> Result<Node, Error> {
        Ok(Node::Newtype(Box::new(v.serialize(Writer)?)))
    }
    fn serialize_newtype_variant<T: ?Sized + Serialize>(
        self,
        of: &'static str,
        _: u32,
        name: &'static str,
        v: &T,
    ) -> Result<Node, Error> {
        Ok(Parts::wrap(Some((of, name)), v.serialize(Writer)?))
    }
    fn serialize_seq(self, _: Option<usize>) -> Result<Parts, Error> {
        Ok(Parts::new(None))
    }
    fn serialize_tuple(self, _: usize) -> Result<Parts, Error> {
        Ok(Parts::new(None))
    }
    fn serialize_tuple_struct(self, _: &'static str, _: usize) -> Result<Parts, Error> {
        Ok(Parts::new(None))
    }
    fn serialize_tuple_variant(
        self,
        of: &'static str,
        _: u32,
        name: &'static str,
        _: usize,
    ) -> Result<Parts, Error> {
        Ok(Parts::new(Some((of, name))))
    }
    fn serialize_map(self, _: Option<usize>) -> Result<Self::SerializeMap, Error> {
        Err(ser::Error::custom("no ability has a map in it"))
    }
    fn serialize_struct(self, _: &'static str, _: usize) -> Result<Parts, Error> {
        Ok(Parts::new(None))
    }
    fn serialize_struct_variant(
        self,
        of: &'static str,
        _: u32,
        name: &'static str,
        _: usize,
    ) -> Result<Parts, Error> {
        Ok(Parts::new(Some((of, name))))
    }
}

macro_rules! lists {
    ($($t:ident $f:ident,)*) => {$(
        impl ser::$t for Parts {
            type Ok = Node;
            type Error = Error;
            fn $f<T: ?Sized + Serialize>(&mut self, v: &T) -> Result<(), Error> {
                self.list.push(v.serialize(Writer)?);
                Ok(())
            }
            fn end(self) -> Result<Node, Error> {
                self.listed()
            }
        }
    )*};
}
lists! {
    SerializeSeq serialize_element,
    SerializeTuple serialize_element,
    SerializeTupleStruct serialize_field,
    SerializeTupleVariant serialize_field,
}

macro_rules! structs {
    ($($t:ident)*) => {$(
        impl ser::$t for Parts {
            type Ok = Node;
            type Error = Error;
            fn serialize_field<T: ?Sized + Serialize>(
                &mut self,
                name: &'static str,
                v: &T,
            ) -> Result<(), Error> {
                self.fields.push((name, v.serialize(Writer)?));
                Ok(())
            }
            fn end(self) -> Result<Node, Error> {
                self.named()
            }
        }
    )*};
}
structs! { SerializeStruct SerializeStructVariant }

impl<'de> IntoDeserializer<'de, Error> for Node {
    type Deserializer = Self;
    fn into_deserializer(self) -> Self {
        self
    }
}

impl<'de> de::Deserializer<'de> for Node {
    type Error = Error;

    fn deserialize_any<V: Visitor<'de>>(self, visitor: V) -> Result<V::Value, Error> {
        match self {
            Node::Bool(b) => visitor.visit_bool(b),
            Node::Int(n) => visitor.visit_i64(n),
            Node::Natural(n) => visitor.visit_u64(n),
            Node::Text(s) | Node::Displayed(s) => visitor.visit_string(s),
            Node::Nothing => visitor.visit_unit(),
            Node::Some(n) => visitor.visit_some(*n),
            Node::Newtype(n) => visitor.visit_newtype_struct(*n),
            Node::List(v) => visitor.visit_seq(de::value::SeqDeserializer::new(v.into_iter())),
            Node::Fields(v) => visitor.visit_map(de::value::MapDeserializer::new(v.into_iter())),
            Node::Variant { .. } => visitor.visit_enum(self),
        }
    }
    fn deserialize_option<V: Visitor<'de>>(self, visitor: V) -> Result<V::Value, Error> {
        match self {
            Node::Nothing => visitor.visit_none(),
            n => n.deserialize_any(visitor),
        }
    }
    serde::forward_to_deserialize_any! {
        bool i8 i16 i32 i64 i128 u8 u16 u32 u64 u128 f32 f64 char str string bytes byte_buf
        unit unit_struct newtype_struct seq tuple tuple_struct map struct enum identifier
        ignored_any
    }
}

impl<'de> de::EnumAccess<'de> for Node {
    type Error = Error;
    type Variant = Self;
    fn variant_seed<V: DeserializeSeed<'de>>(self, seed: V) -> Result<(V::Value, Self), Error> {
        let Node::Variant { name, .. } = &self else { unreachable!("only variants come here") };
        let v = seed.deserialize(IntoDeserializer::<Error>::into_deserializer(*name))?;
        Ok((v, self))
    }
}

impl Node {
    fn content(self) -> Result<Node, Error> {
        match self {
            Node::Variant { with: Some(n), .. } => Ok(*n),
            _ => Err(de::Error::custom("a variant without content")),
        }
    }
}

impl<'de> de::VariantAccess<'de> for Node {
    type Error = Error;
    fn unit_variant(self) -> Result<(), Error> {
        Ok(())
    }
    fn newtype_variant_seed<T: DeserializeSeed<'de>>(self, seed: T) -> Result<T::Value, Error> {
        seed.deserialize(self.content()?)
    }
    fn tuple_variant<V: Visitor<'de>>(self, _: usize, visitor: V) -> Result<V::Value, Error> {
        de::Deserializer::deserialize_any(self.content()?, visitor)
    }
    fn struct_variant<V: Visitor<'de>>(
        self,
        _: &'static [&'static str],
        visitor: V,
    ) -> Result<V::Value, Error> {
        de::Deserializer::deserialize_any(self.content()?, visitor)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{
        card::{Ability, Filter, Modify},
        types::ManaType,
    };

    // [CR 612.2]
    #[test]
    fn only_words_used_in_the_right_way() {
        let goblin: Subtype = "Goblin".parse().unwrap();
        let elf: Subtype = "Elf".parse().unwrap();
        let ability = |s: Subtype, c| {
            Ability::Enchant(vec![
                Filter::Subtype(s),
                Filter::Named("Goblin".into()),
                Filter::Not(Box::new(Filter::Color(c))),
            ])
        };
        let a = ability(goblin, Color::Red);
        let b = replace(&a, Word::Subtype(goblin), Word::Subtype(elf));
        assert_eq!(b, ability(elf, Color::Red));
        let c = replace(&b, Word::Color(Color::Red), Word::Color(Color::Blue));
        assert_eq!(c, ability(elf, Color::Blue));
        // Mana symbols aren't words.
        let mana = vec![ManaType::Red, ManaType::Colorless];
        assert_eq!(replace(&mana, Word::Color(Color::Red), Word::Color(Color::Blue)), mana);
        let colors = Modify::Colors { colors: vec![Color::Red], keep: true };
        let blue = Modify::Colors { colors: vec![Color::Blue], keep: true };
        assert_eq!(replace(&colors, Word::Color(Color::Red), Word::Color(Color::Blue)), blue);
    }
}
