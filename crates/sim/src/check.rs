//! Plays random games while checking that the engine keeps its promises.
//!
//! After every event the engine checks its own structure
//! (`Config::check_invariants`). At decisions, this module also checks that:
//!
//! - every option offered is accepted, and answers that break the rules of the
//!   decision are refused without changing anything;
//! - what is offered to be cast or activated can be paid for in some way;
//! - an observation is the same for every state the player can't tell apart;
//! - a clone, and a game saved and loaded, continue exactly like the original;
//! - replaying the answers gives the same final state.

use crate::{
    agent::random_answer,
    run::{Matchup, Outcome, game_seed, in_pool, replay},
};
use mtg_engine::{
    Game,
    decision::{Answer, Choice, Decision, Kind, Reason},
    pairing::{Pair, Pairing},
    rng::Rng,
    types::{Entity, ObjId, PlayerId},
};
use rayon::prelude::*;
use std::{
    collections::BTreeSet,
    env, fs,
    hash::{DefaultHasher, Hash, Hasher},
    path::PathBuf,
    process,
    sync::atomic::{AtomicU64, Ordering::Relaxed},
};

/// Attacks or blocks that are possible one by one, but not together.
fn unpaired(p: &Pairing) -> Vec<Vec<Pair>> {
    let mut out = vec![];
    out.extend(p.pairs.first().map(|x| vec![*x; 2]));
    if p.several.is_empty() {
        let same = p.pairs.windows(2).find(|w| w[0].0 == w[1].0);
        out.extend(same.map(<[Pair]>::to_vec));
    }
    let of = |v: &[usize]| v.iter().map(|i| p.pairs[*i]).collect::<Vec<_>>();
    // Several of the same creature would be wrong for another reason.
    let creatures = |v: &[usize]| {
        let mut v = of(v);
        v.dedup_by_key(|x| x.0);
        v
    };
    for m in &p.most {
        let v = creatures(&m.pairs);
        out.extend((v.len() > m.n as usize).then_some(v));
    }
    if p.needed > 0 {
        out.push(vec![]);
    }
    out
}

/// Answers that do not fit the decision.
pub fn wrong_answers(d: &Decision) -> Vec<Answer> {
    let nobody = ObjId(u32::MAX);
    let no_one = Entity::Object(nobody);
    let kind = match &d.kind {
        Kind::Choose { .. } | Kind::Name { .. } => Answer::YesNo(true),
        _ => Answer::Choose(0),
    };
    let mut v = vec![kind];
    match &d.kind {
        Kind::Choose { options, .. } => v.push(Answer::Choose(options.len())),
        Kind::Name { names } => v.push(Answer::Choose(names.len())),
        Kind::YesNo => {}
        Kind::Number { min, max } => {
            v.push(Answer::Number(max + 1));
            v.extend(min.checked_sub(1).map(Answer::Number));
        }
        Kind::Select { from, min, max, .. } => {
            if *min > 0 {
                v.push(Answer::Select(from[..min - 1].to_vec()));
                v.push(Answer::Select(vec![no_one; *min]));
            }
            if *min > 1 {
                v.push(Answer::Select(vec![from[0]; *min]));
            }
            if *max < from.len() {
                v.push(Answer::Select(from[..=*max].to_vec()));
            }
        }
        Kind::Gather { from, worth, total } => {
            if *total > 0 {
                v.push(Answer::Select(vec![]));
            }
            v.push(Answer::Select([&from[..], &[no_one]].concat()));
            // The same one twice.
            if let Some(i) = worth.iter().position(|w| w * 2 >= *total) {
                v.push(Answer::Select(vec![from[i]; 2]));
            }
        }
        Kind::Attack(p) => {
            v.push(Answer::Attack(vec![(nobody, d.player.into())]));
            v.extend(p.pairs.first().map(|(a, _)| Answer::Attack(vec![(*a, d.player.into())])));
            v.extend(unpaired(p).into_iter().map(Answer::Attack));
        }
        Kind::Block(p) => {
            let attacker = |(b, a): Pair| (b, a.object().expect("blocks are of attackers"));
            v.extend(p.pairs.first().map(|(b, _)| Answer::Block(vec![(*b, nobody)])));
            v.extend(p.pairs.first().map(|(b, _)| Answer::Block(vec![(*b, *b)])));
            let v2 = unpaired(p).into_iter();
            v.extend(v2.map(|v| Answer::Block(v.into_iter().map(attacker).collect())));
        }
        Kind::Divide { total, among, min_each, .. } => {
            let mut some = vec![*min_each; among.len()];
            let rest = min_each * (among.len() as u32 - 1);
            some[0] = total + 1 - rest;
            v.push(Answer::Divide(some.clone()));
            some[0] = total - 1 - rest;
            v.push(Answer::Divide(some));
            v.push(Answer::Divide(vec![*total]));
        }
    }
    v
}

fn ensure(ok: bool, what: impl FnOnce() -> String) -> Result<(), String> {
    if ok { Ok(()) } else { Err(what()) }
}

/// Where two texts first differ, with a few lines around that.
fn difference(a: &str, b: &str) -> String {
    let (a, b): (Vec<_>, Vec<_>) = (a.lines().collect(), b.lines().collect());
    let at = a.iter().zip(&b).take_while(|(a, b)| a == b).count();
    let near = |x: &[&str]| x[at.saturating_sub(12)..(at + 6).min(x.len())].join("\n");
    format!("{}\n--- and not ---\n{}", near(&a), near(&b))
}

/// How many answers are tried to find a way to pay for something.
const TRIES: usize = 300;
/// How many copies of the game are kept meanwhile. Many games are checked at the same time, and a long
/// one with several players is large.
const COPIES: usize = 40;
/// Of how many things that were offered a way to pay was looked for, and how often that was given up.
static OFFERS: [AtomicU64; 2] = [AtomicU64::new(0), AtomicU64::new(0)];

/// What could be answered while something is cast, the most promising first, and whether that is all.
/// What takes everything back isn't among it.
fn possible_answers(game: &Game, d: &Decision, rng: &mut Rng) -> (Vec<Answer>, bool) {
    match &d.kind {
        Kind::Choose { options, reverses } => {
            let advice = game.payment_advice();
            let first = advice.and_then(|a| options.iter().position(|o| *o == a));
            let all = (0..options.len()).filter(|i| Some(*i) != first);
            let all = first.into_iter().chain(all).filter(|i| Some(*i) != *reverses);
            (all.map(Answer::Choose).collect(), true)
        }
        Kind::YesNo => (vec![Answer::YesNo(false), Answer::YesNo(true)], true),
        Kind::Number { min, max } => {
            let some = (*min..=*max).take(20).map(Answer::Number).collect();
            (some, max - min < 20)
        }
        Kind::Select { from, min, max: 1, .. } if from.len() <= 20 => {
            let none = (*min == 0).then_some(vec![]);
            let one = from.iter().map(|e| vec![*e]);
            (none.into_iter().chain(one).map(Answer::Select).collect(), true)
        }
        _ => ((0..6).map(|_| random_answer(d, rng)).collect(), false),
    }
}
/// Whether there is a way to cast or activate this to the end, or `None` if that takes too long to
/// find out. It tries what a player could do, so it is independent of how the engine decides what to
/// offer. [CR 601.2, 601.2h, 734.1]
fn can_be_finished(game: &Game, offered: Answer, rng: &mut Rng) -> Result<Option<bool>, String> {
    let before = game.state_hash();
    let mut seen = BTreeSet::new();
    // The games on the way here, each with the answers that are still to be tried, the next one last.
    let mut open = vec![(game.clone(), vec![offered])];
    let mut complete = true;
    for _ in 0..TRIES {
        let (mut g, a) = loop {
            let Some((g, left)) = open.last_mut() else {
                return Ok(complete.then_some(false));
            };
            let Some(a) = left.pop() else {
                open.pop();
                continue;
            };
            // The last one needs no copy.
            break if left.is_empty() {
                (open.pop().expect("it is there").0, a)
            } else {
                (g.clone(), a)
            };
        };
        g.submit(a.clone()).map_err(|e| format!("{a:?} was refused: {e}"))?;
        let Some(d) = g.run().cloned() else { return Ok(Some(true)) };
        let hash = g.state_hash();
        if hash == before || !seen.insert(hash) {
            continue;
        }
        if d.reason == Reason::Priority {
            return Ok(Some(true));
        }
        if open.len() == COPIES {
            return Ok(None);
        }
        let (mut all, every) = possible_answers(&g, &d, rng);
        complete &= every;
        all.reverse();
        open.push((g, all));
    }
    Ok(None)
}

/// The checks at one decision.
fn check_decision(game: &mut Game, rng: &mut Rng) -> Result<(), String> {
    let d = game.decision().expect("a decision is pending").clone();
    let hash = game.state_hash();

    for a in wrong_answers(&d) {
        ensure(game.submit(a.clone()).is_err(), || format!("{a:?} was accepted for {d:?}"))?;
        ensure(game.state_hash() == hash, || format!("refusing {a:?} changed the state"))?;
    }
    let candidates: Vec<Answer> = match &d.kind {
        Kind::Choose { options, .. } => (0..options.len()).map(Answer::Choose).collect(),
        Kind::YesNo => vec![Answer::YesNo(true), Answer::YesNo(false)],
        _ => (0..3).map(|_| random_answer(&d, rng)).collect(),
    };
    for a in candidates {
        let mut g = game.clone();
        g.submit(a.clone()).map_err(|e| format!("{a:?} was refused for {d:?}: {e}"))?;
        g.run();
    }
    if let (Reason::Priority, Kind::Choose { options, .. }) = (d.reason, &d.kind) {
        for (i, c) in options.iter().enumerate() {
            if !matches!(c, Choice::Cast(_) | Choice::CastAs { .. } | Choice::Activate { .. }) {
                continue;
            }
            let found = can_be_finished(game, Answer::Choose(i), rng)?;
            OFFERS[0].fetch_add(1, Relaxed);
            OFFERS[1].fetch_add(found.is_none() as u64, Relaxed);
            ensure(found != Some(false), || {
                let seen = game.observe(d.player);
                format!("{c:?} is offered, but there is no way to finish it: {seen:#?}")
            })?;
        }
    }
    // Somebody can concede at any time, and the others play on. [CR 104.3a, 800.4a]
    if game.players().len() > 2 {
        let mut g = game.clone();
        let who = PlayerId(rng.below(g.players().len()) as u8);
        g.concede(who);
        for _ in 0..12 {
            let Some(d) = g.run().cloned() else { break };
            let a = random_answer(&d, rng);
            g.submit(a.clone()).map_err(|e| format!("{a:?} after {who:?} conceded: {e}"))?;
        }
        // Whoever concedes a subgame still plays the main game. [CR 730.5]
        let over = g.with_main_games().count() < game.with_main_games().count();
        let lost = g.players()[who.index()].lost.is_some();
        ensure(lost || over, || format!("{who:?} is back at {d:?}"))?;
        g.check_invariants().map_err(|e| format!("after {who:?} conceded at {d:?}: {e}"))?;
    }
    ensure(game.state_hash() == hash, || "playing on a clone changed the original".into())?;

    for i in 0..game.players().len() {
        let viewer = PlayerId(i as u8);
        let seen = game.observe(viewer);
        let mut other = game.sample(viewer, rng.next_u64());
        other.check_invariants().map_err(|e| format!("in a sampled game: {e}"))?;
        let sampled = other.observe(viewer);
        ensure(sampled == seen, || {
            let how = difference(&format!("{seen:#?}"), &format!("{sampled:#?}"));
            format!(
                "{viewer:?} can tell a sampled game from the real one at {:?}:\n{how}",
                d.reason
            )
        })?;
        // It must also be playable.
        for _ in 0..5 {
            let Some(d) = other.run() else { break };
            let a = random_answer(d, rng);
            other.submit(a.clone()).map_err(|e| format!("{a:?} in a sampled game: {e}"))?;
        }
    }

    let saved = serde_json::to_string(game).map_err(|e| e.to_string())?;
    let mut loaded: Game = serde_json::from_str(&saved).map_err(|e| e.to_string())?;
    ensure(loaded.state_hash() == hash, || "loading a saved game changed it".into())?;
    let mut copy = game.clone();
    for _ in 0..20 {
        let Some(d) = copy.run().cloned() else { break };
        ensure(loaded.run() == Some(&d), || "a loaded game asks something else".into())?;
        let a = random_answer(&d, rng);
        copy.submit(a.clone())?;
        loaded.submit(a)?;
    }
    copy.run();
    loaded.run();
    ensure(copy.state_hash() == loaded.state_hash(), || "a loaded game went its own way".into())
}

/// Play one random game. Structure is checked after every event and replay at
/// the end; the costlier checks are made at about one decision in `every`.
pub fn check_game(m: &Matchup, series: u64, index: u64, every: usize) -> Result<Outcome, String> {
    let mut m = m.clone();
    m.config.check_invariants = true;
    let fail = |e: String| format!("game {index} (seed {}): {e}", game_seed(series, index));
    let (mut game, mut agents) = m.game(series, index)?;
    // The replay goes through the same states, which have been checked by then.
    m.config.check_invariants = false;
    let (mut start, _) = m.game(series, index)?;
    let mut rng = Rng::new(game_seed(series, index), 2 << 32);
    let mut answers = vec![];
    while game.run().is_some() {
        if rng.below(every) == 0 {
            check_decision(&mut game, &mut rng).map_err(fail)?;
        }
        let seat = crate::Seat::deciding(&game).expect("a decision is pending");
        let answer = agents[seat.player().index()].decide(&seat);
        game.submit(answer.clone()).map_err(fail)?;
        answers.push(answer);
    }
    game.check_invariants().map_err(fail)?;
    replay(&mut start, &answers).map_err(fail)?;
    ensure(start.state_hash() == game.state_hash(), || {
        fail("the replay ended in a different state".into())
    })?;
    let end = game.state_hash().rotate_left(index as u32 % 64);
    ENDS.fetch_xor(end ^ series.wrapping_mul(0x9E3779B97F4A7C15), Relaxed);
    Ok(m.outcome(&game, index))
}
/// The final states of all games so far.
static ENDS: AtomicU64 = AtomicU64::new(0);

/// Where the outcome of a game is kept that kept every promise, or `None` to play it in any case.
///
/// `./verify` names a directory in `MTG_GAMES` that belongs to the compiled code of this crate and of
/// all it is built from. Besides the code, a game depends only on how it begins, which a saved game has
/// all of (`check_decision` checks that a loaded one goes on in the same way), and on what is hashed
/// here with it. So a game that is found there would go the same way again.
fn kept_at(m: &Matchup, series: u64, index: u64, every: usize) -> Result<Option<PathBuf>, String> {
    let Some(dir) = env::var_os("MTG_GAMES") else { return Ok(None) };
    let start = serde_json::to_string(&m.game(series, index)?.0).map_err(|e| e.to_string())?;
    // The seats matter to the outcome, and the agents aren't part of the game.
    let all = (start, format!("{:?}", m.agents), m.random_seats, series, index, every);
    let half = |n: u8| {
        let mut h = DefaultHasher::new();
        (n, &all).hash(&mut h);
        h.finish()
    };
    Ok(Some(PathBuf::from(dir).join(format!("{:016x}{:016x}", half(0), half(1)))))
}

/// `check_game`, unless the same game has kept every promise before. With `MTG_REPLAY` set it is played
/// all the same, and has to go as it did then.
fn check_once(m: &Matchup, series: u64, index: u64, every: usize) -> Result<Outcome, String> {
    let Some(path) = kept_at(m, series, index, every)? else {
        return check_game(m, series, index, every);
    };
    let kept = fs::read(&path).ok().and_then(|text| serde_json::from_slice(&text).ok());
    let replay = env::var_os("MTG_REPLAY").is_some();
    if let Some(kept) = kept.clone().filter(|_| !replay) {
        return Ok(kept);
    }
    let out = check_game(m, series, index, every)?;
    if let Some(kept) = kept {
        ensure(out == kept, || format!("game {index} of series {series} went differently before"))?;
    }
    // Renamed when complete, so that nobody reads half of it.
    let part = path.with_extension(process::id().to_string());
    let text = serde_json::to_string(&out).map_err(|e| e.to_string())?;
    fs::write(&part, text).and_then(|()| fs::rename(&part, &path)).map_err(|e| e.to_string())?;
    Ok(out)
}

/// Check games `0..games` in parallel and report the first failure. With `MTG_ENDS` set, it prints
/// what stands for all final states, which a change that only makes things faster leaves alone.
pub fn check_many(
    m: &Matchup,
    series: u64,
    games: u64,
    every: usize,
    threads: Option<usize>,
) -> Result<Vec<Outcome>, String> {
    let all = in_pool(threads, || {
        (0..games).into_par_iter().map(|i| check_once(m, series, i, every)).collect()
    });
    if env::var("MTG_ENDS").is_ok() {
        println!("ENDS {:016x}", ENDS.load(Relaxed));
        let [offers, open] = OFFERS.each_ref().map(|n| n.load(Relaxed));
        println!("a way to pay was looked for {offers} times, {open} of them for too long");
    }
    all
}
