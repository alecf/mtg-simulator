"""What somebody did "this way": "if you sacrificed a creature this way", "when you discard one or
more cards this way". The instructions before it are searched for the only one that does that, and a
slot says what it happened to.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from copy import deepcopy

from ..parse import (
    NUM,
    NUMBERS,
    Refused,
    Text,
    last_rule,
    listing,
    more,
    one_condition,
    rule,
)
from ..ron import Node, Tree, read, write

VERBS = {
    "sacrifice": "Sacrifice", "discard": "Discard", "mill": "Mill", "exile": "Move", "return": "Move",
    "put": "Move",
}  # fmt: skip
#: Where to, unless the verb says it.
PLACES = {
    "onto the battlefield": "Battlefield", "to the battlefield": "Battlefield", "into your hand": "Hand",
    "to your hand": "Hand", "into your graveyard": "Graveyard", "": "Exile",
}  # fmt: skip
#: Other abilities, which do what they do later.
LATER = {"Reflexive", "Delayed", "New", "Emblem", "Gain", "Lasting", "Rules", "ForEach", "Process"}


def nodes(tree: Tree) -> Iterator[Node]:
    if isinstance(tree, list):
        for x in tree:
            yield from nodes(x)
        return
    yield tree
    for _, v in tree.fields or []:
        if tree.name not in LATER:
            yield from nodes(v)


def the_only(t: Text, found: list[Tree], verb: str, place: str, who: str) -> tuple[str, bool]:
    """The slot of what this was done to, and whether others may have done it as well."""
    name = VERBS[verb]
    to = PLACES[place]
    if name != "Move" and place or verb in ("return", "put") and not place:
        raise Refused(f"{verb} {place!r}")
    fits = [
        n
        for n in nodes(found)
        if n.name == name and (name != "Move" or write(n.get("to") or Node("")) == to)
    ]
    if any(f"{name}(" in write(n) for n in nodes(found) if n.name in LATER):
        raise Refused(f"which {name}")
    if len(fits) != 1:
        raise Refused(f"what was {verb}d this way")
    [one] = fits
    doer = write(one.get("who") or Node("You")) if name != "Move" else who
    if doer != who and (doer, who) != ("Players", "You"):
        raise Refused(f"who did {verb}")
    if slot := one.get("slot"):
        return write(slot).strip('"'), doer != who
    new = t.new_slot()
    one.set("slot", Node(f'"{new}"'))
    return new, doer != who


def how_many(said: str) -> tuple[str, str, bool]:
    """How this compares, what it is about, and whether that is a single one."""
    if m := re.fullmatch(r"an? (.+)", said):
        return "Ge, N(1)", m[1], True
    if m := re.fullmatch(rf"(?:({NUM}|\d+) or more|at least ({NUM}|\d+)) (.+)", said):
        n = m[1] or m[2]
        return f"Ge, N({NUMBERS.get(n, n)})", singular(m[3]), False
    if m := re.fullmatch(rf"fewer than ({NUM}|\d+) (.+)", said):
        return f"Lt, N({NUMBERS.get(m[1], m[1])})", singular(m[2]), False
    if m := re.fullmatch(r"no (.+)", said):
        return "Eq, N(0)", singular(m[1]), False
    raise Refused(f"how many {said!r}")


def singular(noun: str) -> str:
    return re.sub(r"\b((?!Equipment)\w\w+?)s(?= you control|$)", r"\1", noun)


def put_in(effects: list[str], after: str, new: str, instead: str = "") -> list[str]:
    """Something more there, if there is only one such place."""
    text = "\n".join(effects)
    if text.count(after) != 1:
        raise Refused(f"where {after}")
    return text.replace(after, (instead or after) + new).split("\n")


@more("value", r"that damage|the damage dealt")
def that_damage(t: Text, m: re.Match[str]) -> str:
    if t.much != "TriggeringAmount" or "Damage(" not in t.when:
        raise Refused(m[0])
    return t.much


@more("value", r"that card's (power|toughness|mana value)")
def of_that_card(t: Text, m: re.Match[str]) -> str:
    stat = {"power": "Power", "toughness": "Toughness", "mana value": "ManaValue"}[m[1]]
    return f"{stat}({t.pronoun('that card')})"


@rule(r"((?:.+\. )?[Yy]ou may (sacrifice|discard|pay|exile) ([^.,]+)\. )If you don't \2 \3, (.+)")
def said_again(t: Text, m: re.Match[str]) -> list[str]:
    return t.clause(f"{m[1]}If you don't, {m[4]}")


@last_rule(
    r"((?:[^.\"]+\. )*[^.\"]+)\. (If|When) (you|they|that player) (did(?:n't| not) )?"
    rf"(?:({'|'.join(VERBS)})(?:d|ed|s)?) ([^,.\"]+?)(?: ({'|'.join(p for p in PLACES if p)}))? this way, (.+)"
)
def done_this_way(t: Text, m: re.Match[str]) -> list[str]:
    before, when, who, never, verb, said, place, text = m.groups()
    shown = re.sub(r'"[^"]*"', "", text)
    if re.search(r"\binstead\b|\bthis way\b", shown):
        raise Refused(m[0])
    found = [read(f) for f in t.effects(before + ".")]
    whose = "You" if who == "you" else deepcopy(t).player("that player")
    if verb == "sacrifice" and "sacrificed" in t.paid_for and "Sacrifice(" not in str(found):
        slot, shared = "sacrificed", False  # As a cost. [CR 607.2]
    else:
        slot, shared = the_only(t, found, verb, place or "", whose)
    amount, noun, single = how_many(said)
    # "The discarded card" and where it is now, which goes without saying.
    text = re.sub(rf"\bthe {verb}(?:d|ed) card\b", "that card", text)
    text = re.sub(r"\bthe (power|toughness|mana value) of that card\b", r"that card's \1", text)
    there = re.search(r"(?<=[^.] )(?:it|that card) from your graveyard (?=(?:on)?to )", text)
    if there and verb in ("discard", "mill") and not re.search(r"\bWhen\b", when):
        text = text.replace(" from your graveyard ", " ", 1)
    else:
        there = None
    if never:
        if amount != "Ge, N(1)" or when == "When":
            raise Refused(m[0])
        amount = "Eq, N(0)"
    ref = f'Slot("{slot}")'
    kind: list[str] = []
    if n := re.fullmatch(r"(.+) you control", noun):
        noun, shared = n[1], True
    if n := re.fullmatch(r"(?:(.+) )?card", noun):
        kind = Text(t.cards).noun(n[1], card=True) if n[1] else []
    elif noun != "permanent":
        kind = Text(t.cards).filters(noun)
    if shared:
        # Of a card, it's the owner who discards it.
        kind.append(f"{'OwnedBy' if verb in ('discard', 'mill') else 'ControlledBy'}({whose})")
    those = f"Those({ref}, {listing(kind)})" if kind else ref
    but = ""
    if verb == "sacrifice" and text.count("another permanent card ") == 1:
        # Not the one that was sacrificed, which is a card in the graveyard by now.
        text, but = text.replace("another ", "a ", 1), f"Not(Among(Now({those})))"
    cond = f"Compare(Count({those}), {amount})"

    def about(u: Text) -> Text:
        u.it = u.that_other = u.much = u.made = u.last = u.they = u.group = u.seen = None
        u.moved = u.unclear = False
        u.subject = None  # Whoever did that isn't who does this.
        if amount.startswith("Ge") and (single or "cards" not in said):
            u.much = f"Count({those})"
        if single and not never:
            u.it = u.that_other = those if shared else ref
            if "that card's " in text:
                u.known_as = u.known_as | {"that card": u.it}  # And not a target.
        else:
            u.unclear = True
        return u

    if when == "When":
        u = about(Text(t.cards))
        u.slots, x = t.slots, ""
        if re.search(r"\bthat (?:many|much)\b", text):
            text, u.has_x = re.sub(r"\bthat (?:many|much)\b", "X", text), True
            x = f"x: Count({those}), "
        body = u.body(text.removesuffix(".") + ".")
        t.slots, t.unclear, t.made = u.slots, True, None
        return [*map(write, found), f"If(cond: {cond}, then: [Reflexive({x}body: {body})])"]
    text, or_else = text.removesuffix("."), ""
    if n := re.fullmatch(r"(.+?)\. Otherwise, (.+)", text):
        text = n[1]
        other = deepcopy(t)
        one_condition(n[2])
        not_done = other.effects(n[2] + ".")
        if len(other.targets) != len(t.targets):
            raise Refused(m[0])
        or_else = f", or_else: {listing(not_done)}"
        t.slots = other.slots
    one_condition(text)
    one = about(deepcopy(t))
    does = one.effects(text + ".")
    if but:
        does = put_in(does, "Choose(from: [", f"{but}, ")
    if there:
        does = put_in(
            does, f"Move(what: {one.it}", "", f"Move(what: Those({one.it}, [In(Graveyard)])"
        )
    if one.it and len(one.targets) != len(t.targets) and re.search(r"\b(?:it|its)\b", shown):
        raise Refused(m[0])
    one.unclear, one.made, one.it, one.that_other = True, None, t.it, t.that_other
    t.__dict__.update(one.__dict__)
    return [*map(write, found), f"If(cond: {cond}, then: {listing(does)}{or_else})"]


@rule(r"(.+)\. If you didn't create a token this way, ([^.\"]+)")
def made_none(t: Text, m: re.Match[str]) -> list[str]:
    """Because you didn't want to pay, or couldn't."""
    found = [read(f) for f in t.effects(m[1] + ".")]
    made = [n for n in nodes(found) if n.name == "Create"]
    if len(made) != 1 or made[0].get("slot"):
        raise Refused(m[0])
    slot = t.new_slot()
    made[0].set("slot", Node(f'"{slot}"'))
    t.it = t.made = t.that_other = None
    t.unclear = True
    then = t.effects(m[2] + ".")
    return [
        *map(write, found),
        f'If(cond: Compare(Count(Slot("{slot}")), Eq, N(0)), then: {listing(then)})',
    ]


@more("condition", r"~ is attached to an? ([^,.]+)")
def attached_to(t: Text, m: re.Match[str]) -> str:
    """ "That creature" is the one that it is attached to, from there on."""
    what = t.filters(m[1])
    if m[1].startswith("creature ") and "that creature" not in t.known_as:
        t.known_as = t.known_as | {"that creature": "Host(This)"}
    return f"Is(Host(This), {listing(what)})"
