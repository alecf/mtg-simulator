"""Cards with two faces and others whose words need to know what mana came from, what a spell targets, what
was done as an additional cost, or who controls something for a while."""

from __future__ import annotations

import re

from ..parse import Parser, Refused, Text, listing, more, rule
from .library import first_rule


@more("event", r"you cast (an? .+? spell) using mana produced by ~")
def with_its_mana(t: Text, m: re.Match[str]) -> str:
    """Any amount of it. [CR 106.3]"""
    event = t.event(f"you cast {m[1]}")
    t.provided.append("Compare(SpentFrom(of: Triggering, from: [This]), Ge, N(1))")
    return event


@rule(r"~ deals damage equal to the excess to any target other than that permanent")
def onto_another(t: Text, m: re.Match[str]) -> list[str]:
    if t.much != "TriggeringAmount" or not str(t.when).startswith("Excess("):
        raise Refused(m[0])
    t.targets.append("(what: [AnyTarget, Not(Among(Triggering))])")
    t.players.append(False)
    return [f"Damage(to: Target({len(t.targets) - 1}), amount: TriggeringAmount)"]


@first_rule(
    r"you may have that player gain control of ~ until end of turn\. If you do, untap ~, goad it, and it can't "
    r"be sacrificed this turn\. If you don't, convert it"
)
def lent(t: Text, m: re.Match[str]) -> list[str]:
    if t.that_player != "TriggeringPlayer":
        raise Refused(m[0])
    then = [
        "Lasting(what: This, does: [Control(TriggeringPlayer)])",
        "Untap(This)",
        "Lasting(what: This, does: [Goaded], until: NextTurn(You))",
        "Rules(rules: [Cant(what: BeSacrificed([Among(This)]))])",
    ]
    return [f"May(then: {listing(then)}, or_else: [Transform(This)])"]


@rule(
    r"reveal up to (\w+) nonland cards from your hand\. For each of those cards that has the same mana value as "
    r"another card revealed this way, (create a Treasure token)"
)
def pairs_of_a_kind(t: Text, m: re.Match[str]) -> list[str]:
    """Three alike are three such cards."""
    from ..parse import number

    [make] = t.effects(m[2] + ".")
    other = 'Those(Slot("it"), [Not(Among(Slot("each"))), ManaValue(Eq, ManaValue(Slot("each")))])'
    return [
        f"Choose(from: [In(Hand), OwnedBy(You), Not(Type(Land))], min: N(0), max: {number(m[1])}, "
        'slot: "it")',
        'Reveal(what: Slot("it"))',
        f'ForEach(what: Slot("it"), slot: "each", do: [If(cond: Compare(Count({other}), Ge, N(1)), '
        f"then: [{make}])])",
    ]


@rule(r"put that many \+1/\+1 counters on ~")
def so_many(t: Text, m: re.Match[str]) -> list[str]:
    """As many as it targets of those that it has to target."""
    aimed = re.fullmatch(r"Casts\(who: You, what: \[Targets\(\[(.+)\]\)\]\)", str(t.when))
    if not aimed or "one or more" not in t.cards.about:
        raise Refused(m[0])
    return [
        f'PutCounters(kind: "+1/+1", count: Count(Those(TargetsOf(Triggering), [{aimed[1]}])), on: This)'
    ]


@first_rule(
    r'choose a creature type\. You get an emblem with "(Creatures you control of the chosen type [^"]+)"'
)
def emblem_of_that_type(t: Text, m: re.Match[str]) -> list[str]:
    """What was chosen is settled for good. [CR 114.4, 607.2d]"""
    found = t.cards.inner(re.sub(r" of the chosen type", "", m[1]))
    if len(found) != 1 or "[Type(Creature), ControlledBy(You)]" not in found[0]:
        raise Refused(m[0])
    given = found[0].replace("ControlledBy(You)]", 'ControlledBy(You), Chosen("type")]', 1)
    return [
        'ChooseWord(from: Any(CreatureType), slot: "type")',
        'Link("type")',
        f"Emblem(abilities: [{given}])",
    ]


@rule(
    r"(up to one other target permanent you control) becomes a copy of that spell until end of turn"
)
def copies_the_spell(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 707.2]"""
    if not str(t.when).startswith("Casts("):
        raise Refused(m[0])
    return [f"BecomeCopy(what: {t.target(m[1])}, of: Triggering, until: EndOfTurn)"]


@rule(r"transform (up to one other target double-faced [^.,]+)")
def turns_another(t: Text, m: re.Match[str]) -> list[str]:
    return [f"Transform({t.target(m[1])})"]


@more("static", r"(Other nontoken) (artifact creatures) and (Vehicles) (you control have .+)")
def both_kinds(p: Parser, m: re.Match[str]) -> list[str]:
    """What is before them is said of both."""
    each = [p.inner(f"{m[1]} {kind} {m[4]}") for kind in (m[2], m[3])]
    what = [
        re.match(r"Static\(what: \[(.+?)\], does: ", e[0]) if len(e) == 1 else None for e in each
    ]
    if not what[0] or not what[1]:
        raise Refused(m[0])
    rests = {e[0][w.end() :] for e, w in zip(each, what, strict=True) if w}
    if len(rests) != 1:
        raise Refused(m[0])
    # Something that is both has it once.
    return [
        f"Static(what: [OneOf([AllOf([{what[0][1]}]), AllOf([{what[1][1]}])])], does: {rests.pop()}"
    ]
