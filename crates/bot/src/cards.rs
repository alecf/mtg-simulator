//! What a card is, as numbers: made from its definition without knowing what any of it means.

use mtg_cards::CardDb;
use mtg_engine::{
    types::{CardType, Color, Flag},
    view::Chars,
};
use serde_json::Value;
use std::{
    collections::HashMap,
    sync::{Arc, RwLock},
};

/// How many numbers there are for each card: a few that are plain, and the others for the words of the definition.
pub const FEATURES: usize = PLAIN + WORDS;
pub(crate) const PLAIN: usize = 24;
const WORDS: usize = 256;

/// A word of a definition where it stands. A definition is a tree, and a bag of these keeps what matters of it: "3" is
/// the 3 of an amount of damage, because the two words above it are there too.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub struct Node {
    /// Its word and the two above it (`Book::words`, from 1, or 0 for one that isn't known); its place among its
    /// brothers, and that of the one above it; and its number, in tenths.
    pub kind: [i32; KIND],
    /// Which ability of the card it belongs to. The last number is for those that belong to none.
    pub ability: u8,
}
pub const KIND: usize = 6;
pub const ABILITIES: usize = 7;
/// Places of brothers are told apart up to this one.
const LAST: usize = 7;

/// A row of the table of cards.
#[derive(Clone, Debug)]
pub struct Row {
    /// Its place among the cards that are known by name, from 1, or 0.
    pub identity: u32,
    /// For people. The network never sees it.
    pub name: Arc<str>,
    /// Its definition, as it was read.
    pub definition: Arc<Value>,
    pub features: Arc<[f32]>,
    pub nodes: Arc<[Node]>,
}

/// All cards and tokens that came up. Rows are never changed or removed, but which number one gets is chance, if
/// games are played at the same time: nothing may depend on it.
pub struct Book {
    db: CardDb,
    /// Those with an identity.
    known: HashMap<Arc<str>, u32>,
    /// The words of definitions that the network knows.
    words: HashMap<Arc<str>, i32>,
    table: RwLock<(HashMap<String, u32>, Vec<Row>)>,
}

impl Book {
    pub fn new(db: CardDb, known: &[String], words: &[String]) -> Self {
        let known = (known.iter().enumerate()).map(|(i, n)| (n.as_str().into(), i as u32 + 1));
        let words = (words.iter().enumerate()).map(|(i, w)| (w.as_str().into(), i as i32 + 1));
        Book { db, known: known.collect(), words: words.collect(), table: RwLock::default() }
    }
    pub fn row(&self, n: u32) -> Row {
        self.table.read().expect("nobody panics here").1[n as usize].clone()
    }
    pub fn rows(&self) -> Vec<Row> {
        self.table.read().expect("nobody panics here").1.clone()
    }
    /// The row of a card, or of something else that has this name, such as a token.
    pub fn find(&self, name: &str, chars: &Chars) -> u32 {
        let card = self.db.get(name);
        let key = match card {
            Some(_) => name.to_string(),
            // Tokens with the same name can be different things.
            None => format!(
                "{name}|{:?}|{:?}|{:?}|{}",
                chars.power,
                chars.toughness,
                chars.colors,
                chars.abilities.len()
            ),
        };
        if let Some(n) = self.table.read().expect("nobody panics here").0.get(&key) {
            return *n;
        }
        let printed = card.map(|def| Chars::printed(def));
        let chars = printed.as_ref().unwrap_or(chars);
        let (features, definition) = (features(chars), Arc::new(definition(chars)));
        let nodes = nodes(&definition, &self.words).into();
        let identity = self.known.get(name).copied().unwrap_or(0);
        let mut table = self.table.write().expect("nobody panics here");
        if let Some(n) = table.0.get(&key) {
            return *n;
        }
        let n = table.1.len() as u32;
        table.1.push(Row {
            identity,
            name: name.into(),
            definition,
            features: features.into(),
            nodes,
        });
        table.0.insert(key, n);
        n
    }
}

/// What the rules engine plays it by. The name isn't there.
fn definition(c: &Chars) -> Value {
    let mut value = serde_json::to_value(c).expect("they can be saved");
    if let Some(all) = value.as_object_mut() {
        for not in ["name", "same_as", "more_names", "colors", "power", "toughness"] {
            all.remove(not);
        }
    }
    value
}

/// Its numbers. The name isn't among them.
fn features(c: &Chars) -> Vec<f32> {
    let mut out = vec![0.0; FEATURES];
    let types = [
        CardType::Land,
        CardType::Creature,
        CardType::Instant,
        CardType::Sorcery,
        CardType::Artifact,
        CardType::Enchantment,
        CardType::Planeswalker,
        CardType::Battle,
    ];
    for (i, t) in types.into_iter().enumerate() {
        out[i] = f32::from(c.is(t));
    }
    for (i, color) in Color::ALL.iter().enumerate() {
        out[8 + i] = f32::from(c.colors.contains(*color));
    }
    out[13] = c.mana_value(0) as f32 / 4.0;
    out[14] = c.power.unwrap_or(0) as f32 / 4.0;
    out[15] = c.toughness.unwrap_or(0) as f32 / 4.0;
    out[16] = c.loyalty.unwrap_or(0) as f32 / 4.0;
    out[17] = c.abilities.len() as f32 / 2.0;
    let value = definition(c);
    let mut words = vec![0.0f32; WORDS];
    read(&value, "", &mut words);
    for (to, n) in out[PLAIN..].iter_mut().zip(words) {
        *to = n.signum() * n.abs().ln_1p();
    }
    out
}

/// Counts each word of a definition, alone and with the one it is in. Numbers count as much as they are.
fn read(v: &Value, inside: &str, to: &mut [f32]) {
    let mut word = |w: &str, n: f32| {
        for text in [w.to_string(), format!("{inside}>{w}")] {
            let h = hash(&text);
            // Half of them count downwards, so that words in the same place don't add up to something else.
            to[h as usize % WORDS] += if h >> 40 & 1 == 0 { n } else { -n };
        }
    };
    match v {
        Value::Null | Value::Bool(false) => {}
        Value::Bool(true) => word("true", 1.0),
        Value::Number(n) => word("number", n.as_f64().unwrap_or(0.0).clamp(-20.0, 20.0) as f32),
        Value::String(s) => word(s, 1.0),
        Value::Array(all) => all.iter().for_each(|x| read(x, inside, to)),
        Value::Object(all) => {
            for (k, x) in all {
                let empty = match x {
                    Value::Null | Value::Bool(false) => true,
                    Value::Array(v) => v.is_empty(),
                    Value::Object(v) => v.is_empty(),
                    _ => false,
                };
                if !empty {
                    word_in(k, inside, to);
                    read(x, k, to);
                }
            }
        }
    }
}
fn word_in(w: &str, inside: &str, to: &mut [f32]) {
    let h = hash(&format!("{inside}>{w}"));
    to[h as usize % WORDS] += if h >> 40 & 1 == 0 { 1.0 } else { -1.0 };
}

/// FNV-1a: always the same, whatever the version of Rust.
fn hash(s: &str) -> u64 {
    let h = s
        .bytes()
        .fold(0xcbf2_9ce4_8422_2325u64, |h, b| (h ^ u64::from(b)).wrapping_mul(0x0100_0000_01b3));
    h ^ h >> 29
}

/// Calls `f` for each word of a definition, from the top down: with the number of the one above it, the word, its
/// number, and its place among its brothers. It says which number the word gets.
fn walk(v: &Value, f: &mut impl FnMut(usize, &str, f64, usize) -> usize) {
    let root = f(0, "card", 0.0, 0);
    below(v, root, 0, 1, f);
}
fn below(
    v: &Value,
    up: usize,
    place: usize,
    depth: usize,
    f: &mut impl FnMut(usize, &str, f64, usize) -> usize,
) {
    match v {
        Value::Null | Value::Bool(false) => {}
        Value::Bool(true) => {
            f(up, "true", 0.0, place);
        }
        Value::Number(n) => {
            f(up, "number", n.as_f64().unwrap_or(0.0).clamp(-20.0, 20.0), place);
        }
        Value::String(s) if s.contains('{') => {
            // Mana: each symbol is a word.
            for symbol in s.split('{').filter_map(|x| x.split_once('}')) {
                match symbol.0.parse::<u8>() {
                    Ok(n) => f(up, "{generic}", n.into(), 0),
                    Err(_) => f(up, &format!("{{{}}}", symbol.0), 0.0, 0),
                };
            }
        }
        Value::String(s) => {
            f(up, s, 0.0, place);
        }
        Value::Array(all) => all.iter().enumerate().for_each(|(i, x)| below(x, up, i, depth, f)),
        Value::Object(all) => {
            for (k, x) in all {
                let empty = match x {
                    Value::Null | Value::Bool(false) => true,
                    Value::Array(v) => v.is_empty(),
                    Value::Object(v) => v.is_empty(),
                    // What every card has and nearly none uses.
                    Value::Number(n) => depth == 1 && n.as_f64() == Some(0.0),
                    _ => false,
                };
                if !empty {
                    let this = f(up, k, 0.0, place);
                    below(x, this, 0, depth + 1, f);
                }
            }
        }
    }
}

fn nodes(definition: &Value, words: &HashMap<Arc<str>, i32>) -> Vec<Node> {
    // With where each one's parent is, and whether it is the list of abilities.
    let mut out: Vec<(Node, usize, bool)> = vec![];
    walk(definition, &mut |up, word, number, place| {
        let me = words.get(word).copied().unwrap_or(0);
        let place = place.min(LAST) as i32;
        let (mut above, mut upper) = ((me, place), me);
        let mut ability = ABILITIES as u8 - 1;
        if let Some((parent, over, is_list)) = out.get(up) {
            above = (parent.kind[0], parent.kind[3]);
            upper = out[*over].0.kind[0];
            ability = if *is_list { (place as u8).min(ability) } else { parent.ability };
        }
        let kind = [me, above.0, upper, place, above.1, (number * 10.0) as i32];
        out.push((Node { kind, ability }, up, word == "abilities"));
        out.len() - 1
    });
    out.into_iter().map(|n| n.0).collect()
}

/// The words of all definitions that are on several cards: one that is on few can't be learned from.
pub fn vocabulary<'a>(
    all: impl Iterator<Item = &'a Arc<mtg_engine::card::CardDef>>,
) -> Vec<String> {
    const SEVERAL: usize = 5;
    let mut counts: HashMap<String, usize> = HashMap::new();
    for card in all {
        let mut here = std::collections::HashSet::new();
        walk(&definition(&Chars::printed(card)), &mut |_, word, _, _| {
            here.insert(word.to_string());
            0
        });
        here.into_iter().for_each(|w| *counts.entry(w).or_default() += 1);
    }
    let mut words: Vec<_> = counts.into_iter().filter(|c| c.1 >= SEVERAL).map(|c| c.0).collect();
    words.sort();
    words
}
