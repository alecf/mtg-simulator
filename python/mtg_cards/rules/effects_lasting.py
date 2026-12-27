"""What effects make of permanents for a time: bigger, of another color or type, with abilities."""

from __future__ import annotations

import re
from copy import deepcopy

from ..parse import (
    LASTS,
    Refused,
    Text,
    all_of,
    listing,
    more,
    negative,
    objects,
    one_of,
    rule,
)
from .effects_values import ONES, one

#: The colors in the order that players know.
BOOST = r"([+-])(\d+|X)/([+-])(\d+|X)"


def but(value: str, on: str) -> str:
    """The number of others than these: "for each other creature you control"."""
    m = re.fullmatch(r"Count\(All\(\[(.*)\]\)\)", value)
    if not m or "Other" not in m[1].split(", "):
        raise Refused("other than which")
    if on == "This":
        return value
    rest = [f for f in m[1].split(", ") if f != "Other"]
    return f"Count(All([{', '.join([*rest, f'Not(Among({on}))'])}]))"


def per(t: Text, phrase: str, on: str) -> str:
    """How many there are "for each" of them, for an effect on this."""
    value = t.each(phrase)
    if not re.search(r"\bother\b", phrase):
        return value
    if on.startswith(("All(", "Each(")) or on.startswith("Target(") and not t.spell:
        raise Refused("other than which")  # Than the target, or than this?
    return but(value, on)


@rule(rf"(.+?) gets? {BOOST} until end of turn for each (.*\bother\b.+)")
def pump_for_others(t: Text, m: re.Match[str]) -> list[str]:
    what = t.thing(m[1])
    n = per(t, m[6], what)
    parts = []
    for name, sign, size in (("power", m[2], m[3]), ("toughness", m[4], m[5])):
        if size == "X":
            raise Refused(m[0])
        if size != "0":
            v = n if size == "1" else f"Times({size}, {n})"
            parts.append(f"{name}: {v if sign == '+' else negative(v)}")
    return [f"Lasting(what: {what}, does: [Boost({', '.join(parts)})])"]


@rule(
    rf"(.+?) gets? {BOOST} or {BOOST} until end of turn(?:, where X is (.+))?",
)
def bigger_or_smaller(t: Text, m: re.Match[str]) -> list[str]:
    what = t.thing(m[1])
    x = t.value(m[10]) if m[10] else None

    def boost(sign: str, p: str, sign2: str, q: str) -> str:
        parts = []
        for name, s, n in (("power", sign, p), ("toughness", sign2, q)):
            if n != "0":
                v = x if n == "X" and x else t.amount(n)
                parts.append(f"{name}: {v if s == '+' else negative(v)}")
        return f"Lasting(what: {what}, does: [Boost({', '.join(parts)})])"

    first, second = (f"{m[i]}{m[i + 1]}/{m[i + 2]}{m[i + 3]}" for i in (2, 6))
    if "X" in first:
        first, second = "bigger", "smaller"
    return [
        f'ChooseWord(from: Named(["{first}", "{second}"]), slot: "size")',
        f'If(cond: Chose("size", "{first}"), then: [{boost(*m.group(2, 3, 4, 5))}], '
        f"or_else: [{boost(*m.group(6, 7, 8, 9))}])",
    ]


# ---- Twice as big ----

TIMES = {"double": 2, "triple": 3}


@rule(
    r"(double|triple) (?:the (power|toughness|power and toughness) of (.+?)|(.+?)(?:'s|') "
    r"(power|toughness|power and toughness)) until end of turn"
)
@rule(
    r"until end of turn, (double|triple) (?:the (power|toughness|power and toughness) of (.+?)|"
    r"(.+?)(?:'s|') (power|toughness|power and toughness))"
)
def multiply(t: Text, m: re.Match[str]) -> list[str]:
    what = t.thing(m[3] or m[4])
    n = TIMES[m[1]]
    stats = (m[2] or m[5]).split(" and ")
    return [f"Lasting(what: {what}, does: [Multiply({', '.join(f'{s}: {n}' for s in stats)})])"]


@rule(r"until end of turn, ((?:double|triple|switch) .+?) and (it|they|that creature) (gains? .+)")
def and_gains(t: Text, m: re.Match[str]) -> list[str]:
    """How long is said once, for both."""
    first = t.clause(f"until end of turn, {m[1]}")
    return [*first, *t.clause(f"{m[2]} {m[3]} until end of turn")]


@rule(r"(double|triple) (its) (power|toughness|power and toughness) until end of turn")
def multiply_its(t: Text, m: re.Match[str]) -> list[str]:
    n = TIMES[m[1]]
    sizes = ", ".join(f"{s}: {n}" for s in m[3].split(" and "))
    return [f"Lasting(what: {t.thing('it')}, does: [Multiply({sizes})])"]


@rule(r"switch (?:(its)|(.+?)(?:'s|')) power and toughness until end of turn")
@rule(r"switch the (power) and toughness of (.+?) until end of turn")
@rule(r"until end of turn, switch (?:(its)|(.+?)(?:'s|')) power and toughness")
def switch(t: Text, m: re.Match[str]) -> list[str]:
    what = t.thing(m[2] or "it")
    return [f"Lasting(what: {what}, does: [Switch])"]


# ---- What is chosen ----


@rule(
    r"(.+?) becomes? the (color|creature type|basic land type) of your choice"
    r"( in addition to its other types)?(?: (until end of turn))?"
)
@rule(
    r"until end of turn, (.+?) becomes? the (color|creature type|basic land type) of your choice"
    r"( in addition to its other types)?()"
)
def of_your_choice(t: Text, m: re.Match[str]) -> list[str]:
    what = objects(t, m[1])
    keep = ", keep: true" if m[3] else ""
    until = "" if m[4] is not None else ", until: Forever"
    if m[2] == "color":
        if m[3]:
            raise Refused(m[0])
        kind, does = "Any(Color)", 'ChosenColor(slot: "kind")'
    elif m[2] == "creature type":
        kind, does = "Any(CreatureType)", f'ChosenType(slot: "kind"{keep})'
    else:
        kind, does = "Any(BasicLandType)", f'ChosenType(slot: "kind"{keep})'
    return [
        f'ChooseWord(from: {kind}, slot: "kind")',
        f"Lasting(what: {what}, does: [{does}]{until})",
    ]


# ---- About whom ----


@more("thing", r"(?:each |all )?((?:[a-z]+ )*[a-z]+s?) (target (?:player|opponent)) controls(.*)")
def of_target_player(t: Text, m: re.Match[str]) -> str:
    """ "Creatures target player controls": the player is the target."""
    if not re.match(r"(?:each|all) ", m[0]) and not re.search(r"s$", m[1]):
        raise Refused(m[0])
    who = t.target(m[2])
    found = [*t.filters(m[1] + m[3]), f"ControlledBy({who})"]
    return f"All({listing(found)})"


@more("thing", r"(?:one or two|one, two, or three|two or three) target .+")
def one_or_two(t: Text, m: re.Match[str]) -> str:
    least, most = {"one or": (1, 2), "one, ": (1, 3), "two or": (2, 3)}[
        next(k for k in ("one or", "one, ", "two or") if m[0].startswith(k))
    ]
    p = re.sub(r"^.*? target ", "", m[0]).removesuffix(" each")
    filters, player = t.target_filters(p, True)
    if player:
        raise Refused(m[0])
    t.targets.append(f"(what: {listing(filters)}, min: N({least}), max: N({most}))")
    t.players.append(False)
    return f"Target({len(t.targets) - 1})"


@more("thing", r"([^,]+), ([^,]+), and ([^,]+ you control)")
@more("thing", r"(?!.*\b(?:target|except)\b)([^,]+) and ()((?:other )?[^,]+ you control)")
def several_kinds(t: Text, m: re.Match[str]) -> str:
    """ "Auras, Equipment, and modified creatures you control"."""
    if re.search(r"\btarget\b", m[0]):
        raise Refused(m[0])
    if re.match(r"(?:each|all) (?:equipped|enchanted) ", m[0]):
        raise Refused(m[0])  # Not only the one that this is attached to.
    parts = [re.sub(r"^(?:each|all) ", "", p) for p in m.groups() if p]
    if "you" in parts:
        raise Refused(m[0])  # A player among permanents: not everything can be done to both.
    if any(re.fullmatch(rf"{ONES}|~|it", p) for p in parts[:-1]):
        refs = [one(t, p) if p != "~" else "This" for p in parts[:-1]]
        last = t.filters(parts[-1])
        if any(f == "Other" for f in last) and refs != ["This"]:
            last = [f if f != "Other" else f"Not(Among({refs[0]}))" for f in last]
        return f"Each([{', '.join(refs)}, All({listing(last)})])"
    if not all(
        re.search(
            r"s$|Equipment$",
            p.split(" ")[0] if i < len(parts) - 1 else p.removesuffix(" you control"),
        )
        for i, p in enumerate(parts)
    ):
        raise Refused(m[0])
    kinds = []
    for p in parts:
        f = t.filters(p.removesuffix(" you control"))
        if "Other" in f:
            raise Refused(m[0])
        kinds.append(all_of(f))
    return f"All([{one_of(kinds)}, ControlledBy(You)])"


@rule(
    rf"you and (permanents|creatures) you control gain (hexproof|protection from everything|shroud) ({LASTS})"
)
def you_and_yours(t: Text, m: re.Match[str]) -> list[str]:
    raise Refused(m[0])


# ---- The same ones later ----


def whole(text: str, start: str) -> str:
    """The first part of a definition that begins like this, up to its closing bracket."""
    at = text.find(start)
    if at < 0:
        raise Refused(f"no {start}")
    depth = 0
    for i, c in enumerate(text[at:], at):
        depth += (c in "([") - (c in ")]")
        if c == ")" and depth == 0:
            return text[at : i + 1]
    raise Refused(text)


@rule(
    r"((?:untap|tap|gain control of|exile|destroy) (?:all|each) [^.]+)\. "
    r"((?:Those|Untap those|Untap them|They|Tap those|Tap them)\b.+)"
)
def those_ones(t: Text, m: re.Match[str]) -> list[str]:
    """What it is about is settled at once: it doesn't look for tapped ones again."""
    first = t.clause(m[1])
    if len(first) != 1 or not re.match(r"(?:Untap|Tap|Lasting)\(", first[0]):
        raise Refused(m[0])
    found = whole(first[0], "All(")
    slot = f"those{'' if not t.slots else ' ' + str(t.slots)}"
    t.slots += 1
    now = first[0].replace(found, f'Slot("{slot}")')
    if re.search(r"All\(\[", now):
        raise Refused(m[0])
    state = deepcopy(t)
    state.these, state.group, state.they = f'Slot("{slot}")', None, None
    rest = state.effects(m[2].rstrip(".") + ".")
    if f'Slot("{slot}")' not in str(rest):
        raise Refused(m[0])
    t.__dict__.update(state.__dict__)
    t.these = None
    return [f'Note(what: {found}, slot: "{slot}")', now, *rest]


@more("thing", r"(?:they|them|those (?:creatures|permanents|lands|artifacts))")
def these_ones(t: Text, m: re.Match[str]) -> str:
    if not t.these:
        raise Refused(m[0])
    return t.these


@rule(r"(.+?) for each (creature[^.\"]* you control[^.\"]*)\. (Those creatures .+)")
def and_those_ones(t: Text, m: re.Match[str]) -> list[str]:
    """ "Draw a card for each creature you control with a counter on it. Those creatures gain ..."."""
    if t.targets or t.these:
        raise Refused(m[0])
    first = t.clause(f"{m[1]} for each {m[2]}")
    found = whole(str(first[-1]), "All(")
    slot = f"those{'' if not t.slots else ' ' + str(t.slots)}"
    t.slots += 1
    t.these = f'Slot("{slot}")'
    rest = t.effects(m[3].rstrip(".") + ".")
    if t.these not in str(rest):
        raise Refused(m[0])
    t.these = None
    return [f'Note(what: {found}, slot: "{slot}")', *first, *rest]


# ---- What is attached ----


@more("filters", r"((?:Aura|Equipment)s?|Aura and Equipment) attached to (it|~)")
def attached_to_it(t: Text, m: re.Match[str]) -> list[str]:
    on = "This" if m[2] == "~" else t.about
    if not on:
        raise Refused(m[0])
    kinds = [f'Subtype("{k}")' for k in ("Aura", "Equipment") if k in m[1]]
    return [one_of(kinds), f"AttachedTo([Among({on})])"]


@more(
    "filters",
    r"(.+?) that(?:'s| is| are) (enchanted|equipped)(?: or (equipped|enchanted))?(?P<rest> .+)?",
)
def with_attached(t: Text, m: re.Match[str]) -> list[str]:
    """ "Creatures you control that are enchanted": what the Auras are attached to."""
    if (
        m["rest"]
        and m["rest"] != " by an Aura you control"
        and m["rest"] != " by Auras you control"
    ):
        raise Refused(m[0])
    if m["rest"] and (m[2] != "enchanted" or m[3]):
        raise Refused(m[0])
    kinds = one_of(
        [
            f'Subtype("{ {"enchanted": "Aura", "equipped": "Equipment"}[k] }")'
            for k in (m[2], m[3])
            if k
        ]
    )
    mine = ", ControlledBy(You)" if m["rest"] else ""
    return [*t.filters(m[1]), f"Among(Host(All([{kinds}{mine}])))"]
