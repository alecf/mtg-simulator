//! Agents: things that make decisions, seeing only what their player may see.

use mtg_engine::{
    Game,
    decision::{Answer, Choice, Decision, Kind, Next},
    history::Happened,
    observe::Observation,
    rng::Rng,
    state::Zone,
    types::PlayerId,
};
use serde::{Deserialize, Serialize};

/// A player's place at the table. Gives an agent its decision and, on request,
/// its observation or a sampled game, but never the true state (except to those that `cheat`).
pub struct Seat<'a> {
    game: &'a Game,
    player: PlayerId,
}

impl<'a> Seat<'a> {
    /// The seat of whoever has to decide, or `None` if nobody does.
    pub fn deciding(game: &'a Game) -> Option<Seat<'a>> {
        game.decision().map(|d| Seat { game, player: d.decider })
    }
    pub fn player(&self) -> PlayerId {
        self.player
    }
    pub fn decision(&self) -> &'a Decision {
        self.game.decision().expect("a seat exists only while a decision is pending")
    }
    pub fn observe(&self) -> Observation {
        self.game.observe(self.player)
    }
    /// What everybody at the table has seen so far, if the game keeps it: see [`Game::happened`].
    pub fn happened(&self) -> &'a [Happened] {
        self.game.happened()
    }
    /// See [`Game::sample`].
    pub fn sample(&self, seed: u64) -> Game {
        self.game.sample(self.player, seed)
    }
    /// A sample with more of the truth in it than the player may know. Only for bots that cheat on
    /// purpose, to find out what knowing it would be worth.
    pub fn cheat(&self, seed: u64, told: Told) -> Game {
        let players = 0..self.game.players().len();
        let of = |zone| {
            let each = players.clone().flat_map(move |i| self.game.zone(zone, PlayerId(i as u8)));
            each.copied().collect::<Vec<_>>()
        };
        let mut cards = of(Zone::Hand);
        if told == Told::All {
            cards.extend(of(Zone::Library));
        }
        self.game.sample_with(self.player, seed, &cards)
    }
}

/// What a cheating bot is told.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Told {
    Hands,
    /// The libraries too, in their order. What is random later stays unknown.
    All,
}

pub trait Agent {
    /// Answer the pending decision. The answer must be legal.
    fn decide(&mut self, seat: &Seat) -> Answer;
}

/// Builds each answer from uniformly random small choices.
pub struct RandomAgent(Rng);

impl RandomAgent {
    pub fn new(seed: u64) -> Self {
        RandomAgent(Rng::new(seed, 0))
    }
}

/// A random legal answer. Every legal answer has a chance (see `Decision::next`).
pub fn random_answer(d: &Decision, rng: &mut Rng) -> Answer {
    let mut picks = vec![];
    loop {
        match d.next(&picks) {
            Next::Pick(options) => picks.push(rng.below(options.len())),
            Next::Done(answer) => return answer,
        }
    }
}

impl Agent for RandomAgent {
    fn decide(&mut self, seat: &Seat) -> Answer {
        random_answer(seat.decision(), &mut self.0)
    }
}

/// Keeps its hand and passes. Asked for more, it picks as little as it may: an opponent for someone
/// who wants to know what a deck does undisturbed.
pub struct Idle(Rng);

impl Agent for Idle {
    fn decide(&mut self, seat: &Seat) -> Answer {
        let d = seat.decision();
        let answer = match &d.kind {
            Kind::YesNo => Answer::YesNo(false),
            Kind::Choose { options, .. } => {
                let nothing = |c: &Choice| matches!(c, Choice::Pass | Choice::Done);
                let least = options.iter().position(nothing);
                let Some(least) = least else { return random_answer(d, &mut self.0) };
                Answer::Choose(least)
            }
            Kind::Number { min, .. } => Answer::Number(*min),
            Kind::Select { from, min, .. } => Answer::Select(from[..*min].to_vec()),
            Kind::Attack(_) => Answer::Attack(vec![]),
            Kind::Block(_) => Answer::Block(vec![]),
            _ => return random_answer(d, &mut self.0),
        };
        if d.check(&answer).is_ok() { answer } else { random_answer(d, &mut self.0) }
    }
}

/// The built-in agents.
#[derive(Clone, Copy, PartialEq, Eq, Debug, Serialize, Deserialize)]
pub enum AgentKind {
    Random,
    /// See [`Heuristic`](crate::heuristic::Heuristic).
    Heuristic,
    /// Does nothing it doesn't have to.
    Idle,
    /// See [`MonteCarlo`](crate::search::MonteCarlo). How many games it plays for a decision.
    MonteCarlo(u32),
}

impl AgentKind {
    pub fn build(self, seed: u64) -> Box<dyn Agent> {
        match self {
            AgentKind::Random => Box::new(RandomAgent::new(seed)),
            AgentKind::Heuristic => Box::new(crate::heuristic::Heuristic::new(seed)),
            AgentKind::Idle => Box::new(Idle(Rng::new(seed, 0))),
            AgentKind::MonteCarlo(n) => Box::new(crate::search::MonteCarlo::new(seed, n)),
        }
    }
}
