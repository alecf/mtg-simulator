"""What was just sacrificed or destroyed, life that is paid by the amount, and spells paid with life.

What is expected here was written from the text and the rules, not from the definitions.
"""

from typing import Any

import pytest
from combat_texts import meaning, new, refused
from test_library import LIBRARY, OPPONENT, Table
from test_rules_combat_moves import block, swing, until

from mtg_sim import Game, Position, Side
from mtg_sim import types as T

SPELL = "Instant"
SORCERY = "Sorcery"
AURA = "Enchantment"
ME = T.Player(0)


@pytest.mark.parametrize(
    ("text", "types", "expected"),
    [
        (
            "At the beginning of your upkeep, draw a card for each permanent you own that your "
            "opponents control.",
            "Creature",
            "Count(All([OwnedBy(You), ControlledBy(Opponents)]))",
        ),
        (
            "Whenever you attack, if the number of creatures you control is greater than the number of "
            "lands you control, draw a card.",
            "Creature",
            "only_if: Compare(Count(All([Type(Creature), ControlledBy(You)])), Gt, "
            "Count(All([Type(Land), ControlledBy(You)])))",
        ),
        # Whether it is so is asked once, as it resolves.
        (
            "If you have 5 or less life, creatures can't block this turn.",
            SPELL,
            "If(cond: Compare(Life(You), Le, N(5)), then: [Rules(rules: [Cant(",
        ),
    ],
)
def test_words(text: str, types: str, expected: str) -> None:
    assert expected in meaning(text, types)


@pytest.mark.parametrize(
    ("text", "types"),
    [
        # Of which creature?
        (
            "Sacrifice a creature. Destroy target creature. You gain life equal to that creature's power.",
            SPELL,
        ),
        # Not only spells of the hand can be paid for like that.
        (
            "Once during each of your turns, you may cast an enchantment spell by paying life equal to "
            "its mana value rather than paying its mana cost.",
            AURA,
        ),
        ("Attach target Equipment to her.", SPELL),
        ("You may attach any number of Equipment you control to it.", SPELL),
        ("Shuffle this card into your library from your graveyard.", SPELL),
        ("You gain half X life and draw half X cards. Round down each time.", SPELL),
    ],
)
def test_refused(text: str, types: str) -> None:
    refused(text, types)


# ---- What was sacrificed and destroyed ----


def test_about_the_sacrificed_one() -> None:
    disciple = new(
        "Last Disciple",
        "When Last Disciple enters, sacrifice another creature. You gain X life and draw X cards, "
        "where X is that creature's power.",
    )
    t = Table(["Hill Giant"], [disciple])
    t.cast(disciple)
    assert (t.names(), t.life(), t.drawn()) == ([disciple], (23, 20), 3)
    # Nothing else is there.
    t = Table([], [disciple])
    t.cast(disciple)
    assert (t.names(), t.life(), t.drawn()) == ([disciple], (20, 20), 0)


def test_its_toughness() -> None:
    fall = new(
        "Last Fall",
        "As an additional cost to cast this spell, sacrifice a creature.\nYou draw cards equal to the "
        "sacrificed creature's power, then you gain life equal to its toughness.",
        SPELL,
    )
    t = Table(["Gray Ogre", "Giant Spider"], [fall])
    t.cast(fall, "Giant Spider")
    assert (t.names(), t.life(), t.drawn()) == (["Gray Ogre"], (24, 20), 2)


def test_the_strongest_goes() -> None:
    fiend = new(
        "Last Fiend",
        "When Last Fiend enters, each opponent sacrifices a creature with the greatest power among "
        "creatures they control. You gain life equal to the greatest power among creatures "
        "sacrificed this way.",
    )
    t = Table(["Craw Wurm"], [fiend], ["Hill Giant", "Runeclaw Bear"])
    t.cast(fiend)
    assert (t.names(player=1), t.life()) == (["Runeclaw Bear"], (23, 20))
    t = Table(["Craw Wurm"], [fiend])
    t.cast(fiend)
    assert t.life() == (20, 20)


def test_only_those_who_lost_life() -> None:
    papa = new(
        "Last Lodestone",
        "{0}: Each opponent who lost life this turn sacrifices a creature with the greatest power "
        "among creatures they control.",
    )
    t = Table([papa, "Craw Wurm"], ["Shock"], ["Hill Giant", "Runeclaw Bear"])
    t.activate(papa)
    assert t.names(player=1) == ["Hill Giant", "Runeclaw Bear"]
    t.cast("Shock", OPPONENT)
    t.activate(papa)
    assert t.names(player=1) == ["Runeclaw Bear"]
    assert t.names() == ["Craw Wurm", papa]


def test_each_for_their_own() -> None:
    tempest = new(
        "Last Tempest",
        "Destroy all creatures. Each player loses life equal to the number of creatures they "
        "controlled that were destroyed this way.",
        SORCERY,
    )
    idol = new("Last Idol", "Indestructible")
    t = Table(["Hill Giant"], [tempest], ["Gray Ogre", "Runeclaw Bear", idol])
    t.cast(tempest)
    assert (t.life(), t.names(player=1)) == ((19, 18), [idol])


# ---- Life ----


def test_as_much_life_as_you_like() -> None:
    necro = new(
        "Last Necro",
        "{0}: You may pay any amount of life. If you do, draw that many cards.",
    )
    t = Table([necro])
    t.game.submit(T.Choose(t.options(T.Activate, necro)[0]))
    while not isinstance(t.game.decision.kind, T.AskNumber):
        if t.game.decision.reason == "Priority":
            t.game.submit(T.Choose(0))
        else:
            t.answer([], True, False)
    assert t.game.decision.kind.max == 20
    t.game.submit(T.Number(4))
    t.settle()
    assert (t.life(), t.drawn()) == ((16, 20), 4)


def test_for_the_opponents_hurt() -> None:
    weaver = new(
        "Last Weaver",
        "At the beginning of each of your postcombat main phases, you may pay X life, where X is the "
        "number of opponents that were dealt combat damage this turn. If you do, draw X cards.",
    )
    t = Table([weaver], ["Shock"])
    t.cast("Shock", OPPONENT)
    t.to("PostcombatMain")
    assert (t.life(), t.drawn()) == ((20, 18), 0)
    t = Table([weaver])
    swing(t, weaver)
    t.to("PostcombatMain")
    assert (t.life(), t.drawn()) == ((19, 18), 1)
    t = Table([weaver])
    swing(t, weaver)
    t.to("PostcombatMain", yes=False)
    assert (t.life(), t.drawn()) == ((20, 18), 0)


def test_counters_for_life() -> None:
    broker = new(
        "Last Broker",
        "Whenever another creature you control enters, you may pay life equal to its power. If you "
        "do, put that many +1/+1 counters on it.",
    )
    t = Table([broker], ["Hill Giant"])
    t.cast("Hill Giant")
    assert (t.life(), t.size("Hill Giant")) == ((17, 20), (6, 6))
    t = Table([broker], ["Hill Giant"])
    t.cast("Hill Giant", yes=False)
    assert (t.life(), t.size("Hill Giant")) == ((20, 20), (3, 3))


def test_life_lost_by_exchanging() -> None:
    negative = new(
        "Last Negative",
        "When Last Negative enters, you may exchange life totals with target opponent. If you lost "
        "life this way, draw that many cards.",
    )
    t = Table([], [negative, "Shock"])
    t.cast("Shock", OPPONENT)
    t.cast(negative, OPPONENT)
    assert (t.life(), t.drawn()) == ((18, 20), 2)
    t = Table([], [negative, "Shock"])
    t.cast("Shock", ME)
    t.cast(negative, OPPONENT)
    assert (t.life(), t.drawn()) == ((20, 18), 0)


def test_whoever_has_it_loses_life() -> None:
    sleeper = new(
        "Last Sleeper",
        "{3}: Last Sleeper's controller loses 2 life and you draw a card. Any player may activate "
        "this ability.",
    )
    t = Table([], [], [sleeper])
    t.activate(sleeper)
    assert (t.life(), t.drawn(), t.drawn(1)) == ((20, 18), 1, 0)


def test_all_the_life_lost() -> None:
    sigil = new(
        "Last Sigil",
        "{0}: You gain life equal to the total life lost by all players this turn.",
        "Artifact",
    )
    t = Table([sigil], ["Shock", "Shock"])
    t.activate(sigil)
    assert t.life() == (20, 20)
    t.cast("Shock", OPPONENT)
    t.cast("Shock", ME)
    t.activate(sigil)
    assert t.life() == (22, 18)


def test_damage_dealt_to_them_and_to_it() -> None:
    knoll = new(
        "Last Knoll",
        "When Last Knoll enters, you may discard your hand and draw cards equal to the damage dealt "
        "to target opponent this turn.",
    )
    t = Table([], [knoll, "Shock", "Hill Giant"])
    t.cast("Shock", OPPONENT)
    t.cast(knoll, OPPONENT)
    assert (t.names("graveyard"), t.drawn()) == (["Hill Giant", "Shock"], 2)
    colony = new(
        "Last Colony",
        "When Last Colony dies, create X 1/1 black Goblin creature tokens, where X is the amount of "
        "damage dealt to it this turn.",
        toughness="3",
    )
    t = Table([colony], ["Shock", "Shock"])
    t.cast("Shock", colony)
    assert t.names() == [colony]
    t.cast("Shock", colony)
    assert t.names() == ["Goblin Token"] * 4


def test_at_half_the_starting_life() -> None:
    over = new(
        "Last Over",
        "This spell costs {2} less to cast if a player's life total is less than or equal to half "
        "their starting life total.\nDraw a card.",
        SORCERY,
        mana_cost="{24}{G}{G}",
    )
    bolt = new("Last Bolt", "Last Bolt deals 10 damage to any target.", SPELL, mana_cost="{R}")
    many = Table([], [over, bolt])
    assert many.options(T.Cast, over) == []
    many.cast(bolt, OPPONENT)
    assert many.options(T.Cast, over)


# ---- Combat ----


def test_tapped_but_not_to_attack() -> None:
    circle = new(
        "Last Circle",
        "Whenever a creature an opponent controls becomes tapped, if it isn't being declared as an "
        "attacker, you may draw a card.",
        AURA,
    )
    icy = new("Last Icy", "{0}: Tap target creature.", "Artifact")
    t = Table([circle, icy], [], ["Hill Giant", "Gray Ogre"])
    t.activate(icy, "Hill Giant")
    assert t.drawn() == 1
    t = Table([circle], [], ["Hill Giant", "Gray Ogre"], active=1)
    until(t, "Attackers")
    t.game.submit(T.Attack({t.the("Hill Giant").id: ME}))
    t.to("PostcombatMain")
    assert (t.drawn(), t.life()) == (0, (17, 20))


def test_if_none_attacked_you() -> None:
    commando = new(
        "Last Commando",
        "Whenever another player attacks with two or more creatures, they draw a card if none of "
        "those creatures attacked you.",
    )
    t = Table([commando], [], ["Hill Giant", "Gray Ogre"], active=1)
    until(t, "Attackers")
    t.game.submit(T.Attack({t.the(n).id: ME for n in ("Hill Giant", "Gray Ogre")}))
    before = t.drawn(1)
    t.to("PostcombatMain")
    assert t.drawn(1) == before


def three(mine: list[str], first: list[str], second: list[str], lives: tuple[int, int, int]) -> Any:
    """A game of three, in which the first player attacks."""
    sides = [
        Side([*names], library=LIBRARY, life=n)
        for names, n in zip((mine, first, second), lives, strict=True)
    ]
    return Game(Position(sides, step="PrecombatMain", turn=5), auto_forced=False)


def drawn_after_attack(card: str, by: int, whom: int, lives: tuple[int, int, int]) -> list[int]:
    """How many cards each has drawn after this attack of two creatures."""
    sides: list[list[str]] = [[], [], []]
    sides[0].append(card)
    sides[by] += ["Hill Giant", "Gray Ogre"]
    game = Game(
        Position(
            [Side(n, library=LIBRARY, life=x) for n, x in zip(sides, lives, strict=True)],
            active=by,
            step="PrecombatMain",
            turn=5,
        ),
        auto_forced=False,
    )
    done = False
    size = sum(LIBRARY.values())
    while game.observe(0).step not in ("PostcombatMain", "End"):
        d = game.decision
        if d.reason == "Attackers":
            ids = [
                c.id for c in game.observe(by).battlefield if c.name in ("Hill Giant", "Gray Ogre")
            ]
            game.submit(T.Attack({i: T.Player(whom) for i in ids}))
            done = True
        elif d.reason == "Blockers":
            game.submit(T.Block({}))
        elif d.reason == "Priority":
            game.submit(T.Choose(0))
        else:
            game.submit(game.suggest())
    assert done
    return [size - p.library_size for p in game.observe(0).players]


def test_those_who_attack_others() -> None:
    commando = "Last Commando"
    test_if_none_attacked_you()
    assert drawn_after_attack(commando, 1, 2, (20, 20, 20)) == [0, 1, 0]
    assert drawn_after_attack(commando, 1, 0, (20, 20, 20)) == [0, 0, 0]


def test_whoever_attacks_the_leader() -> None:
    breena = new(
        "Last Demagogue",
        "Whenever a player attacks one of your opponents, if that opponent has more life than another "
        "of your opponents, that attacking player draws a card and you put two +1/+1 counters on a "
        "creature you control.",
    )
    assert drawn_after_attack(breena, 1, 2, (20, 20, 30)) == [0, 1, 0]
    assert drawn_after_attack(breena, 0, 2, (20, 20, 30)) == [1, 0, 0]
    # The one who is attacked has the least life of them, or as much, or is you.
    assert drawn_after_attack(breena, 0, 1, (10, 20, 30)) == [0, 0, 0]
    assert drawn_after_attack(breena, 1, 2, (10, 20, 20)) == [0, 0, 0]
    assert drawn_after_attack(breena, 1, 0, (30, 20, 20)) == [0, 0, 0]


def test_food_for_the_attacked() -> None:
    cook = new(
        "Last Cook", "Whenever you attack, you create a Food token for each player being attacked."
    )
    t = Table([cook, "Hill Giant"])
    swing(t, cook, "Hill Giant")
    t.to("PostcombatMain")
    assert t.names() == ["Food Token", "Hill Giant", cook]


def test_attached_to_her() -> None:
    amy = new(
        "Last Amy",
        "Whenever Last Amy attacks, attach up to one target Equipment to her. Then up to one other "
        "target attacking creature gets +X/+0 until end of turn, where X is Last Amy's power.",
    )
    hammer = new("Last Hammer", "Equipped creature gets +2/+0.\nEquip {4}", "Artifact — Equipment")
    t = Table([amy, hammer, "Hill Giant"])
    swing(t, amy, "Hill Giant")
    t.settle(hammer, "Hill Giant")
    assert (t.size(amy), t.size("Hill Giant")) == ((4, 2), (7, 3))


def test_attached_and_destroyed() -> None:
    blade = new(
        "Last Blade",
        "When Last Blade enters, attach it to up to one target creature you control. Destroy up to "
        "one other target creature.\nEquipped creature gets +1/+1.\nEquip {2}",
        "Artifact — Equipment",
    )
    t = Table(["Gray Ogre"], [blade], ["Hill Giant"])
    t.cast(blade, "Gray Ogre", "Hill Giant")
    assert (t.size("Gray Ogre"), t.names(player=1)) == ((3, 3), [])


def test_only_its_equal() -> None:
    ring = new(
        "Last Ring",
        "Whenever a creature you control enters, it fights up to one target creature you don't "
        "control with the same mana value.",
        "Artifact",
    )
    t = Table([ring], ["Giant Spider"], ["Runeclaw Bear", "Craw Wurm"])
    t.cast("Giant Spider")
    assert t.names(player=1) == ["Craw Wurm", "Runeclaw Bear"]
    t = Table([ring], ["Hill Giant"], ["Giant Spider", "Craw Wurm"])
    t.cast("Hill Giant", "Giant Spider")
    assert (t.names(), t.names(player=1)) == (["Hill Giant", ring], ["Craw Wurm", "Giant Spider"])


def test_this_combat() -> None:
    fang = new(
        "Last Fang",
        "Whenever you attack, target creature gains deathtouch until end of turn. Whenever that "
        "creature deals combat damage to a player this combat, draw a card.",
    )
    t = Table([fang, "Hill Giant"])
    swing(t, fang, "Hill Giant")
    t.settle("Hill Giant")
    t.to("PostcombatMain")
    assert t.drawn() == 1
    t = Table([fang, "Hill Giant"], [], ["Gray Ogre"])
    swing(t, fang, "Hill Giant")
    t.settle("Hill Giant")
    until(t, "Blockers")
    t.game.submit(block(t, {"Gray Ogre": "Hill Giant"}))
    t.to("PostcombatMain")
    assert t.drawn() == 0


# ---- Spells and mana ----


def test_life_for_its_mana_value() -> None:
    citadel = new(
        "Last Citadel",
        "You may look at the top card of your library any time.\nYou may play lands and cast spells from "
        "the top of your library. If you cast a spell this way, pay life equal to its mana value rather than pay its mana cost.",
        "Artifact",
    )
    t = Table([citadel], library={"Hill Giant": 10})
    d = t.game.decision
    casts = [i for i, o in enumerate(d.kind.options) if isinstance(o, T.Cast)]
    assert casts
    t.game.submit(T.Choose(casts[0]))
    t.settle()
    assert (t.names(), t.life()) == (["Hill Giant", citadel], (16, 20))


def test_life_for_black_mana() -> None:
    son = new("Last Son", "For each {B} in a cost, you may pay 2 life rather than pay that mana.")
    rite = new("Last Rite", "Draw a card.", SORCERY, mana_cost="{B}{B}")
    side = Side(["Forest", son], hand=[rite], library=LIBRARY)
    for mine, there in ((side, True), (Side(["Forest"], hand=[rite], library=LIBRARY), False)):
        game = Game(
            Position([mine, Side([], library=LIBRARY)], step="PrecombatMain", turn=5),
            auto_forced=False,
        )
        found = [o for o in game.decision.kind.options if isinstance(o, T.Cast)]
        assert bool(found) == there


def test_two_colors_for_each() -> None:
    ritual = new(
        "Last Ritual",
        "Destroy each nonland permanent with mana value 2 or less. Add {B} or {G} for each permanent "
        "destroyed this way.",
        SORCERY,
        mana_cost="{G}",
    )
    t = Table(["Hill Giant"], [ritual], ["Runeclaw Bear", "Grizzly Bears"])
    t.cast(ritual)
    pool = t.game.observe(0).players[0].mana
    assert t.names(player=1) == []
    assert len(pool) == 2


def test_back_into_the_library() -> None:
    ape = new(
        "Last Ape",
        "{1}, Discard this card: Draw a card. Shuffle this card into your library from your graveyard.",
    )
    t = Table([], [ape])
    t.activate(ape)
    assert (t.names("graveyard"), t.names("hand"), t.drawn()) == ([], [], 0)


def test_the_rest_of_them_too() -> None:
    foes = new(
        "Last Foes",
        "Last Foes deals 3 damage to target creature and 1 damage to each other creature with the same "
        "controller.",
        SORCERY,
    )
    elf = "Llanowar Elves"
    t = Table([elf], [foes], ["Hill Giant", elf, "Gray Ogre"])
    t.cast(foes, "Hill Giant")
    assert (t.names(), t.names(player=1)) == ([elf], ["Gray Ogre"])


def test_that_much_to_another() -> None:
    reactor = new(
        "Last Reactor",
        "{0}: Last Reactor deals damage equal to the number of artifacts you control to target player "
        "and that much damage to up to one target creature.",
        "Artifact",
    )
    t = Table([reactor, "Sol Ring"], [], ["Runeclaw Bear", "Hill Giant"])
    t.activate(reactor, OPPONENT, "Runeclaw Bear")
    assert (t.life(), t.names(player=1)) == ((20, 18), ["Hill Giant"])


def test_the_opponent_or_a_walker() -> None:
    vial = new(
        "Last Vial",
        "Whenever you cast your first spell each turn, choose an opponent at random. Last Vial deals "
        "damage equal to that spell's mana value to that player or a planeswalker that player controls.",
    )
    t = Table([vial], ["Hill Giant", "Gray Ogre"])
    t.cast("Hill Giant")
    assert t.life() == (20, 16)
    t.cast("Gray Ogre")
    assert t.life() == (20, 16)


def test_attacks_with_what_it_finds() -> None:
    cub = new(
        "Last Cub",
        "Whenever Last Cub attacks a player who controls three or more lands, look at the top eight cards "
        "of your library. You may put a creature card from among them onto the battlefield tapped and "
        "attacking that player. Put the rest on the bottom of your library in a random order.",
    )
    t = Table([cub], library={"Hill Giant": 3, "Forest": 5})
    swing(t, cub)
    t.settle("Hill Giant")
    t.to("PostcombatMain")
    assert (t.names(), t.life()) == (["Hill Giant", cub], (20, 15))
