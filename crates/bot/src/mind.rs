//! The network, as it plays: `python/mtg_bot/net.py` has the same for learning, and a test compares the two.
//!
//! A card is its definition plus what was learned about that card. An object is its card and what holds for it now.
//! The state is the sum and the maximum of the objects in each place, and the numbers about the game. An option is
//! scored by what kind it is, the objects it is about, and the state.

use crate::{
    cards::{Book, FEATURES},
    input::{GLOBALS, GROUPS, Input, OBJECT, OPTION},
};
use serde_json::Value;
use std::collections::HashMap;

/// `y += x * w` for each row of a matrix. Most inputs are zero, and those cost nothing.
struct Layer {
    outputs: usize,
    weights: Vec<f32>,
    bias: Vec<f32>,
}
impl Layer {
    fn add(&self, from: usize, x: impl IntoIterator<Item = f32>, to: &mut [f32]) {
        let rows = self.weights[from * self.outputs..].chunks_exact(self.outputs);
        for (x, row) in x.into_iter().zip(rows) {
            if x != 0.0 {
                for (y, w) in to.iter_mut().zip(row) {
                    *y = w.mul_add(x, *y);
                }
            }
        }
    }
    fn of(&self, x: &[f32]) -> Vec<f32> {
        let mut y = self.bias.clone();
        self.add(0, x.iter().copied(), &mut y);
        y
    }
}
fn relu(v: &mut [f32]) {
    v.iter_mut().for_each(|x| *x = x.max(0.0));
}

pub struct Net {
    /// The names of the cards that it knows, in the order of their identities.
    pub cards: Vec<String>,
    /// Whatever the one who made it wrote down.
    pub about: Value,
    card: Layer,
    identity: Layer,
    object: [Layer; 2],
    state: [Layer; 2],
    value: [Layer; 2],
    query: Layer,
    option: Layer,
    taken: Layer,
    score: Layer,
}

/// What it says about a decision.
#[derive(Clone, PartialEq, Debug)]
pub struct Verdict {
    /// How likely each option is to be chosen.
    pub chances: Vec<f32>,
    /// How likely the player is to win.
    pub value: f32,
}

impl Net {
    /// A line of JSON that says what follows, and then all numbers one after the other.
    pub fn read(bytes: &[u8]) -> Result<Net, String> {
        let end = bytes.iter().position(|b| *b == b'\n').ok_or("there is no first line")?;
        let head: Value = serde_json::from_slice(&bytes[..end]).map_err(|e| e.to_string())?;
        let mut numbers =
            bytes[end + 1..].as_chunks::<4>().0.iter().map(|b| f32::from_le_bytes(*b));
        let mut found = HashMap::new();
        for t in head["tensors"].as_array().ok_or("no tensors")? {
            let name = t[0].as_str().ok_or("a tensor without a name")?;
            let shape = t[1].as_array().ok_or("a tensor without a shape")?;
            let shape: Vec<_> = shape.iter().map(|n| n.as_u64().unwrap_or(0) as usize).collect();
            let all: Vec<f32> = numbers.by_ref().take(shape.iter().product()).collect();
            if all.len() != shape.iter().product::<usize>() {
                return Err(format!("{name} is cut off"));
            }
            if !all.iter().all(|x| x.is_finite()) {
                return Err(format!("{name} has numbers that aren't any"));
            }
            found.insert(name.to_string(), (shape, all));
        }
        if numbers.next().is_some() {
            return Err("there is more than the first line says".into());
        }
        let mut layer = |name: &str, inputs: Option<usize>, bias: bool| {
            let mut get = |name: String| found.remove(&name).ok_or(format!("{name} is missing"));
            let (shape, weights) = get(format!("{name}.weight"))?;
            let [rows, outputs] = shape[..] else { return Err(format!("{name}: wrong shape")) };
            if inputs.is_some_and(|n| n != rows) {
                return Err(format!("{name}: {rows} inputs instead of {inputs:?}"));
            }
            let bias = if bias { get(format!("{name}.bias"))?.1 } else { vec![0.0; outputs] };
            if bias.len() != outputs {
                return Err(format!("{name}: wrong shape"));
            }
            Ok(Layer { outputs, weights, bias })
        };
        let cards = head["cards"].as_array().ok_or("no cards")?;
        let cards: Vec<_> = cards.iter().filter_map(|c| c.as_str().map(str::to_string)).collect();
        let card = layer("card", Some(FEATURES), true)?;
        let c = card.outputs;
        let identity = layer("identity", Some(cards.len() + 1), false)?;
        let first = layer("object1", Some(c + OBJECT), true)?;
        let second = layer("object2", Some(first.outputs), true)?;
        let o = second.outputs;
        let state1 = layer("state1", Some(GLOBALS + GROUPS * 2 * o), true)?;
        let state2 = layer("state2", Some(state1.outputs), true)?;
        let s = state2.outputs;
        let value1 = layer("value1", Some(s), true)?;
        let value2 = layer("value2", Some(value1.outputs), true)?;
        let net = Net {
            query: layer("query", Some(s), true)?,
            option: layer("option", Some(OPTION + 2 * o), false)?,
            taken: layer("taken", Some(o), false)?,
            score: layer("score", None, true)?,
            about: head["about"].clone(),
            object: [first, second],
            state: [state1, state2],
            value: [value1, value2],
            cards,
            card,
            identity,
        };
        let q = net.query.outputs;
        let fits = net.identity.outputs == c
            && net.option.outputs == q
            && net.taken.outputs == q
            && net.score.weights.len() == q
            && net.value[1].outputs == 1;
        if fits { Ok(net) } else { Err("its parts don't fit together".into()) }
    }
}

/// Uses a network for one game after the other, and remembers what it has worked out.
pub struct Mind<'a> {
    net: &'a Net,
    book: &'a Book,
    cards: HashMap<u32, Vec<f32>>,
    objects: HashMap<(u32, [i8; OBJECT]), Vec<f32>>,
}

impl<'a> Mind<'a> {
    pub fn new(net: &'a Net, book: &'a Book) -> Self {
        Mind { net, book, cards: HashMap::new(), objects: HashMap::new() }
    }

    fn object(&mut self, card: u32, about: &[i8; OBJECT]) -> &[f32] {
        if self.objects.len() > 20_000 {
            self.objects.clear();
        }
        let (net, book, cards) = (self.net, self.book, &mut self.cards);
        self.objects.entry((card, *about)).or_insert_with(|| {
            let c = cards.entry(card).or_insert_with(|| {
                let row = book.row(card);
                let mut y = net.card.of(&row.features);
                net.identity.add(row.identity as usize, [1.0], &mut y);
                relu(&mut y);
                y
            });
            let mut y = net.object[0].of(c);
            net.object[0].add(c.len(), about.iter().map(|n| f32::from(*n) / 4.0), &mut y);
            relu(&mut y);
            let mut y = net.object[1].of(&y);
            relu(&mut y);
            y
        })
    }

    pub fn judge(&mut self, input: &Input) -> Verdict {
        let net = self.net;
        let o = net.object[1].outputs;
        let mut pooled = vec![0.0f32; GROUPS * 2 * o];
        for row in &input.objects {
            let (count, at) = (f32::from(row.count) / 4.0, usize::from(row.group) * 2 * o);
            let y = self.object(row.card, &row.about);
            let (sum, most) = pooled[at..at + 2 * o].split_at_mut(o);
            for ((s, m), y) in sum.iter_mut().zip(most).zip(y) {
                *s = y.mul_add(count, *s);
                *m = m.max(*y);
            }
        }
        let mut y = net.state[0].of(&input.globals);
        net.state[0].add(GLOBALS, pooled, &mut y);
        relu(&mut y);
        let mut state = net.state[1].of(&y);
        relu(&mut state);
        let mut y = net.value[0].of(&state);
        relu(&mut y);
        let value = 1.0 / (1.0 + (-net.value[1].of(&y)[0]).exp());

        let mut query = net.query.of(&state);
        for t in &input.taken {
            let row = &input.objects[*t as usize];
            net.taken.add(0, self.object(row.card, &row.about).iter().copied(), &mut query);
        }
        let scores = input.options.iter().map(|option| {
            let mut y = query.clone();
            net.option.add(0, option.about.iter().map(|n| f32::from(*n) / 4.0), &mut y);
            for (i, at) in option.objects.iter().enumerate() {
                let Some(at) = at else { continue };
                let row = &input.objects[*at as usize];
                let x = self.object(row.card, &row.about).iter().copied();
                net.option.add(OPTION + i * o, x, &mut y);
            }
            relu(&mut y);
            y.iter().zip(&net.score.weights).map(|(y, w)| y * w).sum::<f32>()
        });
        let scores: Vec<f32> = scores.collect();
        let most = scores.iter().copied().fold(f32::NEG_INFINITY, f32::max);
        let mut chances: Vec<f32> = scores.iter().map(|s| (s - most).exp()).collect();
        let all: f32 = chances.iter().sum();
        chances.iter_mut().for_each(|c| *c /= all);
        Verdict { chances, value }
    }
}
