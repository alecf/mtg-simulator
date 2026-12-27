//! Card definitions, as data, and the scenario language for testing with them.

pub mod scenario;

use mtg_engine::{
    card::CardDef,
    names::{Reference, Unread},
    stickers::StickerSheet,
    types::{CardType, Color},
};
use ron::extensions::Extensions;
use std::{
    collections::{BTreeMap, btree_map::Entry},
    ops::Range,
    sync::{Arc, LazyLock, OnceLock},
};

/// Cards by name.
#[derive(Clone, Default, Debug)]
pub struct CardDb(BTreeMap<Arc<str>, Arc<Kept>>);

/// A card that is read as soon as it is needed. Of tens of thousands, a program needs a few.
#[derive(Debug)]
struct Kept {
    /// Where it is in a file that was found to be right.
    text: Option<(Arc<str>, Range<usize>)>,
    card: OnceLock<Arc<CardDef>>,
}
impl Kept {
    fn card(&self) -> &Arc<CardDef> {
        self.card.get_or_init(|| {
            let (file, at) =
                self.text.as_ref().expect("without a text, it is there from the start");
            let line = &file[at.clone()];
            Arc::new(options().from_str(line).unwrap_or_else(|e| panic!("{line}: {e}")))
        })
    }
}
impl From<Arc<CardDef>> for Kept {
    fn from(card: Arc<CardDef>) -> Kept {
        Kept { text: None, card: OnceLock::from(card) }
    }
}
#[derive(Debug)]
struct Shelf(Vec<Arc<Kept>>);
impl Unread for Shelf {
    fn cards(&self) -> Vec<Arc<CardDef>> {
        read_all(&self.0.iter().collect::<Vec<_>>());
        self.0.iter().map(|k| k.card().clone()).collect()
    }
}
/// Reads those that haven't been read, on several processors.
fn read_all(all: &[&Arc<Kept>]) {
    let open: Vec<_> = all.iter().filter(|k| k.card.get().is_none()).collect();
    let read = |some: &[&&Arc<Kept>]| {
        some.iter().for_each(|k| {
            k.card();
        })
    };
    in_parts(&open, read);
}
/// What `f` makes of each part of these, in order.
fn in_parts<T: Sync, R: Send>(all: &[T], f: impl Fn(&[T]) -> R + Sync) -> Vec<R> {
    let threads = std::thread::available_parallelism().map_or(1, |n| n.get().min(8));
    let size = all.len().div_ceil(threads).max(200);
    std::thread::scope(|s| {
        let parts: Vec<_> = all.chunks(size).map(|part| s.spawn(|| f(part))).collect();
        parts.into_iter().map(|p| p.join().expect("reading doesn't panic")).collect()
    })
}

/// A file with one card in each line, like `library.ron`, and what became of it.
#[derive(Default)]
pub struct Library {
    /// The names of those that were added, with their lines.
    pub added: Vec<(Arc<str>, Range<usize>)>,
    /// Those that can't be read, and why.
    pub wrong: Vec<(Arc<str>, String)>,
}

const FILES: &[(&str, &str)] = &[
    ("vanilla.ron", include_str!("../data/vanilla.ron")),
    ("examples.ron", include_str!("../data/examples.ron")),
    ("odds.ron", include_str!("../data/odds.ron")),
    ("ante.ron", include_str!("../data/ante.ron")),
    ("ring.ron", include_str!("../data/ring.ron")),
    ("rare_keywords.ron", include_str!("../data/rare_keywords.ron")),
    ("spell_keywords.ron", include_str!("../data/spell_keywords.ron")),
    ("hidden_keywords.ron", include_str!("../data/hidden_keywords.ron")),
    ("later_keywords.ron", include_str!("../data/later_keywords.ron")),
    ("newest_keywords.ron", include_str!("../data/newest_keywords.ron")),
    ("crew_keywords.ron", include_str!("../data/crew_keywords.ron")),
    ("mode_keywords.ron", include_str!("../data/mode_keywords.ron")),
    ("spells.ron", include_str!("../data/spells.ron")),
    ("permanents.ron", include_str!("../data/permanents.ron")),
    ("mana.ron", include_str!("../data/mana.ron")),
    ("combat.ron", include_str!("../data/combat.ron")),
    ("counters.ron", include_str!("../data/counters.ron")),
    ("costs.ron", include_str!("../data/costs.ron")),
    ("limits.ron", include_str!("../data/limits.ron")),
    ("auras.ron", include_str!("../data/auras.ron")),
    ("layers.ron", include_str!("../data/layers.ron")),
    ("copies.ron", include_str!("../data/copies.ron")),
    ("for_a_time.ron", include_str!("../data/for_a_time.ron")),
    ("text.ron", include_str!("../data/text.ron")),
    ("faces.ron", include_str!("../data/faces.ron")),
    ("insets.ron", include_str!("../data/insets.ron")),
    ("frames.ron", include_str!("../data/frames.ron")),
    ("halves.ron", include_str!("../data/halves.ron")),
    ("turning.ron", include_str!("../data/turning.ron")),
    ("names.ron", include_str!("../data/names.ron")),
    ("preparing.ron", include_str!("../data/preparing.ron")),
    ("melding.ron", include_str!("../data/melding.ron")),
    ("mutating.ron", include_str!("../data/mutating.ron")),
    ("face_down.ron", include_str!("../data/face_down.ron")),
    ("keeping.ron", include_str!("../data/keeping.ron")),
    ("keywords.ron", include_str!("../data/keywords.ron")),
    ("banding.ron", include_str!("../data/banding.ron")),
    ("combat_keywords.ron", include_str!("../data/combat_keywords.ron")),
    ("entering_keywords.ron", include_str!("../data/entering_keywords.ron")),
    ("bonding_keywords.ron", include_str!("../data/bonding_keywords.ron")),
    ("casting_keywords.ron", include_str!("../data/casting_keywords.ron")),
    ("phasing.ron", include_str!("../data/phasing.ron")),
    ("protecting.ron", include_str!("../data/protecting.ron")),
    ("replacing.ron", include_str!("../data/replacing.ron")),
    ("entering.ron", include_str!("../data/entering.ron")),
    ("skipping.ron", include_str!("../data/skipping.ron")),
    ("making.ron", include_str!("../data/making.ron")),
    ("actions.ron", include_str!("../data/actions.ron")),
    ("libraries.ron", include_str!("../data/libraries.ron")),
    ("dungeons.ron", include_str!("../data/dungeons.ron")),
    ("ending.ron", include_str!("../data/ending.ron")),
    ("restarting.ron", include_str!("../data/restarting.ron")),
    ("parts.ron", include_str!("../data/parts.ron")),
    ("attractions.ron", include_str!("../data/attractions.ron")),
    ("teams.ron", include_str!("../data/teams.ron")),
    ("chance.ron", include_str!("../data/chance.ron")),
    ("stickers.ron", include_str!("../data/stickers.ron")),
    ("terms.ron", include_str!("../data/terms.ron")),
    ("leftovers.ron", include_str!("../data/leftovers.ron")),
    ("multiplayer.ron", include_str!("../data/multiplayer.ron")),
    ("commander.ron", include_str!("../data/commander.ron")),
    ("casual.ron", include_str!("../data/casual.ron")),
    ("planes.ron", include_str!("../data/planes.ron")),
];

static FIXTURES: LazyLock<CardDb> = LazyLock::new(|| {
    let mut db = CardDb::default();
    for (file, text) in FILES {
        db.add_ron(text).unwrap_or_else(|e| panic!("{file}: {e}"));
    }
    db
});

static SHEETS: LazyLock<BTreeMap<Arc<str>, Arc<StickerSheet>>> = LazyLock::new(|| {
    let all: Vec<StickerSheet> = options()
        .from_str(include_str!("../data/sheets.ron"))
        .unwrap_or_else(|e| panic!("sheets.ron: {e}"));
    all.into_iter().map(|s| (s.name.clone(), Arc::new(s))).collect()
});

/// The sticker sheets that come with this crate, by name. [CR 123.2]
pub fn sticker_sheets() -> &'static BTreeMap<Arc<str>, Arc<StickerSheet>> {
    &SHEETS
}

/// Whether the reference needs to know this card before anybody asks for it.
fn is_known(c: &CardDef) -> bool {
    c.same_as.is_some() || c.types.contains(CardType::Dungeon)
}
/// The name in `(name: "Goblin Guide", ...)`.
fn name_in(line: &str) -> Option<Arc<str>> {
    let rest = line.strip_prefix("(name: \"")?;
    let mut name = String::new();
    let mut chars = rest.chars();
    loop {
        match chars.next()? {
            '"' => return Some(name.into()),
            '\\' => name.push(chars.next()?),
            c => name.push(c),
        }
    }
}

fn options() -> ron::Options {
    ron::Options::default()
        .with_default_extension(Extensions::IMPLICIT_SOME | Extensions::UNWRAP_VARIANT_NEWTYPES)
}

static REFERENCE: LazyLock<Reference> = LazyLock::new(|| Reference::new(FIXTURES.iter().cloned()));

impl CardDb {
    /// The cards that come with this crate, as those that players can name. [CR 108.1, 201.4]
    pub fn reference() -> Reference {
        REFERENCE.clone()
    }
    /// The cards that come with this crate.
    pub fn fixtures() -> &'static CardDb {
        &FIXTURES
    }

    /// Add a RON list of card definitions. `Some(...)` may be left out.
    pub fn add_ron(&mut self, text: &str) -> Result<(), String> {
        let cards: Vec<CardDef> = options().from_str(text).map_err(|e| e.to_string())?;
        cards.into_iter().try_for_each(|c| self.add(Arc::new(c)))
    }
    /// Add one that isn't there yet.
    pub fn add(&mut self, card: Arc<CardDef>) -> Result<(), String> {
        match self.0.entry(card.name.clone()) {
            Entry::Occupied(e) => Err(format!("{} is defined twice", e.key())),
            Entry::Vacant(e) => {
                e.insert(Arc::new(card.into()));
                Ok(())
            }
        }
    }

    /// Add the cards of a file that has one in each line, but for those whose names are there already.
    /// If the whole file was `checked`, cards are read only when somebody asks for them.
    /// `reference` gets them, too.
    pub fn add_lines(
        &mut self,
        file: &Arc<str>,
        checked: bool,
        reference: &mut Reference,
    ) -> Library {
        let mut out = Library::default();
        let mut found = vec![];
        let mut at = 0;
        for whole in file.split_inclusive('\n') {
            let line = whole.trim().trim_end_matches(',');
            let begin = at + (whole.len() - whole.trim_start().len());
            at += whole.len();
            if let Some(name) = name_in(line)
                && !self.0.contains_key(&name)
            {
                found.push((name, begin..begin + line.len()));
            }
        }
        let read = |(name, at): &(Arc<str>, Range<usize>)| {
            let line = &file[at.clone()];
            // What the reference has to know from the start.
            if checked && !["Dungeon", "same_as"].iter().any(|word| line.contains(word)) {
                return Ok(None);
            }
            match options().from_str::<CardDef>(line) {
                Ok(c) if c.name == *name => Ok(Some(Arc::new(c))),
                Ok(c) => Err(format!("its name is {}", c.name)),
                Err(e) => Err(e.to_string()),
            }
        };
        let cards = in_parts(&found, |part| part.iter().map(read).collect::<Vec<_>>());
        let mut shelf = vec![];
        let mut known = vec![];
        for ((name, at), card) in found.into_iter().zip(cards.into_iter().flatten()) {
            let kept = match card {
                Err(e) => {
                    out.wrong.push((name, e));
                    continue;
                }
                Ok(Some(c)) if is_known(&c) => {
                    known.push(c.clone());
                    Arc::new(c.into())
                }
                Ok(c) => {
                    let kept = Arc::new(Kept {
                        text: Some((file.clone(), at.clone())),
                        card: c.map_or_else(OnceLock::new, OnceLock::from),
                    });
                    shelf.push(kept.clone());
                    kept
                }
            };
            self.0.insert(name.clone(), kept);
            out.added.push((name, at));
        }
        *reference = std::mem::take(reference).and(known).and_unread(Arc::new(Shelf(shelf)));
        out
    }

    pub fn get(&self, name: &str) -> Option<&Arc<CardDef>> {
        self.0.get(name).map(|k| k.card())
    }
    pub fn len(&self) -> usize {
        self.0.len()
    }
    pub fn is_empty(&self) -> bool {
        self.0.is_empty()
    }
    /// Those with one of these words somewhere in their definitions, and perhaps others: only of what isn't read
    /// yet is that looked at. The names of the rest are in the second list.
    pub fn with_words(&self, words: &[&str]) -> (Vec<&Arc<CardDef>>, Vec<&Arc<str>>) {
        let (mut with, mut without) = (vec![], vec![]);
        for (name, k) in &self.0 {
            match &k.text {
                Some((file, at)) if !words.iter().any(|w| file[at.clone()].contains(w)) => {
                    without.push(name);
                }
                _ => with.push(k),
            }
        }
        read_all(&with);
        (with.into_iter().map(|k| k.card()).collect(), without)
    }
    pub fn names(&self) -> impl Iterator<Item = &Arc<str>> {
        self.0.keys()
    }

    /// The same, also for an Attraction with these numbers lit up: "Fortune Teller (2 4 6)".
    /// There has to be one like that. Or for a card with these colors circled, which have to be
    /// given: "Cryptic Spires (W U)". [CR 207.5, 718.1]
    pub fn find(&self, name: &str) -> Option<Arc<CardDef>> {
        if let Some(c) = self.get(name) {
            return (c.circles == 0).then(|| c.clone());
        }
        let (name, lights) = name.strip_suffix(')')?.split_once(" (")?;
        if let Some(c) = self.get(name).filter(|c| c.circles > 0) {
            let color = |l: &str| {
                <Color as mtg_engine::types::Flag>::ALL
                    .iter()
                    .copied()
                    .find(|c| l == c.letter().to_string())
            };
            let mut circled: Vec<_> = lights.split(' ').map(color).collect::<Option<_>>()?;
            circled.sort();
            circled.dedup();
            let right = circled.len() == c.circles;
            return right.then(|| Arc::new(CardDef { circled, ..(**c).clone() }));
        }
        let lights: Vec<u8> = lights.split(' ').map(|n| n.parse().ok()).collect::<Option<_>>()?;
        let c = self.get(name).filter(|c| c.lights.contains(&lights))?;
        Some(Arc::new(CardDef { lights: vec![lights], ..(**c).clone() }))
    }

    pub fn iter(&self) -> impl Iterator<Item = &Arc<CardDef>> {
        read_all(&self.0.values().collect::<Vec<_>>());
        self.0.values().map(|k| k.card())
    }

    /// Cards for a decklist of counts and names.
    pub fn deck(&self, list: &[(usize, &str)]) -> Result<Vec<Arc<CardDef>>, String> {
        let mut out = vec![];
        for (n, name) in list {
            let c = self.find(name).ok_or_else(|| match self.get(name) {
                Some(c) => {
                    format!("{name:?} needs {} colors to circle, as in \"{name} (W U)\"", c.circles)
                }
                None => format!("unknown card {name:?}"),
            })?;
            out.extend(std::iter::repeat_n(c, *n));
        }
        Ok(out)
    }
}
