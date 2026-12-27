"""More sentences of well-known cards: damage to players and what they control, counters of something
that has left, players who are attacked, halves, and what each player does with their creatures."""

from __future__ import annotations

import re

from ..parse import COUNTERS, NUM, Refused, Text, about_it, listing, more, number, rule
from .effects_values import STATS, one
from .effects_wanted import settled

THEIR = "ControlledBy(Opponents)"
KINDS = {
    "creature": "Creature",
    "planeswalker": "Planeswalker",
    "artifact": "Artifact",
    "land": "Land",
}


# ---- Damage ----


@rule(
    rf"(~|it) deals ({NUM}) damage to each opponent and each (creature|planeswalker)(?: and (planeswalker))? they control"
)
def them_and_theirs(t: Text, m: re.Match[str]) -> list[str]:
    """One source and one event. [CR 120.4]"""
    if m[1] == "it" and one(t, "it") != "This":
        raise Refused(m[0])
    kinds = [f"Type({KINDS[k]})" for k in m.group(3, 4) if k]
    what = kinds[0] if len(kinds) == 1 else f"OneOf({listing(kinds)})"
    return [f"Damage(to: Each([Opponents, All([{what}, {THEIR}])]), amount: {t.amount(m[2])})"]


@rule(rf"each (creature|[A-Z][a-z]+) deals ({NUM}) damage to its controller")
def each_hits_its_own(t: Text, m: re.Match[str]) -> list[str]:
    hit = f'Damage(source: Slot("each"), to: Controller(Slot("each")), amount: {t.amount(m[2])})'
    return [f'ForEach(what: All({listing(t.filters(m[1]))}), slot: "each", do: [{hit}])']


@rule(rf"~ deals ({NUM}) damage to that permanent or player")
def hits_the_same(t: Text, m: re.Match[str]) -> list[str]:
    if not t.when.startswith("Damage(") or "to: []" not in t.when or t.targets:
        raise Refused(m[0])
    return [f"Damage(to: TriggeringOther, amount: {t.amount(m[1])})"]


@rule(
    r"(~ deals damage to each opponent|each opponent loses life) equal to (the number of [^.\"]+? (?:they|that opponent|that "
    r"player) controls?|the number of creatures attacking them)"
)
def as_many_as_theirs(t: Text, m: re.Match[str]) -> list[str]:
    """Another number for each of them."""
    who = 'Slot("they")'
    if m[2].endswith("attacking them"):
        n = f"Count(All([Type(Creature), AttackingWhom({who})]))"
    else:
        state = Text(t.cards, that_player=who)
        n = state.value(
            re.sub(r"(?:they|that opponent|that player) controls?$", "that player controls", m[2])
        )
        if who not in n:
            raise Refused(m[0])
    does = (
        f"Damage(to: {who}, amount: {n})"
        if m[1].startswith("~")
        else f"LoseLife(who: {who}, amount: {n})"
    )
    return [f'ForEach(what: Opponents, slot: "they", do: [{does}])']


# ---- The same number again ----


@rule(
    r"([^\"]*?\bX\b[^\"]*?, where X is ([^.\"]+))\. ((?:You|Each opponent|That player) (?:gains?|loses?) X life)"
)
def x_again(t: Text, m: re.Match[str]) -> list[str]:
    if re.search(r"\b(?:target|its|those|their|it)\b", m[2]):
        raise Refused(m[0])
    n = t.copy().value(m[2])
    out = t.copy().clause(m[1])
    if all(re.match(r"(?:Draw|LoseLife|GainLife)\(", e) for e in out) and not re.search(
        r"Hand|Library|Life", n
    ):
        return [
            *t.clause(m[1]),
            *t.clause(f"{m[3]}, where X is {m[2]}"),
        ]  # Nothing that it counts has changed.
    said = m[1].removesuffix(f", where X is {m[2]}")
    first, x = settled(t, m[2])
    return [first, *t.clause(f"{said}, where X is {x}"), *t.clause(f"{m[3]}, where X is {x}")]


@rule(r"each creature gets twice -X/-X until end of turn")
def twice_less(t: Text, m: re.Match[str]) -> list[str]:
    n = f"Times(-2, {t.x()})"
    return [f"Lasting(what: All([Type(Creature)]), does: [Boost(power: {n}, toughness: {n})])"]


@rule(
    rf"each creature your opponents control gets -1/-1 until end of turn for each ({COUNTERS}) counter its controller has"
)
def less_for_each_counter(t: Text, m: re.Match[str]) -> list[str]:
    n = f'Times(-1, Counters("{m[1]}", Slot("they")))'
    does = f'Lasting(what: All([Type(Creature), ControlledBy(Slot("they"))]), does: [Boost(power: {n}, toughness: {n})])'
    return [f'ForEach(what: Opponents, slot: "they", do: [{does}])']


# ---- Counters ----


@rule(r"put (?:those|its) counters on (~|target [^.\"]+|up to one target [^.\"]+)")
def its_counters(t: Text, m: re.Match[str]) -> list[str]:
    """As many of each kind as it had. [CR 122.8]"""
    if t.targets or not re.search(r"from: Battlefield", t.when) or t.together:
        raise Refused(m[0])
    of = "Triggering" if "what: [This]" not in t.when else "This"
    on = "This" if m[1] == "~" else t.target(m[1])
    if of == on:
        raise Refused(m[0])
    return [f"SameCounters(of: {of}, on: {on})"]


@rule(r"(?:you may )?move all counters from ~ onto (target [^.\"]+)")
def move_them_all(t: Text, m: re.Match[str]) -> list[str]:
    does = f"MoveCounters(from: This, onto: {t.target(m[1])})"
    return [f"May(then: [{does}])"] if m[0].startswith("you may") else [does]


@rule(r"(each opponent|target opponent|target player) loses all counters")
def loses_counters(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 122.1]"""
    who = "Opponents" if m[1] == "each opponent" else t.player(m[1])
    return [f"RemoveCounters(from: {who})"]


# ---- Players ----


@rule(
    r"(create [^\"]+? tokens?|(?:you )?draw a card|you gain \d+ life)\. Each opponent attacking that player does the same"
)
def they_do_the_same(t: Text, m: re.Match[str]) -> list[str]:
    """Of the players who attack the enchanted one, those who are your opponents."""
    if not t.when.startswith("AttacksWith(whom: [Among(Host(This))]"):
        raise Refused(m[0])
    [does] = t.clause(m[1])
    mine = re.fullmatch(r"(Create|Draw|GainLife)\((?:who: You(?:, )?)?(.*)\)", does)
    if not mine or 'slot: "' in does:
        raise Refused(m[0])
    who = "Those(Opponents, [Opponent, Controls([Type(Creature), AttackingWhom(Host(This))], Ge, N(1))])"
    rest = f", {mine[2]}" if mine[2] else ""
    return [does, f"{mine[1]}(who: {who}{rest})"]


@rule(r"each player ~ attacked this turn loses the game")
def attacked_players_lose(t: Text, m: re.Match[str]) -> list[str]:
    return ["LoseGame(Those(Players, [Player, Happened(when: Attacks(what: [This]), to: Other)]))"]


@rule(r"choose a player with the most life or tied for most life\. ([^\"]*\bthat player\b[^\"]*)")
def the_healthiest(t: Text, m: re.Match[str]) -> list[str]:
    if t.targets:
        raise Refused(m[0])
    state = t.copy()
    state.that_player = 'Slot("chosen")'
    rest = state.effects(m[1].removesuffix(".") + ".")
    if 'Slot("chosen")' not in str((rest, state.targets)):
        raise Refused(m[0])
    t.__dict__.update(state.__dict__)
    t.that_player = None
    return ['Choose(from: [Player, Life(Ge, Highest(Life, Players))], slot: "chosen")', *rest]


@rule(
    r"each player sacrifices half the ([^,.\"]+?) they control(?: of their choice)?, rounded (up|down)"
)
def half_of_theirs(t: Text, m: re.Match[str]) -> list[str]:
    """How many is settled for all of them before anybody sacrifices any. [CR 101.4, 107.1a]"""
    what = t.filters(m[1])
    those = f"All({listing([*what, 'ControlledBy(Slot("they"))'])})"
    n = f"Half(of: Count({those}){', up: true' if m[2] == 'up' else ''})"
    return [
        'ForEach(what: Players, slot: "they", do: ['
        f'Choose(who: Slot("they"), from: {listing([*what, 'ControlledBy(Slot("they"))'])}, min: {n}, max: {n}, '
        'slot: "theirs"), Note(what: Each([Slot("those"), Slot("theirs")]), slot: "those")])',
        'Sacrifice(who: Players, what: [Among(Slot("those"))], count: N(1000))',
    ]


@rule(
    r"each player chooses any number of creatures they control with total (power|toughness) (\d+) or less, then sacrifices "
    r"all other creatures they control"
)
def keep_the_small(t: Text, m: re.Match[str]) -> list[str]:
    n = 'Count(All([Type(Creature), ControlledBy(Slot("they"))]))'
    return [
        'ForEach(what: Players, slot: "they", do: [Choose(who: Slot("they"), from: [Type(Creature), '
        f'ControlledBy(Slot("they"))], min: N(0), max: {n}, together: [Total({STATS[m[1]]}, Le, N({m[2]}))], slot: '
        '"theirs"), Note(what: Each([Slot("kept"), Slot("theirs")]), slot: "kept")])',
        'Sacrifice(who: Players, what: [Type(Creature), Not(Among(Slot("kept")))], count: N(1000))',
    ]


@rule(
    r"each player exiles all (creature|artifact) cards from their graveyard, then sacrifices all \1s they control, then puts all "
    r"cards they exiled this way onto the battlefield"
)
def the_dead_live(t: Text, m: re.Match[str]) -> list[str]:
    """Each step is one of all players at once. [CR 101.4]"""
    kind = f"Type({m[1].title()})"
    return [
        f'Move(what: All([{kind}, In(Graveyard)]), to: Exile, slot: "exiled")',
        f"Sacrifice(who: Players, what: [{kind}], count: N(1000))",
        'Move(what: Slot("exiled"), to: Battlefield, under: Owner)',
    ]


@rule(
    r"each opponent chooses a permanent they control of each permanent type and sacrifices the rest"
)
def one_of_each_type(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 110.4]"""
    who = 'Slot("they")'
    out = []
    for kind in ("Artifact", "Battle", "Creature", "Enchantment", "Land", "Planeswalker"):
        out.append(f'Choose(who: {who}, from: [Type({kind}), ControlledBy({who})], slot: "one")')
        out.append('Note(what: Each([Slot("kept"), Slot("one")]), slot: "kept")')
    return [
        f'ForEach(what: Opponents, slot: "they", do: {listing(out)})',
        'Sacrifice(who: Opponents, what: [Not(Among(Slot("kept")))], count: N(1000))',
    ]


# ---- What is hit ----


@rule(
    r"destroy each nonland permanent with mana value X whose controller was dealt combat damage by ~ this turn"
)
def of_those_hit(t: Text, m: re.Match[str]) -> list[str]:
    hit = "Happened(when: Damage(source: [This], to: [Player], combat_only: true), to: Player)"
    who = f"Those(Players, [Player, {hit}])"
    return [f"Destroy(All([Not(Type(Land)), ManaValue(Eq, {t.x()}), ControlledBy({who})]))"]


@rule(r"destroy target creature if no other creature has greater power")
def if_none_is_stronger(t: Text, m: re.Match[str]) -> list[str]:
    who = t.target("target creature")
    cond = f"Not(Exists([Type(Creature), Not(Among({who})), Power(Gt, Power({who}))]))"
    return [f"If(cond: {cond}, then: [Destroy({who})])"]


@rule(r"~ must be blocked each combat this turn if able")
def every_combat(t: Text, m: re.Match[str]) -> list[str]:
    return ["Rules(rules: [Must(what: BeBlocked(what: [Among(This)]))])"]


@rule(r"(untap|tap) (an?|another) ([^.,\"]+? you control)")
def one_of_yours(t: Text, m: re.Match[str]) -> list[str]:
    """Whichever you choose now: it isn't a target. [CR 115.10]"""
    if "target" in m[3] or t.unclear:
        raise Refused(m[0])
    what = t.filters(m[3])
    if m[2] == "another":
        if not t.other_is_this():
            raise Refused("other than which")
        what.append("Other")
    slot = t.new_slot()
    t.unclear = True
    return [f'Choose(from: {listing(what)}, slot: "{slot}")', f'{m[1].title()}(Slot("{slot}"))']


@rule(
    r"choose target artifact a player controls and target artifact card in that player's graveyard\. If both targets are still "
    r"legal as this ability resolves, that player simultaneously sacrifices the artifact and returns the artifact card to the "
    r"battlefield"
)
def one_for_another(t: Text, m: re.Match[str]) -> list[str]:
    if t.targets:
        raise Refused(m[0])
    a = t.target("target artifact")
    t.targets.append(f"(what: [Type(Artifact), In(Graveyard), OwnedBy(Controller({a}))])")
    t.players.append(False)
    t.unclear = True
    return [
        f"If(cond: Compare(Count(Each([{a}, Target(1)])), Eq, N(2)), then: [Sacrifice(who: Controller({a}), "
        f"what: [Among({a})]), Move(what: Target(1), to: Battlefield, under: Owner)])"
    ]


# ---- Commanders ----


@rule(r"put all commanders from the command zone onto the battlefield under your control")
def all_commanders(t: Text, m: re.Match[str]) -> list[str]:
    return ["Move(what: All([Commander, In(Command)]), to: Battlefield, under: You)"]


# ---- Cards ----


@rule(r"put one of them onto the battlefield( tapped)?")
def one_of_them(t: Text, m: re.Match[str]) -> list[str]:
    if t.group != "Now(Triggering)" or t.targets or "to: Graveyard" not in t.when:
        raise Refused(m[0])
    slot = t.new_slot()
    t.unclear = True
    return [
        f'Choose(from: [In(Graveyard), Among(Now(Triggering))], slot: "{slot}")',
        f'Move(what: Slot("{slot}"), to: Battlefield{", tapped: true" if m[1] else ""})',
    ]


@rule(
    r"exile up to one target creature you own, then search your library for a basic land card\. Put both cards onto the "
    r"battlefield under your control, then shuffle"
)
def both_enter(t: Text, m: re.Match[str]) -> list[str]:
    who = t.target("up to one target creature you own")
    return [
        f'Move(what: {who}, to: Exile, slot: "exiled")',
        'Search(what: [Type(Land), Supertype(Basic)], slot: "found")',
        'Move(what: Each([Slot("exiled"), Slot("found")]), to: Battlefield, under: You)',
        "Shuffle()",
    ]


@rule(
    r"([Rr]eturn|[Pp]ut) ([^\"]+? to the battlefield|[^\"]+? onto the battlefield[^.\"]*)\. Each of them is an? ([^\"]+? in addition to its other types)"
)
def each_of_them_is(t: Text, m: re.Match[str]) -> list[str]:
    """The same as "They are 1/1 Spirits ... in addition to their other types"."""
    out = t.clause(f"{m[1]} {m[2]}")
    moved = re.fullmatch(r"(Move\(what: (?!Slot).+, to: Battlefield.*)\)", out[-1])
    if not moved or 'slot: "' in moved[1]:
        raise Refused(m[0])
    slot = t.new_slot()
    said = about_it(t, f"it's a {m[3]}", slot)
    if not said.startswith(f'Lasting(what: Slot("{slot}")') or "until: Forever" not in said:
        raise Refused(said)
    t.unclear = True
    return [*out[:-1], f'{moved[1]}, slot: "{slot}")', said]


# ---- Numbers ----


@more("value", r"the amount of damage dealt to it this turn")
def damage_it_took(t: Text, m: re.Match[str]) -> str:
    """Also after it died. [CR 608.2h]"""
    who = one(t, "it")
    return (
        f"HowMuch(when: Damage(source: [], to: [{'This' if who == 'This' else f'Among({who})'}]))"
    )


@more("value", r"the number of creatures that were exiled under your opponents' control this turn")
def theirs_exiled(t: Text, m: re.Match[str]) -> str:
    return "HowOften(when: Moves(what: [Type(Creature), ControlledBy(Opponents)], from: Battlefield, to: Exile))"


@more("condition", rf"X is ({NUM}) or (more|less)")
def x_is_enough(t: Text, m: re.Match[str]) -> str:
    return f"Compare({t.x()}, {'Ge' if m[2] == 'more' else 'Le'}, {number(m[1])})"
