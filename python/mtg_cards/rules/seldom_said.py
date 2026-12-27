"""Things to do that few cards say, but that are made of what others are: so many cards of a kind from
the top of the library, a place near the top, what an opponent chooses, and what can't be cast."""

from __future__ import annotations

import re

from ..parse import DURATIONS, NUM, Refused, Text, last_rule, listing, more, rule
from .for_a_time import as_a_rule
from .library import Cards, first_rule, kind_of, remember

__all__: list[str] = []


# ---- "Until you reveal two land cards" ----


@rule(
    rf"reveal cards from the top of your library until you reveal ({NUM}|that many) (.*?cards)"
    r"( of that type| of the chosen type)?"
)
def reveal_so_many(t: Text, m: re.Match[str]) -> list[str]:
    """The cards down to the first like that, down to the first like that which isn't one of those,
    and so on."""
    if m[3]:
        raise Refused(m[0])
    n, f = t.amount(m[1]), kind_of(t, m[2])
    if not f:
        raise Refused(m[0])
    all_, slot = t.new_slot(), t.new_slot()
    pile, one = (Cards(f'Slot("{x}")', True, "Library", "You", "revealed") for x in (all_, slot))
    remember(t, pile=pile, taken=(one.ref,), one=one, chosen=False)
    t.notes["revealed until"] = m[2]
    first = f'Note(what: TopUntil(what: {listing(f)}), slot: "{all_}")'
    further = (
        f'Note(what: TopUntil(what: {listing([*f, f"Not(Among({pile.ref}))"])}), slot: "{all_}")'
    )
    if (few := re.fullmatch(r"N\((\d)\)", n)) and 1 <= int(few[1]) <= 3:
        down = [first, *[further] * (int(few[1]) - 1)]
    else:
        left = 'Compare(Stored("left"), Ge, N(1))'
        less = 'Remember(slot: "left", value: Sum([Stored("left"), N(-1)]))'
        again = f"If(cond: {left}, then: [Process(does: [{further}, {less}], again: {left})])"
        down = [
            f'Remember(slot: "left", value: {n})',
            f"If(cond: {left}, then: [{first}, {less}, {again}])",
        ]
    return [
        *down,
        f"Reveal(what: {pile.ref})",
        f'Note(what: Those({pile.ref}, {listing(f)}), slot: "{slot}")',
    ]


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
    # Once they are shuffled, nobody knows which they were: only how many.
    t.notes["shuffled"] = 'Stored("shuffled")'
    return [
        f'Move(what: All({f}), to: Library, slot: "back")',
        'Remember(slot: "shuffled", value: Count(Slot("back")))',
        "Shuffle()",
    ]


@rule(rf"shuffle (an?|{NUM}) cards? from your hand into your library")
def shuffle_from_hand(t: Text, m: re.Match[str]) -> list[str]:
    n = "" if m[1] in ("a", "an") else f"min: {t.amount(m[1])}, max: {t.amount(m[1])}, "
    slot = t.new_slot()
    return [
        f'Choose(from: [In(Hand), OwnedBy(You)], {n}slot: "{slot}")',
        f'Move(what: Slot("{slot}"), to: Library)',
        "Shuffle()",
    ]


# ---- Keyword actions ----


@rule(rf"support ({NUM})")
def support(t: Text, m: re.Match[str]) -> list[str]:
    """Other creatures than this one, if it is a permanent. [CR 701.41a]"""
    if t.targets or not t.spell and t.it not in (None, "This"):
        raise Refused(m[0])
    n = t.amount(m[1])
    other = "" if t.spell else ", Other"
    t.targets.append(f"(what: [Type(Creature){other}], min: N(0), max: {n})")
    t.players.append(False)
    return ['PutCounters(kind: "+1/+1", on: Target(0))']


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


# ---- What can't be played for a time ----


@last_rule(
    r"((?:you|your opponents|opponents|each opponent|players) can't (?:cast|play) [^.\"]+?) "
    r"(this turn|until your next turn)"
)
def cannot_play(t: Text, m: re.Match[str]) -> list[str]:
    return as_a_rule(t, m[1][:1].lower() + m[1][1:], m[2])


@last_rule(
    r"(?:that \w+|it)'s (owner|controller) can't cast spells with the same name as (?:that \w+|it) "
    r"(until your next turn|this turn)"
)
def not_that_again(t: Text, m: re.Match[str]) -> list[str]:
    """Reflector Mage: what it was is known, wherever it is now."""
    if len(t.targets) != 1 or t.players != [False] or "max" in t.targets[0]:
        raise Refused(m[0])
    who = f"{m[1].title()}(Target(0))"
    until = DURATIONS[m[2]]
    end = "" if until == "EndOfTurn" else f", until: {until}"
    spells = f"Spells(cast_by: {who}, what: [NameOf(Target(0))])"
    return [f"Rules(rules: [Cant(what: Use({spells}))]{end})"]
