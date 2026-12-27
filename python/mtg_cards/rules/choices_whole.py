"""Sentences that few cards have, each read as a whole. The patterns are as wide as what is said
stays the same."""

from __future__ import annotations

import re

from ..parse import Refused, Text, more, number, rule
from .choices_players import CHOSEN, EACH

CREATURE = "Type(Creature)"


def first(t: Text, said: str) -> None:
    """Nothing before it has targets, and the source of the ability is meant by its name."""
    if t.targets or "~" in said and t.it not in (None, "This", "Triggering"):
        raise Refused(said)


def aim(t: Text, *what: str, more_: str = "") -> None:
    t.targets.append(f"(what: [{', '.join(what)}]{more_})")
    t.players.append(False)


# ---- Cards in a hand ----


@rule(r"(target opponent|target player) discards half the cards in their hand, rounded up")
def half_a_hand(t: Text, m: re.Match[str]) -> list[str]:
    who = t.player(m[1])
    return [f"Discard(who: {who}, count: Half(of: HandSize({who}), up: true))"]


# ---- Spells and abilities ----


@rule(
    r"copy it\. You may choose new targets for the copy\. If it's a permanent spell, the copy gains haste and "
    r"\"At the beginning of the end step, sacrifice (?:this permanent|~)\.\""
)
def fleeting_copy(t: Text, m: re.Match[str]) -> list[str]:
    if t.it != "Triggering" or not t.when.startswith("Casts("):
        raise Refused(m[0])
    ends = "Triggered(when: Step(step: End, whose: Players), body: (effects: [Sacrifice(who: You, what: [This])]))"
    return [
        "If(cond: Is(Triggering, [Not(OneOf([Type(Instant), Type(Sorcery)]))]), then: ["
        f"Copy(what: Triggering, new_targets: true, except: [Is([Gain([Keyword(Haste), {ends}])])])], "
        "or_else: [Copy(what: Triggering, new_targets: true)])"
    ]


@rule(r"you may exchange control of ~ and that spell\. If you do, you may choose new targets for the spell")  # fmt: skip
def exchanged_for_spell(t: Text, m: re.Match[str]) -> list[str]:
    if not t.when.startswith("Casts(who: Opponents"):
        raise Refused(m[0])
    return [
        'May(then: [ExchangeControl(what: Each([This, Triggering]), slot: "exchanged"), '
        'If(cond: Is(Slot("exchanged"), []), then: [ChangeTargets(what: Triggering, how: New)])])'
    ]


# ---- Tokens and copies ----


# ---- What each player's library or permanents give ----

NONLAND = "Not(Type(Land))"


def all_exile(who: str, until: str) -> str:
    """Every player's last card is in "last", all the cards are in "exiled ones"."""
    return (
        f'ForEach(what: {who}, slot: "p", do: ['
        f'ExileUntil(who: {EACH}, until: [{until}], slot: "one", all: "some"), '
        'Note(what: Each([Slot("last"), Slot("one")]), slot: "last"), '
        'Note(what: Each([Slot("exiled ones"), Slot("some")]), slot: "exiled ones")])'
    )


@rule(
    r"each player exiles cards from the top of their library until they exile a nonland card\. An opponent chooses a "
    r"nonland card exiled this way\. You may cast up to two spells from among the other cards exiled this way without "
    r"paying their mana costs"
)
def but_one_of_them(t: Text, m: re.Match[str]) -> list[str]:
    t.unclear = True
    rest = 'Those(Slot("exiled ones"), [In(Exile), Not(Among(Slot("not this")))])'
    return [
        all_exile("Players", NONLAND),
        'Choose(from: [Opponent], slot: "opponent")',
        f'Choose(who: Slot("opponent"), from: [In(Exile), {NONLAND}, Among(Slot("exiled ones"))], slot: "not this")',
        f"CastFree(what: {rest})",
        f"CastFree(what: {rest})",
    ]


@rule(
    r"any number of target opponents each sacrifice a creature with the greatest power among creatures that player "
    r"controls and lose (\d) life"
)
def greatest_of_targets(t: Text, m: re.Match[str]) -> list[str]:
    first(t, m[0])
    found = t.effects("Each opponent sacrifices a creature they control with the greatest power.")
    t.targets.append("(what: [Opponent], min: N(0), max: N(99))")
    t.players.append(True)
    return [
        *(f.replace("Opponents", "Target(0)") for f in found),
        f"LoseLife(who: Target(0), amount: N({m[1]}))",
    ]


# ---- Targets ----


@rule(r"put an? (\S+) counter on each of any number of target creatures and an? (\S+) counter on each of any number of target artifacts")  # fmt: skip
def both_kinds(t: Text, m: re.Match[str]) -> list[str]:
    first(t, m[0])
    if (m[1], m[2]) != ("+1/+1", "charge"):
        raise Refused(m[0])
    for kind in (CREATURE, "Type(Artifact)"):
        aim(t, kind, more_=", min: N(0), max: N(99)")
    t.unclear = True
    return [f'PutCounters(kind: "{c}", on: Target({i}))' for i, c in enumerate(m.groups())]


@rule(r"that player gets (two|three) rad counters if they don't have any rad counters\. Otherwise, proliferate")  # fmt: skip
def rad_or_more(t: Text, m: re.Match[str]) -> list[str]:
    who = t.player("that player")
    return [
        f'If(cond: Is({who}, [CounterCount("rad", Ge, N(1))]), then: [Act(act: Proliferate)], '
        f'or_else: [PutCounters(kind: "rad", count: {number(m[1])}, on: {who})])'
    ]


# ---- Words ----

KINDS = ("artifact", "creature", "land")


@rule(
    r"choose artifact, creature, or land\. Tap all untapped permanents of the chosen type target player controls, or "
    r"untap all tapped permanents of that type that player controls"
)
def turnabout(t: Text, m: re.Match[str]) -> list[str]:
    first(t, m[0])
    t.player("target player")
    does = []
    for k in KINDS:
        what = f"All([Type({k.title()}), ControlledBy(Target(0))])"
        does.append(
            f'If(cond: Chose("kind", "{k}"), then: [If(cond: Chose("way", "tap"), then: [Tap({what})], '
            f"or_else: [Untap({what})])])"
        )
    return [
        f'ChooseWord(from: Named([{", ".join(chr(34) + k + chr(34) for k in KINDS)}]), slot: "kind")',
        'ChooseWord(from: Named(["tap", "untap"]), slot: "way")',
        *does,
    ]


@more(
    "static",
    r"If you would draw a card, you may instead choose land or nonland and reveal cards from the top of your library "
    r"until you reveal a card of the chosen kind\. Put that card into your hand and put all other cards revealed this "
    r"way on the bottom of your library in any order\.",
)
def abundance(t: object, m: re.Match[str]) -> list[str]:
    def find(what: str) -> str:
        return (
            f'Note(what: TopUntil(what: [{what}]), slot: "it"), Reveal(what: Slot("it")), '
            f'Move(what: Those(Slot("it"), [{what}]), to: Hand), '
            f'Move(what: Those(Slot("it"), [Not({what})]), to: Library, bottom: true)'
        )

    does = (
        'ChooseWord(from: Named(["land", "nonland"]), slot: "kind"), '
        f'If(cond: Chose("kind", "land"), then: [{find("Type(Land)")}], or_else: [{find(NONLAND)}])'
    )
    return [f"Replace(would: Draw(who: You), may: true, does: [Do([{does}])])"]


@rule(
    r"choose a creature type\. Return up to two creature cards of that type from your graveyard to the battlefield\. "
    r"If this spell was foretold, return all creature cards of that type from your graveyard to the battlefield instead"
)
def haunting(t: Text, m: re.Match[str]) -> list[str]:
    what = f'[{CREATURE}, In(Graveyard), OwnedBy(You), Chosen("type")]'
    return [
        'ChooseWord(from: Any(CreatureType), slot: "type")',
        f"If(cond: Was(Foretold), then: [Move(what: All({what}), to: Battlefield)], or_else: ["
        f'Choose(from: {what}, min: N(0), max: N(2), slot: "chosen"), Move(what: {CHOSEN}, to: Battlefield)])',
    ]
