//! Playing whole games, one or many at a time.

use crate::agent::{Agent, AgentKind, Seat};
use mtg_engine::{
    Deck, Game,
    decision::Answer,
    names::Reference,
    rng::Rng,
    state::{Config, First, GameResult, LossReason},
    types::PlayerId,
};
use rayon::prelude::*;
use serde::{Deserialize, Serialize};

/// Play until the game ends.
pub fn play(game: &mut Game, agents: &mut [Box<dyn Agent>]) {
    while game.run().is_some() {
        let seat = Seat::deciding(game).expect("a decision is pending");
        let answer = agents[seat.player().index()].decide(&seat);
        if let Err(e) = game.submit(answer.clone()) {
            panic!("illegal answer {answer:?}: {e}; decision: {:?}", game.decision());
        }
    }
}

/// Repeat a game from its recorded answers. Fails if one is not legal or left over.
pub fn replay(game: &mut Game, answers: &[Answer]) -> Result<(), String> {
    for (i, a) in answers.iter().enumerate() {
        game.run();
        game.submit(a.clone()).map_err(|e| format!("answer {i}: {e}"))?;
    }
    game.run();
    Ok(())
}

/// Everything needed to play a series of games.
#[derive(Clone, Debug)]
pub struct Matchup {
    pub decks: Vec<Deck>,
    pub agents: Vec<AgentKind>,
    /// The seed is replaced for each game.
    pub config: Config,
    /// Take turns going first, overriding `config.first`.
    pub alternate_first: bool,
    /// All cards there are, for effects that let players choose the name of one.
    pub reference: Reference,
}

#[derive(Clone, PartialEq, Eq, Debug, Serialize, Deserialize)]
pub struct Outcome {
    /// Number of the game in its series.
    pub index: u64,
    pub seed: u64,
    pub first: PlayerId,
    pub result: GameResult,
    pub lost: Vec<Option<LossReason>>,
    pub life: Vec<i32>,
    pub mulligans: Vec<u32>,
    pub turns: u32,
    pub decisions: u64,
}

/// The seed of game `index` in a series.
pub fn game_seed(series: u64, index: u64) -> u64 {
    Rng::new(series, index).next_u64()
}

/// Agents draw from streams that no game uses.
pub fn agent_seed(game_seed: u64, player: usize) -> u64 {
    Rng::new(game_seed, (1 << 32) + player as u64).next_u64()
}

impl Matchup {
    /// Set up game `index` of a series, and its agents.
    pub fn game(&self, series: u64, index: u64) -> Result<(Game, Vec<Box<dyn Agent>>), String> {
        if self.agents.len() != self.decks.len() {
            return Err(format!("{} agents for {} decks", self.agents.len(), self.decks.len()));
        }
        let seed = game_seed(series, index);
        let mut config = Config { seed, ..self.config.clone() };
        if self.alternate_first {
            config.first = First::Player(PlayerId((index % self.decks.len() as u64) as u8));
        }
        let game = Game::with_reference(config, self.decks.clone(), self.reference.clone())?;
        let agents = self.agents.iter().enumerate();
        Ok((game, agents.map(|(i, a)| a.build(agent_seed(seed, i))).collect()))
    }

    pub fn play_one(&self, series: u64, index: u64) -> Result<Outcome, String> {
        let (mut game, mut agents) = self.game(series, index)?;
        play(&mut game, &mut agents);
        Ok(outcome(&game, index))
    }

    /// Play games `0..games`. The results do not depend on the number of threads.
    pub fn play_many(
        &self,
        series: u64,
        games: u64,
        threads: Option<usize>,
    ) -> Result<Vec<Outcome>, String> {
        in_pool(threads, || (0..games).into_par_iter().map(|i| self.play_one(series, i)).collect())
    }
}

/// Run `f` with this many threads for parallel iterators. By default everything shares one pool with
/// a thread per core, so that several series at once don't compete for the cores.
pub fn in_pool<T: Send>(
    threads: Option<usize>,
    f: impl FnOnce() -> Result<T, String> + Send,
) -> Result<T, String> {
    let Some(threads) = threads else { return f() };
    let pool = rayon::ThreadPoolBuilder::new().num_threads(threads).build();
    pool.map_err(|e| e.to_string())?.install(f)
}

pub fn outcome(game: &Game, index: u64) -> Outcome {
    let each = game.players().iter();
    Outcome {
        index,
        seed: game.config().seed,
        first: game.first_player(),
        result: game.result().expect("the game is over").clone(),
        lost: each.clone().map(|p| p.lost).collect(),
        life: each.clone().map(|p| p.life).collect(),
        mulligans: each.map(|p| p.mulligans).collect(),
        turns: game.turn().number,
        decisions: game.decisions(),
    }
}
