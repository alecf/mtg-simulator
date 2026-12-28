"""Who has to attack and block, what was in combat as it left, and damage to those just named.

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from combat_texts import asked, meaning, new, refused
from test_library import OPPONENT, Table
from test_rules_attacking_and_blocking import block, swing, until

from mtg_sim import types as T

SPELL = "Instant"
SORCERY = "Sorcery"
ME = T.Player(0)


@pytest.mark.parametrize(
    ("text", "types", "expected"),
    [
        (
            "Destroy target creature with islandwalk.",
            SPELL,
            'HasExactly(Landwalk([Subtype("Island")]))',
        ),
        (
            "Destroy target creature without flying that's attacking you.",
            SPELL,
            "(what: [Type(Creature), Not(Has(Flying)), AttackingWhom(You)])",
        ),
        (
            "Target planeswalker you control deals damage equal to its loyalty to target creature an "
            "opponent controls.",
            SPELL,
            'Damage(source: Target(0), to: Target(1), amount: Counters("loyalty", Target(0)))',
        ),
    ],
)
def test_words(text: str, types: str, expected: str) -> None:
    assert expected in meaning(text, types)


@pytest.mark.parametrize(
    ("text", "types"),
    [
        # Which ones?
        ("Those creatures attack this turn if able.", SPELL),
        ("Up to one other target creature blocks it this turn if able.", SPELL),
        # Whoever can may choose two blockers for it, but not one more if there is only one.
        ("~ must be blocked by exactly one creature if able.", "Creature"),
    ],
)
def test_refused(text: str, types: str) -> None:
    refused(text, types)


def test_those_creatures_attack() -> None:
    charge = new(
        "Mob Charge",
        "Creatures your opponents control get -1/-1 until end of turn. Those creatures attack this "
        "turn if able.",
        SPELL,
    )
    t = Table([], [charge], ["Hill Giant", "Gray Ogre"])
    until(t, "Attackers")
    t.game.submit(T.Attack({}))
    t.to("Upkeep")
    while not t.options(T.Cast, charge):
        t.game.submit(T.Choose(0))
    t.cast(charge)
    d = until(t, "Attackers")
    giant, ogre = t.the("Hill Giant").id, t.the("Gray Ogre").id
    assert not d.allows(T.Attack({}))
    assert not d.allows(T.Attack({giant: ME}))
    assert d.allows(T.Attack({giant: ME, ogre: ME}))


def test_attacks_or_blocks() -> None:
    hustle = new("Mob Hustle", "Target creature attacks or blocks this turn if able.", SPELL)
    t = Table(["Hill Giant"], [hustle], ["Gray Ogre"])
    t.cast(hustle, "Hill Giant")
    assert not until(t, "Attackers").allows(T.Attack({}))
    t = Table(["Hill Giant"], [hustle], ["Gray Ogre"])
    t.cast(hustle, "Gray Ogre")
    assert until(t, "Attackers").allows(T.Attack({}))
    swing(t, "Hill Giant")
    assert not until(t, "Blockers").allows(T.Block({}))


def test_another_blocks_it() -> None:
    step = new(
        "Mob Step",
        "Target creature gets +7/+7 until end of turn. Up to one other target creature blocks it "
        "this turn if able.",
        SORCERY,
    )
    t = Table(["Hill Giant", "Runeclaw Bear"], [step], ["Gray Ogre"])
    t.cast(step, "Hill Giant", "Gray Ogre")
    swing(t, "Hill Giant", "Runeclaw Bear")
    d = until(t, "Blockers")
    assert not d.allows(T.Block({}))
    assert not d.allows(block(t, {"Gray Ogre": "Runeclaw Bear"}))
    assert d.allows(block(t, {"Gray Ogre": "Hill Giant"}))


def test_two_more() -> None:
    yare = new(
        "Mob Yare",
        "Target creature gets +3/+0 until end of turn. That creature can block up to two additional "
        "creatures this turn.",
        SPELL,
    )
    guard = new("Mob Guard", "Vigilance", power="2", toughness="9")
    mine = ["Hill Giant", "Runeclaw Bear", "Gray Ogre", "Centaur Courser"]
    t = Table(mine, [yare], [guard])
    t.cast(yare, guard)
    swing(t, *mine)
    d = until(t, "Blockers")
    ids = tuple(t.the(n).id for n in mine)
    assert d.allows(T.Block({t.the(guard).id: ids[:3]}))
    assert not d.allows(T.Block({t.the(guard).id: ids}))


def test_all_but_the_chosen_one() -> None:
    cry = new(
        "Mob Cry",
        "Target opponent chooses a creature they control. Other creatures they control can't block "
        "this turn.",
        SORCERY,
    )
    t = Table(["Runeclaw Bear"], [cry], ["Hill Giant", "Gray Ogre"])
    t.cast(cry, OPPONENT, "Gray Ogre")
    swing(t, "Runeclaw Bear")
    d = until(t, "Blockers")
    assert d.allows(block(t, {"Gray Ogre": "Runeclaw Bear"}))
    assert not d.allows(block(t, {"Hill Giant": "Runeclaw Bear"}))


# ---- As it left ----


def test_what_blocked_what_was_sacrificed() -> None:
    panther = new("Mob Panther", "{0}, Sacrifice Mob Panther: Destroy target creature blocking it.")
    t = Table([panther], [], ["Hill Giant", "Gray Ogre"])
    assert t.options(T.Activate, panther) == []
    swing(t, panther)
    until(t, "Blockers")
    t.game.submit(block(t, {"Hill Giant": panther}))
    t.activate(panther, "Hill Giant")
    assert (t.names(), t.names(player=1)) == ([], ["Gray Ogre"])


def test_what_it_was_blocking() -> None:
    wall = new(
        "Mob Wall",
        "Defender\n{0}, Sacrifice Mob Wall: Destroy target creature Mob Wall is blocking.",
        power="0",
        toughness="5",
    )
    t = Table(["Hill Giant", "Gray Ogre"], [], [wall])
    swing(t, "Hill Giant", "Gray Ogre")
    until(t, "Blockers")
    t.game.submit(block(t, {wall: "Hill Giant"}))
    while asked(t.game).player != 1 or not t.options(T.Activate, wall):
        t.game.submit(T.Choose(0))
    t.game.submit(T.Choose(t.options(T.Activate, wall)[0]))
    t.settle("Hill Giant")
    assert (t.names(), t.names(player=1)) == (["Gray Ogre"], [])


def test_all_that_fought_it() -> None:
    jafar = new(
        "Mob Leper",
        "When Mob Leper dies, destroy all creatures blocking or blocked by it. They can't be "
        "regenerated.",
        power="0",
        toughness="1",
    )
    t = Table([jafar, "Runeclaw Bear"], [], ["Hill Giant", "Gray Ogre", "Centaur Courser"])
    swing(t, jafar)
    until(t, "Blockers")
    t.game.submit(block(t, {"Hill Giant": jafar, "Gray Ogre": jafar}))
    t.to("PostcombatMain")
    assert (t.names(), t.names(player=1)) == (["Runeclaw Bear"], ["Centaur Courser"])
    # Outside of combat nothing else is destroyed.
    t = Table([jafar], ["Shock"], ["Hill Giant"])
    t.cast("Shock", jafar)
    assert t.names(player=1) == ["Hill Giant"]


# ---- Damage and life ----


def test_damage_that_was_prevented() -> None:
    squire = new(
        "Mob Squire",
        "Flash\nWhen Mob Squire enters, prevent all damage that would be dealt to you this turn.\n"
        "Whenever damage that would be dealt to you is prevented, put that many +1/+1 counters on "
        "Mob Squire.",
    )
    t = Table([], [squire, "Shock", "Shock"])
    t.cast(squire)
    t.cast("Shock", OPPONENT)
    assert t.size(squire) == (2, 2)
    t.cast("Shock", ME)
    assert (t.life(), t.size(squire)) == ((20, 18), (4, 4))


def test_a_brawl() -> None:
    alpha = new(
        "Mob Brawl",
        "Target creature an opponent controls deals damage equal to its power to each other creature "
        "that player controls, then each of those creatures deals damage equal to its power to that "
        "creature.",
        SORCERY,
    )
    big = new("Mob Beast", "Vigilance", power="2", toughness="5")
    t = Table(["Runeclaw Bear"], [alpha], [big, "Hill Giant", "Gray Ogre"])
    t.cast(alpha, big)
    # 3 + 2 to the one, 2 to each of the others.
    assert (t.names(), t.names(player=1)) == (["Runeclaw Bear"], ["Hill Giant"])


def test_exactly_ten() -> None:
    rite = new(
        "Mob Rite",
        "If target player has exactly 18 life, Mob Rite deals 10 damage to that player.",
        SPELL,
    )
    t = Table([], [rite, rite, "Shock"])
    t.cast(rite, OPPONENT)
    assert t.life() == (20, 20)
    t.cast("Shock", OPPONENT)
    t.cast(rite, OPPONENT)
    assert t.life() == (20, 8)


def test_less_than_one_of_them() -> None:
    aid = new(
        "Mob Aid",
        "If you have less life than an opponent, you gain 6 life. If you control fewer creatures "
        "than an opponent, draw a card.",
        SORCERY,
    )
    t = Table(["Hill Giant"], [aid], ["Gray Ogre"])
    t.cast(aid)
    assert (t.life(), t.drawn()) == ((20, 20), 0)
    t = Table(["Hill Giant"], [aid, "Shock"], ["Gray Ogre", "Runeclaw Bear"])
    t.cast("Shock", ME)
    t.cast(aid)
    assert (t.life(), t.drawn()) == ((24, 20), 1)


def test_only_to_who_has_no_walls() -> None:
    dragon = new(
        "Mob Dragon",
        "Whenever Mob Dragon attacks, if defending player controls no Walls, it deals 2 damage to "
        "each creature without flying that player controls.",
    )
    fence = new("Mob Fence", "Defender", "Creature — Wall", power="0", toughness="1")
    t = Table([dragon, "Runeclaw Bear"], [], ["Gray Ogre", "Hill Giant"])
    swing(t, dragon)
    t.to("PostcombatMain")
    assert (t.names(), t.names(player=1)) == ([dragon, "Runeclaw Bear"], ["Hill Giant"])
    t = Table([dragon], [], ["Gray Ogre", fence])
    swing(t, dragon)
    t.to("PostcombatMain")
    assert t.names(player=1) == ["Gray Ogre", fence]


def test_both_are_exiled() -> None:
    kavu = new(
        "Mob Kavu",
        "{0}: Exile Mob Kavu and target creature.",
    )
    t = Table([kavu], [], ["Gray Ogre"])
    t.activate(kavu, "Gray Ogre")
    assert (t.names("exile"), t.names("exile", 1)) == ([kavu], ["Gray Ogre"])
