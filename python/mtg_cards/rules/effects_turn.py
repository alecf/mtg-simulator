"""Several things for one time ("until end of turn, A gets ... and gains ..."), others than the one
before, those tapped to do something, Vehicles that were crewed, and cards named like a type.
"""

from __future__ import annotations

import re

from ..parse import LASTS, Refused, Text, listing, more, rule
from .effects_lasting import whole
from .effects_values import one

# ---- One time for several things ----

TIME = r"until (?:end of turn|your next turn|end of combat)"
DOES = r"gets?|gains?|loses?|becomes?|has|have|can't|is|are"


@rule(rf"({TIME}), ([^\".,]+?) ((?:{DOES}) [^\"]+?),? and ((?:{DOES}) .+)")
def both_until(t: Text, m: re.Match[str]) -> list[str]:
    """The time is said once, for all that it does."""
    who = m[2]
    if t.unclear and who != "~" and "target" not in who:
        raise Refused(m[0])
    counted = re.sub(r" for each [^,.\"]*?(?: this turn)?(?=,? and |$)", "", m[0][len(m[1]) :])
    if re.search(rf"\b(?:{LASTS}|unless|instead|where|if)\b", counted):
        raise Refused(m[0])
    if re.search(r"\band\b", re.sub(r'"[^"]*"', "", m[3])) or re.search(rf", (?:{DOES}) ", m[3]):
        raise Refused(m[0])
    if who == "~":
        again = "~"
    elif re.match(r"(?:another )?target [^,]+$", who) and " and " not in who:
        again = "it"
    else:
        raise Refused(m[0])
    out = t.clause(f"{who} {later(m[3], m[1])}")
    if again == "it":
        ref = f"Target({len(t.targets) - 1})"
        if t.players[-1] or "max" in t.targets[-1] or t.unclear or t.gone:
            raise Refused(m[0])
        t.it = ref
        known, t.known_as = t.known_as, {**t.known_as, "it": ref}
    said = later(m[4], m[1])
    more_ = t.clause(f"{again} {said}")
    if again == "it":
        t.known_as = known
    if again == "it" and ref not in str(more_):
        raise Refused(m[0])
    return [*out, *more_]


@rule(
    rf"({TIME}), ~'s base power and toughness become (\d+/\d+)(?: and (?:it|they) gains? ([a-z, ]+))?"
)
def of_that_size(t: Text, m: re.Match[str]) -> list[str]:
    more_ = f" and gains {m[3]}" if m[3] else ""
    return t.clause(f"~ has base power and toughness {m[2]}{more_} {m[1]}")


def later(does: str, time: str) -> str:
    """ "Can't be blocked by Walls" is said with "this turn"."""
    if does.startswith("can't"):
        if time != "until end of turn":
            raise Refused(does)
        return f"{does} this turn"
    if n := re.fullmatch(r"(.+?) (for each .+)", does):
        return f"{n[1]} {time} {n[2]}"
    return f"{does} {time}"


ONE_OF = r"(?:up to one (?:other )?)?target [^,.\"]+?"


@rule(
    rf"({TIME}), ({ONE_OF} gets [^,.\" ]+), (up to one other target [^,.\"]+? gets [^,.\" ]+)"
    r"(?:,? and (up to one other target [^,.\"]+? gets [^,.\" ]+)|)"
)
def one_after_another(t: Text, m: re.Match[str]) -> list[str]:
    if t.targets:
        raise Refused(m[0])
    out = []
    for i, part in enumerate(p for p in m.group(2, 3, 4) if p):
        out += t.clause(f"{part.replace(' other target', ' target')} {m[1]}")
        if len(t.targets) != i + 1 or t.players[i] or "Other" in t.targets[i]:
            raise Refused(m[0])
        if i:
            others = "".join(f"Not(Among(Target({j}))), " for j in range(i))
            t.targets[i] = t.targets[i].replace("(what: [", f"(what: [{others}", 1)
    return out


# ---- Others ----


@more(
    "thing", r"(?:each |all )?other ((?!.*\bother\b)[^,\"]+? (?:you control|that player controls))"
)
def others_than_it(t: Text, m: re.Match[str]) -> str:
    """ "Put a counter on target creature you control. Other creatures you control get ..."."""
    if not t.spell or len(t.targets) != 1 or t.players[0] or "max" in t.targets[0]:
        raise Refused(m[0])
    if "Type(Creature)" not in t.targets[0] or "In(" in t.targets[0]:
        raise Refused(m[0])
    p = m[1]
    if p.endswith("that player controls"):
        who = "ControlledBy(Controller(Target(0)))"
        p = p.removesuffix(" that player controls")
    else:
        who = "ControlledBy(You)"
        p = p.removesuffix(" you control")
    if not re.search(r"\bcreatures?$", p):
        raise Refused(m[0])
    return f"All({listing([*t.filters(p), who, 'Not(Among(Target(0)))'])})"


@rule(r"([A-Z][a-z]+)s you control (gets? [^.\"]+)\. Other creatures you control (gets? [^.\"]+)")
def and_the_others(t: Text, m: re.Match[str]) -> list[str]:
    kind = t.filters(f"{m[1]}s")
    if len(kind) != 1 or not kind[0].startswith("Subtype("):
        raise Refused(m[0])
    out = t.clause(f"{m[1]}s you control {m[2]}")
    rest = t.clause(f"creatures you control {m[3]}")
    them = whole(str(rest[0]), "All(")
    if len(rest) != 1:
        raise Refused(m[0])
    return [*out, rest[0].replace(them, f"{them[:-2]}, Not({kind[0]})])")]


# ---- Tapped to do it ----


@rule(
    r"(?:you may )?tap any number of (other )?untapped ([^.,\"]+?) you control\. (?:If you do, )?"
    r"([^.\"]+(?:tapped this way|each of those [^.\"]+))"
)
def tap_some(t: Text, m: re.Match[str]) -> list[str]:
    """None can be chosen, too, so it needs no "may"."""
    slot = t.new_slot()
    what = listing(t.filters(f"{m[1] or ''}untapped {m[2]} you control"))
    t.notes["tapped this way"] = f'Slot("{slot}")'
    t.notes["tapped kind"] = m[2]
    rest = t.clause(m[3])
    if f'Slot("{slot}")' not in str(rest):
        raise Refused(m[0])
    del t.notes["tapped this way"]
    t.unclear = True
    return [
        f'Choose(from: {what}, min: N(0), max: Count(All({what})), slot: "{slot}")',
        f'Tap(Slot("{slot}"))',
        *rest,
    ]


@more("each", r"([^,.\"]+) tapped this way")
def tapped_so(t: Text, m: re.Match[str]) -> str:
    if "tapped this way" not in t.notes or t.notes["tapped kind"] not in (m[1], m[1] + "s"):
        raise Refused(m[0])
    return f"Count({t.notes['tapped this way']})"


@more("thing", r"(?:each of )?(?:those|the) ([^,.\"]+?)(?: tapped this way)?")
def those_tapped(t: Text, m: re.Match[str]) -> str:
    if "tapped this way" not in t.notes:
        raise Refused(m[0])
    kind = t.notes["tapped kind"]
    if m[1] not in (kind, kind.split(" ")[0], kind.split(" ")[0] + "s", kind.split(" ")[-1]):
        raise Refused(m[0])
    return t.notes["tapped this way"]


# ---- Crews and saddles ----


@more("thing", r"that (Vehicle|Mount|Mount or Vehicle)")
def the_crewed(t: Text, m: re.Match[str]) -> str:
    acts = {w for w in ("Crew", "Saddle") if f"act: {w}," in t.when}
    if not acts or acts != {"Crew" if k == "Vehicle" else "Saddle" for k in m[1].split(" or ")}:
        raise Refused(m[0])
    return "TriggeringOther"


@more("thing", r"that ([A-Z][a-z]+)")
def that_kind(t: Text, m: re.Match[str]) -> str:
    """ "Whenever a Sliver becomes blocked, that Sliver gets +1/+1"."""
    if t.it != "Triggering" or t.unclear or t.targets or "AnyOf(" in t.when:
        raise Refused(m[0])
    if t.when.count(f'Subtype("{m[1]}")') != 1 or t.when.count("Subtype(") != 1:
        raise Refused(m[0])
    return "Triggering"


@rule(r"(.+?) becomes saddled(?: until end of turn)?")
def saddled(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 702.171b]"""
    return [f"Lasting(what: {t.thing(m[1])}, does: [Become(Saddled)])"]


# ---- Numbers ----


@rule(
    r"(it|that creature|~) gets ([+-])(\d+)/([+-])(\d+) until end of turn for each creature blocking "
    r"it beyond the first"
)
def beyond_the_first(t: Text, m: re.Match[str]) -> list[str]:
    """Nothing if there are none any more."""
    who = one(t, m[1])
    many = f"Count(All([Type(Creature), BlockingWhat({who})]))"
    parts = [
        f"{name}: Times({'-' if sign == '-' else ''}{n}, Sum([{many}, N(-1)]))"
        for name, sign, n in (("power", m[2], m[3]), ("toughness", m[4], m[5]))
        if n != "0"
    ]
    does = f"Lasting(what: {who}, does: [Boost({', '.join(parts)})])"
    return [f"If(cond: Compare({many}, Ge, N(2)), then: [{does}])"]


# ---- Names that are types ----


@more("filters", r"(.*)~(.*)")
def named_like_type(t: Text, m: re.Match[str]) -> list[str]:
    """ "Another target Aurochs", of a card with that name: its name was taken for this card."""
    name = t.cards.name or ""
    if name not in t.cards.subtypes or "named" in m[0]:
        raise Refused(m[0])
    return t.filters(f"{m[1]}{name}{m[2]}")


@rule(r"([^.\"]*\b)becomes an? ~( [^.\"]+)")
def becomes_named(t: Text, m: re.Match[str]) -> list[str]:
    name = t.cards.name or ""
    if name not in t.cards.subtypes:
        raise Refused(m[0])
    return t.clause(f"{m[1]}becomes a {name}{m[2]}")


# ---- "It" is the target of the sentence before ----


@rule(
    r"((?:put (?:an?|one|two|three|X) [^ ]+ counters? on|untap|tap|gain control of) "
    r"(?:up to one )?(?:another )?target (?:[a-z-]+ )*creature[^.,\"]*)\. "
    r"((?:Untap (?:it|that creature)\. )?)((?:It|That creature) (?:gains?|gets?|has|can't) [^.\"]+)"
)
def it_is_the_target(t: Text, m: re.Match[str]) -> list[str]:
    """Nothing else was mentioned since, whatever came before."""
    n = len(t.targets)
    if re.search(r"\bfor each\b|\bif\b|\bunless\b|, where", m[1]):
        raise Refused(m[0])
    out = t.clause(m[1])
    if len(t.targets) != n + 1 or t.players[n]:
        raise Refused(m[0])
    ref, before = f"Target({n})", (t.it, t.unclear, t.that_other)
    if m[2]:
        out.append(f"Untap({ref})")
    state = Text(t.cards, targets=list(t.targets), players=list(t.players), it=ref, spell=t.spell)
    state.slots, state.notes, state.when = t.slots, dict(t.notes), t.when
    state.known_as = {**t.known_as, "it": ref}
    rest = state.clause(re.sub(r"^(?:It|That creature)", "it", m[3]))
    if ref not in str(rest) or state.targets != t.targets:
        raise Refused(m[0])
    t.slots = state.slots
    t.it, t.unclear, t.that_other = before
    return [*out, *rest]


@more("thing", r"each (equipped|enchanted) ((?:[a-z]+ )+creature[^.\"]*)")
def each_equipped(t: Text, m: re.Match[str]) -> str:
    """Not only the one that this is attached to."""
    return f"All({listing(t.filters(f'{m[2]} that is {m[1]}'))})"
