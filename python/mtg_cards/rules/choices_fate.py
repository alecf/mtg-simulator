"""More of coins, clashes and votes, and what else happens with the city's blessing."""

from __future__ import annotations

import re

from ..parse import COLORS, Refused, Text, listing, more, rule, slotted
from .combat_moves import postponed
from .library import known

# ---- What depends on how it went ----


@rule(r"you may (clash with an opponent)\. (If you win, [^.]+(?:\. Otherwise, [^.]+)?)")
def may_clash(t: Text, m: re.Match[str]) -> list[str]:
    """Without a clash nobody wins one."""
    if t.targets:
        raise Refused(m[0])
    found = t.effects(f"Clash with an opponent. {m[2]}.")
    if t.targets or len(found) != 3 or not found[-1].startswith("If("):
        raise Refused(m[0])
    return [f"May(then: {listing(found)})"]


@rule(r"if ([^.]+?), ([^.]*\btarget (?:player|opponent)\b[^.]*)\. Otherwise, (that player [^.]+)")
def same_player(t: Text, m: re.Match[str]) -> list[str]:
    """The same target in either case."""
    if t.targets or "instead" in m[2] + m[3] or "target" in m[3]:
        raise Refused(m[0])
    cond = t.condition(m[1])
    if "Paid" in cond:  # It isn't chosen if that wasn't paid.
        raise Refused(m[0])
    then = t.effects(m[2] + ".")
    if t.players != [True]:
        raise Refused(m[0])
    own = Text(t.cards, that_player="Target(0)", it=t.it, slots=t.slots)
    or_else = own.effects(m[3] + ".")
    t.slots, t.unclear, t.gone = own.slots, True, True
    t.seen = t.these = None
    return [f"If(cond: {cond}, then: {listing(then)}, or_else: {listing(or_else)})"]


@rule(r"if ([^.,]+), (the next time [^.]+? would [^.]+? this turn, [^.]+? instead)")
def next_time_if(t: Text, m: re.Match[str]) -> list[str]:
    """This "instead" is about the damage, not about the rest of the text."""
    cond = t.condition(m[1])
    return [f"If(cond: {cond}, then: {listing(t.clause(m[2]))})"]


@rule(
    r"(create [^.\"]+? tokens?)\. (clash with an opponent|flip a coin)\. "
    r"(If you (?:win|lose)(?: the flip)?), ((?:those creatures|that creature|those tokens|that token) [^.]+)"
)
@rule(
    r"(create [^.\"]+? tokens?)\. (Clash with an opponent|Flip a coin)\. "
    r"(If you (?:win|lose)(?: the flip)?), ((?:those creatures|that creature|those tokens|that token) [^.]+)"
)
def made_before(t: Text, m: re.Match[str]) -> list[str]:
    first = t.clause(m[1])
    if len(first) != 1 or not first[0].startswith("Create(") or "slot: " in first[0]:
        raise Refused(m[0])
    chance = t.clause(m[2][:1].lower() + m[2][1:])
    cond = t.condition(m[3].removeprefix("If "))
    t.made = "many" if m[4].startswith("those") else "one"
    then = t.effects(m[4] + ".")
    if 'Slot("made")' not in str(then):
        raise Refused(m[0])
    return [
        slotted(first[0], "made"),
        *chance,
        f"If(cond: {cond}, then: {listing(then)})",
    ]


@rule(
    r"flip a coin at the beginning of the next end step\. (If you (?:win|lose) the flip, [^.\"]+)"
)
def flip_later(t: Text, m: re.Match[str]) -> list[str]:
    return postponed(t, f"flip a coin. {m[1]}", "Step(step: End, whose: Players)")


@rule(r"flip a coin\. If you lose the flip, choose (?:one of your opponents|an opponent)\. That player gains control of ~")  # fmt: skip
def given_away(t: Text, m: re.Match[str]) -> list[str]:
    if t.it not in (None, "This") and "~" not in t.when:
        raise Refused(m[0])
    does = 'Choose(from: [Opponent], slot: "player"), Lasting(what: This, does: [Control(Slot("player"))], until: Forever)'
    return [
        'FlipCoin(slot: "flip")',
        f'If(cond: Compare(Stored("flip"), Eq, N(0)), then: [{does}])',
    ]


@rule(
    r"flip a coin\. If you win the flip, ~ deals damage to target opponent or planeswalker equal to the number of "
    r"creatures you control\. If you lose the flip, ~ deals damage to you equal to the number of creatures that "
    r"opponent or that planeswalker's controller controls"
)
def lyre(t: Text, m: re.Match[str]) -> list[str]:
    if t.targets:
        raise Refused(m[0])
    t.target("target opponent or planeswalker")
    theirs = (
        "Each([Those(Target(0), [Player]), Controller(Those(Target(0), [Type(Planeswalker)]))])"
    )

    def number(whose: str) -> str:
        return f"Count(All([Type(Creature), ControlledBy({whose})]))"

    return [
        'FlipCoin(slot: "flip")',
        f'If(cond: Compare(Stored("flip"), Ge, N(1)), then: [Damage(to: Target(0), amount: {number("You")})], '
        f"or_else: [Damage(to: You, amount: {number(theirs)})])",
    ]


# ---- Votes ----


@rule(r"exile the top card of your library for each ([A-Za-z ]+ vote)")
def exile_for_votes(t: Text, m: re.Match[str]) -> list[str]:
    n = t.value(f"the number of {m[1]}s")
    found = t.clause("exile the top two cards of your library")
    if str(found).count("count: N(2)") != 1:
        raise Refused(m[0])
    return [f.replace("count: N(2)", f"count: {n}") for f in found]


@rule(
    r"for each ([A-Za-z ]+ vote), search your library for a basic land card and put it onto the battlefield tapped\. "
    r"If you search your library this way, shuffle"
)
def search_for_votes(t: Text, m: re.Match[str]) -> list[str]:
    """One search for each vote is the same as one for as many cards. [CR 608.2f]"""
    n = t.value(f"the number of {m[1]}s")
    slot = t.new_slot()
    does = (
        f'Search(what: [Supertype(Basic), Type(Land)], max: {n}, slot: "{slot}"), '
        f'Move(what: Slot("{slot}"), to: Battlefield, tapped: true), Shuffle()'
    )
    return [f"If(cond: Compare({n}, Ge, N(1)), then: [{does}])"]


@rule(r"~ gains protection from each color with the most votes or tied for most votes")
def protection_by_votes(t: Text, m: re.Match[str]) -> list[str]:
    names = [k.removeprefix("vote ") for k in t.notes if k.startswith("vote ")]
    if not names or any(n not in COLORS for n in names):
        raise Refused(m[0])
    return [
        f"If(cond: AllOf([{', '.join(f'Compare(Stored({q(a)}), Ge, Stored({q(b)}))' for b in names if b != a)}]), "
        f"then: [Lasting(what: This, does: [Gain([Named(word: Protection, what: [Color({COLORS[a]})])])], until: Forever)])"
        for a in names
    ]


def q(s: str) -> str:
    return f'"{s}"'


@rule(
    r"choose (target instant or sorcery spell)\. Starting with you, each player votes for (\w+) or (\w+)\. "
    r"If \2 gets more votes, counter the spell\. If \3 gets more votes or the vote is tied, "
    r"copy the spell\. You may choose new targets for the copy"
)
def split_decision(t: Text, m: re.Match[str]) -> list[str]:
    if t.targets:
        raise Refused(m[0])
    t.target(m[1])
    a, b = q(m[2]), q(m[3])
    return [
        f"Vote(Words([{a}, {b}]))",
        f"If(cond: Compare(Stored({a}), Gt, Stored({b})), then: [Counter(Target(0))], "
        "or_else: [Copy(what: Target(0), new_targets: true)])",
    ]


@rule(r"the owner of each card exiled with ~ puts that card on the bottom of their library")
def exiled_to_bottom(t: Text, m: re.Match[str]) -> list[str]:
    return ['Move(what: Those(Linked("exiled"), [In(Exile)]), to: Library, bottom: true)']


@rule(r"each player starting with you may pay any amount of mana\. (.+)")
def anyone_pays(t: Text, m: re.Match[str]) -> list[str]:
    return t.effects(f"Starting with you, each player may pay any amount of mana. {m[1]}.")


@rule(
    r"starting with you, each player may pay any amount of mana\. Each player searches their library for up to X "
    r"basic land cards, where X is the total amount of mana paid this way, puts them onto the battlefield tapped, "
    r"then shuffles"
)
def voyage(t: Text, m: re.Match[str]) -> list[str]:
    n = 'Stored("paid")'
    return [
        'ForEach(what: Players, slot: "p", do: [MayPay(who: Slot("p"), cost: [Mana("{X}")], '
        'choose_x: true, then: [Remember(slot: "paid", value: Sum([Stored("paid"), X]))])])',
        'ForEach(what: Players, slot: "p", do: ['
        f'Search(who: Slot("p"), what: [Supertype(Basic), Type(Land)], max: {n}, slot: "found"), '
        'Move(what: Slot("found"), to: Battlefield, tapped: true, under: Owner), Shuffle(who: Slot("p"))])',
    ]


# ---- "Instead only" ----


@rule(r"([^.]+)\. If ([^.,]+), instead only ([^.]+)")
def instead_only(t: Text, m: re.Match[str]) -> list[str]:
    if t.targets or "target" in m[1] + m[3]:
        raise Refused(m[0])
    cond = t.copy().condition(m[2])
    usual, other = t.copy().effects(m[1] + "."), t.copy().effects(m[3] + ".")
    t.unclear = True
    return [f"If(cond: {cond}, then: {listing(other)}, or_else: {listing(usual)})"]


@rule(r"creatures that player controls don't untap during (?:the|that) player's next untap step")
def that_players_creatures(t: Text, m: re.Match[str]) -> list[str]:
    who = t.player("that player")
    what = f"Among(All([Type(Creature), ControlledBy({who})]))"
    return [f"Rules(rules: [Cant(what: UntapInStep([{what}]))], until: AfterUntap({who}))"]


@rule(r"(?:you )?mill a card for each ([A-Za-z ]+ vote)")
def mill_for_votes(t: Text, m: re.Match[str]) -> list[str]:
    n = t.value(f"the number of {m[1]}s")
    found = t.clause("mill two cards")
    if str(found).count("count: N(2)") != 1:
        raise Refused(m[0])
    return [f.replace("count: N(2)", f"count: {n}") for f in found]


@more("value", r"the total mana value of (?:cards milled this way|the milled cards)")
def milled_value(t: Text, m: re.Match[str]) -> str:
    cards = known(t, "the milled cards")
    if not cards:
        raise Refused(m[0])
    return f"ManaValue({cards.ref})"
