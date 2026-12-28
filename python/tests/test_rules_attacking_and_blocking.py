"""Attacking, blocking and fighting, from Oracle text.

What is expected here was written from the text and the rules, not from the definitions.
"""

from typing import Any

import pytest
from combat_texts import asked, meaning, new, refused
from test_library import OPPONENT, Table

from mtg_sim import types as T

HOST = "Among(Host(This))"
SPELL = "Instant"


# ---- From a sentence to its meaning ----


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "Target creature blocks this turn if able.",
            "Must(what: Block(what: [Among(Target(0))]))",
        ),
        (
            "Creatures your opponents control attack this turn if able.",
            "Must(what: Attack(what: [Type(Creature), ControlledBy(Opponents)]))",
        ),
        (
            "All creatures able to block target creature this turn do so.",
            "Must(what: Block(whom: [Among(Target(0))]))",
        ),
        (
            "Target creature fights another target creature.",
            "[(what: [Type(Creature)]), (what: [Type(Creature), Not(Among(Target(0)))])], "
            "effects: [Fight(Target(0), Target(1))]",
        ),
        (
            "Untap all creatures you control. After this main phase, there is an additional combat "
            "phase followed by an additional main phase.",
            "Extra(what: [Combat, Main])",
        ),
        (
            "Cast this spell only during combat before blockers are declared.\nDraw a card.",
            "CastOnlyIf(Combat(during: true, before: Some(DeclareBlockers)))",
        ),
        (
            "Destroy target blocking creature at end of combat.",
            'Note(what: Target(0), slot: "it"), Delayed(ability: (when: Step(step: EndCombat, '
            'whose: Players), body: (effects: [Destroy(Slot("it"))])))',
        ),
    ],
)
def test_effects(text: str, expected: str) -> None:
    assert expected in meaning(text, SPELL)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "Creatures can't attack you unless their controller pays {2} for each creature they "
            "control that's attacking you.",
            'AttackCost(whom: You, cost: [Mana("{2}")])',
        ),
        (
            "Creatures can't attack you or planeswalkers you control unless their controller pays "
            "{X} for each of those creatures, where X is the number of creatures you control.",
            "AttackCost(whom: Each([You, All([Type(Planeswalker), ControlledBy(You)])]), cost: "
            '[Mana("{1}")], times: Count(All([Type(Creature), ControlledBy(You)])))',
        ),
        (
            "Each creature you control assigns combat damage equal to its toughness rather than "
            "its power.",
            "UsesToughness(what: [Type(Creature), ControlledBy(You)], to: [AssignDamage])",
        ),
        (
            "~ can't be blocked except by Walls.",
            'Cant(what: Block(what: [Not(Subtype("Wall"))], whom: [This]))',
        ),
        (
            "You may exert ~ as it attacks. When you do, it gets +1/+3 until end of turn.",
            "MayAsAttacks(cost: [Exert], body: (effects: [Lasting(what: This",
        ),
        (
            "Whenever ~ blocks a creature, destroy that creature at end of combat.",
            'Note(what: TriggeringOther, slot: "it")',
        ),
    ],
)
def test_said_by_permanents(text: str, expected: str) -> None:
    assert expected in meaning(text)


def test_other_than_the_enchanted_one() -> None:
    """The Aura isn't a creature: "other" is said of what it enchants."""
    text = (
        "Enchant creature\nWhenever enchanted creature attacks, each other attacking creature "
        "gets +1/+1 until end of turn."
    )
    assert "[Type(Creature), Not(Among(Triggering)), Attacking]" in meaning(
        text, "Enchantment — Aura"
    )


@pytest.mark.parametrize(
    ("text", "types"),
    [
        # Which of them is the other one isn't said by one target slot.
        ("Two target creatures fight each other.", SPELL),
        ("Cast this spell only during your dreams.\nDraw a card.", SPELL),
        ("Creatures can't attack you unless their controller pays {X} for each of those creatures.",
         "Enchantment"),
    ],
)  # fmt: skip
def test_refused(text: str, types: str) -> None:
    refused(text, types)


# ---- In play ----


def until(t: Table, reason: str) -> Any:
    """The decision that is asked for this reason, when it comes."""
    for _ in range(200):
        d = t.game.decision
        assert d
        if d.reason == reason:
            return d
        if d.reason == "Priority":
            t.game.submit(T.Choose(0))
        else:
            t.answer([], True, False)
    raise AssertionError(f"{reason} never comes")


def swing(t: Table, *names: str) -> None:
    until(t, "Attackers")
    t.game.submit(T.Attack({t.the(n).id: OPPONENT for n in names}))


def block(t: Table, blocks: dict[str, str]) -> Any:
    return T.Block({t.the(b).id: (t.the(a).id,) for b, a in blocks.items()})


def test_must_attack() -> None:
    taunt = new("Test Taunt", "Target creature attacks this turn if able.", SPELL)
    t = Table(["Gray Ogre", "Runeclaw Bear"], [taunt])
    t.cast(taunt, "Gray Ogre")
    d = until(t, "Attackers")
    ogre, bear = t.the("Gray Ogre").id, t.the("Runeclaw Bear").id
    assert not d.allows(T.Attack({}))
    assert not d.allows(T.Attack({bear: OPPONENT}))
    assert d.allows(T.Attack({ogre: OPPONENT}))


def test_must_block_it() -> None:
    lure = new("Test Lure", "All creatures able to block target creature this turn do so.", SPELL)
    t = Table(["Gray Ogre", "Runeclaw Bear"], [lure], ["Hill Giant"])
    t.cast(lure, "Gray Ogre")
    swing(t, "Gray Ogre", "Runeclaw Bear")
    d = until(t, "Blockers")
    assert not d.allows(T.Block({}))
    assert not d.allows(block(t, {"Hill Giant": "Runeclaw Bear"}))
    assert d.allows(block(t, {"Hill Giant": "Gray Ogre"}))


def test_blocked_only_by_some() -> None:
    sneak = new("Test Sneak", "Test Sneak can't be blocked except by Goblins.")
    goblin = new("Test Goblin", "Vigilance", "Creature — Goblin")
    t = Table([sneak], [], ["Hill Giant", goblin])
    swing(t, sneak)
    d = until(t, "Blockers")
    assert not d.allows(block(t, {"Hill Giant": sneak}))
    assert d.allows(block(t, {goblin: sneak}))


def test_not_alone() -> None:
    shy = new("Test Shy", "Test Shy can't attack or block alone.")
    t = Table([shy, "Gray Ogre"])
    d = until(t, "Attackers")
    one, two = t.the(shy).id, t.the("Gray Ogre").id
    assert not d.allows(T.Attack({one: OPPONENT}))
    assert d.allows(T.Attack({one: OPPONENT, two: OPPONENT}))
    assert d.allows(T.Attack({two: OPPONENT}))


def test_a_fight() -> None:
    brawl = new(
        "Test Brawl",
        "Target creature you control fights target creature you don't control.",
        "Sorcery",
    )
    t = Table(["Hill Giant"], [brawl], ["Runeclaw Bear"])
    t.cast(brawl, "Hill Giant", "Runeclaw Bear")
    assert t.names() == ["Hill Giant"]
    assert t.names(player=1) == []
    # Both deal damage.
    t = Table(["Runeclaw Bear"], [brawl], ["Hill Giant"])
    t.cast(brawl, "Runeclaw Bear", "Hill Giant")
    assert t.names() == []
    assert t.names(player=1) == ["Hill Giant"]


def test_end_of_combat() -> None:
    gaze = new(
        "Test Basilisk",
        "Whenever Test Basilisk becomes blocked by a creature, destroy that creature at end of "
        "combat.",
        power="1",
        toughness="5",
    )
    t = Table([gaze], [], ["Hill Giant", "Gray Ogre"])
    swing(t, gaze)
    until(t, "Blockers")
    t.game.submit(block(t, {"Hill Giant": gaze}))
    # It deals its damage before that.
    t.to("CombatDamage")
    assert t.names(player=1) == ["Gray Ogre", "Hill Giant"]
    assert t.life() == (20, 20)
    t.to("PostcombatMain")
    assert t.names(player=1) == ["Gray Ogre"]


def test_toughness_for_damage() -> None:
    siege = new(
        "Test Siege",
        "Each creature you control assigns combat damage equal to its toughness rather than its "
        "power.",
        "Enchantment",
    )
    wall = new("Test Slab", "Vigilance", power="0", toughness="4")
    t = Table([siege, wall])
    t.attack(wall)
    assert t.life() == (20, 16)
    t = Table([wall], [], [siege])
    t.attack(wall)
    assert t.life() == (20, 20)


def test_another_combat() -> None:
    again = new(
        "Test Assault",
        "Untap all creatures that attacked this turn. After this main phase, there is an "
        "additional combat phase followed by an additional main phase.",
        "Sorcery",
    )
    t = Table(["Gray Ogre"], [again])
    t.attack("Gray Ogre")
    assert t.life() == (20, 18)
    t.cast(again)
    swing(t, "Gray Ogre")
    t.to("PostcombatMain")
    assert t.life() == (20, 16)


def test_exerted() -> None:
    glory = new(
        "Test Glory",
        "You may exert Test Glory as it attacks. When you do, it gets +1/+3 until end of turn.",
    )
    t = Table([glory])
    t.attack(glory)
    assert t.life()[1] in (17, 18)
    assert t.size(glory) == ((3, 5) if t.life()[1] == 17 else (2, 2))


def test_out_of_combat() -> None:
    maze = new("Test Labyrinth", "{0}: Remove target attacking creature from combat.", "Artifact")
    t = Table(["Gray Ogre", maze])
    swing(t, "Gray Ogre")
    until(t, "Priority")
    t.activate(maze, "Gray Ogre")
    t.to("PostcombatMain")
    assert t.life() == (20, 20)


def test_an_aura_that_is_gone() -> None:
    """What was enchanted by an Aura that is sacrificed is still known. [CR 608.2h]"""
    coils = new(
        "Test Coils",
        "Enchant creature\nSacrifice this Aura: Destroy all creatures blocking enchanted creature.",
        "Enchantment — Aura",
    )
    t = Table(["Runeclaw Bear"], [coils], ["Hill Giant", "Gray Ogre"])
    t.cast(coils, "Runeclaw Bear")
    swing(t, "Runeclaw Bear")
    until(t, "Blockers")
    t.game.submit(block(t, {"Hill Giant": "Runeclaw Bear"}))
    until(t, "Priority")
    t.activate(coils)
    assert t.names() == ["Runeclaw Bear"]
    assert t.names(player=1) == ["Gray Ogre"]


def test_the_price_of_an_attack() -> None:
    jail = new(
        "Test Prison",
        "Creatures can't attack you unless their controller pays {2} for each creature they "
        "control that's attacking you.",
        "Enchantment",
    )
    t = Table(["Gray Ogre"], [], [jail])
    d = until(t, "Attackers")
    assert d.kind.costly
    t = Table(["Gray Ogre", jail])
    assert not until(t, "Attackers").kind.costly


def test_when_it_can_be_cast() -> None:
    late = new(
        "Test Late",
        "Cast this spell only during combat after blockers are declared.\nDraw a card.",
        SPELL,
    )
    t = Table(["Gray Ogre"], [late], ["Hill Giant"])
    assert not t.options(T.Cast, late)
    swing(t, "Gray Ogre")
    until(t, "Priority")
    assert not t.options(T.Cast, late)
    until(t, "Blockers")
    t.game.submit(T.Block({}))
    until(t, "Priority")
    assert t.options(T.Cast, late)


def test_all_that_are_equipped() -> None:
    sword = new("Test Blade", "Equip {1}", "Artifact — Equipment")
    axe = new("Test Axe", "Equip {1}", "Artifact — Equipment")
    poison = new(
        "Test Poison",
        "Each equipped creature and Equipment you control gains deathtouch until end of turn.",
        SPELL,
    )
    t = Table([sword, axe, "Gray Ogre", "Hill Giant", "Grizzly Bears"], [poison])
    t.activate(sword, "Gray Ogre")
    t.activate(axe, "Hill Giant")
    t.cast(poison)
    assert "Deathtouch" in t.keywords("Gray Ogre")
    assert "Deathtouch" in t.keywords("Hill Giant")
    assert "Deathtouch" in t.keywords(axe)
    assert "Deathtouch" not in t.keywords("Grizzly Bears")


def test_what_blocked_it_as_it_died() -> None:
    abu = new("Test Abu", "When ~ dies, destroy all creatures blocking or blocked by it.")
    t = Table([abu], [], ["Craw Wurm", "Hill Giant"])
    swing(t, abu)
    until(t, "Blockers")
    t.game.submit(block(t, {"Craw Wurm": abu}))
    t.to("PostcombatMain")
    assert (t.names(), t.names(player=1)) == ([], ["Hill Giant"])


def test_sacrificed_while_blocking() -> None:
    corpses = new("Test Corpses", "Sacrifice ~: Destroy target creature ~ is blocking.")
    t = Table([corpses], [], ["Craw Wurm", "Hill Giant"], active=1)
    until(t, "Attackers")
    t.game.submit(T.Attack({t.the(n).id: T.Player(0) for n in ("Craw Wurm", "Hill Giant")}))
    until(t, "Blockers")
    t.game.submit(block(t, {corpses: "Craw Wurm"}))
    while asked(t.game).reason != "Priority" or asked(t.game).player:
        t.game.submit(T.Choose(0))
    t.activate(corpses, "Craw Wurm")
    t.to("PostcombatMain")
    assert (t.names(), t.names(player=1), t.life()) == ([], ["Hill Giant"], (17, 20))
