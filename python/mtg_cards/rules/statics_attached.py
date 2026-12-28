"""Static abilities of what is attached: what "it" is in the sentences after the first, "otherwise",
and the Aura or Equipment that is named in an ability it gives."""

from __future__ import annotations

import re

from mtg_cards.parse import (
    MANA,
    PT,
    Parser,
    Refused,
    Text,
    boost,
    hide,
    listing,
    more,
    show,
)

from .statics import clause, condition, one, sentence, when_so

HOST = "Host(This)"
WORN = r"(?:[Ee]nchanted|[Ee]quipped) [A-Za-z]+"

# ---- Which are enchanted or equipped ----

KINDS = {"enchanted": "Aura", "equipped": "Equipment"}


def worn(word: str) -> str:
    return f'Among(Host(All([Subtype("{KINDS[word]}")])))'


@more("filters", r"((?:[a-z]+ )+)(tokens?(?: you control)?)")
def adjective_tokens(t: Text, m: re.Match[str], zone: str | None) -> list[str]:
    """ "Attacking tokens you control"."""
    found = [t.adjective(w) for w in m[1].split()]
    if zone == "card" or None in found or "Other" in found:
        raise Refused(m[0])
    return [*(f for f in found if f), *t.filters(m[2], zone)]


# ---- One sentence after another ----

SAME = rf"(?P<who>{WORN}|~)"


@clause(rf"{SAME} (?P<first>[^.]+)\. (?P<then>(?:It|Its|If it|As long as it).+)")
def goes_on(p: Parser, m: re.Match[str]) -> list[str]:
    """ "Enchanted creature can't attack or block. It loses all abilities"."""
    who, then = m["who"], m["then"]
    if re.search(r"\b(?:instead|Otherwise|additional|still)\b", then):
        raise Refused(m[0])
    left, quotes = hide(f"{who} {m['first']}")
    right, more_quotes = hide(then)
    right = re.sub(r"^It ", f"{who} ", right)
    right = re.sub(r"^Its ", f"{who}'s ", right)
    if re.match(r"If it|As long as it", right):
        right = re.sub(r"\bit('s)? ", rf"{who}\1 ", right, count=2)
    return [*sentence(p, show(left, quotes)), *sentence(p, show(right, more_quotes))]


@clause(rf"{SAME} (?P<is>is an? .+?)\. It's still a (?P<what>land|artifact)")
def still_is(p: Parser, m: re.Match[str]) -> list[str]:
    """ "Enchanted land is a 2/2 blue Elemental creature with flying. It's still a land"."""
    return p.static(f"{m['who'][:1].upper()}{m['who'][1:]} {m['is']} that's still a {m['what']}.")


@clause(rf"{SAME} (?P<so>[^.]+?) as long as (?P<if>[^.]+)\. Otherwise, it (?P<else>[^.]+)")
def otherwise(p: Parser, m: re.Match[str]) -> list[str]:
    who = m["who"]
    cond = condition(p, m["if"], f"{who} ")
    return [
        *when_so(one(p, f"{who} {m['so']}"), cond),
        *when_so(sentence(p, f"{who} {m['else']}"), f"Not({cond})"),
    ]


@clause(
    rf"{SAME} (?P<so>gets? [^.]+?)\. (?:It (?P<then>[^.]+?) instead (?:as long as|if) (?P<if>[^.]+)|"
    r"(?:If|As long as) (?P<if2>[^,.]+), it (?P<then2>[^.]+?) instead)"
)
def instead_of_that(p: Parser, m: re.Match[str]) -> list[str]:
    """ "Equipped creature gets +1/+1. If it's a Warrior, it gets +2/+1 instead"."""
    who = m["who"]
    cond = condition(p, m["if"] or m["if2"], f"{who} ")
    then = m["then"] or m["then2"]
    if not re.fullmatch(rf"gets? {PT}", m["so"]) or not re.match(rf"gets? {PT}", then):
        raise Refused(m[0])  # Which part would it be instead of?
    return [
        *when_so(one(p, f"{who} {m['so']}"), f"Not({cond})"),
        *when_so(sentence(p, f"{who} {then}"), cond),
    ]


@clause(
    rf"{SAME} (?P<so>gets? [^.]+?)\. It gets an additional (?P<then>[^.]+?) as long as (?P<if>[^.]+)"
)
def and_additional(p: Parser, m: re.Match[str]) -> list[str]:
    who = m["who"]
    cond = condition(p, m["if"], f"{who} ")
    return [
        *one(p, f"{who} {m['so']}"),
        *when_so(one(p, f"{who} gets {m['then']}"), cond),
    ]


# ---- Each of those that it's about, and the others ----


def for_each_other(p: Parser, m: re.Match[str]) -> list[str]:
    """Than the creature that gets it, not than this."""
    who = m["who"]
    pt = re.search(rf"gets? {PT} for each", m[0])
    assert pt
    if "X" in pt[0] or re.search(r"\b(?:it|its|their|that|named)\b", m["of"]):
        raise Refused(m[0])
    is_host = re.match(r"enchanted|equipped", who)
    what = ["Among(Host(This))"] if is_host else Text(p).filters(re.sub(r"^(?:each|all) ", "", who))
    of = Text(p).filters(m["of"].removesuffix(" on the battlefield"))
    if not is_host:
        of.append('Not(Among(Slot("it")))')
    elif "Type(Creature)" in of:
        of.append(f"Not(Among({HOST}))")
    elif "Type(Enchantment)" in of or 'Subtype("Aura")' in of or 'Subtype("Equipment")' in of:
        of.append("Other")  # "Each other enchantment" is other than this one.
    else:
        raise Refused(m[0])
    return [f"Static(what: {listing(what)}, does: [{boost(pt, 1, f'Count(All({listing(of)}))')}])"]


# ---- Its controller ----


@more("condition", r"(?:its controller|that player) (controls|has|is) (.+)")
def its_controller(t: Text, m: re.Match[str]) -> str:
    """Of enchanted creature. "Another creature" is another than that one."""
    if t.it != HOST:
        raise Refused(m[0])
    t = Text(t.cards, that_player=f"Controller({HOST})")
    if n := re.fullmatch(r"(another|no other) (.+)", m[2]):
        if m[1] != "controls":
            raise Refused(m[0])
        what = listing(
            [*t.filters(n[2]), f"Not(Among({HOST}))", f"ControlledBy(Controller({HOST}))"]
        )
        return f"Exists({what})" if n[1] == "another" else f"Not(Exists({what}))"
    if re.search(r"\bother\b", m[2]):
        raise Refused(m[0])
    return t.condition(f"that player {m[1]} {m[2]}")


@clause(
    rf"(enchanted creature|~) can't (attack|block|attack or block) unless (its controller|you) pays? ({MANA})(?: for each (.+))?"
)
def cost_to_fight(p: Parser, m: re.Match[str]) -> list[str]:
    host = m[1] != "~"
    if host != (m[3] == "its controller") or "X" in m[4]:
        raise Refused(m[0])
    times = ""
    if m[5]:
        if host and "it" in m[5].split():
            raise Refused(m[0])
        times = f", times: {Text(p, it='This').each(m[5])}"
    what = f"[Among({HOST})]" if host else "[This]"
    return [
        f'{w.title()}Cost(what: {what}, cost: [Mana("{m[4]}")]{times})' for w in m[2].split(" or ")
    ]


@more(
    "condition",
    r"an (Equipment|Aura) (?:named ([A-Z][\w' ,-]+?) )?(?:you control )?is attached to (an? [^,]+)",
)
def is_attached(t: Text, m: re.Match[str]) -> str:
    what = [f'Subtype("{m[1]}")', *([f'Named("{m[2]}")'] if m[2] else [])]
    if "you control is attached" in m[0]:
        what.append("ControlledBy(You)")
    to = t.filters(m[3].partition(" ")[2])
    return f"Exists({listing([*what, f'AttachedTo({listing(to)})'])})"


# ---- This Aura or Equipment, in the ability that it gives ----


def giver(t: Text, name: str) -> str:
    """The name stands for what gives the ability, not for what has it. [CR 201.5a]"""
    if name != t.cards.name or not re.search(
        rf"^(?:As long as [^,\"]+, )?{WORN}\b[^\"]*\b(?:has|have)\b", t.cards.about, re.M
    ):
        raise Refused(f"which one is {name!r}")
    return "Giver"
