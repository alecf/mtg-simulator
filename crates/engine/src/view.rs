//! Characteristics as the game currently sees them (CR 109.3, 613).
//!
//! These start from the printed values and what the rules grant, such as the mana
//! abilities of basic land types; `layers` applies the continuous effects.

use crate::{
    card::{
        Ability, Activated, Body, CardDef, Cost, Effect, Filter, Keyword, Other, Target, Triggered,
        Value,
    },
    keywords::{self, Named},
    state::PlayerSet,
    types::{
        CardType, CardTypes, Color, ColorSet, Designations, ManaCost, ObjId, Subtype, Supertypes,
    },
};
use serde::{Deserialize, Serialize};
use std::sync::{Arc, LazyLock};

/// Tells the abilities of an object apart while effects add and remove some.
/// Each instance is one of its own. [CR 113.2c]
#[derive(Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash, Debug, Serialize, Deserialize)]
pub struct AbilityId {
    /// The timestamp of the effect that gave it, or 0 if it is its own. [CR 613.7a]
    pub at: u64,
    pub n: u16,
    /// The source of that effect: several objects can have the same timestamp.
    pub by: ObjId,
    /// Abilities of an object with the same number here were given to it together, and can
    /// be linked. [CR 607.1, 607.1a, 607.5]
    pub link: u64,
}

impl AbilityId {
    /// Of an ability that an effect gives. The two numbers make one that no other effect has.
    pub(crate) fn given(at: u64, n: u16, by: ObjId) -> Self {
        AbilityId { at, n, by, link: at << 32 | u64::from(by.0) }
    }
    pub const fn new(at: u64, n: u16) -> Self {
        AbilityId { at, n, by: ObjId(0), link: at }
    }
    /// Where the mana abilities of basic land types begin. [CR 305.6]
    /// Where rules text given by a text-changing effect begins. [CR 612.5]
    pub(crate) const TEXT: u16 = 0x4000;
    /// Where the effects of counters begin.
    pub(crate) const COUNTERS: u16 = 0xc000;
    pub(crate) const INTRINSIC: u16 = 0x8000;
}

/// "{T}: Add one mana of this color." [CR 305.6]
pub(crate) fn tap_for(color: Color) -> Ability {
    let effects = [Effect::AddMana(vec![color.into()])].into();
    let body = Body { effects, ..Body::default() };
    Ability::Activated(Arc::new(Activated::new(vec![Cost::Tap], Arc::new(body))))
}

#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
pub struct Chars {
    pub name: Arc<str>,
    pub mana_cost: Option<ManaCost>,
    pub colors: ColorSet,
    pub supertypes: Supertypes,
    pub types: CardTypes,
    pub subtypes: Vec<Subtype>,
    pub abilities: Vec<Ability>,
    /// Which each of the abilities is, if effects have changed them.
    pub(crate) ids: Option<Vec<AbilityId>>,
    /// When it began to be a copy, or 0. Its own abilities are from then. [CR 613.7a]
    pub(crate) since: u64,
    /// Abilities that nothing can give it. [CR 113.11]
    pub(crate) cant_have: Vec<Keyword>,
    /// Who has goaded it. [CR 701.15b, 701.15c]
    pub goaded_by: PlayerSet,
    pub designations: Designations,
    pub power: Option<i32>,
    pub toughness: Option<i32>,
    /// Before anything was added to them or they were switched, if that has happened.
    /// [CR 208.4a, 208.4b]
    pub(crate) base: Option<(Option<i32>, Option<i32>)>,
    /// [CR 306.5]
    pub loyalty: Option<i32>,
    pub defense: Option<i32>,
    /// What else this object could be.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub other: Option<Arc<Sides>>,
}

/// How the sets of characteristics of one object belong together.
#[derive(Clone, Copy, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
pub enum Layout {
    /// The faces of a nonmodal double-faced object. [CR 712.2]
    Back,
    /// The faces of a modal one. [CR 712.3]
    Modal,
    /// [CR 716.2]
    Adventure,
    /// [CR 721.2]
    Omen,
    /// The halves, each by itself. The object's own characteristics are both combined.
    /// [CR 709.4]
    Split,
    /// [CR 719.2]
    Prototype,
}
impl Layout {
    /// Whether it is double-faced. That isn't something that a copy has, unless it is made as one.
    /// [CR 707.8, 712.1]
    pub fn is_double_faced(self) -> bool {
        matches!(self, Layout::Back | Layout::Modal)
    }
    /// Whether what a spell was cast as is what the permanent will be. [CR 712.10, 719.3b]
    pub(crate) fn lasts(self) -> bool {
        self.is_double_faced() || self == Layout::Prototype
    }
}

/// The sets of characteristics besides the ordinary one: a back face, an Adventure, or the two
/// halves of a split card. `Object::side` says which is in use: 0 for the ordinary one, or n
/// for the nth of these.
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
pub struct Sides {
    pub layout: Layout,
    pub each: Vec<Arc<Chars>>,
    /// Of a token or a copy of a spell: its ordinary characteristics are those of the back face,
    /// which was up when it was made, and this is its front face. [CR 707.8a, 707.10g]
    #[serde(default, skip_serializing_if = "crate::card::is_false")]
    pub reversed: bool,
}

impl Chars {
    /// With everything that is printed on the card, which is one card. [CR 709.2, 716.2c, 721.2c]
    /// [CR 709.4, 712.6, 716.2, 719.2, 721.2]
    pub fn of_card(def: &CardDef) -> Self {
        let own = Self::printed(def);
        let Some(other) = &def.other else { return own };
        let one = |d: &CardDef| vec![Arc::new(Self::printed(d))];
        let (layout, each) = match &**other {
            Other::Back(d) => (Layout::Back, one(d)),
            Other::Modal(d) => (Layout::Modal, one(d)),
            Other::Adventure(d) => (Layout::Adventure, one(d)),
            Other::Omen(d) => (Layout::Omen, one(d)),
            Other::Split(d) => {
                let right = Self::printed(d);
                let both = own.combined(&right);
                let each = vec![Arc::new(own), Arc::new(right)];
                let sides = Sides { layout: Layout::Split, each, reversed: false };
                return Chars { other: Some(Arc::new(sides)), ..both };
            }
            // [CR 719.3b, 719.5, 105.2]
            Other::Prototype { mana_cost, power, toughness } => {
                let def = CardDef {
                    mana_cost: Some(mana_cost.clone()),
                    power: Some(*power),
                    toughness: Some(*toughness),
                    ..def.clone()
                };
                (Layout::Prototype, one(&def))
            }
        };
        Chars { other: Some(Arc::new(Sides { layout, each, reversed: false })), ..own }
    }
    /// Both halves of a split card together, this one the left. It has two names, which are
    /// told apart by " // ". A fused spell is this too, so that it does what the left half says first.
    /// [CR 702.102b, 702.102c, 702.102d, 709.4d]
    /// [CR 709.4, 709.4a, 709.4b, 709.4c]
    fn combined(&self, right: &Chars) -> Self {
        let costs = [&self.mana_cost, &right.mana_cost].into_iter().flatten();
        let symbols: Vec<_> = costs.flat_map(|c| c.0.iter().copied()).collect();
        let more = right.subtypes.iter().filter(|s| !self.subtypes.contains(s));
        Chars {
            name: format!("{} // {}", self.name, right.name).into(),
            mana_cost: (!symbols.is_empty()).then_some(ManaCost(symbols)),
            colors: self.colors.union(right.colors),
            types: self.types.union(right.types),
            supertypes: self.supertypes.union(right.supertypes),
            subtypes: self.subtypes.iter().chain(more).copied().collect(),
            abilities: [&self.abilities[..], &right.abilities[..]].concat(),
            ..self.clone()
        }
    }
    /// Whether this is one of its names. [CR 201.2, 709.4a]
    pub fn is_named(&self, name: &str) -> bool {
        !name.is_empty() && (&*self.name == name || self.name.split(" // ").any(|n| n == name))
    }
    /// [CR 107.13]
    pub fn printed(def: &CardDef) -> Self {
        let mut abilities = keywords::printed(&def.abilities);
        // A land with a basic land type has a mana ability for it. [CR 305.6]
        if def.types.contains(CardType::Land) {
            let colors = def.subtypes.iter().filter_map(|s| s.basic_land_color());
            abilities.extend(colors.map(tap_for));
        }
        Chars {
            name: def.name.clone(),
            mana_cost: def.mana_cost.clone(),
            // [CR 105.2, 105.2a, 105.2c, 202.2]
            colors: def
                .mana_cost
                .as_ref()
                .map_or(ColorSet::EMPTY, ManaCost::colors)
                .union(def.color_indicator.unwrap_or_default()),
            supertypes: def.supertypes,
            types: def.types,
            subtypes: def.subtypes.clone(),
            abilities,
            ids: None,
            since: 0,
            cant_have: vec![],
            goaded_by: PlayerSet::NONE,
            designations: Designations::EMPTY,
            power: def.power,
            toughness: def.toughness,
            base: None,
            loyalty: def.loyalty,
            defense: def.defense,
            other: None,
        }
    }

    pub(crate) fn keep_base(&mut self) {
        self.base.get_or_insert((self.power, self.toughness));
    }
    /// Base power and toughness. [CR 208.4b]
    pub fn base_power_toughness(&self) -> (Option<i32>, Option<i32>) {
        self.base.unwrap_or((self.power, self.toughness))
    }

    pub fn is(&self, t: CardType) -> bool {
        self.types.contains(t)
    }

    /// Of an ability on the stack: "no other characteristics". [CR 602.2a, 603.3]
    pub fn none() -> Self {
        Chars {
            name: "".into(),
            mana_cost: None,
            colors: ColorSet::EMPTY,
            supertypes: Supertypes::EMPTY,
            types: CardTypes::EMPTY,
            subtypes: vec![],
            abilities: vec![],
            ids: None,
            since: 0,
            cant_have: vec![],
            goaded_by: PlayerSet::NONE,
            designations: Designations::EMPTY,
            power: None,
            toughness: None,
            base: None,
            loyalty: None,
            defense: None,
            other: None,
        }
    }

    /// Of something face down for which nothing else is listed: a 2/2 creature with no
    /// text, no name, no subtypes, and no mana cost. [CR 708.2a]
    pub fn face_down() -> Self {
        let types = [CardType::Creature].into_iter().collect();
        Chars { types, power: Some(2), toughness: Some(2), ..Self::none() }
    }

    /// The same with ward {2}: disguised or cloaked. [CR 701.58a, 702.168a]
    pub fn disguised() -> Self {
        static WARD: LazyLock<Vec<Ability>> =
            LazyLock::new(|| keywords::spelled_out(&[Named::ward(2)]));
        Chars { abilities: WARD.clone(), ..Self::face_down() }
    }

    /// Of an emblem. [CR 114.3]
    pub fn emblem(name: Option<Arc<str>>, abilities: &[Ability]) -> Self {
        Chars {
            name: name.unwrap_or_default(),
            abilities: keywords::spelled_out(abilities),
            ..Self::none()
        }
    }

    pub(crate) fn ability_id(&self, i: usize) -> AbilityId {
        self.ids.as_ref().map_or(AbilityId::new(self.since, i as u16), |ids| ids[i])
    }
    /// Where the ability is now, if it still has it.
    pub(crate) fn position(&self, id: AbilityId) -> Option<usize> {
        (0..self.abilities.len()).find(|i| self.ability_id(*i) == id)
    }
    fn ids_mut(&mut self) -> &mut Vec<AbilityId> {
        let (n, at) = (self.abilities.len() as u16, self.since);
        self.ids.get_or_insert_with(|| (0..n).map(|n| AbilityId::new(at, n)).collect())
    }
    /// Unless it can't have it. [CR 113.11]
    pub(crate) fn gain(&mut self, a: Ability, id: AbilityId) {
        if self.cant_have.iter().any(|k| a.is(*k)) {
            return;
        }
        let means = a.means().to_vec();
        for (n, a) in (id.n..).zip(std::iter::once(a).chain(means)) {
            self.ids_mut().push(AbilityId { n, ..id });
            self.abilities.push(a);
        }
    }
    /// A keyword ability and what it means are lost together.
    pub(crate) fn lose(&mut self, which: impl Fn(AbilityId, &Ability) -> bool) {
        let ids = std::mem::take(self.ids_mut());
        let all = std::mem::take(&mut self.abilities);
        let (mut abilities, mut left) = (vec![], vec![]);
        for i in keywords::places(&all) {
            if !i.clone().any(|i| which(ids[i], &all[i])) {
                abilities.extend_from_slice(&all[i.clone()]);
                left.extend_from_slice(&ids[i]);
            }
        }
        (self.abilities, self.ids) = (abilities, Some(left));
    }
    /// The keyword ability that the one here is what is meant by. [CR 702.29f]
    pub(crate) fn keyword_of(&self, i: usize) -> Option<Keyword> {
        let place = keywords::places(&self.abilities).find(|p| p.contains(&i))?;
        self.abilities[place.start].word()
    }

    /// Whether it has continuous effects on what is on the battlefield.
    pub(crate) fn has_statics(&self) -> bool {
        self.abilities.iter().any(|a| matches!(a, Ability::Static(_)))
    }

    /// Having it twice is the same.
    /// [CR 702.8b, 702.10d, 702.15f, 702.17c, 702.20c, 702.80d, 702.90f]
    pub fn has(&self, k: Keyword) -> bool {
        self.abilities.contains(&Ability::Keyword(k))
    }
    /// "With [keyword]": that or a variant of it. [CR 702.1d]
    pub fn with(&self, k: Keyword) -> bool {
        self.abilities.iter().any(|a| a.is(k))
    }

    /// [CR 202.3]
    pub fn mana_value(&self, x: u32) -> u32 {
        self.mana_cost.as_ref().map_or(0, |c| c.mana_value(x))
    }

    /// Activated abilities with their positions in the list of all abilities.
    pub fn activated(&self) -> impl Iterator<Item = (usize, &Arc<Activated>)> {
        self.abilities.iter().enumerate().filter_map(|(i, a)| match a {
            Ability::Activated(a) => Some((i, a)),
            _ => None,
        })
    }
    pub fn triggered(&self) -> impl Iterator<Item = (usize, &Arc<Triggered>)> {
        self.abilities.iter().enumerate().filter_map(|(i, a)| match a {
            Ability::Triggered(a) => Some((i, a)),
            _ => None,
        })
    }
    /// The instructions of an instant or sorcery, or the target of an Aura spell.
    /// [CR 113.3a, 115.1b, 303.4a]
    /// What it is announced with and does as it resolves, in this order.
    pub fn spells(&self) -> Vec<Arc<Body>> {
        let written = self.abilities.iter().enumerate().filter_map(|(i, a)| match a {
            Ability::Spell(b) => Some(b.given_with(self.ability_id(i).link)),
            _ => None,
        });
        let mut written: Vec<_> = written.collect();
        written.sort_by_key(|b| !b.first); // [CR 702.174j]
        if self.is_aura() {
            let what = self.enchants();
            let target =
                Target { what, min: Value::N(1), max: Value::N(1), divide: None, by: None };
            let aura = Arc::new(Body { targets: vec![target], ..Body::default() });
            return std::iter::once(aura).chain(written).collect();
        }
        written
    }
    pub fn is_aura(&self) -> bool {
        self.types.contains(CardType::Enchantment) && self.subtypes.iter().any(|s| s.is_aura())
    }
    /// Whether it has this subtype.
    pub(crate) fn is_a(&self, subtype: &str) -> bool {
        self.subtypes.iter().any(|s| s.name() == subtype)
    }
    /// [CR 310.12]
    pub fn is_siege(&self) -> bool {
        self.is(CardType::Battle) && self.is_a("Siege")
    }
    /// All that its enchant abilities ask for. [CR 702.5c]
    pub(crate) fn enchants(&self) -> Vec<Filter> {
        let each = self.abilities.iter().filter_map(|a| match a {
            Ability::Enchant(f) => Some(&f[..]),
            _ => None,
        });
        each.flatten().cloned().collect()
    }
}
