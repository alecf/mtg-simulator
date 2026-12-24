//! Double-faced cards. CR 701.27, 701.28, 712.

use std::sync::Arc;

use crate::{
    card::Cant,
    state::{Game, ObjKind, Zone},
    types::ObjId,
    view::Chars,
};

impl Game {
    /// Its back face, if a double-faced card represents it. [CR 712.7]
    pub(crate) fn back(&self, obj: ObjId) -> Option<&Arc<Chars>> {
        let ObjKind::Card(c) = self.obj(obj).kind else { return None };
        self.card(c).other.as_ref()
    }
    /// Whether an instruction to transform this permanent does anything.
    /// [CR 701.27d, 701.27e, 701.28d, 701.28e, 701.28g, 712.12a]
    pub(crate) fn can_transform(&self, obj: ObjId) -> bool {
        let Some(o) = self.present(obj).filter(|o| o.zone == Zone::Battlefield) else {
            return false;
        };
        let into = self.back(obj).map(|back| match o.kind {
            ObjKind::Card(c) if o.back_up => &self.card(c).printed,
            _ => back,
        });
        o.face_down.is_none()
            && into.is_some_and(|c| c.types.is_permanent())
            && !self.cants().into_iter().any(|(s, c)| {
                matches!(c, Cant::Transform(what) if self.has_qualities(obj.into(), what, &s))
            })
    }
    /// Whether it has transformed since this ability of its own was put onto the stack, or was
    /// created if it is a delayed one. [CR 701.27g, 701.28f]
    pub(crate) fn has_since_turned(&self, obj: ObjId, ability: Option<ObjId>) -> bool {
        let Some(on_stack) = ability.map(|a| self.obj(a)) else { return false };
        let ObjKind::Ability(a) = &on_stack.kind else { return false };
        a.source == obj && self.obj(obj).turned_at > a.created.unwrap_or(on_stack.arrived)
    }
    /// What it will be just after it transforms. [CR 701.27i]
    pub(crate) fn chars_transformed(&self, obj: ObjId) -> Arc<Chars> {
        let mut g = self.clone();
        let o = g.objects.get_mut(obj);
        o.back_up = !o.back_up;
        g.apply_layers();
        g.chars_arc(obj)
    }
}
