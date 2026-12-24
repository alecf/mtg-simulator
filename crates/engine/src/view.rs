//! Characteristics as the game currently sees them (CR 109.3, 613).
//!
//! These start from the printed values and what the rules grant, such as the mana
//! abilities of basic land types; `layers` applies the continuous effects.

use crate::{
    card::{
        Ability, Activated, Body, CardDef, Cost, Effect, Filter, Keyword, Target, Triggered, Value,
    },
    keywords::{self, Named, Written},
    state::PlayerSet,
    types::{
        CardType, CardTypes, Color, ColorSet, Designations, ManaCost, ObjId, Subtype, Supertypes,
    },
};
use serde::{Deserialize, Serialize};
use std::sync::{Arc, LazyLock};

/// Tells the abilities of an object apart while effects add and remove some.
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
}

impl Chars {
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
        static WARD: LazyLock<Vec<Ability>> = LazyLock::new(|| {
            let ward = Written {
                word: Keyword::Ward,
                cost: vec![Cost::Mana("{2}".parse().expect("valid"))],
                n: None,
                what: vec![],
                spares: vec![],
                ability: None,
                below: vec![],
                name: None,
            };
            let ward = Named::try_from(ward).expect("ward needs only a cost");
            keywords::spelled_out(&[Ability::Named(Arc::new(ward))])
        });
        Chars { abilities: WARD.clone(), ..Self::face_down() }
    }

    /// Of an emblem. [CR 114.3]
    pub fn emblem(abilities: &[Ability]) -> Self {
        Chars { abilities: keywords::spelled_out(abilities), ..Self::none() }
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
        let written = self.abilities.iter().filter_map(|a| match a {
            Ability::Spell(b) => Some(b.clone()),
            _ => None,
        });
        if self.is_aura() {
            let what = self.enchants();
            let target =
                Target { what, min: Value::N(1), max: Value::N(1), divide: None, by: None };
            let aura = Arc::new(Body { targets: vec![target], ..Body::default() });
            return std::iter::once(aura).chain(written).collect();
        }
        written.collect()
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
