//! Characteristics as the game currently sees them (CR 109.3, 613).
//!
//! A `View` is a pure function of the state. Until continuous effects exist the
//! only thing it adds to the printed values is what the rules grant, such as the
//! mana abilities of basic land types.

use crate::{
    card::{Ability, Activated, Body, CardDef, Cost, Effect, Keyword, Triggered},
    state::Zone,
    types::{CardType, CardTypes, ColorSet, ManaCost, Subtype, Supertypes},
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
}

impl Chars {
    pub fn printed(def: &CardDef) -> Self {
        let mut abilities = def.abilities.clone();
        // A land with a basic land type has a mana ability for it. [CR 305.6]
        if def.types.contains(CardType::Land) {
            abilities.extend(def.subtypes.iter().filter_map(|s| s.basic_land_color()).map(|c| {
                Ability::Activated(Arc::new(Activated {
                    cost: vec![Cost::Tap],
                    body: Arc::new(Body {
                        effects: [Effect::AddMana(vec![c.into()])].into(),
                        ..Body::default()
                    }),
                    sorcery_speed: false,
                    per_turn: None,
                    zone: Zone::Battlefield,
                }))
            }));
        }
        Chars {
            name: def.name.clone(),
            mana_cost: def.mana_cost.clone(),
            // [CR 105.2, 202.2]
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
        }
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
    /// The instructions of an instant or sorcery. [CR 113.3a]
    pub fn spell(&self) -> Option<&Arc<Body>> {
        self.abilities.iter().find_map(|a| match a {
            Ability::Spell(b) => Some(b),
            _ => None,
        })
    }
}
