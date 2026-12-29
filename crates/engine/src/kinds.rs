//! Which kinds of abilities an object has, so that questions about one kind can pass over
//! everything else that is in the game.

use crate::{
    card::{Ability, Keyword, Would},
    state::Game,
    types::ObjId,
};
use std::sync::atomic::{AtomicU64, Ordering::Relaxed};

macro_rules! kinds {
    ($($kind:ident)*) => {
        /// Those that are asked about. Any others are `None` to [`Has::of`].
        #[derive(Clone, Copy, PartialEq, Eq, Debug)]
        pub(crate) enum Has {
            $($kind,)*
        }
        impl Has {
            #[cfg(test)]
            const ALL: &[Has] = &[$(Has::$kind,)*];
            fn of(a: &Ability) -> Option<Has> {
                match a {
                    $(Ability::$kind { .. } => Some(Has::$kind),)*
                    _ => None,
                }
            }
        }
    };
}
kinds! {
    AfterRoll AlsoDraws AlsoUntaps AnyMana AsCast AssignsAsUnblocked AsThoughFlash AsThoughHaste AsThoughOwn AsThoughUnused
    AssignsElsewhere AssignsForAttackers AssignsNegative AttackAsThough AttacksUntapped
    AttackCost BlankIsChaos BlockAsThough BlockCost BlockTapped BlocksInPiles Cant ChoosesCombat ChoosesVotes ColorlessSources ControlPlayers CostChange DamageAsThough Defines ExchangesRoll
    ExtraPlanarDie UntapsOneOf
    DrawsFromBottom HandSize
    KeepsLoyalty KeepsMana Keyword Landwalk LethalByPower LifeFor LoyaltyAsInstant LoyaltyMore LoyaltyTwice ManaBurns MayAsAttacks MayPayEcho MayPayFor MayPayToActivate MayPlay MayPlayFrom MayStayTapped MoreActivations MoreBlocks MoreCopies MoreLands MoreVotes Must
    PlayersHave Replace ReturnsAsUntaps RevealsDrawn RevealsFirstDrawn Shows SpecialFrom Static StrongerFor TapsForMana TargetAsThough Triggered
    TriggersAgain UsesToughness
}

/// A set of kinds.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub(crate) struct Kinds(u128);

impl Kinds {
    pub const NONE: Kinds = Kinds(0);
    /// Activated abilities that are mana abilities.
    pub const MANA: Kinds = Kinds(1 << 125);
    /// The other activated abilities.
    pub const USABLE: Kinds = Kinds(1 << 124);
    /// Triggered abilities that are mana abilities.
    pub const ADDS_MANA: Kinds = Kinds(1 << 123);
    /// Replacement effects that change the mana that something makes.
    pub const CHANGES_MANA: Kinds = Kinds(1 << 122);
    /// Of a lasting effect: it begins with the next spell like something.
    pub const NEXT: Kinds = Kinds(1 << 121);
    /// Daybound and nightbound.
    pub const BY_TIME: Kinds = Kinds(1 << 120);

    pub const fn these(all: &[Has]) -> Self {
        let (mut bits, mut i) = (0, 0);
        while i < all.len() {
            bits |= 1 << all[i] as u64;
            i += 1;
        }
        Kinds(bits)
    }
    pub fn among<'a>(all: impl IntoIterator<Item = &'a Ability>) -> Self {
        let one = |a: &Ability| match a {
            Ability::Activated(a) if a.is_mana_ability() => Kinds::MANA,
            Ability::Activated(_) => Kinds::USABLE,
            a => {
                let more = match a {
                    Ability::Triggered(t) if t.is_mana_ability() => Kinds::ADDS_MANA,
                    Ability::Replace(r)
                        if matches!(r.would, Would::Mana { .. } | Would::AddsMana { .. }) =>
                    {
                        Kinds::CHANGES_MANA
                    }
                    Ability::Keyword(Keyword::Daybound | Keyword::Nightbound) => Kinds::BY_TIME,
                    _ => Kinds(0),
                };
                Kinds(Has::of(a).map_or(0, |k| 1 << k as u64)).and(more)
            }
        };
        all.into_iter().fold(Kinds(0), |all, a| all.and(one(a)))
    }
    pub fn has(self, a: &Ability) -> bool {
        Has::of(a).is_some_and(|k| self.0 & 1 << k as u64 != 0)
    }
    pub fn meets(self, other: Self) -> bool {
        self.0 & other.0 != 0
    }
    pub const fn and(self, other: Self) -> Self {
        Kinds(self.0 | other.0)
    }
}

/// What is known of the kinds of abilities of one object. It is forgotten when anything about the
/// object changes: see `Objects`.
#[derive(Default)]
pub(crate) struct Known([AtomicU64; 2]);

/// Set in each half once it is known.
const YES: u64 = 1 << 63;
/// How many kinds are in the first half.
const HALF: u32 = 63;

impl Known {
    fn get(&self) -> Option<Kinds> {
        let [a, b] = [&self.0[0], &self.0[1]].map(|half| half.load(Relaxed));
        let bits = u128::from(a & !YES) | u128::from(b & !YES) << HALF;
        (a & b & YES != 0).then_some(Kinds(bits))
    }
    fn set(&self, to: Kinds) {
        self.0[0].store(to.0 as u64 | YES, Relaxed);
        self.0[1].store((to.0 >> HALF) as u64 | YES, Relaxed);
    }
}
impl Known {
    /// What is known, or else the answer to this from now on.
    pub fn or_ask(&self, ask: impl FnOnce() -> Kinds) -> Kinds {
        self.get().unwrap_or_else(|| {
            let kinds = ask();
            self.set(kinds);
            kinds
        })
    }
}
impl Clone for Known {
    fn clone(&self) -> Self {
        Known([0, 1].map(|half: usize| AtomicU64::new(self.0[half].load(Relaxed))))
    }
}

impl Game {
    /// The kinds of abilities it has now.
    pub(crate) fn kinds(&self, id: ObjId) -> Kinds {
        let Some(known) = self.objects.known(id) else { return Kinds(0) };
        known.or_ask(|| Kinds::among(&self.chars(id).abilities))
    }
    pub(crate) fn has_kind(&self, id: ObjId, kind: Has) -> bool {
        self.kinds(id).meets(Kinds::these(&[kind]))
    }
    /// The kinds of abilities that anything has on the battlefield, on the stack, or in the command
    /// zone. If a kind isn't there, nothing has to be asked about it.
    pub(crate) fn kinds_at_work(&self) -> Kinds {
        self.objects.at_work.or_ask(|| self.kinds_on_the_table())
    }
    fn kinds_on_the_table(&self) -> Kinds {
        let all = [&self.battlefield, &self.stack, &self.command].into_iter().flatten();
        all.fold(Kinds(0), |all, o| all.and(self.kinds(*o)))
    }
    /// Whether anything has an ability of these kinds, or says that players have one, there or because
    /// of what has resolved.
    pub(crate) fn is_at_work(&self, kinds: Kinds) -> bool {
        let kinds = kinds.and(Kinds::these(&[Has::PlayersHave]));
        self.kinds_at_work().meets(kinds) || self.lasting.kinds().meets(kinds)
    }
    /// The first object of which something wrong is remembered, for tests.
    pub(crate) fn misremembered(&self) -> Option<ObjId> {
        let at_work = self.objects.at_work.get();
        if at_work.is_some_and(|k| k != self.kinds_on_the_table()) || !self.lasting.is_remembered()
        {
            return Some(ObjId(0));
        }
        let wrong = |id: &ObjId| {
            let known = self.objects.known(*id).and_then(Known::get);
            known.is_some_and(|k| k != Kinds::among(&self.chars(*id).abilities))
        };
        self.objects.iter().map(|o| o.id).find(wrong)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn every_kind_has_its_own_bit() {
        for (i, k) in Has::ALL.iter().enumerate() {
            assert_eq!(Kinds::these(&[*k]), Kinds(1 << i));
        }
        assert!(Has::ALL.len() < 120);
        // Both halves are remembered.
        for kinds in [Kinds::these(Has::ALL), Kinds::MANA, Kinds::BY_TIME, Kinds(0)] {
            let known = Known::default();
            assert_eq!(known.get(), None);
            known.set(kinds);
            assert_eq!(known.clone().get(), Some(kinds));
        }
        let two = Kinds::these(&[Has::Cant, Has::Must]);
        assert!(two.meets(Kinds::these(&[Has::Must])) && !two.meets(Kinds::these(&[Has::Shows])));
        let landwalk = Ability::Landwalk(vec![]);
        assert!(!two.has(&landwalk) && Kinds::these(&[Has::Landwalk]).has(&landwalk));
    }
}
