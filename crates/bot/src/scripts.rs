//! Three simple styles of play, to see whether a bot has only learned to beat one kind of opponent
//! (`docs/bot_outline/8-loop.md`). Each plays like `Heuristic` except for one thing.

use mtg_engine::{
    Game,
    decision::{Answer, Choice, Decision, Kind, Next, Pick, Reason},
    history::Public,
    rng::Rng,
};
use mtg_sim::{agent::Agent, agent::Seat, heuristic::Heuristic};

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Style {
    /// Attacks with everything in each turn.
    Always,
    /// Doesn't attack before it has been attacked.
    Never,
    /// Casts instants only in the other player's turn, or as an answer to something.
    Holds,
}

impl Style {
    pub fn named(name: &str) -> Option<Style> {
        let all = [("always", Style::Always), ("never", Style::Never), ("holds", Style::Holds)];
        all.into_iter().find(|(n, _)| *n == name).map(|x| x.1)
    }
}

pub struct Script {
    style: Style,
    inner: Heuristic,
    rng: Rng,
}

impl Script {
    pub fn new(style: Style, seed: u64) -> Self {
        Script { style, inner: Heuristic::new(seed), rng: Rng::new(seed, 10) }
    }

    fn instead(&mut self, seat: &Seat, answer: &Answer) -> Option<Answer> {
        let d = seat.decision();
        match (self.style, answer) {
            (Style::Always, Answer::Attack(_)) if !self.inner.is_repeating() => Some(everything(d)),
            (Style::Never, Answer::Attack(plan)) if !plan.is_empty() => {
                let attacked = seat.happened().iter().any(|h| {
                    matches!(&h.what, Public::Attacked { by, attackers }
                        if *by != seat.player() && !attackers.is_empty())
                });
                (!attacked).then_some(Answer::Attack(vec![]))
            }
            (Style::Holds, Answer::Choose(i)) if d.reason == Reason::Priority => {
                let g = seat.sample(self.rng.next_u64());
                let early = g.is_active(seat.player()) && g.stack().is_empty();
                (early && is_instant(&g, d, *i)).then(|| pass(d))?
            }
            _ => None,
        }
        .filter(|a| a != answer && d.check(a).is_ok())
    }
}

/// All that can attack, whom it can attack first.
pub(crate) fn everything(d: &Decision) -> Answer {
    let (_, next) = d.walk(|options| {
        let attacks = |p: &Pick| matches!(p, Pick::Attack(..));
        Some(options.iter().position(attacks).unwrap_or(0))
    });
    match next {
        Next::Done(answer) => answer,
        Next::Pick(_) => unreachable!("each pick was made"),
    }
}

fn is_instant(g: &Game, d: &Decision, i: usize) -> bool {
    let Kind::Choose { options, .. } = &d.kind else { return false };
    let Choice::Cast(card) = options[i] else { return false };
    g.chars(card).is(mtg_engine::types::CardType::Instant)
}
fn pass(d: &Decision) -> Option<Answer> {
    let Kind::Choose { options, .. } = &d.kind else { return None };
    options.iter().position(|c| *c == Choice::Pass).map(Answer::Choose)
}

impl Agent for Script {
    fn decide(&mut self, seat: &Seat) -> Answer {
        let answer = self.inner.decide(seat);
        if let Some(other) = self.instead(seat, &answer) {
            self.inner.correct(seat.decision(), &other);
            return other;
        }
        answer
    }
}
