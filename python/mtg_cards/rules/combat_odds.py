"""Damage and prevention said in rarer words: divided shields, who was dealt how much this turn, and
what is so of the source of what was prevented. [CR 115.7, 120, 608.2i, 615]"""

from __future__ import annotations

import re

from ..parse import (
    AFTER_EVENT,
    NUM,
    TIMES,
    Refused,
    Text,
    all_of,
    listing,
    more,
    one_of,
    rule,
)
from .combat import QUANTITY, aim, quantity
from .combat_prevent import PREVENTED, chosen_color
from .triggers import n_of

TIMES.setdefault("before the combat damage step", "Combat(before: Some(CombatDamage))")

# ---- Shields ----


@rule(
    rf"prevent the next ({NUM}) damage that would be dealt this turn to any number of targets, "
    r"divided as you choose(?:, where X is ([^.\"]+))?"
)
def shields(t: Text, m: re.Match[str]) -> list[str]:
    """Each of them has a shield of its own. [CR 601.2d, 615.7]"""
    if t.targets or (m[1] == "X") != bool(m[2]):
        raise Refused(m[0])
    n = t.value(m[2]) if m[2] else t.amount(m[1])
    ref = aim(t, "any number of targets", divide=n)
    return [
        f'Rules(each: {ref}, rules: [Replace(would: Damage(to: [Among(Slot("it"))]), '
        "next: Damage(Divided), does: [Prevent(None)])])"
    ]


@rule(
    rf"prevent the next ({NUM}) damage that would be dealt to each creature and each player this turn"
)
def one_for_all(t: Text, m: re.Match[str]) -> list[str]:
    return shield_each("Each([All([Type(Creature)]), Players])", t.amount(m[1]))


@rule(
    rf"prevent the next ({NUM}) damage that would be dealt to target creature and each other creature that shares a "
    r"color with it this turn"
)
def radiant(t: Text, m: re.Match[str]) -> list[str]:
    ref = aim(t, "target creature")
    others = f"All([Type(Creature), SharesColor({ref}), Not(Among({ref}))])"
    return shield_each(f"Each([{ref}, {others}])", t.amount(m[1]))


def shield_each(what: str, n: str) -> list[str]:
    return [
        f'Rules(each: {what}, rules: [Replace(would: Damage(to: [Among(Slot("it"))]), next: Damage({n}), '
        "does: [Prevent(None)])])"
    ]


@rule(
    r"prevent all damage that would be dealt to you and planeswalkers you control this turn by sources you don't "
    r"control\. If damage from a creature source is prevented this way, ~ deals that much damage to that creature\. "
    r"If damage from a noncreature source is prevented this way, ~ deals that much damage to the source's controller"
)
def back_at_them(t: Text, m: re.Match[str]) -> list[str]:
    who = "OneOf([Among(You), Among(All([Type(Planeswalker), ControlledBy(You)]))])"
    hurt = [
        f"Damage(to: {to}, amount: {PREVENTED})" for to in ("Triggering", "Controller(Triggering)")
    ]
    back = f"If(cond: Is(Triggering, [Type(Creature)]), then: [{hurt[0]}], or_else: [{hurt[1]}])"
    return [
        f"Rules(rules: [Replace(would: Damage(by: [Not(ControlledBy(You))], to: [{who}]), "
        f"does: [Prevent(None), Also([{back}])])])"
    ]


# ---- Who was dealt how much this turn ----


@more(
    "value",
    r"the number of opponents (?:who|that) (?:were|have been) dealt (combat )?damage this turn",
)
def hurt_opponents(t: Text, m: re.Match[str]) -> str:
    return f"Count(All([Opponent, {was_dealt(bool(m[1]))}]))"


def was_dealt(combat: bool, by: str = "[]") -> str:
    only = ", combat_only: true" if combat else ""
    return f"Happened(when: Damage(source: {by}{only}), to: Player)"


@more(
    "condition",
    rf"(an opponent|a player|you) (?:was|were|has been|have been) dealt ({NUM}) or more (combat )?damage this turn",
)
def one_was_hurt(t: Text, m: re.Match[str]) -> str:
    """All that was dealt to one of them, not to all of them together."""
    only = ", combat_only: true" if m[3] else ""
    n = f"N({n_of(m[2])})"
    if m[1] == "you":
        return f"Compare(HowMuch(when: Damage(source: [], to: [Among(You)]{only})), Ge, {n})"
    who = "Opponents" if "opp" in m[1] else "Players"
    each = f'HowMuch(when: Damage(source: [], to: [Among(Slot("it"))]{only}))'
    return f"Compare(Most(of: {who}, each: {each}), Ge, {n})"


@more("condition", rf"(an opponent|a player) (?:lost|has lost) ({NUM}) or more life this turn")
def one_lost(t: Text, m: re.Match[str]) -> str:
    who = "Opponents" if "opp" in m[1] else "Players"
    return f'Compare(Most(of: {who}, each: LifeLost(Slot("it"))), Ge, N({n_of(m[2])}))'


@more("condition", rf"({NUM}) or more damage was dealt to (it|~) this turn")
def it_was_hurt(t: Text, m: re.Match[str]) -> str:
    ref = "This" if m[2] == "~" else t.thing("it")
    if ref != "This":
        raise Refused(m[0])
    return f"Compare(HowMuch(when: Damage(source: [], to: [This])), Ge, N({n_of(m[1])}))"


@more("filters", r"(.+?) whose controller was dealt (combat )?damage by ~ this turn")
def of_the_hurt(t: Text, m: re.Match[str]) -> list[str]:
    who = f"All([Player, {was_dealt(bool(m[2]), '[This]')}])"
    return [*t.filters(m[1]), f"ControlledBy({who})"]


@rule(r"target (player|opponent) dealt (combat )?damage by ~ this turn ([^.,\"]+)")
def one_it_hurt(t: Text, m: re.Match[str]) -> list[str]:
    if t.targets:
        raise Refused(m[0])
    who = m[1].title()
    found = t.clause(f"target {m[1]} {m[3]}")
    if t.targets != [f"(what: [{who}])"]:
        raise Refused(m[0])
    t.targets[0] = f"(what: [{who}, {was_dealt(bool(m[2]), '[This]')}])"
    return found


# ---- Which ones ----

STATE = {
    "renowned": "Renowned",
    "monstrous": "Monstrous",
    "suspected": "Suspected",
    "saddled": "Saddled",
}


@more("filters", rf"({'|'.join(STATE)}) (.+)")
def in_that_state(t: Text, m: re.Match[str]) -> list[str]:
    return [*t.filters(m[2]), f"Designated({STATE[m[1]]})"]


@more("filters", r"(.+?) with power greater than its base power")
@more("filters", r"(.+?) each with power greater than its base power")
def stronger_now(t: Text, m: re.Match[str]) -> list[str]:
    return [*t.filters(m[1]), "Pumped"]


@more("filters", r"source of the chosen color")
def source_chosen(t: Text, m: re.Match[str]) -> list[str]:
    return [chosen_color(t)]


@more("filters", r"source you control other than ~")
def another_source(t: Text, m: re.Match[str]) -> list[str]:
    return ["ControlledBy(You)", "Other"]


@more("filters", r"outlaws(?: (you control|your opponents control))?")
def outlaws(t: Text, m: re.Match[str]) -> list[str]:
    whose = t.filters(f"permanent {m[1]}") if m[1] else []
    return ["Outlaw", *whose]


@more("filters", r"(.+?) (?:that has been|that's been) dealt damage this turn")
def hurt_by_now(t: Text, m: re.Match[str]) -> list[str]:
    return [*t.filters(m[1]), "Happened(when: Damage(source: []), to: Other)"]


@more("thing", r"(?:all|each) ([^.,\"]+?) attached to (target [^.,\"]+)")
def on_the_target(t: Text, m: re.Match[str]) -> str:
    what = t.filters(m[1])
    ref = aim(t, m[2])
    if t.players[-1]:
        raise Refused(m[0])
    return f"All({listing([*what, f'AttachedTo([Among({ref})])'])})"


def that_kind(t: Text, event: str, effect: str) -> None:
    """ "Whenever this creature becomes blocked by a Wall, destroy that Wall"."""
    m = re.fullmatch(
        r"~ (?:blocks|becomes blocked by|blocks or becomes blocked by) an? ([A-Z][a-z]+)", event
    )
    if m and not t.together:
        t.known_as.setdefault(f"that {m[1]}", "TriggeringOther")


AFTER_EVENT.append(that_kind)


# ---- What deals it, and to whom ----


@rule(rf"~ deals ({QUANTITY}) damage to that player or a planeswalker that player controls")
def one_or_the_other(t: Text, m: re.Match[str]) -> list[str]:
    """It is chosen as this is done, without a target. [CR 608.2d]"""
    who = t.player("that player")
    slot = t.new_slot()
    n = quantity(t, m[1])
    of = f"OneOf([Among({who}), AllOf([Type(Planeswalker), ControlledBy({who})])])"
    return [f'Choose(from: [{of}], slot: "{slot}")', f'Damage(to: Slot("{slot}"), amount: {n})']


@rule(
    r"(it|that creature) deals (that much damage|damage equal to its power) to each other creature"
    r"( and each (?:player|opponent))?"
)
def all_the_others(t: Text, m: re.Match[str]) -> list[str]:
    source = t.thing(m[1])
    if source == "This" and t.it != "This" or source.startswith(("All(", "Each(")):
        raise Refused(m[0])
    if m[2].startswith("that"):
        if not t.much:
            raise Refused(m[0])
        n = t.much
    else:
        n = f"Power({source})"
    to = f"All([Type(Creature), Not(Among({source}))])"
    if m[3]:
        to = f"Each([{to}, {'Players' if m[3].endswith('player') else 'Opponents'}])"
    return [f"Damage(source: {source}, to: {to}, amount: {n})"]


@rule(r"that (artifact|creature) deals damage equal to its (mana value|power) to ~")
def strikes_back(t: Text, m: re.Match[str]) -> list[str]:
    """As it was when it was last there. [CR 608.2h]"""
    ref = f"Target({len(t.targets) - 1})"
    if len(t.targets) != 1 or t.players[0] or f"Type({m[1].title()})" not in t.targets[0]:
        raise Refused(m[0])
    size = "Power" if m[2] == "power" else "ManaValue"
    return [f"Damage(source: {ref}, to: This, amount: {size}({ref}))"]


@rule(
    rf"~ deals ({QUANTITY}) damage to (target [^.,\"]+?|any target)\. (?:~|It) deals ({QUANTITY}|X plus \d+) damage instead "
    r"if that target is (an? [a-z]+(?: or [a-z]+)?|[a-z]+(?: and/or [a-z]+)?)"
)
def more_for_these(t: Text, m: re.Match[str]) -> list[str]:
    if t.targets:
        raise Refused(m[0])
    ref = aim(t, m[2])
    if "max" in t.targets[0]:
        raise Refused(m[0])
    words = re.sub(r"^an? ", "", m[4]).split(" and/or " if "and/or" in m[4] else " or ")
    kinds = [t.adjective(w) or all_of(t.noun(w)) for w in words]
    like = one_of([str(k) for k in kinds])
    if plus := re.fullmatch(r"X plus (\d+)", m[3]):
        n = f"Sum([{quantity(t, 'X')}, N({plus[1]})])"
    else:
        n = quantity(t, m[3])
    usual, better = (f"Damage(to: {ref}, amount: {x})" for x in (quantity(t, m[1]), n))
    return [f"If(cond: Is({ref}, [{like}]), then: [{better}], or_else: [{usual}])"]


@rule(
    rf"~ deals ({NUM}) damage to (any target|target creature), ({NUM}) damage to another target( creature)?, and "
    rf"({NUM}) damage to a third target( creature)?"
)
def three_of_them(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 115.3]"""
    kind = " creature" if "creature" in m[2] else ""
    if t.targets or (m[4] or "") != kind or (m[6] or "") != kind:
        raise Refused(m[0])
    first = aim(t, m[2])
    second = aim(t, "another target creature" if kind else "another target")
    what = "Type(Creature)" if kind else "AnyTarget"
    t.targets.append(f"(what: [{what}, Not(Among(Each([{first}, {second}])))])")
    t.players.append(not kind)
    return [
        f"Damage(to: Target({i}), amount: {t.amount(n)})" for i, n in enumerate((m[1], m[3], m[5]))
    ]


@rule(
    rf"~ deals ({NUM}) damage to the creature with the (least|greatest) (power|toughness)\. If two or more creatures "
    r"are tied for (?:least|greatest) (?:power|toughness), you choose one of them"
)
def at_the_least(t: Text, m: re.Match[str]) -> list[str]:
    what = t.filters(f"creature with the {m[2]} {m[3]} among creatures on the battlefield")
    slot = t.new_slot()
    return [
        f'Choose(from: {listing(what)}, slot: "{slot}")',
        f'Damage(to: Slot("{slot}"), amount: {t.amount(m[1])})',
    ]


# ---- The player who was chosen as it entered ----


@more("event", r"the beginning of the chosen player's (upkeep|end step|draw step)")
def their_step(t: Text, m: re.Match[str]) -> str:
    who = t.player("the chosen player")
    t.that_player = "TriggeringPlayer"
    step = {"upkeep": "Upkeep", "end step": "End", "draw step": "Draw"}[m[1]]
    return f"Step(step: {step}, whose: {who})"
