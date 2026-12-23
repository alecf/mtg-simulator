//! Work in progress, as data. `Game::step` advances the top frame; frames push
//! others above themselves and are stepped again when those are finished.

use crate::{
    announce::{Announce, ManaAbility, Pay, What},
    card::{Ability, Keyword},
    decision::{Answer, Choice, Kind, Reason},
    eval::{Paying, Scope},
    event::{Event, EventsFrame, Move, MoveCause, simple_move},
    resolve::Run,
    state::*,
    types::{CardType, CounterKind, Entity, ObjId, POISON, PlayerId, Supertype},
};
use serde::{Deserialize, Serialize};
use std::{collections::BTreeMap, sync::Arc};

#[derive(Clone, Hash, Debug, Serialize, Deserialize)]
pub enum Frame {
    Setup(Setup),
    Mulligan(Mulligan),
    Opening(Opening),
    /// Draw this many cards, one at a time. [CR 121.2]
    Draws {
        player: PlayerId,
        left: u32,
    },
    /// Runs the rest of the turn, then the next, and so on.
    Turn,
    Step(StepStage),
    Priority(Priority),
    /// Triggered abilities up to this one are being put on the stack. Any that
    /// trigger meanwhile wait. [CR 603.3b]
    Triggers(ObjId),
    Announce(Box<Announce>),
    Pay(Box<Pay>),
    ManaAbility(ManaAbility),
    Run(Box<Run>),
    Attack,
    Block,
    CombatDamage(CombatDamage),
    Events(EventsFrame),
    /// Makes these the events most recently committed again.
    Committed(Vec<Event>),
}

#[derive(Clone, Copy, Hash, Debug, Serialize, Deserialize)]
pub enum Setup {
    /// Settle who goes first.
    Start,
    /// This player chooses who goes first.
    Choose(PlayerId),
    Shuffle,
    Draw,
    Mulligan,
    Opening,
    Begin,
}

/// Players taking actions with cards from their opening hands. [CR 103.6]
#[derive(Clone, Hash, Debug, Serialize, Deserialize)]
pub struct Opening {
    left: Vec<PlayerId>,
    /// What has been done with which cards.
    done: Vec<(ObjId, usize)>,
}

#[derive(Clone, Hash, Debug, Serialize, Deserialize)]
pub struct Mulligan {
    /// Players who have not kept, still to declare this round.
    undeclared: Vec<PlayerId>,
    /// Players taking a mulligan this round.
    taking: Vec<PlayerId>,
    stage: MulliganStage,
}

#[derive(Clone, Copy, Hash, Debug, Serialize, Deserialize)]
enum MulliganStage {
    Declare,
    Shuffle,
    Draw,
    /// How many of `taking` have put cards on the bottom.
    Bottom(usize),
}

#[derive(Clone, Copy, Hash, Debug, Serialize, Deserialize)]
pub enum StepStage {
    /// Turn-based actions. [CR 703.3]
    Actions,
    Priority,
    End,
    CleanupDiscard,
    CleanupDamage,
    /// [CR 514.3a]
    CleanupCheck,
}

#[derive(Clone, Hash, Debug, Serialize, Deserialize)]
pub struct Priority {
    holder: PlayerId,
    /// Consecutive passes. [CR 117.4]
    passes: usize,
    ask: bool,
    /// Chosen to stay under the "legend rule". [CR 704.5j]
    kept: Vec<ObjId>,
}

#[derive(Clone, Hash, Debug, Serialize, Deserialize)]
pub struct CombatDamage {
    /// Creatures still to assign damage, last first.
    left: Vec<ObjId>,
    events: Vec<Event>,
}

impl Game {
    /// Advance the top frame.
    pub(crate) fn step(&mut self) {
        match self.frames.pop().expect("a game always has work left") {
            Frame::Setup(s) => self.step_setup(s),
            Frame::Mulligan(f) => self.step_mulligan(f),
            Frame::Opening(f) => self.step_opening(f),
            Frame::Draws { player, left } => {
                if left > 0 {
                    self.frames.push(Frame::Draws { player, left: left - 1 });
                    self.propose(vec![Event::Draw { player }]);
                }
            }
            Frame::Turn => self.step_turn(),
            Frame::Step(s) => self.step_step(s),
            Frame::Priority(f) => self.step_priority(f),
            Frame::Triggers(last) => self.step_triggers(last),
            Frame::Announce(f) => self.step_announce(f),
            Frame::Pay(f) => self.step_pay(f),
            Frame::ManaAbility(f) => self.step_mana_ability(f),
            Frame::Run(f) => self.step_run(f),
            Frame::Attack => self.step_attack(),
            Frame::Block => self.step_block(),
            Frame::CombatDamage(f) => self.step_combat_damage(f),
            Frame::Events(f) => self.step_events(f),
            Frame::Committed(events) => self.committed = events,
        }
    }

    // ---- Starting the game ----

    // [CR 103.1, 103.3, 103.5, 103.8, 101.4e]
    fn step_setup(&mut self, s: Setup) {
        let next = |g: &mut Game, s| g.frames.push(Frame::Setup(s));
        match s {
            Setup::Start => {
                let chooser = match self.config.first {
                    First::Player(p) => {
                        self.turn.active = p;
                        return next(self, Setup::Shuffle);
                    }
                    First::Chooser(p) => p,
                    First::RandomChooser => PlayerId(self.rng.below(self.players.len()) as u8),
                };
                next(self, Setup::Choose(chooser));
            }
            Setup::Choose(chooser) => {
                let players: Vec<_> = self.players_from(chooser).collect();
                if let Some(i) = self.take_choice() {
                    self.turn.active = players[i];
                    return next(self, Setup::Shuffle);
                }
                next(self, Setup::Choose(chooser));
                let options = players.into_iter().map(Choice::Player).collect();
                let kind = Kind::Choose { options, reverses: None };
                self.ask(chooser, Reason::StartingPlayer, kind);
            }
            Setup::Shuffle => {
                self.turn.starting = self.turn.active;
                next(self, Setup::Draw);
                let all =
                    self.apnap().map(|player| Event::Shuffle { player, except: vec![] }).collect();
                self.propose(all);
            }
            Setup::Draw => {
                next(self, Setup::Mulligan);
                self.draw_opening_hands(self.apnap().collect());
            }
            Setup::Mulligan => {
                next(self, Setup::Opening);
                let undeclared = self.apnap().collect();
                let stage = MulliganStage::Declare;
                self.frames.push(Frame::Mulligan(Mulligan { undeclared, taking: vec![], stage }));
            }
            Setup::Opening => {
                next(self, Setup::Begin);
                let left = self.apnap().collect();
                self.frames.push(Frame::Opening(Opening { left, done: vec![] }));
            }
            Setup::Begin => self.frames.push(Frame::Turn),
        }
    }

    /// Each player in turn takes all of these actions they like, in any order.
    // [CR 103.6, 103.6a, 103.6b, 101.4e]
    fn step_opening(&mut self, mut f: Opening) {
        let Some(&p) = f.left.first() else { return };
        let mut options = vec![];
        for &obj in &self.player(p).hand {
            for (_, ability, a) in self.abilities_of(obj) {
                if matches!(a, Ability::OpeningHand(_)) && !f.done.contains(&(obj, ability)) {
                    options.push(Choice::OpeningHand { obj, ability });
                }
            }
        }
        if options.is_empty() {
            f.left.remove(0);
            return self.frames.push(Frame::Opening(f));
        }
        options.push(Choice::Done);
        match self.take_choice().map(|i| options[i]) {
            Some(Choice::OpeningHand { obj, ability }) => {
                f.done.push((obj, ability));
                self.frames.push(Frame::Opening(f));
                if let Ability::OpeningHand(body) = &self.chars(obj).abilities[ability] {
                    let run = Run::unstacked(Scope::new(obj, p), body.clone());
                    self.frames.push(Frame::Run(Box::new(run)));
                }
            }
            Some(_) => {
                f.left.remove(0);
                self.frames.push(Frame::Opening(f));
            }
            None => {
                self.frames.push(Frame::Opening(f));
                self.ask(p, Reason::OpeningHand, Kind::Choose { options, reverses: None });
            }
        }
    }

    fn draw_opening_hands(&mut self, players: Vec<PlayerId>) {
        for player in players.into_iter().rev() {
            self.frames.push(Frame::Draws { player, left: self.config.hand_size });
        }
    }

    /// Cards to put on the bottom after this many mulligans. [CR 103.5, 103.5c]
    fn mulligan_penalty(&self, mulligans: u32) -> u32 {
        if self.players.len() > 2 { mulligans.saturating_sub(1) } else { mulligans }
    }

    // [CR 103.5, 103.5c]
    fn step_mulligan(&mut self, mut f: Mulligan) {
        match f.stage {
            MulliganStage::Declare => {
                if let Some(yes) = self.take_yes() {
                    let p = f.undeclared.remove(0);
                    if yes {
                        f.taking.push(p);
                    }
                }
                // Not once the opening hand would be zero cards.
                let hand = self.config.hand_size;
                f.undeclared
                    .retain(|p| self.mulligan_penalty(self.players[p.index()].mulligans) < hand);
                if let Some(&p) = f.undeclared.first() {
                    self.frames.push(Frame::Mulligan(f));
                    return self.ask(p, Reason::Mulligan, Kind::YesNo);
                }
                if f.taking.is_empty() {
                    return; // Everyone has kept.
                }
                let mut moves = vec![];
                for p in &f.taking {
                    self.players[p.index()].mulligans += 1;
                    let hand = &self.players[p.index()].hand;
                    let back = |o: &ObjId| simple_move(*o, Zone::Library, MoveCause::Mulligan);
                    moves.extend(hand.iter().map(back));
                }
                f.stage = MulliganStage::Shuffle;
                self.frames.push(Frame::Mulligan(f));
                self.propose(moves);
            }
            MulliganStage::Shuffle => {
                let all = f
                    .taking
                    .iter()
                    .map(|p| Event::Shuffle { player: *p, except: vec![] })
                    .collect();
                f.stage = MulliganStage::Draw;
                self.frames.push(Frame::Mulligan(f));
                self.propose(all);
            }
            MulliganStage::Draw => {
                let taking = f.taking.clone();
                f.stage = MulliganStage::Bottom(0);
                self.frames.push(Frame::Mulligan(f));
                self.draw_opening_hands(taking);
            }
            MulliganStage::Bottom(i) => {
                let Some(&player) = f.taking.get(i) else {
                    let undeclared = std::mem::take(&mut f.taking);
                    let stage = MulliganStage::Declare;
                    return self.frames.push(Frame::Mulligan(Mulligan {
                        undeclared,
                        taking: vec![],
                        stage,
                    }));
                };
                if let Some(cards) = self.take_objects() {
                    f.stage = MulliganStage::Bottom(i + 1);
                    self.frames.push(Frame::Mulligan(f));
                    let bottom = |obj| {
                        let m = Move::new(obj, Zone::Library, MoveCause::Mulligan);
                        Event::Move(Move { bottom: true, ..m })
                    };
                    self.propose(cards.into_iter().map(bottom).collect());
                } else {
                    self.frames.push(Frame::Mulligan(f));
                    let p = self.player(player);
                    let n = self.mulligan_penalty(p.mulligans).min(p.hand.len() as u32) as usize;
                    let from = p.hand.iter().map(|o| Entity::Object(*o)).collect();
                    let kind = Kind::Select { from, min: n, max: n, ordered: true };
                    self.ask(player, Reason::MulliganBottom, kind);
                }
            }
        }
    }

    // ---- Turns and steps ----

    // [CR 500.1, 103.8a]
    fn step_turn(&mut self) {
        self.frames.push(Frame::Turn);
        if let Some(step) = self.turn.queue.pop_front() {
            self.frames.push(Frame::Step(StepStage::Actions));
            return self.propose(vec![Event::StepBegins { step }]);
        }
        let first = self.turn.number == 0;
        let player = if first { self.turn.active } else { self.next_player(self.turn.active) };
        self.turn.queue = Step::TURN.into();
        if first && self.players.len() == 2 {
            self.turn.queue.retain(|s| *s != Step::Draw);
        }
        self.propose(vec![Event::TurnBegins { player }]);
    }

    fn step_step(&mut self, stage: StepStage) {
        let active = self.turn.active;
        let step = self.turn.step;
        match stage {
            StepStage::Actions => {
                self.frames.push(Frame::Step(match step {
                    Step::Untap => StepStage::End,
                    Step::Cleanup => StepStage::CleanupDiscard,
                    _ => StepStage::Priority,
                }));
                match step {
                    // [CR 502.3]
                    Step::Untap => {
                        let tapped = self.controlled_by(active).filter(|o| self.obj(*o).tapped);
                        let events = tapped.map(|obj| Event::Untap { obj }).collect();
                        self.propose(events);
                    }
                    // [CR 504.1]
                    Step::Draw => self.propose(vec![Event::Draw { player: active }]),
                    Step::DeclareAttackers => self.frames.push(Frame::Attack),
                    Step::DeclareBlockers => self.frames.push(Frame::Block),
                    Step::CombatDamage => {
                        // The active player's creatures first. [CR 510.1]
                        let a = &self.turn.attackers;
                        let blockers = a.iter().flat_map(|a| a.blockers.iter().copied());
                        let mut left: Vec<_> = a.iter().map(|a| a.obj).chain(blockers).collect();
                        left.reverse();
                        self.frames
                            .push(Frame::CombatDamage(CombatDamage { left, events: vec![] }));
                    }
                    _ => {}
                }
            }
            StepStage::Priority => {
                // [CR 508.8]
                if step == Step::DeclareAttackers && self.turn.attackers.is_empty() {
                    self.turn
                        .queue
                        .retain(|s| !matches!(s, Step::DeclareBlockers | Step::CombatDamage));
                }
                self.frames.push(Frame::Step(StepStage::End));
                self.push_priority();
            }
            // [CR 500.5, 511.3]
            StepStage::End => {
                let mut events: Vec<_> = self
                    .apnap()
                    .filter(|p| !self.player(*p).mana.is_empty())
                    .map(|player| Event::EmptyMana { player })
                    .collect();
                if step == Step::EndCombat {
                    events.push(Event::CombatEnds);
                }
                if !events.is_empty() {
                    self.propose(events);
                }
            }
            // [CR 402.2, 514.1]
            StepStage::CleanupDiscard => {
                let from: Vec<_> =
                    self.player(active).hand.iter().map(|o| Entity::Object(*o)).collect();
                let n = from.len().saturating_sub(7);
                if let Some(cards) = self.take_objects() {
                    self.frames.push(Frame::Step(StepStage::CleanupDamage));
                    let discard = |o| simple_move(o, Zone::Graveyard, MoveCause::Discard);
                    self.propose(cards.into_iter().map(discard).collect());
                } else if n > 0 {
                    self.frames.push(Frame::Step(StepStage::CleanupDiscard));
                    let kind = Kind::Select { from, min: n, max: n, ordered: false };
                    self.ask(active, Reason::HandSize, kind);
                } else {
                    self.frames.push(Frame::Step(StepStage::CleanupDamage));
                }
            }
            // [CR 514.2]
            StepStage::CleanupDamage => {
                self.frames.push(Frame::Step(StepStage::CleanupCheck));
                self.propose(vec![Event::CleanupEffects]);
            }
            // [CR 514.3, 514.3a]
            StepStage::CleanupCheck => {
                self.frames.push(Frame::Step(StepStage::End));
                let due = self.state_based_actions(&[]).map_or(true, |v| !v.is_empty());
                if due || !self.triggered.is_empty() {
                    self.turn.queue.push_front(Step::Cleanup);
                    self.push_priority();
                }
            }
        }
    }

    // ---- Priority ----

    /// After turn-based actions. [CR 117.2c, 117.3a]
    fn push_priority(&mut self) {
        let holder = self.turn.active;
        self.frames.push(Frame::Priority(Priority { holder, passes: 0, ask: false, kept: vec![] }));
    }

    // Spells and abilities resolve, and are announced, in frames above this one, so nobody
    // has priority then. The one that resolves is the last one added.
    // [CR 117.2e, 117.3d, 117.7]
    // [CR 117.3, 117.4, 117.5]
    fn step_priority(&mut self, mut f: Priority) {
        if !f.ask {
            f.kept.extend(self.take_objects().unwrap_or_default());
            let events = match self.state_based_actions(&f.kept) {
                Ok(v) => v,
                Err((p, same)) => {
                    self.frames.push(Frame::Priority(f));
                    let from = same.into_iter().map(Entity::Object).collect();
                    let kind = Kind::Select { from, min: 1, max: 1, ordered: false };
                    return self.ask(p, Reason::LegendRule, kind);
                }
            };
            f.kept.clear();
            self.players.iter_mut().for_each(|p| p.drew_from_empty = false);
            for i in 0..self.battlefield.len() {
                let id = self.battlefield[i];
                if self.obj(id).touched {
                    self.objects.get_mut(id).touched = false;
                }
            }
            f.ask = events.is_empty() && self.triggered.is_empty();
            self.frames.push(Frame::Priority(f));
            if !events.is_empty() {
                self.propose(events);
            } else if let Some(last) = self.triggered.iter().map(|t| t.id).max() {
                self.frames.push(Frame::Triggers(last));
            } else {
                self.check_for_loop();
            }
            return;
        }
        let Some(chosen) = self.chosen.take() else {
            self.show_what_is_open();
            let options = self.actions(f.holder);
            let holder = f.holder;
            self.frames.push(Frame::Priority(f));
            return self.ask(holder, Reason::Priority, Kind::Choose { options, reverses: None });
        };
        let player = f.holder;
        self.answer = None;
        if chosen == Choice::Pass {
            f.passes += 1;
            f.holder = self.next_player(player);
            f.ask = false;
            if f.passes < self.players_from(player).count() {
                return self.frames.push(Frame::Priority(f));
            }
            if let Some(&top) = self.stack.last() {
                self.push_priority(); // [CR 117.3b]
                self.begin_resolving(top);
            }
            return;
        }
        // The state to go back to if the action turns out to be illegal.
        self.frames.push(Frame::Priority(f));
        let what = match chosen {
            Choice::Cast(card) => {
                let s = Scope::new(card, player).paying(Paying::Cast);
                let timing = self.casting_time(&s, self.is_sorcery_time(player));
                Some(What::Cast { card, free: false, timing: timing.unwrap_or_default() })
            }
            Choice::Activate { obj, ability } if !self.is_mana_ability(obj, ability) => {
                Some(What::Activate { source: obj, ability: ability as usize })
            }
            _ => None,
        };
        let special = matches!(chosen, Choice::Ignore { .. }).then(|| self.snapshot());
        let announce = what.map(|w| (w, self.snapshot()));
        // The same player gets priority again. [CR 117.3c]
        *self.frames.last_mut().unwrap() =
            Frame::Priority(Priority { holder: player, passes: 0, ask: false, kept: vec![] });
        match chosen {
            // [CR 116.2a, 305.1]
            Choice::PlayLand(obj) => {
                let m = Move::new(obj, Zone::Battlefield, MoveCause::PlayLand);
                self.propose(vec![Event::Move(m.controlled(player))]);
            }
            // The same player has priority afterward. [CR 116.1, 116.2d, 116.3]
            Choice::Ignore { obj, ability } => {
                let Ability::Cant { unless_paid: Some(cost), .. } =
                    &self.chars(obj).abilities[ability]
                else {
                    unreachable!("it was offered")
                };
                let (cost, scope) = (cost.clone(), Scope::new(obj, player));
                let event = Event::Ignore { player, obj, ability };
                self.frames.push(Frame::Run(Box::new(Run::special(
                    scope.clone(),
                    event,
                    special.expect("just made"),
                ))));
                self.pay(player, &cost, scope);
            }
            Choice::Activate { obj, ability } if announce.is_none() => {
                self.frames.push(Frame::ManaAbility(ManaAbility::new(
                    player,
                    obj,
                    ability,
                    self.decisions,
                )));
            }
            _ => {
                let (what, before) = announce.expect("not offered at priority");
                self.announce(player, what, Some(before));
            }
        }
    }

    /// Something happened just before a player was to act, so look for state-based
    /// actions and triggers again. [CR 117.5]
    pub(crate) fn recheck_priority(&mut self) {
        if let Some(Frame::Priority(f)) = self.frames.last_mut() {
            f.ask = false;
        }
    }

    pub(crate) fn snapshot(&mut self) -> Arc<Game> {
        let log = std::mem::take(&mut self.log); // Not part of the state.
        let before = Arc::new(self.clone());
        self.log = log;
        before
    }

    /// Put abilities that have triggered on the stack, one at a time. [CR 603.3b]
    fn step_triggers(&mut self, last: ObjId) {
        // [CR 603.7b]
        if let Some(i) = self.triggered.iter().position(|t| !t.or.is_empty()) {
            let t = &self.triggered[i];
            let causes: Vec<_> = [&t.cause].into_iter().chain(&t.or).cloned().collect();
            let about = |c: &Cause| {
                let object = c.objects.first().map(|o| Entity::Object(*o));
                object.or(c.player.map(Entity::Player))
            };
            let mut from: Vec<_> = causes.iter().filter_map(about).collect();
            from.sort();
            from.dedup();
            let controller = t.controller;
            self.frames.push(Frame::Triggers(last));
            if let Some(chosen) = self.take_entities() {
                let t = &mut self.triggered[i];
                t.cause = causes.into_iter().find(|c| about(c) == Some(chosen[0])).unwrap();
                t.or.clear();
            } else {
                let kind = Kind::Select { from, min: 1, max: 1, ordered: false };
                self.ask(controller, Reason::WhichEvent, kind);
            }
            return;
        }
        // The active player's go first, so they end up lowest. Those that triggered
        // from other abilities triggering come after all others.
        let turn = |second| {
            let now = |t: &&Pending| t.id <= last && t.second == second;
            self.apnap().find(|p| self.triggered.iter().filter(now).any(|t| t.controller == *p))
        };
        let Some((player, second)) =
            [false, true].into_iter().find_map(|s| turn(s).map(|p| (p, s)))
        else {
            // Those of players who have left the game never do. [CR 800.4d]
            return self.triggered.retain(|t| t.id > last);
        };
        let now = |t: &Pending| t.id <= last && t.second == second && t.controller == player;
        let waiting = self.triggered.iter().enumerate().filter(|(_, t)| now(t));
        let options: Vec<_> = waiting
            .map(|(i, t)| Choice::Trigger { source: t.ability.source, waiting: i })
            .collect();
        self.frames.push(Frame::Triggers(last));
        let i = match self.take_choice() {
            Some(i) => i,
            None if options.len() == 1 => 0,
            None => {
                let kind = Kind::Choose { options, reverses: None };
                return self.ask(player, Reason::TriggerOrder, kind);
            }
        };
        let Choice::Trigger { waiting, .. } = options[i] else { unreachable!() };
        let t = self.triggered.remove(waiting);
        self.announce(player, What::Trigger(Box::new(t)), None);
    }

    /// Whether a player with priority could cast a sorcery. [CR 307.1]
    fn is_sorcery_time(&self, p: PlayerId) -> bool {
        self.turn.step.is_main() && self.turn.active == p && self.stack.is_empty()
    }

    /// What a player with priority may do. [CR 117.1]
    // [CR 117.1b, 117.1d]
    fn actions(&self, p: PlayerId) -> Vec<Choice> {
        let mut out = vec![Choice::Pass];
        let means = self.means(p);
        let cants = self.cants_for(p);
        // [CR 117.1a, 302.1, 306.1, 307.1, 702.8a]
        let sorcery_time = self.is_sorcery_time(p);
        for o in self.playable(p) {
            let c = self.chars(o);
            if c.is(CardType::Land) {
                // [CR 305.1, 305.2, 305.2b, 305.9]
                if sorcery_time && self.player(p).lands_played < self.land_limit(p) {
                    out.push(Choice::PlayLand(o));
                }
            } else if self.could_cast(p, o, sorcery_time, &means, &cants) {
                out.push(Choice::Cast(o));
            }
        }
        out.extend(self.activations(p, sorcery_time, &means, &cants));
        out.extend(self.ignorable(p));
        out.extend(self.instant_mana(p, &means));
        out.extend(means.abilities);
        out
    }

    /// What has to happen now, or first a choice which of several legendary
    /// permanents to keep, unless one is in `kept`.
    // Before anyone receives priority. [CR 117.2d]
    // [CR 119.6, 121.4, 704.3, 704.5a, 704.5b, 704.5c, 704.5f, 704.5g, 704.5i]
    fn state_based_actions(&self, kept: &[ObjId]) -> Result<Vec<Event>, (PlayerId, Vec<ObjId>)> {
        let mut out = vec![];
        for player in self.apnap() {
            let p = self.player(player);
            if self.cant_lose(player) {
                // Nothing happens, so these aren't actions to repeat. [CR 104.3b, 704.3]
            } else if p.life <= 0 {
                out.push(Event::LoseGame { player, reason: LossReason::Life });
            } else if p.drew_from_empty {
                out.push(Event::LoseGame { player, reason: LossReason::EmptyLibrary });
            } else if self.counters_on(player.into(), &POISON) >= 10 {
                // [CR 122.1f, 704.5c]
                out.push(Event::LoseGame { player, reason: LossReason::Poison });
            }
        }
        for &obj in &self.battlefield {
            let c = self.chars(obj);
            // [CR 704.5q, 122.3]
            let counters = &self.obj(obj).counters;
            if counters.len() > 1 {
                let kinds = ["+1/+1", "-1/-1"].map(CounterKind::new);
                let [plus, minus] = [0, 1].map(|i| counters.get(&kinds[i]).copied().unwrap_or(0));
                let count = plus.min(minus);
                if count > 0 {
                    let from = Entity::Object(obj);
                    out.extend(kinds.map(|kind| Event::RemoveCounters { from, kind, count }));
                }
            }
            let to_graveyard = |cause| simple_move(obj, Zone::Graveyard, cause);
            // [CR 122.1e, 306.9, 704.5i]
            if c.is(CardType::Planeswalker) && c.loyalty == Some(0) {
                out.push(to_graveyard(MoveCause::StateBased));
                continue;
            }
            // [CR 303.4c, 303.4d, 704.5m]
            if c.is_aura() {
                let o = self.obj(obj);
                let you = o.controller.expect("it is a permanent");
                if !o.attached.is_some_and(|host| self.can_attach(obj, host, you)) {
                    out.push(to_graveyard(MoveCause::StateBased));
                    continue;
                }
            }
            if !c.is(CardType::Creature) {
                continue;
            }
            let toughness = c.toughness.unwrap_or(0); // [CR 208.5]
            let Object { damage, touched, .. } = *self.obj(obj);
            if toughness <= 0 {
                out.push(to_graveyard(MoveCause::ZeroToughness));
            } else if touched || damage >= toughness as u32 {
                // [CR 702.2b, 704.5g, 704.5h]
                out.push(Event::Destroy { obj });
            }
        }
        // [CR 704.5j]
        let mut legends: BTreeMap<(PlayerId, &str), Vec<ObjId>> = BTreeMap::new();
        for &obj in &self.battlefield {
            let c = self.chars(obj);
            if c.supertypes.contains(Supertype::Legendary) {
                let p = self.obj(obj).controller.expect("it is a permanent");
                legends.entry((p, &c.name)).or_default().push(obj);
            }
        }
        legends.retain(|_, v| v.len() > 1);
        for p in self.apnap() {
            for ((_, _), same) in legends.iter().filter(|(k, _)| k.0 == p) {
                let Some(keep) = same.iter().find(|o| kept.contains(o)) else {
                    return Err((p, same.clone()));
                };
                for &obj in same.iter().filter(|o| *o != keep) {
                    let leaving = |e: &Event| match e {
                        Event::Move(m) => m.obj == obj,
                        Event::Destroy { obj: o } => *o == obj,
                        _ => false,
                    };
                    if !out.iter().any(leaving) {
                        out.push(simple_move(obj, Zone::Graveyard, MoveCause::StateBased));
                    }
                }
            }
        }
        // [CR 111.7, 704.5d, 704.5e]
        let elsewhere = self.players.iter().flat_map(|p| [&p.library, &p.hand, &p.graveyard]);
        for &obj in elsewhere.chain([&self.exile]).flatten() {
            if matches!(self.obj(obj).kind, ObjKind::Copy(_) | ObjKind::Token(_)) {
                out.push(Event::Cease { obj });
            }
        }
        Ok(out)
    }

    // ---- Combat ----

    // [CR 508.1a, 508.1b, 508.1f, 508.1k, 702.3b]
    fn step_attack(&mut self) {
        let active = self.turn.active;
        let Some(answer) = self.answer.take() else {
            let can = |o: &ObjId| {
                self.chars(*o).is(CardType::Creature)
                    && !self.obj(*o).tapped
                    && !self.is_summoning_sick(*o)
                    && !self.chars(*o).has(Keyword::Defender)
            };
            let attackers = self.controlled_by(active).filter(can).collect();
            let defenders = self.apnap().filter(|p| *p != active).collect();
            self.frames.push(Frame::Attack);
            return self.ask(active, Reason::Attackers, Kind::Attack { attackers, defenders });
        };
        let Answer::Attack(attackers) = answer else { unreachable!() };
        if attackers.is_empty() {
            return;
        }
        // [CR 702.20b]
        let taps = attackers.iter().filter(|(o, _)| !self.chars(*o).has(Keyword::Vigilance));
        let taps = taps.map(|(obj, _)| Event::Tap { obj: *obj }).collect();
        self.propose(vec![Event::Attack { attackers }]);
        self.propose(taps); // Happens first.
    }

    // [CR 509.1a, 509.1g, 509.1h]
    fn step_block(&mut self) {
        if let Some(a) = self.answer.take() {
            let Answer::Block(blocks) = a else { unreachable!() };
            return self.propose(vec![Event::Block { blocks }]);
        }
        let defender = self.next_player(self.turn.active);
        let attackers: Vec<_> =
            self.turn.attackers.iter().filter(|a| a.defender == defender).map(|a| a.obj).collect();
        let can = |o: &ObjId| self.chars(*o).is(CardType::Creature) && !self.obj(*o).tapped;
        // [CR 702.9b, 702.17b]
        let has = |o: ObjId, k| self.chars(o).has(k);
        let reaches =
            |b, a| !has(a, Keyword::Flying) || has(b, Keyword::Flying) || has(b, Keyword::Reach);
        let blockable = |b| attackers.iter().copied().filter(|a| reaches(b, *a)).collect();
        let blockers =
            self.controlled_by(defender).filter(can).map(|b| (b, blockable(b))).collect();
        self.frames.push(Frame::Block);
        self.ask(defender, Reason::Blockers, Kind::Block { blockers });
    }

    // [CR 510.1, 510.1a, 510.1b, 510.1c, 510.1d, 510.2]
    fn step_combat_damage(&mut self, mut f: CombatDamage) {
        let Some(&source) = f.left.last() else {
            if !f.events.is_empty() {
                self.propose(f.events);
            }
            return;
        };
        let amount = self.chars(source).power.unwrap_or(0).max(0) as u32;
        let hit = |target, amount| Event::Damage { source, target, amount, combat: true };
        let attack = self.turn.attackers.iter().find(|a| a.obj == source);
        let targets: Vec<ObjId> = match attack {
            Some(a) if a.blocked != Some(true) => {
                if amount > 0 {
                    f.events.push(hit(Entity::Player(a.defender), amount));
                }
                vec![]
            }
            Some(a) => a.blockers.clone(),
            None => {
                let blocked = |a: &&Attacker| a.blockers.contains(&source);
                self.turn.attackers.iter().filter(blocked).map(|a| a.obj).collect()
            }
        };
        if amount > 0 && targets.len() == 1 {
            f.events.push(hit(Entity::Object(targets[0]), amount));
        } else if amount > 0 && targets.len() > 1 {
            let Some(amounts) = self.take_division() else {
                let player = self.obj(source).controller.unwrap();
                self.frames.push(Frame::CombatDamage(f));
                let among = targets.into_iter().map(Entity::Object).collect();
                let kind = Kind::Divide { total: amount, among, min_each: 0 };
                return self.ask(player, Reason::CombatDamage, kind);
            };
            let each = targets.into_iter().zip(amounts).filter(|(_, n)| *n > 0);
            f.events.extend(each.map(|(t, n)| hit(Entity::Object(t), n)));
        }
        f.left.pop();
        self.frames.push(Frame::CombatDamage(f));
    }
}
