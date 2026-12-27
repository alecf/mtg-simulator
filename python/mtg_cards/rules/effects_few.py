"""Sentences that three or four cards share, or one that is played a lot: Balance, zones that are exchanged,
the player who controls the most, each creature's controller, and what is chosen for one of two."""

from __future__ import annotations

import re

from ..parse import COUNTERS, Refused, Text, listing, more, rule
from .effects_values import one

EVERY = "count: N(1000)"
THEY = 'Slot("they")'


def of_each(what: list[str]) -> str:
    """How many of these a player has, who is `Slot("it")`."""
    return f"Count(All({listing([*what, 'ControlledBy(Slot("it"))'])}))"


def fewest(each: str) -> str:
    """The least of these numbers. [CR 107.1]"""
    return f"Times(-1, Most(of: Players, each: Times(-1, {each})))"


# ---- As few as the one who has the fewest ----


@rule(
    r"each player chooses a number of (lands|permanents) they control equal to the number of \1 controlled by the player who "
    r"controls the fewest, then sacrifices the rest\. (?:Players|Each player) ([a-z ]+?) the same way"
)
def balance(t: Text, m: re.Match[str]) -> list[str]:
    """One kind after the other, in the order that is written, and each for all players at once. [CR 101.4, 608.2c]"""
    steps = {
        "discard cards and sacrifice creatures": ["cards", "creatures"],
        "sacrifice creatures and discard cards": ["creatures", "cards"],
        "discards cards": ["cards"],
    }.get(m[2])
    if steps is None:
        raise Refused(m[0])
    out: list[str] = []
    for i, kind in enumerate([m[1], *steps]):
        n = f'Stored("fewest {i}")'
        if kind == "cards":
            held = "Count(All([In(Hand), OwnedBy({})]))"
            out.append(f'Remember(slot: "fewest {i}", value: {fewest(held.format('Slot("it")'))})')
            more_ = f"Sum([{held.format(THEY)}, Times(-1, {n})])"
            out.append(
                f'ForEach(what: Players, slot: "they", do: [Discard(who: {THEY}, count: {more_})])'
            )
            continue
        what = t.filters(kind)
        theirs = listing([*what, f"ControlledBy({THEY})"])
        out += [
            f'Remember(slot: "fewest {i}", value: {fewest(of_each(what))})',
            f'ForEach(what: Players, slot: "they", do: [Choose(who: {THEY}, from: {theirs}, min: {n}, max: {n}, slot: '
            f'"theirs"), Note(what: Each([Slot("kept {i}"), Slot("theirs")]), slot: "kept {i}")])',
            f"Sacrifice(who: Players, what: {listing([*what, f'Not(Among(Slot("kept {i}")))'])}, {EVERY})",
        ]
    return out


# ---- Zones that are exchanged ----


@rule(r"exchange your (hand|graveyard) and (graveyard|library)")
def zones_exchanged(t: Text, m: re.Match[str]) -> list[str]:
    """Also if one of them is empty. [CR 701.12d, 701.12f]"""
    a, b = m[1].title(), m[2].title()
    if a == b:
        raise Refused(m[0])
    mine = "All([In({}), OwnedBy(You)])"
    return [
        f"ExchangeCards(what: {mine.format(a)}, from: {a}, with: {mine.format(b)}, in_zone: {b})"
    ]


# ---- The most and the fewest ----


@rule(
    r"each player who controls the (most|fewest) ([a-z ]+?) ((?:creates|sacrifices|investigates|draws|loses|gains|discards)\b[^.\"]*)"
)
def those_with_most(t: Text, m: re.Match[str]) -> list[str]:
    """Several, if they are tied. Who they are is settled before any of it happens."""
    what = t.filters(m[2])
    n = f"Most(of: Players, each: {of_each(what)})" if m[1] == "most" else fewest(of_each(what))
    state = t.copy()
    state.that_player, state.it = THEY, None
    does = state.clause(f"that player {m[3]}")
    if len(state.targets) != len(t.targets) or THEY not in str(does):
        raise Refused(m[0])
    who = f"Those(Players, [Player, Controls({listing(what)}, Eq, {n})])"
    return [f'ForEach(what: {who}, slot: "they", do: {listing(does)})']


def alone(t: Text, kind: str) -> str:
    """The player who has more of these than each other player: nobody, if two are tied for the most."""
    what = t.filters(kind)
    return f"Those(Players, [Player, Controls({listing(what)}, Eq, Most(of: Players, each: {of_each(what)}))])"


@more("condition", r"a player controls more ([A-Za-z ]+?) than each other player")
def one_has_most(t: Text, m: re.Match[str]) -> str:
    return f"Compare(Count({alone(t, m[1])}), Eq, N(1))"


@rule(r"the player who controls the most ([A-Za-z ]+?) gains control of ~")
def goes_to_them(t: Text, m: re.Match[str]) -> list[str]:
    if f"a player controls more {m[1]} than each other player" not in t.cards.about:
        raise Refused("which of them, if they are tied")
    return [f"Lasting(what: This, does: [Control({alone(t, m[1])})], until: Forever)"]


# ---- The controller of each ----


@rule(
    r"for each (creature|creature token on the battlefield), its controller sacrifices (it|a permanent of their choice) unless they pay (X life|\{\d+\})"
)
def each_or_pay(t: Text, m: re.Match[str]) -> list[str]:
    """All pay first, and then what wasn't paid for is sacrificed at once. [CR 101.4, 118.12a]"""
    owner = 'Controller(Slot("each"))'
    cost = f"Life({t.x()})" if m[3] == "X life" else f'Mana("{m[3]}")'
    if m[2] != "it" or "token" in m[1]:
        raise Refused(m[0])
    note = 'Note(what: Each([Slot("unpaid"), Slot("each")]), slot: "unpaid")'
    return [
        f'ForEach(what: All([Type(Creature)]), slot: "each", do: [MayPay(who: {owner}, cost: [{cost}], or_else: [{note}])])',
        f'Sacrifice(who: Players, what: [Among(Slot("unpaid"))], {EVERY})',
    ]


@rule(
    r"for each creature token on the battlefield, its controller creates a token that's a copy of that creature"
)
def each_token_again(t: Text, m: re.Match[str]) -> list[str]:
    each = 'Slot("each")'
    return [
        'ForEach(what: All([Type(Creature), Token]), slot: "each", do: '
        f"[Create(who: Controller({each}), token: CopyOf(of: {each}))])"
    ]


@rule(
    r"for each of those (permanents|creatures), its controller (creates an? [^.\"]+? token(?: with [a-z, ]+)?)"
)
def for_each_of_those(t: Text, m: re.Match[str]) -> list[str]:
    """Of those that were chosen as targets, also if they haven't been destroyed."""
    if len(t.targets) != 1 or t.players != [False]:
        raise Refused(m[0])
    state = Text(t.cards, that_player='Controller(Slot("each"))')
    does = state.clause(f"that player {m[2]}")
    return [f'ForEach(what: Target(0), slot: "each", do: {listing(does)})']


# ---- One of two ----


@rule(
    rf"([^\"]+)\. Put an? ({COUNTERS}) counter on either of them\. Then put an? ({COUNTERS}) counter on either of them"
)
def either_of_them(t: Text, m: re.Match[str]) -> list[str]:
    """Both can go to the same one."""
    if t.targets:
        raise Refused(m[0])
    out = t.clause(m[1])
    if len(t.targets) != 1 or "Target(0)" not in out[-1]:
        raise Refused(m[0])
    them = "Target(0)"
    if out[-1].startswith("Move("):
        if "to: Battlefield" not in out[-1] or 'slot: "' in out[-1]:
            raise Refused(m[0])
        out[-1], them = out[-1][:-1] + ', slot: "them")', 'Slot("them")'
    for i, kind in ((1, m[2]), (2, m[3])):
        out.append(f'Choose(from: [Among({them})], slot: "either {i}")')
        out.append(f'PutCounters(kind: "{kind}", on: Slot("either {i}"))')
    t.unclear = True
    return out


@rule(
    r"return (up to one target [^,.\"]+? card)((?:, up to one target [^,.\"]+? card)+), and (up to one target [^,.\"]+? card) "
    r"from your graveyard to your hand"
)
def one_card_of_each(t: Text, m: re.Match[str]) -> list[str]:
    """Each is a target of its own. [CR 115.1]"""
    if t.targets:
        raise Refused(m[0])
    parts = [m[1], *re.findall(r"up to one target [^,.\"]+? card", m[2]), m[3]]
    refs = [t.target(f"{p} from your graveyard") for p in parts]
    t.unclear = True
    return [f"Move(what: Each([{', '.join(refs)}]), to: Hand)"]


# ---- More sentences ----


@rule(r"~ gets ([+-]\d+/[+-]\d+) and becomes the color of your choice until end of turn")
def and_of_a_color(t: Text, m: re.Match[str]) -> list[str]:
    [bigger] = t.clause(f"~ gets {m[1]} until end of turn")
    return [*t.clause("~ becomes the color of your choice until end of turn"), bigger]


@rule(
    r"gain control of enchanted (\w+) until end of turn\. Untap that \1\. It gains haste until end of turn"
)
def borrowed(t: Text, m: re.Match[str]) -> list[str]:
    host = "Host(This)"
    return [
        f"Lasting(what: {host}, does: [Control(You)])",
        f"Untap({host})",
        f"Lasting(what: {host}, does: [Gain([Keyword(Haste)])])",
    ]


@rule(r"sacrifice a permanent for each 1 life (?:you )?lost")
def one_for_each_life(t: Text, m: re.Match[str]) -> list[str]:
    return t.clause("sacrifice that many permanents")


@rule(
    r"(target opponent|target player) sacrifices half the ([a-z ]+?) they control(?: of their choice)?, rounded (up|down)"
)
def half_of_that_ones(t: Text, m: re.Match[str]) -> list[str]:
    what = t.filters(m[2])
    who = t.player(m[1])
    n = f"Half(of: Count(All({listing([*what, f'ControlledBy({who})'])})){', up: true' if m[3] == 'up' else ''})"
    return [f"Sacrifice(who: {who}, what: {listing(what)}, count: {n})"]


@rule(
    r"starting with the next opponent in turn order, each player chooses a creature you don't control\. Destroy the chosen creatures"
)
def shell_game(t: Text, m: re.Match[str]) -> list[str]:
    """You choose last. [CR 101.4]"""
    pick = 'Choose(who: {}, from: [Type(Creature), Not(ControlledBy(You))], slot: "theirs")'
    note = 'Note(what: Each([Slot("chosen"), Slot("theirs")]), slot: "chosen")'
    return [
        f'ForEach(what: Opponents, slot: "they", do: [{pick.format(THEY)}, {note}])',
        pick.format("You"),
        note,
        'Destroy(Slot("chosen"))',
    ]


@rule(r"(lands you control|target land) gains? all basic land types until end of turn")
def every_land(t: Text, m: re.Match[str]) -> list[str]:
    """In addition to its other types, with the mana abilities that come with them. [CR 305.7]"""
    who = t.target(m[1]) if m[1].startswith("target") else f"All({listing(t.filters(m[1]))})"
    kinds = '["Plains", "Island", "Swamp", "Mountain", "Forest"]'
    return [f"Lasting(what: {who}, does: [Subtypes(types: {kinds}, keep: true)])"]


@rule(r"investigate an additional time")
def once_more(t: Text, m: re.Match[str]) -> list[str]:
    if "Investigate" not in t.when:
        raise Refused(m[0])
    return t.clause("investigate")


@rule(r"put all commanders you own from the command zone and from your graveyard into your hand")
def commanders_home(t: Text, m: re.Match[str]) -> list[str]:
    return [
        "Move(what: All([Commander, OwnedBy(You), OneOf([In(Command), In(Graveyard)])]), to: Hand)"
    ]


@rule(r"that player (sacrifices [^.\"]+|discards [^.\"]+|loses \d+ life)")
def of_the_source(t: Text, m: re.Match[str]) -> list[str]:
    """ "Whenever a source an opponent controls deals damage to you": the opponent, not you."""
    if (
        not re.match(
            r"Damage\(source: \[ControlledBy\(Opponents?\)\], to: \[Among\(You\)\]", t.when
        )
        or t.targets
    ):
        raise Refused(m[0])
    state = Text(t.cards, that_player="Controller(Triggering)")
    out = state.clause(f"that player {m[1]}")
    if "Controller(Triggering)" not in str(out):
        raise Refused(m[0])
    return out


@rule(
    r"put one, two, or three (target creature cards from graveyards) onto the battlefield under your control\. Each of them "
    rf"enters with an additional ({COUNTERS}) counter on it"
)
def one_two_or_three(t: Text, m: re.Match[str]) -> list[str]:
    t.targets.append("(what: [Type(Creature), In(Graveyard)], min: N(1), max: N(3))")
    t.players.append(False)
    t.unclear = True
    return [f'Move(what: Target(0), to: Battlefield, under: You, counters: [("{m[2]}", N(1))])']


@rule(r"that creature is (black) and is an? ([A-Z][a-z]+) in addition to its other creature types")
def of_that_kind(t: Text, m: re.Match[str]) -> list[str]:
    who = one(t, "that creature")
    if who == "This":
        raise Refused(m[0])
    return [
        f'Lasting(what: {who}, does: [Colors([Black]), Subtypes(types: ["{m[2]}"], keep: true)], until: Forever)'
    ]


@more("filters", r"(.*?)nonland, nontoken ([^,\"]+)")
def neither(t: Text, m: re.Match[str]) -> list[str]:
    return ["Not(Type(Land))", "Not(Token)", *t.filters(m[1] + m[2])]


@rule(r"((?:~|it) deals \d+ damage to each) (creature[^.\"]*)\. Tap those creatures")
def hit_and_tapped(t: Text, m: re.Match[str]) -> list[str]:
    """Also those to which the damage was prevented: nothing says "dealt damage this way"."""
    slot = t.new_slot()
    those = f"All({listing(t.filters(m[2]))})"
    out = t.clause(f"{m[1]} {m[2]}")
    t.unclear = True
    return [f'Note(what: {those}, slot: "{slot}")', *out, f'Tap(Slot("{slot}"))']


@more("value", r"the number of cards looked at while scrying this way")
@more("each", r"card looked at while scrying this way")
def looked_at(t: Text, m: re.Match[str]) -> str:
    """Fewer than the number that was said if there weren't as many. [CR 701.22a]"""
    if not t.when.startswith("Does(act: Scry"):
        raise Refused(m[0])
    return "TriggeringAmount"


@rule(r"add (twice )?that much \{([WUBRGC])\}")
def as_much_mana(t: Text, m: re.Match[str]) -> list[str]:
    n = t.amount("that much")
    color = {"W": "White", "U": "Blue", "B": "Black", "R": "Red", "G": "Green", "C": "Colorless"}[
        m[2]
    ]
    return [f"AddManaOf(choices: These([{color}]), count: {f'Times(2, {n})' if m[1] else n})"]


@rule(r"([^\"]+?, then draws? that many cards) (plus|minus) one")
def one_more_or_less(t: Text, m: re.Match[str]) -> list[str]:
    if not m[1].endswith("draw that many cards"):
        raise Refused("how many that is for each of them")
    out = t.clause(m[1])
    drawn = re.fullmatch(r"Draw\(who: You, count: (.+)\)", out[-1])
    if not drawn:
        raise Refused(m[0])
    return [
        *out[:-1],
        f"Draw(who: You, count: Sum([{drawn[1]}, N({'1' if m[2] == 'plus' else '-1'})]))",
    ]


@rule(
    r"each player discards all the cards in their hand, then draws that many cards( minus one| plus one)?"
)
def a_new_hand(t: Text, m: re.Match[str]) -> list[str]:
    """All discard before anybody draws, and each draws as many as they discarded. [CR 101.4]"""
    if m[1] is None:
        raise Refused(m[0])
    note = f'Note(what: Each([Slot("discarded"), All([In(Hand), OwnedBy({THEY})])]), slot: "discarded")'
    n = f'Count(Those(Slot("discarded"), [OwnedBy({THEY})]))'
    one_ = "N(-1)" if "minus" in m[1] else "N(1)"
    return [
        f'ForEach(what: Players, slot: "they", do: [{note}])',
        'Discard(who: Players, these: Slot("discarded"))',
        f'ForEach(what: Players, slot: "they", do: [Draw(who: {THEY}, count: Sum([{n}, {one_}]))])',
    ]


@rule(r"transform any number of ([^.,\"]+?) you control")
def turn_some(t: Text, m: re.Match[str]) -> list[str]:
    what = listing(t.filters(m[1] + " you control"))
    return [
        f'Choose(from: {what}, min: N(0), max: Count(All({what})), slot: "chosen")',
        'Transform(Slot("chosen"))',
    ]


@rule(
    rf"put (two|three|an?) ({COUNTERS}) counters? on up to one creature\. It gains ([a-z ]+) until end of turn"
)
def on_one_at_most(t: Text, m: re.Match[str]) -> list[str]:
    """Not a target. [CR 115.10]"""
    state = Text(t.cards)
    state.known_as = {"it": 'Slot("one")'}
    [gained] = state.clause(f"it gains {m[3]} until end of turn")
    n = {"two": ", count: N(2)", "three": ", count: N(3)"}.get(m[1], "")
    return [
        'Choose(from: [Type(Creature)], min: N(0), slot: "one")',
        f'PutCounters(kind: "{m[2]}"{n}, on: Slot("one"))',
        gained,
    ]
