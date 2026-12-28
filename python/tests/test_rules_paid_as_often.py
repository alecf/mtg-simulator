"""What is paid while something resolves, where the text says how much, or how often.

What is expected here was written from the text and the rules, not from the definitions.
"""

from typing import Any

import pytest
from test_keywords_given import card
from test_library import BASICS, OPPONENT, Table
from test_rules_attacking_and_blocking import until

import mtg_sim
from mtg_cards import Parser, Refused
from mtg_sim import _native
from mtg_sim import types as T

PARSER = Parser(["Bear", "Goblin"])


def new(name: str, text: str, types: str = "Creature — Bear", **more: str) -> str:
    if name not in mtg_sim.card_names():
        if "Creature" in types:
            more = {"power": "2", "toughness": "2"} | more
        _native.add_cards(f"[{PARSER.card(card(text, types, name=name, **more))}]")
    return name


class Asked(Table):
    """Says how much, and keeps what could have been said."""

    number = 0
    asked: tuple[int, int] | None = None

    def answer(self, picks: list[Any], yes: bool, kicked: bool) -> None:
        d = self.game.decision
        assert d
        if isinstance(d.kind, T.AskNumber):
            self.asked = d.kind.min, d.kind.max
            self.game.submit(T.Number(self.number))
        else:
            super().answer(picks, yes, kicked)


def test_as_much_life() -> None:
    name = new(
        "Test Reader",
        "When this creature enters, you may pay X life, where X is the number of cards in your "
        "hand. If you do, draw X cards.",
    )
    for wants, drawn in (True, 2), (False, 0):
        t = Table([], [name, "Runeclaw Bear", "Giant Growth"])
        t.cast(name, yes=wants)
        assert (t.life(), t.drawn()) == ((20 - drawn, 20), drawn)


def test_at_most_what_was_gained() -> None:
    gain = new("Test Gain", "You gain 3 life.", "Sorcery")
    name = new(
        "Test Well",
        "Whenever you gain life, you may pay {X}, where X is less than or equal to the amount of "
        "life you gained. If you do, draw X cards.",
        "Artifact",
    )
    for number in (0, 2, 3):
        t = Asked([name], [gain])
        t.number = number
        t.cast(gain)
        assert t.asked == (0, 3) and t.drawn() == number
    t = Asked([name], [gain])
    t.cast(gain, yes=False)
    assert t.drawn() == 0


def test_as_often_as_you_like() -> None:
    name = new(
        "Test Adversary",
        "When this creature enters, you may pay {1}{G} any number of times. When you pay this cost "
        "one or more times, put that many +1/+1 counters on this creature.",
    )
    for number in (0, 1, 3):
        t = Asked([], [name])
        t.number = number
        t.cast(name)
        assert t.size(name) == (2 + number, 2 + number)


def test_both_until_end_of_turn() -> None:
    name = new(
        "Test Rally",
        "Target creature gets +2/+1 and creatures you control gain haste until end of turn.",
        "Sorcery",
    )
    t = Table(["Runeclaw Bear", "Centaur Courser"], [name])
    t.cast(name, "Runeclaw Bear")
    assert t.size("Runeclaw Bear") == (4, 3) and t.size("Centaur Courser") == (3, 3)
    assert t.keywords("Runeclaw Bear") == t.keywords("Centaur Courser") == {"Haste"}
    t.to("Upkeep")
    assert t.size("Runeclaw Bear") == (2, 2)
    assert t.keywords("Runeclaw Bear") == t.keywords("Centaur Courser") == set()


def test_when_you_do_it_is_still_known() -> None:
    """ "It" is what the event was about, if that is still where it was."""
    name = new(
        "Test Mentor",
        "Whenever a creature you control enters, you may pay {1}. When you do, put a +1/+1 counter "
        "on that creature.",
        "Enchantment",
    )
    for wants, size in (True, 3), (False, 2):
        t = Table([name], ["Runeclaw Bear"])
        t.cast("Runeclaw Bear", yes=wants)
        assert t.size("Runeclaw Bear") == (size, size)


def kill() -> str:
    return new("Test Murder", "Destroy target creature.", "Instant")


def test_life_as_much_as_its_power() -> None:
    name = new(
        "Test Broker",
        "Whenever another creature you control enters, you may pay life equal to its power. If you "
        "do, put that many +1/+1 counters on it.",
        "Enchantment",
    )
    for wants, life, size in (True, 17, 6), (False, 20, 3):
        t = Table([name], ["Centaur Courser"])
        t.cast("Centaur Courser", yes=wants)
        assert t.life()[0] == life and t.size("Centaur Courser") == (size, size)


@pytest.mark.parametrize("wants", [True, False])
def test_it_is_exiled_to_pay(wants: bool) -> None:
    """The token is a copy of the creature as it was, and the card isn't in the graveyard."""
    name = new(
        "Test Coven",
        "Whenever another nontoken creature you control dies, you may pay 2 life and exile it. If "
        "you do, create a token that's a copy of that creature, except it's 1/1.",
        "Enchantment",
    )
    t = Table([name, "Runeclaw Bear"], [kill()])
    t.cast(kill(), "Runeclaw Bear", yes=wants)
    assert t.life()[0] == (18 if wants else 20)
    assert ("Runeclaw Bear" in t.names("exile")) == wants
    assert ("Runeclaw Bear" in t.names("graveyard")) != wants
    if wants:
        assert t.size("Runeclaw Bear") == (1, 1)


def test_a_copy_of_the_card_that_was_exiled() -> None:
    name = new(
        "Test Bones",
        "Whenever another nontoken creature you control dies, you may exile it. If you do, create a "
        "token that's a copy of that card, except it's 1/1. It gains haste until end of turn.",
        "Enchantment",
    )
    t = Table([name, "Runeclaw Bear"], [kill()])
    t.cast(kill(), "Runeclaw Bear")
    assert t.names("exile") == ["Runeclaw Bear"] and t.size("Runeclaw Bear") == (1, 1)
    assert t.keywords("Runeclaw Bear") == {"Haste"}


def test_a_copy_of_the_card_that_was_discarded() -> None:
    name = new(
        "Test Fist",
        "Whenever you discard a creature card, you may pay {2}. If you do, create a tapped token "
        "that's a copy of that card, except it's a 4/4 black Bear.",
        "Enchantment",
    )
    discard = new("Test Rummage", "Discard a card.", "Sorcery")
    t = Table([name], [discard, "Centaur Courser", "Forest"])
    t.cast(discard, "Centaur Courser")
    assert t.size("Centaur Courser") == (4, 4) and t.the("Centaur Courser").tapped
    t = Table([name], [discard, "Centaur Courser", "Forest"])
    t.cast(discard, "Forest")
    assert t.names() == [name]


@pytest.mark.parametrize(("artifact", "drawn"), [(["Sol Ring"], 1), ([], 0)])
def test_only_if_there_is_a_reason_to_pay(artifact: list[str], drawn: int) -> None:
    name = new(
        "Test Condition",
        "You may pay {2} if you control an artifact. If you do, draw a card.",
        "Sorcery",
    )
    t = Table(artifact, [name])
    t.cast(name)
    assert t.drawn() == drawn


def test_a_token_or_another() -> None:
    name = new(
        "Test Nantuko",
        "You may pay {1} if you control an artifact. If you do, create a 2/2 green Bear creature "
        "token. If you didn't create a token this way, create a 1/1 red Goblin creature token.",
        "Sorcery",
    )
    for artifact, wants, size in ("Sol Ring", True, 2), ("Sol Ring", False, 1), ("Plains", True, 1):
        t = Table([artifact], [name])
        t.cast(name, yes=wants)
        [token] = [c for c in t.cards() if c.name not in ("Sol Ring", *BASICS)]
        assert token.power == size


def test_a_card_from_anywhere() -> None:
    """The creature card is in the graveyard, whatever it was before."""
    name = new(
        "Test Collector",
        "Whenever a creature card is put into an opponent's graveyard from anywhere, you may pay life "
        "equal to its mana value. If you do, put it onto the battlefield under your control.",
        "Enchantment",
    )
    t = Table([name], [kill()], ["Runeclaw Bear"])
    t.cast(kill(), "Runeclaw Bear")
    assert t.life()[0] == 18 and t.names() == ["Runeclaw Bear", name]


@pytest.mark.parametrize(
    "text",
    [
        # What X is for isn't said.
        "When this creature enters, you may pay X life, where X is the number of cards in your "
        "hand. If you do, draw a card.",
        "When this creature enters, you may pay {1}{G} any number of times. When you pay this cost "
        "one or more times, draw a card.",
        # Asked for later, when it could be something else.
        "When this creature enters, you may pay X life, where X is the number of cards in your "
        "hand. If you do, draw X cards at the beginning of the next end step.",
        # Two different limits.
        "When this creature enters, you may pay {X}, where X is less than or equal to its power. If "
        "you do, draw X cards. X can't be greater than 3.",
        # Not where it was any more.
        "Whenever a creature you control dies, you may pay {1}. When you do, put a +1/+1 counter on "
        "that creature.",
    ],
)
def test_refused(text: str) -> None:
    with pytest.raises(Refused):
        PARSER.card(card(text, "Creature — Bear", power="2", toughness="2"))


def test_a_target_of_the_number_that_was_paid() -> None:
    """Halo Forager: the target is chosen once it is known what X is. [CR 603.12]"""
    name = new(
        "Test Forager",
        "When this creature enters, you may pay {X}. When you do, you may cast target instant or "
        "sorcery card with mana value X from a graveyard without paying its mana cost. If that spell "
        "would be put into a graveyard, exile it instead.",
    )
    for number, life, exiled in (1, 17, ["Lightning Bolt"]), (2, 20, []):
        t = Asked([], [name], graveyard=["Lightning Bolt"])
        t.number = number
        t.cast(name, *(["Lightning Bolt"] * 2 + [OPPONENT] if exiled else []))
        assert t.life() == (20, life)
        assert t.names("exile") == exiled
        assert t.names("graveyard") == ([] if exiled else ["Lightning Bolt"])


def test_the_card_that_was_paid_with() -> None:
    """Nexus of Becoming: not the one that was drawn before."""
    name = new(
        "Test Nexus",
        "Draw a card. Then you may exile an artifact or creature card from your hand. If you do, "
        "create a token that's a copy of the exiled card.",
        "Sorcery",
    )
    t = Table([], [name, "Centaur Courser", "Runeclaw Bear"])
    t.cast(name, "Centaur Courser")
    assert (t.names(), t.names("exile")) == (["Centaur Courser"], ["Centaur Courser"])
    t = Table([], [name, "Centaur Courser"])
    t.cast(name, yes=False)
    assert (t.names(), t.names("exile")) == ([], [])


def test_another_number_for_each_player() -> None:
    """As with Imposing Grandeur, nobody draws as many as somebody else."""
    name = new(
        "Test Grandeur",
        "Each player may draw cards equal to the number of creatures they control.",
        "Sorcery",
    )
    t = Table(["Runeclaw Bear"], [name], ["Hill Giant", "Grizzly Bears", "Centaur Courser"])
    t.cast(name)
    assert (t.drawn(0), t.drawn(1)) == (1, 3)


@pytest.mark.parametrize("number", [0, 3, 6])
def test_what_blocking_costs(number: int) -> None:
    """War Cadence: X is what was paid for the ability, however long ago that was."""
    name = new(
        "Test Cadence",
        "{X}{R}: This turn, creatures can't block unless their controller pays {X} for each blocking "
        "creature they control.",
        "Enchantment",
    )
    t = Asked([name, "Gray Ogre"], [], ["Hill Giant", "Grizzly Bears"])
    t.number = number
    t.activate(name)
    until(t, "Attackers")
    t.game.submit(T.Attack({t.the("Gray Ogre").id: OPPONENT}))
    d = until(t, "Blockers")
    t.game.submit(
        T.Block({t.the(b).id: (t.the("Gray Ogre").id,) for b in ("Hill Giant", "Grizzly Bears")})
    )
    until(t, "Priority")
    assert d and sum(c.tapped for c in t.cards(player=1)) == 2 * number
