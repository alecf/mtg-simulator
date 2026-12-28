"""Who can activate an ability and when, and conditions about types in common
(`mtg_cards.rules.activated_by_whom`), from Oracle text and in play."""

import pytest
from test_library import LIBRARY
from test_rules_costs import Poor, meaning, new

from mtg_cards import Refused
from mtg_sim import Game, Position, Side
from mtg_sim import types as T


def mine_and_theirs(name: str, active: int) -> tuple[bool, bool]:
    """Whether you can activate it, when it's yours and when it's the opponent's."""
    out = []
    for mine, theirs in (([name], []), ([], [name])):
        sides = [Side(mine, library=LIBRARY), Side(theirs, library=LIBRARY)]
        t = Poor()
        position = Position(sides, active=active, step="PrecombatMain", turn=5)
        t.game = Game(position, auto_forced=False, check_invariants=True)
        if active:
            t.game.submit(T.Choose(0))
        out.append(bool(t.options(T.Activate, name)))
    return out[0], out[1]


def test_only_your_opponents() -> None:
    """[CR 602.2]"""
    text = "Pay 1 life: Destroy this enchantment. Only your opponents may activate this ability."
    name = new("Test Vortex", text, "Enchantment")
    assert mine_and_theirs(name, 0) == (False, True)
    assert mine_and_theirs(name, 1) == (False, True)


def test_anybody_as_a_sorcery() -> None:
    """[CR 307.5] It is the time of whoever activates it that matters."""
    text = (
        "Pay 1 life: Destroy this enchantment. Any player may activate this ability but only as a "
        "sorcery."
    )
    name = new("Test Assembly", text, "Enchantment")
    assert mine_and_theirs(name, 0) == (True, True)
    assert mine_and_theirs(name, 1) == (False, False)


def test_anybody_in_their_own_turn() -> None:
    text = (
        "Pay 1 life: Destroy this enchantment. Any player may activate this ability but only "
        "during their turn."
    )
    name = new("Test Dungeon", text, "Enchantment")
    assert mine_and_theirs(name, 0) == (True, True)
    assert mine_and_theirs(name, 1) == (False, False)


@pytest.mark.parametrize(
    "text",
    [
        # Whose draw it is isn't settled by the rule for opponents.
        "{2}: You draw a card. Only your opponents may activate this ability.",
        "{2}: Draw a card. Any player may activate this ability but only on Tuesdays.",
    ],
)
def test_what_is_refused(text: str) -> None:
    with pytest.raises(Refused):
        meaning(text, "Enchantment")


def test_before_damage() -> None:
    text = "Pay 1 life: You gain 2 life. Activate only before the combat damage step."
    name = new("Test Mackenzie", text)
    for step, can in (("DeclareBlockers", True), ("PostcombatMain", False)):
        assert bool(Poor([name], step=step).options(T.Activate, name)) is can


def test_two_of_a_type() -> None:
    """[CR 205.3m] One type that all of them have, not two pairs."""
    text = "If you control at least three creatures that share a creature type, draw a card."
    name = new("Test Kinseekers", text, "Sorcery", mana_cost="{G}")
    for mine, drawn in (
        (["Grizzly Bears", "Bear Cub", "Raging Goblin", "Goblin Piker"], 0),
        (["Hill Giant", "Raging Goblin", "Goblin Piker", "Goblin Raider"], 1),
    ):
        t = Poor(["Forest", *mine], [name])
        t.cast(name)
        assert t.drawn() == drawn


def test_equip_for_less() -> None:
    text = (
        "Equipped creature gets +2/+2.\n"
        "This Equipment's equip ability costs {2} less to activate if it targets a colorless "
        "creature.\nEquip {3}"
    )
    name = new("Test Blade of Ghosts", text, "Artifact — Equipment")
    for creature, paid in (("Ornithopter", 1), ("Hill Giant", 3)):
        t = Poor([name, "Island", "Island", "Island", creature])
        t.activate(name, creature)
        assert t.size(creature)[0] == (2 if creature == "Ornithopter" else 5)
        assert sum(c.tapped for c in t.cards() if c.name == "Island") == paid
