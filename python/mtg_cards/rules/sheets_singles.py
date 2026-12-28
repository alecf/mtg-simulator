"""Wordings that few cards share, most of them on cards with two faces, Sagas, Rooms, and Vehicles."""

from __future__ import annotations

import re

from mtg_cards.parse import NUM, Refused, Text, listing, more, number, rule

from .library import Cards, kind_of, known, remember
from .library_play import LONG, THESE, exiled, may_play
from .triggers_delayed import later

IT = r"(?:it|that card|that creature|the card)"

# ---- What is played for a time ----


@rule(
    rf"you may cast (?:(.+?) )?spells from among (?:{THESE}) ({LONG}) without paying their mana costs"
)
def free_for_a_time(t: Text, m: re.Match[str]) -> list[str]:
    cards = exiled(t, "those cards")
    return may_play(t, cards, False, m[2], None, True, kind_of(t, f"{m[1]} cards") if m[1] else [])


@rule(rf"you may (play|cast) ({THESE}) for as long as you control ~")
def while_you_have_this(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 611.2b]: it lasts as long as that is so."""
    if t.this_left:
        raise Refused(m[0])
    [rules] = may_play(t, exiled(t, m[2]), m[1] == "play", "this turn", None, False, [])
    return [rules.removesuffix(")") + ", until: While(Exists([This, ControlledBy(You)])))"]


# ---- Cards taken from somewhere ----


def with_counters(t: Text, before: str, cond: str, n: str, kind: str) -> list[str]:
    """What was put onto the battlefield by the sentence before, with counters if it is like that.
    [CR 614.1c]"""
    found = t.effects(f"{before}.")
    at = [i for i, f in enumerate(found) if "to: Battlefield" in f]
    if not at or "counters:" in found[at[-1]] or found[at[-1]].count("to: Battlefield") != 1:
        raise Refused(before)
    one = found[at[-1]]
    move = re.search(r'Move\(what: (Slot\("[^"]+"\)), to: Battlefield[^()]*\)', one)
    if not move or t.targets:
        raise Refused(before)
    if m := re.fullmatch(r"(?:its|that card's) mana cost contains \{X\}", cond):
        like = ["HasX"]
    elif m := re.fullmatch(r"(?:it|that card) (?:has|is|was) (.+)|it's (.+)", cond):
        said = (m[1] or m[2]).removesuffix(" card")
        has = " has " in cond
        like = kind_of(t, f"card with {said}" if has else f"{re.sub('^an? ', '', said)} card")
    else:
        raise Refused(cond)
    more_ = move[0][:-1] + f', counters: [("{kind}", {n})])'
    either = f"If(cond: Is({move[1]}, {listing(like)}), then: [{more_}], or_else: [{move[0]}])"
    found[at[-1]] = one.replace(move[0], either)
    return found


def enters_with(t: Text, m: re.Match[str]) -> list[str]:
    return with_counters(t, m[1], m[2], number(m[3]) if m[3] else "N(1)", m[4])


@rule(r"if (?:it|that card)'s (an? .+?) card, you may reveal it and put it into your hand")
def reveal_and_take(t: Text, m: re.Match[str]) -> list[str]:
    """With what is asked after it: whether that was done."""
    cards = known(t, "that card")
    if not cards or cards.zone != "Library":
        raise Refused(m[0])
    like = kind_of(t, re.sub("^an? ", "", m[1]) + " card")
    slot = t.new_slot()
    hand = Cards(f'Slot("{slot}")', False, "Hand", "You", "put")
    t.notes["taken"] = slot
    remember(t, one=hand, pile=hand, chosen=True)
    return [
        f"If(cond: Is({cards.ref}, {listing(like)}), then: [May(then: [Reveal(what: {cards.ref}), "
        f'Move(what: {cards.ref}, to: Hand, slot: "{slot}")])])'
    ]


# ---- Counters, copies, and control ----


@rule(
    r"(create a (?:tapped and attacking )?token that's a copy of [^.]*\btarget [^.]+)\. If that creature is "
    r"(an? [^.]+), create two of those tokens instead"
)
def two_copies(t: Text, m: re.Match[str]) -> list[str]:
    [one] = t.effects(f"{m[1]}.")
    if len(t.targets) != 1 or "count:" in one or not one.startswith("Create("):
        raise Refused(m[1])
    like = t.filters(re.sub("^an? ", "", m[2]))
    two = one.replace("Create(", "Create(count: N(2), ", 1)
    return [f"If(cond: Is(Target(0), {listing(like)}), then: [{two}], or_else: [{one}])"]


@rule(rf"put up to ({NUM}) ([+-]\d/[+-]\d|[a-z]+) counters on (it|~|that \w+)")
def up_to_so_many(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    return [
        f'ChooseNumber(min: 0, max: {number(m[1])}, slot: "{slot}")',
        f'PutCounters(kind: "{m[2]}", count: Stored("{slot}"), on: {t.thing(m[3])})',
    ]


@rule(r"(whenever|when) ([^.]+?) this combat, (.+)")
def this_combat(t: Text, m: re.Match[str]) -> list[str]:
    return later(t, m[1].title(), m[2], m[3], "until: EndOfCombat")


@rule(
    r"(it|that (?:creature|permanent)|they|those \w+) can't phase in for as long as you control ~"
)
def stays_out(t: Text, m: re.Match[str]) -> list[str]:
    what = "Target(0)" if len(t.targets) == 1 and "max" not in t.targets[0] else t.thing(m[1])
    return [
        f"Rules(rules: [Cant(what: PhaseIn([Among({what})]))], "
        "until: While(Exists([This, ControlledBy(You)])))"
    ]


@rule(r"convert ~")
def convert_this(t: Text, m: re.Match[str]) -> list[str]:
    """It is still there, whatever else has moved."""
    if not t.moved or "This" in t.when or t.this_left:
        raise Refused(m[0])
    return ["Transform(This)"]


@rule(r"return each of them to the battlefield( with .+? counters? on )it( [^.]+)?")
def return_each(t: Text, m: re.Match[str]) -> list[str]:
    return t.effects(f"Return them to the battlefield{m[1]}each of them{m[2] or ''}.")


# ---- What things are like ----


@more(
    "filters",
    r"(.+? cards?) with (mutate|cycling|flashback|morph|disguise|unearth|foretell|suspend)( (?:in|from) .+)?",
)
def with_that_word(t: Text, m: re.Match[str]) -> list[str]:
    return [*t.filters(m[1] + (m[3] or "")), f"Has({m[2].title()})"]


@rule(
    r"(search your library for an? \w+ card) that doesn't have the same name as (an? [^,]+)(, .+)"
)
def find_unlike(t: Text, m: re.Match[str]) -> list[str]:
    those = listing(t.filters(re.sub("^an? ", "", m[2])))
    found = t.effects(m[1] + m[3] + ".")
    if str(found).count("Search(what: [") != 1:
        raise Refused(m[0])
    return [
        f.replace("Search(what: [", f"Search(what: [OtherNameThan(All({those})), ") for f in found
    ]


@more(
    "static",
    r"~ has ([a-z ]+) as long as an exiled card used to craft it has \1\. The same is true for (.+)\.",
)
def like_what_it_is_made_of(p: object, m: re.Match[str]) -> list[str]:
    words = [m[1], *re.split(r", and |, ", m[2])]
    if not all(re.fullmatch(r"[a-z ]+", w) for w in words):
        raise Refused(m[0])
    names = ", ".join(w.title().replace(" ", "") for w in words)
    return [f"Static(does: [GainLike(words: [{names}], from: CraftedWith)])"]
