"""What costs at least so much, and what can be done as though something had haste."""

from __future__ import annotations

import re

from ..parse import Parser, Refused, Text, line_rule, listing, more, number
from .costs import Costs


@line_rule(
    r"(?:As long as ~ is (untapped), e|E)ach spell that would cost less than (\w+) mana to cast "
    r"costs \2 mana to cast\."
)
def at_least(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 601.2f]"""
    n = re.fullmatch(r"N\((\d+)\)", number(m[2]))
    if not n:
        raise Refused(m[0])
    only = ", only_if: Is(This, [Untapped])" if m[1] else ""
    return [f"CostChange(of: Spells(), by: AtLeast({n[1]}){only})"]


@line_rule(
    r"You may activate abilities of (.+? you control) as though (?:those creatures|they) had haste\."
)
def activate_with_haste(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 302.6, 609.4]"""
    return [f"AsThoughHaste(what: {listing(Text(p).filters(m[1]))}, to: [Activate])"]


@line_rule(
    r"(~|[Ee]nchanted creature|.+? you control) can attack as though (?:it|they) had haste\."
)
def attack_with_haste(p: Parser, m: re.Match[str]) -> list[str]:
    if m[1] == "~":
        what = "[This]"
    elif m[1].lower() == "enchanted creature":
        what = "[Among(Host(This))]"
    else:
        what = listing(Text(p).filters(m[1][0].lower() + m[1][1:]))
    return [f"AsThoughHaste(what: {what}, to: [Attack])"]


# ---- What else abilities cost ----


@line_rule(
    r"((?:Activated a|Planeswalkers' loyalty a|A)bilities .+?) cost an additional (.+) to activate\."
)
def more_for_abilities(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 118.7, 606.5]"""
    from .costs_change import which_abilities

    t, said = Text(p), m[2]
    if m[1] == "Planeswalkers' loyalty abilities you activate":
        of = "Abilities(activated_by: You, of: [Type(Planeswalker)], loyalty: true)"
    else:
        of = which_abilities(t, m[1])
    if n := re.fullmatch(r"\[\+(\d)\]", said):
        cost = [f"Loyalty(N({n[1]}))"]
    elif n := re.fullmatch(r'"([^".]+)"', said):
        cost, zone = t.cost(n[1])
        if zone != "Battlefield" or t.has_x:
            raise Refused(said)
    else:
        raise Refused(said)
    if ("Loyalty" in str(cost)) != ("loyalty: true" in of):
        raise Refused(said)
    return [f"CostChange(of: {of}, by: More({listing(cost)}))"]


@line_rule(
    r"Enchanted creature has protection from the chosen color\. This effect doesn't remove Auras and "
    r"Equipment you control that are already attached to it\."
)
def spares_yours(p: Parser, m: re.Match[str]) -> list[str]:
    """Only what is attached at least as long as this gives protection. [CR 702.16p]"""
    chosen = f'Chosen("{Text(p).chosen("color")}")'
    spares = 'OneOf([Subtype("Aura"), Subtype("Equipment")]), ControlledBy(Controller(Giver)), '
    spares += "OlderThan(Giver)"
    return [
        "Static(what: [Among(Host(This))], does: [Gain([Named(word: Protection, "
        f"what: [{chosen}], spares: [{spares}])])])"
    ]


# ---- What may be done ----


@line_rule(
    r"You may spend mana as though it were mana of any (color|type) to pay the activation costs of "
    r"~'s abilities\."
)
def any_mana_for_its_own(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 609.4b]"""
    colors = ", colors_only: true" if m[1] == "color" else ""
    return [f"AnyMana(of: Some(Abilities(activated_by: You, of: [This])){colors})"]


@line_rule(r"~ is all colors\. This ability doesn't affect its color identity\.")
def all_colors(p: Parser, m: re.Match[str]) -> list[str]:
    """Color identity is what is printed. [CR 903.4]"""
    return p.static("~ is all colors.")


@line_rule(r"You may cast this card from your graveyard, but not from anywhere else\.")
def only_from_the_graveyard(p: Parser, m: re.Match[str]) -> list[str]:
    return [
        "MayCastFrom(zones: [Graveyard])",
        "Cant(what: Use(This), only_if: Not(Is(This, [OneOf([In(Graveyard), In(Stack)])])))",
    ]


@more("filters", r"(creatures) the monarch controls")
def of_the_monarch(t: Text, m: re.Match[str], zone: str | None) -> list[str]:
    """Nobody's if there is none. [CR 725.1]"""
    return [*t.filters(m[1], zone), "ControlledBy(All([Player, Holds(Monarch)]))"]


@more("filters", r"cards? (you|your opponents) owns? in exile")
def in_exile(t: Text, m: re.Match[str], zone: str | None) -> list[str]:
    return ["In(Exile)", f"OwnedBy({'You' if m[1] == 'you' else 'Opponents'})"]


@more("cost", r"An opponent gains 1 life")
def an_opponent_gains(t: Text, m: re.Match[str]) -> Costs:
    return t.cost("Have an opponent gain 1 life")


@line_rule(r"As long as (.+?), you may pay ((?:\{[^}]+\})+) to cast this spell\.")
def for_that_much(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 118.9]"""
    if "X" in m[2]:
        raise Refused(m[0])
    cond = Text(p, it="This").condition(m[1])
    return [f'AlternativeCost(cost: [Mana("{m[2]}")], only_if: {cond})']
