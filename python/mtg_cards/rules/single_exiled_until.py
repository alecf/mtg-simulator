"""Cards between zones: single cards that nothing else is like."""

from __future__ import annotations

import re

from ..parse import Parser, Refused, Text, line_rule, listing, more, rule
from .discarded_and_replaced import slots
from .library import chooses, first_rule, forget, kind_of
from .spells_and_exile import INSTANT, aim

FREE_COLORS = ", any_mana: true"
PERMANENT = "Not(OneOf([Type(Instant), Type(Sorcery)]))"

# ---- Exiled, and played for a time ----


@first_rule(
    r"(?P<first>exile the top card of your library)\. (?P<if>If you do, )?[Yy]ou may play (?:it|that card) until you exile another card with ~"
)
def until_the_next_one(t: Text, m: re.Match[str]) -> list[str]:
    return the_next_one(t, m["first"])


@first_rule(
    r"you may (exile the top card of your library)\. If you do, you may play that card until you exile another card with ~"
)
def perhaps_until_the_next_one(t: Text, m: re.Match[str]) -> list[str]:
    return [f"May(then: {listing(the_next_one(t, m[1]))})"]


def the_next_one(t: Text, exile: str) -> list[str]:
    """What it has exiled is counted, and one more ends this. [CR 607.2a, 611.2b]"""
    one, many = slots(t, 2)
    forget(t)
    return [
        f'Move(what: Top(), to: Exile, slot: "{one}")',
        f'If(cond: Is(Slot("{one}"), []), then: [Note(what: Slot("{one}"), slot: "one after the other"), '
        f'Link("one after the other"), Remember(slot: "{many}", value: Count(Linked("one after the other"))), '
        f'Rules(rules: [MayPlay(what: Slot("{one}"))], '
        f'until: While(Compare(Count(Linked("one after the other")), Le, Stored("{many}"))))])',
    ]


@first_rule(
    r"each opponent who has three or more poison counters exiles the top card of their library face down\. You may look at and play those cards for as "
    r"long as they remain exiled, and you may spend mana as though it were mana of any color to cast those spells"
)
def from_the_corrupted(t: Text, m: re.Match[str]) -> list[str]:
    [slot] = slots(t, 1)
    forget(t)
    who = 'All([Opponent, CounterCount("poison", Ge, N(3))])'
    return [
        f'Move(what: Top(of: {who}), to: Exile, face_down: (), slot: "{slot}")',
        *seen_and_played(slot, f'Slot("{slot}")'),
    ]


@first_rule(
    r"exile the bottom card of each opponent's library face down\. For as long as those cards remain exiled, you may look at them, you may cast permanent "
    r"spells from among them, and you may spend mana as though it were mana of any color to cast those spells"
)
def from_the_bottom(t: Text, m: re.Match[str]) -> list[str]:
    [slot] = slots(t, 1)
    forget(t)
    return [
        f'Move(what: Bottom(of: Opponents), to: Exile, face_down: (), slot: "{slot}")',
        *seen_and_played(slot, f'Those(Slot("{slot}"), [{PERMANENT}, Not(Type(Land))])'),
    ]


def seen_and_played(slot: str, which: str) -> list[str]:
    mana = f'AnyMana(of: Some(Spells(cast_by: Some(You), what: [Among(Now(Slot("{slot}")))])), colors_only: true)'
    rules = f'[Shows(what: Slot("{slot}"), to: You), MayPlay(what: {which}), {mana}]'
    return [f"Rules(rules: {rules}, until: Forever)"]


# ---- What was put into the graveyard as you surveiled ----


@first_rule(
    r"surveil 1\. If you put an? (.*?)card (with mana value less than or equal to the amount of life you gained this turn )?into your graveyard this way, "
    r"put that card into your hand"
)
def surveiled(t: Text, m: re.Match[str]) -> list[str]:
    """Only a card that went from the library to the graveyard was put there this way. [CR 701.25a]"""
    kinds = {"noncreature, nonland ": ["Not(Type(Creature))", "Not(Type(Land))"], "": []}
    if m[1] not in kinds or bool(m[1]) == bool(m[2]):
        raise Refused(m[0])
    f = kinds[m[1]]
    if m[2]:
        f = ["ManaValue(Le, HowMuch(when: GainsLife(who: You)))"]
    top, put = slots(t, 2)
    forget(t)
    return [
        f'Note(what: Top(), slot: "{top}")',
        "Act(act: Surveil, count: N(1))",
        f'Move(what: Those(Now(Slot("{top}")), {listing(["In(Graveyard)", *f])}), to: Hand, slot: "{put}")',
    ]


# ---- One after the other ----


@line_rule(
    r"You may reveal this card from your opening hand\. If you do, at the beginning of your first upkeep, look at the top (\w+) cards of your library\. "
    r"You may put one of those cards back on top of your library\. Exile the rest\."
)
def devoured_at_first(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 103.6b]"""
    n = Text(p).amount(m[1])
    one = '[In(Library), Among(Slot("top"))]'
    body = (
        f'(effects: [Note(what: Top(count: {n}), slot: "top"), Reveal(what: Slot("top"), to: You), '
        f'Choose(from: {one}, min: N(0), slot: "kept"), '
        'Move(what: Those(Slot("top"), [Not(Among(Slot("kept")))]), to: Exile)])'
    )
    return [
        "OpeningHand(effects: [Reveal(what: This), "
        f"Delayed(ability: (when: Step(step: Upkeep, whose: You), body: {body}))])"
    ]


# ---- Turned face up in exile ----


@first_rule(
    r"turn the exiled card face up\. If it's a creature card, put it onto the battlefield under your control"
)
def hatched(t: Text, m: re.Match[str]) -> list[str]:
    [slot] = slots(t, 1)
    forget(t)
    return [
        # Only what is on the battlefield is ever turned face up; exiled again, it lies there face up.
        f'Move(what: Those(Linked("exiled"), [In(Exile)]), to: Exile, slot: "{slot}")',
        f'Move(what: Those(Slot("{slot}"), [Type(Creature)]), to: Battlefield, under: You)',
    ]


@first_rule(
    r"each player turns face up all cards they own exiled with ~, then puts all permanent cards among them onto the battlefield"
)
def let_out(t: Text, m: re.Match[str]) -> list[str]:
    [slot] = slots(t, 1)
    forget(t)
    return [
        # Only what is on the battlefield is ever turned face up; exiled again, it lies there face up.
        f'Move(what: Those(Linked("exiled"), [In(Exile)]), to: Exile, slot: "{slot}")',
        f'Move(what: Those(Slot("{slot}"), [{PERMANENT}]), to: Battlefield, under: Owner)',
    ]


# ---- Assimilated ----


@first_rule(
    r"assimilate (?:target creature card from a graveyard|(a creature card) exiled with it)"
)
def assimilates(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 701.72]"""
    if not m[1]:
        ref = aim(t, "Type(Creature), In(Graveyard)")
        forget(t)
        return [f"Act(act: Assimilate, what: {ref})"]
    [slot] = slots(t, 1)
    forget(t)
    f = ["In(Exile)", 'Among(Linked("exiled"))', *kind_of(t, "creature card")]
    return [
        chooses("You", f, "N(1)", "N(1)", slot, False, False),
        f'Act(act: Assimilate, what: Slot("{slot}"))',
    ]


@more("target", r"target card you don't own in exile that has an Adventure")
def not_yours(t: Text, m: re.Match[str]) -> str:
    return aim(t, "In(Exile), Not(OwnedBy(You)), HasAdventure")


# ---- Until it is over ----


@rule(r"each opponent can't cast instant or sorcery spells during that player's next turn")
def silenced(t: Text, m: re.Match[str]) -> list[str]:
    """The turn that it is now, if it is theirs, isn't their next one."""
    one, turn = slots(t, 2)
    during = (
        f'AllOf([TurnOf(Slot("{one}")), Compare(TurnsTaken(Slot("{one}")), Gt, Stored("{turn}"))])'
    )
    no = f'Cant(what: Use(Spells(cast_by: Slot("{one}"), what: [{INSTANT}])), only_if: {during})'
    return [
        f'ForEach(what: Opponents, slot: "{one}", do: [Remember(slot: "{turn}", value: TurnsTaken(Slot("{one}"))), '
        f'Rules(rules: [{no}], until: EndOfNextTurn(Slot("{one}")))])'
    ]


@first_rule(
    r"return target creature card from an opponent's graveyard to the battlefield under their control with a duty counter on it\. For as long as that "
    r"creature has a duty counter on it, it is goaded, can't attack you or a permanent you control, and can't block creatures you control"
)
def bound(t: Text, m: re.Match[str]) -> list[str]:
    ref, [slot] = aim(t, "Type(Creature), In(Graveyard), OwnedBy(Opponents)"), slots(t, 1)
    forget(t)
    it = f'Slot("{slot}")'
    still = f'until: While(Is({it}, [HasCounter("duty")]))'
    mine = "Each([You, All([ControlledBy(You)])])"
    return [
        f'Move(what: {ref}, to: Battlefield, under: Owner, counters: [("duty", N(1))], slot: "{slot}")',
        f"Lasting(what: {it}, does: [Goaded], {still})",
        f"Rules(rules: [Cant(what: Attack(what: [Among({it})], whom: {mine})), "
        f"Cant(what: Block(what: [Among({it})], whom: [Type(Creature), ControlledBy(You)]))], {still})",
    ]
