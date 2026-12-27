"""What one ability says about its own cost: "This ability costs {1} less to activate for each
legendary creature you control"."""

import re

from ..parse import Parser, Refused, Text, line_rule, listing

OWN = r"This ability costs (\{[^.\n\"]+?)\."
#: What is said of the only thing that the ability targets. [CR 602.2b, 601.2f]
ITS_TARGET = (
    (r"for each color of the creature it targets", "times", "ColorCount(Target(0))"),
    (r"where X is the power of the creature it targets", "times", "Power(Target(0))"),
    (r"where X is that creature's power", "times", "Power(Target(0))"),
    (r"where X is that creature's mana value", "times", "ManaValue(Target(0))"),
)


def own_change(p: Parser, said: str) -> str:
    """A `CostChange` that is about this ability, wherever the card is."""
    from .costs_change import how_much, if_all, targeted

    t, times, only = Text(p, it="This"), "", ""
    for pattern, _, value in ITS_TARGET:
        if m := re.fullmatch(rf"(.+?),? {pattern}", said):
            said, times = m[1].replace("{X}", "{1}"), value
    if m := re.fullmatch(r"(.+) if it targets (an? [^,]+)", said):
        said, only = m[1], f"Is(Target(0), {listing(targeted(t, m[2]))})"
    change = how_much(t, said, own=True)
    if change.hard or change.flash or change.unless_mana or change.others:
        raise Refused(said)
    if (times and change.times) or re.search(r"\bX\b", change.times):
        raise Refused(said)
    conditions = [*change.conditions, *([only] if only else [])]
    parts = [f"by: {change.by}"]
    if times or change.times:
        parts.append(f"times: {times or change.times}")
    if conditions:
        parts.append(f"only_if: {if_all(conditions)}")
    return f"({', '.join(parts)})"


@line_rule(rf"([^\n]+?: [^\n]+[.\"]) {OWN}((?: Activate [^\n\"]+\.)?)")
def costs_of_this(p: Parser, m: re.Match[str]) -> list[str]:
    change = own_change(p, m[2])
    [found] = p.activated(m[1] + m[3])
    if not found.startswith("Activated("):
        raise Refused(m[0])
    targets = re.search(r"body: \(targets: \[(.+?)\], effects: ", found)
    if "Target(0)" in change and (not targets or targets[1].count("(what: ") != 1):
        raise Refused(m[0])
    return [f"Activated(costs: [{change}], {found[len('Activated(') :]}"]


@line_rule(
    rf"((?:Equip|Cycling|[A-Z][a-z]+cycling|Crew|Fortify|Reconfigure|Unearth|Embalm)\b[^\n.:]*)\. {OWN}"
)
def costs_of_keyword(p: Parser, m: re.Match[str]) -> list[str]:
    change = own_change(p, m[2])
    if "Target(0)" in change and not m[1].startswith("Equip "):
        raise Refused(m[0])
    found = p.keywords(m[1])
    if len(found) != 1 or not found[0].startswith("Named("):
        raise Refused(m[0])
    return [f"Named(costs: [{change}], {found[0][len('Named(') :]}"]


@line_rule(
    r"(As an additional cost to cast this spell, you may [^.]+\.) (This spell costs [^.]+\.)"
)
def cost_and_change(p: Parser, m: re.Match[str]) -> list[str]:
    """An optional cost, and what the spell costs if it is paid."""
    found, change = p.any_kind(m[1][:1].lower() + m[1][1:]), p.special(m[2])
    if not found or not change or "only_if: Paid(" not in str(change):
        raise Refused(m[0])
    return [*found, *change]


@line_rule(
    r"As an additional cost to cast this spell, you may sacrifice one or more (creatures|artifacts|lands)\. "
    r"When you do, copy this spell for each (creature|artifact|land) sacrificed this way"
    r"( and you may choose a new target for each copy|\. You may choose new targets for the copies)?\."
)
def copies_for_sacrifice(p: Parser, m: re.Match[str]) -> list[str]:
    """It triggers as the cost is paid, and so before the spell resolves. [CR 603.12a]"""
    if m[1] != m[2] + "s":
        raise Refused(m[0])
    what = listing(Text(p).filters(m[1]))
    n = 'Count(PaidWith("sacrificed"))'
    new = ", new_targets: true" if m[3] else ""
    return [
        f'AdditionalCost([Sacrifice(what: {what}, count: OrMore(N(0)), slot: "sacrificed")])',
        f"Triggered(when: Casts(who: You, what: [This]), only_if: Compare({n}, Ge, N(1)), "
        f"zone: Stack, body: (effects: [Copy(what: This, count: {n}{new})]))",
    ]
