"""Static abilities that give the abilities of something else, or give them to cards that aren't on
the battlefield; what can't be a target; and conditions that static abilities ask for."""

from __future__ import annotations

import re

from mtg_cards.parse import (
    COLORS,
    COUNTERS,
    MANA,
    NUM,
    NUMBERS,
    WITH_COST,
    Parser,
    Refused,
    Text,
    abilities_in,
    all_of,
    listing,
    more,
    one_of,
    words,
)

from .statics import clause
from .statics_combat import creatures

COLOR = "|".join(COLORS)

# ---- The abilities of others ----


@clause(r"(.+?) (?:has|have) all activated abilities of ([^.]+)")
def abilities_of(p: Parser, m: re.Match[str]) -> list[str]:
    if re.search(r"\bexcept\b", m[2]):
        raise Refused(m[0])
    what = creatures(p, "~" if m[1] == "it" else m[1])
    return [f"Static(what: {listing(what)}, does: [GainActivated({whose(p, m[2])})])"]


def whose(p: Parser, phrase: str) -> str:
    t = Text(p, it="This")
    if "exiled" in phrase:
        return t.thing(phrase)
    phrase = re.sub(r"^(?:all|each) ", "", phrase).removesuffix(" on the battlefield")
    if n := re.fullmatch(r"(.+?) that don't have the same name as ~", phrase):
        return f"All({listing([*Text(p).filters(n[1]), 'Not(NameOf(This))'])})"
    if n := re.fullmatch(r"(.+? cards?) in all graveyards", phrase):
        return f"All({listing([*Text(p).filters(n[1], 'card'), 'In(Graveyard)'])})"
    return f"All({listing(Text(p).filters(phrase))})"


@clause(
    r"as long as the top card of your library is (an? .+? card), ~ has all activated abilities of that card"
)
def abilities_of_top(p: Parser, m: re.Match[str]) -> list[str]:
    what = Text(p).filters(m[1].partition(" ")[2], "card")
    return [f"Static(what: [This], does: [GainActivated(Those(Top(), {listing(what)}))])"]


@more("condition", r"~ is on the battlefield")
def is_here(t: Text, m: re.Match[str]) -> str:
    return "Is(This, [In(Battlefield)])"


# ---- What can't be a target ----


def sources(t: Text, said: str) -> list[str]:
    """ "White", "black or red", "nongreen", "artifact", "Aura": what a source has to be like."""
    said = said.strip()
    if not said:
        return []
    kinds = []
    for word in words(said):
        kinds.append(t.adjective(word) or all_of(t.noun(word)))
    if "Other" in kinds:
        raise Refused(f"sources {said!r}")
    return [one_of(kinds)]


BY = r"( your opponents control| you control)?"
WHOSE = {None: "", " your opponents control": "Opponents", " you control": "You"}


def targeted_by(t: Text, said: str) -> list[tuple[list[str], str, bool]]:
    """ "White spells or abilities from white sources": what the sources are like, whose they are, and
    whether it is about abilities only."""
    m = re.fullmatch(
        rf"(?:(.*?)\bspells{BY})?(?:(?:^| or )abilities(?: from (.+?) sources)?{BY})?", said
    )
    if not m or not said:
        raise Refused(f"targets of {said!r}")
    of_spells = re.match(r".*?\bspells\b", said)
    of_abilities = re.search(r"\babilities\b", said)
    ones = sources(t, m[1] or "") if of_spells else []
    others = sources(t, m[3] or "") if of_abilities else []
    theirs, last = WHOSE[m[2]], WHOSE[m[4]]
    if of_spells and of_abilities:
        # "Spells or abilities your opponents control" is about both.
        theirs = theirs or last
        if ones == others and theirs == last:
            return [(ones, theirs, False)]
    out = []
    if of_spells:
        out.append((["Spell", *ones], theirs, False))
    if of_abilities:
        out.append((others, last, True))
    return out


def cant_be_targets(p: Parser, what: str, said: str) -> list[str]:
    """ "Creatures" are those on the battlefield: a creature spell can still be countered. [CR 109.2]"""
    if not re.search(r"\bThis\b|\bIn\(|\bAmong\(", what):
        what = what.replace("[", "[In(Battlefield), ", 1)
    out = []
    for like, who, abilities in targeted_by(Text(p), said):
        by = f", from: {listing(like)}" if like else ""
        by += f", of: {who}" if who else ""
        by += ", abilities: true" if abilities else ""
        out.append(f"Cant(what: BeTargeted(what: {what}{by}))")
    return out


@clause(r"([^.]+?) can't be the targets? of ([^.]+)")
def cant_target(p: Parser, m: re.Match[str]) -> list[str]:
    if places := re.fullmatch(r"(?:(.+?) on the battlefield and )?(.*?cards) in graveyards", m[1]):
        whom = [listing([*Text(p).filters(places[2], "card"), "In(Graveyard)"])]
        if places[1]:
            whom.insert(0, listing(Text(p).filters(places[1])))
    else:
        whom = [listing(creatures(p, m[1]))]
    return [x for what in whom for x in cant_be_targets(p, what, m[2])]


# ---- Blocking, except by several kinds ----


@clause(r"([^.]+?) can't be blocked except by ([^.]+)")
def blocked_except_by(p: Parser, m: re.Match[str]) -> list[str]:
    whom = listing(creatures(p, m[1]))
    if n := re.fullmatch(rf"({NUM}) or more creatures", m[2]):
        return [f"Cant(what: BeBlockedByFewerThan(n: {NUMBERS[n[1]]}, what: {whom}))"]
    if " and/or " in m[2]:
        kinds = [all_of(Text(p).filters(k)) for k in re.split(r",? and/or |, ", m[2])]
    elif re.fullmatch(r"[A-Z]\w+(?:, [A-Z]\w+)*,? and [A-Z]\w+", m[2]):
        kinds = [Text(p).subtype(k) for k in words(m[2])]
    else:
        raise Refused(m[0])
    return [f"Cant(what: Block(what: [Not({one_of(kinds)})], whom: {whom}))"]


# ---- Cards in the hand ----


@clause(
    r"(?:each )?([^.]*?\bcards?) in your hand(?: without ([a-z]+))? (?:has|have) ([^.\"]+?)"
    r"(?:\. Its ([a-z]+) cost is equal to its mana cost(?: reduced by \{(\d+)\})?)?"
)
def in_hand_have(p: Parser, m: re.Match[str]) -> list[str]:
    t = Text(p)
    kinds = [t.filters(k, "card") for k in re.split(r"(?<=cards) and ", m[1])]
    if len(kinds) > 1 and not all(kinds):
        raise Refused(m[0])
    what = ["In(Hand)", "OwnedBy(You)"]
    what += kinds[0] if len(kinds) == 1 else [one_of([all_of(k) for k in kinds])]
    if m[4]:
        if m[3] != m[4] or m[3] not in WITH_COST or m[2] not in (None, m[3]):
            raise Refused(m[0])
        less = f", less: {m[5]}" if m[5] else ""
        have = [f"Named(word: {WITH_COST[m[3]]}, cost: [ManaCostOf(of: This{less})])"]
    else:
        if not re.fullmatch(rf"[a-z ]+ {MANA}", m[3]):
            raise Refused(m[0])
        have = abilities_in(t, m[3])
    if m[2]:
        if m[2] not in WITH_COST:
            raise Refused(m[2])
        what.append(f"Not(Has({WITH_COST[m[2]]}))")
    return [f"Static(what: {listing(what)}, does: [Gain({listing(have)})])"]


# ---- Conditions ----


@more("condition", r"(~|it) (attacked|blocked|attacked or blocked) this turn")
def fought_now(t: Text, m: re.Match[str]) -> str:
    of = "This" if m[1] == "~" else t.thing("it")
    events = {
        "attacked": f"Attacks(what: [Among({of})])",
        "blocked": f"Blocks(what: [Among({of})])",
    }
    found = [f"Happened(when: {events[w]})" for w in m[2].split(" or ")]
    return found[0] if len(found) == 1 else f"AnyOf({listing(found)})"


@more("condition", r"the top card of your library is (an? .+? card)")
def top_is(t: Text, m: re.Match[str]) -> str:
    return f"Is(Top(), {listing(t.filters(m[1].partition(' ')[2], 'card'))})"


@more(
    "condition", r"(an opponent|a player|defending player|that player|enchanted player) is poisoned"
)
def poisoned(t: Text, m: re.Match[str]) -> str:
    """[CR 122.1f]"""
    if m[1] == "enchanted player":
        return 'Is(Host(This), [CounterCount("poison", Ge, N(1))])'
    return t.said_of(m[1], 'CounterCount("poison", Ge, N(1))')


@more("condition", r"any (player|opponent) controls (.+)")
def anyone_controls(t: Text, m: re.Match[str]) -> str:
    return t.condition(f"{'an opponent' if m[1] == 'opponent' else 'a player'} controls {m[2]}")


@more("condition", r"(an? .+? card)(?: and (an? .+? card))? (?:is|are) in your graveyard")
def in_graveyard(t: Text, m: re.Match[str]) -> str:
    found = [
        f"Exists({listing([*t.filters(c.partition(' ')[2], 'card'), 'In(Graveyard)', 'OwnedBy(You)'])})"
        for c in (m[1], m[2])
        if c
    ]
    return found[0] if len(found) == 1 else f"AllOf({listing(found)})"


@more("condition", rf"(~|it) has ({NUM}) or (more|fewer) counters on it")
def any_counters(t: Text, m: re.Match[str]) -> str:
    of = "This" if m[1] == "~" else t.thing("it")
    return f"Compare(AllCounters({of}), {'Ge' if m[3] == 'more' else 'Le'}, N({NUMBERS[m[2]]}))"


@more("condition", rf"there are ({NUM}) or more ({COUNTERS}) counters among (.+)")
def counters_among(t: Text, m: re.Match[str]) -> str:
    on = f"All({listing(t.filters(m[3]))})"
    return f'Compare(Counters("{m[2]}", {on}), Ge, N({NUMBERS[m[1]]}))'


@more("condition", r"you control more (.+?) than (?:defending|attacking) player")
def more_than_them(t: Text, m: re.Match[str]) -> str:
    who = "Defender" if "defending" in m[0] else "AttackingPlayer"
    what = t.filters(m[1])
    mine, theirs = (f"Count(All({listing([*what, f'ControlledBy({w})'])}))" for w in ("You", who))
    return f"Compare({mine}, Gt, {theirs})"


@more("condition", r"your life total is (greater|less) than your starting life total")
def life_and_start(t: Text, m: re.Match[str]) -> str:
    return f"Compare(Life(You), {'Gt' if m[1] == 'greater' else 'Lt'}, StartingLife)"


@more(
    "condition", rf"your life total is at least (\d+|{NUM}) greater than your starting life total"
)
def life_over_start(t: Text, m: re.Match[str]) -> str:
    from mtg_cards.parse import number

    return f"Compare(Life(You), Ge, Sum([StartingLife, {number(m[1])}]))"


@more(
    "condition",
    r"(an opponent|you|a player)(?: has| have|'ve)? (?:been|was|were) dealt damage this turn",
)
def dealt_damage(t: Text, m: re.Match[str]) -> str:
    who = {"you": "You", "an opponent": "Opponents", "a player": "Players"}[m[1]]
    return f"Compare(DamageTaken({who}), Ge, N(1))"


@more("condition", r"(it|(?:enchanted|equipped) creature|~)(?:'s| is) attacking alone")
def attacks_alone(t: Text, m: re.Match[str]) -> str:
    """The only attacking creature. [CR 506.5]"""
    of = {"it": t.it, "~": "This"}.get(m[1], "Host(This)")
    if not of:
        raise Refused(m[0])
    return f"AllOf([Is({of}, [Attacking]), Not(Exists([Attacking, Not(Among({of}))]))])"


# ---- Numbers ----


@more("each", r"(.+?) you already control")
def already(t: Text, m: re.Match[str]) -> str:
    """Before what is entering now. [CR 614.12]"""
    return f"Count(All({listing(t.filters(m[1] + ' you control'))}))"


@more("each", r"(opponent|player) who (lost|gained) life this turn")
def who_lost(t: Text, m: re.Match[str]) -> str:
    verb = "LosesLife" if m[2] == "lost" else "GainsLife"
    return f"Count(All([{m[1].title()}, Happened(when: {verb}(who: Players), to: Player)]))"


@more("each", r"([^,.]+?) that entered(?: the battlefield)? under your control this turn")
@more(
    "value",
    r"the number of ([^,.]+?) that entered(?: the battlefield)? under your control this turn",
)
def entered_yours(t: Text, m: re.Match[str]) -> str:
    """Whatever has become of them. [CR 608.2i]"""
    return f"HowOften(when: {t.moved_then(m[1], 'to: Battlefield', True)})"


# ---- This and others ----


@clause(r"~ and (.+?) ((?:have|get|gain) [^.]+)")
def this_and_others(p: Parser, m: re.Match[str]) -> list[str]:
    from mtg_cards.parse import say

    said = say(Text(p), m[2])
    if said.rules or said.own or re.search(r"\b(?:it|its|their|they)\b", m[2]):
        raise Refused(m[0])
    what = [f"OneOf([This, {all_of(creatures(p, m[1]))}])"]
    return [f"Static(what: {listing(what)}, does: {listing(said.does)})"]


@more("filters", r"(.+?) (?:that are|that's) ([A-Z][a-z]+) and/or tokens")
def kind_or_tokens(t: Text, m: re.Match[str], zone: str | None) -> list[str]:
    if zone == "card":
        raise Refused(m[0])
    return [*t.filters(m[1], zone), f"OneOf([{t.subtype(m[2])}, Token])"]
