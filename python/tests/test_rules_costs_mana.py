"""More about mana (`mtg_cards.rules.costs_mana_more`), from Oracle text and in play."""

import pytest
from test_library import Table
from test_rules_costs import Poor, card, meaning, new

from mtg_cards import Parser, Refused

PARSER = Parser(["Forest", "Island", "Mine", "Tower", "Power-Plant", "Urza's", "Elf"])


def test_the_lands_of_urza() -> None:
    text = "{T}: Add {C}. If you control an Urza's Mine and an Urza's Tower, add {C}{C} instead."
    name = new("Test Plant", text, "Land — Urza's Power-Plant")
    mine = new("Test Mine", "Test Mine enters tapped.", "Land — Urza's Mine")
    tower = new("Test Tower", "Test Tower enters tapped.", "Land — Urza's Tower")
    for others, enough in (([mine], False), ([mine, tower], True)):
        t = Poor([name, *others], ["Mind Stone"])
        t.activate(name)
        assert t.can_cast("Mind Stone") == enough


def test_or_the_chosen_color() -> None:
    text = (
        "Test Card enters tapped. As it enters, choose a color other than blue.\n"
        "{T}: Add {U} or one mana of the chosen color."
    )
    ron = PARSER.card(card(text, "Land"))
    assert ron.count("Activated(cost: [Tap]") == 2
    assert 'AddManaOf(choices: Chosen("color"))' in ron and "AddMana([Blue])" in ron


def test_more_from_a_full_graveyard() -> None:
    text = (
        "Add {B}{B}.\nThreshold — Add {B}{B}{B}{B} instead if there are seven or more cards in "
        "your graveyard."
    )
    name = new("Test Ritual", text, "Instant", mana_cost="{B}")
    for n, enough in ((6, False), (7, True)):
        t = Poor(["Swamp"], [name, "Juggernaut"], graveyard=["Forest"] * n)
        t.cast(name)
        assert t.can_cast("Juggernaut") == enough  # It costs {4}.


def test_instead_after_what_it_replaces() -> None:
    text = "You gain 5 life.\nYou gain 10 life instead if you control a creature."
    name = new("Test Feast", text, "Sorcery", mana_cost="{G}")
    for mine, life in (([], 25), (["Grizzly Bears"], 30)):
        t = Table(mine, [name])
        t.cast(name)
        assert t.life() == (life, 20)


def test_as_though_it_were_another_color() -> None:
    text = "You may spend mana as though it were mana of any color"
    for more, courser, stone in (("", True, True), (" to cast artifact spells", False, True)):
        name = new(f"Test Orrery{len(more)}", f"{text}{more}.", "Artifact")
        t = Poor([name, *["Mountain"] * 3], ["Centaur Courser", "Mind Stone"])
        assert t.can_cast("Centaur Courser") == courser
        assert t.can_cast("Mind Stone") == stone


def test_spending_it_on_a_type() -> None:
    text = (
        "As Test Card enters, choose a creature type.\n{T}: Add one mana of any color. Spend this "
        "mana only to cast a creature spell of the chosen type or activate an ability of a "
        "creature source of the chosen type."
    )
    ron = meaning(text, "Land")
    assert 'only: [Cast([Type(Creature), Chosen("type")]), Activate([Type(Creature), ' in ron


@pytest.mark.parametrize(
    "text",
    [
        "{T}: Add {U} or one mana of the chosen color.",  # Which one was that?
        "{T}: Add {G}. If the moon is full, add {G}{G} instead.",
        "You may spend mana as though it were mana of any color to cast spells an opponent casts.",
        "You may spend mana as though it were mana of any color to pay taxes.",
    ],
)
def test_refused(text: str) -> None:
    with pytest.raises(Refused):
        PARSER.card(card(text, "Artifact"))


def test_mana_of_that_type() -> None:
    text = (
        "{T}: Add one mana of any type that a land you control could produce. If Test Druid has a "
        "+1/+1 counter on it, add three mana of that type instead.\n"
        "{0}: Put a +1/+1 counter on Test Druid. Activate only once each turn."
    )
    name = new("Test Druid", text)
    for counters, enough in ((0, False), (1, True)):
        t = Poor([name, "Forest"], ["Centaur Courser"])
        if counters:
            t.activate(name)
        t.activate(name, nth=1 - counters)  # The other one is offered only once.
        t.activate("Forest")
        assert t.can_cast("Centaur Courser") == enough


def test_what_comes_after_instead_is_about_either() -> None:
    text = (
        "Search your library for up to two basic Forest cards. If you control a creature, instead "
        "search your library for up to three land cards. Reveal those cards, put them into your "
        "hand, then shuffle."
    )
    ron = meaning(text, "Sorcery")
    for found in ("max: N(3)", "max: N(2)"):  # In the same slot, which is what is revealed.
        assert (
            f'{found}, reveal: true, slot: "it"), Move(what: Slot("it"), to: Hand), Shuffle()'
            in ron
        )


def test_the_rest_of_a_change_that_is_replaced() -> None:
    text = (
        "Until end of turn, target artifact or creature becomes an artifact creature with base "
        "power and toughness 4/3. If you control a Bear, it has base power and toughness 1/1 "
        "until end of turn instead."
    )
    with pytest.raises(Refused):  # Is it an artifact creature then?
        PARSER.card(card(text, "Instant"))


def test_an_additional_cost_that_was_paid() -> None:
    text = (
        "As an additional cost to cast this spell, you may collect evidence 3.\n"
        "You gain 2 life. If evidence was collected, you gain 7 life instead."
    )
    name = new("Test Witness", text, "Sorcery", mana_cost="{G}")
    for paid in (True, False):
        t = Poor(["Forest"], [name], graveyard=["Centaur Courser"])
        t.cast(name, kicked=paid)
        assert t.life() == (27 if paid else 22, 20)
