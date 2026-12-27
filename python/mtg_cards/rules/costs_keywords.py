"""Keywords with a quality of their own: "equip Knight {1}", "nonbasic landwalk"."""

import re

from ..parse import (
    MANA,
    NUM,
    Parser,
    Refused,
    Text,
    keyword_rule,
    line_rule,
    listing,
    rule,
)


@keyword_rule(rf"equip (.+?) ({MANA})")
def equip_whom(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 702.6c, 702.6e]"""
    if "{" in m[1] or "{X}" in m[2]:
        raise Refused(m[0])
    cost = f'cost: [Mana("{m[2]}")]'
    if m[1].lower() == "planeswalker":
        return [f"Named(word: EquipPlaneswalker, {cost})"]
    if m[1].lower() == "worthy":
        return [f"Named(word: Equip, what: [Worthy], {cost})"]
    what = {"commander": ["Commander"]}.get(m[1].lower()) or Text(p).filters(m[1])
    return [f"Named(word: Equip, what: {listing(what)}, {cost})"]


@line_rule(rf"Equip ((?:[A-Z][a-z]+, )+or [A-Z][a-z]+) ({MANA})")
def equip_either(p: Parser, m: re.Match[str]) -> list[str]:
    return equip_whom(p, m)


@keyword_rule(rf"(equip|cycling) ({MANA}) or ({MANA})")
def either_cost(p: Parser, m: re.Match[str]) -> list[str]:
    if "{X}" in m[0]:
        raise Refused(m[0])
    return [f'Named(word: {m[1].title()}, cost: [OneOf([[Mana("{m[2]}")], [Mana("{m[3]}")]])])']


@keyword_rule(
    r"(nonbasic |legendary |snow |artifact |)(land|plains|island|swamp|mountain|forest)walk"
)
def walk(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 702.14a]"""
    kind = "Type(Land)" if m[2].lower() == "land" else f'Subtype("{m[2].title()}")'
    if m[1].strip().lower() == "" and kind == "Type(Land)":
        raise Refused(m[0])
    like = {
        "": [],
        "nonbasic": ["Not(Supertype(Basic))"],
        "legendary": ["Supertype(Legendary)"],
        "snow": ["Supertype(Snow)"],
        "artifact": ["Type(Artifact)"],
    }[m[1].strip().lower()]
    return [f"Landwalk({listing([*like, kind])})"]


@keyword_rule(r"trample over planeswalkers")
def over_planeswalkers(p: Parser, m: re.Match[str]) -> list[str]:
    return ["Keyword(TrampleOverPlaneswalkers)"]


@keyword_rule(rf"commander ninjutsu ({MANA})")
def commander_ninjutsu(p: Parser, m: re.Match[str]) -> list[str]:
    return [f'Named(word: CommanderNinjutsu, cost: [Mana("{m[1]}")])']


QUALITY = {
    "artifacts": "Type(Artifact)",
    "creatures": "Type(Creature)",
    "enchantments": "Type(Enchantment)",
    "planeswalkers": "Type(Planeswalker)",
    "lands": "Type(Land)",
    "instants": "Type(Instant)",
    "sorceries": "Type(Sorcery)",
}


@line_rule(r"(Hexproof|Protection) from ([a-z]+(?:, [a-z]+)+,? and [a-z]+)")
def from_several(p: Parser, m: re.Match[str]) -> list[str]:
    word = {"Hexproof": "HexproofFrom"}.get(m[1], m[1])
    out = []
    for kind in re.split(r",? and |, ", m[2]):
        if kind not in QUALITY:
            raise Refused(m[0])
        out.append(f"Named(word: {word}, what: [{QUALITY[kind]}])")
    return out


@line_rule(r"Protection from (snow|permanents with .+)")
def protection_from(p: Parser, m: re.Match[str]) -> list[str]:
    if m[1] == "snow":
        return ["Named(word: Protection, what: [Supertype(Snow)])"]
    what = Text(p).filters(m[1])
    return [f"Named(word: Protection, what: {listing(what)})"]


@rule(rf"support ({NUM})")
def support(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 701.41a]"""
    other = "" if t.spell else "other "
    return t.effects(f"Put a +1/+1 counter on each of up to {m[1]} {other}target creatures.")


@line_rule(r"(.+) (?:has|have) all activated abilities of (.+?)\.")
def all_activated(p: Parser, m: re.Match[str]) -> list[str]:
    """Those of what they are at any time. [CR 607.5]"""
    s = re.fullmatch(r"As long as ~ is on the battlefield, it", m[1])
    if not s and "," in m[1]:
        raise Refused(m[0])
    t = Text(p)
    what = "This" if s or m[1] == "~" else t.thing(m[1][:1].lower() + m[1][1:])
    if t.targets:
        raise Refused(m[0])
    of = re.sub(r"^(?:all|each) ", "", m[2])
    if " except " in of or not m[2].startswith(("all ", "each ")):
        raise Refused(m[0])
    of = re.sub(r"\bexiled with it$", "exiled with ~", of)
    who = "[This]" if what == "This" else f"[Among({what})]"
    return [f"Static(what: {who}, does: [GainActivated({Text(p, it='This').thing('all ' + of)})])"]
