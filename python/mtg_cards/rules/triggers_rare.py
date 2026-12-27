"""Events and conditions that only a few cards each ask about."""

from __future__ import annotations

import re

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
from .triggers import DURING, SOMEBODY
from .triggers_delayed import also

WALKERS = "[Type(Planeswalker), ControlledBy(You)]"
KNOWN = "Blood|Treasure|Clue|Food|Map|Junk|Powerstone|Gold|Shard|Lander"


# ---- Kinds of things ----


@more("filters", rf"({KNOWN}) tokens?(?: (you control|an opponent controls))?")
def known_tokens(t: Text, m: re.Match[str]) -> list[str]:
    whose = {
        "you control": ["ControlledBy(You)"],
        "an opponent controls": ["ControlledBy(Opponents)"],
    }
    return [f'Subtype("{m[1]}")', "Token", *(whose[m[2]] if m[2] else [])]


@more("filters", r"non(artifact|creature|land) tokens?( you control)?")
def tokens_that_are_not(t: Text, m: re.Match[str]) -> list[str]:
    return [f"Not(Type({m[1].title()}))", "Token", *(["ControlledBy(You)"] if m[2] else [])]


@more("filters", r"goaded attacking or blocking creatures?")
def goaded_in_combat(t: Text, m: re.Match[str]) -> list[str]:
    return ["Type(Creature)", "Goaded", "OneOf([Attacking, Blocking])"]


@more(
    "filters",
    r"(creatures?(?: you control| an opponent controls)?) with power equal to its toughness",
)
def as_strong_as_tough(t: Text, m: re.Match[str]) -> list[str]:
    raise Refused(m[0])  # Only "greater than" can be asked of each of them.


@more(
    "filters",
    r"permanents?( you control)? of the chosen type|permanents? you control of the chosen type",
)
def mine_of_chosen_type(t: Text, m: re.Match[str]) -> list[str]:
    return [f'Chosen("{t.chosen("type")}")', "ControlledBy(You)"]


@more("filters", r"(creatures?(?: you control)?) with base power and toughness (\d+)/(\d+)")
def of_base_size(t: Text, m: re.Match[str]) -> list[str]:
    return [*t.filters(m[1]), f"BasePower(Eq, N({m[2]}))", f"BaseToughness(Eq, N({m[3]}))"]


@more("filters", r"enchanted creature or enchantment creature you control")
def enchanted_or_enchantment(t: Text, m: re.Match[str]) -> list[str]:
    either = 'OneOf([Type(Enchantment), Among(Host(All([Subtype("Aura")])))])'
    return ["Type(Creature)", either, "ControlledBy(You)"]


@more("filters", r"(permanents?|creatures?) owned by another player")
def of_another_owner(t: Text, m: re.Match[str]) -> list[str]:
    return [*(["Type(Creature)"] if m[1].startswith("c") else []), "Not(OwnedBy(You))"]


# ---- What happens ----


@more("event", r"damage that would be dealt to (you|~) is prevented")
def is_prevented(t: Text, m: re.Match[str]) -> str:
    t.it, t.much = None, "TriggeringAmount"
    return f"Prevented(to: [{'Among(You)' if m[1] == 'you' else 'This'}])"


@more("event", r"combat damage is dealt to (you|~)")
def is_dealt_to(t: Text, m: re.Match[str]) -> str:
    return t.event("you're dealt combat damage" if m[1] == "you" else "~ is dealt combat damage")


@more(
    "event",
    r"an opponent attacks (?:one or more planeswalkers|(a planeswalker)) you control(?: with one or more creatures)?",
)
def attacks_walkers(t: Text, m: re.Match[str]) -> str:
    t.that_player, t.it = "TriggeringPlayer", None
    if m[1]:
        return f"AttacksWith(who: Opponents, whom: {WALKERS})"
    return f"AttacksWith(who: Opponents, what: [AttackingWhom(All({WALKERS}))])"


@more("event", r"one or more of your opponents are attacked")
def any_opponent_attacked(t: Text, m: re.Match[str]) -> str:
    t.that_player = t.it = None
    return "AttacksWith(who: Players, what: [AttackingWhom(Opponents)])"


@more("event", r"you lose control of ~")
def lost_this(t: Text, m: re.Match[str]) -> str:
    t.it = None
    return "LosesControl(who: You, what: [This])"


@more("event", r"the beginning of the monarch's (upkeep|end step)")
def step_of_monarch(t: Text, m: re.Match[str]) -> str:
    t.that_player = "TriggeringPlayer"
    step = "Upkeep" if m[1] == "upkeep" else "End"
    return f"Step(step: {step}, whose: All([Player, Holds(Monarch)]))"


@more("event", r"the beginning of the chosen player's (upkeep|end step|draw step)")
def step_of_chosen(t: Text, m: re.Match[str]) -> str:
    who, t.that_player = t.player("the chosen player"), "TriggeringPlayer"
    step = {"upkeep": "Upkeep", "end step": "End", "draw step": "Draw"}[m[1]]
    return f"Step(step: {step}, whose: {who})"


@more("event", r"the chosen player (casts an? .+|draws a card|attacks)")
def chosen_does(t: Text, m: re.Match[str]) -> str:
    who = t.player("the chosen player")
    when = t.event(f"an opponent {m[1]}")
    if when.count("Opponents") != 1:
        raise Refused(m[0])
    t.that_player = "TriggeringPlayer"
    return when.replace("Opponents", who)


@more("event", r"(an? .+?) dies while this card is in your graveyard")
def dies_as_this_is_buried(t: Text, m: re.Match[str]) -> str:
    when = t.event(f"{m[1]} dies")
    if t.works_in:
        raise Refused(m[0])
    t.works_in, t.it, t.moved = "Graveyard", None, False
    return when


@more("event", r"~ and at least one ([A-Z]\w+) attack")
def attack_together(t: Text, m: re.Match[str]) -> str:
    t.it = "This"
    return f"Attacks(what: [This], with: [{t.subtype(m[1])}])"


@line_rule(r"When you cast or cycle ~, (.+)")
def cast_or_cycle(p: Parser, m: re.Match[str]) -> list[str]:
    return [
        Text(p).trigger(f"When you cast this spell, {m[1]}"),
        Text(p).trigger(f"When you cycle this card, {m[1]}"),
    ]


@line_rule(
    r"At the beginning of (your upkeep|your end step|the end step), if ~ is in your graveyard or on the battlefield, (.+)"
)
def buried_or_there(p: Parser, m: re.Match[str]) -> list[str]:
    if "~" in m[2] or "this card" in m[2]:
        raise Refused(m[0])
    found = Text(p).trigger(f"At the beginning of {m[1]}, {m[2]}")
    return [
        also(found, "only_if: Exists([This])"),
        also(found, "only_if: Is(This, [In(Graveyard)]), zone: Graveyard"),
    ]


@line_rule(
    r"(.+): Return ~ to its owner's hand\. Activate only if ~ is on the battlefield or in your graveyard\."
)
def returns_from_either(p: Parser, m: re.Match[str]) -> list[str]:
    [there] = p.activated(f"{m[1]}: Return ~ to its owner's hand.")
    if (
        not there.startswith("Activated(")
        or "zone:" in there
        or "This" in there.partition("body")[0]
    ):
        raise Refused(m[0])
    return [there, there.replace("Activated(", "Activated(zone: Graveyard, ", 1)]


# ---- Which of two it is ----

EACH = re.compile(
    r"(?:Damage\(source: \[(?P<a>.*?)\], to: \[(?P<b>.*?)\]|"
    r"(?:Blocks|BecomesBlocked)\(what: \[(?P<c>.*?)\], (?:whom|by): \[(?P<d>.*?)\], each: true)[^\[]*?\)"
)


@more("thing", r"that (creature|[A-Z]\w+|planeswalker|permanent)|the other creature")
def the_other_party(t: Text, m: re.Match[str]) -> str:
    """ "Whenever a Warrior you control deals combat damage to a creature, destroy that creature": the
    first one would be "that Warrior"."""
    whens = re.split(
        r"(?<=\)), (?=[A-Z][a-z]\w*\((?:what|source): )",
        t.when.removeprefix("AnyOf([").removesuffix("])"),
    )
    if any(t.targets) or t.made or t.gone:
        raise Refused(m[0])
    for when in whens:
        n = EACH.fullmatch(when)
        if not n:
            raise Refused(m[0])
        one, other = n["a"] if n["a"] is not None else n["c"], n["b"] or n["d"] or ""
        if m[0] == "the other creature":
            if n["d"] is None:
                raise Refused(m[0])
            continue
        kind = f"Type({m[1].title()})" if m[1].islower() else f'Subtype("{m[1]}")'
        if kind not in other.split(", ") or kind in one:
            raise Refused(m[0])
    return "TriggeringOther"


# ---- What has to be so ----


@more("condition", r"an? (.+?) entered the battlefield under an opponent's control this turn")
def entered_there(t: Text, m: re.Match[str]) -> str:
    what = [*t.filters(m[1]), "ControlledBy(Opponents)"]
    return f"Happened(when: Moves(what: {listing(what)}, to: Battlefield))"


@more("condition", r"you cast it during your main phase")
def cast_in_main_phase(t: Text, m: re.Match[str]) -> str:
    """What was cast in a main phase resolves before that can end. [CR 500.2]"""
    if t.when != "Moves(what: [This], to: Battlefield)":
        raise Refused(m[0])
    return f"AllOf([WasCast(You), {DURING['your main phase']}])"


@more("condition", r"(?:it|they|~)(?:'s| is|'re| are) not a token")
def no_token(t: Text, m: re.Match[str]) -> str:
    if t.it != "This" and "~" not in m[0]:
        raise Refused(m[0])
    return "Not(Is(This, [Token]))"


@more("condition", r"it's attacking its owner or a permanent its owner controls")
def attacks_its_owner(t: Text, m: re.Match[str]) -> str:
    one = t.the("it")
    owner = f"Owner({one})"
    return f"Is({one}, [AttackingWhom(Each([{owner}, All([In(Battlefield), ControlledBy({owner})])]))])"


@more("condition", r"that creature was dealt excess damage this turn")
def had_excess(t: Text, m: re.Match[str]) -> str:
    if t.that_other != "TriggeringOther":
        raise Refused(m[0])
    return "Happened(when: Excess(what: [Among(TriggeringOther)]))"


@more("condition", r"they were attacked this turn by an? ([A-Z]\w+) you controlled")
def were_attacked_by(t: Text, m: re.Match[str]) -> str:
    whom = t.player("that player")
    what = [t.subtype(m[1]), "ControlledBy(You)"]
    return f"Happened(when: Attacks(what: {listing(what)}, whom: [Among({whom})]))"


@more("condition", r"an? ([A-Z]\w+) crewed it this turn")
def crewed_by(t: Text, m: re.Match[str]) -> str:
    if t.it != "This":
        raise Refused(m[0])
    return f"Happened(when: Does(act: Crew, what: [{t.subtype(m[1])}], to: [This]))"


@more("condition", r"(?:it|~) attacked (?:(or blocked)|an? (battle|planeswalker)) this turn")
def fought_this_turn(t: Text, m: re.Match[str]) -> str:
    if t.it not in (None, "This"):
        raise Refused(m[0])
    if m[2]:
        return f"Happened(when: Attacks(what: [This], whom: [Type({m[2].title()})]))"
    return "AnyOf([Happened(when: Attacks(what: [This])), Happened(when: Blocks(what: [This]))])"


@more("condition", r"(?:it|~) was blocked this turn")
def was_blocked(t: Text, m: re.Match[str]) -> str:
    if t.it != "This":
        raise Refused(m[0])
    return "Happened(when: BecomesBlocked(what: [This]))"


@more("condition", r"~ blocked or was blocked by an? (.+?) this turn")
def blocked_either_way(t: Text, m: re.Match[str]) -> str:
    those = listing(t.filters(m[1]))
    return (
        f"AnyOf([Happened(when: Blocks(what: [This], whom: {those}, each: true)), "
        f"Happened(when: BecomesBlocked(what: [This], by: {those}, each: true))])"
    )


@more("condition", rf"({NUM}) or more damage was dealt to it this turn")
def so_much_dealt_to_it(t: Text, m: re.Match[str]) -> str:
    if t.it != "This":
        raise Refused(m[0])
    return f"Compare(HowMuch(when: Damage(source: [], to: [This])), Ge, {number(m[1])})"


@more("condition", rf"you were dealt ({NUM}) or more damage this turn")
def so_much_dealt_to_you(t: Text, m: re.Match[str]) -> str:
    return f"Compare(DamageTaken(You), Ge, {number(m[1])})"


@more("condition", r"equipped creature didn't deal combat damage to a creature this turn")
def host_hit_nothing(t: Text, m: re.Match[str]) -> str:
    hit = "Damage(source: [Among(Host(This))], to: [Type(Creature)], combat_only: true)"
    return f"Not(Happened(when: {hit}))"


@more("condition", rf"there (?:is|are) exactly ({NUM}) ({COUNTERS}) counters? on ~")
def exactly_so_many(t: Text, m: re.Match[str]) -> str:
    return f'Compare(Counters("{m[2]}", This), Eq, {number(m[1])})'


@more("condition", r"there are (\d+(?:,\d{3})+) or more (\w+) counters on ~")
def very_many(t: Text, m: re.Match[str]) -> str:
    return f'Compare(Counters("{m[2]}", This), Ge, N({m[1].replace(",", "")}))'


@more("condition", r"this card is the only (\w+) card in your graveyard")
def only_one_buried(t: Text, m: re.Match[str]) -> str:
    if t.works_in not in (None, "Graveyard") or not t.when:
        raise Refused(m[0])
    t.works_in = "Graveyard"
    what = [*t.noun(m[1], card=True), "In(Graveyard)", "OwnedBy(You)"]
    return f"AllOf([Is(This, {listing(what)}), Compare(Count(All({listing(what)})), Eq, N(1))])"


@more("condition", r"(an opponent|a player) cast an? (\w+) and/or (\w+) spell this turn")
def cast_either_color(t: Text, m: re.Match[str]) -> str:
    kinds = one_of([all_of(t.noun(w, card=True)) for w in (m[2], m[3])])
    return f"Happened(when: Casts(who: {SOMEBODY[m[1]]}, what: [{kinds}]))"


@more(
    "condition",
    rf"its mana value is equal to ({NUM}) plus the number of ({COUNTERS}) counters on ~",
)
def next_in_line(t: Text, m: re.Match[str]) -> str:
    so_far = f'Sum([{number(m[1])}, Counters("{m[2]}", This)])'
    return f"Compare(ManaValue({t.the('it')}), Eq, {so_far})"


@more("condition", r"you control each creature on the battlefield with the greatest power")
def all_the_strongest(t: Text, m: re.Match[str]) -> str:
    strongest = "Type(Creature), Power(Ge, Highest(Power, All([Type(Creature)])))"
    mine = f"Exists([{strongest}, ControlledBy(You)])"
    return f"AllOf([{mine}, Not(Exists([{strongest}, Not(ControlledBy(You))]))])"


@more(
    "condition",
    r"enchanted permanent is a creature with the greatest power among creatures on the battlefield",
)
def host_is_strongest(t: Text, m: re.Match[str]) -> str:
    return "Is(Host(This), [Type(Creature), Power(Ge, Highest(Power, All([Type(Creature)])))])"


@more("condition", r"you control a permanent named (.+?) or a permanent named (.+)")
def either_name(t: Text, m: re.Match[str]) -> str:
    names = one_of([f'Named("{n}")' for n in (m[1], m[2])])
    return f"Exists([{names}, ControlledBy(You)])"


@more("condition", r"defending player controls an enchantment or an enchanted permanent")
def they_have_enchantments(t: Text, m: re.Match[str]) -> str:
    either = 'OneOf([Type(Enchantment), Among(Host(All([Subtype("Aura")])))])'
    return f"Exists([{either}, ControlledBy(Defender)])"


@more("condition", r"defending player controls the most creatures or is tied for the most")
def they_have_most(t: Text, m: re.Match[str]) -> str:
    theirs = "Count(All([Type(Creature), ControlledBy(Defender)]))"
    return f"Not(Exists([Player, Controls([Type(Creature)], Gt, {theirs})]))"


@more("condition", rf"defending player has (an?|{NUM} or more) (\w+) counters?")
def they_have_counters(t: Text, m: re.Match[str]) -> str:
    n = "N(1)" if m[1] in ("a", "an") else number(m[1].partition(" ")[0])
    return f'Is(Defender, [CounterCount("{m[2]}", Ge, {n})])'


@more("condition", r"you control more (\w+) than (defending|attacking) player")
def more_than_they(t: Text, m: re.Match[str]) -> str:
    # A creature that could attack has a defender, one that could block an attacker.
    who = "Defender" if m[2] == "defending" else "AttackingPlayer"
    what = t.filters(m[1])
    mine, theirs = (f"Count(All({listing([*what, f'ControlledBy({w})'])}))" for w in ("You", who))
    return f"Compare({mine}, Gt, {theirs})"


@more("condition", rf"(at least )?({NUM})( or more)? creatures? (?:is|are) blocking (?:it|~)")
def so_many_block(t: Text, m: re.Match[str]) -> str:
    if bool(m[1]) == bool(m[3]) or t.it not in (None, "This"):
        raise Refused(m[0])
    return f"Compare(Count(All([Type(Creature), BlockingWhat(This)])), Ge, {number(m[2])})"


@more("condition", r"its controller controls (another creature|no other creatures)")
def host_has_company(t: Text, m: re.Match[str]) -> str:
    one = t.the("it")
    found = f"Exists([Type(Creature), ControlledBy(Controller({one})), Not(Among({one}))])"
    return found if m[1].startswith("another") else f"Not({found})"


@more("condition", r"it's paired with a creature with soulbond")
def paired_with_bond(t: Text, m: re.Match[str]) -> str:
    if t.it not in (None, "This"):
        raise Refused(m[0])
    return "Exists([Has(Soulbond), Among(PairedWith(This))])"


@more("condition", r"an? Giant, Wizard, or spell you controlled dealt damage to it this turn")
def dealt_by_yours(t: Text, m: re.Match[str]) -> str:
    if t.it != "Triggering":
        raise Refused(m[0])
    source = (
        'OneOf([Subtype("Giant"), Subtype("Wizard"), AllOf([In(Stack), Spell])]), ControlledBy(You)'
    )
    return f"Happened(when: Damage(source: [{source}], to: [Among(Triggering)]))"
