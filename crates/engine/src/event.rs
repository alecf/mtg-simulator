//! Events: the only way the game state changes. See docs/ARCHITECTURE.md §4.

use crate::{
    decision::Reason,
    frame::Frame,
    state::*,
    types::{CardType, Entity, ObjId, PlayerId},
};
use serde::{Deserialize, Serialize};
use std::sync::Arc;

#[derive(Clone, Copy, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
pub enum MoveCause {
    Draw,
    Cast,
    PlayLand,
    Resolve,
    /// [CR 704.5f]
    ZeroToughness,
    Destroy,
    Discard,
    /// [CR 701.21]
    Sacrifice,
    /// [CR 701.6]
    Countered,
    /// An instant or sorcery is done, or had no legal targets. [CR 608.2n, 608.2b]
    Done,
    Effect,
    Mulligan,
}

#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
pub enum Event {
    TurnBegins {
        player: PlayerId,
    },
    StepBegins {
        step: Step,
    },
    /// Puts an object into another zone as a new object. [CR 400.7]
    Move {
        obj: ObjId,
        to: Zone,
        /// For a library: the bottom instead of the top.
        bottom: bool,
        /// Who will control it, for the stack and the battlefield.
        controller: Option<PlayerId>,
        cause: MoveCause,
        /// The new object. Filled in when the event is committed.
        became: Option<ObjId>,
    },
    Shuffle {
        player: PlayerId,
    },
    /// Contains the move of a card, or the failure to. [CR 121.1]
    Draw {
        player: PlayerId,
    },
    DrawFromEmpty {
        player: PlayerId,
    },
    Tap {
        obj: ObjId,
    },
    Untap {
        obj: ObjId,
    },
    AddMana {
        player: PlayerId,
        mana: Vec<Mana>,
    },
    SpendMana {
        player: PlayerId,
        mana: Vec<Mana>,
    },
    EmptyMana {
        player: PlayerId,
    },
    /// Contains its results. [CR 120.3]
    Damage {
        source: ObjId,
        target: Entity,
        amount: u32,
        combat: bool,
    },
    LoseLife {
        player: PlayerId,
        amount: u32,
    },
    GainLife {
        player: PlayerId,
        amount: u32,
    },
    /// Contains what happens to the spell or ability. [CR 701.6a]
    Counter {
        obj: ObjId,
    },
    /// Put an ability or a copy on the stack. [CR 602.2a, 603.3, 707.10]
    PutOnStack {
        kind: ObjKind,
        controller: PlayerId,
        announced: Arc<Announced>,
        /// The new object. Filled in when the event is committed.
        became: Option<ObjId>,
    },
    /// Record what was announced for a spell or ability. [CR 601.2b, 601.2c]
    Announce {
        obj: ObjId,
        announced: Arc<Announced>,
    },
    /// An ability, or a copy outside the stack, ceases to exist. [CR 608.2n, 704.5e]
    Cease {
        obj: ObjId,
    },
    /// Counts an activation towards "only once each turn". [CR 602.5b]
    Used {
        obj: ObjId,
        ability: usize,
    },
    CreateDelayed(Box<Delayed>),
    MarkDamage {
        obj: ObjId,
        amount: u32,
    },
    /// Contains the move to the graveyard. [CR 701.8]
    Destroy {
        obj: ObjId,
    },
    /// The cleanup step's simultaneous actions. [CR 514.2]
    CleanupEffects,
    LoseGame {
        player: PlayerId,
        reason: LossReason,
    },
    Attack {
        attackers: Vec<(ObjId, PlayerId)>,
    },
    /// Pairs of blocker and attacker; settles which attackers are blocked.
    Block {
        blocks: Vec<(ObjId, ObjId)>,
    },
    CombatEnds,
    SpellCast {
        spell: ObjId,
    },
}

/// Simultaneous events on their way to being committed.
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
pub struct EventsFrame {
    events: Vec<Event>,
    /// Owners whose graveyard order is still to be settled. [CR 404.3]
    order: Option<Vec<PlayerId>>,
}

impl EventsFrame {
    pub fn new(events: Vec<Event>) -> Self {
        EventsFrame { events, order: None }
    }
}

impl Game {
    /// Queue simultaneous events. They have happened when the caller's frame is
    /// next stepped, and `self.committed` then holds what actually occurred.
    pub(crate) fn propose(&mut self, events: Vec<Event>) {
        self.frames.push(Frame::Events(EventsFrame::new(events)));
    }

    pub(crate) fn step_events(&mut self, mut f: EventsFrame) {
        if f.order.is_none() {
            f.events = f.events.into_iter().flat_map(|e| self.lower(e)).collect();
            let shared = |p: &PlayerId| to_graveyard(self, &f.events, *p).len() > 1;
            f.order = Some(if self.config.ask_graveyard_order {
                let mut v: Vec<_> = self.apnap().filter(shared).collect();
                v.reverse();
                v
            } else {
                vec![]
            });
        }
        let order = f.order.as_mut().unwrap();
        if let Some(&owner) = order.last() {
            let together = to_graveyard(self, &f.events, owner);
            let Some(chosen) = self.take_objects() else {
                self.frames.push(Frame::Events(f));
                self.ask_order(owner, Reason::GraveyardOrder, &together);
                return;
            };
            order.pop();
            // Moves are carried out in list order, so sort this owner's moves.
            let rank = |e: &Event| match e {
                Event::Move { obj, .. } => chosen.iter().position(|c| c == obj),
                _ => None,
            };
            let mut sorted: Vec<Event> =
                f.events.iter().filter(|e| rank(e).is_some()).cloned().collect();
            sorted.sort_by_key(|e| rank(e));
            let mut sorted = sorted.into_iter();
            for e in f.events.iter_mut().filter(|e| rank(e).is_some()) {
                *e = sorted.next().unwrap();
            }
            self.frames.push(Frame::Events(f));
            return;
        }
        self.commit(f.events);
    }

    /// Replace an event by itself and the events it contains.
    fn lower(&self, e: Event) -> Vec<Event> {
        match e {
            Event::Draw { player } => match self.player(player).library.last() {
                Some(&obj) => vec![e, simple_move(obj, Zone::Hand, MoveCause::Draw)],
                None => vec![Event::DrawFromEmpty { player }],
            },
            Event::Destroy { obj } => {
                vec![e, simple_move(obj, Zone::Graveyard, MoveCause::Destroy)]
            }
            // [CR 120.3a, 120.3e, 120.8]
            Event::Damage { amount: 0, .. } => vec![],
            Event::Damage { target: Entity::Player(player), amount, .. } => {
                vec![e, Event::LoseLife { player, amount }]
            }
            Event::Damage { target: Entity::Object(obj), amount, .. } => {
                // [CR 120.1a]
                let hit =
                    self.obj(obj).departed.is_none() && self.chars(obj).is(CardType::Creature);
                if hit { vec![e, Event::MarkDamage { obj, amount }] } else { vec![] }
            }
            Event::Counter { obj } if matches!(self.obj(obj).kind, ObjKind::Ability(_)) => {
                vec![e, Event::Cease { obj }]
            }
            Event::Counter { obj } => {
                vec![e, simple_move(obj, Zone::Graveyard, MoveCause::Countered)]
            }
            other => vec![other],
        }
    }

    /// Carry out a batch. Nothing else modifies the state of the game proper.
    pub(crate) fn commit(&mut self, mut events: Vec<Event>) {
        self.clock += 1;
        let before = self.trigger_sources();
        for e in &mut events {
            self.apply(e);
        }
        self.notice_triggers(&events, &before);
        if self.config.record_log && !events.is_empty() {
            self.log.push(LogEntry::Events(events.clone()));
        }
        self.committed = events;
        self.check_game_over();
    }

    fn apply(&mut self, e: &mut Event) {
        let now = self.clock;
        match e {
            Event::TurnBegins { player } => {
                // Forget last-known information that nothing can refer to.
                let keep = self.remembered();
                self.objects.retain(|o| o.departed.is_none() || keep.contains(&o.id));
                let used: Vec<_> =
                    self.objects.iter().filter(|o| !o.used.is_empty()).map(|o| o.id).collect();
                for o in used {
                    self.objects.get_mut(o).used.clear();
                }
                self.turn.number += 1;
                self.turn.active = *player;
                let p = &mut self.players[player.index()];
                p.turn_began = now;
                for p in &mut self.players {
                    p.lands_played = 0;
                }
            }
            Event::StepBegins { step } => self.turn.step = *step,
            Event::Move { obj, to, bottom, controller, cause, became } => {
                *became = self.move_object(*obj, *to, *bottom, *controller, *cause);
            }
            Event::Shuffle { player } => self.shuffle(*player),
            Event::Draw { .. }
            | Event::Damage { .. }
            | Event::Destroy { .. }
            | Event::Counter { .. } => {}
            Event::PutOnStack { kind, controller, announced, became } => {
                let id = self.new_id();
                self.objects.insert(Object {
                    owner: *controller,
                    controller: Some(*controller),
                    announced: Some(announced.clone()),
                    known_by: PlayerSet::ALL,
                    ..Object::new(id, kind.clone(), Zone::Stack, *controller, now)
                });
                self.stack.push(id);
                *became = Some(id);
            }
            Event::Announce { obj, announced } => {
                self.objects.get_mut(*obj).announced = Some(announced.clone());
            }
            Event::Cease { obj } => {
                let (chars, o) = (self.chars_arc(*obj), self.obj(*obj));
                let (zone, owner) = (o.zone, o.owner);
                self.zone_mut(zone, owner).retain(|x| x != obj);
                self.objects.get_mut(*obj).departed = Some(Departed { chars, became: None });
            }
            Event::Used { obj, ability } => {
                let used = &mut self.objects.get_mut(*obj).used;
                match used.iter_mut().find(|(a, _)| a == ability) {
                    Some((_, n)) => *n += 1,
                    None => used.push((*ability, 1)),
                }
            }
            Event::CreateDelayed(d) => self.delayed.push(*d.clone()),
            Event::DrawFromEmpty { player } => {
                self.players[player.index()].drew_from_empty = true;
            }
            Event::Tap { obj } => self.objects.get_mut(*obj).tapped = true,
            Event::Untap { obj } => self.objects.get_mut(*obj).tapped = false,
            Event::AddMana { player, mana } => {
                self.players[player.index()].mana.extend(mana.iter().copied());
            }
            Event::SpendMana { player, mana } => {
                let pool = &mut self.players[player.index()].mana;
                for m in mana {
                    let i = pool.iter().position(|x| x == m).expect("mana is in the pool");
                    pool.remove(i);
                }
            }
            Event::EmptyMana { player } => self.players[player.index()].mana.clear(),
            Event::LoseLife { player, amount } => {
                self.players[player.index()].life -= *amount as i32;
            }
            Event::GainLife { player, amount } => {
                self.players[player.index()].life += *amount as i32;
            }
            Event::MarkDamage { obj, amount } => self.objects.get_mut(*obj).damage += *amount,
            Event::CleanupEffects => {
                let hurt: Vec<_> =
                    self.battlefield.iter().copied().filter(|o| self.obj(*o).damage > 0).collect();
                for o in hurt {
                    self.objects.get_mut(o).damage = 0;
                }
            }
            Event::LoseGame { player, reason } => {
                self.players[player.index()].lost.get_or_insert(*reason);
            }
            Event::Attack { attackers } => {
                self.turn.attackers = attackers
                    .iter()
                    .map(|&(obj, defender)| Attacker {
                        obj,
                        defender,
                        blocked: None,
                        blockers: vec![],
                    })
                    .collect();
            }
            Event::Block { blocks } => {
                for a in &mut self.turn.attackers {
                    a.blockers =
                        blocks.iter().filter(|(_, x)| *x == a.obj).map(|(b, _)| *b).collect();
                    a.blocked = Some(!a.blockers.is_empty());
                }
            }
            Event::CombatEnds => self.turn.attackers.clear(),
            Event::SpellCast { .. } => {}
        }
    }

    fn new_id(&mut self) -> ObjId {
        self.next_obj += 1;
        ObjId(self.next_obj)
    }

    /// [CR 400.7]
    fn move_object(
        &mut self,
        id: ObjId,
        to: Zone,
        bottom: bool,
        controller: Option<PlayerId>,
        cause: MoveCause,
    ) -> Option<ObjId> {
        let old = self.obj(id);
        if old.departed.is_some() {
            return None; // Already moved by another part of the same batch.
        }
        let (owner, kind, from) = (old.owner, old.kind.clone(), old.zone);
        let known_by = if !to.is_hidden() || !from.is_hidden() {
            PlayerSet::ALL
        } else if cause == MoveCause::Mulligan && to == Zone::Library && !bottom {
            PlayerSet::NONE // About to be shuffled.
        } else {
            PlayerSet::one(owner)
        };
        let chars = self.chars_arc(id);
        let new = self.new_id();
        self.zone_mut(from, owner).retain(|x| *x != id);
        self.objects.get_mut(id).departed = Some(Departed { chars, became: Some(new) });
        if from == Zone::Battlefield {
            self.remove_from_combat(id);
        }
        self.objects.insert(Object {
            controller,
            known_by,
            announced: (to == Zone::Stack).then(Arc::default),
            ..Object::new(new, kind, to, owner, self.clock)
        });
        let list = self.zone_mut(to, owner);
        if bottom {
            list.insert(0, new);
        } else {
            list.push(new);
        }
        if cause == MoveCause::PlayLand
            && let Some(p) = controller
        {
            self.players[p.index()].lands_played += 1;
        }
        Some(new)
    }

    /// Every card gets a new id in the new order, so ids carry no information
    /// about where a card used to be.
    fn shuffle(&mut self, player: PlayerId) {
        let mut ids = std::mem::take(&mut self.players[player.index()].library);
        self.shufflers[player.index()].shuffle(&mut ids);
        let cards: Vec<_> = ids.iter().map(|id| self.obj(*id).clone()).collect();
        self.objects
            .retain(|o| o.departed.is_some() || o.zone != Zone::Library || o.owner != player);
        for o in cards {
            let id = self.new_id();
            self.objects.insert(Object { id, known_by: PlayerSet::NONE, ..o });
            self.players[player.index()].library.push(id);
        }
    }

    /// [CR 506.4]
    fn remove_from_combat(&mut self, id: ObjId) {
        self.turn.attackers.retain(|a| a.obj != id);
        for a in &mut self.turn.attackers {
            a.blockers.retain(|b| *b != id);
        }
    }

    /// [CR 104.2a, 104.4a]
    fn check_game_over(&mut self) {
        if self.result.is_some() || self.players.iter().all(|p| p.lost.is_none()) {
            return;
        }
        let mut left = self.players_from(PlayerId(0));
        let result = match (left.next(), left.next()) {
            (None, _) => GameResult::Draw,
            (Some(p), None) => GameResult::Win(p),
            _ => return,
        };
        drop(left);
        self.result = Some(result);
    }
}

pub(crate) fn simple_move(obj: ObjId, to: Zone, cause: MoveCause) -> Event {
    Event::Move { obj, to, bottom: false, controller: None, cause, became: None }
}

/// Objects these events put into one player's graveyard.
fn to_graveyard(g: &Game, events: &[Event], owner: PlayerId) -> Vec<ObjId> {
    events
        .iter()
        .filter_map(|e| match e {
            Event::Move { obj, to: Zone::Graveyard, .. } if g.obj(*obj).owner == owner => {
                Some(*obj)
            }
            _ => None,
        })
        .collect()
}
