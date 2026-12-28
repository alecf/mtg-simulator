"""Things to do that few cards say, but that are made of what others are: so many cards of a kind from
the top of the library, a place near the top, what an opponent chooses, and what can't be cast."""

from __future__ import annotations

import re

from ..parse import NUM, Refused, Text, listing, more, rule
from .library import first_rule, kind_of, seen

__all__: list[str] = []


# ---- "Until you reveal two land cards" ----


@first_rule(
    r"((?:(?:that player|target (?:player|opponent)) )?reveals? cards from the top of (?:your|their) "
    r"library until (?:you|they) reveal [^.,]*?cards), then puts? those cards into (?:your|their) "
    r"graveyard"
)
def all_of_them_go(t: Text, m: re.Match[str]) -> list[str]:
    """With nothing said about the rest, "those cards" are all that were revealed."""
    out = t.effects(m[1] + ".")
    pile = seen(t).pile
    if not pile:
        raise Refused(m[0])
    return [*out, f"Move(what: {pile.ref}, to: Graveyard)"]


@rule(r"(reveal cards from the top of your library until) (an? [a-z -]*card) is revealed")
def is_revealed(t: Text, m: re.Match[str]) -> list[str]:
    return t.effects(f"{m[1]} you reveal {m[2]}.")


# ---- Near the top, or at the bottom ----


@rule(
    r"(?:the owner of (?P<of>.*target [^,.]+?)|(?P<whose>.*target [^,.]+?)'s owner) puts it into their "
    r"library second from the top or on the bottom"
)
def second_or_last(t: Text, m: re.Match[str]) -> list[str]:
    what = t.thing(m["of"] or m["whose"])
    if "max" in t.targets[-1]:
        raise Refused(m[0])
    return [
        f"May(who: Owner({what}), then: [Move(what: {what}, to: Library, nth: 2)], "
        f"or_else: [Move(what: {what}, to: Library, bottom: true)])"
    ]


# ---- What goes back into the library ----


@rule(r"shuffle (all .*?cards) from your graveyard into your library")
def shuffle_back(t: Text, m: re.Match[str]) -> list[str]:
    f = listing([*kind_of(t, m[1].removeprefix("all ")), "In(Graveyard)", "OwnedBy(You)"])
    # Once they are shuffled, nobody knows which they were: only how many. A commander can go to
    # the command zone instead. [CR 903.9b]
    t.notes["shuffled"] = 'Stored("shuffled")'
    return [
        f'Move(what: All({f}), to: Library, slot: "back")',
        'ThisWay("back")',
        'Remember(slot: "shuffled", value: Count(Slot("back")))',
        "Shuffle()",
    ]


# ---- Keyword actions ----


@rule(rf"fateseal ({NUM})")
def fateseal(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 701.29a]"""
    return [f"Act(act: Fateseal, count: {t.amount(m[1])})"]


# ---- "Return any number of Plains you control ..." ----


@first_rule(r"return any number of (.+ you control) to their owner's hand")
def any_number_back(t: Text, m: re.Match[str]) -> list[str]:
    if "target" in m[1]:
        raise Refused(m[0])
    # Not "it": in what lasts, that is each thing which is changed.
    slot = "returned"
    t.notes["returned"] = m[1].removesuffix(" you control")
    t.notes["returned as"] = f'Slot("{slot}")'
    return [
        f'Choose(from: {listing(t.filters(m[1]))}, min: N(0), max: N(99), slot: "{slot}")',
        f'Move(what: Slot("{slot}"), to: Hand)',
    ]


@more("value", r"(twice )?the number of ([\w ]+) returned this way")
@more("each", r"()([\w ]+) returned this way")
def so_many_back(t: Text, m: re.Match[str]) -> str:
    was = t.notes.get("returned")
    if not was or m[2].removesuffix("s") != was.removesuffix("s"):
        raise Refused(m[0])
    n = f"Count({t.notes['returned as']})"
    return f"Times(2, {n})" if m[1] else n


@more("value", r"the number of cards shuffled into your library this way")
def so_many_shuffled(t: Text, m: re.Match[str]) -> str:
    if "shuffled" not in t.notes:
        raise Refused(m[0])
    return t.notes["shuffled"]


# ---- What an opponent chooses ----


@more("target", r"((?:up to one )?(?:another )?target [^.]+?) of an opponent's choice( [^.]+)?")
def they_choose(t: Text, m: re.Match[str]) -> str:
    """[CR 601.7, 602.3]"""
    rest = m[2] or ""
    if re.search(r"\b(?:they|their|that)\b", rest):
        raise Refused(m[0])  # What is legal depends on who chooses.
    found = t.target(m[1] + rest)
    t.targets[-1] = f"{t.targets[-1][:-1]}, by: Opponents)"
    return found
