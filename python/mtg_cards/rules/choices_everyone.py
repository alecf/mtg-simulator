"""What every player does with their own things: keeps some and gives up the rest, half of them, the
greatest one, one thing or the other; processes that go around the table; friends and foes."""

from __future__ import annotations

import re

from ..parse import NUM, Refused, Text, listing, number, rule
from .choices_players import CHOSEN, EACH, from_you, singular

ALL = "N(1000)"
SO_FAR = f'Note(what: Each([{CHOSEN}, Slot("theirs")]), slot: "chosen")'


def keep(who: str, *does: str) -> str:
    """Each of them chooses "theirs", one player after the other; all of it is "chosen". [CR 101.4]"""
    return f'ForEach(what: {who}, slot: "p", do: {listing([*does, SO_FAR])})'


def theirs(what: list[str], n: str, zone: str = "") -> str:
    mine = [f"In({zone})", f"OwnedBy({EACH})"] if zone else [f"ControlledBy({EACH})"]
    return (
        f'Choose(who: {EACH}, from: {listing([*what, *mine])}, min: {n}, max: {n}, slot: "theirs")'
    )


def plain(t: Text, said: str) -> list[str]:
    """Permanents by what they are, without anything that depends on who asks."""
    if re.search(r"\b(?:cards?|spells?|target|you|that|this|other|chosen|them)\b", said):
        raise Refused(said)
    return t.filters(singular(said))


WHO = r"each player|each opponent|target opponent|target player|that player|defending player"

# ---- The rest is gone ----


@rule(rf"({WHO}) chooses ({NUM}) ([^.,]+?) they control, then sacrifices the rest")
def keep_some(t: Text, m: re.Match[str]) -> list[str]:
    who, what, n = t.player(m[1]), plain(t, m[3]), number(m[2])
    if "that" in m[2]:
        raise Refused(m[0])
    n = t.x() if n == "X" else n
    t.unclear = True
    return [keep(who, theirs(what, n)), gives_up(who, what)]


def gives_up(who: str, what: list[str]) -> str:
    return f"Sacrifice(who: {who}, what: {listing([*what, f'Not(Among({CHOSEN}))'])}, count: {ALL})"


def least(of: str) -> list[str]:
    """How many the player with the fewest has."""
    mine, one = of.replace("WHO", "You"), of.replace("WHO", EACH)
    less = f'If(cond: Compare({one}, Lt, Stored("least")), then: [Remember(slot: "least", value: {one})])'
    return [
        f'Remember(slot: "least", value: {mine})',
        f'ForEach(what: Players, slot: "p", do: [{less}])',
    ]


BASICS = ("Plains", "Island", "Swamp", "Mountain", "Forest")


@rule(r"each player chooses from the lands they control a land of each basic land type, then sacrifices the rest")  # fmt: skip
def land_of_each_type(t: Text, m: re.Match[str]) -> list[str]:
    """One land can be chosen for several of its types."""
    does = [
        f'Choose(who: {EACH}, from: [Type(Land), Subtype("{x}"), ControlledBy({EACH})], slot: "theirs"), {SO_FAR}'
        for x in BASICS
    ]
    t.unclear = True
    return [
        f'ForEach(what: Players, slot: "p", do: {listing(does)})',
        gives_up("Players", ["Type(Land)"]),
    ]


@rule(rf"({WHO}) sacrifices half the ([^.,]+?) (?:they control|that player controls)(?: of their choice)?, rounded (up|down)")  # fmt: skip
def half_of_them(t: Text, m: re.Match[str]) -> list[str]:
    who, what = t.player(m[1]), plain(t, m[2])
    count = f"Count(All({listing([*what, f'ControlledBy({EACH})'])}))"
    half = f"Half(of: {count}{', up: true' if m[3] == 'up' else ''})"
    t.unclear = True
    return [
        keep(who, theirs(what, half)),
        f"Sacrifice(who: {who}, what: [Among({CHOSEN})], count: {ALL})",
    ]


# ---- The greatest one ----


@rule(
    r"(each player|each opponent) (sacrifices|exiles) a creature (?:they control with the greatest power|"
    r"with the greatest power among creatures (?:they control|that player controls))"
    r"(\. You gain life equal to the greatest power among creatures sacrificed this way)?"
)
def greatest_of_theirs(t: Text, m: re.Match[str]) -> list[str]:
    who = t.player(m[1])
    if bool(m[3]) and m[2] == "exiles":
        raise Refused(m[0])
    mine = f"All([Type(Creature), ControlledBy({EACH})])"
    choose = f'Choose(who: {EACH}, from: [Type(Creature), ControlledBy({EACH}), Power(Ge, Highest(Power, {mine}))], slot: "theirs")'
    t.unclear = True
    if m[2] == "exiles":
        t.notes["their exiled creature"] = who
        return [keep(who, choose), f"Move(what: {CHOSEN}, to: Exile)"]
    out = [
        keep(who, choose),
        f'Sacrifice(who: {who}, what: [Among({CHOSEN})], count: {ALL}, slot: "gone")',
    ]
    if m[3]:
        out.append('GainLife(who: You, amount: Highest(Power, Slot("gone")))')
    return out


@rule(r"~ deals damage to each opponent equal to the power of the creature they exiled")
def power_of_theirs(t: Text, m: re.Match[str]) -> list[str]:
    """As it was on the battlefield, by who controlled it then. [CR 608.2h]"""
    if t.notes.get("their exiled creature") != "Opponents":
        raise Refused(m[0])
    was = f"Those({CHOSEN}, [ControlledBy({EACH})])"
    return [f'ForEach(what: Opponents, slot: "p", do: [Damage(to: {EACH}, amount: Power({was}))])']


# ---- One thing or the other ----


# ---- Around the table until nobody wants to ----


@rule(
    r"(?:starting with you, )?each player may put an? ([^.]+? card) from their hand onto the battlefield\. "
    r"Repeat this process until no one puts a card onto the battlefield"
)
def until_nobody_puts(t: Text, m: re.Match[str]) -> list[str]:
    what = listing([*t.filters(m[1], "card"), "In(Hand)", f"OwnedBy({EACH})"])
    does = [
        f'Choose(who: {EACH}, from: {what}, min: N(0), slot: "theirs")',
        f'Move(what: Slot("theirs"), to: Battlefield, under: Player({EACH}), slot: "theirs")',
        'Note(what: Each([Slot("put"), Those(Slot("theirs"), [In(Battlefield)])]), slot: "put")',
    ]
    t.unclear = True
    around = ", ".join(from_you(", ".join(does)))
    return [
        f'Process(does: [Note(what: Each([]), slot: "put"), {around}], '
        'again: Compare(Count(Slot("put")), Gt, N(0)))'
    ]


# ---- Mana for each one ----


@rule(
    r"that player may choose any number of ([^.]+?) they control and pay (\{\w\}) for each creature chosen this way\. "
    r"If the player does, untap those creatures"
)
def pay_for_each(t: Text, m: re.Match[str]) -> list[str]:
    if t.that_player != "TriggeringPlayer":
        raise Refused(m[0])
    what = listing([*t.filters(singular(m[1])), "ControlledBy(TriggeringPlayer)"])
    t.unclear = True
    return [
        f'Choose(who: TriggeringPlayer, from: {what}, min: N(0), max: {ALL}, slot: "chosen")',
        f'MayPay(who: TriggeringPlayer, cost: [Repeat(Count({CHOSEN}), [Mana("{m[2]}")])], then: [Untap({CHOSEN})])',
    ]


# ---- Oaths ----

MORE_THAN = {
    "has more life than they do": "Life(Gt, Life(TriggeringPlayer))",
    "has more cards in hand than they do": "HasCards(Hand, Gt, HandSize(TriggeringPlayer))",
}


FIRST = "TriggeringPlayer"
#: What "the first player may" do.
OATHS = {
    "reveal cards from the top of their library until they reveal a creature card. If the first player does, "
    "that player puts that card onto the battlefield and all other cards revealed this way into their graveyard": (
        f'Note(what: TopUntil(of: {FIRST}, what: [Type(Creature)]), slot: "it")',
        'Reveal(what: Slot("it"))',
        f'Move(what: Those(Slot("it"), [Type(Creature)]), to: Battlefield, under: Player({FIRST}))',
        'Move(what: Those(Slot("it"), [Not(Type(Creature))]), to: Graveyard)',
    ),
    "search their library for a basic land card, put that card onto the battlefield, then shuffle": (
        f'Search(who: {FIRST}, what: [Supertype(Basic), Type(Land)], slot: "it")',
        f'Move(what: Slot("it"), to: Battlefield, under: Player({FIRST}))',
        f"Shuffle(who: {FIRST})",
    ),
    "have ~ deal 1 damage to the second player": ("Damage(to: Target(0), amount: N(1))",),
    "discard their hand and draw three cards": (
        f"Discard(who: {FIRST}, these: All([In(Hand), OwnedBy({FIRST})]))",
        f"Draw(who: {FIRST}, count: N(3))",
    ),
}


@rule(
    r"that player chooses target player who (controls more (lands|creatures) than they do|"
    r"has more life than they do|has more cards in hand than they do) and is their opponent\. "
    rf"The first player may ({'|'.join(map(re.escape, OATHS))})"
)
def oath(t: Text, m: re.Match[str]) -> list[str]:
    """That player chooses the target, and is "the first player". [CR 601.7, 603.3d]"""
    if t.targets or t.that_player != FIRST:
        raise Refused(m[0])
    if m[2]:
        f = plain(t, m[2])
        mine = f"Count(All({listing([*f, f'ControlledBy({FIRST})'])}))"
        more_of = f"Controls({listing(f)}, Gt, {mine})"
    else:
        more_of = MORE_THAN[m[1]]
    t.targets.append(f"(what: [Player, Among(OpponentsOf({FIRST})), {more_of}], by: {FIRST})")
    t.players.append(True)
    return [f"May(who: {FIRST}, then: {listing(list(OATHS[m[3]]))})"]


# ---- Others ----


@rule(r"each player chooses a creature type\. (Destroy|Exile) all creatures that aren't of a type chosen this way(\. They can't be regenerated)?")  # fmt: skip
def not_of_these_types(t: Text, m: re.Match[str]) -> list[str]:
    """A creature of any of the types is spared."""
    word = f'ChooseWord(who: {EACH}, from: Any(CreatureType), slot: "type")'
    spared = (
        'Note(what: Each([Slot("spared"), All([Type(Creature), Chosen("type")])]), slot: "spared")'
    )
    these = 'All([Type(Creature), Not(Among(Slot("spared")))])'
    if m[1] == "Exile" and m[2]:
        raise Refused(m[0])
    does = (
        f"Move(what: {these}, to: Exile)"
        if m[1] == "Exile"
        else f"DestroyForGood({these})"
        if m[2]
        else f"Destroy({these})"
    )
    t.unclear = True
    return [f'ForEach(what: Players, slot: "p", do: [{word}, {spared}])', does]


@rule(r"each player chooses a creature type and returns any number of cards of that type from their graveyard to their hand")  # fmt: skip
def return_of_type(t: Text, m: re.Match[str]) -> list[str]:
    word = f'ChooseWord(who: {EACH}, from: Any(CreatureType), slot: "type")'
    some = f'Choose(who: {EACH}, from: [In(Graveyard), OwnedBy({EACH}), Chosen("type")], min: N(0), max: {ALL}, slot: "theirs")'
    t.unclear = True
    return [keep("Players", word, some), f"Move(what: {CHOSEN}, to: Hand)"]


@rule(r"each (blocking|blocked) creature is sacrificed by its controller")
def sacrificed_by(t: Text, m: re.Match[str]) -> list[str]:
    return [f"Sacrifice(who: Players, what: [Type(Creature), {m[1].title()}], count: {ALL})"]


@rule(r"each opponent chooses a permanent they control that shares a card type with the sacrificed permanent and sacrifices it")  # fmt: skip
def shares_type_with_paid(t: Text, m: re.Match[str]) -> list[str]:
    cost = t.thing("the sacrificed permanent")
    return [f"Sacrifice(who: Opponents, what: [SharesCardType({cost})])"]
