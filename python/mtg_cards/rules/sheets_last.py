"""The last of the cards with two faces, conspiracies, and Vehicles that the engine can do."""

from __future__ import annotations

import re

from ..parse import COLORS, Parser, Refused, Text, line_rule, listing, more
from .library import first_rule


@first_rule(
    r"~ deals X damage divided as you choose among ([^.]+)\. If X is (\d+) or more, ~ deals twice X damage divided as "
    r"you choose among them instead"
)
def twice_if_large(t: Text, m: re.Match[str]) -> list[str]:
    """How much is divided is settled as it is cast. [CR 601.2d]"""
    if not t.spell:
        raise Refused(m[0])
    # 1 if X is large enough, or 0: "your life is at least your life + 6 - X".
    large = f"Count(Those(You, [Life(Ge, Sum([Life(You), N({m[2]}), Times(-1, X)]))]))"
    [hit] = t.effects(f"~ deals X damage divided as you choose among {m[1]}.")
    if t.targets[-1].count("divide: X") != 1:
        raise Refused(m[0])
    t.targets[-1] = t.targets[-1].replace(
        "divide: X", f"divide: Product([X, Sum([N(1), {large}])])"
    )
    return [hit]


@line_rule(
    r"((?:\{[^}]+\}, ?)*)Remove one or more ([^ ]+) counters from (~|among [^:\"]+): ([^\"]+)"
)
def one_or_more(p: Parser, m: re.Match[str]) -> list[str]:
    """How many is X."""
    if "X" in m[4] or not re.search(r"\bthat (?:much|many)\b", m[4]):
        raise Refused(m[0])
    body = re.sub(r"\bthat (?:much|many)\b", "X", m[4])
    body = re.sub("^It deals", "~ deals", body)
    [found] = p.activated(f"{m[1]}Remove X {m[2]} counters from {m[3]}: {body}")
    cost = re.findall(
        r'RemoveCounters\(kinds: \["[^"]+"\], count: X(?:, from: \[.*?\], among: true)?\)(?=[,\]])',
        found,
    )
    if len(cost) != 1:
        raise Refused(m[0])
    return [found.replace(cost[0], f"{cost[0]}, XIs(Ge, N(1))")]


@first_rule(
    r"reveal cards from the top of your library until you reveal a Doctor card, a card with doctor's companion, or a "
    r"Vehicle card\. (Put that card into your hand and the rest on the bottom of your library in a random order)"
)
def whoever_comes(t: Text, m: re.Match[str]) -> list[str]:
    out = t.effects(
        f"Reveal cards from the top of your library until you reveal a Vehicle card. {m[1]}."
    )
    kinds = 'OneOf([Subtype("Doctor"), Has(DoctorsCompanion), Subtype("Vehicle")])'
    if str(out).count('Subtype("Vehicle")') != 2:
        raise Refused(m[0])
    return [e.replace('Subtype("Vehicle")', kinds) for e in out]


@more("condition", r"it targets a creature you control with the chosen name")
def one_of_that_name(t: Text, m: re.Match[str]) -> str:
    if not t.when.startswith("Casts(") or t.it not in (None, "Triggering"):
        raise Refused(m[0])
    if "hidden agenda" not in t.cards.about.lower():
        raise Refused(m[0])
    return 'Is(Triggering, [Targets([In(Battlefield), Type(Creature), ControlledBy(You), Chosen("name")])])'


@first_rule(
    r"exile any number of target instant, sorcery, and/or (\w+) planeswalker cards from your graveyard\. Copy them\. "
    r"You may cast any number of the copies"
)
def many_copies(t: Text, m: re.Match[str]) -> list[str]:
    """One after the other, in any order. [CR 707.12]"""
    what = f"OneOf([Type(Instant), Type(Sorcery), AllOf([{t.subtype(m[1])}, Type(Planeswalker)])])"
    t.targets.append(f"(what: [{what}, In(Graveyard), OwnedBy(You)], min: N(0), max: N(99))")
    t.players.append(False)
    card, copy, done = t.new_slot(), t.new_slot(), t.new_slot()
    return [
        f'Move(what: Target({len(t.targets) - 1}), to: Exile, slot: "{card}")',
        f'CopyCard(what: Slot("{card}"), slot: "{copy}")',
        # Until none is cast.
        f'Process(does: [CastPaying(what: Slot("{copy}"), slot: "{done}")], '
        f'again: Compare(Count(Slot("{done}")), Ge, N(1)))',
    ]


@line_rule(
    r"((?:\{[^}]+\})+), Exile ~ and (four other artifact creatures and/or Vehicles you control): (Create \w+, a "
    r"legendary .+? token with [^.]+?) that's all colors\. When that token leaves the battlefield, return all cards "
    r"exiled with ~ except this card to the battlefield tapped under their owners' control\."
)
def many_into_one(p: Parser, m: re.Match[str]) -> list[str]:
    """What paid for it is what is exiled with it. [CR 607.2a]"""
    plain = m[2].replace("artifact creatures and/or Vehicles", "artifact creatures")
    [found] = p.activated(
        f"{m[1]}, Exile ~ and {plain}: {m[3]}. When that token leaves the battlefield, you gain 1 life."
    )
    kinds, both = (
        "[Type(Creature), Type(Artifact), Other",
        "AllOf([Type(Artifact), Type(Creature)])",
    )
    back = 'Move(what: Those(Now(Slot("used")), [In(Exile)]), to: Battlefield, under: Owner, tapped: true)'
    for old, new in (
        (kinds, f'[OneOf([{both}, Subtype("Vehicle")]), Other'),
        ("count: N(4))", 'count: N(4), slot: "used")'),
        (
            "types: [Artifact, Creature]",
            f"colors: {listing(list(COLORS.values()))}, types: [Artifact, Creature]",
        ),
        ("GainLife(who: You, amount: N(1))", back),
    ):
        if found.count(old) != 1:
            raise Refused(m[0])
        found = found.replace(old, new)
    return [found]
