"""Wordings of combat that say two things at once, or say one in an unusual way."""

from __future__ import annotations

import re
from collections.abc import Callable

from ..parse import NUM, Parser, Refused, Said, Text, last_rule, listing, more, one_of, rule

# ---- What can't, and what has to ----


@more("says", r"can't block or be blocked by ([^.,\"]+)")
def neither_way(t: Text, m: re.Match[str], out: Said, own: bool, number_of: object) -> None:
    """It can't block them, and they can't block it."""
    them = listing(t.filters(m[1]))
    out.rules.append(f"Cant(what: Block(what: WHAT, whom: {them}))")
    out.rules.append(f"Cant(what: Block(what: {them}, whom: WHAT))")


@more("says", r"attacks? or blocks? each combat if able")
def fights_always(t: Text, m: re.Match[str], out: Said, own: bool, number_of: object) -> None:
    out.rules += ["Must(what: Attack(what: WHAT))", "Must(what: Block(what: WHAT))"]


@more("static", r"~ can't attack a player it has already attacked this turn\.")
def once_each(p: Parser, m: re.Match[str]) -> list[str]:
    """Attacking a planeswalker isn't attacking its controller. [CR 508.6]"""
    attacked = "Happened(when: Attacks(what: [This], whom: [Player]), to: Player)"
    return [f"Cant(what: Attack(what: [This], whom: All([Player, {attacked}])))"]


@rule(r"([^.,\"]+?) must be blocked each combat this turn if able")
def blocked_all_turn(t: Text, m: re.Match[str]) -> list[str]:
    return t.clause(f"{m[1]} must be blocked this turn if able")


@rule(r"([^.,\"]+?) (gains? [^.\"]+? until end of turn),? and ((?:attacks|blocks) this (?:turn|combat) if able)")  # fmt: skip
def gains_and_must(t: Text, m: re.Match[str]) -> list[str]:
    first = t.clause(f"{m[1]} {m[2]}")
    who = "that creature" if "target" in m[1] else m[1]
    return [*first, *t.clause(f"{who} {m[3]}")]


@rule(r"each opponent can't block with more than one creature this combat")
def one_blocker_each(t: Text, m: re.Match[str]) -> list[str]:
    """The number is for each of them, who are counted together otherwise."""
    if not re.match(r"(?:Attacks|AttacksWith)\(", t.when):
        raise Refused(m[0])
    slot = t.new_slot()
    cant = f'Cant(what: BlockMoreThan(n: 1, what: [ControlledBy(Slot("{slot}"))]))'
    rules = f"Rules(rules: [{cant}], until: EndOfCombat)"
    return [f'ForEach(what: Opponents, slot: "{slot}", do: [{rules}])']


# ---- Which ones ----


@more("filters", r"(.+?) that (crewed|saddled) (it|~) this turn")
def helped_it(t: Text, m: re.Match[str]) -> list[str]:
    if m[3] == "it" and t.it != "This":
        raise Refused(m[0])
    if re.search(r"(?:for each|number of) [^.]*that (?:crewed|saddled)", t.cards.about):
        raise Refused(m[0])  # Those that have left count, too.
    act = "Crew" if m[2] == "crewed" else "Saddle"
    return [*t.filters(m[1]), f"TappedFor({act}, This)"]


@more("condition", r"(it|~|that creature)(?:'s| is) blocking or blocked by an? ([^.,\"]+)")
def meets(t: Text, m: re.Match[str]) -> str:
    them = f"All({listing(t.filters(m[2]))})"
    either = one_of([f"BlockingWhat({them})", f"BlockedByWhat({them})"])
    return f"Is({t.the(m[1])}, [{either}])"


@more("thing", r"((?:each|all) [^.,\"]+?) and ((?:each|all) [^.,\"]+)")
def each_and_each(t: Text, m: re.Match[str]) -> str:
    return f"Each([{t.thing(m[1])}, {t.thing(m[2])}])"


# ---- What is waited for ----


@more(
    "event",
    r"((?:~|(?:equipped|enchanted) creature|an? [^,]+?|one or more [^,]+?) (?:attacks?|blocks?)) while ([^,]+)",
)
def while_so(t: Text, m: re.Match[str]) -> str:
    """It is asked as they attack, and not again later. [CR 603.2]"""
    if re.search(r"\b(?:it|its|that|they|their)\b", m[2]):
        raise Refused(m[0])
    is_so = Text(t.cards).condition(m[2])
    found = t.event(m[1])
    t.provided.append(is_so)
    return found


@more("event", r"combat damage is dealt to you")
def you_are_hit(t: Text, m: re.Match[str]) -> str:
    """Once for all that is dealt at the same time. [CR 603.2c]"""
    t.together = True
    return "Damage(source: [], to: [Among(You)], combat_only: true)"


@more("condition", r"you have the most life or are tied for most life")
def most_life(t: Text, m: re.Match[str]) -> str:
    return "Compare(Life(You), Ge, Highest(Life, Players))"


@more("condition", r"it's the (first|second|third|fourth) time")
def nth_time(t: Text, m: re.Match[str]) -> str:
    """After "if this is the first time this ability has resolved this turn"."""
    if "time this ability has resolved this turn" not in t.cards.about:
        raise Refused(m[0])
    n = ("first", "second", "third", "fourth").index(m[1]) + 1
    return f"Compare(TimesResolved, Eq, N({n}))"


# ---- Whose "they" are ----

WHO = r"defending player|that player"
THEIRS = (
    (r"\bthey control\b", "{} controls"),
    (r"\bthey've cast\b", "{} has cast"),
    (r"\btheir\b", "{}'s"),
)


@rule(
    rf"(~|it) deals (?:X )?damage to ({WHO})(?: equal to|, where X is) ([^.\"]*\b(?:they|they've|their)\b[^.\"]*)"
)
def by_what_they_have(t: Text, m: re.Match[str]) -> list[str]:
    """ "They" are the player who was just named."""
    much = m[3]
    for a, b in THEIRS:
        much = re.sub(a, b.format(m[2]), much)
    if re.search(r"\b(?:they|their)\b", much):
        raise Refused(m[0])
    return t.clause(f"{m[1]} deals damage to {m[2]} equal to {much}")


@rule(r"(it|~|target [^.,\"]+?) (explores|connives), then it \2 again")
def again(t: Text, m: re.Match[str]) -> list[str]:
    first = t.clause(f"{m[1]} {m[2]}")
    if len(first) != 1:
        raise Refused(m[0])
    return first * 2


@rule(
    rf"(~|it) deals damage equal to its power divided as you choose among (any number of targets|any number of target [^.\"]+|(?:up to )?{NUM} (?:or {NUM} )?target [^.\"]+)"
)
def its_power_divided(t: Text, m: re.Match[str]) -> list[str]:
    source = t.thing(m[1])
    if source != "This" or t.targets:
        raise Refused(m[0])
    [found] = t.clause(f"~ deals 97 damage divided as you choose among {m[2]}")
    t.targets[0] = t.targets[0].replace("N(97)", "Power(This)")
    return [found]


@rule(r"([^\"]+\"[^\"]+),\"( where X is [^.\"]+)")
def comma_inside(t: Text, m: re.Match[str]) -> list[str]:
    """The comma after what is quoted belongs to the sentence."""
    return t.clause(f'{m[1]}.",{m[2]}')


# ---- "Whenever a creature attacks that player this turn" ----


@last_rule(r"whenever ([^.\"]+?) this turn, ([^.\"]+)")
def with_those(t: Text, m: re.Match[str]) -> list[str]:
    """What was a target before is noted, for the ability to find it later. [CR 603.7c]"""
    event, effect, notes = m[1], m[2], []
    if (
        "that creature" in event
        or re.search(r"\ba(?:nother)? (?:[a-z]+ )*creature\b", event)
        and ("that creature" in effect)
    ):
        raise Refused(m[0])
    u = Text(t.cards, slots=t.slots, has_x=t.has_x)
    if "that creature" in effect:
        slot = u.new_slot()
        notes.append(f'Note(what: {t.thing("that creature")}, slot: "{slot}")')
        u.known_as = {"that creature": f'Slot("{slot}")'}
    whose = ""
    if "that player" in event:
        if not event.endswith("damage to that player"):
            raise Refused(m[0])
        slot = u.new_slot()
        notes.append(f'Note(what: {t.player("that player")}, slot: "{slot}")')
        whose = f'Slot("{slot}")'
        event = event.removesuffix("that player") + "a player"
    elif "that player" in effect:
        raise Refused(m[0])
    if not notes:
        raise Refused(m[0])
    when = u.event(event)
    if whose:
        if when.count("to: [Player]") != 1:
            raise Refused(m[0])
        when = when.replace("to: [Player]", f"to: [Among({whose})]")
        u.that_player = whose
    if u.per_turn or u.works_in or u.provided or re.search(r"State\(|Triggers\(", when):
        raise Refused(m[0])
    u.when = when
    body = u.body(effect + ".")
    t.slots, t.used_x = u.slots, t.used_x or u.used_x
    once = "together: true, " if u.together else ""
    return [*notes, f"Delayed(this_turn: true, ability: (when: {when}, {once}body: {body}))"]


@more("value", r"that damage")
def how_much_damage(t: Text, m: re.Match[str]) -> str:
    if "Damage(" not in t.when or t.much != "TriggeringAmount":
        raise Refused(m[0])
    return t.much


@rule(r"sacrifice ~ and it (deals? [^.\"]+)")
def and_it_deals(t: Text, m: re.Match[str]) -> list[str]:
    """Even if something else has entered: "it" is what was named last."""
    return [*t.clause("sacrifice ~"), *t.clause(f"~ {m[1]}")]


@rule(r"if (enchanted|equipped) creature ([^.,\"]+), that creature ([^.\"]+)")
def the_one_it_is_on(t: Text, m: re.Match[str]) -> list[str]:
    if re.search(r"\b(?:target|another|other)\b", m[2]):
        raise Refused(m[0])
    return t.clause(f"if {m[1]} creature {m[2]}, {m[1]} creature {m[3]}")


@more("says", r"attacks? a player other than you(?: each combat)? if able")
def attack_the_others(
    t: Text, m: re.Match[str], out: Said, own: bool, number_of: Callable[[str], str]
) -> None:
    """A second requirement, which can be met without the first. [CR 508.1d]"""
    others = "All([Player, Not(Among(You))])"
    out.rules.append(f"Must(what: Attack(what: WHAT, whom: Some({others})))")


@more("says", r"attacks? a player each combat if able")
def attack_a_player(
    t: Text, m: re.Match[str], out: Said, own: bool, number_of: Callable[[str], str]
) -> None:
    out.rules.append("Must(what: Attack(what: WHAT, whom: Some(Players)))")
