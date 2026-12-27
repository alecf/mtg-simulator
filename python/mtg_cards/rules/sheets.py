"""Cards with more than one face or with a frame of their own, and what is said on them: meld
pairs, double-faced and flip cards, conspiracies."""

from __future__ import annotations

import re

from mtg_cards.parse import (
    COUNTERS,
    NUM,
    TYPES,
    Parser,
    Refused,
    Text,
    keyword_rule,
    line_rule,
    listing,
    more,
    number,
    rule,
)

# ---- Meld ----


def partner(t: Text) -> list[str]:
    """What the other card of the pair has to be, as the condition on this one says."""
    name = t.cards.melds_with
    m = name and re.search(rf"\ban? ([a-z]+) named {re.escape(name)}", t.cards.about)
    if not m or m[1] not in TYPES:
        raise Refused("what it melds with")
    return [TYPES[m[1]], f'Named("{name}")', "OwnedBy(You)", "ControlledBy(You)"]


@more(
    "condition",
    r"you both own and control ~ and an? [a-z]+ named .+"
    r"|~ and an? [a-z]+ named .+ (are attacking), and you both own and control them",
)
def there_to_meld(t: Text, m: re.Match[str]) -> str:
    # The name can have commas, so that has to be exactly the one of the other card.
    other = partner(t)
    if (m[1] and "~ and a" not in m[0]) or m[0].count(str(t.cards.melds_with)) != 1:
        raise Refused(m[0])
    here = ["OwnedBy(You)", "ControlledBy(You)"]
    if m[1]:
        here.append("Attacking")
        other.append("Attacking")
    return f"AllOf([Is(This, {listing(here)}), Exists({listing(other)})])"


@rule(r"exile them, then meld them(\. (?:~|It) enters tapped and attacking)?")
def meld_them(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 701.42a]"""
    other = partner(t)
    if m[1]:
        other.append("Attacking")
    how = ", tapped: true, combat: Attacking()" if m[1] else ""
    return [
        f'Choose(from: {listing(other)}, slot: "other")',
        'Move(what: Each([This, Slot("other")]), to: Exile, slot: "pair")',
        f'Meld(what: Slot("pair"){how})',
    ]


@rule(r"if ((?:~|you both) .+), (exile them, then meld them(?:\. [^.]+)?)")
def meld_if(t: Text, m: re.Match[str]) -> list[str]:
    # A comma in a name isn't where the condition ends.
    return [f"If(cond: {t.condition(m[1])}, then: {listing(t.effects(m[2] + '.'))})"]


# ---- Double-faced and flip cards ----


@line_rule(r"As ~ enters, you may pay (\d+) life\. If you don't, it enters tapped\.")
def paid_to_be_untapped(p: Parser, m: re.Match[str]) -> list[str]:
    return [
        f"Replace(would: Enter(), does: [First([MayPay(cost: [Life(N({m[1]}))], "
        "or_else: [Change([Tapped])])])])"
    ]


def turned(t: Text, how: str, which: str) -> str:
    what = t.thing(which)
    if t.moved or what != "This" and how == "flip":
        raise Refused(f"{how} {which}")
    return f"{how.title()}({what})"


@rule(r"(transform|flip) (~|it)(?:, then (untap) (?:~|it))?")
def turn_over(t: Text, m: re.Match[str]) -> list[str]:
    found = turned(t, m[1], m[2])
    return [found, *([found.replace(m[1].title(), "Untap")] if m[3] else [])]


@rule(r"you may (transform|flip) (~|it)(?:\. If you do, (.+))?")
def may_turn_over(t: Text, m: re.Match[str]) -> list[str]:
    first = turned(t, m[1], m[2])
    return [f"May(then: {listing([first, *(t.effects(m[3] + '.') if m[3] else [])])})"]


@rule(
    rf"if there are ({NUM}) or more ({COUNTERS}) counters on (?:~|it), remove "
    r"(?:those counters|all of them)(?:,| and) (.+)"
)
def counters_for(t: Text, m: re.Match[str]) -> list[str]:
    if t.moved or t.targets:
        raise Refused(m[0])
    t.it = "This"
    t.last = {"This"}
    then = t.effects(re.sub(r"^and ", "", m[3]) + ".")
    enough = f'Compare(Counters("{m[2]}", This), Ge, {number(m[1])})'
    gone = f'RemoveCounters(kind: "{m[2]}", from: This)'
    return [f"If(cond: {enough}, then: {listing([gone, *then])})"]


@rule(r"transform ~ at the beginning of the next upkeep")
def transform_later(t: Text, m: re.Match[str]) -> list[str]:
    return [
        "Delayed(ability: (when: Step(step: Upkeep, whose: Players), "
        "body: (effects: [Transform(This)])))"
    ]


@rule(
    r"return (~|it) to the battlefield tapped and transformed under its owner's control"
    rf"(?: with ({NUM}) ({COUNTERS}) counters? on it)?"
)
def return_as_land(t: Text, m: re.Match[str]) -> list[str]:
    what = t.moving(m[1])
    if not what.startswith("Now("):
        raise Refused(m[0])
    with_ = f', counters: [("{m[3]}", {number(m[2])})]' if m[2] else ""
    return [
        f"Move(what: {what}, to: Battlefield, under: Owner, tapped: true, transformed: true{with_})"
    ]


@rule(
    r"(exile ~, then |you may exile ~\. If you do, )return (?:~|it) to the battlefield transformed "
    r"under (your|its owner's) control"
)
def return_other_face(t: Text, m: re.Match[str]) -> list[str]:
    if t.moved:
        raise Refused(m[0])
    under = "You" if m[2] == "your" else "Owner"
    t.gone = True
    found = [
        "Move(what: This, to: Exile)",
        f"Move(what: Now(This), to: Battlefield, under: {under}, transformed: true)",
    ]
    return [f"May(then: {listing(found)})"] if m[1].startswith("you may") else found


# ---- Conspiracies ----


@keyword_rule(r"(hidden|double) agenda")
def agenda(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 702.106]"""
    return [f"HiddenAgenda({'double: true' if m[1].lower() == 'double' else ''})"]


@line_rule(
    r"You are the starting player\. If multiple players would be the starting player, one of those "
    r"players is chosen at random\."
)
def starting_player(p: Parser, m: re.Match[str]) -> list[str]:
    return ["StartingPlayer"]


@line_rule(rf"Your minimum deck size is reduced by ({NUM})\.")
def fewer_cards(p: Parser, m: re.Match[str]) -> list[str]:
    n = re.fullmatch(r"N\((\d+)\)", number(m[1]))
    if not n:
        raise Refused(m[0])
    return [f"DeckRule(FewerCards({n[1]}))"]


@more("filters", r"(.+) with the chosen name")
def with_chosen_name(t: Text, m: re.Match[str]) -> list[str]:
    if not re.search(
        r"^(?:Hidden|Double) agenda$|choose a (?:[a-z]+ )*card name", t.cards.about, re.M
    ):
        raise Refused(m[0])
    return [*t.filters(m[1]), 'Chosen("name")']
