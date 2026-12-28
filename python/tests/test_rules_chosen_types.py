"""Card types that are chosen as something enters, creatures chosen by their total power, and what goes around the table, from
Oracle text. What is expected here was written from the text and the rules."""

import pytest
from test_rules_choices import Chooser, meaning, new, refused

BEAR, GIANT, ELF = "Runeclaw Bear", "Hill Giant", "Llanowar Elves"


@pytest.mark.parametrize(
    ("said", "there"),
    [
        ("a card type", "Any(CardType)"),
        ("artifact, creature, or land", "These([CardType(Artifact), CardType(Creature), CardType(Land)])"),
    ],
)  # fmt: skip
def test_a_card_type_chosen_as_it_enters(said: str, there: str) -> None:
    assert f'ChooseWord(from: {there}, slot: "type"), Link("type")' in meaning(
        f"As this creature enters, choose {said}."
    )


def test_all_but_two_card_types() -> None:
    made = meaning("As this creature enters, choose a card type other than creature or land.")
    assert "CardType(Artifact)" in made and "CardType(Sorcery)" in made
    assert "CardType(Creature)" not in made and "CardType(Land)" not in made


@pytest.mark.parametrize("said", ["bear, elf, or giant", "a card type other than bear"])
def test_what_is_no_card_type(said: str) -> None:
    refused(f"As this creature enters, choose {said}.")


def test_spells_of_the_chosen_type_cost_less() -> None:
    name = new(
        "Test Key",
        "As this artifact enters, choose artifact, creature, enchantment, instant, or sorcery.\n"
        "Spells you cast of the chosen type cost {1} less to cast.",
        "Artifact",
    )
    paid = {}
    for word in ("Creature", "Sorcery"):
        t = Chooser([], [name, BEAR])
        t.cast(name, word)
        before = sum(c.tapped for c in t.cards())
        t.cast(BEAR)
        paid[word] = sum(c.tapped for c in t.cards()) - before
    assert paid == {"Creature": 1, "Sorcery": 2}


@pytest.mark.parametrize("others", ["all other creatures they control", "the rest"])
def test_as_many_as_have_so_much_power(others: str) -> None:
    name = new(
        f"Test Slaughter of {others.title()}",
        "Each player chooses any number of creatures they control with total power 4 or less, then "
        f"sacrifices {others}.",
        "Sorcery",
    )
    # Two and one are three; with three more it would be too much.
    t = Chooser([BEAR, ELF, GIANT], [name], [GIANT])
    t.cast(name, BEAR, ELF)
    assert t.names() == [ELF, BEAR] and t.names(player=1) in ([], [GIANT])


def test_the_player_to_the_right_gains_control() -> None:
    name = new(
        "Test Purse",
        "{T}: You gain 1 life. The player to your right gains control of this artifact.",
        "Artifact",
    )
    t = Chooser([name])
    t.activate(name)
    assert t.life() == (21, 20) and t.names() == [] and t.names(player=1) == [name]
