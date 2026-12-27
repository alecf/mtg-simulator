"""Wordings of cards with several faces, Sagas, Classes, and Vehicles that few others have."""

from __future__ import annotations

import re

from mtg_cards.parse import NUM, Refused, Text, listing, more, number, rule

from ..parse import exceptions
from .library import kind_of

# ---- The spell that is cast next ----


def of_next_spell(t: Text, said: str) -> None:
    if not t.when.startswith("Casts(") or t.targets or t.it not in (None, "Triggering"):
        raise Refused(said)
    # "Put a counter on ~ and it gains flying" isn't about the spell.
    if re.match(r"it\b", said) and not re.search(
        rf"\bcast [^.]*, {re.escape(said)}", t.cards.about
    ):
        raise Refused(said)


@rule(rf"(?:that creature|it) enters with ({NUM}) additional \+1/\+1 counters? on it")
def next_enters_with(t: Text, m: re.Match[str]) -> list[str]:
    of_next_spell(t, m[0])
    if m[1] == "X":
        # What X counts isn't about the spell, and is counted now. [CR 608.2h]
        enters = (
            'Replace(would: Enter(what: [Among(Now(Triggering))]), does: [Counters(kind: "+1/+1", '
            'count: Stored("more"))])'
        )
        return [
            f'Remember(slot: "more", value: {t.x()})',
            f"Rules(rules: [{enters}], until: Forever)",
        ]
    count = "" if m[1] in ("a", "an") else f", count: {number(m[1])}"
    enters = f'Replace(would: Enter(), does: [Counters(kind: "+1/+1"{count})])'
    return [f"Lasting(what: Triggering, does: [Gain([{enters}])], until: Forever)"]


@rule(
    r"(?:it|that creature|that spell) gains (haste|trample|flying|menace|hexproof|vigilance|rebound|sunburst)( until end of turn)?"
)
def next_gains(t: Text, m: re.Match[str]) -> list[str]:
    """The permanent that it becomes has it still. [CR 400.7a]"""
    of_next_spell(t, m[0])
    if (m[1] in ("rebound", "sunburst")) == bool(m[2]):
        raise Refused(m[0])
    until = "" if m[2] else ", until: Forever"
    return [f"Lasting(what: Triggering, does: [Gain([Keyword({m[1].title()})])]{until})"]


@rule(
    r"copy (?:it|that spell) (twice|X times|for each time you've cast your commander from the command zone this game)"
    r"\. You may choose new targets for the copies"
)
def copied_often(t: Text, m: re.Match[str]) -> list[str]:
    of_next_spell(t, m[0])
    count = {"twice": "N(2)", "X times": "X"}.get(m[1], "CommanderCasts")
    if count == "X":
        raise Refused("X of what")
    return [f"Copy(what: Triggering, count: {count}, new_targets: true)"]


@rule(r"copy it, except (the copy isn't legendary)")
def copied_but(t: Text, m: re.Match[str]) -> list[str]:
    of_next_spell(t, m[0])
    return [f"Copy(what: Triggering, except: {exceptions(t, 'it isn' + chr(39) + 't legendary')})"]


# ---- Turning over ----


@rule(r"[Tt]hen (if .+)")
def then_if(t: Text, m: re.Match[str]) -> list[str]:
    """After an ability in quotation marks, which ends a sentence as well."""
    return t.clause(m[1])


@rule(r"exile (\w+), then return ~ to the battlefield transformed under its owner's control")
def short_name(t: Text, m: re.Match[str]) -> list[str]:
    """ "Exile Sorin": the type of a planeswalker is its name as well."""
    if not t.cards.name.startswith(f"{m[1]} "):
        raise Refused(m[0])
    return t.clause(m[0].replace(m[1], "~", 1))


@rule(r"(un)?tap (~|it), then transform it")
def turned_and_over(t: Text, m: re.Match[str]) -> list[str]:
    if t.targets or t.it not in (None, "This") and m[2] == "it":
        raise Refused(m[0])
    return [f"{'Untap' if m[1] else 'Tap'}(This)", "Transform(This)"]


@rule(
    rf"if there are ({NUM}) or more ([a-z]+) counters on (?:it|~), remove (?:them|those counters) and transform it"
)
@rule(
    rf"if it has ({NUM}) or more ([a-z]+) counters on it, remove (?:them|those counters) and transform it"
)
def enough_counters(t: Text, m: re.Match[str]) -> list[str]:
    """All of them are removed, however many there are."""
    if t.targets or t.it not in (None, "This") or f"{m[2]} counter on ~" not in t.cards.about:
        raise Refused(m[0])
    cond = f'Compare(Counters("{m[2]}", This), Ge, {number(m[1])})'
    return [
        f'If(cond: {cond}, then: [RemoveCounters(kind: "{m[2]}", from: This), Transform(This)])'
    ]


@more("condition", rf"~ has ({NUM}) or fewer ([a-z]+) counters on it")
def few_counters(t: Text, m: re.Match[str]) -> str:
    return f'Compare(Counters("{m[2]}", This), Le, {number(m[1])})'


# ---- Crews ----


@more("filters", r"(.+?)s? that crewed (?:~|it) this turn")
def crew(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 702.122c]"""
    return [*t.filters(m[1]), "TappedFor(Crew, This)"]


@more("condition", r"(an? .+) crewed (?:~|it) this turn")
def crewed_by(t: Text, m: re.Match[str]) -> str:
    """Also one that has left the battlefield since. [CR 702.122c]"""
    what = t.filters(re.sub("^an? ", "", m[1]))
    return f"Happened(when: Does(act: Crew, what: {listing(what)}, to: [This]))"


# ---- One of each ----


@rule(r"(you may )?exile an? ([^.,]+?) card from each graveyard")
def from_each_graveyard(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    f = listing([*kind_of(t, f"{m[2]} card"), "In(Graveyard)", 'OwnedBy(Slot("each"))'])
    do = f'Choose(from: {f}, slot: "{slot}"), Move(what: Slot("{slot}"), to: Exile)'
    each = f'ForEach(what: Players, slot: "each", do: [{do}])'
    return [f"May(then: [{each}])"] if m[1] else [each]


@rule(
    r"(?:(you|each player|each opponent|target player|target opponent|that player|its controller) )?mills? cards equal to (.+)"
)
def mill_equal(t: Text, m: re.Match[str]) -> list[str]:
    who = t.player(m[1] or "you")
    if re.search(r"\btheir\b", m[2]):
        raise Refused(m[0])  # Each has a number of their own.
    return [f"Mill(who: {who}, count: {t.value(m[2])})"]


@rule(r"exile all cards from your hand( face down)?, then draw that many cards")
def new_hand(t: Text, m: re.Match[str]) -> list[str]:
    slot = t.new_slot()
    face = ", face_down: ()" if m[1] else ""
    return [
        f'Note(what: All([In(Hand), OwnedBy(You)]), slot: "{slot}")',
        f'Move(what: Slot("{slot}"), to: Exile{face})',
        f'Draw(who: You, count: Count(Slot("{slot}")))',
    ]


@rule(r"if ([^,]+), ((?:sacrifice|discard) [^.]+\. If you do, .+)")
def if_so_and_done(t: Text, m: re.Match[str]) -> list[str]:
    cond = t.condition(m[1])
    then = t.clause(m[2])
    if t.targets:
        raise Refused(m[0])
    return [f"If(cond: {cond}, then: {listing(then)})"]


# ---- Tokens with names ----


@rule(r"create ([A-Z][^.\"]*?), (a legendary [^,.\"]*? token)((?: with|,(?! then))? .+)?")
def a_legend(t: Text, m: re.Match[str]) -> list[str]:
    """ "Create Ashaya, the Awoken World, a legendary … token"."""
    return t.clause(f"create {m[2]} named {m[1]}{m[3] or ''}")


@more("value", r"(?:the )?total number of (rad|poison|experience) counters among players")
def player_counters(t: Text, m: re.Match[str]) -> str:
    return f'Counters("{m[1]}", Players)'


@more(
    "filters",
    r"nontoken (artifact|creature|enchantment|land|planeswalker)s? (?:or|and/or) (artifact|creature|enchantment|land|planeswalker)s?",
)
def neither_token(t: Text, m: re.Match[str]) -> list[str]:
    return [f"OneOf([Type({m[1].title()}), Type({m[2].title()})])", "Not(Token)"]
