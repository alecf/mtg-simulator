"""Conditions: what some player has done or has, what there are so many of; and the next spell."""

from __future__ import annotations

import re

from ..parse import COUNTERS, MANY, NUM, Refused, Text, abilities_in, listing, more, number, rule

# ---- What one of several players has done ----

SOME = r"(an opponent|a player)"
WHO = {"an opponent": "Opponents", "a player": "Players"}
KIND = {"an opponent": "Opponent", "a player": "Player"}


def most(who: str, each: str, cmp: str, n: str) -> str:
    """ "An opponent [has done so much]": it has to be one of them alone."""
    if cmp not in ("Ge", "Gt"):
        raise Refused(f"how many: {cmp}")
    return f"Compare(Most(of: {WHO[who]}, each: {each}), {cmp}, {n})"


@more("condition", rf"{SOME} (?:has |had )?cast ({MANY}) spells this turn")
def so_many_cast(t: Text, m: re.Match[str]) -> str:
    cmp, n = t.how_many(m[2])
    if not (d := re.fullmatch(r"N\((\d+)\)", n)):
        raise Refused(m[0])
    return f"Exists([{KIND[m[1]]}, SpellsCast({cmp}, {d[1]})])"


@more("condition", rf"{SOME} (?:has )?lost ({MANY}) life this turn")
def so_much_lost(t: Text, m: re.Match[str]) -> str:
    return most(m[1], 'LifeLost(Slot("it"))', *t.how_many(m[2]))


@more("condition", rf"{SOME} was dealt ({MANY}) damage this turn")
def so_much_dealt(t: Text, m: re.Match[str]) -> str:
    return most(m[1], 'DamageTaken(Slot("it"))', *t.how_many(m[2]))


@more("condition", rf"{SOME} has drawn ({MANY}) cards this turn")
def so_many_drawn(t: Text, m: re.Match[str]) -> str:
    return most(m[1], 'HowOften(when: Draws(who: Slot("it")))', *t.how_many(m[2]))


@more("condition", rf"{SOME} (?:has )?searched their library this turn")
def has_searched(t: Text, m: re.Match[str]) -> str:
    return f"Happened(when: Searches(who: {WHO[m[1]]}))"


@more("condition", rf"{SOME}'s life total is less than or equal to half their starting life total")
def half_left(t: Text, m: re.Match[str]) -> str:
    return f"Exists([{KIND[m[1]]}, Life(Le, Half(of: StartingLife))])"


@more(
    "condition", r"your life total is (less|greater) than( or equal to)? your starting life total"
)
def against_the_start(t: Text, m: re.Match[str]) -> str:
    cmp = ("L" if m[1] == "less" else "G") + ("e" if m[2] else "t")
    return f"Compare(Life(You), {cmp}, StartingLife)"


# ---- So many of something ----


@more("condition", rf"you control ({MANY}) (.+?) with the same name(?: as one another)?")
def of_one_name(t: Text, m: re.Match[str]) -> str:
    cmp, n = t.how_many(m[1])
    f = listing([*t.filters(m[2]), "ControlledBy(You)"])
    return f"Compare(MostOfOneName(All({f})), {cmp}, {n})"


@more("condition", rf"there are ({MANY}) (mana values|powers) among (.+)")
@more("condition", rf"there are ({MANY}) different (mana values|powers) among (.+)")
def different_numbers(t: Text, m: re.Match[str]) -> str:
    cmp, n = t.how_many(m[1])
    stat = "ManaValue" if m[2] == "mana values" else "Power"
    return f"Compare(Different({stat}, All({listing(t.filters(m[3]))})), {cmp}, {n})"


@more("condition", rf"there are ({MANY}) (?:({COUNTERS}) )?counters (?:among|on) (.+)")
def counters_among(t: Text, m: re.Match[str]) -> str:
    cmp, n = t.how_many(m[1])
    if m[3] in ("it", "~"):
        what = t.the(m[3])
    elif " among " in m[0]:
        what = f"All({listing(t.filters(m[3]))})"
    else:
        raise Refused(m[0])
    many = f'Counters("{m[2]}", {what})' if m[2] else f"AllCounters({what})"
    return f"Compare({many}, {cmp}, {n})"


@more("condition", r"it's your first, second, or third turn of the game")
def early(t: Text, m: re.Match[str]) -> str:
    return "AllOf([TurnOf(You), Compare(TurnsTaken(You), Le, N(3))])"


@more("condition", r"this is the first or second time this ability has resolved this turn")
def first_two(t: Text, m: re.Match[str]) -> str:
    return "Compare(TimesResolved, Le, N(2))"


@more("condition", rf"this ability has been activated ({MANY}) times this turn")
def so_often_activated(t: Text, m: re.Match[str]) -> str:
    """Which is told by its source, so there can't be another ability."""
    if len(re.findall(r"^[^\"\n]*?: ", t.cards.about, re.M)) != 1:
        raise Refused("which ability")
    # `Activates` isn't about mana abilities. [CR 605.1a]
    if re.search(r"^[^\"\n]*?: Add ", t.cards.about, re.M):
        raise Refused("how often a mana ability has been activated")
    cmp, n = t.how_many(m[1])
    return f"Compare(HowOften(when: Activates(what: [This])), {cmp}, {n})"


# ---- What "it" is by now ----

#: "That spell's mana value", "it has mana value".
IT = r"(it|that (?:spell|card|permanent|creature|artifact|land))"
STAT = {"mana value": "ManaValue", "power": "Power", "toughness": "Toughness"}
THAN = {
    "greater than": "Gt", "less than": "Lt", "equal to": "Eq",
    "greater than or equal to": "Ge", "less than or equal to": "Le",
}  # fmt: skip


def one(t: Text, p: str, was: bool) -> str:
    """The spell or permanent, which says "was" if it isn't there any more."""
    if t.gone and not was and p != "it":
        raise Refused(f"where {p!r} is")
    return t.the(p)


@more("condition", rf"{IT}(?:'s| (has|had)) (mana value|power|toughness) (?:(is|was) )?({MANY})")
def its_number(t: Text, m: re.Match[str]) -> str:
    if bool(m[2]) == bool(m[4]):
        raise Refused(m[0])
    cmp, n = t.how_many(m[5])
    which = one(t, m[1], "had" in m[0] or "was" in m[0])
    return f"Compare({STAT[m[3]]}({which}), {cmp}, {n})"


@more(
    "condition",
    rf"(?:its|{IT}'s) (mana value|power|toughness) is ({'|'.join(sorted(THAN, key=len, reverse=True))}) (.+)",
)
def its_number_against(t: Text, m: re.Match[str]) -> str:
    value = t.copy()
    value.targets, value.players, value.it = [], [], "This"
    return (
        f"Compare({STAT[m[2]]}({one(t, m[1] or 'it', False)}), {THAN[m[3]]}, {value.value(m[4])})"
    )


@rule(rf"if ({IT}(?:'s| is| has| was| had).+?), ([^.]+)")
def about_that(t: Text, m: re.Match[str]) -> list[str]:
    """What is asked about is what "it" is in the rest."""
    if m[2] == "it" or re.search(r"\binstead\b", m[0]):
        raise Refused(m[0])
    ref = t.copy().the(m[2])
    if t.last == {ref}:
        raise Refused(m[0])
    t.last = {ref}
    return t.clause(m[0])


@more("thing", r"it")
def the_tapped_one(t: Text, m: re.Match[str]) -> str:
    """ "At the beginning of your draw step, if ~ is tapped, it deals 1 damage to you"."""
    if (
        t.it is None
        and not t.targets
        and re.match(r"only_if: (?:Not\()?Is\(This,", str(t.notes.get("only if", "")))
    ):
        return "This"
    raise Refused(m[0])


# ---- The next spell ----


@rule(
    r"the next (?:(.+?) )?spell you cast this turn has "
    r"(convoke|improvise|cascade|affinity for artifacts|storm|rebound)"
)
def next_has(t: Text, m: re.Match[str]) -> list[str]:
    from .costs_change import which_spells

    which = which_spells(Text(t.cards), f"{m[1]} spell" if m[1] else "spell")
    what = f"what: {listing(which.what)}, " if which.what else ""
    has = listing(abilities_in(Text(t.cards), m[2], False))
    return [f"NextSpell({what}does: [Gain({has})])"]


# ---- What was done to a player, or compared with you ----


@more("condition", r"an opponent (?:has )?discarded a card this turn")
def has_discarded(t: Text, m: re.Match[str]) -> str:
    return "Exists([Opponent, Happened(when: Discards(who: Players), to: Player)])"


@more("condition", r"an opponent has (more|fewer) cards in (?:their )?hand than you")
def fuller_hand(t: Text, m: re.Match[str]) -> str:
    cmp = "Gt" if m[1] == "more" else "Lt"
    return f"Exists([Opponent, HasCards(Hand, {cmp}, HandSize(You))])"


@more("value", r"the number of (?:your )?(opponents|players) that (.+)")
def players_that(t: Text, m: re.Match[str]) -> str:
    return t.value(f"the number of {m[1]} who {m[2]}")


@more("value", r"the amount of life you (gained|lost)")
def life_just_now(t: Text, m: re.Match[str]) -> str:
    """What the event that triggered the ability was about."""
    event = "GainsLife" if m[1] == "gained" else "LosesLife"
    if t.when != f"{event}(who: You)" or t.much != "TriggeringAmount":
        raise Refused(m[0])
    return "TriggeringAmount"


@more("condition", rf"(an opponent|a player) has ({NUM}) or (more|fewer) cards in (?:their )?hand")
def cards_in_hand(t: Text, m: re.Match[str]) -> str:
    who = "Opponent" if m[1] == "an opponent" else "Player"
    cmp = "Ge" if m[3] == "more" else "Le"
    return f"Exists([{who}, HasCards(Hand, {cmp}, {number(m[2])})])"
