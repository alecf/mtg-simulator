"""What has the greatest or the least of something: "the creature with the least power"."""

from __future__ import annotations

import re

from mtg_cards.parse import Refused, Text, listing, more, number, rule

from .triggers import singular

STAT = {"power": "Power", "toughness": "Toughness", "mana value": "ManaValue"}
MOST = rf"(greatest|highest|least|lowest) ({'|'.join(STAT)})"


def the_most(found: list[str], which: str, stat: str, among: list[str]) -> list[str]:
    """These, if none of `among` has more of it, or less. What is tied for it has it as well."""
    s = STAT[stat]
    cmp, how = ("Ge", "Highest") if which in ("greatest", "highest") else ("Le", "Lowest")
    # It is one of those that it is compared with.
    more = [f for f in among if f not in found]
    return [*found, *more, f"{s}({cmp}, {how}({s}, All({listing(among)})))"]


def kinds(t: Text, said: str) -> list[str]:
    """ "Creatures and planeswalkers you control": what is one of these."""
    if re.search(r"\b(?:target|other|those|cards?|this way|them)\b", said):
        raise Refused(f"among {said!r}")
    said = said.removesuffix(" on the battlefield").replace(" and ", " or ")
    return t.filters(" or ".join(singular(s) for s in said.split(" or ")))


@more("filters", rf"(.+?) with the {MOST}(?: among (.+))?")
def with_the_most(t: Text, m: re.Match[str], zone: str | None) -> list[str]:
    if zone not in (None, "Battlefield") or re.search(r"\b(?:cards?|spells?|commander)\b", m[1]):
        raise Refused(m[0])
    # "A creature an opponent controls": whether each opponent has their own isn't said.
    if not m[4] and re.search(r"\b(?:opponent|player|other|another|they)\b", m[1]):
        raise Refused(m[0])
    if m[4] and "that player" in m[4]:
        raise Refused(m[0])
    found = t.filters(m[1])
    return the_most(found, m[2], m[3], kinds(t, m[4]) if m[4] else found)


ONE_OF_THEM = (
    r"If two or more [a-z]+ are tied for (?:the )?(greatest|least)(?: ([a-z ]+?))?, "
    r"you choose one of them"
)


@rule(rf"destroy the ([a-z]+) with the {MOST}(\. It can't be regenerated)?\. {ONE_OF_THEM}")
def destroy_the_most(t: Text, m: re.Match[str]) -> list[str]:
    said_twice(m, m[2], m[3], m[5], m[6])
    slot = t.new_slot()
    kill = "DestroyForGood" if m[4] else "Destroy"
    return [chosen(t, m[1], m[2], m[3], slot), f'{kill}(Slot("{slot}"))']


@rule(rf"~ deals (\d+) damage to the ([a-z]+) with the {MOST}\. {ONE_OF_THEM}")
def burn_the_most(t: Text, m: re.Match[str]) -> list[str]:
    said_twice(m, m[3], m[4], m[5], m[6])
    slot = t.new_slot()
    return [
        chosen(t, m[2], m[3], m[4], slot),
        f'Damage(to: Slot("{slot}"), amount: {number(m[1])})',
    ]


def said_twice(m: re.Match[str], which: str, stat: str, again: str, what: str | None) -> None:
    if again != which or what not in (None, stat):
        raise Refused(m[0])


def chosen(t: Text, what: str, which: str, stat: str, slot: str) -> str:
    found = t.filters(what)
    return f'Choose(from: {listing(the_most(found, which, stat, found))}, slot: "{slot}")'


@more(
    "condition",
    rf"(it|that creature) has the {MOST} or is tied for (?:the )?(greatest|least) ([a-z ]+?)"
    r" among (.+)",
)
def has_the_most(t: Text, m: re.Match[str]) -> str:
    said_twice(m, m[2], m[3], m[4], m[5])
    return f"Is({t.thing(m[1])}, {listing(the_most([], m[2], m[3], kinds(t, m[6])))})"


@more(
    "value",
    r"the greatest mana value of a commander you own on the battlefield or in the command zone",
)
def of_commanders(t: Text, m: re.Match[str]) -> str:
    there = "Commander, OwnedBy(You)"
    return f"Highest(ManaValue, Each([All([{there}]), All([In(Command), {there}])]))"
