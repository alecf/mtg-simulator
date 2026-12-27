""" "For each of them, ...", "for each creature, its controller ...": the same for one after the other.

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from test_library import Table
from test_rules_library import REST, Known
from test_rules_named_again import new

import mtg_sim.types as T
from mtg_cards import Refused


def paying(t: Table, name: str, *answers: bool) -> list[int]:
    """Casts it, and answers whether to pay in this order. Who was asked."""
    t.game.submit(T.Choose(t.options(T.Cast, name)[0]))
    asked: list[int] = []
    left = list(answers)
    for _ in range(200):
        d = t.game.decision
        assert d
        if d.reason == "Priority" and not t.game.observe(0).stack:
            assert not left, f"never asked: {left}"
            return asked
        if isinstance(d.kind, T.AskYesNo):
            asked.append(d.player)
            t.game.submit(T.YesNo(left.pop(0)))
        elif d.reason == "Priority":
            t.game.submit(T.Choose(0))
        else:
            t.answer([], True, False)
    raise AssertionError("it never ends")


def test_unless_they_pay_for_it() -> None:
    """Killing Wave: everybody for each of their own."""
    name = new(
        "Test Wave", "For each creature, its controller sacrifices it unless they pay 3 life."
    )
    t = Table(["Hill Giant", "Runeclaw Bear"], [name], ["Air Elemental"])
    asked = paying(t, name, True, False, True)
    assert sorted(asked) == [0, 0, 1]
    assert len(t.names()) == 1 and t.names(player=1) == ["Air Elemental"]
    assert t.life() == (17, 17)
    t = Table(["Hill Giant"], [name], ["Air Elemental"])
    paying(t, name, False, False)
    assert t.names() == t.names(player=1) == [] and t.life() == (20, 20)


def test_a_permanent_for_each() -> None:
    """Fade Away: another one for each creature that isn't paid for."""
    name = new(
        "Test Fade",
        "For each creature, its controller sacrifices a permanent of their choice unless they pay 1 "
        "life.",
    )
    t = Table(["Hill Giant", "Runeclaw Bear"], [name])
    before = len(t.cards())
    paying(t, name, False, False)
    assert len(t.cards()) == before - 2 and t.life() == (20, 20)
    t = Table(["Hill Giant", "Runeclaw Bear"], [name])
    paying(t, name, True, False)
    assert len(t.cards()) == before - 1 and t.life() == (19, 20)


def test_unless_anybody_pays() -> None:
    """Cleansing: whoever paid for one of them hasn't paid for the next."""
    name = new(
        "Test Cleansing Of All",
        "For each artifact, destroy that artifact unless any player pays 1 life.",
    )
    t = Table(["Sol Ring", "Mind Stone"], [name])
    paying(t, name, True, False, False, False)
    assert len(t.names()) == 1 and t.life() == (19, 20)
    t = Table(["Sol Ring", "Mind Stone"], [name])
    paying(t, name, False, False, False, False)
    assert t.names() == []


def test_each_card_or_life() -> None:
    """Moonlight Bargain."""
    name = new(
        "Test Bargain",
        "Look at the top three cards of your library. For each card, put that card into your "
        "graveyard unless you pay 2 life. Then put the rest into your hand.",
    )
    t = Known(["Hill Giant", "Sol Ring", "Runeclaw Bear", "Air Elemental"], [name])
    paying(t, name, True, False, True)
    assert t.names("hand") == ["Hill Giant", "Runeclaw Bear"]
    assert t.names("graveyard") == ["Sol Ring", name]
    assert t.life() == (16, 20)
    assert t.size_of() == 1 + len(REST)


def test_each_token_gets_its_own() -> None:
    """Goldwardens' Gambit."""
    name = new(
        "Test Gambit",
        "Create two 2/2 red Goblin creature tokens. They gain haste until end of turn. For each of "
        "those tokens, you may attach an Equipment you control to it.",
    )
    t = Table(["Bonesplitter", "Bonesplitter"], [name])
    ids = [c.id for c in t.cards() if c.name == "Bonesplitter"]
    t.cast(name, *ids)
    goblins = [c for c in t.cards() if c.name == "Goblin Token"]
    assert [(c.power, c.toughness) for c in goblins] == [(4, 2), (4, 2)]


def test_a_role_for_each_target() -> None:
    """Become Brutes."""
    name = new(
        "Test Brutes",
        "One or two target creatures each gain haste until end of turn. For each of those creatures, "
        "create a Monster Role token attached to it.",
    )
    t = Table(["Hill Giant", "Runeclaw Bear", "Air Elemental"], [name])
    t.cast(name, "Hill Giant", "Runeclaw Bear")
    assert (t.size("Hill Giant"), t.size("Runeclaw Bear")) == ((4, 4), (3, 3))
    assert t.size("Air Elemental") == (4, 4)


def test_a_counter_of_your_choice() -> None:
    """Invoke the Ancients."""
    name = new(
        "Test Invocation",
        "Create two 1/1 red Goblin creature tokens. For each of them, put your choice of a reach "
        "counter, a vigilance counter, or a trample counter on it.",
    )
    t = Table([], [name])
    t.cast(name)
    counters = [c.counters for c in t.cards() if c.name == "Goblin Token"]
    assert len(counters) == 2
    assert all(
        sum(c.values()) == 1 and c.keys() <= {"reach", "vigilance", "trample"} for c in counters
    )


@pytest.mark.parametrize(
    ("theirs", "lands"), [([], 0), (["Hill Giant"], 1), (["Hill Giant"] * 2, 2)]
)
def test_each_searches(theirs: list[str], lands: int) -> None:
    """Winds of Abandon."""
    name = new(
        "Test Winds",
        "Exile each creature you don't control. For each creature exiled this way, its controller "
        "searches their library for a basic land card. Those players put those cards onto the "
        "battlefield tapped, then shuffle.",
    )
    t = Table(["Hill Giant"], [name], theirs)
    before = len(t.cards(player=1))
    t.cast(name, *["Forest"] * lands)
    assert t.names() == ["Hill Giant"] and t.names(player=1) == []
    now = t.cards(player=1)
    assert len(now) == before - len(theirs) + lands
    assert [c.name for c in now if c.tapped] == ["Forest"] * lands


@pytest.mark.parametrize("overloaded", [False, True])
def test_overloaded(overloaded: bool) -> None:
    """Winds of Abandon as it is, for one of them and for each. [CR 702.96a]"""
    name = new(
        "Test Gales",
        "Exile target creature you don't control. For each creature exiled this way, its controller "
        "searches their library for a basic land card. Those players put those cards onto the "
        "battlefield tapped, then shuffle.\nOverload {4}{W}{W}",
    )
    t = Table(["Hill Giant"], [name], ["Hill Giant", "Runeclaw Bear"])
    before = len(t.cards(player=1))
    found = ["Forest", "Forest"] if overloaded else ["Runeclaw Bear", "Forest"]
    t.game.submit(T.Choose(t.options(T.Cast, name)[0]))
    t.game.submit(T.Choose(int(overloaded)))  # For which cost.
    t.settle(*found)
    assert t.names() == ["Hill Giant"]
    assert t.names(player=1) == ([] if overloaded else ["Hill Giant"])
    assert sum(c.tapped for c in t.cards(player=1)) == (2 if overloaded else 1)
    assert len(t.cards(player=1)) == before


def test_both_for_each() -> None:
    """ "And lose 1 life" is for each of them, too."""
    name = new(
        "Test Price",
        "Sacrifice any number of creatures. For each creature sacrificed this way, draw a card and "
        "lose 1 life.",
    )
    t = Table(["Hill Giant", "Runeclaw Bear", "Air Elemental"], [name])
    t.cast(name, "Hill Giant", "Runeclaw Bear")
    assert t.drawn() == 2 and t.life() == (18, 20)


@pytest.mark.parametrize(
    "text",
    [
        # Of what?
        "For each of them, put a reach counter on it.",
        "For each of those tokens, put a +1/+1 counter on it.",
        "Create a Treasure token. For each of those creatures, put a +1/+1 counter on it.",
        "Up to two target artifacts become blue until end of turn. For each of those creatures, put a "
        "+1/+1 counter on it.",
        "For each creature destroyed this way, its controller sacrifices it.",
    ],
)
def test_refused(text: str) -> None:
    with pytest.raises(Refused):
        new(f"Test {text}", text)
