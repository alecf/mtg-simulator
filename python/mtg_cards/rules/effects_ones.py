"""Sentences about permanents that belong together: what is made of a card that was exiled, whose
toughness is meant after something was sacrificed."""

from __future__ import annotations

import re

from ..parse import Refused, Text, listing, rule

# ---- Moved ----


@rule(
    r"((?:exile|return) (?:up to one )?(?:another )?target [^.]*card [^.]*)\. ((?:You )?[Cc]reate [^.\"]*? cop(?:y|ies) of )it\b((?s:.*))"
)
def copy_of_card(t: Text, m: re.Match[str]) -> list[str]:
    """ "It" is the card that was exiled, as nothing else was mentioned."""
    return t.effects(f"{m[1]}. {m[2]}that card{m[3].removesuffix('.')}.")


# ---- Untapping ----


@rule(r"((?:[\w-]+ )*?\w+s) (you control|target player controls|target opponent controls|that player controls) "
      r"don't untap during (your|their|that player's|its controller's) next untap step")  # fmt: skip
def all_stay_tapped(t: Text, m: re.Match[str]) -> list[str]:
    """Whatever they control then: this changes no characteristics. [CR 611.2c]"""
    if (m[2] == "you control") != (m[3] == "your"):
        raise Refused(m[0])
    who = "You" if m[3] == "your" else t.player(m[2].removesuffix(" controls"))
    what = [*t.filters(m[1]), f"ControlledBy({who})"]
    return [f"Rules(rules: [Cant(what: UntapInStep({listing(what)}))], until: AfterUntap({who}))"]


# ---- Sacrificed ----

STAT = r"power|toughness|mana value"


@rule(
    rf"((?:[^.]+ )?sacrifices? an? ([^.,]+?)(?: of their choice)?)(\. |, then |, and | and )([^.]*\bthat (creature|permanent|artifact|land)'s (?:{STAT})\b[^.]*)"
)
def of_the_sacrificed(t: Text, m: re.Match[str]) -> list[str]:
    """ "You gain life equal to that creature's toughness": of the one that isn't there any more."""
    if (
        re.search(r"\bmay\b|\bunless\b|\bif\b", m[1])
        or t.that_other
        or not all(t.players)
        or t.it == "Triggering"
    ):
        raise Refused(m[0])
    found = t.effects(m[1] + ".")
    if len(found) != 1 or not found[0].startswith("Sacrifice(") or "slot: " in found[0]:
        raise Refused(m[0])
    if m[5] != "permanent" and f"Type({m[5].title()})" not in found[0] or "Players" in found[0]:
        raise Refused(m[0])
    if "Opponents" in found[0]:
        raise Refused(m[0])  # Several of them.
    slot = t.new_slot()
    t.notes[f"that {m[5]}"] = f'Slot("{slot}")'
    return [f'{found[0][:-1]}, slot: "{slot}")', *t.effects(m[4] + ".")]


# ---- How often it resolved ----


@rule(
    r"(.+?) if this is the first time this ability has resolved this turn\. If it's the second time, (.+?)"
    r"(?:\. If it's the third time, (.+?))?"
)
def time_after_time(t: Text, m: re.Match[str]) -> list[str]:
    if m[1].lower().startswith(("if", "when")):
        raise Refused(m[0])
    out = []
    for n, does in enumerate(m.groups(), 1):
        if does:
            before, t.subject = len(t.targets), None
            found = t.effects(does.removesuffix(".") + ".")
            if len(t.targets) > before:
                raise Refused("a target at only one of the times")
            out.append(f"If(cond: Compare(TimesResolved, Eq, N({n})), then: {listing(found)})")
    return out


# ---- Kinship ----


@rule(
    r"you may look at the top card of your library\. If it shares a creature type with ~, you may reveal it\. "
    r"If you do, ([^.]+)"
)
def kinship(t: Text, m: re.Match[str]) -> list[str]:
    """The rest is only done if it was revealed. [CR 207.2c]"""
    if t.targets or re.search(r"\b(?:it|its|that card)\b", m[1]):
        raise Refused(m[0])
    slot = t.new_slot()
    does = t.effects(f"{m[1]}.")
    if t.targets:
        raise Refused(m[0])
    kin = f'Slot("{slot}")'
    shown = f"May(then: {listing([f'Reveal(what: {kin})', *does])})"
    return [
        f'May(then: [Note(what: Top(), slot: "{slot}"), Reveal(what: {kin}, to: You), '
        f"If(cond: Is({kin}, [SharesCreatureType(This)]), then: [{shown}])])"
    ]
