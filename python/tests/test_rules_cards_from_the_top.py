""" "Until you reveal two land cards", "second from the top or on the bottom", what an opponent
chooses, and what can't be played for a time.

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from test_library import Table
from test_rules_library import REST, Known
from test_rules_named_again import new

import mtg_sim.types as T
from mtg_cards import Refused

# ---- So many cards of a kind ----

PILE = ["Hill Giant", "Sol Ring", "Runeclaw Bear", "Forest", "Air Elemental", "Forest", "Forest"]


def test_two_of_them() -> None:
    """Skyserpent Seeker."""
    name = new(
        "Test Seeker",
        "Reveal cards from the top of your library until you reveal two creature cards. Put those "
        "creature cards onto the battlefield tapped and the rest on the bottom of your library in "
        "a random order.",
    )
    t = Known(PILE, [name])
    t.cast(name)
    assert t.names() == ["Hill Giant", "Runeclaw Bear"]
    assert t.the("Hill Giant").tapped and t.the("Runeclaw Bear").tapped
    assert t.size_of() == len([*PILE, *REST]) - 2


@pytest.mark.parametrize(
    ("rings", "found"),
    [
        (0, []),
        (1, ["Hill Giant"]),
        (2, ["Hill Giant", "Runeclaw Bear"]),
        (3, ["Air Elemental", "Hill Giant", "Runeclaw Bear"]),
        # There are no more.
        (4, ["Air Elemental", "Hill Giant", "Runeclaw Bear"]),
    ],
)
def test_x_of_them(rings: int, found: list[str]) -> None:
    """The Ring Goes South."""
    name = new(
        "Test Going",
        "Reveal cards from the top of your library until you reveal X creature cards, where X is the "
        "number of artifacts you control. Put those creature cards into your hand and the rest on "
        "the bottom of your library in a random order.",
    )
    t = Known(PILE, [name], ["Sol Ring"] * rings)
    t.cast(name)
    assert t.names("hand") == found
    assert t.size_of() == len([*PILE, *REST]) - len(found)


def test_as_many_as_were_exiled() -> None:
    """Mass Polymorph."""
    name = new(
        "Test Polymorph",
        "Exile all creatures you control, then reveal cards from the top of your library until you "
        "reveal that many creature cards. Put all creature cards revealed this way onto the "
        "battlefield, then shuffle the rest of the revealed cards into your library.",
    )
    t = Known(PILE, [name], ["Tel-Jilad Archers"] * 2)
    t.cast(name)
    assert t.names() == ["Hill Giant", "Runeclaw Bear"]
    assert t.names("exile") == ["Tel-Jilad Archers"] * 2


# ---- Where it goes ----


@pytest.mark.parametrize("yes", [True, False])
def test_second_or_last(yes: bool) -> None:
    """Temporal Cleansing. Its owner says where, and draws it with the second card or not at all."""
    name = new(
        "Test Cleansing",
        "The owner of target nonland permanent puts it into their library second from the top or on "
        "the bottom.",
    )
    more = new("Test Cards", "Target opponent draws a card.")
    t = Table([], [name, more, more], ["Hill Giant"])
    t.cast(name, "Hill Giant", yes=yes)
    assert t.names(player=1) == []
    t.cast(more)
    assert t.names("hand", 1) == []
    t.cast(more)
    assert t.names("hand", 1) == (["Hill Giant"] if yes else [])


@pytest.mark.parametrize("sent", [0, 2])
def test_sweep(sent: int) -> None:
    """Plow Through Reito."""
    name = new(
        "Test Sweep",
        "Return any number of artifacts you control to their owner's hand. Target creature gets "
        "+1/+1 until end of turn for each artifact returned this way.",
        "Instant",
    )
    t = Table(["Hill Giant", "Sol Ring", "Sol Ring", "Sol Ring"], [name])
    t.cast(name, "Hill Giant", *["Sol Ring"] * sent)
    assert t.names("hand") == ["Sol Ring"] * sent
    assert t.size("Hill Giant") == (3 + sent, 3 + sent)


def test_life_for_the_shuffled() -> None:
    """Elixir."""
    name = new(
        "Test Elixir",
        "{0}: Shuffle all nonland cards from your graveyard into your library. You gain life equal "
        "to the number of cards shuffled into your library this way.",
        "Artifact",
    )
    t = Table([name], graveyard=["Hill Giant", "Sol Ring", "Forest"])
    t.activate(name)
    assert t.life() == (22, 20)
    assert [c.name for c in t.cards("graveyard")] == ["Forest"]


def test_another_creature_goes_back() -> None:
    """Ambush Krotiq: never itself."""
    name = new(
        "Test Krotiq",
        "When Test Krotiq enters, return another creature you control to its owner's hand.",
        "Creature — Goblin",
    )
    t = Table(["Hill Giant"], [name])
    t.cast(name, "Hill Giant")
    assert t.names() == [name] and t.names("hand") == ["Hill Giant"]
    t = Table([], [name])
    t.cast(name)
    assert t.names() == [name]


# ---- Support ----


def test_support() -> None:
    """[CR 701.41a]"""
    name = new("Test Raptor", "When Test Raptor enters, support 2.", "Creature — Goblin")
    t = Table(["Hill Giant", "Runeclaw Bear"], [name])
    t.cast(name, "Hill Giant", "Runeclaw Bear")
    assert (t.size("Hill Giant"), t.size("Runeclaw Bear"), t.size(name)) == ((4, 4), (3, 3), (2, 2))
    t = Table([], [name])
    t.cast(name)
    assert t.size(name) == (2, 2)


# ---- What an opponent chooses ----


def test_an_opponent_chooses() -> None:
    """Mausoleum Turnkey."""
    name = new(
        "Test Turnkey",
        "Return target creature card of an opponent's choice from your graveyard to your hand.",
    )
    t = Table([], [name], graveyard=["Hill Giant", "Air Elemental"])
    t.game.submit(T.Choose(t.options(T.Cast, name)[0]))
    while t.game.decision and not isinstance(t.game.decision.kind, T.SelectObjects):
        t.answer([], True, False)
    assert t.game.decision and t.game.decision.player == 1
    t.settle("Air Elemental")
    assert t.names("hand") == ["Air Elemental"]


# ---- What can't be played ----


def next_main(t: Table) -> None:
    t.to("Upkeep")
    t.to("PrecombatMain")


def test_not_the_same_again() -> None:
    """Reflector Mage: only what has the name, only its owner, only until your next turn."""
    name = new(
        "Test Mage",
        "When Test Mage enters, return target creature an opponent controls to its owner's hand. "
        "That creature's owner can't cast spells with the same name as that creature until your next "
        "turn.",
        "Creature — Goblin",
    )
    t = Table([], [name, "Hill Giant"], ["Hill Giant"], their_hand=["Runeclaw Bear"])
    t.cast(name, "Hill Giant")
    assert t.names("hand", 1) == ["Hill Giant", "Runeclaw Bear"]
    assert t.options(T.Cast, "Hill Giant")  # The one of the other player.
    next_main(t)
    assert t.game.decision and t.game.decision.player == 1
    assert not t.options(T.Cast, "Hill Giant")
    assert t.options(T.Cast, "Runeclaw Bear")
    next_main(t)
    next_main(t)
    assert t.game.decision and t.game.decision.player == 1
    assert t.options(T.Cast, "Hill Giant")


def test_silence() -> None:
    """Silence, Ranger-Captain of Eos."""
    name = new(
        "Test Captain",
        "{0}: Your opponents can't cast noncreature spells this turn.",
        "Artifact",
    )
    t = Table([name], ["Shock"], their_hand=["Shock"])
    t.game.submit(T.Choose(0))
    assert t.options(T.Cast, "Shock")  # As they could before.
    t = Table([name], ["Shock"], their_hand=["Shock"])
    t.activate(name)
    assert t.options(T.Cast, "Shock")
    t.game.submit(T.Choose(0))
    assert t.game.decision and t.game.decision.player == 1
    assert not t.options(T.Cast, "Shock")
    next_main(t)
    assert t.options(T.Cast, "Shock")


def test_no_lands() -> None:
    """Turf Wound."""
    name = new("Test Wound", "Target player can't play lands this turn.", "Instant")
    t = Table([], [name, "Forest"])
    assert t.options(T.PlayLand, "Forest")
    t.cast(name, T.Player(0))
    assert not t.options(T.PlayLand, "Forest")


@pytest.mark.parametrize(
    "text",
    [
        "Reveal cards from the top of your library until you reveal two cards of the chosen type. "
        "Put those cards into your hand.",
        "Return any number of Plains you control to their owner's hand. Draw a card for each Forest "
        "returned this way.",
        # Who chooses isn't known to what comes after.
        "Destroy target creature they control of an opponent's choice.",
        "Destroy target creature of an opponent's choice they control.",
        "Target player gains life equal to the number of cards shuffled into your library this way.",
    ],
)
def test_refused(text: str) -> None:
    with pytest.raises(Refused):
        new(f"Test {text}", text)
