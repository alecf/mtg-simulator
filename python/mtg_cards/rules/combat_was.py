"""What was so of something before it was destroyed, exiled, returned or countered: "Destroy target
creature. If that creature was a Human, draw a card." The last that was known of it tells.
[CR 608.2h]"""

from __future__ import annotations

import re

from ..parse import AFTER, LEAVES, Refused, Text, listing, more, one_of, other_kind, refers, rule
from .combat_if_so import FIGHTING

GONE = re.compile(
    r"(?:Move\(what: |Destroy\(|DestroyForGood\(|Counter\(|ExileUntilLeaves\((?:what: )?)"
    r"(Target\(\d+\))"
)
KIND = r"it|that (?:creature|permanent|land|artifact|enchantment|planeswalker|spell|card)"


def left(t: Text, clause: str, found: list[str]) -> None:
    """Remembers which target was moved last, as long as nothing else is spoken of."""
    gone = {m[1] for f in found if (m := GONE.match(f)) and "to: Battlefield" not in f}
    about = refers(str(found))
    if len(gone) == 1 and about == gone:
        t.notes["left"] = gone.pop()
    elif about or gone or "Create(" in str(found) or "~" in clause:
        t.notes.pop("left", None)


AFTER.append(left)


def which_left(t: Text, said: str) -> str:
    """The one that isn't where it was."""
    if ref := t.notes.get("left"):
        i = int(str(ref)[7:-1])
        if t.players[i] or (said != "it" and other_kind(said, t.targets[i])):
            raise Refused(said)
        return str(ref)
    dies = t.when.startswith("Moves(") and "from: Battlefield" in t.when and not t.together
    if not dies or said in ("that spell", "that card"):
        raise Refused(f"which one was {said!r}")
    if said == "it" and (t.it != "Triggering" or not t.moved or t.unclear):
        raise Refused(f"which one was {said!r}")
    if any(not p and not other_kind(said, x) for p, x in zip(t.players, t.targets, strict=True)):
        raise Refused(f"which one was {said!r}")
    return "Triggering"


@more("condition", rf"({KIND}) (was|had|wasn't|was not|didn't have|had no) (.+)")
def it_was(t: Text, m: re.Match[str]) -> str:
    ref = which_left(t, m[1])
    if ref.startswith("Target") and "max: " in t.targets[int(ref[7:-1])]:
        raise Refused(f"which one was {m[1]!r}")
    no = m[2] not in ("was", "had")
    if no and ref.startswith("Target") and "min: " in t.targets[int(ref[7:-1])]:
        raise Refused("perhaps there is none")
    noun = "permanent" if m[1] == "it" else m[1].removeprefix("that ")
    if re.fullmatch(r"dealt (?:(?:non)?combat )?damage this turn", m[3]):
        like = t.filters(f"creature that was {m[3]}")[1:]
    elif re.fullmatch(r"(?:power|toughness|mana value) .+", m[3]):
        like = t.filters(f"{noun if noun not in ('spell', 'card') else 'permanent'} with {m[3]}")
        like = [f for f in like if not f.startswith("Type(")]
    elif m[2] in ("had", "didn't have", "had no"):
        like = t.has_got(m[3])
    elif two := re.fullmatch(r"(\w+) or (\w+)", m[3]):
        said = [t.adjective(two[1]), t.adjective(two[2])]
        if None in said:
            raise Refused(m[3])
        like = [f"OneOf([{said[0]}, {said[1]}])"]
    elif m[3] == "legendary":
        like = ["Supertype(Legendary)"]
    else:
        like = t.is_like(m[3], m[1])
    if FIGHTING.search(str(like)):
        raise Refused(f"what it did in combat, which nobody knows any longer: {m[0]!r}")
    if any("Other" in f and "to: Other" not in f for f in like):
        raise Refused(m[3])
    found = f"Is({ref}, {listing(like)})"
    return f"Not({found})" if no else found


@rule(
    rf"((?:[^.\"]+\. )?[^.\"]+)\. If ({KIND}) (was|wasn't) "
    r"(attacking|blocking|blocked|unblocked|attacking or blocking), ([^.\"]+)"
)
def it_was_fighting(t: Text, m: re.Match[str]) -> list[str]:
    """Whether it attacks is noted before it leaves, as nothing tells it afterwards."""
    first = t.effects(m[1] + ".")
    ref = which_left(t, m[2])
    there = [i for i, f in enumerate(first) if (gone := GONE.match(f)) and gone[1] == ref]
    if len(there) != 1 or m[3] == "wasn't" and "min: " in t.targets[int(ref[7:-1])]:
        raise Refused(m[0])
    said = [t.adjective(w) for w in m[4].split(" or ")]
    slot = t.new_slot()
    like = one_of([str(f) for f in said])
    note = f'Note(what: Those({ref}, [{like}]), slot: "{slot}")'
    was = f'Compare(Count(Slot("{slot}")), Ge, N(1))'
    t.unclear = True
    then = t.effects(m[5] + ".")
    cond = was if m[3] == "was" else f"Not({was})"
    return [
        *first[: there[0]], note, *first[there[0] :], f"If(cond: {cond}, then: {listing(then)})"
    ]  # fmt: skip


@rule(r"(?:its|that [a-z]+'s) controller sacrifices another ([^.,]+?)(?: of their choice)?")
def another_one(t: Text, m: re.Match[str]) -> list[str]:
    """Not the one that could not be destroyed."""
    ref = which_left(t, "it")
    what = [*t.filters(m[1]), f"Not(Among({ref}))"]
    return [f"Sacrifice(who: Controller({ref}), what: {listing(what)})"]


#: What brings up others, that "it" could be as well.
BRINGS = ("Create(", "Search(", "Reveal(", "Mill(", "ExileTop", "Copy(", "May(", "If(", "Choose(")


def newest(t: Text, clause: str, found: list[str]) -> None:
    """ "Mill a card. Put a +1/+1 counter on target creature. It gains trample until end of turn":
    "it" is the target of the sentence before, whatever else there was earlier."""
    ref, about = t.notes.get("newest"), refers(str(found))
    if ref and (about != {ref} or "~" in clause or str(found[0]).startswith(BRINGS)):
        t.known_as = {k: v for k, v in t.known_as.items() if v != ref}
        del t.notes["newest"]
    last = clause.rpartition(". ")[2]
    if not t.targets or t.players[-1] or "max" in t.targets[-1] or len(found) != 1:
        return
    ref = f"Target({len(t.targets) - 1})"
    if (
        about != {ref}
        or len(re.findall(r"\btarget\b", last)) != 1
        or re.search(r"~|\bthat\b|\bits?\b", last)
        or found[0].startswith((*LEAVES, *BRINGS))
    ):
        return
    said = [
        w
        for w in ("creature", "permanent", "land", "artifact")
        if f"Type({w.title()})" in t.targets[-1]
    ]
    t.notes["newest"] = ref
    t.known_as = {**t.known_as, **{w: ref for w in ("it", *(f"that {s}" for s in said))}}


AFTER.append(newest)
