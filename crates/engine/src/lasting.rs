//! The continuous effects of resolved spells and abilities. [CR 611.2]
//!
//! There can be hundreds of them, and most questions are about a few. So each is shared between copies
//! of a game, and what kinds of rules it has is remembered, for each one and for all of them together.

use crate::{
    kinds::{Kinds, Known},
    layers::{Lasting, Prepared},
    mix::Mixer,
};
use serde::{Deserialize, Deserializer, Serialize, Serializer};
use std::{
    fmt,
    hash::{Hash, Hasher},
    ops::Index,
    sync::{
        Arc, OnceLock,
        atomic::{AtomicU64, Ordering::Relaxed},
    },
};

/// In the order in which they began, but for those that are put in their place later.
#[derive(Clone, Default)]
pub(crate) struct LastingEffects(Arc<All>);

#[derive(Clone, Default)]
struct All {
    list: Vec<One>,
    /// What rules any of them has.
    kinds: Known,
}

struct One {
    effect: Arc<Lasting>,
    kinds: Known,
    /// See `LastingEffects::rules_marks`. 0 if that isn't known.
    mark: AtomicU64,
    prepared: OnceLock<Arc<Prepared>>,
}
impl Clone for One {
    fn clone(&self) -> Self {
        let mark = AtomicU64::new(self.mark.load(Relaxed));
        let (kinds, prepared) = (self.kinds.clone(), self.prepared.clone());
        One { effect: self.effect.clone(), kinds, mark, prepared }
    }
}
impl From<Lasting> for One {
    fn from(e: Lasting) -> Self {
        let (kinds, mark, prepared) = Default::default();
        One { effect: Arc::new(e), kinds, mark, prepared }
    }
}
impl One {
    fn kinds(&self) -> Kinds {
        let next = if self.effect.next.is_some() { Kinds::NEXT } else { Kinds::NONE };
        self.kinds.or_ask(|| Kinds::among(&self.effect.rules).and(next))
    }
}

impl LastingEffects {
    pub fn len(&self) -> usize {
        self.0.list.len()
    }
    pub fn iter(&self) -> impl DoubleEndedIterator<Item = &Lasting> + ExactSizeIterator + Clone {
        self.0.list.iter().map(|x| &*x.effect)
    }
    /// The kinds of rules that they have.
    pub fn kinds(&self) -> Kinds {
        let all = || self.0.list.iter().fold(Kinds::NONE, |all, x| all.and(x.kinds()));
        self.0.kinds.or_ask(all)
    }
    /// Those with a rule of one of these kinds, or all of them.
    pub fn with(&self, kinds: Option<Kinds>) -> impl Iterator<Item = &Lasting> {
        let any = kinds.is_none_or(|k| self.kinds().meets(k));
        let list = if any { &self.0.list[..] } else { &[] };
        let list = list.iter().filter(move |x| kinds.is_none_or(|k| x.kinds().meets(k)));
        list.map(|x| &*x.effect)
    }
    /// Stands for what each of them that isn't only about certain objects does and to what, but not
    /// for when it began.
    pub fn rules_marks(&self) -> impl Iterator<Item = u64> {
        let about = self.0.list.iter();
        let about = about.filter(|x| !x.effect.rules.is_empty() || x.effect.next.is_some());
        about.map(|x| match x.mark.load(Relaxed) {
            0 => {
                let (e, mut h) = (&*x.effect, Mixer::default());
                (&e.rules, &e.next, &e.on, &e.lasts).hash(&mut h);
                let mark = h.finish().max(1);
                x.mark.store(mark, Relaxed);
                mark
            }
            mark => mark,
        })
    }

    /// What they do to objects, ready for the layers.
    pub fn prepared(&self) -> impl Iterator<Item = &Prepared> {
        self.0.list.iter().map(|x| {
            // No two that exist are at the same address.
            let which = Arc::as_ptr(&x.effect) as usize;
            &**x.prepared.get_or_init(|| Arc::new(x.effect.prepared(which)))
        })
    }

    fn list(&mut self) -> &mut Vec<One> {
        let all = Arc::make_mut(&mut self.0);
        all.kinds = Known::default();
        &mut all.list
    }
    pub fn push(&mut self, e: Lasting) {
        self.list().push(e.into());
    }
    pub fn extend(&mut self, more: impl IntoIterator<Item = Lasting>) {
        let mut more = more.into_iter().peekable();
        if more.peek().is_some() {
            self.list().extend(more.map(One::from));
        }
    }
    pub fn set(&mut self, i: usize, e: Lasting) {
        self.list()[i] = e.into();
    }
    pub fn retain(&mut self, mut keep: impl FnMut(&Lasting) -> bool) {
        let kept: Vec<bool> = self.iter().map(&mut keep).collect();
        if kept.contains(&false) {
            let mut kept = kept.into_iter();
            self.list().retain(|_| kept.next().unwrap_or(true));
        }
    }
    /// Change those of which this is so.
    pub fn change(&mut self, which: impl Fn(&Lasting) -> bool, mut how: impl FnMut(&mut Lasting)) {
        if self.iter().any(&which) {
            for x in self.list().iter_mut().filter(|x| which(&x.effect)) {
                (x.kinds, x.mark, x.prepared) = Default::default();
                how(Arc::make_mut(&mut x.effect));
            }
        }
    }
    pub fn sort_by_time(&mut self) {
        if !self.iter().is_sorted_by_key(|e| e.timestamp) {
            self.list().sort_by_key(|x| x.effect.timestamp);
        }
    }
    /// Whether what is remembered of them is right, for tests.
    pub fn is_remembered(&self) -> bool {
        let anew: Self = self.iter().cloned().collect();
        let both = self.0.list.iter().zip(&anew.0.list);
        self.kinds() == anew.kinds()
            && both.into_iter().all(|(a, b)| a.kinds() == b.kinds())
            && self.rules_marks().eq(anew.rules_marks())
    }
}

impl Index<usize> for LastingEffects {
    type Output = Lasting;
    fn index(&self, i: usize) -> &Lasting {
        &self.0.list[i].effect
    }
}
impl FromIterator<Lasting> for LastingEffects {
    fn from_iter<I: IntoIterator<Item = Lasting>>(all: I) -> Self {
        let list = all.into_iter().map(One::from).collect();
        LastingEffects(Arc::new(All { list, kinds: Known::default() }))
    }
}
impl PartialEq for LastingEffects {
    fn eq(&self, other: &Self) -> bool {
        Arc::ptr_eq(&self.0, &other.0) || self.iter().eq(other.iter())
    }
}
impl Eq for LastingEffects {}
impl Hash for LastingEffects {
    fn hash<H: Hasher>(&self, state: &mut H) {
        self.len().hash(state);
        self.iter().for_each(|e| e.hash(state));
    }
}
impl fmt::Debug for LastingEffects {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.debug_list().entries(self.iter()).finish()
    }
}
impl Serialize for LastingEffects {
    fn serialize<S: Serializer>(&self, s: S) -> Result<S::Ok, S::Error> {
        s.collect_seq(self.iter())
    }
}
impl<'de> Deserialize<'de> for LastingEffects {
    fn deserialize<D: Deserializer<'de>>(d: D) -> Result<Self, D::Error> {
        Ok(Vec::<Lasting>::deserialize(d)?.into_iter().collect())
    }
}
