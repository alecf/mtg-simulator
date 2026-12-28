"""Events and conditions that are counted: each counter, how much life one of them lost, what most
of them have in common."""

from __future__ import annotations

import re

from ..parse import COUNTERS, NUM, Refused, Text, listing, more, number, rule
from .triggers import HOST, OTHERS, of_spell, subject, those_at_once
from .triggers_delayed import later

# ---- Until some later time ----


@rule(r"until (your next turn|the end of your next turn), whenever ([^.]+?), (.+)")
def every_time_until(t: Text, m: re.Match[str]) -> list[str]:
    until = "NextTurn(You)" if m[1] == "your next turn" else "EndOfNextTurn(You)"
    return later(t, "Whenever", m[2], m[3], f"until: {until}")


@rule(r"whenever ([^.]+?) this combat, (.+)")
def every_time_this_combat(t: Text, m: re.Match[str]) -> list[str]:
    return later(t, "Whenever", m[1], m[2], "until: EndOfCombat")


# ---- What happens ----


@more(
    "event",
    r"(an opponent|a player) draws a card except the first one they draw in each of their draw steps",
)
def draws_more(t: Text, m: re.Match[str]) -> str:
    t.that_player, t.it = "TriggeringPlayer", None
    return f"Draws(who: {'Opponents' if m[1] == 'an opponent' else 'Players'}, but_first: true)"


@more("event", rf"an? (?:({COUNTERS}) )?counter is (put on|removed from) (~|{HOST}|an? .+)")
def one_counter(t: Text, m: re.Match[str]) -> str:
    """Once for each of them. [CR 603.2c]"""
    s = subject(t, m[3])
    if s.card or t.together:
        raise Refused(m[0])
    t.it = s.it
    kind = f'kind: "{m[1]}", ' if m[1] else ""
    act = "CountersPut" if m[2] == "put on" else "CountersRemoved"
    return f"{act}({kind}what: {listing(s.what)}, each: true)"


@more("event", rf"one or more (?:({COUNTERS}) )?counters are removed from (~|{HOST}|an? .+)")
def counters_removed(t: Text, m: re.Match[str]) -> str:
    s = subject(t, m[2])
    if s.card or t.together:
        raise Refused(m[0])
    t.it, t.much = s.it, "TriggeringAmount"
    kind = f'kind: "{m[1]}", ' if m[1] else ""
    return f"CountersRemoved({kind}what: {listing(s.what)})"


@more("event", rf"an? ({COUNTERS}) counter is removed from this card while it's exiled")
def removed_in_exile(t: Text, m: re.Match[str]) -> str:
    t.it, t.works_in = "This", "Exile"
    return f'CountersRemoved(kind: "{m[1]}", what: [This], each: true)'


@more(
    "event", rf"one or more ({COUNTERS}) counters are put on (planeswalkers|creatures) you control"
)
def put_on_several(t: Text, m: re.Match[str]) -> str:
    t.together, t.it = True, None
    those_at_once(t, False)
    t.much = "TriggeringAmount"
    return f'CountersPut(kind: "{m[1]}", what: {listing(t.filters(f"{m[2]} you control"))})'


@more("event", r"the beginning of (your|the|each other player's) first upkeep")
def first_upkeep(t: Text, m: re.Match[str]) -> str:
    if m[1] == "the":
        t.provided.append("Compare(TurnNumber, Eq, N(1))")
        whose = "Players"
    else:
        whose = "You" if m[1] == "your" else OTHERS
        who = "You" if m[1] == "your" else "TriggeringPlayer"
        t.provided.append(f"Compare(TurnsTaken({who}), Eq, N(1))")
    t.that_player = "TriggeringPlayer"
    return f"Step(step: Upkeep, whose: {whose}, first: true)"


BLUE = {"white": "White", "blue": "Blue", "black": "Black", "red": "Red", "green": "Green"}


@of_spell(rf"with one or more ({'|'.join(BLUE)}) mana symbols in its mana cost")
def spell_of_symbols(t: Text, m: re.Match[str]) -> list[str]:
    symbols = f"ManaSymbols([{BLUE[m[2]]}], Triggering)"
    t.provided.append(f"Compare({symbols}, Ge, N(1))")
    t.much = symbols
    return []


# ---- What has to be so ----


@more(
    "condition",
    rf"(an opponent|a player) (lost|was dealt|has lost|has been dealt) ({NUM}) or more (life|damage|combat damage) this turn",
)
def one_lost_so_much(t: Text, m: re.Match[str]) -> str:
    """One of them alone, not all of them together."""
    if (m[2].endswith("lost")) != (m[4] == "life"):
        raise Refused(m[0])
    those = "Opponents" if m[1] == "an opponent" else "Players"
    each = {
        "life": 'LifeLost(Slot("it"))',
        "damage": 'DamageTaken(Slot("it"))',
        "combat damage": 'HowMuch(when: Damage(source: [], to: [Among(Slot("it"))], combat_only: true))',
    }[m[4]]
    return f"Compare(Most(of: {those}, each: {each}), Ge, {number(m[3])})"


@more("condition", r"an opponent (?:was|has been) dealt noncombat damage this turn")
def dealt_otherwise(t: Text, m: re.Match[str]) -> str:
    """More damage than all the combat damage."""
    each = 'HowMuch(when: Damage(source: [], to: [Among(Slot("it"))]{}))'
    parts = f"{each.format('')}, Times(-1, {each.format(', combat_only: true')})"
    return f"Compare(Most(of: Opponents, each: Sum([{parts}])), Gt, N(0))"


@more("condition", r"it's your first, second, or third turn of the game")
def early_turn(t: Text, m: re.Match[str]) -> str:
    return "AllOf([TurnOf(You), Compare(TurnsTaken(You), Le, N(3))])"


@more("condition", rf"you control ({NUM}) or more (.+?) with the same name(?: as one another)?")
def of_one_name(t: Text, m: re.Match[str]) -> str:
    what = [*t.filters(m[2]), "ControlledBy(You)"]
    return f"Compare(MostOfOneName(All({listing(what)})), Ge, {number(m[1])})"


@more(
    "condition",
    rf"(you control|defending player controls) ({NUM}) or more creatures that share a creature type",
)
def of_one_type(t: Text, m: re.Match[str]) -> str:
    who = "You" if m[1] == "you control" else "Defender"
    return f"Compare(MostOfOneType(All([Type(Creature), ControlledBy({who})])), Ge, {number(m[2])})"


@more("condition", rf"there are ({NUM}) or more mana values among cards in your graveyard")
def many_values(t: Text, m: re.Match[str]) -> str:
    return f"Compare(Different(ManaValue, All([In(Graveyard), OwnedBy(You)])), Ge, {number(m[1])})"


@more(
    "condition",
    rf"there are ({NUM}) or more basic land types among lands (you control|that player controls)",
)
def many_land_types(t: Text, m: re.Match[str]) -> str:
    who = "You" if m[2] == "you control" else t.player("that player")
    lands = f"All([Type(Land), ControlledBy({who})])"
    return f"Compare(BasicLandTypes({lands}), Ge, {number(m[1])})"


@more("condition", r"you control a creature with power greater than its base power")
def one_is_stronger(t: Text, m: re.Match[str]) -> str:
    return "Exists([Type(Creature), Pumped, ControlledBy(You)])"


@more("event", r"a creature you control with power greater than its base power (.+)")
def stronger_one_does(t: Text, m: re.Match[str]) -> str:
    when = t.event(f"a creature you control {m[1]}")
    if t.it != "Triggering" or t.together:
        raise Refused(m[0])
    t.provided.append("Is(Triggering, [Pumped])")
    return when


@more(
    "condition", r"a player (?:controls more (.+)|has more (cards in hand)) than each other player"
)
def one_has_most(t: Text, m: re.Match[str]) -> str:
    """The most, and nobody else has as many."""
    if m[2]:
        most = 'Most(of: Players, each: HandSize(Slot("it")))'
        those = f"All([Player, HasCards(Hand, Ge, {most})])"
    else:
        what = t.filters(m[1])
        theirs = f"Count(All({listing([*what, 'ControlledBy(Slot(' + chr(34) + 'it' + chr(34) + '))'])}))"
        those = f"All([Player, Controls({listing(what)}, Ge, Most(of: Players, each: {theirs}))])"
    return f"Compare(Count({those}), Eq, N(1))"


@more(
    "event", r"another creature becomes the target of an ability of (a land you control named .+)"
)
def targeted_by_ability_of(t: Text, m: re.Match[str]) -> str:
    by = listing(["Not(Spell)", f"SourceIs({listing(t.filters(m[1].partition(' ')[2]))})"])
    t.it = "Triggering"
    return f"Targeted(what: [Type(Creature), In(Battlefield), Other], by: {by})"


@more("event", r"a player puts (an? [^,]+) onto the battlefield")
def anybody_puts(t: Text, m: re.Match[str]) -> str:
    """Whoever does it, under whose control it enters doesn't matter."""
    when = t.event(f"{m[1]} enters")
    if t.together or not re.fullmatch(r"Moves\(.*\bto: Battlefield\)", when):
        raise Refused(m[0])
    t.that_player = "TriggeringPlayer"
    return when.removesuffix(")") + ", put_by: Players)"


@rule(r"that player returns an? ([a-z]+) they control to its owner's hand")
def they_return_one(t: Text, m: re.Match[str]) -> list[str]:
    who = t.player("that player")
    slot = t.new_slot()
    those = listing([*t.noun(m[1]), f"ControlledBy({who})"])
    return [
        f'Choose(who: {who}, from: {those}, slot: "{slot}")',
        f'Move(what: Slot("{slot}"), to: Hand)',
    ]
