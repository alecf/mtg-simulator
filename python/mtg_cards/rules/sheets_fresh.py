"""Abilities that wait until your next turn, and what else untaps during other players' untap steps."""

from __future__ import annotations

import re

from ..parse import Parser, Refused, Text, count_at_once, listing, rule, those
from .statics import clause
from .triggers_delayed import done, later, one_whole

# ---- Until your next turn ----


@rule(r"until your next turn, whenever ([^.]+?), (.+)")
def until_you_come(t: Text, m: re.Match[str]) -> list[str]:
    how = "until: NextTurn(You)"
    group = re.fullmatch(r"(?:either|any|one) of (those \w+) (.+)", m[1])
    if not group:
        return later(t, "Whenever", m[1], m[2], how)
    one_whole(m[2])
    them = t.thing(group[1])
    slot = t.new_slot()
    u = Text(t.cards, slots=t.slots, has_x=t.has_x)
    when, ref = u.event(f"~ {group[2]}"), f'Slot("{slot}")'
    if u.it != "This" or "[This]" not in when or u.provided or u.per_turn or u.works_in:
        raise Refused(m[0])
    when = when.replace("[This]", f"[Among({ref})]")
    if re.search(r"\b(?:This|Other)\b|State\(|Triggers\(", when):
        raise Refused(m[0])
    u.it, u.when = ref, when
    count_at_once(u, when)
    if re.search(r"\b(?:it|its|that creature)\b", m[2]):
        raise Refused(m[2])
    body = u.body(m[2].rstrip(".") + ".")
    extra = "together: true, " if u.together else ""
    t.slots, t.used_x = u.slots, t.used_x or u.used_x
    done(t)
    return [
        f'Note(what: {them}, slot: "{slot}")',
        f"Delayed({how}, ability: (when: {when}, {extra}body: {body}))",
    ]


# ---- Untap steps ----


@clause(r"untap (all |each )?(.+) during each other player's untap step")
def untap_too(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 502.3]"""
    if m[1] == "each ":
        return [f"AlsoUntaps({listing(Text(p).filters(m[2]))})"]
    return [f"AlsoUntaps({those(p, m[2], '', None)})"]
