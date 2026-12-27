"""What several things have to be like together, modes that can be chosen once, and what lasts until
your next turn, from their Oracle text.

What is expected here was written from the text and the rules, not from the definitions.
"""

from typing import Any

import pytest
from test_library import Table, next_upkeep
from test_rules_sheets import add, card, kind, refused

from mtg_sim import types as T

add(
    card("Small Bear", ""),
    card("Twin Bear", ""),
    card("Great Bear", "", mana_cost="{5}{G}", power="5", toughness="5"),
    card("Lone Human", "", "Creature — Human"),
)


def on(t: Table, name: str) -> list[str]:
    """What can be chosen first for the spell that is cast."""
    t.game.submit(T.Choose(t.options(T.Cast, name)[0]))
    return offered(t)


def offered(t: Table) -> list[str]:
    d = t.game.decision
    assert d and isinstance(d.kind, T.SelectObjects), d
    zones = ("battlefield", "graveyard")
    names = {c.id: c.name for p in (0, 1) for z in zones for c in t.cards(z, p)}
    return sorted(names[c] for c in d.kind.candidates)


# ---- Together ----


def test_with_a_total_of() -> None:
    """[CR 601.2c]"""
    text = (
        "Return any number of target creature cards with total mana value 4 or less from your "
        "graveyard to the battlefield."
    )
    add(card("Call Bear", text, "Sorcery"))
    t = Table(hand=["Call Bear"], graveyard=["Small Bear", "Twin Bear", "Great Bear", "Lone Human"])
    t.cast("Call Bear", "Small Bear", "Twin Bear")
    assert t.names() == ["Small Bear", "Twin Bear"]
    assert t.names("graveyard") == ["Call Bear", "Great Bear", "Lone Human"]
    t = Table(hand=["Call Bear"], graveyard=["Great Bear"])
    t.cast("Call Bear")
    assert t.names() == []


def test_more_than_the_total_is_not_offered() -> None:
    t = Table(hand=["Call Bear"], graveyard=["Small Bear", "Twin Bear", "Lone Human"])
    with pytest.raises(AssertionError, match="never chosen"):
        t.cast("Call Bear", "Small Bear", "Twin Bear", "Lone Human")


def test_with_different_names() -> None:
    text = "Search your library for up to two creature cards with different names, put them onto the battlefield, then shuffle."
    add(card("Pair Bear", text, "Sorcery"))
    t = Table(hand=["Pair Bear"], library={"Small Bear": 3, "Twin Bear": 3})
    t.cast("Pair Bear", "Small Bear", "Twin Bear")
    assert t.names() == ["Small Bear", "Twin Bear"]
    t = Table(hand=["Pair Bear"], library={"Small Bear": 5})
    with pytest.raises(AssertionError, match="never chosen"):
        t.cast("Pair Bear", "Small Bear", "Small Bear")


def test_that_share_a_creature_type() -> None:
    text = "Return two target creature cards that share a creature type from your graveyard to your hand."
    add(card("Kin Bear", text, "Sorcery"))
    t = Table(hand=["Kin Bear"], graveyard=["Small Bear", "Lone Human", "Twin Bear"])
    t.cast("Kin Bear", "Small Bear", "Twin Bear")
    assert t.names("hand") == ["Small Bear", "Twin Bear"]
    # Without two that do, it can't be cast. [CR 601.2c]
    t = Table(hand=["Kin Bear"], graveyard=["Small Bear", "Lone Human"])
    assert t.options(T.Cast, "Kin Bear") == []


def test_controlled_by_different_players() -> None:
    text = "Choose two target creatures controlled by different players. Return those creatures to their owners' hands."
    add(card("Away Bear", text, "Sorcery"))
    t = Table(["Small Bear", "Twin Bear"], ["Away Bear"], ["Great Bear"])
    t.cast("Away Bear", "Small Bear", "Great Bear")
    assert (t.names(), t.names(player=1)) == (["Twin Bear"], [])
    t = Table(["Small Bear", "Twin Bear"], ["Away Bear"])
    assert t.options(T.Cast, "Away Bear") == []


def test_what_can_only_be_said_of_several() -> None:
    for text in (
        "Destroy target creature with total power 4 or less.",
        "Destroy target creature with different names.",
        "Destroy all creatures with different names.",
        "Exile up to two target creatures and up to two target artifacts with different names.",
    ):
        assert refused(card("Unclear Bear", text, "Sorcery")), text


# ---- Modes ----

ONCE = "{{1}}: Choose one that hasn't been chosen{} —\n• You gain 1 life.\n• You gain 10 life."


def modes(t: Table, name: str) -> list[Any]:
    t.game.submit(T.Choose(t.options(T.Activate, name)[0]))
    d = t.game.decision
    assert d
    return [o for o in kind(d).options if isinstance(o, T.ChooseMode)] if d.reason == "Mode" else []


# ---- Until your next turn, and in other players' turns ----


def test_until_your_next_turn() -> None:
    text = "Until your next turn, whenever a creature becomes tapped, destroy it."
    add(card("Still Bear", text, "Sorcery"), card("Tap Bear", "{T}: You gain 1 life."))
    t = Table(["Tap Bear"] * 2, hand=["Still Bear"])
    t.cast("Still Bear")
    t.activate("Tap Bear")
    assert (t.names(), t.life()[0]) == (["Tap Bear"], 21)
    next_upkeep(t)
    next_upkeep(t)
    t.activate("Tap Bear")
    assert (t.names(), t.life()[0]) == (["Tap Bear"], 22)


@pytest.mark.parametrize(("name", "tapped"), [("Tap Bear", True), ("Awake Bear", False)])
def test_untapped_in_the_other_turn_as_well(name: str, tapped: bool) -> None:
    """[CR 502.3]"""
    add(
        card(
            "Awake Bear",
            "Untap Awake Bear during each other player's untap step.\n{T}: You gain 1 life.",
        )
    )
    t = Table([name])
    t.activate(name)
    assert t.the(name).tapped
    next_upkeep(t)
    assert t.the(name).tapped == tapped


def test_with_one_of_these_costs() -> None:
    text = "Search your library for a creature card with mana cost {0} or {1}, put it into your hand, then shuffle."
    add(
        card("Saga Bear", text, "Sorcery"),
        card("Cheap Bear", "", mana_cost="{1}"),
        card("Green Bear", "", mana_cost="{G}"),
    )
    t = Table(hand=["Saga Bear"], library={"Green Bear": 3, "Cheap Bear": 1, "Small Bear": 3})
    t.cast("Saga Bear", "Cheap Bear")
    assert t.names("hand") == ["Cheap Bear"]
    t = Table(hand=["Saga Bear"], library={"Green Bear": 5})
    t.cast("Saga Bear")
    assert t.names("hand") == []
