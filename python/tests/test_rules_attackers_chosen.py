"""Who chooses how others fight, thirds, attacking alone, and what is found out as the turn ends.

What is expected here was written from the text and the rules, not from the definitions.
"""

from typing import Any

import pytest
from combat_texts import meaning, new, refused
from test_library import Table
from test_rules_attacking_and_blocking import block, swing, until

from mtg_sim import types as T

SPELL = "Instant"
SORCERY = "Sorcery"
ME = T.Player(0)


@pytest.mark.parametrize(
    ("text", "types", "expected"),
    [
        (
            "Target creature that's attacking alone gets +1/+1 until end of turn.",
            SPELL,
            "(what: [Type(Creature), AttackingAlone])",
        ),
        (
            "Destroy target artifact without mana abilities.",
            SPELL,
            "(what: [Type(Artifact), Not(HasManaAbility)])",
        ),
        (
            "Each creature you control with a mana ability gets +2/+2.",
            "Creature",
            "Static(what: [Type(Creature), ControlledBy(You), HasManaAbility]",
        ),
        (
            "Roll two d20 and ignore the lower roll.\n1—14 | Draw a card.\n15—20 | Draw two cards.",
            SORCERY,
            'value: Max([Stored("roll 1"), Stored("roll 2")])), Table(of: Stored("roll")',
        ),
    ],
)
def test_words(text: str, types: str, expected: str) -> None:
    assert expected in meaning(text, types)


@pytest.mark.parametrize(
    ("text", "types"),
    [
        ("Roll three d20 and ignore the lower roll.\n1—20 | Draw a card.", SORCERY),
        ("Each player loses a third of their life.", SORCERY),  # Rounded how?
        ("You choose which creatures block.", SPELL),  # For how long?
        ("Creatures you control block this turn if able, and you choose how they block.", SPELL),
    ],
)
def test_refused(text: str, types: str) -> None:
    refused(text, types)


def test_i_choose_their_blocks() -> None:
    maze = new(
        "Odd Maze",
        "You choose which creatures block this turn and how those creatures block.",
        SPELL,
    )
    for cast in (True, False):
        t = Table(["Gray Ogre", "Hill Giant"], [maze], ["Runeclaw Bear"])
        if cast:
            t.cast(maze)
        swing(t, "Gray Ogre", "Hill Giant")
        d = until(t, "Blockers")
        assert d.decider == (0 if cast else 1)
        assert d.allows(T.Block({})) and d.allows(block(t, {"Runeclaw Bear": "Hill Giant"}))


def test_they_block_as_i_like() -> None:
    chief = new(
        "Odd Chief",
        "{0}: Creatures your opponents control block this turn if able, and you choose how those "
        "creatures block.",
    )
    t = Table([chief, "Gray Ogre", "Hill Giant"], [], ["Runeclaw Bear"])
    t.activate(chief)
    swing(t, "Gray Ogre", "Hill Giant")
    d = until(t, "Blockers")
    assert d.decider == 0 and not d.allows(T.Block({}))
    assert d.allows(block(t, {"Runeclaw Bear": "Hill Giant"}))
    assert d.allows(block(t, {"Runeclaw Bear": "Gray Ogre"}))


def their_turn(t: Table, name: str, kind: Any) -> None:
    """Up to where I can do that in the opponent's turn, before attackers are declared."""
    while not t.options(kind, name):
        t.game.submit(T.Choose(0))


def test_i_choose_their_attacks() -> None:
    war = new("Odd War", "You choose which creatures attack this turn.", SPELL)
    t = Table([], [war], ["Hill Giant"], active=1)
    their_turn(t, war, T.Cast)
    t.cast(war)
    d = until(t, "Attackers")
    assert d.decider == 0
    assert d.allows(T.Attack({})) and d.allows(T.Attack({t.the("Hill Giant").id: ME}))


def test_a_third() -> None:
    ravager = new(
        "Odd Ravager", "When ~ enters, each player loses a third of their life, rounded up."
    )
    t = Table([], [ravager])
    t.cast(ravager)
    assert t.life() == (13, 13)
    pox = new(
        "Odd Pox",
        "Each player loses a third of their life, then discards a third of the cards in their hand, "
        "then sacrifices a third of the creatures they control of their choice. Round up each time.",
        SORCERY,
    )
    bears = ["Runeclaw Bear", "Hill Giant", "Gray Ogre", "Craw Wurm"]
    t = Table(["Hill Giant"], [pox, "Shock", "Shock", "Shock"], bears)
    t.cast(pox)
    assert t.life() == (13, 13)
    assert (len(t.names("hand")), len(t.names()), len(t.names(player=1))) == (2, 0, 2)


def test_the_idle_are_destroyed_as_the_turn_ends() -> None:
    imp = new(
        "Odd Imp",
        "{T}: Choose target non-Wall creature the active player has controlled continuously since "
        "the beginning of the turn. That creature attacks this turn if able. Destroy it at the "
        "beginning of the next end step if it didn't attack this turn. Activate only before "
        "attackers are declared.",
    )
    lazy = new("Odd Sloth", "~ can't attack.")
    for target, left in (("Hill Giant", ["Hill Giant", lazy]), (lazy, ["Hill Giant"])):
        t = Table([imp], [], ["Hill Giant", lazy], active=1)
        their_turn(t, imp, T.Activate)
        t.activate(imp, target)
        assert t.names(player=1) == sorted(["Hill Giant", lazy])
        d = until(t, "Attackers")
        assert d.allows(T.Attack({})) == (target == lazy)
        t.game.submit(T.Attack({t.the("Hill Giant").id: ME}))
        t.to("Upkeep")
        assert t.names(player=1) == left


def test_total_war() -> None:
    war = new(
        "Odd Total War",
        "Whenever a player attacks with one or more creatures, destroy all untapped non-Wall "
        "creatures that player controls that didn't attack, except for creatures the player hasn't "
        "controlled continuously since the beginning of the turn.",
        "Enchantment",
    )
    # What came this turn stays, even with haste, and so does what the other player has.
    t = Table([war, "Hill Giant", "Gray Ogre"], ["Raging Goblin"], ["Runeclaw Bear"])
    t.cast("Raging Goblin")
    swing(t, "Hill Giant")
    t.settle()
    assert t.names() == sorted([war, "Hill Giant", "Raging Goblin"])
    assert t.names(player=1) == ["Runeclaw Bear"]


def test_so_much_at_once() -> None:
    witness = new(
        "Odd Witness",
        "Whenever ~ is dealt 3 or more damage, you gain 1 life.",
        "Creature",
        power="1",
        toughness="9",
    )
    t = Table([witness], ["Shock", "Lightning Bolt"])
    t.cast("Shock", witness)
    assert t.life()[0] == 20
    t.cast("Lightning Bolt", witness)
    assert t.life()[0] == 21
    # Two and two at the same time are four.
    t = Table([witness], [], ["Runeclaw Bear", "Gray Ogre"])
    swing(t, witness)
    until(t, "Blockers")
    t.game.submit(block(t, {"Runeclaw Bear": witness, "Gray Ogre": witness}))
    t.to("PostcombatMain")
    assert t.life()[0] == 21


def test_what_others_cost() -> None:
    tempest = new(
        "Odd Tempest",
        "~ deals damage to each creature your opponents control equal to the total mana value of "
        "other spells you've cast this turn.",
        SORCERY,
    )
    t = Table([], [tempest, "Gray Ogre"], ["Hill Giant", "Craw Wurm"])
    t.cast("Gray Ogre")
    t.cast(tempest)
    assert t.names(player=1) == ["Craw Wurm"]
    t = Table([], [tempest], ["Runeclaw Bear"])
    t.cast(tempest)
    assert t.names(player=1) == ["Runeclaw Bear"]


def test_let_go() -> None:
    melee = new(
        "Odd Melee",
        "Whenever a creature attacks and isn't blocked this combat, untap it and remove it from "
        "combat.",
        SPELL,
    )
    t = Table(["Gray Ogre", "Hill Giant"], [melee], ["Craw Wurm"])
    t.cast(melee)
    swing(t, "Gray Ogre", "Hill Giant")
    until(t, "Blockers")
    t.game.submit(block(t, {"Craw Wurm": "Gray Ogre"}))
    t.to("PostcombatMain")
    assert t.life() == (20, 20)
    assert (t.names(), t.the("Hill Giant").tapped) == (["Hill Giant"], False)


def test_sacrificed_if_it_is_small_by_then() -> None:
    loan = new(
        "Odd Loan",
        "Gain control of target creature until end of turn. Untap it. It gains haste until end of "
        "turn. Sacrifice it at the beginning of the next end step if it has mana value 3 or less.",
        SORCERY,
    )
    for name, stays in (("Gray Ogre", []), ("Hill Giant", ["Hill Giant"])):
        t = Table([], [loan], [name])
        t.cast(loan, name)
        assert t.names() == [name]
        t.to("Upkeep")
        assert (t.names(), t.names(player=1)) == ([], stays)
