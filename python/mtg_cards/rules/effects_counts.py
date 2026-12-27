"""How many players there are of whom something is true, and how often something happened this turn:
"for each opponent who lost life this turn", "for each creature that left the battlefield under your
control this turn"."""

from __future__ import annotations

import re

from ..parse import Refused, Text, listing, more, number

DID = {
    "gained life": "GainsLife(who: Players)",
    "lost life": "LosesLife(who: Players)",
}


def player_who(t: Text, said: str) -> str:
    """One thing that is said of a player, as a filter."""
    if m := re.fullmatch(r"(gained|lost) life this turn", said):
        return f"Happened(when: {DID[m[1] + ' life']}, to: Player)"
    if re.search(r"\b(?:it|its|that|those|this|target|X)\b", said):
        raise Refused(f"players who {said!r}")
    if m := re.fullmatch(r"controls (an?|(\w+) or more) ([^,]+)", said):
        if re.search(r"\bcontrols?\b|\bother\b", m[3]):
            raise Refused(f"players who {said!r}")
        what = t.filters(m[3] if m[2] is None else single(m[3]))
        return f"Controls({listing(what)}, Ge, {number(m[2]) if m[2] else 'N(1)'})"
    from .triggers import who_is  # Later, so that the order of the files stays.

    return who_is(t, said)


def players(t: Text, kind: str, said: str) -> str:
    who = "Opponent" if kind.endswith(("opponent", "opponents")) else "Player"
    # "Opponents who control" is what is said of an opponent, who "controls".
    for many, one in (("control", "controls"), ("have", "has")):
        said = re.sub(rf"^{many}\b", one, said)
    return f"Count(All([{who}, {player_who(t, said)}]))"


@more("each", r"(opponent|player) (?:who|that) (.+)")
def each_player_who(t: Text, m: re.Match[str]) -> str:
    return players(t, m[1], m[2])


@more("each", r"(opponent|player) with (.+)")
def each_player_with(t: Text, m: re.Match[str]) -> str:
    return players(t, m[1], f"has {m[2]}")


@more("value", r"the number of (?:your )?(opponents|players) who (.+)")
def players_who(t: Text, m: re.Match[str]) -> str:
    return players(t, m[1], m[2])


@more("value", r"the number of (?:your )?(opponents|players) with (.+)")
def players_with(t: Text, m: re.Match[str]) -> str:
    return players(t, m[1], f"has {m[2]}")


# ---- This turn ----

#: What was done, as it is said of one that does it now.
PAST = {
    "left the battlefield": "leaves the battlefield",
    "entered the battlefield": "enters",
    "entered": "enters",
    "(?:was|were|has been|have been) put into (.+)": r"is put into \1",
    "put into (.+)": r"is put into \1",
    "died": "dies",
}


def happened(t: Text, what: str, did: str) -> str:
    """How often something of this kind did this. Whose it was is asked of it as it was then."""
    if re.search(r"\b(?:it|its|that|those|their|target|X)\b", f"{what} {did}"):
        raise Refused(f"{what} {did}")
    what = re.sub(r" you controlled$", " you control", what)
    if m := re.fullmatch(r"(.+?) under your control(.*)", did):
        did, what = m[1] + m[2], f"{what} you control"
    other = bool(re.match(r"other ", what))
    if other and (t.spell or t.it not in (None, "This")):
        raise Refused("other than which")
    what = what.removeprefix("other ")
    for past, now in PAST.items():
        if m := re.fullmatch(past, did):
            now = m.expand(now)
            break
    else:
        raise Refused(did)
    now_text = Text(t.cards)
    article = "another" if other else "an" if what[0] in "aeiou" else "a"
    when = now_text.event(f"{article} {what} {now}")
    if now_text.provided or now_text.together or now_text.per_turn:
        raise Refused(f"{what} {did}")
    return f"HowOften(when: {when})"


@more("each", r"(.+?) (?:that (?:was |were )?|(?=put ))((?:put|left|entered|died).*) this turn")
def each_that_did(t: Text, m: re.Match[str]) -> str:
    return happened(t, m[1], m[2])


def single(what: str) -> str:
    """ "Nontoken creatures you control" as one of them."""
    word = r"\b(creature|permanent|card|artifact|land|enchantment|token|planeswalker)s\b"
    found, n = re.subn(word, r"\1", what)
    if n != 1:
        raise Refused(what)
    return found


@more(
    "value",
    r"the number of (.+?) (?:that (?:was |were )?|(?=put ))((?:put|left|entered|died).*) this turn",
)
def number_that_did(t: Text, m: re.Match[str]) -> str:
    return happened(t, single(m[1]), m[2])


@more("each", r"(.+?) you had enter(?: the battlefield)? under your control this turn")
def each_you_had_enter(t: Text, m: re.Match[str]) -> str:
    return happened(t, m[1], "entered under your control")


@more(
    "value", r"the number of (.+?) you had enter(?: the battlefield)? under your control this turn"
)
def number_you_had_enter(t: Text, m: re.Match[str]) -> str:
    return happened(t, single(m[1]), "entered under your control")


@more("each", r"time you(?:'ve)? descended this turn")
@more("value", r"the number of times you(?:'ve)? descended this turn")
def descended(t: Text, m: re.Match[str]) -> str:
    # A permanent card was put into your graveyard from anywhere. [CR 700.11]
    return "Descended(You)"


@more("each", r"((?:.+ )?token) you(?:'ve)? created this turn")
@more("value", r"the number of ((?:.+ )?token)s you(?:'ve)? created this turn")
def tokens_created(t: Text, m: re.Match[str]) -> str:
    when = Text(t.cards).event(f"you create a {m[1]}")
    return f"HowOften(when: {when})"


def attacked_this_turn(who: str) -> str:
    when = f"AttacksWith(who: You, whom: [{who}])"
    return f"Count(All([{who}, Happened(when: {when}, to: Other)]))"


@more("each", r"(opponent|player) you(?:'ve)? attacked this turn")
def attacked_by_you(t: Text, m: re.Match[str]) -> str:
    """Also in an earlier combat, or by a creature that has left."""
    return attacked_this_turn("Opponent" if m[1] == "opponent" else "Player")
