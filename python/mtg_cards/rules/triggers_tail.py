"""Rare wordings of events and conditions, each for a few cards."""

from __future__ import annotations

import re
from itertools import combinations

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
    rule,
)
from .costs_change import chosen_name
from .triggers import (
    FROM_ANYWHERE,
    n_of,
    of_spell,
    subject,
    those_at_once,
)
from .triggers_delayed import done, kept

#: Nothing is like this: with it, `AnyOf` counts everything that happens at once as one event,
#: where damage alone would be one for each player who is dealt some.
NEVER = "Casts(who: You, what: [Spell, Not(Spell)])"
COLORS = ("White", "Blue", "Black", "Red", "Green")


# ---- Kinds of things ----


@more(
    "filters",
    r"(nontoken|attacking) ([A-Z]\w+) or ([A-Z]\w+)(?: (you control|an opponent controls))?",
)
def either_with(t: Text, m: re.Match[str]) -> list[str]:
    kinds = one_of([t.subtype(w) for w in (m[2], m[3])])
    whose = {"you control": "You", "an opponent controls": "Opponents"}.get(m[4] or "")
    first = "Not(Token)" if m[1] == "nontoken" else "Attacking"
    return [first, kinds, *([f"ControlledBy({whose})"] if whose else [])]


@more("filters", r"(.+) your team controls")
def of_the_team(t: Text, m: re.Match[str]) -> list[str]:
    return [*t.filters(m[1]), "ControlledBy(Team)"]


@more("filters", r"suspected (creatures?(?: you control)?)")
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


@more("event", r"a source of the chosen color deals damage to (you|~)")
def of_chosen_color_hits(t: Text, m: re.Match[str]) -> str:
    whom = "Among(You)" if m[1] == "you" else "This"
    t.much = "TriggeringAmount"
    return f'Damage(source: [Chosen("{t.chosen("color")}")], to: [{whom}])'


@more("event", r"a source you control other than ~ deals damage to an opponent")
def another_source_hits(t: Text, m: re.Match[str]) -> str:
    t.much, t.that_player = "TriggeringAmount", "TriggeringPlayer"
    return "Damage(source: [ControlledBy(You), Other], to: [Opponent])"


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


@more("event", r"one or more cards are put into a library from anywhere")
def into_a_library(t: Text, m: re.Match[str]) -> str:
    t.together, t.it = True, None
    zones = [z for z in FROM_ANYWHERE if z != "Library"]
    moves = (f"Moves(what: [Not(Token)], from: {z}, to: Library)" for z in zones)
    return f"AnyOf({listing(moves)})"


@more(
    "event",
    r"(an? .+?) that was turned face up this turn deals combat damage to a player",
)
def shown_and_hits(t: Text, m: re.Match[str]) -> str:
    when = t.event(f"{m[1]} deals combat damage to a player")
    if t.it != "Triggering":
        raise Refused(m[0])
    shown = "TurnedFaceUp(what: [Among(Triggering)])"
    t.provided.append(f"Happened(when: {shown})")
    return when


@more("event", r"~ (blocks or becomes blocked by) a creature that has been dealt damage this turn")
def meets_the_hurt(t: Text, m: re.Match[str]) -> str:
    when = t.event(f"~ {m[1]} a creature")
    t.provided.append("Happened(when: Damage(source: [], to: [Among(TriggeringOther)]))")
    return when


@more("event", r"you play a card with two or more card types")
def plays_of_two_types(t: Text, m: re.Match[str]) -> str:
    when = t.event("you play a card")
    t.provided.append("Compare(TypesAmong(Triggering), Ge, N(2))")
    return when


@more("event", r"you cast an? (\w+) spell or (creature) spell with doctor's companion")
def of_the_doctor(t: Text, m: re.Match[str]) -> str:
    other = all_of([*t.noun(m[2], card=True), "Has(DoctorsCompanion)"])
    t.it = "Triggering"
    return f"Casts(who: You, what: [{one_of([t.subtype(m[1]), other])}])"


@line_rule(r"Whenever an opponent discards a card or mills one or more cards, ([^\"]+)")
def discards_or_mills(p: Parser, m: re.Match[str]) -> list[str]:
    if re.search(r"\b(?:that|those|it|they)\b", m[1]):
        raise Refused(m[0])
    return [
        Text(p).trigger(f"Whenever an opponent {what}, {m[1]}")
        for what in ("discards a card", "mills one or more cards")
    ]


@more(
    "event", r"another creature becomes the target of an ability of (a land you control named .+)"
)
def targeted_by_ability_of(t: Text, m: re.Match[str]) -> str:
    by = listing(["Not(Spell)", f"SourceIs({listing(t.filters(m[1].partition(' ')[2]))})"])
    t.it = "Triggering"
    return f"Targeted(what: [Type(Creature), In(Battlefield), Other], by: {by})"


# ---- What has to be so ----


@more("condition", r"defending player is poisoned")
def they_are_poisoned(t: Text, m: re.Match[str]) -> str:
    return 'Is(Defender, [CounterCount("poison", Ge, N(1))])'


@more("condition", r"you have a full party")
def full_party(t: Text, m: re.Match[str]) -> str:
    return "Compare(Party(You), Ge, N(4))"


@more("condition", r"it has a single target")
def with_one_target(t: Text, m: re.Match[str]) -> str:
    if not re.fullmatch(r"Casts\(.*\)", t.when):
        raise Refused(m[0])
    return "Is(Triggering, [TargetCount(Eq, 1)])"


@more("condition", rf"({NUM}) or more colors of mana were spent to cast (?:it|~|this spell)")
def so_many_colors(t: Text, m: re.Match[str]) -> str:
    if t.it not in (None, "This"):
        raise Refused(m[0])
    return f"Compare(ColorsSpent, Ge, {number(m[1])})"


@more(
    "condition",
    rf"at least ({NUM}) mana of the same color was spent to cast (?:it|~|this spell)",
)
def adamant(t: Text, m: re.Match[str]) -> str:
    """Any color. Colorless isn't one. [CR 105.1]"""
    if t.it not in (None, "This"):
        raise Refused(m[0])
    n = number(m[1])
    return f"AnyOf({listing(f'Compare(ManaSpent({c}), Ge, {n})' for c in COLORS)})"


@more("condition", r"you cast it from anywhere other than your hand")
def cast_from_elsewhere(t: Text, m: re.Match[str]) -> str:
    if t.it != "This" or t.when != "Moves(what: [This], to: Battlefield)":
        raise Refused(m[0])
    return "AllOf([WasCast(You), Not(WasCastFrom(Hand))])"


@more("condition", r"you (control|don't control) an? (creature|permanent) named (.*~.*)")
def named_after_this(t: Text, m: re.Match[str]) -> str:
    kind = ["Type(Creature)"] if m[2] == "creature" else []
    name = m[3].replace("~", t.cards.name)
    found = f"Exists({listing([*kind, f'Named({chr(34)}{name}{chr(34)})', 'ControlledBy(You)'])})"
    return found if m[1] == "control" else f"Not({found})"


@more(
    "condition",
    r"(white|blue|black|red|green) is the most common color among all permanents or is tied for "
    r"most common",
)
def most_common(t: Text, m: re.Match[str]) -> str:
    this = f"Count(All([In(Battlefield), Color({m[1].title()})]))"
    rest = [c for c in COLORS if c != m[1].title()]
    return "AllOf({})".format(
        listing(f"Compare({this}, Ge, Count(All([In(Battlefield), Color({c})])))" for c in rest)
    )


# ---- Several conditions, each for something else ----


@line_rule(r"~ (has|gets) ([^\"]+? as long as you control [^,\"]+(?:, (?:has |gets )?[^,\"]+ as long as you "
           r"control [^,\"]+)+), and (.+? as long as you control [^,\"]+)\.")  # fmt: skip
def each_as_long_as(p: Parser, m: re.Match[str]) -> list[str]:
    """ "~ has trample as long as you control a Beast, haste as long as you control a Goblin"."""
    out, verb = [], m[1]
    for part in [*m[2].split(", "), m[3]]:
        if n := re.match(r"(has|gets) ", part):
            verb, part = n[1], part[n.end() :]
        out += p.static(f"~ {verb} {part}.")
    return out


@line_rule(r"(Each untapped creature you control gets [^\"]+?) as long as it's not attacking\.")
def while_not_attacking(p: Parser, m: re.Match[str]) -> list[str]:
    [found] = p.static(f"{m[1]}.")
    if found.count("what: [") != 1 or "only_if" in found:
        raise Refused(m[0])
    return [found.replace("what: [", "what: [Not(Attacking), ", 1)]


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


@more("event", r"(a player|an opponent) mills one or more (.*?)cards")
def mills_some(t: Text, m: re.Match[str]) -> str:
    what = t.noun(m[2].strip(), card=True) if m[2] else []
    t.that_player, t.it, t.together = "TriggeringPlayer", None, True
    those_at_once(t, True)
    who = "Players" if m[1] == "a player" else "Opponents"
    return f"Mills(who: {who}{f', what: {listing(what)}' if what else ''})"


@more("condition", r"(it|~)(?:'s| is) blocking or blocked by an? (.+)")
def fights_one(t: Text, m: re.Match[str]) -> str:
    those = f"All({listing(['Type(Creature)', *t.filters(m[2])])})"
    who = t.thing(m[1])
    return f"Is({who}, [OneOf([BlockingWhat({those}), BlockedByWhat({those})])])"


PERMANENTS = ("Artifact", "Battle", "Creature", "Enchantment", "Land", "Planeswalker")


@more("condition", r"there are four or more permanent types among cards in your graveyard")
def permanent_types(t: Text, m: re.Match[str]) -> str:
    """Four of the six. What else such a card is doesn't count. [CR 110.4]"""
    has = {k: f"Exists([Type({k}), In(Graveyard), OwnedBy(You)])" for k in PERMANENTS}
    every = (f"AllOf({listing(has[k] for k in four)})" for four in combinations(PERMANENTS, 4))
    return f"AnyOf({listing(every)})"


@more("condition", rf"it was crewed by exactly ({NUM}) creatures")
def crewed_by(t: Text, m: re.Match[str]) -> str:
    if "BecomeCrewed" not in (t.when or ""):
        raise Refused(m[0])
    return f"Compare(Count(All([Type(Creature), TappedFor(Crew, This)])), Eq, {number(m[1])})"


@more("condition", r"it entered from your graveyard or you cast it from your graveyard")
def from_your_graveyard(t: Text, m: re.Match[str]) -> str:
    if t.it != "This" or t.when != "Moves(what: [This], to: Battlefield)":
        raise Refused(m[0])
    came = "Happened(when: Moves(what: [OwnedBy(You)], from: Graveyard, to: Battlefield))"
    cast = "AllOf([WasCast(You), WasCastFrom(Graveyard), Is(This, [OwnedBy(You)])])"
    return f"AnyOf([Is(This, [{came}]), {cast}])"


@more("condition", r"that player is the monarch")
def the_monarch_is(t: Text, m: re.Match[str]) -> str:
    return f"Exists([Player, Among({t.player('that player')}), Holds(Monarch)])"


@more("condition", r"enchanted Equipment is attached to a creature")
def worn(t: Text, m: re.Match[str]) -> str:
    return "Exists([Type(Creature), Among(Host(Host(This)))])"


@more(
    "condition",
    rf"there are (\w+(?:-\w+)?) or more ({COUNTERS}) counters among ([A-Z]\w+)s you control",
)
def counters_among(t: Text, m: re.Match[str]) -> str:
    those = f"All([{t.subtype(m[3])}, ControlledBy(You)])"
    return f'Compare(Counters("{m[2]}", {those}), Ge, {number(m[1])})'


@more("event", r"you exert an? (creature)")
def exerts(t: Text, m: re.Match[str]) -> str:
    t.it = "Triggering"
    return "Does(act: Exert, who: You, what: [Type(Creature)])"
