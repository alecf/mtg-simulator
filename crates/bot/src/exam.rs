//! An entrance exam: pairs of positions that look the same to the player who has to decide, but the opponent holds
//! another card, so that another answer is right. Whoever knows the opponent's hand should do well. Whoever doesn't
//! must give the same answer to both positions of a pair, or something has leaked.
//!
//! What is right isn't an opinion: `solve` plays every line to the end of the game. Libraries are short, so every
//! game ends, and an answer is worth 1 if it wins against a perfect opponent, or 0 if it doesn't.
//!
//! Both hidden cards have to matter. With a trick in one version and a useless card in the other one, no pair is
//! possible: the opponent needn't use the trick, so whatever wins against it wins against the useless card as well.

use crate::{
    scene::{Scene, after, answers, say},
    solve::{Judge, NotFinished, Solution, Solver, Task},
};
use mtg_engine::{
    Game,
    decision::{Answer, Choice, Decision, Kind, Reason},
    state::{Config, Step},
    types::PlayerId,
};
use mtg_sim::{Agent, Seat};
use rayon::prelude::*;
use serde::{Deserialize, Serialize};

/// Who takes the exam. The opponent is player 1.
pub const ME: PlayerId = PlayerId(0);

/// Two positions that player 0 can't tell apart.
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Pair {
    pub name: String,
    /// What it is about.
    pub about: String,
    /// How it begins, without the hand of the opponent and the last card of their library.
    pub scene: Scene,
    /// The opponent holds the first of these in the first position, and the second one in the second position. The other
    /// one is at the bottom of their library, so that the unseen cards are the same in both.
    pub hidden: [String; 2],
    /// What players have done since then, in the words of `scene::say`. Besides that, they have passed.
    pub before: Vec<String>,
    /// Then player 0 is asked this.
    pub step: Step,
    pub reason: Reason,
    /// All answers that are right in the first position, and in the second one.
    pub right: [Vec<String>; 2],
    /// The winning chance of the right answers in each.
    pub value: [f64; 2],
    /// How much winning chance the best of the wrong answers costs in each.
    pub margin: [f64; 2],
}

/// The pairs, from `data/exam.json`.
pub fn pairs() -> Vec<Pair> {
    serde_json::from_str(include_str!("../data/exam.json")).expect("the exam can be read")
}

impl Pair {
    /// One of the two positions, waiting for the answer of player 0.
    pub fn position(&self, which: usize) -> Result<Game, String> {
        let mut scene = self.scene.clone();
        let theirs = &mut scene.sides[1];
        theirs.hand = self.hidden[which].clone();
        theirs.library = format!("{}, {}", theirs.library, self.hidden[1 - which]);
        let mut g = scene.start(Config::default())?;
        let mut before = self.before.iter().peekable();
        loop {
            let stuck = |why: &str| format!("{}: {why}", self.name);
            let d = g.decision().ok_or(stuck("the game ends before the question"))?;
            let asked = d.decider == ME && d.reason == self.reason && g.turn().step == self.step;
            if asked && before.peek().is_none() {
                return Ok(g);
            }
            let all = answers(&g).ok_or(stuck("too many answers"))?;
            let next = before.peek().and_then(|w| all.iter().find(|a| say(&g, a) == **w));
            let answer = match (next, &d.kind) {
                (Some(a), _) => {
                    before.next();
                    a.clone()
                }
                (None, _) if all.len() == 1 => all[0].clone(),
                (None, Kind::Choose { options, .. }) if d.reason == Reason::Priority => {
                    let pass = options.iter().position(|c| *c == Choice::Pass);
                    Answer::Choose(pass.ok_or(stuck("nobody can pass"))?)
                }
                _ => return Err(stuck(&format!("nothing says what to do about {:?}", d.reason))),
            };
            g = after(&g, &answer);
        }
    }

    /// Solves one of the positions with open cards.
    pub fn solve(&self, which: usize) -> Result<Solution, String> {
        let g = self.position(which)?;
        let failed = |e: NotFinished| format!("{}: {e:?}", self.name);
        Solver::new(task()).solve(&g).map_err(failed)
    }
}

/// To the end of the game.
fn task() -> Task {
    Task { me: ME, until: u32::MAX, judge: Judge::Result, limit: 1_000_000, forgetful: true }
}

/// How one position was answered.
#[derive(Clone, Debug, Serialize)]
pub struct Mark {
    pub pair: String,
    /// What the opponent held.
    pub hidden: String,
    /// The answer, with what came with it: "cast Giant Growth, choose Runeclaw Bear".
    pub answer: String,
    pub right: bool,
    /// How much winning chance is lost against a perfect opponent, if both see all cards from now on.
    pub cost: f64,
}

/// What a pilot is built for.
pub struct Asked<'a> {
    /// The same for both positions of a pair, so that chance is no reason for different answers.
    pub seed: u64,
    /// The opponent's hand, and the whole position: only for a pilot that is meant to cheat. A fair one, which leaves
    /// both alone, gives the same answer to both positions of a pair. If it doesn't, something leaks.
    pub hidden: &'a str,
    pub game: &'a Game,
}

/// Asks a new pilot about each position. While it answers, it sees only its `Seat`, as in any game.
pub fn exam<'a>(mut pilot: impl FnMut(&Asked) -> Box<dyn Agent + 'a>) -> Result<Vec<Mark>, String> {
    let mut marks = vec![];
    for (i, pair) in pairs().iter().enumerate() {
        for which in 0..2 {
            let game = pair.position(which)?;
            let asked = Asked { seed: i as u64, hidden: &pair.hidden[which], game: &game };
            let mut pilot = pilot(&asked);
            marks.push(ask(pair, which, game, &mut *pilot)?);
        }
    }
    Ok(marks)
}

fn ask(pair: &Pair, which: usize, mut g: Game, pilot: &mut dyn Agent) -> Result<Mark, String> {
    let mut solver = Solver::new(task());
    let failed = |e: NotFinished| format!("{}: {e:?}", pair.name);
    let mut said = vec![];
    // Casting a spell takes several answers.
    loop {
        let answer = pilot.decide(&Seat::deciding(&g).expect("there is a question"));
        if !is_payment(&g) {
            said.push(say(&g, &answer));
        }
        g.submit(answer).map_err(|e| format!("{}: {e}", pair.name))?;
        g.run();
        let same = |d: &&Decision| {
            let begins =
                matches!(d.reason, Reason::Priority | Reason::Attackers | Reason::Blockers);
            d.decider == ME && !begins
        };
        if g.decision().filter(same).is_none() {
            break;
        }
    }
    let cost = (pair.value[which] - solver.value(&g).map_err(failed)?).max(0.0);
    let (pair, hidden) = (pair.name.clone(), pair.hidden[which].clone());
    Ok(Mark { pair, hidden, answer: said.join(", "), right: cost < 1e-9, cost })
}

fn is_payment(g: &Game) -> bool {
    let pays = |r| matches!(r, Reason::ManaAbilities | Reason::SpendMana);
    g.decision().is_some_and(|d| pays(d.reason))
}

/// Builds a pilot from a number for its luck, for this position. Which deck it plays may depend on that, nothing else.
pub type Pilots<'a> = dyn Fn(u64, &Game) -> Box<dyn Agent + 'a> + Sync + 'a;

/// For the command `exam PILOT TIMES`: how a pilot does, asked so many times with other random numbers.
pub fn report(pilot: &Pilots, times: u64) -> Result<(), String> {
    let all: Vec<Vec<Mark>> = (0..times.max(1))
        .into_par_iter()
        .map(|n| exam(|asked| pilot(1000 * n + asked.seed, asked.game)))
        .collect::<Result<_, _>>()?;
    for (i, m) in all[0].iter().enumerate() {
        let right = all.iter().filter(|marks| marks[i].right).count();
        println!("right {right} of {}: {}, against {}: {}", all.len(), m.pair, m.hidden, m.answer);
    }
    let sums: Vec<_> = all.iter().map(|marks| summary(marks)).collect();
    let mean = |of: fn(&(usize, usize)) -> usize| {
        sums.iter().map(of).sum::<usize>() as f64 / sums.len() as f64
    };
    let pairs = all[0].len() / 2;
    println!(
        "of {pairs} pairs: both right {:.1}, same answer to both {:.1}",
        mean(|s| s.0),
        mean(|s| s.1)
    );
    Ok(())
}

/// In how many pairs both answers were right, and in how many the two positions got the same answer.
pub fn summary(marks: &[Mark]) -> (usize, usize) {
    let pairs = || marks.chunks(2);
    let both = pairs().filter(|p| p.iter().all(|m| m.right)).count();
    (both, pairs().filter(|p| p[0].answer == p[1].answer).count())
}
