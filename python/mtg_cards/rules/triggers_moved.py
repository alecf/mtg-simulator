"""What was moved is another object where it is now, and what is said of it afterwards is about that
one: "Put it onto the battlefield. It gains haste". [CR 400.7, 400.7k]"""

from __future__ import annotations

import re

from ..parse import TOGETHER, Refused

MOVED = re.compile(r'\bMove\(what: Slot\("([^"]+)"\), to: (Battlefield|Exile|Graveyard)\b')
#: These are still about the one it was: whether there was one, what the rest is, and what is asked
#: about it as it last existed where it left. [CR 608.2h]
ONCE = r'(?:Not\(Among\(|Is\((?=Slot\("[^"]+"\), \[\]\))|\b(?:{})\()'
BACK = "Move(what: This, to: Battlefield"
ANYWHERE = "ManaValue|Owner"
LAST_KNOWN = "ManaValue|Owner|Controller|Power|Toughness|AllCounters|Counters"


#: What only a permanent has, or what is done in combat.
THERE = r"ControlledBy|Tapped|Untapped|Attacking|Blocking|Blocked|Unblocked|AttachedTo"


def as_it_was(text: str, end: int, to: str) -> bool:
    """In `Those(Slot("x"), [..])`, whose filters begin at `end`: is that about where it was? Nothing in
    exile has a controller, and what is still in the library wasn't moved. [CR 108.4]"""
    if not (m := re.match(r", \[", text[end:])):
        return False
    filters = text[end + m.end() : end_of(text, end + m.end())]
    if to != "Battlefield" and re.search(rf"\b(?:{THERE})\b", filters):
        return True
    zones = re.findall(r"(?<!Not\()\bIn\((\w+)\)", filters)
    return bool(zones) and to not in zones


def end_of(text: str, start: int) -> int:
    """Where the bracket closes that is open at `start`."""
    depth = 0
    for i in range(start, len(text)):
        depth += (text[i] in "([") - (text[i] in ")]")
        if depth < 0:
            return i
    return len(text)


def afterwards(text: str, at: int) -> list[tuple[int, int]]:
    """The parts of this ability that are done after what ends here, and not instead of it."""
    parts = []
    while at < len(text):
        end = end_of(text, at)
        if text.startswith("], or_else: [", end):
            parts.append((at, end))
            at = end_of(text, end + len("], or_else: [")) + 1
            continue
        parts.append((at, end))
        opened = 0
        for i in range(end - 1, -1, -1):
            opened += (text[i] in ")]") - (text[i] in "([")
            if opened < 0:
                break
        else:
            break
        if text[:i].endswith(("effects: ", "does: ")):  # All of a body, or of what is repeated.
            break
        at = end + 1
    return parts


def where_it_is(parser: object, abilities: list[str]) -> list[str]:
    """Gives what was moved a name of its own, if something else is done with it later."""
    return [a if "zone: Graveyard" in a else of_this(a) for a in map(renamed, abilities)]


def of_this(text: str) -> str:
    """In what is done later: only a card can be put onto the battlefield, so that isn't the permanent
    that this was, but what it has become."""
    at = 0
    while (at := text.find("Delayed(", at)) >= 0:
        end = end_of(text, at + len("Delayed("))
        # "Exile it at end of combat, then return it": both are for later.
        if re.match(r"\), Move\(what: [^\]]*?, to: Battlefield", text[end:]):
            raise Refused("what is done now, and what later")
        body = text[at:end]
        text = (
            text[:at] + body.replace(BACK, "Move(what: Now(This), to: Battlefield", 1) + text[end:]
        )
        at += 1
    return text


def renamed(text: str) -> str:
    at = 0
    while m := MOVED.search(text, at):
        at = m.end()
        end = end_of(text, m.end())
        how = text[m.end() : end]
        if "slot: " in how or "still: " in how:
            continue
        old = re.escape(f'Slot("{m[1]}")')
        once = ONCE.format(ANYWHERE if m[2] == "Battlefield" else LAST_KNOWN)
        use = re.compile(rf"(?<!\w)(?:(?P<once>{once}){old}|{old})")
        new, last, out, found, anew = f"{m[1]} there", end + 1, [], False, False
        for lo, hi in afterwards(text, end + 1):
            out.append(text[last:lo])
            part, done = text[lo:hi], 0
            if (named := part.find(f'slot: "{m[1]}"')) >= 0 or anew:
                first = use.search(part)
                if first and (anew or first.start() < named):
                    raise Refused(f"which {m[1]!r}")
                anew = True  # From here on it is something else.
                out.append(part)
                last = hi
                continue
            for u in use.finditer(part):
                those = part.endswith("Those(", 0, u.start())
                if not u["once"] and not (those and as_it_was(part, u.end(), m[2])):
                    out += [part[done : u.start()], f'Slot("{new}")']
                    done, found = u.end(), True
            out.append(part[done:])
            last = hi
        if found:
            if f'slot: "{new}"' in text:
                raise Refused(f"what {m[1]!r} is")
            text = f'{text[:end]}, slot: "{new}"{text[end]}{"".join(out)}{text[last:]}'
    return text


TOGETHER.append(where_it_is)
