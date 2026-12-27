"""Noncombat damage, copying and countering spells, and what is known of how something was cast."""

from __future__ import annotations

import re

from ..parse import Parser, Refused, Text, line_rule, listing, more
from .library import first_rule
from .triggers_delayed import done

# ---- What happens ----


@more("event", r"([^,\"]+ )noncombat damage\b([^,\"]*)")
def not_in_combat(t: Text, m: re.Match[str]) -> str:
    """The same as for combat damage, but the other kind."""
    when = t.event(f"{m[1]}combat damage{m[2]}")
    if when.count("combat_only: true") != 1 or not when.startswith("Damage("):
        raise Refused(m[0])
    return when.replace("combat_only: true", "combat: false")


@more("event", r"(an opponent|a player) (casts) or (copies) (an? [^,]+)")
def casts_or_copies(t: Text, m: re.Match[str]) -> str:
    """[CR 707.10]"""
    when = t.event(f"{m[1]} {m[2]} {m[4]}")
    if t.provided or t.together or not when.startswith("Casts("):
        raise Refused(m[0])
    return f"AnyOf([{when}, {when.replace('Casts(', 'Copies(', 1)}])"


@more("event", r"(you|an opponent|a player) (?:copy|copies) (an? [^,]+)")
def copies(t: Text, m: re.Match[str]) -> str:
    when = t.event(f"{m[1]} {'cast' if m[1] == 'you' else 'casts'} {m[2]}")
    if t.provided or t.together or not when.startswith("Casts("):
        raise Refused(m[0])
    return when.replace("Casts(", "Copies(", 1)


@more("event", r"a spell or ability (you control|an opponent controls) counters a spell")
def counters_a_spell(t: Text, m: re.Match[str]) -> str:
    t.it = t.that_player = None
    return f"Countered(what: [Spell], by: {'You' if m[1] == 'you control' else 'Opponents'})"


# ---- How it was cast, and what it has done ----


@more(
    "condition",
    r"(it|that creature) entered from (your|a) graveyard or you cast it from (your|a) graveyard",
)
def came_from_a_graveyard(t: Text, m: re.Match[str]) -> str:
    if m[2] != m[3] or "to: Battlefield" not in (t.when or ""):
        raise Refused(m[0])
    mine = ["OwnedBy(You)"] if m[2] == "your" else []
    came = f"Happened(when: Moves(what: {listing(mine)}, from: Graveyard, to: Battlefield))"
    cast = f"AllOf({listing(['WasCast(You)', 'WasCastFrom(Graveyard)', *mine])})"
    return f"Is({t.thing(m[1])}, [OneOf([{came}, {cast}])])"


@line_rule(r"(When ~ enters, if )it was the (second|third) spell you cast this turn(, .+)")
def nth_that_was_cast(p: Parser, m: re.Match[str]) -> list[str]:
    """The spell notes it, as the permanent is another object. [CR 400.7d, 601.2i]"""
    before = {"second": 1, "third": 2}[m[2]]
    noted = f"Compare(HowOften(when: Casts(who: You)), Eq, N({before}))"
    found = Text(p).trigger(f"{m[1]}you cast it{m[3]}")
    if found.count("only_if: WasCast(You)") != 1:
        raise Refused(m[0])
    so = 'only_if: AllOf([WasCast(You), SoAsCast("which")])'
    return [
        f'NotesAsCast(name: "which", only_if: {noted})',
        found.replace("only_if: WasCast(You)", so),
    ]


# ---- More turns and phases ----


@first_rule(r"take an extra turn after this one\. At the beginning of that turn's end step, (.+)")
def extra_turn_with(t: Text, m: re.Match[str]) -> list[str]:
    """Not before that, however many turns come between. [CR 500.7]"""
    u = Text(t.cards, slots=t.slots)
    body = u.body(m[1].rstrip(".") + ".")
    t.slots = u.slots
    done(t)
    return [f"ExtraTurn(with: [(when: Step(step: End, whose: You), body: {body})])"]


@first_rule(
    r"there(?:'s| is) an additional combat phase after this phase"
    r"(?:\. At the beginning of that combat, ([^.\"]+))?"
)
def extra_combat_with(t: Text, m: re.Match[str]) -> list[str]:
    if not m[1]:
        return ["Extra(what: [Combat])"]
    u = Text(t.cards, slots=t.slots)
    body = u.body(m[1] + ".")
    t.slots = u.slots
    done(t)
    return [f"Extra(what: [Combat], with: [(when: Step(step: BeginCombat, whose: Players), body: {body})])"]  # fmt: skip
