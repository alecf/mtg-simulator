//! Work in progress, as data. `Game::step` advances the top frame; frames push
//! others above themselves and are stepped again when those are finished.

use crate::{
    card::{Cost, Effect},
    decision::{Answer, Choice, Kind, Reason},
    event::{DamageTarget, Event, EventsFrame, MoveCause, simple_move},
    state::*,
    types::{CardType, ManaCost, ManaSymbol, ManaType, ObjId, PlayerId},
};
use serde::{Deserialize, Serialize};
use std::sync::Arc;

#[derive(Clone, Hash, Debug, Serialize, Deserialize)]
pub enum Frame {
    Setup(Setup),
    Mulligan(Mulligan),
    /// Draw this many cards, one at a time. [CR 121.2]
    Draws {
        player: PlayerId,
        left: u32,
    },
    /// Runs the rest of the turn, then the next, and so on.
    Turn,
    Step(StepStage),
    Priority(Priority),
    Cast(Cast),
    Pay(Pay),
    ManaAbility {
        player: PlayerId,
        obj: ObjId,
        ability: u32,
        tapped: bool,
    },
    Resolve,
    Attack,
    Block,
    CombatDamage(CombatDamage),
    Events(EventsFrame),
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
    Begin,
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
}

#[derive(Clone, Hash, Debug, Serialize, Deserialize)]
pub struct Cast {
    player: PlayerId,
    card: ObjId,
    spell: Option<ObjId>,
    stage: CastStage,
    /// The game just before the casting was proposed. [CR 734.1]
    before: Arc<Game>,
}

/// The lettered steps of CR 601.2 that do something so far.
#[derive(Clone, Copy, Hash, Debug, Serialize, Deserialize)]
enum CastStage {
    Propose,
    Cost,
    Paid,
}

#[derive(Clone, Hash, Debug, Serialize, Deserialize)]
pub struct Pay {
    player: PlayerId,
    /// Colored and colorless parts, then generic ones as `None`.
    cost: Vec<Option<ManaType>>,
    /// Mana picked for the first parts of `cost`; `None` during the window for
    /// mana abilities.
    chosen: Option<Vec<Mana>>,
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
            Frame::Draws { player, left } => {
                if left > 0 {
                    self.frames.push(Frame::Draws { player, left: left - 1 });
                    self.propose(vec![Event::Draw { player }]);
                }
            }
            Frame::Turn => self.step_turn(),
            Frame::Step(s) => self.step_step(s),
            Frame::Priority(f) => self.step_priority(f),
            Frame::Cast(f) => self.step_cast(f),
            Frame::Pay(f) => self.step_pay(f),
            Frame::ManaAbility { player, obj, ability, tapped } => {
                self.step_mana_ability(player, obj, ability, tapped);
            }
            Frame::Resolve => self.step_resolve(),
            Frame::Attack => self.step_attack(),
            Frame::Block => self.step_block(),
            Frame::CombatDamage(f) => self.step_combat_damage(f),
            Frame::Events(f) => self.step_events(f),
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
                let all = self.apnap().map(|player| Event::Shuffle { player }).collect();
                self.propose(all);
            }
            Setup::Draw => {
                next(self, Setup::Mulligan);
                self.draw_opening_hands(self.apnap().collect());
            }
            Setup::Mulligan => {
                next(self, Setup::Begin);
                let undeclared = self.apnap().collect();
                let stage = MulliganStage::Declare;
                self.frames.push(Frame::Mulligan(Mulligan { undeclared, taking: vec![], stage }));
            }
            Setup::Begin => self.frames.push(Frame::Turn),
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
                let all = f.taking.iter().map(|p| Event::Shuffle { player: *p }).collect();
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
                    let bottom = |obj| Event::Move {
                        obj,
                        to: Zone::Library,
                        bottom: true,
                        controller: None,
                        cause: MoveCause::Mulligan,
                        became: None,
                    };
                    self.propose(cards.into_iter().map(bottom).collect());
                } else {
                    self.frames.push(Frame::Mulligan(f));
                    let p = self.player(player);
                    let n = self.mulligan_penalty(p.mulligans).min(p.hand.len() as u32) as usize;
                    let from = p.hand.clone();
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
                let from = self.player(active).hand.clone();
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
                if !self.state_based_actions().is_empty() {
                    self.turn.queue.push_front(Step::Cleanup);
                    self.push_priority();
                }
            }
        }
    }

    // ---- Priority ----

    fn push_priority(&mut self) {
        let holder = self.turn.active;
        self.frames.push(Frame::Priority(Priority { holder, passes: 0, ask: false }));
    }

    // [CR 117.3, 117.4, 117.5]
    fn step_priority(&mut self, mut f: Priority) {
        if !f.ask {
            let events = self.state_based_actions();
            self.players.iter_mut().for_each(|p| p.drew_from_empty = false);
            f.ask = events.is_empty();
            self.frames.push(Frame::Priority(f));
            if !events.is_empty() {
                self.propose(events);
            }
            return;
        }
        let options = self.actions(f.holder);
        let Some(i) = self.take_choice() else {
            let holder = f.holder;
            self.frames.push(Frame::Priority(f));
            return self.ask(holder, Reason::Priority, Kind::Choose { options, reverses: None });
        };
        let player = f.holder;
        if options[i] == Choice::Pass {
            f.passes += 1;
            f.holder = self.next_player(player);
            f.ask = false;
            if f.passes < self.players_from(player).count() {
                return self.frames.push(Frame::Priority(f));
            }
            if !self.stack.is_empty() {
                self.push_priority(); // [CR 117.3b]
                self.frames.push(Frame::Resolve);
            }
            return;
        }
        self.frames.push(Frame::Priority(f));
        let before = matches!(options[i], Choice::Cast(_)).then(|| {
            let log = std::mem::take(&mut self.log); // Not part of the state.
            let before = Arc::new(self.clone());
            self.log = log;
            before
        });
        // The same player gets priority again. [CR 117.3c]
        *self.frames.last_mut().unwrap() =
            Frame::Priority(Priority { holder: player, passes: 0, ask: false });
        match options[i] {
            // [CR 116.2a, 305.1]
            Choice::PlayLand(obj) => self.propose(vec![Event::Move {
                obj,
                to: Zone::Battlefield,
                bottom: false,
                controller: Some(player),
                cause: MoveCause::PlayLand,
                became: None,
            }]),
            Choice::Cast(card) => self.frames.push(Frame::Cast(Cast {
                player,
                card,
                spell: None,
                stage: CastStage::Propose,
                before: before.unwrap(),
            })),
            Choice::Activate { obj, ability } => {
                self.frames.push(Frame::ManaAbility { player, obj, ability, tapped: false });
            }
            _ => unreachable!("not offered at priority"),
        }
    }

    /// What a player with priority may do. [CR 117.1]
    fn actions(&self, p: PlayerId) -> Vec<Choice> {
        let mut out = vec![Choice::Pass];
        // [CR 117.1a, 305.1, 302.1]
        if self.turn.step.is_main() && self.turn.active == p && self.stack.is_empty() {
            for &o in &self.player(p).hand {
                let c = self.chars(o);
                if c.is(CardType::Land) {
                    // [CR 305.2, 305.2b, 305.9]
                    if self.player(p).lands_played < 1 {
                        out.push(Choice::PlayLand(o));
                    }
                } else if let Some(cost) = c.mana_cost.as_ref().and_then(cost_parts)
                    && self.could_pay(p, &cost)
                {
                    out.push(Choice::Cast(o));
                }
            }
        }
        out.extend(self.mana_abilities(p));
        out
    }

    // [CR 704.3, 704.5a, 704.5b, 704.5f, 704.5g]
    fn state_based_actions(&self) -> Vec<Event> {
        let mut out = vec![];
        for player in self.apnap() {
            let p = self.player(player);
            if p.life <= 0 {
                out.push(Event::LoseGame { player, reason: LossReason::Life });
            } else if p.drew_from_empty {
                out.push(Event::LoseGame { player, reason: LossReason::EmptyLibrary });
            }
        }
        for &obj in &self.battlefield {
            let c = self.chars(obj);
            if !c.is(CardType::Creature) {
                continue;
            }
            let toughness = c.toughness.unwrap_or(0); // [CR 208.5]
            let damage = self.obj(obj).damage;
            if toughness <= 0 {
                out.push(simple_move(obj, Zone::Graveyard, MoveCause::ZeroToughness));
            } else if damage >= toughness as u32 {
                out.push(Event::Destroy { obj });
            }
        }
        out
    }

    // ---- Mana, casting, and resolving ----

    /// Mana abilities `p` can activate now. [CR 605.3a, 602.5a, 107.5]
    fn mana_abilities(&self, p: PlayerId) -> Vec<Choice> {
        let mut out = vec![];
        for obj in self.controlled_by(p) {
            for (i, a) in self.chars(obj).activated() {
                let sick = self.chars(obj).is(CardType::Creature) && self.is_summoning_sick(obj);
                let payable = a.cost.iter().all(|c| match c {
                    Cost::Tap => !self.obj(obj).tapped && !sick,
                    Cost::Mana(_) => false, // Not supported yet.
                });
                if payable && a.is_mana_ability() {
                    out.push(Choice::Activate { obj, ability: i as u32 });
                }
            }
        }
        out
    }

    // [CR 605.3b, 305.6, 106.4]
    fn step_mana_ability(&mut self, player: PlayerId, obj: ObjId, ability: u32, tapped: bool) {
        if !tapped {
            self.frames.push(Frame::ManaAbility { player, obj, ability, tapped: true });
            return self.propose(vec![Event::Tap { obj }]);
        }
        let chars = self.chars(obj);
        let (_, a) = chars.activated().find(|(i, _)| *i == ability as usize).unwrap();
        let mana = a.effects.iter().flat_map(|Effect::AddMana(v)| v);
        let mana = mana.map(|kind| Mana { kind: *kind, source: obj }).collect();
        self.propose(vec![Event::AddMana { player, mana }]);
    }

    /// Whether the player could pay with the mana they have and can make. Used to
    /// decide what to offer, so it must never wrongly say no.
    fn could_pay(&self, p: PlayerId, cost: &[Option<ManaType>]) -> bool {
        // Each source is one mana that can be any one of these types.
        let mut sources: Vec<Vec<ManaType>> =
            self.player(p).mana.iter().map(|m| vec![m.kind]).collect();
        let mut last = None;
        for c in self.mana_abilities(p) {
            let Choice::Activate { obj, ability } = c else { continue };
            let chars = self.chars(obj);
            let (_, a) = chars.activated().find(|(i, _)| *i == ability as usize).unwrap();
            let makes: Vec<ManaType> =
                a.effects.iter().flat_map(|Effect::AddMana(v)| v).copied().collect();
            if makes.len() != 1 {
                return true; // Too complicated for this estimate.
            }
            // Abilities of one permanent that all need {T} are alternatives.
            if last == Some(obj) {
                sources.last_mut().unwrap().extend(makes);
            } else {
                sources.push(makes);
            }
            last = Some(obj);
        }
        covers(cost, &sources)
    }

    // [CR 601.2a, 601.2f, 601.2g, 601.2h, 601.2i]
    fn step_cast(&mut self, mut f: Cast) {
        match f.stage {
            CastStage::Propose => {
                let event = Event::Move {
                    obj: f.card,
                    to: Zone::Stack,
                    bottom: false,
                    controller: Some(f.player),
                    cause: MoveCause::Cast,
                    became: None,
                };
                f.stage = CastStage::Cost;
                self.frames.push(Frame::Cast(f));
                self.propose(vec![event]);
            }
            CastStage::Cost => {
                f.spell = moved(&self.committed);
                f.stage = CastStage::Paid;
                let spell = f.spell.expect("the card was moved to the stack");
                let cost = self.chars(spell).mana_cost.as_ref().and_then(cost_parts);
                let cost = cost.expect("only spells with a supported cost are offered");
                let player = f.player;
                self.frames.push(Frame::Cast(f));
                self.frames.push(Frame::Pay(Pay { player, cost, chosen: None }));
            }
            CastStage::Paid => {
                if self.paid {
                    return self.propose(vec![Event::SpellCast { spell: f.spell.unwrap() }]);
                }
                // Everything is undone, except that it took decisions. Random numbers
                // are not reused, and `sample` may have changed the cards. [CR 734.1]
                *self = Game {
                    log: std::mem::take(&mut self.log),
                    decisions: self.decisions,
                    cards: self.cards.clone(),
                    rng: self.rng.clone(),
                    shufflers: std::mem::take(&mut self.shufflers),
                    ..Arc::unwrap_or_clone(f.before)
                };
            }
        }
    }

    // [CR 601.2g, 601.2h, 118.3a, 118.3c]
    fn step_pay(&mut self, mut f: Pay) {
        let player = f.player;
        let Some(chosen) = &mut f.chosen else {
            let mut options = self.mana_abilities(player);
            options.push(Choice::Pay);
            let pool: Vec<_> = self.player(player).mana.iter().map(|m| vec![m.kind]).collect();
            let enough = covers(&f.cost, &pool);
            match self.take_choice().map(|i| options[i]) {
                None => {
                    let reverses = (!enough).then_some(options.len() - 1);
                    self.frames.push(Frame::Pay(f));
                    self.ask(player, Reason::ManaAbilities, Kind::Choose { options, reverses });
                }
                Some(Choice::Activate { obj, ability }) => {
                    self.frames.push(Frame::Pay(f));
                    self.frames.push(Frame::ManaAbility { player, obj, ability, tapped: false });
                }
                Some(_) if enough => {
                    f.chosen = Some(vec![]);
                    self.frames.push(Frame::Pay(f));
                }
                Some(_) => self.paid = false,
            }
            return;
        };
        // One option per type of mana left; mana of one type is interchangeable.
        let mut left = self.player(player).mana.clone();
        for m in chosen.iter() {
            left.remove(left.iter().position(|x| x == m).unwrap());
        }
        let Some(part) = f.cost.get(chosen.len()) else {
            let mana = std::mem::take(chosen);
            self.paid = true;
            if !mana.is_empty() {
                self.propose(vec![Event::SpendMana { player, mana }]);
            }
            return;
        };
        left.retain(|m| part.is_none_or(|t| t == m.kind));
        left.sort();
        left.dedup_by_key(|m| m.kind);
        if let Some(i) = self.take_choice() {
            chosen.push(left[i]);
            self.frames.push(Frame::Pay(f));
        } else {
            self.frames.push(Frame::Pay(f));
            let options = left.into_iter().map(Choice::Spend).collect();
            self.ask(player, Reason::SpendMana, Kind::Choose { options, reverses: None });
        }
    }

    // [CR 608.1, 608.3a]
    fn step_resolve(&mut self) {
        let obj = *self.stack.last().expect("something to resolve");
        let controller = self.obj(obj).controller;
        self.propose(vec![Event::Move {
            obj,
            to: Zone::Battlefield,
            bottom: false,
            controller,
            cause: MoveCause::Resolve,
            became: None,
        }]);
    }

    // ---- Combat ----

    // [CR 508.1a, 508.1b, 508.1f, 508.1k]
    fn step_attack(&mut self) {
        let active = self.turn.active;
        let Some(answer) = self.answer.take() else {
            let can = |o: &ObjId| {
                self.chars(*o).is(CardType::Creature)
                    && !self.obj(*o).tapped
                    && !self.is_summoning_sick(*o)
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
        let taps = attackers.iter().map(|(obj, _)| Event::Tap { obj: *obj }).collect();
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
        let blockers =
            self.controlled_by(defender).filter(can).map(|b| (b, attackers.clone())).collect();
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
                    f.events.push(hit(DamageTarget::Player(a.defender), amount));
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
            f.events.push(hit(DamageTarget::Object(targets[0]), amount));
        } else if amount > 0 && targets.len() > 1 {
            let Some(answer) = self.answer.take() else {
                let player = self.obj(source).controller.unwrap();
                self.frames.push(Frame::CombatDamage(f));
                let kind = Kind::Divide { total: amount, among: targets };
                return self.ask(player, Reason::CombatDamage, kind);
            };
            let Answer::Divide(amounts) = answer else { unreachable!() };
            let each = targets.into_iter().zip(amounts).filter(|(_, n)| *n > 0);
            f.events.extend(each.map(|(t, n)| hit(DamageTarget::Object(t), n)));
        }
        f.left.pop();
        self.frames.push(Frame::CombatDamage(f));
    }
}

/// The new object made by the first move in a committed batch.
fn moved(events: &[Event]) -> Option<ObjId> {
    events.iter().find_map(|e| if let Event::Move { became, .. } = e { *became } else { None })
}

/// One entry per mana to pay, generic last; `None` if a symbol is unsupported.
fn cost_parts(cost: &ManaCost) -> Option<Vec<Option<ManaType>>> {
    let mut parts = vec![];
    for s in &cost.0 {
        match *s {
            ManaSymbol::Generic(n) => parts.extend((0..n).map(|_| None)),
            ManaSymbol::Colored(c) => parts.push(Some(c.into())),
            ManaSymbol::Colorless => parts.push(Some(ManaType::Colorless)),
            _ => return None,
        }
    }
    parts.sort_by_key(|p| p.is_none());
    Some(parts)
}

/// Whether distinct sources can cover every part of the cost. A source is one
/// mana that may be any of several types. (Bipartite matching.) [CR 107.4a, 107.4b]
fn covers(cost: &[Option<ManaType>], sources: &[Vec<ManaType>]) -> bool {
    fn assign(
        part: usize,
        typed: &[ManaType],
        sources: &[Vec<ManaType>],
        used: &mut [Option<usize>],
        seen: &mut [bool],
    ) -> bool {
        for s in 0..sources.len() {
            if !seen[s] && sources[s].contains(&typed[part]) {
                seen[s] = true;
                if used[s].is_none_or(|other| assign(other, typed, sources, used, seen)) {
                    used[s] = Some(part);
                    return true;
                }
            }
        }
        false
    }
    if cost.len() > sources.len() {
        return false;
    }
    let typed: Vec<ManaType> = cost.iter().flatten().copied().collect();
    let mut used = vec![None; sources.len()];
    (0..typed.len()).all(|p| assign(p, &typed, sources, &mut used, &mut vec![false; sources.len()]))
}

#[cfg(test)]
mod tests {
    use super::*;
    use ManaType::*;

    // [CR 107.4a, 107.4b]
    #[test]
    fn covering_a_cost() {
        let cost = |s: &str| cost_parts(&s.parse().unwrap()).unwrap();
        let dual = vec![Green, White];
        let g = vec![Green];
        assert!(covers(&cost("{0}"), &[]));
        assert!(covers(&cost("{1}{G}"), &[vec![Red], g.clone()]));
        assert!(!covers(&cost("{G}{G}"), &[vec![Red], g.clone()]));
        assert!(!covers(&cost("{1}{G}"), std::slice::from_ref(&g)));
        // The dual land has to move from green to white.
        assert!(covers(&cost("{G}{W}"), &[dual.clone(), g.clone()]));
        assert!(!covers(&cost("{W}{W}"), &[dual, g]));
        assert!(!covers(&cost("{C}"), &[vec![White]]), "colored mana can't pay {{C}}");
        assert!(covers(&cost("{1}"), &[vec![Colorless]]));
    }
}
