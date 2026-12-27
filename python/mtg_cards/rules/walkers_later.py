"""What planeswalkers do until your next turn, when their loyalty abilities can be activated and who
else has them, and what can be done although it isn't the time for it."""

from __future__ import annotations

import re

from ..parse import (
    COUNTERS,
    NUM,
    Parser,
    Refused,
    Text,
    delayed,
    line_rule,
    listing,
    more,
    number,
    rule,
)

# ---- Until your next turn ----


@rule(r"until your next turn, whenever ([^.]+?), (.+)")
def whenever_until_then(t: Text, m: re.Match[str]) -> list[str]:
    return delayed(t, "Whenever", m[1], m[2].rstrip("."), "until: NextTurn(You)")


# ---- Loyalty abilities ----


def those(t: Text, what: str) -> str:
    """Which permanents an ability is about, as filters. Everything there is can't be meant."""
    if what == "~":
        return "[This]"
    if (of := listing(t.filters(what))) == "[]":
        raise Refused(what)
    return of


AS_INSTANT = r"any time you could cast an instant"


@more(
    "static",
    r"[Yy]ou may activate (?:the )?loyalty abilities of ([^.]+?) on any player's turn "
    rf"{AS_INSTANT}\.",
)
def loyalty_as_instant(p: Parser, m: re.Match[str]) -> list[str]:
    return [f"LoyaltyAsInstant({those(Text(p), m[1])})"]


@line_rule(rf"As long as ~ entered this turn, you may activate ~'s loyalty abilities {AS_INSTANT}\.")
def loyalty_as_it_enters(p: Parser, m: re.Match[str]) -> list[str]:
    return [
        "Static(what: [This], only_if: Is(This, [EnteredNow]), "
        "does: [Gain([LoyaltyAsInstant([This])])])"
    ]


@line_rule(r"~ has all loyalty abilities of all other planeswalkers on the battlefield\.")
def has_loyalty_of_others(p: Parser, m: re.Match[str]) -> list[str]:
    return ["Static(what: [This], does: [GainLoyalty(All([Type(Planeswalker), Other]))])"]


@line_rule(r"Each other planeswalker you control has the loyalty abilities of ~\.")
def others_have_loyalty(p: Parser, m: re.Match[str]) -> list[str]:
    others = "Type(Planeswalker), ControlledBy(You), Other"
    return [f"Static(what: [{others}], does: [GainLoyalty(This)])"]


@more("event", rf"(one or more|an?) ({COUNTERS}) counters? (?:is|are) removed from (.+)")
def counters_removed(t: Text, m: re.Match[str]) -> str:
    each = "" if m[1] == "one or more" else ", each: true"
    if not each:
        t.much = "TriggeringAmount"
    return f'CountersRemoved(kind: "{m[2]}", what: {those(t, m[3])}{each})'


# ---- What isn't usually possible, or isn't yet ----


@more(
    "static",
    r"[Yy]ou may activate abilities of ((?:other )?creatures you control) "
    r"as though those creatures had haste\.",
)
def activate_at_once(p: Parser, m: re.Match[str]) -> list[str]:
    return [f"AsThoughHaste(what: {listing(Text(p).filters(m[1]))}, to: [Activate])"]


@more("static", r"[Uu]ntap ([^.]+?) during each other player's untap step\.")
def also_untaps(p: Parser, m: re.Match[str]) -> list[str]:
    return [f"AlsoUntaps({those(Text(p), re.sub(r'^(?:all|each) ', '', m[1]))})"]


@line_rule(r"You can't cast ~ during your first, second, or third turns of the game\.")
def not_so_early(p: Parser, m: re.Match[str]) -> list[str]:
    early = "AllOf([TurnOf(You), Compare(TurnsTaken(You), Le, N(3))])"
    return [f"CastOnlyIf(Not({early}))"]


CAUSED = {
    "discard cards": "Discard",
    "sacrifice permanents": "Sacrifice",
    "search their library": "Search",
}


@more(
    "static",
    r"[Ss]pells and abilities your opponents control can't cause (you|their controller) to "
    rf"({'|'.join(CAUSED)})(?: or ({'|'.join(CAUSED)}))?\.",
)
def causes_nothing(p: Parser, m: re.Match[str]) -> list[str]:
    who = ", who: You" if m[1] == "you" else ""
    to = listing(CAUSED[w] for w in (m[2], m[3]) if w)
    return [f"Cant(what: Cause(by: Opponents{who}, to: {to}))"]


# ---- What was exiled with it ----


@rule(
    r"(you may )?put (an? [^.]+? exiled with ~) onto the battlefield( tapped)? under your control"
    rf"(?: with ({NUM}) (?:additional )?({COUNTERS}) counters? on it)?"
)
def exiled_enters(t: Text, m: re.Match[str]) -> list[str]:
    which = re.sub(r"^an? ", "", m[2])
    # The X of the cost, which the words for a kind of card don't know.
    of_x = " with mana value X " in which
    kind = t.filters(which.replace(" with mana value X ", " "))
    from_ = listing([*kind, *(["ManaValue(Eq, X)"] if of_x else [])])
    none, slot = ", min: N(0)" if m[1] else "", t.new_slot()
    how = ", tapped: true" if m[3] else ""
    if m[4]:
        how += f', counters: [("{m[5]}", {number(m[4])})]'
    return [
        f'Choose(from: {from_}{none}, slot: "{slot}")',
        f'Move(what: Slot("{slot}"), to: Battlefield, under: You{how})',
    ]
