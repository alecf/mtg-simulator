//! The native half of the `mtg_sim` Python package. Structured values cross the
//! boundary as JSON; `mtg_sim/types.py` gives them Python types.

mod variants;

use pyo3::prelude::*;

#[global_allocator]
static GLOBAL: mimalloc::MiMalloc = mimalloc::MiMalloc;

#[pymodule]
mod _native {
    use mtg_cards::CardDb;
    use mtg_engine::names::Reference;
    use mtg_engine::{
        Leads, PlacedFaceDown, PlacedOn, Placement,
        card::CardDef,
        decision::{Answer, Decision, Next, Pick},
        drafts::{DraftNote, Noted},
        state::{Config, First, LogEntry, Step, Zone},
        types::{CardType, Counters, Entity, ObjId, PlayerId},
    };
    use mtg_sim::{AgentKind, Matchup, Outcome, Seat, agent::Agent, check};
    use pyo3::{exceptions::PyValueError, prelude::*, types::PyDict};
    use serde::{Deserialize, Serialize, de::DeserializeOwned};
    use std::sync::{Arc, LazyLock, RwLock};

    /// The cards of a deck, of its sideboard, and of its Attraction deck, scheme deck, and planar
    /// deck, its vanguard, and the names of its sticker sheets.
    type List = Vec<(String, usize)>;
    /// And its commanders, each perhaps with the color chosen for it, and what was noted in a draft: a
    /// number or a word, for cards with a certain name.
    type Deck = (
        List,
        List,
        List,
        List,
        List,
        Option<String>,
        Vec<String>,
        Vec<(String, Option<String>)>,
        Vec<(String, Option<u32>, Option<String>, Option<u8>)>,
    );

    /// The cards that come with the engine, and those added since, also as those that players can
    /// name. Games keep the ones they began with.
    static CARDS: LazyLock<RwLock<(Arc<CardDb>, Reference)>> =
        LazyLock::new(|| RwLock::new((Arc::new(CardDb::fixtures().clone()), CardDb::reference())));

    fn cards() -> Arc<CardDb> {
        CARDS.read().expect("nobody panics while adding cards").0.clone()
    }
    fn reference() -> Reference {
        CARDS.read().expect("nobody panics while adding cards").1.clone()
    }

    /// The definitions in a RON list, as JSON. Fails if one isn't written correctly.
    #[pyfunction]
    fn read_cards(text: &str) -> PyResult<String> {
        let mut db = CardDb::default();
        db.add_ron(text).map_err(error)?;
        json(&db.iter().collect::<Vec<_>>())
    }
    /// All cards that can be used now.
    #[pyfunction]
    fn definitions() -> PyResult<String> {
        json(&cards().iter().collect::<Vec<_>>())
    }
    /// The names of all of them, also of those that no deck can have.
    #[pyfunction]
    fn names_of_all() -> Vec<String> {
        cards().names().map(|name| name.to_string()).collect()
    }
    #[pyfunction]
    fn how_many() -> usize {
        cards().len()
    }
    /// The definition of the card with this name, or of one that has it on another face or half.
    #[pyfunction]
    fn definition_with(name: &str) -> PyResult<Option<String>> {
        let known = cards();
        if let Some(c) = known.get(name) {
            return json(c).map(Some);
        }
        let (written, there) = (format!("name: {name:?}"), format!("\"name\":{}", json(&name)?));
        for c in known.with_words(&[&written]).0 {
            // Most cards have no other face.
            if c.other.is_some() {
                let found = json(c)?;
                if found.contains(&there) {
                    return Ok(Some(found));
                }
            }
        }
        Ok(None)
    }
    /// Add a RON list of cards for games that begin from now on: all of them, or none.
    #[pyfunction]
    fn add_cards(text: &str) -> PyResult<()> {
        let mut all = CARDS.write().expect("nobody panics while adding cards");
        let (mut db, mut new) = ((*all.0).clone(), CardDb::default());
        new.add_ron(text).map_err(error)?;
        new.iter().try_for_each(|c| db.add(c.clone())).map_err(error)?;
        let known = all.1.clone().and(new.iter().cloned());
        *all = (Arc::new(db), known);
        Ok(())
    }
    /// Add the cards of a file with one in each line, but for those that are there already. If the file
    /// was `checked`, each of them is read when it is needed. Returns those that were added, with their
    /// definitions, and those that can't be read, with the reason.
    #[pyfunction]
    #[allow(clippy::type_complexity)]
    fn add_library<'py>(
        py: Python<'py>,
        text: &str,
        checked: bool,
    ) -> PyResult<(Bound<'py, PyDict>, Vec<(String, String)>)> {
        let mut all = CARDS.write().expect("nobody panics while adding cards");
        let (mut db, mut known) = ((*all.0).clone(), all.1.clone());
        let file: Arc<str> = text.into();
        let found = db.add_lines(&file, checked, &mut known);
        *all = (Arc::new(db), known);
        let added = PyDict::new(py);
        for (name, at) in found.added {
            added.set_item(&*name, &file[at])?;
        }
        Ok((added, found.wrong.into_iter().map(|(name, e)| (name.to_string(), e)).collect()))
    }

    fn error(e: impl ToString) -> PyErr {
        PyValueError::new_err(e.to_string())
    }
    fn json(x: &impl Serialize) -> PyResult<String> {
        serde_json::to_string(x).map_err(error)
    }
    fn parse<T: DeserializeOwned>(s: &str) -> PyResult<T> {
        serde_json::from_str(s).map_err(error)
    }
    fn decks(lists: &[Deck]) -> PyResult<Vec<mtg_engine::Deck>> {
        let listed = |d: &List| {
            let names: Vec<_> = d.iter().map(|(name, n)| (*n, name.as_str())).collect();
            cards().deck(&names).map_err(error)
        };
        let sheet = |name: &String| {
            let found = mtg_cards::sticker_sheets().get(name.as_str()).cloned();
            found.ok_or_else(|| error(format!("unknown sticker sheet {name}")))
        };
        let card = |name: &String| {
            let unknown = || error(format!("unknown card {name}"));
            cards().find(name).ok_or_else(unknown)
        };
        let leader = |(name, color): &(String, Option<String>)| {
            Ok(mtg_engine::Leader { card: card(name)?, color: parse(&json(color)?)? })
        };
        let note =
            |(card, number, word, player): &(String, Option<u32>, Option<String>, Option<u8>)| {
                let noted = match (number, word, player) {
                    (Some(n), None, None) => Noted::Number(*n),
                    (None, Some(w), None) => Noted::Word(w.as_str().into()),
                    (None, None, Some(p)) => Noted::Player(PlayerId(*p)),
                    _ => return Err(error("a note is a number, a word, or a player")),
                };
                Ok(DraftNote { card: card.as_str().into(), noted })
            };
        let deck = |(
            main,
            sideboard,
            attractions,
            schemes,
            planes,
            vanguard,
            stickers,
            commanders,
            notes,
        ): &Deck| {
            Ok(mtg_engine::Deck {
                main: listed(main)?,
                sideboard: listed(sideboard)?,
                attractions: listed(attractions)?,
                schemes: listed(schemes)?,
                planes: listed(planes)?,
                vanguard: vanguard.as_ref().map(card).transpose()?,
                stickers: stickers.iter().map(sheet).collect::<PyResult<_>>()?,
                commanders: commanders.iter().map(leader).collect::<PyResult<_>>()?,
                notes: notes.iter().map(note).collect::<PyResult<_>>()?,
            })
        };
        lists.iter().map(deck).collect()
    }

    /// How a series is set up, apart from the decks, the agents, and the config.
    #[derive(Deserialize)]
    struct Setup {
        alternate_first: bool,
        always_first: Option<PlayerId>,
        random_seats: bool,
        position: Option<Position>,
    }
    /// `mtg_sim::Position` with the names of the cards. See `mtg_sim/positions.py`.
    #[derive(Deserialize)]
    struct Position {
        placed: Vec<Placed>,
        active: PlayerId,
        step: Step,
        turn: u32,
        life: Vec<Option<i32>>,
        counters: Vec<Counters>,
        random_hand: Vec<usize>,
        lands_played: Vec<u32>,
        ordered: bool,
    }
    #[derive(Deserialize)]
    struct Placed {
        player: PlayerId,
        zone: Zone,
        card: String,
        #[serde(default)]
        tapped: bool,
        #[serde(default)]
        sick: bool,
        #[serde(default)]
        damage: u32,
        #[serde(default)]
        counters: Counters,
        #[serde(default)]
        face_down: Option<PlacedFaceDown>,
        #[serde(default)]
        transformed: bool,
        #[serde(default)]
        on: Option<PlacedOn>,
        #[serde(default)]
        commander: bool,
    }
    fn position(at: &Position, players: usize) -> PyResult<mtg_sim::Position> {
        if at.active.index() >= players {
            return Err(error(format!("no player {}", at.active.0)));
        }
        let place = |p: &Placed| {
            let card = cards().find(&p.card);
            let card = card.ok_or_else(|| error(format!("unknown card {}", p.card)))?;
            let aura = card.subtypes.iter().any(|s| s.is_aura());
            if aura && p.zone == Zone::Battlefield && p.on.is_none() && p.face_down.is_none() {
                return Err(error(format!("{} has to be on something", p.card)));
            }
            Ok(Placement {
                leads: p.commander.then_some(Leads(None)),
                tapped: p.tapped,
                sick: p.sick,
                damage: p.damage,
                counters: p.counters.clone(),
                face_down: p.face_down,
                transformed: p.transformed,
                on: p.on,
                ..Placement::new(p.player, p.zone, card)
            })
        };
        Ok(mtg_sim::Position {
            placed: at.placed.iter().map(place).collect::<PyResult<_>>()?,
            active: at.active,
            step: at.step,
            turn: at.turn,
            life: at.life.clone(),
            counters: at.counters.clone(),
            random_hand: at.random_hand.clone(),
            lands_played: at.lands_played.clone(),
            ordered: at.ordered,
        })
    }
    fn matchup(
        lists: &[Deck],
        agents: Vec<AgentKind>,
        config: Config,
        setup: &str,
    ) -> PyResult<Matchup> {
        let setup: Setup = parse(setup)?;
        let at = setup.position.as_ref().map(|at| position(at, lists.len()));
        Ok(Matchup {
            config,
            alternate_first: setup.alternate_first,
            always_first: setup.always_first,
            random_seats: setup.random_seats,
            position: at.transpose()?,
            ..Matchup::new(decks(lists)?, agents, reference())
        })
    }

    /// A game in progress, always at a decision or finished.
    #[pyclass]
    struct Game(mtg_engine::Game);

    impl Game {
        fn player(&self, p: u8) -> PyResult<PlayerId> {
            let n = self.0.players().len();
            if usize::from(p) < n { Ok(PlayerId(p)) } else { Err(error(format!("no player {p}"))) }
        }
    }

    #[pymethods]
    impl Game {
        #[new]
        fn new(lists: Vec<Deck>, config: &str, setup: &str) -> PyResult<Self> {
            let agents = vec![AgentKind::Random; lists.len()];
            let m = matchup(&lists, agents, parse(config)?, setup)?;
            let mut g = m.begin(m.config.seed).map_err(error)?;
            g.run();
            Ok(Game(g))
        }
        fn decision(&self) -> PyResult<Option<String>> {
            self.0.decision().map(json).transpose()
        }
        fn submit(&mut self, py: Python<'_>, answer: &str) -> PyResult<()> {
            let answer = parse(answer)?;
            // Other threads can go on meanwhile.
            py.detach(|| {
                self.0.submit(answer)?;
                self.0.run();
                Ok::<_, String>(())
            })
            .map_err(error)
        }
        /// The same, and what this player saw on the stack until somebody is asked: observations with
        /// the abilities behind them.
        fn submit_watching(&mut self, answer: &str, player: u8) -> PyResult<String> {
            let p = self.player(player)?;
            self.0.submit(parse(answer)?).map_err(error)?;
            json(&self.0.run_watching(p))
        }
        /// The options for the next small step towards an answer, or the finished answer.
        fn next_picks(&self, picks: Vec<usize>) -> PyResult<String> {
            let d = self.0.decision().ok_or_else(|| error("the game is over"))?;
            next(d, &picks)
        }
        /// The permanents of the player who has priority that could still be used, and will be gone
        /// once the top of the stack has resolved.
        fn lost_by_passing(&self) -> Vec<u32> {
            self.0.lost_by_passing().into_iter().map(|o| o.0).collect()
        }
        /// The answer a built-in agent would give.
        fn suggest(&self, agent: &str, seed: u64) -> PyResult<String> {
            let kind: AgentKind = parse(agent)?;
            let seat = Seat::deciding(&self.0).ok_or_else(|| error("the game is over"))?;
            let mut agent: Box<dyn Agent> = kind.build(seed);
            let answer: Answer = agent.decide(&seat);
            json(&answer)
        }
        /// While something is being paid for, which option to take next; see the engine.
        fn payment_advice(&self) -> PyResult<Option<String>> {
            self.0.payment_advice().map(|c| json(&c)).transpose()
        }
        /// How often something was undone because it turned out to be illegal, or wasn't paid for.
        fn undone(&self) -> u32 {
            self.0.undone()
        }
        /// The answer of somebody who leaves paying mana to the engine, if it is only about that.
        fn autotap(&self) -> PyResult<Option<String>> {
            self.0.autotap().map(|a| json(&a)).transpose()
        }
        fn concede(&mut self, player: u8) -> PyResult<()> {
            let p = self.player(player)?;
            self.0.concede(p);
            self.0.run();
            Ok(())
        }
        fn observe(&self, player: u8) -> PyResult<String> {
            json(&self.0.observe(self.player(player)?))
        }
        fn abilities_behind(&self, player: u8) -> PyResult<String> {
            json(&self.0.abilities_behind(self.player(player)?))
        }
        /// What a saved game says that can tell permanents apart that look the same.
        fn ties(&self) -> PyResult<String> {
            json(&self.0.ties())
        }
        fn sample(&self, player: u8, seed: u64) -> PyResult<Self> {
            let mut g = self.0.sample(self.player(player)?, seed);
            g.run();
            Ok(Game(g))
        }
        /// A sample that keeps a log.
        fn imagine(&self, player: u8, seed: u64) -> PyResult<Self> {
            let mut g = self.0.imagine(self.player(player)?, seed);
            g.run();
            Ok(Game(g))
        }
        fn copy(&self) -> Self {
            Game(self.0.clone())
        }
        fn save(&self) -> PyResult<String> {
            json(&self.0)
        }
        #[staticmethod]
        fn load(saved: &str) -> PyResult<Self> {
            Ok(Game(parse(saved)?))
        }
        fn state_hash(&self) -> u64 {
            self.0.state_hash()
        }
        fn check_invariants(&self) -> PyResult<()> {
            self.0.check_invariants().map_err(error)
        }
        /// The outcome so far; `None` until the game is over.
        fn outcome(&self) -> PyResult<Option<String>> {
            self.0.result().map(|_| json(&mtg_sim::run::outcome(&self.0, 0))).transpose()
        }
        fn log(&self) -> PyResult<String> {
            json(&self.0.log().iter().collect::<Vec<&LogEntry>>())
        }
        /// What `log` says, which is empty afterwards. Copies made before keep theirs.
        fn take_log(&mut self) -> PyResult<String> {
            json(&self.0.take_log())
        }
    }

    /// A bot of `mtg_bot`, before it sits down to a game.
    #[pyclass(frozen)]
    struct Skill(mtg_bot::guest::Skill);

    #[pymethods]
    impl Skill {
        /// `heuristic`, `montecarlo:40`, or `search:80`.
        #[staticmethod]
        fn named(name: &str) -> PyResult<Self> {
            mtg_bot::guest::Skill::named(name).map(Skill).map_err(error)
        }
        /// The heuristic player with this library of rules. The memory is never given back.
        #[staticmethod]
        fn rules(text: &str) -> PyResult<Self> {
            mtg_bot::guest::Skill::rules(text).map(Skill).map_err(error)
        }
        /// This network, for games with the cards that there are now. The memory is never given back.
        #[staticmethod]
        fn net(bytes: &[u8]) -> PyResult<Self> {
            mtg_bot::guest::Skill::net(bytes, (*cards()).clone()).map(Skill).map_err(error)
        }
        /// The same with a search over it, such as `80,attacks,blocks,casts,2+0`.
        #[staticmethod]
        fn both(how: &str, bytes: &[u8]) -> PyResult<Self> {
            let skill = mtg_bot::guest::Skill::both(how, bytes, (*cards()).clone());
            skill.map(Skill).map_err(error)
        }
    }

    /// One that plays a game, and what it remembers of it.
    #[pyclass]
    struct Bot(mtg_bot::guest::Guest);

    #[pymethods]
    impl Bot {
        /// It knows its own deck, and the opponent's for games that it imagines: these cards, so many of each.
        #[new]
        fn new(skill: &Skill, deck: List, opposing: List, seed: u64) -> PyResult<Self> {
            let read = |list: &List| -> PyResult<mtg_engine::Deck> {
                let list: Vec<_> = list.iter().map(|(name, n)| (*n, name.as_str())).collect();
                let main = cards().deck(&list).map_err(error)?;
                Ok(mtg_engine::Deck { main, ..Default::default() })
            };
            let decks = [&read(&deck)?, &read(&opposing)?];
            Ok(Bot(mtg_bot::guest::Guest::new(skill.0, decks, seed)))
        }
        /// What it answers now, from what the player who is asked can see: always the same one.
        fn decide(&mut self, py: Python<'_>, game: PyRef<'_, Game>) -> PyResult<String> {
            let game = &game.0;
            // Other threads can go on meanwhile.
            let answer = py.detach(|| self.0.decide(game));
            json(&answer.ok_or_else(|| error("the game is over"))?)
        }
        fn copy(&self) -> Self {
            Bot(self.0.clone())
        }
    }

    /// The options for the next small step towards an answer, or the finished answer.
    #[pyfunction]
    fn next_picks(decision: &str, picks: Vec<usize>) -> PyResult<String> {
        next(&parse(decision)?, &picks)
    }
    fn next(d: &Decision, picks: &[usize]) -> PyResult<String> {
        json(&walk(d, picks, |_| None)?.1)
    }
    /// Takes these picks, and then what `more` says.
    fn walk(
        d: &Decision,
        picks: &[usize],
        more: impl Fn(&[Pick]) -> Option<usize>,
    ) -> PyResult<(Vec<Pick>, Next)> {
        // `Decision::walk` panics on a bad pick.
        let (mut left, mut bad) = (picks.iter(), false);
        let out = d.walk(|options| match left.next() {
            Some(i) if *i >= options.len() => {
                bad = true;
                None
            }
            Some(i) => Some(*i),
            None => more(options),
        });
        let good = picks.len() - left.len() - usize::from(bad);
        if good < picks.len() {
            return Err(error(format!("pick {good} is out of range")));
        }
        Ok(out)
    }
    /// What these picks stand for, and the step after them, if some of several things are chosen in
    /// any order: each time, all that are left are offered.
    #[pyfunction]
    fn menu(decision: &str, picks: Vec<usize>) -> PyResult<Option<String>> {
        let d: Decision = parse(decision)?;
        for i in 0..picks.len() {
            let options = match d.menu(&picks[..i]) {
                Some((_, Next::Pick(v))) => v.len(),
                Some(_) => 0,
                None => return Ok(None),
            };
            if picks[i] >= options {
                return Err(error(format!("pick {i} is out of range")));
            }
        }
        d.menu(&picks).map(|m| json(&m)).transpose()
    }
    /// What these picks stand for.
    #[pyfunction]
    fn picked(decision: &str, picks: Vec<usize>) -> PyResult<String> {
        json(&walk(&parse(decision)?, &picks, |_| None)?.0)
    }
    /// The attacks that begin with these picks and go on with those pairs of `wish` that are possible,
    /// or with everything that can attack, players rather than what they control.
    #[pyfunction]
    #[pyo3(signature = (decision, picks, wish=None))]
    fn attacks(decision: &str, picks: Vec<usize>, wish: Option<&str>) -> PyResult<String> {
        let wish: Option<Vec<(ObjId, Entity)>> = wish.map(parse).transpose()?;
        let choose = |options: &[Pick]| {
            let first = |is: &dyn Fn(&Pick) -> bool| options.iter().position(is);
            let found = match &wish {
                Some(wish) => {
                    first(&|p| matches!(p, Pick::Attack(a, d) if wish.contains(&(*a, *d))))
                        .or_else(|| first(&|p| matches!(p, Pick::Skip(_))))
                }
                None => first(&|p| matches!(p, Pick::Attack(_, Entity::Player(_))))
                    .or_else(|| first(&|p| matches!(p, Pick::Attack(..)))),
            };
            Some(found.unwrap_or(0))
        };
        json(&walk(&parse(decision)?, &picks, choose)?.1)
    }
    /// For each of these abilities, the position of the keyword that it is part of the meaning of.
    #[pyfunction]
    fn keywords_behind(abilities: &str) -> PyResult<Vec<Option<usize>>> {
        Ok(mtg_engine::keywords::keywords_behind(&parse::<Vec<mtg_engine::card::Ability>>(
            abilities,
        )?))
    }
    #[pyfunction]
    fn allows(decision: &str, answer: &str) -> PyResult<bool> {
        Ok(parse::<Decision>(decision)?.check(&parse(answer)?).is_ok())
    }

    #[pyfunction]
    fn default_config() -> PyResult<String> {
        json(&Config::default())
    }

    /// Names of the variants of an engine type, to check the Python types against.
    #[pyfunction]
    fn variants(name: &str) -> PyResult<Vec<&'static str>> {
        use mtg_engine::decision::{Choice, Kind, Reason};
        match name {
            "Choice" => Ok(crate::variants::of::<Choice>()),
            "Kind" => Ok(crate::variants::of::<Kind>()),
            "Reason" => Ok(crate::variants::of::<Reason>()),
            _ => Err(error(format!("no list of {name}"))),
        }
    }

    /// Those that can be in a deck only if the game is played for ante. [CR 407.3]
    #[pyfunction]
    fn ante_names() -> Vec<String> {
        let known = cards();
        let all = known.iter().filter(|c| c.is_for_ante());
        all.map(|c| c.name.to_string()).collect()
    }
    #[pyfunction]
    fn card_names() -> Vec<String> {
        // Dungeon cards are in no deck, and Attractions in one of their own. Others are only for
        // certain variants. [CR 309.2, 315.1, 718.2, 902.3, 904.3]
        let in_decks = |c: &&Arc<CardDef>| {
            let elsewhere = c.types.contains(CardType::Dungeon) || c.is_attraction();
            !elsewhere && !c.stays_in_command_zone() && !c.is_for_ante()
        };
        // One with circled colors needs some. [CR 207.5]
        let name = |c: &Arc<CardDef>| match c.circles {
            0 => c.name.to_string(),
            n => format!("{} ({})", c.name, ["W", "U", "B", "R", "G"][..n].join(" ")),
        };
        let known = cards();
        // Of the others there is no need to read the definitions.
        let words = [
            "Dungeon",
            "Attraction",
            "Conspiracy",
            "Plane",
            "Phenomenon",
            "Scheme",
            "Vanguard",
            "OnlyForAnte",
            "circles",
        ];
        let (some, plain) = known.with_words(&words);
        let plain = plain.into_iter().map(|n| n.to_string());
        let mut names: Vec<_> = some.into_iter().filter(in_decks).map(name).chain(plain).collect();
        names.sort();
        names
    }

    #[pyfunction]
    fn attraction_names() -> Vec<String> {
        let known = cards();
        let all = known.iter().filter(|c| c.is_attraction());
        all.map(|c| c.name.to_string()).collect()
    }

    /// The names of all cards of a type, such as "Scheme".
    #[pyfunction]
    fn names_of(kind: &str) -> PyResult<Vec<String>> {
        let kind: CardType = parse(&format!("{kind:?}"))?;
        let known = cards();
        let all = known.iter().filter(|c| c.types.contains(kind));
        Ok(all.map(|c| c.name.to_string()).collect())
    }

    #[pyfunction]
    fn sticker_sheet_names() -> Vec<String> {
        mtg_cards::sticker_sheets().keys().map(|name| name.to_string()).collect()
    }

    /// What makes a game one between teams, as part of the options.
    #[pyfunction]
    fn team_options(variant: &str, sizes: Vec<usize>) -> PyResult<String> {
        let same = || match sizes.first() {
            Some(first) if sizes.iter().all(|n| n == first && *n > 0) => Ok((sizes.len(), *first)),
            _ => Err(error("these teams need to have the same size")),
        };
        let c = match variant {
            "TeamVsTeam" => Config::team_vs_team(&sizes),
            "Emperor" => {
                let (teams, size) = same()?;
                if teams < 2 || size < 3 {
                    return Err(error("teams with emperors have at least three players"));
                }
                Config::emperor(teams, size)
            }
            // [CR 810.1, 810.11]
            "TwoHeadedGiant" => match same()? {
                (2, size) => Config::two_headed_giant(size),
                _ => return Err(error("there are two teams")),
            },
            "AlternatingTeams" => {
                same().map(|(teams, size)| Config::alternating_teams(teams, size))?
            }
            // [CR 904.2, 904.13]
            "Archenemy" | "ArchenemyCommander" => match sizes[..] {
                [1, others] if others > 0 && variant == "Archenemy" => Config::archenemy(others),
                [1, others] if others > 0 => Config::archenemy_commander(others),
                _ => return Err(error("there are one archenemy and a team of others")),
            },
            // [CR 904.12]
            "SupervillainRumble" => match same()? {
                (players, 1) => Config::supervillain_rumble(players),
                _ => return Err(error("everybody plays for themselves")),
            },
            _ => return Err(error(format!("no variant {variant}"))),
        };
        let mut options = serde_json::json!({
            "teams": c.teams, "emperors": c.emperors, "deploy_creatures": c.deploy_creatures,
            "shared_turns": c.shared_turns, "shared_life": c.shared_life,
            "attacks": c.attacks, "ranges": c.ranges, "archenemies": c.archenemies,
        });
        // Otherwise it can be chosen besides these.
        if c.commander.is_some() {
            options["commander"] = serde_json::json!(c.commander);
        }
        json(&options)
    }

    /// What is wrong with a deck for a format, made from the cards of `pool` if that matters.
    #[pyfunction]
    fn deck_problems(
        deck: Deck,
        format: &str,
        pool: List,
        boosters: Vec<String>,
    ) -> PyResult<Vec<String>> {
        use mtg_engine::decks::{Format, problems};
        let pool = || {
            let names: Vec<_> = pool.iter().map(|(name, n)| (*n, name.as_str())).collect();
            cards().deck(&names).map_err(error)
        };
        let format = match format {
            "Constructed" => Format::Constructed,
            "Limited" => Format::Limited { pool: pool()? },
            "Commander" => Format::Commander,
            "Brawl" => Format::Brawl,
            "CommanderDraft" => {
                Format::CommanderDraft { pool: pool()?, boosters: parse(&json(&boosters)?)? }
            }
            _ => return Err(error(format!("no format {format}"))),
        };
        Ok(problems(&decks(&[deck])?[0], &format))
    }

    /// Play a series of games in parallel, without holding the GIL. If `check` is
    /// not 0, verify the engine's promises at one in `check` decisions.
    #[pyfunction]
    #[pyo3(signature = (lists, agents, config, setup, games, seed, threads, check))]
    #[allow(clippy::too_many_arguments)]
    fn play_many(
        py: Python<'_>,
        lists: Vec<Deck>,
        agents: &str,
        config: &str,
        setup: &str,
        games: u64,
        seed: u64,
        threads: Option<usize>,
        check: usize,
    ) -> PyResult<String> {
        let agents: Vec<AgentKind> = parse(agents)?;
        let config = Config { first: First::RandomChooser, ..parse(config)? };
        let m = matchup(&lists, agents, config, setup)?;
        let out: Result<Vec<Outcome>, String> = py.detach(|| match check {
            0 => m.play_many(seed, games, threads),
            every => check::check_many(&m, seed, games, every, threads),
        });
        json(&out.map_err(error)?)
    }
}
