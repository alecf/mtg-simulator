"""Copies of cards that are cast, one thing for each player, mana values that decide, and exiled cards that
weren't cast, from Oracle text. What is expected here was written from the text and the rules."""

import re

import pytest
from test_library import LANDS, LIBRARY
from test_rules_choices import Chooser, meaning, new, refused

from mtg_sim import Game, Position, Side
from mtg_sim import types as T

BEAR, GIANT, ELF = "Runeclaw Bear", "Hill Giant", "Llanowar Elves"
THEM = T.Player(1)

# ---- Copies of cards ----

COPY = "Exile target instant or sorcery card from your graveyard and copy it. You may cast the copy without paying its mana cost."  # fmt: skip


def test_the_copy_is_cast_and_the_card_stays_in_exile() -> None:
    """[CR 707.12]"""
    name = new("Test Mirror", COPY, "Sorcery")
    t = Chooser([], [name], graveyard=["Lava Spike"])
    t.cast(name, "Lava Spike", "Lava Spike", THEM)
    assert t.life() == (20, 17)
    assert t.names("exile") == ["Lava Spike"] and t.names("graveyard") == [name]


def test_the_copy_need_not_be_cast() -> None:
    name = new("Test Mirror", COPY, "Sorcery")
    t = Chooser([], [name], graveyard=["Lava Spike"])
    t.cast(name, "Lava Spike", yes=False)
    assert t.life() == (20, 20) and t.names("exile") == ["Lava Spike"]


def test_three_copies() -> None:
    name = new(
        "Test Deluge",
        "Exile target instant or sorcery card from a graveyard. Copy that card three times. You may cast "
        "the copies without paying their mana costs.",
        "Sorcery",
    )
    said = meaning(
        "Exile target instant or sorcery card from a graveyard. Copy that card three times. You may cast "
        "the copies without paying their mana costs.",
        "Sorcery",
    )
    assert said.count("CopyCard(") == 3 and "any_number: true" in said
    t = Chooser([], [name], graveyard=["Lava Spike"])
    t.cast(name, "Lava Spike", "Lava Spike", THEM, "Lava Spike", THEM, "Lava Spike", THEM)
    assert t.life() == (20, 11) and t.names("exile") == ["Lava Spike"]


@pytest.mark.parametrize(
    "text",
    [
        "Exile target instant card from your graveyard and copy them. You may cast the copies.",
        "Exile target instant card from your graveyard and copy it. You may cast the copies.",
        "Tap target creature and copy it. You may cast the copy.",
        "Exile up to two target instant cards from your graveyard and copy it. You may cast the copy.",
    ],
)
def test_copies_that_are_not_understood(text: str) -> None:
    refused(text, "Sorcery")


# ---- One for each player ----


def test_what_was_not_chosen_is_sacrificed() -> None:
    name = new(
        "Test Wanderer",
        "For each player, choose a creature that player controls. Each player sacrifices all creatures "
        "they control not chosen this way.",
        "Sorcery",
    )
    t = Chooser([ELF, BEAR], [name], [BEAR, GIANT])
    t.cast(name, ELF, GIANT)
    assert t.names() == [ELF] and t.names(player=1) == [GIANT]


def test_a_player_without_a_creature_changes_nothing() -> None:
    name = new(
        "Test Bridge",
        "For each player, choose a creature with power 2 or less that player controls. Then destroy all "
        "creatures except creatures chosen this way.",
        "Sorcery",
    )
    t = Chooser([ELF, BEAR], [name], [GIANT])
    t.cast(name, BEAR)
    assert t.names() == [BEAR] and t.names(player=1) == []


def test_those_that_share_a_creature_type_stay() -> None:
    name = new(
        "Test Winnowing",
        "For each player, you choose a creature that player controls. Then each player sacrifices all "
        "other creatures they control that don't share a creature type with the chosen creature they "
        "control.",
        "Sorcery",
    )
    # Theirs is compared with theirs: their Elf goes, although yours was chosen.
    t = Chooser([ELF, "Elvish Visionary", BEAR], [name], [ELF, GIANT])
    t.cast(name, ELF, GIANT)
    assert sorted(t.names()) == ["Elvish Visionary", ELF] and t.names(player=1) == [GIANT]


def test_the_greatest_power_is_among_theirs() -> None:
    said = meaning(
        "For each opponent, choose a creature with the greatest power among creatures that player "
        "controls. Destroy those creatures.",
        "Sorcery",
    )
    assert re.search(r"Highest\(Power, All\(\[[^\]]*ControlledBy\(Slot", said)


def test_another_spell_is_not_this_one() -> None:
    said = meaning(
        "Destroy target nongreen creature. Its controller loses 3 life if you've cast another black spell "
        "this turn.",
        "Instant",
    )
    assert "Casts(who: You, what: [Color(Black), Other])" in said
    said = meaning(
        "Destroy target creature. If another creature died this turn, draw a card.", "Instant"
    )
    assert "Moves(what: [Type(Creature), Not(Among(Target(0)))]" in said


# ---- Its mana value ----


@pytest.mark.parametrize(("card", "where"), [(BEAR, "battlefield"), (GIANT, "hand")])
def test_where_it_goes_depends_on_its_mana_value(card: str, where: str) -> None:
    name = new(
        "Test Rebirth",
        "Choose target creature card in your graveyard. If that card's mana value is less than or equal "
        "to the number of creatures you control, return it to the battlefield. Otherwise, put it into your hand.",
        "Sorcery",
    )
    t = Chooser([ELF, ELF, ELF], [name], graveyard=[card])
    t.cast(name, card)
    assert card in t.names(where) and card not in t.names("graveyard")


@pytest.mark.parametrize(("theirs", "life"), [(ELF, 21), (GIANT, 20)])
def test_the_mana_value_of_what_was_destroyed(theirs: str, life: int) -> None:
    """[CR 608.2h]"""
    name = new(
        "Test Breach",
        "Destroy target creature. If its mana value is 2 or less, you gain 1 life.",
        "Sorcery",
    )
    t = Chooser([], [name], [theirs])
    t.cast(name, theirs)
    assert t.names(player=1) == [] and t.life()[0] == life


def test_whose_mana_value_is_not_clear() -> None:
    refused(
        "Destroy two target creatures. If its mana value is 2 or less, you gain 1 life.", "Sorcery"
    )


# ---- Not cast this way ----

WAND = (
    "Target opponent exiles cards from the top of their library until they exile an instant or sorcery "
    "card. You may cast that card without paying its mana cost. Then put the exiled cards that weren't "
    "cast this way on the bottom of that library in a random order."
)


@pytest.mark.parametrize("casts", [True, False])
def test_only_what_was_not_cast_goes_back(casts: bool) -> None:
    name = new("Test Wand", WAND, "Sorcery")
    t = Chooser([], [name])
    # Somewhere among the lands there is one that can be cast.
    me = Side(LANDS, hand=[name], library=LIBRARY)
    them = Side(LANDS, library={**LIBRARY, "Lava Spike": 1})
    position = Position([me, them], step="PrecombatMain", turn=5)
    t.game = Game(position, seed=3, auto_forced=False, check_invariants=True)
    before = t.game.observe(0).players[1].library_size
    t.cast(name, THEM, *(["Lava Spike", THEM] if casts else []))
    assert t.cards("exile", 1) == [] and t.life() == (20, 17 if casts else 20)
    assert t.names("graveyard", 1) == (["Lava Spike"] if casts else [])
    assert t.game.observe(0).players[1].library_size == before - casts


# ---- Taken spells, and a look at a hand ----


def test_a_look_at_one_card() -> None:
    said = meaning("{T}: Look at a card at random in target player's hand.")
    assert "random: true" in said and "to: You" in said


def test_new_targets_for_a_spell_that_is_taken() -> None:
    said = meaning("Gain control of target spell. You may choose new targets for it.", "Sorcery")
    assert "Control(You)" in said and "ChangeTargets(what: Target(0), how: New)" in said
    refused("Gain control of target creature. You may choose new targets for it.", "Sorcery")


# ---- Several players as one target ----


def test_two_players_search() -> None:
    name = new(
        "Test Symmetry",
        "Choose two target players. Each of them searches their library for a card, then shuffles and "
        "puts that card on top.",
        "Sorcery",
    )
    t = Chooser([], [name])
    before = [p.library_size for p in t.game.observe(0).players]
    t.cast(name, T.Player(0), THEM)
    assert [p.library_size for p in t.game.observe(0).players] == before


@pytest.mark.parametrize(("picks", "milled"), [([T.Player(0), THEM], (2, 2)), ([THEM], (0, 2)), ([], (0, 0))])  # fmt: skip
def test_any_number_of_players(picks: list[T.Player], milled: tuple[int, int]) -> None:
    name = new(
        "Test Court",
        "Any number of target players each mill two cards. If you're the monarch, each of those players "
        "mills ten cards instead.",
        "Sorcery",
    )
    t = Chooser([], [name])
    t.cast(name, *picks)
    # The spell itself is in the graveyard, too.
    assert (len(t.cards("graveyard")) - 1, len(t.cards("graveyard", 1))) == milled


def test_the_monarch_has_more_milled() -> None:
    name = new(
        "Test Court Too",
        "You become the monarch. Any number of target players each mill two cards. If you're the "
        "monarch, each of those players mills ten cards instead.",
        "Sorcery",
    )
    t = Chooser([], [name])
    t.cast(name, THEM)
    assert len(t.cards("graveyard", 1)) == 10


@pytest.mark.parametrize(
    ("yes", "hand", "life"), [(True, [BEAR], 20), (False, [BEAR], 17), (True, [], 17)]
)
def test_who_has_nothing_to_discard_did_not(yes: bool, hand: list[str], life: int) -> None:
    """[CR 608.2d]"""
    name = new(
        "Test Funeral",
        "Each player may discard a card. Each player who doesn't loses 3 life.",
        "Sorcery",
    )
    t = Chooser([], [name, *hand])
    t.cast(name, yes=yes)
    # The opponent has no hand at all.
    assert t.life() == (life, 17)


@pytest.mark.parametrize(("hand", "life"), [([BEAR, BEAR], 20), ([BEAR], 17)])
def test_one_of_two_is_not_enough(hand: list[str], life: int) -> None:
    """It is a cost, which is paid whole or not at all. [CR 118.12]"""
    name = new(
        "Test Great Funeral",
        "Each player may discard two cards. Each player who doesn't loses 3 life.",
        "Sorcery",
    )
    t = Chooser([], [name, *hand])
    t.cast(name)
    assert t.life() == (life, 17) and t.names("hand") == hand[: 20 - life]


def test_exploring_twice_instead_of_once_ends() -> None:
    """What replaces an event doesn't replace what comes of it again. [CR 614.5]"""
    name = new(
        "Test Tracker",
        "If a creature you control would explore, instead it explores, then it explores again.",
    )
    scout = new("Test Scout", "When this creature enters, it explores.")
    t = Chooser([name], [scout], library={"Forest": 10})
    t.cast(scout)
    assert len(t.cards("hand")) == 2 and t.size(scout) == (2, 2)
