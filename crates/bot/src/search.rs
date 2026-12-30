//! Bot 1: a search by hand (`docs/BOT_OUTLINE.md`, 4). It answers in several ways in the same imagined
//! worlds, lets a fair player go on for both sides, and takes what did best on average.
//!
//! The world source, the player inside, and the judge at the end are parts of their own, because every
//! later bot exchanges one of them.

use mtg_engine::{
    Game,
    card::Keyword,
    decision::{Answer, Choice, Decision, Kind, Next, Reason},
    rng::Rng,
    state::{Step, Zone},
    types::{CardType, ObjId, PlayerId},
};
use mtg_sim::{
    agent::{Agent, Seat, Told},
    heuristic::Heuristic,
    quick::{self, Pace},
    search::ways,
    worth::{WIN, worth},
};

/// How many answers an imagined game is played on for at most.
const LENGTH: usize = 1500;
/// What a lead has to be worth for a good chance of winning (about 73%).
const LEAD: f64 = 8.0;
/// How many complete attacks it compares.
const ATTACKS: usize = 10;
/// How many complete blocks. If there are more, only those near what the player inside would do.
const BLOCKS: usize = 32;
/// How many answers it builds while it looks for different ones.
const BUILT: usize = 400;
/// How many hands it looks at to see how likely a trick is.
const HANDS: usize = 64;
/// How much better another answer has to be than that of the player inside, as a chance of winning, and in standard
/// errors of the difference.
const DOUBT: f64 = 0.01;
const ERRORS: f64 = 1.0;
/// After every so many worlds, it gives up answers that are this many standard errors worse than the first one, and it stops
/// if the last one left is that much better.
const CHECK: usize = 8;
const SURE: f64 = 2.0;

// ---- The player inside ----

/// `Heuristic`, but it blocks with two creatures where that kills an attacker (experiment 2: 55.7% against `Heuristic`).
pub struct Doubles {
    inner: Heuristic,
    rng: Rng,
}

impl Doubles {
    pub fn new(seed: u64) -> Self {
        Doubles { inner: Heuristic::new(seed), rng: Rng::new(seed, 3) }
    }
}

impl Agent for Doubles {
    fn decide(&mut self, seat: &Seat) -> Answer {
        let answer = self.inner.decide(seat);
        let d = seat.decision();
        if !matches!(d.kind, Kind::Block(_)) || self.inner.is_repeating() {
            return answer;
        }
        // Nothing that is hidden matters for this.
        let better = double(&seat.sample(self.rng.next_u64()), d, &answer);
        if let Some(better) = better {
            self.inner.correct(d, &better);
            return better;
        }
        answer
    }
}

fn size(g: &Game, o: ObjId) -> (i32, i32) {
    let c = g.chars(o);
    let damage = g.object(o).map_or(0, |o| o.damage as i32);
    (c.power.unwrap_or(0), c.toughness.unwrap_or(0) - damage)
}
fn body(g: &Game, o: ObjId) -> f64 {
    let c = g.chars(o);
    let flies = if c.has(Keyword::Flying) { 1.5 } else { 0.0 };
    f64::from(c.power.unwrap_or(0) + c.toughness.unwrap_or(0)) + flies
}

/// These blocks, with a second blocker for each attacker that a pair kills while at most one of the two dies, and that one
/// isn't worth more. `None` if there is nothing to improve.
fn double(g: &Game, d: &Decision, answer: &Answer) -> Option<Answer> {
    let (Kind::Block(all), Answer::Block(plan)) = (&d.kind, answer) else { return None };
    let pairs: Vec<(ObjId, ObjId)> =
        all.pairs.iter().filter_map(|(b, e)| Some((*b, e.object()?))).collect();
    let mut plan = plan.clone();
    let mut attackers: Vec<ObjId> = pairs.iter().map(|p| p.1).collect();
    attackers.sort();
    attackers.dedup();
    attackers.sort_by(|x, y| body(g, *y).total_cmp(&body(g, *x)));
    let mut changed = false;
    for a in attackers {
        let (power, left) = size(g, a);
        let now: Vec<ObjId> = plan.iter().filter(|p| p.1 == a).map(|p| p.0).collect();
        if now.len() > 1 || now.iter().map(|b| size(g, *b).0).sum::<i32>() >= left {
            continue;
        }
        let is_free = |b: &ObjId| now.contains(b) || !plan.iter().any(|p| p.0 == *b);
        let free: Vec<ObjId> =
            pairs.iter().filter(|p| p.1 == a && is_free(&p.0)).map(|p| p.0).collect();
        let mut best: Option<(f64, [ObjId; 2])> = None;
        for (i, x) in free.iter().enumerate() {
            for y in &free[i + 1..] {
                if now.first().is_some_and(|b| b != x && b != y) {
                    continue;
                }
                let sizes = [size(g, *x), size(g, *y)];
                if sizes[0].0 + sizes[1].0 < left || sizes[0].1 + sizes[1].1 <= power {
                    continue;
                }
                let dies = |b: &&ObjId| size(g, **b).1 <= power;
                let lost = [x, y].into_iter().filter(dies).map(|b| body(g, *b)).fold(0.0, f64::max);
                let gain = body(g, a) - lost;
                if gain >= 0.0 && best.is_none_or(|b| gain > b.0) {
                    best = Some((gain, [*x, *y]));
                }
            }
        }
        if let Some((_, both)) = best {
            plan.retain(|p| p.1 != a);
            plan.extend(both.map(|b| (b, a)));
            changed = true;
        }
    }
    let better = Answer::Block(plan);
    (changed && d.check(&better).is_ok()).then_some(better)
}

// ---- The world source ----

/// How much of what is hidden the worlds have right. All know the decklists.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Knows {
    /// Hands and libraries are dealt at random: the fair bot.
    List,
    /// It cheats: the opponent's hand is the true one.
    Hand,
    /// It cheats: the libraries are true as well.
    All,
}

fn world(seat: &Seat, knows: Knows, seed: u64) -> Game {
    match knows {
        Knows::List => seat.sample(seed),
        Knows::Hand => seat.cheat(seed, Told::Hands),
        Knows::All => seat.cheat(seed, Told::All),
    }
}

/// Whether an opponent holds something that they could cast at any time with the lands that they have untapped.
fn holds_trick(g: &Game, me: PlayerId) -> bool {
    let is_land = |o: &ObjId| g.chars(*o).is(CardType::Land);
    (0..g.players().len()).map(|i| PlayerId(i as u8)).filter(|p| *p != me).any(|p| {
        let open = |o: &ObjId| is_land(o) && g.object(*o).is_some_and(|o| !o.tapped);
        let mana = g.controlled_by(p).filter(open).count();
        g.zone(Zone::Hand, p).iter().any(|o| {
            let c = g.chars(*o);
            (c.is(CardType::Instant) || c.has(Keyword::Flash)) && c.mana_value(0) as usize <= mana
        })
    })
}

/// Worlds with and without a trick, half of each if there are both, and how likely those with one really are. Eight worlds at
/// random would all lack a trick that is there in 18% of cases one time in five.
struct Worlds {
    knows: Knows,
    seeds: [Vec<u64>; 2],
    trick: f64,
}

impl Worlds {
    fn new(seat: &Seat, knows: Knows, rng: &mut Rng) -> Self {
        let mut seeds = [vec![], vec![]];
        for _ in 0..HANDS {
            let seed = rng.next_u64();
            let trick = holds_trick(&world(seat, knows, seed), seat.player());
            seeds[usize::from(trick)].push(seed);
        }
        let trick = seeds[1].len() as f64 / HANDS as f64;
        Worlds { knows, seeds, trick }
    }
    /// World number `n`, and which kind it is.
    fn get(&self, seat: &Seat, n: usize, rng: &mut Rng) -> (Game, usize) {
        let kind = match (self.seeds[0].is_empty(), self.seeds[1].is_empty()) {
            (true, _) => 1,
            (_, true) => 0,
            _ => n % 2,
        };
        let of = &self.seeds[kind];
        // The hands that were looked at go round, each time with other luck in the game itself.
        let i = if of.len() == HANDS { n } else { n / 2 };
        let seed = of.get(i).copied().unwrap_or_else(|| of[rng.below(of.len())]);
        (world(seat, self.knows, seed), kind)
    }
    /// The average of what was found in both kinds of worlds, as likely as they are, and its standard error.
    fn average(&self, found: &[Vec<f64>; 2]) -> (f64, f64) {
        let (mut sum, mut error) = (0.0, 0.0);
        for (x, share) in found.iter().zip([1.0 - self.trick, self.trick]) {
            if x.is_empty() {
                continue;
            }
            let n = x.len() as f64;
            let mean = x.iter().sum::<f64>() / n;
            // With one game, nothing is known about the spread, so it is taken to be large.
            let spread = if x.len() < 2 {
                0.25
            } else {
                x.iter().map(|x| (x - mean).powi(2)).sum::<f64>() / (n - 1.0)
            };
            sum += share * mean;
            error += share * share * spread / n;
        }
        (sum, error.sqrt())
    }
}

// ---- The search ----

/// Which bot it is: `search:80,hand,attacks` for example.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub struct Setup {
    /// How many imagined games it plays for a decision, about.
    pub playouts: u32,
    pub knows: Knows,
    /// What it searches. Everything else is up to the player inside.
    pub attacks: bool,
    pub blocks: bool,
    pub casts: bool,
    /// For how many turns the player inside goes on, and for how many after that rules of thumb do.
    pub turns: [u32; 2],
}

impl Setup {
    /// Reads what follows `search:`. Without `attacks`, `blocks`, or `casts` it searches all three.
    pub fn read(text: &str) -> Result<Setup, String> {
        let mut s = Setup {
            playouts: 80,
            knows: Knows::List,
            attacks: false,
            blocks: false,
            casts: false,
            turns: [2, 4],
        };
        for word in text.split(',').filter(|w| !w.is_empty()) {
            let number = |t: &str| t.parse().map_err(|_| format!("search: what is {t}?"));
            match word {
                "list" => s.knows = Knows::List,
                "hand" => s.knows = Knows::Hand,
                "all" => s.knows = Knows::All,
                "attacks" => s.attacks = true,
                "blocks" => s.blocks = true,
                "casts" => s.casts = true,
                _ if word.contains('+') => {
                    let (a, b) = word.split_once('+').expect("it has one");
                    s.turns = [number(a)?, number(b)?];
                }
                _ => s.playouts = number(word)?,
            }
        }
        if !(s.attacks || s.blocks || s.casts) {
            (s.attacks, s.blocks, s.casts) = (true, true, true);
        }
        Ok(s)
    }
}

pub struct Search {
    how: Setup,
    rng: Rng,
    /// What it does unless something else is clearly better, and it suggests what to look at.
    adviser: Heuristic,
    /// How often it searched, and how often it did something else than its adviser.
    pub searched: u32,
    pub overruled: u32,
}

impl Search {
    pub fn new(how: Setup, seed: u64) -> Self {
        let adviser = Heuristic::new(seed);
        Search { how, rng: Rng::new(seed, 4), adviser, searched: 0, overruled: 0 }
    }

    /// What to compare. The first one is what the player inside would do.
    fn tries(&mut self, seat: &Seat, first: &Answer) -> Vec<Answer> {
        let d = seat.decision();
        let mut all = vec![first.clone()];
        match &d.kind {
            Kind::Attack(_) if self.how.attacks && !self.adviser.is_repeating() => {
                let g = seat.sample(self.rng.next_u64());
                let near = |s: &mut Self| ways(&mut s.adviser, seat, first, || 0);
                all.extend(different(&g, d, ATTACKS).unwrap_or_else(|| near(self)));
                without_copies(&g, &mut all, ATTACKS);
            }
            Kind::Block(_) if self.how.blocks && !self.adviser.is_repeating() => {
                let g = seat.sample(self.rng.next_u64());
                let near = |s: &mut Self| ways(&mut s.adviser, seat, first, || 0);
                all.extend(different(&g, d, BLOCKS).unwrap_or_else(|| near(self)));
                without_copies(&g, &mut all, BLOCKS);
            }
            Kind::Choose { options, .. } if self.how.casts && d.reason == Reason::Priority => {
                let g = seat.sample(self.rng.next_u64());
                let Answer::Choose(first) = first else { return all };
                // Lands are played as the adviser says.
                let is_land = matches!(options[*first], Choice::PlayLand(_) | Choice::PlayBack(_));
                if is_land || !is_time(&g, d.decider) {
                    return all;
                }
                // The same card again is no other choice.
                let card = |c: &Choice| match c {
                    Choice::Pass => Some(String::new()),
                    Choice::Cast(o) => Some(g.chars(*o).name.to_string()),
                    _ => None,
                };
                let mut seen = vec![card(&options[*first])];
                for (i, c) in options.iter().enumerate() {
                    let this = card(c);
                    if this.is_some() && !seen.contains(&this) {
                        seen.push(this);
                        all.push(Answer::Choose(i));
                    }
                }
            }
            _ => {}
        }
        all
    }

    /// How likely the player is to win after this answer, from one imagined game.
    fn play_out(&self, mut g: Game, me: PlayerId, answer: &Answer, seed: u64) -> f64 {
        if g.submit(answer.clone()).is_err() {
            return 0.0;
        }
        let mut rng = Rng::new(seed, 5);
        let mut inside: Vec<Doubles> =
            g.players().iter().map(|_| Doubles::new(rng.next_u64())).collect();
        let begin = g.turn().number;
        let [real, thumb] = self.how.turns;
        for _ in 0..LENGTH {
            if g.run().is_none() || g.turn().number >= begin + real + thumb {
                break;
            }
            let answer = if g.turn().number < begin + real {
                // It sees only what its own side of the table shows it.
                let seat = Seat::deciding(&g).expect("a decision is pending");
                inside[seat.player().index()].decide(&seat)
            } else {
                let a = quick::answer(&g, Pace::Play, &mut rng);
                let d = g.decision().expect("a decision is pending");
                double(&g, d, &a).unwrap_or(a)
            };
            if g.submit(answer).is_err() {
                break;
            }
        }
        judge(&g, me)
    }

    /// The best of these answers. The first one stays unless another one is better by more than could well be luck.
    fn best(&mut self, seat: &Seat, tries: &[Answer]) -> usize {
        let me = seat.player();
        let worlds = Worlds::new(seat, self.how.knows, &mut self.rng);
        // How much better each did than the first one in the same world with the same luck.
        let mut gains: Vec<[Vec<f64>; 2]> = tries.iter().map(|_| [vec![], vec![]]).collect();
        let mut others: Vec<usize> = (1..tries.len()).collect();
        let rounds = others.len().next_power_of_two().trailing_zeros() + 1;
        let mut n = 0;
        for _ in 0..rounds {
            let each = self.how.playouts / (rounds * (others.len() as u32 + 1));
            // Both kinds of worlds have to come up.
            for _ in 0..each.max(2) {
                let (g, kind) = worlds.get(seat, n, &mut self.rng);
                n += 1;
                let luck = self.rng.next_u64();
                let base = self.play_out(g.clone(), me, &tries[0], luck);
                for i in &others {
                    let it = self.play_out(g.clone(), me, &tries[*i], luck);
                    gains[*i][kind].push(it - base);
                }
                if n % CHECK == 0 {
                    let found = |i: &usize| worlds.average(&gains[*i]);
                    others.retain(|i| {
                        let (gain, error) = found(i);
                        gain + SURE * error > 0.0
                    });
                    let is_clear = |i: &usize| {
                        let (gain, error) = found(i);
                        gain > DOUBT.max(SURE * error)
                    };
                    match others[..] {
                        [] => return 0,
                        [last] if is_clear(&last) => return last,
                        _ => {}
                    }
                }
            }
            let gain = |i: &usize| worlds.average(&gains[*i]).0;
            others.sort_by(|a, b| gain(b).total_cmp(&gain(a)).then(a.cmp(b)));
            others.truncate(others.len().div_ceil(2));
        }
        let last = others[0];
        let (gain, error) = worlds.average(&gains[last]);
        if gain > DOUBT.max(ERRORS * error) { last } else { 0 }
    }
}

/// A guess at the chance to win, from what everybody has.
fn judge(g: &Game, me: PlayerId) -> f64 {
    let lead = worth(g, me);
    if lead.abs() >= WIN { f64::from(lead > 0.0) } else { 1.0 / (1.0 + (-lead / LEAD).exp()) }
}

/// Whether anything but passing is worth a thought now: in the player's own main phases, in combat, at the end of the
/// opponent's turn, and as an answer to something.
fn is_time(g: &Game, me: PlayerId) -> bool {
    let step = g.turn().step;
    match g.stack().last() {
        Some(o) => g.object(*o).and_then(|o| o.controller) != Some(me),
        None if g.is_active(me) => {
            step.is_main() || matches!(step, Step::DeclareAttackers | Step::DeclareBlockers)
        }
        None => matches!(step, Step::DeclareAttackers | Step::DeclareBlockers | Step::End),
    }
}

/// What tells creatures apart in combat. Two with the same key are the same choice.
fn key(g: &Game, o: ObjId) -> String {
    let c = g.chars(o);
    let (power, left) = size(g, o);
    let on =
        g.battlefield().iter().filter(|x| g.object(**x).and_then(|x| x.attached) == Some(o.into()));
    format!("{} {power}/{left} {} {}", c.name, c.abilities.len(), on.count())
}

/// The same text for answers that differ only in which of several equal creatures does something.
fn text(g: &Game, a: &Answer) -> String {
    let mut all: Vec<String> = match a {
        Answer::Attack(v) => v.iter().map(|(o, e)| format!("{} > {e:?}", key(g, *o))).collect(),
        Answer::Block(v) => {
            let mut to: Vec<ObjId> = v.iter().map(|p| p.1).collect();
            to.sort();
            to.dedup();
            let by = |a: &ObjId| {
                let mut by: Vec<_> = v.iter().filter(|p| p.1 == *a).map(|p| key(g, p.0)).collect();
                by.sort();
                format!("{} < {by:?}", key(g, *a))
            };
            to.iter().map(by).collect()
        }
        a => vec![format!("{a:?}")],
    };
    all.sort();
    format!("{all:?}")
}

fn without_copies(g: &Game, all: &mut Vec<Answer>, most: usize) {
    let mut seen = vec![];
    all.retain(|a| {
        let text = text(g, a);
        let new = !seen.contains(&text);
        seen.push(text);
        new
    });
    all.truncate(most);
}

/// All answers that really differ, unless there are too many.
fn different(g: &Game, d: &Decision, most: usize) -> Option<Vec<Answer>> {
    let (mut out, mut todo, mut built) = (vec![], vec![vec![]], 0);
    while let Some(picks) = todo.pop() {
        match d.next(&picks) {
            Next::Done(a) => {
                built += 1;
                out.push(a);
            }
            Next::Pick(options) => {
                todo.extend((0..options.len()).map(|i| [&picks[..], &[i]].concat()));
            }
        }
        if built + todo.len() > BUILT {
            return None;
        }
    }
    without_copies(g, &mut out, usize::MAX);
    (out.len() <= most).then_some(out)
}

impl Agent for Search {
    fn decide(&mut self, seat: &Seat) -> Answer {
        let d = seat.decision();
        if let Next::Done(only) = d.next(&[]) {
            return only;
        }
        let mut first = self.adviser.decide(seat);
        if matches!(d.kind, Kind::Block(_)) && !self.adviser.is_repeating() {
            let better = double(&seat.sample(self.rng.next_u64()), d, &first);
            if let Some(better) = better {
                self.adviser.correct(d, &better);
                first = better;
            }
        }
        let tries = self.tries(seat, &first);
        if tries.len() == 1 {
            return first;
        }
        self.searched += 1;
        let best = self.best(seat, &tries);
        if best == 0 {
            return first;
        }
        self.overruled += 1;
        self.adviser.correct(d, &tries[best]);
        tries[best].clone()
    }
}
