//! Stopping work that never ends, or takes all the memory, before it does. This isn't a rule: what
//! the rules say about loops is in `repeat.rs`. Games that are stopped are `Aborted`.

use crate::state::*;
use std::sync::atomic::{AtomicBool, Ordering::Relaxed};

/// The largest number there is. What is larger becomes this, rather than to begin again below zero.
const MOST: u32 = i32::MAX as u32;

/// Adding up numbers that can be huge.
pub(crate) trait Capped: Iterator<Item = i32> + Sized {
    fn capped_sum(self) -> i32 {
        self.fold(0, i32::saturating_add)
    }
}
impl<I: Iterator<Item = i32>> Capped for I {}

pub(crate) fn add_capped(to: &mut u32, n: u32) {
    *to = to.saturating_add(n).min(MOST);
}

/// Something was to be done more times than there is room for.
#[derive(Default, Debug)]
pub(crate) struct TooMuch(AtomicBool);

impl TooMuch {
    /// Can also be noticed where the game isn't changed. It ends before anything else happens.
    pub fn note(&self) {
        self.0.store(true, Relaxed);
    }
}
impl Clone for TooMuch {
    fn clone(&self) -> Self {
        TooMuch(AtomicBool::new(self.0.load(Relaxed)))
    }
}

impl Game {
    /// Before each step: whether the game ends here.
    pub(crate) fn is_too_much(&mut self) -> bool {
        self.steps += 1;
        if self.steps > self.config.step_limit {
            self.abort(AbortReason::StepLimit);
        } else if *self.too_much.0.get_mut() || self.objects.len() > self.config.object_limit {
            self.abort(AbortReason::ObjectLimit);
        }
        self.result.is_some()
    }
    /// Whether there is no room for so many more things. Then the game ends.
    pub(crate) fn has_no_room(&mut self, more: usize) -> bool {
        let full = self.objects.len().saturating_add(more) > self.config.object_limit;
        if full {
            self.abort(AbortReason::ObjectLimit);
        }
        full
    }
    /// How often to do something, before making a list of that length. If it is too often, the
    /// game ends before the next step.
    pub(crate) fn so_often(&self, n: usize) -> usize {
        if n > self.config.object_limit {
            self.too_much.note();
        }
        n.min(self.config.object_limit)
    }
    fn abort(&mut self, why: AbortReason) {
        self.result.get_or_insert(GameResult::Aborted(why));
    }
}
