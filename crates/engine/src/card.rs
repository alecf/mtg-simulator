//! Card definitions: what is printed on a card, and the ability language.
//!
//! These types *are* the card file format (see docs/CARD_FORMAT.md). Everything
//! here is immutable data; nothing refers to a running game.

use crate::types::{CardTypes, ColorSet, ManaCost, ManaType, Subtype, Supertypes};
use serde::{Deserialize, Serialize};
use std::sync::Arc;

/// One card as printed. Fields that are absent on the card are left out.
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct CardDef {
    pub name: Arc<str>,
    /// Absent means "no mana cost", which is unpayable. [CR 118.6, 202.1b]
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub mana_cost: Option<ManaCost>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub color_indicator: Option<ColorSet>,
    #[serde(default, skip_serializing_if = "Supertypes::is_empty")]
    pub supertypes: Supertypes,
    pub types: CardTypes,
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub subtypes: Vec<Subtype>,
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub abilities: Vec<Ability>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub power: Option<i32>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub toughness: Option<i32>,
}

#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
pub enum Ability {
    Activated(Activated),
}

/// "[Cost]: [Effect.]" [CR 602.1]
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Activated {
    pub cost: Vec<Cost>,
    pub effects: Arc<[Effect]>,
}

/// One component of a cost. [CR 118.1]
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
pub enum Cost {
    Mana(ManaCost),
    /// `{T}` [CR 107.5]
    Tap,
}

/// One instruction of a spell or ability.
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
pub enum Effect {
    /// "Add ..." [CR 106.4]
    AddMana(Vec<ManaType>),
}

impl Activated {
    /// [CR 605.1a]
    pub fn is_mana_ability(&self) -> bool {
        self.effects.iter().any(|e| matches!(e, Effect::AddMana(_)))
    }
    pub fn has_tap_cost(&self) -> bool {
        self.cost.contains(&Cost::Tap)
    }
}
