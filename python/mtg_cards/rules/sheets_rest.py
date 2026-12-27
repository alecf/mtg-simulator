"""More wordings of what is left: cards that come back from the graveyard by themselves, damage that
is counted for each player, and hands from which nothing may be chosen."""

from __future__ import annotations

import re

from mtg_cards.parse import (
    COUNTERS,
    NAMED_LATER,
    NUM,
    Parser,
    Refused,
    Text,
    line_rule,
    number,
    rule,
)

from .for_a_time import RULES
from .library import first_rule
from .sheets_seldom import of_agenda

#: What an effect can allow for a time, about whatever is there by then.
RULES |= {"MayPlayFrom", "Shows"}

# ---- "Return this card from your graveyard to the battlefield ..." ----

LIMITS = r"(?: (?:Activate only|This ability costs) [^\"]+)?"


@line_rule(
    r"([^\".]+): (?:Return|Put) this card from your graveyard (?:to|onto) the battlefield"
    r"( tapped and attacking| tapped| transformed)?"
    rf"(?: with (an?|{NUM}) ({COUNTERS}) counters? on (?:it|~))?( attached to target [^.\"]+)?"
    rf"((?:\. You [^.\"]+|, then [a-z][^.\"]+)?)\.({LIMITS})"
)
def comes_back(p: Parser, m: re.Match[str]) -> list[str]:
    """What it is besides being put there, which `activated` doesn't know."""
    plain = f"{m[1]}: Return this card from your graveyard to the battlefield.{m[7]}"
    [found] = p.activated(plain)
    move = "effects: [Move(what: This, to: Battlefield)]"
    if found.count(move) != 1:
        raise Refused(m[0])
    how, first = "", ""
    if m[2]:
        how += ", transformed: true" if "transformed" in m[2] else ", tapped: true"
        how += ", combat: Attacking()" if "attacking" in m[2] else ""
    if m[4]:
        n = "N(1)" if m[3] in ("a", "an") else number(m[3])
        how += f', counters: [("{m[4]}", {n})]'
    t = Text(p)
    if m[5]:
        how += f", attached: {t.thing(m[5].removeprefix(' attached to '))}"
        first = f"targets: [{', '.join(t.targets)}], "
    rest: list[str] = []
    if m[6]:
        said = re.sub(r"^(?:\. |, then )", "", m[6])
        if re.search(r"~|\b(?:it|its|that|them|target|X|when|if)\b", said, re.I):
            raise Refused(said)
        rest = t.effects(said + ".")
    after = "".join(f", {e}" for e in rest)
    return [found.replace(move, f"{first}effects: [Move(what: This, to: Battlefield{how}){after}]")]


# ---- Counted for each of them ----


@rule(r"(~|it) deals damage to each (player|opponent) equal to ((?:twice )?.+?)")
def by_each_count(t: Text, m: re.Match[str]) -> list[str]:
    value = m[3]
    if m[1] == "it" and t.it != "This" or t.targets:
        raise Refused(m[0])
    value = re.sub(
        r"\bthat (?:player|opponent) controls\b|\bthey control\b", "that player controls", value
    )
    value = value.replace("that opponent's", "that player's").replace("their ", "that player's ")
    if "that player" not in value:
        raise Refused(m[0])  # The same for all of them.
    slot = t.new_slot()
    u = Text(t.cards, that_player=f'Slot("{slot}")', it=t.it, slots=t.slots, spell=t.spell)
    amount = u.value(value)
    if u.targets or f'Slot("{slot}")' not in amount:
        raise Refused(m[0])
    t.slots = u.slots
    who = "Players" if m[2] == "player" else "Opponents"
    return [
        f'ForEach(what: {who}, slot: "{slot}", do: [Damage(to: Slot("{slot}"), amount: {amount})])'
    ]


# ---- A hand from which something may be chosen ----


@rule(
    r"(target (?:opponent|player) reveals their hand)\. You may choose (an? [^.]*?card) from it\. "
    r"If you do, (?:that player discards|they discard) (?:that card|it)\. "
    r"(?:If you don't|Otherwise), ([^.\"]+)"
)
def or_choose_none(t: Text, m: re.Match[str]) -> list[str]:
    found = t.effects(f"{m[1]}. You choose {m[2]} from it. That player discards that card.")
    if len(found) != 3 or not found[1].startswith("Choose(from: ") or "min:" in found[1]:
        raise Refused(m[0])
    slot = re.search(r'slot: "([^"]+)"', found[1])
    if not slot:
        raise Refused(m[0])
    other = t.clause(m[3])
    return [
        found[0],
        found[1].replace(', slot: "', ', min: N(0), slot: "'),
        found[2],
        f'If(cond: Compare(Count(Slot("{slot[1]}")), Eq, N(0)), then: [{", ".join(other)}])',
    ]


# ---- "... this turn, ... instead" ----


@rule(r"if ((?:an?|one or more) [^.,\"]+? would [^.,\"]+?) this turn, ([^.,\"]+ instead)")
def instead_this_turn(t: Text, m: re.Match[str]) -> list[str]:
    """What a permanent could say as well, but only for this turn."""
    does = re.sub(r"\bthat card\b", "it", m[2])
    return t.clause(f"until end of turn, if {m[1]}, {does}")


# ---- Conspiracies that find what they name ----


@rule(
    r"you may search your library for (any number of cards with that name|a creature card with the other chosen name), "
    r"reveal (?:them|it), put (?:them|it) into your hand, then shuffle"
)
def of_these_names(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 702.106]"""
    if m[1].startswith("any"):
        if 'Chosen("name")' not in t.when:
            raise Refused(m[0])
        # What entered has the name, whatever it was.
        ways = [f"Search(what: [{of_agenda(t)}], max: N(999), reveal: true, slot: {{}})"]
    elif f"OneOf([{of_agenda(t)}, {of_agenda(t, 'other name')}])" in t.when:
        ways = [
            f"Search(what: [Type(Creature), {of_agenda(t, w)}], reveal: true, slot: {{}})"
            for w in ("other name", "name")
        ]
    else:
        raise Refused(m[0])
    slot = f'"{t.new_slot()}"'
    if len(ways) == 1:
        found = ways[0].format(slot)
    else:
        one, other = (w.format(slot) for w in ways)
        found = f"If(cond: Is(Triggering, [{of_agenda(t)}]), then: [{one}], or_else: [{other}])"
    return [f"May(then: [{found}, Move(what: Slot({slot}), to: Hand), Shuffle()])"]


# ---- "Return target creature card to the battlefield. ... equal to that creature's toughness" ----


def size_there(found: list[str], later: list[str]) -> list[str]:
    """What it has on the battlefield, which other things change, isn't what the card had."""
    m = found and re.fullmatch(r"(Move\(what: (Target\(\d+\)), to: Battlefield[^\"]*)\)", found[-1])
    if not m:
        return found
    size = re.compile(rf"\b(Power|Toughness)\({re.escape(m[2])}\)")
    if not size.search(str(later)):
        return found
    later[:] = [size.sub(r'\1(Slot("there"))', x) for x in later]
    return [*found[:-1], f'{m[1]}, slot: "there")']


NAMED_LATER.append(size_there)


@first_rule(
    r"([^.]+ loses that much life) unless they sacrifice that many permanents of their choice"
)
def loses_or_sacrifices(t: Text, m: re.Match[str]) -> list[str]:
    """Fewer than that are not enough. [CR 118.3, 118.12a]"""
    [lose] = t.effects(m[1] + ".")
    n = re.fullmatch(r"LoseLife\(who: (.+), amount: (TriggeringAmount)\)", lose)
    if not n:
        raise Refused(m[0])
    cost = f"[Sacrifice(what: [], count: {n[2]})]"
    return [f"MayPay(who: {n[1]}, cost: {cost}, or_else: [{lose}])"]
