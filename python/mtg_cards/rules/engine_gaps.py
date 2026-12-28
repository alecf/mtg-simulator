"""Wordings of a few cards each that the engine had no words for until lately: strength for crewing,
one kind of landwalk, "X can't be 0", flashback costs, how often something mutated.
"""

import re

from ..parse import Parser, Refused, Text, line_rule, listing, more, number, rule

NOT_ZERO = "XIs(Ge, N(1))"
LANDS = r"(?:plains|island|swamp|mountain|forest)"


def walk(kind: str) -> str:
    return f'Landwalk([Subtype("{kind.title()}")])'


# ---- "As though" ----


@line_rule(r"~ (saddles Mounts and )?crews Vehicles as though its power were (\d+) greater\.")
def stronger(p: Parser, m: re.Match[str]) -> list[str]:
    to = "Crew, Saddle" if m[1] else "Crew"
    return [f"StrongerFor(to: [{to}], by: N({m[2]}))"]


@line_rule(rf"Creatures with ({LANDS})walk can be blocked as though they didn't have \1walk\.")
@line_rule(r"Creatures with landwalk abilities can be blocked as though they didn't have those abilities\.")  # fmt: skip
def walk_ignored(p: Parser, m: re.Match[str]) -> list[str]:
    """Other landwalk that they have goes on working. [CR 702.14c]"""
    kind = f', land: [Subtype("{m[1].title()}")]' if m.re.groups else ""
    return [f"BlockAsThough(whom: [], keyword: Landwalk, has: false{kind})"]


# ---- Losing one kind of landwalk ----


@line_rule(rf"All creatures lose (flying and )?({LANDS})walk\.")
def all_lose_walk(p: Parser, m: re.Match[str]) -> list[str]:
    flying = "Lose([Flying]), " if m[1] else ""
    return [f"Static(what: [Type(Creature)], does: [{flying}LoseThese([{walk(m[2])}])])"]


@rule(rf"(target creature.*?) loses ({LANDS})walk until end of turn")
def loses_walk(t: Text, m: re.Match[str]) -> list[str]:
    return [f"Lasting(what: {t.target(m[1])}, does: [LoseThese([{walk(m[2])}])])"]


# ---- X that can't be 0 ----


@line_rule(r"(Kicker[ —].*\{X\}.*)\. X can't be 0\.")
def keyword_not_zero(p: Parser, m: re.Match[str]) -> list[str]:
    found = p.keywords(m[1])
    if len(found) != 1 or not found[0].endswith("])"):
        raise Refused(m[0])
    return [f"{found[0][:-2]}, {NOT_ZERO}])"]


# ---- Numbers ----


@more("value", r"the number of times ~ has mutated")
def mutated(t: Text, m: re.Match[str]) -> str:
    return "TimesMutated(This)"


# ---- Flashback costs ----


@line_rule(r"Flashback costs (you|your opponents) pay cost (\{\d+\}) (less|more)\.(?: (.+))?")
def flashback_costs(p: Parser, m: re.Match[str]) -> list[str]:
    who = "You" if m[1] == "you" else "Opponents"
    by = f'Less(mana: "{m[2]}")' if m[3] == "less" else f'More([Mana("{m[2]}")])'
    found = [f'CostChange(of: Spells(cast_by: {who}, paid: "Flashback"), by: {by})']
    if not m[4]:
        return found
    if (rest := p.special(m[4])) is None:
        raise Refused(m[4])
    return found + rest


# ---- Mana ----


@rule(r"add (\w+) mana in any combination of ((?:\{[WUBRGC]\}(?:, | and/or |, and/or )?)+)")
def add_some_of(t: Text, m: re.Match[str]) -> list[str]:
    kinds = re.findall(r"\{(.)\}", m[2])
    if len(kinds) < 2 or len({*kinds}) != len(kinds):
        raise Refused(m[0])
    names = {"W": "White", "U": "Blue", "B": "Black", "R": "Red", "G": "Green", "C": "Colorless"}
    n = t.amount(m[1]) if m[1] == "X" else number(m[1])
    return [f"AddManaOf(choices: These({listing(names[k] for k in kinds)}), count: {n})"]


# ---- Suspend for X ----


@line_rule(r"Suspend X—((?:\{[^}]+\})+)\. X can't be 0\.")
def suspend_x(p: Parser, m: re.Match[str]) -> list[str]:
    """X is chosen as it is suspended. [CR 107.3a, 702.62a]"""
    if "{X}" not in m[1]:
        raise Refused(m[0])
    return [f'Named(word: Suspend, n: X, cost: [Mana("{m[1]}"), {NOT_ZERO}])']


@line_rule(r"Whenever a time counter is removed from this card while it's exiled, (.+)")
def when_time_passes(p: Parser, m: re.Match[str]) -> list[str]:
    """Nearly always a single one. Each of several is an event of its own. [CR 603.2c]"""
    body = Text(p).body(m[1][:1].upper() + m[1][1:])
    when = 'CountersRemoved(kind: "time", what: [This], each: true)'
    return [f"Triggered(when: {when}, zone: Exile, body: {body})"]


# ---- What special actions cost, and what can't be paid with ----


@line_rule(r"Unlock costs you pay cost (\{\d+\}) less\.")
def unlock_costs(p: Parser, m: re.Match[str]) -> list[str]:
    return [f'CostChange(of: Special(of: Unlock, by: You), by: Less(mana: "{m[1]}"))']


@line_rule(r"Plotting cards from your hand costs (\{\d+\}) less\.")
def plotting_costs(p: Parser, m: re.Match[str]) -> list[str]:
    of = "Special(of: Plot, by: You, what: [In(Hand)])"
    return [f'CostChange(of: {of}, by: Less(mana: "{m[1]}"))']


@line_rule(
    r"Players can't pay life to cast spells or to activate abilities that aren't mana abilities\."
)
def no_life_but_for_mana(p: Parser, m: re.Match[str]) -> list[str]:
    return ["Cant(what: PayWith(life: true, but_mana: true))"]


@line_rule(r"You may cast this card from your graveyard using its warp ability\.")
def warp_again(p: Parser, m: re.Match[str]) -> list[str]:
    return ["MayCastFrom(zones: [Graveyard], word: Warp)"]


# ---- What lands could produce ----


@more("filters", r"(lands? your opponents control) that could produce \{([WUBRGC])\}")
def could_produce(t: Text, m: re.Match[str]) -> list[str]:
    names = {"W": "White", "U": "Blue", "B": "Black", "R": "Red", "G": "Green", "C": "Colorless"}
    return [*t.filters(m[1]), f"CouldProduce({names[m[2]]})"]


# ---- Counters of any kinds from one ----


@more("cost", r"Remove X counters from (an artifact or creature you control)")
def any_x_counters(t: Text, m: re.Match[str]) -> tuple[list[str], str]:
    """They can be of several kinds, but are all from the same permanent."""
    t.has_x = True
    what = "[OneOf([Type(Artifact), Type(Creature)]), ControlledBy(You)]"
    cost = f"RemoveCounters(count: X, from: {what}, among: true, single: true)"
    return [cost], "Battlefield"


@more("value", r"the total mana value of other spells you've cast this turn")
def cast_in_all(t: Text, m: re.Match[str]) -> str:
    return "HowMuch(when: Casts(who: You, what: [Other]))"


@more("filters", r"(lands?) that is snow or could produce \{C\}")
def snow_or_colorless(t: Text, m: re.Match[str]) -> list[str]:
    return [*t.filters(m[1]), "OneOf([Supertype(Snow), CouldProduce(Colorless)])"]


# ---- Another cost for an ability ----

ONLY_FIRST = {
    "equip": ("Equip", "first equip ability you activate", "Activates(who: You, word: Equip)"),
    "power-up": ("PowerUp", "first power-up ability you activate", "Activates(who: You, word: PowerUp)"),
    "cycling": ("Cycling", "first card you cycle", "Does(act: Cycle, who: You)"),
}  # fmt: skip


@line_rule(
    r"(?:As long as ([^.,]+), y|Y)ou may pay (\{[^}]+\}) rather than pay (?:the )?"
    r"(equip|power-up|cycling) (?:costs|cost of the (.+?) (each turn|during each of your turns))\."
)
def other_cost(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 118.9, 602.2b]"""
    word, first, happens = ONLY_FIRST[m[3]]
    provided = [Text(p).condition(m[1])] if m[1] else []
    if m[4]:
        if m[4] != first:
            raise Refused(m[0])
        if m[5] != "each turn":
            provided.append("TurnOf(You)")
        provided.append(f"Compare(HowOften(when: {happens}), Eq, N(0))")
    both = provided[0] if len(provided) == 1 else f"AllOf([{', '.join(provided)}])"
    only_if = f", only_if: {both}" if provided else ""
    of = f"Abilities(activated_by: You, word: {word})"
    return [f'MayPayToActivate(of: {of}, cost: [Mana("{m[2]}")]{only_if})']


@line_rule(
    r"You may remove a loyalty counter from a planeswalker you control rather than pay ~'s crew cost\."
)
def crewed_with_loyalty(p: Parser, m: re.Match[str]) -> list[str]:
    cost = 'RemoveCounters(kinds: ["loyalty"], from: [Type(Planeswalker), ControlledBy(You)])'
    return [
        f"MayPayToActivate(of: Abilities(activated_by: You, of: [This], word: Crew), cost: [{cost}])"
    ]


@line_rule(r"Creatures you control can boast twice during each of your turns rather than once\.")
def boast_twice(p: Parser, m: re.Match[str]) -> list[str]:
    return ["MoreActivations(what: [Type(Creature), ControlledBy(You)], word: Boast)"]
