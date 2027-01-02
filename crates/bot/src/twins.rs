//! Twins: two positions that differ only in whether the opponent's lands are untapped, so that another attack is right.
//! Unlike at the entrance exam, a fair player can solve both: nobody needs to know the hidden card, only that it could be a
//! trick, and that a trick needs mana.
//!
//! What an attack is worth is computed: `solve` plays every line to the end of the game in many worlds, each with
//! another card in the opponent's hand and other libraries, weighed by how likely the hand is. From the attack on, both
//! sides see all cards in it. So these are values against an opponent who knows more than they should, but in the same way in
//! both twins.

use crate::{
    exam::{ME, Pilots},
    scene::{Half, Scene, after, say},
    solve::{Judge, Solver, Task},
};
use mtg_engine::{
    Game,
    decision::{Answer, Choice, Kind, Reason},
    rng::Rng,
    state::{Config, Step},
};
use mtg_sim::Seat;
use rayon::prelude::*;
use serde::{Deserialize, Serialize};
use std::{collections::BTreeMap, sync::Arc};

/// The decks of rung 1: how many of each card.
const GREEN: &[(&str, u32)] = &[
    ("Forest", 17),
    ("Giant Growth", 6),
    ("Runeclaw Bear", 5),
    ("Centaur Courser", 6),
    ("Rumbling Baloth", 4),
    ("Vastwood Gorger", 2),
];
const WHITE: &[(&str, u32)] = &[
    ("Plains", 17),
    ("Rebuke", 6),
    ("Savannah Lions", 3),
    ("Glory Seeker", 5),
    ("Pillarfield Ox", 3),
    ("Assault Griffin", 3),
    ("Siege Mastodon", 3),
];

/// How much winning chance the attack that is right for one twin has to cost in the other one.
const APART: f64 = 0.05;
/// An answer that costs no more than this is right.
const NEAR: f64 = 0.02;
/// How many cards the opponent holds.
const HAND: usize = 4;
/// How many small changes it tries to make a twin.
const STEPS: usize = 60;
/// How many small changes away from a known twin it begins.
const AWAY: usize = 4;
/// How many positions the solver looks at in one world before it gives up.
const LIMIT: usize = 20_000;

/// How good each attack is, in the words of `scene::say`.
pub type Values = BTreeMap<String, f64>;

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Twin {
    /// Without what the players can't see: the opponent's hand, and the libraries.
    pub scene: Scene,
    /// The lands of the opponent, as in "3 Plains". They come first in the list of what they have.
    pub lands: String,
    /// What the attacks are worth if those lands are untapped, and if they are tapped.
    pub values: [Values; 2],
}

/// The twins, from `data/twins.json`.
pub fn twins() -> Vec<Twin> {
    serde_json::from_str(include_str!("../data/twins.json")).expect("the twins can be read")
}

fn best(v: &Values) -> f64 {
    v.values().copied().fold(0.0, f64::max)
}
/// The attacks that are right.
pub fn right(v: &Values) -> Vec<&str> {
    let top = best(v);
    v.iter().filter(|(_, x)| top - **x <= NEAR).map(|(a, _)| a.as_str()).collect()
}
fn attackers(a: &str) -> usize {
    if a == "attack: nobody" { 0 } else { a.split(", ").count() }
}

struct World {
    counts: f64,
    hand: String,
    libraries: [String; 2],
    has_trick: bool,
}

impl Twin {
    /// One of the two, with these cards in the opponent's hand and the libraries, at the question who attacks.
    fn position(&self, tapped: bool, hand: &str, libraries: &[String; 2]) -> Result<Game, String> {
        let mut scene = self.scene.clone();
        let [mine, theirs] = &mut scene.sides;
        if tapped {
            theirs.battlefield =
                theirs.battlefield.replacen(&self.lands, &format!("{} (tapped)", self.lands), 1);
        }
        theirs.hand = hand.into();
        mine.library.clone_from(&libraries[0]);
        theirs.library.clone_from(&libraries[1]);
        let mut g = scene.start(Config::default())?;
        loop {
            let d = g.decision().ok_or("the game ends before the question")?;
            if d.reason == Reason::Attackers && d.decider == ME {
                return Ok(g);
            }
            let Kind::Choose { options, .. } = &d.kind else {
                return Err(format!("nothing says what to do about {:?}", d.reason));
            };
            let pass = options.iter().position(|c| *c == Choice::Pass).ok_or("nobody can pass")?;
            g = after(&g, &Answer::Choose(pass));
        }
    }

    /// Two twins with the same creatures would test the same thing.
    fn creatures(&self) -> [Vec<Arc<str>>; 2] {
        self.scene.sides.each_ref().map(|side| {
            let mut all = crate::scene::names(&side.battlefield).expect("cards");
            all.retain(|c| !["Forest", "Plains"].contains(&&**c));
            all.sort_unstable();
            all
        })
    }

    /// What nobody at the table has seen of a deck, one name for each card.
    fn unseen(&self, player: usize) -> Vec<&'static str> {
        let (side, deck) = (&self.scene.sides[player], self.deck(player));
        let seen = [&side.battlefield, &side.hand].map(|l| crate::scene::names(l).expect("cards"));
        let count = |card: &str| seen.iter().flatten().filter(|n| ***n == *card).count();
        let left = |(card, n): &(&'static str, u32)| {
            std::iter::repeat_n(*card, (*n as usize).saturating_sub(count(card)))
        };
        deck.iter().flat_map(left).collect()
    }
    fn deck(&self, player: usize) -> &'static [(&'static str, u32)] {
        let green = self.scene.sides[player].battlefield.contains("Forest");
        if green { GREEN } else { WHITE }
    }

    /// So many worlds in which the opponent holds a trick, and as many in which they don't. With how much each counts, and
    /// whether there is a trick in it.
    fn worlds(&self, each: usize, rng: &mut Rng) -> Vec<World> {
        let trick = self.deck(1)[1].0;
        let theirs = self.unseen(1);
        let (all, tricks) = (theirs.len(), theirs.iter().filter(|c| **c == trick).count());
        // How likely it is that none of the cards in hand is one.
        let none: f64 = (0..HAND).map(|i| (all - tricks - i) as f64 / (all - i) as f64).product();
        let sizes = [0, 1].map(|i| {
            let list = &self.scene.sides[i].library;
            list.parse::<usize>().expect("the size of the library")
        });
        let mut out = vec![];
        for (has_trick, share) in [(true, 1.0 - none), (false, none)] {
            let mut left = each;
            while left > 0 {
                let mut draw = |from: &mut Vec<&'static str>, size: usize| {
                    let drawn = (0..size).map(|_| from.swap_remove(rng.below(from.len())));
                    drawn.collect::<Vec<_>>()
                };
                let mut rest = theirs.clone();
                let hand = draw(&mut rest, HAND);
                if hand.contains(&trick) != has_trick {
                    continue;
                }
                let libraries = [draw(&mut self.unseen(0), sizes[0]), draw(&mut rest, sizes[1])];
                let (hand, libraries) = (hand.join(", "), libraries.map(|l| l.join(", ")));
                out.push(World { counts: share / each as f64, hand, libraries, has_trick });
                left -= 1;
            }
        }
        out
    }

    /// What each attack is worth in one world, or `None` if that is too large to solve.
    fn in_world(&self, tapped: bool, hand: &str, libraries: &[String; 2]) -> Option<Values> {
        let g = self.position(tapped, hand, libraries).ok()?;
        let task =
            Task { me: ME, until: u32::MAX, judge: Judge::Result, limit: LIMIT, forgetful: true };
        let solved = Solver::new(task).solve(&g).ok()?;
        Some(solved.answers.iter().map(|(a, v)| (say(&g, a), *v)).collect())
    }

    /// Whether it matters at all that the opponent's lands are untapped while they hold the trick. If they don't, it never
    /// does, so this sorts out nearly everything at once.
    fn can_matter(&self) -> bool {
        let worlds = self.worlds(1, &mut Rng::new(1, 7));
        let World { hand, libraries, .. } = &worlds[0];
        let solve = |tapped| self.in_world(tapped, hand, libraries);
        let Some([open, tapped]) = solve(false).zip(solve(true)).map(<[_; 2]>::from) else {
            return false;
        };
        // Some attack works only if the trick can't be cast.
        tapped.iter().any(|(a, v)| *v > open[a] && *v >= best(&tapped))
    }

    /// Solves both. The worlds are the same for both.
    pub fn solve(&self, each: usize, seed: u64) -> Option<[Values; 2]> {
        let mut sum = [Values::new(), Values::new()];
        for w in self.worlds(each, &mut Rng::new(seed, 7)) {
            let open = self.in_world(false, &w.hand, &w.libraries)?;
            // Without a trick, they can't do anything in our turn anyway.
            let tapped = if w.has_trick {
                self.in_world(true, &w.hand, &w.libraries)?
            } else {
                open.clone()
            };
            for (sum, v) in sum.iter_mut().zip([open, tapped]) {
                for (a, v) in v {
                    *sum.entry(a).or_default() += v * w.counts;
                }
            }
        }
        Some(sum)
    }

    /// How much it costs at least to give the answer that is right for one twin in the other one. 0 if untapped lands don't
    /// make a smaller attack right.
    pub fn apart(values: &[Values; 2]) -> f64 {
        let rights = values.each_ref().map(right);
        let most = rights[0].iter().map(|a| attackers(a)).max();
        let least = rights[1].iter().map(|a| attackers(a)).min();
        let cost = |i: usize| {
            let other = rights[1 - i].iter().map(|a| values[i][*a]).fold(0.0, f64::max);
            best(&values[i]) - other
        };
        // While it still looks for something better, one side is better than none.
        if most < least { cost(0).min(cost(1)) } else { 0.0 }
    }

    /// For a control: how much it costs at least, in either twin, to stay home instead of making an attack that is right in both.
    /// Without such positions, somebody who never attacks into open mana would pass.
    pub fn control(values: &[Values; 2]) -> f64 {
        let rights = values.each_ref().map(right);
        let both = rights[0].iter().any(|a| attackers(a) > 0 && rights[1].contains(a));
        let cost = |v: &Values| best(v) - v.get("attack: nobody").copied().unwrap_or(0.0);
        if both { cost(&values[0]).min(cost(&values[1])) } else { 0.0 }
    }
    /// Whether it is a control, and no twins.
    pub fn is_control(&self) -> bool {
        Twin::control(&self.values) >= APART
    }

    /// The same position with the colors exchanged: other creatures, and the other trick to be afraid of.
    fn mirrored(&self, rng: &mut Rng) -> Twin {
        let mut t = self.clone();
        for i in 0..2 {
            let deck = if self.deck(i) == GREEN { WHITE } else { GREEN };
            let count = self.scene.sides[i].battlefield.split_whitespace().next().expect("lands");
            let lands = format!("{count} {}", deck[0].0);
            let mut all = lands.clone();
            for _ in 0..1 + rng.below(2) {
                all = format!("{all}, {}", deck[2 + rng.below(deck.len() - 2)].0);
            }
            t.scene.sides[i].battlefield = all;
            if i == 1 {
                t.lands = lands;
            }
        }
        t
    }

    /// The same position with one small change.
    fn changed(&self, rng: &mut Rng) -> Twin {
        let mut t = self.clone();
        let i = rng.below(2);
        let deck = t.deck(i);
        let up = rng.below(2) == 0;
        let side = &mut t.scene.sides[i];
        match rng.below(4) {
            0 | 1 => side.life = (side.life + if up { 1 } else { -1 }).clamp(1, 12),
            2 => {
                let n: usize = side.library.parse().expect("the size of the library");
                side.library = (if up { n + 1 } else { n - 1 }).clamp(1, 3).to_string();
            }
            _ => {
                let mut all: Vec<&str> = side.battlefield.split(", ").collect();
                let creature = deck[2 + rng.below(deck.len() - 2)].0;
                let tapped = format!("{creature} (tapped)");
                let new = if i == 1 && rng.below(3) == 0 { &tapped } else { creature };
                if up && all.len() < 4 {
                    all.push(new);
                } else if all.len() > 1 {
                    let at = 1 + rng.below(all.len() - 1);
                    all[at] = new;
                }
                side.battlefield = all.join(", ");
            }
        }
        t
    }
}

/// A small position at random. The opponent has some cards in hand.
fn any(rng: &mut Rng) -> Twin {
    let green = rng.below(2) == 0;
    let mut creatures = |deck: &[(&'static str, u32)], most: usize| {
        let all: Vec<_> = deck[2..].iter().map(|c| c.0).collect();
        let mut picked: Vec<_> =
            (0..1 + rng.below(most)).map(|_| all[rng.below(all.len())]).collect();
        picked.sort();
        picked.join(", ")
    };
    let (mine, theirs) = if green { (GREEN, WHITE) } else { (WHITE, GREEN) };
    let (my, their) = (creatures(mine, 2), creatures(theirs, 2));
    // One that attacked last turn is still tapped now and then.
    let their = if rng.below(4) == 0 { format!("{their} (tapped)") } else { their };
    let lands = format!("{} {}", 3 + rng.below(3), theirs[0].0);
    let mut side = |battlefield: String| Half {
        life: 1 + rng.below(9) as i32,
        battlefield,
        hand: String::new(),
        library: (1 + rng.below(2)).to_string(),
    };
    let sides = [side(format!("5 {}, {my}", mine[0].0)), side(format!("{lands}, {their}"))];
    let scene = Scene { turn: 21, active: 0, step: Step::BeginCombat, sides };
    Twin { scene, lands, values: Default::default() }
}

/// Positions of the entrance exam in which it depends on a trick who should attack, as somewhere to begin.
fn starts() -> Vec<Twin> {
    let pairs = crate::exam::pairs().into_iter();
    let ours = pairs.filter(|p| p.reason == Reason::Attackers && p.scene.active == 0);
    let twin = |p: crate::exam::Pair| {
        let mut scene = p.scene;
        for side in &mut scene.sides {
            side.library = crate::scene::names(&side.library).expect("cards").len().to_string();
        }
        // Lands of one kind only, because that is how the decks are.
        let theirs = &mut scene.sides[1].battlefield;
        let mut parts: Vec<&str> = theirs.split(", ").collect();
        parts.retain(|x| *x != "1 Plains" && *x != "1 Forest");
        let lands = parts[0].to_string();
        *theirs = parts.join(", ");
        Twin { scene, lands, values: Default::default() }
    };
    ours.map(twin).collect()
}

/// Changes so many positions step by step until the right attack depends on the lands, and returns those where it worked,
/// solved in more worlds. With `controls`, positions near twins in which attacking is right in any case. Each is written out as soon as it is there: it takes about a minute for each try.
pub fn find(seed: u64, tries: u64, controls: bool) {
    let worth = if controls { Twin::control } else { Twin::apart };
    let useful = |t: &Twin| controls || t.can_matter();
    let one = |n: u64| {
        let rng = &mut Rng::new(seed + n, 8);
        let known = starts();
        let mut all = twins();
        all.retain(|t| !t.is_control());
        let from = &all[rng.below(all.len())];
        let mut t = match n % 4 {
            _ if controls => (0..AWAY).fold(from.clone(), |t, _| t.changed(rng)),
            0 if n.is_multiple_of(8) => known[rng.below(known.len())].clone(),
            0 => (0..100).map(|_| any(rng)).find(Twin::can_matter)?,
            1 | 2 => (0..100).map(|_| from.mirrored(rng)).find(Twin::can_matter)?,
            // Around those that we have already: twins have twins for neighbors more often than anything else does.
            _ => {
                let away = |_| (0..AWAY).fold(from.clone(), |t, _| t.changed(rng));
                (0..100).map(away).find(|t| t.creatures() != from.creatures() && t.can_matter())?
            }
        };
        let mut now = 0.0;
        for step in 0..STEPS {
            let new = if step == 0 { t.clone() } else { t.changed(rng) };
            let Some(v) = useful(&new).then(|| new.solve(4, 1)).flatten() else { continue };
            let apart = worth(&v);
            // Also sideways, or it would get stuck.
            if apart >= now {
                (t, now) = (new, apart);
            }
            if now >= 2.0 * APART {
                break;
            }
        }
        (now >= APART).then_some(())?;
        // New worlds, so that none is chosen for its luck.
        t.values = t.solve(24, 2)?;
        (worth(&t.values) >= APART).then_some(t)
    };
    (0..tries).into_par_iter().filter_map(one).for_each(|t| {
        println!("{}", serde_json::to_string(&t).expect("it can be written"));
    });
}

/// Asks a pilot about both twins. Its answers, and what each costs.
fn ask(t: &Twin, seed: u64, pilot: &Pilots) -> [(String, f64); 2] {
    let worlds = t.worlds(1, &mut Rng::new(seed, 9));
    // It can't know which world it is in. A trick is as good as any.
    let World { hand, libraries, .. } = &worlds[seed as usize % worlds.len()];
    [false, true].map(|tapped| {
        let g = t.position(tapped, hand, libraries).expect("it was solved before");
        let answer = pilot(seed, &g).decide(&Seat::deciding(&g).expect("there is a question"));
        let (said, values) = (say(&g, &answer), &t.values[usize::from(tapped)]);
        let cost = best(values) - values.get(&said).copied().unwrap_or(0.0);
        (said, cost)
    })
}

/// For the command `twins PILOT TIMES`. A pair is solved if both answers are right more often than not. The controls are
/// counted by themselves.
/// Returns how many of each it solved.
pub fn report(pilot: &Pilots, times: u64) -> [usize; 2] {
    let (mut solved, mut of) = ([0; 2], [0; 2]);
    let all = twins();
    for (i, t) in all.iter().enumerate() {
        let asked: Vec<_> = (0..times.max(1)).into_par_iter().map(|n| ask(t, n, pilot)).collect();
        let n = asked.len() as f64;
        let share = |k: usize| asked.iter().filter(|a| a[k].1 <= NEAR).count() as f64 / n;
        let size = |k: usize| asked.iter().map(|a| attackers(&a[k].0) as f64).sum::<f64>() / n;
        let cost = |k: usize| asked.iter().map(|a| a[k].1).sum::<f64>() / n;
        let both = asked.iter().filter(|a| a.iter().all(|x| x.1 <= NEAR)).count() as f64 / n;
        let kind = usize::from(t.is_control());
        of[kind] += 1;
        solved[kind] += usize::from(both > 0.5);
        println!(
            "{i}{}: untapped right {:.2}, cost {:.2}, attackers {:.1}; tapped right {:.2}, cost {:.2}, attackers {:.1}; both {both:.2}",
            if kind == 1 { " (control)" } else { "" },
            share(0),
            cost(0),
            size(0),
            share(1),
            cost(1),
            size(1),
        );
    }
    println!("solved {} of {} twins and {} of {} controls", solved[0], of[0], solved[1], of[1]);
    solved
}
