"""What planeswalkers say: loyalty, emblems, cards that turn into planeswalkers and planeswalkers that
become creatures, and wordings of their abilities that other cards share."""

from __future__ import annotations

import re

from ..parse import (
    COUNTERS,
    DURATIONS,
    LASTS,
    NUM,
    PLAYER,
    Parser,
    Refused,
    Text,
    hide,
    line_rule,
    listing,
    more,
    number,
    objects,
    quoted,
    rule,
    say,
)

# ---- Emblems and lines of their own ----


@line_rule(r"~ can be your commander\.")
def commander(p: Parser, m: re.Match[str]) -> list[str]:
    return ["DeckRule(CanBeCommander)"]


@rule(rf"({PLAYER}) gets? an emblem with (\".+\")")
def emblem(t: Text, m: re.Match[str]) -> list[str]:
    """Of several abilities, or of one that says "this emblem", which is its source. [CR 114.4]"""
    who = t.player(m[1])
    w = "" if who == "You" else f"who: {who}, "
    return [f"Emblem({w}abilities: {listing(emblem_has(t, m[2]))})"]


def emblem_has(t: Text, text: str) -> list[str]:
    shown, quotes = hide(re.sub(r"\b[Tt]his emblem\b", "~", text))
    if not re.fullmatch(r"\W(?:,? and \W|, \W)*", shown):
        raise Refused(f"an emblem with {text!r}")
    return [a for q in quotes for a in quoted(t, q)]


@rule(
    rf"~ deals ({NUM}) damage to each opponent\. Each player dealt damage this way gets an emblem with (\".+\")"
)
def damage_and_emblem(t: Text, m: re.Match[str]) -> list[str]:
    return [
        f'Damage(to: Opponents, amount: {t.amount(m[1])}, dealt: "hurt")',
        f'Emblem(who: Slot("hurt"), abilities: {listing(emblem_has(t, m[2]))})',
    ]


# ---- Cards that come back as planeswalkers ----

BACK = r"return (?:it|~) to the battlefield transformed under (its owner's|your) control"


@rule(rf"(?:exile ~, then|(you may) exile ~\. If you do,) {BACK}(?:\. If you do, (.+))?")
def come_back(t: Text, m: re.Match[str]) -> list[str]:
    """If it has left already, nothing comes back: it may be the same card as a new object, from another
    time that this triggered. [CR 400.7]"""
    if t.targets:
        raise Refused(m[0])
    gone, new = t.new_slot(), t.new_slot()
    found = [
        f'Move(what: This, to: Exile, slot: "{gone}")',
        f'Move(what: Slot("{gone}"), to: Battlefield, under: {"You" if m[2] == "your" else "Owner"}, '
        f'transformed: true, slot: "{new}")',
    ]
    if m[3]:
        if re.search(r"\b(?:it|~|that)\b", m[3]):
            raise Refused(f"what it is: {m[3]!r}")
        then = t.effects(m[3] + ".")
        found.append(f'If(cond: Compare(Count(Slot("{new}")), Ge, N(1)), then: {listing(then)})')
    t.unclear = True
    return [f"May(then: {listing(found)})"] if m[1] else found


# ---- Planeswalkers that become creatures ----


@rule(r"prevent all (combat |noncombat )?damage that would be dealt to ~ this turn")
def prevent_to_this(t: Text, m: re.Match[str]) -> list[str]:
    kind = {"combat ": ", combat: true", "noncombat ": ", combat: false", None: ""}[m[1]]
    return [f"Rules(rules: [Replace(would: Damage(to: [This]{kind}), does: [Prevent(None)])])"]


@line_rule(r"Prevent all damage that would be dealt to ~ during your turn\.")
def prevent_in_your_turn(p: Parser, m: re.Match[str]) -> list[str]:
    return ["Replace(would: Damage(to: [This]), only_if: TurnOf(You), does: [Prevent(None)])"]


@rule(
    rf"(?:({LASTS}), )?(.+?) (becomes? an? (?:[A-Za-z]+ )*?creature) with power and toughness each equal to "
    rf"([^.]+?)(?: and (gains? [a-z ,]+?))?(?: ({LASTS}))?(\. (?:It's|~ is) still an? (?:planeswalker|land|artifact))?"
)
def as_big_as(t: Text, m: re.Match[str]) -> list[str]:
    """The size is worked out now, and stays. [CR 611.2d]"""
    if bool(m[1]) == bool(m[6]):
        raise Refused("for how long")
    what = objects(t, m[2])
    still = m[7].replace(". It's", " that's").replace(". ~ is", " that's") if m[7] else ""
    does = say(t, m[3] + still, own=what == "This").does
    if what.startswith("All(") and re.match(r"(?:its|their) ", m[4]):
        size = '{}(Slot("it"))'.format({"mana value": "ManaValue"}[m[4].split(" ", 1)[1]])
    else:
        size = t.value(m[4])
    does.append(f"Base(power: {size}, toughness: {size})")
    if m[5]:
        does += say(t, m[5]).does
    t.same = what
    last = DURATIONS[m[1] or m[6]]
    end = "" if last == "EndOfTurn" else f", until: {last}"
    return [f"Lasting(what: {what}, does: {listing(does)}{end})"]


# ---- Loyalty counters ----


@line_rule(rf"~ enters with (?:(an?|an additional|{NUM}) ({COUNTERS}) counters? on (?:it|~) for each (.+)|"
           rf"a number of ({COUNTERS}) counters on (?:it|~) equal to (.+))\.")  # fmt: skip
def enters_with_for_each(p: Parser, m: re.Match[str]) -> list[str]:
    """Those come on top of the printed loyalty. [CR 306.5b, 122.6]"""
    t = Text(p)
    if m[1]:
        n = t.each(m[3])
        if m[1] not in ("a", "an", "an additional", "one"):
            n = f"Times({number(m[1])[2:-1]}, {n})"
    else:
        n = t.value(m[5])
    return [f'Replace(would: Enter(), does: [Counters(kind: "{m[2] or m[4]}", count: {n})])']


@more("each", r"time (?:you've|you have) cast (?:a|your) commander from the command zone this game")
def commander_casts(t: Text, m: re.Match[str]) -> str:
    return "CommanderCasts"


@more("value", r"~'s loyalty")
def loyalty_of(t: Text, m: re.Match[str]) -> str:
    return 'Counters("loyalty", This)'


@more("condition", r"~ has dealt (\d+) or more damage this turn")
def has_dealt(t: Text, m: re.Match[str]) -> str:
    return f"Compare(HowMuch(when: Damage(source: [This])), Ge, N({m[1]}))"


@rule(
    r"you may activate (?:the )?(?:loyalty )?abilities of ~ twice this turn rather than only once"
)
def twice(t: Text, m: re.Match[str]) -> list[str]:
    return ["Rules(rules: [LoyaltyTwice([This])])"]


@line_rule(r"During your turn, as long as ([^,]+), (.+\.)")
def in_your_turn_while(p: Parser, m: re.Match[str]) -> list[str]:
    """Both have to be so."""
    said = f"only_if: {Text(p).condition(m[1])}"
    found = p.static(f"As long as {m[1]}, {m[2]}")
    if any(f.count(said) != 1 for f in found):
        raise Refused(m[0])
    return [f.replace(said, f"only_if: AllOf([TurnOf(You), {said[9:]}])") for f in found]
