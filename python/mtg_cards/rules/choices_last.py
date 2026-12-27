"""Copies of cards that are cast, one thing for each player, mana values that decide, and what somebody
chooses on the few cards that say it in their own way.
"""

import re

from ..parse import (
    NUM,
    Refused,
    Text,
    listing,
    more,
    number,
    rule,
)
from .library import Cards, known, remember, seen

# ---- Copies of cards ----

COPIED = r"it|that card|them|those cards|each of them|the exiled cards?"
COPY = r"the cop(?:y|ies)|any number of the copies"


@rule(
    rf"(?:(exile [^.\"]+?)(?: and |, then |\. ))?copy ({COPIED})( twice| three times)?"
    rf"(?:\. You may|, then you may|, and you may) cast ({COPY})( without paying (?:its|their) mana costs?)?"
)
def copy_and_cast(t: Text, m: re.Match[str]) -> list[str]:
    """The copies are where the cards are, and are cast while this resolves. [CR 707.12, 707.12a]"""
    first = t.clause(m[1]) if m[1] else []
    if m[1]:
        # What was exiled is in a slot only if somebody asks for it.
        cards, first = just_exiled(t, first, m[2])
    else:
        found = known(t, "it" if m[2] == "that card" else m[2])
        if not found or found.zone != "Exile":
            raise Refused(f"what is copied: {m[2]!r}")
        cards = found
    times = {None: 1, " twice": 2, " three times": 3}[m[3]]
    several = cards.many or times > 1
    if several != (m[4] != "the copy") or cards.many and m[2] in ("it", "that card"):
        raise Refused(m[0])
    slots = [f"copy {i + 1}" if times > 1 else "copy" for i in range(times)]
    copies = [f'CopyCard(what: {cards.ref}, slot: "{s}")' for s in slots]
    refs = [f'Slot("{s}")' for s in slots]
    what = refs[0] if times == 1 else f"Each({listing(refs)})"
    many = ", any_number: true" if several else ""
    t.unclear = t.gone = True
    remember(t, one=None, pile=None, chosen=False)
    return [*first, *copies, f"{'CastFree' if m[5] else 'CastPaying'}(what: {what}{many})"]


def just_exiled(t: Text, found: list[str], said: str) -> tuple[Cards, list[str]]:
    w = re.fullmatch(r'Move\(what: (.+?), to: Exile(?:, slot: "([^"]+)")?\)', found[-1])
    if not w:
        raise Refused("what is copied")
    target = re.fullmatch(r"Target\((\d+)\)", w[1])
    if target:
        limits = t.targets[int(target[1])]
        many = "max: " in limits
    elif w[1].startswith('Slot("'):
        many = "max: " in found[-2] or not found[-2].startswith("Choose(")
    else:
        raise Refused("what is copied")
    if many != (said in ("them", "those cards", "each of them", "the exiled cards")):
        raise Refused(f"what {said!r} are")
    slot = w[2] or t.new_slot()
    found[-1] = f'Move(what: {w[1]}, to: Exile, slot: "{slot}")'
    return Cards(f'Slot("{slot}")', many, "Exile"), found


# ---- One for each player ----

CHOSEN = 'Slot("chosen")'
OF_P = {
    "that player controls": ('ControlledBy(Slot("p"))', "Battlefield"),
    "they control": ('ControlledBy(Slot("p"))', "Battlefield"),
    "in that player's graveyard": ('In(Graveyard), OwnedBy(Slot("p"))', "Graveyard"),
}


@rule(
    rf"for each (player|opponent), (?:you )?choose an? ([^.,\"]+?) ({'|'.join(OF_P)})(?:\. |, )(?:[Tt]hen )?([^\"]+)",
)
def one_of_each(t: Text, m: re.Match[str]) -> list[str]:
    """You choose all of them before anything else is done."""
    # "A creature with the greatest power among creatures that player controls": among theirs.
    if re.search(r"\btarget\b| or an? |\bamong\b", m[2]):
        raise Refused(m[0])
    whose, zone = OF_P[m[3]]
    f = t.filters(m[2])
    # "The greatest among those that player controls": theirs would be left out of the comparison.
    if any(x.startswith("In(") or "est(" in x for x in f):
        raise Refused(m[2])
    who = "Players" if m[1] == "player" else "Opponents"
    chosen = [
        f'ForEach(what: {who}, slot: "p", do: [Choose(from: {listing([whose, *f])}, slot: "one"), '
        f'Note(what: Each([{CHOSEN}, Slot("one")]), slot: "chosen")])'
    ]
    rest = m[4].rstrip(".")
    kind = r"(creature|artifact|enchantment|land|permanent)s?"
    if n := re.fullmatch(
        rf"each player sacrifices all {kind} they control not chosen this way", rest, re.I
    ):
        others = listing([*t.filters(n[1]), f"Not(Among({CHOSEN}))"])
        done = [f"Sacrifice(who: Players, what: {others}, count: N(1000))"]
    elif n := re.fullmatch(rf"destroy all {kind} except {kind} chosen this way", rest, re.I):
        if n[1] != n[2]:
            raise Refused(rest)
        done = [f"Destroy(All({listing([*t.filters(n[1]), f'Not(Among({CHOSEN}))'])}))"]
    elif re.fullmatch(r"destroy (the chosen permanents|those permanents)", rest, re.I):
        done = [f"Destroy({CHOSEN})"]
    elif re.fullmatch(
        r"each player sacrifices all other creatures they control that don't share a creature type "
        r"with the chosen creature they control", rest, re.I,
    ):  # fmt: skip
        own = f'Those({CHOSEN}, [ControlledBy(Slot("p"))])'
        stays = f'Note(what: Each([Slot("stays"), {own}, All([Type(Creature), ControlledBy(Slot("p")), SharesCreatureType({own})])]), slot: "stays")'  # fmt: skip
        done = [
            f'ForEach(what: Players, slot: "p", do: [{stays}])',
            'Sacrifice(who: Players, what: [Type(Creature), Not(Among(Slot("stays")))], count: N(1000))',
        ]
    else:
        remember(t, one=None, pile=Cards(CHOSEN, True, zone), chosen=False)
        t.unclear = True
        done = t.effects(rest[:1].upper() + rest[1:] + ".")
        if "chosen" not in str(done):
            raise Refused(rest)
    t.unclear = t.gone = True
    return [*chosen, *done]


# ---- Its mana value ----


@more("condition", r"(that card|it)(?:'s|s) mana value is (?:(less|greater) than or equal to (.+)|(\d+)(?: or (less|greater))?)")  # fmt: skip
def costs_so_much(t: Text, m: re.Match[str]) -> str:
    """As it was last, if it is gone. [CR 608.2h]"""
    cards = known(t, m[1])
    if cards and not cards.many:
        ref = cards.ref
    elif t.targets and not seen(t).one and not seen(t).pile:
        things = [i for i, player in enumerate(t.players) if not player]
        if len(things) != 1 or "max: " in t.targets[things[0]] or t.it and t.it != "This":
            raise Refused(m[0])
        ref = f"Target({things[0]})"
    else:
        raise Refused(m[0])
    how = {"less": "Le", "greater": "Ge", None: "Eq"}[m[2] or m[5]]
    if m[3] and re.search(r"\bits\b|\btheir\b|\bthat\b", m[3]):
        raise Refused(m[3])
    value = t.value(m[3]) if m[3] else f"N({m[4]})"
    return f"Compare(ManaValue({ref}), {how}, {value})"


# ---- The exiled cards that weren't cast ----


@rule(
    r"(that player puts|put) the exiled cards that weren't cast this way on the bottom of (their|that) "
    r"library in a random order"
)
def put_back(t: Text, m: re.Match[str]) -> list[str]:
    pile = seen(t).pile
    if not pile or (m[1] == "put") != (m[2] == "that") or not pile.ref.startswith('Slot("'):
        raise Refused(m[0])
    return [f"Move(what: Those({pile.ref}, [In(Exile)]), to: Library, bottom: true, random: true)"]


# ---- One card each ----


def target_players(t: Text, limits: str) -> str:
    """Several players as one target."""
    t.targets.append(f"(what: [Player], {limits})")
    t.players.append(True)
    return f"Target({len(t.targets) - 1})"


@rule(
    r"choose two target players\. Each of them searches their library for a card, then shuffles and "
    r"puts that card on top"
)
def both_search(t: Text, m: re.Match[str]) -> list[str]:
    who = target_players(t, "min: N(2), max: N(2)")
    return [
        f'ForEach(what: {who}, slot: "p", do: [Search(who: Slot("p"), slot: "it"), '
        'Shuffle(who: Slot("p"), except: Slot("it"))])'
    ]


@rule(r"look at a card at random in (target player|target opponent)'s hand")
def peek(t: Text, m: re.Match[str]) -> list[str]:
    who = t.player(m[1])
    t.unclear = True
    return [
        f'Choose(from: [In(Hand), OwnedBy({who})], random: true, slot: "seen")',
        'Reveal(what: Slot("seen"), to: You)',
    ]


@rule(r"exile any number of target players' graveyards")
def their_graveyards(t: Text, m: re.Match[str]) -> list[str]:
    who = target_players(t, "min: N(0), max: Count(Players)")
    return [f"Move(what: All([In(Graveyard), OwnedBy({who})]), to: Exile)"]


@rule(r"gain control of target ([^.]*?spell)\. You may choose new targets for it")
def takes_the_spell(t: Text, m: re.Match[str]) -> list[str]:
    found = t.clause(f"Gain control of target {m[1]}")
    return [*found, f"ChangeTargets(what: Target({len(t.targets) - 1}), how: New)"]


@more("each", r"coin that (?:came|comes) up heads")
def heads(t: Text, m: re.Match[str]) -> str:
    return 'Stored("flip")'


@rule(r"take an extra turn after this one for each coin that comes up heads")
def turns_for_heads(t: Text, m: re.Match[str]) -> list[str]:
    return ['ExtraTurn(count: Stored("flip"))']


@rule(
    rf"any number of target players each mill ({NUM}) cards\. If you're the monarch, each of those "
    rf"players mills ({NUM}) cards instead"
)
def mill_more(t: Text, m: re.Match[str]) -> list[str]:
    who = target_players(t, "min: N(0), max: Count(Players)")
    few, many = number(m[1]), number(m[2])
    count = t.condition("you're the monarch")
    return [
        f"If(cond: {count}, then: [Mill(who: {who}, count: {many})], "
        f"or_else: [Mill(who: {who}, count: {few})])"
    ]
