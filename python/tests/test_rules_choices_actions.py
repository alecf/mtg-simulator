"""Dungeons, the monarch, energy, the Ring, Attractions, and targets chosen for each player, from
Oracle text. What is expected was written from the text and the rules."""

import pytest
from test_rules_choices import Chooser, meaning, new, refused

from mtg_sim import types as T

ENERGY = "{E}"


def energy(t: Chooser, player: int = 0) -> int:
    counters: dict[str, int] = dict(t.game.observe(player).players[player].counters)
    return counters.get("energy", 0)


# ---- Dungeons, the monarch, the initiative ----


def test_a_dungeon() -> None:
    name = new("Test Delver", "Venture into the dungeon. Draw a card.", "Sorcery")
    t = Chooser([], [name, name])
    assert t.game.observe(0).players[0].room is None
    t.cast(name)
    first = t.game.observe(0).players[0].room
    assert first is not None and t.drawn() >= 1
    t.cast(name)
    assert t.game.observe(0).players[0].room not in (None, first)


def test_the_initiative_and_the_monarch() -> None:
    name = new(
        "Test Crier", "Target player becomes the monarch. You take the initiative.", "Sorcery"
    )
    t = Chooser([], [name])
    assert t.game.observe(0).monarch is None
    t.cast(name, T.Player(1))
    view = t.game.observe(0)
    assert (view.monarch, view.initiative) == (1, 0)


def test_if_that_player_is_the_monarch() -> None:
    ron = meaning(
        "Whenever a creature attacks one of your opponents, if that player is the monarch, draw a card."
    )
    # The player that attacking is about is the one who is attacked.
    assert "only_if: " in ron and "TriggeringPlayer" in ron and "Holds(Monarch)" in ron


# ---- Energy ----


@pytest.mark.parametrize(
    ("text", "many"),
    [
        ("You get {E}{E}.", 2),
        ("You get six {E}.", 6),
        ("You get {E} for each land you control.", 25),
        ("You get an amount of {E} equal to the number of lands you control.", 25),
        ("You gain 3 life and get {E}{E}{E}.", 3),
    ],
)
def test_getting_energy(text: str, many: int) -> None:
    name = new(f"Test Coil {many} {len(text)}", text, "Sorcery")
    t = Chooser([], [name])
    t.cast(name)
    assert (energy(t), energy(t, 1)) == (many, 0)


def test_when_you_get_energy() -> None:
    """It is once, however much it was."""
    new("Test Meter", "Whenever you get one or more {E}, you gain that much life.", "Artifact")
    name = new("Test Spark", "You get {E}{E}{E}.", "Sorcery")
    t = Chooser(["Test Meter"], [name])
    t.cast(name)
    assert t.life() == (23, 20)


def test_paying_any_amount_of_energy() -> None:
    name = new(
        "Test Lightning",
        "Choose target creature. You get {E}{E}{E}, then you may pay any amount of {E}. "
        "Test Lightning deals that much damage to that creature.",
        "Instant",
    )
    for paid, there, left in ((2, False, 1), (1, True, 2), (0, True, 3)):
        t = Chooser([], [name], ["Runeclaw Bear"])
        t.cast(name, "Runeclaw Bear", paid)
        assert ("Runeclaw Bear" in t.names(player=1), energy(t)) == (there, left)
    t = Chooser([], [name], ["Runeclaw Bear"])
    t.cast(name, "Runeclaw Bear", yes=False)
    assert ("Runeclaw Bear" in t.names(player=1), energy(t)) == (True, 3)


def test_paying_one_or_more_energy() -> None:
    name = new(
        "Test Surge",
        "You get {E}{E}. Then you may pay one or more {E}. If you do, you gain that much life and draw a card.",
        "Sorcery",
    )
    for paid, life, drawn in ((2, 22, 1), (1, 21, 1), (0, 20, 0)):
        t = Chooser([], [name])
        t.cast(name, paid)
        assert (t.life()[0], t.drawn(), energy(t)) == (life, drawn, 2 - paid)


def test_energy_for_the_mana_value() -> None:
    name = new(
        "Test Coup",
        "Choose target creature. You get {E}{E}, then you may pay an amount of {E} equal to that "
        "creature's mana value. If you do, gain control of it.",
        "Sorcery",
    )
    t = Chooser([], [name], ["Runeclaw Bear"])
    t.cast(name, "Runeclaw Bear")
    assert t.names() == ["Runeclaw Bear"] and energy(t) == 0
    t = Chooser([], [name], ["Hill Giant"])  # It costs 4, and there are only 2.
    t.cast(name, "Hill Giant")
    assert t.names() == [] and energy(t) == 2


# ---- The Ring ----


def test_the_ring() -> None:
    watcher = new("Test Watcher", "Whenever the Ring tempts you, if you chose a creature other than Test Watcher as your Ring-bearer, draw a card.")  # fmt: skip
    name = new("Test Ring", "The Ring tempts you.", "Sorcery")
    for bearer, drawn in ((watcher, 0), ("Runeclaw Bear", 1)):
        t = Chooser([watcher, "Runeclaw Bear"], [name])
        t.cast(name, bearer)
        assert t.drawn() == drawn


def test_who_has_a_ring_bearer() -> None:
    new("Test Ring", "The Ring tempts you.", "Sorcery")
    name = new("Test Ranger", "When this creature enters, if you don't control a Ring-bearer, you gain 3 life.")  # fmt: skip
    t = Chooser(["Runeclaw Bear"], ["Test Ring", name, name])
    t.cast(name)
    assert t.life() == (23, 20)
    t.cast("Test Ring", "Runeclaw Bear")
    t.cast(name)
    assert t.life() == (23, 20)


# ---- Attractions, evidence, plots ----


def test_attractions() -> None:
    assert "effects: [Act(act: OpenAttraction), Act(act: OpenAttraction)]" in meaning("Open two Attractions.", "Sorcery")  # fmt: skip
    assert "effects: [Act(act: RollToVisit)]" in meaning("Roll to visit your Attractions.", "Sorcery")  # fmt: skip
    refused("Open X Attractions.", "Sorcery")


def test_foraging() -> None:
    name = new(
        "Test Forager",
        "When this creature enters, you may forage.\nWhenever you forage, you gain 2 life.",
    )
    t = Chooser([], [name])
    t.cast(name)
    assert t.life() == (20, 20)
    t = Chooser([], [name], graveyard=["Shock", "Shock", "Shock"])
    t.cast(name)
    assert t.life() == (22, 20) and t.names("graveyard") == []
    refused("When this creature enters, you may collect evidence X.")


def test_what_becomes_plotted() -> None:
    ron = meaning("When this card becomes plotted, draw a card.\nPlot {1}{G}")
    assert "Triggered(when: Does(act: BecomePlotted, what: [This]), zone: Exile, body: " in ron
    refused("Discover again for the same value.", "Sorcery")


# ---- Targets that are chosen first ----


def test_a_target_chosen_first() -> None:
    name = new("Test Doom", "Choose target opponent. You gain X life, where X is the number of creatures that player controls. Then that player loses 1 life.", "Sorcery")  # fmt: skip
    t = Chooser([], [name], ["Runeclaw Bear", "Hill Giant"])
    t.cast(name, T.Player(1))
    assert t.life() == (22, 19)


def test_as_many_as_are_chosen() -> None:
    name = new(
        "Test Echo", "Choose up to two target creatures. Tap the chosen creatures.", "Sorcery"
    )
    t = Chooser([], [name], ["Runeclaw Bear", "Hill Giant"])
    t.cast(name, "Hill Giant")
    assert t.the("Hill Giant").tapped and not t.the("Runeclaw Bear").tapped
    refused("Choose up to two target creatures. Tap the chosen creature.", "Sorcery")
    refused("Choose target creature. Tap the chosen land.", "Sorcery")


def test_a_target_for_each_opponent() -> None:
    name = new(
        "Test Frost",
        "When this creature enters, for each opponent, tap up to one target creature that player "
        "controls. Put a stun counter on each of those creatures.",
    )
    for picks, tapped in ((["Hill Giant"], True), ([], False)):
        t = Chooser([], [name], ["Runeclaw Bear", "Hill Giant"])
        t.cast(name, *picks)
        giant = t.the("Hill Giant")
        assert (giant.tapped, giant.counters.get("stun", 0)) == (tapped, int(tapped))
        assert not t.the("Runeclaw Bear").tapped
    refused("For each opponent, exile up to one target creature that player controls and that player gains 1 life.", "Sorcery")  # fmt: skip


def test_a_target_in_each_graveyard() -> None:
    name = new("Test Loam", "For each player, choose up to one target creature card in that player's graveyard. Put those cards onto the battlefield under your control.", "Sorcery")  # fmt: skip
    t = Chooser([], [name], graveyard=["Runeclaw Bear", "Hill Giant"])
    t.cast(name, "Hill Giant")
    assert t.names() == ["Hill Giant"] and "Runeclaw Bear" in t.names("graveyard")
