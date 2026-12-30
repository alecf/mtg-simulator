//! Small situations, written down as text, for the solvers and for exams: what there is, which answers are worth
//! telling apart, and what to call them.

use mtg_cards::CardDb;
use mtg_engine::{
    Game, GameBuilder, Placement,
    card::CardDef,
    decision::{Answer, Choice, Decision, Kind, Next, Pick, Reason},
    names::Reference,
    state::{Config, ObjKind, Step, Zone},
    types::{Entity, ObjId, PlayerId},
};
use serde::{Deserialize, Serialize};
use std::{
    collections::HashSet,
    hash::{Hash, Hasher},
    sync::{Arc, LazyLock},
};

/// What one player has. Cards are listed as "2 Forest, Runeclaw Bear (tapped)".
#[derive(Clone, Debug, Default, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Half {
    pub life: i32,
    #[serde(default)]
    pub battlefield: String,
    #[serde(default)]
    pub hand: String,
    /// Top card first. It isn't shuffled.
    #[serde(default)]
    pub library: String,
}

/// A position at the beginning of a step.
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Scene {
    pub turn: u32,
    /// Whose turn it is: 0 or 1.
    pub active: u8,
    pub step: Step,
    pub sides: [Half; 2],
}

/// The cards that the engine's tests have, and those of the library: all that rung 1 needs.
pub fn cards() -> &'static CardDb {
    static CARDS: LazyLock<CardDb> = LazyLock::new(|| {
        let path = concat!(env!("CARGO_MANIFEST_DIR"), "/../../python/mtg_sim/library.ron");
        let text: Arc<str> = std::fs::read_to_string(path).expect("the library").into();
        let mut db = CardDb::fixtures().clone();
        db.add_lines(&text, true, &mut Reference::default());
        db
    });
    &CARDS
}

/// A card of a list, with what is noted about it.
struct Listed {
    card: Arc<CardDef>,
    tapped: bool,
    sick: bool,
}

fn read(list: &str) -> Result<Vec<Listed>, String> {
    let mut all = vec![];
    for entry in list.split(',').map(str::trim).filter(|e| !e.is_empty()) {
        let (what, note) = match entry.strip_suffix(')').and_then(|e| e.split_once(" (")) {
            Some((what, note)) => (what, note),
            None => (entry, ""),
        };
        let (n, name) = match what.split_once(' ').map(|(n, name)| (n.parse(), name)) {
            Some((Ok(n), name)) => (n, name),
            _ => (1, what),
        };
        let card = cards().find(name).ok_or_else(|| format!("no card {name:?}"))?;
        let (mut tapped, mut sick) = (false, false);
        for note in note.split_whitespace() {
            match note {
                "tapped" => tapped = true,
                "sick" => sick = true,
                _ => return Err(format!("{entry:?}: what is {note:?}?")),
            }
        }
        all.extend((0..n).map(|_: u32| Listed { card: card.clone(), tapped, sick }));
    }
    Ok(all)
}

/// The names of the cards in a list, one for each card.
pub fn names(list: &str) -> Result<Vec<Arc<str>>, String> {
    Ok(read(list)?.into_iter().map(|l| l.card.name.clone()).collect())
}

impl Scene {
    /// Up to the first decision. Two scenes that differ only in the cards of a hand, not in how many, give the same
    /// object the same number, so that nobody can tell them apart by that.
    pub fn start(&self, config: Config) -> Result<Game, String> {
        let mut b = GameBuilder::new(config, 2)
            .start_at(PlayerId(self.active), self.step, self.turn)
            .keep_library_order();
        for (i, side) in self.sides.iter().enumerate() {
            let p = PlayerId(i as u8);
            b = b.life(p, side.life);
            b = b.deck(p, read(&side.library)?.into_iter().map(|l| l.card));
            for (zone, list) in [(Zone::Battlefield, &side.battlefield), (Zone::Hand, &side.hand)] {
                for Listed { card, tapped, sick } in read(list)? {
                    b = b.place(Placement { tapped, sick, ..Placement::new(p, zone, card) });
                }
            }
        }
        let mut g = b.build()?;
        g.run();
        Ok(g)
    }
}

/// What comes of an answer, up to the next decision.
pub fn after(g: &Game, a: &Answer) -> Game {
    let mut g = g.clone();
    g.submit(a.clone()).expect("a legal answer");
    g.run();
    g
}

/// Whether nothing holds for single permanents that can't be seen on them.
fn has_no_ties(g: &Game) -> bool {
    let ties = serde_json::to_string(&g.ties()).expect("ties can be written");
    ties.starts_with(r#"{"lasting":[],"delayed":[],"objects":[]"#)
}

/// Hashes eight bytes at a time by multiplying, always in the same way. The usual hasher took most of the time.
#[derive(Default)]
pub struct Digest(u64);

impl Hasher for Digest {
    fn write(&mut self, bytes: &[u8]) {
        for part in bytes.chunks(8) {
            let mut word = [0; 8];
            word[..part.len()].copy_from_slice(part);
            let word = u64::from_le_bytes(word) ^ 0x9e37_79b9_7f4a_7c15;
            let wide = u128::from(self.0.rotate_left(23) ^ word) * 0xa076_1d64_78bd_642f;
            self.0 = (wide as u64) ^ (wide >> 64) as u64 ^ word;
        }
    }
    fn finish(&self) -> u64 {
        self.0
    }
}

pub fn digest(x: impl Hash) -> u64 {
    let mut h = Digest::default();
    x.hash(&mut h);
    h.finish()
}

/// Two permanents with the same look are the same but for their numbers and for what they fight.
fn look(g: &Game, id: ObjId) -> u64 {
    let o = g.object(id).expect("it is there");
    let on_it = |x: &&ObjId| g.object(**x).is_some_and(|x| x.attached == Some(id.into()));
    let marked = o.attached.is_some() || g.battlefield().iter().any(|x| on_it(&x));
    let special = (marked || !matches!(o.kind, ObjKind::Card(_))).then_some(id);
    let sick = o.zone == Zone::Battlefield && g.is_summoning_sick(id);
    let now = (o.tapped, o.damage, &o.counters, sick, o.side, o.flipped, o.doors);
    digest((name(g, id), g.chars(id), o.zone, o.owner, o.controller, now, special))
}

/// Says which objects are interchangeable, so that only one of them has to be tried.
struct Classes<'a> {
    g: &'a Game,
    /// Permanents can be told apart only by their looks. If in doubt, each counts as different.
    plain: bool,
}

impl<'a> Classes<'a> {
    fn new(g: &'a Game, d: &Decision) -> Self {
        // Only for questions that come before anything can wait for or point to a single permanent.
        let free = match d.reason {
            Reason::Priority | Reason::Attackers | Reason::Blockers => g.stack().is_empty(),
            Reason::Targets => g.stack().len() <= 1,
            _ => false,
        };
        Classes { g, plain: free && has_no_ties(g) }
    }
    fn of(&self, id: ObjId) -> u64 {
        let in_hand = self.g.object(id).is_some_and(|o| o.zone == Zone::Hand);
        if in_hand {
            return look(self.g, id);
        }
        if !self.plain { digest(id) } else { digest((look(self.g, id), self.fights(id))) }
    }
    /// What it attacks, and who fights whom with it.
    fn fights(&self, id: ObjId) -> Vec<(u64, Vec<u64>)> {
        let mine = |a: &&mtg_engine::state::Attacker| a.obj == id || a.blockers.contains(&id);
        let mut all: Vec<_> = (self.g.turn().attackers.iter().filter(mine))
            .map(|a| {
                let mut others: Vec<_> = a.blockers.iter().map(|b| look(self.g, *b)).collect();
                others.sort();
                (digest((look(self.g, a.obj), a.target, a.blocked)), others)
            })
            .collect();
        all.sort();
        all
    }
    fn of_entity(&self, e: Entity) -> u64 {
        e.object().map_or_else(|| digest(e), |o| self.of(o))
    }
    /// Answers with the same signature lead to games that differ only in the numbers of objects.
    fn signature(&self, d: &Decision, a: &Answer) -> u64 {
        match (&d.kind, a) {
            (Kind::Choose { options, .. }, Answer::Choose(i)) => match options[*i] {
                Choice::Cast(o) => digest(("cast", self.of(o))),
                Choice::PlayLand(o) => digest(("land", self.of(o))),
                other => digest(other),
            },
            (Kind::Select { ordered: false, .. }, Answer::Select(v)) if v.len() == 1 => {
                self.of_entity(v[0])
            }
            (_, Answer::Attack(v)) => {
                let mut all: Vec<_> = v.iter().map(|(a, e)| (self.of(*a), *e)).collect();
                all.sort();
                digest(all)
            }
            (_, Answer::Block(v)) => {
                let attackers: HashSet<ObjId> = v.iter().map(|(_, a)| *a).collect();
                let one = |a: ObjId| {
                    let by = v.iter().filter(|(_, to)| *to == a).map(|(b, _)| self.of(*b));
                    let mut by: Vec<_> = by.collect();
                    by.sort();
                    (self.of(a), by)
                };
                let mut all: Vec<_> = attackers.into_iter().map(one).collect();
                all.sort();
                digest(all)
            }
            _ => digest(a),
        }
    }
}

/// More answers than this to one question are too many to try.
const MANY: usize = 4096;

/// The answers to the pending question that are worth telling apart, or `None` if there are too many. Of answers that
/// differ only in which of two equal objects they are about, one is enough. Left out: making mana while nothing asks
/// for it, and other ways to pay than the engine advises.
pub fn answers(g: &Game) -> Option<Vec<Answer>> {
    let d = g.decision().expect("a decision is pending");
    if let (Reason::ManaAbilities, Kind::Choose { options, .. }) = (d.reason, &d.kind)
        && let Some(advice) = g.payment_advice()
        && let Some(i) = options.iter().position(|o| *o == advice)
    {
        return Some(vec![Answer::Choose(i)]);
    }
    let (mut all, mut todo) = (vec![], vec![vec![]]);
    while let Some(picks) = todo.pop() {
        if all.len() + todo.len() > MANY {
            return None;
        }
        match d.next(&picks) {
            Next::Done(a) => all.push(a),
            Next::Pick(options) => {
                let worth_it = |i: &usize| !picks.is_empty() || !is_only_mana(g, d, &options[*i]);
                let next = (0..options.len()).filter(worth_it).rev();
                todo.extend(next.map(|i| [&picks[..], &[i]].concat()));
            }
        }
    }
    if all.len() > 1 {
        let classes = Classes::new(g, d);
        let mut seen = HashSet::new();
        all.retain(|a| seen.insert(classes.signature(d, a)));
    }
    Some(all)
}

fn is_only_mana(g: &Game, d: &Decision, p: &Pick) -> bool {
    let Pick::Choose(Choice::Activate { obj, ability }) = p else { return false };
    let mut all = g.chars(*obj).activated();
    d.reason == Reason::Priority && all.any(|(i, a)| i == *ability as usize && a.is_mana_ability())
}

/// Stands for a position with everything open, and is the same for all that go on in the same way. If work is in
/// progress, that includes how things came about. But where nothing is under way, only what is there counts, if
/// `forgetful`: whatever order it was played in, and whichever equal card was used. That would be wrong if a card
/// looked back at what has happened, as none of rung 1 does.
// Who has passed needn't be told: with an empty stack, the active player is asked first, and the other one after a pass.
pub fn key(g: &Game, forgetful: bool) -> u64 {
    let asks =
        |d: &Decision| matches!(d.reason, Reason::Priority | Reason::Attackers | Reason::Blockers);
    let Some(d) = g.decision().filter(|d| forgetful && asks(d)) else { return g.state_hash() };
    if !g.stack().is_empty() || !has_no_ties(g) {
        return g.state_hash();
    }
    let turn = g.turn();
    let mut h = Digest::default();
    (turn.number, turn.active, turn.step, d.reason, d.decider).hash(&mut h);
    let classes = Classes { g, plain: true };
    let mut fights: Vec<_> = turn.attackers.iter().map(|a| classes.fights(a.obj)).collect();
    fights.sort();
    fights.hash(&mut h);
    let sorted = |ids: &[ObjId]| {
        let mut all: Vec<_> = ids.iter().map(|o| look(g, *o)).collect();
        all.sort();
        all
    };
    (sorted(g.battlefield()), sorted(g.exile()), sorted(g.command())).hash(&mut h);
    for (i, p) in g.players().iter().enumerate() {
        let t = g.this_turn(PlayerId(i as u8));
        (p.life, &p.counters, p.lands_played, p.mana.len(), t.spells, t.drawn).hash(&mut h);
        (sorted(&p.hand), sorted(&p.graveyard)).hash(&mut h);
        p.library.iter().for_each(|o| name(g, *o).hash(&mut h));
    }
    h.finish()
}

/// What is printed on a card as its name.
pub fn name(g: &Game, id: ObjId) -> Arc<str> {
    match g.object(id).map(|o| &o.kind) {
        Some(ObjKind::Card(c)) => g.card(*c).def.name.clone(),
        _ => "something".into(),
    }
}

/// An answer in words, from the view of the player who gives it.
pub fn say(g: &Game, a: &Answer) -> String {
    let d = g.decision().expect("a decision is pending");
    let one = |e: &Entity| match e {
        Entity::Player(p) if *p == d.decider => "me".to_string(),
        Entity::Player(_) => "the opponent".to_string(),
        _ => {
            let id = e.object().expect("it is an object");
            let theirs = g.object(id).is_some_and(|o| o.controller.is_some_and(|p| p != d.decider));
            format!("{}{}", if theirs { "their " } else { "" }, name(g, id))
        }
    };
    let list = |v: Vec<String>, none: &str| {
        let mut v = v;
        v.sort();
        if v.is_empty() { none.to_string() } else { v.join(", ") }
    };
    match (a, &d.kind) {
        (Answer::Choose(i), Kind::Choose { options, .. }) => match options[*i] {
            Choice::Pass => "pass".into(),
            Choice::Cast(o) => format!("cast {}", name(g, o)),
            Choice::PlayLand(o) => format!("play {}", name(g, o)),
            other => format!("{other:?}"),
        },
        (Answer::Select(v), _) => {
            format!("choose {}", list(v.iter().map(one).collect(), "nothing"))
        }
        (Answer::Attack(v), _) => {
            let all = v.iter().map(|(a, _)| name(g, *a).to_string()).collect();
            format!("attack: {}", list(all, "nobody"))
        }
        (Answer::Block(v), _) => {
            let all = v.iter().map(|(b, a)| format!("{} blocks {}", name(g, *b), name(g, *a)));
            format!("block: {}", list(all.collect(), "nobody"))
        }
        _ => format!("{a:?}"),
    }
}
