"""Sentences of damage, removal and life in which one thing is said in an unusual way."""

from __future__ import annotations

import re

from ..parse import AFTER_EVENT, NUM, NUMBERS, Refused, Text, last_rule, listing, more, rule

# ---- Numbers ----


@more("value", r"(.+) as you (cast this spell|activate this ability)")
def as_announced(t: Text, m: re.Match[str]) -> str:
    """What is divided is known as the targets are chosen. [CR 601.2d]"""
    if not re.search(r"deals X damage divided as you choose among", t.cards.about):
        raise Refused(m[0])
    return t.value(m[1])


@more("value", r"(its|~'s|that [a-z]+'s) (power|toughness) plus its (power|toughness)")
def both_sizes(t: Text, m: re.Match[str]) -> str:
    one = t.value(f"{m[1]} {m[2]}")
    ref = one[one.index("(") + 1 : -1]
    if one != f"{m[2].title()}({ref})" or m[2] == m[3]:
        raise Refused(m[0])
    return f"Sum([{one}, {m[3].title()}({ref})])"


@more(
    "value",
    r"the (?:total )?(?:amount of )?damage (?:already )?dealt to (you|it|that player|that creature) this turn",
)
def suffered(t: Text, m: re.Match[str]) -> str:
    """[CR 120.9]"""
    if m[1] in ("you", "that player"):
        return f"HowMuch(when: Damage(source: [], to: [Among({t.player(m[1])})]))"
    raise Refused(m[0])


# ---- Which ones ----


@more("filters", r"(.+?) attached to you")
def on_you(t: Text, m: re.Match[str]) -> list[str]:
    return [*t.filters(m[1]), "AttachedTo([Among(You)])"]


@more("filters", r"(.+?) with(?: an)? (odd|even) mana values?")
def odd_or_even(t: Text, m: re.Match[str]) -> list[str]:
    """Zero is even. [CR 107.1, 202.3]"""
    return [*t.filters(m[1]), "EvenManaValue" if m[2] == "even" else "Not(EvenManaValue)"]


@more(
    "filters", r"(.+? without [a-z]+) (that player controls|you control|defending player controls)"
)
def without_theirs(t: Text, m: re.Match[str]) -> list[str]:
    return [*t.filters(m[1]), *t.filters(f"permanent {m[2]}")]


# ---- Targets ----


@rule(
    r"destroy (target [^.\"]+? that player controls) of their choice(\. It can't be regenerated)?"
)
def their_pick(t: Text, m: re.Match[str]) -> list[str]:
    """The player whose turn it is chooses the target. [CR 603.3d]"""
    if t.targets or not t.when.startswith("Step("):
        raise Refused(m[0])
    what = t.target(m[1])
    who = t.player("that player")
    t.targets[-1] = f"{t.targets[-1][:-1]}, by: Some({who}))"
    return [f"Destroy{'ForGood' if m[2] else ''}({what})"]


@rule(r"target player who lost life this turn ([^.\"]+)")
def who_lost(t: Text, m: re.Match[str]) -> list[str]:
    found = t.clause(f"target player {m[1]}")
    if t.targets[-1] != "(what: [Player])" or len(t.targets) != 1:
        raise Refused(m[0])
    t.targets[-1] = "(what: [Player, Happened(when: LosesLife(who: Players), to: Player)])"
    return found


@rule(
    r"((?:destroy|tap|untap) [^.\"]*\btarget creatures)\. (~ deals "
    + NUM
    + r" damage to) each of those creatures (with [a-z ]+)"
)
def those_with(t: Text, m: re.Match[str]) -> list[str]:
    first = t.clause(m[1])
    n = len(t.targets) - 1
    if n != 0 or not m[1].startswith(("tap", "untap")):
        raise Refused(m[0])
    like = t.filters(f"creature {m[3]}")[1:]
    [second] = t.clause(f"{m[2]} you")
    return [*first, second.replace("to: You", f"to: Those(Target(0), {listing(like)})")]


@rule(
    r"(target (?:creature|permanent) (?:an opponent|you) controls?|target creature) deals damage equal to its (power|toughness) to (that player|its owner|its controller)"
)
def to_who_has_it(t: Text, m: re.Match[str]) -> list[str]:
    if t.targets or m[3] == "that player" and ("control" not in m[1] or t.that_player):
        raise Refused(m[0])
    ref = t.target(m[1])
    who = "Owner" if "owner" in m[3] else "Controller"
    return [f"Damage(source: {ref}, to: {who}({ref}), amount: {m[2].title()}({ref}))"]


@rule(r"(enchanted|equipped) creature deals " + rf"({NUM}) damage to its (owner|controller)")
def host_hurts(t: Text, m: re.Match[str]) -> list[str]:
    host = "Host(This)"
    return [f"Damage(source: {host}, to: {m[3].title()}({host}), amount: {t.amount(m[2])})"]


@rule(rf"(~|it) deals ({NUM}) damage to a (creature [^.\"]+?) chosen at random")
def some_creature(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    choose = f'Choose(from: {listing(t.filters(m[3]))}, random: true, slot: "{slot}")'
    return (
        [choose, f'Damage(to: Slot("{slot}"), amount: {t.amount(m[2])})']
        if (t.thing(m[1]) == "This")
        else t.effects("")
    )


# ---- The one with the least ----


@rule(
    r"destroy the (creature|artifact|permanent) with the (least|greatest|lowest|highest) (power|toughness|mana value)"
    r"(\. It can't be regenerated)?\. If two or more (?:creatures|artifacts|permanents) are tied for "
    r"(?:least|greatest|lowest|highest) (?:power|toughness|mana value), you choose one of them"
)
def the_least(t: Text, m: re.Match[str]) -> list[str]:
    what = t.filters(f"{m[1]} with the {m[2]} {m[3]} among {m[1]}s on the battlefield")
    slot = t.new_slot()
    return [
        f'Choose(from: {listing(what)}, slot: "{slot}")',
        f'Destroy{"ForGood" if m[4] else ""}(Slot("{slot}"))',
    ]


@rule(
    r"the player with the (most|highest|lowest|least) life(?: total)? gains control of ~"
    r"(?:\. If two or more players are tied for (?:most|highest|lowest|least) life(?: total)?, you choose one of them, "
    r"and that player gains control of ~)?"
)
def goes_to(t: Text, m: re.Match[str]) -> list[str]:
    tied = "If two or more" in m[0]
    if not tied:
        raise Refused(m[0])
    high = m[1] in ("most", "highest")
    how, best = ("Ge", "Highest") if high else ("Le", "Lowest")
    # Within the effect "it" is what gets another controller.
    return [
        f'Choose(from: [Player, Life({how}, {best}(Life, Players))], slot: "player")',
        'Lasting(what: This, does: [Control(Slot("player"))], until: Forever)',
    ]


# ---- Combat ----


def blocking_one(t: Text, event: str, effect: str) -> None:
    """ "Whenever a creature blocks a black creature, the blocking creature ..."."""
    if t.when.startswith("Blocks(") and not t.together and t.it == "Triggering":
        t.known_as.setdefault("the blocking creature", "Triggering")
    if t.when.startswith("Attacks(") and not t.together and t.it == "Triggering":
        for word in ("the attacking creature", "that attacking creature"):
            t.known_as.setdefault(word, "Triggering")


AFTER_EVENT.append(blocking_one)


@more("thing", r"the blocking creature|(?:the|that) attacking creature")
def the_fighter(t: Text, m: re.Match[str]) -> str:
    if m[0] not in t.known_as or t.targets:
        raise Refused(m[0])
    return t.known_as[m[0]]


@more("condition", rf"(at least )?({NUM})(?: or more)? creatures? (?:is|are) blocking (it|~)")
def so_many_block(t: Text, m: re.Match[str]) -> str:
    if m[3] == "it" and t.it != "This" or not (m[1] or "or more" in m[0]) or m[2] not in NUMBERS:
        raise Refused(m[0])
    return f"Compare(Count(All([Type(Creature), BlockingWhat(This)])), Ge, N({NUMBERS[m[2]]}))"


@more("condition", r"~ (blocked|was blocked by|blocked or was blocked by) (an? [^.,\"]+) this turn")
def met_this_turn(t: Text, m: re.Match[str]) -> str:
    whom = listing(t.filters(re.sub(r"^an? ", "", m[2])))
    ways = {
        "blocked": f"Happened(when: Blocks(what: [], whom: {whom}))",
        "was blocked by": f"Happened(when: BecomesBlocked(what: [], by: {whom}))",
    }
    said = [w for k, w in ways.items() if k in m[1].split(" or ")]
    if len(said) != len(m[1].split(" or ")):
        raise Refused(m[0])
    return f"Is(This, [{said[0] if len(said) == 1 else 'OneOf([' + ', '.join(said) + '])'}])"


@last_rule(
    r"(it|~|target [^.,\"]+?) gets ([+-]\d+)/([+-]\d+) until end of turn for each creature blocking it beyond the first"
)
def beyond_first(t: Text, m: re.Match[str]) -> list[str]:
    """Nothing if none blocks it any longer, rather than less than nothing. [CR 107.1b]"""
    if (what := t.thing(m[1])) != "This":
        raise Refused(m[0])
    count = "Count(All([Type(Creature), BlockingWhat(This)]))"
    more_ = f"Sum([{count}, N(-1)])"
    power, toughness = (f"Times({int(m[i])}, {more_})" for i in (2, 3))
    does = f"Lasting(what: {what}, does: [Boost(power: {power}, toughness: {toughness})])"
    return [f"If(cond: Compare({count}, Ge, N(1)), then: [{does}])"]
