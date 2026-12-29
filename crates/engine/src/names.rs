//! Names of cards (CR 201), and the Oracle card reference that players choose them from.

use std::{
    collections::{BTreeMap, BTreeSet},
    sync::{Arc, OnceLock, RwLock},
};

use serde::{Deserialize, Serialize};

use crate::{
    card::{CardDef, Filter, Other},
    dungeons::is_dungeon,
    eval::Scope,
    state::{Game, ObjKind, Object, Zone},
    types::{CardType, PlayerId, Supertype},
    view::{Chars, Layout},
};

/// Cards that are read only once somebody wants to know what is on them.
pub trait Unread: std::fmt::Debug + Send + Sync {
    fn cards(&self) -> Vec<Arc<CardDef>>;
}
impl Unread for Vec<Arc<CardDef>> {
    fn cards(&self) -> Vec<Arc<CardDef>> {
        self.clone()
    }
}
/// A name that can be chosen, and what has then been chosen: the same for interchangeable ones.
pub(crate) type Offered = (Arc<str>, Arc<str>);
/// What cards should be like, and the names of those that are.
type Asked = (Vec<Filter>, Arc<Vec<Offered>>);
/// Cards, and the names of those among them that games have asked for.
#[derive(Default, Debug, Serialize, Deserialize)]
#[serde(transparent)]
pub(crate) struct Cards {
    list: Vec<Arc<CardDef>>,
    /// Those of what is like this, if that only depends on what is printed.
    #[serde(skip)]
    names: RwLock<Vec<Asked>>,
}
/// Of so many different things the names are kept. Cards ask for fewer.
const MOST_ASKED: usize = 16;
impl std::ops::Deref for Cards {
    type Target = [Arc<CardDef>];
    fn deref(&self) -> &Self::Target {
        &self.list
    }
}
impl FromIterator<Arc<CardDef>> for Cards {
    fn from_iter<I: IntoIterator<Item = Arc<CardDef>>>(all: I) -> Self {
        Cards { list: all.into_iter().collect(), names: RwLock::default() }
    }
}
impl Cards {
    /// The names of what is like this, found out only the first time if they are always the same.
    fn names(&self, what: &[Filter], find: impl FnOnce() -> Vec<Offered>) -> Arc<Vec<Offered>> {
        if !what.iter().all(is_printed) {
            return Arc::new(find());
        }
        let known =
            |all: &[Asked]| all.iter().find(|(of, _)| of == what).map(|(_, names)| names.clone());
        if let Some(names) = self.names.read().ok().and_then(|all| known(&all)) {
            return names;
        }
        let names = Arc::new(find());
        if let Ok(mut all) = self.names.write()
            && all.len() < MOST_ASKED
            && known(&all).is_none()
        {
            all.push((what.to_vec(), names.clone()));
        }
        names
    }
}
/// Whether the type line of a card is enough to know whether it is like this.
fn is_printed(f: &Filter) -> bool {
    match f {
        Filter::Type(_) | Filter::Supertype(_) => true,
        Filter::Not(f) => is_printed(f),
        Filter::AllOf(v) => v.iter().all(is_printed),
        _ => false,
    }
}
/// All cards there are, as far as games are concerned. [CR 108.1]
#[derive(Clone, Default, Debug)]
pub struct Reference {
    cards: Arc<Cards>,
    /// More of them, of which nothing is known yet. They aren't dungeons, and their names stand for nothing else.
    unread: Vec<Arc<dyn Unread>>,
    /// All of them, once a game has needed them.
    all: Arc<OnceLock<Arc<Cards>>>,
    /// What each of them needs from here, by its address, as far as games have had it. It is kept with it, so that
    /// nothing else can be there.
    needs: Arc<RwLock<Known>>,
    /// The dungeon cards among them. Each player owns one of each outside the game. [CR 309.2]
    pub(crate) dungeons: Arc<Vec<Arc<Chars>>>,
    /// The names that stand for others. [CR 201.3a]
    synonyms: Synonyms,
    /// The names of the nonlegendary creature cards among them, once a game has needed them.
    creatures: Arc<OnceLock<Arc<Names>>>,
}
/// Names of cards; of those that are interchangeable, always the same one.
pub(crate) type Names = BTreeSet<Arc<str>>;
/// Each name that is interchangeable with that of another card, and the one that counts for both.
/// [CR 201.3, 201.3a]
pub(crate) type Synonyms = Arc<BTreeMap<Arc<str>, Arc<str>>>;
fn add_synonym(all: &mut Synonyms, c: &CardDef) {
    if let Some(other) = &c.same_as {
        Arc::make_mut(all).insert(c.name.clone(), other.clone());
    }
}
type Known = BTreeMap<usize, (Arc<CardDef>, Needs)>;
/// What the text of a card needs to know about all cards.
#[derive(Clone, Copy, Debug)]
struct Needs {
    /// It has a player choose a card name or creates a token by the name of a card, or gives
    /// something that does.
    cards: bool,
    /// It gives the names of all nonlegendary creature cards.
    creatures: bool,
    /// It asks what could have attacked.
    attackers: bool,
}
impl Needs {
    fn of(def: &CardDef) -> Needs {
        // Nothing else in a definition is written like this.
        let text = format!("{def:?}");
        let has = |all: &[&str]| all.iter().any(|x| text.contains(x));
        Needs {
            cards: has(&["CardNames(", "OfCard(", "CopyNamedCard", "HiddenAgenda"]),
            creatures: has(&["CreatureNames"]),
            attackers: has(&["CouldAttack"]),
        }
    }
}

impl Reference {
    pub fn new(cards: impl IntoIterator<Item = Arc<CardDef>>) -> Self {
        Reference::default().and(cards)
    }
    /// With these as well.
    pub fn and(mut self, more: impl IntoIterator<Item = Arc<CardDef>>) -> Self {
        self.changed();
        let more: Vec<_> = more.into_iter().collect();
        for c in &more {
            add_synonym(&mut self.synonyms, c);
            if is_dungeon(c) {
                Arc::make_mut(&mut self.dungeons).push(Arc::new(Chars::of_card(c)));
            }
        }
        if self.unread.is_empty() {
            match Arc::get_mut(&mut self.cards) {
                Some(all) => *all = std::mem::take(&mut all.list).into_iter().chain(more).collect(),
                None => self.cards = Arc::new(self.cards.iter().cloned().chain(more).collect()),
            }
        } else {
            self.unread.push(Arc::new(more)); // The order is that in which they came.
        }
        self
    }
    /// With these as well, none of which is a dungeon or has a name that stands for another.
    pub fn and_unread(mut self, more: Arc<dyn Unread>) -> Self {
        self.changed();
        self.unread.push(more);
        self
    }
    fn changed(&mut self) {
        (self.all, self.creatures) = Default::default();
    }
    fn all(&self) -> &Arc<Cards> {
        if self.unread.is_empty() {
            return &self.cards;
        }
        let more = || self.unread.iter().flat_map(|u| u.cards());
        self.all.get_or_init(|| Arc::new(self.cards.iter().cloned().chain(more()).collect()))
    }
    fn is_empty(&self) -> bool {
        self.cards.is_empty() && self.unread.is_empty()
    }
    /// Those of these cards as well.
    pub(crate) fn synonyms<'a>(&self, more: impl Iterator<Item = &'a Arc<CardDef>>) -> Synonyms {
        let mut all = self.synonyms.clone();
        more.for_each(|c| add_synonym(&mut all, c));
        all
    }
    /// The names of all nonlegendary creature cards, if one of these cards needs them. Without a
    /// reference, only of those among these cards. [CR 612.7]
    pub(crate) fn creature_names<'a>(
        &self,
        these: impl Iterator<Item = &'a Arc<CardDef>> + Clone,
    ) -> Arc<Names> {
        if !these.clone().any(|c| self.needs(c).creatures) {
            return Arc::default();
        }
        if self.is_empty() {
            return Arc::new(creature_names(these));
        }
        self.creatures.get_or_init(|| Arc::new(creature_names(self.all().iter()))).clone()
    }
    /// Whether one of these cards, or one that they could bring, asks what could have attacked.
    pub(crate) fn asks_what_could_attack<'a>(
        &self,
        mut these: impl Iterator<Item = &'a Arc<CardDef>>,
    ) -> bool {
        these.any(|c| self.needs(c).attackers || !self.is_empty() && self.needs(c).cards)
    }
    /// The cards, if one of these needs them.
    pub(crate) fn needed_by<'a>(
        &self,
        mut these: impl Iterator<Item = &'a Arc<CardDef>>,
    ) -> Option<Arc<Cards>> {
        (!self.is_empty() && these.any(|c| self.needs(c).cards)).then(|| self.all().clone())
    }
    fn needs(&self, c: &Arc<CardDef>) -> Needs {
        let at = Arc::as_ptr(c).addr();
        let known = |lock: &RwLock<BTreeMap<_, (_, Needs)>>| Some(lock.read().ok()?.get(&at)?.1);
        known(&self.needs).unwrap_or_else(|| {
            let found = Needs::of(c);
            if let Ok(mut all) = self.needs.write() {
                // Decks can be made of new cards forever.
                if all.len() >= 10_000 {
                    all.clear();
                }
                all.insert(at, (c.clone(), found));
            }
            found
        })
    }
}

/// The names of a card, each with the characteristics that come with it. Only the halves of a split
/// card, and also what is in an inset frame or on another face.
/// [CR 201.4b, 201.4c, 201.4d, 201.4f, 709.4a, 710.5, 712.16, 716.5, 721.5, 723.5]
fn names_on(def: &CardDef) -> Vec<Arc<Chars>> {
    let c = Chars::of_card(def);
    // [CR 201.4e, 713.9]
    if let Some(Other::Meld { into, .. }) = def.other.as_deref() {
        let both = into.iter().map(|d| Arc::new(Chars::of_card(d)));
        return [Arc::new(c)].into_iter().chain(both).collect();
    }
    let Some(sides) = c.other.clone() else { return vec![Arc::new(c)] };
    match sides.layout {
        Layout::Split => sides.each.clone(),
        Layout::Room => sides.each[..2].to_vec(),
        Layout::Prototype => vec![Arc::new(c)],
        _ => [vec![Arc::new(c)], sides.each.clone()].concat(),
    }
}

/// Whether all of this is true of a card with a single face, for what `is_printed`.
fn printed_as(def: &CardDef, what: &[Filter]) -> bool {
    what.iter().all(|f| match f {
        Filter::Type(t) => def.types.contains(*t),
        Filter::Supertype(t) => def.supertypes.contains(*t),
        Filter::Not(f) => !printed_as(def, std::slice::from_ref(&**f)),
        Filter::AllOf(v) => printed_as(def, v),
        _ => unreachable!("isn't printed"),
    })
}

/// Those of what is a creature and not legendary on these cards, also on their other faces.
/// [CR 612.7]
fn creature_names<'a>(cards: impl Iterator<Item = &'a Arc<CardDef>>) -> Names {
    let fits =
        |c: &Arc<Chars>| c.is(CardType::Creature) && !c.supertypes.contains(Supertype::Legendary);
    let all = cards.flat_map(|c| names_on(c)).filter(fits);
    all.map(|c| c.same_as.as_ref().unwrap_or(&c.name).clone()).collect()
}

/// The most of these objects, given by their names, no two of which have a name in common.
/// [CR 201.2b]
pub(crate) fn different(all: &[Vec<&str>]) -> i32 {
    // Those with a single name count once for each name. What has several is rare: try each of
    // them, with it and without it.
    let Some(i) = all.iter().position(|n| n.len() > 1) else {
        return all.iter().flatten().collect::<std::collections::BTreeSet<_>>().len() as i32;
    };
    let others = |without: &[&str]| {
        let kept = |(j, n): &(usize, &Vec<&str>)| *j != i && !n.iter().any(|m| without.contains(m));
        all.iter().enumerate().filter(kept).map(|(_, n)| n.clone()).collect::<Vec<_>>()
    };
    different(&others(&[])).max(1 + different(&others(&all[i])))
}

impl Game {
    /// Whether something is "named [name]". It doesn't matter which of several interchangeable names
    /// that is. [CR 201.2, 201.3a]
    pub(crate) fn has_name(&self, c: &Chars, name: &str) -> bool {
        c.is_named(name) || self.synonyms.get(name).is_some_and(|other| c.is_named(other))
    }
    /// What the Oracle card reference says about the card with this name. [CR 111.11]
    pub(crate) fn oracle(&self, name: &str) -> Option<Arc<Chars>> {
        let own = self.cards.iter().map(|c| &c.def);
        let all = self.reference.iter().flat_map(|all| all.iter()).chain(own);
        let mut faces = all.filter(|c| *c.name == *name).map(|c| Arc::new(Chars::of_card(c)));
        faces.next()
    }
    /// The names that `p` can choose if they have to be those of cards like this, and for each what
    /// has then been chosen: the same for interchangeable ones. [CR 201.4, 201.4a, 201.4g]
    ///
    /// Without a card reference, those of the cards that `p` owns: other names would tell them
    /// what their opponents play.
    pub(crate) fn card_names(&self, p: PlayerId, what: &[Filter], s: &Scope) -> Arc<Vec<Offered>> {
        let mine = self.cards.iter().filter(|c| c.owner == p).map(|c| c.def.clone());
        match &self.reference {
            Some(all) => all.names(what, || self.names_among(all, p, what, s)),
            None => Arc::new(self.names_among(&mine.collect(), p, what, s)),
        }
    }
    fn names_among(&self, cards: &Cards, p: PlayerId, what: &[Filter], s: &Scope) -> Vec<Offered> {
        let mut look = self.clone();
        let mut fits = |c: &Arc<Chars>| {
            what.is_empty() || {
                let id = look.new_id();
                let kind = ObjKind::Copy(c.clone());
                look.objects.insert(Object::new(id, kind, Zone::Exile, p, 0));
                look.has_qualities(id.into(), what, s)
            }
        };
        let mut all = Vec::with_capacity(cards.len());
        let printed = what.iter().all(is_printed);
        for def in cards.iter() {
            // There are tens of thousands, and most of them don't have to be made to know this.
            if def.other.is_none() && printed {
                if printed_as(def, what) {
                    all.push((def.name.clone(), def.same_as.as_ref().unwrap_or(&def.name).clone()));
                }
                continue;
            }
            let each = names_on(def).into_iter().filter(|c| fits(c));
            all.extend(
                each.map(|c| (c.name.clone(), c.same_as.as_ref().unwrap_or(&c.name).clone())),
            );
        }
        all.sort_unstable();
        all.dedup();
        all
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn names_that_are_always_the_same_are_found_once() {
        let all = Cards::default();
        let land = [Filter::Not(Box::new(Filter::Type(CardType::Land)))];
        let one = |name: &str| vec![(Arc::from(name), Arc::from(name))];
        let first = all.names(&land, || one("Shock"));
        assert!(Arc::ptr_eq(&first, &all.names(&land, || unreachable!("it is known"))));
        assert_eq!(*all.names(&[], || one("Island")), one("Island"));
        // What depends on the game is asked again each time.
        let tapped = [Filter::Tapped];
        assert_eq!(*all.names(&tapped, || one("Shock")), one("Shock"));
        assert_eq!(*all.names(&tapped, || one("Island")), one("Island"));
    }
}
