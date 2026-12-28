"""What the words of an effect mean after an event: how many "that many" are, which of two creatures
"that creature" is, and whose spell it was."""

import re

from ..parse import AFTER_EVENT, Refused, Text, more, rule

#: "It", before there is a target that it could be as well.
SAID_FIRST = re.compile(r"(?:(?!\btarget\b).)*?\bit\b")

OTHER = "TriggeringOther"


def how_many(t: Text, event: str, effect: str) -> None:
    """After "one or more", "that many" is how many there were."""
    if t.when.startswith("AttacksWith(") or t.together and t.when.startswith("Attacks("):
        t.group = t.group or "Triggering"  # "They" are those that attack.
    if t.much or "one or more " not in event:
        return
    if (
        re.match(r"CountersPut\((?!.*\bnth:)", t.when)
        and not t.together
        or t.when.startswith("AttacksWith(who: You")
    ):
        t.much = "TriggeringAmount"
    elif t.together and re.match(r"(?:Moves|Attacks)\(|\w+\(who: You\b", t.when):
        t.much = "Count(Triggering)"


AFTER_EVENT.append(how_many)


def about_itself(t: Text, event: str, effect: str) -> None:
    """ "When you cycle this card, you may have it deal 1 damage to any target"."""
    if event == "you cycle this card" and t.it is None and SAID_FIRST.match(effect):
        t.it, t.moved = "This", True


AFTER_EVENT.append(about_itself)


#: Two that meet, and the kind of the second.
MEET = re.compile(
    r"(.+?) (?:(?:deals|is dealt) (?:combat )?damage (?:to|by)|blocks|becomes blocked by|"
    r"blocks or becomes blocked by) (?:an?|another|one or more) (?:.*?)\b(creature|planeswalker|[A-Z][a-z]+)"
    r"(?: .*)?"
)


def which_of_them(t: Text, event: str, effect: str) -> None:
    """ "Whenever a Sliver deals combat damage to a creature, destroy that creature": it isn't the
    Sliver. After "a creature deals damage to a creature" it could be either."""
    if t.unclear and t.when.startswith("Attacks(") and not t.together and t.it == "Triggering":
        # Whom it attacks is a player, or no creature.
        t.known_as.setdefault("that creature", "Triggering")
    m = MEET.fullmatch(event)
    if not m or t.together or t.when.startswith("AnyOf(") and "Moves(" in t.when:
        return
    if not re.match(r"(?:AnyOf\(\[)?(?:Damage|Blocks|BecomesBlocked)\(", t.when):
        return
    first, second = m[1], m[2]
    t.known_as["the other creature"] = OTHER
    if (
        re.search(r"(?<!enchanted )(?<!equipped )\bcreatures?\b", first)
        and second != "planeswalker"
    ):
        return
    if re.search(r"\btarget (?:[a-z]+ )*(?:creature|planeswalker)", effect):
        return
    word = "planeswalker" if second == "planeswalker" else "creature"
    if first != "~":
        t.known_as.setdefault(f"that {word}", OTHER)


AFTER_EVENT.append(which_of_them)


def by_its_type(t: Text, event: str, effect: str) -> None:
    """ "Whenever a Sliver becomes blocked, that Sliver ..."."""
    m = re.match(r"(?:an?|another) (?:[a-z]+ )*([A-Z][a-z]+)(?: you control)? [a-z]+s\b", event)
    if m and t.it == "Triggering" and not t.together:
        t.known_as.setdefault(f"that {m[1]}", "Triggering")


AFTER_EVENT.append(by_its_type)


@more("thing", r"that planeswalker|that [A-Z][a-z]+|the other creature")
def the_other(t: Text, m: re.Match[str]) -> str:
    if m[0] not in t.known_as:
        raise Refused(m[0])
    return t.known_as[m[0]]


@more("player", r"that spell(?: or ability)?'s controller")
def whose_spell(t: Text, m: re.Match[str]) -> str:
    """Of the spell that something became the target of."""
    if not t.when.startswith("Targeted(") or t.targets:
        raise Refused(m[0])
    return f"Controller({OTHER})"


@rule(r"(destroy|tap|untap|exile) both creatures( at end of combat)?")
def both_of_them(t: Text, m: re.Match[str]) -> list[str]:
    if t.known_as.get("the other creature") != OTHER or t.targets:
        raise Refused(m[0])
    both = f"Each([Triggering, {OTHER}])"
    done = {
        "destroy": f"Destroy({both})", "tap": f"Tap({both})", "untap": f"Untap({both})",
        "exile": f"Move(what: {both}, to: Exile)",
    }[m[1]]  # fmt: skip
    if not m[2]:
        return [done]
    later = done.replace(both, 'Slot("both")')
    return [
        f'Note(what: {both}, slot: "both")',
        f"Delayed(ability: (when: Step(step: EndCombat, whose: Players), body: (effects: [{later}])))",
    ]
