"""Static abilities that change what players may do: untapping in others' turns, haste for the use of
abilities, loyalty abilities in answer to something, extra tokens, and card types that were chosen."""

from __future__ import annotations

import re

from mtg_cards.parse import (
    NUM,
    Parser,
    Refused,
    Text,
    line_rule,
    listing,
    more,
    number,
)

from .statics import clause
from .statics_combat import creatures
from .statics_replace import WAYS, Event, event
from .statics_spells import WHO, Spells, player, some_abilities
from .statics_values import chosen_kind

WORN = r"(?:enchanted|equipped) (?:creature|permanent|land|artifact)"


def those(p: Parser, phrase: str) -> list[str]:
    """ "~", "enchanted land", "all creatures you control"."""
    phrase = re.sub(r"^(?:all|each) ", "", phrase)
    if phrase == "~":
        return ["This"]
    if re.fullmatch(WORN, phrase):
        return ["Among(Host(This))"]
    if re.search(r"\b(?:it|its|their|they)\b", re.sub(r" counters? on (?:it|them)\b", "", phrase)):
        raise Refused(f"which {phrase!r}")
    return Text(p).filters(phrase)


# ---- As though ----


@clause(r"untap (~|(?:all|each) .+|enchanted \w+) during each other player's untap step")
def untaps_with_others(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 502.3]"""
    return [f"AlsoUntaps({listing(those(p, m[1]))})"]


@clause(r"you may activate abilities of (.+?) as though (?:those creatures|they|it) had haste")
def used_at_once(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 302.6]"""
    return [f"AsThoughHaste(what: {listing(creatures(p, m[1]))}, to: [Activate])"]


@clause(r"(.+?) can attack as though (?:it|they) had haste")
def attacks_at_once(p: Parser, m: re.Match[str]) -> list[str]:
    return [f"AsThoughHaste(what: {listing(creatures(p, m[1]))}, to: [Attack])"]


@clause(
    r"you may activate loyalty abilities of (.+?) on any player's turn any time you could cast an instant"
)
@clause(r"you may activate (~)'s loyalty abilities any time you could cast an instant")
def loyalty_in_answer(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 606.3]"""
    return [f"LoyaltyAsInstant({listing(those(p, m[1]))})"]


USES = {
    "saddles Mounts and crews Vehicles": "Saddle, Crew",
    "crews Vehicles": "Crew",
    "stations permanents": "Station",
    "stations Spacecraft": "Station",
}


@clause(rf"(.+?) ({'|'.join(USES)}) using its toughness rather than its power")
def tough_crew(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 702.122a, 702.184c]"""
    phrase = re.sub(r" with toughness greater than its power$", "", m[1])
    what = creatures(p, phrase)
    if phrase != m[1]:
        what.append("TougherThanStrong")
    return [f"UsesToughness(what: {listing(what)}, to: [{USES[m[2]]}])"]


# ---- What others can't make happen ----

FORCED = {
    "discard cards": "Discard",
    "sacrifice permanents": "Sacrifice",
    "discard cards or sacrifice permanents": "Discard, Sacrifice",
}


@clause(rf"spells and abilities your opponents control can't cause you to ({'|'.join(FORCED)})")
def not_forced(p: Parser, m: re.Match[str]) -> list[str]:
    return [f"Cant(what: Cause(by: Opponents, who: You, to: [{FORCED[m[1]]}]))"]


@clause(
    r"spells and abilities your opponents control can't cause their controller to search their library"
)
def no_searching(p: Parser, m: re.Match[str]) -> list[str]:
    return ["Cant(what: Cause(by: Opponents, to: [Search]))"]


# ---- Turns ----


@event(rf"({WHO}) would begin an extra turn")
def extra_turn(p: Parser, m: re.Match[str]) -> Event:
    who = player(p, m[1]) or "Players"
    return Event(f"Turn(who: {who}, extra: true)", who=who)


EARLY = "Compare(TurnsTaken(You), Le, N(3))"


@more("condition", r"it's your first, second, or third turn of the game")
def early(t: Text, m: re.Match[str]) -> str:
    return f"AllOf([TurnOf(You), {EARLY}])"


@line_rule(r"You can't cast ~ during your first, second, or third turns of the game\.")
def not_early(p: Parser, m: re.Match[str]) -> list[str]:
    return [f"CastOnlyIf(Not(AllOf([TurnOf(You), {EARLY}])))"]


# ---- Tokens besides those ----

DEFINED = ("Treasure", "Food", "Clue", "Blood", "Map", "Powerstone", "Gold", "Junk", "Lander")
KIND = rf"(?:{'|'.join(DEFINED)})"


@event(rf"you would create (?:one or more|an?) ({KIND}(?:, {KIND})*(?:,? or {KIND})?) tokens?")
def such_tokens(p: Parser, m: re.Match[str]) -> Event:
    kinds = listing(f'"{k}"' for k in re.findall(KIND, m[1]))
    much = "tokens" if "one or more" in m[0] else "such a token"
    return Event(f"CreateTokens(who: You, subtypes: {kinds})", much=much)


def with_more(p: Parser, e: Event, said: str) -> str | None:
    """ "Create those tokens plus an additional Food token", as what happens instead."""
    if e.much == "such a token" and said == "create one of each":
        kinds = re.findall(KIND, e.would)
        return f"OneTokenOfEach({listing(kinds)})" if len(kinds) > 1 else None
    if e.much == "tokens" and (
        m := re.fullmatch(rf"create those tokens plus (an additional|that many|{NUM}) (.+)", said)
    ):
        n = {"an additional": "N(1)", "that many": "TriggeringAmount"}.get(m[1]) or number(m[1])
        one = m[2] if m[1] == "an additional" else re.sub(r"\btokens\b", "token", m[2])
        return beside(p, n, one)
    one_kind = re.fullmatch(rf".*subtypes: \[\"({KIND})\"\]\)", e.would)
    if (
        e.much == "such a token"
        and one_kind
        and (m := re.fullmatch(rf"create an? {one_kind[1]} token and an? (.+)", said))
    ):
        # For every such token, however many are created at once.
        return beside(p, "TriggeringAmount", m[1])
    return None


WAYS.append(with_more)


def beside(p: Parser, n: str, said: str) -> str:
    found = Text(p).effects(f"Create a {said}.")
    m = re.fullmatch(r"Create\(token: (.+)\)", found[0]) if len(found) == 1 else None
    if not m or ", tapped:" in m[1] or ", attacking:" in m[1]:
        raise Refused(f"tokens {said!r}")
    return f"AndTokens(token: {m[1]}, count: {n})"


# ---- What abilities aim at ----


@clause(
    r"((?:activated |equip )?abilities .+?) that target (.+?) (cost \{\d+\} (?:less|more) to activate)"
)
def aimed_abilities(p: Parser, m: re.Match[str]) -> list[str]:
    from .statics_spells import change

    of = some_abilities(p, m[1])
    at = listing(Spells(p, "spells").targeted(m[2]))
    inner = of[len("Abilities(") : -1]
    return [change(Text(p), f"Abilities({inner}, targets: {at})", m[3])]


# ---- What is paid ----


@clause(
    r"((?:during your turn, )?(?:once during each of your turns, )?you may .+? from (?:the top of your library|"
    r"your graveyard))\. If you cast a spell this way, (?:you )?pay life equal to its mana value rather than pay(?:ing)?"
    r" its mana cost"
)
def for_life(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 118.9]"""
    from .statics import sentence

    found = sentence(p, m[1][:1].upper() + m[1][1:])
    if len(found) != 1 or not re.fullmatch(r"MayPlayFrom\(.*\)", found[0]):
        raise Refused(m[0])
    return [f"{found[0][:-1]}, paying: [Life(ManaValue(This))])"]


# ---- Card types ----


@more("quality", r"the chosen card type")
def from_chosen_type(p: Parser, m: re.Match[str]) -> list[str]:
    return [f'Chosen("{chosen_kind(p)}")']


@clause(r"you and (creatures you control) have protection from the chosen card type")
def all_are_safe(p: Parser, m: re.Match[str]) -> list[str]:
    safe = f'Named(word: Protection, what: [Chosen("{chosen_kind(p)}")])'
    what = listing(Text(p).filters(m[1]))
    return [f"PlayersHave(have: [{safe}])", f"Static(what: {what}, does: [Gain([{safe}])])"]


# ---- Numbers ----


@more("value", r"the greatest number of ([^,.]+?) (an opponent|a player) controls?")
def most_of_one(t: Text, m: re.Match[str]) -> str:
    who = "Opponents" if "opponent" in m[2] else "Players"
    what = [*t.filters(m[1]), 'ControlledBy(Slot("it"))']
    return f"Most(of: {who}, each: Count(All({listing(what)})))"


@more(
    "value",
    r"the greatest number of cards in (an opponent|a player|an opponent's|a player's)(?:'s)? hand",
)
def fullest_hand(t: Text, m: re.Match[str]) -> str:
    who = "Opponents" if "opponent" in m[1] else "Players"
    return f'Most(of: {who}, each: HandSize(Slot("it")))'


@more("value", r"the greatest number of (.+?) that have a creature type in common")
def of_one_type(t: Text, m: re.Match[str]) -> str:
    return f"MostOfOneType(All({listing(t.filters(m[1]))}))"


@more("filters", r"(.+?) with power greater than (?:its|their) base power")
def pumped(t: Text, m: re.Match[str], zone: str | None) -> list[str]:
    """[CR 208.4b]"""
    return [*t.filters(m[1], zone), "Pumped"]


@more("filters", r"(.+?) with base power (\d+)(?: or (less|greater))?")
def base_power(t: Text, m: re.Match[str], zone: str | None) -> list[str]:
    how = {"less": "Le", "greater": "Ge", None: "Eq"}[m[3]]
    return [*t.filters(m[1], zone), f"BasePower({how}, N({m[2]}))"]
