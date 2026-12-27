"""Damage, and what is prevented, changed or redirected of it, from Oracle text.

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from combat_texts import meaning, new, refused
from test_library import OPPONENT, Table

from mtg_sim import types as T

HOST = "Among(Host(This))"
SPELL = "Instant"


# ---- From a sentence to its meaning ----


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "~ deals 3 damage to any target and 1 damage to you.",
            "Spell(targets: [(what: [AnyTarget])], effects: "
            "[Damage(to: Target(0), amount: N(3)), Damage(to: You, amount: N(1))])",
        ),
        (
            "~ deals 2 damage to each creature and each player.",
            "Damage(to: Each([All([Type(Creature)]), Players]), amount: N(2))",
        ),
        (
            "Target creature you control deals damage equal to its power to target creature "
            "you don't control.",
            "Damage(source: Target(0), to: Target(1), amount: Power(Target(0)))",
        ),
        (
            "~ deals 4 damage divided as you choose among any number of targets.",
            "Spell(targets: [(what: [AnyTarget], min: N(0), max: N(4), divide: N(4))], effects: "
            "[Damage(to: Target(0), amount: Divided)])",
        ),
        (
            "~ deals 3 damage to any target. If a creature dealt damage this way would die this "
            "turn, exile it instead.",
            'Damage(to: Target(0), amount: N(3), dealt: "it"), Rules(rules: [Replace(would: '
            'Move(what: [Type(Creature), Among(Slot("it"))], from: Battlefield, to: Graveyard), '
            "does: [To(zone: Exile)])])",
        ),
        (
            "Destroy target creature. It can't be regenerated.",
            "effects: [DestroyForGood(Target(0))]",
        ),
    ],
)
def test_damage(text: str, expected: str) -> None:
    assert expected in meaning(text, SPELL)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "If a red source you control would deal damage to an opponent or a permanent an "
            "opponent controls, it deals that much damage plus 2 instead.",
            "Replace(would: Damage(by: [Color(Red), ControlledBy(You)], to: [OneOf([Opponent, "
            "Among(All([ControlledBy(Opponents)]))])]), "
            "does: [Amount(Sum([TriggeringAmount, N(2)]))])",
        ),
        (
            "Prevent all noncombat damage that would be dealt to other creatures you control.",
            "Replace(would: Damage(to: [Type(Creature), Other, ControlledBy(You)], combat: false), "
            "does: [Prevent(None)])",
        ),
        (
            "If noncombat damage would be dealt to this creature, prevent that damage. Put a "
            "+1/+1 counter on this creature for each 1 damage prevented this way.",
            'Also([PutCounters(kind: "+1/+1", count: Stored("prevented"), on: This)])',
        ),
        (
            # The creature that is dealt the damage gets them, not the source.
            "If a source you control would deal noncombat damage to a creature an opponent "
            "controls, put that many -1/-1 counters on that creature instead.",
            'does: [Do([PutCounters(kind: "-1/-1", count: TriggeringAmount, on: TriggeringOther)])]',
        ),
        (
            "{W}, {T}: The next time a black source of your choice would deal damage to you this "
            "turn, prevent that damage.",
            'effects: [ChooseSource(what: [Color(Black)], slot: "it"), Rules(rules: [Replace('
            'would: Damage(by: [Among(Slot("it")), Color(Black)], to: [Among(You)]), next: Time, '
            "does: [Prevent(None)])])]",
        ),
        (
            "{W}: Prevent the next 1 damage that would be dealt to each creature you control this "
            "turn.",
            "Rules(each: All([Type(Creature), ControlledBy(You)]), rules: [Replace(would: "
            'Damage(to: [Among(Slot("it"))]), next: Damage(N(1)), does: [Prevent(None)])])',
        ),
        (
            "All damage that would be dealt to you is dealt to this creature instead.",
            "Replace(would: Damage(to: [Among(You)]), does: [Redirect(This)])",
        ),
        (
            "If a creature dealt damage by this creature this turn would die, exile it instead.",
            "Replace(would: Move(what: [Type(Creature), Happened(when: Damage(source: [This]), "
            "to: Other)], from: Battlefield, to: Graveyard), does: [To(zone: Exile)])",
        ),
    ],
)
def test_changed_damage(text: str, expected: str) -> None:
    assert expected in meaning(text)


@pytest.mark.parametrize(
    ("text", "types"),
    [
        # Nothing says how long.
        ("Prevent all damage that would be dealt to target creature.", SPELL),
        # Whose power it is isn't clear.
        ("Whenever another creature enters, ~ deals damage equal to its power to you.", "Creature"),
        ("If damage would be dealt to ~, prevent that damage and gain a boon.", "Creature"),
        ("If a tapped source would deal damage to you, prevent 1 of that damage.", "Creature"),
        ("{T}: Prevent the next 2 damage that would be dealt this turn to any number of targets, "
         "divided as you choose.", "Creature"),
    ],
)  # fmt: skip
def test_refused(text: str, types: str) -> None:
    refused(text, types)


# ---- In play ----


def test_burn_that_exiles() -> None:
    bolt = new(
        "Test Searing",
        "Test Searing deals 3 damage to any target. If a creature dealt damage this way would die "
        "this turn, exile it instead.",
        SPELL,
        mana_cost="{R}",
    )
    t = Table([], [bolt], ["Gray Ogre", "Runeclaw Bear"])
    t.cast(bolt, "Gray Ogre")
    assert t.names("exile", 1) == ["Gray Ogre"]
    assert t.names("graveyard", 1) == []
    # Another creature is put into the graveyard as usual, later in the same turn.
    t = Table([], [bolt, "Doom Blade"], ["Gray Ogre", "Runeclaw Bear"])
    t.cast(bolt, "Gray Ogre")
    t.cast("Doom Blade", "Runeclaw Bear")
    assert t.names("graveyard", 1) == ["Runeclaw Bear"]


def test_each_creature_and_each_player() -> None:
    quake = new(
        "Test Quake", "Test Quake deals 2 damage to each creature and each player.", "Sorcery"
    )
    t = Table(["Runeclaw Bear"], [quake], ["Gray Ogre", "Hill Giant"])
    t.cast(quake)
    assert t.life() == (18, 18)
    assert t.names() == []
    assert t.names(player=1) == ["Hill Giant"]


def test_a_bite() -> None:
    bite = new(
        "Test Bite",
        "Target creature you control deals damage equal to its power to target creature you don't "
        "control.",
        "Sorcery",
    )
    t = Table(["Hill Giant"], [bite], ["Hill Giant", "Runeclaw Bear"])
    t.cast(bite, t.cards()[-1].id, "Runeclaw Bear")
    # Nothing is dealt to the one that bites.
    assert t.names() == ["Hill Giant"]
    assert t.names(player=1) == ["Hill Giant"]


def test_a_circle() -> None:
    circle = new(
        "Test Circle",
        "{1}: The next time a red source of your choice would deal damage to you this turn, "
        "prevent that damage.",
        "Enchantment",
    )
    red = new("Test Red", "{0}: Test Red deals 3 damage to any target.", mana_cost="{R}")
    green = new("Test Green", "{0}: Test Green deals 3 damage to any target.")
    you = T.Player(0)
    t = Table([circle, red, green])
    t.activate(circle, t.the(red).id)
    t.activate(green, you)
    assert t.life() == (17, 20)
    t.activate(red, OPPONENT)
    assert t.life() == (17, 17)
    t.activate(red, you)
    assert t.life() == (17, 17)
    # That was the next time.
    t.activate(red, you)
    assert t.life() == (14, 17)


def test_double_and_reduced() -> None:
    twin = new(
        "Test Twin",
        "If a source you control would deal damage to a permanent or player, it deals double that "
        "damage to that permanent or player instead.",
        "Enchantment",
    )
    t = Table([twin], ["Lightning Bolt"])
    t.cast("Lightning Bolt", OPPONENT)
    assert t.life() == (20, 14)
    # Not for sources that somebody else controls.
    t = Table([], ["Lightning Bolt"], [twin])
    t.cast("Lightning Bolt", OPPONENT)
    assert t.life() == (20, 17)
    armor = new(
        "Test Plate", "If a source would deal damage to you, prevent 1 of that damage.", "Artifact"
    )
    t = Table([], ["Lightning Bolt"], [armor])
    t.cast("Lightning Bolt", OPPONENT)
    assert t.life() == (20, 18)


def test_counters_instead_of_damage() -> None:
    mage = new(
        "Test Scar Mage",
        "If a source you control would deal noncombat damage to a creature an opponent controls, "
        "put that many -1/-1 counters on that creature instead.",
    )
    t = Table([mage], ["Shock"], ["Hill Giant"])
    t.cast("Shock", "Hill Giant")
    assert t.size("Hill Giant") == (1, 1)
    # Its own damage to you or to your creatures is as always.
    t = Table([mage, "Hill Giant"], ["Shock"])
    t.cast("Shock", "Hill Giant")
    assert t.size("Hill Giant") == (3, 3)


def test_an_aura_that_is_sacrificed_for_it() -> None:
    armor = new(
        "Test Kithkin Mail",
        "Enchant creature\nSacrifice this Aura: Prevent all damage that would be dealt to "
        "enchanted creature this turn.",
        "Enchantment — Aura",
    )
    t = Table(["Runeclaw Bear", "Gray Ogre"], [armor, "Shock", "Shock"])
    t.cast(armor, "Runeclaw Bear")
    t.activate(armor)
    t.cast("Shock", "Runeclaw Bear")
    t.cast("Shock", "Gray Ogre")
    assert t.names() == ["Runeclaw Bear"]


def test_a_shield_for_each() -> None:
    censer = new(
        "Test Censer",
        "{W}: Prevent the next 1 damage that would be dealt to each creature you control this turn.",
        "Artifact",
    )
    pyro = new("Test Pyro", "Test Pyro deals 2 damage to each creature.", "Sorcery")
    t = Table([censer, "Runeclaw Bear", "Gray Ogre"], [pyro], ["Gray Ogre"])
    t.activate(censer)
    t.cast(pyro)
    assert t.names() == ["Gray Ogre", "Runeclaw Bear", censer]
    assert t.names(player=1) == []


def test_life_that_stays() -> None:
    worship = new(
        "Test Worship",
        "If you control a creature, damage that would reduce your life total to less than 1 "
        "reduces it to 1 instead.",
        "Enchantment",
    )
    huge = new("Test Huge", "Test Huge deals 50 damage to target player.", "Sorcery")
    t = Table([], [huge], [worship, "Runeclaw Bear"])
    t.cast(huge, OPPONENT)
    assert t.life() == (20, 1)
    t = Table([], [huge], [worship])
    t.cast(huge, OPPONENT)
    assert t.game.decision is None
