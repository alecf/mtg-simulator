"""Static abilities in words that hardly any other card has, and what is paid as something enters."""

from __future__ import annotations

import re

from mtg_cards.parse import (
    COUNTERS,
    Parser,
    Refused,
    Text,
    abilities_in,
    line_rule,
    listing,
    more,
    quoted,
)

from .statics import clause, one
from .statics_entering import ENTERS, first, with_counters
from .statics_rare import HOST, WORN, big
from .statics_types import EACH

# ---- Descriptions ----


@more("filters", r"(.+?) with the same name as ~")
def of_this_name(t: Text, m: re.Match[str], zone: str | None) -> list[str]:
    return [*t.filters(m[1], zone), "NameOf(This)"]


@more("filters", r"(.+?) that's attached to an? (.+)")
def worn_by(t: Text, m: re.Match[str], zone: str | None) -> list[str]:
    return [*t.filters(m[1], zone), f"AttachedTo({listing(t.filters(m[2]))})"]


@more("filters", r"untapped artifacts, creatures, and lands (you control)")
def all_untapped(t: Text, m: re.Match[str], zone: str | None) -> list[str]:
    return [
        *t.filters(f"untapped permanents {m[1]}", zone),
        "OneOf([Type(Artifact), Type(Creature), Type(Land)])",
    ]


# ---- What is paid or sacrificed as it enters ----


@line_rule(
    r"As ~ enters, (you may )?sacrifice any number of ([^.]+)\. (If you do, )?(?:~|it) enters with "
    rf"(that many|twice that many|three times that many) ({COUNTERS}) counters on it\."
)
def fed(p: Parser, m: re.Match[str]) -> list[str]:
    """Any number can be none, so "you may" says nothing more. [CR 614.12a]"""
    if bool(m[1]) != bool(m[3]):
        raise Refused(m[0])
    phrase = re.sub(r"(\w+) and/or (\w+)", r"\1 or \2", m[2])
    what = [*Text(p).filters(phrase), "ControlledBy(You)"]
    times = {"that many": 1, "twice that many": 2, "three times that many": 3}[m[4]]
    n = 'Stored("#n")' if times == 1 else f'Times({times}, Stored("#n"))'
    return [
        ENTERS.format(
            "",
            listing(
                [
                    first(
                        f"Choose(from: {listing(what)}, min: N(0), max: Count(All({listing(what)})), "
                        'slot: "fed")',
                        'Remember(slot: "#n", value: Count(Slot("fed")))',
                        'Sacrifice(who: You, what: [Among(Slot("fed"))], count: Stored("#n"))',
                        f'Change([Counters(kind: "{m[5]}", count: {n})])',
                    )
                ]
            ),
        )
    ]


@line_rule(
    r"As ~ enters, you may ((?:return|sacrifice|discard|exile|pay) [^.]+)\. If you do, (?:~|it) enters with ([^.]+)\."
)
def paid_for(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 614.12a]"""
    if re.search(r"any number|\bthat\b|\bX\b|this way", m[0]):
        raise Refused(m[0])
    cost = listing(p.words_cost(big(m[1])))
    then = with_counters(Text(p), m[2])
    if any(not c.startswith("Counters(") for c in then):
        raise Refused(m[0])
    return [
        ENTERS.format(
            "", listing([first(f"MayPay(cost: {cost}, then: [Change({listing(then)})])")])
        )
    ]


@line_rule(
    r"As ~ enters, remove all counters from all permanents\. ~ enters with an? "
    rf"({COUNTERS}) counter on it for each counter removed this way\."
)
def drinks(p: Parser, m: re.Match[str]) -> list[str]:
    count = 'Remember(slot: "#n", value: AllCounters(All([])))'
    return [
        ENTERS.format(
            "",
            listing(
                [
                    first(
                        count,
                        "RemoveCounters(from: All([]))",
                        f'Change([Counters(kind: "{m[1]}", count: Stored("#n"))])',
                    )
                ]
            ),
        )
    ]


# ---- What a permanent has become ----


@clause(
    rf"({WORN}) is (an? .+? with base power and toughness \d+/\d+) and has ([a-z, ]+), and it loses all other"
    r" abilities, card types, and creature types"
)
def another_thing(p: Parser, m: re.Match[str]) -> list[str]:
    have = listing(abilities_in(Text(p), m[3]))
    found = one(p, f"{big(m[1])} loses all abilities and is {m[2]}")
    if len(found) != 1 or not found[0].endswith("])"):
        raise Refused(m[0])
    # What it isn't said to be, it is no longer. [CR 205.1a]
    said = re.sub(r"(CardTypes\(types: \[[^\]]*\]), keep: true\)", r"\1)", found[0])
    return [f"{said[:-2]}, Gain({have})])"]


@clause(rf"({WORN}) is a Vehicle artifact with (crew \d+) and it loses all other card types")
def made_vehicle(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 205.1a, 301.7]"""
    does = f'CardTypes(types: [Artifact]), Subtypes(types: ["Vehicle"]), Gain({listing(p.keyword(m[2]))})'
    return [f"Static(what: {HOST}, does: [{does}])"]


@clause(rf"({WORN}|~) has base power (\d+)(?: and has (.+))?")
def base_power(p: Parser, m: re.Match[str]) -> list[str]:
    does = [f"Base(power: N({m[2]}))"]
    if m[3]:
        does.append(f"Gain({listing(abilities_in(Text(p), m[3]))})")
    return [f"Static(what: {'[This]' if m[1] == '~' else HOST}, does: {listing(does)})"]


@clause(
    r"(~|enchanted artifact|each noncreature artifact)(?: (loses all abilities) and)? (?:is|becomes) an artifact creature with power"
    r" and toughness each equal to its mana value"
)
def as_big_as_it_cost(p: Parser, m: re.Match[str]) -> list[str]:
    what = {"~": "[This]", "enchanted artifact": HOST}.get(
        m[1], "[Type(Artifact), Not(Type(Creature))]"
    )
    n = f"ManaValue({EACH})"
    does = [
        *(["LoseAbilities"] if m[2] else []),
        "CardTypes(types: [Creature], keep: true)",
        f"Base(power: {n}, toughness: {n})",
    ]
    return [f"Static(what: {what}, does: {listing(does)})"]


@clause(
    r"as long as the top card of your graveyard is a creature card, ~ has the full text of that card and has the"
    r" text \"([^\"]+)\""
)
def shape_of_the_dead(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 612.6]"""
    have = listing(quoted(Text(p), m[1]))
    top = "TopOf(Graveyard, You)"
    return [
        f"Static(what: [This], only_if: Is({top}, [Type(Creature)]), does: [FullText(of: {top}, and: {have})])"
    ]


@clause(
    r"each (.+? you control) gets \+(\d)/\+(\d) for each other creature you control with the same name as that creature"
)
def namesakes(p: Parser, m: re.Match[str]) -> list[str]:
    n = f"Count(All([Type(Creature), ControlledBy(You), NameOf({EACH}), Not(Among({EACH}))]))"
    much = [n if k == "1" else "N(0)" if k == "0" else f"Times({k}, {n})" for k in (m[2], m[3])]
    what = listing(Text(p).filters(m[1]))
    return [f"Static(what: {what}, does: [Boost(power: {much[0]}, toughness: {much[1]})])"]


# ---- Targets ----


@clause(
    r"(.+?) with (hexproof|shroud) can be the targets? of spells and abilities you control as though (?:they|it) didn't have \2"
)
def seen_through(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 609.4]"""
    out = []
    phrase = m[1]
    if phrase.startswith("your opponents and "):
        phrase = phrase.removeprefix("your opponents and ")
        out.append(f"TargetAsThough(what: [Opponent], lacks: {m[2].title()})")
    what = listing(Text(p).filters(phrase))
    return [*out, f"TargetAsThough(what: {what}, lacks: {m[2].title()})"]


# ---- Opponents who search ----


@clause(r"you control your opponents while they're searching their libraries")
def search_for_them(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 724.2]"""
    return ["ControlPlayers(who: Opponents, searching: true)"]


# ---- Several at once ----


@clause(
    r"each (.+? you control) has ([a-z ]+), attacks each combat if able, and gets \+X/\+0, where X is (the number of other .+)"
)
def all_rush(p: Parser, m: re.Match[str]) -> list[str]:
    what = listing(Text(p).filters(m[1]))
    counted = Text(p).filters(m[3].removeprefix("the number of other "))
    n = f"Count(All({listing([*counted, f'Not(Among({EACH}))'])}))"
    have = listing(abilities_in(Text(p), m[2]))
    return [
        f"Static(what: {what}, does: [Gain({have}), Boost(power: {n})])",
        f"Must(what: Attack(what: {what}))",
    ]


@line_rule(
    r"Each other (.+?) you control enters with an additional ([^ ]+) counter on it if its mana value is (\d+) or less\."
    r" Otherwise, it enters with (three) additional \2 counters on it\."
)
def by_its_cost(p: Parser, m: re.Match[str]) -> list[str]:
    what = [
        *Text(p).filters(
            m[1].replace("Vehicle and creature", "Vehicle or creature") + " you control"
        ),
        "Other",
    ]
    return [
        f"Replace(would: Enter(what: {listing([*what, f'ManaValue({cmp}, N({m[3]}))'])}), "
        f'does: [Counters(kind: "{m[2]}"{n})])'
        for cmp, n in (("Le", ""), ("Gt", ", count: N(3)"))
    ]
