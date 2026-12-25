//! Restarting the game, and subgames. CR 728, 730.
//!
//! While a subgame is played, it takes the place of the main game, which is kept inside it. Both
//! have the same table of cards, each of which has an object in only one of them.

use serde::{Deserialize, Serialize};

use crate::{
    card::Slot,
    event::Event,
    frame::{Frame, Setup},
    resolve::Run,
    state::{Departed, Game, GameResult, ObjKind, Object, PlayerSet, Zone},
    types::{CardId, Entity, ObjId, PlayerId},
};

/// A game that waits for a subgame to end.
#[derive(Clone, Hash, Debug, Serialize, Deserialize)]
pub struct MainGame {
    pub(crate) game: Game,
    /// Where the effect that goes on afterwards finds who has won.
    winners: Slot,
}

impl Game {
    /// This game, the main game if it is a subgame, that one's if it is one too, and so on.
    pub(crate) fn with_main_games(&self) -> impl Iterator<Item = &Game> {
        std::iter::successors(Some(self), |g| g.main.as_ref().map(|m| &m.game))
    }
    /// The cards in this game or outside it, with the objects they are or are part of.
    pub(crate) fn cards_there(&self) -> Vec<(CardId, &Object)> {
        let there = self.objects.iter().filter(|o| o.departed.is_none());
        let mut out: Vec<_> = there
            .flat_map(|o| {
                let kinds: Vec<_> = match &o.kind {
                    ObjKind::Merged(_) => self.parts(o).into_iter().map(|p| p.kind).collect(),
                    kind => vec![kind.clone()],
                };
                kinds.into_iter().filter_map(move |k| match k {
                    ObjKind::Card(c) => Some((c, o)),
                    _ => None,
                })
            })
            .collect();
        out.sort_by_key(|(c, _)| *c);
        out
    }
    /// Another game with the same players and rules, in which nothing has happened yet.
    fn another(&mut self) -> Game {
        let mut g = Game::empty(self.config.clone(), self.players.len());
        g.cards = self.cards.clone();
        g.reference = self.reference.clone();
        g.dungeons = self.dungeons.clone();
        // Everybody keeps the sheets they have. [CR 123.2c]
        for (new, old) in g.players.iter_mut().zip(&self.players) {
            new.stickers.clone_from(&old.stickers);
        }
        g.carry_on(self);
        g
    }
    /// What isn't about either game: randomness, the log, and which numbers have been used.
    fn carry_on(&mut self, from: &mut Game) {
        self.rng = from.rng.clone();
        self.shufflers = from.shufflers.clone();
        self.next_obj = from.next_obj;
        self.clock = from.clock;
        self.decisions = from.decisions;
        self.log = std::mem::take(&mut from.log);
    }
    /// A new object for this card, in its owner's library or outside the game.
    fn put_card(&mut self, card: CardId, zone: Zone) {
        let id = self.new_id();
        let owner = self.card(card).owner;
        let known_by = if zone == Zone::Outside { PlayerSet::one(owner) } else { PlayerSet::NONE };
        let object = Object::new(id, ObjKind::Card(card), zone, owner, self.clock);
        self.objects.insert(Object { known_by, ..object });
        self.zone_mut(zone, owner).push(id);
    }

    /// The game ends and a new one begins, with all cards but those in `kept`, which stay in
    /// exile. `f` goes on just before the first turn.
    /// [CR 728.1, 728.1a, 728.2, 728.4, 728.5, 728.6]
    pub(crate) fn restart(&mut self, by: PlayerId, kept: &[ObjId], f: Box<Run>) {
        let mut g = self.another();
        g.main = self.main.take();
        let stays =
            |o: &Object| o.zone == Zone::Outside || o.zone == Zone::Exile && kept.contains(&o.id);
        for o in self.objects.iter().filter(|o| o.id != Object::RULES) {
            let mut o = o.clone();
            // The effect can still refer to what there was.
            if o.departed.is_none() && !stays(&o) {
                let chars = self.chars_arc(o.id);
                o.departed = Some(Departed {
                    chars,
                    became: None,
                    also: vec![],
                    followed: false,
                    modified: false,
                });
            }
            g.objects.insert(o);
        }
        let there = |o: &&ObjId| self.present(**o).is_some_and(&stays);
        g.exile = self.exile.iter().filter(there).copied().collect();
        for (new, old) in g.players.iter_mut().zip(&self.players) {
            new.outside.clone_from(&old.outside);
        }
        for (card, _) in self.cards_there().into_iter().filter(|(_, o)| !stays(o)) {
            let zone = self.deck_of(card);
            g.put_card(card, zone);
        }
        g.turn.active = by;
        g.frames = vec![Frame::Turn, Frame::Run(f), Frame::Setup(Setup::Companions(0))];
        g.apply_layers();
        *self = g;
    }

    /// A subgame begins, with the cards in the libraries. Those outside the main game are outside
    /// it as well. [CR 730.1, 730.2, 730.4, 730.6]
    pub(crate) fn begin_subgame(&mut self, winners: Slot) {
        let mut g = self.another();
        // Attraction decks go along, and Attractions that lie face up don't. [CR 730.2a]
        let hidden =
            |o: &Object| matches!(o.zone, Zone::Library | Zone::Outside | Zone::Attractions);
        let cards = self.cards_there().into_iter().filter(|(_, o)| hidden(o));
        let cards: Vec<_> = cards.map(|(c, o)| (c, o.id, o.zone)).collect();
        for (card, id, zone) in cards {
            self.ceases(id);
            g.put_card(card, zone);
        }
        g.turn.active = PlayerId(g.rng.below(g.players.len()) as u8);
        g.frames = vec![Frame::Setup(Setup::Companions(0))];
        g.apply_layers();
        let game = std::mem::replace(self, g);
        self.main = Some(Box::new(MainGame { game, winners }));
    }

    /// The main game goes on. The cards of the subgame, wherever they were in it, go into the
    /// libraries, which are shuffled. [CR 730.1b, 730.4b, 730.5]
    pub(crate) fn end_subgame(&mut self) {
        let main = self.main.take().expect("this is a subgame");
        let MainGame { mut game, winners } = *main;
        for (card, o) in self.cards_there() {
            // [CR 730.5a]
            let zone = if o.zone == Zone::Outside { o.zone } else { self.deck_of(card) };
            // The numbers used in the subgame aren't used again.
            game.next_obj = game.next_obj.max(self.next_obj);
            game.put_card(card, zone);
        }
        self.next_obj = self.next_obj.max(game.next_obj);
        game.carry_on(self);
        // A companion that is still outside. [CR 702.139a]
        for i in 0..game.players.len() {
            let Some(old) = game.players[i].companion else { continue };
            let is_it = |o: &&ObjId| game.obj(**o).kind == game.obj(old).kind;
            let now = game.players[i].outside.iter().find(is_it).copied();
            game.players[i].companion = now;
            game.show(now.as_slice(), PlayerSet::ALL);
        }
        let won = match self.result.take() {
            Some(GameResult::Win(p)) => vec![Entity::Player(p)],
            Some(GameResult::Aborted(why)) => {
                game.result = Some(GameResult::Aborted(why));
                vec![]
            }
            _ => vec![],
        };
        if let Some(Frame::Run(f)) = game.frames.last_mut() {
            f.store(winners, won);
        }
        *self = game;
        self.apply_layers();
        self.propose(self.shuffle_all());
    }
    /// The deck that a card begins the game in.
    fn deck_of(&self, card: CardId) -> Zone {
        if self.card(card).def.is_attraction() { Zone::Attractions } else { Zone::Library }
    }
    /// All players shuffle their decks. [CR 103.3, 103.3a, 718.2]
    pub(crate) fn shuffle_all(&self) -> Vec<Event> {
        let shuffle = |player| Event::Shuffle { player, except: vec![], under: vec![] };
        let supplementary = self.apnap().filter(|p| !self.player(*p).attractions.is_empty());
        let supplementary = supplementary.map(|player| Event::ShuffleAttractions { player });
        self.apnap().map(shuffle).chain(supplementary).collect()
    }
}
