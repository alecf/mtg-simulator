"""Hidden cards that somebody may look at or play, how many cards a hand may have, and names of cards."""

from __future__ import annotations

import re

from ..parse import (
    NUM,
    OF_FACE,
    Parser,
    Refused,
    Text,
    line_rule,
    listing,
    more,
    number,
    one_of,
    rule,
)
from .library import kind_of

# ---- What is revealed all the time ----

WHO_PLAYS = {
    "Play": "You", "Players play": "Players", "Your opponents play": "Opponents",
    "Each opponent plays": "Opponents", "Each player plays": "Players",
}  # fmt: skip


@more("static", r"You may look at the top card of your library any time\.")
def look_any_time(p: Parser, m: re.Match[str]) -> list[str]:
    return ["Shows(what: Top(), to: You)"]


@more(
    "static",
    rf"({'|'.join(WHO_PLAYS)}) with (?:(the top cards? of (?:your|their) librar(?:y|ies))|(?:your|their) hands?) "
    r"revealed\.",
)
def always_revealed(p: Parser, m: re.Match[str]) -> list[str]:
    who = WHO_PLAYS[m[1]]
    if m[2]:
        return ["Shows(what: Top())" if who == "You" else f"Shows(what: Top(of: {who}))"]
    return [f"Shows(what: All([In(Hand), OwnedBy({who})]))"]


# ---- Playing cards from other zones ----

ZONES = {"the top of your library": "Library", "your graveyard": "Graveyard"}


def played(t: Text, p: str) -> list[str]:
    """Which cards: "lands", "creature spells", "lands and cast spells"."""
    if p in ("lands and cast spells", "cards"):
        return []
    if p == "lands":
        return ["Type(Land)"]
    if m := re.fullmatch(r"lands and cast (.+)", p):
        return [one_of(["Type(Land)", f"AllOf({listing(spells(t, m[1]))})"])]
    return spells(t, p)


def spells(t: Text, p: str) -> list[str]:
    """What a card has to be like that is cast as one of these."""
    p = re.sub(r"^(?:an?|one) ", "", p)
    m = re.fullmatch(r"(?:(.+) )?spells?( with [^.]+)?", p)
    if not m:
        raise Refused(f"which spells: {p!r}")
    return [*kind_of(t, f"{m[1] + ' ' if m[1] else ''}card{m[2] or ''}"), "Not(Type(Land))"]


@more(
    "static",
    rf"(Once during each of your turns, |Once each turn, |During your turn, )?[Yy]ou may (play|cast) ([^.]+?) from "
    rf"({'|'.join(ZONES)})\.",
)
def play_from(p: Parser, m: re.Match[str]) -> list[str]:
    said, kind = m[1] or "", m[3]
    if said.startswith("Once each"):
        raise Refused(m[0])  # The engine counts only your own turns.
    single = re.match(r"(?:an?|one) ", kind)
    if bool(single) != said.startswith("Once"):
        raise Refused(m[0])
    if m[2] == "play" and single:
        kind = {"a land": "lands", "a card": "cards"}.get(kind, "")
    if (m[2] == "play") != kind.startswith(("lands", "cards")):
        raise Refused(m[0])
    once = ", once: true" if said.startswith("Once") else ""
    found = (
        f"MayPlayFrom(from: {ZONES[m[4]]}, what: {listing(played(Text(p, it='This'), kind))}{once})"
    )
    if said.startswith("During"):
        return [f"Static(what: [This], only_if: TurnOf(You), does: [Gain([{found}])])"]
    return [found]


# ---- Steps that are skipped, and how many cards a hand may have ----


@more(
    "static",
    r"(Skip your|Players skip their|Your opponents skip their) (untap|upkeep|draw) steps?\.",
)
def skips_step(p: Parser, m: re.Match[str]) -> list[str]:
    who = {"Skip": "You", "Players": "Players", "Your": "Opponents"}[m[1].split(" ")[0]]
    return [f"Replace(would: Step(step: {m[2].title()}, whose: {who}), does: [Do([])])"]


WHOSE_HAND = {
    "Your": "You", "Each opponent's": "Opponents", "Each player's": "Players",
    "Your opponents'": "Opponents",
}  # fmt: skip


@more(
    "static",
    rf"({'|'.join(WHOSE_HAND)}) maximum hand size is (?:(increased|reduced) by )?([^.]+)\.",
)
def hand_size(p: Parser, m: re.Match[str]) -> list[str]:
    t = Text(p, it="This")
    if re.fullmatch(NUM, m[3]):
        n = number(m[3])
    elif m[3].startswith("equal to "):
        n = t.value(m[3].removeprefix("equal to "))
    else:
        raise Refused(m[0])
    if m[2] == "reduced":
        n = re.sub(r"^N\((\d+)\)$", r"N(-\1)", n) if n.startswith("N(") else f"Times(-1, {n})"
    to = f"Change({n})" if m[2] else f"Is({n})"
    return [f"HandSize(who: {WHOSE_HAND[m[1]]}, to: {to})"]


@more(
    "static",
    r"(Players|Each player|Your opponents|Each opponent) ha(?:ve|s) no maximum hand size\.",
)
def no_hand_size(p: Parser, m: re.Match[str]) -> list[str]:
    who = "Opponents" if "opponent" in m[1] else "Players"
    return [f"HandSize(who: {who}, to: Unlimited)"]


@rule(r"you have no maximum hand size for the rest of the game")
def no_hand_size_from_now(t: Text, m: re.Match[str]) -> list[str]:
    return ["Rules(rules: [HandSize(who: You, to: Unlimited)], until: Forever)"]


# ---- In the opening hand ----


@line_rule(
    r"If (?:this card|~) is in your opening hand, you may begin the game with (?:it|~) on the battlefield\."
)
def begins_there(p: Parser, m: re.Match[str]) -> list[str]:
    # [CR 103.6]
    return ["OpeningHand(effects: [Move(what: This, to: Battlefield)])"]


# ---- Names ----

NAME = (
    r"(nonland |creature |nonbasic land |artifact |noncreature, nonland |nonartifact, nonland |land |"
    r"instant or sorcery )?card name( other than a basic land card name)?"
)


def names_like(t: Text, kind: str | None, not_basic: str | None) -> str:
    f = kind_of(t, f"{kind}card") if kind else []
    if not_basic:
        # Only the names of basic lands belong to basic land cards.
        f = [*f, "Not(AllOf([Supertype(Basic), Type(Land)]))"]
    return f"CardNames({listing(f)})"


@line_rule(rf"As ~ enters, choose an? {NAME}\.")
def name_as_it_enters(p: Parser, m: re.Match[str]) -> list[str]:
    said = names_like(Text(p), m[1], m[2])
    return [
        f'Replace(would: Enter(), does: [First([ChooseWord(from: {said}, slot: "name"), Link("name")])])'
    ]


@rule(rf"(?:(you|target player|target opponent|that player) )?chooses? an? {NAME}")
def choose_name(t: Text, m: re.Match[str]) -> list[str]:
    who = t.player(m[1]) if m[1] else "You"
    by = "" if who == "You" else f"who: {who}, "
    return [f'ChooseWord({by}from: {names_like(t, m[2], m[3])}, slot: "name")']


def named_somewhere(p: Parser) -> None:
    if not re.search(r"card name|choose the name of|Hidden agenda", p.about):
        raise Refused("which name")


@more(
    "static",
    r"(Spells|Creature spells|Your opponents|Players) (?:with the chosen name can't be cast|can't cast spells with the chosen name)\.",
)
def cant_cast_named(p: Parser, m: re.Match[str]) -> list[str]:
    named_somewhere(p)
    if m[1] == "Creature spells" or (m[1] == "Spells") != ("can't be cast" in m[0]):
        raise Refused(m[0])
    by = "cast_by: Opponents, " if m[1] == "Your opponents" else ""
    return [f'Cant(what: Use(Spells({by}what: [Chosen("name")])))']


@more(
    "static",
    r"Activated abilities of (sources|artifacts|creatures|permanents) with the chosen name can't be activated( unless they're mana abilities)?\.",
)
def cant_activate_named(p: Parser, m: re.Match[str]) -> list[str]:
    named_somewhere(p)
    # The abilities of cards in every zone, if it says "sources".
    what = ['Chosen("name")'] if m[1] == "sources" else [*Text(p).filters(m[1]), 'Chosen("name")']
    mana = ", mana: false" if m[2] else ""
    return [f"Cant(what: Use(Abilities(of: {listing(what)}{mana})))"]


def link_name(p: Parser, abilities: list[str]) -> list[str]:
    """A name chosen by one ability, for the others. [CR 607.2d]"""
    choosing = re.compile(r'(ChooseWord\([^\n]*?slot: "name"\))(?!, Link)')
    if not any('Chosen("name")' in x and "ChooseWord(" not in x for x in abilities):
        return abilities
    return [choosing.sub(r'\1, Link("name")', x) for x in abilities]


OF_FACE.append(link_name)
