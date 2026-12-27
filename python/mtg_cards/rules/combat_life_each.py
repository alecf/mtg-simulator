"""Life that each of several players gains or loses, where it is another number for each of them, and
who of the players it is. [CR 119]"""

from __future__ import annotations

import re

from ..parse import NUM, Refused, Text, last_rule, listing, more, rule
from .effects_counts import players

SEVERAL = r"(?:each (?:other )?(?:player|opponent)|each of your opponents|your opponents)"
THEIRS = re.compile(
    r"\b(?:they|they've|their|them|that player|that player's|that opponent|that opponent's)\b"
)
ONE = 'Slot("each")'


@more("player", r"each (player|opponent|other player) (with .+)")
def each_with(t: Text, m: re.Match[str]) -> str:
    """ "Each player with exactly 13 life", "each opponent with no cards in hand"."""
    return t.player(f"each {m[1]} who has {m[2].removeprefix('with ')}")


def which(t: Text, p: str) -> str:
    """ "Each opponent who lost life this turn", "each player who doesn't control an Elf": with the names
    as they are written, which `Text.player` doesn't keep."""
    if not (m := re.fullmatch(r"(?i:each) (opponent|player) (?:who|with) (.+)", p)):
        return t.player(p)
    if none := re.fullmatch(r"(?:doesn't|don't) control an? (.+)", m[2]):
        t.subject = f"All([{m[1].title()}, Controls({listing(t.filters(none[1]))}, Eq, N(0))])"
        return t.subject
    said = m[2] if " who " in p else f"has {m[2]}"
    found = players(t.copy(), m[1], said).removeprefix("Count(")[:-1]
    if not re.match(r"All\(\[(?:Opponent|Player), ", found):
        raise Refused(p)
    t.subject = found
    return found


def for_one(t: Text, said: str) -> Text:
    """Text that is about each of them in turn."""
    if any(t.players) and "that player" in said:
        raise Refused("which player")
    # "At the beginning of each end step" names nobody.
    named = not t.when.startswith("Step(") or re.search(r"(?:player|opponent)'s", t.cards.about)
    if t.that_player and "that player" in said and named:
        raise Refused("which player")
    one = t.copy()
    one.that_player, one.players = ONE, [False] * len(t.players)
    return one


@last_rule(rf"({SEVERAL}(?: who [^,]+?)?) (gain|lose)s? (life equal to [^\"]+|[^\"]+? life for each [^\"]+|half their life, rounded (?:up|down)|"
      r"life for each [^\"]+)")  # fmt: skip
def each_their_own(t: Text, m: re.Match[str]) -> list[str]:
    """The numbers are of what is there now: nobody's life changes what another one has."""
    if not THEIRS.search(m[3]) or "this way" in m[3] or ". " in m[3]:
        raise Refused(m[0])
    who = which(t.copy(), m[1])
    one = for_one(t, m[3])
    does = one.clause(f"that player {m[2]}s {m[3]}")
    if (
        len(does) != 1
        or not does[0].startswith(f"{m[2].title()}Life(who: {ONE}, amount: ")
        or ONE not in does[0][30:]
    ):
        raise Refused(m[0])
    t.unclear = True
    return [f'ForEach(what: {who}, slot: "each", do: {listing(does)})']


@rule(rf"({SEVERAL}|each player)'s life total becomes ([^\"]+)")
def each_total(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 119.5]"""
    if not THEIRS.search(m[2]) or ". " in m[2]:
        raise Refused(m[0])
    who = which(t.copy(), m[1])
    n = for_one(t, m[2]).value(m[2].removeprefix("equal to "))
    if ONE not in n:
        raise Refused(m[0])
    t.unclear = True
    return [f'ForEach(what: {who}, slot: "each", do: [SetLife(who: {ONE}, to: {n})])']


@last_rule(r"([^\"]+?) (gains?|loses?) (\w+) life, where X is ([^\"]+)")
def some_x(t: Text, m: re.Match[str]) -> list[str]:
    if m[3] != "X" or not THEIRS.search(m[4]):
        raise Refused(m[0])
    return t.clause(f"{m[1]} {m[2]} life equal to {m[4]}")


WHICH = r"each (?:other )?(?:player|opponent) (?:who|with|whose) [^\"]+?"


@rule(rf"({WHICH}) (gain|lose)s ({NUM}|that much) life")
def some_of_them(t: Text, m: re.Match[str]) -> list[str]:
    if THEIRS.search(m[1]):
        raise Refused(m[0])
    n = t.amount(m[3])
    return [f"{m[2].title()}Life(who: {which(t, m[1])}, amount: {n})"]


@rule(rf"({WHICH}) loses the game")
def some_are_out(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 104.3e]"""
    return [f"LoseGame({which(t, m[1])})"]


@more(
    "value",
    r"the (?:total |amount of )?life (you(?:'ve)?|they(?:'ve)?|that player|that opponent|target opponent) (?:have |has )?lost this turn",
)
def lost_so_far(t: Text, m: re.Match[str]) -> str:
    who = m[1].removesuffix("'ve")
    if who in ("they", "that player") and re.match(
        r"Players|Opponents|All\(|Each\(", t.subject or ""
    ):
        raise Refused(f"another number for each of them: {m[0]!r}")
    return f"LifeLost({t.player(who)})"
