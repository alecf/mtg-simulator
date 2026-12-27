"""What is left of cards with two faces, and what others share with them: one of two targets and the
other one, creatures that share a type, cards that were put into a graveyard together, and cards that
are exiled until there are enough of them."""

from __future__ import annotations

import re

from mtg_cards.parse import NUM, Refused, Text, last_rule, listing, more, number, rule

from .library import Cards, remember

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


@more(
    "condition",
    rf"(you|defending player|an opponent) controls? (?:at least ({NUM})|({NUM}) or more) (.+?) that share a creature type",
)
def of_one_type(t: Text, m: re.Match[str]) -> str:
    what = listing(t.filters(m[4]))
    n = number(m[2] or m[3])
    if m[1] == "an opponent":
        raise Refused(m[0])
    whose = "You" if m[1] == "you" else t.player(m[1])
    return f"Compare(MostOfOneType(All([{what[1:-1]}, ControlledBy({whose})])), Ge, {n})"


@more(
    "filters", r"(.+?) that shares? a creature type with (the sacrificed creature|it|that creature)"
)
def of_its_type(t: Text, m: re.Match[str]) -> list[str]:
    return [*t.filters(m[1]), f"SharesCreatureType({t.thing(m[2])})"]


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
@rule(r"(?:(you may )?(?:put|return)) (one of (?:them|those cards)) (?:in)?to your hand()")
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


# ---- Exiled until there are enough of them ----


@rule(
    r"(you |each opponent |each player )?exiles? cards from the top of (your|their) library until "
    r"(?:you|they|that player)(?: exiles?| have exiled| has exiled) cards with total mana value "
    r"(\d+) or greater(?: this way)?"
)
def exile_enough(t: Text, m: re.Match[str]) -> list[str]:
    """One card after the other, as long as it isn't enough and there are more."""
    who = {"each opponent ": "Opponents", "each player ": "Players"}.get(m[1] or "", "You")
    if (who == "You") != (m[2] == "your"):
        raise Refused(m[0])
    slot, one, all_ = t.new_slot(), t.new_slot(), t.new_slot()
    of = "You" if who == "You" else f'Slot("{slot}")'
    whose = "" if who == "You" else f"of: {of}"
    theirs = f'Those(Slot("{all_}"), [OwnedBy({of})])'
    again = f"AllOf([Compare(ManaValue({theirs}), Lt, N({m[3]})), Exists([In(Library), OwnedBy({of})])])"
    process = (
        f'Process(does: [Move(what: Top({whose}), to: Exile, slot: "{one}"), '
        f'Note(what: Each([Slot("{all_}"), Slot("{one}")]), slot: "{all_}")], again: {again})'
    )
    pile = Cards(f'Slot("{all_}")', True, "Exile", who, "exiled")
    remember(t, pile=pile, taken=(), one=pile, chosen=False)
    return [process if who == "You" else f'ForEach(what: {who}, slot: "{slot}", do: [{process}])']


# ---- The same, said in another order ----


@last_rule(r"return from your graveyard to (the battlefield|your hand) ([^.]+)")
def from_there(t: Text, m: re.Match[str]) -> list[str]:
    return t.effects(f"Return {m[2]} from your graveyard to {m[1]}.")


@last_rule(r"you may (cast|play) ([^.]+ from your graveyard) this turn(, and [^.]+)?")
def this_turn_from_there(t: Text, m: re.Match[str]) -> list[str]:
    if re.search(r"\b(?:target|that|those|it|them|one)\b|\ban?\b", m[2]) or m[3]:
        raise Refused(m[0])
    return t.effects(f"Until end of turn, you may {m[1]} {m[2]}.")


# ---- Damage by each of them ----


@rule(r"each (.+ you control) deals damage equal to its power to (target [^.]+|that \w+)")
def each_hits(t: Text, m: re.Match[str]) -> list[str]:
    if "other" in m[2]:
        raise Refused(m[0])
    who = f"All({listing(t.filters(m[1]))})"
    return [f'Damage(source: {who}, to: {t.thing(m[2])}, amount: Power(Slot("source")))']
