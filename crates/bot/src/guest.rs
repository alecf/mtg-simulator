//! A bot that plays a game somewhere else, such as in the playtester: it is asked for one answer after the other, and
//! can be copied together with the game, for whoever takes something back.

use crate::{
    both::{self, Both},
    cards::Book,
    input::Encoder,
    mind::{Mind, Net},
    play::{decide, is_payment, likeliest},
    playbook::{Playbook, Player},
    search::{Search, Setup},
};
use mtg_cards::CardDb;
use mtg_engine::{Deck, Game, decision::Answer, rng::Rng};
use mtg_sim::{
    Agent, Seat,
    heuristic::Heuristic,
    quick::{self, Pace},
    search::MonteCarlo,
};

/// What a bot needs that stays the same from one game to the next. What was read from a file is never given back, so
/// that nobody has to say how long it lives: read each file only once.
#[derive(Clone, Copy)]
pub enum Skill {
    Heuristic,
    /// How many games it plays for one decision, about.
    MonteCarlo(u32),
    Search(Setup),
    /// The heuristic player with a library of rules.
    Rules(&'static Playbook),
    Net(&'static Net, &'static Book),
    /// Bot 4: a network with a search over it.
    Both(Setup, &'static Net, &'static Book),
}

impl Skill {
    /// `heuristic`, `montecarlo:40`, or `search:80` and what else `Setup` reads.
    pub fn named(name: &str) -> Result<Skill, String> {
        match name.split_once(':') {
            None if name == "heuristic" => Ok(Skill::Heuristic),
            Some(("montecarlo", n)) => {
                n.parse().map(Skill::MonteCarlo).map_err(|_| format!("{n} isn't a number"))
            }
            Some(("search", how)) => Setup::read(how).map(Skill::Search),
            _ => Err(format!("there is no bot {name}")),
        }
    }
    pub fn rules(text: &str) -> Result<Skill, String> {
        Ok(Skill::Rules(Box::leak(Box::new(Playbook::read(text)?))))
    }
    /// These have to be all cards that its games are played with.
    pub fn net(bytes: &[u8], cards: CardDb) -> Result<Skill, String> {
        let net: &Net = Box::leak(Box::new(Net::read(bytes)?));
        Ok(Skill::Net(net, Box::leak(Box::new(Book::new(cards, &net.cards, &net.words)))))
    }
    /// This network with a search over it: `how` is what `Setup` reads. The cards as for `net`.
    pub fn both(how: &str, bytes: &[u8], cards: CardDb) -> Result<Skill, String> {
        let how = Setup::read(how)?;
        match Skill::net(bytes, cards)? {
            Skill::Net(net, book) => Ok(Skill::Both(how, net, book)),
            _ => unreachable!("it is a network"),
        }
    }
}

/// One that plays, and what it remembers of this game.
#[derive(Clone)]
pub enum Guest {
    Heuristic(Box<Heuristic>),
    MonteCarlo(Box<MonteCarlo>),
    Search(Box<Search>),
    Rules(Box<Player<'static>>),
    Net { net: &'static Net, book: &'static Book, see: Box<Encoder<'static>>, rng: Rng },
    Both { how: Setup, net: &'static Net, book: &'static Book, memory: Box<both::Memory<'static>> },
}

impl Guest {
    /// `decks`: its own, and the opponent's. Only bot 4 looks at the second one: for its imagined games, in which the cards are
    /// dealt from there by `sample` for the other searches too.
    pub fn new(skill: Skill, decks: [&Deck; 2], seed: u64) -> Self {
        match skill {
            Skill::Heuristic => Guest::Heuristic(Heuristic::new(seed).into()),
            Skill::MonteCarlo(n) => Guest::MonteCarlo(MonteCarlo::new(seed, n).into()),
            Skill::Search(how) => Guest::Search(Search::new(how, seed).into()),
            Skill::Rules(rules) => Guest::Rules(Player::new(rules, seed, None).into()),
            Skill::Net(net, book) => {
                let see = Encoder::new(book, decks[0]).into();
                Guest::Net { net, book, see, rng: Rng::new(seed, 1) }
            }
            Skill::Both(how, net, book) => {
                let memory = both::Memory::new(book, decks, seed).into();
                Guest::Both { how, net, book, memory }
            }
        }
    }

    /// Its answer to the question that is pending, from what whoever is asked can see. Always ask the same one.
    pub fn decide(&mut self, game: &Game) -> Option<Answer> {
        let seat = &Seat::deciding(game)?;
        Some(match self {
            Guest::Heuristic(agent) => agent.decide(seat),
            Guest::MonteCarlo(agent) => agent.decide(seat),
            Guest::Search(agent) => agent.decide(seat),
            Guest::Rules(agent) => agent.decide(seat),
            Guest::Both { how, net, book, memory } => {
                let mut it = Both::resume(*how, net, book, (**memory).clone());
                let answer = it.decide(seat);
                **memory = it.memory();
                answer
            }
            Guest::Net { rng, .. } if is_payment(seat.decision()) => {
                quick::answer(game, Pace::Pass, rng)
            }
            Guest::Net { net, book, see, .. } => {
                // What it has worked out about the cards is forgotten each time: a person doesn't notice.
                let mut mind = Mind::new(net, book);
                decide(game, seat.player(), &mut mind, see, likeliest, None)
            }
        })
    }
}
