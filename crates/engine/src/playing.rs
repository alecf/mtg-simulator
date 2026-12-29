//! What a person who plays is told and offered, beyond what the rules ask: all that can be chosen at
//! once, and what is about to be lost. Players of simulations don't need it.

use crate::decision::{Answer, Choice, Decision, Kind, Next, Pick, Reason};
use crate::frame::Frame;
use crate::observe::{AbilitiesBehind, Observation};
use crate::state::Game;
use crate::types::{Entity, ObjId, PlayerId};
use std::collections::BTreeSet;

/// How many answers are tried out to see what is lost.
const AHEAD: usize = 60;

impl Decision {
    /// The same as `walk` for choosing some of several things in any order, but each step offers all
    /// that are left, and to stop once there are enough. `next` asks about one after the other
    /// instead, which reaches each answer only once. `None` if this isn't such a choice.
    ///
    /// # Panics
    /// If a pick is out of range.
    pub fn menu(&self, picks: &[usize]) -> Option<(Vec<Pick>, Next)> {
        let (from, worth, needed, most) = match &self.kind {
            Kind::Select { from, min, max, ordered: false } if min < max => {
                (from, vec![1; from.len()], *min as u64, *max)
            }
            Kind::Gather { from, worth, total } => {
                (from, worth.clone(), u64::from(*total), from.len())
            }
            _ => return None,
        };
        let mut taken: Vec<usize> = vec![];
        let mut picks = picks.iter();
        loop {
            let done = || Next::Done(Answer::Select(taken.iter().map(|i| from[*i]).collect()));
            let picked = || taken.iter().map(|i| Pick::Take(from[*i])).collect();
            let left: Vec<usize> = (0..from.len()).filter(|i| !taken.contains(i)).collect();
            if taken.len() == most || left.is_empty() {
                return Some((picked(), done()));
            }
            let enough = taken.iter().map(|i| u64::from(worth[*i])).sum::<u64>() >= needed;
            let Some(&i) = picks.next() else {
                let stop = enough.then_some(Pick::Choose(Choice::Done));
                let options = left.iter().map(|i| Pick::Take(from[*i])).chain(stop);
                return Some((picked(), Next::Pick(options.collect())));
            };
            if enough && i == left.len() {
                return Some((picked(), done()));
            }
            taken.push(left[i]);
        }
    }
}

impl Game {
    /// Which permanents of the player who has priority have an ability that can be activated now, and
    /// will be gone once the top of the stack has resolved: a Saga that is sacrificed after its last
    /// chapter, for example. It is tried out in a game that looks the same to this player, with the
    /// first answer to every question. What is chosen on the way isn't counted: that is no surprise.
    pub fn lost_by_passing(&self) -> Vec<ObjId> {
        let Some(d) = self.decision().filter(|d| d.reason == Reason::Priority) else {
            return vec![];
        };
        let (me, Kind::Choose { options, .. }) = (d.player, &d.kind) else { return vec![] };
        let mine =
            |o: &ObjId| self.battlefield().contains(o) && self.obj(*o).controller == Some(me);
        let usable = options.iter().filter_map(|c| match c {
            Choice::Activate { obj, .. } => Some(*obj),
            _ => None,
        });
        let usable: BTreeSet<ObjId> = usable.filter(mine).collect();
        let height = self.stack.len();
        if usable.is_empty() || height == 0 {
            return vec![];
        }
        let mut trial = self.sample(d.decider, 0);
        let mut chosen = BTreeSet::new();
        for n in 0..AHEAD {
            trial.run();
            let Some(now) = trial.decision() else { break };
            let answer = match (&now.kind, now.reason) {
                (Kind::Choose { options, .. }, Reason::Priority) => {
                    if n > 0 && (now.player == me || trial.stack.len() < height) {
                        break;
                    }
                    let pass = options.iter().position(|o| *o == Choice::Pass);
                    Answer::Choose(pass.unwrap_or(0))
                }
                _ => now.walk(|_| Some(0)).1.answer(),
            };
            if let Answer::Select(v) = &answer {
                chosen.extend(v.iter().filter_map(|e: &Entity| e.object()));
            }
            if trial.submit(answer).is_err() {
                break;
            }
        }
        let gone = |o: &ObjId| !trial.battlefield().contains(o) && !chosen.contains(o);
        usable.into_iter().filter(gone).collect()
    }
}

/// More than this on the stack within one answer is nothing to look at.
const SEEN: usize = 40;

impl Game {
    /// The same as `run`, and what this player sees each time that something else is on top of the
    /// stack and players get priority for it. Much of that resolves before anybody is asked.
    pub fn run_watching(&mut self, viewer: PlayerId) -> Vec<(Observation, AbilitiesBehind)> {
        let (mut out, mut last) = (vec![], None);
        let waits = |g: &Game| matches!(g.frames.last(), Some(Frame::Priority(_)));
        while out.len() < SEEN
            && self.run_until(|g| {
                waits(g) && g.stack.last().is_some() && g.stack.last().copied() != last
            })
        {
            last = self.stack.last().copied();
            out.push((self.observe(viewer), self.abilities_behind(viewer)));
        }
        self.run();
        out
    }
}

impl Next {
    /// # Panics
    /// If something is left to choose.
    fn answer(self) -> Answer {
        match self {
            Next::Done(a) => a,
            Next::Pick(_) => unreachable!("something was picked each time"),
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn decision(kind: Kind) -> Decision {
        let p = PlayerId(0);
        Decision { player: p, decider: p, reason: Reason::Search, kind, about: None }
    }
    fn from(n: u32) -> Vec<Entity> {
        (1..=n).map(|i| ObjId(i).into()).collect()
    }

    // All are offered at once, and then those that are left.
    #[test]
    fn a_menu_offers_all_of_them() {
        let d = decision(Kind::Select { from: from(4), min: 0, max: 2, ordered: false });
        let options = |picks: &[usize]| match d.menu(picks).unwrap().1 {
            Next::Pick(v) => v.len(),
            Next::Done(_) => 0,
        };
        assert_eq!((options(&[]), options(&[2]), options(&[2, 0])), (5, 4, 0));
        let answer = |picks: &[usize]| d.menu(picks).unwrap().1.answer();
        assert_eq!(answer(&[4]), Answer::Select(vec![]));
        assert_eq!(answer(&[2, 2]), Answer::Select(vec![from(4)[2], from(4)[3]]));
        assert_eq!(answer(&[2, 3]), Answer::Select(vec![from(4)[2]]));
        for picks in [&[4][..], &[2, 2], &[2, 3], &[0, 0]] {
            assert_eq!(d.check(&answer(picks)), Ok(()));
        }
    }
    // It can't be stopped before there is enough.
    #[test]
    fn a_menu_for_gathering() {
        let d = decision(Kind::Gather { from: from(3), worth: vec![1, 2, 3], total: 3 });
        let done = |picks: &[usize]| match d.menu(picks).unwrap().1 {
            Next::Pick(v) => v.contains(&Pick::Choose(Choice::Done)),
            Next::Done(_) => true,
        };
        assert_eq!([done(&[]), done(&[0]), done(&[0, 0]), done(&[2])], [false, false, true, true]);
        assert!(decision(Kind::YesNo).menu(&[]).is_none());
    }
}
