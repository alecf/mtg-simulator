"""Targets that have something in common or keep within a total, abilities from one kind of source,
what untaps in the turns of others, and numbers of mana symbols and of creatures of one type.
"""

from __future__ import annotations

import re

from ..parse import (
    COLORS,
    COUNTERS,
    NUM,
    Parser,
    Refused,
    Text,
    listing,
    more,
    one_of,
    rule,
)
from .combat_counter import on_stack
from .effects_counters import kind_of
from .effects_values import ONES, STATS, one

# ---- Targets chosen together ----

#: What a choice of several has to keep to. Each has to be so of any fewer of them, too, because
#: they are chosen one after the other: "with total power 4 or greater" can't be here.
TOGETHER = {
    r"with different names": "DifferentNames",
    r"with different powers": "Different(Power)",
    r"with different mana values": "Different(ManaValue)",
    r"(?:that are )?controlled by different (?:players|opponents)": "DifferentPlayers",
    r"(?:that are )?controlled by the same (?:player|opponent)": "SamePlayer",
    r"that share a creature type": "ShareCreatureType",
    r"that share a card type": "ShareCardType",
    r"that share a color": "ShareColor",
}
TOTAL = r"with total (power|toughness|mana value) (\d+|X) or less"


@more("target", rf"(.*\btargets? .+?) ({'|'.join(TOGETHER)}|{TOTAL})(?P<rest> .+)?")
def targets_together(t: Text, m: re.Match[str]) -> str:
    if not re.match(rf"(?:any number of|up to|{NUM}) ", m[1]) or m[1].startswith("up to one "):
        raise Refused(m[0])
    if re.search(rf"\btargets? [^.]* and {re.escape(m[0])}", t.cards.about):
        raise Refused(f"which of the targets: {m[2]!r}")
    theirs = "opponents" in m[2] or "opponent" in m[2]
    if m[3]:
        n = t.x() if m[4] == "X" else f"N({m[4]})"
        how = f"Total({STATS[m[3]]}, Le, {n})"
    else:
        how = next(v for k, v in TOGETHER.items() if re.fullmatch(k, m[2]))
    found = t.target(m[1] + (m["rest"] or ""))
    if "together:" in t.targets[-1] or "max: " not in t.targets[-1]:
        raise Refused(m[0])
    said = t.targets[-1]
    if theirs:
        said = said.replace("(what: [", "(what: [ControlledBy(Opponents), ", 1)
    t.targets[-1] = f"{said[:-1]}, together: [{how}])"
    return found


SHARE = r"(?:(doesn't|don't) )?shares? a (color|(?:card|permanent|creature) type) with"
WITH = {
    "color": "SharesColor", "card type": "SharesCardType", "permanent type": "SharesPermanentType",
    "creature type": "SharesCreatureType",
}  # fmt: skip
KIN = (
    rf"{ONES}|the (?:sacrificed|exiled|chosen|discarded|revealed) (?:creature|permanent|card)|"
    r"the card (?:exiled|discarded|chosen) this way|an? [a-z ]+ you control"
)


def shares(t: Text, no: str | None, what: str, p: str) -> str:
    """[CR 205.3e]"""
    if p.startswith(("a ", "an ")):
        ref = f"All({listing(t.filters(p.split(' ', 1)[1]))})"
    elif re.match(r"the .+ (?:creature|permanent|card)$|the card ", p) and p not in t.notes:
        ref = t.thing(p)
    else:
        ref = one(t, p)
    found = f"{WITH[what]}({ref})"
    return f"Not({found})" if no else found


@more("filters", rf"(.+?) that {SHARE} ({KIN})(?P<rest> .+)?")
def shares_type(t: Text, m: re.Match[str]) -> list[str]:
    said = shares(t, m[2], m[3], m[4])
    return [*t.filters(m[1] + (m["rest"] or "")), said]


@more("condition", rf"(it|that card|that spell) {SHARE} ({KIN})")
def they_share(t: Text, m: re.Match[str]) -> str:
    a = one(t, m[1])
    said = shares(t, m[2], m[3], m[4])
    if a in said:
        raise Refused(m[0])
    return f"Is({a}, [{said}])"


@rule(
    r"exchange control of ((?:up to )?two (?:other )?target .+? (?:that share|controlled by different) .+)"
)
def exchange_alike(t: Text, m: re.Match[str]) -> list[str]:
    """Nothing happens unless there are two of them. [CR 701.12b]"""
    return [f"ExchangeControl(what: {t.target(m[1])})"]


@rule(r"exchange control of (target [^.]+?) and (target [^.]+? that shares a card type) with it")
def exchange_kind(t: Text, m: re.Match[str]) -> list[str]:
    a = t.target(m[1])
    b = t.target(f"{m[2][: m[2].index(' that shares')]}")
    if a == b or "together" in t.targets[-1]:
        raise Refused(m[0])
    t.targets[-1] = t.targets[-1].replace("(what: [", f"(what: [SharesCardType({a}), ", 1)
    return [f"ExchangeControl(what: Each([{a}, {b}]))"]


ONE_GOES = r"choose two target creatures controlled by the same (?:player|opponent)\. "
THEIRS = r"(?:that player|their controller)(?: chooses and)? sacrifices one of (?:them|those creatures)(?: of their choice)?"  # fmt: skip


@rule(rf"(?i:{ONE_GOES}{THEIRS})(?:\. (?i:return|put) (.+))?")
@rule(rf"(?i:{ONE_GOES}exile one of those creatures and put )(.+)")
def one_of_the_two(t: Text, m: re.Match[str]) -> list[str]:
    """The other one is that which wasn't chosen, if both are there still."""
    if t.targets:
        raise Refused(m[0])
    end = m[0].index(". ")
    pair = t.target(m[0][len("choose ") : end])
    slot, other = t.new_slot(), "the other"
    they = "" if "exile one" in m[0].lower() else f"who: Controller({pair}), "
    out = [f'Choose({they}from: [Among({pair})], slot: "{slot}")']
    does = (
        f'Move(what: Slot("{slot}"), to: Exile)'
        if "exile one" in m[0].lower()
        else f'Sacrifice({they}what: [Among(Slot("{slot}"))])'
    )
    rest = m[1] and re.sub(rf"\b{other}\b", "REST", m[1])
    left = f'Those({pair}, [Not(Among(Slot("{slot}")))])'
    if not rest:
        return [*out, does]
    if rest == "REST to its owner's hand":
        return [*out, does, f"Move(what: {left}, to: Hand)"]
    if n := re.fullmatch(rf"({NUM}) (\S+) counters? on REST", rest):
        return [*out, does, f'PutCounters(kind: "{n[2]}", count: {t.amount(n[1])}, on: {left})']
    raise Refused(m[0])


# ---- Abilities from one kind of source ----


@more(
    "target",
    r"target (.*\bability)((?: you control| you don't control| an opponent controls)?) from an? "
    r"([a-z, ]+?) source((?: your opponents control| you don't control| an opponent controls)?)",
)
def from_source(t: Text, m: re.Match[str]) -> str:
    """The ability is controlled by whoever controls its source, so either can be asked for."""
    if "spell" in m[1]:
        raise Refused(m[0])
    kinds = []
    for w in re.split(r",? or |, ", m[3]):
        noun = {"instant": "instant", "sorcery": "sorcery"}.get(w)
        f = None if noun else t.adjective(w) or t.kind(w, dict(KINDS), False)
        if not f or ";" in f:
            raise Refused(m[0])
        kinds.append(f)
    what = [*on_stack(t, m[1] + (m[2] or m[4])), f"SourceIs([{one_of(kinds)}])"]
    t.targets.append(f"(what: {listing(what)})")
    t.players.append(False)
    return f"Target({len(t.targets) - 1})"


KINDS = {
    "artifact": "Type(Artifact)", "creature": "Type(Creature)", "land": "Type(Land)",
    "enchantment": "Type(Enchantment)", "planeswalker": "Type(Planeswalker)",
}  # fmt: skip


# ---- Untapping in the turns of others ----


@more(
    "static",
    r"(?:As long as ([^.,]+), )?[Uu]ntap (~|(?:all|each) [^.]+) during each other player's untap step\.",
)
def also_untaps(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 502.3]"""
    t = Text(p)
    what = "[This]" if m[2] == "~" else listing(t.filters(m[2].split(" ", 1)[1]))
    found = f"AlsoUntaps({what})"
    if not m[1]:
        return [found]
    return [f"Static(what: [This], only_if: {t.condition(m[1])}, does: [Gain([{found}])])"]


# ---- Numbers ----

SYMBOLS = r"(white|blue|black|red|green) mana symbols?"


def symbols(color: str, of: str) -> str:
    return f"ManaSymbols([{COLORS[color]}], {of})"


@more("value", rf"the number of {SYMBOLS} in the mana costs of ([^.]+)")
@more("each", rf"{SYMBOLS} in the mana costs of ([^.]+)")
def chroma(t: Text, m: re.Match[str]) -> str:
    """Hybrid and Phyrexian symbols count for each of their colors. [CR 107.4e, 107.4f]"""
    if re.match(r"(?:the|those|them)\b", m[2]):
        raise Refused(m[0])
    return symbols(m[1], f"All({listing(t.filters(m[2]))})")


@more(
    "value",
    rf"the number of {SYMBOLS} in (its|that (?:creature|card|spell|permanent)'s|~'s) mana cost",
)
@more("each", rf"{SYMBOLS} in (its|that (?:creature|card|spell|permanent)'s|~'s) mana cost")
def chroma_of(t: Text, m: re.Match[str]) -> str:
    who = {"its": "it", "~'s": "~"}.get(m[2], m[2].removesuffix("'s"))
    return symbols(m[1], one(t, who))


ALIKE = r"(.+?) that have a creature type in common"


@more("value", rf"the greatest number of {ALIKE}")
def alike(t: Text, m: re.Match[str]) -> str:
    return f"MostOfOneType(All({listing(t.filters(m[1]))}))"


@more("condition", rf"you control ({NUM}) or more (creatures) that share a creature type")
def so_many_alike(t: Text, m: re.Match[str]) -> str:
    kin = "MostOfOneType(All([Type(Creature), ControlledBy(You)]))"
    return f"Compare({kin}, Ge, {t.amount(m[1])})"


@more("condition", rf"you control ({NUM}) or more (creatures) with different powers")
def coven(t: Text, m: re.Match[str]) -> str:
    kinds = "Different(Power, All([Type(Creature), ControlledBy(You)]))"
    return f"Compare({kinds}, Ge, {t.amount(m[1])})"


@more("filters", r"(.+?)(?: each)? with power greater than its base power")
@more("filters", r"(.+?) (?:each )?with power greater than their base power")
def pumped(t: Text, m: re.Match[str]) -> list[str]:
    return [*t.filters(m[1]), "Pumped"]


# ---- The next player ----


@more("player", r"the player to your (left|right)")
def beside(t: Text, m: re.Match[str]) -> str:
    who = f"{m[1].title()}Of(You)"
    t.subject = who
    return who


# ---- For each counter ----


@more("event", rf"an? ({COUNTERS}) counter is put on (~|an? .+|another .+)")
def each_counter_put(t: Text, m: re.Match[str]) -> str:
    """Once for each of them, however many are put there at once."""
    what = ["This"] if m[2] == "~" else t.some(m[2])
    t.it = "This" if m[2] == "~" else "Triggering"
    return f'CountersPut(kind: "{kind_of(m[1])}", what: {listing(what)}, each: true)'


# ---- Other tokens than those that would be created ----

WOULD = (
    r"If (?:one or more (?:([a-z]+) )?tokens would be created(?: under (your) control)?"
    r"|(you) would create (?:one or more (?:([A-Z][a-z]+|[a-z]+) )?tokens|an? ([^.\"]+?) token)), "
)
TYPES = {"creature": "Creature", "artifact": "Artifact", "enchantment": "Enchantment"}


def would_create(m: re.Match[str]) -> str:
    """[CR 614.16]"""
    who = "You" if m[2] or m[3] else "Players"
    kind = m[1] or m[4] or m[5]
    if not kind:
        return f"CreateTokens(who: {who})"
    if kind in TYPES:
        return f"CreateTokens(who: {who}, types: [{TYPES[kind]}])"
    names = re.split(r", or |, | or ", kind)
    if not all(re.fullmatch(r"[A-Z][a-z]+", n) for n in names):
        raise Refused(m[0])
    listed = ", ".join(f'"{n}"' for n in names)
    return f"CreateTokens(who: {who}, subtypes: [{listed}])"


def one_token(p: Parser, said: str) -> str:
    """The definition in "a 1/1 white Soldier creature token"."""
    found = Text(p).clause(f"create {said}")
    if len(found) != 1 or not (n := re.fullmatch(r"Create\(token: (.+)\)", found[0])):
        raise Refused(said)
    return n[1]


@more(
    "static",
    WOULD
    + r"(?:instead create )?those tokens plus (an additional|an?|that many) ([^.\"]+? tokens?(?: with [a-z ]+?)?)"
    r"(?: are created instead)?\.",
)
def and_tokens(p: Parser, m: re.Match[str]) -> list[str]:
    """ "Those tokens plus an additional Food token are created instead". [CR 701.7b]"""
    if m[5] or ("instead create" in m[0]) == m[0].endswith("instead."):
        raise Refused(m[0])
    many = "count: TriggeringAmount, " if m[6] == "that many" else ""
    new = one_token(p, "a " + re.sub(r"\btokens\b", "token", m[7]))
    return [f"Replace(would: {would_create(m)}, does: [AndTokens({many}token: {new})])"]


def as_definition(new: str) -> str:
    """Of tokens instead of others, which have no name of their own to be found by."""
    if not new.startswith("New("):
        raise Refused(new)
    return new.removeprefix("New")


@more("static", WOULD + r"that many ([^.\"]+? tokens(?: with [a-z ]+)?) are created instead\.")
def other_tokens(p: Parser, m: re.Match[str]) -> list[str]:
    new = as_definition(one_token(p, "a " + m[6].replace(" tokens", " token")))
    return [f"Replace(would: {would_create(m)}, does: [Tokens{new}])"]


@more(
    "static",
    WOULD + r"you may instead create that many ([^.\"]+? tokens(?: with [a-z ]+)?) or that many "
    r"([^.\"]+? tokens(?: with [a-z ]+)?)\.",
)
def one_or_other_tokens(p: Parser, m: re.Match[str]) -> list[str]:
    """Whoever does both has done the second."""
    would = would_create(m)
    kinds = [
        as_definition(one_token(p, "a " + g.replace(" tokens", " token"))) for g in m.group(6, 7)
    ]
    return [f"Replace(would: {would}, does: [Tokens{new}], may: true)" for new in kinds]


@more("static", WOULD + r"twice that many of those tokens are created instead\.")
def twice_the_tokens(p: Parser, m: re.Match[str]) -> list[str]:
    return [f"Replace(would: {would_create(m)}, does: [Amount(Times(2, TriggeringAmount))])"]


@more("static", WOULD + r"instead create one of each\.")
def one_of_each_token(p: Parser, m: re.Match[str]) -> list[str]:
    if not m[5] or " or " not in m[5]:
        raise Refused(m[0])
    kinds = ", ".join(re.split(r", or |, | or ", m[5]))
    return [f"Replace(would: {would_create(m)}, does: [OneTokenOfEach([{kinds}])])"]


# ---- For longer than a turn ----


@rule(r"until (end of turn|your next turn|the end of your next turn), (whenever [^\",]+), ([^\"]+)")
def whenever_until(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 603.7b]"""
    found = t.clause(f"{m[2]} this turn, {m[3]}")
    if len(found) != 1 or not found[0].startswith("Delayed(this_turn: true, "):
        raise Refused(m[0])
    until = {
        "your next turn": "NextTurn(You)",
        "the end of your next turn": "EndOfNextTurn(You)",
    }.get(m[1])
    return [found[0].replace("this_turn: true", f"until: {until}", 1) if until else found[0]]
