"""Costs that `parse.py` doesn't read by itself, and the lines about what a spell costs.

A cost of several parts is taken apart: "pay {W} and tap four untapped creatures you control with
flying". What is paid instead of a mana cost, and what a spell costs more or less, is a line of its
own.
"""

import re

from ..parse import (
    COUNTERS,
    MANA,
    NUM,
    Parser,
    Refused,
    Text,
    after_you,
    count,
    line_rule,
    listing,
    more,
    number,
)

HERE = "Battlefield"
Costs = tuple[list[str], str]

# ---- Single costs ----


@more("cost", r"Exert ~")
def exert(t: Text, m: re.Match[str]) -> Costs:
    return ["Exert"], HERE


@more("cost", r"Forage")
def forage(t: Text, m: re.Match[str]) -> Costs:
    return ["Forage"], HERE


@more("cost", rf"Collect evidence ({NUM})")
def evidence(t: Text, m: re.Match[str]) -> Costs:
    return [f"CollectEvidence({number(m[1])})"], HERE


@more("cost", rf"Blight ({NUM})")
def blight(t: Text, m: re.Match[str]) -> Costs:
    return [f"Blight({count(m[1]).removeprefix(', ')})"], HERE


@more("cost", rf"Behold ({NUM}) (.+)")
def behold(t: Text, m: re.Match[str]) -> Costs:
    if " and " in m[2]:
        raise Refused(m[0])
    return [f"Behold(what: {listing(t.filters(m[2]))}{count(m[1])})"], HERE


SOME = r"any number of|one or more"


def some(word: str) -> str:
    """ "Any number of", "one or more" of those that are chosen for a cost."""
    return f", count: OrMore(N({0 if word == 'any number of' else 1}))"


@more("cost", rf"(Sacrifice|Exile) ({SOME}) (.+)")
def pay_some(t: Text, m: re.Match[str]) -> Costs:
    """Permanents, or cards from a hand or a graveyard."""
    p = m[3].replace(" from your hand", " in your hand")
    if m[1] == "Exile" and not re.search(r" (?:in your hand|from your graveyard|you control)$", p):
        raise Refused(m[0])
    if m[1] == "Sacrifice" and " in your " in p:
        raise Refused(m[0])
    return [f"{m[1]}(what: {listing(t.filters(p))}{some(m[2])})"], HERE


@more("cost", rf"Tap (?:({SOME})|({NUM})) (other )?untapped (.+)")
def tap_several(t: Text, m: re.Match[str]) -> Costs:
    if "you control" not in m[4]:
        raise Refused(m[0])
    n = some(m[1]) if m[1] else count(m[2])
    other = ["Other"] if m[3] else []
    return [f"TapUntapped(what: {listing([*t.filters(m[4]), *other])}{n})"], HERE


@more("cost", r"Tap another untapped (.+)")
def tap_another(t: Text, m: re.Match[str]) -> Costs:
    if "you control" not in m[1]:
        raise Refused(m[0])
    return [f"TapUntapped(what: {listing([*t.filters(m[1]), 'Other'])})"], HERE


@more(
    "cost", r"Tap (?:an )?(?:untapped )?(?:enchanted|equipped) (?:creature|permanent|land|artifact)"
)
def tap_host(t: Text, m: re.Match[str]) -> Costs:
    return ["TapUntapped(what: [Among(Host(This))])"], HERE


@more("cost", r"(Sacrifice|Exile) all (.+ you control)")
def pay_all(t: Text, m: re.Match[str]) -> Costs:
    f = listing(t.filters(m[2]))
    return [f"{m[1]}(what: {f}, count: Count(All({f})))"], HERE


@more("cost", r"Sacrifice half the (.+ you control), rounded (up|down)")
def pay_half(t: Text, m: re.Match[str]) -> Costs:
    f = listing(t.filters(m[1]))
    up = ", up: true" if m[2] == "up" else ""
    return [f"Sacrifice(what: {f}, count: Half(of: Count(All({f})){up}))"], HERE


@more("cost", r"Reveal your hand")
def reveal_hand(t: Text, m: re.Match[str]) -> Costs:
    return ["Reveal(what: [In(Hand), OwnedBy(You)], count: HandSize(You))"], HERE


@more("cost", r"Reveal this card from your hand")
def reveal_this(t: Text, m: re.Match[str]) -> Costs:
    return ["Reveal(what: [In(Hand), This])"], "Hand"


@more("cost", r"Have an opponent gain (\d+) life")
def opponent_gains(t: Text, m: re.Match[str]) -> Costs:
    return [
        'ChooseOpponent("opponent")',
        f'GainLife(who: Slot("opponent"), amount: N({m[1]}))',
    ], HERE


@more("cost", r"Have each other player gain (\d+) life")
def others_gain(t: Text, m: re.Match[str]) -> Costs:
    others = "All([Player, Not(Among(You))])"
    return [f"GainLife(who: {others}, amount: N({m[1]}))"], HERE


@more("cost", r"Pay life equal to (.+)")
def life_equal(t: Text, m: re.Match[str]) -> Costs:
    return [f"Life({t.value(m[1])})"], HERE


@more("cost", rf"Exile ({NUM}|another) (.+) from (your hand|your graveyard)")
def exile_cards(t: Text, m: re.Match[str]) -> Costs:
    """With what is said of them after the word: "a blue card with mana value X"."""
    zone = "in your hand" if m[3] == "your hand" else "from your graveyard"
    what = t.filters(f"{m[2]} {zone}")
    if m[1] == "another":
        return [f"Exile(what: {listing([*what, 'Other'])})"], HERE
    return [f"Exile(what: {listing(what)}{count(m[1])})"], HERE


@more("cost", r"Discard another card")
def discard_another(t: Text, m: re.Match[str]) -> Costs:
    """It isn't the one that has been discarded, which is no longer there."""
    return ["Discard(what: [])"], HERE


@more("cost", rf"Remove ({NUM}) counters from (~|an? .+ you control)")
def remove_any_kind(t: Text, m: re.Match[str]) -> Costs:
    # They could be of different kinds, which the engine doesn't do.
    raise Refused(m[0])


@more("cost", rf"Remove all ({COUNTERS}) counters from ~")
def remove_all(t: Text, m: re.Match[str]) -> Costs:
    return [f'RemoveCounters(kinds: ["{m[1]}"], count: Counters("{m[1]}", This))'], HERE


@more(
    "cost",
    r"Put (a|two) cards? an opponent owns from exile into (?:that player's|its owner's|their owners?') graveyards?",
)
@more(
    "cost",
    r"Put (a|two) cards? (?:an opponent owns|your opponents own) from exile into (?:that player's|its owner's|their owners?') graveyards?",
)
def process(t: Text, m: re.Match[str]) -> Costs:
    return [f"PutInGraveyard(what: [In(Exile), OwnedBy(Opponents)]{count(m[1])})"], HERE


@more("cost", r"\[([+−-]?)(\d+|X)\]")
def loyalty(t: Text, m: re.Match[str]) -> Costs:
    """The way it is written in a quotation."""
    return t.cost((m[1] or "+") + m[2])


@more("cost", rf"Pay ({MANA}) for each (.+)")
def mana_for_each(t: Text, m: re.Match[str]) -> Costs:
    if "X" in m[1]:
        raise Refused(m[0])
    return [f'Repeat({t.each(m[2])}, [Mana("{m[1]}")])'], HERE


@more("cost", r"Pay (\d+) life for each (.+)")
def life_for_each(t: Text, m: re.Match[str]) -> Costs:
    each = t.each(m[2])
    return [f"Life({each if m[1] == '1' else f'Times({m[1]}, {each})'})"], HERE


@more("cost", rf"Exile ({NUM}|another) (.+) from a graveyard")
def exile_from_any(t: Text, m: re.Match[str]) -> Costs:
    """One card: of several, all would have to be from the same one."""
    if m[1] not in ("a", "an"):
        raise Refused(m[0])
    return [f"Exile(what: {listing(t.filters(m[2] + ' in a graveyard'))})"], HERE


@more("cost", r"Exile cards from your graveyard equal to (.+)")
def exile_as_many(t: Text, m: re.Match[str]) -> Costs:
    return [f"Exile(what: [In(Graveyard), OwnedBy(You)], count: {t.value(m[1])})"], HERE


@more("cost", rf"Sacrifice up to ({NUM}) (.+)")
def up_to(t: Text, m: re.Match[str]) -> Costs:
    return [f"Sacrifice(what: {listing(t.filters(m[2]))}{count(m[1])}, optional: true)"], HERE


@more(
    "cost",
    r"(Exile|Tap) any number of (untapped )?(.+?)( other than ~)? with total (mana value|power) (\d+) or greater",
)
def total(t: Text, m: re.Match[str]) -> Costs:
    if bool(m[2]) != (m[1] == "Tap") or ("you control" in m[3]) != bool(m[2]):
        raise Refused(m[0])
    what = [*t.filters(m[3]), *(["Other"] if m[4] else [])]
    stat = "Power" if m[5] == "power" else "ManaValue"
    verb = "TapUntapped" if m[2] else "Exile"
    return [f"{verb}(what: {listing(what)}, total: ({stat}, N({m[6]})))"], HERE


@more(
    "cost",
    rf"Put ({NUM}) cards? exiled with ~ into (?:its owner's graveyard|their owners' graveyards)",
)
def back_from_exile(t: Text, m: re.Match[str]) -> Costs:
    what = t.filters("card exiled with ~")
    return [f"PutInGraveyard(what: {listing(what)}{count(m[1])})"], HERE


# ---- Several costs ----


@more("cost", r"(.*?)Sacrifice (an? [^,]+), (an? [^,]+), and (an? [^,]+|~)")
def sacrifice_three(t: Text, m: re.Match[str]) -> Costs:
    """ "Sacrifice a red creature, a green creature, and a white creature"."""
    if any(re.search(r" (?:and|or) ", x) for x in m.groups()[1:]):
        raise Refused(m[0])
    parts = [m[1].removesuffix(", ")] if m[1] else []
    found: Costs = [], HERE
    for part in [*parts, *(f"Sacrifice {x}" for x in m.groups()[1:])]:
        found = together(found, t.cost(part), m[0])
    return found


@more("cost", r"(.+), \{T\} or (.+), \{T\}")
def either_with_tap(t: Text, m: re.Match[str]) -> Costs:
    if any("," in x for x in m.groups()):
        raise Refused(m[0])
    ways = [listing([*t.cost(x)[0], "Tap"]) for x in m.groups()]
    return [f"OneOf({listing(ways)})"], HERE


def together(one: Costs, other: Costs, text: str) -> Costs:
    zones = {z for z in (one[1], other[1]) if z != HERE}
    if len(zones) > 1:
        raise Refused(f"cost {text!r}")
    return [*one[0], *other[0]], zones.pop() if zones else HERE


@more("cost", r"(.+?), (?:and )?(.+)")
def comma(t: Text, m: re.Match[str]) -> Costs:
    """A part that only the rules here understand, among others."""
    if re.search(r", or ", m[0]):
        raise Refused(m[0])
    return together(t.cost(m[1]), t.cost(m[2][:1].upper() + m[2][1:]), m[0])


@more("cost", r"(.+), (.+), or (.+)")
def one_of_three(t: Text, m: re.Match[str]) -> Costs:
    return one_way(t, list(m.groups()))


@more(
    "cost", r"(.+?) or ((?:pay|discard|sacrifice|remove|reveal|exile|tap|return|blight|forage) ?.*)"
)
def either(t: Text, m: re.Match[str]) -> Costs:
    return one_way(t, list(m.groups()))


def one_way(t: Text, parts: list[str]) -> Costs:
    ways = []
    for part in parts:
        found, zone = t.cost(after_you(part))
        if zone != HERE or "count: X" in str(found):
            raise Refused(f"cost {part!r}")
        ways.append(listing(found))
    return [f"OneOf({listing(ways)})"], HERE


@more("cost", r".+ and .+")
def and_also(t: Text, m: re.Match[str]) -> Costs:
    """ "Pay 1 life and exile a blue card from your hand", "sacrifice ~ and a creature"."""
    text = m[0]
    if " or " in text:
        raise Refused(text)
    for at in re.finditer(" and ", text):
        one, other = text[: at.start()], text[at.end() :]
        verb = one.partition(" ")[0]
        for rest in (after_you(other), f"{verb} {other}"):
            state = Text(t.cards, it=t.it)
            try:
                found = together(state.cost(after_you(one)), state.cost(rest), text)
            except Refused:
                continue
            t.has_x |= state.has_x
            return found
    raise Refused(f"cost {text!r}")


# ---- What to pay instead of the mana cost ----


def paying(p: Parser, text: str, *, x: bool = False) -> list[str]:
    """A cost in words, of a spell."""
    found, zone = Text(p).cost(after_you(text))
    if zone != HERE or "Loyalty" in str(found):
        raise Refused(text)
    if re.search(r"\bX\b", str(found)) and not x:
        raise Refused("X means nothing")
    return found


def only_if(p: Parser, *conditions: str | None) -> str:
    said = [c for c in conditions if c]
    if len(said) > 1:
        raise Refused(f"conditions {said}")
    return f", only_if: {Text(p, it='This').condition(said[0])}" if said else ""


@line_rule(
    r"(?:If ([^,]+), )?(?:you|You) may (?:cast this spell without paying its mana cost|"
    r"(.+) rather than pay this spell's mana cost)(?: if ([^,.]+))?\."
)
@line_rule(r"(?:If ([^,]+), )?[Rr]ather than pay this spell's mana cost, you may (.+?)()\.")
def instead_of_mana(p: Parser, m: re.Match[str]) -> list[str]:
    cost = paying(p, m[2], x=p.card_x) if m[2] else []
    name = ""
    if (
        m[2]
        and (paid := re.fullmatch(rf"pay ({MANA})", m[2]))
        and f"{paid[1]} cost was paid" in p.about
    ):
        name = f', name: "{paid[1]}"'
    return [f"AlternativeCost(cost: {listing(cost)}{name}{only_if(p, m[1], m[3])})"]


@more("condition", rf"the ({MANA}) cost was(n't)? paid")
def paid_this(t: Text, m: re.Match[str]) -> str:
    return f'Not(Paid("{m[1]}"))' if m[2] else f'Paid("{m[1]}")'


# ---- When it can be cast ----


@line_rule(r"You may cast this spell as though it had flash if (.+)\.")
@line_rule(r"(?:If|As long as) (.+), you may cast this spell as though it had flash\.")
def flash_if(p: Parser, m: re.Match[str]) -> list[str]:
    if n := re.fullmatch(r"you (.+) (?:more to cast it|as an additional cost to cast it)", m[1]):
        cost = paying(p, n[1])
        return [f"AsThoughFlash(of: This, cost: {listing(cost)})"]
    cond = Text(p, it="This", has_x=p.card_x).condition(m[1])
    return [f"AsThoughFlash(of: This, only_if: {cond})"]


@line_rule(
    r"You may cast this spell as though it had flash by (.+) in addition to paying its other costs\."
)
def flash_by(p: Parser, m: re.Match[str]) -> list[str]:
    said = re.sub(r"^(\w+?)(?:p)?ing\b", r"\1", m[1])
    return [f"AsThoughFlash(of: This, cost: {listing(paying(p, said))})"]
