"""More sentences of well-known cards: damage to players and what they control, counters of something
that has left, players who are attacked, halves, and what each player does with their creatures."""

from __future__ import annotations

import re

from ..parse import COUNTERS, NUM, Refused, Text, listing, more, number, rule

KINDS = {
    "creature": "Creature",
    "planeswalker": "Planeswalker",
    "artifact": "Artifact",
    "land": "Land",
}


# ---- Damage ----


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


# ---- Players ----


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


def one_of_them(t: Text, m: re.Match[str]) -> list[str]:
    if t.group != "Now(Triggering)" or t.targets or "to: Graveyard" not in t.when:
        raise Refused(m[0])
    slot = t.new_slot()
    t.unclear = True
    return [
        f'Choose(from: [In(Graveyard), Among(Now(Triggering))], slot: "{slot}")',
        f'Move(what: Slot("{slot}"), to: Battlefield{", tapped: true" if m[1] else ""})',
    ]


# ---- Numbers ----


@more("value", r"the number of creatures that were exiled under your opponents' control this turn")
def theirs_exiled(t: Text, m: re.Match[str]) -> str:
    return "HowOften(when: Moves(what: [Type(Creature), ControlledBy(Opponents)], from: Battlefield, to: Exile))"


@more("condition", rf"X is ({NUM}) or (more|less)")
def x_is_enough(t: Text, m: re.Match[str]) -> str:
    return f"Compare({t.x()}, {'Ge' if m[2] == 'more' else 'Le'}, {number(m[1])})"
