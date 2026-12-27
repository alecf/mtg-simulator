"""Cards that say something of their own: chances and votes, copies, targets that are named first, and what
is exiled from libraries. What is expected here was written from their text and the rules."""

import pytest
from test_rules_choices import Chooser, Mode, new, refused

from mtg_sim import types as T

BEAR, GIANT, ELF, ANGEL = "Runeclaw Bear", "Hill Giant", "Llanowar Elves", "Serra Angel"
ME, THEM = T.Player(0), T.Player(1)


def begin(t: Chooser, name: str, *picks: object) -> None:
    """Cast this, and leave it on the stack."""
    t.game.submit(T.Choose(t.options(T.Cast, name)[0]))
    left = list(picks)
    while t.game.decision and t.game.decision.reason != "Priority":
        t.answer(left, True, False)
    assert not left


def left_in(t: Chooser, player: int) -> int:
    return int(t.game.observe(0).players[player].library_size)


# ---- Chance ----


def test_both_sides_of_a_coin() -> None:
    seen = set()
    for seed in range(1, 12):
        t = Chooser(["Goblin Lyre", BEAR], [], [BEAR, GIANT, ELF], seed=seed)
        t.activate("Goblin Lyre", THEM)
        seen.add(t.life())
    # One for my creature, or three for theirs.
    assert seen == {(20, 19), (17, 20)}


def test_a_coin_at_the_end_of_the_turn() -> None:
    seen = set()
    for seed in range(1, 12):
        t = Chooser(["Goblin Kites", BEAR], seed=seed)
        t.activate("Goblin Kites", BEAR)
        assert "Flying" in t.keywords(BEAR)
        t.to("End")
        seen.add(tuple(t.names()))
    assert seen == {("Goblin Kites",), ("Goblin Kites", BEAR)}


def test_it_goes_to_an_opponent() -> None:
    seen = set()
    for seed in range(1, 12):
        t = Chooser(["Goblin Festival"], seed=seed)
        t.activate("Goblin Festival", THEM)
        assert t.life() == (20, 19)
        seen.add(tuple(t.names(player=1)))
    assert seen == {(), ("Goblin Festival",)}


# ---- Votes ----


def test_protection_from_what_was_voted_for() -> None:
    t = Chooser([], ["Council Guardian", "Shock", "Vapor Snag"])
    t.cast("Council Guardian", Mode(2), Mode(1))  # Red, black.
    assert t.options(T.Cast, "Shock")
    with pytest.raises(AssertionError):
        begin(t, "Shock", "Council Guardian")
    t = Chooser([], ["Council Guardian", "Vapor Snag"])
    t.cast("Council Guardian", Mode(2), Mode(1))
    t.cast("Vapor Snag", "Council Guardian")
    assert t.names() == []


def test_land_and_cards_for_votes() -> None:
    t = Chooser([], ["Travel Through Caradhras"], graveyard=[BEAR, GIANT])
    lands = len(t.cards())
    t.cast("Travel Through Caradhras", Mode(0), Mode(1), "Plains", GIANT)
    assert len(t.cards()) == lands + 1 and t.names("hand") == [GIANT]
    assert t.names("exile") == ["Travel Through Caradhras"]


# ---- Fame or fortune ----


# ---- Somebody's greatest creature ----


def test_each_loses_their_greatest() -> None:
    t = Chooser([], ["Shadowgrange Archfiend"], [BEAR, GIANT, ELF])
    t.cast("Shadowgrange Archfiend")
    assert t.names(player=1) == [ELF, BEAR] and t.life() == (23, 20)
    t = Chooser([], ["Shadowgrange Archfiend"])
    t.cast("Shadowgrange Archfiend")
    assert t.life() == (20, 20)


@pytest.mark.parametrize(("graveyard", "life"), [((), 20), (("Shock", "Shock"), 17)])
def test_the_power_of_what_they_exiled(graveyard: tuple[str, ...], life: int) -> None:
    t = Chooser([], ["Olórin's Searing Light"], [BEAR, GIANT], graveyard=graveyard)
    t.cast("Olórin's Searing Light")
    assert t.names(player=1) == [BEAR] and t.names("exile", 1) == [GIANT] and t.life() == (20, life)


# ---- Targets that are named first ----


def test_any_target_and_what_is_revealed() -> None:
    t = Chooser([], ["Erratic Explosion"], library={GIANT: 9})
    t.cast("Erratic Explosion", THEM)
    assert t.life() == (20, 16) and left_in(t, 0) == 9
    t = Chooser([], ["Erratic Explosion"], library={"Plains": 9})
    t.cast("Erratic Explosion", THEM)
    assert t.life() == (20, 20) and left_in(t, 0) == 9


# ---- Copies ----


# ---- From the tops of libraries ----


# ---- Hands and graveyards into the library ----


# ---- One of three ----


def test_what_is_tapped_or_untapped() -> None:
    t = Chooser([BEAR], ["Turnabout"], [GIANT])
    t.cast("Turnabout", THEM, Mode(1), Mode(0))
    assert t.the(GIANT).tapped and not t.the(BEAR).tapped
    assert not any(c.tapped for c in t.cards(player=1) if c.name == "Plains")


# ---- A spell for a creature ----


def test_a_spell_for_this_creature() -> None:
    t = Chooser(["Perplexing Chimera"], active=1, their_hand=[BEAR])
    while t.game.decision and t.game.decision.player != 1:
        t.game.submit(T.Choose(0))
    t.cast(BEAR)
    assert t.names() == [BEAR] and t.names(player=1) == ["Perplexing Chimera"]


@pytest.mark.parametrize(
    "text",
    [
        "Choose any target. Draw a card.",
        "Each opponent sacrifices a creature with the greatest power among all creatures.",
    ],
)
def test_what_is_not_read(text: str) -> None:
    refused(text, "Sorcery")


def test_have_somebody_do_it() -> None:
    name = new(
        "Test Bargain",
        "You may have target opponent draw a card. If you do, you gain 3 life.",
        "Sorcery",
    )
    t = Chooser([], [name, name])
    t.cast(name, THEM)
    assert t.life() == (23, 20) and t.drawn(1) == 1
    t.cast(name, THEM, yes=False)
    assert t.life() == (23, 20) and t.drawn(1) == 1
