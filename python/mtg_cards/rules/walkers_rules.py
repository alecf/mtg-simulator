"""Rules that hold as long as a planeswalker or an emblem is there: what opponents can't do, how many
tokens are created, when a player loses or wins."""

from __future__ import annotations

import re

from ..parse import NUM, Parser, Refused, Text, line_rule, listing, more, number, rule
from .choices_players import CHOSEN

# ---- What players can't do ----

WHO = r"([Ee]ach opponent|[Yy]our opponents|[Ee]ach player|[Pp]layers|[Yy]ou)"


@more("static", rf"{WHO} can't draw more than ({NUM}) cards? each turn\.")
def draws_no_more(p: Parser, m: re.Match[str]) -> list[str]:
    return [f"Cant(what: DrawMoreThan(who: {Text(p).player(m[1])}, each_turn: {plain(m[2])}))"]


def plain(word: str) -> str:
    n = number(word)
    if not (found := re.fullmatch(r"N\((\d+)\)", n)):
        raise Refused(word)
    return found[1]


@more("static", rf"{WHO} can cast spells only any time they could cast a sorcery\.")
def only_as_sorcery(p: Parser, m: re.Match[str]) -> list[str]:
    """Whose turn it is only in a main phase with an empty stack, and the others not at all."""
    kind = {"Opponents": "Opponent", "Players": "Player"}.get(Text(p).player(m[1]))
    if not kind:
        raise Refused(m[0])
    return [
        f"Cant(what: Use(Spells(cast_by: All([{kind}, {who}]))){when})"
        for who, when in (
            ("Not(ActivePlayer)", ""),
            ("ActivePlayer", f", only_if: Not(SorceryTime(All([{kind}, ActivePlayer])))"),
        )
    ]


@more("static", rf"{WHO} can't gain life\.")
def no_life(p: Parser, m: re.Match[str]) -> list[str]:
    return [f"Cant(what: GainLife({Text(p).player(m[1])}))"]


@more(
    "static",
    rf"{WHO} can't untap more than ({NUM}) (.+?) during (?:their|your) untap steps?\.",
)
def untaps_no_more(p: Parser, m: re.Match[str]) -> list[str]:
    who, what = Text(p).player(m[1]), Text(p).filters(m[3])
    if who != "Players":
        what.append(f"ControlledBy({who})")
    w = f", what: {listing(what)}" if what else ""
    return [f"Cant(what: UntapMoreThan(n: {plain(m[2])}{w}))"]


@more("static", rf"{WHO} can't cast ([^.]*?)spells\.")
def casts_none(p: Parser, m: re.Match[str]) -> list[str]:
    who, kind = Text(p).player(m[1]), m[2].strip()
    w = f", what: {listing(Text(p).noun(kind, card=True))}" if kind else ""
    return [f"Cant(what: Use(Spells(cast_by: {who}{w})))"]


@more(
    "static",
    r"[Aa]ctivated abilities of ([^.]+?) can't be activated( unless they're mana abilities)?\.",
)
def no_abilities(p: Parser, m: re.Match[str]) -> list[str]:
    mana = ", mana: false" if m[2] else ""
    of = listing(Text(p).filters(m[1]))
    if of == "[]":
        raise Refused(m[0])
    return [f"Cant(what: Use(Abilities(of: {of}{mana})))"]


@more("static", rf"[Nn]o more than ({NUM}) creatures? can attack (~|you) each combat\.")
def attacked_by_few(p: Parser, m: re.Match[str]) -> list[str]:
    return [
        f"Cant(what: AttackMoreThan(n: {plain(m[1])}, whom: {'This' if m[2] == '~' else 'You'}))"
    ]


# ---- Who wins and loses ----


@more(
    "static",
    r"(?:As long as ([^,]+), )?[Yy]ou can't lose the game and your opponents can't win the game\.",
)
def nobody_wins(p: Parser, m: re.Match[str]) -> list[str]:
    cond = f", only_if: {Text(p).condition(m[1])}" if m[1] else ""
    return [f"Cant(what: {w}{cond})" for w in ("LoseGame(You)", "WinGame(Opponents)")]


# ---- Instead ----


@more(
    "static",
    r"[Ii]f one or more tokens would be created under your control, (twice|three times) that many(?: of those)? tokens are created instead\.",
)
def more_tokens(p: Parser, m: re.Match[str]) -> list[str]:
    n = 2 if m[1] == "twice" else 3
    return [f"Replace(would: CreateTokens(who: You), does: [Amount(Times({n}, TriggeringAmount))])"]


@more(
    "static",
    r"If you would pay life while your library has at least that many cards in it, exile that many cards from the top of your library instead\.",
)
def pays_with_library(p: Parser, m: re.Match[str]) -> list[str]:
    return [
        "Replace(would: PayLife(who: You), only_if: Compare(CardsIn(Library, You), Ge, TriggeringAmount),"
        " does: [Do([Move(what: Top(count: TriggeringAmount), to: Exile)])])"
    ]


# ---- Protection ----


@line_rule(r"Protection from permanents with ([a-z]+) counters on them")
def safe_from_marked(p: Parser, m: re.Match[str]) -> list[str]:
    return [f'Named(word: Protection, what: [In(Battlefield), HasCounter("{m[1]}")])']


# ---- The same for a time ----

#: Rules for players and for what happens, rather than what something is: those that a sentence with
#: a duration can say as well. [CR 611.2c]
FOR_A_TIME = ("CostChange(", "Cant(", "Replace(", "Must(", "AsThoughFlash(", "HandSize(")
SPANS = {
    "until your next turn": ", until: NextTurn(You)", "until end of turn": "", "this turn": "",
    "until the end of your next turn": ", until: EndOfNextTurn(You)",
}  # fmt: skip


@rule(rf"({'|'.join(SPANS)}), ([^\".]+)")
@rule(rf"([^\".]+) ({'|'.join(SPANS)})")
def rule_for_a_time(t: Text, m: re.Match[str]) -> list[str]:
    when, said = (m[1], m[2]) if m[1] in SPANS else (m[2], m[1])
    # In a rule of its own it isn't clear any more what these are.
    unclear = re.sub(r"as though (?:it|they)\b|\btwice that many of those\b", "", said)
    if re.search(
        r"\b(?:target|it|its|that|those|them|they|each turn|~|other|next|[Ee]quipped|[Ee]nchanted)\b",
        unclear,
    ) or any(s in said for s in SPANS):
        raise Refused(m[0])
    if re.match(r"(?:If (?![^,]*\bwould\b)|As long as\b|Unless\b|During\b)", said, re.I):
        raise Refused(m[0])  # That is asked once, as it resolves. [CR 608.2c]
    others = ""
    if said.startswith("Other "):
        # Than what was just chosen, or than the target. A player isn't one of the creatures.
        if "picked" in t.notes and not t.notes["picked many"]:
            others = f"Not(Among({CHOSEN}))"
        elif "picked" not in t.notes and t.players == [False]:
            others = "Not(Among(Target(0)))"
        else:
            raise Refused(m[0])
    parts = re.split(r", and (?=each )", said)
    rules = []
    for part in parts:
        found = t.cards.static(part[:1].upper() + part[1:] + ".")
        if not found or not all(f.startswith(FOR_A_TIME) for f in found):
            raise Refused(m[0])
        rules += [f.replace("Other", others, 1) if others else f for f in found]
    return [f"Rules(rules: {listing(rules)}{SPANS[when]})"]
