"""The last single cards of what is chosen, in play. What is expected was written from the texts and the
rules."""

import pytest
from test_library import BASICS
from test_rules_choices import Chooser, Mode

from mtg_sim import types as T

BEAR, GIANT, ELF, ANGEL = "Runeclaw Bear", "Hill Giant", "Llanowar Elves", "Serra Angel"
SHOCK, BOLT = "Shock", "Lightning Bolt"
ME, THEM = T.Player(0), T.Player(1)


def test_a_mutant_makes_an_elf_of_a_bear() -> None:
    m = "Mistform Mutant"
    t = Chooser([m, BEAR], [])
    t.activate(m, BEAR, "Elf")
    assert "Elf" in t.the(BEAR).subtypes and "Bear" not in t.the(BEAR).subtypes


def test_two_natures() -> None:
    d = "Dual Nature"
    t = Chooser([d], [BEAR, SHOCK], [ELF])
    t.cast(BEAR)
    t.settle()
    assert t.names() == sorted([BEAR, BEAR, d])
    [own] = [c.id for c in t.cards() if c.name == BEAR and not c.token]
    t.cast(SHOCK, own)
    t.settle()
    # The one that wasn't a token has died, so its double goes; an elf that was here stays.
    assert t.names() == [d] and t.names(player=1) == [ELF]


def test_two_natures_and_only_the_double_dies() -> None:
    d = "Dual Nature"
    t = Chooser([d], [BEAR, SHOCK])
    t.cast(BEAR)
    t.settle()
    [double] = [c.id for c in t.cards() if c.name == BEAR and c.token]
    t.cast(SHOCK, double)
    t.settle()
    assert t.names() == sorted([BEAR, d])


def test_two_natures_that_leave() -> None:
    d = "Dual Nature"
    t = Chooser([d], [BEAR, "Demystify"])
    t.cast(BEAR)
    t.settle()
    t.cast("Demystify", d)
    t.settle()
    assert t.names() == [BEAR]


def test_all_bend_or_break() -> None:
    t = Chooser([BEAR], ["Bend or Break"], [GIANT])
    t.cast("Bend or Break")
    # Whatever the piles are, what was not destroyed is tapped, and creatures stay.
    left = [[c for c in t.cards(player=p) if c.name in BASICS] for p in (0, 1)]
    assert all(c.tapped for lands in left for c in lands) and any(len(x) < 24 for x in left)
    assert t.names() == [BEAR] and t.names(player=1) == [GIANT]


def through_combat(t: Chooser, attackers: list[str], *picks: object) -> tuple[set[str], set[str]]:
    """Play until the main phase after combat. Who could attack, and who could block."""
    names = {c.id: c.name for p in (0, 1) for c in t.cards(player=p)}
    could: tuple[set[str], set[str]] = (set(), set())
    left = list(picks)
    for _ in range(300):
        d = t.game.decision
        assert d
        if t.game.observe(0).step == "PostcombatMain":
            assert not left
            return could
        if d.reason == "Attackers":
            could[0].update(n for i, n in names.items() if str(i) in str(d.kind))
            whom = T.Player(1 - t.game.observe(0).active)
            t.game.submit(T.Attack({t.the(n).id: whom for n in attackers}))
        elif d.reason == "Blockers":
            could[1].update(n for i, n in names.items() if str(i) in str(d.kind))
            t.game.submit(T.Block({}))
        elif d.reason == "Priority":
            t.game.submit(T.Choose(0))
        else:
            t.answer(left, True, False)
    raise AssertionError("combat never ends")


@pytest.mark.parametrize(("side", "able"), [("left", {BEAR, ANGEL}), ("right", {ELF, ANGEL})])
def test_a_raging_river(side: str, able: set[str]) -> None:
    t = Chooser(["Raging River", GIANT], [], [BEAR, ELF, ANGEL])
    _, blockers = through_combat(t, [GIANT], BEAR, Mode(["left", "right"].index(side)))
    assert blockers - {GIANT} == able


def test_an_oracle() -> None:
    o = "Oracle en-Vec"
    t = Chooser([o], [], [BEAR, GIANT, ELF])
    t.activate(o, THEM, BEAR, ELF)
    t.to("End")
    t.to("Upkeep")
    # The bear is made to attack, and doing without the elf isn't allowed either.
    with pytest.raises(Exception, match="."):
        through_combat(t, [])


def test_an_oracle_and_all_attack() -> None:
    o = "Oracle en-Vec"
    t = Chooser([o], [], [BEAR, GIANT, ELF])
    t.activate(o, THEM, BEAR, ELF)
    t.to("End")
    t.to("Upkeep")
    could, _ = through_combat(t, [BEAR, ELF])
    assert GIANT not in could and {BEAR, ELF} <= could
    t.to("End")
    t.settle()
    assert t.names(player=1) == sorted([BEAR, GIANT, ELF])


def test_an_oracle_whose_chosen_stay_home() -> None:
    """What is tapped can't attack, and is destroyed for it."""
    o = "Oracle en-Vec"
    t = Chooser([o, "Icy Manipulator"], [], [BEAR, GIANT])
    t.activate(o, THEM, BEAR)
    t.to("End")
    t.to("Upkeep")
    t.game.submit(T.Choose(0))  # They pass, and I may.
    t.activate("Icy Manipulator", BEAR)
    could, _ = through_combat(t, [])
    assert GIANT not in could
    t.to("End")
    t.settle()
    assert t.names(player=1) == [GIANT]


def test_a_beam_is_split() -> None:
    b = "Beamsplitter Mage"
    t = Chooser([b, BEAR, ELF], ["Giant Growth"], [GIANT])
    t.cast("Giant Growth", b, BEAR)
    t.settle()
    assert (t.size(b), t.size(BEAR), t.size(ELF)) == ((5, 5), (5, 5), (1, 1))


def test_no_beam_without_another() -> None:
    b = "Beamsplitter Mage"
    t = Chooser([b], ["Giant Growth"], [GIANT])
    t.cast("Giant Growth", b)
    t.settle()
    assert t.size(b) == (5, 5) and t.size(GIANT) == (3, 3)
    t = Chooser([b, BEAR], ["Giant Growth"])
    t.cast("Giant Growth", BEAR)
    t.settle()
    assert t.size(b) == (2, 2) and t.size(BEAR) == (5, 5)
