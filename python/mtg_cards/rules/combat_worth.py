"""How much damage there is, and to whom, where one is said in the words of the other: "damage to that
land's controller equal to the number of cards in that player's hand"."""

from __future__ import annotations

import re

from ..parse import Refused, Text, listing, more, rule
from .combat import QUANTITY, aim, quantity

WHOSE = r"(?:that|the) [a-z]+'s controller|target [^.,\"]+?'s controller"
#: "They" are the player who was named.
THEY = (
    (r"\bthey control\b", "that player controls"),
    (r"\bthey've cast\b", "that player has cast"),
    (r"\btheir\b", "that player's"),
    (r"\bthe (artifact|creature|permanent|land|spell|enchantment)'s\b", r"that \1's"),
)


@more("player", r"target ([^.,\"]+?)'s controller")
def whose_target(t: Text, m: re.Match[str]) -> str:
    what = aim(t, f"target {m[1]}")
    if t.players[-1]:
        raise Refused(m[0])
    return f"Controller({what})"


@rule(rf"(~|it) deals damage to ({WHOSE}) equal to ([^\"]+)")
def by_their_own(t: Text, m: re.Match[str]) -> list[str]:
    if ". " in m[3] or m[1] == "it" and t.it != "This":
        raise Refused(m[0])
    who = t.player(m[2])
    much = m[3]
    for a, b in THEY:
        much = re.sub(a, b, much)
    v = t.copy()
    v.that_player = who
    object_ = re.fullmatch(r"Controller\((.+)\)", who)
    if object_ and (
        kind := re.search(r"\bthat (artifact|creature|permanent|land|spell|enchantment)'s\b", much)
    ):
        if kind[1] not in m[2]:
            raise Refused(m[0])
        # The last that was known of it, if it has gone. [CR 608.2h]
        stat = re.fullmatch(r"(twice )?that [a-z]+'s (power|toughness|mana value)", much)
        if not stat:
            raise Refused(m[0])
        of = {"power": "Power", "toughness": "Toughness", "mana value": "ManaValue"}[stat[2]]
        n = f"{of}({object_[1]})"
        n = f"Times(2, {n})" if stat[1] else n
    else:
        n = v.value(much)
    return [f"Damage(to: {who}, amount: {n})"]


@rule(
    r"([^.\"]+? deals? [^.\"]*damage to) each opponent and each ([^.\"]+?) they control(, where X is .+)?"
)
def and_what_they_control(t: Text, m: re.Match[str]) -> list[str]:
    return t.clause(f"{m[1]} each opponent and each {m[2]} your opponents control{m[3] or ''}")


@more("value", r"the number of (.*?)spells that player has cast this turn")
def spells_they_cast(t: Text, m: re.Match[str]) -> str:
    who = t.player("that player")
    what = t.noun(m[1].strip(), card=True) if m[1].strip() else []
    return f"HowOften(when: Casts(who: {who}{f', what: {listing(what)}' if what else ''}))"


@more("value", r"the number of (.*?)permanents you(?:'ve| have)? sacrificed this turn")
def given_up(t: Text, m: re.Match[str]) -> str:
    what = t.filters(f"{m[1]}permanent") if m[1] else []
    return f"HowOften(when: Sacrifices(who: You, what: {listing(what)}))"


@more("filters", r"(.+?) that (?:didn't|did not) enter(?: the battlefield)? this turn")
def longer_here(t: Text, m: re.Match[str]) -> list[str]:
    return [*t.filters(m[1]), "Not(EnteredNow)"]


@more("filters", r"(.+?) that (?:doesn't|don't) have ([a-z ,]+)")
def has_none_of(t: Text, m: re.Match[str]) -> list[str]:
    out = t.filters(m[1])
    for word in re.split(r",? or |, ", m[2]):
        found = t.filters(f"creature with {word}")
        if found[0] != "Type(Creature)" or len(found) != 2:
            raise Refused(m[0])
        out.append(f"Not({found[1]})")
    return out


@rule(rf"(~|it) deals ({QUANTITY}) damage to that permanent or player")
def to_whatever_it_was(t: Text, m: re.Match[str]) -> list[str]:
    """What was dealt damage before."""
    if not re.match(r"Damage\((?!.*\bto: \[[^\]])", t.when) or m[1] == "it" and t.it != "This":
        raise Refused(m[0])
    return [f"Damage(to: TriggeringOther, amount: {quantity(t, m[2])})"]


@rule(r"~ deals damage equal to its power to that creature")
def its_own_power(t: Text, m: re.Match[str]) -> list[str]:
    """ "Its" isn't "that creature's"."""
    return [f"Damage(to: {t.thing('that creature')}, amount: Power(This))"]


# ---- Those that were just dealt damage, and answer ----


@rule(r"each of those creatures deals damage equal to its power to ~")
def they_answer(t: Text, m: re.Match[str]) -> list[str]:
    if len(t.targets) != 1 or t.players[0] or "Type(Creature)" not in t.targets[0] or t.gone:
        raise Refused(m[0])
    return ['Damage(source: Target(0), to: This, amount: Power(Slot("source")))']


@rule(r"you ((?:scry|surveil|investigate|proliferate|discover) ?[^.\"]*)")
def you_do(t: Text, m: re.Match[str]) -> list[str]:
    return t.clause(m[1])
