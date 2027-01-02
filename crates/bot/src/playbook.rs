//! The library of how to play: thousands of small rules on top of the heuristic player (`docs/BOT.md`, 24).
//!
//! The heuristic player says what it would do. A rule says how much better or worse something else is in a situation,
//! as a chance of winning: 0.03 is three games in a hundred. Whatever adds up to the most is done, if that is more than
//! `margin`. So an empty library plays exactly like the heuristic player.
//!
//! Rules are either written (by a person or an agent), or grown as trees, in which each leaf is a rule. What they may
//! ask about are facts with names, which [`facts`] works out. They use only what the player may know.

use mtg_engine::{
    Game,
    card::{Ability, Effect, Keyword},
    decision::{Answer, Choice, Decision, Kind, Reason},
    rng::Rng,
    state::{GameResult, Step, Zone},
    types::{CardType, Entity, ObjId, PlayerId},
    view::Chars,
};
use mtg_sim::{
    agent::{Agent, Seat},
    heuristic::Heuristic,
    search::{MonteCarlo, ways},
    worth,
};
use serde_json::{Value, json};
use std::{collections::HashMap, sync::OnceLock};

/// A written rule. All of its conditions have to be true.
struct Rule {
    when: Vec<(usize, Is, f32)>,
    /// The name of the card that is used, or that asks.
    card: Option<String>,
    /// The name of something that is picked.
    target: Option<String>,
    add: f32,
}

#[derive(Clone, Copy)]
enum Is {
    AtLeast,
    AtMost,
    Exactly,
}

/// Goes left if the fact is at most `most`, until there is nothing further down.
struct Tree {
    nodes: Vec<Node>,
}
struct Node {
    fact: usize,
    most: f32,
    /// Below 0: the value with the number `-1 - n`.
    down: [i32; 2],
}

pub struct Playbook {
    rules: Vec<Rule>,
    trees: Vec<(Tree, Vec<f32>)>,
    margin: f32,
}

impl Playbook {
    /// `{"margin": 0.01, "rules": [{"when": [["their_life", "<=", 5]], "card": "Shock", "add": 0.05}], "trees": [...]}`
    pub fn read(text: &str) -> Result<Self, String> {
        let v: Value = serde_json::from_str(text).map_err(|e| e.to_string())?;
        let place = |name: &Value| {
            let name = name.as_str().ok_or("the name of a fact is missing")?;
            (names().iter().position(|n| n == name)).ok_or(format!("there is no fact {name}"))
        };
        let number = |v: &Value| v.as_f64().map(|n| n as f32).ok_or(format!("{v} is no number"));
        let list = |v: &Value| v.as_array().cloned().unwrap_or_default();
        let mut rules = vec![];
        for r in list(&v["rules"]) {
            let mut when = vec![];
            for c in list(&r["when"]) {
                let is = match c[1].as_str() {
                    Some(">=") => Is::AtLeast,
                    Some("<=") => Is::AtMost,
                    Some("=") => Is::Exactly,
                    _ => return Err(format!("{c}: it has to be >=, <=, or =")),
                };
                when.push((place(&c[0])?, is, number(&c[2])?));
            }
            let name = |k: &str| r[k].as_str().map(str::to_string);
            rules.push(Rule {
                when,
                card: name("card"),
                target: name("target"),
                add: number(&r["add"])?,
            });
        }
        let mut trees = vec![];
        for t in list(&v["trees"]) {
            let mut nodes = vec![];
            for n in list(&t["nodes"]) {
                let to = |i: usize| n[i].as_i64().map(|x| x as i32).ok_or("a node goes nowhere");
                nodes.push(Node {
                    fact: place(&n[0])?,
                    most: number(&n[1])?,
                    down: [to(2)?, to(3)?],
                });
            }
            let leaves = list(&t["leaves"]).iter().map(number).collect::<Result<Vec<_>, _>>()?;
            // Always further down, so that it ends.
            let fine = nodes.iter().enumerate().all(|(i, n)| {
                n.down.iter().all(|d| match d {
                    0.. => *d as usize > i && (*d as usize) < nodes.len(),
                    _ => ((-1 - d) as usize) < leaves.len(),
                })
            });
            if !fine || leaves.is_empty() {
                return Err("a tree is broken".into());
            }
            trees.push((Tree { nodes }, leaves));
        }
        let margin = v["margin"].as_f64().unwrap_or(0.01) as f32;
        Ok(Playbook { rules, trees, margin })
    }

    /// How much better this is than what the heuristic player would do.
    fn judge(&self, facts: &[f32], who: &Names) -> f32 {
        let rules = self.rules.iter().filter(|r| {
            r.when.iter().all(|(i, is, n)| match is {
                Is::AtLeast => facts[*i] >= *n,
                Is::AtMost => facts[*i] <= *n,
                Is::Exactly => facts[*i] == *n,
            }) && r.card.as_ref().is_none_or(|c| who.card.as_deref() == Some(c))
                && r.target.as_ref().is_none_or(|t| who.targets.contains(t))
        });
        let written: f32 = rules.map(|r| r.add).sum();
        let grown = self.trees.iter().map(|(t, leaves)| {
            let mut at = if t.nodes.is_empty() { -1 } else { 0 };
            while at >= 0 {
                let n = &t.nodes[at as usize];
                at = n.down[usize::from(facts[n.fact] > n.most)];
            }
            leaves[(-1 - at) as usize]
        });
        written + grown.sum::<f32>()
    }
}

// ---- Facts ----

/// Cards that an answer is about.
#[derive(Default, Clone)]
pub struct Names {
    pub card: Option<String>,
    pub targets: Vec<String>,
}

/// Either works out facts, or only what they are called.
struct Sheet {
    values: Vec<f32>,
    names: Option<Vec<String>>,
    before: &'static str,
}
impl Sheet {
    fn put(&mut self, name: &str, value: impl Into<f64>) {
        if let Some(names) = &mut self.names {
            names.push(format!("{}{name}", self.before));
        }
        self.values.push(value.into() as f32);
    }
    fn is(&mut self, name: &str, value: bool) {
        self.put(name, u8::from(value));
    }
}

/// What all facts are called, in their order.
pub fn names() -> &'static [String] {
    static NAMES: OnceLock<Vec<String>> = OnceLock::new();
    NAMES.get_or_init(|| {
        let mut s = Sheet { values: vec![], names: Some(vec![]), before: "" };
        situation(&mut s, None);
        for before in ["", "usual_"] {
            s.before = before;
            option(&mut s, None);
        }
        s.names.expect("it was asked for")
    })
}

struct Asked<'a> {
    /// A game that fits what the player knows. What they can't know is a guess in it, and must not be used here.
    g: &'a Game,
    me: PlayerId,
    d: &'a Decision,
}

/// What a side has on the battlefield.
#[derive(Default)]
struct Side {
    creatures: f64,
    ready: f64,
    power: f64,
    ready_power: f64,
    fliers: f64,
    flying_power: f64,
    largest: f64,
    toughest: f64,
    best: f64,
    lands: f64,
    open: f64,
    others: f64,
}

fn side(g: &Game, p: PlayerId) -> Side {
    let mut s = Side::default();
    for o in g.controlled_by(p) {
        let (c, tapped) = (g.chars(o), g.object(o).is_some_and(|o| o.tapped));
        if c.is(CardType::Creature) {
            let power = f64::from(c.power.unwrap_or(0).max(0));
            s.creatures += 1.0;
            s.power += power;
            s.largest = s.largest.max(power);
            s.toughest = s.toughest.max(f64::from(c.toughness.unwrap_or(0)));
            s.best = s.best.max(worth::creature(c));
            if !tapped {
                s.ready += 1.0;
                s.ready_power += power;
            }
            if c.has(Keyword::Flying) {
                s.fliers += 1.0;
                s.flying_power += power;
            }
        } else if c.is(CardType::Land) {
            s.lands += 1.0;
            s.open += f64::from(u8::from(!tapped));
        } else {
            s.others += 1.0;
        }
    }
    s
}

fn other(g: &Game, me: PlayerId) -> PlayerId {
    g.players_from(me).find(|p| *p != me).unwrap_or(me)
}

/// About the game, whatever the player does.
fn situation(s: &mut Sheet, a: Option<&Asked>) {
    let sides = a.map(|a| (side(a.g, a.me), side(a.g, other(a.g, a.me)))).unwrap_or_default();
    let step = a.map(|a| a.g.turn().step);
    let mine = a.is_some_and(|a| a.g.is_active(a.me));
    s.put("turn", a.map_or(0, |a| a.g.turn().number));
    s.is("my_turn", mine);
    s.is("first_main", step == Some(Step::PrecombatMain));
    s.is("second_main", step == Some(Step::PostcombatMain));
    s.is("end_step", step == Some(Step::End));
    s.is("in_combat", step.is_some_and(|s| s.is_combat()));
    let top = a.and_then(|a| Some((a.me, a.g.object(*a.g.stack().last()?)?.controller?)));
    s.is("answering", top.is_some_and(|(me, p)| p != me));
    let reason = |r: &[Reason]| a.is_some_and(|a| r.contains(&a.d.reason));
    s.is("acting", reason(&[Reason::Priority]));
    s.is("targeting", reason(&[Reason::Targets]));
    s.is("attacking", a.is_some_and(|a| matches!(a.d.kind, Kind::Attack(_))));
    s.is("blocking", a.is_some_and(|a| matches!(a.d.kind, Kind::Block(_))));
    for (who, side) in [("my", &sides.0), ("their", &sides.1)] {
        let p = a.map(|a| if who == "my" { a.me } else { other(a.g, a.me) });
        let of = |f: &dyn Fn(&Game, PlayerId) -> f64| a.zip(p).map_or(0.0, |(a, p)| f(a.g, p));
        let mut put = |name: &str, x: f64| s.put(&format!("{who}_{name}"), x);
        put("life", of(&|g, p| g.player(p).life.into()));
        put("hand", of(&|g, p| g.player(p).hand.len() as f64));
        put("library", of(&|g, p| g.player(p).library.len() as f64));
        put("graveyard", of(&|g, p| g.player(p).graveyard.len() as f64));
        put("spells_this_turn", of(&|g, p| g.this_turn(p).spells.into()));
        put("creatures", side.creatures);
        put("ready_creatures", side.ready);
        put("power", side.power);
        put("ready_power", side.ready_power);
        put("fliers", side.fliers);
        put("flying_power", side.flying_power);
        put("largest_power", side.largest);
        put("largest_toughness", side.toughest);
        put("best_creature", side.best);
        put("lands", side.lands);
        put("open_mana", side.open);
        put("other_permanents", side.others);
    }
    // Only the player's own hand: the other one is a guess.
    let hand: Vec<&Chars> =
        a.iter().flat_map(|a| a.g.player(a.me).hand.iter().map(|o| a.g.chars(*o))).collect();
    let count = |f: &dyn Fn(&Chars) -> bool| hand.iter().filter(|c| f(c)).count() as f64;
    s.put("lands_in_hand", count(&|c| c.is(CardType::Land)));
    s.put("creatures_in_hand", count(&|c| c.is(CardType::Creature)));
    s.put(
        "affordable_in_hand",
        count(&|c| !c.is(CardType::Land) && f64::from(c.mana_value(0)) <= sides.0.lands),
    );
    s.put("creature_lead", sides.0.creatures - sides.1.creatures);
    s.put("power_lead", sides.0.power - sides.1.power);
    // How many attacks without blocks would end it, for each.
    let life = |p: Option<PlayerId>| a.zip(p).map_or(0.0, |(a, p)| f64::from(a.g.player(p).life));
    let clock =
        |life: f64, power: f64| if power > 0.0 { (life / power).ceil().min(20.0) } else { 20.0 };
    let mine = clock(life(a.map(|a| other(a.g, a.me))), sides.0.power);
    let theirs = clock(life(a.map(|a| a.me)), sides.1.power);
    s.put("my_clock", mine);
    s.put("their_clock", theirs);
    s.put("race", theirs - mine);
}

/// What a card can do, found once for each name.
#[derive(Clone, Default)]
pub(crate) struct Does([f64; TAGS.len()]);
impl Does {
    pub(crate) fn get(&self, tag: &str) -> f64 {
        self.0[TAGS.iter().position(|t| *t == tag).expect("it is one of them")]
    }
}
const TAGS: [&str; 17] = [
    "destroys",
    "deals_damage",
    "damage_amount",
    "draws",
    "discards",
    "counters",
    "boosts",
    "makes_tokens",
    "gains_life",
    "drains_life",
    "searches",
    "mills",
    "makes_mana",
    "moves",
    "fights",
    "taps",
    "puts_counters",
];

/// Worked out once for each name.
pub(crate) fn does(c: &Chars) -> Does {
    KNOWN.with(|k| k.borrow_mut().entry(c.name.to_string()).or_insert_with(|| read_does(c)).clone())
}

fn read_does(c: &Chars) -> Does {
    let mut out = [0.0f64; TAGS.len()];
    let mut set = |tag: &str| {
        out[TAGS.iter().position(|t| *t == tag).expect("it is one of them")] = 1.0;
    };
    let read = |e: &Effect, set: &mut dyn FnMut(&str)| match e {
        Effect::Destroy { .. } => set("destroys"),
        Effect::Damage { .. } => set("deals_damage"),
        Effect::Draw { .. } => set("draws"),
        Effect::Discard { .. } => set("discards"),
        Effect::Counter { .. } | Effect::CounterTo { .. } => set("counters"),
        Effect::Lasting { .. } => set("boosts"),
        Effect::Create { .. } => set("makes_tokens"),
        Effect::GainLife { .. } => set("gains_life"),
        Effect::LoseLife { .. } => set("drains_life"),
        Effect::Search { .. } => set("searches"),
        Effect::Mill { .. } => set("mills"),
        Effect::AddMana(_) | Effect::AddManaTo { .. } | Effect::AddManaOf { .. } => {
            set("makes_mana")
        }
        Effect::Move { .. } => set("moves"),
        Effect::Fight { .. } => set("fights"),
        Effect::Tap { .. } => set("taps"),
        Effect::PutCounters { .. } => set("puts_counters"),
        _ => {}
    };
    for a in &c.abilities {
        match a {
            Ability::Spell(b) => b.all_effects().for_each(|e| read(e, &mut set)),
            Ability::Triggered(t) => t.body.all_effects().for_each(|e| read(e, &mut set)),
            Ability::Activated(t) => t.body.all_effects().for_each(|e| read(e, &mut set)),
            _ => {}
        }
    }
    let damage = c.abilities.iter().filter_map(|a| match a {
        Ability::Spell(b) => Some(b),
        _ => None,
    });
    let amount = damage.flat_map(|b| b.all_effects()).filter_map(|e| match e {
        Effect::Damage { .. } => amount(&serde_json::to_value(e).ok()?),
        _ => None,
    });
    out[2] = amount.fold(0.0, f64::max);
    Does(out)
}

/// The number in "deals 3 damage", if it is a number.
fn amount(v: &Value) -> Option<f64> {
    let found = v.pointer("/Damage/amount")?;
    found.as_f64().or_else(|| found.as_object()?.values().next()?.as_f64())
}

thread_local! {
    static KNOWN: std::cell::RefCell<HashMap<String, Does>> = std::cell::RefCell::default();
}

fn card(s: &mut Sheet, name: &str, c: Option<&Chars>) {
    let tags = c.map(does).unwrap_or_default();
    let mut put = |n: &str, x: f64| s.put(&format!("{name}{n}"), x);
    let is = |t: CardType| f64::from(u8::from(c.is_some_and(|c| c.is(t))));
    let has = |k: Keyword| f64::from(u8::from(c.is_some_and(|c| c.has(k))));
    put("mana_value", c.map_or(0.0, |c| c.mana_value(0).into()));
    put("creature", is(CardType::Creature));
    put("instant", is(CardType::Instant));
    put("sorcery", is(CardType::Sorcery));
    put("artifact", is(CardType::Artifact));
    put("enchantment", is(CardType::Enchantment));
    put("power", c.map_or(0.0, |c| c.power.unwrap_or(0).into()));
    put("toughness", c.map_or(0.0, |c| c.toughness.unwrap_or(0).into()));
    put("flying", has(Keyword::Flying));
    put("flash", has(Keyword::Flash));
    put("deathtouch", has(Keyword::Deathtouch));
    for (tag, x) in TAGS.iter().zip(tags.0) {
        put(tag, x);
    }
}

/// The object that an action is about.
fn object_of(c: &Choice) -> Option<ObjId> {
    match c {
        Choice::Cast(o) | Choice::CastAs { card: o, .. } => Some(*o),
        Choice::Activate { obj, .. } => Some(*obj),
        _ => None,
    }
}

/// About one answer.
fn option(s: &mut Sheet, a: Option<(&Asked, &Answer, f64)>) {
    let choice = a.and_then(|(q, answer, _)| match (&q.d.kind, answer) {
        (Kind::Choose { options, .. }, Answer::Choose(i)) => options.get(*i),
        _ => None,
    });
    s.is("pass", choice == Some(&Choice::Pass));
    s.is("cast", matches!(choice, Some(Choice::Cast(_) | Choice::CastAs { .. })));
    s.is("activate", matches!(choice, Some(Choice::Activate { .. })));
    s.is("yes", matches!(a, Some((_, Answer::YesNo(true), _))));
    s.put("number", a.map_or(0, |a| if let Answer::Number(n) = a.1 { *n } else { 0 }));
    // As far as the heuristic player can tell.
    s.put("looks_worth", a.map_or(0.0, |a| a.2));
    let q = a.map(|a| a.0);
    let object = choice.and_then(object_of).or(q.and_then(|q| q.d.about));
    let c = object.zip(q).filter(|(o, q)| q.g.object(*o).is_some()).map(|(o, q)| q.g.chars(o));
    card(s, "", c);
    picked(s, a.map(|a| (a.0, a.1)));
    attack(s, a.map(|a| (a.0, a.1)));
    block(s, a.map(|a| (a.0, a.1)));
}

fn picked(s: &mut Sheet, a: Option<(&Asked, &Answer)>) {
    let all: &[Entity] = if let Some((_, Answer::Select(v))) = a { v } else { &[] };
    s.put("picks", all.len() as f64);
    let (mut mine, mut theirs, mut me, mut them) = (0.0, 0.0, false, false);
    let (mut worth, mut power, mut toughness, mut mana_value) = (0.0f64, 0.0f64, 0.0f64, 0.0f64);
    let (mut tapped, mut fights) = (false, false);
    for e in all {
        let (q, _) = a.expect("something is picked");
        match e {
            Entity::Player(p) if *p == q.me => me = true,
            Entity::Player(_) => them = true,
            Entity::Object(o) => {
                let Some(obj) = q.g.object(*o) else { continue };
                let c = q.g.chars(*o);
                let own = obj.controller.unwrap_or(obj.owner) == q.me;
                if own {
                    mine += 1.0
                } else {
                    theirs += 1.0
                }
                if obj.zone == Zone::Battlefield {
                    worth = worth.max(worth::permanent(q.g, *o));
                }
                power = power.max(c.power.unwrap_or(0).into());
                toughness = toughness.max(c.toughness.unwrap_or(0).into());
                mana_value = mana_value.max(c.mana_value(0).into());
                tapped |= obj.tapped;
                fights |= q.g.turn().attackers.iter().any(|a| a.obj == *o);
            }
        }
    }
    s.put("picks_mine", mine);
    s.put("picks_theirs", theirs);
    s.is("picks_me", me);
    s.is("picks_them", them);
    s.put("target_worth", worth);
    s.put("target_power", power);
    s.put("target_toughness", toughness);
    s.put("target_mana_value", mana_value);
    s.is("target_tapped", tapped);
    s.is("target_attacks", fights);
}

/// Power, what is left of the toughness, and what it is worth.
fn body(g: &Game, o: ObjId) -> (f64, f64, f64) {
    let c = g.chars(o);
    let damage = g.object(o).map_or(0, |o| o.damage);
    let left = f64::from(c.toughness.unwrap_or(0)) - f64::from(damage);
    (f64::from(c.power.unwrap_or(0).max(0)), left, worth::creature(c))
}

fn attack(s: &mut Sheet, a: Option<(&Asked, &Answer)>) {
    let sent: &[(ObjId, Entity)] = if let Some((_, Answer::Attack(v))) = a { v } else { &[] };
    let (mut power, mut at_risk, mut would_kill, mut free) = (0.0, 0.0, 0.0, 0.0);
    let (mut home, mut home_power, mut blockers, mut strongest) = (0.0, 0.0, 0.0, 0.0f64);
    if let Some((q, Answer::Attack(_))) = a {
        let creature = |o: &ObjId| q.g.chars(*o).is(CardType::Creature);
        let up = |o: &ObjId| q.g.object(*o).is_some_and(|o| !o.tapped);
        let them = other(q.g, q.me);
        let theirs: Vec<_> = q.g.controlled_by(them).filter(creature).collect();
        let ids: Vec<_> = sent.iter().map(|x| x.0).collect();
        let blocks = q.g.possible_blocks(&ids, them);
        blockers = theirs.iter().filter(|o| up(o)).count() as f64;
        for id in &ids {
            let (p, left, worth) = body(q.g, *id);
            power += p;
            let able: Vec<_> = blocks.iter().filter(|b| b.1 == (*id).into()).collect();
            if able.is_empty() {
                free += p;
            }
            let faced: Vec<_> = able.iter().map(|b| body(q.g, b.0)).collect();
            if faced.iter().any(|b| b.0 >= left) {
                at_risk += worth;
            }
            let killed = faced.iter().filter(|b| p >= b.1).map(|b| b.2);
            would_kill += killed.fold(0.0, f64::max);
        }
        for o in q.g.controlled_by(q.me).filter(|o| creature(o) && up(o) && !ids.contains(o)) {
            home += 1.0;
            home_power += body(q.g, o).0;
        }
        strongest = theirs.iter().map(|o| body(q.g, *o).0).fold(0.0, f64::max);
    }
    s.put("attackers", sent.len() as f64);
    s.put("attack_power", power);
    s.put("attack_unblockable", free);
    s.put("attack_at_risk", at_risk);
    s.put("attack_would_kill", would_kill);
    s.put("attack_blockers", blockers);
    s.put("stay_home", home);
    s.put("stay_home_power", home_power);
    s.put("strongest_answer", strongest);
}

fn block(s: &mut Sheet, a: Option<(&Asked, &Answer)>) {
    let (mut through, mut lost, mut killed, mut double, mut left) = (0.0, 0.0, 0.0, 0.0, 0.0);
    let blocks: &[(ObjId, ObjId)] = if let Some((_, Answer::Block(v))) = a { v } else { &[] };
    if let Some((q, Answer::Block(_))) = a {
        for attacker in &q.g.turn().attackers {
            let (p, toughness, worth) = body(q.g, attacker.obj);
            let mine: Vec<_> =
                blocks.iter().filter(|b| b.1 == attacker.obj).map(|b| body(q.g, b.0)).collect();
            if mine.is_empty() {
                through += p;
                continue;
            }
            double += mine.len() as f64 - 1.0;
            if mine.iter().map(|b| b.0).sum::<f64>() >= toughness {
                killed += worth;
            }
            // It can kill as many as it has power for, the best ones first.
            let mut power = p;
            let mut sorted = mine;
            sorted.sort_by(|a, b| b.2.total_cmp(&a.2));
            for b in sorted {
                if power >= b.1 {
                    power -= b.1.max(0.0);
                    lost += b.2;
                }
            }
        }
        left = f64::from(q.g.player(q.me).life) - through;
    }
    s.put("blockers", blocks.len() as f64);
    s.put("block_lets_through", through);
    s.put("block_life_left", left);
    s.put("block_loses", lost);
    s.put("block_kills", killed);
    s.put("block_extra", double);
}

fn who(q: &Asked, a: &Answer) -> Names {
    let name = |o: ObjId| q.g.object(o).map(|_| q.g.chars(o).name.to_string());
    let object = match (&q.d.kind, a) {
        (Kind::Choose { options, .. }, Answer::Choose(i)) => object_of(&options[*i]),
        _ => None,
    };
    let picked: Vec<ObjId> = match a {
        Answer::Select(v) => v.iter().filter_map(|e| e.object()).collect(),
        Answer::Attack(v) => v.iter().map(|x| x.0).collect(),
        Answer::Block(v) => v.iter().map(|x| x.0).collect(),
        _ => vec![],
    };
    Names {
        card: object.or(q.d.about).and_then(name),
        targets: picked.into_iter().filter_map(name).collect(),
    }
}

/// The facts for each answer but the first one, which is that of the heuristic player.
fn facts(q: &Asked, tries: &[Answer], weighed: &[(Answer, f64)]) -> Vec<(Vec<f32>, Names)> {
    let usual = weighed.iter().find(|w| w.0 == tries[0]).map(|w| w.1);
    let looks = |a: &Answer| {
        let this = weighed.iter().find(|w| w.0 == *a).map(|w| w.1);
        this.zip(usual).map_or(0.0, |(a, b)| (a - b).clamp(-50.0, 50.0))
    };
    let mut s = Sheet { values: Vec::with_capacity(names().len()), names: None, before: "" };
    situation(&mut s, Some(q));
    let same = s.values.len();
    option(&mut s, Some((q, &tries[0], 0.0)));
    let first = s.values.split_off(same);
    let each = tries[1..].iter().map(|a| {
        s.values.truncate(same);
        option(&mut s, Some((q, a, looks(a))));
        let mut all = s.values.clone();
        all.extend(&first);
        (all, who(q, a))
    });
    each.collect()
}

/// The facts about each answer after the first, which is the usual one, if the game looks like this.
pub fn facts_about(g: &Game, d: &Decision, tries: &[Answer]) -> Vec<Vec<f32>> {
    let all = facts(&Asked { g, me: d.decider, d }, tries, &[]);
    all.into_iter().map(|x| x.0).collect()
}

// ---- Playing ----

/// How to find out what is better, while playing.
#[derive(Clone, Copy)]
pub struct Look {
    /// Of how many decisions, one in so many.
    pub every: usize,
    /// How many games each answer is played on for.
    pub playouts: u32,
    /// For so many turns, the heuristic player goes on for both sides, and after that it goes by rules of thumb. With 0 of
    /// them, the rules of thumb do everything, which is fast and wrong (`docs/BOT.md`, 24.3).
    pub real: u32,
    /// Only where the library overrules the heuristic player, and only what it does instead.
    pub overruled: bool,
}

/// A decision, and what came of each answer.
#[derive(Clone)]
pub struct Case {
    pub facts: Vec<Vec<f32>>,
    /// For each: how much more often it won than the first one, in the first half of the games and in the second one.
    pub better: Vec<[f32; 2]>,
    /// For people and agents.
    pub text: Value,
}

#[derive(Clone)]
pub struct Player<'a> {
    book: &'a Playbook,
    adviser: Heuristic,
    rng: Rng,
    look: Option<Look>,
    pub cases: Vec<Case>,
}

impl<'a> Player<'a> {
    pub fn new(book: &'a Playbook, seed: u64, look: Option<Look>) -> Self {
        let rng = Rng::new(seed, 3);
        Player { book, adviser: Heuristic::new(seed), rng, look, cases: vec![] }
    }

    fn look_at(&mut self, seat: &Seat, tries: &[Answer], look: Look) -> Vec<[f32; 2]> {
        let playouts = look.playouts;
        let plan = self.adviser.plan();
        let mut sums = vec![[0.0f64; 2]; tries.len()];
        for i in 0..playouts {
            let (world, luck) = (self.rng.next_u64(), self.rng.next_u64());
            let g = seat.sample(world);
            for (n, a) in tries.iter().enumerate() {
                let plan = if n == 0 { &plan[..] } else { &[] };
                let won = if look.real > 0 {
                    play_on(g.clone(), seat.player(), a, look.real, luck)
                } else {
                    MonteCarlo::play_out(g.clone(), seat.player(), a, plan, luck)
                };
                sums[n][(i % 2) as usize] += won;
            }
        }
        let half = f64::from(playouts / 2);
        let better = |s: &[f64; 2]| [0, 1].map(|i| ((s[i] - sums[0][i]) / half) as f32);
        sums[1..].iter().map(better).collect()
    }
}

/// How likely this player is to win if the heuristic player goes on for both for so many turns.
fn play_on(mut g: Game, me: PlayerId, answer: &Answer, turns: u32, luck: u64) -> f64 {
    if g.submit(answer.clone()).is_err() {
        return 0.0;
    }
    let mut both = [0, 1].map(|i| Heuristic::new(Rng::new(luck, i).next_u64()));
    let end = g.turn().number + turns;
    while g.run().is_some() && g.battlefield().len() < 300 && g.turn().number < end {
        let seat = Seat::deciding(&g).expect("a decision is pending");
        let answer = both[seat.player().index()].decide(&seat);
        if g.submit(answer).is_err() {
            break;
        }
    }
    match g.result() {
        Some(GameResult::Win(p)) => f64::from(u8::from(*p == me)),
        Some(_) => 0.5,
        None => MonteCarlo::go_on(g, me, 6u32.saturating_sub(turns), &mut Rng::new(luck, 2)),
    }
}

impl Agent for Player<'_> {
    fn decide(&mut self, seat: &Seat) -> Answer {
        let first = self.adviser.decide(seat);
        let d = seat.decision();
        // What isn't tried out at all is the bulk of all decisions.
        let payment = matches!(d.reason, Reason::ManaAbilities | Reason::SpendMana);
        if payment {
            return first;
        }
        let weighed = self.adviser.weighed().to_vec();
        let mut tries = ways(&mut self.adviser, seat, &first, || self.rng.next_u64());
        // It did nothing, although it had tried something out: that may be wrong too.
        if d.reason == Reason::Priority && tries.len() == 1 && weighed.iter().any(|w| w.0 == first)
        {
            tries.extend(weighed.iter().map(|w| w.0.clone()).filter(|a| *a != first).take(9));
        }
        if tries.len() < 2 {
            return first;
        }
        let g = seat.sample(self.rng.next_u64());
        let q = Asked { g: &g, me: seat.player(), d };
        let all = facts(&q, &tries, &weighed);
        let judged: Vec<f32> = all.iter().map(|(f, who)| self.book.judge(f, who)).collect();
        let mut best = (0, self.book.margin);
        for (i, j) in judged.iter().enumerate() {
            if *j > best.1 {
                best = (i + 1, *j);
            }
        }
        if let Some(look) = self.look
            && (best.0 > 0 || !look.overruled)
            && self.rng.below(look.every) == 0
        {
            let mut all: Vec<Vec<f32>> = all.into_iter().map(|x| x.0).collect();
            let mut judged = judged;
            let mut these = tries.clone();
            if look.overruled {
                these = vec![first, these.swap_remove(best.0)];
                all = vec![all.swap_remove(best.0 - 1)];
                judged = vec![best.1];
            }
            let better = self.look_at(seat, &these, look);
            let text = tell(&q, &these, &judged);
            self.cases.push(Case { facts: all, better, text });
        }
        if best.0 > 0 {
            self.adviser.correct(d, &tries[best.0]);
        }
        tries[best.0].clone()
    }
}

/// The decision in words.
fn tell(q: &Asked, tries: &[Answer], judged: &[f32]) -> Value {
    let g = q.g;
    let name = |o: &ObjId| g.object(*o).map_or("?".into(), |_| g.chars(*o).name.to_string());
    let with = |o: &ObjId| {
        let c = g.chars(*o);
        let tapped = g.object(*o).is_some_and(|o| o.tapped);
        let size = c.power.zip(c.toughness).map_or(String::new(), |(p, t)| format!(" {p}/{t}"));
        format!("{}{size}{}", c.name, if tapped { " (tapped)" } else { "" })
    };
    let entity = |e: &Entity| match e {
        Entity::Player(p) => (if *p == q.me { "me" } else { "them" }).to_string(),
        Entity::Object(o) => name(o),
    };
    let say = |a: &Answer| match (a, &q.d.kind) {
        (Answer::Choose(i), Kind::Choose { options, .. }) => match object_of(&options[*i]) {
            Some(o) => {
                let verb =
                    if matches!(options[*i], Choice::Activate { .. }) { "use" } else { "cast" };
                format!("{verb} {}", name(&o))
            }
            None => format!("{:?}", options[*i]),
        },
        (Answer::Select(v), _) => {
            format!("pick {}", v.iter().map(entity).collect::<Vec<_>>().join(" and "))
        }
        (Answer::Attack(v), _) => {
            format!("attack with {}", v.iter().map(|x| with(&x.0)).collect::<Vec<_>>().join(", "))
        }
        (Answer::Block(v), _) => {
            let each = v.iter().map(|x| format!("{} with {}", with(&x.1), with(&x.0)));
            format!("block {}", each.collect::<Vec<_>>().join(", "))
        }
        _ => format!("{a:?}"),
    };
    let of = |p: PlayerId| {
        let board = g.controlled_by(p).filter(|o| !g.chars(*o).is(CardType::Land));
        let lands = g.controlled_by(p).filter(|o| g.chars(*o).is(CardType::Land));
        json!({
            "life": g.player(p).life,
            "hand": g.player(p).hand.len(),
            "lands": lands.count(),
            "board": board.map(|o| with(&o)).collect::<Vec<_>>(),
        })
    };
    let them = other(g, q.me);
    let stack: Vec<_> = g.stack().iter().map(name).collect();
    let coming: Vec<_> = g.turn().attackers.iter().map(|a| with(&a.obj)).collect();
    json!({
        "turn": g.turn().number,
        "step": format!("{:?}", g.turn().step),
        "my_turn": g.is_active(q.me),
        "asked": format!("{:?}", q.d.reason),
        "about": q.d.about.map(|o| name(&o)),
        "me": of(q.me),
        "my_hand": g.player(q.me).hand.iter().map(name).collect::<Vec<_>>(),
        "them": of(them),
        "stack": stack,
        "attackers": coming,
        "answers": tries.iter().map(say).collect::<Vec<_>>(),
        "judged": judged,
        "cards": tries[1..].iter().map(|a| {
            let n = who(q, a);
            json!([n.card, n.targets])
        }).collect::<Vec<_>>(),
    })
}
