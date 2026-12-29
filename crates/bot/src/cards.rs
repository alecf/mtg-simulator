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
const PLAIN: usize = 24;
const WORDS: usize = 256;

/// A row of the table of cards.
#[derive(Clone, Debug)]
pub struct Row {
    /// Its place among the cards that are known by name, from 1, or 0.
    pub identity: u32,
    pub features: Arc<[f32]>,
}

/// All cards and tokens that came up. Rows are never changed or removed, but which number one gets is chance, if
/// games are played at the same time: nothing may depend on it.
pub struct Book {
    db: CardDb,
    /// Those with an identity.
    known: HashMap<Arc<str>, u32>,
    table: RwLock<(HashMap<String, u32>, Vec<Row>)>,
}

impl Book {
    pub fn new(db: CardDb, known: &[String]) -> Self {
        let known = (known.iter().enumerate()).map(|(i, n)| (n.as_str().into(), i as u32 + 1));
        Book { db, known: known.collect(), table: RwLock::default() }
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
        let features = match card {
            Some(def) => features(&Chars::printed(def)),
            None => features(chars),
        };
        let identity = self.known.get(name).copied().unwrap_or(0);
        let mut table = self.table.write().expect("nobody panics here");
        if let Some(n) = table.0.get(&key) {
            return *n;
        }
        let n = table.1.len() as u32;
        table.1.push(Row { identity, features: features.into() });
        table.0.insert(key, n);
        n
    }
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
    let mut value = serde_json::to_value(c).expect("they can be saved");
    if let Some(all) = value.as_object_mut() {
        for not in ["name", "same_as", "more_names", "colors", "power", "toughness"] {
            all.remove(not);
        }
    }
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
