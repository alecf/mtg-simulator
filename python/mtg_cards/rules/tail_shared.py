"""Wordings that several of the last cards share."""

from __future__ import annotations

import re

from ..parse import NUM, Parser, Refused, Text, given_static, line_rule, more, number, rule

KICKED = 'PaidFor("Kicker")'


# ---- Kicked spells ----


@more("event", r"you cast a kicked spell")
def casts_kicked(t: Text, m: re.Match[str]) -> str:
    t.it, t.that_player = "Triggering", "You"
    return f"Casts(who: You, what: [{KICKED}])"


@more("event", r"a player kicks a spell")
def kicks(t: Text, m: re.Match[str]) -> str:
    """A player kicks a spell as they cast it. [CR 702.33d]"""
    t.it, t.that_player = "Triggering", "TriggeringPlayer"
    return f"Casts(who: Players, what: [{KICKED}])"


@more("condition", r"that spell was kicked")
def was_kicked(t: Text, m: re.Match[str]) -> str:
    if not t.when.startswith("Casts("):
        raise Refused(m[0])
    return f"Is(Triggering, [{KICKED}])"


# ---- Tickets and stickers ----


@rule(r"[Yy]ou get ((?:\{TK\})+)")
def tickets(t: Text, m: re.Match[str]) -> list[str]:
    n = m[1].count("TK")
    return [f'PutCounters(kind: "ticket"{f", count: N({n})" if n > 1 else ""}, on: You)']


@rule(
    r"[Yy]ou may put an?( art)? sticker on a (nonland permanent|creature) you own( that entered this turn)?"
)
def sticker(t: Text, m: re.Match[str]) -> list[str]:
    """One of the player's choice, whose ticket cost is paid. [CR 123.3b]"""
    on = "Not(Type(Land))" if m[2] != "creature" else "Type(Creature)"
    kinds = ", kinds: [Art]" if m[1] else ""
    now = ", EnteredNow" if m[3] else ""
    return [f"PutSticker(on: All([{on}, OwnedBy(You){now}]){kinds}, optional: true)"]


# ---- Counting ----


@more("value", r"the number of creature types among (.+)")
def creature_types(t: Text, m: re.Match[str]) -> str:
    return f"CreatureTypesAmong(All([{', '.join(t.filters(m[1]))}]))"


@more("value", r"the number of unlocked doors among Rooms you control")
def unlocked(t: Text, m: re.Match[str]) -> str:
    return 'UnlockedDoors(All([Subtype("Room"), ControlledBy(You)]))'


@more("condition", rf"there are ({NUM}) or more unlocked doors among Rooms you control")
def doors(t: Text, m: re.Match[str]) -> str:
    return f'Compare(UnlockedDoors(All([Subtype("Room"), ControlledBy(You)])), Ge, {number(m[1])})'


@more(
    "condition", rf"there (?:is|are) (exactly )?({NUM}|no)( or more)? (\w+) counters? on (?:~|it)"
)
def how_many_counters(t: Text, m: re.Match[str]) -> str:
    if bool(m[1]) == bool(m[3]) and m[2] != "no" or m[2] == "no" and (m[1] or m[3]):
        raise Refused(m[0])
    n = "N(0)" if m[2] == "no" else number(m[2])
    return f'Compare(Counters("{m[4]}", This), {"Ge" if m[3] else "Eq"}, {n})'


@line_rule(r"As long as (there (?:is|are) [^,]+ counters? on ~), it ([^.\"]+)\.")
def while_counted(p: Parser, m: re.Match[str]) -> list[str]:
    return given_static(p, f"~ {m[2]} as long as {m[1]}.")


@line_rule(r"At the beginning of your upkeep, if there are no (\w+) counters on ~, sacrifice it\.")
def used_up(p: Parser, m: re.Match[str]) -> list[str]:
    return [
        f'Triggered(when: Step(step: Upkeep, whose: You), only_if: Compare(Counters("{m[1]}", This), Eq, N(0)), '
        "body: (effects: [Sacrifice(who: You, what: [This])]))"
    ]


ENERGY = r"\{E\}"


@more("value", rf"(?:the amount of )?{ENERGY} you've paid or lost this turn")
@more("each", rf"{ENERGY} you've paid or lost this turn")
def energy_gone(t: Text, m: re.Match[str]) -> str:
    return 'HowMuch(when: CountersRemoved(kind: "energy", what: [Among(You)]))'


@more("condition", rf"you've paid or lost ({NUM}) or more {ENERGY} this turn")
def much_energy_gone(t: Text, m: re.Match[str]) -> str:
    return f"Compare({energy_gone(t, m)}, Ge, {number(m[1])})"


@more("condition", rf"a source you controlled dealt ({NUM}) or more damage this turn")
def one_source(t: Text, m: re.Match[str]) -> str:
    """All that one of them dealt, whenever and to whomever."""
    return f"Compare(HowMuch(when: Damage(source: [ControlledBy(You)]), of_one: true), Ge, {number(m[1])})"


@more("condition", r"you haven't been dealt combat damage since your last turn")
def unharmed(t: Text, m: re.Match[str]) -> str:
    return (
        "Not(Happened(when: Damage(source: [], to: [Among(You)], combat: true), "
        "during: SinceYourLastTurn))"
    )


# ---- What a creature did ----


@more("condition", r"~ attacked during your last turn")
@more("condition", r"it attacked during your last turn")
def attacked_last_turn(t: Text, m: re.Match[str]) -> str:
    return "Happened(when: Attacks(what: [This]), during: YourLastTurn)"
