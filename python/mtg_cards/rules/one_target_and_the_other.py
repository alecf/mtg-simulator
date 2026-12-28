"""What is left of cards with two faces, and what others share with them: one of two targets and the
other one, creatures that share a type, cards that were put into a graveyard together, and cards that
are exiled until there are enough of them."""

from __future__ import annotations

import re

from mtg_cards.parse import NUM, Refused, Text, last_rule, more, number, rule

# ---- One of two, and the other one ----

THOSE = r"(?:them|those \w+)"


def one_and_other(t: Text, first: str, said: str, who: str) -> list[str]:
    """Somebody chooses one of the targets of the first sentence as this resolves. [CR 608.2d]"""
    if t.targets:
        raise Refused(first)
    before = t.effects(f"{first}.")
    [target] = t.targets if len(t.targets) == 1 else [""]
    if before or "min: N(2), max: N(2)" not in target or t.players != [False]:
        raise Refused(first)
    if "their controller" in who and "SamePlayer" not in target:
        raise Refused(who)
    chooser = "" if who == "you" else "who: Controller(Target(0)), "
    slot, other = t.new_slot(), t.new_slot()
    out = [
        f'Choose({chooser}from: [Among(Target(0))], slot: "{slot}")',
        f'Note(what: Those(Target(0), [Not(Among(Slot("{slot}")))]), slot: "{other}")',
    ]
    for part in re.split(r"(?:,? and |, then |\. )(?=[^.]*\bother\b)", said):
        about = re.search(rf"\bone of {THOSE}|\bthe other(?: \w+)?\b|\bthat creature\b", part)
        if not about or part.count("other") > 1:
            raise Refused(part)
        ref = other if "other" in about[0] else slot
        text = part[: about.start()] + "that creature" + part[about.end() :]
        if re.search(
            r"\b(?:it|its|they|their|them|those|target)\b", re.sub("its owner's", "", text)
        ):
            raise Refused(part)
        u = Text(t.cards, it=f'Slot("{ref}")', slots=t.slots, spell=t.spell)
        u.about = f'Slot("{ref}")'
        if re.fullmatch(r"sacrifices? that creature", text):
            out.append(f'Sacrifice(who: Controller(Slot("{ref}")), what: [Among(Slot("{ref}"))])')
            continue
        out += u.effects(text.replace("that creature", "it") + ".")
        if u.targets:
            raise Refused(part)
        t.slots, t.used_x = u.slots, t.used_x or u.used_x
    return out


@rule(
    rf"(choose two target [^.]+)\. (?:(That player|Their controller) )?(?:chooses? (?:and (?=sacrifices? one)|"
    rf"(?=one of {THOSE}\.)))([^\"]+)"
)
def they_choose(t: Text, m: re.Match[str]) -> list[str]:
    said = re.sub(rf"^one of {THOSE}\. ", "", m[3])
    return one_and_other(t, m[1], said, "their controller" if m[2] else "you")


@rule(rf"(choose two target [^.]+)\. (That player) (sacrifices one of {THOSE}) of their choice")
def they_sacrifice(t: Text, m: re.Match[str]) -> list[str]:
    return one_and_other(t, m[1], m[3], "their controller")


@rule(rf"(choose two target [^.]+)\. ((?:Destroy|Exile|Tap|Untap|Return) one of {THOSE}[^\"]+)")
def you_choose(t: Text, m: re.Match[str]) -> list[str]:
    return one_and_other(t, m[1], m[2][:1].lower() + m[2][1:], "you")


# ---- Creatures that share a type ----


CARD_TYPES = (
    "Artifact", "Battle", "Creature", "Enchantment", "Instant", "Kindred", "Land", "Planeswalker",
    "Sorcery",
)  # fmt: skip


@more(
    "condition", rf"({NUM}) cards that share a card type (?:were|are) (milled|discarded) this way"
)
def of_one_card_type(t: Text, m: re.Match[str]) -> str:
    """For one of the types, there are as many."""
    those = t.thing("those cards")
    if not those.startswith("Slot("):
        raise Refused(m[0])
    n = number(m[1])
    each = (f"Compare(Count(Those({those}, [Type({k})])), Ge, {n})" for k in CARD_TYPES)
    return f"AnyOf([{', '.join(each)}])"


# ---- Cards that were put into a graveyard together ----


@rule(
    r"(?:(you may )?(?:put|return)) (them|those cards|one of them|one of those cards) (?:on)?to the battlefield( tapped)?"
)
def out_of_the_graveyard(t: Text, m: re.Match[str]) -> list[str]:
    """They have become other objects there, which can be found. [CR 400.7]"""
    if not (t.together and re.fullmatch(r"Moves\(.*to: Graveyard\)", t.when)) or t.targets:
        raise Refused(m[0])
    if "OwnedBy(You)" not in t.when:
        raise Refused("under whose control")
    to = "Hand" if "hand" in m[0] else "Battlefield"
    how = ", tapped: true" if m[3] else ""
    if m[2] in ("them", "those cards"):
        out = f"Move(what: Those(Now(Triggering), [In(Graveyard)]), to: {to}{how})"
        return [f"May(then: [{out}])"] if m[1] else [out]
    slot = t.new_slot()
    least = "min: N(0), " if m[1] else ""
    return [
        f'Choose(from: [In(Graveyard), Among(Now(Triggering))], {least}slot: "{slot}")',
        f'Move(what: Slot("{slot}"), to: {to}{how})',
    ]


# ---- The same, said in another order ----


@last_rule(r"return from your graveyard to (the battlefield|your hand) ([^.]+)")
def from_there(t: Text, m: re.Match[str]) -> list[str]:
    return t.effects(f"Return {m[2]} from your graveyard to {m[1]}.")
