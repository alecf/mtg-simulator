//! Characteristics as the game currently sees them (CR 109.3, 613).
//!
//! A `View` is a pure function of the state. Until continuous effects exist the
//! only thing it adds to the printed values is what the rules grant, such as the
//! mana abilities of basic land types.

use crate::{
    card::{
        Ability, Activated, Body, CardDef, Cost, Effect, Filter, Keyword, Target, Triggered, Value,
    },
    state::Zone,
    types::{
        CardType, CardTypes, ColorSet, Counters, DEFENSE, LOYALTY, ManaCost, Subtype, Supertypes,
    },
};
use serde::{Deserialize, Serialize};
use std::sync::Arc;

#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
pub struct Chars {
    pub name: Arc<str>,
    pub mana_cost: Option<ManaCost>,
    pub colors: ColorSet,
    pub supertypes: Supertypes,
    pub types: CardTypes,
    pub subtypes: Vec<Subtype>,
    pub abilities: Vec<Ability>,
    pub power: Option<i32>,
    pub toughness: Option<i32>,
    /// [CR 306.5]
    pub loyalty: Option<i32>,
    pub defense: Option<i32>,
}

impl Chars {
    /// [CR 107.13]
    pub fn printed(def: &CardDef) -> Self {
        let mut abilities = def.abilities.clone();
        // A land with a basic land type has a mana ability for it. [CR 305.6]
        if def.types.contains(CardType::Land) {
            abilities.extend(def.subtypes.iter().filter_map(|s| s.basic_land_color()).map(|c| {
                let effects = [Effect::AddMana(vec![c.into()])].into();
                let body = Body { effects, ..Body::default() };
                Ability::Activated(Arc::new(Activated::new(vec![Cost::Tap], Arc::new(body))))
            }));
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
            power: def.power,
            toughness: def.toughness,
            loyalty: def.loyalty,
            defense: def.defense,
        }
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
            power: None,
            toughness: None,
            loyalty: None,
            defense: None,
        }
    }

    /// Of an emblem. [CR 114.3]
    pub fn emblem(abilities: Vec<Ability>) -> Self {
        Chars { abilities, ..Self::none() }
    }

    /// With the effects of its counters; `None` if there are none.
    pub(crate) fn with_counters(&self, counters: &Counters, zone: Zone) -> Option<Self> {
        // [CR 306.5c]
        let walker = zone == Zone::Battlefield && self.is(CardType::Planeswalker);
        // [CR 310.4c]
        let battle = zone == Zone::Battlefield && self.is(CardType::Battle);
        if counters.is_empty() && !walker && !battle {
            return None;
        }
        let mut c = self.clone();
        // [CR 122.1b, 613.1f]
        let keywords = counters.keys().filter_map(Keyword::from_counter);
        c.abilities.extend(keywords.map(Ability::Keyword));
        // [CR 122.1a, 613.4c]
        for (kind, n) in counters {
            if let Some((p, t)) = kind.power_toughness() {
                c.power = c.power.map(|x| x + p * *n as i32);
                c.toughness = c.toughness.map(|x| x + t * *n as i32);
            }
        }
        if walker {
            c.loyalty = Some(counters.get(&*LOYALTY).map_or(0, |n| *n as i32));
        }
        if battle {
            c.defense = Some(counters.get(&*DEFENSE).map_or(0, |n| *n as i32));
        }
        Some(c)
    }

    pub fn has(&self, k: Keyword) -> bool {
        self.abilities.contains(&Ability::Keyword(k))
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
    pub fn spell(&self) -> Option<Arc<Body>> {
        if self.is_aura() {
            let what = self.enchants();
            let target =
                Target { what, min: Value::N(1), max: Value::N(1), divide: None, by: None };
            return Some(Arc::new(Body { targets: vec![target], ..Body::default() }));
        }
        self.abilities.iter().find_map(|a| match a {
            Ability::Spell(b) => Some(b.clone()),
            _ => None,
        })
    }
    pub fn is_aura(&self) -> bool {
        self.types.contains(CardType::Enchantment) && self.subtypes.iter().any(|s| s.is_aura())
    }
    /// [CR 310.12]
    pub fn is_siege(&self) -> bool {
        self.is(CardType::Battle) && self.subtypes.iter().any(|s| s.name() == "Siege")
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
