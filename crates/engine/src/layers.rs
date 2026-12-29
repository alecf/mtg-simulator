//! Continuous effects and the order in which they apply (CR 611, 613).
//!
//! Characteristics are worked out in place: every object starts from its own values, and
//! the effects are applied to `Object::current` one after the other. Filters, values, and
//! conditions therefore always see the state in between, which is what decides whether an
//! effect exists, what it applies to, and what it does.

use crate::{
    bounds::Capped,
    calm::Looks,
    card::{
        Ability, Affected, Cant, Chosen, Condition, Cost, Except, Filter, HandSize, Keyword,
        Modify, Ref, Slot, Stat, Static, Until, Value, When,
    },
    eval::{Paying, Scope},
    event::Event,
    keywords::{self, spelled_out, written},
    kinds::{Has, Kinds},
    state::{Game, ObjKind, Object, Slots, Step, Zone},
    types::{
        CardType, CardTypes, Color, DEFENSE, Designations, Entity, HONE, LOYALTY, ObjId, PlayerId,
        Subtype, SubtypeKind,
    },
    view::{AbilityId, Chars, Layout, Sides, tap_for},
    words::{self, Word},
};
use serde::{Deserialize, Serialize};
use std::{borrow::Cow, cell::Cell, collections::BTreeSet, sync::Arc};

/// What the object is called in numbers that differ between those affected: "each has
/// power equal to its mana value".
pub(crate) const IT: &str = "it";

/// The turn in which an effect began that matters only later, in its numbers.
pub(crate) const BEGAN: &str = "#began";

/// What the effect affects, in the condition for how long it lasts: a spell, and then the
/// permanent it becomes.
const THOSE: &str = "#those";

/// Layers and sublayers, in order. Copy effects come before all of these, see
/// `Game::base_chars`. [CR 613.1, 613.1a, 613.1g, 613.2, 613.4, 611.1, 110.3, 112.3]
#[derive(Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Debug)]
pub(crate) enum Layer {
    /// [CR 613.1b, 613.7d]
    Control,
    /// [CR 613.1c]
    Text,
    /// [CR 613.1d]
    Type,
    /// [CR 613.1e]
    Color,
    /// [CR 613.1f]
    Ability,
    /// Power and toughness from characteristic-defining abilities. [CR 208.2a, 613.4a]
    Defined,
    /// [CR 613.4b]
    Base,
    /// [CR 613.4c]
    Boost,
    /// [CR 613.4d]
    Switch,
}

impl Layer {
    const ALL: [Layer; 9] = [
        Layer::Control,
        Layer::Text,
        Layer::Type,
        Layer::Color,
        Layer::Ability,
        Layer::Defined,
        Layer::Base,
        Layer::Boost,
        Layer::Switch,
    ];
}

impl Modify {
    fn layer(&self, defining: bool) -> Layer {
        match self {
            Modify::Control(_) => Layer::Control,
            // Not a characteristic, so it is there for all layers to see. [CR 701.54b, 701.60b]
            Modify::Become(_) => Layer::Control,
            Modify::Name(_)
            | Modify::CreatureNames
            | Modify::Reword { .. }
            | Modify::EachTarget
            | Modify::NoBrackets
            | Modify::AddText(_)
            | Modify::AddWord { .. }
            | Modify::ChosenName(_)
            | Modify::Text(_)
            | Modify::FullText { .. } => Layer::Text,
            Modify::CardTypes { .. }
            | Modify::LoseCardTypes(_)
            | Modify::Subtypes { .. }
            | Modify::EverySubtype(_)
            | Modify::ChosenType { .. }
            | Modify::CreatureTypesOf(_)
            | Modify::LoseSubtypes(_)
            | Modify::Supertypes { .. } => Layer::Type,
            Modify::Colors { .. } | Modify::ChosenColor { .. } | Modify::CommanderColor => {
                Layer::Color
            }
            Modify::Gain(_)
            | Modify::GainLike { .. }
            | Modify::GainActivated(_)
            | Modify::GainActivatedOnce(_)
            | Modify::GainTriggered(_)
            | Modify::GainNonmana(_)
            | Modify::GainLoyalty(_)
            | Modify::GainStickers(_)
            | Modify::LoseAbilities
            | Modify::LoseButMana
            | Modify::LoseThis
            | Modify::LoseAbility(_)
            | Modify::LoseThese(_)
            | Modify::Lose(_)
            | Modify::Goaded
            | Modify::CantHave(_) => Layer::Ability,
            Modify::Base { .. } if defining => Layer::Defined,
            Modify::Base { .. } => Layer::Base,
            Modify::Boost { .. } | Modify::Multiply { .. } => Layer::Boost,
            Modify::Switch => Layer::Switch,
        }
    }
}

/// How long a continuous effect lasts. [CR 611.2a]
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
pub enum Lasts {
    /// [CR 514.2]
    ThisTurn,
    /// [CR 500.5a]
    ThisCombat,
    /// Until this player's next turn begins. [CR 500.4]
    NextTurnOf(PlayerId),
    /// Until a step like this begins. [CR 500.4]
    NextStep(Step),
    /// Until one of this player's begins.
    NextStepOf(Step, PlayerId),
    /// Until an untap step of this player's has ended. [CR 701.43b]
    AfterUntapOf(PlayerId),
    /// Until so many untap steps of whoever controls this have ended.
    AfterUntapsOf(ObjId, u32),
    /// Until the end of this player's turn, the first one after this turn number.
    EndOfTurnOf(PlayerId, u32),
    /// Until the end of the first turn after this number, whoever's it is.
    EndOfTurnAfter(u32),
    /// Until a combat phase of that turn has ended, or the turn. [CR 500.5a]
    EndOfCombatOf(PlayerId, u32),
    /// The same, but it does nothing before that turn.
    DuringTurnOf(PlayerId, u32),
    /// Only in the phase with this number of this turn.
    DuringPhase(u32),
    /// In the next combat phase of this player: it becomes the one above as that begins.
    DuringCombatOf(PlayerId),
    /// [CR 611.2b]
    While(Box<Condition>),
    /// Until another player than this one controls it. [CR 701.54a]
    TakenFrom(PlayerId),
    /// Until this card in exile is cast.
    UntilCast(ObjId),
    /// Until a player planeswalks, or does so away from a plane. [CR 901.11]
    UntilPlaneswalk,
    OnPlane,
    /// Until this happens.
    UntilEvent(Box<When>),
    /// As long as the `AsCast` that gave it works. [CR 611.3a]
    Meanwhile,
    Forever,
}

/// A continuous effect that a spell or ability created when it resolved. [CR 611.2]
#[derive(Clone, PartialEq, Eq, Hash, Debug, Serialize, Deserialize)]
pub struct Lasting {
    /// [CR 613.7b]
    pub timestamp: u64,
    pub scope: Scope,
    /// What it affects, settled when it began. [CR 611.2c]
    pub on: Vec<ObjId>,
    pub does: Vec<Modify>,
    /// What it changes about the rules of the game. [CR 611.2c, 613.11]
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub rules: Vec<Ability>,
    /// It begins when its controller next casts a spell like this. [CR 611.2f]
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub next: Option<Vec<Filter>>,
    /// A copy effect: the copiable values they have now. [CR 613.2a, 707.2b]
    pub becomes: Option<Arc<Chars>>,
    pub lasts: Lasts,
    /// Of which marker "this turn" is. [CR 807.4]
    #[serde(default)]
    pub marker: u8,
    /// What its controller may pay to end it. [CR 116.2c]
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub end: Option<Vec<Cost>>,
    /// Who may, if that is somebody else.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub end_by: Option<Ref>,
    /// What the abilities that it gives are linked to. [CR 607.2a]
    #[serde(default, skip_serializing_if = "Slots::is_empty")]
    pub knows: Slots,
}
impl Lasting {
    /// Whether what it is on can enchant something because of it, or can't any more. [CR 303.4f]
    pub(crate) fn changes_aura(&self) -> bool {
        let enchants = |a: &Ability| matches!(a, Ability::Enchant(_));
        self.does.iter().any(|m| match m {
            Modify::Gain(v) => v.iter().any(enchants),
            Modify::LoseSubtypes(kind) => *kind == SubtypeKind::Enchantment,
            _ => false,
        })
    }
    /// Those among its rules that go on: about whatever is like that at any time.
    fn statics(&self) -> impl Iterator<Item = &Arc<Static>> {
        self.rules.iter().filter_map(|a| match a {
            Ability::Static(s) => Some(s),
            _ => None,
        })
    }
    /// Its effects on objects. `which` tells it apart from any other.
    pub(crate) fn prepared(&self, which: usize) -> Prepared {
        let one = |n: usize, scope: Scope, source, on| {
            let order = (self.timestamp, true, ObjId(0), 0, n.saturating_sub(1) as u16);
            Arc::new(Active::new(Key::Stored(which, n), order, scope, source, on))
        };
        let does = (!self.does.is_empty()).then(|| {
            let source = Source::Stored(Arc::new(self.does.clone()));
            one(0, self.scope.clone(), source, Some(self.on.clone()))
        });
        let going_on = self.statics().enumerate().map(|(n, s)| {
            one(n + 1, self.scope.clone().of_static(), Source::Static(s.clone()), None)
        });
        Prepared { does, going_on: going_on.collect() }
    }
    /// Whether it can change the characteristics of something.
    pub(crate) fn has_layers(&self) -> bool {
        !self.does.is_empty() || self.becomes.is_some() || self.statics().next().is_some()
    }
}

/// Which effect it is, however far applying the layers has got.
#[derive(Clone, PartialEq, Eq, PartialOrd, Ord, Debug)]
enum Key {
    /// Which of the effects of which lasting one.
    Stored(usize, usize),
    Static(ObjId, AbilityId),
    Counter(ObjId, Keyword),
    /// How it was cast. [CR 702.47c, 702.103b]
    Cast(ObjId),
    /// One of the stickers its owner has.
    Sticker(ObjId, usize),
    /// What all creatures have if they can be deployed. [CR 804.2]
    Deploying,
}

#[derive(Clone)]
enum Source {
    Static(Arc<Static>),
    Defines(Arc<Vec<Modify>>),
    Stored(Arc<Vec<Modify>>),
}

impl Source {
    fn all(&self) -> &[Modify] {
        match self {
            Source::Static(s) => &s.does,
            Source::Defines(v) | Source::Stored(v) => v,
        }
    }
}

/// An effect that exists at some point while the layers are applied.
#[derive(Clone)]
pub(crate) struct Active {
    key: Key,
    /// The timestamp, whether it is from an effect that began with the object it applies to,
    /// and then the order within the object that has the ability.
    /// [CR 613.7a]
    order: (u64, bool, ObjId, u64, u16),
    scope: Scope,
    source: Source,
    /// What it applies to, once it has begun to. [CR 613.6]
    on: Option<Vec<ObjId>>,
    /// The layers in which it does something.
    layers: Layers,
    /// What that depends on.
    looks: Looks,
}

/// The effects of one lasting effect on objects: what it does to those that were settled when it began,
/// and then what it says about whatever is like something at any time.
#[derive(Clone)]
pub(crate) struct Prepared {
    pub does: Option<Arc<Active>>,
    pub going_on: Vec<Arc<Active>>,
}

/// A set of layers.
#[derive(Clone, Copy, Default)]
struct Layers(u16);
impl Layers {
    fn of(does: &[Modify], defining: bool) -> Layers {
        Layers(does.iter().fold(0, |all, m| all | 1 << m.layer(defining) as u16))
    }
    fn has(self, layer: Layer) -> bool {
        self.0 >> layer as u16 & 1 != 0
    }
}

/// The effects that aren't from abilities, which don't change while the layers are applied.
struct Other {
    stored: Vec<Arc<Active>>,
    /// Those that have some because of how they were cast, or because of stickers or counters.
    of_objects: Vec<ObjId>,
    /// What those that were found so far look at.
    looks: Cell<Looks>,
}

impl Other {
    fn look(&self, at: Looks) {
        self.looks.set(self.looks.get().and(at));
    }
}

/// The effects in one layer that nothing in it can bring about or take away, in two parts: those
/// of abilities come between them if everything else is equal.
struct Here {
    before: Vec<Arc<Active>>,
    after: Vec<Arc<Active>>,
    /// Those that needn't be looked for any more.
    passed: BTreeSet<Key>,
}
impl Here {
    /// These have been applied.
    fn pass(&mut self, all: &[Arc<Active>]) {
        let done: BTreeSet<&Key> = all.iter().map(|e| &e.key).collect();
        self.before.retain(|x| !done.contains(&x.key));
        self.after.retain(|x| !done.contains(&x.key));
        self.passed.extend(done.into_iter().cloned());
    }
}

/// Whether there are effects whose condition isn't met.
#[derive(Clone, Copy, PartialEq, Eq, PartialOrd, Ord)]
enum Unmet {
    None,
    /// And won't be in this layer, unless the ability changes.
    Surely,
    SoFar,
}

impl Active {
    fn new(
        key: Key,
        order: (u64, bool, ObjId, u64, u16),
        scope: Scope,
        source: Source,
        on: Option<Vec<ObjId>>,
    ) -> Active {
        let layers = Layers::of(source.all(), matches!(source, Source::Defines(_)));
        let mut looks = Looks::of_all(source.all());
        if let Source::Static(s) = &source {
            let holds = s.only_if.as_ref().map_or(Looks::NOTHING, Looks::of_condition);
            looks = looks.and(holds).and(Looks::of_filters(&s.what));
        }
        Active { key, order, scope, source, on, layers, looks }
    }
    fn defining(&self) -> bool {
        matches!(self.source, Source::Defines(_))
    }
    /// Card types first, since the subtypes it gives have to fit them. [CR 205.3d, 205.3c]
    fn parts(&self, layer: Layer) -> impl Iterator<Item = &Modify> {
        let defining = self.defining();
        let all = || self.source.all().iter().filter(move |m| m.layer(defining) == layer);
        all().filter(|m| sets_types(m)).chain(all().filter(|m| !sets_types(m)))
    }
    /// The scope now that its source may have another controller. [CR 109.5]
    fn scope(&self, g: &Game) -> Cow<'_, Scope> {
        if let Key::Static(id, _) = self.key {
            let o = g.obj(id);
            let you = o.controller.unwrap_or(o.owner);
            if you != self.scope.you {
                return Cow::Owned(Scope { you, ..self.scope.clone() });
            }
        }
        Cow::Borrowed(&self.scope)
    }
}

/// What an effect would do now: to which objects, who would control them, and what else, with
/// its numbers. [CR 613.8a]
type Footprint = Option<Vec<(ObjId, Option<PlayerId>, Vec<Modify>)>>;

/// Characteristics and controller, to go back to.
type Before = Vec<(ObjId, Option<Arc<Chars>>, Option<PlayerId>)>;

static EQUIPMENT: std::sync::LazyLock<Subtype> =
    std::sync::LazyLock::new(|| "Equipment".parse().expect("the CR lists it"));

impl Game {
    /// Work out the characteristics and controllers of everything from scratch.
    /// [CR 613.1, 613.5]
    pub(crate) fn apply_layers(&mut self) {
        if let Some((now, changed)) = self.objects.stirred() {
            let (looks, seen) = now;
            // Those that they passed over make no difference as long as they would again.
            let passes = |id: &ObjId| self.present(*id).is_none_or(|o| self.is_plain(o));
            if (changed.is_empty() || !looks.at(Looks::ELSEWHERE))
                && changed.iter().all(passes)
                && self.seen(looks) == seen
            {
                return self.objects.stay_calm(now, &changed);
            }
        }
        let looks = self.apply_layers_through(Layer::Switch);
        for id in self.battlefield.clone() {
            let world = self.chars(id).supertypes.contains(crate::types::Supertype::World);
            if world != self.obj(id).world_since.is_some() {
                let now = self.clock;
                self.objects.get_mut(id).world_since = world.then_some(now);
            }
        }
        if looks != Looks::ANYTHING {
            let now = (looks, self.seen(looks));
            self.objects.stay_calm(now, &[]);
        }
    }
    fn apply_layers_through(&mut self, last: Layer) -> Looks {
        let mut looks = self.apply_first_layer();
        // Those whose own abilities may have continuous effects.
        let mut sources = vec![];
        // Those whose characteristics can differ from the base values without any.
        let mut special = vec![];
        let mut changed = vec![];
        let going_on = self.lasting.prepared().flat_map(|p| &p.going_on);
        let stored = self.lasting.prepared().filter_map(|p| p.does.as_ref());
        let stored = stored.chain(going_on).cloned().collect();
        let mut other = Other { stored, of_objects: vec![], looks: Cell::default() };
        for id in self.unusual_objects() {
            let o = self.obj(id);
            let anywhere = o.works_in(Zone::Battlefield);
            let c = self.base_chars(o);
            if if anywhere { c.has_effects() } else { c.has_effects_elsewhere() } {
                sources.push(id);
            }
            if o.zone == Zone::Battlefield || !o.counters.is_empty() {
                special.push(id);
            }
            if o.cast_as().is_some()
                || !o.stickers.is_empty()
                || keyword_counters(o).next().is_some()
            {
                other.of_objects.push(id);
            }
            if o.current.is_some() || o.controller != o.first_controller {
                changed.push(id);
            }
            if !o.stickers.is_empty() {
                looks = Looks::ANYTHING;
            }
        }
        if self.config.deploy_creatures
            || !self.config.ranges.is_empty()
            || self.turns_away().next().is_some()
        {
            looks = Looks::ANYTHING;
        }
        for id in &changed {
            let o = self.objects.get_mut(*id);
            (o.current, o.controller) = (None, o.first_controller);
        }
        if sources.is_empty()
            && other.of_objects.is_empty()
            && self.lasting.iter().all(|e| e.on.is_empty() && e.statics().next().is_none())
            && !self.config.deploy_creatures
        {
            for id in special {
                self.apply_counters(id);
                self.finish(id);
            }
            return looks;
        }
        // The effects that have begun, and what they apply to.
        let mut begun: Vec<Arc<Active>> = vec![];
        for layer in Layer::ALL.into_iter().filter(|l| *l <= last) {
            if layer == Layer::Boost {
                special.iter().for_each(|id| self.apply_counters(*id));
            }
            self.apply_layer(layer, &mut sources, &mut begun, &other);
        }
        // Anything can have changed.
        for id in self.unusual_objects() {
            let o = self.obj(id);
            if o.zone == Zone::Battlefield || o.current.is_some() {
                self.finish(id);
            }
        }
        looks.and(other.looks.get())
    }
    /// All objects that are there but for cards that are plain. Those found to be so are passed
    /// over until something happens to them.
    fn unusual_objects(&mut self) -> Vec<ObjId> {
        let mut objects = std::mem::take(&mut self.objects);
        objects.settle(|o| !o.is_there() || self.is_plain(o));
        let ids = objects.unsettled().map(|o| o.id).collect();
        self.objects = objects;
        ids
    }
    /// Whether nothing has happened to this and it has no continuous effects, in a zone where nothing
    /// else can make a difference. The layers leave it alone.
    fn is_plain(&self, o: &Object) -> bool {
        let quiet = match o.kind {
            ObjKind::Card(c) if self.card(c).plain => true,
            // Copies that aren't on the stack are looked for among the others.
            ObjKind::Copy(_) if o.zone != Zone::Stack => false,
            ObjKind::Card(_) | ObjKind::Copy(_) | ObjKind::Ability(_) => {
                let works = o.zone == Zone::Command && o.controller.is_some();
                !works && !self.base_chars(o).has_effects_elsewhere()
            }
            _ => false,
        };
        quiet
            && o.zone != Zone::Battlefield
            && o.current.is_none()
            && o.copiable.is_none()
            && o.cast_as().is_none()
            && o.counters.is_empty()
            && o.stickers.is_empty()
            && o.controller == o.first_controller
    }
    /// Copy effects set all copiable values to what was settled when they began, so only
    /// the last one matters, and none of them depends on another. [CR 613.2, 613.2a]
    fn apply_first_layer(&mut self) -> Looks {
        let mut copies = self.unusual_objects();
        copies.retain(|id| self.obj(*id).copiable.is_some());
        for id in copies {
            self.objects.get_mut(id).copiable = None;
        }
        let copy = |g: &mut Game, id: ObjId, since: u64, c: &Chars| {
            let o = g.objects.get(id).filter(|o| o.is_there());
            if o.is_some_and(|o| o.copiable.as_ref().is_none_or(|c| c.since <= since)) {
                g.objects.get_mut(id).copiable = Some(Arc::new(c.clone().begun(since)));
            }
        };
        let lasting: Vec<_> = self
            .lasting
            .iter()
            .filter_map(|e| Some((e.on.clone(), e.timestamp, e.becomes.clone()?)))
            .collect();
        for (on, since, c) in lasting {
            on.into_iter().for_each(|id| copy(self, id, since, &c));
        }
        // Those from static abilities, which what is a copy may no longer have or have now.
        // [CR 613.7a, 613.8a, 707.2c]
        let mut from: Vec<_> = self.battlefield.clone();
        from.retain(|id| {
            let mut words = self.obj(*id).linked.values().flat_map(|l| l.words.values());
            words.any(|w| matches!(w, Chosen::Copy(_)))
        });
        let looks = if from.is_empty() { Looks::NOTHING } else { Looks::ANYTHING };
        from.sort_by_key(|id| self.obj(*id).timestamp);
        self.merge_with_copies();
        for id in from {
            let (c, at) = (self.base_chars(self.obj(id)).clone(), self.obj(id).timestamp);
            for (i, a) in c.abilities.iter().enumerate() {
                let Ability::IsCopy { what, slot } = a else { continue };
                let scope = self.own_scope(id).given(c.ability_id(i)).of_static();
                let Some(Chosen::Copy(of)) = self.chosen(slot, &scope).cloned() else { continue };
                for id in self.ref_objects(what, &scope) {
                    copy(self, id, at, &of);
                    if let Some(c) = self.merge_with_copy(self.obj(id)) {
                        self.objects.get_mut(id).copiable = Some(c);
                    }
                }
            }
        }
        looks
    }
    fn merge_with_copies(&mut self) {
        let merged = self.battlefield.iter().chain(&self.phased_out);
        let merged = merged.filter_map(|o| Some((*o, self.merge_with_copy(self.obj(*o))?)));
        for (id, c) in merged.collect::<Vec<_>>() {
            self.objects.get_mut(id).copiable = Some(c);
        }
    }
    /// What copies of this would have. [CR 613.2c, 707.2, 707.3]
    /// Being double-faced isn't one of these. [CR 712.6d, 707.8, 716.2b, 719.2a, 721.2b]
    /// A copy of something that is another side of a card is that side. [CR 716.3c, 719.3c, 719.3d, 721.3c]
    pub(crate) fn copiable(&self, id: ObjId) -> Chars {
        let base = (**self.copiable_base(id)).clone();
        let other = base.other.filter(|s| !s.layout.is_double_faced());
        Chars { since: 0, designations: Designations::EMPTY, other, ..base }
    }
    /// The same but for a few things that copies don't have. Its abilities are all there.
    pub(crate) fn copiable_base(&self, id: ObjId) -> &Arc<Chars> {
        let o = self.obj(id);
        let whole = self.ordinary_chars(o);
        match (&o.face_down, &o.copiable) {
            (Some(f), _) => &f.chars,
            // Also of a spell that is one half. [CR 709.5b]
            (None, None) if whole.other.as_ref().is_some_and(|s| s.layout == Layout::Room) => whole,
            _ => self.before_status(o),
        }
    }
    /// What a token or another copy is made with, if it is made as a copy of this: both faces if
    /// it is double-faced, with the same one up. `change` is what comes after "except".
    /// [CR 707.8a, 707.10g, 707.12, 709.3c]
    pub(crate) fn made_as_copy(&self, of: ObjId, change: impl Fn(Chars) -> Chars) -> Chars {
        let (o, up) = (self.obj(of), self.copiable(of));
        let sides = self.ordinary_chars(o).other.as_ref();
        let sides = sides.filter(|s| s.layout.is_double_faced() && o.face_down.is_none());
        let Some(sides) = sides else { return change(up) };
        // A copy effect that applies to it applies whichever face is up.
        let down = match &o.copiable {
            Some(_) => up.clone(),
            None if o.side > 0 => (**self.ordinary_chars(o)).clone(),
            None => (*sides.each[0]).clone(),
        };
        let down = Chars { since: 0, designations: Designations::EMPTY, other: None, ..down };
        let each = vec![Arc::new(change(down))];
        let reversed = sides.reversed != (o.side > 0);
        let other = Some(Arc::new(Sides { layout: sides.layout, each, reversed }));
        Chars { other, ..change(up) }
    }
    /// The copiable values of a copy of `of`, which `onto` becomes if it exists already,
    /// by means of the ability `this`.
    /// [CR 707.9, 707.9a, 707.9b, 707.9c, 707.9d]
    pub(crate) fn copy_of(
        &self,
        of: ObjId,
        except: &[Except],
        s: &Scope,
        (onto, this): (Option<ObjId>, Option<&Ability>),
    ) -> Chars {
        self.changed_copy(self.copiable(of), of, except, s, (onto, this))
    }
    /// The same with these copiable values.
    pub(crate) fn changed_copy(
        &self,
        mut c: Chars,
        of: ObjId,
        except: &[Except],
        s: &Scope,
        (onto, this): (Option<ObjId>, Option<&Ability>),
    ) -> Chars {
        // What is said of the copy is so whether or not it is flipped or unlocked.
        if let Some(sides) = c.other.clone().filter(|x| x.layout.goes_by_status())
            && !except.is_empty()
        {
            let change = |c: &Arc<Chars>| {
                Arc::new(self.changed_copy((**c).clone(), of, except, s, (onto, this)))
            };
            let each = sides.each.iter().map(change).collect();
            c.other = Some(Arc::new(Sides { each, ..(*sides).clone() }.numbered()));
        }
        // Another object has exiled nothing with it. [CR 607.5]
        c.kept = None;
        // An embalmed token stays that, whatever it copies. [CR 702.128b]
        if let Some(id) = onto {
            c.designations = self.base_chars(self.obj(id)).designations;
        }
        for e in except {
            match e {
                Except::Is(does) => {
                    for m in does {
                        let m = self.settle(m, s, of);
                        c.undefine(&m);
                        c.modify(&m, AbilityId::new(0, 0));
                    }
                }
                Except::ThisAbility => {
                    if let Some(a) = this {
                        // It still finds what it exiled before.
                        if onto == Some(s.source) {
                            c.kept = Some((c.abilities.len() as u16, s.given));
                        }
                        c.abilities.extend(spelled_out(std::slice::from_ref(a)));
                        c.ids = None;
                    }
                }
                Except::OtherAbilities => {
                    if let Some(id) = onto {
                        let own = &self.face_up_chars(self.obj(id)).abilities;
                        c.abilities.extend(own.iter().filter(|a| Some(*a) != this).cloned());
                        c.ids = None;
                    }
                }
                Except::NoManaCost => c.mana_cost = None,
                Except::Loyalty(n) => c.loyalty = Some(self.value(n, s, None)),
                Except::KeepsColor => {
                    c.undefine(&Modify::Colors { colors: vec![], keep: false });
                    if let Some(id) = onto {
                        c.colors = self.face_up_chars(self.obj(id)).colors;
                    }
                }
                // What enters takes care of these. [CR 707.9e, 707.9f]
                Except::Counters { .. } | Except::IfIs { .. } => {}
            }
        }
        c.ids = None; // From now on they are its own.
        c
    }

    /// The order doesn't matter among these and other effects that add to power and
    /// toughness. [CR 122.1a, 613.4c]
    /// "A hone counter on an Equipment gives +1/+0 to any creature that Equipment is attached to."
    /// [CR 122.1j]
    fn honed(&self, host: ObjId) -> i32 {
        let there = self.battlefield.iter().map(|o| self.obj(*o));
        let on = there.filter(|o| o.attached == Some(Entity::Object(host)));
        let on = on.filter_map(|o| Some((o.id, *o.counters.get(&*HONE)?)));
        if !self.chars(host).is(CardType::Creature) {
            return 0;
        }
        on.filter(|(o, _)| self.chars(*o).subtypes.contains(&*EQUIPMENT))
            .map(|(_, n)| n as i32)
            .capped_sum()
    }
    fn apply_counters(&mut self, id: ObjId) {
        let counters = &self.obj(id).counters;
        let (mut p, mut t) = (0i32, 0i32);
        for (kind, n) in counters {
            let (a, b) = kind.power_toughness().unwrap_or((0, 0));
            let by = |each: i32| each.saturating_mul(*n as i32);
            (p, t) = (p.saturating_add(by(a)), t.saturating_add(by(b)));
        }
        p = p.saturating_add(self.honed(id));
        if (p, t) != (0, 0) {
            let c = self.working_on(id);
            c.keep_base();
            c.power = Some(c.power.unwrap_or(0).saturating_add(p));
            c.toughness = Some(c.toughness.unwrap_or(0).saturating_add(t));
        }
    }
    fn apply_layer(
        &mut self,
        layer: Layer,
        sources: &mut Vec<ObjId>,
        begun: &mut Vec<Arc<Active>>,
        other: &Other,
    ) {
        let mut here = self.unchanging(layer, begun, other);
        loop {
            // Looked for again each time, since the last one may have changed what there is.
            // [CR 613.8c]
            let (found, unmet) = self.found(layer, sources, &here.passed, other);
            let before = here.before.iter().cloned();
            let mut left: Vec<_> = before.chain(found).chain(here.after.iter().cloned()).collect();
            // [CR 613.3]
            let first = left.iter().any(|e| e.defining());
            if first {
                left.retain(|e| e.defining());
            }
            if left.is_empty() {
                break;
            }
            left.sort_by_key(|e| e.order); // The most recent one prevails. [CR 113.10c]
            let together = match self.first_to_apply(layer, &left, unmet) {
                Some(next) => {
                    left = vec![left.swap_remove(next)];
                    false
                }
                None => true,
            };
            let (mut gained, mut done) = (false, 0);
            for next in &left {
                let on = self.applies_to(next);
                for o in self.apply_effect(layer, next, &on) {
                    gained = true;
                    if !sources.contains(&o) {
                        sources.push(o);
                    }
                }
                done += 1;
                if next.on.is_none() {
                    begun.push(Arc::new(Active { on: Some(on), ..(**next).clone() }));
                }
                // In the other layers no abilities come or go.
                if gained
                    && matches!(layer, Layer::Control | Layer::Text | Layer::Type | Layer::Ability)
                {
                    break;
                }
                gained = false;
            }
            if together && !first && !gained {
                break;
            }
            here.pass(&left[..done]);
        }
    }

    /// The effects with something to do in this layer that come from no ability, or have begun.
    fn unchanging(&self, layer: Layer, begun: &[Arc<Active>], other: &Other) -> Here {
        let here = |does: &[Modify]| does.iter().any(|m| m.layer(false) == layer);
        let on_one = |o: &Object, key, order, does| {
            let scope = Scope::new(o.id, o.controller.unwrap_or(o.owner));
            Arc::new(Active::new(key, order, scope, Source::Stored(does), Some(vec![o.id])))
        };
        // Those that have begun go on even if the ability is gone. [CR 613.6]
        let here_too = begun.iter().filter(|e| e.layers.has(layer));
        let known: BTreeSet<&Key> = here_too.clone().map(|e| &e.key).collect();
        let stored = other.stored.iter().filter(|e| e.layers.has(layer));
        let stored = stored.filter(|e| !known.contains(&e.key));
        let before: Vec<_> = here_too.chain(stored).cloned().collect();
        before.iter().for_each(|e| other.look(e.looks));
        let passed = before.iter().map(|e| e.key.clone()).collect();
        let mut after = vec![];
        let odd = || other.of_objects.iter().map(|id| self.obj(*id));
        for o in odd() {
            let Some(does) = o.cast_as().filter(|does| here(does)) else { continue };
            let order = (o.timestamp, true, o.id, 0, 0);
            after.push(on_one(o, Key::Cast(o.id), order, does));
        }
        // Those on one object are in the order in which they were put there. [CR 613.7k]
        for o in odd().filter(|o| !o.stickers.is_empty()) {
            for (n, (sticker, at, does)) in self.sticker_effects(o).into_iter().enumerate() {
                let key = Key::Sticker(o.id, sticker);
                if does.layer(false) == layer && after.iter().all(|x: &Arc<Active>| x.key != key) {
                    let order = (at, true, o.id, 0, n as u16);
                    after.push(on_one(o, key, order, Arc::new(vec![does])));
                }
            }
        }
        if layer == Layer::Ability {
            let on = self.deployable();
            if !on.is_empty() {
                let order = (1, false, Object::RULES, 0, 0); // Before anything else.
                let scope = Scope::new(Object::RULES, PlayerId(0));
                let does = Source::Stored(Game::deploying());
                after.push(Arc::new(Active::new(Key::Deploying, order, scope, does, Some(on))));
            }
            for o in odd() {
                for (k, at) in keyword_counters(o) {
                    let does = Arc::new(vec![Modify::Gain(vec![Ability::Keyword(k)])]);
                    after.push(on_one(o, Key::Counter(o.id, k), (at, false, o.id, 0, 0), does));
                }
            }
        }
        after.iter().for_each(|e| other.look(e.looks));
        Here { before, after, passed }
    }

    /// The effects of abilities with something to do in this layer that haven't begun, and what
    /// is known of those whose condition isn't met.
    fn found(
        &self,
        layer: Layer,
        sources: &[ObjId],
        passed: &BTreeSet<Key>,
        other: &Other,
    ) -> (Vec<Arc<Active>>, Unmet) {
        let here = |does: &[Modify], defining| does.iter().any(|m| m.layer(defining) == layer);
        let (mut out, mut unmet): (Vec<Arc<Active>>, _) = (vec![], Unmet::None);
        for &id in sources {
            let (o, c) = (self.obj(id), self.chars(id));
            let you = o.controller.unwrap_or(o.owner);
            for (i, a) in c.abilities.iter().enumerate() {
                let source = match a {
                    // [CR 604.2, 604.3, 604.3a, 113.6a, 611.3b]
                    Ability::Static(s)
                        if here(&s.does, false) && o.works_in(s.zone) != s.elsewhere =>
                    {
                        Source::Static(s.clone())
                    }
                    Ability::Defines(v) if here(v, true) => Source::Defines(v.clone()),
                    _ => continue,
                };
                let which = c.ability_id(i);
                let key = Key::Static(id, which);
                if passed.contains(&key) || out.iter().any(|x| x.key == key) {
                    continue;
                }
                // [CR 613.7a]
                let order = (o.timestamp.max(which.at), false, id, which.at, which.n);
                let scope = Scope::new(id, you).given(which).of_static();
                let e = Active::new(key, order, scope, source, None);
                other.look(e.looks);
                if let Source::Static(s) = &e.source
                    && let Some(c) = &s.only_if
                    && !self.holds(c, &e.scope)
                {
                    let sure = layer != Layer::Control && is_sure(c, layer);
                    unmet = unmet.max(if sure { Unmet::Surely } else { Unmet::SoFar });
                    continue;
                }
                out.push(Arc::new(e));
            }
        }
        (out, unmet)
    }

    /// What an effect applies to now: only permanents, unless another zone is named.
    /// [CR 604.4, 609.2, 611.3a, 613.9]
    fn applies_to(&self, e: &Active) -> Vec<ObjId> {
        if let Some(on) = &e.on {
            return on.iter().copied().filter(|o| self.present(*o).is_some()).collect();
        }
        match &e.source {
            Source::Static(s) if s.elsewhere && s.what[..] == [Filter::This] => {
                vec![e.scope.source]
            }
            Source::Static(s) => {
                self.find(&s.what, &e.scope(self)).into_iter().filter_map(Entity::object).collect()
            }
            _ => vec![e.scope.source],
        }
    }

    /// Which of these, sorted by timestamp, applies first. Asked again after each of them.
    /// None if they all apply in this order, and nothing that they do can change that but by giving
    /// something an ability. [CR 613.7, 613.7n, 613.8, 613.8c]
    fn first_to_apply(
        &mut self,
        layer: Layer,
        left: &[Arc<Active>],
        unmet: Unmet,
    ) -> Option<usize> {
        let n = left.len();
        // What a resolved spell or ability does is settled, so it depends on nothing, except
        // that the subtypes it gives have to fit the card types. [CR 205.3d]
        let types = left.iter().any(|e| e.parts(layer).any(sets_types));
        let fits = |e: &Active| types && !has_its_types(e, layer);
        let settled = |e: &Arc<Active>| matches!(e.source, Source::Stored(_)) && !fits(e);
        if n == 1 && unmet == Unmet::None {
            return None;
        }
        // Most effects can't depend on another in this layer, whatever that one does.
        let takes = |e: &Active| {
            e.parts(layer).any(|m| match m {
                // Only that of a basic land takes any. [CR 305.7]
                Modify::ChosenType { .. } => {
                    takes_abilities(&self.settle(m, &e.scope(self), e.scope.source))
                }
                m => takes_abilities(m),
            })
        };
        let taken = left.iter().any(|e| takes(e));
        let could = |e: &Arc<Active>| {
            !settled(e) && (taken && e.on.is_none() || fits(e) || could_depend(e, layer, types))
        };
        let free: Vec<_> = left.iter().map(|e| !could(e)).collect();
        if n == 1 || free.iter().all(|f| *f) {
            let same = unmet == Unmet::None || unmet == Unmet::Surely && !taken;
            return if same { None } else { Some(0) };
        }
        // `on[a]` has b if a depends on b.
        let mut on: Vec<Vec<usize>> = vec![vec![]; n];
        // Only of those that could change.
        let now = left.iter().zip(&free).map(|(e, f)| (!f).then(|| self.footprint(layer, e)));
        let now: Vec<_> = now.collect();
        for b in 0..n {
            let others: Vec<_> = (0..n).filter(|a| *a != b && !free[*a]).collect();
            if others.is_empty() {
                continue;
            }
            let to = self.applies_to(&left[b]);
            let before = self.keep(&to);
            self.apply_effect(layer, &left[b], &to);
            for a in others {
                if Some(self.footprint(layer, &left[a])) != now[a] {
                    on[a].push(b);
                }
            }
            self.go_back(before);
        }
        // An effect waits for those it depends on, unless they depend on it in turn.
        // [CR 613.8b]
        let reaches = |from: usize, to: usize| {
            let (mut seen, mut next) = (vec![false; n], vec![from]);
            while let Some(i) = next.pop() {
                for &j in &on[i] {
                    if j == to {
                        return true;
                    }
                    if !std::mem::replace(&mut seen[j], true) {
                        next.push(j);
                    }
                }
            }
            false
        };
        (0..n).find(|&a| on[a].iter().all(|&b| reaches(b, a))).or(Some(0))
    }
    fn footprint(&self, layer: Layer, e: &Active) -> Footprint {
        let scope = e.scope(self);
        // Whether it exists at all. [CR 613.8a]
        if let (Key::Static(id, which), None) = (&e.key, &e.on) {
            let c = self.chars(*id);
            let i = (0..c.abilities.len()).find(|i| c.ability_id(*i) == *which)?;
            let holds = match &c.abilities[i] {
                Ability::Static(s) => s.only_if.as_ref().is_none_or(|c| self.holds(c, &scope)),
                Ability::Defines(_) => true,
                _ => false,
            };
            if !holds {
                return None;
            }
        }
        let on = self.applies_to(e);
        let parts = self.settled_for_all(e.parts(layer), &scope, &on);
        let does = |o: &ObjId| {
            let mut types = self.chars(*o).types;
            let (mut to, mut v) = (None, vec![]);
            for m in &parts {
                match &*self.settle(m, &scope, *o) {
                    Modify::Control(r) => to = self.new_controller(r, &scope, *o),
                    // [CR 205.3d]
                    Modify::Subtypes { types: new, keep } => {
                        let new = new.iter().copied().filter(|t| t.kind().fits(types)).collect();
                        v.push(Modify::Subtypes { types: new, keep: *keep });
                    }
                    Modify::EverySubtype(kind) if !kind.fits(types) => {}
                    m => {
                        types = types_after(types, m);
                        v.push(m.clone());
                    }
                }
            }
            (*o, to, v)
        };
        Some(on.iter().map(does).collect())
    }
    fn new_controller(&self, r: &Ref, s: &Scope, of: ObjId) -> Option<PlayerId> {
        let to = self.ref_players(r, &s.about(of.into())).first().copied();
        to.filter(|p| self.is_playing(*p)) // [CR 800.4b]
    }
    fn keep(&self, objects: &[ObjId]) -> Before {
        let one = |id: &ObjId| {
            let o = self.obj(*id);
            (*id, o.current.clone(), o.controller)
        };
        objects.iter().map(one).collect()
    }
    fn go_back(&mut self, before: Before) {
        for (id, current, controller) in before {
            let o = self.objects.get_mut(id);
            (o.current, o.controller) = (current, controller);
        }
    }

    /// Whether what it changes about the rules counts now, and not only in a later turn.
    pub(crate) fn has_begun(&self, e: &Lasting) -> bool {
        match e.lasts {
            Lasts::DuringTurnOf(p, after) => {
                self.turn.number > after && self.active_players().contains(&p)
            }
            Lasts::DuringPhase(n) => self.turn.phase == n,
            Lasts::DuringCombatOf(_) => false,
            _ => true,
        }
    }
    /// Whether it lasts for as long as something that is no longer so. [CR 611.2b]
    pub(crate) fn is_over(&self, e: &Lasting) -> bool {
        let c = match &e.lasts {
            Lasts::While(c) => c,
            Lasts::TakenFrom(p) => {
                return e
                    .on
                    .iter()
                    .any(|o| self.object(*o).is_none_or(|o| o.controller != Some(*p)));
            }
            Lasts::DuringPhase(n) => {
                return self.turn.phase != *n && !self.turn.queue.iter().any(|s| s.phase == *n);
            }
            _ => return false,
        };
        let mut scope = e.scope.clone();
        scope.slots.insert(THOSE.into(), e.on.iter().map(|o| (*o).into()).collect());
        !self.holds(c, &scope)
    }
    /// None if it is over already. [CR 611.2a, 611.2b]
    pub(crate) fn how_long(&self, until: &Until, s: &Scope) -> Option<Lasts> {
        let who = |r: &Ref| self.ref_players(r, s).first().copied();
        match until {
            Until::EndOfTurn => Some(Lasts::ThisTurn),
            Until::EndOfCombat => Some(Lasts::ThisCombat),
            Until::NextStep(step) => Some(Lasts::NextStep(*step)),
            Until::NextStepOf(step, r) => who(r).map(|p| Lasts::NextStepOf(*step, p)),
            Until::NextTurn(r) => who(r).map(Lasts::NextTurnOf),
            Until::AfterUntap(r) => who(r).map(Lasts::AfterUntapOf),
            Until::AfterUntapsOf(r, n) => {
                let of = self.ref_objects(r, s).into_iter().find(|o| self.present(*o).is_some());
                let n = self.value(n, s, None);
                of.filter(|_| n > 0).map(|o| Lasts::AfterUntapsOf(o, n as u32))
            }
            Until::EndOfNextTurn(r) => who(r).map(|p| Lasts::EndOfTurnOf(p, self.turn.number)),
            Until::EndOfFollowingTurn => Some(Lasts::EndOfTurnAfter(self.turn.number)),
            Until::EndOfCombatNextTurn(r) => {
                who(r).map(|p| Lasts::EndOfCombatOf(p, self.turn.number))
            }
            Until::DuringNextPhase => {
                let next = self.turn.queue.iter().find(|s| s.phase != self.turn.phase);
                next.map(|s| Lasts::DuringPhase(s.phase))
            }
            Until::DuringNextCombat(r) => who(r).map(Lasts::DuringCombatOf),
            Until::DuringNextTurn(r) => who(r).map(|p| Lasts::DuringTurnOf(p, self.turn.number)),
            Until::While(c) => self.holds(c, s).then(|| Lasts::While(Box::new(c.clone()))),
            Until::TakenFrom(r) => who(r).map(Lasts::TakenFrom),
            Until::CastFromExile(r) => {
                let is = |o: &ObjId| self.obj(*o).zone == Zone::Exile;
                self.ref_objects(r, s).into_iter().find(is).map(Lasts::UntilCast)
            }
            Until::Event(when) => Some(Lasts::UntilEvent(when.clone())),
            Until::Planeswalk => Some(Lasts::UntilPlaneswalk),
            Until::LeavesPlane => Some(Lasts::OnPlane),
            Until::Forever => Some(Lasts::Forever),
        }
    }
    /// End what lasts until one of these events. Whether there was any.
    pub(crate) fn end_until(&mut self, events: &[Event]) -> bool {
        let over = |e: &Lasting| match &e.lasts {
            Lasts::UntilEvent(when) => when
                .parts()
                .iter()
                .any(|w| events.iter().any(|x| !self.causes(w, x, events, &e.scope).is_empty())),
            // [CR 611.3a]
            Lasts::Meanwhile => !self.working(&[Has::AsCast]).any(|w| {
                let s = w.scope();
                (s.source, s.this) == (e.scope.source, e.scope.this)
            }),
            _ => false,
        };
        let over: Vec<bool> = self.lasting.iter().map(over).collect();
        let mut each = over.iter();
        self.lasting.retain(|_| !each.next().copied().unwrap_or(false));
        over.contains(&true)
    }
    /// What has goaded it doesn't do so any more. What else those effects do goes on.
    pub(crate) fn end_goading(&mut self, obj: ObjId) {
        let goads = |e: &Lasting| e.does.contains(&Modify::Goaded) && e.on.contains(&obj);
        let mut rest = vec![];
        self.lasting.change(goads, |e| {
            if e.does.len() > 1 {
                let does = e.does.iter().filter(|m| **m != Modify::Goaded).cloned().collect();
                rest.push(Lasting { on: vec![obj], does, ..e.clone() });
            }
            e.on.retain(|o| *o != obj);
        });
        self.lasting.retain(|e| !e.on.is_empty() || !e.does.contains(&Modify::Goaded));
        self.lasting.extend(rest);
        self.lasting.sort_by_time();
    }
    /// What something is for as long as a condition holds that is about to begin to.
    pub(crate) fn lasting_while(
        &self,
        on: ObjId,
        does: Modify,
        c: Condition,
        s: Scope,
    ) -> Vec<Event> {
        let mut out = self.begin_lasting(vec![on], &[does], &Until::Forever, &s);
        for e in &mut out {
            if let Event::Lasting(e) = e {
                e.lasts = Lasts::While(Box::new(c.clone()));
            }
        }
        out
    }
    /// Changes to the rules of the game that begin now, or with the next spell like
    /// `next`. [CR 611.2c, 611.2f]
    pub(crate) fn begin_rules(
        &self,
        rules: &[Ability],
        does: &[Modify],
        next: Option<&[Filter]>,
        until: &Until,
        s: &Scope,
    ) -> Vec<Event> {
        let Some(lasts) = self.how_long(until, s) else { return vec![] };
        // [CR 611.2d]
        let given = s;
        let fixed = |v: &mut Value| *v = Value::N(self.value(v, given, None));
        let mut rules = rules.to_vec();
        let mut s = s.clone();
        for a in &mut rules {
            if matches!(a, Ability::MayPlay(m) if m.later) {
                s.numbers.insert(BEGAN.into(), self.turn.number as i32);
            }
            let of = match a {
                Ability::CostChange(c) => Some(&mut Arc::make_mut(c).of),
                Ability::AsThoughFlash(f) => Some(&mut Arc::make_mut(f).of),
                Ability::AnyMana { of, .. } => of.as_mut(),
                Ability::Cant { what: Cant::Use(of), .. } => Some(of),
                _ => None,
            };
            if let (Some(Affected::Next { like }), Some(next)) = (of, next) {
                *like = next.to_vec();
            }
            match a {
                Ability::CostChange(c) => fixed(&mut Arc::make_mut(c).times),
                Ability::AttackCost { times, .. } | Ability::BlockCost { times, .. } => {
                    fixed(times)
                }
                Ability::HandSize { to: HandSize::Is(n) | HandSize::Change(n), .. } => fixed(n),
                Ability::Replace(r) => {
                    match &mut Arc::make_mut(r).next {
                        // "Divided as you choose": this shield is for one of the targets.
                        Some(crate::card::Next::Damage(n @ Value::Divided)) => {
                            let it = given.slots.get(crate::layers::IT).and_then(|v| v.first());
                            *n = Value::N(self.value(n, given, it.copied()));
                        }
                        Some(crate::card::Next::Damage(n)) => fixed(n),
                        _ => {}
                    }
                }
                _ => {}
            }
        }
        vec![Event::Lasting(Box::new(Lasting {
            timestamp: 0,
            scope: s,
            on: vec![],
            does: does.to_vec(),
            rules,
            next: next.map(<[_]>::to_vec),
            becomes: None,
            lasts,
            marker: 0,
            end: None,
            end_by: None,
            knows: Slots::new(),
        }))]
    }
    /// Effects about the next spell of a player begin with this one if it is like that.
    /// [CR 601.2a, 611.2f]
    fn next_begin(&self, spell: ObjId, by: PlayerId) -> impl Iterator<Item = usize> {
        let begins = move |e: &Lasting| {
            let like = |what: &Vec<Filter>| self.has_qualities(spell.into(), what, &e.scope);
            e.scope.you == by && e.next.as_ref().is_some_and(like)
        };
        self.lasting.iter().enumerate().filter(move |(_, e)| begins(e)).map(|(i, _)| i)
    }
    /// What abilities give to this spell as it is cast, unless they have. [CR 610.5]
    fn gained_as_cast(&self, spell: ObjId, by: PlayerId) -> impl Iterator<Item = Lasting> {
        let casting = Scope::new(spell, by).paying(Paying::Cast);
        self.working(&[Has::AsCast]).filter_map(move |w| {
            let Ability::AsCast { of, gain, meanwhile } = w.ability else { return None };
            let scope =
                Scope { of_static: false, ..self.affects(of, &w.scope(), &casting, false)? };
            let same = |e: &Lasting| {
                e.on == [spell] && (e.scope.source, e.scope.this) == (scope.source, scope.this)
            };
            if self.lasting.iter().any(same) {
                return None;
            }
            Some(Lasting {
                timestamp: self.clock,
                does: gain.iter().map(|m| self.settle(m, &scope, spell).into_owned()).collect(),
                scope,
                on: vec![spell],
                rules: vec![],
                next: None,
                becomes: None,
                lasts: if *meanwhile { Lasts::Meanwhile } else { Lasts::Forever },
                marker: 0,
                end: None,
                end_by: None,
                knows: Slots::new(),
            })
        })
    }
    /// Whether there is any effect that could do something as a spell is cast.
    fn may_begin_with(&self) -> bool {
        self.is_at_work(Kinds::these(&[Has::AsCast])) || self.lasting.kinds().meets(Kinds::NEXT)
    }
    /// Whether `begin_with` would do something that changes the spell.
    pub(crate) fn begins_with(&self, spell: ObjId, by: PlayerId) -> bool {
        if !self.may_begin_with() {
            return false;
        }
        let changes = |i: &usize| !self.lasting[*i].does.is_empty();
        self.next_begin(spell, by).any(|i| changes(&i))
            || self.gained_as_cast(spell, by).next().is_some()
    }
    pub(crate) fn begin_with(&mut self, spell: ObjId, by: PlayerId) {
        if !self.may_begin_with() {
            return;
        }
        let now: Vec<_> = self.next_begin(spell, by).collect();
        let gained: Vec<_> = self.gained_as_cast(spell, by).collect();
        if now.is_empty() && gained.is_empty() {
            return;
        }
        self.lasting.extend(gained);
        for i in now {
            let mut e = self.lasting[i].clone();
            e.scope.slots.insert(IT.into(), vec![spell.into()]);
            e.does = e.does.iter().map(|m| self.settle(m, &e.scope, spell).into_owned()).collect();
            e.timestamp = self.clock;
            // Only this one can be cast for that, and no other later on.
            for a in &mut e.rules {
                if let Ability::MayPayFor { what, .. } = a {
                    what.push(Filter::Among(Ref::Slot(IT.into())));
                }
            }
            (e.on, e.next) = (vec![spell], None);
            self.lasting.set(i, e);
        }
        self.apply_layers();
    }

    /// The rules text that these have, whether or not effects have taken their abilities
    /// away: as it is after the text-changing effects. [CR 612.5, 613.1c]
    pub(crate) fn texts_of(&self, objects: &[ObjId]) -> Vec<Vec<Ability>> {
        let mut g = self.clone();
        g.apply_layers_through(Layer::Text);
        objects.iter().map(|o| g.chars(*o).text_box()).collect()
    }

    /// The effect that begins now, or none if it wouldn't do anything. With numbers that
    /// differ between objects, it is one for each. [CR 208.3a, 611.2b, 611.2c, 611.2d]
    pub(crate) fn begin_lasting(
        &self,
        on: Vec<ObjId>,
        does: &[Modify],
        until: &Until,
        s: &Scope,
    ) -> Vec<Event> {
        let mut about = s.clone();
        if matches!(until, Until::While(_)) {
            about.slots.insert(THOSE.into(), on.iter().map(|o| (*o).into()).collect());
        }
        let Some(lasts) = self.how_long(until, &about) else { return vec![] };
        // Who gets control is settled too.
        let mut out: Vec<Lasting> = vec![];
        for id in on {
            let cant = &self.chars(id).cant_have;
            let mut does: Vec<_> =
                does.iter().map(|m| self.settle(m, s, id).into_owned()).collect();
            // Not even once that is possible again. [CR 101.2]
            does.retain(|m| match m {
                Modify::Control(r) => {
                    let to = self.new_controller(r, s, id);
                    to.is_none_or(|p| !self.cant_gain_control(p, id))
                }
                _ => true,
            });
            let mut scope = s.clone();
            for m in &mut does {
                // Who that is doesn't change later, and can differ between objects.
                if let Modify::Control(r) = m
                    && let Some(p) = self.new_controller(r, s, id)
                {
                    let slot: Slot = format!("player {}", p.0).into();
                    scope.slots.insert(slot.clone(), vec![p.into()]);
                    *r = Ref::Slot(slot);
                }
                // Not even once it could have it again. [CR 113.11]
                if let Modify::Gain(v) = m {
                    v.retain(|a| !cant.iter().any(|k| a.is(*k)));
                }
            }
            match out.iter_mut().find(|e| e.does == does) {
                Some(e) => e.on.push(id),
                None => out.push(Lasting {
                    timestamp: 0,
                    scope,
                    on: vec![id],
                    does,
                    rules: vec![],
                    next: None,
                    becomes: None,
                    lasts: lasts.clone(),
                    marker: 0,
                    end: None,
                    end_by: None,
                    knows: Slots::new(),
                }),
            }
        }
        out.into_iter().map(|e| Event::Lasting(Box::new(e))).collect()
    }

    /// An ability that is given to something else, with what was chosen for its giver.
    /// [CR 607.2d]
    fn bound(&self, a: &Ability, s: &Scope) -> Ability {
        words::bind(a, &|slot| self.chosen_quality(&slot.into(), s))
    }
    /// With those numbers worked out that are the same for all of these.
    fn settled_for_all<'a>(
        &self,
        parts: impl Iterator<Item = &'a Modify>,
        s: &Scope,
        on: &[ObjId],
    ) -> Vec<Cow<'a, Modify>> {
        let one = |m: &'a Modify| match on {
            [first, _, ..] if is_same_for_all(m) => self.settle(m, s, *first),
            _ => Cow::Borrowed(m),
        };
        parts.map(one).collect()
    }
    /// With its numbers worked out for this object. [CR 611.2d]
    pub(crate) fn settle<'a>(&self, m: &'a Modify, s: &Scope, on: ObjId) -> Cow<'a, Modify> {
        let set = |v: &Value| matches!(v, Value::N(_));
        let done = match m {
            Modify::Base { power, toughness } => power.iter().chain(toughness).all(set),
            Modify::Boost { power, toughness } => set(power) && set(toughness),
            Modify::Multiply { .. }
            | Modify::ChosenType { .. }
            | Modify::ChosenName(_)
            | Modify::CreatureTypesOf(_)
            | Modify::CommanderColor
            | Modify::ChosenColor { .. }
            | Modify::GainLike { .. }
            | Modify::GainActivated(_)
            | Modify::GainActivatedOnce(_)
            | Modify::GainTriggered(_)
            | Modify::GainNonmana(_)
            | Modify::GainLoyalty(_)
            | Modify::GainStickers(_)
            | Modify::LoseThis => false,
            Modify::Gain(v) => !self.has_chosen(s) && v.iter().all(|a| about_player(a).is_none()),
            _ => true,
        };
        if done { Cow::Borrowed(m) } else { Cow::Owned(self.settle_now(m, s, on)) }
    }
    fn settle_now(&self, m: &Modify, s: &Scope, on: ObjId) -> Modify {
        let n = |v: &Value| match v {
            Value::N(_) => v.clone(),
            _ => Value::N(self.value(v, &s.about(on.into()), None)),
        };
        match m {
            Modify::Base { power, toughness } => {
                Modify::Base { power: power.as_ref().map(n), toughness: toughness.as_ref().map(n) }
            }
            Modify::Boost { power, toughness } => {
                // "Gets +X/+X" adds nothing if X is negative, and "gets -X/-X" takes
                // nothing away. [CR 107.1b]
                let n = |v: &Value| match (v, n(v)) {
                    (Value::N(_), n) => n,
                    (Value::Times(by, _), Value::N(n)) if *by < 0 => Value::N(n.min(0)),
                    (_, Value::N(n)) => Value::N(n.max(0)),
                    (_, v) => v,
                };
                Modify::Boost { power: n(power), toughness: n(toughness) }
            }
            Modify::Multiply { power, toughness } => {
                let c = self.chars(on);
                let more = |now: Option<i32>, by: u32| {
                    Value::N(now.unwrap_or(0).saturating_mul(by as i32 - 1))
                };
                Modify::Boost {
                    power: more(c.power, *power),
                    toughness: more(c.toughness, *toughness),
                }
            }
            // [CR 607.5a]
            Modify::ChosenType { slot, keep } => match self.chosen(slot, s) {
                Some(Chosen::Word(Word::Subtype(t))) => {
                    Modify::Subtypes { types: vec![*t], keep: *keep }
                }
                _ => Modify::Subtypes { types: vec![], keep: true },
            },
            Modify::ChosenName(slot) => match self.chosen(slot, s) {
                Some(Chosen::Named(name)) => Modify::Name(name.clone()),
                _ => Modify::Subtypes { types: vec![], keep: true },
            },
            Modify::CreatureTypesOf(r) => {
                let of = self.refs(r, s).into_iter().find_map(Entity::object);
                let all = of.into_iter().flat_map(|o| &self.chars(o).subtypes);
                let types = all.filter(|t| t.kind() == SubtypeKind::Creature).copied();
                let types: Vec<_> = types.collect();
                if types.is_empty() && of.is_some() {
                    Modify::LoseSubtypes(SubtypeKind::Creature)
                } else {
                    Modify::Subtypes { types, keep: false }
                }
            }
            Modify::CommanderColor => {
                let color = match &self.obj(on).kind {
                    ObjKind::Card(c) => self.card(*c).color,
                    _ => None,
                };
                Modify::Colors { colors: color.into_iter().collect(), keep: color.is_none() }
            }
            Modify::ChosenColor { slot, keep } => match self.chosen(slot, s) {
                Some(Chosen::Word(Word::Color(c))) => {
                    Modify::Colors { colors: vec![*c], keep: *keep }
                }
                _ => Modify::Colors { colors: vec![], keep: true },
            },
            Modify::Gain(v) if self.has_chosen(s) => {
                Modify::Gain(v.iter().map(|a| self.bound(a, s)).collect())
            }
            Modify::Gain(v) if v.iter().any(|a| about_player(a).is_some()) => {
                let known = |a: &Ability| {
                    let slot = about_player(a)?;
                    let who = s.slots.get(slot)?.iter().find_map(|e| e.player())?;
                    Some(words::knowing(a, slot, who))
                };
                Modify::Gain(v.iter().map(|a| known(a).unwrap_or_else(|| a.clone())).collect())
            }
            // [CR 702.1c]
            Modify::GainLike { words, from } => {
                let from: Vec<_> =
                    self.refs(from, s).into_iter().filter_map(Entity::object).collect();
                let mut all: Vec<Ability> = vec![];
                for k in words {
                    for &o in &from {
                        let c = self.chars(o);
                        for i in (0..c.abilities.len()).filter(|i| c.abilities[*i].is(*k)) {
                            let theirs = self.own_scope(o).given(c.ability_id(i));
                            let a = self.bound(&c.abilities[i], &theirs);
                            if !all.contains(&a) {
                                all.push(a);
                            }
                        }
                    }
                }
                Modify::Gain(all)
            }
            // [CR 607.5]
            Modify::GainActivated(from)
            | Modify::GainActivatedOnce(from)
            | Modify::GainTriggered(from)
            | Modify::GainNonmana(from)
            | Modify::GainLoyalty(from) => {
                let from = self.refs(from, s).into_iter().filter_map(Entity::object);
                Modify::Gain(from.flat_map(|o| self.abilities_to_gain(o, m)).collect())
            }
            Modify::GainStickers(on) => {
                let on = self.refs(on, s).into_iter().filter_map(Entity::object);
                Modify::Gain(on.flat_map(|o| self.sticker_abilities(o)).collect())
            }
            Modify::LoseThis => s.this.map_or(Modify::LoseThis, Modify::LoseAbility),
            m => m.clone(),
        }
    }

    /// Those of its abilities that this gives to something else: its activated or triggered ones,
    /// only its loyalty abilities, or all activated ones but mana abilities. [CR 603.1, 605.1a, 606.1]
    fn abilities_to_gain(&self, o: ObjId, m: &Modify) -> Vec<Ability> {
        let c = self.chars(o);
        let once = matches!(m, Modify::GainActivatedOnce(_));
        let (mut all, mut i) = (vec![], 0);
        while let Some(a) = c.abilities.get(i) {
            // What a keyword means comes after it, and again with it.
            let means = a.means();
            let is = |a: &Ability| match a {
                Ability::Activated(a) => match m {
                    Modify::GainLoyalty(_) => a.is_loyalty(),
                    Modify::GainTriggered(_) => false,
                    Modify::GainNonmana(_) => !a.is_mana_ability(),
                    _ => true,
                },
                Ability::Triggered(_) => matches!(m, Modify::GainTriggered(_)),
                _ => false,
            };
            if is(a) || means.iter().any(is) {
                all.push(if once { a.only_once() } else { a.clone() });
            }
            i += 1 + means.len();
        }
        all
    }

    /// Its triggered abilities, for a token that is created with them.
    pub(crate) fn triggered_of(&self, o: ObjId) -> Vec<Ability> {
        self.abilities_to_gain(o, &Modify::GainTriggered(Ref::This))
    }

    /// Apply what it does in this layer. Returns objects that now have an ability with a
    /// continuous effect, if they may not have had it before.
    fn apply_effect(&mut self, layer: Layer, e: &Active, on: &[ObjId]) -> Vec<ObjId> {
        let scope = e.scope(self);
        let parts = self.settled_for_all(e.parts(layer), &scope, on);
        // The numbers and players are those from before any of this is applied.
        let mut all = Vec::with_capacity(on.len());
        for o in on {
            let mut does = Vec::with_capacity(parts.len());
            for m in &parts {
                match &**m {
                    Modify::Control(r) => {
                        does.push((Cow::Borrowed(&**m), self.new_controller(r, &scope, *o), None));
                    }
                    // Those of one object can be linked, but not to those of another. [CR 607.5]
                    Modify::GainActivated(from)
                    | Modify::GainActivatedOnce(from)
                    | Modify::GainTriggered(from)
                    | Modify::GainNonmana(from)
                    | Modify::GainLoyalty(from) => {
                        let from = self.refs(from, &scope).into_iter().filter_map(Entity::object);
                        does.extend(from.map(|o| {
                            let gain = Modify::Gain(self.abilities_to_gain(o, m));
                            (Cow::Owned(gain), None, Some(o))
                        }));
                    }
                    m => does.push((self.settle(m, &scope, *o), None, None)),
                }
            }
            all.push((*o, does));
        }
        let mut gained = vec![];
        for (id, does) in all {
            for (i, (m, to, of)) in does.iter().enumerate() {
                let m = &**m;
                if let Modify::Control(_) = m {
                    let to = *to;
                    let o = self.objects.get_mut(id);
                    if o.controller.is_some() && to.is_some() {
                        o.controller = to;
                    }
                    continue;
                }
                if let Modify::Goaded = m {
                    let c = self.working_on(id);
                    c.goaded_by = c.goaded_by.and(scope.you);
                    continue;
                }
                if let Modify::Become(d) = m {
                    self.working_on(id).designations.insert(*d);
                    continue;
                }
                // [CR 612.7]
                if let Modify::CreatureNames = m {
                    let all = self.creature_names.clone();
                    self.working_on(id).more_names = Some(all);
                    continue;
                }
                let at = e.order.0;
                if let Modify::FullText { of, and } = m {
                    if let Some(of) = self.ref_objects(of, &e.scope).first() {
                        let text = self.base_chars(self.obj(*of)).clone();
                        self.working_on(id).set_all_text(&text, and);
                        gained.push(id);
                    }
                    continue;
                }
                let c = self.working_on(id);
                // What an object gives itself is as good as printed on it. [CR 607.1a]
                let own = e.scope.source == id && e.scope.this.is_some();
                let mut from = AbilityId::given(at, (i * 100) as u16, e.scope.source);
                // [CR 113.2c]
                if let Key::Static(_, which) = e.key {
                    from = which.gives(from);
                }
                if own {
                    from.link = e.scope.given;
                }
                if let Some(of) = of {
                    from.link = at << 32 | u64::from(of.0);
                }
                c.modify(m, from);
                let more = match m {
                    Modify::Gain(v) => {
                        v.iter().any(|a| has_effect(a) || a.means().iter().any(has_effect))
                    }
                    _ => true,
                };
                if more && c.has_effects() {
                    gained.push(id);
                }
            }
        }
        gained
    }
    fn working_on(&mut self, id: ObjId) -> &mut Chars {
        if self.obj(id).current.is_none() {
            let base = self.base_chars(self.obj(id)).clone();
            self.objects.get_mut(id).current = Some(base);
        }
        let current = &mut self.objects.get_mut(id).current;
        Arc::make_mut(current.as_mut().expect("just set"))
    }

    /// What counters and the rules add in the end.
    fn finish(&mut self, id: ObjId) {
        let (o, now) = (self.obj(id), self.chars(id));
        let on_battlefield = o.zone == Zone::Battlefield;
        let creature = now.is(CardType::Creature);
        let (mut p, mut t) = (now.power, now.toughness);
        if on_battlefield && !creature {
            (p, t) = (None, None); // [CR 208.3, 301.7a, 301.7b, 302.4, 302.4c]
        } else if on_battlefield {
            (p, t) = (p.or(Some(0)), t.or(Some(0))); // [CR 208.5]
        }
        let count = |kind| Some(o.counters.get(kind).map_or(0, |n| *n as i32));
        // Of a permanent that isn't one, there is no such characteristic. [CR 306.5, 310.4]
        // [CR 306.5c, 310.4c]
        let walker = on_battlefield && now.is(CardType::Planeswalker);
        let battle = on_battlefield && now.is(CardType::Battle);
        let elsewhere = |printed: Option<i32>| printed.filter(|_| !on_battlefield);
        let loyalty = if walker { count(&*LOYALTY) } else { elsewhere(now.loyalty) };
        let defense = if battle { count(&*DEFENSE) } else { elsewhere(now.defense) };
        if (p, t, loyalty, defense) != (now.power, now.toughness, now.loyalty, now.defense) {
            let c = self.working_on(id);
            (c.power, c.toughness, c.loyalty, c.defense) = (p, t, loyalty, defense);
        }
        let o = self.obj(id);
        if o.current.as_ref().is_some_and(|c| c == self.base_chars(o)) {
            self.objects.get_mut(id).current = None;
        }
    }
}

/// Whether this can make other effects of the same layer disappear, by removing or changing
/// the abilities they come from.
fn takes_abilities(m: &Modify) -> bool {
    match m {
        Modify::Reword { .. }
        | Modify::Text(_)
        | Modify::FullText { .. }
        | Modify::LoseThis
        | Modify::LoseAbility(_)
        | Modify::LoseThese(_)
        | Modify::LoseAbilities
        | Modify::LoseButMana => true,
        // [CR 305.7]
        Modify::Subtypes { types, keep } => {
            !keep && types.iter().any(|t| t.basic_land_color().is_some())
        }
        _ => false,
    }
}
fn sets_types(m: &Modify) -> bool {
    matches!(m, Modify::CardTypes { .. } | Modify::LoseCardTypes(_))
}
/// Whether the subtypes it gives fit the card types that it gives itself, whatever else there is.
/// [CR 205.3d]
fn has_its_types(e: &Active, layer: Layer) -> bool {
    let mut sure = CardTypes::EMPTY;
    e.parts(layer).all(|m| match m {
        Modify::Subtypes { types, .. } => types.iter().all(|t| t.kind().fits(sure)),
        Modify::EverySubtype(kind) => kind.fits(sure),
        Modify::ChosenType { .. } | Modify::CreatureTypesOf(_) => false,
        m => {
            sure = types_after(sure, m);
            true
        }
    })
}
/// [CR 205.1a, 205.1b]
fn types_after(now: CardTypes, m: &Modify) -> CardTypes {
    match m {
        Modify::CardTypes { types, keep } => {
            let types: CardTypes = types.iter().copied().collect();
            let spell = [CardType::Instant, CardType::Sorcery].into_iter();
            let kept = if *keep { now } else { spell.filter(|t| now.contains(*t)).collect() };
            types.union(kept)
        }
        Modify::LoseCardTypes(types) => {
            let mut now = now;
            types.iter().for_each(|t| now.remove(*t));
            now
        }
        _ => now,
    }
}
/// Whether what this effect applies to or does, or the condition for it, could be changed by
/// something applied in this layer, where `types` says whether anything sets card types. It may
/// say yes for no reason. [CR 613.8a]
fn could_depend(e: &Active, layer: Layer, types: bool) -> bool {
    let plain = |m: &Modify| match m {
        Modify::Base { power, toughness } => {
            power.iter().chain(toughness).all(|v| is_fixed(v, layer))
        }
        Modify::Boost { power, toughness } => is_fixed(power, layer) && is_fixed(toughness, layer),
        // What it gives is what other objects have by then. [CR 613.8a]
        Modify::GainLike { .. }
        | Modify::GainActivated(_)
        | Modify::GainActivatedOnce(_)
        | Modify::GainTriggered(_)
        | Modify::GainNonmana(_)
        | Modify::GainLoyalty(_) => false,
        _ => true,
    };
    // Who "you" are can change. [CR 109.5]
    if layer == Layer::Control {
        return true;
    }
    let Source::Static(s) = &e.source else { return !e.parts(layer).all(plain) };
    let same = |f: &Filter| layer == Layer::Type && !types && matches!(f, Filter::Type(_));
    s.only_if.as_ref().is_some_and(|c| !is_sure(c, layer))
        || !e.parts(layer).all(plain)
        || e.on.is_none() && !s.what.iter().all(|f| same(f) || is_settled(f, layer))
}
/// The slot with the player that "protection from the chosen player" is about, or who alone may
/// activate the ability.
fn about_player(a: &Ability) -> Option<&Slot> {
    let what = match a {
        Ability::Named(a) => &a.what,
        // "Only you may activate this ability": whoever created the effect. [CR 602.5e]
        Ability::Activated(a) => match &a.only_if {
            Some(Condition::Is(Ref::You, what)) if a.anybody => what,
            _ => return None,
        },
        _ => return None,
    };
    what.iter().find_map(|f| match f {
        Filter::BelongsTo(Ref::Slot(slot)) | Filter::Among(Ref::Slot(slot)) => Some(slot),
        _ => None,
    })
}
/// Whether its numbers can't depend on which object it changes. If in doubt, they do.
fn is_same_for_all(m: &Modify) -> bool {
    match m {
        Modify::Boost { power, toughness } => is_one_number(power) && is_one_number(toughness),
        Modify::Base { power, toughness } => power.iter().chain(toughness).all(is_one_number),
        _ => false,
    }
}
fn is_one_number(v: &Value) -> bool {
    let same = |r: &Ref| match r {
        Ref::All(what) => what.iter().all(is_one_question),
        r => matches!(r, Ref::This | Ref::You | Ref::Team | Ref::Opponents | Ref::Players),
    };
    match v {
        Value::N(_) => true,
        Value::Count(r) | Value::Life(r) | Value::HandSize(r) | Value::CardsIn(_, r) => same(r),
        Value::Sum(all) | Value::Max(all) | Value::Min(all) | Value::Product(all) => {
            all.iter().all(is_one_number)
        }
        Value::Times(_, v) | Value::Half { of: v, .. } | Value::Share { of: v, .. } => {
            is_one_number(v)
        }
        _ => false,
    }
}
/// Whether it is about the same things whatever an effect applies to.
fn is_one_question(f: &Filter) -> bool {
    match f {
        Filter::OneOf(v) | Filter::AllOf(v) => v.iter().all(is_one_question),
        Filter::Not(f) => is_one_question(f),
        Filter::This | Filter::Other | Filter::In(_) | Filter::Token | Filter::Tapped => true,
        Filter::Commander => true,
        Filter::Type(_) | Filter::Subtype(_) | Filter::Supertype(_) | Filter::Color(_) => true,
        Filter::OwnedBy(r) | Filter::ControlledBy(r) => {
            matches!(r, Ref::You | Ref::Team | Ref::Opponents)
        }
        _ => false,
    }
}
/// Whether nothing applied in this layer, one after that for control, can change whom or what
/// this is. If in doubt, something can.
fn is_same(r: &Ref, layer: Layer) -> bool {
    match r {
        Ref::All(what) => what.iter().all(|f| is_settled(f, layer)),
        Ref::Host(h) => **h == Ref::This,
        // What was chosen for it, for example, doesn't change here.
        Ref::Linked(_) => true,
        // Whom it attacks doesn't change here, but who controls that might. [CR 508.5]
        Ref::Defender => layer > Layer::Control,
        r => matches!(r, Ref::This | Ref::You | Ref::Team | Ref::Opponents | Ref::Players),
    }
}
/// The same of whether this is so.
fn is_sure(c: &Condition, layer: Layer) -> bool {
    match c {
        Condition::Paid(_) | Condition::During(_) => true,
        Condition::TurnOf(r) => is_same(r, layer),
        Condition::Is(r, what) => is_same(r, layer) && what.iter().all(|f| is_settled(f, layer)),
        Condition::Exists(what) => what.iter().all(|f| is_settled(f, layer)),
        Condition::Compare(a, _, b) => is_fixed(a, layer) && is_fixed(b, layer),
        Condition::Not(c) => is_sure(c, layer),
        Condition::AnyOf(v) | Condition::AllOf(v) => v.iter().all(|c| is_sure(c, layer)),
        _ => false,
    }
}
/// Whether nothing applied in this layer can change this number.
fn is_fixed(v: &Value, layer: Layer) -> bool {
    let same = |r: &Ref| is_same(r, layer);
    match v {
        Value::N(_) => true,
        Value::Count(r) | Value::Life(r) | Value::HandSize(r) | Value::CardsIn(_, r) => same(r),
        Value::Counters(_, r) | Value::AllCounters(r) => same(r),
        // Names and mana costs. [CR 613.1c]
        Value::DifferentNames(r) | Value::Devotion { who: r, .. } => layer > Layer::Text && same(r),
        Value::ManaSymbols(_, r) | Value::ManaValue(r) => layer > Layer::Text && same(r),
        Value::Unspent(_, r) => same(r),
        Value::Highest(Stat::ManaValue, r)
        | Value::Lowest(Stat::ManaValue, r)
        | Value::Different(Stat::ManaValue, r) => layer > Layer::Text && same(r),
        Value::Party(r) => layer > Layer::Type && same(r),
        Value::ColorsAmong(r) => layer > Layer::Color && same(r),
        Value::TypesAmong(r) | Value::BasicLandTypes(r) | Value::CreatureTypesAmong(r) => {
            layer > Layer::Type && same(r)
        }
        Value::Sum(v) | Value::Max(v) | Value::Min(v) => v.iter().all(|v| is_fixed(v, layer)),
        Value::Times(_, v) | Value::Half { of: v, .. } | Value::Share { of: v, .. } => {
            is_fixed(v, layer)
        }
        Value::Product(all) => all.iter().all(|v| is_fixed(v, layer)),
        Value::If(c, a, b) => is_sure(c, layer) && is_fixed(a, layer) && is_fixed(b, layer),
        _ => false,
    }
}
/// Whether nothing applied in this layer, one after that for types, can change what matches.
fn is_settled(f: &Filter, layer: Layer) -> bool {
    match f {
        Filter::OneOf(v) | Filter::AllOf(v) | Filter::Bracketed(v) => {
            v.iter().all(|f| is_settled(f, layer))
        }
        Filter::Not(f) => is_settled(f, layer),
        Filter::This | Filter::Other | Filter::In(_) | Filter::Token | Filter::Tapped => true,
        Filter::Commander | Filter::Untapped | Filter::HasCounter(_) | Filter::FaceDown => true,
        Filter::Stickered(_) | Filter::Attacking | Filter::Blocking => true,
        Filter::AttachedTo(v) => v.iter().all(|f| is_settled(f, layer)),
        Filter::Named(_) => layer > Layer::Text,
        Filter::Has(_) => layer > Layer::Ability,
        Filter::Topmost(v) => v.iter().all(|f| is_settled(f, layer)),
        Filter::Among(r) => match r {
            Ref::Host(h) => **h == Ref::This,
            r => *r == Ref::This,
        },
        Filter::Type(_) | Filter::Subtype(_) | Filter::Supertype(_) => layer > Layer::Type,
        Filter::Color(_) | Filter::Colorless => layer > Layer::Color,
        Filter::OwnedBy(r) => {
            matches!(r, Ref::You | Ref::Team | Ref::Opponents | Ref::Linked(_))
        }
        Filter::ControlledBy(r) => {
            let who = matches!(r, Ref::You | Ref::Team | Ref::Opponents | Ref::Defender);
            layer > Layer::Control && who
        }
        _ => false,
    }
}

/// With their timestamps. [CR 122.1b, 613.1f, 613.7c]
fn keyword_counters(o: &Object) -> impl Iterator<Item = (Keyword, u64)> {
    let at = |kind| o.stamps.iter().find(|(k, _)| k == kind).map_or(o.timestamp, |(_, at)| *at);
    o.counters.keys().filter_map(move |kind| Some((Keyword::from_counter(kind)?, at(kind))))
}

/// Whether this ability may have a continuous effect of this kind.
fn has_effect(a: &Ability) -> bool {
    matches!(a, Ability::Static(_) | Ability::Defines(_))
}
impl Chars {
    /// Whether any of its abilities may have a continuous effect of this kind.
    pub(crate) fn has_effects(&self) -> bool {
        self.abilities.iter().any(has_effect)
    }
    /// Whether any of them may have one while it isn't on the battlefield. [CR 113.6, 604.3]
    pub(crate) fn has_effects_elsewhere(&self) -> bool {
        self.abilities.iter().any(|a| match a {
            Ability::Static(s) => s.zone != Zone::Battlefield || s.elsewhere,
            a => matches!(a, Ability::Defines(_)),
        })
    }
    /// Apply one part of an effect, with its numbers worked out.
    pub(crate) fn modify(&mut self, m: &Modify, from: AbilityId) {
        let n = |v: &Value| if let Value::N(n) = v { *n } else { unreachable!("worked out") };
        match m {
            Modify::Control(_) => unreachable!("isn't a characteristic"),
            Modify::FullText { .. } => unreachable!("needs another object"),
            Modify::CreatureNames => unreachable!("needs the card reference"),
            Modify::ChosenType { .. }
            | Modify::ChosenName(_)
            | Modify::CreatureTypesOf(_)
            | Modify::ChosenColor { .. }
            | Modify::CommanderColor
            | Modify::GainLike { .. }
            | Modify::GainStickers(_)
            | Modify::GainLoyalty(_)
            | Modify::GainActivatedOnce(_)
            | Modify::GainTriggered(_)
            | Modify::GainNonmana(_)
            | Modify::GainActivated(_) => unreachable!("worked out"),
            // What other name it could have been given goes with it. [CR 201.3a, 612.8]
            Modify::Name(name) => {
                (self.name, self.same_as, self.more_names) = (name.clone(), None, None);
            }
            Modify::AddWord { word, after } => {
                self.name = crate::stickers::add_word(&self.name, word, *after).into();
                self.same_as = None;
            }
            Modify::Reword { from, to } => self.reword(*from, *to),
            Modify::EachTarget | Modify::NoBrackets => {
                for a in &mut self.abilities {
                    if let Ability::Spell(b) = a {
                        *b = Arc::new(words::changed(b, m));
                    }
                }
            }
            Modify::Text(text) => self.set_text(text),
            Modify::AddText(text) => self.set_text(&[&self.text_box()[..], text].concat()),
            // Even without any it stays where it is. [CR 110.4c]
            Modify::CardTypes { .. } | Modify::LoseCardTypes(_) => self.change_types(|c| {
                c.types = types_after(c.types, m);
                let types = c.types;
                c.subtypes.retain(|s| s.kind().fits(types)); // [CR 205.1a]
            }),
            Modify::Subtypes { types, keep } => {
                self.change_types(|c| c.set_subtypes(types, *keep));
            }
            Modify::EverySubtype(kind) => {
                // It would take long to look for each of them.
                debug_assert!(*kind != SubtypeKind::Land, "they come with abilities");
                if kind.fits(self.types) {
                    self.subtypes.retain(|s| s.kind() != *kind);
                    self.subtypes.extend(Subtype::all(*kind));
                }
            }
            Modify::LoseSubtypes(kind) => {
                self.change_types(|c| c.subtypes.retain(|s| s.kind() != *kind));
            }
            Modify::Supertypes { add, lose } => {
                add.iter().for_each(|t| self.supertypes.insert(*t));
                lose.iter().for_each(|t| self.supertypes.remove(*t));
            }
            // [CR 105.3, 202.2f]
            Modify::Colors { colors, keep } => {
                let new = colors.iter().copied().collect();
                self.colors = if *keep { self.colors.union(new) } else { new };
            }
            // With its instructions and its own X. [CR 107.3j, 113.10a, 113.12]
            Modify::Gain(v) => {
                let mut n = from.n;
                for a in v {
                    self.gain(a.clone(), AbilityId { n, ..from });
                    n += 1 + a.means().len() as u16;
                }
            }
            Modify::LoseAbilities => self.lose(|_, _| true),
            Modify::LoseButMana => self.lose(|_, a| match a {
                Ability::Activated(a) => !a.is_mana_ability(),
                Ability::Triggered(a) => !a.is_mana_ability(),
                _ => true,
            }),
            // Settled or applied elsewhere.
            Modify::Multiply { .. } | Modify::Goaded => {}
            // Of a token as it is created. [CR 702.128b]
            Modify::Become(d) => self.designations.insert(*d),
            Modify::LoseThis => {} // Nothing said which.
            Modify::LoseAbility(this) => self.lose(|id, _| id == *this),
            // [CR 113.10b]
            Modify::LoseThese(v) => self.lose(|_, a| v.contains(a)),
            // [CR 113.10b]
            Modify::Lose(v) | Modify::CantHave(v) => {
                self.lose(|_, a| v.iter().any(|k| a.is(*k)));
                if matches!(m, Modify::CantHave(_)) {
                    self.cant_have.extend(v);
                }
            }
            Modify::Base { power, toughness } => {
                self.power = power.as_ref().map(n).or(self.power);
                self.toughness = toughness.as_ref().map(n).or(self.toughness);
            }
            Modify::Boost { power, toughness } => {
                self.keep_base();
                self.power = Some(self.power.unwrap_or(0).saturating_add(n(power)));
                self.toughness = Some(self.toughness.unwrap_or(0).saturating_add(n(toughness)));
            }
            Modify::Switch => {
                self.keep_base();
                std::mem::swap(&mut self.power, &mut self.toughness);
            }
        }
    }
    /// Change the words of its own text: its type line and rules text, but not abilities
    /// that effects have given it, its name, or mana symbols. [CR 612.1, 612.2, 612.3, 612.4]
    fn reword(&mut self, from: Word, to: Word) {
        let changed = |s: &Subtype| Word::Subtype(*s) == from;
        if let (Word::Subtype(new), Some(i)) = (to, self.subtypes.iter().position(changed)) {
            // The mana ability of a basic land type comes with it. [CR 305.6]
            if self.is(CardType::Land)
                && let Word::Subtype(old) = from
                && let (Some(old), Some(new)) = (old.basic_land_color(), new.basic_land_color())
            {
                let (old, new) = (tap_for(old), tap_for(new));
                let of = self.own_text().rfind(|i| self.abilities[*i] == old);
                if let Some(i) = of {
                    self.abilities[i] = new;
                }
            }
            if self.subtypes.contains(&new) {
                self.subtypes.remove(i);
            } else {
                self.subtypes[i] = new;
            }
        }
        let own: Vec<_> = self.own_text().collect();
        for place in keywords::places(&self.abilities).collect::<Vec<_>>() {
            if !own.contains(&place.start) {
                continue;
            }
            let new = words::replace(&self.abilities[place.start], from, to);
            // What a keyword means says the same as before, except for what the card gives.
            let means = new.means().to_vec();
            for (i, a) in place.zip(std::iter::once(new).chain(means)) {
                self.abilities[i] = a;
            }
        }
    }
    /// Which abilities are its own, as printed or as copied.
    fn own_text(&self) -> impl DoubleEndedIterator<Item = usize> {
        (0..self.abilities.len()).filter(|i| self.ability_id(*i).at == self.since)
    }
    /// The abilities that come with its basic land types. They aren't in its text box.
    /// [CR 305.6]
    fn intrinsic(&self) -> Vec<usize> {
        let types = self.subtypes.iter().filter(|_| self.is(CardType::Land));
        let last = |a: Ability| self.own_text().rfind(|i| self.abilities[*i] == a);
        types.filter_map(|s| s.basic_land_color()).filter_map(|c| last(tap_for(c))).collect()
    }
    /// What is in its text box.
    fn text_box(&self) -> Vec<Ability> {
        let not = self.intrinsic();
        let own = self.own_text().filter(|i| !not.contains(i));
        written(&own.map(|i| self.abilities[i].clone()).collect::<Vec<_>>())
    }
    /// [CR 612.5]
    fn set_text(&mut self, text: &[Ability]) {
        let (own, not) = (self.own_text().collect::<Vec<_>>(), self.intrinsic());
        let mut left: Vec<_> = (0..self.abilities.len()).collect();
        left.retain(|i| !own.contains(i) || not.contains(i));
        let of = |i: usize| (self.abilities[i].clone(), self.ability_id(i));
        let new = (AbilityId::TEXT..).map(|n| AbilityId::new(self.since, n));
        let all = spelled_out(text).into_iter().zip(new).chain(left.into_iter().map(of));
        let (abilities, ids): (Vec<_>, _) = all.unzip();
        (self.abilities, self.ids) = (abilities.into(), Some(ids));
    }
    /// Everything that is written on `card`, and `more`. What it doesn't have stays as it
    /// is. [CR 612.6]
    fn set_all_text(&mut self, card: &Chars, more: &[Ability]) {
        (self.name, self.same_as) = (card.name.clone(), card.same_as.clone());
        self.more_names = None;
        self.lights = card.lights.clone();
        self.circled = card.circled.clone();
        self.mana_cost = card.mana_cost.clone();
        self.colors = card.colors;
        (self.supertypes, self.types) = (card.supertypes, card.types);
        self.subtypes = card.subtypes.clone();
        self.power = card.power.or(self.power);
        self.toughness = card.toughness.or(self.toughness);
        self.loyalty = card.loyalty.or(self.loyalty);
        self.defense = card.defense.or(self.defense);
        self.set_text(&[&written(&card.abilities), more].concat());
    }
    /// Don't copy the parts of characteristic-defining abilities that say what this does.
    /// [CR 707.9d]
    fn undefine(&mut self, by: &Modify) {
        let same = |m: &Modify| match (m, by) {
            (Modify::Base { .. }, Modify::Base { .. })
            | (Modify::Colors { .. }, Modify::Colors { keep: false, .. })
            | (Modify::CardTypes { .. }, Modify::CardTypes { keep: false, .. }) => true,
            (Modify::EverySubtype(kind), Modify::Subtypes { types, keep: false }) => {
                types.iter().any(|t| t.kind() == *kind)
            }
            _ => false,
        };
        for a in &mut self.abilities {
            if let Ability::Defines(v) = a
                && v.iter().any(same)
            {
                *a = Ability::Defines(Arc::new(v.iter().filter(|m| !same(m)).cloned().collect()));
            }
        }
        self.abilities.retain(|a| !matches!(a, Ability::Defines(v) if v.is_empty()));
        self.ids = None;
    }
    /// Change types, and with them the mana abilities that come with basic land types.
    /// [CR 305.6]
    fn change_types(&mut self, change: impl FnOnce(&mut Self)) {
        let mana = |c: &Self| -> Vec<Color> {
            let types = c.subtypes.iter().filter(|_| c.is(CardType::Land));
            types.filter_map(|s| s.basic_land_color()).collect()
        };
        let of = |c: &Self, color| {
            let ability = tap_for(color);
            let i = c.own_text().rfind(|i| c.abilities[*i] == ability);
            i.map(|i| c.ability_id(i))
        };
        let before: Vec<_> = mana(self).into_iter().map(|color| (color, of(self, color))).collect();
        change(self);
        let now = mana(self);
        for (color, id) in &before {
            if !now.contains(color) {
                self.lose(|x, _| Some(x) == *id);
            }
        }
        for color in now {
            let had = before.iter().any(|(c, _)| *c == color);
            if !had || of(self, color).is_none() {
                let n = AbilityId::INTRINSIC + color as u16;
                self.gain(tap_for(color), AbilityId::new(self.since, n));
            }
        }
    }
    /// New subtypes replace those of the same set, unless they are "in addition". Those that
    /// don't fit its card types do nothing. [CR 205.1a, 205.1b, 205.3d]
    fn set_subtypes(&mut self, types: &[Subtype], keep: bool) {
        let fitting: Vec<_> = types.iter().filter(|t| t.kind().fits(self.types)).collect();
        if !keep {
            // A land that becomes a basic land type loses the abilities it has by itself.
            // [CR 305.7]
            if fitting.iter().any(|s| s.basic_land_color().is_some()) {
                let own = self.since;
                self.lose(|id, _| id.at == own);
            }
            self.subtypes.retain(|s| fitting.iter().all(|t| t.kind() != s.kind()));
        }
        for t in fitting {
            if !self.subtypes.contains(t) {
                self.subtypes.push(*t);
            }
        }
    }
}
