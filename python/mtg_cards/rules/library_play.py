"""Permission to play cards that were exiled, revealed, or found, and what is known of such cards."""

from __future__ import annotations

import re
from dataclasses import replace

from ..parse import NUM, Refused, Text, listing, more, rule
from .library import (
    FROM_HAND,
    KEPT,
    Cards,
    compared,
    free_plays,
    kind_of,
    known,
    perhaps_taken,
    remember,
    seen,
)

HOW_LONG = {
    "this turn": "", "until end of turn": "", "until your next turn": ", until: NextTurn(You)",
    "until the end of your next turn": ", until: EndOfNextTurn(You)",
    "until your next end step": ", until: NextStepOf(End, You)",
    "for as long as they remain exiled": ", until: Forever",
    "for as long as it remains exiled": ", until: Forever",
    "for as long as that card remains exiled": ", until: Forever",
    "for as long as those cards remain exiled": ", until: Forever",
}  # fmt: skip
LONG = "|".join(HOW_LONG)
THESE = r"it|them|that card|those cards|the exiled cards?|cards exiled this way|the cards exiled this way"
#: "And you may spend mana as though it were mana of any color to cast it".
MANA = (
    r"(?:(?:,? and |\. )(?:you may spend mana as though it were mana of any (color|type)|"
    r"(?:if you (?:cast a spell|do|cast it) this way, )?mana of any (type) can be spent|"
    r"if you cast a spell this way, you may spend mana as though it were mana of any (color|type)) "
    r"to cast (?:it|them|that spell|those spells|spells this way|that card|those cards))?"
)
FREE = r"( without paying (?:its|their) mana costs?)?"


def exiled(t: Text, p: str) -> Cards:
    s = seen(t)
    if re.match(r"(?:the )?cards exiled this way", p) and s.pile and s.pile.how != "exiled":
        # Something else was done since: "exile your hand, then draw that many cards".
        cards = next((c for c in reversed(s.earlier) if c.how == "exiled" and c.many), None)
    else:
        cards = known(t, re.sub(r"^(?:the )?cards exiled this way", "those cards", p))
    if not cards or cards.zone != "Exile" and cards.how != "milled":
        raise Refused(f"what may be played: {p!r}")
    return cards


def may_play(
    t: Text, cards: Cards, lands: bool, until: str, mana: str | None, free: bool, like: list[str]
) -> list[str]:
    f = [*like, *([] if lands else ["Not(Type(Land))"])]
    what = f"Those({cards.ref}, {listing(f)})" if f else cards.ref
    if free and lands:
        rules = free_plays(cards.ref, like)
    else:
        rules = [f"MayPlay(what: {what}{', paying: Some([])' if free else ''})"]
    if mana:
        colors = ", colors_only: true" if mana == "color" else ""
        rules.append(
            f"AnyMana(of: Some(Spells(cast_by: Some(You), what: [Among(Now({cards.ref}))])){colors})"
        )
    remember(t)
    return [f"Rules(rules: {listing(rules)}{HOW_LONG[until]})"]


@rule(rf"you may (play|cast) ({THESE}) ({LONG}){FREE}{MANA}")
@rule(rf"({LONG}), you may (play|cast) ({THESE}){FREE}{MANA}")
@rule(rf"you may look at and (play|cast) ({THESE}) ({LONG}){FREE}{MANA}")
def play_for_a_time(t: Text, m: re.Match[str]) -> list[str]:
    if m[1] in ("play", "cast"):
        verb, which, until = m[1], m[2], m[3]
    else:
        until, verb, which = m[1].lower(), m[2], m[3]
    if until not in HOW_LONG:
        raise Refused(m[0])
    cards = exiled(t, which)
    out = may_play(t, cards, verb == "play", until, m[5] or m[6] or m[7], bool(m[4]), [])
    if "look at" in m[0]:
        out[0] = out[0].replace("rules: [", f"rules: [Shows(what: {cards.ref}, to: You), ", 1)
    return out


@rule(
    rf"you may (play lands and cast spells|cast spells|play cards|cast (.+?) spells) from among (?:{THESE}|those exiled cards) ({LONG})(){MANA}"
)
@rule(
    rf"({LONG}), you may (?:play lands and cast spells|cast spells|play cards|cast (.+?) spells) from among (?:{THESE}|those exiled cards)()(){MANA}"
)
def play_among(t: Text, m: re.Match[str]) -> list[str]:
    until = (m[3] or m[1]).lower()
    cards = exiled(t, "those cards")
    like = kind_of(t, m[2] + " cards") if m[2] else []
    lands = "play" in m[0]
    return may_play(t, cards, lands, until, m[5] or m[6] or m[7], False, like)


@rule(
    r"you may look at (it|them|that card|those cards|the exiled cards?) for as long as (?:it remains|they remain) exiled"
)
def look_while_exiled(t: Text, m: re.Match[str]) -> list[str]:
    cards = exiled(t, m[1])
    remember(t)
    return [f"Rules(rules: [Shows(what: {cards.ref}, to: You)], until: Forever)"]


@rule(
    r"you may (cast|play) (it|that card|the exiled card|the revealed card|the discarded card)(?:( without paying its mana cost)"
    r"(?: if (?:that spell's|the spell's|it's a spell with|the resulting spell's) mana value (?:is )?([^.]+))?)?"
)
def cast_now(t: Text, m: re.Match[str]) -> list[str]:
    cards = known(t, m[2])
    if not cards or cards.many or not cards.zone or cards.zone == "Battlefield":
        raise Refused(m[0])
    if m[4] and m[1] == "play":
        raise Refused(m[0])
    play = ", play: true" if m[1] == "play" else ""
    # Not the card's mana value: it may be cast as something else.
    only = f", only: [{compared(t, 'mana value', m[4])}]" if m[4] else ""
    perhaps_taken(t, cards)
    remember(t, chosen=False)
    t.notes["cast"] = f"{cards.ref}|{cards.zone}"
    return [f"{'CastFree' if m[3] else 'CastPaying'}(what: {cards.ref}{play}{only})"]


@more(
    "condition",
    r"you (?:don't|didn't)(?: cast (?:it|that card|the card|that spell)(?: this way)?)?",
)
def not_cast(t: Text, m: re.Match[str]) -> str:
    """Right after a card that you may have cast: it is where it was, if there was one."""
    ref, _, zone = t.notes.get("cast", "").partition("|")
    s = seen(t)
    if not ref or not s.one or s.one.ref != ref or s.one.zone != zone:
        raise Refused(m[0])
    # `Is` would ask what it was like before it was cast.
    return f"AnyOf([Not(Is({ref}, [])), Exists([In({zone}), Among({ref})])])"


# ---- What is known of them ----


@more("value", r"(?:the )?(it|that card|that spell|the \w+ card)'s (mana value|power|toughness)")
def stat_of(t: Text, m: re.Match[str]) -> str:
    cards = known(t, m[1])
    stat = {"mana value": "ManaValue", "power": "Power", "toughness": "Toughness"}[m[2]]
    if m[1] == "that spell" and t.when.startswith("Casts(") and not t.targets:
        return f"{stat}(Triggering)"
    if not cards:
        raise Refused(m[0])
    if m[1] == "it" and cards.was:
        # The creature that it was, and not the card that it is now. [CR 608.2h]
        cards = replace(cards, ref=cards.was)
    return f"{stat}({cards.ref})"


@more("value", r"its (mana value|power|toughness)")
def its_stat(t: Text, m: re.Match[str]) -> str:
    cards = known(t, "it")
    if not cards:
        raise Refused(m[0])
    if cards.was:
        cards = replace(cards, ref=cards.was)
    return f"{ {'mana value': 'ManaValue', 'power': 'Power', 'toughness': 'Toughness'}[m[1]] }({cards.ref})"


DID = r"(milled|discarded|exiled|revealed|drawn)"


def done_to(t: Text, p: str, how: str, yours: bool = False) -> str:
    """Those of the cards "milled this way" that are like that, perhaps only yours."""
    s = seen(t)
    pile = s.pile
    if not pile or pile.how != how:
        pile = next((c for c in reversed(s.earlier) if c.how == how), None)
    if not pile:
        raise Refused(f"cards {how} this way")
    f = [*kind_of(t, p), *(["OwnedBy(You)"] if yours else [])]
    those = s.did if s.did and s.pile is s.one else pile.ref
    return f"Those({those}, {listing(f)})" if f else those


@more("value", rf"the number of (.*?cards) {DID} this way")
@more("each", rf"(.*?card(?: of the chosen \w+)?) {DID} this way")
def how_many_so(t: Text, m: re.Match[str]) -> str:
    return f"Count({done_to(t, m[1], m[2])})"


@more("each", r"card exiled from (?:their|that player's) hand this way")
def from_their_hand(t: Text, m: re.Match[str]) -> str:
    s = seen(t)
    if not s.pile or s.pile.how != "exiled" or not s.pile.many:
        raise Refused(m[0])
    return f"Count({FROM_HAND})"


@rule(r"choose (target [^.]*cards? [^.]+)")
def choose_target(t: Text, m: re.Match[str]) -> list[str]:
    """Only a target, for what the next sentences do."""
    t.target(m[1])
    return []


@more("condition", rf"(an?|{NUM} or more|no) (.*?cards?) (?:is|are|was|were) {DID} this way")
@more("condition", rf"you {DID} (an?|{NUM} or more|no) (.*?cards?) this way")
def were_there(t: Text, m: re.Match[str]) -> str:
    you = m[0].startswith("you ")
    n, p, how = (m[2], m[3], m[1]) if you else (m[1], m[2], m[3])
    # Others may have discarded, too. What you exile may be anyone's.
    those = done_to(t, p, how, yours=you and how in ("discarded", "drawn", "milled"))
    if n in ("a", "an", "no"):
        found = f"Is({those}, [])"
        return f"Not({found})" if n == "no" else found
    cmp, value = t.how_many(n)
    return f"Compare(Count({those}), {cmp}, {value})"


@more("condition", r"you (do|don't|did|didn't)")
def did_choose(t: Text, m: re.Match[str]) -> str:
    """After a card that may have been chosen."""
    s = seen(t)
    if not s.one or not s.chosen or not s.fresh:
        raise Refused(m[0])
    found = f"Is({s.did or s.one.ref}, [])"
    if s.one.zone == "Hand" and s.kept and s.pile and s.one.ref == s.pile.ref:
        # It was known before it was asked for: "you may reveal that card and put it into your hand".
        found = f"Is({KEPT}, [])"
    if s.one.zone == "Battlefield":
        # An Aura that can't enchant what it would be attached to stays where it is. [CR 303.4i]
        found = f"Exists([Among(Now({s.one.ref}))])"
    return f"Not({found})" if "n't" in m[1] else found
