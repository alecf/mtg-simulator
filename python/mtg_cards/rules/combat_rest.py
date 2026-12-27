"""What is left of combat, life and turns: who blocked whom this turn, what assigns its damage in
another way, and turns that are never begun. [CR 119, 500.7, 509, 510]"""

from __future__ import annotations

import re

from ..parse import Parser, Refused, Text, describes, listing, more, objects, one_of, rule
from .combat import aim
from .combat_life import SEVERAL

# ---- Which ones ----


def met(t: Text, how: str, whom: str) -> str:
    """What has blocked one of these this turn, or was blocked by one."""
    if whom == "~":
        by = "[This]"
    elif "target " in whom:
        by = f"[Among({aim(t, whom)})]"
        if t.players[-1]:
            raise Refused(whom)
    else:
        by = listing(t.filters(re.sub(r"^an? ", "", whom)))
    ways = {
        "blocked": f"Happened(when: Blocks(what: [], whom: {by}))",
        "was blocked by": f"Happened(when: BecomesBlocked(what: [], by: {by}))",
    }
    return one_of([ways[w] for w in how.replace("were", "was").split(" or ")])


@more(
    "filters",
    r"(creatures?) that (blocked|(?:was|were) blocked by|blocked or (?:was|were) blocked by) "
    r"(~|an? [^.,\"]+?|target [^.,\"]+?) this turn",
)
def met_one(t: Text, m: re.Match[str]) -> list[str]:
    return [*t.filters(m[1]), met(t, m[2], m[3])]


@more("player", r"each (player|opponent) who (controls|doesn't control) an? ([^.,\"]+)")
def who_has(t: Text, m: re.Match[str]) -> str:
    has = (
        f"Controls({listing(t.filters(m[3]))}, {'Ge, N(1)' if m[2] == 'controls' else 'Eq, N(0)'})"
    )
    return f"All([{m[1].title()}, {has}])"


@more(
    "value",
    r"(?:the number of )?opponents? whose life total is less than half (?:their|your) starting life total",
)
def nearly_beaten(t: Text, m: re.Match[str]) -> str:
    """Less than 12.5 is less than 13."""
    return "Count(All([Opponent, Life(Lt, Half(of: StartingLife, up: true))]))"


# ---- Life ----


@rule(r"(you may )?gain life equal to the (power|toughness|mana value) of (target [^.,\"]+)")
def gain_its(t: Text, m: re.Match[str]) -> list[str]:
    ref = aim(t, m[3])
    if t.players[-1]:
        raise Refused(m[0])
    size = {"power": "Power", "toughness": "Toughness", "mana value": "ManaValue"}[m[2]]
    gain = f"GainLife(who: You, amount: {size}({ref}))"
    return [f"May(then: [{gain}])" if m[1] else gain]


@rule(r"it becomes equal to your starting life total")
def as_at_first(t: Text, m: re.Match[str]) -> list[str]:
    if not re.search(r"\bif your life total is [^.,]+, it becomes equal to", t.cards.about):
        raise Refused(m[0])
    return ["SetLife(who: You, to: StartingLife)"]


@rule(r"you may have your life total become (the [^.\"]+)")
def if_you_like(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 119.5]"""
    return [f"May(then: [SetLife(who: You, to: {t.value(m[1])})])"]


@rule(r"(you may have )?two target players exchange life totals")
def they_swap(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 119.7, 119.8]"""
    t.targets.append("(what: [Player], min: N(2), max: N(2))")
    t.players.append(True)
    swap = f"ExchangeLife(Target({len(t.targets) - 1}))"
    return [f"May(then: [{swap}])" if m[1] else swap]


# ---- Conditions ----


@more("condition", r"you control a land of each basic land type(?: and a creature of each color)?")
def all_kinds(t: Text, m: re.Match[str]) -> str:
    lands = "Compare(BasicLandTypes(All([Type(Land), ControlledBy(You)])), Eq, N(5))"
    if "color" not in m[0]:
        return lands
    each = [
        f"Exists([Type(Creature), Color({c}), ControlledBy(You)])"
        for c in ("White", "Blue", "Black", "Red", "Green")
    ]
    return f"AllOf([{', '.join([lands, *each])}])"


# ---- Turns ----


@more(
    "static",
    r"If (an opponent|a player) would begin an extra turn, that player skips that turn instead\.",
)
def no_more_turns(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 500.7, 614.10]"""
    who = "Opponents" if "opponent" in m[1] else "Players"
    return [f"Replace(would: Turn(who: {who}, extra: true), does: [Do([])])"]


# ---- Combat ----


@rule(r"attacking creatures become blocked")
def all_blocked(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 509.1h]"""
    return ["BecomeBlocked(All([Type(Creature), Attacking]))"]


@rule(r"creatures the active player controls (attack|block) this turn if able")
def the_active_ones(t: Text, m: re.Match[str]) -> list[str]:
    what = "[Type(Creature), ControlledBy(All([Player, ActivePlayer]))]"
    return [f"Rules(rules: [Must(what: {m[1].title()}(what: {what}))])"]


@rule(r"other creatures (?:that player|they) controls? can't block this turn")
def not_the_others(t: Text, m: re.Match[str]) -> list[str]:
    """Other than the target whose controller this is about."""
    if len(t.targets) != 1 or t.gone:
        raise Refused(m[0])
    who = "Target(0)" if t.players[0] else "Controller(Target(0))"
    if t.players[0] or SEVERAL.match(who) or "max" in t.targets[0]:
        raise Refused(m[0])
    what = f"[Type(Creature), ControlledBy({who}), Not(Among(Target(0)))]"
    return [f"Rules(rules: [Cant(what: Block(what: {what}))])"]


@rule(
    r"(you may have )?([^.,\"]*?creatures?(?: you control)?) assigns? (?:its |their )?combat damage this turn "
    r"as though (?:it|they) weren't blocked"
)
def straight_through(t: Text, m: re.Match[str]) -> list[str]:
    """It is always for their controller to do. [CR 510.1c]"""
    what = describes(aim(t, m[2]) if "target" in m[2] else objects(t, m[2]))
    if not m[1] and "target" not in m[2]:
        raise Refused(m[0])
    return [f"Rules(rules: [AssignsAsUnblocked({what})])"]


@rule(
    r"([^.,\"]*?creatures?(?: you control)?) assigns? (?:its |their )?combat damage equal to (?:its|their) toughness "
    r"rather than (?:its|their) power this turn"
)
def tough_today(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 510.1a]"""
    what = describes(aim(t, m[1]) if "target" in m[1] else objects(t, m[1]))
    return [f"Rules(rules: [UsesToughness(what: {what}, to: [AssignDamage])])"]


@more(
    "static",
    r"[Ee]ach (creature you control with defender) assigns combat damage equal to its toughness rather than its power "
    r"and can attack as though it didn't have defender\.",
)
def walls_fight(p: Parser, m: re.Match[str]) -> list[str]:
    out = []
    for said in (
        f"Each {m[1]} assigns combat damage equal to its toughness rather than its power.",
        "Creatures you control with defender can attack as though they didn't have defender.",
    ):
        if not (one := p.static(said)):
            raise Refused(said)
        out += one
    return out


@more(
    "static",
    r"As long as (enchanted|equipped) creature has ([a-z ]+), it assigns combat damage equal to its toughness rather "
    r"than its power\.",
)
def if_it_has(p: Parser, m: re.Match[str]) -> list[str]:
    """The condition is about the same creature."""
    like = Text(p, it="This").filters(f"creature with {m[2]}")[1:]
    return [f"UsesToughness(what: {listing(['Among(Host(This))', *like])}, to: [AssignDamage])"]


@rule(r"(?:you may have (~|it|enchanted creature) assign no combat damage this turn)")
def spares_them(t: Text, m: re.Match[str]) -> list[str]:
    ref = "This" if m[1] == "~" else t.thing(m[1])
    found = f"Replace(would: Damage(by: {describes(ref)}, combat: true), does: [Do([])])"
    return [f"May(then: [Rules(rules: [{found}])])"]


@rule(
    r"(~|it|that creature) can't be blocked by creatures with (greater|lesser) power (this turn|this combat)"
)
def only_by_equals(t: Text, m: re.Match[str]) -> list[str]:
    ref = "This" if m[1] == "~" else t.thing(m[1])
    if t.moved or ref.startswith(("All(", "Each(")):
        raise Refused(m[0])
    than = "Gt" if m[2] == "greater" else "Lt"
    end = "" if m[3] == "this turn" else ", until: EndOfCombat"
    return [
        f"Rules(rules: [Cant(what: Block(what: [Power({than}, Power({ref}))], whom: {describes(ref)}))]{end})"
    ]


# ---- Who was attacked ----

BY_YOU = "Happened(when: AttacksWith(who: You, whom: [Opponent]), to: Other)"


@more("value", r"the number of opponents you attacked this turn")
@more("each", r"opponent you attacked this turn")
def fronts(t: Text, m: re.Match[str]) -> str:
    """Attacking a planeswalker of theirs isn't attacking them. [CR 508.6]"""
    return f"Count(All([Opponent, {BY_YOU}]))"


@more("each", r"opponent whose life total is less than half (?:their|your) starting life total")
def each_nearly_beaten(t: Text, m: re.Match[str]) -> str:
    found: str = nearly_beaten(t, m)
    return found


@more("player", r"each (player|opponent) (~|you) attacked this turn")
def those_attacked(t: Text, m: re.Match[str]) -> str:
    by = BY_YOU if m[2] == "you" else "Happened(when: Attacks(what: [This]), to: Other)"
    return f"All([{m[1].title()}, {by}])"


@rule(
    r"(~ deals [^.,\"]+ damage to) target (player|opponent) who attacked this turn((?: and [^.,\"]+)?)"
)
def at_who_attacked(t: Text, m: re.Match[str]) -> list[str]:
    found = t.clause(f"{m[1]} target {m[2]}{m[3]}")
    if t.targets != [f"(what: [{m[2].title()}])"]:
        raise Refused(m[0])
    t.targets[0] = (
        f"(what: [{m[2].title()}, Happened(when: AttacksWith(who: Players), to: Player)])"
    )
    return found


@rule(r"(~ deals [^.,\"]+ damage to any target) that was dealt damage this turn")
def hurt_already(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 608.2i]"""
    if t.targets:
        raise Refused(m[0])
    found = t.clause(m[1])
    if t.targets != ["(what: [AnyTarget])"]:
        raise Refused(m[0])
    hurt = "OneOf([Happened(when: Damage(source: []), to: Other), Happened(when: Damage(source: []), to: Player)])"
    t.targets[0] = f"(what: [AnyTarget, {hurt}])"
    return found


@rule(
    r"([^.,\"]*\bsacrifices? (?:an?|two|three) [^.,\"]+?) of (their|your) choice ((?:that|with) [^.,\"]+)"
)
def choice_said_first(t: Text, m: re.Match[str]) -> list[str]:
    return t.clause(f"{m[1]} {m[3]} of {m[2]} choice")


@rule(r"(each (?:player|opponent) (?:~|you) attacked this turn) loses the game")
def all_of_them_lose(t: Text, m: re.Match[str]) -> list[str]:
    return [f"LoseGame({t.player(m[1])})"]
