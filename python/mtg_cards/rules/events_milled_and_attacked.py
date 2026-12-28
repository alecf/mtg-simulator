"""More of what abilities wait for, and of what has to be so then: events of rarer kinds."""

from __future__ import annotations

import re
from contextlib import suppress

from ..parse import (
    COUNTERS,
    NUM,
    Parser,
    Refused,
    Text,
    all_of,
    line_rule,
    listing,
    more,
    number,
    one_of,
)
from .triggers import FROM_ANYWHERE, Subject, any_of, place, predicate, those_at_once

MINE_TO_ATTACK = "Each([You, All([Type(Planeswalker), ControlledBy(You)])])"


# ---- Kinds of things ----


@more("filters", r"(enchanted|equipped) creature(?:s|s?(?: (you control)))")
def with_attached(t: Text, m: re.Match[str]) -> list[str]:
    """Any that is. "Enchanted creature" alone is what the Aura that says it is attached to."""
    kind = "Aura" if m[1] == "enchanted" else "Equipment"
    mine = ["ControlledBy(You)"] if m[2] else []
    return ["Type(Creature)", f'Among(Host(All([Subtype("{kind}")])))', *mine]


@more("filters", r"creatures? you control with an? (legendary )?(Equipment|Aura) attached to it")
def with_one_attached(t: Text, m: re.Match[str]) -> list[str]:
    kind = [*(["Supertype(Legendary)"] if m[1] else []), f'Subtype("{m[2]}")']
    return ["Type(Creature)", f"Among(Host(All({listing(kind)})))", "ControlledBy(You)"]


@more("filters", r"(\d+)/(\d+) (creatures?(?: you control| an opponent controls)?)")
def of_this_size(t: Text, m: re.Match[str]) -> list[str]:
    return [*t.filters(m[3]), f"Power(Eq, N({m[1]}))", f"Toughness(Eq, N({m[2]}))"]


@more("filters", r"([A-Z]\w+(?:, [A-Z]\w+)+,? and/or [A-Z]\w+)( you control)?")
def of_several_types(t: Text, m: re.Match[str]) -> list[str]:
    names = re.sub(r"\bMice\b", "Mouse", m[1])
    kinds = [all_of(t.filters(s)) for s in re.split(r",? and/or |, ", names)]
    return [one_of(kinds), *(["ControlledBy(You)"] if m[2] else [])]


def outlaws(t: Text, m: re.Match[str]) -> list[str]:
    return ["Outlaw", *(["ControlledBy(You)"] if m[1] else [])]


def renowned(t: Text, m: re.Match[str]) -> list[str]:
    return [*t.filters(m[1]), "Designated(Renowned)"]


# ---- Two events with one effect ----


@line_rule(r"((?:When|Whenever) [^.\"]+?) and ((?:when|whenever) [^.\"]+?), (.+)")
def two_events(p: Parser, m: re.Match[str]) -> list[str]:
    """ "When you cast this spell and whenever ~ attacks": they work in different zones."""
    with suppress(Refused):
        return [Text(p).trigger(m[0])]  # A single ability, if one can say it.
    second = re.sub(
        r"^whenever you sacrifice it$|^when you sacrifice it$", "when you sacrifice ~", m[2]
    )
    if re.search(r" (?:it|that \w+)\b", second):
        raise Refused(m[0])
    made = [Text(p).trigger(f"{w[0].upper()}{w[1:]}, {m[3]}") for w in (m[1], second)]
    bodies = {x.partition("body: ")[2].partition(", zone: ")[0] for x in made}
    if len({re.sub(r"\)+$", "", b) for b in bodies}) > 1 or "Triggering" in str(bodies):
        raise Refused(m[0])
    if re.search(r"TimesResolved|per_turn|do_once", str(made)):
        raise Refused("counted together")  # It is one ability, whichever of them happens.
    return made


# ---- What a player does ----


@more("event", r"(an opponent|a player) who controls (an? [^,]+?) ((?:draws|gains|casts) .+)")
def one_who_controls(t: Text, m: re.Match[str]) -> str:
    when = t.event(f"{m[1]} {m[3]}")
    if t.that_player != "TriggeringPlayer":
        raise Refused(m[0])
    what = t.filters(m[2].partition(" ")[2])
    t.provided.append(f"Is(TriggeringPlayer, [Controls({listing(what)}, Ge, N(1))])")
    return when


@more(
    "event",
    r"(a player|an opponent) ((?:draws|casts) their (?:first|second|third) .+) during their turn",
)
def nth_in_own_turn(t: Text, m: re.Match[str]) -> str:
    when = t.event(f"{m[1]} {m[2]} each turn")
    t.provided.append("TurnOf(TriggeringPlayer)")
    return when


@more("event", r"an opponent attacks with creatures")
def they_attack(t: Text, m: re.Match[str]) -> str:
    t.that_player, t.group, t.it = "TriggeringPlayer", "Triggering", None
    return "AttacksWith(who: Opponents)"


@more(
    "condition",
    r"two or more of those creatures are attacking you and/or planeswalkers you control",
)
def two_attack_you(t: Text, m: re.Match[str]) -> str:
    if t.when != "AttacksWith(who: Opponents)":
        raise Refused(m[0])
    return f"Compare(Count(All([Type(Creature), AttackingWhom({MINE_TO_ATTACK})])), Ge, N(2))"


@more("event", r"an opponent attacks you and/or one or more planeswalkers you control")
def they_attack_yours(t: Text, m: re.Match[str]) -> str:
    # Once, whatever of yours they attack.
    t.that_player, t.it = "TriggeringPlayer", None
    return f"AttacksWith(who: Opponents, what: [AttackingWhom({MINE_TO_ATTACK})])"


@line_rule(
    r"Whenever (a player|an opponent) attacks ((?:one|one or more|another one) of your opponents), "
    r"([^\"]*\b(?:that|the) attacking player\b[^\"]*)"
)
def for_whoever_attacks(p: Parser, m: re.Match[str]) -> list[str]:
    """Here "that player" would be either of them, "that attacking player" isn't."""
    if re.search(r"\bthat (?:player|opponent)\b", m[3].replace("if that opponent has", "")):
        raise Refused(m[0])
    rest = re.sub(r"\b(?:that|the) attacking player\b", "that player", m[3])
    return [Text(p).trigger(f"Whenever {m[1]} as an attacker attacks {m[2]}, {rest}")]


@more("event", r"(a player|an opponent) as an attacker attacks (.+)")
def whoever_attacks(t: Text, m: re.Match[str]) -> str:
    when = t.event(f"{m[1]} attacks {m[2]}")
    if not when.startswith("AttacksWith("):
        raise Refused(m[0])
    t.that_player = "TriggeringPlayer"
    return when


@more("event", r"a player attacks one or more of your opponents")
def opponents_attacked(t: Text, m: re.Match[str]) -> str:
    t.that_player = t.it = None
    return "AttacksWith(who: Players, what: [AttackingWhom(Opponents)])"


@more("event", r"you create or sacrifice a token")
def token_comes_or_goes(t: Text, m: re.Match[str]) -> str:
    t.it = None
    return (
        "AnyOf([Moves(what: [Token, OwnedBy(You)], to: Battlefield), "
        "Sacrifices(who: You, what: [Token])])"
    )


@more("event", r"you or another (permanent|creature) you control becomes the target of (.+)")
def you_or_another(t: Text, m: re.Match[str]) -> str:
    when = t.event(f"you or a {m[1]} you control becomes the target of {m[2]}")
    mine = "ControlledBy(You)])"
    if t.it is not None or when.count(mine) != 1:
        raise Refused(m[0])
    return when.replace(mine, "ControlledBy(You), Other])")


# ---- What happens to things ----


@more("event", r"one or more (.*?)cards are milled")
def cards_milled(t: Text, m: re.Match[str]) -> str:
    what = t.noun(m[1].strip(), card=True) if m[1] else []
    t.together = True
    those_at_once(t, True)
    return f"Mills(who: Players{f', what: {listing(what)}' if what else ''})"


@more("value", r"the number of nonland cards milled this way")
def so_many_milled(t: Text, m: re.Match[str]) -> str:
    if t.when != "Mills(who: Players, what: [Not(Type(Land))])":
        raise Refused(m[0])
    return "Count(Triggering)"


@more(
    "event",
    r"one or more (.*?cards) are put into exile from ((?:your |the )?\w+) and/or ((?:your |the )?\w+)",
)
def exiled_from_either(t: Text, m: re.Match[str]) -> str:
    kind = m[1].removesuffix("cards").strip()
    what = [*(t.noun(kind, card=True) if kind else []), "Not(Token)"]
    moves = []
    for p in (m[2], m[3]):
        zone, whose = place(t, "a graveyard" if p == "graveyards" else p)
        moves.append(f"Moves(what: {listing([*what, *whose])}, from: {zone}, to: Exile)")
    t.together = t.moved = True
    those_at_once(t, True)
    return any_of(moves)


@predicate(r"enters from anywhere other than your hand")
def not_from_hand(t: Text, s: Subject, m: re.Match[str]) -> str:
    zones = [z for z in FROM_ANYWHERE if z not in ("Hand", "Battlefield")]
    w = listing(s.what)
    return any_of([f"Moves(what: {w}, from: {z}, to: Battlefield)" for z in zones])


@more("event", r"a player or permanent becomes the target of an ability you control")
def anything_targeted(t: Text, m: re.Match[str]) -> str:
    t.it = None
    return "Targeted(what: [OneOf([Player, In(Battlefield)])], by: [Not(Spell), ControlledBy(You)])"


@more(
    "event",
    r"an opponent casts an? (.*?spell) with the same name as a card in their graveyard",
)
def same_as_buried(t: Text, m: re.Match[str]) -> str:
    when = t.event(f"an opponent casts a {m[1]}")
    theirs = "All([In(Graveyard), OwnedBy(TriggeringPlayer)])"
    t.provided.append(f"Is(Triggering, [NameOf({theirs})])")
    return when


@line_rule(
    rf"Whenever (?:an? (?:({COUNTERS}) )?counter is put on|you put an? (?:({COUNTERS}) )?counter on) "
    r"([^.,]+), ([^\"\n]+ This ability triggers only once each turn\.)"
)
def one_of_the_counters(p: Parser, m: re.Match[str]) -> list[str]:
    """As it triggers once at most, it doesn't matter that there would be a trigger for each."""
    kind = m[1] or m[2]
    kind = f"{kind} " if kind else ""
    how = (
        "you put one or more {}counters on"
        if "you put" in m[0]
        else "one or more {}counters are put on"
    )
    if re.search(r"\b(?:that many|that much|it|that)\b", m[4].replace("This ability", "")):
        raise Refused(m[0])
    return [Text(p).trigger(f"Whenever {how.format(kind)} {m[3]}, {m[4]}")]


# ---- What has to be so ----


@more(
    "condition",
    r"it doesn't have the same name as another creature you control or a creature card in your graveyard",
)
def new_name(t: Text, m: re.Match[str]) -> str:
    if t.it != "Triggering" or t.moved:
        raise Refused(m[0])
    others = "All([Type(Creature), ControlledBy(You), Not(Among(Triggering))])"
    buried = "All([Type(Creature), In(Graveyard), OwnedBy(You)])"
    return f"Not(Is(Triggering, [NameOf(Each([{others}, {buried}]))]))"


@more("condition", rf"you control at least ({NUM}) other (.+)")
def others_than_that(t: Text, m: re.Match[str]) -> str:
    if t.it != "Triggering":
        raise Refused(m[0])
    what = [*t.filters(m[2]), "ControlledBy(You)", "Not(Among(Triggering))"]
    return f"Compare(Count(All({listing(what)})), Ge, {number(m[1])})"


@more("condition", r"it's attacking the player with the most life or tied for most life")
def attacks_the_richest(t: Text, m: re.Match[str]) -> str:
    most = "All([Player, Life(Ge, Highest(Life, Players))])"
    return f"Is({t.the('it')}, [AttackingWhom({most})])"


@more("condition", rf"it (has|had) no (?:({COUNTERS}) )?counters on it")
def without_counters(t: Text, m: re.Match[str]) -> str:
    if (m[1] == "had") != t.moved:
        raise Refused(m[0])
    one = t.the("it")
    return f"Not(Is({one}, [HasCounter({chr(34) + m[2] + chr(34) if m[2] else 'None'})]))"


@more("condition", r"it has (madness|mutate)")
def that_has_word(t: Text, m: re.Match[str]) -> str:
    one = re.fullmatch(r"(?:Casts|Discards)\(.*\)", t.when) and t.it is None and not t.together
    if t.it != "Triggering" and not one:
        raise Refused(m[0])
    return f"Is(Triggering, [Has({m[1].title()})])"


@more("condition", r"(?:~|they) (was|were|wasn't|weren't) an? (.+)")
def as_it_was(t: Text, m: re.Match[str]) -> str:
    """Of a permanent that has left, as it last was there. [CR 608.2h]"""
    if not t.moved or not t.when.startswith("Moves(what: [This], from: Battlefield"):
        raise Refused(m[0])
    found = f"Is(This, {listing(t.filters(m[2]))})"
    return found if m[1] in ("was", "were") else f"Not({found})"


@more("condition", r"an? (.+?) died under (your|an opponent's) control this turn")
def died_there(t: Text, m: re.Match[str]) -> str:
    what = [*t.filters(m[1]), f"ControlledBy({'You' if m[2] == 'your' else 'Opponents'})"]
    return f"Happened(when: Moves(what: {listing(what)}, from: Battlefield, to: Graveyard))"
