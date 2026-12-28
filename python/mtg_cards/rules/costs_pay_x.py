"""What may be paid while something resolves, with an X that is said or that is limited."""

from __future__ import annotations

import re

from ..parse import Parser, Refused, Text, count, line_rule, listing, more, rule
from .costs import HERE, Costs

KIND_OF = r"(?:[+-]\d/[+-]\d|[a-z]+)"

#: X in what was read, not in a mana cost.
X = re.compile(r"\bX\b(?![^\"]*\"(?:[^\"]*\"[^\"]*\")*[^\"]*$)")


def with_x(t: Text, text: str) -> list[str]:
    """What is done with the X that was paid."""
    before, t.has_x, used = t.has_x, True, t.used_x
    found = t.effects(text)
    t.has_x, t.used_x = before, used
    if not X.search(str(found)):
        raise Refused("what X is for")
    return found


@rule(r"you may pay (\{X\}|X life), where X is ([^.]+)\. If you do, ([^.]+)")
def pay_so_much(t: Text, m: re.Match[str]) -> list[str]:
    """What was found out for the cost is the same X afterwards. [CR 107.3i]"""
    if "{X}" in m[3] or t.has_x:
        raise Refused(m[0])
    if n := re.fullmatch(r"less than or equal to (.+)", m[2]):
        return pay_up_to(t, m[1], n[1], m[3])
    much = t.value(m[2])
    slot = t.new_slot()
    does = listing(with_x(t, m[3] + "."))
    if re.search(r"\b(?:Delayed|Emblem)\(", does):
        raise Refused("X later on")  # The number isn't taken along.
    then = X.sub(lambda _: f'Stored("{slot}")', does)
    cost = f'Life(Stored("{slot}"))' if m[1] == "X life" else f'Generic(Stored("{slot}"))'
    return [f'Remember(slot: "{slot}", value: {much})', f"MayPay(cost: [{cost}], then: {then})"]


@rule(r"you may pay (\{X\}|X life)\. If you do, ([^.]+)\. X can't be greater than ([^.]+)")
def pay_at_most(t: Text, m: re.Match[str]) -> list[str]:
    return pay_up_to(t, m[1], m[3], m[2])


def pay_up_to(t: Text, cost: str, most: str, then: str) -> list[str]:
    if "{X}" in then or t.has_x or "target" in then:
        raise Refused("what X is")
    much = t.value(most)
    paid = "Life(X)" if cost == "X life" else 'Mana("{X}")'
    does = listing(with_x(t, then + "."))
    return [f"MayPay(cost: [{paid}], choose_x: true, max_x: {much}, then: {does})"]


# ---- Single costs that name several things ----


@more("cost", rf"Remove (an? {KIND_OF}|a) counter from ((?:another|an?) .+ you control)")
def remove_one(t: Text, m: re.Match[str]) -> Costs:
    """One counter, from one of these."""
    if " or a " in m[0] or "suspended" in m[2]:
        raise Refused(m[0])
    kinds = "" if m[1] == "a" else f'kinds: ["{m[1].partition(" ")[2]}"], '
    return [f"RemoveCounters({kinds}from: {listing(one_of(t, m[2]))})"], HERE


def one_of(t: Text, p: str) -> list[str]:
    """ "Another creature you control", "an artifact, creature, or land you control"."""
    p = re.sub(r"^an? ", "", p)
    if p.startswith("another "):
        return [*t.filters(p.removeprefix("another ")), "Other"]
    return t.filters(p)


@more("cost", r"Sacrifice an? (\w+), (\w+), or (\w+)")
def sacrifice_one_of_three(t: Text, m: re.Match[str]) -> Costs:
    found = [t.filters(x) for x in m.groups()]
    if any(len(f) != 1 for f in found):
        raise Refused(m[0])
    return [f"Sacrifice(what: [OneOf({listing(f for [f] in found)})])"], HERE


@more("cost", r"Sacrifice another (\w+) or an? (\w+)( token)?")
def sacrifice_another_or(t: Text, m: re.Match[str]) -> Costs:
    [one], [other] = t.filters(m[1]), t.filters(m[2])
    other = f"AllOf([{other}, Token])" if m[3] else other
    return [f"Sacrifice(what: [OneOf([AllOf([{one}, Other]), {other}])])"], HERE


@more("cost", r"Discard an? (\w+) card or (\w+) card")
def discard_either(t: Text, m: re.Match[str]) -> Costs:
    [one], [other] = t.noun(m[1], card=True), t.noun(m[2], card=True)
    return [f"Discard(what: [OneOf([{one}, {other}])])"], HERE


# ---- Mana ----


@rule(r"choose a color of a permanent you control\. Add one mana of that color")
def color_of_one(t: Text, m: re.Match[str]) -> list[str]:
    """None is made if they are all colorless. [CR 106.5]"""
    return ["AddManaOf(choices: ColorsOf(All([ControlledBy(You)])))"]


# ---- Like a spell that was cast ----


@more("thing", r"that spell")
def that_was_cast(t: Text, m: re.Match[str] | None = None) -> str:
    """What the ability triggered on, as long as no other spell was mentioned."""
    if not t.when.startswith("Casts(") or t.targets:
        raise Refused("that spell")
    return "Triggering"


@more("filters", r"(.+?) with the same name as that spell((?: (?:in|from) .+)?)")
def named_like_it(t: Text, m: re.Match[str], zone: str | None) -> list[str]:
    that_was_cast(t)
    if m[1] == "cards in all graveyards":
        return ["In(Graveyard)", "NameOf(Triggering)"]
    return [*t.filters(m[1] + m[2], zone), "NameOf(Triggering)"]


@more("value", r"the total life lost by all players this turn")
def everyones_losses(t: Text, m: re.Match[str]) -> str:
    return "LifeLost(Players)"


@more("cost", r"Put (an?|two|three) (\+\d/\+\d|-\d/-\d) counters? on an? (.+)")
def counters_on(t: Text, m: re.Match[str]) -> Costs:
    """Only on what the player who pays controls: the engine looks for nothing else."""
    if " or " in m[3] or "opponent" in m[3]:
        raise Refused(m[0])
    on = listing(t.filters(m[3]))
    return [f'PutCounters(kind: "{m[2]}"{count(m[1])}, on: (what: {on}))'], HERE


@line_rule(r"(Equipped creature [^.\"]+? ([a-z]+)) X, where X is its power\.")
def as_much_as_its_power(p: Parser, m: re.Match[str]) -> list[str]:
    """Mobilize and the like, of the creature that has it."""
    p.keywords(f"{m[2].capitalize()} 7")
    found = listing(p.static(f"{m[1]} 7."))
    if found.count("n: N(7)") != 1 or "Gain([" not in found:
        raise Refused(m[0])
    return [found[1:-1].replace("n: N(7)", "n: Power(This)")]


@rule(r"add one mana of any color for each ([^.]+)")
def any_color_for_each(t: Text, m: re.Match[str]) -> list[str]:
    """Each of them can be of another color."""
    return [f"AddManaOf(choices: AnyColor, count: {t.each(m[1])})"]


# ---- Any amount ----


def pay_any(t: Text, what: str) -> list[str]:
    """To pay nothing is the same as not to pay, so that is what it is from the start."""
    if t.has_x or t.targets or "paid" in t.notes:
        raise Refused("another X")
    t.notes["paid"] = "paid"
    cost = "Life(X)" if what == "life" else 'Mana("{X}")'
    return [
        'Remember(slot: "paid", value: N(0))',
        f'MayPay(cost: [{cost}], choose_x: true, then: [Remember(slot: "paid", value: X)])',
    ]


@rule(r"you may pay any amount of (life|mana)\. If you do, ([^.]+)")
def if_any_was_paid(t: Text, m: re.Match[str]) -> list[str]:
    out = pay_any(t, m[1])
    t.much = 'Stored("paid")'
    return [*out, f"If(cond: Compare({t.much}, Ge, N(1)), then: {listing(t.effects(m[2] + '.'))})"]


@rule(r"pay any amount of (life|mana)(?:, then |\. )(.+)")
def any_was_paid(t: Text, m: re.Match[str]) -> list[str]:
    out = pay_any(t, m[1])
    if not re.search(r"\bthat (?:many|much)\b", m[2]) or "this way" in m[2]:
        raise Refused("what it was paid for")
    t.much = 'Stored("paid")'
    return [*out, *t.effects(m[2].removesuffix(".") + ".")]
