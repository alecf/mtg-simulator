//! What effects forbid, and when they allow casting (CR 101.2, 601.3, 602.5,
//! 614.17).

use crate::{
    announce::{Means, OwnPermit, Permit},
    card::{
        Ability, Affected, AsThoughFlash, Body, Cant, Caused, Condition, Cost, Effect, Filter,
        HandSize, Keyword, MayPlay, Modify, Ref, Slot, Special, SpecialCost, SpecialTime, Until,
        When,
    },
    decision::{Choice, Form},
    eval::{Paying, Scope},
    event::{Event, Move, MoveCause, ThanksTo},
    keywords,
    kinds::{Has, Kinds},
    layers::{BEGAN, IT, Lasting},
    state::{Announced, Cause, Game, ObjKind, PlayerSet, Zone, paid_as},
    types::{CardType, CounterKind, Designation, Entity, ObjId, POISON, PlayerId},
    view::AbilityId,
    words::has_x,
};
use serde::{Deserialize, Serialize};
use std::{borrow::Cow, ops::Range, sync::LazyLock};

/// This quality of a card, if it were on the stack as a spell.
fn as_a_spell(f: &Filter) -> Filter {
    with_spell(f, &|f| {
        matches!(f, Filter::Spell | Filter::In(Zone::Stack)).then_some(Filter::AllOf(vec![]))
    })
}
/// This quality of the source of an ability, asked about the ability: that is no spell, even if its
/// source is one. [CR 112.1, 113.7]
/// An ability isn't a spell, and what it can target is what it says itself.
fn as_an_ability(f: &Filter, body: Option<&Body>) -> Filter {
    let settled = |yes| if yes { Filter::AllOf(vec![]) } else { Filter::OneOf(vec![]) };
    with_spell(f, &|f| match f {
        Filter::Spell => Some(settled(false)),
        Filter::CanTargetOnly(those) => Some(settled(body.is_some_and(|b| b.targets_only(those)))),
        _ => None,
    })
}
fn with_spell(f: &Filter, now: &dyn Fn(&Filter) -> Option<Filter>) -> Filter {
    if let Some(f) = now(f) {
        return f;
    }
    let all = |v: &[Filter]| v.iter().map(|f| with_spell(f, now)).collect();
    match f {
        Filter::Not(f) => Filter::Not(Box::new(with_spell(f, now))),
        Filter::OneOf(v) => Filter::OneOf(all(v)),
        Filter::AllOf(v) => Filter::AllOf(all(v)),
        f => f.clone(),
    }
}

/// What can't be a target, and whatever is treated as though it lacked the ability that says so.
/// [CR 702.11e]
pub(crate) type Bar<'a> = (Cow<'a, Scope>, &'a [Filter], Vec<(Cow<'a, Scope>, &'a [Filter])>);

/// Under this, an effect notes that the one card that it lets a player cast has been cast.
const USED: &str = "#used up";

/// An effect that lets a player play a card, and what else it does then. [CR 601.3]
pub(crate) struct Permission {
    pub source: ObjId,
    /// Which of its abilities it is, as `Working` counts them.
    pub index: usize,
    pub player: PlayerId,
    /// If it can be used only once each turn, or something happens when it is: the ability.
    pub once: Option<AbilityId>,
    pub gains: Vec<Modify>,
    pub scope: Scope,
    /// Whether it is a lasting effect that can be used up or says something else about the card.
    says_more: bool,
    pub thanks: ThanksTo,
}
impl Permission {
    pub fn choice(&self) -> Choice {
        Choice::Because { obj: self.source, ability: self.index }
    }
    /// That it is used now, and what this card gains by it. [CR 400.7b, 400.7i, 611.3d]
    pub fn used(&self, g: &Game, card: ObjId) -> (Option<Event>, Option<Box<Lasting>>) {
        let (player, source) = (self.player, self.source);
        let using = self.once.map(|this| Event::UsePermission { player, source, this });
        if self.gains.is_empty() {
            return (using, None);
        }
        let gain = g.begin_lasting(vec![card], &self.gains, &Until::Forever, &self.scope);
        let gain = gain.into_iter().find_map(|e| match e {
            Event::Lasting(e) => Some(e),
            _ => None,
        });
        (using, gain)
    }
}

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

/// An ability that works now, or what a spell or ability said when it resolved that
/// goes on changing the rules of the game.
#[derive(Clone, Copy)]
pub(crate) struct Working<'a> {
    pub source: ObjId,
    pub you: PlayerId,
    /// Which one of the object's abilities, or of what the effect says.
    pub index: usize,
    pub ability: &'a Ability,
    pub this: AbilityId,
    pub lasting: Option<&'a Lasting>,
    /// The player who has it, who is `you` too, and which of the abilities that this gives
    /// players it is. [CR 702.11c]
    pub bearer: Option<(PlayerId, u16)>,
}

/// What an ability says can't happen, and the scope for that.
pub(crate) type Ban<'a> = (Cow<'a, Scope>, &'a Cant);

impl<'a> Working<'a> {
    pub fn scope(&self) -> Cow<'a, Scope> {
        let own = || Cow::Owned(Scope::new(self.source, self.you).given(self.this).of_static());
        let s = self.lasting.map_or_else(own, |e| Cow::Borrowed(&e.scope));
        match self.bearer {
            Some((p, _)) => Cow::Owned(Scope { you: p, bearer: Some(p), ..s.into_owned() }),
            None => s,
        }
    }
}

/// The conditions that it consists of.
pub(crate) fn all_of(c: &Condition) -> &[Condition] {
    if let Condition::AllOf(v) = c { v } else { std::slice::from_ref(c) }
}

impl Game {
    /// Whether they reveal each card they draw. [CR 121.9]
    pub(crate) fn reveals_drawn(&self, p: PlayerId) -> bool {
        self.working(&[Has::RevealsDrawn]).any(|w| match w.ability {
            Ability::RevealsDrawn(who) => self.ref_players(who, &w.scope()).contains(&p),
            _ => false,
        })
    }
    /// Abilities that work all the time, on the battlefield or as emblems, and what
    /// effects have changed about the rules for a time.
    /// [CR 113.6, 113.6p, 611.2c, 613.11]
    pub(crate) fn working(&self, kinds: &[Has]) -> impl Iterator<Item = Working<'_>> {
        self.working_among(Some(Kinds::these(kinds)))
    }
    pub(crate) fn all_working(&self) -> impl Iterator<Item = Working<'_>> {
        self.working_among(None)
    }
    fn working_among(&self, kinds: Option<Kinds>) -> impl Iterator<Item = Working<'_>> {
        const INDIRECT: Kinds = Kinds::these(&[Has::PlayersHave]);
        let asked = move |a: &Ability| kinds.is_none_or(|k| k.has(a));
        let may_have = move |o: &ObjId| kinds.is_none_or(|k| self.kinds(*o).meets(k.and(INDIRECT)));
        let any = kinds.is_none_or(|k| self.kinds_at_work().meets(k.and(INDIRECT)));
        let field = if any { &self.battlefield[..] } else { &[] };
        let others = if any { [&self.command[..], &self.stack] } else { [&[][..]; 2] };
        let all = field.iter().chain(others.into_iter().flatten());
        // Commanders and Attraction cards that lie in the command zone do nothing there, unless they
        // say so. [CR 113.6, 113.6b]
        let card = move |o: &ObjId| {
            let o = self.obj(*o);
            let card = matches!(o.kind, crate::state::ObjKind::Card(_));
            o.zone == Zone::Command && card && o.controller.is_none()
        };
        let all = all.filter(move |o| may_have(o));
        let all = all.flat_map(move |o| {
            let idle = card(o);
            let it = self.obj(*o);
            let you = it.controller.unwrap_or(it.owner);
            let c = self.chars(*o);
            // Those of spells are for the spells themselves, unless they say otherwise.
            // [CR 113.6, 702.61a]
            let on_stack = it.zone == Zone::Stack;
            let works = move |a: &Ability| {
                if idle {
                    return matches!(a, Ability::CostChange(c) if c.in_command_zone);
                }
                let far = match a {
                    Ability::Cant { zone, .. } => *zone == Zone::Stack,
                    Ability::CostChange(c) => c.on_stack,
                    _ => false,
                };
                far == on_stack
            };
            let all = c.abilities.iter().enumerate().filter(move |(_, a)| works(a));
            all.map(move |(index, ability)| Working {
                source: *o,
                you,
                index,
                ability,
                this: c.ability_id(index),
                lasting: None,
                bearer: None,
            })
        });
        let begun = self.lasting.with(kinds.map(|k| k.and(INDIRECT)));
        let begun = begun.filter(|e| self.has_begun(e));
        let lasting = begun.flat_map(|e| {
            e.rules.iter().enumerate().map(|(index, ability)| Working {
                source: e.scope.source,
                you: e.scope.you,
                index,
                ability,
                this: AbilityId::new(e.timestamp, index as u16),
                lasting: Some(e),
                bearer: None,
            })
        });
        let all = all.chain(lasting).filter(move |w| asked(w.ability) || INDIRECT.has(w.ability));
        all.flat_map(move |w| {
            let theirs = self.players_have(&w, asked);
            asked(w.ability).then_some(w).into_iter().chain(theirs)
        })
    }
    /// The abilities that this one says players have.
    /// [CR 113.1b, 613.10, 702.11c, 702.16b, 702.18a]
    fn players_have<'a>(
        &self,
        w: &Working<'a>,
        asked: impl Fn(&Ability) -> bool,
    ) -> Vec<Working<'a>> {
        let Ability::PlayersHave { who, have, only_if } = w.ability else { return vec![] };
        if !have.iter().any(|a| asked(a) || a.means().iter().any(&asked)) {
            return vec![];
        }
        let s = w.scope();
        if !only_if.as_ref().is_none_or(|c| self.holds(c, &s)) {
            return vec![];
        }
        let have = have.iter().flat_map(|a| std::iter::once(a).chain(a.means()));
        let have: Vec<_> = have.collect();
        let one = |p| {
            let each = have.iter().enumerate().filter(|(_, a)| asked(a));
            each.map(move |(i, a)| Working {
                you: p,
                ability: a,
                bearer: Some((p, i as u16)),
                ..*w
            })
        };
        self.ref_players(who, &s).into_iter().flat_map(one).collect()
    }
    /// The keyword ability that this is, or is part of what one means.
    fn word_of(&self, w: &Working) -> Option<Keyword> {
        let find = |all: &[Ability], i: usize| {
            let place = keywords::places(all).find(|p| p.contains(&i))?;
            all[place.start].word()
        };
        match (w.bearer, w.lasting) {
            (None, None) => self.chars(w.source).keyword_of(w.index),
            (None, Some(_)) => None,
            (Some((_, i)), _) => {
                let from = match w.lasting {
                    Some(e) => &e.rules[w.index],
                    None => &self.chars(w.source).abilities[w.index],
                };
                let Ability::PlayersHave { have, .. } = from else { return None };
                find(&keywords::spelled_out(have), i as usize)
            }
        }
    }

    /// Whether one of these is about it. [CR 702.11b, 702.16b, 702.18a]
    pub(crate) fn is_hidden(&self, e: Entity, bars: &[Bar]) -> bool {
        let is = |s: &Scope, what: &[Filter]| self.has_qualities(e, what, s);
        bars.iter()
            .any(|(bar, what, lifted)| is(bar, what) && !lifted.iter().any(|(s, what)| is(s, what)))
    }
    /// Whether an effect says that the damage this deals is dealt as though it had a keyword.
    /// [CR 609.4]
    pub(crate) fn damages_as_though(&self, source: ObjId, whom: Entity, k: Keyword) -> bool {
        self.working(&[Has::DamageAsThough]).any(|w| {
            let Ability::DamageAsThough { by, has, to, only_if } = w.ability else { return false };
            let s = || w.scope();
            *has == k
                && self.has_qualities(source.into(), by, &s())
                && (to.is_empty() || self.has_qualities(whom, to, &s()))
                && only_if.as_ref().is_none_or(|c| self.holds(c, &s()))
        })
    }
    /// "Instead all but one of those counters are removed." [CR 120.3c, 614.1a]
    pub(crate) fn keeps_loyalty(&self, e: Entity) -> bool {
        self.working(&[Has::KeepsLoyalty]).any(|w| {
            let Ability::KeepsLoyalty { what, only_if } = w.ability else { return false };
            self.has_qualities(e, what, &w.scope())
                && only_if.as_ref().is_none_or(|c| self.holds(c, &w.scope()))
        })
    }

    /// What stops things from being the target of what the scope is about.
    pub(crate) fn hidden_from(&self, s: &Scope) -> Vec<Bar<'_>> {
        // [CR 609.4, 702.11e]
        let though = self.working(&[Has::TargetAsThough]).filter_map(|w| match w.ability {
            Ability::TargetAsThough { what, lacks, by } => {
                let scope = w.scope();
                let theirs = self.ref_players(by, &scope).contains(&s.you);
                theirs.then_some((scope, &what[..], *lacks))
            }
            _ => None,
        });
        let though: Vec<_> = though.collect();
        let all = self.working(&[Has::Cant]).filter_map(|w| match w.ability {
            Ability::Cant { what: Cant::BeTargeted { .. }, .. } => {
                Some((self.cant(w.ability, || w.scope())?, self.word_of(&w)))
            }
            _ => None,
        });
        let will_be_cast = s.paying == Paying::Cast && self.obj(s.source).zone != Zone::Stack;
        let from = |from: &[Filter], bar: &Scope| {
            // From a player means from their abilities as well. [CR 702.16k]
            let theirs = |f: &Filter| matches!(f, Filter::BelongsTo(r) if self.ref_players(r, bar).contains(&s.you));
            // A card that would be cast is asked about as the spell it would be. [CR 601.2a, 601.2c]
            let from = match (will_be_cast, s.this) {
                (true, _) => Cow::Owned(from.iter().map(as_a_spell).collect::<Vec<_>>()),
                (_, Some(id)) => {
                    let c = self.chars(s.source);
                    let body = c.position(id).and_then(|i| match &c.abilities[i] {
                        Ability::Activated(a) => Some(&a.body),
                        Ability::Triggered(a) => Some(&a.body),
                        _ => None,
                    });
                    let one = |f: &Filter| as_an_ability(f, body.map(|b| &**b));
                    Cow::Owned(from.iter().map(one).collect())
                }
                _ => Cow::Borrowed(from),
            };
            self.has_qualities(s.source.into(), &from, bar) || from.iter().any(theirs)
        };
        let mut out = vec![];
        for ((bar, cant), word) in all {
            let Cant::BeTargeted { what, from: by, of, abilities, not_triggered } = cant else {
                continue;
            };
            if *abilities && s.this.is_none() || *not_triggered && s.triggered {
                continue;
            }
            if !of.as_ref().is_none_or(|r| self.ref_players(r, &bar).contains(&s.you))
                || !from(by, &bar)
            {
                continue;
            }
            let lifted = though.iter().filter(|x| word.is_some_and(|w| w.is(x.2)));
            let lifted: Vec<_> = lifted.map(|x| (x.0.clone(), x.1)).collect();
            out.push((bar, &what[..], lifted));
        }
        out
    }
    pub(crate) fn abilities_of(&self, o: ObjId) -> impl Iterator<Item = (ObjId, usize, &Ability)> {
        self.chars(o).abilities.iter().enumerate().map(move |(i, a)| (o, i, a))
    }

    /// Whether an ability or effect with the scope `from` about these spells or abilities is about what
    /// `s` is casting or activating. Returns the scope for the rest of the ability, in
    /// which the player doing that is `Ref::TriggeringPlayer`. If `open`, choices that
    /// aren't made yet are taken to go whichever way makes it apply.
    pub(crate) fn affects(
        &self,
        of: &Affected,
        from: &Scope,
        s: &Scope,
        open: bool,
    ) -> Option<Scope> {
        // What is cast, or the source of what is activated, is `Triggering`.
        let cause = Cause { player: Some(s.you), objects: vec![s.source], ..Cause::default() };
        let scope = Scope { x: s.x, cause, ..from.clone() };
        let by =
            |r: &Option<_>| r.as_ref().is_none_or(|r| self.ref_players(r, &scope).contains(&s.you));
        let like = |what: &[Filter]| {
            let known = |f: &&Filter| !(open && self.is_open(f, s.source));
            let what: Vec<_> = what.iter().filter(known).cloned().collect();
            // The spell, by what this says about the card that it was. For lasting effects,
            // `find_on_stack` has done that. [CR 400.7h]
            let was_linked = |f: &Filter| match f {
                Filter::Among(r @ Ref::Linked(_)) if s.paying == Paying::Cast => {
                    let now = Ref::Now(Box::new(r.clone()));
                    self.refs(&now, &scope).contains(&s.source.into())
                }
                _ => false,
            };
            let what: Vec<_> = what.into_iter().filter(|f| !was_linked(f)).collect();
            self.has_qualities(s.source.into(), &what, &scope)
        };
        let affected = match (of, s.paying) {
            // Those of a spell itself work from wherever it is cast. [CR 113.6d, 113.6e]
            (Affected::This, Paying::Cast) => from.source == s.source,
            (Affected::Spells { cast_by, what, from: zones, paid }, Paying::Cast) => {
                let o = self.obj(s.source);
                // Taken to be paid, or paid already.
                let is_paid = |name: &Slot| {
                    let known = o.announced.iter().flat_map(|a| a.paid.keys());
                    known.chain(&s.assumed).any(|p| crate::state::is_paid_as(p, name))
                };
                if !paid.as_ref().is_none_or(is_paid) {
                    return None;
                }
                let cast_from = o.announced.as_ref().and_then(|a| a.cast_from).unwrap_or(o.zone);
                by(cast_by) && like(what) && (zones.is_empty() || zones.contains(&cast_from))
            }
            (Affected::Next { like: what }, Paying::Cast) => match from.slots.get(IT) {
                Some(it) => it.contains(&s.source.into()),
                None => from.you == s.you && like(what),
            },
            (
                Affected::Abilities {
                    activated_by,
                    of,
                    mana,
                    only_mana,
                    loyalty,
                    but_loyalty,
                    word,
                    targets,
                    first,
                    tap,
                },
                Paying::Activate { mana: m, loyalty: l, word: w, tap: t, .. },
            ) => {
                (*mana || !m)
                    && (t || !tap)
                    && (m || !only_mana)
                    && (l || !loyalty)
                    && !(l && *but_loyalty)
                    && word.is_none_or(|k| w.is_some_and(|w| w.is(k)))
                    && by(activated_by)
                    && (of.is_empty() || self.matches(s.source.into(), of, &scope))
                    && (targets.is_empty() || open || {
                        let mut all = s.targets.iter().flatten();
                        all.any(|t| self.has_qualities(*t, targets, &scope))
                    })
                    && !(*first && self.has_aimed_at(s.you, targets, &scope))
            }
            (Affected::OwnGiven, Paying::Activate { .. }) => {
                // By itself, or by the effect that gave it this rule as well.
                let same = |a: AbilityId| match from.this {
                    Some(rule) if rule.at != 0 => (a.at, a.by) == (rule.at, rule.by),
                    _ => a.at != 0 && a.by == from.source,
                };
                from.source == s.source && s.this.is_some_and(same)
            }
            (Affected::Special { of, by: who, what }, Paying::Special(now)) => {
                of.covers(now) && by(who) && self.has_qualities(s.source.into(), what, &scope)
            }
            _ => false,
        };
        affected.then_some(scope)
    }

    /// Whether a quality of a spell being cast depends on choices still to be made.
    fn is_open(&self, f: &Filter, spell: ObjId) -> bool {
        match f {
            Filter::Targets(_) | Filter::TargetsOnly(_) | Filter::TargetCount(..) => true,
            Filter::ManaValue(..) | Filter::EvenManaValue => {
                self.has_qualities(spell.into(), &[Filter::HasX], &Scope::new(spell, PlayerId(0)))
            }
            Filter::Not(f) => self.is_open(f, spell),
            Filter::OneOf(v) | Filter::AllOf(v) | Filter::Bracketed(v) => {
                v.iter().any(|f| self.is_open(f, spell))
            }
            _ => false,
        }
    }
    pub(crate) fn is_open_condition(&self, c: &Condition, spell: ObjId) -> bool {
        match c {
            Condition::Compare(a, _, b) => has_x(a) || has_x(b),
            Condition::Is(_, f) => f.iter().any(|f| self.is_open(f, spell)),
            Condition::Not(c) => self.is_open_condition(c, spell),
            Condition::AllOf(v) | Condition::AnyOf(v) => {
                v.iter().any(|c| self.is_open_condition(c, spell))
            }
            _ => false,
        }
    }

    // ---- Zones ----

    /// Whether `p` can cast this from where it is for its usual costs, and which other costs
    /// something allows instead. [CR 118.9, 601.3]
    pub(crate) fn permit(&self, p: PlayerId, card: ObjId) -> Permit {
        let mut own = self.own_permits(p, card, &self.special_permissions());
        let anyway = own.is_empty();
        let special = |o: &OwnPermit| {
            o.paying.is_some() || !o.plus.is_empty() || o.name.is_some() || o.word.is_some()
        };
        // What it costs instead is only for what may be cast. Where a whole zone may be played for
        // some cost only, that is one of these.
        let paid = self.paid_permits(p, card);
        let usual = anyway && paid.is_empty()
            || !own.iter().all(special)
            || self.obj(card).zone == Zone::Hand
            || self.allowed(p, true).contains(&card);
        own.extend(paid);
        Permit { usual, own: own.into_iter().filter(special).collect() }
    }
    /// For what `p` can cast this from its zone rather than for its mana cost, because an effect
    /// that is about the whole zone says so. [CR 118.9, 601.3]
    fn paid_permits(&self, p: PlayerId, card: ObjId) -> Vec<OwnPermit> {
        type One<'a> = (
            Option<&'a Vec<Cost>>,
            &'a [Cost],
            Option<Keyword>,
            Option<(ObjId, AbilityId)>,
            Option<(Vec<Modify>, Scope)>,
            Option<Slot>,
        );
        let mut out: Vec<One> = vec![];
        if self.chars(card).is(CardType::Land) {
            return vec![];
        }
        for w in self.may_play_from(p) {
            let Ability::MayPlayFrom {
                from,
                or_from,
                what,
                once,
                paying,
                plus,
                word,
                whose,
                gains,
                ..
            } = w.ability
            else {
                continue;
            };
            if paying.is_none() && plus.is_empty() && word.is_none() {
                continue;
            }
            let there = self.obj(card);
            let own = self.is_one_of(p, there, whose, &w.scope());
            if (there.zone == *from || Some(there.zone) == *or_from)
                && own
                && self.has_qualities(card.into(), what, &w.scope())
                && !(*once && !self.may_use_again(&w))
            {
                let gains = (!gains.is_empty()).then(|| (gains.clone(), w.scope().into_owned()));
                let uses = (*once || self.is_watched(&w)).then_some((w.source, w.this));
                out.push((paying.as_ref(), plus, *word, uses, gains, None));
            }
        }
        for w in self.working(&[Has::MayPayFor]) {
            let Ability::MayPayFor { who, what, from, cost, once, name, .. } = w.ability else {
                continue;
            };
            let s = w.scope();
            if self.ref_players(who, &s).contains(&p)
                && (from.is_empty() || from.contains(&self.obj(card).zone))
                && self.has_qualities(card.into(), what, &s)
                && !(*once && !self.may_use_again(&w))
            {
                let uses = once.then_some((w.source, w.this));
                out.push((Some(cost), &[], None, uses, None, name.clone()));
            }
        }
        let first = self.chars(card).abilities.len() + 100;
        let each = out.into_iter().enumerate();
        each.map(|(i, (paying, plus, word, uses, gains, name))| OwnPermit {
            uses,
            gains,
            cost_of: None,
            word,
            ability: first + i,
            id: AbilityId::new(0, 0),
            written: None,
            paying: paying.cloned(),
            plus: plus.to_vec(),
            name,
        })
        .collect()
    }
    /// The abilities of a card in a graveyard or in exile that let its owner cast it, and what
    /// for. Casting isn't playing a land. [CR 113.6f, 604.6, 701.18b]
    /// `effects` are the `special_permissions`.
    fn own_permits(&self, p: PlayerId, card: ObjId, effects: &[Working]) -> Vec<OwnPermit> {
        let there = self.obj(card);
        if ![Zone::Graveyard, Zone::Exile].contains(&there.zone) {
            return vec![];
        }
        let mut out = self.permits_of_effects(p, card, effects);
        let turned = self.abilities_to_turn(card);
        let c = turned.map_or_else(|| self.chars(card), |c| c);
        let abilities = &c.abilities;
        if !abilities.iter().any(|a| matches!(a, Ability::MayCastFrom { .. }))
            || there.owner != p && !self.borrows(p, there.zone)
        {
            return out;
        }
        let s = Scope::new(card, p);
        let all = abilities.iter().enumerate();
        out.extend(all.filter_map(|(i, a)| match a {
            Ability::MayCastFrom {
                zones,
                play,
                only_if,
                paying,
                plus,
                name,
                transformed,
                word,
            } if zones.contains(&there.zone)
                && *transformed == turned.is_some()
                && (*play || !self.chars(card).is(CardType::Land))
                && only_if.as_ref().is_none_or(|i| self.holds(i, &s)) =>
            {
                let within = |p: &Range<usize>| p.contains(&i);
                let place = keywords::places(abilities).find(within).expect("each is somewhere");
                let id = c.ability_id(i);
                // What gives it can be spoken of in what is done to pay. [CR 201.5a]
                let speaks = |c: &Cost| !matches!(c, Cost::Mana(_) | Cost::ManaCostOf { .. });
                let paying = match paying {
                    Some(v) if id.by != ObjId(0) && v.iter().any(speaks) => {
                        Some(crate::words::given_by(v, id.by))
                    }
                    other => other.clone(),
                };
                Some(OwnPermit {
                    ability: i,
                    id,
                    written: Some(abilities[place.start].clone()),
                    paying,
                    plus: plus.clone(),
                    word: *word,
                    uses: None,
                    gains: None,
                    cost_of: None,
                    name: name.clone(),
                })
            }
            _ => None,
        }));
        out
    }
    /// Whether an effect lets `p` play that exiled card now. If it is face down, what it has to be
    /// like is about what it will be, and `p` must be allowed to look at it. [CR 406.3b, 601.3, 601.3f]
    fn lets_play(&self, w: &Working, m: &MayPlay, p: PlayerId, card: ObjId) -> bool {
        let there = self.present(card).filter(|o| m.lets_from(o.zone));
        let s = w.scope();
        let may = there.is_some_and(|o| {
            (if m.by_owner { o.owner == p } else { w.you == p })
                && (o.face_down.is_none() && !o.zone.is_hidden() || o.known_by.contains(p))
        }) && s.numbers.get(BEGAN).is_none_or(|n| self.turn.number > *n as u32)
            && m.most.or(m.once.then_some(1)).is_none_or(|n| self.played_for(&s) < n);
        may && {
            // What it will be matters only if it has to be like something.
            let g = match m.what {
                Ref::Those(..) | Ref::All(_) => self.as_played(p, card),
                _ => Cow::Borrowed(self),
            };
            g.ref_objects(&m.what, &s).contains(&card)
        } && m.only_if.as_ref().is_none_or(|c| self.holds(c, &Scope { you: p, ..s.into_owned() }))
    }
    /// If what lets `p` cast this card says that mana of any type can be spent on it: whether that
    /// is only of any color. [CR 609.4b]
    pub(crate) fn allows_any_mana(&self, p: PlayerId, card: ObjId) -> Option<bool> {
        let all = self.working(&[Has::MayPlay]).chain(self.may_play_from(p));
        let all = all.filter_map(|w| match w.ability {
            Ability::MayPlay(m) => (m.any_mana && self.lets_play(&w, m, p, card)).then_some(false),
            Ability::MayPlayFrom {
                from,
                or_from,
                what,
                once,
                any_mana: true,
                colors_only,
                whose,
                ..
            } => {
                let there = self.obj(card);
                let may = (there.zone == *from || Some(there.zone) == *or_from)
                    && self.is_one_of(p, there, whose, &w.scope())
                    && !(*once && !self.may_use_again(&w))
                    && self.has_qualities(card.into(), what, &w.scope());
                may.then_some(*colors_only)
            }
            _ => None,
        });
        all.min()
    }
    /// Whether what lets `p` cast this card says that colorless mana can be spent on it as though
    /// it were mana of any color. [CR 609.4b]
    pub(crate) fn allows_colorless(&self, p: PlayerId, card: ObjId) -> bool {
        self.working(&[Has::MayPlay]).any(|w| {
            matches!(w.ability, Ability::MayPlay(m)
                if m.colorless_as_any && self.lets_play(&w, m, p, card))
        })
    }
    /// The same for mana from snow sources. [CR 609.4b]
    pub(crate) fn allows_snow(&self, p: PlayerId, card: ObjId) -> bool {
        self.may_play_from(p).any(|w| {
            let Ability::MayPlayFrom { from, what, whose, snow_as_any: true, .. } = w.ability
            else {
                return false;
            };
            let there = self.obj(card);
            there.zone == *from
                && self.is_one_of(p, there, whose, &w.scope())
                && self.has_qualities(card.into(), what, &w.scope())
        })
    }
    /// "You may activate [equip] abilities any time you could cast an instant." [CR 602.5d]
    pub(crate) fn as_though_flash(&self, s: &Scope) -> bool {
        self.working(&[Has::AsThoughFlash]).any(|w| match w.ability {
            Ability::AsThoughFlash(f)
                if matches!(f.of, Affected::Abilities { .. } | Affected::Special { .. }) =>
            {
                let of = self.affects(&f.of, &w.scope(), s, false);
                of.is_some_and(|x| f.only_if.as_ref().is_none_or(|c| self.holds(c, &x)))
            }
            _ => false,
        })
    }
    /// The lasting effects that let a player cast the exiled card that this puts on the stack.
    pub(crate) fn cast_this_way(&self, m: &Move) -> Vec<u64> {
        let (MoveCause::Cast, Some(p)) = (m.cause, m.controller) else { return vec![] };
        // Its other face may be what they are allowed to cast.
        let g = match m.side {
            0 => Cow::Borrowed(self),
            n => Cow::Owned(self.with_form(m.obj, Form::Side(n))),
        };
        let all = g.working(&[Has::MayPlay]).filter(|w| match w.ability {
            Ability::MayPlay(may) => w.lasting.is_some() && g.lets_play(w, may, p, m.obj),
            _ => false,
        });
        let all = all.filter_map(|w| w.lasting.map(|e| e.timestamp));
        all.filter(|at| m.thanks_to.as_ref().is_none_or(|t| t.effects.contains(at))).collect()
    }
    /// The effect that lets a player cast only one card and now has, unless another one, or what
    /// is always so, lets them as well.
    pub(crate) fn uses_up(&self, m: &Move) -> Option<u64> {
        let (MoveCause::Cast | MoveCause::PlayLand, Some(p)) = (m.cause, m.controller) else {
            return None;
        };
        let all = self.working(&[Has::MayPlay]).filter_map(|w| match w.ability {
            Ability::MayPlay(may)
                if self.lets_play(&w, may, p, m.obj)
                    && m.thanks_to.as_ref().is_none_or(|t| {
                        w.lasting.is_some_and(|e| t.effects.contains(&e.timestamp))
                    }) =>
            {
                Some((may.once || may.most.is_some(), w.lasting?.timestamp))
            }
            _ => None,
        });
        let all: Vec<_> = all.collect();
        let once = all.iter().all(|(once, _)| *once);
        all.first().filter(|_| once).map(|(_, at)| *at)
    }
    pub(crate) fn has_used_up(&mut self, at: u64) {
        self.lasting.change(
            |e| e.timestamp == at,
            |e| *e.scope.numbers.entry(USED.into()).or_insert(0) += 1,
        );
    }
    /// How many cards have been played because of this.
    fn played_for(&self, s: &Scope) -> u32 {
        s.numbers.get(USED).map_or(0, |n| *n as u32)
    }
    /// The other parts of effects that let a card be cast find the spell that it became: what
    /// began together finds the card in the same slot. [CR 400.7h]
    pub(crate) fn find_on_stack(&mut self, allowed: &[u64], card: ObjId, spell: ObjId) {
        if allowed.is_empty() {
            return;
        }
        let card = Entity::Object(card);
        let by = self.lasting.iter().filter(|e| allowed.contains(&e.timestamp));
        let slots = by.flat_map(|e| e.scope.slots.iter().map(|(k, v)| (e.scope.source, k, v)));
        let slots = slots.filter(|(.., v)| v.contains(&card));
        let slots: Vec<_> = slots.map(|(o, k, v)| (o, k.clone(), v.clone())).collect();
        let has = |e: &Lasting| e.scope.slots.values().any(|v| v.contains(&card));
        self.lasting.change(has, |e| {
            let source = e.scope.source;
            for (name, v) in &mut e.scope.slots {
                if slots.iter().any(|(o, k, was)| *o == source && k == name && was == v) {
                    v.push(spell.into());
                }
            }
        });
    }
    /// The effects that would have let a player play this card too, but aren't why they do, don't
    /// find what it becomes. [CR 400.7, 400.7h, 400.7i]
    pub(crate) fn forget_unused(&mut self, m: &Move) {
        let (Some(thanks), Some(p)) = (&m.thanks_to, m.controller) else { return };
        let card = Entity::Object(m.obj);
        let g = match m.side {
            0 => Cow::Borrowed(&*self),
            n => Cow::Owned(self.with_form(m.obj, Form::Side(n))),
        };
        let all = g.letting(p, m.obj).into_iter().filter_map(|(w, ..)| w.lasting);
        let (used, unused): (Vec<_>, Vec<_>) =
            all.partition(|e| thanks.effects.contains(&e.timestamp));
        let slots = |all: Vec<&Lasting>| {
            let of = |e: &Lasting| {
                let mut slots = e.scope.slots.clone();
                slots.retain(|_, v| v.contains(&card));
                slots.into_iter().map(|(k, v)| (e.scope.source, k, v)).collect::<Vec<_>>()
            };
            all.into_iter().flat_map(of).collect::<Vec<_>>()
        };
        let (used, mut unused) = (slots(used), slots(unused));
        drop(g);
        unused.retain(|x| !used.contains(x));
        let has = |e: &Lasting| e.scope.slots.values().any(|v| v.contains(&card));
        self.lasting.change(
            |e| !unused.is_empty() && has(e),
            |e| {
                let source = e.scope.source;
                for (name, v) in &mut e.scope.slots {
                    if unused.iter().any(|(o, k, was)| *o == source && k == name && was == v) {
                        v.retain(|x| *x != card);
                    }
                }
            },
        );
    }
    /// The effects that let players cast exiled cards for something else than their mana cost, or
    /// for which it matters later that a card was cast because of them.
    fn special_permissions(&self) -> Vec<Working<'_>> {
        let special = |w: &Working| matches!(w.ability, Ability::MayPlay(m) if m.paying.is_some() || m.word.is_some() || m.name.is_some());
        self.working(&[Has::MayPlay]).filter(special).collect()
    }
    /// What effects let `p` cast an exiled card for rather than its mana cost.
    /// [CR 702.143d, 702.170d]
    fn permits_of_effects(&self, p: PlayerId, card: ObjId, all: &[Working]) -> Vec<OwnPermit> {
        if all.is_empty() {
            return vec![];
        }
        let face = self.face_up_chars(self.obj(card));
        if face.is(CardType::Land) {
            return vec![];
        }
        let after = self.chars(card).abilities.len();
        let mut out = vec![];
        for w in all {
            let Ability::MayPlay(m) = w.ability else { continue };
            if !self.lets_play(w, m, p, card) {
                continue;
            }
            // The costs written on the card.
            let of_word = keywords::written(&face.abilities).into_iter().filter_map(|a| match a {
                Ability::Named(n) if m.word.is_some_and(|k| n.word.is(k)) => Some(n.cost.clone()),
                _ => None,
            });
            // With only a name it costs what it always does, and is known by that name.
            let named = m.paying.is_none() && m.word.is_none() && m.name.is_some();
            let costs = m.paying.iter().cloned().chain(of_word).map(Some);
            for paying in costs.chain(named.then_some(None)) {
                out.push(OwnPermit {
                    ability: after + out.len(),
                    id: AbilityId::new(0, 0),
                    written: None,
                    paying,
                    plus: vec![],
                    word: None,
                    uses: None,
                    gains: None,
                    cost_of: None,
                    name: m.name.clone(),
                });
            }
        }
        out
    }
    /// This game if that card, exiled face down, were face up, as it will be just before it is
    /// played, or if it had what it will gain as `p` casts it. [CR 406.3a, 601.2a, 610.5]
    pub(crate) fn as_played(&self, p: PlayerId, card: ObjId) -> Cow<'_, Game> {
        let o = self.obj(card);
        if o.zone == Zone::Exile && o.face_down.is_some() {
            let mut g = self.clone();
            g.objects.get_mut(card).face_down = None;
            g.apply_layers();
            return Cow::Owned(g);
        }
        if o.zone != Zone::Stack && self.begins_with(card, p) {
            let mut g = self.clone();
            g.begin_with(card, p);
            return Cow::Owned(g);
        }
        Cow::Borrowed(self)
    }
    /// Whether this card is one of those that `p` may play from where they are. "Your graveyard" is
    /// also what is as though it were. [CR 609.4a]
    fn is_one_of(&self, p: PlayerId, card: &crate::state::Object, whose: &Ref, s: &Scope) -> bool {
        match whose {
            // Exile is nobody's own.
            Ref::You if card.zone == Zone::Exile => true,
            Ref::You => card.owner == p || self.borrows(p, card.zone),
            _ => self.ref_players(whose, s).contains(&card.owner),
        }
    }
    /// Whether `p` can play cards of other players there as though they were their own.
    /// [CR 609.4a]
    fn borrows(&self, p: PlayerId, zone: Zone) -> bool {
        self.working(&[Has::AsThoughOwn])
            .any(|w| w.you == p && matches!(w.ability, Ability::AsThoughOwn(z) if *z == zone))
    }
    /// The special actions `p`, who has priority, could take with their cards. [CR 116.2]
    pub(crate) fn specials(&self, p: PlayerId, means: &Means) -> Vec<Choice> {
        let own = self.player(p);
        // Of a card nobody has shown them, they can't tell.
        let top = own.library.last().filter(|o| self.obj(**o).known_by.contains(p));
        let cards = own.hand.iter().chain(top).chain(&own.companion);
        let mut out = vec![];
        for &obj in cards {
            for (ability, a) in self.chars(obj).abilities.iter().enumerate() {
                let Some(x) = self.special_of(p, obj, a) else { continue };
                let s = Scope::new(obj, p).paying(self.paying_for_special(obj, ability));
                let now = match x.when {
                    SpecialTime::AnyTime => true,
                    SpecialTime::YourTurn => self.is_active(p) || self.as_though_flash(&s),
                    SpecialTime::Sorcery => self.is_sorcery_time(p),
                    SpecialTime::ToCast => self.could_begin_to_cast(p, obj),
                };
                let cost = if now { self.concrete(&x.cost, &s) } else { None };
                if cost.is_some_and(|cost| self.could_pay_with(p, &cost, &s, means)) {
                    out.push(Choice::Special { obj, ability });
                }
            }
        }
        out
    }
    /// What the cost of a card's special action is paid for.
    pub(crate) fn paying_for_special(&self, obj: ObjId, ability: usize) -> Paying {
        match self.chars(obj).keyword_of(ability) {
            Some(k) if k.is(Keyword::Foretell) => Paying::Special(SpecialCost::Foretell),
            Some(k) if k.is(Keyword::Plot) => Paying::Special(SpecialCost::Plot),
            _ => Paying::Else,
        }
    }
    /// The special action this ability allows from where the card is.
    pub(crate) fn special_of<'a>(
        &self,
        p: PlayerId,
        obj: ObjId,
        a: &'a Ability,
    ) -> Option<&'a Special> {
        // Once it isn't there any more, that is over. [CR 116.2g, 702.139a, 702.139c]
        static COMPANION: LazyLock<Special> = LazyLock::new(|| Special {
            cost: vec![Cost::Mana("{3}".parse().expect("valid"))],
            when: SpecialTime::Sorcery,
            zone: Zone::Outside,
            effects: ron::from_str("[Move(what: This, to: Hand)]").expect("valid"),
        });
        let x = match a {
            Ability::Special(x) => &**x,
            Ability::Companion { .. } | Ability::SetsAside { .. }
                if self.player(p).companion == Some(obj) && self.may_come_in(self.obj(obj)) =>
            {
                &*COMPANION
            }
            _ => return None,
        };
        let o = self.present(obj)?;
        let elsewhere = || {
            let all = &self.chars(obj).abilities;
            let i = all.iter().position(|b| std::ptr::eq(a, b));
            let word = i.and_then(|i| self.chars(obj).keyword_of(i));
            self.working(&[Has::SpecialFrom]).any(|w| {
                matches!(w.ability, Ability::SpecialFrom { word: k, zone, what }
                    if w.you == p && *zone == o.zone && word.is_some_and(|w| w.is(*k))
                        && self.has_qualities(obj.into(), what, &w.scope()))
            })
        };
        (o.zone == x.zone || elsewhere()).then_some(x)
    }
    /// The cards from outside the game that could be the companion of `p`. [CR 103.2b, 702.139b]
    pub(crate) fn companions(&self, p: PlayerId) -> Vec<ObjId> {
        let fits = |card: &ObjId| {
            let s = Scope::new(*card, p);
            self.chars(*card).abilities.iter().any(|a| match a {
                // A game doesn't know whether the decks are of a Limited format, so theirs has to be as
                // large as any other. One with a commander has no cards to spare. [CR 100.2a, 903.5a]
                Ability::Companion { larger, .. }
                    if *larger > 0
                        && (self.config.commander.is_some()
                            || self.player(p).library.len() < 60 + *larger as usize) =>
                {
                    false
                }
                Ability::Companion { each, is, together, .. } => {
                    let deck = self.player(p).library.iter().map(|c| Entity::from(*c));
                    let those: Vec<_> = deck.filter(|c| self.has_qualities(*c, each, &s)).collect();
                    those.iter().all(|c| self.has_qualities(*c, is, &s))
                        && self.go_together(&those, together, &s)
                }
                _ => false,
            })
        };
        self.player(p).outside.iter().copied().filter(fits).collect()
    }
    /// The cards `p` might play now, going only by where they are. [CR 601.2a, 701.18b]
    pub(crate) fn playable(&self, p: PlayerId) -> Vec<ObjId> {
        let mut out = self.player(p).hand.clone();
        out.extend(self.allowed(p, false));
        out.extend(self.castable_leaders(p));
        let others = self.borrows(p, Zone::Graveyard).then(|| self.apnap().filter(|q| *q != p));
        let others = others.into_iter().flatten().flat_map(|q| &self.player(q).graveyard);
        let own = self.player(p).graveyard.iter().chain(&self.exile);
        let effects = self.special_permissions();
        for c in own.chain(others) {
            if !out.contains(c) && !self.own_permits(p, *c, &effects).is_empty() {
                out.push(*c);
            }
        }
        out
    }
    /// Whether this is one of them.
    pub(crate) fn is_playable(&self, p: PlayerId, card: ObjId) -> bool {
        let o = self.obj(card);
        let own = match o.zone {
            Zone::Hand if o.owner == p => return true,
            Zone::Command => return self.is_castable_leader(p, card),
            Zone::Graveyard => o.owner == p || self.borrows(p, Zone::Graveyard),
            Zone::Exile => true,
            _ => false,
        };
        self.allowed(p, false).contains(&card)
            || own && !self.own_permits(p, card, &self.special_permissions()).is_empty()
    }
    /// The cards outside their hand that `p` might play because an effect says so, or, `as_usual`,
    /// for the cost that they always have.
    fn allowed(&self, p: PlayerId, as_usual: bool) -> Vec<ObjId> {
        let mut out = vec![];
        for w in self.may_play_from(p) {
            let Ability::MayPlayFrom {
                from, or_from, what, once, paying, plus, word, whose, ..
            } = w.ability
            else {
                continue;
            };
            if as_usual && (paying.is_some() || !plus.is_empty() || word.is_some())
                || *once && !self.may_use_again(&w)
            {
                continue;
            }
            let s = w.scope();
            let of = |z: Zone, q: PlayerId| match (z, self.zone(z, q)) {
                (Zone::Library, cards) => &cards[cards.len().saturating_sub(1)..],
                (_, cards) => cards,
            };
            // All of exile is one zone, whoever owns the cards. [CR 400.1]
            let owns =
                |q: PlayerId| move |c: &&ObjId| *from != Zone::Exile || self.obj(**c).owner == q;
            let mut cards: Vec<ObjId> = match whose {
                Ref::You => of(*from, p).to_vec(),
                _ => {
                    let all = self.ref_players(whose, &s).into_iter();
                    all.flat_map(|q| of(*from, q).iter().filter(owns(q))).copied().collect()
                }
            };
            cards.extend(or_from.iter().flat_map(|z| of(*z, p)));
            if !plus.is_empty() || word.is_some() {
                cards.retain(|c| !self.chars(*c).is(CardType::Land));
            }
            let yard = [Some(*from), *or_from].contains(&Some(Zone::Graveyard));
            if yard && *whose == Ref::You && self.borrows(p, Zone::Graveyard) {
                let others = self.apnap().filter(|q| *q != p);
                cards.extend(others.flat_map(|q| &self.player(q).graveyard));
            }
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
        out.extend(self.ready_spells(p));
        for w in self.working(&[Has::MayPlay]) {
            let Ability::MayPlay(m) = w.ability else { continue };
            if as_usual && m.name.is_some() {
                continue; // One of the `permits_of_effects`.
            }
            // "Play that card without paying its mana cost", or for another: a land has none. It is
            // simply played. [CR 118.9, 305.1]
            let lands = m.paying.is_some();
            if !(lands && as_usual) && m.word.is_none() {
                let of = |z: Zone| self.apnap().flat_map(move |q| self.zone(z, q)).copied();
                let others =
                    [m.from, Zone::Graveyard].into_iter().take(if m.milled { 2 } else { 1 });
                let others = others.filter(|z| *z != Zone::Exile);
                let exiled = self.exile.iter().copied().filter(|_| m.lets_from(Zone::Exile));
                let cards = exiled.chain(others.flat_map(of));
                let cards = cards.filter(|c| !lands || self.chars(*c).is(CardType::Land));
                out.extend(cards.filter(|c| self.lets_play(&w, m, p, *c)));
            }
        }
        out
    }
    /// Whether something happens when a player plays a card because of this. See
    /// `When::PlaysThisWay`.
    fn is_watched(&self, w: &Working) -> bool {
        let waits = |a: &Ability| matches!(a, Ability::Triggered(t) if matches!(t.when, When::PlaysThisWay { .. }));
        w.lasting.is_none() && self.chars(w.source).abilities.iter().any(waits)
    }
    /// What lets this player play cards from a zone. They are `you` in it, whoever has it.
    fn may_play_from(&self, p: PlayerId) -> impl Iterator<Item = Working<'_>> {
        self.working(&[Has::MayPlayFrom]).filter_map(move |w| match w.ability {
            Ability::MayPlayFrom { who: Ref::You, .. } => (w.you == p).then_some(w),
            Ability::MayPlayFrom { who, .. } => {
                let theirs = self.ref_players(who, &w.scope()).contains(&p);
                theirs.then_some(Working { you: p, ..w })
            }
            _ => None,
        })
    }
    /// "Once during each of your turns".
    fn may_use_again(&self, w: &Working) -> bool {
        let any = matches!(
            w.ability,
            Ability::MayPlayFrom { any_turn: true, .. } | Ability::MayPayFor { any_turn: true, .. }
        );
        (any || self.is_active(w.you)) && !self.turn.used.contains(&(w.source, w.this))
    }
    /// Whether other parts of that effect say something about the card that it lets a player play:
    /// about the spell if it is cast this way, and no other. [CR 400.7h]
    fn says_more(&self, e: &Lasting, card: ObjId) -> bool {
        let card = Entity::Object(card);
        let more = |e: &Lasting| {
            !e.does.is_empty() || e.rules.iter().any(|a| !matches!(a, Ability::MayPlay(_)))
        };
        more(e)
            || e.scope.slots.iter().filter(|(_, v)| v.contains(&card)).any(|(k, v)| {
                self.lasting.iter().any(|x| {
                    let same = x.scope.source == e.scope.source && x.scope.slots.get(k) == Some(v);
                    same && more(x)
                })
            })
    }
    /// The lasting effects that let `p` play this card, and whether each is only for some cost, or
    /// for one that has a name. Those are among the `permits_of_effects`.
    fn letting(&self, p: PlayerId, card: ObjId) -> Vec<(Working<'_>, &MayPlay, bool)> {
        let land = self.chars(card).is(CardType::Land);
        let all = self.working(&[Has::MayPlay]).filter_map(|w| match w.ability {
            Ability::MayPlay(m) if self.lets_play(&w, m, p, card) => {
                // A land has no mana cost to be played without, or for another cost.
                let paying = m.paying.is_some() && !land;
                Some((w, &**m, paying || m.word.is_some() || m.name.is_some()))
            }
            _ => None,
        });
        all.collect()
    }
    pub(crate) fn is_let(&self, p: PlayerId, card: ObjId) -> bool {
        self.letting(p, card).iter().any(|(w, ..)| w.lasting.is_some())
    }
    /// What those among them that are for a cost of their own do.
    pub(crate) fn thanks_to_costs(&self, p: PlayerId, card: ObjId) -> ThanksTo {
        let all = self.letting(p, card).into_iter().filter(|(.., special)| *special);
        ThanksTo {
            effects: all.filter_map(|(w, ..)| w.lasting.map(|e| e.timestamp)).collect(),
            any_mana: self.allows_any_mana(p, card),
            colorless: self.allows_colorless(p, card),
            snow: self.allows_snow(p, card),
        }
    }
    /// This game without the other lasting effects that let `p` play this card.
    pub(crate) fn only_thanks_to(&self, p: PlayerId, card: ObjId, t: &ThanksTo) -> Cow<'_, Game> {
        let all = self.letting(p, card).into_iter();
        let others: Vec<u64> = all
            .filter_map(|(w, ..)| w.lasting.map(|e| e.timestamp))
            .filter(|at| !t.effects.contains(at))
            .collect();
        if others.is_empty() {
            return Cow::Borrowed(self);
        }
        let mut g = self.clone();
        g.lasting.retain(|e| !others.contains(&e.timestamp));
        Cow::Owned(g)
    }
    /// The effects that let `p` play this card from where it is, if it matters which: one can be
    /// used only once or once each turn, the card gains something by it, or the effect says more
    /// about it. [CR 400.7h, 601.3, 611.3d]
    pub(crate) fn permissions(&self, p: PlayerId, card: ObjId) -> Vec<Permission> {
        let matters = |w: Working| match w.ability {
            Ability::MayPlayFrom { once, gains, .. } => {
                *once || !gains.is_empty() || self.is_watched(&w)
            }
            _ => false,
        };
        let zone = self.obj(card).zone;
        if zone == Zone::Hand {
            return vec![];
        }
        let once = |m: &MayPlay| m.once || m.most.is_some();
        let letting = self.letting(p, card);
        let more = |(w, m, _): &(Working, &MayPlay, bool)| {
            w.lasting.is_some_and(|e| once(m) || self.says_more(e, card))
        };
        if !letting.iter().any(more) && !self.may_play_from(p).any(matters) {
            return vec![];
        }
        let mut out = vec![];
        for w in self.may_play_from(p) {
            let Ability::MayPlayFrom {
                from,
                or_from,
                what,
                once,
                paying,
                plus,
                word,
                whose,
                gains,
                any_mana,
                colors_only,
                snow_as_any,
                ..
            } = w.ability
            else {
                continue;
            };
            // One that is only for some cost is used up by what is cast for that cost: `Way::uses`.
            let costs = paying.is_some() || !plus.is_empty() || word.is_some();
            if costs {
                continue;
            }
            let s = w.scope();
            let own = self.is_one_of(p, self.obj(card), whose, &s);
            let fits = (*from == zone || *or_from == Some(zone))
                && own
                && self.has_qualities(card.into(), what, &s);
            if !fits || *once && !self.may_use_again(&w) {
                continue;
            }
            out.push(Permission {
                source: w.source,
                index: w.index,
                player: p,
                once: (*once || self.is_watched(&w)).then_some(w.this),
                gains: gains.clone(),
                scope: s.into_owned(),
                says_more: false,
                thanks: ThanksTo {
                    effects: vec![],
                    any_mana: any_mana.then_some(*colors_only),
                    colorless: false,
                    snow: *snow_as_any,
                },
            });
        }
        for one in letting.iter().filter(|(.., special)| !special) {
            let (w, m, _) = one;
            // After its abilities come the effects that it has made.
            let after = w.lasting.map_or(0, |_| self.chars(w.source).abilities.len());
            out.push(Permission {
                source: w.source,
                index: after + w.index,
                player: p,
                once: None,
                gains: vec![],
                scope: w.scope().into_owned(),
                says_more: more(one),
                thanks: ThanksTo {
                    effects: w.lasting.iter().map(|e| e.timestamp).collect(),
                    any_mana: m.any_mana.then_some(false),
                    colorless: m.colorless_as_any,
                    snow: false,
                },
            });
        }
        // It doesn't matter which one of those is used that do nothing else, nor which one of
        // several of the same ability.
        let plain = |p: &Permission| p.once.is_none() && p.gains.is_empty() && !p.says_more;
        let mut each: Vec<Permission> = vec![];
        for p in out {
            match each.iter_mut().find(|x| plain(x) && plain(&p) || x.choice() == p.choice()) {
                Some(x) if plain(x) && plain(&p) => {
                    let (to, from) = (&mut x.thanks, p.thanks);
                    to.effects.extend(from.effects);
                    to.any_mana = to.any_mana.into_iter().chain(from.any_mana).min();
                    to.colorless |= from.colorless;
                    to.snow |= from.snow;
                }
                Some(_) => {}
                None => each.push(p),
            }
        }
        each
    }
    /// Cards in hidden zones that some players may see all the time. [CR 401.5]
    pub(crate) fn open_to(&self) -> Vec<(Vec<ObjId>, PlayerSet)> {
        let shows = |w: Working| {
            let Ability::Shows { what, to } = w.ability else { return None };
            let s = w.scope();
            let to = self.ref_players(to, &s).into_iter();
            Some((self.ref_objects(what, &s), to.fold(PlayerSet::NONE, PlayerSet::and)))
        };
        self.working(&[Has::Shows]).filter_map(shows).collect()
    }

    // ---- "Can't" ----

    /// Whether this planeswalker stays although it has no loyalty. [CR 704.5i]
    pub(crate) fn lives_without(&self, o: ObjId) -> bool {
        self.cants().any(|(s, c)| {
            matches!(c, Cant::DieWithoutLoyalty(what) if self.has_qualities(o.into(), what, &s))
        })
    }

    /// All "can't" effects of abilities that work now. [CR 101.2]
    pub(crate) fn cants(&self) -> impl Iterator<Item = Ban<'_>> {
        self.working(&[Has::Cant]).filter_map(|w| self.cant(w.ability, || w.scope()))
    }
    /// Without those that `p` ignores. [CR 116.2d]
    pub(crate) fn cants_for(&self, p: PlayerId) -> Vec<Ban<'_>> {
        let ignored = |w: &Working| {
            let id = || self.chars(w.source).ability_id(w.index);
            w.lasting.is_none()
                && !self.turn.ignored.is_empty()
                && self.turn.ignored.contains(&(p, w.source, id()))
        };
        let all = self.working(&[Has::Cant]).filter(|w| !ignored(w));
        all.filter_map(|w| self.cant(w.ability, || w.scope())).collect()
    }
    /// The effects `p` could pay to ignore. [CR 116.2d]
    pub(crate) fn ignorable(&self, p: PlayerId) -> Vec<Choice> {
        let mut out = vec![];
        for w in self.working(&[Has::Cant]).filter(|w| w.lasting.is_none()) {
            let (obj, ability, a) = (w.source, w.index, w.ability);
            if let Ability::Cant { unless_paid: Some(cost), paid_by, .. } = a
                && paid_by.as_ref().is_none_or(|r| self.ref_players(r, &w.scope()).contains(&p))
                && !self.turn.ignored.contains(&(p, obj, self.chars(obj).ability_id(ability)))
                && self.could_pay(p, cost, &Scope::new(obj, p))
            {
                out.push(Choice::Ignore { obj, ability });
            }
        }
        out
    }
    /// How many lands a player can play in a turn of theirs. [CR 305.2, 305.2a]
    pub(crate) fn land_limit(&self, p: PlayerId) -> u32 {
        let more = self.working(&[Has::MoreLands]).map(|w| match w.ability {
            Ability::MoreLands(n) if w.you == p => *n,
            _ => 0,
        });
        1 + more.sum::<u32>()
    }
    /// How many cards a player may keep, or any number of them. [CR 402.2, 613.11]
    pub(crate) fn hand_limit(&self, p: PlayerId) -> Option<usize> {
        let mut all: Vec<_> = self
            .working(&[Has::HandSize])
            .filter_map(|w| match w.ability {
                Ability::HandSize { who, to } => Some((w, who, to)),
                _ => None,
            })
            .collect();
        // [CR 613.7a]
        let own = |w: &Working| (self.obj(w.source).timestamp.max(w.this.at), w.source);
        all.sort_by_key(|(w, ..)| w.lasting.map_or_else(|| own(w), |e| (e.timestamp, w.source)));
        let mut limit = Some(7 + self.hand_modifier(p));
        for (w, who, to) in all {
            let s = w.scope();
            if self.ref_players(who, &s).contains(&p) {
                limit = match to {
                    HandSize::Is(n) => Some(self.value(n, &s, None)),
                    HandSize::Change(n) => limit.map(|x| x + self.value(n, &s, None)),
                    HandSize::Unlimited => None,
                };
            }
        }
        limit.map(|n| n.max(0) as usize) // [CR 107.1b]
    }
    /// What it says can't happen, and the scope for that.
    fn cant<'a>(&self, a: &'a Ability, scope: impl FnOnce() -> Cow<'a, Scope>) -> Option<Ban<'a>> {
        let Ability::Cant { what, only_if, .. } = a else { return None };
        let s = scope();
        only_if.as_ref().is_none_or(|c| self.holds(c, &s)).then_some((s, what))
    }

    /// The scope of an object's own abilities, whoever gave it them. [CR 109.5, 303.4e]
    pub(crate) fn own_scope(&self, o: ObjId) -> Scope {
        let it = self.obj(o);
        Scope::new(o, it.controller.unwrap_or(it.owner))
    }

    /// Whether casting or activating what is in the scope is forbidden. Before the
    /// choices are made (`open`), only if no choice could change that.
    /// [CR 601.3, 601.3a, 602.5]
    pub(crate) fn is_forbidden(&self, cants: &[Ban], s: &Scope, open: bool) -> bool {
        let own = self.abilities_of(s.source);
        let own = own.filter_map(|(o, _, a)| self.cant(a, || Cow::Owned(self.own_scope(o))));
        let mut own = own.filter(|(_, c)| matches!(c, Cant::Use(Affected::This)));
        let forbids = |(from, c): &Ban| match c {
            Cant::Use(of) => {
                !(open && of.like().iter().any(|f| self.is_open(f, s.source)))
                    && self.affects(of, from, s, false).is_some()
            }
            Cant::UseUnless { of, unless } => {
                !(open && of.like().iter().any(|f| self.is_open(f, s.source)))
                    && self.affects(of, from, s, false).is_some_and(|s| !self.holds(unless, &s))
            }
            // Spells cast before the effect began count too.
            Cant::CastMoreThan { who, each_turn } => {
                s.paying == Paying::Cast
                    && self.ref_players(who, from).contains(&s.you)
                    && self.spells_cast(s.you) >= *each_turn as usize
            }
            _ => false,
        };
        own.any(|x| forbids(&x)) || cants.iter().any(forbids)
    }

    /// Whether some effect stops this for that player.
    fn stops(&self, p: PlayerId, of: impl Fn(&Cant) -> Option<&Ref>) -> bool {
        let of = &of;
        self.cants_for(p)
            .into_iter()
            .any(|(s, c)| of(c).is_some_and(|who| self.ref_players(who, &s).contains(&p)))
    }
    /// The same for a player and those who share a life total with them.
    /// [CR 810.8a, 810.9g, 810.9h]
    fn stops_team(&self, p: PlayerId, of: impl Fn(&Cant) -> Option<&Ref>) -> bool {
        self.sharers(p).into_iter().any(|q| self.stops(q, &of))
    }
    pub(crate) fn cant_gain_life(&self, p: PlayerId) -> bool {
        self.stops_team(p, |c| if let Cant::GainLife(who) = c { Some(who) } else { None })
    }
    pub(crate) fn cant_lose_life(&self, p: PlayerId) -> bool {
        self.stops_team(p, |c| if let Cant::LoseLife(who) = c { Some(who) } else { None })
    }
    pub(crate) fn cant_lose(&self, p: PlayerId) -> bool {
        self.stops_team(p, |c| if let Cant::LoseGame(who) = c { Some(who) } else { None })
    }
    /// "You don't lose the game for having 0 or less life." [CR 104.3b, 810.8a]
    pub(crate) fn outlives(&self, p: PlayerId) -> bool {
        self.stops_team(p, |c| if let Cant::LoseForLife(who) = c { Some(who) } else { None })
    }
    pub(crate) fn cant_play_lands(&self, p: PlayerId) -> bool {
        self.stops(p, |c| if let Cant::PlayLands(who) = c { Some(who) } else { None })
    }
    /// Whether they could play this land if it were the time for it. [CR 305.2, 305.2a, 305.2b, 305.3]
    pub(crate) fn could_play_land(&self, p: PlayerId, card: ObjId) -> bool {
        // Each player of the active team can. [CR 805.4c]
        self.is_active(p)
            && self.as_played(p, card).chars(card).is(CardType::Land)
            && self.player(p).lands_played < self.land_limit(p)
            && !self.cant_play_land(p, card)
    }
    /// Whether they can't play this land, or any. [CR 305.1, 101.2]
    pub(crate) fn cant_play_land(&self, p: PlayerId, card: ObjId) -> bool {
        let from = self.obj(card).zone;
        self.cant_play_lands(p)
            || self.stops(p, |c| match c {
                Cant::PlayLandsFrom(who, zone) if *zone == from => Some(who),
                _ => None,
            })
            || self.cants_for(p).iter().any(|(s, c)| match c {
                Cant::PlayLandsLike(what) => self.has_qualities(card.into(), what, s),
                _ => false,
            })
    }
    /// [CR 104.2b, 810.8a]
    fn cant_win(&self, p: PlayerId) -> bool {
        self.stops_team(p, |c| if let Cant::WinGame(who) = c { Some(who) } else { None })
    }
    /// Which of these zones a player can search. [CR 101.2]
    pub(crate) fn searchable(&self, p: PlayerId, zones: &[Zone]) -> Vec<Zone> {
        let library = !self.stops(p, |c| if let Cant::Search(who) = c { Some(who) } else { None });
        zones.iter().copied().filter(|z| library || *z != Zone::Library).collect()
    }
    /// Whether a spell or ability of `you` can't cause `p` to do this. [CR 101.2]
    pub(crate) fn cant_be_caused(&self, to: Caused, p: PlayerId, you: PlayerId) -> bool {
        self.cants().any(|(s, c)| match c {
            Cant::Cause { by, who, to: all } => {
                all.contains(&to)
                    && self.ref_players(by, &s).contains(&you)
                    && match who {
                        Some(r) => self.ref_players(r, &s).contains(&p),
                        None => p == you,
                    }
            }
            _ => false,
        })
    }
    /// How many cards a player can still draw this turn. [CR 121.2b]
    pub(crate) fn draws_left(&self, p: PlayerId) -> u32 {
        let limit = |(s, c): Ban| match c {
            Cant::DrawMoreThan { who, each_turn } => {
                self.ref_players(who, &s).contains(&p).then_some(*each_turn)
            }
            _ => None,
        };
        let limit = self.cants_for(p).into_iter().filter_map(limit).min();
        limit.map_or(u32::MAX, |n| n.saturating_sub(self.player(p).drawn))
    }

    /// [CR 101.2, 701.21a]
    pub(crate) fn cant_be_sacrificed(&self, o: ObjId) -> bool {
        self.cants().any(|(s, c)| {
            matches!(c, Cant::BeSacrificed(what) if self.has_qualities(o.into(), what, &s))
        }) || self.triggers_spare(o)
    }
    /// Whether the triggered ability that is resolving can't have its controller sacrifice or exile
    /// this. [CR 101.2]
    fn triggers_spare(&self, o: ObjId) -> bool {
        let now = self.resolving.and_then(|o| self.present(o));
        let now = now.filter(|o| matches!(&o.kind, ObjKind::Ability(a) if a.triggered));
        let Some(you) = now.and_then(|o| o.controller) else { return false };
        self.cants().any(|(s, c)| {
            matches!(c, Cant::TriggersRemove { by, what }
                if self.ref_players(by, &s).contains(&you) && self.has_qualities(o.into(), what, &s))
        })
    }
    /// Whether `p` can't pay life for a spell or ability, or can't sacrifice `what` for it.
    /// [CR 101.2, 118.3]
    pub(crate) fn cant_pay_with(&self, p: PlayerId, what: Option<ObjId>, s: &Scope) -> bool {
        s.paying != Paying::Else
            && self.cants().any(|(own, c)| {
                let Cant::PayWith { who, life, sacrifice, but_mana } = c else { return false };
                !(*but_mana && matches!(s.paying, Paying::Activate { mana: true, .. }))
                    && self.ref_players(who, &own).contains(&p)
                    && match (what, sacrifice) {
                        (None, _) => *life,
                        (Some(o), Some(f)) => self.has_qualities(o.into(), f, &own),
                        _ => false,
                    }
            })
    }
    /// Whether counters of this kind can be put on it. [CR 614.17d]
    fn can_get_kind(&self, on: Entity, kind: &CounterKind) -> bool {
        self.can_get(on)
            && !self.cants().any(|(s, c)| {
                matches!(c, Cant::PutCountersOf { kind: k, on: what }
                    if k == kind && self.has_qualities(on, what, &s))
            })
    }
    /// Whether the "legend rule" doesn't apply to this. [CR 704.5j]
    pub(crate) fn is_beyond_legends(&self, o: ObjId) -> bool {
        self.cants().any(
            |(s, c)| matches!(c, Cant::LegendRule(what) if self.has_qualities(o.into(), what, &s)),
        )
    }
    /// [CR 514.2]
    pub(crate) fn stays_hurt(&self, o: ObjId) -> bool {
        self.cants().any(|(s, c)| {
            matches!(c, Cant::HealInCleanup(what) if self.has_qualities(o.into(), what, &s))
        })
    }
    /// Whether counters can be put on this. [CR 113.6i, 614.17d]
    pub(crate) fn can_get(&self, on: Entity) -> bool {
        let is =
            |(s, c): Ban| matches!(c, Cant::PutCounters(what) if self.has_qualities(on, what, &s));
        let entering = on.object().filter(|o| self.present(*o).is_none());
        let own = entering.into_iter().flat_map(|o| self.abilities_of(o));
        let mut own = own.filter_map(|(o, _, a)| self.cant(a, || Cow::Owned(self.own_scope(o))));
        !own.any(is) && !self.cants().any(is)
    }
    /// Whether something says that it can't become this. [CR 701.60a]
    pub(crate) fn can_become(&self, e: Entity, d: Designation) -> bool {
        let says = |(s, c): Ban| matches!(c, Cant::Become(what, x) if *x == d && self.has_qualities(e, what, &s));
        !self.cants().any(says)
    }
    /// Whether they have ventured into the dungeon as often as they may this turn. [CR 701.49]
    pub(crate) fn cant_venture(&self, p: PlayerId) -> bool {
        let most = self.cants().filter_map(|(s, c)| match c {
            Cant::VentureMoreThan { who, each_turn } if self.ref_players(who, &s).contains(&p) => {
                Some(*each_turn as usize)
            }
            _ => None,
        });
        most.min().is_some_and(|n| self.times_ventured(p) >= n)
    }
    /// Whether this player can't be given control of it. [CR 101.2]
    pub(crate) fn cant_gain_control(&self, p: PlayerId, of: ObjId) -> bool {
        self.obj(of).controller != Some(p)
            && self.cants().any(|(s, c)| {
                matches!(c, Cant::GainControl { who, what }
                    if self.ref_players(who, &s).contains(&p)
                        && self.has_qualities(of.into(), what, &s))
            })
    }
    /// Whether an effect says that this can't happen. [CR 101.2, 614.17]
    pub(crate) fn cant_happen(&self, e: &Event) -> bool {
        if self.concerns_nobody(e) || self.is_out_of_reach(e) {
            return true;
        }
        match e {
            Event::GainLife { player, .. } => self.cant_gain_life(*player),
            Event::LoseLife { player, .. } => self.cant_lose_life(*player),
            Event::Draw { player } => self.draws_left(*player) == 0,
            Event::Move(m) if self.must_stay(m) => true,
            Event::Move(m) if m.cause == MoveCause::Sacrifice => self.cant_be_sacrificed(m.obj),
            Event::Move(m)
                if m.to == Zone::Exile && m.entry.is_none() && self.triggers_spare(m.obj) =>
            {
                true
            }
            Event::RemoveCounters { from, kind, .. } => {
                let says = |(s, c): Ban| {
                    matches!(c, Cant::RemoveCounters { kind: k, from: what }
                        if k == kind && self.has_qualities(*from, what, &s))
                };
                self.cants().any(says)
            }
            Event::Do { act, player, what, .. } => {
                let says = |(_, c): Ban| matches!(c, Cant::Do(a) if a == act);
                self.cant_scheme(*act, *player, what) || self.cants().any(says)
            }
            Event::PhaseOut { obj, .. } => self.cants().any(|(s, c)| {
                matches!(c, Cant::PhaseOut(what) if self.has_qualities((*obj).into(), what, &s))
            }),
            Event::PhaseIn { obj, .. } => self.cants().any(|(s, c)| {
                matches!(c, Cant::PhaseIn(what) if self.has_qualities((*obj).into(), what, &s))
            }),
            // [CR 702.12b]
            Event::Destroy { obj, .. } => self.cants().any(|(s, c)| {
                matches!(c, Cant::BeDestroyed(what) if self.has_qualities((*obj).into(), what, &s))
            }),
            // Conceding doesn't come here: it works no matter what. [CR 101.1, 104.3a]
            Event::LoseGame { reason: crate::state::LossReason::Drawn, .. } => false,
            Event::LoseGame { player, .. } => self.cant_lose(*player),
            Event::WinGame { player } => self.cant_win(*player),
            Event::Take { player, title } => {
                let is = |(s, c): Ban| {
                    matches!(c, Cant::Take(who, what)
                        if what == title && self.ref_players(who, &s).contains(player))
                };
                self.cants().any(is)
            }
            // [CR 113.6i, 614.17d]
            // No player of a team that shares poison counters gets any if one can't. [CR 810.10c]
            Event::PutCounters { on: Entity::Player(p), kind, .. } if *kind == *POISON => {
                self.sharers(*p).into_iter().any(|q| !self.can_get(q.into()))
            }
            Event::PutCounters { on, kind, .. } => !self.can_get_kind(*on, kind),
            // [CR 110.4, 111.5, 614.17d, 701.40f]
            Event::Move(Move { entry: Some(x), .. })
            | Event::CreateToken { entry: Some(x), .. } => {
                let zone = match e {
                    Event::Move(m) => Some(self.obj(m.obj).zone),
                    _ => None,
                };
                let is = |(s, c): Ban| {
                    matches!(c, Cant::Enter { what, from }
                        if (from.is_empty() || zone.is_some_and(|z| from.contains(&z)))
                            && self.has_qualities(x.id.into(), what, &s))
                };
                self.cants().any(is)
            }
            Event::Counter { obj, .. } => {
                let is = |(s, c): Ban| {
                    let is = |o: ObjId, what: &[_]| self.has_qualities(o.into(), what, &s);
                    match c {
                        Cant::BeCountered(what) => is(*obj, what),
                        // What does it is resolving.
                        Cant::BeCounteredBy { what, by } => {
                            is(*obj, what) && self.resolving.is_some_and(|o| is(o, by))
                        }
                        _ => false,
                    }
                };
                let says = |a: &Announced| a.parts.iter().any(|p| p.body.uncounterable);
                if self.obj(*obj).announced.as_deref().is_some_and(says) {
                    return true; // [CR 603.1a]
                }
                // [CR 113.6g]
                let own = self.abilities_of(*obj);
                let mut own = own.filter_map(|(o, _, a)| self.cant(a, || Cow::Owned(self.own_scope(o))));
                own.any(is) || self.cants().any(is)
            }
            _ => false,
        }
    }
    /// "This spell can't be copied." [CR 101.2, 113.6g]
    pub(crate) fn cant_be_copied(&self, spell: ObjId) -> bool {
        let says = |a: &Announced| a.parts.iter().any(|p| p.body.uncopiable);
        if self.obj(spell).announced.as_deref().is_some_and(says) {
            return true;
        }
        let is = |(s, c): Ban| matches!(c, Cant::BeCopied(what) if self.has_qualities(spell.into(), what, &s));
        let own = self.abilities_of(spell);
        let mut own = own.filter_map(|(o, _, a)| self.cant(a, || Cow::Owned(self.own_scope(o))));
        own.any(is) || self.cants().any(is)
    }

    /// Whether a player may choose to do this: not if it includes drawing more cards
    /// than they still can, though an empty library doesn't matter, or begins with giving
    /// up what isn't there. [CR 121.2b, 121.3, 121.3a, 608.2d]
    pub(crate) fn may_choose(&self, effects: &[Effect], s: &Scope) -> bool {
        let there = match effects.first() {
            // "You may discard your hand", whatever is in it. [CR 608.2d]
            Some(Effect::Discard { these: Some(Ref::All(_)), .. }) => true,
            Some(Effect::Discard { these: Some(these), .. }) => {
                self.ref_objects(these, s).iter().any(|o| self.present(*o).is_some())
            }
            Some(Effect::Discard { who, count, .. }) => {
                let n = self.count(count, s);
                self.ref_players(who, s).into_iter().all(|p| n <= self.player(p).hand.len())
            }
            Some(Effect::Sacrifice { who, what, count, .. }) => {
                let n = self.count(count, s);
                let fits = |o: &ObjId| self.has_qualities((*o).into(), what, s);
                let has = |p| self.controlled_by(p).filter(|o| fits(o)).count();
                self.ref_players(who, s).into_iter().all(|p| n <= has(p))
            }
            Some(Effect::Choose { who, from, min, .. }) => {
                self.count(min, s) <= self.choosable(who, from, s).len()
            }
            _ => true,
        };
        there
            && effects.iter().enumerate().all(|(i, e)| match e {
                // What is chosen or found first, nobody knows yet.
                Effect::PutCounters { on: Ref::Slot(_), .. } if i > 0 => true,
                Effect::Draw { who, count, .. } => {
                    let n = self.count(count, s) as u32;
                    self.ref_players(who, s).into_iter().all(|p| n <= self.draws_left(p))
                }
                // [CR 701.63a, 608.2d]
                Effect::PutCounters { on, .. } => {
                    self.refs(on, s).into_iter().any(|e| self.can_have_counters(e))
                }
                // [CR 701.17b]
                Effect::Mill { who, count, .. } => {
                    let n = self.count(count, s);
                    self.ref_players(who, s).into_iter().all(|p| n <= self.player(p).library.len())
                }
                _ => true,
            })
    }

    // ---- Timing ----

    /// What lets a spell be cast as though it had flash. Before the choices are made
    /// (`open`), whatever might. [CR 601.3b, 601.3c, 601.3d]
    fn flash_permissions(&self, s: &Scope, open: bool) -> Vec<(&AsThoughFlash, u64)> {
        let c = self.chars(s.source);
        let own = self.abilities_of(s.source).filter_map(|(o, i, a)| {
            let from = || Scope { you: s.you, ..self.own_scope(o).given(c.ability_id(i)) };
            Some((self.lets_cast(a, from, s, open)?, c.ability_id(i).link))
        });
        let others = self.working(&[Has::AsThoughFlash]);
        let others = others.filter_map(|w| {
            Some((self.lets_cast(w.ability, || w.scope().into_owned(), s, open)?, w.this.link))
        });
        own.chain(others).collect()
    }
    fn lets_cast<'a>(
        &self,
        a: &'a Ability,
        from: impl FnOnce() -> Scope,
        s: &Scope,
        open: bool,
    ) -> Option<&'a AsThoughFlash> {
        let Ability::AsThoughFlash(f) = a else { return None };
        // For which cost it is cast isn't known yet.
        let scope = match &f.of {
            Affected::Spells { paid: Some(_), cast_by, what, from: zones } if open => {
                let (cast_by, what, from_zones) = (cast_by.clone(), what.clone(), zones.clone());
                let of = Affected::Spells { paid: None, cast_by, what, from: from_zones };
                self.affects(&of, &from(), s, open)?
            }
            of => self.affects(of, &from(), s, open)?,
        };
        let is_open =
            |c: &Condition| self.is_open_condition(c, s.source) || matches!(c, Condition::Paid(_));
        let holds = |c: &Condition| open && is_open(c) || self.holds(c, &scope);
        f.only_if.iter().flat_map(all_of).all(holds).then_some(f)
    }
    fn permission_is_open(&self, f: &AsThoughFlash, spell: ObjId) -> bool {
        matches!(&f.of, Affected::Spells { paid: Some(_), .. })
            || f.of.like().iter().any(|f| self.is_open(f, spell))
            || f.only_if
                .iter()
                .flat_map(all_of)
                .any(|c| self.is_open_condition(c, spell) || matches!(c, Condition::Paid(_)))
    }

    /// When `p` can cast this card now with priority, if at all.
    /// [CR 117.1a, 302.1, 303.1, 306.1, 307.1, 601.3, 702.8a]
    pub(crate) fn casting_time(&self, s: &Scope, sorcery_time: bool) -> Option<Timing> {
        let c = self.chars(s.source);
        if sorcery_time || c.is(CardType::Instant) || c.has(Keyword::Flash) {
            return Some(Timing::Normal);
        }
        let ways = self.flash_permissions(s, true);
        let sure = ways.iter().any(|(f, _)| !self.permission_is_open(f, s.source));
        match sure {
            _ if ways.is_empty() => None,
            true => Some(Timing::AsThoughFlash),
            false => Some(Timing::MaybeAsThoughFlash),
        }
    }
    /// Whether only the card's own ability lets it be cast at this time. [CR 601.3b, 603.7g]
    pub(crate) fn is_own_time(&self, s: &Scope, t: Timing) -> bool {
        t != Timing::Normal
            && self.flash_permissions(s, false).iter().all(|(f, _)| f.of == Affected::This)
    }
    /// What has to be paid for casting it at this time. [CR 601.3c]
    pub(crate) fn cost_of_timing(&self, s: &Scope, t: Timing) -> Vec<Cost> {
        if t == Timing::Normal {
            return vec![];
        }
        // Those that certainly apply come first, and of the others the one that costs least.
        let ways = self.flash_permissions(s, true).into_iter().map(|(f, _)| f);
        let cheapest = ways.min_by_key(|f| (self.permission_is_open(f, s.source), f.cost.len()));
        cheapest.map(|f| f.cost.clone()).unwrap_or_default()
    }

    /// The optional or alternative costs of which one has to be paid to cast it at this time, if nothing else
    /// would do. [CR 702.48a]
    pub(crate) fn costs_for_timing(&self, s: &Scope, t: Timing) -> Option<Vec<crate::card::Slot>> {
        if t != Timing::MaybeAsThoughFlash {
            return None;
        }
        let ways = self.flash_permissions(s, true).into_iter();
        ways.map(|(f, link)| {
            if let Affected::Spells { paid: Some(name), .. } = &f.of {
                return Some(name.clone());
            }
            f.only_if.iter().flat_map(all_of).find_map(|c| match c {
                Condition::Paid(name) => Some(paid_as(name, link)),
                _ => None,
            })
        })
        .collect()
    }

    /// "Cast this spell only ..." [CR 601.3, 113.6e]
    fn may_be_cast_now(&self, s: &Scope) -> bool {
        // [CR 205.4e]
        let c = self.chars(s.source);
        let legendary = c.supertypes.contains(crate::types::Supertype::Legendary)
            && (c.is(CardType::Instant) || c.is(CardType::Sorcery));
        let leads = |o: ObjId| {
            let c = self.chars(o);
            c.supertypes.contains(crate::types::Supertype::Legendary)
                && (c.is(CardType::Creature) || c.is(CardType::Planeswalker))
        };
        if legendary && !self.controlled_by(s.you).any(leads) {
            return false;
        }
        self.abilities_of(s.source).all(|(_, _, a)| match a {
            Ability::CastOnlyIf(c) => self.holds(c, s),
            _ => true,
        })
    }
    /// Whether nothing stops a player from beginning to cast this.
    pub(crate) fn may_begin(&self, s: &Scope, cants: &[Ban]) -> bool {
        self.may_be_cast_now(s) && self.is_one_spell(s.source) && !self.is_forbidden(cants, s, true)
    }
    /// The check once everything but the costs has been announced. [CR 601.2e, 601.6]
    pub(crate) fn is_legal_spell(&self, s: &Scope, t: Timing) -> bool {
        self.may_be_cast_now(s)
            && !self.is_forbidden(&self.cants_for(s.you), s, false)
            && (t != Timing::MaybeAsThoughFlash || !self.flash_permissions(s, false).is_empty())
    }
}
