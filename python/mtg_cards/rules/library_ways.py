"""Cards between zones: more ways to say who, which, and how many."""

from __future__ import annotations

import re

from ..parse import Refused, Text, all_of, listing, more, one_of, rule
from ..tucking import tuck
from .library import (
    ANY_NUMBER,
    PLACE,
    Cards,
    first_rule,
    kind_of,
    known,
    place,
    put,
    remember,
    several,
)

WAY = r"(up|down)"


def rounded(n: str, way: str) -> str:
    return f"Half(of: {n}{', up: true' if way == 'up' else ''})"


# ---- Whose, and which ----


@more("player", r"that player")
def whose_it_is(t: Text, m: re.Match[str]) -> str:
    """ "Destroy target artifact an opponent controls. That player may ...": who controlled it."""
    if t.that_player or len(t.targets) != 1 or t.players != [False] or "max" in t.targets[0]:
        raise Refused(m[0])
    from .persons_who import CHANGED  # Later, so that the order of the files stays.

    if CHANGED in t.known_as:
        raise Refused(m[0])  # Who controls it now is somebody else.
    if "In(" in t.targets[0] or "ControlledBy(Opponents)" not in t.targets[0]:
        raise Refused(m[0])
    return "Controller(Target(0))"


@more("value", r"half X, rounded (up|down)")
def half_x(t: Text, m: re.Match[str]) -> str:
    return rounded(t.amount("X"), m[1])


@more("value", r"that damage")
def that_damage(t: Text, m: re.Match[str]) -> str:
    if not t.when.startswith("Damage("):
        raise Refused(m[0])
    return "TriggeringAmount"


# ---- Several at once ----


@rule(
    r"return (target [^.,]+? card or [^.,]+? card) from (your|a) graveyard to (your|its owner's) hand"
)
def one_or_the_other(t: Text, m: re.Match[str]) -> list[str]:
    """ "Target Dragon creature card or Ugin planeswalker card"."""
    kinds = [all_of(kind_of(t, x)) for x in re.split(r"(?<= card) or (?:an? )?", m[1][7:])]
    if len(kinds) != 2:
        raise Refused(m[0])
    of = ["OwnedBy(You)"] if m[2] == "your" else []
    t.targets.append(f"(what: {listing([one_of(kinds), 'In(Graveyard)', *of])})")
    t.players.append(False)
    return [f"Move(what: Target({len(t.targets) - 1}), to: Hand)"]


# ---- Half of something ----


@rule(
    r"target player draws cards equal to half the number of cards in their library and loses half "
    r"their life\. Round (up|down) each time"
)
def half_of_both(t: Text, m: re.Match[str]) -> list[str]:
    who = t.target("target player")
    return [
        f"Draw(who: {who}, count: {rounded(f'CardsIn(Library, {who})', m[1])})",
        f"LoseLife(who: {who}, amount: {rounded(f'Life({who})', m[1])})",
    ]


@rule(
    r"(target player|target opponent|each player|each opponent|any number of target players each) "
    r"(?:mills? half their library|exiles the top half of their library), rounded (up|down)"
)
def half_of_a_library(t: Text, m: re.Match[str]) -> list[str]:
    if m[1].startswith("any"):
        t.targets.append("(what: [Player], min: N(0), max: N(99))")
        t.players.append(True)
        who = f"Target({len(t.targets) - 1})"
    else:
        who = t.player(m[1])
    one = who
    if several(who) or m[1].startswith("any"):
        slot = t.new_slot()
        one = f'Slot("{slot}")'
    n = rounded(f"CardsIn(Library, {one})", m[2])
    if "exiles" in m[0]:
        did = f"Move(what: Top(of: {one}, count: {n}), to: Exile)"
    else:
        did = f"Mill(who: {one}, count: {n})"
    if one == who:
        return [did]
    remember(t, pile=None, one=None, taken=())
    return [f'ForEach(what: {who}, slot: "{slot}", do: [{did}])']


# ---- Whole hands and graveyards ----


@rule(
    r"(target player|target opponent|up to one target player) puts all (?:the )?cards from their "
    r"graveyard on the bottom of their library in a random order"
)
def buried_below(t: Text, m: re.Match[str]) -> list[str]:
    who = t.target(m[1])
    return [
        tuck(
            f"All([In(Graveyard), OwnedBy({who})])",
            "on the bottom of their library in a random order",
        )
    ]


@rule(
    r"exile any number of cards from your hand face down\. Put that many cards from the top of your "
    r"library into your hand"
)
def set_aside(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    ref = f'Slot("{slot}")'
    cards = Cards(ref, True, "Exile", "You", "exiled")
    remember(t, one=cards, pile=cards, taken=())
    return [
        f'Choose(from: [In(Hand), OwnedBy(You)], min: N(0), max: {ANY_NUMBER}, slot: "{slot}")',
        f'Move(what: {ref}, to: Exile, face_down: (), slot: "{slot}")',
        f"Move(what: Top(count: Count({ref})), to: Hand)",
    ]


@rule(rf"look at the exiled cards and put them ({PLACE})")
def look_and_put(t: Text, m: re.Match[str]) -> list[str]:
    cards = known(t, "the exiled cards")
    if not cards or cards.zone != "Exile" or not cards.many:
        raise Refused(m[0])
    return [f"Reveal(what: {cards.ref}, to: You)", *put(t, cards, place(t, m[1], "You"))]


@first_rule(r"exile the top card of your library face down and look at it")
def look_as_it_goes(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    ref = f'Slot("{slot}")'
    card = Cards(ref, False, "Exile", "You", "exiled")
    remember(t, one=card, pile=card, taken=())
    return [
        f'Note(what: Top(), slot: "{slot}")',
        f"Reveal(what: {ref}, to: You)",
        f'Move(what: {ref}, to: Exile, face_down: (), slot: "{slot}")',
    ]


# ---- What several sentences say together ----


@first_rule(
    r"exile up to one target creature you own, then search your library for a basic land card\. Put "
    r"both cards onto the battlefield under your control, then shuffle"
)
def hearth_and_home(t: Text, m: re.Match[str]) -> list[str]:
    ref = t.target("up to one target creature you own")
    away, land = t.new_slot(), t.new_slot()
    remember(t, pile=None, one=None, taken=())
    return [
        f'Move(what: {ref}, to: Exile, slot: "{away}")',
        f'Search(what: [Type(Land), Supertype(Basic)], slot: "{land}")',
        f'Move(what: Each([Slot("{away}"), Slot("{land}")]), to: Battlefield, under: You)',
        "Shuffle()",
    ]


@first_rule(
    r"copy (target instant or sorcery spell(?: you control)?), then return it to its owner's hand\. "
    r"You may choose new targets for the copy"
)
def copied_and_returned(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 707.10]"""
    found = t.effects(f"copy {m[1]}. You may choose new targets for the copy.")
    if len(found) != 1 or len(t.targets) != 1:
        raise Refused(m[0])
    return [*found, "Move(what: Target(0), to: Hand)"]
