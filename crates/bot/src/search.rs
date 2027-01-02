//! Bot 1: a search by hand (`docs/BOT_OUTLINE.md`, 4). It answers in several ways in the same imagined
//! worlds, lets a fair player go on for both sides, and takes what did best on average.
//!
//! The world source, the player inside, and the judge at the end are parts of their own, because every
//! later bot exchanges one of them.

use crate::{
    guess::{Habits, Situation},
    judge::Judge,
};
use mtg_engine::{
    Game,
    card::{Body, Keyword},
    decision::{Answer, Choice, Decision, Kind, Next, Reason},
    rng::Rng,
    state::{Step, Zone},
    types::{CardType, Entity, ObjId, PlayerId},
};
use mtg_sim::{
    agent::{Agent, Seat, Told},
    heuristic::{Heuristic, is_boost, is_passing},
    quick::{self, Pace},
    search::ways,
    worth::{WIN, worth},
};

/// How many answers an imagined game is played on for at most.
const LENGTH: usize = 1500;
/// What a lead has to be worth for a good chance of winning (about 73%).
const LEAD: f64 = 8.0;
/// What each turn that a lost game lasts longer is worth with `late`. The real player plays better than the one inside, so a
/// game that the latter loses later is not as lost. Small, so that it only decides between answers that do equally well.
const TURN: f64 = 0.01;
/// How many complete attacks it compares.
const ATTACKS: usize = 10;
/// How many complete blocks. If there are more, only those near what the player inside would do.
const BLOCKS: usize = 32;
/// How many targets.
const TARGETS: usize = 6;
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
    habit: Habit,
    /// It casts what makes a creature bigger only if that is still worth the card when the turn is over. `Heuristic` looks at the
    /// end of combat, where the creature is still big, so that a trick seems to gain something even if it changes nothing.
    thrifty: bool,
    /// It saves what it would lose to a spell or an ability, with a trick or by making it bigger, see `save`.
    answers: bool,
}

/// What a player inside does about tricks. `Heuristic` never thinks of them, so if everybody played like it, a search
/// would find that it doesn't matter whether one waits: a turn later, the player inside walks into the trick anyway.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Habit {
    Careless,
    /// Once it has a creature, it keeps enough mana for a trick in its hand.
    Keeps,
    /// It attacks nobody who has cards in hand and an untapped land, unless that wins at once.
    Respects,
}
const HABITS: [Habit; 3] = [Habit::Careless, Habit::Keeps, Habit::Respects];

impl Doubles {
    pub fn new(seed: u64) -> Self {
        Doubles::with(seed, Habit::Careless)
    }
    pub fn with(seed: u64, habit: Habit) -> Self {
        Doubles {
            inner: Heuristic::new(seed),
            rng: Rng::new(seed, 3),
            habit,
            thrifty: false,
            answers: false,
        }
    }
    pub fn thrifty(self) -> Self {
        Doubles { thrifty: true, ..self }
    }
    pub fn answers(self) -> Self {
        Doubles { answers: true, ..self }
    }

    /// What it does instead of what `Heuristic` would do.
    fn instead(&mut self, seat: &Seat, answer: &Answer) -> Option<Answer> {
        let d = seat.decision();
        // What is hidden from the player doesn't matter for any of this.
        let mut world = || seat.sample(self.rng.next_u64());
        if self.thrifty && d.reason == Reason::Priority {
            let pass = wasted(&world(), d, answer, &self.inner.plan());
            if pass.is_some() {
                return pass;
            }
        }
        if self.answers
            && let Some(saves) = save(&world(), d, answer)
        {
            return Some(saves);
        }
        match (&d.kind, self.habit) {
            (Kind::Block(_), _) if !self.inner.is_repeating() => double(&world(), d, answer),
            (Kind::Attack(_), Habit::Respects) if !self.inner.is_repeating() => {
                stay_home(&world(), d, answer)
            }
            (Kind::Choose { .. }, Habit::Keeps) if d.reason == Reason::Priority => {
                keep_mana(&world(), d, answer)
            }
            _ => None,
        }
    }
}

impl Agent for Doubles {
    fn decide(&mut self, seat: &Seat) -> Answer {
        let answer = self.inner.decide(seat);
        if let Some(other) = self.instead(seat, &answer) {
            self.inner.correct(seat.decision(), &other);
            return other;
        }
        answer
    }
}

pub(crate) fn untapped_lands(g: &Game, p: PlayerId) -> usize {
    let open =
        |o: &ObjId| g.chars(*o).is(CardType::Land) && g.object(*o).is_some_and(|o| !o.tapped);
    g.controlled_by(p).filter(open).count()
}
pub(crate) fn is_trick(g: &Game, o: ObjId) -> bool {
    g.chars(o).is(CardType::Instant) || g.chars(o).has(Keyword::Flash)
}
pub(crate) fn cost(g: &Game, o: ObjId) -> usize {
    g.chars(o).mana_value(0) as usize
}

fn stay_home(g: &Game, d: &Decision, answer: &Answer) -> Option<Answer> {
    let Answer::Attack(plan) = answer else { return None };
    let could_answer = |e: &Entity| {
        e.player().is_some_and(|p| !g.player(p).hand.is_empty() && untapped_lands(g, p) > 0)
    };
    let power: i32 = plan.iter().map(|(a, _)| size(g, *a).0).sum();
    let wins = |e: &Entity| {
        let Some(p) = e.player() else { return false };
        let ids: Vec<ObjId> = plan.iter().map(|x| x.0).collect();
        power >= g.player(p).life && g.possible_blocks(&ids, p).is_empty()
    };
    let nobody = Answer::Attack(vec![]);
    let should = plan.iter().any(|(_, e)| could_answer(e) && !wins(e));
    (should && d.check(&nobody).is_ok()).then_some(nobody)
}

/// Passing, if this answer casts a boost in combat that leaves the player no better off once the turn is over.
fn wasted(g: &Game, d: &Decision, answer: &Answer, plan: &[(Decision, Answer)]) -> Option<Answer> {
    let (Kind::Choose { options, .. }, Answer::Choose(i)) = (&d.kind, answer) else { return None };
    let Choice::Cast(card) = options[*i] else { return None };
    if !g.turn().step.is_combat() || !g.chars(card).spells().iter().any(|b| is_boost(b)) {
        return None;
    }
    let pass = Answer::Choose(options.iter().position(|c| *c == Choice::Pass)?);
    let (me, turn) = (d.decider, g.turn().number);
    let after = |first: &Answer, plan: &[(Decision, Answer)]| {
        let (mut g, mut rng) = (g.clone(), Rng::new(0, 6));
        let mut plan = plan.iter();
        let mut next = Some(first.clone());
        for _ in 0..LENGTH {
            if g.turn().number != turn {
                break;
            }
            let Some(d) = g.decision() else { break };
            let mut planned =
                || plan.next().filter(|(expected, _)| expected == d).map(|x| x.1.clone());
            let answer = match next.take() {
                Some(a) => a,
                None if d.decider == me => {
                    planned().unwrap_or_else(|| quick::answer(&g, Pace::Pass, &mut rng))
                }
                None => quick::answer(&g, Pace::Pass, &mut rng),
            };
            if g.submit(answer).is_err() {
                return -WIN;
            }
            g.run();
        }
        worth(&g, me)
    };
    (after(answer, plan) <= after(&pass, &[])).then_some(pass)
}

/// How many tricks it tries out to save something, and how often it does the same in a row.
const SAVES: usize = 6;
const AGAIN: usize = 3;

/// A trick, or an ability that lasts for a turn, if passing loses something to what an opponent has on the stack, and this is
/// better once the turn is over. `Heuristic` keeps all of these for combat, so that every fight and every burn spell
/// seemed to be safe from them.
fn save(g: &Game, d: &Decision, answer: &Answer) -> Option<Answer> {
    let (Kind::Choose { options, .. }, Answer::Choose(i)) = (&d.kind, answer) else { return None };
    let me = d.decider;
    let theirs = |o: &ObjId| g.object(*o).and_then(|o| o.controller) != Some(me);
    if d.reason != Reason::Priority
        || options[*i] != Choice::Pass
        || !g.stack().last().is_some_and(theirs)
    {
        return None;
    }
    let short = |b: &Body| is_passing(b) || is_boost(b);
    let mut seen = vec![];
    let tricks: Vec<usize> = (0..options.len())
        .filter(|i| match options[*i] {
            Choice::Cast(o) => {
                let c = g.chars(o);
                c.spells().iter().any(|b| short(b)) && !seen.contains(&c.name) && {
                    seen.push(c.name.clone());
                    true
                }
            }
            Choice::Activate { obj, ability } => {
                let c = g.chars(obj);
                let is = |(i, _): &(usize, _)| *i == ability as usize;
                c.activated().find(is).is_some_and(|(_, a)| !a.is_mana_ability() && short(&a.body))
            }
            _ => false,
        })
        .take(SAVES)
        .collect();
    if tricks.is_empty() {
        return None;
    }
    let mine = |g: &Game| g.controlled_by(me).collect::<Vec<_>>();
    let (without, left) = settled(g, me, None, 0)?;
    if mine(g).iter().all(|o| left.contains(o)) {
        return None;
    }
    let mut best = (without + SAVED, None);
    for i in tricks {
        for times in 1..=AGAIN {
            let Some((with, _)) = settled(g, me, Some(options[i]), times) else { break };
            if with > best.0 {
                best = (with, Some(Answer::Choose(i)));
                break;
            }
        }
    }
    best.1
}
/// What saving something has to gain at least.
const SAVED: f64 = 0.15;

/// What the game is worth at the end of the turn, and what the player still has then, if they do this so many times first and
/// nobody does anything else, not even attack.
fn settled(
    g: &Game,
    me: PlayerId,
    first: Option<Choice>,
    times: usize,
) -> Option<(f64, Vec<ObjId>)> {
    let (mut g, mut rng) = (g.clone(), Rng::new(0, 7));
    let (turn, mut left) = (g.turn().number, times);
    for _ in 0..LENGTH {
        if g.turn().number != turn {
            break;
        }
        let Some(d) = g.decision() else { break };
        let again = match (&d.kind, first) {
            (Kind::Choose { options, .. }, Some(first))
                if left > 0 && d.decider == me && d.reason == Reason::Priority =>
            {
                // It can be gone, or not be paid for any more.
                Some(Answer::Choose(options.iter().position(|c| *c == first)?))
            }
            (Kind::Attack(_), _) => Some(Answer::Attack(vec![])).filter(|a| d.check(a).is_ok()),
            _ => None,
        };
        let a = match again {
            Some(a) => {
                left -= usize::from(matches!(a, Answer::Choose(_)));
                a
            }
            None => quick::answer(&g, Pace::Aim, &mut rng),
        };
        g.submit(a).ok()?;
        g.run();
    }
    Some((worth(&g, me), g.controlled_by(me).collect()))
}

/// The largest spell that leaves enough mana for the cheapest trick, or none.
fn keep_mana(g: &Game, d: &Decision, answer: &Answer) -> Option<Answer> {
    let (Kind::Choose { options, .. }, Answer::Choose(i)) = (&d.kind, answer) else { return None };
    let me = d.decider;
    let Choice::Cast(card) = options[*i] else { return None };
    if is_trick(g, card) || !g.controlled_by(me).any(|o| g.chars(o).is(CardType::Creature)) {
        return None;
    }
    let tricks = g.player(me).hand.iter().filter(|o| is_trick(g, **o));
    let keep = tricks.map(|o| cost(g, *o)).min()?;
    let left = untapped_lands(g, me).checked_sub(keep)?;
    if cost(g, card) <= left {
        return None;
    }
    let fits = |c: &Choice| match c {
        Choice::Cast(o) if !is_trick(g, *o) && cost(g, *o) <= left => Some(cost(g, *o)),
        _ => None,
    };
    let best = (0..options.len()).filter_map(|i| Some((fits(&options[i])?, i))).max();
    let pass = options.iter().position(|c| *c == Choice::Pass)?;
    Some(Answer::Choose(best.map_or(pass, |b| b.1)))
}

pub(crate) fn size(g: &Game, o: ObjId) -> (i32, i32) {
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
    /// It cheats: the hand and so many cards on top of each library are true, and the rest is dealt at random.
    Next(usize),
}

/// One of the worlds that could be, as far as this bot knows.
pub fn world(seat: &Seat, knows: Knows, seed: u64) -> Game {
    match knows {
        Knows::List => seat.sample(seed),
        Knows::Hand => seat.cheat(seed, Told::Hands),
        Knows::All => seat.cheat(seed, Told::All),
        Knows::Next(n) => {
            let g = seat.cheat(seed, Told::All);
            let players = (0..g.players().len()).map(|i| PlayerId(i as u8));
            let told = players.flat_map(|p| {
                let next = g.zone(Zone::Library, p).iter().rev().take(n);
                g.zone(Zone::Hand, p).iter().chain(next).copied().collect::<Vec<_>>()
            });
            g.sample_with(seat.player(), seed, &told.collect::<Vec<_>>())
        }
    }
}

/// Whether an opponent holds something that they could cast at any time with the lands that they have untapped.
pub(crate) fn holds_trick(g: &Game, me: PlayerId) -> bool {
    (0..g.players().len()).map(|i| PlayerId(i as u8)).filter(|p| *p != me).any(|p| {
        let mana = untapped_lands(g, p);
        g.zone(Zone::Hand, p).iter().any(|o| is_trick(g, *o) && cost(g, *o) <= mana)
    })
}

/// Worlds with and without a trick, half of each if there are both, and how likely those with one really are. Eight worlds at
/// random would all lack a trick that is there in 18% of cases one time in five.
struct Worlds {
    knows: Knows,
    seeds: [Vec<u64>; 2],
    trick: f64,
}

/// As many of these as there are, but each about as often as its weight says, in any order.
fn as_likely(seeds: &[u64], weights: &[f64], rng: &mut Rng) -> Vec<u64> {
    let each = weights.iter().sum::<f64>() / seeds.len().max(1) as f64;
    let mut next = each * rng.below(1000) as f64 / 1000.0;
    let (mut sum, mut out) = (0.0, vec![]);
    for (seed, w) in seeds.iter().zip(weights) {
        sum += w;
        while next < sum && out.len() < seeds.len() {
            out.push(*seed);
            next += each;
        }
    }
    // Rounding can leave out the last one.
    out.extend(seeds.last().filter(|_| out.len() < seeds.len()));
    for i in (1..out.len()).rev() {
        out.swap(i, rng.below(i + 1));
    }
    out
}

impl Worlds {
    fn new(seat: &Seat, knows: Knows, habits: bool, rng: &mut Rng) -> Self {
        let mut seeds = [vec![], vec![]];
        let mut weights = [vec![], vec![]];
        let mut situation = None;
        for _ in 0..HANDS {
            let seed = rng.next_u64();
            let g = world(seat, knows, seed);
            let kind = usize::from(holds_trick(&g, seat.player()));
            seeds[kind].push(seed);
            weights[kind].push(if habits {
                let s = situation.get_or_insert_with(|| Situation::new(&g, seat.player()));
                Habits::learned().weight(&s.facts(&g))
            } else {
                1.0
            });
        }
        let [without, with] = [0, 1].map(|i: usize| weights[i].iter().sum::<f64>());
        if habits {
            seeds = [0, 1].map(|i| as_likely(&seeds[i], &weights[i], rng));
        }
        Worlds { knows, seeds, trick: with / (without + with) }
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
    /// The players inside have other habits from world to world, instead of being always careless.
    pub mixed: bool,
    /// A later loss counts for a little more than an early one, and a later win for a little less.
    pub late: bool,
    /// The players inside are thrifty with tricks, see `Doubles`.
    pub thrifty: bool,
    /// Hands are as likely as what the opponent did makes them, and not only as often as they are dealt.
    pub habits: bool,
    /// The end of an imagined game is judged by what was learned from who won (bot 2), and not by `worth`.
    pub learned: bool,
    /// It and the players inside save what they would lose to a spell, see `save`.
    pub answers: bool,
    /// It searches what to target too.
    pub targets: bool,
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
            mixed: false,
            late: false,
            thrifty: false,
            learned: false,
            habits: false,
            answers: false,
            targets: false,
        };
        for word in text.split(',').filter(|w| !w.is_empty()) {
            let number = |t: &str| t.parse().map_err(|_| format!("search: what is {t}?"));
            match word {
                "list" => s.knows = Knows::List,
                "hand" => s.knows = Knows::Hand,
                "all" => s.knows = Knows::All,
                _ if word.starts_with("next") => {
                    s.knows = Knows::Next(number(&word[4..])? as usize)
                }
                "attacks" => s.attacks = true,
                "blocks" => s.blocks = true,
                "casts" => s.casts = true,
                "mixed" => s.mixed = true,
                "late" => s.late = true,
                "thrifty" => s.thrifty = true,
                "learned" => s.learned = true,
                "habits" => s.habits = true,
                "answers" => s.answers = true,
                "targets" => s.targets = true,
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

#[derive(Clone)]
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
                all.extend(plays(&g, d, first));
            }
            Kind::Select { max: 1, .. } if self.how.targets && d.reason == Reason::Targets => {
                let g = seat.sample(self.rng.next_u64());
                let others = self.adviser.candidates(&g, d).unwrap_or_default();
                all.extend(others.into_iter().filter(|a| a != first));
                all.truncate(TARGETS);
            }
            _ => {}
        }
        all
    }

    /// How likely the player is to win after this answer, from one imagined game in the world with this number.
    pub fn imagine(&self, seat: &Seat, answer: &Answer, number: u64, luck: u64) -> f64 {
        let g = world(seat, self.how.knows, number);
        self.how.play_out(g, seat.player(), answer, Habit::Careless, luck)
    }

    /// See `best_of`.
    fn best(&mut self, seat: &Seat, tries: &[Answer]) -> usize {
        let (how, me) = (self.how, seat.player());
        let play = |g, a: &Answer, habit, luck| how.play_out(g, me, a, habit, luck);
        best_of(&how, &mut self.rng, seat, tries, play)
    }
}

impl Setup {
    fn inside(&self, seed: u64, habit: Habit) -> Doubles {
        let it = Doubles::with(seed, habit);
        let it = if self.thrifty { it.thrifty() } else { it };
        if self.answers { it.answers() } else { it }
    }

    /// How likely the player is to win after this answer, from one imagined game.
    fn play_out(&self, mut g: Game, me: PlayerId, answer: &Answer, habit: Habit, seed: u64) -> f64 {
        if g.submit(answer.clone()).is_err() {
            return 0.0;
        }
        let mut rng = Rng::new(seed, 5);
        let mut inside: Vec<Doubles> =
            g.players().iter().map(|_| self.inside(rng.next_u64(), habit)).collect();
        let begin = g.turn().number;
        let [real, thumb] = self.turns;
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
        let chance = if self.learned { Judge::learned().chance(&g, me) } else { judge(&g, me) };
        if !self.late || (chance > 0.0 && chance < 1.0) {
            return chance;
        }
        let lasted = TURN * f64::from(g.turn().number.saturating_sub(begin));
        if chance > 0.0 { chance - lasted } else { lasted }
    }
}

/// The best of these answers, according to games that `play` imagines. The first one stays unless another one is better by more
/// than could well be luck.
pub(crate) fn best_of(
    how: &Setup,
    rng: &mut Rng,
    seat: &Seat,
    tries: &[Answer],
    mut play: impl FnMut(Game, &Answer, Habit, u64) -> f64,
) -> usize {
    let worlds = Worlds::new(seat, how.knows, how.habits, rng);
    // How much better each did than the first one in the same world with the same luck.
    let mut gains: Vec<[Vec<f64>; 2]> = tries.iter().map(|_| [vec![], vec![]]).collect();
    let mut others: Vec<usize> = (1..tries.len()).collect();
    let rounds = others.len().next_power_of_two().trailing_zeros() + 1;
    let mut n = 0;
    for _ in 0..rounds {
        let each = how.playouts / (rounds * (others.len() as u32 + 1));
        // Both kinds of worlds have to come up.
        for _ in 0..each.max(2) {
            let (g, kind) = worlds.get(seat, n, rng);
            // Three worlds of each kind have all the habits.
            let habit = if how.mixed { HABITS[n / 2 % 3] } else { Habit::Careless };
            n += 1;
            let luck = rng.next_u64();
            let base = play(g.clone(), &tries[0], habit, luck);
            for i in &others {
                let it = play(g.clone(), &tries[*i], habit, luck);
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

/// A guess at the chance to win, from what everybody has.
fn judge(g: &Game, me: PlayerId) -> f64 {
    let lead = worth(g, me);
    if lead.abs() >= WIN { f64::from(lead > 0.0) } else { 1.0 / (1.0 + (-lead / LEAD).exp()) }
}

/// Instead of this: passing, or casting another card, if anything but passing is worth a thought now.
pub(crate) fn plays(g: &Game, d: &Decision, first: &Answer) -> Vec<Answer> {
    let (Kind::Choose { options, .. }, Answer::Choose(first)) = (&d.kind, first) else {
        return vec![];
    };
    // Lands are played as the adviser says.
    let is_land = matches!(options[*first], Choice::PlayLand(_) | Choice::PlayBack(_));
    if is_land || !is_time(g, d.decider) {
        return vec![];
    }
    // The same card again is no other choice.
    let card = |c: &Choice| match c {
        Choice::Pass => Some(String::new()),
        Choice::Cast(o) => Some(g.chars(*o).name.to_string()),
        _ => None,
    };
    let (mut all, mut seen) = (vec![], vec![card(&options[*first])]);
    for (i, c) in options.iter().enumerate() {
        let this = card(c);
        if this.is_some() && !seen.contains(&this) {
            seen.push(this);
            all.push(Answer::Choose(i));
        }
    }
    all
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

pub(crate) fn without_copies(g: &Game, all: &mut Vec<Answer>, most: usize) {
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
pub(crate) fn different(g: &Game, d: &Decision, most: usize) -> Option<Vec<Answer>> {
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
        let (first, tries) = self.candidates(seat);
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

impl Search {
    /// What the player inside would do, and everything that is compared, that first.
    pub fn candidates(&mut self, seat: &Seat) -> (Answer, Vec<Answer>) {
        let d = seat.decision();
        let mut first = self.adviser.decide(seat);
        if matches!(d.kind, Kind::Block(_)) && !self.adviser.is_repeating() {
            let better = double(&seat.sample(self.rng.next_u64()), d, &first);
            if let Some(better) = better {
                self.adviser.correct(d, &better);
                first = better;
            }
        }
        if self.how.answers
            && let Some(saves) = save(&seat.sample(self.rng.next_u64()), d, &first)
        {
            self.adviser.correct(d, &saves);
            first = saves;
        }
        let tries = self.tries(seat, &first);
        (first, tries)
    }
}
