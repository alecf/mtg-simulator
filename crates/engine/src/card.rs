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
    /// "You may pay [cost] as you cast this spell"; whether that was done is asked
    /// with `Condition::Paid(name)`. [CR 118.8b]
    OptionalCost {
        name: Slot,
        cost: Vec<Cost>,
        /// It may be paid any number of times.
        #[serde(default)]
        repeat: bool,
    },
    /// "[If only_if,] you may [cost] rather than pay this spell's mana cost." An
    /// empty cost is "without paying its mana cost". [CR 118.9]
    AlternativeCost {
        cost: Vec<Cost>,
        #[serde(default)]
        only_if: Option<Condition>,
    },
    Activated(Arc<Activated>),
    Triggered(Arc<Triggered>),
    /// An ability named by a word. [CR 702.1]
    Keyword(Keyword),
}

/// Keyword abilities that change what the rules themselves do. Having one twice
/// is the same as having it once.
#[derive(Clone, Copy, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
pub enum Keyword {
    /// [CR 702.3]
    Defender,
    /// [CR 702.8]
    Flash,
    /// [CR 702.9]
    Flying,
    /// [CR 702.10]
    Haste,
    /// [CR 702.17]
    Reach,
    /// [CR 702.20]
    Vigilance,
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
    /// "One or more": simultaneous events make it trigger once. [CR 603.2c]
    #[serde(default)]
    pub together: bool,
    /// "This ability triggers only once each turn."
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub per_turn: Option<u32>,
    /// "Do this only once each turn", of something its controller may do. [CR 603.2h]
    #[serde(default)]
    pub do_once: bool,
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
    /// "Whenever [what] becomes the target of [by]". [CR 601.2c]
    Targeted {
        what: Vec<Filter>,
        #[serde(default)]
        by: Vec<Filter>,
    },
    /// "Whenever [what] is tapped for mana". [CR 106.12a]
    TappedForMana {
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
    /// "Whenever [event] causes a triggered ability to trigger". [CR 603.3b]
    Triggers(Box<When>),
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

/// "[count] [what]", chosen while paying. They can be referred to as `slot`.
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Pick {
    pub what: Vec<Filter>,
    #[serde(default = "value_one")]
    pub count: Value,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub slot: Option<Slot>,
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
    /// "[who] adds ..."
    AddManaTo {
        who: Ref,
        mana: Vec<ManaType>,
    },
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
        /// Whose control they enter the battlefield under.
        #[serde(default)]
        under: Under,
        /// They enter the battlefield tapped.
        #[serde(default)]
        tapped: bool,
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
        /// What the new target has to be, if the effect says so.
        #[serde(default)]
        to: Option<Ref>,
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
        /// The order of the choices matters, first to last.
        #[serde(default)]
        ordered: bool,
        slot: Slot,
    },
    /// Remember what is in a slot for the source's linked abilities, which find
    /// it with `Ref::Linked`. [CR 607.1]
    Link(Slot),
    /// Create a delayed triggered ability. [CR 603.7]
    Delayed {
        ability: Arc<Triggered>,
        /// "This turn": it can trigger more than once until then. [CR 603.7b]
        #[serde(default)]
        this_turn: bool,
    },
    /// "[who] may cast [what] without paying its mana cost" while this resolves.
    /// [CR 608.2g]
    CastFree {
        #[serde(default = "you")]
        who: Ref,
        what: Ref,
    },
    /// [CR 104.2b]
    WinGame(Ref),
    /// [CR 104.3e]
    LoseGame(Ref),
    /// "When you do, ..." [CR 603.12]
    Reflexive {
        body: Arc<Body>,
    },
}

/// Whose control permanents enter under. [CR 110.2a]
#[derive(Clone, Copy, PartialEq, Eq, Hash, Debug, Default, Serialize, Deserialize)]
pub enum Under {
    #[default]
    You,
    Owner,
}

/// How the targets of something are changed. [CR 115.7]
#[derive(Clone, Copy, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
pub enum Change {
    /// "Change the target(s)": all of them to others, or none. [CR 115.7a]
    All,
    /// "Change a target". [CR 115.7b]
    One,
    /// "Change any targets" or "choose new targets". [CR 115.7c, 115.7d]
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
    /// The other party to the trigger event: what was dealt damage, or the spell
    /// or ability doing the targeting.
    TriggeringOther,
    /// What the source's other ability put aside. [CR 607.2a]
    Linked(Slot),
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
    /// How many times an optional cost was paid for this. [CR 118.8b]
    TimesPaid(Slot),
    /// How many colors it is, added up. [CR 105.2]
    ColorCount(Ref),
    /// How much of this mana was spent to cast this. [CR 601.2h]
    ManaSpent(ManaType),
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
    /// An optional cost was paid for this. [CR 118.8b]
    Paid(Slot),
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
    /// An ability on the stack.
    TriggeredAbility,
    ActivatedAbility,
    ControlledBy(Ref),
    OwnedBy(Ref),
    Tapped,
    Untapped,
    Attacking,
    Blocking,
    Power(Cmp, Value),
    ManaValue(Cmp, Value),
    /// Something on the stack with this many targets, as chosen. [CR 115.9a]
    TargetCount(Cmp, i32),
    /// Something on the stack that targets one of these. [CR 115.9b]
    Targets(Vec<Filter>),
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
    /// How much mana it adds, if that is always the same.
    pub fn mana_added(&self) -> Option<usize> {
        let mut n = 0;
        for e in &*self.effects {
            n += match e {
                Effect::AddMana(v) | Effect::AddManaTo { mana: v, .. } => v.len(),
                Effect::AddManaOf { count: Value::N(n), .. } => *n as usize,
                Effect::AddManaOf { .. } => return None,
                _ if e.any(&Effect::is_mana) => return None,
                _ => 0,
            };
        }
        self.modes.is_none().then_some(n)
    }
    /// [CR 605.1a]
    fn adds_mana(&self) -> bool {
        self.all_effects().any(|e| e.any(&Effect::is_mana))
    }
    /// Whether an instruction could move a card to or from a library. [CR 605.1a]
    fn moves_library_cards(&self) -> bool {
        let moves = |e: &Effect| match e {
            Effect::Draw { .. } | Effect::Move { to: Zone::Library, .. } => true,
            Effect::Choose { from, .. } => from.contains(&Filter::In(Zone::Library)),
            _ => false,
        };
        self.all_effects().any(|e| e.any(&moves))
    }
}

impl Effect {
    /// Whether `f` holds for this instruction or one nested in it.
    fn any(&self, f: &impl Fn(&Effect) -> bool) -> bool {
        f(self)
            || match self {
                Effect::If { then, or_else, .. }
                | Effect::May { then, or_else, .. }
                | Effect::MayPay { then, or_else, .. } => {
                    then.iter().chain(or_else.iter()).any(|e| e.any(f))
                }
                _ => false,
            }
    }
    fn is_mana(&self) -> bool {
        matches!(self, Effect::AddMana(_) | Effect::AddManaTo { .. } | Effect::AddManaOf { .. })
    }
}

impl Activated {
    /// [CR 605.1a]
    pub fn is_mana_ability(&self) -> bool {
        let library = |c: &Cost| match c {
            Cost::Exile(pick) => pick.what.contains(&Filter::In(Zone::Library)),
            _ => false,
        };
        !self.body.requires_target()
            && self.body.adds_mana()
            && !self.body.moves_library_cards()
            && !self.cost.iter().any(library)
    }
}

impl Triggered {
    /// [CR 605.1b]
    pub fn is_mana_ability(&self) -> bool {
        matches!(self.when, When::TappedForMana { .. })
            && !self.body.requires_target()
            && self.body.adds_mana()
    }
}
