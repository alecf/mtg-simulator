"""What is done at the beginning of a later step. [CR 603.7]"""

from __future__ import annotations

import re
from dataclasses import replace

from ..parse import AFTER, Refused, Text, rule
from .attacking_and_blocking import postponed

NEXT = (
    r"(?P<whose>the|your|that player's|their) next "
    r"(?P<step>end step|upkeep|turn's upkeep|draw step)"
)
STEPS = {"end step": "End", "upkeep": "Upkeep", "turn's upkeep": "Upkeep", "draw step": "Draw"}


def when(t: Text, m: re.Match[str]) -> str:
    if (m["step"] == "turn's upkeep") and m["whose"] != "the":
        raise Refused(m[0])
    if m["step"] == "draw step" and m["whose"] == "the":
        raise Refused(m[0])
    if m["whose"] == "the":
        whose = "Players"
    elif m["whose"] == "your":
        whose = "You"
    else:
        subject = t.subject
        whose = t.player("that player")
        t.subject = subject
    return f"Step(step: {STEPS[m['step']]}, whose: {whose})"


def later(t: Text, text: str, at: str) -> list[str]:
    before = t.seen
    found = postponed(t, text, at)
    # What is chosen then can't be spoken of now, and "when you do" would be about then.
    t.seen = replace(before, chosen=False) if before else None
    return found


def who_decides(t: Text, clause: str, found: list[str]) -> None:
    """ "You may return it at the beginning of the next end step": that is decided then, so the
    choice has to be inside of what happens later."""
    if (
        found
        and found[-1].startswith("May(")
        and re.search(rf"\bmay [^.]* at the beginning of {NEXT}", clause)
    ):
        raise Refused(f"that is decided later: {clause!r}")


AFTER.append(who_decides)


@rule(rf"([^\".]+?) at the beginning of {NEXT}((?: unless| if) [^\".]+)?")
def do_later(t: Text, m: re.Match[str]) -> list[str]:
    """Its targets are chosen now."""
    if "before that step" in m[0]:
        raise Refused(m[0])
    if (n := re.fullmatch(r"([^,]+), and (you [^,]+)", m[1])) and not m[4]:
        # "You gain 2 life, and you return this card ... at that time": only the second is for later.
        return [*t.clause(n[1]), *later(t, n[2], when(t, m))]
    return later(t, m[1] + (m[4] or ""), when(t, m))


@rule(rf"at the beginning of {NEXT}, ([^\"]+)")
def then_do(t: Text, m: re.Match[str]) -> list[str]:
    targets = len(t.targets)
    if ". " in m[3]:
        raise Refused(m[0])
    found = later(t, m[3], when(t, m))
    if len(t.targets) != targets:
        raise Refused("targets that are chosen then")
    return found
