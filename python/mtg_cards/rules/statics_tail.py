"""Static abilities left over: tokens and counters besides others, what triggers again for one kind
of event, what costs change by the targets, and some of one card each."""

from __future__ import annotations

import re

from mtg_cards.parse import COUNTERS, Parser, Refused, Text, line_rule, listing, more, rule

from .statics import clause
from .statics_combat import creatures
from .statics_newer import beside
from .statics_replace import FACTORS, WAYS, Event, event, replaced
from .statics_spells import WHO, Spells, change, player

# ---- Tokens ----


def created(p: Parser, e: Event, said: str) -> str | None:
    """ "Those tokens plus an additional Food token are created", "that many Dragons are created"."""
    if e.much != "tokens":
        return None
    if m := re.fullmatch(
        r"those tokens plus (an additional|that many|an?) (.+) (?:is|are) created", said
    ):
        n = "TriggeringAmount" if m[1] == "that many" else "N(1)"
        return beside(p, n, re.sub(r"\btokens\b", "token", m[2]))
    if m := re.fullmatch(r"that many (.+) are created", said):
        same = beside(p, "N(1)", re.sub(r"\btokens\b", "token", m[1]))
        token = re.fullmatch(r"AndTokens\(token: (.+), count: N\(1\)\)", same)
        return f"TokensLike({token[1]})" if token else None
    return None


# ---- Counters on players ----

SYMBOL = {"{E}": "energy"}


@event(rf"({WHO}) would get one or more ((?:{COUNTERS}) counters|counters|\{{E\}})")
def get_counters(p: Parser, m: re.Match[str]) -> Event:
    who = player(p, m[1]) or "Players"
    kind = SYMBOL.get(m[2], m[2].removesuffix("counters").strip())
    of = f', kind: "{kind}"' if kind else ""
    much = f"got {kind}" if kind else "got"
    return Event(f"PutCounters(on: [Among({who})]{of})", who=who, much=much)


def got(p: Parser, e: Event, said: str) -> str | None:
    if e.much == "got":
        if re.fullmatch(r"you get that many plus one of each of those kinds of counters", said):
            return "Amount(Sum([TriggeringAmount, N(1)]))"
        return None
    if e.much == "got energy":
        if said == "you get that many plus one {E}":
            return "Amount(Sum([TriggeringAmount, N(1)]))"
        if m := re.fullmatch(r"you get (twice|three times) that many \{E\}", said):
            return f"Amount(Times({FACTORS[m[1]]}, TriggeringAmount))"
    return None


# ---- Keyword actions ----


def acts_then(p: Parser, e: Event, said: str) -> str | None:
    """ "Instead you draw a card, then that creature connives"."""
    act = re.match(r"Act\(act: (Explore|Connive), what: ", e.would)
    if not act:
        return None
    word = act[1].lower()
    again = f"Act(act: {act[1]}, what: Triggering)"
    if said == f"it {word}s, then it {word}s again":
        return f"Do([{again}, {again}])"
    if m := re.fullmatch(rf"you ([^,]+), then (?:it|that creature) {word}s", said):
        t = Text(p)
        does = t.effects(m[1][:1].upper() + m[1][1:] + ".")
        if t.targets:
            return None
        return f"Do({listing([*does, again])})"
    return None


WAYS += [created, got, acts_then]


# ---- Graveyards ----


@clause(
    r"if a nontoken (.+?) an opponent owns would die or an? (.+?) card not on the battlefield would be put into"
    r" an opponent's graveyard, exile that card instead"
)
def kept_out(p: Parser, m: re.Match[str]) -> list[str]:
    if m[1] != m[2]:
        raise Refused(m[0])
    what = [*Text(p).noun(m[1], card=True), "Not(Token)", "OwnedBy(Opponents)"]
    return [f"Replace(would: Move(what: {listing(what)}, to: Graveyard), does: [To(zone: Exile)])"]


@clause(
    r"if a card would be put into enchanted player's graveyard from anywhere, instead that card is revealed and"
    r" put on the bottom of that player's library"
)
def turned_over(p: Parser, m: re.Match[str]) -> list[str]:
    what = "[Not(Token), OwnedBy(Host(This))]"
    return [
        f"Replace(would: Move(what: {what}, to: Graveyard), "
        "does: [To(zone: Library, reveal: true, bottom: true)])"
    ]


# ---- The first card ----


@clause(r"the first time you would draw a card each turn, (.*\binstead\b.*)")
def first_draw(p: Parser, m: re.Match[str]) -> list[str]:
    [found] = replaced(p, "you would draw a card", None, m[1])
    start = "Replace(would: Draw(who: You), does: "
    if not found.startswith(start):
        raise Refused(m[0])
    cond = "Not(Happened(when: Draws(who: You)))"
    return [found.replace(start, f"Replace(would: Draw(who: You), only_if: {cond}, does: ", 1)]


# ---- What triggers again ----


@clause(
    r"if (.+?) causes a triggered ability of (.+?) to trigger, (?:that ability|it) triggers an additional time"
)
def again_for(p: Parser, m: re.Match[str]) -> list[str]:
    t = Text(p)
    phrase = m[1]
    if n := re.fullmatch(r"an? (.+?) entering the battlefield", phrase):
        when = f"Moves(what: {listing(t.filters(n[1]))}, to: Battlefield)"
    elif n := re.fullmatch(r"an? (.+?) dealing combat damage to a player", phrase):
        when = f"Damage(source: {listing(t.filters(n[1]))}, to: [Player], combat_only: true)"
    elif phrase == "turning a face-down permanent face up":
        when = "TurnedFaceUp(what: [])"
    else:
        raise Refused(f"cause {phrase!r}")
    of = Text(p).filters(re.sub(r"^an? ", "", m[2]))
    return [f"TriggersAgain(when: {when}, of: {listing(of)})"]


@clause(
    r"if a triggered ability of an? (\w+) spell you control or another (\w+) permanent you control triggers, "
    r"that ability triggers an additional time"
)
def again_of_two(p: Parser, m: re.Match[str]) -> list[str]:
    if m[1] != m[2]:
        raise Refused(m[0])
    what = Text(p).filters(f"{m[2]} permanent you control")
    if any(w.startswith("In(") for w in what):
        raise Refused(m[0])
    spell = listing([*what, "In(Stack)", "Spell"])
    there = listing([*what, "In(Battlefield)", "Other"])
    return [f"TriggersAgain(of: [OneOf([AllOf({spell}), AllOf({there})])])"]


# ---- Costs by the targets ----


@clause(
    r"(.*?\bspells?(?: .+?)?) (costs? \{\d+\} (?:less|more) to cast) for each (target|(\w+) it targets)"
)
def by_targets(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 601.2f]"""
    aimed = "TargetsOf(Triggering)"
    if m[4]:
        aimed = f"Those({aimed}, {listing(Text(p).filters(m[4]))})"
    found = change(Text(p), Spells(p, m[1]).affected(), m[2])
    return [f"{found[:-1]}, times: Count({aimed}))"]


# ---- Attacking and blocking ----


@clause(r"~ can't (attack|block) unless a creature with greater power also (attacks|blocks)")
def behind_a_greater(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 508.1c, 509.1c]"""
    if m[2] != m[1] + "s":
        raise Refused(m[0])
    greater = "[Type(Creature), Power(Gt, Power(This))]"
    return [f"Cant(what: {m[1].title()}Without(what: [This], others: {greater}))"]


# ---- Types ----

#: The land types that aren't basic. [CR 205.3i]
LANDS = ("Cave", "Desert", "Gate", "Lair", "Locus", "Mine", "Planet", "Power-Plant", "Sphere", "Tower", "Town", "Urza's")  # fmt: skip
BASIC = ("Plains", "Island", "Swamp", "Mountain", "Forest")


def quoted(words: tuple[str, ...]) -> str:
    return listing(f'"{w}"' for w in words)


@line_rule(r"~ is every nonbasic land type\.")
def every_other_land(p: Parser, m: re.Match[str]) -> list[str]:
    return [f"Defines([Subtypes(types: {quoted(LANDS)}, keep: true)])"]


@rule(r"(lands you control) gain all basic land types until end of turn")
def all_basic_types(t: Text, m: re.Match[str]) -> list[str]:
    """In addition to theirs, as that says "gain"."""
    what = f"All({listing(t.filters(m[1]))})"
    return [f"Lasting(what: {what}, does: [Subtypes(types: {quoted(BASIC)}, keep: true)])"]


# ---- What can be aimed at it ----


@clause(r"(~|.+?) can't be the targets? of abilities your opponents control")
def not_for_abilities(p: Parser, m: re.Match[str]) -> list[str]:
    what = ["This"] if m[1] == "~" else creatures(p, m[1])
    kinds = "OneOf([ActivatedAbility, TriggeredAbility])"
    return [f"Cant(what: BeTargeted(what: {listing(what)}, from: [{kinds}], of: Opponents))"]


# ---- Several sentences ----


@more("static", r"If ([^.]+? would draw a card), ([^\"]+)\.")
def drawing_instead(p: Parser, m: re.Match[str]) -> list[str]:
    """All that is said after it is what happens instead."""
    return replaced(p, m[1], None, m[2])


# ---- Numbers ----


@more("each", r"creature you control with base power or toughness (\d+)")
def base_either(t: Text, m: re.Match[str]) -> str:
    n = f"N({m[1]})"
    either = f"OneOf([BasePower(Eq, {n}), BaseToughness(Eq, {n})])"
    return f"Count(All([Type(Creature), ControlledBy(You), {either}]))"
