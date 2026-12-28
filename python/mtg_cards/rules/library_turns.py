"""Hands shuffled away, cards from outside the game, and what happens instead of the next draw."""

from __future__ import annotations

import re

from ..parse import NUM, Refused, Text, listing, more, rule
from .library import (
    WHO,
    Cards,
    by_whom,
    chooses,
    kind_of,
    remember,
    seen,
    several,
)

# ---- Hands ----


@rule(
    rf"(?:({WHO}) )?shuffles? (?:the|all|all the) cards (?:from|in) (?:your|their) hand into (?:your|their) library, "
    r"then draws? that many cards( plus one)?"
)
def new_hand(t: Text, m: re.Match[str]) -> list[str]:
    """Each player as many as they shuffled in themselves, and all of them do that before anybody draws.
    A commander that goes to the command zone instead isn't one of them. [CR 101.4, 121.2c, 903.9b]"""
    who, n = by_whom(t, m[1], m[0]), t.new_slot()
    one = f'Slot("{t.new_slot()}")' if several(who) else who
    count = f'Count(Those(Slot("{n}"), [OwnedBy({one})]))'
    draw = f"Draw(who: {one}, count: {f'Sum([{count}, N(1)])' if m[2] else count})"
    remember(t, pile=None, one=None, taken=())
    return [
        f"Move(what: All([In(Hand), OwnedBy({who})]), to: Library)",
        f'ThisWay("{n}")',
        f"Shuffle(who: {who})",
        f"ForEach(what: {who}, slot: {one[5:-1]}, do: [{draw}])" if several(who) else draw,
    ]


@rule(rf"(?:({WHO}) )?discards? ({NUM}) of (?:them|those cards)")
def discard_drawn(t: Text, m: re.Match[str]) -> list[str]:
    """ "Draw three cards, then discard one of them"."""
    s = seen(t)
    who = by_whom(t, m[1], m[0])
    if not s.one or s.one.how != "drawn" or not s.one.many or s.one.of != who or several(who):
        raise Refused(m[0])
    n, picked, slot = t.amount(m[2]), t.new_slot(), t.new_slot()
    of = "" if who == "You" else f"who: {who}, "
    remember(t, one=None, pile=None, taken=())
    return [
        chooses(who, ["In(Hand)", f"Among({s.one.ref})"], n, n, picked, False, False),
        f'Discard({of or "who: You, "}these: Slot("{picked}"), slot: "{slot}")',
    ]


@more("value", r"the difference")
def difference(t: Text, m: re.Match[str]) -> str:
    """How many are missing, by the condition of the ability: "if you have fewer than eight cards in hand"."""
    cond = t.notes.get("only if", "")
    if found := re.fullmatch(r"only_if: Is\(You, \[HasCards\(Hand, Lt, N\((\d+)\)\)\]\), ", cond):
        return f"Sum([N({found[1]}), Times(-1, HandSize(You))])"
    raise Refused(m[0])


# ---- Whoever a permanent belonged to ----

THING = r"(?:permanent|creature|artifact|enchantment|land|planeswalker)"


@more("condition", rf"you controlled (?:that|the) {THING}")
def was_yours(t: Text, m: re.Match[str]) -> str:
    """Of the only target, as it was."""
    objects = [i for i, player in enumerate(t.players) if not player]
    if len(objects) != 1 or "In(" in t.targets[objects[0]]:
        raise Refused(m[0])
    many = re.search(r"max: (?!N\(1\))", t.targets[objects[0]])
    if many:
        raise Refused(m[0])
    return f"Is(Target({objects[0]}), [ControlledBy(You)])"


@more("player", r"that player or that (?:planeswalker|permanent|creature)'s controller")
def player_or_controller(t: Text, m: re.Match[str]) -> str:
    """The controller of a player is that player."""
    found = [
        i
        for i, x in enumerate(t.targets)
        if re.search(r"AnyTarget|OneOf\(\[(?:Player|Opponent), Type\(Planeswalker\)\]\)", x)
        and "max:" not in x
    ]
    if len(found) != 1 or len(t.targets) != 1:
        raise Refused(m[0])
    t.subject = f"Controller(Target({found[0]}))"
    return t.subject


@more("player", r"[Tt]he player")
def the_same_player(t: Text, m: re.Match[str]) -> str:
    """Whoever did the sentence before."""
    who = seen(t).one.of if seen(t).one else ""  # type: ignore[union-attr]
    if not who or who == "You" or several(who):
        raise Refused(m[0])
    t.subject = who
    return who


# ---- From outside the game ----


@rule(
    r"(you may reveal|you may put|put|reveal) (an? .*?card) you own from outside the game"
    r"(?: and put it)? into your hand"
)
def wish(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 400.11]"""
    if m[1].endswith("reveal") != (" and put it " in m[0]):
        raise Refused(m[0])
    f = kind_of(t, re.sub(r"^an? ", "", m[2]))
    slot = t.new_slot()
    least = "N(0)" if m[1].startswith("you may") else "N(1)"
    out = [
        chooses("You", ["In(Outside)", "OwnedBy(You)", *f], least, "N(1)", slot, False, False),
        *([f'Reveal(what: Slot("{slot}"))'] if m[1].endswith("reveal") else []),
        f'Move(what: Slot("{slot}"), to: Hand)',
    ]
    card = Cards(f'Slot("{slot}")', False, "Hand", "You", "chosen")
    remember(t, one=card, pile=card, taken=(), chosen=least == "N(0)")
    return out


# ---- Instead of a draw ----


@rule(r"the next time you would draw a card this turn, (?:instead ([^\"]+)|([^\"]+) instead)")
def next_draw(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 614.11]"""
    said = m[1] or m[2]
    targets, x = len(t.targets), t.used_x
    does = t.effects(said + ".")
    if len(t.targets) != targets or t.used_x != x or re.search(r"Triggering|Target\(", str(does)):
        raise Refused(m[0])
    t.seen = None
    return [
        f"Rules(rules: [Replace(would: Draw(who: You), next: Time, does: [Do({listing(does)})])])"
    ]


@rule(r"end the turn")
def end_turn(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 725.1]"""
    return ["EndTurn"]
