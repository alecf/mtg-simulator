"""What was dealt damage or destroyed this way, and what somebody can pay or take instead.

What is expected here was written from the text and the rules, not from the definitions.
"""

from typing import Any

import pytest
from combat_texts import meaning, new, refused
from test_library import OPPONENT, Table
from test_rules_attacking_and_blocking import swing, until

from mtg_sim import types as T

SPELL = "Instant"
SORCERY = "Sorcery"
ME = T.Player(0)


# ---- From a sentence to its meaning ----


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "~ deals 1 damage to any target. A creature dealt damage this way can't block this "
            "turn.",
            'dealt: Some("it")), Rules(rules: [Cant(what: Block(what: [Among(Slot("it")), '
            "Type(Creature)]))])",
        ),
        (
            "~ deals 4 damage to target player or planeswalker and 1 damage to each creature that "
            "player or that planeswalker's controller controls.",
            'If(Is(Slot("them"), [Among(All([Type(Creature), ControlledBy(Controller(Target(0)))]))]), N(1), N(0))',
        ),
        (
            "Counter target spell unless its controller discards their hand.",
            "cost: [Discard(what: [], count: HandSize(Controller(Target(0))))]",
        ),
        (
            "Destroy target creature unless its controller pays life equal to its toughness.",
            "MayPay(who: Controller(Target(0)), cost: [Life(Toughness(Target(0)))], "
            "or_else: [Destroy(Target(0))])",
        ),
    ],
)
def test_effects(text: str, expected: str) -> None:
    assert expected in meaning(text, SPELL)


def test_the_payment_comes_first() -> None:
    """Whether to draw is decided after they have paid or not."""
    text = "Whenever an opponent casts a spell, you may draw a card unless that player pays {1}."
    expected = (
        'MayPay(who: TriggeringPlayer, cost: [Mana("{1}")], or_else: [May(then: [Draw(who: You)])])'
    )
    assert expected in meaning(text, "Enchantment")


@pytest.mark.parametrize(
    "text",
    [
        # Nothing was dealt damage.
        "Draw a card. If a creature is dealt damage this way, it gets +5/+0 until end of turn.",
        # Which of the two was it?
        "~ deals 2 damage to target creature. ~ deals 1 damage to target player. If a creature is "
        "dealt damage this way, draw a card.",
        "Draw a card and gain 2 life unless target opponent pays {1}.",
        "Draw two cards unless you control it.",
        "If a creature is destroyed this way, draw a card.",
    ],
)
def test_refused(text: str) -> None:
    refused(text, SPELL)


# ---- In play ----


def test_a_player_dealt_damage() -> None:
    play = new(
        "Test Fireplay",
        "Test Fireplay deals 2 damage to any target. If a player is dealt damage this way, draw a "
        "card.",
        SORCERY,
    )
    t = Table([], [play], ["Hill Giant"])
    t.cast(play, OPPONENT)
    assert t.life() == (20, 18)
    assert t.drawn() == 1
    t = Table([], [play], ["Hill Giant"])
    t.cast(play, "Hill Giant")
    assert t.drawn() == 0


def test_a_kind_dealt_damage() -> None:
    bolt = new(
        "Test Silverbolt",
        "Test Silverbolt deals 1 damage to any target. If a Giant is dealt damage this way, "
        "destroy it.",
        SORCERY,
    )
    t = Table([], [bolt], ["Hill Giant", "Gray Ogre"])
    t.cast(bolt, "Hill Giant")
    assert t.names(player=1) == ["Gray Ogre"]
    t = Table([], [bolt], ["Hill Giant", "Gray Ogre"])
    t.cast(bolt, "Gray Ogre")
    assert t.names(player=1) == ["Gray Ogre", "Hill Giant"]


def test_those_dealt_damage_die_later() -> None:
    blaze = new(
        "Test Blaze",
        "Test Blaze deals 2 damage to target creature. When a creature dealt damage this way dies "
        "this turn, draw a card.",
        SORCERY,
    )
    slay = new("Test Slay", "Destroy target creature.", SPELL)
    t = Table([], [blaze, slay], ["Hill Giant", "Gray Ogre"])
    t.cast(blaze, "Hill Giant")
    assert t.drawn() == 0
    t.cast(slay, "Hill Giant")
    assert t.drawn() == 1
    t = Table([], [blaze, slay], ["Hill Giant", "Gray Ogre"])
    t.cast(blaze, "Hill Giant")
    t.cast(slay, "Gray Ogre")
    assert t.drawn() == 0


def test_destroyed_this_way() -> None:
    smash = new(
        "Test Smash",
        "Destroy target creature. If a creature is destroyed this way, you gain life equal to its "
        "toughness.",
        SORCERY,
    )
    t = Table([], [smash], ["Hill Giant"])
    t.cast(smash, "Hill Giant")
    assert t.life() == (23, 20)
    # It isn't destroyed. [CR 702.12b]
    rock = new("Test Rock", "Indestructible")
    t = Table([], [smash], [rock])
    t.cast(smash, rock)
    assert t.names(player=1) == [rock]
    assert t.life() == (20, 20)


def test_yours_that_were_destroyed() -> None:
    wrath = new(
        "Test Kayawrath",
        "Destroy all creatures. You gain life equal to the number of creatures you controlled that "
        "were destroyed this way.",
        SORCERY,
    )
    rock = new("Test Rock", "Indestructible")
    t = Table(["Hill Giant", "Gray Ogre", rock], [wrath], ["Runeclaw Bear"])
    t.cast(wrath)
    assert t.names() == [rock]
    assert t.life() == (22, 20)


def test_you_may_destroy() -> None:
    gear = new(
        "Test Gearhulk",
        "When Test Gearhulk enters, you may destroy another target creature. If a creature is "
        "destroyed this way, draw a card.",
    )
    t = Table([], [gear], ["Hill Giant"])
    t.cast(gear, "Hill Giant", yes=False)
    assert t.names(player=1) == ["Hill Giant"]
    assert t.drawn() == 0
    t = Table([], [gear], ["Hill Giant"])
    t.cast(gear, "Hill Giant", yes=True)
    assert t.names(player=1) == []
    assert t.drawn() == 1


def answers(t: Table, name: str, *says: bool) -> None:
    """Casts this, and answers the questions that follow with these."""
    t.game.submit(T.Choose(t.options(T.Cast, name)[0]))
    left = list(says)
    for _ in range(100):
        d = t.game.decision
        assert d
        if d.reason == "Priority" and not t.game.observe(0).stack:
            break
        if d.reason == "Priority":
            t.game.submit(T.Choose(0))
        elif isinstance(d.kind, T.AskYesNo):
            t.game.submit(T.YesNo(left.pop(0)))
        else:
            t.answer([], True, False)
    assert not left


def test_any_player_may() -> None:
    beat = new(
        "Test Beat",
        "Any player may have Test Beat deal 5 damage to them. If no one does, you draw three "
        "cards.",
        SORCERY,
    )
    t = Table([], [beat])
    answers(t, beat, False, False)
    assert t.life() == (20, 20)
    assert t.drawn() == 3
    t = Table([], [beat])
    answers(t, beat, False, True)
    assert t.life() == (20, 15)
    assert t.drawn() == 0


def test_unless_they_take_it() -> None:
    salvo = new(
        "Test Salvo",
        "Test Salvo deals 3 damage to target creature unless that creature's controller has Test "
        "Salvo deal 5 damage to them.",
        SPELL,
    )
    t = Table([], [salvo], ["Hill Giant"])
    t.cast(salvo, "Hill Giant", yes=True)
    assert t.names(player=1) == ["Hill Giant"]
    assert t.life() == (20, 15)
    t = Table([], [salvo], ["Hill Giant"])
    t.cast(salvo, "Hill Giant", yes=False)
    assert t.names(player=1) == []
    assert t.life() == (20, 20)


def test_unless_they_sacrifice() -> None:
    edict = new(
        "Test Torment",
        "Each opponent loses 3 life unless they sacrifice a creature of their choice.",
        SORCERY,
    )
    t = Table(["Gray Ogre"], [edict], ["Hill Giant"])
    t.cast(edict, yes=True)
    assert t.names() == ["Gray Ogre"]
    assert t.names(player=1) == []
    assert t.life() == (20, 20)
    # Who has none can't pay.
    t = Table(["Gray Ogre"], [edict])
    t.cast(edict)
    assert t.life() == (20, 17)


def test_unless_any_player_pays() -> None:
    shade = new(
        "Test Shade", "{0}: Test Shade gets +1/+1 until end of turn unless any player pays 2 life."
    )
    t = Table([shade])
    t.activate(shade, yes=False)
    assert t.size(shade) == (3, 3)
    # Each player may pay, whoever else has.
    t.activate(shade, yes=True)
    assert t.size(shade) == (3, 3)
    assert t.life() == (18, 18)


def test_return_another() -> None:
    sprite = new(
        "Test Quickling",
        "When Test Quickling enters, sacrifice it unless you return another creature you control "
        "to its owner's hand.",
    )
    t = Table(["Gray Ogre"], [sprite])
    t.cast(sprite, yes=True)
    assert t.names() == [sprite]
    assert t.names("hand") == ["Gray Ogre"]
    t = Table([], [sprite])
    t.cast(sprite)
    assert t.names() == []


def test_the_same_for_whoever_attacks() -> None:
    curse = new(
        "Cursing Way",
        "Enchant player\nWhenever enchanted player is attacked, you gain 2 life. Each opponent "
        "attacking that player does the same.",
        "Enchantment — Aura",
    )
    t = Table(["Gray Ogre"], [curse])
    t.cast(curse, OPPONENT)
    t.attack("Gray Ogre")
    # Your own attack counts only once.
    assert t.life() == (22, 18)


def test_only_if_attacked() -> None:
    blade = new(
        "Test Ambush",
        "Cast this spell only during the declare attackers step and only if you've been attacked "
        "this step.\nDestroy target attacking creature.",
        SPELL,
    )

    def can(t: Table) -> bool:
        d: Any = until(t, "Priority")
        while d.player:
            t.game.submit(T.Choose(0))
            d = until(t, "Priority")
        return bool(t.options(T.Cast, blade))

    t = Table([], [blade], ["Gray Ogre"], active=1)
    assert not can(t)
    until(t, "Attackers")
    t.game.submit(T.Attack({t.the("Gray Ogre").id: ME}))
    assert can(t)
    t = Table(["Gray Ogre"], [blade])
    swing(t, "Gray Ogre")
    assert not can(t)


def test_unless_they_pay_for_each_counter() -> None:
    viper = new(
        "Test Viper",
        "When Test Viper enters, put two blight counters on it. Then for each blight counter on it, "
        "each opponent loses 4 life unless that player sacrifices a creature of their choice.",
    )
    for theirs, left, life in (
        (["Gray Ogre", "Hill Giant", "Craw Wurm"], 1, 20),
        (["Gray Ogre"], 0, 16),
        ([], 0, 12),
    ):
        t = Table([], [viper], theirs)
        t.cast(viper, yes=True)
        assert (len(t.names(player=1)), t.life()) == (left, (20, life))
    t = Table([], [viper], ["Gray Ogre"])
    t.cast(viper, yes=False)
    assert (t.names(player=1), t.life()) == (["Gray Ogre"], (20, 12))
