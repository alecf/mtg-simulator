"""Damage that is dealt in unusual ways, and how much of it there was.

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from combat_texts import asked, meaning, new, refused
from test_library import OPPONENT, Table
from test_rules_attacking_and_blocking import block, swing, until

from mtg_sim import types as T

SPELL = "Instant"
SORCERY = "Sorcery"
ENCHANTMENT = "Enchantment"
ME = T.Player(0)


def big(name: str, power: str = "3", toughness: str = "6", text: str = "Vigilance") -> str:
    return new(name, text, power=power, toughness=toughness)


@pytest.mark.parametrize(
    ("text", "types", "expected"),
    [
        (
            "Destroy target renowned creature.",
            SPELL,
            "(what: [Type(Creature), Designated(Renowned)])",
        ),
        (
            "Target creature with power greater than its base power gains flying until end of turn.",
            SPELL,
            "(what: [Type(Creature), Pumped])",
        ),
        (
            "Whenever ~ becomes blocked by a Wall, destroy that Wall at end of combat.",
            "Creature",
            'Note(what: TriggeringOther, slot: "it"), Delayed(',
        ),
    ],
)
def test_words(text: str, types: str, expected: str) -> None:
    assert expected in meaning(text, types)


@pytest.mark.parametrize(
    ("text", "types"),
    [
        # Of which of them is "the damage dealt this way"?
        ("~ deals 2 damage to target creature and 3 damage to you. You gain life equal to the "
         "damage dealt this way.", SPELL),
        # Nothing dealt damage before.
        ("You gain life equal to the damage dealt this way.", SPELL),
        # Nothing says which Wall.
        ("Destroy that Wall at end of combat.", SPELL),
        # Which creature?
        ("That creature deals damage equal to its power to ~.", SPELL),
    ],
)  # fmt: skip
def test_refused(text: str, types: str) -> None:
    refused(text, types)


# ---- Shields ----


def test_a_divided_shield() -> None:
    aid = new(
        "Odd Aid",
        "Prevent the next 3 damage that would be dealt this turn to any number of targets, divided "
        "as you choose.",
        SPELL,
    )
    t = Table(["Hill Giant"], [aid, "Shock", "Shock"])
    # Two for the player, one for the creature.
    t.game.submit(T.Choose(t.options(T.Cast, aid)[0]))
    left = [ME, t.the("Hill Giant").id]
    for _ in range(60):
        d = asked(t.game)
        if d.reason == "Priority" and not t.game.observe(0).stack:
            break
        if isinstance(d.kind, T.DivideAmount):
            t.game.submit(T.Divide((2, 1)))
        elif d.reason == "Priority":
            t.game.submit(T.Choose(0))
        elif isinstance(d.kind, T.SelectObjects) and left:
            t.game.submit(T.Select(tuple(left)))
            left = []
        else:
            t.answer([], True, False)
    t.cast("Shock", ME)
    t.cast("Shock", "Hill Giant")
    assert t.life() == (20, 20)
    assert t.the("Hill Giant").damage == 1


def test_a_shield_for_those_like_it() -> None:
    glory = new(
        "Odd Glory",
        "Prevent the next 1 damage that would be dealt to target creature and each other creature "
        "that shares a color with it this turn.",
        SPELL,
    )
    t = Table(["Hill Giant", "Gray Ogre", "Runeclaw Bear"], [glory, "Shock", "Shock", "Shock"])
    t.cast(glory, "Hill Giant")
    for name in ("Hill Giant", "Gray Ogre", "Runeclaw Bear"):
        t.cast("Shock", name)
    # Those two are red, and the Bear isn't.
    assert t.names() == ["Gray Ogre", "Hill Giant"]
    assert (t.the("Hill Giant").damage, t.the("Gray Ogre").damage) == (1, 1)


def test_what_another_would_deal() -> None:
    lord = new(
        "Odd Lord",
        "If a creature you control other than Odd Lord would deal damage to a permanent or player, "
        "it deals that much damage plus 1 instead.",
    )
    t = Table([lord, "Hill Giant"])
    swing(t, lord, "Hill Giant")
    t.to("PostcombatMain")
    # 2 from the one, 3 + 1 from the other.
    assert t.life() == (20, 14)


# ---- How much ----


def test_only_what_was_dealt() -> None:
    drain = new(
        "Odd Drain",
        "Odd Drain deals 4 damage to target creature. You gain life equal to the damage dealt "
        "this way.",
        SORCERY,
    )
    shield = new("Odd Shield", "Prevent the next 3 damage that would be dealt to target creature "
                 "this turn.", SPELL)  # fmt: skip
    t = Table([], [drain, drain, shield], [big("Odd Wall", toughness="9")])
    t.cast(drain, "Odd Wall")
    assert t.life() == (24, 20)
    t.cast(shield, "Odd Wall")
    t.cast(drain, "Odd Wall")
    assert t.life() == (25, 20)


def test_each_to_its_own_controller() -> None:
    acid = new("Odd Acid", "Each creature deals 1 damage to its controller.", SORCERY)
    t = Table(["Hill Giant"], [acid], ["Gray Ogre", "Runeclaw Bear"])
    t.cast(acid)
    assert t.life() == (19, 18)


def test_a_creature_type_in_common() -> None:
    muster = new(
        "Odd Muster",
        "Draw cards equal to the greatest number of creatures you control that have a creature type "
        "in common.",
        SORCERY,
    )
    t = Table(["Hill Giant", "Hill Giant", "Runeclaw Bear"], [muster], ["Hill Giant"])
    t.cast(muster)
    assert t.drawn() == 2


def test_opponents_hurt_in_combat() -> None:
    count = new(
        "Odd Count",
        "You gain X life, where X is the number of opponents who were dealt combat damage this turn.",
        SORCERY,
    )
    t = Table(["Hill Giant"], [count, count, "Shock"])
    t.cast("Shock", OPPONENT)
    t.cast(count)
    assert t.life() == (20, 18)
    t.attack("Hill Giant")
    t.cast(count)
    assert t.life() == (21, 15)


# ---- Whom ----


def test_a_player_it_hurt() -> None:
    thief = new(
        "Odd Thief",
        "At the beginning of your end step, target opponent dealt damage by Odd Thief this turn "
        "loses 5 life.",
        power="1",
    )
    t = Table([thief, "Hill Giant"])
    t.attack("Hill Giant")
    t.to("End")
    assert t.life() == (20, 17)
    t = Table([thief, "Hill Giant"])
    t.attack(thief)
    t.to("End")
    assert t.life() == (20, 14)


def test_the_least_of_them_is_hurt() -> None:
    needle = new(
        "Odd Needle",
        "Odd Needle deals 2 damage to the creature with the least toughness. If two or more "
        "creatures are tied for least toughness, you choose one of them.",
        SORCERY,
    )
    t = Table(["Hill Giant"], [needle], [big("Odd Fence"), "Gray Ogre"])
    t.cast(needle)
    assert (t.names(), t.names(player=1)) == (["Hill Giant"], ["Odd Fence"])


def test_it_strikes_back() -> None:
    eater = new(
        "Odd Eater",
        "{T}: Destroy target artifact. That artifact deals damage equal to its mana value to Odd "
        "Eater.",
        power="1",
        toughness="4",
    )
    cheap = new("Odd Cog", "{T}: You gain 1 life.", "Artifact", mana_cost="{3}")
    dear = new("Odd Engine", "{T}: You gain 1 life.", "Artifact", mana_cost="{4}")
    t = Table([eater], [], [cheap, dear])
    t.activate(eater, cheap)
    assert (t.the(eater).damage, t.names(player=1)) == (3, [dear])
    t = Table([eater], [], [cheap, dear])
    t.activate(eater, dear)
    assert (t.names(), t.names(player=1)) == ([], [cheap])


def test_that_wall() -> None:
    ram = big(
        "Odd Ram",
        "1",
        "9",
        "Whenever Odd Ram becomes blocked by a Wall, destroy that Wall at end of combat.",
    )
    for kind in ("Wall", "Ogre"):
        blocker = new(
            f"Blocking {kind}", "Vigilance", f"Creature — {kind}", power="0", toughness="5"
        )
        t = Table([ram], [], [blocker])
        swing(t, ram)
        until(t, "Blockers")
        t.game.submit(block(t, {blocker: ram}))
        t.to("PostcombatMain")
        assert t.names(player=1) == ([] if kind == "Wall" else [blocker])
