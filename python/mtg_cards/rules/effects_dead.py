"""Cards that have been put into a graveyard this turn: "each creature card in your graveyard that was put
there from the battlefield this turn", whatever is done with them, and wherever in the sentence it stands."""

from __future__ import annotations

import re

from ..parse import Refused, Text, listing, more, rule

FROM = {"the battlefield": "from: Battlefield, ", "anywhere": "", "": ""}
GRAVEYARD = r"(?:in|from) (?:your|a|all|an opponent's|your opponents'|their|that player's) graveyards?|in graveyards"


def came(t: Text, way: str, where: str) -> str:
    """The card is still what was moved, as long as it stays there. [CR 400.7]"""
    if way == "cycled or discarded":
        return "Happened(when: Discards(who: You))"
    if where in ("your library", "their library", "a library", "libraries"):
        # Whose it is, the graveyard says already: a card goes to its owner's. [CR 404.1]
        where = "from: Library, "
    elif where in FROM:
        where = FROM[where]
    elif where == "anywhere other than the battlefield":
        return "Happened(when: Moves(to: Graveyard)), Not(Happened(when: Moves(from: Battlefield, to: Graveyard)))"
    else:
        raise Refused(where)
    return f"Happened(when: Moves({where}to: Graveyard))"


@more(
    "filters",
    rf"(.+? (?:{GRAVEYARD})) that (?:was|were) put there(?: from ([a-z ]+?))? this turn",
)
def put_there(t: Text, m: re.Match[str]) -> list[str]:
    where = re.sub(r" (?:in|from) graveyards$", " in all graveyards", m[1])
    where = re.sub(r" from ((?:\S+ ){1,2}graveyards?)$", r" in \1", where)
    return [*t.filters(where), came(t, "", m[2] or "")]


@more(
    "filters",
    r"(.+? cards?) that (?:was|were) put into your graveyard(?: from ([a-z ]+?))? this turn",
)
def put_into_it(t: Text, m: re.Match[str]) -> list[str]:
    """Only while they are there."""
    return [*t.filters(f"{m[1]} in your graveyard"), came(t, "", m[2] or "")]


@more("filters", r"(cards in your graveyard) that you (cycled or discarded) this turn")
def thrown_away(t: Text, m: re.Match[str]) -> list[str]:
    return [*t.filters(m[1]), came(t, m[2], "")]


@rule(
    r"(?:[Rr]eturn|[Pp]ut) (to your hand|(?:on)?to the battlefield)( tapped)?( under your control)? "
    r"((?:all|target) [^.\"]+ this turn)"
)
def back_they_come(t: Text, m: re.Match[str]) -> list[str]:
    all_ = m[4].startswith("all ")
    those = t.all_these(m[4].removeprefix("all ")) if all_ else t.target(m[4])
    if "In(Graveyard)" not in those + "".join(t.targets):
        raise Refused(m[0])
    t.unclear = True
    if "hand" in m[1]:
        if m[2] or m[3]:
            raise Refused(m[0])
        return [f"Move(what: {those}, to: Hand)"]
    under = ", under: You" if m[3] else ""
    if not m[3] and "OwnedBy(You)" not in those + "".join(t.targets):
        raise Refused("under whose control")
    return [f"Move(what: {those}, to: Battlefield{under}{', tapped: true' if m[2] else ''})"]


@rule(
    r"each player returns to the battlefield all ([^.\"]+? cards) in their graveyard (that were put there [a-z ]+ this turn)"
)
def everybody_returns(t: Text, m: re.Match[str]) -> list[str]:
    what = t.filters(f"{m[1]} in all graveyards {m[2]}")
    return [f"Move(what: All({listing(what)}), to: Battlefield, under: Owner)"]


@rule(r"[Rr]eturn (all [^.\"]+ this turn) to your hand")
def all_back(t: Text, m: re.Match[str]) -> list[str]:
    return back(t, m[1], "to your hand")


def back(t: Text, who: str, where: str) -> list[str]:
    return t.clause(f"return {where} {who}")


@rule(
    r"[Cc]hoose (target [^.\"]+ this turn)\. (?:[Rr]eturn|[Pp]ut) (?:it|that card|them) (to your hand|(?:on)?to the "
    r"battlefield(?: under your control)?)"
)
def that_one(t: Text, m: re.Match[str]) -> list[str]:
    """It can only be the card: that has just been chosen."""
    return back(t, m[1], m[2])


@more(
    "value",
    r"the number of cards that were put into (target player's|your) graveyard from (?:their|your) library this turn",
)
def fallen(t: Text, m: re.Match[str]) -> str:
    whose = t.player("target player") if m[1].startswith("target") else "You"
    return f"HowOften(when: Moves(what: [OwnedBy({whose})], from: Library, to: Graveyard))"
