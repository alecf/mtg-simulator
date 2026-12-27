"""What is done with a card name that was chosen: nobody can use it for a while, or it is looked for
in what somebody shows, puts into a graveyard, or casts."""

from __future__ import annotations

import re

from ..parse import Refused, Text, rule

#: "Choose a nonland card name", which another rule reads and keeps under this name.
A_NAME = r"(choose an? (?:[a-z, ]+ )?card name)"
NAMED = 'Chosen("name")'


def chosen(t: Text, said: str) -> list[str]:
    does = t.effects(f"{said}.")
    if len(does) != 1 or not does[0].startswith("ChooseWord(") or 'slot: "name"' not in does[0]:
        raise Refused(said)
    return does


@rule(
    rf"{A_NAME}\. (?:(Your opponents|Opponents) can't cast spells with the chosen name until your next turn"
    r"|Until your next turn, spells with the chosen name can't be cast and lands with the chosen name can't be played)"
)
def unusable_for_a_while(t: Text, m: re.Match[str]) -> list[str]:
    """Those already on the stack aren't affected. (Rulings of Academic Probation.)"""
    if m[2]:
        rules = [f"Cant(what: Use(Spells(cast_by: Opponents, what: [{NAMED}])))"]
    else:
        rules = [
            f"Cant(what: Use(Spells(what: [{NAMED}])))",
            f"Cant(what: PlayLandsLike([{NAMED}]))",
        ]
    return [*chosen(t, m[1]), f"Rules(rules: [{', '.join(rules)}], until: NextTurn(You))"]


@rule(
    rf"{A_NAME}, then (target (?:player|opponent)) mills a card\. If a card with the chosen name was milled this way, you draw a card"
)
def milled_with_that_name(t: Text, m: re.Match[str]) -> list[str]:
    choice, who, slot = chosen(t, m[1]), t.player(m[2]), t.new_slot()
    return [
        *choice,
        f'Mill(who: {who}, slot: "{slot}")',
        f'If(cond: Compare(Count(Those(Slot("{slot}"), [{NAMED}])), Ge, N(1)), then: [Draw(who: You)])',
    ]


@rule(
    rf"{A_NAME}\. (Target (?:player|opponent)) reveals their hand\. That player discards a card with that name\. If they can't, you draw a card"
)
def discard_that_or_i_draw(t: Text, m: re.Match[str]) -> list[str]:
    choice, who, slot = chosen(t, m[1]), t.player(m[2]), t.new_slot()
    return [
        *choice,
        f"Reveal(what: All([In(Hand), OwnedBy({who})]))",
        f'Discard(who: {who}, what: [{NAMED}], slot: "{slot}")',
        f'If(cond: Compare(Count(Slot("{slot}")), Eq, N(0)), then: [Draw(who: You)])',
    ]


@rule(
    rf"{A_NAME} and a number greater than 0\. (Target (?:player|opponent)) reveals their library\. "
    r"If that library contains exactly the chosen number of cards with the chosen name, ~ deals (\d+) damage to that player\. "
    r"Then that player shuffles"
)
def as_many_in_the_library(t: Text, m: re.Match[str]) -> list[str]:
    choice, who, slot = chosen(t, m[1]), t.player(m[2]), t.new_slot()
    library = f"In(Library), OwnedBy({who})"
    return [
        *choice,
        f'ChooseNumber(min: 1, max: N(1000000), slot: "{slot}")',
        f"Reveal(what: All([{library}]))",
        f'If(cond: Compare(Count(All([{library}, {NAMED}])), Eq, Stored("{slot}")), then: [Damage(to: {who}, amount: N({m[3]}))])',
        f"Shuffle(who: {who})",
    ]


@rule(
    rf"{A_NAME}\. (Target (?:player|opponent)) reveals their hand\. ~ deals (\d+) damage to that player for each card with the chosen name revealed this way\. "
    r"Search that player's graveyard, hand, and library for all cards with that name and exile them\. Then that player shuffles"
)
def burnt_and_exiled(t: Text, m: re.Match[str]) -> list[str]:
    """The damage is dealt all at once. (Rulings of Thought Hemorrhage.)"""
    choice, who, slot = chosen(t, m[1]), t.player(m[2]), t.new_slot()
    hand = f"In(Hand), OwnedBy({who})"
    return [
        *choice,
        f"Reveal(what: All([{hand}]))",
        f"Damage(to: {who}, amount: Times({m[3]}, Count(All([{hand}, {NAMED}]))))",
        f'Search(of: {who}, zones: [Library, Graveyard, Hand], what: [{NAMED}], max: N(999), slot: "{slot}")',
        f'Move(what: Slot("{slot}"), to: Exile)',
        f"Shuffle(who: {who})",
    ]


@rule(r"When you cast a spell with the chosen name for the first time this turn, draw (\w+) cards")
def first_of_that_name(t: Text, m: re.Match[str]) -> list[str]:
    """Not if one was cast before in the turn: the next one isn't the first."""
    if "hoose a card name" not in t.cards.about:
        raise Refused("which name")
    when = f"Casts(who: You, what: [{NAMED}])"
    later = f"Delayed(this_turn: true, next: true, ability: (when: {when}, body: (effects: [Draw(who: You, count: {t.amount(m[1])})])))"
    return [f"If(cond: Compare(HowOften(when: {when}), Eq, N(0)), then: [{later}])"]


@rule(
    rf"{A_NAME}\. Whenever a creature with the chosen name deals combat damage to a player this turn, draw a card"
)
def creatures_of_that_name(t: Text, m: re.Match[str]) -> list[str]:
    return [
        *chosen(t, m[1]),
        f"Delayed(this_turn: true, ability: (when: Damage(source: [Type(Creature), {NAMED}], to: [Player], combat_only: true), "
        "body: (effects: [Draw(who: You)])))",
    ]
