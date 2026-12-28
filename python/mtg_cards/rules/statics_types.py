"""Static abilities about what things are: chosen types and colors, types that come and go, and what
counts for each of them by itself."""

from __future__ import annotations

import re
from collections.abc import Callable

from mtg_cards.parse import (
    PLAIN,
    Parser,
    Refused,
    Said,
    Text,
    boost,
    items,
    line_rule,
    listing,
    more,
    words,
)

from .statics import clause, one
from .statics_combat import creatures
from .statics_values import chosen_as_entered

LAND_TYPES = ("Plains", "Island", "Swamp", "Mountain", "Forest")
#: The land types that aren't basic. [CR 205.3i]
OTHER_LAND_TYPES = ("Cave", "Desert", "Gate", "Lair", "Locus", "Mine", "Planet", "Power-Plant", "Sphere", "Tower", "Town", "Urza's")  # fmt: skip
Number = Callable[[str], str]


# ---- What was chosen ----


def chosen_slot(t: Text, word: str) -> str:
    kinds = {
        "color": ("a color",),
        "type": ("a creature type", "a land type", "a basic land type", "a nonbasic land type"),
    }
    return chosen_as_entered(t.cards, *kinds[word])


@more(
    "says",
    r"(?:is|are) the chosen (type|color)( in addition to (?:its|their) other (?:types|creature types|land types|colors))?",
)
def is_chosen(t: Text, m: re.Match[str], out: Said, own: bool, number_of: Number) -> None:
    slot = chosen_slot(t, m[1])
    keep = ", keep: true" if m[2] else ""
    if (m[1] == "color") != bool(m[2] and m[2].endswith("colors")) and m[2]:
        raise Refused(m[0])
    out.does.append(f'Chosen{m[1].title()}(slot: "{slot}"{keep})')


@line_rule(
    r"If ~ is your commander, choose a color before the game begins\. ~ is the chosen color\."
)
def commander_color(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 903.4b]"""
    return ["Defines([CommanderColor])"]


# ---- What it is, and isn't ----


@more("says", r"(?:isn't a creature|aren't creatures)")
def no_creature(t: Text, m: re.Match[str], out: Said, own: bool, number_of: Number) -> None:
    out.does.append("LoseCardTypes([Creature])")


@more(
    "says",
    r"(?:is|are) also (?:an? )?([A-Z][\w'-]*(?:, [A-Z][\w'-]*)*,? and [A-Z][\w'-]*|[A-Z][\w'-]*)",
)
def is_also(t: Text, m: re.Match[str], out: Said, own: bool, number_of: Number) -> None:
    kinds = [t.subtype(w)[8:-1] for w in words(m[1])]
    out.does.append(f"Subtypes(types: {listing(kinds)}, keep: true)")


@more(
    "says",
    r"(?:is|are) (?:every basic land type|Plains, Island, Swamp, Mountain, and Forest)"
    r" in addition to (?:its|their) other (?:land )?types",
)
def every_basic_type(t: Text, m: re.Match[str], out: Said, own: bool, number_of: Number) -> None:
    out.does.append(f"Subtypes(types: {listing(f'"{x}"' for x in LAND_TYPES)}, keep: true)")


@more("says", r"(?:is|are) every land type in addition to (?:its|their) other types")
def every_land_type(t: Text, m: re.Match[str], out: Said, own: bool, number_of: Number) -> None:
    """With the mana abilities of the basic ones. [CR 305.7]"""
    every = listing(f'"{x}"' for x in LAND_TYPES + OTHER_LAND_TYPES)
    out.does.append(f"Subtypes(types: {every}, keep: true)")


@more("says", r"are (Mountains|Islands|Swamps|Forests|Plains)")
def basic_lands(t: Text, m: re.Match[str], out: Said, own: bool, number_of: Number) -> None:
    """They lose their other land types, and their abilities. [CR 305.7]"""
    name = m[1] if m[1] == "Plains" else m[1].removesuffix("s")
    out.does.append(f'Subtypes(types: ["{name}"])')


@more("says", r"(?:is|are) (no longer )?(legendary|snow|basic)")
def supertype(t: Text, m: re.Match[str], out: Said, own: bool, number_of: Number) -> None:
    how = "lose" if m[1] else "add"
    out.does.append(f"Supertypes({how}: [{m[2].title()}])")


@more("says", r"(gets? )an additional ([+-]\d+/[+-]\d+)")
def additional(t: Text, m: re.Match[str], out: Said, own: bool, number_of: Number) -> None:
    n = re.fullmatch(r"([+-])(\d+)/([+-])(\d+)", m[2])
    assert n
    out.does.append(boost(n, 1))


@clause(r"(.+?) loses? (.+?) and can't have or gain (.+)")
def cant_have(p: Parser, m: re.Match[str]) -> list[str]:
    if m[2] != m[3] or not all(w in PLAIN for w in items(m[2])):
        raise Refused(m[0])
    lost = listing(PLAIN[w] for w in items(m[2]))
    return [f"Static(what: {listing(creatures(p, m[1]))}, does: [CantHave({lost})])"]


# ---- Numbers of its own ----

#: "It" is each of those that the ability is about.
EACH = 'Slot("it")'


@more("says", r"(?:has|have) base power and (?:base )?toughness each equal to (.+)")
def own_base(t: Text, m: re.Match[str], out: Said, own: bool, number_of: Number) -> None:
    value = its_value(t, m[1], own)
    out.does.append(f"Base(power: {value}, toughness: {value})")


def its_value(t: Text, text: str, own: bool) -> str:
    return Text(t.cards, it="This" if own else EACH).value(text)


@clause(
    r"(.+?) (?:is|are) an? (?:(artifact) )?creature with (?:base )?power and toughness each equal to (its mana value)"
)
def animated(p: Parser, m: re.Match[str]) -> list[str]:
    what = creatures(p, re.sub(r"^it$", "~", m[1]))
    value = Text(p, it=EACH).value(m[3])
    kinds = "Artifact, Creature" if m[2] else "Creature"
    return [
        f"Static(what: {listing(what)}, does: [CardTypes(types: [{kinds}], keep: true), "
        f"Base(power: {value}, toughness: {value})])"
    ]


PT = r"([+-])(\d+)/([+-])(\d+)"


@clause(
    rf"(.+?) gets? {PT} for each (.*\b(?:it|its|them|their|that creature)\b.*?)(?:,? and ((?:has|have) .+))?"
)
def for_each_of_its_own(p: Parser, m: re.Match[str]) -> list[str]:
    who = m[1]
    what = creatures(p, who)
    it = {"~": "This", "enchanted creature": "Host(This)", "equipped creature": "Host(This)"}
    of = re.sub(r"\bthem\b", "it", m[6]).replace("their", "its")
    if re.search(r"\bother\b", of) and who != "~":
        times = f"Count(All({listing(other_than_it(p, of))}))"
    else:
        times = Text(p, it=it.get(who, EACH)).each(of)
    n = re.fullmatch(PT, f"{m[2]}{m[3]}/{m[4]}{m[5]}")
    assert n
    does = [boost(n, 1, times)]
    if m[7]:
        from mtg_cards.parse import say

        said = say(Text(p), m[7], own=who == "~")
        if said.rules or said.own:
            raise Refused(m[0])
        does += said.does
    return [f"Static(what: {listing(what)}, does: {listing(does)})"]


def other_than_it(p: Parser, of: str) -> list[str]:
    """ "Other creature you control that shares a creature type with it"."""
    m = re.fullmatch(
        r"other (.+?) that shares (?:a|at least one) (creature type|color) with it", of
    )
    if not m:
        raise Refused(f"other than which: {of!r}")
    shares = "SharesCreatureType" if m[2] == "creature type" else "SharesColor"
    return [*Text(p).filters(m[1]), f"{shares}({EACH})", f"Not(Among({EACH}))"]


@more(
    "each",
    r"(Aura|Equipment|Aura and Equipment|Equipment and Aura)(?: you control)? attached to (~|it)",
)
def attached(t: Text, m: re.Match[str]) -> str:
    on = "This" if m[2] == "~" else t.thing("it")
    kinds = m[1].split(" and ")
    kind = (
        f'Subtype("{m[1]}")'
        if len(kinds) == 1
        else 'OneOf([Subtype("Aura"), Subtype("Equipment")])'
    )
    yours = ", ControlledBy(You)" if "you control" in m[0] else ""
    return f"Count(All([{kind}, AttachedTo([Among({on})]){yours}]))"


@more("each", r"of its colors")
def its_colors(t: Text, m: re.Match[str]) -> str:
    return f"ColorCount({t.thing('it')})"


@more("each", r"counter on (~|it)")
def its_counters(t: Text, m: re.Match[str]) -> str:
    return f"AllCounters({'This' if m[1] == '~' else t.thing('it')})"


# ---- Wherever it is ----

#: Where cards are that aren't permanents or spells.
ELSEWHERE = ("Hand", "Library", "Graveyard", "Exile", "Command")


@clause(
    r"([^.]+?)\. The same is true for (.+? spells you control) and (.+? cards you own) that aren't on the battlefield"
)
def everywhere(p: Parser, m: re.Match[str]) -> list[str]:
    """ "Creature spells you control and creature cards you own that aren't on the battlefield"."""
    kind = m[2].removesuffix(" spells you control")
    if m[3] != f"{kind} cards you own":
        raise Refused(m[0])
    found = one(p, m[1])
    if len(found) != 1 or not (
        s := re.fullmatch(r"Static\(what: \[(.+?)\], (does: .+)\)", found[0])
    ):
        raise Refused(m[0])
    what = Text(p).noun(kind, card=True)
    if s[1] != ", ".join([*what, "ControlledBy(You)"]):
        raise Refused(m[0])
    spells = listing(["In(Stack)", *what, "ControlledBy(You)"])
    places = (listing([f"In({z})", *what, "OwnedBy(You)"]) for z in ELSEWHERE)
    return [found[0], *(f"Static(what: {w}, {s[2]})" for w in (spells, *places))]


@clause(r"(lands) you control and (land) cards you own that aren't on the battlefield are (.+)")
def lands_everywhere(p: Parser, m: re.Match[str]) -> list[str]:
    found = one(p, f"lands you control are {m[3]}")
    if len(found) != 1 or not found[0].startswith("Static(what: [Type(Land), ControlledBy(You)], "):
        raise Refused(m[0])
    rest = found[0].removeprefix("Static(what: [Type(Land), ControlledBy(You)], ")
    places = (f"Static(what: [In({z}), Type(Land), OwnedBy(You)], {rest}" for z in ELSEWHERE)
    return [*found, *places]


# ---- Conditions ----


@more("condition", r"(~|it) entered(?: the battlefield)? this turn")
def entered_now(t: Text, m: re.Match[str]) -> str:
    of = "This" if m[1] == "~" else t.thing("it")
    return f"Is({of}, [EnteredNow])"


@clause(r"([^.]+?) (?:isn't a creature|aren't creatures)")
def not_a_creature(p: Parser, m: re.Match[str]) -> list[str]:
    """Its creature types go as well. [CR 205.1a]"""
    return [f"Static(what: {listing(creatures(p, m[1]))}, does: [LoseCardTypes([Creature])])"]
