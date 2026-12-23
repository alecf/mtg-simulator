//! What effects forbid, and when they allow casting (CR 101.2, 601.3, 602.5,
//! 614.17).

use crate::{
    card::{
        Ability, Affected, AsThoughFlash, Cant, Condition, Cost, Effect, Filter, Keyword, Ref,
        Value,
    },
    decision::Choice,
    eval::{Paying, Scope},
    event::Event,
    state::{Cause, Game, LossReason, ObjKind, PlayerSet, Zone},
    types::{CardType, ObjId, PlayerId},
};
use serde::{Deserialize, Serialize};

/// Why a spell can be cast at this time.
#[derive(Clone, Copy, PartialEq, Eq, Hash, Debug, Default, Serialize, Deserialize)]
pub enum Timing {
    /// Its type or flash allows it, or an effect says to cast it.
    #[default]
    Normal,
    /// An effect lets it be cast as though it had flash. That doesn't depend on
    /// choices still to be made. [CR 601.3d, 601.6a]
    AsThoughFlash,
    /// The same, but it does depend on choices. [CR 601.3b]
    MaybeAsThoughFlash,
}

impl Game {
    /// Abilities that work all the time, on the battlefield or as emblems.
    /// [CR 113.6, 113.6p]
    pub(crate) fn working(&self) -> impl Iterator<Item = (ObjId, usize, &Ability)> {
        let all = self.battlefield.iter().chain(&self.command).copied();
        all.flat_map(|o| self.abilities_of(o))
    }
    pub(crate) fn abilities_of(&self, o: ObjId) -> impl Iterator<Item = (ObjId, usize, &Ability)> {
        self.chars(o).abilities.iter().enumerate().map(move |(i, a)| (o, i, a))
    }

    /// Whether an ability of `source` about these spells or abilities is about what
    /// `s` is casting or activating. Returns the scope for the rest of the ability, in
    /// which the player doing that is `Ref::TriggeringPlayer`. If `open`, choices that
    /// aren't made yet are taken to go whichever way makes it apply.
    pub(crate) fn affects(
        &self,
        of: &Affected,
        source: ObjId,
        s: &Scope,
        open: bool,
    ) -> Option<Scope> {
        let it = self.obj(source);
        let cause = Cause { player: Some(s.you), ..Cause::default() };
        let scope = Scope { x: s.x, cause, ..Scope::new(source, it.controller.unwrap_or(s.you)) };
        let by =
            |r: &Option<_>| r.as_ref().is_none_or(|r| self.ref_players(r, &scope).contains(&s.you));
        let affected = match (of, s.paying) {
            // Those of a spell itself work from wherever it is cast. [CR 113.6d, 113.6e]
            (Affected::This, Paying::Cast) => source == s.source,
            (Affected::Spells { cast_by, what }, Paying::Cast) => {
                let known = |f: &&Filter| !(open && self.is_open(f, s.source));
                let what: Vec<_> = what.iter().filter(known).cloned().collect();
                by(cast_by) && self.has_qualities(s.source.into(), &what, &scope)
            }
            (Affected::Abilities { activated_by, of, mana }, Paying::Activate { mana: m }) => {
                (*mana || !m)
                    && by(activated_by)
                    && (of.is_empty() || self.matches(s.source.into(), of, &scope))
            }
            _ => false,
        };
        affected.then_some(scope)
    }

    /// Whether a quality of a spell being cast depends on choices still to be made.
    fn is_open(&self, f: &Filter, spell: ObjId) -> bool {
        match f {
            Filter::Targets(_) | Filter::TargetsOnly(_) | Filter::TargetCount(..) => true,
            Filter::ManaValue(..) => {
                self.has_qualities(spell.into(), &[Filter::HasX], &Scope::new(spell, PlayerId(0)))
            }
            Filter::Not(f) => self.is_open(f, spell),
            Filter::OneOf(v) => v.iter().any(|f| self.is_open(f, spell)),
            _ => false,
        }
    }
    pub(crate) fn is_open_condition(&self, c: &Condition, spell: ObjId) -> bool {
        match c {
            Condition::Compare(a, _, b) => [a, b].contains(&&Value::X),
            Condition::Is(_, f) => f.iter().any(|f| self.is_open(f, spell)),
            Condition::Not(c) => self.is_open_condition(c, spell),
            _ => false,
        }
    }

    // ---- Zones ----

    /// The cards `p` might play now, going only by where they are. [CR 601.2a]
    pub(crate) fn playable(&self, p: PlayerId) -> Vec<ObjId> {
        let mut out = self.player(p).hand.clone();
        for (o, _, a) in self.working() {
            let Ability::MayPlayFrom { from, what } = a else { continue };
            if self.obj(o).controller != Some(p) {
                continue;
            }
            let cards = self.zone(*from, p);
            let cards = match from {
                Zone::Library => &cards[cards.len().saturating_sub(1)..],
                _ => cards,
            };
            let s = Scope::new(o, p);
            let able = |c: &ObjId| {
                // Of a card nobody has shown them, they can't tell. [CR 601.3f]
                self.obj(*c).known_by.contains(p) && self.has_qualities((*c).into(), what, &s)
            };
            for c in cards.iter().filter(|c| able(c)) {
                if !out.contains(c) {
                    out.push(*c);
                }
            }
        }
        // [CR 113.6f, 604.6]
        let own = self.player(p).graveyard.iter().chain(&self.exile);
        for &c in own.filter(|c| self.obj(**c).owner == p) {
            let allows = |a: &Ability| {
                let Ability::MayCastFrom { zones, only_if } = a else { return false };
                let s = Scope::new(c, p);
                zones.contains(&self.obj(c).zone)
                    && only_if.as_ref().is_none_or(|i| self.holds(i, &s))
            };
            if self.chars(c).abilities.iter().any(allows) && !out.contains(&c) {
                out.push(c);
            }
        }
        out
    }
    /// Cards in hidden zones that some players may see all the time. [CR 401.5]
    pub(crate) fn open_to(&self) -> Vec<(Vec<ObjId>, PlayerSet)> {
        let shows = |(o, _, a): (ObjId, usize, &Ability)| {
            let Ability::Shows { what, to } = a else { return None };
            let s = Scope::new(o, self.obj(o).controller?);
            let to = self.ref_players(to, &s).into_iter();
            Some((self.ref_objects(what, &s), to.fold(PlayerSet::NONE, PlayerSet::and)))
        };
        self.working().filter_map(shows).collect()
    }

    // ---- "Can't" ----

    /// All "can't" effects of abilities that work now. [CR 101.2]
    pub(crate) fn cants(&self) -> Vec<(Scope, &Cant)> {
        self.working().filter_map(|(o, _, a)| self.cant(o, a)).collect()
    }
    /// Without those that `p` ignores. [CR 116.2d]
    pub(crate) fn cants_for(&self, p: PlayerId) -> Vec<(Scope, &Cant)> {
        let ignored = |o, i| self.turn.ignored.contains(&(p, o, i));
        let all = self.working().filter(|(o, i, _)| !ignored(*o, *i));
        all.filter_map(|(o, _, a)| self.cant(o, a)).collect()
    }
    /// The effects `p` could pay to ignore. [CR 116.2d]
    pub(crate) fn ignorable(&self, p: PlayerId) -> Vec<Choice> {
        let mut out = vec![];
        for (obj, ability, a) in self.working() {
            if let Ability::Cant { unless_paid: Some(cost), .. } = a
                && !self.turn.ignored.contains(&(p, obj, ability))
                && self.could_pay(p, cost, &Scope::new(obj, p))
            {
                out.push(Choice::Ignore { obj, ability });
            }
        }
        out
    }
    /// How many lands a player can play in a turn of theirs. [CR 305.2, 305.2a]
    pub(crate) fn land_limit(&self, p: PlayerId) -> u32 {
        let more = self.working().map(|(o, _, a)| match a {
            Ability::MoreLands(n) if self.obj(o).controller == Some(p) => *n,
            _ => 0,
        });
        1 + more.sum::<u32>()
    }
    fn cant<'a>(&self, o: ObjId, a: &'a Ability) -> Option<(Scope, &'a Cant)> {
        let Ability::Cant { what, only_if, .. } = a else { return None };
        let it = self.obj(o);
        let s = Scope::new(o, it.controller.unwrap_or(it.owner));
        only_if.as_ref().is_none_or(|c| self.holds(c, &s)).then_some((s, what))
    }

    /// Whether casting or activating what is in the scope is forbidden. Before the
    /// choices are made (`open`), only if no choice could change that.
    /// [CR 601.3, 601.3a, 602.5]
    pub(crate) fn is_forbidden(&self, cants: &[(Scope, &Cant)], s: &Scope, open: bool) -> bool {
        let own = self.abilities_of(s.source).filter_map(|(o, _, a)| self.cant(o, a));
        let own = own.filter(|(_, c)| matches!(c, Cant::Use(Affected::This)));
        let others = cants.iter().map(|(s, c)| (s.clone(), *c));
        own.chain(others).any(|(from, c)| match c {
            Cant::Use(of) => {
                let what = match of {
                    Affected::Spells { what, .. } => &what[..],
                    _ => &[],
                };
                !(open && what.iter().any(|f| self.is_open(f, s.source)))
                    && self.affects(of, from.source, s, false).is_some()
            }
            // Spells cast before the effect began count too.
            Cant::CastMoreThan { who, each_turn } => {
                s.paying == Paying::Cast
                    && self.ref_players(who, &from).contains(&s.you)
                    && self.spells_cast(s.you) >= *each_turn as usize
            }
            _ => false,
        })
    }

    /// Whether some effect stops this for that player.
    fn stops(&self, p: PlayerId, of: impl Fn(&Cant) -> Option<&Ref>) -> bool {
        let of = &of;
        self.cants_for(p)
            .into_iter()
            .any(|(s, c)| of(c).is_some_and(|who| self.ref_players(who, &s).contains(&p)))
    }
    pub(crate) fn cant_gain_life(&self, p: PlayerId) -> bool {
        self.stops(p, |c| if let Cant::GainLife(who) = c { Some(who) } else { None })
    }
    pub(crate) fn cant_lose_life(&self, p: PlayerId) -> bool {
        self.stops(p, |c| if let Cant::LoseLife(who) = c { Some(who) } else { None })
    }
    pub(crate) fn cant_lose(&self, p: PlayerId) -> bool {
        self.stops(p, |c| if let Cant::LoseGame(who) = c { Some(who) } else { None })
    }
    fn cant_win(&self, p: PlayerId) -> bool {
        self.stops(p, |c| if let Cant::WinGame(who) = c { Some(who) } else { None })
    }
    /// Which of these zones a player can search. [CR 101.2]
    pub(crate) fn searchable(&self, p: PlayerId, zones: &[Zone]) -> Vec<Zone> {
        let library = !self.stops(p, |c| if let Cant::Search(who) = c { Some(who) } else { None });
        zones.iter().copied().filter(|z| library || *z != Zone::Library).collect()
    }
    /// How many cards a player can still draw this turn. [CR 121.2b]
    fn draws_left(&self, p: PlayerId) -> u32 {
        let limit = |(s, c): (Scope, &Cant)| match c {
            Cant::DrawMoreThan { who, each_turn } => {
                self.ref_players(who, &s).contains(&p).then_some(*each_turn)
            }
            _ => None,
        };
        let limit = self.cants_for(p).into_iter().filter_map(limit).min();
        limit.map_or(u32::MAX, |n| n.saturating_sub(self.player(p).drawn))
    }

    /// Whether an effect says that this can't happen. [CR 101.2, 614.17]
    pub(crate) fn cant_happen(&self, e: &Event) -> bool {
        match e {
            Event::GainLife { player, .. } => self.cant_gain_life(*player),
            Event::LoseLife { player, .. } => self.cant_lose_life(*player),
            Event::Draw { player } => self.draws_left(*player) == 0,
            // Conceding works no matter what. [CR 101.1, 104.3a]
            Event::LoseGame { player, reason } => {
                *reason != LossReason::Conceded && self.cant_lose(*player)
            }
            Event::WinGame { player } => self.cant_win(*player),
            Event::Counter { obj } => {
                let is = |(s, c): (Scope, &Cant)| {
                    matches!(c, Cant::BeCountered(what)
                        if self.has_qualities((*obj).into(), what, &s))
                };
                // [CR 113.6g]
                let own = match self.obj(*obj).kind {
                    ObjKind::Ability(_) => None,
                    _ => Some(self.abilities_of(*obj).filter_map(|(o, _, a)| self.cant(o, a))),
                };
                own.into_iter().flatten().any(is) || self.cants().into_iter().any(is)
            }
            _ => false,
        }
    }

    /// Whether a player may choose to do this: not if it includes drawing more cards
    /// than they still can, though an empty library doesn't matter, or begins with giving
    /// up what isn't there. [CR 121.2b, 121.3, 121.3a, 608.2d]
    pub(crate) fn may_choose(&self, effects: &[Effect], s: &Scope) -> bool {
        let there = match effects.first() {
            Some(Effect::Discard { who, count }) => {
                let n = self.count(count, s);
                self.ref_players(who, s).into_iter().all(|p| n <= self.player(p).hand.len())
            }
            Some(Effect::Sacrifice { who, what, count, .. }) => {
                let n = self.count(count, s);
                let fits = |o: &ObjId| self.has_qualities((*o).into(), what, s);
                let has = |p| self.controlled_by(p).filter(|o| fits(o)).count();
                self.ref_players(who, s).into_iter().all(|p| n <= has(p))
            }
            _ => true,
        };
        there
            && effects.iter().all(|e| match e {
                Effect::Draw { who, count } => {
                    let n = self.count(count, s) as u32;
                    self.ref_players(who, s).into_iter().all(|p| n <= self.draws_left(p))
                }
                // [CR 701.17b]
                Effect::Mill { who, count } => {
                    let n = self.count(count, s);
                    self.ref_players(who, s).into_iter().all(|p| n <= self.player(p).library.len())
                }
                _ => true,
            })
    }

    // ---- Timing ----

    /// What lets a spell be cast as though it had flash. Before the choices are made
    /// (`open`), whatever might. [CR 601.3b, 601.3c, 601.3d]
    fn flash_permissions(&self, s: &Scope, open: bool) -> Vec<&AsThoughFlash> {
        let own = self.abilities_of(s.source);
        own.chain(self.working()).filter_map(|a| self.lets_cast(a, s, open)).collect()
    }
    fn lets_cast<'a>(
        &self,
        (source, _, a): (ObjId, usize, &'a Ability),
        s: &Scope,
        open: bool,
    ) -> Option<&'a AsThoughFlash> {
        let Ability::AsThoughFlash(f) = a else { return None };
        let scope = self.affects(&f.of, source, s, open)?;
        let holds =
            |c: &Condition| open && self.is_open_condition(c, s.source) || self.holds(c, &scope);
        f.only_if.as_ref().is_none_or(holds).then_some(f)
    }
    fn permission_is_open(&self, f: &AsThoughFlash, spell: ObjId) -> bool {
        let what = match &f.of {
            Affected::Spells { what, .. } => &what[..],
            _ => &[],
        };
        what.iter().any(|f| self.is_open(f, spell))
            || f.only_if.as_ref().is_some_and(|c| self.is_open_condition(c, spell))
    }

    /// When `p` can cast this card now with priority, if at all.
    /// [CR 117.1a, 302.1, 303.1, 306.1, 307.1, 601.3, 702.8a]
    pub(crate) fn casting_time(&self, s: &Scope, sorcery_time: bool) -> Option<Timing> {
        let c = self.chars(s.source);
        if sorcery_time || c.is(CardType::Instant) || c.has(Keyword::Flash) {
            return Some(Timing::Normal);
        }
        let ways = self.flash_permissions(s, true);
        let sure = ways.iter().any(|f| !self.permission_is_open(f, s.source));
        match sure {
            _ if ways.is_empty() => None,
            true => Some(Timing::AsThoughFlash),
            false => Some(Timing::MaybeAsThoughFlash),
        }
    }
    /// What has to be paid for casting it at this time. [CR 601.3c]
    pub(crate) fn cost_of_timing(&self, s: &Scope, t: Timing) -> Vec<Cost> {
        if t == Timing::Normal {
            return vec![];
        }
        let ways = self.flash_permissions(s, true);
        let cheapest = ways.into_iter().min_by_key(|f| f.cost.len());
        cheapest.map(|f| f.cost.clone()).unwrap_or_default()
    }

    /// "Cast this spell only ..." [CR 601.3, 113.6e]
    fn may_be_cast_now(&self, s: &Scope) -> bool {
        self.abilities_of(s.source).all(|(_, _, a)| match a {
            Ability::CastOnlyIf(c) => self.holds(c, s),
            _ => true,
        })
    }
    /// Whether nothing stops a player from beginning to cast this.
    pub(crate) fn may_begin(&self, s: &Scope, cants: &[(Scope, &Cant)]) -> bool {
        self.may_be_cast_now(s) && !self.is_forbidden(cants, s, true)
    }
    /// The check once everything but the costs has been announced. [CR 601.2e, 601.6]
    pub(crate) fn is_legal_spell(&self, s: &Scope, t: Timing) -> bool {
        self.may_be_cast_now(s)
            && !self.is_forbidden(&self.cants_for(s.you), s, false)
            && (t != Timing::MaybeAsThoughFlash || !self.flash_permissions(s, false).is_empty())
    }
}
