"""Multiples of X, things done X times, and "also"."""

import re

from ..parse import NUM, Refused, Text, listing, rule

TIMES = {"twice": 2, "three times": 3, "four times": 4, "five times": 5}
MULTIPLE = rf"({'|'.join(TIMES)}|half) X\b"


def with_much(t: Text, text: str, much: str) -> list[str]:
    """ "That many" is this number while it is read."""
    if re.search(r"\bthat (?:many|much)\b", text) or MULTIPLES.search(text):
        raise Refused(text)
    before, t.much = t.much, much
    found = t.effects(text.replace("\0", "that many") + ".")
    t.much = before
    return found


MULTIPLES = re.compile(rf"\b{MULTIPLE}")


@rule(rf"([^.\"]*){MULTIPLE}([^.\"]*?)(?:, rounded (up|down))?")
def multiple(t: Text, m: re.Match[str]) -> list[str]:
    """ "Mill twice X cards", "deals half X damage to any target, rounded down"."""
    if (m[2] == "half") != bool(m[4]):
        raise Refused("how it is rounded")
    x = t.x()
    much = f"Half(of: {x}{', up: true' if m[4] == 'up' else ''})"
    if m[2] != "half":
        much = f"Times({TIMES[m[2]]}, {x})"
    return with_much(t, f"{m[1]}\0{m[3]}", much)


@rule(r"([^.\"]*\bhalf X\b[^.\"]*)\. Round (up|down) each time")
def halves(t: Text, m: re.Match[str]) -> list[str]:
    much = f"Half(of: {t.x()}{', up: true' if m[2] == 'up' else ''})"
    return with_much(t, re.sub(r"\bhalf X\b", "\0", m[1]), much)


def so_often(t: Text, count: str, does: list[str]) -> list[str]:
    """One time after the other. The number is settled before the first."""
    if re.search(r'slot: "(?!p")|Slot\("(?!p")', str(does)):
        raise Refused("what was done the time before")
    left = t.new_slot()
    return [
        f'Remember(slot: "{left}", value: {count})',
        f'If(cond: Compare(Stored("{left}"), Ge, N(1)), then: [Process(does: '
        + listing([*does, f'Remember(slot: "{left}", value: Sum([Stored("{left}"), N(-1)]))'])
        + f', again: Compare(Stored("{left}"), Ge, N(1)))])',
    ]


@rule(rf"(proliferate|investigate|populate|manifest dread|it explores|~ explores) ({NUM}) times")
def done_x_times(t: Text, m: re.Match[str]) -> list[str]:
    return so_often(t, t.amount(m[2]), t.clause(m[1]))


@rule(r"repeat the following process X times\. (.+)")
def process_x_times(t: Text, m: re.Match[str]) -> list[str]:
    if t.begun or t.targets:
        raise Refused(m[0])
    x, does = t.x(), t.effects(m[1] + ".")
    if t.targets:
        raise Refused("targets are chosen once")
    return so_often(t, x, does)


@rule(r"([^\"]*?)\balso ([^\"]+)")
def also(t: Text, m: re.Match[str]) -> list[str]:
    """ "If you control an Equipment, ~ also deals 2 damage": besides what was said before."""
    if not t.begun or "also" in m[2] or re.search(r"\. |\binstead\b", m[0]):
        raise Refused(m[0])
    return t.clause(m[1] + m[2])
