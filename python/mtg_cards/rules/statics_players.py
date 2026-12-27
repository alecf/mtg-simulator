"""Static abilities about players: what they can't do, what they skip, how many cards they may keep,
what they have, and what else they may do."""

from __future__ import annotations

import re

from mtg_cards.parse import (
    COUNTERS,
    NUM,
    NUMBERS,
    Parser,
    Refused,
    Text,
    abilities_in,
    listing,
    number,
)

from .statics import clause, one
from .statics_spells import WHO, player


def whose(p: Parser, word: str) -> str:
    return player(p, word) or "Players"


# ---- What they can't do ----


def forbidden(p: Parser, who: str, what: str) -> str:
    fixed = {
        "gain life": f"GainLife({who})",
        "lose life": f"LoseLife({who})",
        "lose the game": f"LoseGame({who})",
        "win the game": f"WinGame({who})",
        "draw cards": f"DrawMoreThan(who: {who}, each_turn: 0)",
        "play lands": f"PlayLands({who})",
        "search libraries": f"Search({who})",
    }
    if what in fixed:
        return fixed[what]
    if m := re.fullmatch(rf"draw more than ({NUM}) cards? each turn", what):
        return f"DrawMoreThan(who: {who}, each_turn: {NUMBERS[m[1]]})"
    if m := re.fullmatch(r"play lands from (?:their|your) (graveyard|library|hand)s?", what):
        return f"PlayLandsFrom({who}, {m[1].title()})"
    if what == "cycle cards":
        by = "" if who == "Players" else f"activated_by: {who}, "
        return f"Use(Abilities({by}word: Cycling))"
    if what == "activate planeswalkers' loyalty abilities":
        by = "" if who == "Players" else f"activated_by: {who}, "
        return f"Use(Abilities({by}loyalty: true))"
    if what == "get counters":
        kind = {"Players": "Player", "Opponents": "Opponent"}.get(who, f"Among({who})")
        return f"PutCounters([{kind}])"
    raise Refused(f"{who} can't {what!r}")


@clause(rf"({WHO}) can't ([^,]+?)")
def cant(p: Parser, m: re.Match[str]) -> list[str]:
    who = whose(p, m[1])
    try:
        return [f"Cant(what: {forbidden(p, who, m[2])})"]
    except Refused:
        parts = m[2].split(" or ")
        if len(parts) != 2:
            raise
        if parts[0].startswith("draw") and not parts[0].endswith(("cards", "turn")):
            raise
        return [f"Cant(what: {forbidden(p, who, part)})" for part in parts]


@clause(rf"({WHO}) (?:don't|doesn't) lose the game for having 0 or less life")
def life_below_zero(p: Parser, m: re.Match[str]) -> list[str]:
    return [f"Cant(what: LoseForLife({whose(p, m[1])}))"]


@clause(r"your life total can't change")
def same_life(p: Parser, m: re.Match[str]) -> list[str]:
    """No more and no less. [CR 119.7, 119.8]"""
    return ["Cant(what: GainLife(You))", "Cant(what: LoseLife(You))"]


@clause(rf"players can't untap more than ({NUM}) (.+?) during their untap steps")
@clause(rf"you can't untap more than ({NUM}) (.+?) during your untap step")
def few_untap(p: Parser, m: re.Match[str]) -> list[str]:
    what = Text(p).filters(m[2])
    if m[0].startswith("you"):
        what.append("ControlledBy(You)")
    return [f"Cant(what: UntapMoreThan(n: {NUMBERS[m[1]]}, what: {listing(what)}))"]


@clause(
    r"((?:.+ )?cards) in (graveyards|libraries|graveyards and libraries|graveyards or libraries) can't enter(?: the battlefield)?"
)
def cant_enter_from(p: Parser, m: re.Match[str]) -> list[str]:
    zones = re.split(" and | or ", m[2])
    names = {"graveyards": "Graveyard", "libraries": "Library"}
    what = Text(p).noun(re.sub(r" cards$", "", m[1]), card=True)
    return [f"Cant(what: Enter(what: {listing(what)}, from: {listing(names[z] for z in zones)}))"]


@clause(r"(.+) can't have counters put on (?:them|it)")
def no_counters(p: Parser, m: re.Match[str]) -> list[str]:
    what = {"~": ["This"], "enchanted creature": ["Among(Host(This))"]}.get(m[1])
    return [f"Cant(what: PutCounters({listing(what or Text(p).filters(m[1]))}))"]


@clause(rf"~ can't have more than ({NUM}) ({COUNTERS}) counters on it")
def most_counters(p: Parser, m: re.Match[str]) -> list[str]:
    return [f'MaxCounters(kind: "{m[2]}", n: {NUMBERS[m[1]]})']


# ---- What they skip ----


@clause(r"skip your (untap|upkeep|draw|end|combat) (?:step|phase)")
def skip_yours(p: Parser, m: re.Match[str]) -> list[str]:
    return [skipped(m[1], "You")]


@clause(rf"({WHO}) skips? their (untap|upkeep|draw|combat) (?:steps?|phases?)")
def skip_theirs(p: Parser, m: re.Match[str]) -> list[str]:
    return [skipped(m[2], whose(p, m[1]))]


def skipped(step: str, whose_: str) -> str:
    """[CR 614.10]"""
    what = (
        f"Phase(phase: Combat, whose: {whose_})"
        if step == "combat"
        else f"Step(step: {step.title()}, whose: {whose_})"
    )
    return f"Replace(would: {what}, does: [Do([])])"


# ---- How many cards ----


def hand_size(who: str, to: str) -> list[str]:
    return [f"HandSize(who: {who}, to: {to})"]


@clause(rf"({WHO}) (?:has|have) no maximum hand size")
def no_maximum(p: Parser, m: re.Match[str]) -> list[str]:
    return hand_size(whose(p, m[1]), "Unlimited")


@clause(
    r"(your|the chosen player's|each opponent's|each player's|enchanted player's) maximum hand size is "
    rf"(?:(increased|reduced) by ({NUM})|({NUM})|equal to (.+))"
)
def maximum(p: Parser, m: re.Match[str]) -> list[str]:
    who = whose(p, {"your": "you"}.get(m[1], m[1].removesuffix("'s")))
    t = Text(p)
    if m[2]:
        n = number(m[3])
        if n == "X":
            raise Refused(m[0])
        return hand_size(who, f"Change({n if m[2] == 'increased' else n.replace('(', '(-')})")
    return hand_size(who, f"Is({number(m[4]) if m[4] else t.value(m[5])})")


# ---- What they have, and may do ----


@clause(rf"({WHO}) (?:has|have) ((?:hexproof|shroud|protection)\b.*)")
def players_have(p: Parser, m: re.Match[str]) -> list[str]:
    who = whose(p, m[1])
    of = "" if who == "You" else f"who: {who}, "
    return [f"PlayersHave({of}have: {listing(abilities_in(Text(p), m[2]))})"]


@clause(r"you(?:, | and )(.+?) have ((?:hexproof|shroud|protection)\b.*)")
def you_and_yours(p: Parser, m: re.Match[str]) -> list[str]:
    """ "You and permanents you control have hexproof"."""
    groups = re.split(r", and |, ", m[1])
    out = one(p, f"you have {m[2]}")
    for group in groups:
        if not group.endswith("you control"):
            raise Refused(m[0])
        out += one(p, f"{group} have {m[2]}")
    return out


@clause(rf"({WHO}) may play an additional land (?:on|during) each of their turns")
def another_land(p: Parser, m: re.Match[str]) -> list[str]:
    return [f"PlayersHave(who: {whose(p, m[1])}, have: [MoreLands(1)])"]


@clause(rf"you may play (?:up to )?({NUM}) additional lands? (?:on|during) each of your turns")
def more_lands(p: Parser, m: re.Match[str]) -> list[str]:
    return [f"MoreLands({NUMBERS[m[1]]})"]


@clause(r"while voting, you (?:(may) vote an additional time|get an additional vote)")
def more_votes(p: Parser, m: re.Match[str]) -> list[str]:
    return [f"MoreVotes({'may: true' if m[1] else ''})"]


@clause(r"you may spend mana as though it were mana of any (color|type)(?: to (.+))?")
def any_mana(p: Parser, m: re.Match[str]) -> list[str]:
    parts = ["colors_only: true"] if m[1] == "color" else []
    if m[2]:
        from .statics_spells import Spells, some_abilities

        if n := re.fullmatch(r"cast (.+)", m[2]):
            spells = Spells(p, n[1])
            if spells.by or spells.controlled:
                raise Refused(m[0])
            spells.by = "You"
            parts.insert(0, f"of: {spells.affected()}")
        elif n := re.fullmatch(r"activate (abilities of .+)", m[2]):
            of = some_abilities(p, "activated " + n[1])
            parts.insert(0, f"of: {of[:-1]}, activated_by: You)")
        else:
            raise Refused(m[0])
    return [f"AnyMana({', '.join(parts)})"]


@clause(r"you may activate the loyalty abilities of (.+) twice each turn rather than only once")
def loyalty_twice(p: Parser, m: re.Match[str]) -> list[str]:
    return [f"LoyaltyTwice({listing(Text(p).filters(m[1]))})"]


@clause(
    r"you control enchanted (?:artifact|land|enchantment|planeswalker|artifact creature|Vehicle|[A-Z]\w+)"
)
def you_control(p: Parser, m: re.Match[str]) -> list[str]:
    return ["Static(what: [Among(Host(This))], does: [Control(You)])"]
