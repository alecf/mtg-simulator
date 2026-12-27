"""Players by what they did a moment ago, whose thing it was, and what is said of "the chosen" one.

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from test_keywords_given import card
from test_library import Table

import mtg_sim
from mtg_cards import Parser, Refused
from mtg_sim import _native

PARSER = Parser(["Bear", "Cyberman", "Demon", "Forest", "Goblin", "Spirit", "Zombie"])


def new(name: str, text: str, types: str = "Sorcery", **more: str) -> str:
    if name not in mtg_sim.card_names():
        _native.add_cards(f"[{PARSER.card(card(text, types, name=name, **more))}]")
    return name


def meaning(text: str, types: str = "Sorcery") -> str:
    ron = PARSER.card(card(text, types))
    _native.read_cards(f"[{ron}]")
    return ron


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "Destroy target creature an opponent controls. That player loses 3 life.",
            "LoseLife(who: Controller(Target(0)), amount: N(3))",
        ),
        (
            "Target creature an opponent controls deals damage equal to its power to another target "
            "creature that player controls.",
            "ControlledBy(Controller(Target(0)))",
        ),
        (
            "You and permanents you control gain hexproof until end of turn.",
            "Rules(rules: [PlayersHave(have: [Keyword(Hexproof)])]), "
            "Lasting(what: All([ControlledBy(You)]), does: [Gain([Keyword(Hexproof)])])",
        ),
        (
            "Choose target creature card in your graveyard. Sacrifice a creature. If you do, return "
            "the chosen card to the battlefield.",
            "then: [Move(what: Target(0), to: Battlefield)]",
        ),
        (
            "Put target creature card from a graveyard onto the battlefield under your control. "
            "It's a black Zombie in addition to its other colors and types.",
            'does: [Subtypes(types: ["Zombie"], keep: true), Colors(colors: [Black], keep: true)], '
            "until: Forever)",
        ),
        # Only as long as it is face down. [CR 708.2]
        (
            "Put any number of cards from your hand onto the battlefield face down. They're 5/5 "
            "artifact creatures.",
            "face_down: (being: [CardTypes(types: [Artifact, Creature], keep: true), "
            "Base(power: N(5), toughness: N(5))])",
        ),
        # The second target can be there when the first one isn't any more. [CR 608.2b]
        (
            "Tap target untapped creature you control. If you do, it deals damage equal to its power "
            "to target creature an opponent controls.",
            "Tap(Target(0)), If(cond: Is(Target(0), [Tapped]), then: [Damage(source: Target(0), ",
        ),
    ],
)
def test_its_meaning(text: str, expected: str) -> None:
    assert expected in meaning(text)


@pytest.mark.parametrize(
    "text",
    [
        # Which of the two players?
        "Destroy target creature an opponent controls and target land an opponent controls. That "
        "player loses 3 life.",
        # It may be yours.
        "Choose target creature. That creature frobs, and that opponent loses 3 life.",
        # Nothing was chosen.
        "Return the chosen card to the battlefield.",
        # It may be tapped already.
        "Tap target creature. If you do, draw a card.",
        # Not what they did.
        "Each player may draw a card. Each player who discarded a card this way loses 1 life.",
        # Nobody could.
        "Each opponent may discard a card. Each opponent who can't loses 3 life.",
    ],
)
def test_what_is_refused(text: str) -> None:
    with pytest.raises(Refused):
        PARSER.card(card(text, "Sorcery"))


def test_who_cannot_discard() -> None:
    name = new("Test Worm", "Each opponent discards a card. Each opponent who can't loses 3 life.")
    t = Table([], [name], their_hand=["Runeclaw Bear"])
    t.cast(name)
    assert t.life() == (20, 20) and t.names("graveyard", 1) == ["Runeclaw Bear"]
    t = Table([], [name])
    t.cast(name)
    assert t.life() == (20, 17)


def test_for_each_who_cannot() -> None:
    name = new(
        "Test Kin", "Each opponent discards a card. For each opponent who can't, you draw a card."
    )
    for hand, drawn in (["Runeclaw Bear"], 0), ([], 1):
        t = Table([], [name], their_hand=hand)
        t.cast(name)
        assert (t.drawn(), t.drawn(1)) == (drawn, 0)


def test_which_card_it_was() -> None:
    """A land card, which isn't what was asked for."""
    name = new(
        "Test Titan",
        "Each opponent discards a card, then each opponent who didn't discard a nonland card this "
        "way loses 3 life.",
    )
    for discarded, life in ("Forest", 17), ("Runeclaw Bear", 20):
        t = Table([], [name], their_hand=[discarded])
        t.cast(name)
        assert t.life() == (20, life)


def test_who_cannot_sacrifice() -> None:
    name = new(
        "Test Crafter",
        "Each player sacrifices a creature of their choice. Each player who can't discards a card.",
    )
    t = Table(["Runeclaw Bear"], [name, "Centaur Courser"], their_hand=["Centaur Courser"])
    t.cast(name)
    assert t.names() == [] and t.names("hand") == ["Centaur Courser"]
    assert t.names("hand", 1) == []


def test_sacrificed_by_who_does_not_own_it() -> None:
    """Whoever controlled it sacrificed it, although it is in the graveyard of somebody else."""
    steal = new("Test Theft", "Gain control of target creature.")
    name = new(
        "Test Crafter",
        "Each player sacrifices a creature of their choice. Each player who can't discards a card.",
    )
    t = Table([], [steal, name, "Centaur Courser"], ["Runeclaw Bear"], their_hand=["Giant Growth"])
    t.cast(steal, "Runeclaw Bear")
    t.cast(name)
    assert t.names("graveyard", 1) == ["Giant Growth", "Runeclaw Bear"]
    assert t.names("hand") == ["Centaur Courser"]


def test_who_drew() -> None:
    name = new(
        "Test Meddler",
        "Each player may draw a card, then each player who drew a card this way gains 1 life.",
    )
    for wants, life in (True, 21), (False, 20):
        t = Table([], [name])
        t.cast(name, yes=wants)
        assert t.life() == (life, life)


def test_that_player_is_who_controlled_it() -> None:
    kill = new("Test Kill", "Destroy target creature.")
    name = new(
        "Test Seeker",
        "Whenever a creature an opponent controls dies, that player loses 2 life.",
        "Enchantment",
    )
    t = Table([name], [kill], ["Runeclaw Bear"])
    t.cast(kill, "Runeclaw Bear")
    assert t.life() == (20, 18)
    t = Table([name, "Runeclaw Bear"], [kill])
    t.cast(kill, "Runeclaw Bear")
    assert t.life() == (20, 20)


def test_who_controlled_it_before() -> None:
    name = new(
        "Test Rule",
        "Gain control of target creature an opponent controls. That opponent draws three cards.",
    )
    t = Table([], [name], ["Runeclaw Bear"])
    t.cast(name, "Runeclaw Bear")
    assert t.names() == ["Runeclaw Bear"] and (t.drawn(), t.drawn(1)) == (0, 3)


def test_the_chosen_cards() -> None:
    name = new(
        "Test Victims",
        "Choose two target creature cards in your graveyard. Sacrifice a creature. If you do, "
        "return the chosen cards to the battlefield tapped.",
    )
    dead = ["Centaur Courser", "Hill Giant"]
    t = Table(["Runeclaw Bear"], [name], graveyard=dead)
    t.cast(name, *dead)
    assert t.names() == dead and all(t.the(n).tapped for n in dead)
    t = Table([], [name], graveyard=dead)
    t.cast(name, *dead)
    assert t.names() == []


def test_what_it_is_from_now_on() -> None:
    name = new(
        "Test Rising",
        "Return target creature card from your graveyard to the battlefield. It's a 7/7 black Zombie.",
    )
    t = Table([], [name], graveyard=["Runeclaw Bear"])
    t.cast(name, "Runeclaw Bear")
    assert t.size("Runeclaw Bear") == (7, 7)


def test_an_enchantment_and_no_creature_any_more() -> None:
    kill = new("Test Kill", "Destroy target creature.")
    name = new(
        "Test Enduring",
        "When this creature dies, if it was a creature, return it to the battlefield under its "
        "owner's control. It's an enchantment.",
        "Enchantment Creature — Spirit",
        power="3",
        toughness="3",
    )
    t = Table([name], [kill])
    t.cast(kill, name)
    assert t.names() == [name] and "Creature" not in str(t.the(name).types)
    # It isn't a creature this time, so it can't be a creature that dies.
    assert "Enchantment" in str(t.the(name).types)
