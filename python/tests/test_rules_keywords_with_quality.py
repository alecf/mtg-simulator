"""Keywords with qualities, and what is attached to what (`mtg_cards.rules.keywords_with_quality`,
`attached_to`), from Oracle text and in play."""

import pytest
from test_library import OPPONENT, Table
from test_rules_costs import Poor, card, meaning, new

from mtg_cards import Parser, Refused
from mtg_sim import types as T

SUBTYPES = "Bear Elf Equipment Aura Goblin Knight Warlock Wizard Shaman Forest Elemental Ooze Giant"
PARSER = Parser(SUBTYPES.split())


def test_equipping_only_some() -> None:
    text = "Equipped creature gets +2/+2.\nEquip legendary creature {1}\nEquip {4}"
    name = new("Test Crown", text, "Artifact — Equipment")
    lands = ["Forest"] * 3
    assert not Poor([name, "Grizzly Bears", *lands]).options(T.Activate, name)
    t = Poor([name, "Isamaru, Hound of Konda", *lands])
    t.activate(name)
    assert t.size("Isamaru, Hound of Konda") == (4, 4)


def test_equip_lines() -> None:
    kind = "Artifact — Equipment"
    begins = "Equipped creature has flying.\n"
    assert "word: EquipPlaneswalker" in meaning(begins + "Equip planeswalker {1}", kind)
    assert "word: Equip, what: [Commander]" in meaning(begins + "Equip commander {3}", kind)
    either = PARSER.card(card(begins + "Equip Shaman, Warlock, or Wizard {1}", kind))
    assert 'OneOf([Subtype("Shaman"), Subtype("Warlock"), Subtype("Wizard")])' in either
    for line in ("Equip creature with the best hat {1}", "Equip {X}", "Equip legendary {X}"):
        with pytest.raises(Refused):
            PARSER.card(card(begins + line, kind))


def can_block(t: Table, attacker: str) -> bool:
    """Whether the opponent's Grizzly Bears can block it."""
    while t.game.observe(0).step != "PostcombatMain":
        d = t.game.decision
        assert d
        if d.reason == "Attackers":
            t.game.submit(T.Attack({t.the(attacker).id: OPPONENT}))
        elif d.reason == "Blockers":
            bears = next(c.id for c in t.cards(player=1) if c.name == "Grizzly Bears")
            return bool(d.allows(T.Block({bears: (t.the(attacker).id,)})))
        else:
            t.game.submit(T.Choose(0))
    return False


def test_walking_where_nonbasic_lands_are() -> None:
    name = new("Test Walker", "Nonbasic landwalk")
    assert not can_block(Poor([name], theirs=["Ancient Den", "Grizzly Bears"]), name)
    assert can_block(Poor([name], theirs=["Plains", "Grizzly Bears"]), name)


def test_support() -> None:
    name = new("Test Captain", "When Test Captain enters, support 2.", mana_cost="{G}")
    t = Table(["Grizzly Bears", "Runeclaw Bear"], [name])
    t.cast(name, "Grizzly Bears", "Runeclaw Bear")
    assert t.size("Grizzly Bears") == (3, 3) and t.size("Runeclaw Bear") == (3, 3)
    assert t.size(name) == (2, 2)
    # Of a permanent it is about others, of a spell about any. [CR 701.41a]
    assert "Other" in meaning("When Test Card enters, support 2.")
    assert "Other" not in meaning("Support 2.", "Sorcery")


def test_abilities_of_cards_in_graveyards() -> None:
    text = (
        "As long as Test Slime is on the battlefield, it has all activated abilities of all "
        "creature cards in all graveyards."
    )
    name = new("Test Slime", text)
    t = Poor([name], graveyard=["Prodigal Pyromancer"])
    t.activate(name, OPPONENT)
    assert t.life() == (20, 19) and t.the(name).tapped
    assert not Poor([name]).options(T.Activate, name)


def equipped(name: str, whom: str, *others: str) -> Table:
    t = Table([name, whom, *others])
    t.activate(name, whom)
    return t


def test_equipped_creatures() -> None:
    text = (
        "Equipped creatures you control get +1/+1.\nWhenever an equipped creature you control "
        "dies, draw a card."
    )
    name = new("Test Outfitter", text, "Enchantment")
    sword = new("Test Stick", "Equipped creature has reach.\nEquip {1}", "Artifact — Equipment")
    t = Table([name, sword, "Grizzly Bears", "Runeclaw Bear"], ["Doom Blade", "Go for the Throat"])
    t.cast("Doom Blade", "Runeclaw Bear")
    assert t.drawn() == 0
    t.activate(sword, "Grizzly Bears")
    assert t.size("Grizzly Bears") == (3, 3)
    t.cast("Go for the Throat", "Grizzly Bears")
    assert t.drawn() == 1


def test_which_one_is_equipped() -> None:
    """On an Equipment, "equipped creature" is one, wherever the text has it."""
    with pytest.raises(Refused):
        text = "{1}: Destroy target equipped creature.\nEquip {1}"
        PARSER.card(card(text, "Artifact — Equipment"))


def test_for_each_attached() -> None:
    name = new("Test Punisher", "Test Punisher gets +2/+2 for each Equipment attached to it.")
    sticks = [
        new(f"Test Twig {i}", "Equipped creature has reach.\nEquip {0}", "Artifact — Equipment")
        for i in range(2)
    ]
    t = Table([name, *sticks])
    assert t.size(name) == (2, 2)
    t.activate(sticks[0], name)
    assert t.size(name) == (4, 4)
    t.activate(sticks[1], name)
    assert t.size(name) == (6, 6)


def test_a_land_that_is_a_creature() -> None:
    text = (
        "Enchant land you control\nEnchanted land is a 3/3 black Elf creature with trample. "
        "It's still a land."
    )
    name = new("Test Zendikon", text, "Enchantment — Aura", mana_cost="{G}")
    t = Poor(["Forest", "Island"], [name])
    t.cast(name, "Island")
    island = t.the("Island")
    assert t.size("Island") == (3, 3) and "Trample" in t.keywords("Island")
    assert not island.tapped
    assert not t.the("Forest").power


def test_sacrificing_what_gave_the_ability() -> None:
    text = (
        'Equipped creature has "{1}, {T}, Sacrifice Test Kunai: Test Kunai deals 3 damage to '
        'any target."\nEquip {1}'
    )
    name = new("Test Kunai", text, "Artifact — Equipment", mana_cost="{1}")
    t = equipped(name, "Grizzly Bears")
    t.activate("Grizzly Bears", OPPONENT)
    assert t.life() == (20, 17)
    assert name in t.names("graveyard") and "Grizzly Bears" in t.names()
