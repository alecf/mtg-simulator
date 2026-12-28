"""Rare wordings of events and conditions, each for a few cards."""

from __future__ import annotations

import re

from ..parse import (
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
    rule,
)
from .costs_change import chosen_name
from .triggers import n_of, of_spell, subject
from .triggers_delayed import done, kept

#: Nothing is like this: with it, `AnyOf` counts everything that happens at once as one event,
#: where damage alone would be one for each player who is dealt some.
NEVER = "Casts(who: You, what: [Spell, Not(Spell)])"
COLORS = ("White", "Blue", "Black", "Red", "Green")


# ---- Kinds of things ----


def suspected(t: Text, m: re.Match[str]) -> list[str]:
    return [*t.filters(m[1]), "Designated(Suspected)"]


@more("filters", r"(\w+), (\w+), (\w+) permanent, or (\w+) permanent")
def any_of_four(t: Text, m: re.Match[str]) -> list[str]:
    kinds = [t.filters(m[1]), t.filters(m[2]), *(t.filters(f"{m[i]} permanent") for i in (3, 4))]
    return [one_of([all_of(k) for k in kinds])]


@of_spell(r"with the chosen name")
def spell_of_chosen_name(t: Text, m: re.Match[str]) -> list[str]:
    return [chosen_name(t)]


@of_spell(r"with (doctor's companion)")
def spell_of_companion(t: Text, m: re.Match[str]) -> list[str]:
    return ["Has(DoctorsCompanion)"]


# ---- What happens ----


@more("event", r"(an? .+?) with power equal to its toughness (enters|attacks|dies)")
def as_strong_as_tough_does(t: Text, m: re.Match[str]) -> str:
    when = t.event(f"{m[1]} {m[2]}")
    if t.it != "Triggering" or t.together:
        raise Refused(m[0])
    t.provided.append("Compare(Power(Triggering), Eq, Toughness(Triggering))")
    return when


@more("event", r"a creature deals combat damage to its owner")
def hits_its_owner(t: Text, m: re.Match[str]) -> str:
    t.provided.append("Is(TriggeringPlayer, [Among(Owner(Triggering))])")
    t.much, t.that_player = "TriggeringAmount", "TriggeringPlayer"
    return "Damage(source: [Type(Creature)], to: [Player], combat_only: true)"


@more(
    "event",
    r"(one or more .+?) deal combat damage to one or more (players|(?:of )?your opponents|opponents)",
)
def hit_players(t: Text, m: re.Match[str]) -> str:
    """Once, whoever is dealt damage."""
    s = subject(t, m[1])
    if s.least > 1:
        raise Refused(m[0])
    t.together, t.it = True, None
    whom = "Player" if m[2] == "players" else "Opponent"
    return f"AnyOf([Damage(source: {listing(s.what)}, to: [{whom}], combat_only: true), {NEVER}])"


@more("event", r"one or more of your opponents are dealt combat damage")
def opponents_hit(t: Text, m: re.Match[str]) -> str:
    t.together, t.it = True, None
    return f"AnyOf([Damage(source: [], to: [Opponent], combat_only: true), {NEVER}])"


@line_rule(
    r"Whenever your opponents are dealt combat damage, if any of that damage was dealt by "
    r"(an? [^,]+), (.+)"
)
def if_any_was(p: Parser, m: re.Match[str]) -> list[str]:
    what = m[1].partition(" ")[2]
    return [
        Text(p).trigger(
            f"Whenever one or more {what}s deal combat damage to one or more of your opponents, {m[2]}"
        )
    ]


@more("event", r"a creature (blocks|becomes blocked by) a creature with lesser power")
def meets_a_weaker(t: Text, m: re.Match[str]) -> str:
    t.provided.append("Compare(Power(TriggeringOther), Lt, Power(Triggering))")
    t.it, t.that_other = None, "TriggeringOther"
    if m[1] == "blocks":
        return "Blocks(what: [Type(Creature)], whom: [Type(Creature)], each: true)"
    return "BecomesBlocked(what: [Type(Creature)], by: [Type(Creature)], each: true)"


@more("thing", r"the (blocking|attacking) creature")
def which_of_the_two(t: Text, m: re.Match[str]) -> str:
    sort = {"blocking": "BecomesBlocked(", "attacking": "Blocks("}[m[1]]
    if not t.when.startswith(sort) or "each: true" not in t.when:
        raise Refused(m[0])
    return "TriggeringOther"


@more("event", r"~ or a creature it's paired with is dealt damage")
def pair_is_dealt(t: Text, m: re.Match[str]) -> str:
    t.much, t.it = "TriggeringAmount", None
    return "Damage(source: [], to: [OneOf([This, Among(PairedWith(This))])])"


@more("event", r"an? (.+?) exploits an? (nontoken creature)")
def exploits_such(t: Text, m: re.Match[str]) -> str:
    t.it = None
    what = listing(t.filters(m[1]))
    return f"Does(act: Exploit, what: {what}, to: {listing(t.filters(m[2]))})"


@more("event", rf"~ and at least ({NUM}) ([A-Z]\w+) attack")
def attacks_with_several(t: Text, m: re.Match[str]) -> str:
    kind = t.subtype(m[2])
    t.provided.append(f"Compare(Count(All([{kind}, Attacking, Other])), Ge, N({n_of(m[1])}))")
    t.it = "This"
    return "Attacks(what: [This])"


@more("event", r"all non-([A-Z]\w+) creatures you control attack")
def all_attack(t: Text, m: re.Match[str]) -> str:
    kind = f"Not({t.subtype(m[1])})"
    left = f"[Type(Creature), {kind}, ControlledBy(You), Not(Attacking)]"
    t.provided.append(f"Not(Exists({left}))")
    t.it = None
    return f"AttacksWith(who: You, what: [{kind}])"


@more(
    "event",
    r"~ attacks while you control another creature with an? ([A-Z]\w+) attached to it",
)
def attacks_as_another_has(t: Text, m: re.Match[str]) -> str:
    worn = f"Among(Host(All([{t.subtype(m[1])}])))"
    t.provided.append(f"Exists([Type(Creature), {worn}, ControlledBy(You), Other])")
    t.it = "This"
    return "Attacks(what: [This])"


@more("event", r"this card is put into your hand from your graveyard")
def comes_back_to_hand(t: Text, m: re.Match[str]) -> str:
    t.works_in, t.it = "Graveyard", "This"
    return "Moves(what: [This], from: Graveyard, to: Hand)"


@more("event", r"you play a card with two or more card types")
def plays_of_two_types(t: Text, m: re.Match[str]) -> str:
    when = t.event("you play a card")
    t.provided.append("Compare(TypesAmong(Triggering), Ge, N(2))")
    return when


@line_rule(r"Whenever an opponent discards a card or mills one or more cards, ([^\"]+)")
def discards_or_mills(p: Parser, m: re.Match[str]) -> list[str]:
    if re.search(r"\b(?:that|those|it|they)\b", m[1]):
        raise Refused(m[0])
    return [
        Text(p).trigger(f"Whenever an opponent {what}, {m[1]}")
        for what in ("discards a card", "mills one or more cards")
    ]


# ---- What has to be so ----


@more("condition", r"you (control|don't control) an? (creature|permanent) named (.*~.*)")
def named_after_this(t: Text, m: re.Match[str]) -> str:
    kind = ["Type(Creature)"] if m[2] == "creature" else []
    name = m[3].replace("~", t.cards.name)
    found = f"Exists({listing([*kind, f'Named({chr(34)}{name}{chr(34)})', 'ControlledBy(You)'])})"
    return found if m[1] == "control" else f"Not({found})"


# ---- After this turn's combat ----


@rule(
    r"at this turn's next end of combat, destroy all creatures that (blocked or )?were blocked by "
    r"(?:it|that creature) this turn"
)
def those_that_fought(t: Text, m: re.Match[str]) -> list[str]:
    [note], (it,) = kept(t, t.thing("it"))
    sorts = [f"BecomesBlocked(what: [Type(Creature)], by: [Among({it})], each: true)"]
    if m[1]:
        sorts.insert(0, f"Blocks(what: [Type(Creature)], whom: [Among({it})], each: true)")
    fought = one_of([f"Happened(when: {s})" for s in sorts])
    done(t)
    return [
        note,
        "Delayed(this_turn: true, next: true, ability: (when: Step(step: EndCombat, whose: Players), "
        f"body: (effects: [Destroy(All([Type(Creature), {fought}]))])))",
    ]


# ---- One card each, but played often ----


PERMANENTS = ("Artifact", "Battle", "Creature", "Enchantment", "Land", "Planeswalker")


@more("condition", rf"it was crewed by exactly ({NUM}) creatures")
def crewed_by(t: Text, m: re.Match[str]) -> str:
    if "BecomeCrewed" not in (t.when or ""):
        raise Refused(m[0])
    # As many as were tapped, wherever they are by now.
    return f"Compare(TriggeringAmount, Eq, {number(m[1])})"


def worn(t: Text, m: re.Match[str]) -> str:
    return "Exists([Type(Creature), Among(Host(Host(This)))])"
