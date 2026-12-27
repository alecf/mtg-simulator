"""Whether something was done: "if you do", "when you do", "if you don't", "if ... this way".

What is asked about is the instruction right before it. What was paid as a cost is known to have
been paid, and of what was moved, a slot says what it was. Where nothing can tell, it is refused.
"""

from __future__ import annotations

import re
from copy import deepcopy

from ..parse import (
    MADE,
    Refused,
    Text,
    after_you,
    listing,
    one_condition,
    paid_things,
    rule,
    with_slots,
)
from ..ron import Node, read, write

#: What anybody can do who wants to.
ALWAYS = re.compile(
    r"Draw|Create|GainLife|LoseLife|Damage|Shuffle|Take|Search|Note|"
    r"Act\(act: (?:Scry|Surveil|Investigate|Proliferate|Incubate|Amass|ManifestDread)"
)
#: Of these a slot says what it happened to.
KNOWN = ("Move", "Sacrifice", "Mill")
KIND = r"(?:creature|card|permanent|artifact|land|enchantment|planeswalker|token)"


def paid_with(t: Text, text: str, rest: str) -> tuple[list[str], bool]:
    """A cost to pay while this resolves, and whether X is chosen for it."""
    c = Text(t.cards)
    c.it, c.much = "This" if t.it == "This" else None, t.much
    said = re.sub(r"\bsacrifice (?:it|this [a-z]+)$", "sacrifice ~", text) if c.it else text
    cost, zone = c.cost(after_you(said))
    if zone != "Battlefield" or c.removed:
        raise Refused(f"cost {text!r}")
    x = bool(re.search(r"\bX\b", str(cost)))
    if x and (t.has_x or not re.fullmatch(r"pay (?:\{[^}]+\})+", text)):
        raise Refused(f"X in {text!r}")
    t.paid_for = paid_things(cost)
    if t.paid_for and (words := set(re.findall(rf"\b(?:that ({KIND})|its)\b", rest))):
        # "That creature" is what was paid with, if that is one, and nothing else can be meant.
        [(done, one)] = t.paid_for.items() if len(t.paid_for) == 1 else [("", "count: ")]
        same = all(
            w and re.search(rf"\b(?:{w}|{w.title()})\b", f"{text} {one}") for w in words - {""}
        )
        if about_another(t) or not same or "count: " in one or "total: " in one:
            if re.search(rf"\bthat {KIND}\b", rest) and same:
                raise Refused(f"which one: {rest!r}")
        else:
            t.that_other = f'Slot("{done}")'
    return cost, x


def about_another(t: Text) -> bool:
    """Whether this has been about something else than this object itself."""
    if t.it not in (None, "This") or t.that_other or t.group or not all(t.players):
        return True
    return bool(re.search(r"\b(?:what|source|whom): |Host\(", re.sub(r"\w+: \[This\]", "", t.when)))


def done(t: Text, text: str) -> tuple[list[str], str | None]:
    """What this does, and how to ask whether that was done, if it may not have been."""
    found = t.effects(text + ".")
    return found, witness(t, found, text)


def named(t: Text) -> str:
    """The name that `rules/library.py` has for what was just moved, or a new one."""
    ref = t.seen.one.ref if t.seen and t.seen.one else ""
    return ref[6:-2] if ref.startswith('Slot("then ') else t.new_slot()


def witness(t: Text, found: list[str], text: str) -> str | None:
    if all(ALWAYS.match(f) for f in found) or found[0].startswith("Search("):
        return None
    last = found[-1]
    if not last.startswith(KNOWN) or any(f.startswith(("If(", "May", "ForEach(")) for f in found):
        raise Refused(f"whether it was done: {text!r}")
    if t.made and "slot:" not in last:
        last = found[-1] = f'{last[:-1]}, slot: "made")'
    if m := re.search(r', slot: "([^"]+)"\)$', last):
        slot = m[1]
    else:
        slot = named(t)
        found[-1] = f'{last[:-1]}, slot: "{slot}")'
    return f'Compare(Count(Slot("{slot}")), Ge, N(1))'


def reflexive(t: Text, text: str) -> str:
    """ "When you do": another ability, for which the slots are kept, but no targets."""
    u = Text(t.cards)
    u.slots, u.has_x = t.slots, t.has_x
    u.it = "This" if t.it == "This" else None
    u.paid_for = t.paid_for
    if (t.that_other or "").startswith("Slot("):
        u.that_other = t.that_other
    now = ""
    if m := re.match(r"if ([^,]+), ", text):
        # Without that, it doesn't trigger. [CR 603.4]
        now = deepcopy(u).condition(m[1])
        if re.search(r"Target|Triggering", now):
            raise Refused(m[0])
    body = u.body(text + ".")
    if "Triggering" in body or "Defender" in body and "Attacks(what: [This])" not in t.when:
        raise Refused("what it was about")
    t.slots = u.slots
    again = f"Reflexive(body: {body})"
    return f"If(cond: {now}, then: [{again}])" if now else again


def then_do(t: Text, when: str, text: str) -> list[str]:
    text = text.removesuffix(".")
    if when == "When":
        return [reflexive(t, text)]
    one_condition(text)
    return t.effects(text + ".")


DO = r"\. (If|When) you do, "


@rule(rf"you may ([^.]+){DO}(.+)")
@rule(rf"((?!you may|[^.]*\bmay\b)[^.]+){DO}(.+)")
def if_you_do(t: Text, m: re.Match[str]) -> list[str]:
    may = m[0].startswith("you may ")
    done_, text, or_else = m[1][:1].lower() + m[1][1:], m[3], ""
    if n := re.fullmatch(r"(.+?)\. (?:If you don't|Otherwise), (.+)", text):
        text, or_else = n[1], n[2]
    failed = None
    for way in (as_a_cost, as_an_action):
        state = deepcopy(t)
        try:
            found = way(state, may, done_, m[2], text, or_else)
        except Refused as e:
            failed = e
            continue
        state.unclear, state.paid_for = True, t.paid_for
        t.__dict__.update(state.__dict__)
        return found
    assert failed
    raise failed


def other(t: Text, text: str) -> str:
    if not text:
        return ""
    before = len(t.targets)
    one_condition(text)
    found = t.effects(text.removesuffix(".") + ".")
    if len(t.targets) > before:
        raise Refused("a target for only one of two")
    return f", or_else: {listing(found)}"


def as_a_cost(t: Text, may: bool, text: str, when: str, then: str, or_else: str) -> list[str]:
    if not may and not re.match(r"(?:sacrifice|discard|pay|exile|remove) ", text):
        raise Refused(f"clause {text!r}")
    other_t = deepcopy(t)
    cost, x = paid_with(t, text, then)
    if x:
        t.has_x, used = True, t.used_x
        t.much = None
    does = then_do(t, when, then)
    if x:
        t.has_x, t.used_x = False, used
        if "X" not in re.findall(r"\bX\b", str(does)):
            raise Refused("what X is for")
    other_t.slots = t.slots
    before = len(other_t.targets)
    if or_else and len(t.targets) > before:
        raise Refused("a target for only one of two")
    not_done = other(other_t, or_else)
    must = "" if may else "must: true, "
    choose = "choose_x: true, " if x else ""
    paid = with_slots(listing(cost), str(does))
    return [f"MayPay({must}cost: {paid}, {choose}then: {listing(does)}{not_done})"]


def as_an_action(t: Text, may: bool, text: str, when: str, then: str, or_else: str) -> list[str]:
    if re.match(r"(?:pay|have|cast|play|look|reveal|choose|copy) ", text):
        raise Refused(f"clause {text!r}")
    found = t.effects(f"{'you may ' if may else ''}{text}.")
    inner = found
    only = read(found[0])
    assert isinstance(only, Node)
    if len(found) == 1 and only.name == "May":
        if only.get("or_else") or only.get("who") not in (None, Node("You")):
            raise Refused(text)
        does = only.get("then")
        assert isinstance(does, list)
        inner = [write(e) for e in does]
    elif may and "Choose(" not in found[0]:
        raise Refused(f"clause {text!r}")
    asked = witness(t, inner, text)
    # It is no longer unclear what "it" is: what was just done was done by them alone.
    state = deepcopy(t)
    more_ = then_do(t, when, then)
    if MADE in str(more_) and '"made"' not in str(inner):
        raise Refused("what was made")
    not_done = other(state, or_else)
    if or_else and len(t.targets) > len(state.targets):
        raise Refused("a target for only one of two")
    if asked:
        more_ = [f"If(cond: {asked}, then: {listing(more_)}{not_done})"]
    elif or_else and len(found) != 1:
        raise Refused(text)
    out = [*inner, *more_]
    if inner is found:
        return out
    return [f"May(then: {listing(out)}{not_done})"]


# ---- "This way" ----

DONE_TO = {"destroyed": "Destroy", "exiled": "Move", "sacrificed": "Sacrifice", "milled": "Mill",
           "returned": "Move", "discarded": "Discard"}  # fmt: skip


@rule(r"((?:[^.]+\. )*[^.]+)\. If (?:you )?(?:(an?|one or more|at least one) )?(.+?) (?:is|are|was|were) "
      r"(exiled|sacrificed|milled) this way, (.+)")  # fmt: skip
def this_way(t: Text, m: re.Match[str]) -> list[str]:
    """ "If a creature card was milled this way"."""
    if not m[2]:
        raise Refused(m[0])
    found = t.effects(m[1] + ".")
    at = [i for i, f in enumerate(found) if re.match(rf"{DONE_TO[m[4]]}\(", f)]
    if len(at) != 1 or m[4] == "exiled" and "to: Exile" not in found[at[0]]:
        raise Refused(f"what was {m[4]}")
    f = found[at[0]]
    if n := re.search(r', slot: "([^"]+)"\)$', f):
        slot = n[1]
    else:
        slot = named(t) if at[0] == len(found) - 1 else t.new_slot()
        found[at[0]] = f'{f[:-1]}, slot: "{slot}")'
    noun = m[3].removesuffix("s") if m[2] == "one or more" else m[3]
    card = noun.endswith("card")
    what = t.noun(noun.removesuffix(" card"), card=True) if card and noun != "card" else (
        [] if card else t.filters(noun))  # fmt: skip
    those = f'Those(Slot("{slot}"), {listing(what)})' if what else f'Slot("{slot}")'
    one_condition(m[5])
    then = t.effects(m[5].removesuffix(".") + ".")
    return [*found, f"If(cond: Compare(Count({those}), Ge, N(1)), then: {listing(then)})"]
