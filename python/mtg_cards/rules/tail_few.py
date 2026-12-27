"""Wordings of three to six cards each: some of the cards in a hand are shown, this and something
else go back together, a size becomes that of this, and creatures are turned face down."""

from __future__ import annotations

import re

from ..parse import NUM, Refused, Text, listing, more, number, rule

# ---- Some of a hand is shown ----


def how_many(t: Text, count: str, after: str | None) -> str:
    """ "A number of cards equal to ...", "X cards, where X is ...", "two cards"."""
    if after:
        if count not in ("X", "a number of"):
            raise Refused(f"how many: {count!r}")
        return t.value(re.sub(r"^(?: equal to|, where X is) ", "", after))
    if count == "X" or count == "a number of":
        raise Refused(f"how many: {count!r}")
    return number(count)


SOME = rf"(X|a number of|{NUM}) cards?"
SO_MANY = r"((?: equal to|, where X is) [^.]+)?"


@rule(
    rf"((?:target|that) (?:player|opponent)) reveals {SOME} from their hand{SO_MANY}\. "
    r"You choose one of (?:them|those cards)(?:\. That player discards that card| and (exile) it)"
)
def some_of_the_hand(t: Text, m: re.Match[str]) -> list[str]:
    """That player chooses which ones are shown, all of them if there are no more. Then you do."""
    who = t.player(m[1])
    n = how_many(t, m[2], m[3])
    shown, one = t.new_slot(), t.new_slot()
    hand = f"In(Hand), OwnedBy({who})"
    return [
        f'Choose(who: {who}, from: [{hand}], min: {n}, max: {n}, slot: "{shown}")',
        f'Reveal(what: Slot("{shown}"))',
        f'Choose(from: [{hand}, Among(Slot("{shown}"))], slot: "{one}")',
        f'Move(what: Slot("{one}"), to: Exile)'
        if m[4]
        else f'Discard(who: {who}, these: Slot("{one}"))',
    ]


@rule(rf"reveal {SOME} at random from your hand")
def shown_at_random(t: Text, m: re.Match[str]) -> list[str]:
    n, slot = how_many(t, m[1], None), t.new_slot()
    if n == "N(1)":
        t.it, t.group, t.same = f'Slot("{slot}")', None, None
    else:
        t.group = f'Slot("{slot}")'
    return [
        f'Choose(from: [In(Hand), OwnedBy(You)], min: {n}, max: {n}, random: true, slot: "{slot}")',
        f'Reveal(what: Slot("{slot}"))',
    ]


# ---- This and something else ----

FIGHTING = {
    "creature it's blocking": "[Type(Creature), BlockedByWhat(This)]",
    "creature blocking or blocked by it": "[Type(Creature), "
    "OneOf([BlockingWhat(This), BlockedByWhat(This)])]",
}


@rule(
    r"(return|put) ~ and (another target .+?|target .+?|each .+?) "
    r"(?:to|on top of) (?:its owner's|their owners'|their owner's) (?:hands?|libraries)"
    r"(, then those players shuffle(?: their libraries)?)?"
)
def both_go(t: Text, m: re.Match[str]) -> list[str]:
    """Both at the same time. Whose cards they are is asked before they go."""
    to_library = "librar" in m[0].split(", then")[0]
    if to_library != (m[1].lower() == "put") or bool(m[3]) != to_library:
        raise Refused(m[0])
    if t.targets:
        raise Refused(m[0])
    if m[2].startswith("each "):
        fighting = FIGHTING.get(m[2][5:])
        other = f"All({fighting or listing(t.filters(m[2][5:]))})"
    else:
        other = t.target(m[2])
    both = f"Each([This, {other}])"
    if not to_library:
        return [f"Move(what: {both}, to: Hand)"]
    slot = t.new_slot()
    return [
        f'Note(what: Owner({both}), slot: "{slot}")',
        f"Move(what: {both}, to: Library)",
        f'Shuffle(who: Slot("{slot}"))',
    ]


ONE_THING = r"~|this (?:creature|Aura|Equipment)|that creature|enchanted creature"


@more(
    "thing",
    rf"({ONE_THING}) and ({ONE_THING}|(?:another |up to (?:one|two) (?:other )?)?target [^,]+?)",
)
def one_and_another(t: Text, m: re.Match[str]) -> str:
    """ "This creature and that creature", which are two different ones."""
    two = [t.thing("~" if p.startswith("this ") else p) for p in (m[1], m[2])]
    if two[0] == two[1]:
        raise Refused(m[0])
    # Which of them "it" is afterwards, nobody knows.
    t.unclear = True
    return f"Each({listing(two)})"


# ---- Its size ----


@rule(
    r"(you may have )?the base power and toughness of (.+?) become (?:"
    r"(equal to (?:~|this creature)'s power and toughness) until end of turn|"
    r"X/X until end of turn, where X is (?:~|this creature)'s power)"
)
def as_big_as_this(t: Text, m: re.Match[str]) -> list[str]:
    """As big as this is when it happens. [CR 608.2h]"""
    what = t.target(m[2]) if "target " in m[2] else t.thing(m[2])
    tough = "Toughness(This)" if m[3] else "Power(This)"
    size = f"Base(power: Power(This), toughness: {tough})"
    out = f"Lasting(what: {what}, does: [{size}])"
    return [f"May(then: [{out}])"] if m[1] else [out]


# ---- Face down ----


@rule(r"(you may )?turn (.*target creatures? with (?:a )?morph abilit.+?) face down")
def turned_down(t: Text, m: re.Match[str]) -> list[str]:
    out = f"TurnFaceDown({t.target(m[2])})"
    return [f"May(then: [{out}])"] if m[1] else [out]


# ---- Cards in exile ----


@more("filters", r"(face-up )?exiled (cards?(?: with [a-z ]+?)?)( you own)?")
def exiled_card(t: Text, m: re.Match[str]) -> list[str]:
    """Anywhere in exile, whatever exiled it. One that is face down has no qualities. [CR 406.3a]"""
    own = ["OwnedBy(You)"] if m[3] else []
    face = ["Not(FaceDown)"] if m[1] or " with " in m[2] else []
    return [*t.filters(m[2], "card"), *face, "In(Exile)", *own]
