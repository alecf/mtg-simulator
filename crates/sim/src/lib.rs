//! Agents and batch simulation.

pub mod agent;
pub mod check;
pub mod run;

pub use agent::{Agent, AgentKind, RandomAgent, Seat};
pub use run::{Matchup, Outcome, play, replay};
