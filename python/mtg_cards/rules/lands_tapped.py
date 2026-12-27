"""Lands and other permanents that are tapped for mana: what triggers then, the additional mana, and
what they produce instead. [CR 106.12, 605.1b]
"""

from __future__ import annotations

import re

from ..parse import SYMBOLS, Parser, Refused, Text, listing, more, rule

TAPPED = "TappedForMana("
KIND = r"(?: for \{([WUBRGC])\}| for mana)"


def tapped(t: Text, what: list[str], kind: str | None) -> str:
    t.it = "Triggering"
    of = f", kind: {SYMBOLS[kind]}" if kind else ""
    return f"{TAPPED}what: {listing(what)}{of})"


@more("event", rf"(enchanted|fortified) ([A-Za-z]+) is tapped{KIND}")
def host_tapped(t: Text, m: re.Match[str]) -> str:
    """The Aura can enchant nothing else, so "enchanted Forest" is what it is attached to."""
    host = {"land", "permanent", "creature", "artifact", "Forest", "Island", "Plains", "Swamp",
            "Mountain"}  # fmt: skip
    if m[2] not in host:
        raise Refused(m[0])
    kind = [] if m[2] in ("permanent", "land") else t.filters(m[2])
    t.that_player = "TriggeringPlayer"
    return tapped(t, ["Among(Host(This))", *kind], m[3])


@more("event", rf"(you|a player|an opponent) taps? (~|.+?){KIND}")
def somebody_taps(t: Text, m: re.Match[str]) -> str:
    whose = {"you": ["ControlledBy(You)"], "an opponent": ["ControlledBy(Opponents)"]}.get(m[1], [])
    if m[1] != "you":
        t.that_player = "TriggeringPlayer"
    if m[2] == "~":
        found = tapped(t, ["This", *whose], m[3])
        t.it = "This"
        return found
    return tapped(t, [*t.some(m[2]), *whose], m[3])


@more("event", rf"(~|an? .+) is tapped{KIND}")
def is_tapped(t: Text, m: re.Match[str]) -> str:
    what = ["This"] if m[1] == "~" else t.some(m[1])
    t.that_player = "TriggeringPlayer"
    found = tapped(t, what, m[2])
    t.it = "This" if m[1] == "~" else "Triggering"
    return found


@more("event", r"(.+ taps? .+ for mana) while (.+)")
def taps_while(t: Text, m: re.Match[str]) -> str:
    asked = Text(t.cards).condition(m[2])
    found = t.event(m[1])
    t.provided.append(asked)
    return found


@rule(r"add an additional (.+)")
def additional(t: Text, m: re.Match[str]) -> list[str]:
    return t.clause(f"add {m[1]}")


@rule(r"add one mana of any type that ([a-z ]+) produced")
def same_type(t: Text, m: re.Match[str]) -> list[str]:
    kinds = {"land": "Land", "artifact token": "Artifact", "creature": "Creature", "permanent": ""}
    if not t.when.startswith(TAPPED) or t.when == f"{TAPPED}what: [This])" or m[1] not in kinds:
        raise Refused(m[0])
    # "That land" has to be what was tapped.
    land = (
        "Land" in t.when
        or "Host(" in t.when
        or re.search(r"(?:Forest|Island|Plains|Swamp|Mountain)", t.when)
    )
    if (
        kinds[m[1]] == "Land"
        and not land
        or kinds[m[1]] not in ("", "Land")
        and kinds[m[1]] not in t.when
    ):
        raise Refused(m[0])
    return ["AddManaOf(choices: Triggering)"]


@rule(r"add one mana of the chosen color")
def chosen(t: Text, m: re.Match[str]) -> list[str]:
    if t.cards.about.count("choose a color") != 1:
        raise Refused("which color was chosen")
    return ['AddManaOf(choices: Chosen("color"))']


# ---- Instead ----

TIMES = {"twice": 2, "three times": 3}


@more(
    "static",
    r"If (you tap|a player taps|an opponent taps) (an? [^,]+) for mana, it produces (twice|three times) as much of that mana instead\.",
)
def times(p: Parser, m: re.Match[str]) -> list[str]:
    t = Text(p)
    what = t.some(m[2])
    who = {"you tap": ", who: You", "an opponent taps": ", who: Opponents"}.get(m[1], "")
    return [f"Replace(would: Mana(from: {listing(what)}{who}), does: [ManaTimes({TIMES[m[3]]})])"]


def instead_of(text: str) -> tuple[str, str]:
    """ "{B} instead of any other type and amount": what it does, and before that what is chosen."""
    m = re.fullmatch(
        r"(?:(\{[WUBRG]\})|(colorless mana)|(mana of a color of your choice|one mana of a color of your choice)) instead of any other type( and amount)?",
        text,
    )
    if not m:
        raise Refused(text)
    of = (
        f"These([{SYMBOLS[m[1][1]]}])"
        if m[1]
        else "These([Colorless])"
        if m[2]
        else 'Chosen("color")'
    )
    n = ", count: N(1)" if m[4] else ""
    if m[3] and m[3].startswith("one") != bool(m[4]):
        raise Refused(text)
    return f"ManaOf(of: {of}{n})", 'ChooseWord(from: Any(Color), slot: "color")' if m[3] else ""


def produces(t: Text, who: str, what: str, instead: str) -> str:
    does, first = instead_of(instead)
    by = {"you tap": ", who: You", "a player taps": "", "": ""}[who]
    if first:
        does = f"First([{first}, Change([{does}])])"
    return f"Replace(would: Mana(from: {listing(t.some(what))}{by}), does: [{does}])"


@more("static", r"If (an? [^,]+) is tapped for mana, it produces ([^.]+)\.")
def produces_instead(p: Parser, m: re.Match[str]) -> list[str]:
    return [produces(Text(p), "", m[1], m[2])]


@rule(r"until end of turn, if (you tap|a player taps) (an? [^,]+) for mana, it produces ([^.]+)")
def produces_this_turn(t: Text, m: re.Match[str]) -> list[str]:
    return [f"Rules(rules: [{produces(Text(t.cards), m[1], m[2], m[3])}])"]


@more("static", r"If tapped for mana, ([^.]+) instead of any other type\.")
def each_kind(p: Parser, m: re.Match[str]) -> list[str]:
    """ "Plains produce {R}, Islands produce {G}, and Forests produce {B}"."""
    out = []
    for part in re.split(r", (?:and )?", m[1]):
        n = re.fullmatch(r"(Plains|Island|Swamp|Mountain|Forest)s? produce (\{[WUBRG]\})", part)
        if not n:
            raise Refused(m[0])
        does, _ = instead_of(f"{n[2]} instead of any other type")
        out.append(f'Replace(would: Mana(from: [Subtype("{n[1]}")]), does: [{does}])')
    return out
