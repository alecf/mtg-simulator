"""What was wrong when every card of the library was read again (part 4), in play.

What is expected here was written from the text of the cards and from the rules.
"""

from typing import Any

from test_library import OPPONENT, Table

from mtg_sim import types as T


def begin(t: Table, kind: type, name: str, *picks: Any, x: int | None = None) -> None:
    """Put this on the stack, and leave it there."""
    t.game.submit(T.Choose(t.options(kind, name)[0]))
    left = list(picks)
    while (d := t.game.decision) and d.reason != "Priority":
        if x is not None and "Number" in type(d.kind).__name__:
            t.game.submit(T.Number(x))
        else:
            t.answer(left, True, False)
    assert not left, f"never chosen: {left}"


# [CR 400.7]
def test_only_what_was_exiled_comes_back() -> None:
    name = "Clive, Ifrit's Dominant"
    t = Table([name])
    t.activate(name)
    assert t.names() == ["Ifrit, Warden of Inferno"]
    # Killed in response it is another object, which this neither exiles nor returns.
    t = Table([name], ["Murder"])
    begin(t, T.Activate, name)
    begin(t, T.Cast, "Murder", name)
    t.settle()
    assert t.names() == []
    assert t.names("graveyard") == [name, "Murder"]
    # The same if it returns only later.
    for killed in (False, True):
        t = Table(["Saltskitter"], ["Hill Giant", "Murder"], step="Upkeep")
        t.to("PrecombatMain")
        begin(t, T.Cast, "Hill Giant")
        while "Hill Giant" not in t.names():
            t.game.submit(T.Choose(0))
        if killed:
            begin(t, T.Cast, "Murder", "Saltskitter")
        t.settle()
        assert "Saltskitter" not in t.names()
        t.to("End")
        assert ("Saltskitter" in t.names()) is not killed


# [CR 400.7]
def test_a_returned_creature_is_another_one() -> None:
    t = Table(graveyard=["Evershrike"], hand=["Rancor"])
    begin(t, T.Activate, "Evershrike", x=0)
    begin(t, T.Activate, "Evershrike", x=2)
    t.settle("Rancor")
    # The first ability finds no card to return, and what the second returned isn't its creature.
    assert t.names() == ["Evershrike", "Rancor"]
    # But one that gets no Aura is exiled.
    t = Table(graveyard=["Evershrike"])
    t.activate("Evershrike")
    assert (t.names(), t.names("exile")) == ([], ["Evershrike"])


def orders(t: Table) -> list[tuple[int, int]]:
    """Who is asked in which order cards go, and of how many, until the stack is empty."""
    asked = []
    while t.game.observe(0).stack:
        d = t.game.decision
        assert d
        if d.reason == "Priority":
            t.game.submit(T.Choose(0))
            continue
        if isinstance(d.kind, T.SelectObjects) and d.kind.ordered:
            asked.append((d.player, len(d.kind.candidates)))
        t.answer([], True, False)
    return asked


# [CR 401.4]
def test_owners_arrange_their_own_cards() -> None:
    lands = ["Karakas", "Mishra's Factory"]
    t = Table(hand=["Plow Under"], theirs=lands)
    begin(t, T.Cast, "Plow Under", *lands)
    assert orders(t) == [(1, 2)]
    assert t.names(player=1) == []
    assert t.game.observe(0).players[1].library_size == 42
    t = Table(
        ["Rest in Peace", "Glorious Anthem"],
        ["Harmonic Convergence"],
        ["Propaganda", "Ghostly Prison", "Glorious Anthem"],
    )
    begin(t, T.Cast, "Harmonic Convergence")
    assert orders(t) == [(0, 2), (1, 3)]
    assert t.names() == t.names(player=1) == []


# [CR 110.1, 303.4b]
def test_an_enchanted_player_is_no_permanent() -> None:
    t = Table(hand=["Curse of Bloodletting", "Cut the Earthly Bond"])
    t.cast("Curse of Bloodletting", OPPONENT)
    assert not t.options(T.Cast, "Cut the Earthly Bond")
    t = Table(["Runeclaw Bear"], ["Rancor", "Cut the Earthly Bond"])
    t.cast("Rancor", "Runeclaw Bear")
    t.cast("Cut the Earthly Bond", "Runeclaw Bear")
    assert t.names("hand") == ["Rancor", "Runeclaw Bear"]


# [CR 510.1a]
def test_no_combat_damage() -> None:
    t = Table(["Ophidian"])
    t.attack("Ophidian")
    assert (t.life(), t.drawn()) == ((20, 20), 1)


# [CR 118.12]
def test_an_empty_hand_or_graveyard_can_be_exiled() -> None:
    # Ghost Quarter adds the colorless mana.
    t = Table(["Ghost Quarter"], ["Herigast, Erupting Nullkite"])
    t.cast("Herigast, Erupting Nullkite")
    assert t.drawn() == 3
    t = Table(["Ghost Quarter"], ["Herigast, Erupting Nullkite", "Hill Giant"])
    t.cast("Herigast, Erupting Nullkite", yes=False)
    assert (t.drawn(), t.names("exile")) == (0, [])
    for yes, life in ((True, 17), (False, 20)):
        t = Table(hand=["Lightning Bolt", "Grip of Amnesia"])
        begin(t, T.Cast, "Lightning Bolt", OPPONENT)
        begin(t, T.Cast, "Grip of Amnesia", "Lightning Bolt")
        t.settle(yes=yes)
        assert (t.life()[1], t.drawn()) == (life, 1)
