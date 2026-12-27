"""What each player does with their own things, chosen card names, and more of coins and votes, with
the cards themselves. What is expected here was written from their text and the rules."""

from test_rules_choices import Chooser, Mode

from mtg_sim import types as T

BEAR, GIANT, ELF, ANGEL = "Runeclaw Bear", "Hill Giant", "Llanowar Elves", "Serra Angel"
MERFOLK = "Coral Merfolk"
THEM = T.Player(1)


def lands(t: Chooser, player: int = 0) -> int:
    return sum("Land" in str(c.types) for c in t.cards(player=player))


# ---- The rest is gone ----


def test_a_land_of_each_basic_land_type() -> None:
    t = Chooser([BEAR], ["Global Ruin"], ["Wastes"])
    t.cast("Global Ruin")
    assert lands(t) == lands(t, 1) == 5
    assert t.names() == [BEAR] and t.names(player=1) == []


# ---- Cards that are put back and drawn ----


# ---- Around the table ----


def test_until_nobody_puts_a_card() -> None:
    t = Chooser([], ["Eureka", BEAR, GIANT, "Shock"], their_hand=[ANGEL])
    t.cast("Eureka", BEAR, ANGEL, GIANT)
    assert t.names() == [GIANT, BEAR] and t.names(player=1) == [ANGEL]
    assert t.names("hand") == ["Shock"]


def test_nobody_puts_a_card() -> None:
    t = Chooser([], ["Eureka", BEAR], their_hand=[ANGEL])
    t.cast("Eureka")
    assert t.names() == t.names(player=1) == []


# ---- Oaths ----


def test_an_oath_of_who_has_fewer() -> None:
    t = Chooser(["Oath of Druids"], [], [BEAR], library={"Plains": 39, GIANT: 1}, step="End")
    t.to("Upkeep")  # The opponent's: nobody has more creatures than they do.
    assert t.names() == ["Oath of Druids"] and t.names(player=1) == [BEAR]
    t.to("End")
    t.to("Draw", THEM)
    assert t.names() == [GIANT, "Oath of Druids"] and t.names("graveyard") == []
    # All that was revealed before it, and the card of this turn.
    assert len(t.cards("graveyard")) == t.drawn() - 2


def test_an_oath_that_nobody_keeps() -> None:
    t = Chooser(["Oath of Druids"], [], [BEAR], library={"Plains": 39, GIANT: 1}, step="End")
    t.to("Upkeep")
    t.to("End")
    t.to("Draw", THEM, yes=False)
    assert t.names() == ["Oath of Druids"] and t.cards("graveyard") == []


# ---- Mana for each ----


def test_mana_for_each_that_untaps() -> None:
    t = Chooser(["Magnetic Mountain", MERFOLK, BEAR], step="PrecombatMain")
    t.attack(MERFOLK, BEAR)
    assert t.the(MERFOLK).tapped and t.the(BEAR).tapped
    t.to("Upkeep")
    t.to("End")
    t.to("Draw", MERFOLK)
    assert not t.the(MERFOLK).tapped and not t.the(BEAR).tapped


def test_no_mana_for_it() -> None:
    t = Chooser(["Magnetic Mountain", MERFOLK, BEAR], step="PrecombatMain")
    t.attack(MERFOLK, BEAR)
    t.to("Upkeep")
    t.to("End")
    t.to("Draw")
    assert t.the(MERFOLK).tapped and not t.the(BEAR).tapped


# ---- Types ----


def test_not_of_these_types() -> None:
    t = Chooser([BEAR, ELF], ["Harsh Mercy"], [GIANT, BEAR])
    t.cast("Harsh Mercy", "Bear", "Giant")
    assert t.names() == [BEAR] and t.names(player=1) == [GIANT, BEAR]


# ---- One thing or the other ----


# ---- Names ----


# ---- Cards drawn this turn ----


# ---- Votes ----


def test_a_vote_on_a_spell() -> None:
    t = Chooser([], ["Shock", "Split Decision"])
    t.game.submit(T.Choose(t.options(T.Cast, "Shock")[0]))
    left: list[object] = [THEM]
    while t.game.decision and t.game.decision.reason != "Priority":
        t.answer(left, True, False)
    t.cast("Split Decision", "Shock", Mode(1), Mode(0), THEM)
    assert t.life() == (20, 16)  # A tie copies it.


def test_land_for_mana() -> None:
    t = Chooser([], ["Collective Voyage"])
    before = lands(t), lands(t, 1)
    t.cast("Collective Voyage", 3, 1, *["Plains"] * 8)
    assert (lands(t), lands(t, 1)) == (before[0] + 4, before[1] + 4)
