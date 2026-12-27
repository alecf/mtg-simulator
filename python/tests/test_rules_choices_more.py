"""Piles, chosen targets, chosen kinds, differences, and what others flip, from Oracle text. What is
expected here was written from the text and the rules."""

import pytest
from test_rules_choices import Chooser, Mode, meaning, new, refused

from mtg_sim import types as T

BEAR, GIANT, ELF = "Runeclaw Bear", "Hill Giant", "Llanowar Elves"
THEM = T.Player(1)


def test_two_chosen_targets() -> None:
    name = new(
        "Test Brawl",
        "Choose target creature you control and target creature an opponent controls. Put two +1/+1 "
        "counters on the creature you control. The creature you control deals damage equal to its power "
        "to the creature an opponent controls.",
        "Sorcery",
    )
    t = Chooser([ELF], [name], [GIANT])
    t.cast(name, ELF, GIANT)
    assert t.size(ELF) == (3, 3) and t.names(player=1) == []


def test_it_is_still_that_creature() -> None:
    name = new(
        "Test Study",
        "Choose target creature. Mill two cards, then put a +1/+1 counter on that creature.",
        "Sorcery",
    )
    t = Chooser([BEAR, ELF], [name])
    t.cast(name, ELF)
    assert t.size(ELF) == (2, 2) and t.size(BEAR) == (2, 2)
    refused(
        "Choose target creature. Reveal the top card of your library, then put a +1/+1 counter on that "
        "creature.",
        "Sorcery",
    )


def test_the_others_become_a_copy() -> None:
    name = new(
        "Test Mirror",
        "Choose target creature you control. Each other creature you control becomes a copy of that "
        "creature until end of turn.",
        "Sorcery",
    )
    t = Chooser([BEAR, ELF, ELF], [name], [GIANT])
    t.cast(name, BEAR)
    assert t.names() == [BEAR] * 3 and t.names(player=1) == [GIANT]
    t.to("Upkeep")
    assert t.names() == [ELF, ELF, BEAR]


def test_damage_to_each_other_creature() -> None:
    name = new(
        "Test Blaze",
        "Target creature you control deals damage equal to its power to each other creature and each "
        "opponent.",
        "Sorcery",
    )
    t = Chooser([BEAR, ELF], [name], [BEAR, GIANT])
    t.cast(name, next(c.id for c in t.cards() if c.name == BEAR))
    assert (t.names(), t.names(player=1)) == ([BEAR], [GIANT])
    assert t.life() == (20, 18)


def test_a_chosen_type() -> None:
    name = new(
        "Test Verdict",
        "Choose creature or land. Destroy all permanents of the chosen type.",
        "Sorcery",
    )
    t = Chooser([ELF, "Sol Ring"], [name], [BEAR])
    t.cast(name, Mode(0))
    assert t.names() == ["Sol Ring"] and t.names(player=1) == []
    assert any(c.name == "Forest" for c in t.cards())
    refused("Choose creature or land. Draw a card.", "Sorcery")
    refused("Choose left or right. Destroy all permanents of the chosen type.", "Sorcery")


def test_a_permanent_type() -> None:
    name = new(
        "Test Rebirth",
        "Choose a permanent type. Return all cards of the chosen type from your graveyard to your hand.",
        "Sorcery",
    )
    t = Chooser([], [name], graveyard=[BEAR, "Sol Ring", "Shock"])
    t.cast(name, Mode(0))
    assert t.names("hand") == ["Sol Ring"]


def test_the_difference() -> None:
    name = new(
        "Test Sage",
        "At the beginning of your end step, if you have fewer than three cards in hand, draw cards equal "
        "to the difference.",
    )
    for hand, drawn in (([], 3), (["Shock"], 2), (["Shock"] * 3, 0), (["Shock"] * 5, 0)):
        t = Chooser([name], hand)
        t.to("End")
        assert t.drawn() == drawn


def test_the_difference_of_two_hands() -> None:
    name = new(
        "Test Balance",
        "If target opponent has more cards in hand than you, draw cards equal to the difference.",
        "Sorcery",
    )
    for theirs, drawn in (("Shock",) * 4, 2), (("Shock",), 0):  # Two are left in mine.
        t = Chooser([], [name, "Shock", "Shock"], their_hand=theirs)
        t.cast(name, THEM)
        assert t.drawn() == drawn
    refused(
        "If an opponent has more cards in hand than you, draw cards equal to the difference.",
        "Sorcery",
    )
    refused("Draw cards equal to the difference.", "Sorcery")


def test_they_flip() -> None:
    name = new(
        "Test Gamble",
        "Target player flips a coin. If they lose the flip, that player loses 3 life.",
        "Sorcery",
    )
    seen = set()
    for seed in range(1, 12):
        t = Chooser([], [name], seed=seed)
        t.cast(name, THEM)
        seen.add(t.life())
    assert seen == {(20, 20), (20, 17)}


def test_two_coins() -> None:
    ron = meaning(
        "Flip two coins. If both coins come up heads, draw a card. If both coins come up tails, "
        "you lose 1 life.",
        "Sorcery",
    )
    assert "uncalled: true" in ron
    assert 'Stored("flip"), Eq, N(2)' in ron and 'Stored("flip"), Eq, N(0)' in ron


def test_as_much_as_was_rolled() -> None:
    name = new(
        "Test Customer",
        "When this creature enters, roll a six-sided die. If the result is 3 or less, you lose that much "
        "life.",
    )
    seen = set()
    for seed in range(1, 40):
        t = Chooser([], [name], seed=seed)
        t.cast(name)
        seen.add(t.life()[0])
    assert seen == {20, 19, 18, 17}


def test_what_the_dice_showed() -> None:
    new("Test Die", "Roll a six-sided die.", "Sorcery")
    name = new("Test Box", "Whenever you roll one or more dice, you gain life equal to the result.")
    seen = set()
    for seed in range(1, 40):
        t = Chooser([name], ["Test Die"], seed=seed)
        t.cast("Test Die")
        seen.add(t.life()[0] - 20)
    assert seen == {1, 2, 3, 4, 5, 6}


def test_an_opponent_chooses_among_cards() -> None:
    name = new(
        "Test Murmurs",
        "Reveal the top three cards of your library. An opponent chooses one of them. Put that card into "
        "your graveyard and the rest into your hand.",
        "Sorcery",
    )
    t = Chooser([], [name])
    t.cast(name)
    assert len(t.cards("hand")) == 2 and len(t.cards("graveyard")) == 2  # And the spell.


# ---- Piles ----


def test_an_opponent_chooses_a_pile() -> None:
    name = new(
        "Test Spoils",
        "Exile up to five target permanent cards from your graveyard and separate them into two piles. "
        "An opponent chooses one of those piles. Put that pile into your hand and the other into your "
        "graveyard.",
        "Sorcery",
    )
    t = Chooser([], [name], graveyard=[BEAR, ELF, GIANT, "Shock"])
    t.cast(name, BEAR, ELF)
    hand, graveyard = t.names("hand"), t.names("graveyard")
    assert sorted(hand + graveyard) == sorted([BEAR, ELF, GIANT, "Shock", name])
    assert GIANT in graveyard and t.cards("exile") == []


def test_each_opponent_makes_piles() -> None:
    name = new(
        "Test Example",
        "Each opponent separates the creatures they control into two piles. For each opponent, you choose "
        "one of their piles. Each opponent sacrifices the creatures in their chosen pile.",
        "Sorcery",
    )
    t = Chooser([BEAR], [name], [BEAR, GIANT])
    t.cast(name)
    left, gone = t.names(player=1), t.names("graveyard", player=1)
    assert sorted(left + gone) == [GIANT, BEAR] and t.names() == [BEAR]


def test_they_choose_among_piles_that_you_made() -> None:
    name = new(
        "Test Doom",
        "Separate all creatures target player controls into two piles. Destroy all creatures in the pile "
        "of that player's choice. They can't be regenerated.",
        "Sorcery",
    )
    t = Chooser([ELF], [name], [BEAR, GIANT])
    t.cast(name, T.Player(1))
    left, gone = t.names(player=1), t.names("graveyard", player=1)
    assert sorted(left + gone) == [GIANT, BEAR] and t.names() == [ELF]


def test_only_those_in_the_pile_can_attack() -> None:
    """Whoever isn't in it can't, even if they were in neither."""
    said = meaning(
        "At the beginning of combat on each opponent's turn, separate all creatures that player controls "
        "into two piles. Only creatures in the pile of their choice can attack this turn."
    )
    assert "chooser: TriggeringPlayer" in said
    assert 'Attack(what: [Not(Among(Slot("one")))])' in said


@pytest.mark.parametrize(
    "text",
    [
        "Reveal the top five cards of your library and separate them into two piles. Put one pile into "
        "your hand and the other on the moon.",
        "Reveal the top five cards of your library. An opponent separates those cards into two piles. An "
        "opponent chooses one of those piles. Put that pile into your hand and the other into your "
        "graveyard.",
        "Separate all creatures into two piles.",
    ],
)
def test_piles_that_are_not_understood(text: str) -> None:
    refused(text, "Sorcery")
