//! Finds out what the best play is while everybody sees all cards, by trying every line of both players until the end
//! of a turn. Its answers are certain, or it says that it didn't finish.
//!
//! What isn't tried is listed at `scene::answers`. Libraries count as known, like everything else, and coins and
//! shuffles fall as the game's random numbers say.

use crate::scene::{after, answers, key};
use mtg_engine::{Game, decision::Answer, state::GameResult, types::PlayerId};
use mtg_sim::worth::{WIN, worth};
use std::collections::HashMap;

/// What a position is worth to a player once nobody looks any further.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Judge {
    /// 1 for a win and 0 for a loss. Half for a draw, and for a game that isn't over.
    Result,
    /// `mtg_sim::worth`: what everybody has. A win counts far more than anything else.
    Worth,
}

impl Judge {
    fn of(self, g: &Game, me: PlayerId) -> f64 {
        match (self, g.result()) {
            (Judge::Worth, _) => worth(g, me),
            (_, Some(GameResult::Win(p))) => f64::from(*p == me),
            (_, Some(GameResult::TeamWin(v))) => f64::from(v.contains(&me)),
            _ => 0.5,
        }
    }
    fn range(self) -> (f64, f64) {
        if self == Judge::Result { (0.0, 1.0) } else { (-WIN, WIN) }
    }
}

/// What to solve, and how much work to put into it.
#[derive(Clone, Copy, Debug)]
pub struct Task {
    /// Whose view it is: this player wants a high value, the other one a low value.
    pub me: PlayerId,
    /// The number of the last turn that is played. It is judged at the first question after it.
    pub until: u32,
    pub judge: Judge,
    /// After so many positions it gives up.
    pub limit: usize,
    /// See `scene::key`: whether positions are the same whatever led to them.
    pub forgetful: bool,
}

impl Task {
    /// Win or lose, until the end of this turn.
    pub fn new(g: &Game, me: PlayerId) -> Self {
        let until = g.turn().number;
        Task { me, until, judge: Judge::Result, limit: 1_000_000, forgetful: true }
    }
}

/// It gave up, so nothing is known.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub struct NotFinished {
    /// How many positions it had looked at.
    pub positions: usize,
}

/// The value of a position, and of each answer to the question that is pending there.
#[derive(Clone, Debug)]
pub struct Solution {
    pub value: f64,
    /// Each of the answers that are worth telling apart, with its value.
    pub answers: Vec<(Answer, f64)>,
}

/// Values closer to each other than this are the same.
const SAME: f64 = 1e-9;

impl Solution {
    /// All answers that are as good as any.
    pub fn best(&self) -> impl Iterator<Item = &Answer> {
        self.answers.iter().filter(|(_, v)| (v - self.value).abs() < SAME).map(|(a, _)| a)
    }
    /// How much worse the best of the other answers is, if there is one.
    pub fn margin(&self) -> Option<f64> {
        let lost = self.answers.iter().map(|(_, v)| (v - self.value).abs());
        lost.filter(|x| *x >= SAME).min_by(f64::total_cmp)
    }
}

/// What is known about a position: its value, or that it is no more or no less than this.
#[derive(Clone, Copy)]
struct Bounds {
    low: f64,
    high: f64,
}

/// Remembers the positions that it has seen, also from one question to the next about the same task.
pub struct Solver {
    task: Task,
    seen: HashMap<u64, Bounds>,
    positions: usize,
}

impl Solver {
    pub fn new(task: Task) -> Self {
        Solver { task, seen: HashMap::new(), positions: 0 }
    }
    /// How many positions it has looked at so far.
    pub fn positions(&self) -> usize {
        self.positions
    }

    /// The value of a position, and of every answer there.
    pub fn solve(&mut self, g: &Game) -> Result<Solution, NotFinished> {
        let Some(d) = g.decision().filter(|_| !self.is_over(g)) else {
            return Ok(Solution { value: self.value(g)?, answers: vec![] });
        };
        let mine = d.decider == self.task.me;
        let mut all = vec![];
        for a in answers(g).ok_or(self.gives_up())? {
            let v = self.value(&after(g, &a))?;
            all.push((a, v));
        }
        let better = |a: f64, b: f64| if mine { a.max(b) } else { a.min(b) };
        let value = all.iter().map(|x| x.1).reduce(better).expect("there is an answer");
        Ok(Solution { value, answers: all })
    }

    /// The value of a position to `me`, if both play as well as possible from here on.
    pub fn value(&mut self, g: &Game) -> Result<f64, NotFinished> {
        let (low, high) = self.task.judge.range();
        self.search(Box::new(g.clone()), low, high)
    }

    fn gives_up(&self) -> NotFinished {
        NotFinished { positions: self.positions }
    }
    fn is_over(&self, g: &Game) -> bool {
        g.decision().is_none() || g.turn().number > self.task.until
    }

    /// The value, if it lies between `low` and `high`. Otherwise only on which side of them it is: then the other
    /// player has something better earlier on, and nobody has to know more (alpha-beta search).
    // Games are large, and lines are long, so they are kept off the stack.
    fn search(&mut self, mut g: Box<Game>, low: f64, high: f64) -> Result<f64, NotFinished> {
        let all = loop {
            if let Some(GameResult::Aborted(_)) = g.result() {
                return Err(self.gives_up());
            }
            if self.is_over(&g) {
                return Ok(self.task.judge.of(&g, self.task.me));
            }
            let mut all = answers(&g).ok_or(self.gives_up())?;
            if all.len() > 1 {
                break all;
            }
            // There is nothing to decide, so this isn't a position worth remembering.
            g.submit(all.remove(0)).expect("a legal answer");
            g.run();
        };
        let g = &g;
        let place = key(g, self.task.forgetful);
        let (least, most) = self.task.judge.range();
        let known = *self.seen.get(&place).unwrap_or(&Bounds { low: least, high: most });
        if known.low >= high || known.low == known.high {
            return Ok(known.low);
        }
        if known.high <= low {
            return Ok(known.high);
        }
        if self.positions >= self.task.limit {
            return Err(self.gives_up());
        }
        self.positions += 1;
        let mine = g.decision().expect("it isn't over").decider == self.task.me;
        let (mut floor, mut ceiling) = (low.max(known.low), high.min(known.high));
        let window = (floor, ceiling);
        let mut best = if mine { f64::NEG_INFINITY } else { f64::INFINITY };
        for a in &all {
            let v = self.search(Box::new(after(g, a)), floor, ceiling)?;
            if mine {
                best = best.max(v);
                floor = floor.max(v);
            } else {
                best = best.min(v);
                ceiling = ceiling.min(v);
            }
            if floor >= ceiling {
                break;
            }
        }
        let mut now = known;
        if best > window.0 || best <= least {
            now.low = now.low.max(best);
        }
        if best < window.1 || best >= most {
            now.high = now.high.min(best);
        }
        self.seen.insert(place, now);
        Ok(best)
    }
}
