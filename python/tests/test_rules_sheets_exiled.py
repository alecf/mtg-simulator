"""Cards "exiled with" an object, which its other abilities are about, from their Oracle text.

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from test_library import Table
from test_rules_sheets import add, card, refused

from mtg_cards import Parser
from mtg_sim import types

GONE = "Sacrifice this creature: You gain 1 life."


def test_returned_when_it_leaves() -> None:
    # [CR 607.2a]
    text = (
        "When this creature enters, exile target land.\nWhen this creature leaves the battlefield, "
        f"return the exiled card to the battlefield under its owner's control.\n{GONE}"
    )
    add(card("Jailer Bear", text))
    t = Table(theirs=["Sol Ring", "Cephalid Coliseum"], hand=["Jailer Bear"])
    t.cast("Jailer Bear", "Cephalid Coliseum")
    assert t.names("battlefield", 1) == ["Sol Ring"]
    t.activate("Jailer Bear")
    assert sorted(t.names("battlefield", 1)) == ["Cephalid Coliseum", "Sol Ring"]


def test_each_object_knows_its_own() -> None:
    # What another card with the same name exiled isn't "exiled with" this one. [CR 607.2a, 607.3]
    text = (
        "{1}: Exile target card from your graveyard.\n"
        "{2}, Sacrifice this creature: Return all cards exiled with this creature to their owner's hand."
    )
    add(card("Keeper Bear", text))
    t = Table(["Keeper Bear", "Keeper Bear"], graveyard=["Shock", "Opt"])
    t.activate("Keeper Bear", "Shock", nth=0)
    t.activate("Keeper Bear", "Opt", nth=2)
    assert sorted(t.names("exile")) == ["Opt", "Shock"]
    t.activate("Keeper Bear", nth=0)
    assert (t.names("hand"), t.names("exile")) == (["Shock"], ["Opt"])


def test_chapters_are_linked() -> None:
    text = (
        "I — Exile target creature.\nII — You gain 1 life.\n"
        "III — Return the exiled card to the battlefield under its owner's control."
    )
    said = Parser({"Saga"}).card(card("Caged Tale", text, "Enchantment — Saga"))
    assert said.count('Link("exiled")') == 1
    assert 'All([In(Exile), Among(Linked("exiled"))])' in said


def test_a_token_as_large_as_the_exiled_card() -> None:
    text = (
        "When this creature enters, exile up to one target creature.\nWhen this creature leaves the "
        "battlefield, the exiled card's owner creates an X/X white Spirit creature token, where X is "
        f"the mana value of the exiled card.\n{GONE}"
    )
    add(card("Ghostly Bear", text))
    t = Table(theirs=["Runeclaw Bear"], hand=["Ghostly Bear"])
    t.cast("Ghostly Bear", "Runeclaw Bear")
    t.activate("Ghostly Bear")
    assert t.names("battlefield", 1) == ["Spirit Token"]
    assert t.size("Spirit Token") == (2, 2)
    # Nothing was exiled, so nobody owns it.
    t = Table(theirs=["Runeclaw Bear"], hand=["Ghostly Bear"])
    t.cast("Ghostly Bear")
    t.activate("Ghostly Bear")
    assert t.names() == []
    assert t.names("battlefield", 1) == ["Runeclaw Bear"]


def test_x_is_what_the_card_costs() -> None:
    # Nobody chooses X. [CR 107.3c]
    text = (
        "When this creature enters, you may exile a creature card from your hand.\n"
        "{X}: Create a token that's a copy of the exiled card. X is the mana value of that card."
    )
    add(card("Foundry Bear", text))
    t = Table(hand=["Foundry Bear", "Runeclaw Bear"])
    t.cast("Foundry Bear")
    assert t.names("exile") == ["Runeclaw Bear"]
    t.activate("Foundry Bear")
    assert sorted(t.names()) == ["Foundry Bear", "Runeclaw Bear"]


def test_abilities_of_the_exiled_cards() -> None:
    # [CR 607.5]
    text = (
        "{2}: Exile target card from your graveyard.\nThis creature has all activated abilities of "
        "all creature cards exiled with this creature."
    )
    add(card("Cauldron Bear", text), card("Wise Bear", "{1}: Draw a card."))
    t = Table(["Cauldron Bear"], graveyard=["Wise Bear"])
    t.activate("Cauldron Bear", "Wise Bear")
    t.activate("Cauldron Bear", nth=0)
    assert t.drawn() == 1


@pytest.mark.parametrize(
    "text",
    [
        # Nothing is exiled with it.
        "{1}: Return a card exiled with this creature to its owner's hand.",
        # What was exiled to pay for something isn't linked yet.
        "{1}, Exile a card from your graveyard: You gain 1 life.\n"
        "{2}: Return a card exiled with this creature to its owner's hand.",
        # A card that is exiled face down is neither a creature card nor anything else. [CR 406.3a]
        "{1}: Exile the top card of your library face down.\n"
        "{2}: Return a creature card exiled with this creature to its owner's hand.",
        # The token's ability is about what another object exiled.
        "Whenever another creature dies, exile it. Create a 1/1 white Spirit creature token with "
        '"When this token leaves the battlefield, return the exiled card to its owner\'s hand."',
        # Only one spell, some time in the turn.
        "{1}: Exile target card from a graveyard.\n{2}: Until end of turn, you may cast a creature "
        "spell from among cards exiled with this creature.",
    ],
)
def test_refused(text: str) -> None:
    assert refused(card("Odd Bear", text))


def test_from_either_zone() -> None:
    text = (
        "When this creature enters, you may exile up to three other target creatures from the "
        "battlefield and/or creature cards from graveyards.\nWhen this creature leaves the "
        f"battlefield, return the exiled cards to their owners' hands.\n{GONE}"
    )
    add(card("Serene Bear", text))
    t = Table(theirs=["Runeclaw Bear"], hand=["Serene Bear"], graveyard=["Wise Bear", "Shock"])
    t.cast("Serene Bear", "Runeclaw Bear", "Wise Bear")
    assert (t.names("graveyard"), t.names("battlefield", 1)) == (["Shock"], [])
    t.activate("Serene Bear")
    assert (t.names("hand"), t.names("hand", 1)) == (["Wise Bear"], ["Runeclaw Bear"])


def test_restart_with_what_was_exiled() -> None:
    # [CR 728.4, 728.5]
    text = (
        "{1}: Exile target permanent.\n{2}: Restart the game, leaving in exile all non-Aura permanent "
        "cards exiled with this creature. Then put those cards onto the battlefield under your control."
    )
    add(card("Free Bear", text))
    t = Table(["Free Bear"], theirs=["Runeclaw Bear"])
    t.activate("Free Bear", "Runeclaw Bear")
    t.game.submit(types.Choose(t.options(types.Activate, "Free Bear")[1]))
    for _ in range(40):
        if t.names() == ["Runeclaw Bear"]:
            break
        d = t.game.decision
        assert d
        t.game.submit(types.Choose(0) if d.reason == "Priority" else t.game.suggest())
    assert t.names() == ["Runeclaw Bear"]
    assert t.game.observe(0).turn <= 1
