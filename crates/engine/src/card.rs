//! Card definitions: what is printed on a card, and the ability language.
//!
//! These types *are* the card file format (see docs/CARD_FORMAT.md). Everything
//! here is immutable data; nothing refers to a running game.

use crate::{
    state::{Step, Zone},
    types::{
        CardType, CardTypes, Color, ColorSet, ManaCost, ManaType, Subtype, Supertype, Supertypes,
    },
};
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

/// The general categories of abilities. [CR 113.3]
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
pub enum Ability {
    /// What an instant or sorcery does when it resolves. [CR 113.3a]
    Spell(Arc<Body>),
    /// "As an additional cost to cast this spell, ..." [CR 118.8]
    AdditionalCost(Vec<Cost>),
    Activated(Arc<Activated>),
    Triggered(Arc<Triggered>),
}

/// The part of a spell or ability that is announced and then carried out.
/// `Target(n)` in the effects means the `n`th entry of `targets`.
#[derive(Clone, PartialEq, Eq, Hash, Debug, Default, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Body {
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub targets: Vec<Target>,
    #[serde(default)]
    pub effects: Effects,
    /// "Choose one —". Each mode has its own targets and effects. [CR 700.2]
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub modes: Option<Modes>,
}

#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Modes {
    #[serde(default = "one")]
    pub min: u32,
    #[serde(default = "one")]
    pub max: u32,
    /// "You may choose the same mode more than once." [CR 700.2d]
    #[serde(default)]
    pub repeat: bool,
    pub options: Vec<Arc<Body>>,
}

fn one() -> u32 {
    1
}

/// One instance of the word "target". [CR 115.1, 601.2c]
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Target {
    pub what: Vec<Filter>,
    #[serde(default = "value_one")]
    pub min: Value,
    #[serde(default = "value_one")]
    pub max: Value,
    /// An amount divided among these targets on announcement. [CR 601.2d]
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub divide: Option<Value>,
}

fn value_one() -> Value {
    Value::N(1)
}

/// "[Cost]: [Effect.]" [CR 602.1]
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Activated {
    pub cost: Vec<Cost>,
    pub body: Arc<Body>,
    /// "Activate only as a sorcery." [CR 602.5d]
    #[serde(default)]
    pub sorcery_speed: bool,
    /// "Activate only once each turn" and the like. [CR 602.5b]
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub per_turn: Option<u32>,
    /// Where it can be activated from. [CR 113.6]
    #[serde(default = "battlefield")]
    pub zone: Zone,
}

fn battlefield() -> Zone {
    Zone::Battlefield
}

/// "When/Whenever/At [event], if [condition], [effect]." [CR 603.1]
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Triggered {
    pub when: When,
    /// The intervening "if". [CR 603.4]
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub only_if: Option<Condition>,
    pub body: Arc<Body>,
    #[serde(default = "battlefield")]
    pub zone: Zone,
}

/// A trigger event. Filters are matched with the ability's controller as "you".
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
pub enum When {
    /// An object changes zones: enters, dies, leaves. [CR 603.6]
    Moves {
        #[serde(default)]
        what: Vec<Filter>,
        #[serde(default)]
        from: Option<Zone>,
        #[serde(default)]
        to: Option<Zone>,
    },
    /// "At the beginning of [whose] [step]". [CR 603.2b]
    Step {
        step: Step,
        whose: Ref,
    },
    /// "Whenever [who] casts [what]". [CR 601.2i]
    Casts {
        who: Ref,
        #[serde(default)]
        what: Vec<Filter>,
    },
    /// "Whenever [what] attacks". [CR 508.3a]
    Attacks {
        what: Vec<Filter>,
    },
    /// "Whenever [source] deals [combat] damage to [to]".
    Damage {
        source: Vec<Filter>,
        to: Vec<Filter>,
        #[serde(default)]
        combat_only: bool,
    },
    GainsLife {
        who: Ref,
    },
    LosesLife {
        who: Ref,
    },
    Draws {
        who: Ref,
    },
    /// "Whenever [what] becomes tapped". [CR 603.2e]
    Tapped {
        what: Vec<Filter>,
    },
    /// A state trigger. [CR 603.8]
    State(Condition),
}

/// One component of a cost. [CR 118.1]
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
pub enum Cost {
    Mana(ManaCost),
    /// `{T}` [CR 107.5]
    Tap,
    /// Pay life. [CR 118.3b]
    Life(Value),
    Sacrifice(Pick),
    Discard(Pick),
    Exile(Pick),
    TapUntapped(Pick),
}

/// "[count] [what]", chosen while paying.
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Pick {
    pub what: Vec<Filter>,
    #[serde(default = "value_one")]
    pub count: Value,
}

/// Names something an effect stores for later instructions.
pub type Slot = Arc<str>;

pub type Effects = Arc<[Effect]>;

/// One instruction of a spell or ability. `who` is a set of players, `what` a set
/// of objects; each instruction affects all of them at once.
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
pub enum Effect {
    /// "Add ..." [CR 106.4]
    AddMana(Vec<ManaType>),
    /// "Add [n] mana of any one color" or in any combination of these.
    AddManaOf {
        choices: Vec<ManaType>,
        #[serde(default = "value_one")]
        count: Value,
    },
    /// The source deals damage. [CR 120.2b]
    Damage {
        #[serde(default = "this")]
        source: Ref,
        to: Ref,
        amount: Value,
    },
    GainLife {
        who: Ref,
        amount: Value,
    },
    LoseLife {
        who: Ref,
        amount: Value,
    },
    Draw {
        who: Ref,
        #[serde(default = "value_one")]
        count: Value,
    },
    /// Each player chooses that many cards of theirs. [CR 701.9b]
    Discard {
        who: Ref,
        #[serde(default = "value_one")]
        count: Value,
    },
    Destroy(Ref),
    /// [CR 701.21]
    Sacrifice {
        who: Ref,
        what: Vec<Filter>,
        #[serde(default = "value_one")]
        count: Value,
    },
    /// Move objects. New objects are stored in `slot`.
    Move {
        what: Ref,
        to: Zone,
        #[serde(default)]
        bottom: bool,
        #[serde(default)]
        slot: Option<Slot>,
    },
    /// [CR 701.6]
    Counter(Ref),
    Tap(Ref),
    Untap(Ref),
    /// "Copy [spell or ability]. You may choose new targets." [CR 707.10]
    Copy {
        what: Ref,
        #[serde(default)]
        new_targets: bool,
    },
    /// "Change the target(s) of" or "choose new targets for". [CR 115.7]
    ChangeTargets {
        what: Ref,
        how: Change,
    },
    If {
        cond: Condition,
        then: Effects,
        #[serde(default)]
        or_else: Effects,
    },
    /// "[who] may [then]. If they don't, [or_else]." [CR 603.5]
    May {
        #[serde(default = "you")]
        who: Ref,
        then: Effects,
        #[serde(default)]
        or_else: Effects,
    },
    /// "[who] may pay [cost]. If they do, [then]. If they don't, [or_else]."
    /// "Counter it unless its controller pays" is `or_else: [Counter(...)]`.
    MayPay {
        #[serde(default = "you")]
        who: Ref,
        cost: Vec<Cost>,
        #[serde(default)]
        then: Effects,
        #[serde(default)]
        or_else: Effects,
    },
    /// Choose objects without targeting; store them in `slot`. [CR 608.2d]
    Choose {
        #[serde(default = "you")]
        who: Ref,
        from: Vec<Filter>,
        #[serde(default = "value_one")]
        min: Value,
        #[serde(default = "value_one")]
        max: Value,
        slot: Slot,
    },
    /// Create a delayed triggered ability. [CR 603.7]
    Delayed {
        ability: Arc<Triggered>,
    },
    /// "When you do, ..." [CR 603.12]
    Reflexive {
        body: Arc<Body>,
    },
}

/// How the targets of something are changed. [CR 115.7]
#[derive(Clone, Copy, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
pub enum Change {
    /// "Change the target(s)": all of them to others, or none. [CR 115.7a]
    All,
    /// "Choose new targets". [CR 115.7d]
    New,
}

fn this() -> Ref {
    Ref::This
}
fn you() -> Ref {
    Ref::You
}

/// A set of objects and players.
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
pub enum Ref {
    /// The spell, or the source of the ability. [CR 113.7]
    This,
    You,
    Opponents,
    Players,
    /// Those that are still legal. [CR 608.2b]
    Target(usize),
    Controller(Box<Ref>),
    Owner(Box<Ref>),
    /// Everything matching.
    All(Vec<Filter>),
    /// The object the trigger event was about, as it was then.
    Triggering,
    /// What that object became, if it changed zones. [CR 400.7e]
    TriggeringNow,
    /// The player the trigger event was about.
    TriggeringPlayer,
    Slot(Slot),
}

/// A number computed from the game. [CR 608.2h]
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
pub enum Value {
    N(i32),
    /// The announced value of X. [CR 107.3a]
    X,
    /// How many objects or players there are.
    Count(Ref),
    /// Added up, if there are several objects.
    Power(Ref),
    Toughness(Ref),
    ManaValue(Ref),
    Life(Ref),
    HandSize(Ref),
    /// The amount of the trigger event: damage dealt, life gained.
    TriggeringAmount,
    /// This recipient's share of the amount divided on announcement. [CR 601.2d]
    Divided,
    Sum(Vec<Value>),
    Times(i32, Box<Value>),
}

#[derive(Clone, Copy, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
pub enum Cmp {
    Eq,
    Le,
    Ge,
}

impl Cmp {
    pub fn holds(self, a: i32, b: i32) -> bool {
        match self {
            Cmp::Eq => a == b,
            Cmp::Le => a <= b,
            Cmp::Ge => a >= b,
        }
    }
}

#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
pub enum Condition {
    Compare(Value, Cmp, Value),
    /// Something matches.
    Exists(Vec<Filter>),
    /// The object matches; with last-known information if it has left.
    Is(Ref, Vec<Filter>),
    /// It is this player's turn.
    TurnOf(Ref),
    Not(Box<Condition>),
}

/// A quality an object or player may have. A list means all of them.
///
/// Objects are looked for on the battlefield unless `In` names another zone.
/// [CR 109.2, 115.2]
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
pub enum Filter {
    /// Players match only filters that mention them.
    Player,
    Opponent,
    /// "Any target": a creature, player, planeswalker, or battle. [CR 115.4]
    AnyTarget,
    In(Zone),
    Type(CardType),
    Supertype(Supertype),
    Subtype(Subtype),
    Color(Color),
    Colorless,
    /// A spell, as opposed to an ability on the stack. [CR 113.9]
    Spell,
    ControlledBy(Ref),
    OwnedBy(Ref),
    Tapped,
    Untapped,
    Attacking,
    Blocking,
    Power(Cmp, Value),
    ManaValue(Cmp, Value),
    /// The source itself.
    This,
    /// "Another": anything but the source.
    Other,
    /// One of these. "Any other target" is `Not(Among(Target(0)))`.
    Among(Ref),
    Not(Box<Filter>),
    OneOf(Vec<Filter>),
}

impl Body {
    fn all_effects(&self) -> impl Iterator<Item = &Effect> {
        let modes = self.modes.iter().flat_map(|m| &m.options);
        self.effects.iter().chain(modes.flat_map(|b| b.effects.iter()))
    }
    /// Whether it uses the word "target". [CR 115.6]
    pub fn requires_target(&self) -> bool {
        let modes = self.modes.iter().flat_map(|m| &m.options);
        !self.targets.is_empty() || modes.into_iter().any(|b| !b.targets.is_empty())
    }
    /// [CR 605.1a]
    fn adds_mana(&self) -> bool {
        fn any(v: &[Effect]) -> bool {
            v.iter().any(|e| match e {
                Effect::AddMana(_) | Effect::AddManaOf { .. } => true,
                Effect::If { then, or_else, .. }
                | Effect::May { then, or_else, .. }
                | Effect::MayPay { then, or_else, .. } => any(then) || any(or_else),
                _ => false,
            })
        }
        self.all_effects().any(|e| any(std::slice::from_ref(e)))
    }
    /// Whether an instruction could move a card to or from a library. [CR 605.1a]
    fn moves_library_cards(&self) -> bool {
        fn any(v: &[Effect]) -> bool {
            v.iter().any(|e| match e {
                Effect::Draw { .. } | Effect::Move { to: Zone::Library, .. } => true,
                Effect::If { then, or_else, .. }
                | Effect::May { then, or_else, .. }
                | Effect::MayPay { then, or_else, .. } => any(then) || any(or_else),
                _ => false,
            })
        }
        self.all_effects().any(|e| any(std::slice::from_ref(e)))
    }
}

impl Activated {
    /// [CR 605.1a]
    pub fn is_mana_ability(&self) -> bool {
        !self.body.requires_target() && self.body.adds_mana() && !self.body.moves_library_cards()
    }
}
