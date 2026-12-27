"""Replacement effects: "if [this] would happen, [that] instead". [CR 614.1a]

`EVENTS` says what would happen, and `outcome` what does. Damage is in `combat_prevent.py`, and how
things enter in `statics_entering.py`.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass

from mtg_cards.parse import (
    COLORS,
    COUNTERS,
    NUM,
    NUMBERS,
    Parser,
    Refused,
    Text,
    line_rule,
    listing,
    more,
    number,
)

from .statics import clause
from .statics_spells import WHO, player


@dataclass
class Event:
    """What would happen."""

    would: str
    #: What it happens to, if that is an object: "it", and the words for it.
    it: str | None = None
    #: The player it is about: "that player".
    who: str | None = None
    #: What there is so much of: life, cards, tokens, or counters.
    much: str = ""
    #: It works wherever the card is.
    anywhere: bool = False


EVENTS: list[tuple[re.Pattern[str], Callable[[Parser, re.Match[str]], Event]]] = []


def event(pattern: str) -> Callable[..., Callable[[Parser, re.Match[str]], Event]]:
    def add(f: Callable[[Parser, re.Match[str]], Event]) -> Callable[..., Event]:
        EVENTS.append((re.compile(pattern), f))
        return f

    return add


# ---- About players ----


@event(rf"({WHO}) would (gain|lose) life")
def life(p: Parser, m: re.Match[str]) -> Event:
    who = player(p, m[1]) or "Players"
    return Event(f"{m[2].title()}Life(who: {who})", who=who, much="life")


@event(
    rf"({WHO}) would draw a card( except the first one (?:they|you) draw in each of (?:their|your) draw steps)?"
)
def draw(p: Parser, m: re.Match[str]) -> Event:
    who = player(p, m[1]) or "Players"
    return Event(f"Draw(who: {who}{', but_first: true' if m[2] else ''})", who=who)


@event(rf"({WHO}) would draw (one|two) or more cards")
def draws(p: Parser, m: re.Match[str]) -> Event:
    who = player(p, m[1]) or "Players"
    return Event(f"DrawCards(who: {who}, at_least: {NUMBERS[m[2]]})", who=who, much="cards")


@event(rf"({WHO}) would (lose the game|flip a coin|search a library)")
def once(p: Parser, m: re.Match[str]) -> Event:
    who = player(p, m[1]) or "Players"
    name = {"lose the game": "LoseGame", "flip a coin": "FlipCoin", "search a library": "Search"}
    return Event(f"{name[m[2]]}(who: {who})", who=who)


@event(rf"({WHO}) would (mill one or more cards|roll one or more dice)")
def several(p: Parser, m: re.Match[str]) -> Event:
    who = player(p, m[1]) or "Players"
    name, much = ("Mill", "cards") if "mill" in m[2] else ("RollDice", "")
    return Event(f"{name}(who: {who})", who=who, much=much)


@event(rf"({WHO}) would begin (?:your|their) (draw|upkeep|untap) step")
def step(p: Parser, m: re.Match[str]) -> Event:
    who = player(p, m[1]) or "Players"
    return Event(f"Step(step: {m[2].title()}, whose: {who})", who=who)


ACTS = {
    "scry a number of cards": ("Scry", "cards"), "proliferate": ("Proliferate", ""),
}  # fmt: skip


@event(rf"({WHO}) would ({'|'.join(ACTS)})")
def acts(p: Parser, m: re.Match[str]) -> Event:
    who = player(p, m[1]) or "Players"
    act, much = ACTS[m[2]]
    return Event(f"Act(act: {act}, who: {who})", who=who, much=much)


@event(r"(an? .+?) would (explore|connive)")
def creature_acts(p: Parser, m: re.Match[str]) -> Event:
    what = Text(p).filters(m[1].partition(" ")[2])
    return Event(f"Act(act: {m[2].title()}, what: {listing(what)})", it="Triggering")


# ---- Tokens and counters ----

KINDS = {"": "", "creature ": "Creature", "artifact ": "Artifact"}


@event(
    r"one or more (creature |artifact |)tokens would be created( under your control)?|"
    r"(?:you|an effect) would create one or more (creature |artifact |)tokens( under your control)?"
)
def tokens(p: Parser, m: re.Match[str]) -> Event:
    who = "You" if m[2] or m[4] or m[0].startswith("you ") else "Players"
    if who == "Players" and "effect" in m[0]:
        raise Refused(m[0])
    kind = KINDS[m[1] or m[3] or ""]
    return Event(f"CreateTokens(who: {who}{f', types: [{kind}]' if kind else ''})", much="tokens")


KIND = rf"(?:({COUNTERS}) )?"


@event(
    rf"(one or more {KIND}counters would be put|an effect would put one or more {KIND}counters) on (.+)"
)
def counters(p: Parser, m: re.Match[str]) -> Event:
    t = Text(p)
    what = {"~": ["This"], "enchanted creature": ["Among(Host(This))"]}.get(m[4])
    if not what:
        if not (n := re.fullmatch(r"an? (.+)|(another .+)", m[4])):
            raise Refused(m[0])
        what = t.filters(n[1] or n[2])
    kind = m[2] or m[3]
    parts = [f"on: {listing(what)}"]
    if kind:
        parts.append(f'kind: "{kind}"')
    if m[1].startswith("an effect"):
        parts.append("by_effect: true")
    much = "these counters" if kind else "all counters"
    return Event(f"PutCounters({', '.join(parts)})", it="Triggering", much=much)


# ---- About objects ----


def moved(p: Parser, phrase: str) -> tuple[list[str], str]:
    """What moves, and the words for it."""
    if phrase == "~":
        return ["This"], "~"
    if re.fullmatch(r"(?:enchanted|equipped) creature", phrase):
        return ["Among(Host(This))"], "it"
    if m := re.fullmatch(r"an? (.+)|(another .+)", phrase):
        return Text(p).filters(m[1] or m[2]), "it"
    raise Refused(f"what moves: {phrase!r}")


@event(r"(.+) would (?:die|be put into a graveyard from the battlefield)")
def dies(p: Parser, m: re.Match[str]) -> Event:
    what, _ = moved(p, m[1])
    if any("In(" in w for w in what):
        raise Refused(m[0])
    return Event(f"Move(what: {listing(what)}, from: Battlefield, to: Graveyard)", it="Triggering")


@event(r"(.+) would be put into (a|your|an opponent's) graveyard(?: from (anywhere))?")
def to_graveyard(p: Parser, m: re.Match[str]) -> Event:
    whose = {"a": [], "your": ["OwnedBy(You)"], "an opponent's": ["OwnedBy(Opponents)"]}[m[2]]
    if m[1] == "~":
        if m[2] != "a":
            raise Refused(m[0])
        # Without "from anywhere" a permanent speaks of the battlefield. [CR 113.6]
        where = "" if m[3] else "from: Battlefield, "
        return Event(
            f"Move(what: [This], {where}to: Graveyard)", it="Triggering", anywhere=bool(m[3])
        )
    if not m[3]:
        raise Refused(m[0])
    if m[1] == "a card or token":
        what = whose
    elif n := re.fullmatch(r"(?:an? )(?:(.+) )?card", m[1]):
        what = [*(Text(p).noun(n[1], card=True) if n[1] else []), "Not(Token)", *whose]
    else:
        raise Refused(m[0])
    given = f"what: {listing(what)}, " if what else ""
    return Event(f"Move({given}to: Graveyard)", it="Triggering")


@event(r"(.+) would leave the battlefield")
def leaves(p: Parser, m: re.Match[str]) -> Event:
    what, _ = moved(p, m[1])
    return Event(f"Move(what: {listing(what)}, from: Battlefield)", it="Triggering")


@event(r"(.+) would be destroyed")
def destroyed(p: Parser, m: re.Match[str]) -> Event:
    what, _ = moved(p, m[1])
    return Event(f"Destroy(what: {listing(what)})", it="Triggering")


# ---- What happens instead ----

IT = r"(?:it|that (?:card|creature|permanent)|~)"
LIBRARY = r"(?:its|their) owner's library"
TO = [
    (rf"exile {IT}", "To(zone: Exile)"),
    (rf"return {IT} to its owner's hand", "To(zone: Hand)"),
    (rf"(?:reveal {IT} and )?shuffle {IT} into {LIBRARY}", None),
    (rf"put {IT} on top of {LIBRARY}", "To(zone: Library)"),
    (rf"put {IT} on the bottom of {LIBRARY}", "To(zone: Library, bottom: true)"),
]

FACTORS = {"twice": 2, "three times": 3}


def goes(e: Event, said: str) -> str | None:
    """Where it goes instead, in the words for that."""
    if e.it is None or not e.would.startswith("Move("):
        return None
    for pattern, does in TO:
        if re.fullmatch(pattern, said):
            reveal = "reveal: true, " if said.startswith("reveal") else ""
            return does or f"To(zone: Library, {reveal}shuffle: true)"
    return None


def amount(e: Event, said: str) -> str | None:
    """ "You gain twice that much life", "that many plus one +1/+1 counters are put on it"."""
    they = r"(?:they|you|that player|that opponent)"
    on = r"(?:it|that (?:creature|permanent|artifact|land|player))"
    forms = {
        "life": [rf"{they} (?:gains?|loses?) (.+?) life(.*)"],
        "cards": [rf"{they} (?:draws?|mills?) (.+?) cards(.*)"],
        "tokens": [
            r"(.+?) of those tokens are created()",
            r"it creates (.+?) of those tokens()",
            r"create (.+?) of those tokens()",
        ],
        "these counters": [
            rf"(that many (?:plus|minus) {NUM}) (?:{COUNTERS}) counters are put on {on}()",
            rf"(twice that many|three times that many) (?:{COUNTERS}) counters are put on {on}()",
            rf"(that many) (?:{COUNTERS}) counters (minus {NUM}) are put on {on}",
            rf"it puts (twice that many) of those counters on {on}()",
        ],
        "all counters": [
            rf"(twice that many) of each of those kinds of counters are put on {on}()",
            rf"(that many plus one) of each of those kinds of counters are put on {on}()",
            rf"it puts (twice that many) of (?:those|each of those kinds of) counters on {on}()",
        ],
    }  # fmt: skip
    for pattern in forms.get(e.much, ()):
        if not (m := re.fullmatch(pattern, said)):
            continue
        text = f"{m[1]} {m[2].strip()}".strip()
        if n := re.fullmatch(r"(twice|three times) that (?:much|many)", text):
            return f"Amount(Times({FACTORS[n[1]]}, TriggeringAmount))"
        if n := re.fullmatch(rf"that (?:much|many) (plus|minus) ({NUM})", text):
            by = number(n[2])
            if not re.fullmatch(r"N\(\d+\)", by):
                return None
            by = by if n[1] == "plus" else by.replace("(", "(-")
            return f"Amount(Sum([TriggeringAmount, {by}]))"
    return None


#: What else can happen instead, as other modules read it.
WAYS: list[Callable[[Parser, Event, str], str | None]] = []


def outcome(p: Parser, e: Event, said: str) -> tuple[bool, list[str]]:
    """Whether they may, and what happens then."""
    first, stop, rest = said.partition(". ")
    rest = rest if not stop or rest.endswith((".", '"')) else f"{rest}."
    if first.count("instead") != 1:
        raise Refused(f"instead of what: {said!r}")
    may = first.startswith("you may ")
    if may:
        first = first.removeprefix("you may ")
    first = re.sub(
        r"^instead |,? instead$| instead(?= of putting it anywhere else$)|(?<=^you )instead ",
        "",
        first,
    )
    first = first.removesuffix(" of putting it anywhere else")
    if "instead" in first or first.startswith("you may "):
        raise Refused(f"instead of what: {said!r}")
    fixed = {
        "skip that draw": "Do([])", "you skip that draw": "Do([])", "that player skips that draw": "Do([])",
        "skip that step": "Do([])", "that player skips that turn": "Do([])", "skip that turn": "Do([])",
        "roll that many dice plus one and ignore the lowest roll": "ExtraDie",
        "flip two coins and ignore one": "TwoCoins", "regenerate it": "Regenerate",
    }  # fmt: skip
    does = fixed.get(first) or goes(e, first) or amount(e, first)
    does = does or next((found for way in WAYS if (found := way(p, e, first))), None)
    if does and not stop:
        return may, [does]
    t = Text(p, it=e.it, that_player="TriggeringPlayer" if e.who and e.who != "You" else None)
    t.much = "TriggeringAmount" if e.much else None
    if does:
        if n := re.fullmatch(r"When you do, (.+)", rest):
            if re.search(r"\b(?:it|its|that|they|them|this way)\b", n[1]):
                raise Refused(f"what it is about: {rest!r}")
            return may, [does, f"Also([Reflexive(body: {Text(p).body(n[1])})])"]
        raise Refused(f"and then: {rest!r}")
    if e.would.startswith("Move(") and (n := re.fullmatch(rf"(exile {IT}) and (.+)", first)):
        # The rest is about what it was.
        also = t.effects(n[2][:1].upper() + n[2][1:] + "." + (f" {rest}" if stop else ""))
        return may, ["To(zone: Exile)", f"Also({listing(also)})"]
    if e.it:
        t.moved = False
    if re.search(rf"\b{IT}\b", first) and e.would.startswith("Move("):
        raise Refused(f"what becomes of it: {first!r}")
    done = t.effects(first[:1].upper() + first[1:] + "." + (f" {rest}" if stop else ""))
    if t.targets:
        raise Refused(f"a target of something that isn't announced: {said!r}")
    return may, [f"Do({listing(done)})"]


def replaced(p: Parser, said: str, while_: str | None, instead: str) -> list[str]:
    for pattern, f in EVENTS:
        if not (m := pattern.fullmatch(said)):
            continue
        e = f(p, m)
        only = ""
        if while_:
            only = f", only_if: {state(p, while_)}"
        may, does = outcome(p, e, instead)
        only += ", may: true" if may else ""
        only += ", anywhere: true" if e.anywhere else ""
        return [f"Replace(would: {e.would}{only}, does: {listing(does)})"]
    raise Refused(f"event {said!r}")


def state(p: Parser, text: str) -> str:
    if text == "your library has no cards in it":
        return "Compare(CardsIn(Library, You), Eq, N(0))"
    return Text(p, it="This").condition(text)


@more("condition", r"your library has no cards in it")
def empty_library(t: Text, m: re.Match[str]) -> str:
    return "Compare(CardsIn(Library, You), Eq, N(0))"


@clause(r"if (.+? would .+?)(?: while ([^,]+))?, (.*\binstead\b.*)")
def if_would(p: Parser, m: re.Match[str]) -> list[str]:
    said = m[0].removeprefix("if ")
    failed = Refused(m[0])
    # Where the event ends isn't marked: it can have commas of its own.
    for comma in re.finditer(", ", said):
        head, rest = said[: comma.start()], said[comma.end() :]
        if " would " not in head:
            continue
        what, _, when = head.partition(" while ")
        try:
            return replaced(p, what, when or None, rest)
        except Refused as e:
            failed = e
    raise failed


@clause(r"if ~ would be destroyed, regenerate it")
def regenerates(p: Parser, m: re.Match[str]) -> list[str]:
    return ["Replace(would: Destroy(what: [This]), does: [Regenerate])"]


# ---- Mana ----

COLOR = "|".join(COLORS)


@clause(
    r"if (?:(you) tap an? (.+?) for mana|an? (.+?) is tapped for (mana|two or more mana)), it produces (.+?) instead"
    r"( of any other type(?: and amount)?)?"
)
def other_mana(p: Parser, m: re.Match[str]) -> list[str]:
    what = Text(p).filters(m[2] or m[3])
    parts = [] if what == ["In(Battlefield)"] or m[2] == "permanent" else [f"from: {listing(what)}"]
    if m[1]:
        parts.append("who: You")
    if m[4] == "two or more mana":
        parts.append("at_least: 2")
    if n := re.fullmatch(r"(twice|three times) as much of that mana", m[5]):
        if m[6]:
            raise Refused(m[0])
        does = f"ManaTimes({FACTORS[n[1]]})"
    elif n := re.fullmatch(r"\{([WUBRGC])\}|(colorless) mana", m[5]):
        kind = {"W": "White", "U": "Blue", "B": "Black", "R": "Red", "G": "Green"}.get(
            n[1] or "", "Colorless"
        )
        if not m[6]:
            raise Refused(m[0])
        count = ", count: N(1)" if m[6].endswith("amount") else ""
        does = f"ManaOf(of: These([{kind}]){count})"
    else:
        raise Refused(m[0])
    return [f"Replace(would: Mana({', '.join(parts)}), does: [{does}])"]


# ---- Triggering again ----

GERUNDS = {
    "dying": "dies", "entering": "enters", "attacking": "attacks", "leaving": "leaves",
    "casting": "cast", "drawing": "draw", "becoming": "becomes", "being": "is", "gaining": "gain",
    "sacrificing": "sacrifice", "discarding": "discard", "blocking": "blocks", "copying": "copy",
}  # fmt: skip


@clause(
    r"if (?:(.+?) causes a|a) triggered ability of (.+?)( to trigger| triggers), (?:that ability|it) triggers an additional time"
)
def triggers_again(p: Parser, m: re.Match[str]) -> list[str]:
    if bool(m[1]) != (m[3] == " to trigger"):
        raise Refused(m[0])
    phrase = re.sub(r"^an? ", "", m[2])
    if phrase == "~":
        of = ["This"]
    elif re.fullmatch(r"(?:enchanted|equipped) creature", phrase):
        of = ["Among(Host(This))"]
    else:
        of = Text(p).filters(phrase)
    if not m[1]:
        return [f"TriggersAgain(of: {listing(of)})"]
    said = re.sub(r"^your ", "you ", m[1])
    words_ = re.findall(rf"\b(?:{'|'.join(GERUNDS)})\b", said)
    if not words_:
        raise Refused(f"cause {m[1]!r}")
    for w in words_:
        said = said.replace(w, GERUNDS[w], 1)
    t = Text(p)
    when = t.event(said)
    if t.provided or t.per_turn or t.works_in:
        raise Refused(f"cause {m[1]!r}")
    return [f"TriggersAgain(when: {when}, of: {listing(of)})"]


# ---- Flash, for a price ----


@line_rule(
    r"You may cast this (?:spell|card) as though it had flash\. If you cast it any time a sorcery couldn't have been cast, "
    r"the controller of the permanent it becomes sacrifices it at the beginning of the next cleanup step\."
)
def cast_in_haste(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 603.7g]"""
    return [
        "AsThoughFlash(of: This)",
        "Replace(would: Enter(what: [This]), only_if: CastAtOwnTime, does: [Also([Delayed(ability: ("
        "when: Step(step: Cleanup, whose: Players), "
        "body: (effects: [Sacrifice(who: Controller(This), what: [This])])))])])",
    ]
