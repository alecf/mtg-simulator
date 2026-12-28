"""Spells that are cast while an ability resolves: which ones, from where, for what, and what happens
to those that were cast, or if none was. [CR 608.2g]"""

from __future__ import annotations

import re

from mtg_cards.parse import NUM, Refused, Text, listing, number, rule

from .combat_counter import that_one
from .library import kind_of, known, perhaps_taken, remember

#: What the spell may be like, said of its mana value.
WORTH = (
    r"with (?:equal or lesser mana value|lesser mana value|"
    rf"mana value (?:(?:{NUM}|X)(?: or less| or greater)?|(?:less than or |greater than or )?equal to [^.,]+?|less than [^.,]+?))"
)
FREELY = r" without paying (?:its|their) mana costs?"
#: What becomes of it afterwards, and what is done if nothing was cast.
AFTER_IT = (
    r"(\. If (?:that spell|a spell cast this way|a spell cast from your graveyard this way|an? [a-z ]+ spell cast this way|it) "
    r"would be put into (?:your|a|its owner's) graveyard(?: this turn)?, exile it instead)?"
    r"(\. If you don't(?: cast (?:it|that card|a spell)(?: this way)?)?, ([^.\"]+))?"
)


def worth(t: Text, said: str) -> str:
    """ "With lesser mana value", "with mana value less than or equal to that damage"."""
    if m := re.fullmatch(r"with (equal or )?lesser mana value", said):
        return f"ManaValue({'Le' if m[1] else 'Lt'}, ManaValue({that_one(t, 'that spell')}))"
    if m := re.fullmatch(rf"with mana value ({NUM}|X)( or less| or greater)?", said):
        how = {None: "Eq", " or less": "Le", " or greater": "Ge"}[m[2]]
        return f"ManaValue({how}, {t.x() if m[1] == 'X' else number(m[1])})"
    m = re.fullmatch(
        r"with mana value (less than or equal to|greater than or equal to|equal to|less than) (.+)",
        said,
    )
    if not m:
        raise Refused(said)
    cmp = {"less than or equal to": "Le", "greater than or equal to": "Ge", "equal to": "Eq"}
    return f"ManaValue({cmp.get(m[1], 'Lt')}, {amount(t, m[2])})"


def amount(t: Text, said: str) -> str:
    if said in ("that damage", "that much damage", "the damage dealt"):
        if not t.when.startswith("Damage("):
            raise Refused(said)
        return "TriggeringAmount"
    if m := re.fullmatch(r"(that spell)'s mana value", said):
        return f"ManaValue({that_one(t, m[1])})"
    if re.search(r"\b(?:it|its|their|they)\b", said):
        raise Refused(f"whose {said!r}")
    return t.value(said)


def cast(
    t: Text, what: str, only: list[str], m: re.Match[str] | None, *, free: bool = True,
    many: bool = False, cost: str = "", mana: str | None = None, after: str | None = None,
    otherwise: str | None = None, cond: str | None = None,
) -> list[str]:  # fmt: skip
    """`what` may be cast. If something is said of it later, those that were cast have a name."""
    out: list[str] = []
    named = bool(after or otherwise or mana)
    if named:
        slot = t.new_slot()
        out.append(f'Note(what: {what}, slot: "{slot}")')
        what = f'Slot("{slot}")'
    rules = []
    if mana:
        colors = ", colors_only: true" if mana == "color" else ""
        rules = [
            f"Rules(rules: [AnyMana(of: Some(Spells(cast_by: Some(You), what: [Among(Now({what}))])){colors})], until: Forever)"
        ]
    if free:
        like = f", only: {listing(only)}" if only else ""
        do = f"CastFree(what: {what}{', any_number: true' if many else ''}{like})"
    else:
        if only or many:
            raise Refused("what it is cast as")
        do = f"CastFor(what: {what}, cost: {cost})" if cost else f"CastPaying(what: {what})"
    out += rules
    out.append(f"If(cond: {cond}, then: [{do}])" if cond else do)
    if after or otherwise:
        done = t.new_slot()
        out.append(f'Note(what: Those(Now({what}), [In(Stack)]), slot: "{done}")')
        this = f'Slot("{done}")'
        if after:
            out.append(
                f"Rules(rules: [Replace(would: Move(what: [Among({this})], from: Stack, to: Graveyard), "
                "does: [To(zone: Exile)])], until: Forever)"
            )
        if otherwise:
            out.append(f"If(cond: Not(Is({this}, [])), then: {listing(t.clause(otherwise))})")
    return out


#: "If it's a spell with mana value less than X", "if that spell's mana value is 8 or less".
THE_SPELL = r"(?:the|that) spell's|its"


def only_if(t: Text, said: str) -> list[str]:
    if m := re.fullmatch(rf"it's an? (?:([a-z ]+) )?spell(?: ({WORTH}))?", said):
        return [*(kind_of(t, f"{m[1]} card") if m[1] else []), *([worth(t, m[2])] if m[2] else [])]
    m = re.fullmatch(rf"(?:{THE_SPELL}) mana value is (.+)", said)
    if not m:
        raise Refused(said)
    if m[1] in ("odd", "even"):
        return ["EvenManaValue" if m[1] == "even" else "Not(EvenManaValue)"]
    return [
        worth(
            t, f"with mana value {m[1].replace('equal to or less than', 'less than or equal to')}"
        )
    ]


@rule(
    r"you may cast (it|that card|the exiled card|the revealed card)(?: without paying its mana cost)"
    rf" if ([^.\"]+?){AFTER_IT}"
)
def cast_if_like(t: Text, m: re.Match[str]) -> list[str]:
    card = known(t, m[1])
    if not card or card.many or card.zone not in ("Exile", "Library", "Graveyard", "Hand"):
        raise Refused(m[0])
    if not m[2] and not (m[3] or m[4]):
        raise Refused(m[0])  # Others read that.
    only = only_if(t, m[2]) if m[2] else []
    # What is done otherwise is about the card where it still is.
    out = cast(t, card.ref, only, m, after=m[3], otherwise=m[5])
    perhaps_taken(t, card)
    remember(t, chosen=False)
    return out
