"""What players choose without a target, for themselves and for each other, from Oracle text. What
is expected was written from the text and the rules."""

import pytest
from test_library import LANDS
from test_rules_choices import Chooser, Mode, new, refused

from mtg_sim import types as T

BEAR, GIANT, ELF = "Runeclaw Bear", "Hill Giant", "Llanowar Elves"

# ---- One is chosen, and what becomes of the others ----


def test_all_but_the_chosen_ones() -> None:
    name = new("Test Doom", "Choose up to two creatures, then destroy the rest.", "Sorcery")
    t = Chooser([BEAR, ELF], [name], [GIANT, BEAR])
    t.cast(name, GIANT, ELF)
    assert (t.names(), t.names(player=1)) == ([ELF], [GIANT])
    t = Chooser([BEAR], [name], [GIANT])
    t.cast(name)  # "Up to" can be none.
    assert t.names() == t.names(player=1) == []


def test_all_others() -> None:
    """ "All other creatures" are others than the chosen one."""
    name = new(
        "Test Duel", "Choose a creature you control. Destroy all other creatures.", "Sorcery"
    )
    t = Chooser([BEAR, ELF], [name], [GIANT])
    t.cast(name, ELF)
    assert t.names() == [ELF] and t.names(player=1) == []


def test_one_at_random() -> None:
    name = new("Test Lottery", "Choose a creature at random. Destroy that creature.", "Sorcery")
    left = set()
    for seed in range(1, 12):
        t = Chooser([], [name], [BEAR, GIANT], seed=seed)
        t.cast(name)
        [one] = t.names(player=1)
        left.add(one)
    assert left == {BEAR, GIANT}


def test_each_player_keeps_some() -> None:
    name = new(
        "Test Reckoning",
        "Each player chooses a creature they control. Destroy the rest.",
        "Sorcery",
    )
    t = Chooser([BEAR, ELF], [name], [GIANT, BEAR])
    t.cast(name, ELF, GIANT)
    assert (t.names(), t.names(player=1)) == ([ELF], [GIANT])


def test_each_player_sacrifices_the_rest() -> None:
    name = new(
        "Test Annihilation",
        "Each player chooses six lands they control, then sacrifices the rest.",
        "Sorcery",
    )
    t = Chooser([BEAR], [name])
    t.cast(name)
    lands = [len(t.cards("graveyard", p)) for p in (0, 1)]
    # The spell is in the graveyard as well.
    assert lands == [len(LANDS) - 6 + 1, len(LANDS) - 6] and t.names() == [BEAR]


def test_the_greatest_of_each() -> None:
    name = new(
        "Test Felidar",
        "When this creature enters, for each opponent, choose a creature with the greatest power among "
        "creatures that player controls. Destroy those creatures.",
    )
    t = Chooser([GIANT], [name], [BEAR, GIANT, ELF])
    t.cast(name)
    assert t.names() == [GIANT, name] and t.names(player=1) == [ELF, BEAR]


def test_anybody_may_choose_one_of_theirs() -> None:
    name = new(
        "Test Druid",
        "When this creature enters, starting with you, each player may choose an artifact or creature "
        "you don't control. Destroy each permanent chosen this way.",
    )
    t = Chooser([ELF], [name], [BEAR, GIANT])
    t.cast(name, BEAR)
    assert ELF in t.names() and t.names(player=1) == [GIANT]


def test_an_opponent_chooses() -> None:
    name = new("Test Fact", "An opponent chooses a creature you control. Sacrifice it.", "Sorcery")
    t = Chooser([BEAR, ELF], [name], [GIANT])
    t.cast(name, ELF)
    assert t.names() == [BEAR] and t.names(player=1) == [GIANT]


def test_one_of_each_kind() -> None:
    name = new(
        "Test Arrogance",
        "For each player, you choose from among the permanents that player controls an artifact and a "
        "creature. Then each player sacrifices all other nonland permanents they control.",
        "Sorcery",
    )
    t = Chooser([BEAR, ELF], [name], [GIANT, BEAR, "Mind Stone"])
    t.cast(name, ELF, "Mind Stone", BEAR)
    assert (t.names(), t.names(player=1)) == ([ELF], ["Mind Stone", BEAR])


# ---- For each of them ----


def test_a_copy_of_each_target() -> None:
    name = new(
        "Test Flame",
        "Choose any number of target creatures you control. For each of them, create a token that's a "
        "copy of that creature, except it has haste. Exile those tokens at the beginning of the next "
        "end step.",
        "Sorcery",
    )
    t = Chooser([BEAR, ELF], [name])
    t.cast(name, BEAR, ELF)
    assert sorted(t.names()) == sorted([BEAR, ELF] * 2)
    t.to("End")
    assert sorted(t.names()) == sorted([BEAR, ELF])
    t = Chooser([BEAR], [name])
    t.cast(name)
    assert t.names() == [BEAR]


# ---- Players ----


def test_an_opponent_at_random() -> None:
    name = new(
        "Test Smasher",
        "At the beginning of your end step, choose an opponent at random. That player loses 2 life.",
    )
    t = Chooser([name])
    t.to("End")
    assert t.life() == (20, 18)
    refused("Choose an opponent. Target player and that player each draw a card.", "Sorcery")
    refused("Target player draws a card. Choose an opponent. That player loses 1 life.", "Sorcery")


def test_two_choices_of_a_player() -> None:
    name = new(
        "Test Bestower",
        "Choose a player. That player gains 1 life. Choose a second player to gain 2 life. Then choose "
        "a third player to gain 4 life.",
        "Sorcery",
    )
    for first, life in ((0, (21, 22)), (1, (22, 21))):
        t = Chooser([], [name])
        t.cast(name, T.Player(first))
        assert t.life() == life  # There is no third player.


def test_you_and_that_player() -> None:
    name = new(
        "Test Offering", "Choose an opponent. You and that player each draw two cards.", "Sorcery"
    )
    t = Chooser([], [name])
    t.cast(name)
    assert (t.drawn(), t.drawn(1)) == (2, 2)


# ---- Words and numbers ----


def test_friends_and_foes() -> None:
    name = new(
        "Test Whim",
        "For each player, choose friend or foe. Each friend draws a card. Each foe loses 3 life.",
        "Sorcery",
    )
    t = Chooser([], [name])
    t.cast(name, Mode(0), Mode(1))
    assert t.life() == (20, 17) and (t.drawn(), t.drawn(1)) == (1, 0)
    t = Chooser([], [name])
    t.cast(name, Mode(1), Mode(1))
    assert t.life() == (17, 17) and (t.drawn(), t.drawn(1)) == (0, 0)


def test_what_each_opponent_chooses() -> None:
    name = new(
        "Test Ceremonies",
        "Each opponent chooses money or secrets. For each player who chose money, you and that player "
        "each gain 1 life. For each player who chose secrets, you and that player each draw a card.",
        "Sorcery",
    )
    t = Chooser([], [name])
    t.cast(name, Mode(0))
    assert t.life() == (21, 21) and t.drawn() == t.drawn(1) == 0
    t = Chooser([], [name])
    t.cast(name, Mode(1))
    assert t.life() == (20, 20) and t.drawn() == t.drawn(1) == 1


def test_odd_or_even() -> None:
    """Llanowar Elves cost 1, the Bear 2, the Giant 4, and Ornithopter 0, which is even."""
    name = new(
        "Test Event",
        "Choose odd or even. Destroy each creature with mana value of the chosen quality.",
        "Sorcery",
    )
    for word, left in ((0, [GIANT, "Ornithopter", BEAR]), (1, [ELF])):
        t = Chooser([], [name], [ELF, "Ornithopter", BEAR, GIANT])
        t.cast(name, Mode(word))
        assert t.names(player=1) == left
    refused("Choose odd or even. Draw a card.", "Sorcery")


def test_a_number() -> None:
    name = new(
        "Test Invitation",
        "Choose a number between 0 and 3. Each player sacrifices that many creatures of their choice.",
        "Sorcery",
    )
    for number, left in ((0, 2), (1, 1), (3, 0)):
        t = Chooser([BEAR, ELF], [name], [BEAR, GIANT])
        t.cast(name, number)
        assert len(t.names()) == len(t.names(player=1)) == left


def test_the_power_that_was_chosen() -> None:
    name = new(
        "Test Expulsion",
        "Choose a number between 0 and 10. Destroy all creatures with power greater than or equal to "
        "the chosen number.",
        "Sorcery",
    )
    t = Chooser([ELF], [name], [BEAR, GIANT])
    t.cast(name, 2)
    assert t.names() == [ELF] and t.names(player=1) == []


def test_an_ability_that_is_chosen() -> None:
    name = new(
        "Test Skirmisher",
        "Choose first strike, vigilance, or lifelink. Creatures you control gain that ability until "
        "end of turn.",
        "Sorcery",
    )
    t = Chooser([BEAR], [name], [GIANT])
    t.cast(name, Mode(1))
    assert t.keywords(BEAR) == {"Vigilance"} and t.keywords(GIANT) == set()


def test_the_types_that_everybody_chose() -> None:
    name = new(
        "Test Bidding",
        "Each player chooses a creature type. Each player returns all creature cards of a type chosen "
        "this way from their graveyard to the battlefield.",
        "Sorcery",
    )
    t = Chooser([], [name], graveyard=[BEAR, GIANT, ELF])
    t.cast(name, "Bear", "Giant")
    assert sorted(t.names()) == sorted([BEAR, GIANT]) and t.names("graveyard") == [ELF, name]


@pytest.mark.parametrize(
    "text",
    [
        "Choose a card. Destroy it.",
        "Choose a creature. Destroy it. Put a +1/+1 counter on the chosen creature.",
        "Choose a creature you control. Destroy the rest.",
        "Destroy target creature. Choose a creature you control. Untap it.",
        "Choose any number of creatures at random. Destroy those creatures.",
        "Each opponent chooses red or green. Each opponent who chose red draws a card.",
        "Each opponent secretly chooses fame or fortune. For each player who chose fame, draw a card.",
        "Starting with the next opponent in turn order, each player chooses a creature you don't "
        "control. Destroy the chosen creatures.",
        "Each player chooses any number of creatures they control with total power 4 or less, then "
        "sacrifices the rest.",
    ],
)
def test_choices_that_are_not_understood(text: str) -> None:
    refused(text, "Sorcery")
