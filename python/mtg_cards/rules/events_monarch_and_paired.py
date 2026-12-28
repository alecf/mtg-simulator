"""Events and conditions that only a few cards each ask about."""

from __future__ import annotations

import re

from ..parse import NUM, Parser, Refused, Text, line_rule, listing, more, number
from .triggers import DURING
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


@more("filters", r"goaded attacking or blocking creatures?")
def goaded_in_combat(t: Text, m: re.Match[str]) -> list[str]:
    return ["Type(Creature)", "Goaded", "OneOf([Attacking, Blocking])"]


@more("filters", r"(permanents?|creatures?) owned by another player")
def of_another_owner(t: Text, m: re.Match[str]) -> list[str]:
    return [*(["Type(Creature)"] if m[1].startswith("c") else []), "Not(OwnedBy(You))"]


# ---- What happens ----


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


@more("event", r"you lose control of ~")
def lost_this(t: Text, m: re.Match[str]) -> str:
    t.it = None
    return "LosesControl(who: You, what: [This])"


@more("event", r"the beginning of the monarch's (upkeep|end step)")
def step_of_monarch(t: Text, m: re.Match[str]) -> str:
    t.that_player = "TriggeringPlayer"
    step = "Upkeep" if m[1] == "upkeep" else "End"
    return f"Step(step: {step}, whose: All([Player, Holds(Monarch)]))"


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


@more("condition", r"this card is the only (\w+) card in your graveyard")
def only_one_buried(t: Text, m: re.Match[str]) -> str:
    if t.works_in not in (None, "Graveyard") or not t.when:
        raise Refused(m[0])
    t.works_in = "Graveyard"
    what = [*t.noun(m[1], card=True), "In(Graveyard)", "OwnedBy(You)"]
    return f"AllOf([Is(This, {listing(what)}), Compare(Count(All({listing(what)})), Eq, N(1))])"


@more("condition", r"you control each creature on the battlefield with the greatest power")
def all_the_strongest(t: Text, m: re.Match[str]) -> str:
    strongest = "Type(Creature), Power(Ge, Highest(Power, All([Type(Creature)])))"
    mine = f"Exists([{strongest}, ControlledBy(You)])"
    return f"AllOf([{mine}, Not(Exists([{strongest}, Not(ControlledBy(You))]))])"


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
