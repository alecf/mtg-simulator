"""Combat, damage and life in longer sentences: which creature, whose life, how much damage.

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from combat_texts import meaning, new, refused
from test_library import OPPONENT, Table
from test_rules_combat_moves import block, swing, until

from mtg_sim import types as T

SPELL = "Instant"
SORCERY = "Sorcery"
ENCHANTMENT = "Enchantment"
BEAR = "Creature — Bear"
ME = T.Player(0)


# ---- From a sentence to its meaning ----


@pytest.mark.parametrize(
    ("text", "types", "expected"),
    [
        (
            "Destroy target artifact, enchantment, or tapped creature.",
            SPELL,
            "(what: [OneOf([Type(Artifact), Type(Enchantment), AllOf([Type(Creature), Tapped])])])",
        ),
        (
            "Destroy target nontoken artifact or creature.",
            SPELL,
            "(what: [OneOf([Type(Artifact), Type(Creature)]), Not(Token)])",
        ),
        (
            "~ can't block or be blocked by Goblins.",
            BEAR,
            'Cant(what: Block(what: [This], whom: [Subtype("Goblin")])), '
            'Cant(what: Block(what: [Subtype("Goblin")], whom: [This]))',
        ),
        (
            "~ can't attack its owner or planeswalkers its owner controls.",
            BEAR,
            "whom: Some(Each([Owner(This), All([Type(Planeswalker), ControlledBy(Owner(This))])]))",
        ),
        (
            "Until your next turn, creatures your opponents control attack each combat if able and "
            "attack a player other than you if able.",
            SPELL,
            "Must(what: Attack(what: [Type(Creature), ControlledBy(Opponents)], "
            "whom: Some(All([Player, Not(Among(You))]))))], until: NextTurn(You))",
        ),
        (
            "~ deals damage to each player equal to the number of lands they control.",
            SPELL,
            'ForEach(what: Players, slot: "each", do: [Damage(to: Slot("each"), '
            'amount: Count(All([Type(Land), ControlledBy(Slot("each"))])))])',
        ),
        (
            "Whenever a creature with flying attacks you or a planeswalker you control, ~ deals "
            "damage equal to its power to that creature.",
            BEAR,
            "Damage(to: Triggering, amount: Power(This))",
        ),
        (
            "Each opponent who lost life this turn loses 2 life.",
            SPELL,
            "amount: N(2)",
        ),
        (
            "Destroy target artifact. ~ deals damage to that artifact's controller equal to the "
            "artifact's mana value.",
            SPELL,
            "Damage(to: Controller(Target(0)), amount: ManaValue(Target(0)))",
        ),
    ],
)
def test_effects(text: str, types: str, expected: str) -> None:
    assert expected in meaning(text, types)


@pytest.mark.parametrize(
    ("text", "types"),
    [
        # Is only the first of them tapped?
        ("Destroy target tapped artifact or attacking creature or enchantment.", SPELL),
        # Either creature could be that.
        (
            "Whenever a creature deals damage to a creature, destroy that creature.",
            ENCHANTMENT,
        ),
        ("Goad all creatures your opponents control. They can't block this turn.", SPELL),
    ],
)
def test_refused(text: str, types: str) -> None:
    refused(text, types)


# ---- Which ones ----


def test_a_tapped_creature_or_an_artifact() -> None:
    name = new("Test Ruin", "Destroy target artifact or tapped creature.", SPELL)
    tap = new("Test Tap", "Tap target creature.", SPELL)
    mask = new("Test Mask", "{T}: You gain 1 life.", "Artifact")
    t = Table([], [name, tap], [mask, "Hill Giant", "Gray Ogre"])
    t.cast(tap, "Hill Giant")
    t.game.submit(T.Choose(t.options(T.Cast, name)[0]))
    while not isinstance(t.game.decision.kind, T.SelectObjects):
        t.answer([], True, False)
    there = {t.the(mask).id, t.the("Hill Giant").id}
    assert set(t.game.decision.kind.candidates) == there


def test_what_they_did_this_turn() -> None:
    ping = new("Pinging Word", "Pinging Word deals 1 damage to any target.", SPELL)
    rest = new("Test Rest", "Destroy all creatures that were dealt damage this turn.", SPELL)
    t = Table([], [ping, rest], ["Hill Giant", "Gray Ogre"])
    t.cast(ping, "Hill Giant")
    t.cast(rest)
    assert t.names(player=1) == ["Gray Ogre"]


def test_the_weakest() -> None:
    cull = new(
        "Test Cull",
        "Destroy target creature with the least toughness among creatures on the battlefield.",
        SPELL,
    )
    t = Table(["Hill Giant"], [cull], ["Gray Ogre", "Grizzly Bears"])
    t.game.submit(T.Choose(t.options(T.Cast, cull)[0]))
    while not isinstance(t.game.decision.kind, T.SelectObjects):
        t.answer([], True, False)
    ids = {t.the("Gray Ogre").id, t.the("Grizzly Bears").id}
    assert set(t.game.decision.kind.candidates) == ids


# ---- Which of the two ----


def test_that_creature_is_the_other() -> None:
    basilisk = new(
        "Gazing Word",
        "Whenever Gazing Word deals combat damage to a creature, destroy that creature.",
        power="1",
        toughness="4",
    )
    t = Table([basilisk], [], ["Hill Giant", "Gray Ogre"])
    swing(t, basilisk)
    until(t, "Blockers")
    t.game.submit(block(t, {"Hill Giant": basilisk}))
    t.to("PostcombatMain")
    assert t.names(player=1) == ["Gray Ogre"]
    assert t.names() == [basilisk]


def test_both_at_the_end_of_combat() -> None:
    guard = new(
        "Test Mutual",
        "Whenever Test Mutual blocks a creature, destroy both creatures at end of combat.",
        power="0",
        toughness="9",
    )
    t = Table(["Hill Giant", "Gray Ogre"], [], [guard])
    swing(t, "Hill Giant", "Gray Ogre")
    until(t, "Blockers")
    t.game.submit(block(t, {guard: "Hill Giant"}))
    t.settle()
    assert guard in t.names(player=1)
    t.to("PostcombatMain")
    assert (t.names(), t.names(player=1)) == (["Gray Ogre"], [])


def test_one_damage_and_two_more() -> None:
    """To a creature or a player, whichever it was that was dealt it."""
    priest = new(
        "Test Priest",
        "Whenever another source you control deals exactly 1 damage to a permanent or player, Test "
        "Priest deals 2 damage to that permanent or player.",
    )
    ping = new("Pinging Word", "Pinging Word deals 1 damage to any target.", SPELL)
    t = Table([priest], [ping, ping, "Shock"], ["Hill Giant"])
    t.cast(ping, OPPONENT)
    assert t.life() == (20, 17)
    t.cast(ping, "Hill Giant")
    assert t.names(player=1) == []
    t.cast("Shock", OPPONENT)
    assert t.life() == (20, 15)


def test_who_targets_it() -> None:
    ward = new(
        "Test Thornhide",
        "Whenever Test Thornhide becomes the target of a spell an opponent controls, Test "
        "Thornhide deals 3 damage to that spell's controller.",
        toughness="5",
    )
    t = Table([], ["Shock", "Shock"], [ward, "Hill Giant"])
    t.cast("Shock", ward)
    assert t.life() == (17, 20)
    t.cast("Shock", "Hill Giant")
    assert t.life() == (17, 20)


# ---- How many ----


def test_as_many_as_attack() -> None:
    horn = new(
        "Test Horn",
        "Whenever one or more creatures you control attack, you gain that much life.",
        ENCHANTMENT,
    )
    wolves = new(
        "Test Warcry",
        "Whenever you attack with one or more Giants, draw that many cards.",
        ENCHANTMENT,
    )
    t = Table([horn, wolves, "Hill Giant", "Gray Ogre", "Grizzly Bears"])
    swing(t, "Hill Giant", "Gray Ogre")
    until(t, "Priority")
    t.settle()
    # The third stays at home, and an Ogre is no Giant.
    assert t.life()[0] == 22
    assert t.drawn() == 1


def test_as_many_as_counters() -> None:
    oil = new(
        "Test Oiler",
        "Whenever you put one or more +1/+1 counters on a creature you control, you gain that much "
        "life.",
        ENCHANTMENT,
    )
    grow = new("Test Growth", "Put three +1/+1 counters on target creature.", SPELL)
    t = Table([oil, "Hill Giant"], [grow, grow], ["Gray Ogre"])
    t.cast(grow, "Hill Giant")
    assert t.life()[0] == 23
    t.cast(grow, "Gray Ogre")
    assert t.life()[0] == 23


# ---- What can't attack or has to ----


def test_not_its_owner() -> None:
    loan = new("Test Loan", "Test Loan can't attack its owner or planeswalkers its owner controls.")
    take = new("Test Take", "Gain control of target creature. Untap that creature.", SORCERY)
    haste = new("Test Haste", "Creatures you control have haste.", ENCHANTMENT)
    t = Table([haste], [take], [loan, "Hill Giant"])
    t.cast(take, loan)
    d = until(t, "Attackers")
    assert not d.allows(T.Attack({t.the(loan).id: OPPONENT}))
    t = Table([haste], [take], [loan, "Hill Giant"])
    t.cast(take, "Hill Giant")
    d = until(t, "Attackers")
    assert d.allows(T.Attack({t.the("Hill Giant").id: OPPONENT}))


def test_not_the_same_player_twice() -> None:
    razor = new(
        "Test Razor",
        "Haste\\nWhenever Test Razor deals combat damage to a player, untap Test Razor. After this "
        "combat phase, there is an additional combat phase.\\nTest Razor can't attack a player it "
        "has already attacked this turn.".replace("\\n", "\n"),
    )
    t = Table([razor, "Hill Giant"])
    swing(t, razor)
    until(t, "Priority")
    t.settle()
    d = until(t, "Attackers")
    assert t.life() == (20, 18)
    assert not d.allows(T.Attack({t.the(razor).id: OPPONENT}))
    assert d.allows(T.Attack({t.the("Hill Giant").id: OPPONENT}))


def test_attacks_somebody_else_if_able() -> None:
    """With nobody else, only the first requirement can be met."""
    doom = new(
        "Test Doom",
        "When Test Doom enters, until your next turn, creatures your opponents control attack each "
        "combat if able and attack a player other than you if able.",
    )
    t = Table([], [doom], ["Hill Giant"])
    t.cast(doom)
    t.to("Upkeep")
    d = until(t, "Attackers")
    assert d.player == 1
    assert not d.allows(T.Attack({}))
    assert d.allows(T.Attack({t.the("Hill Giant").id: ME}))
    # It isn't about those of the player who has said so.
    t.game.submit(T.Attack({t.the("Hill Giant").id: ME}))
    d = until(t, "Attackers")
    assert d.player == 0
    assert d.allows(T.Attack({}))


# ---- Damage and life, another number for each ----


def test_a_number_for_each_player() -> None:
    crash = new(
        "Test Crash",
        "Test Crash deals damage to each player equal to the number of creatures they control.",
        SORCERY,
    )
    t = Table(["Hill Giant", "Gray Ogre"], [crash], ["Grizzly Bears"])
    t.cast(crash)
    assert t.life() == (18, 19)


def test_life_for_each_of_theirs() -> None:
    toll = new(
        "Test Toll",
        "Each opponent loses 1 life for each creature they control.",
        SORCERY,
    )
    t = Table(["Hill Giant"], [toll], ["Gray Ogre", "Grizzly Bears"])
    t.cast(toll)
    assert t.life() == (20, 18)


def test_only_those_who_lost_life() -> None:
    spite = new("Test Spite", "Each opponent who lost life this turn loses 3 life.", SPELL)
    t = Table([], [spite, spite, "Shock"])
    t.cast(spite)
    assert t.life() == (20, 20)
    t.cast("Shock", OPPONENT)
    t.cast(spite)
    assert t.life() == (20, 15)


def test_five_more_instead() -> None:
    bolt = new(
        "Test Bolt",
        "Test Bolt deals 2 damage to target creature. It deals 5 damage instead if you control a "
        "Giant.",
        SPELL,
    )
    big = new("Test Big", "Vigilance", power="4", toughness="4")
    t = Table(["Hill Giant"], [bolt], [big])
    t.cast(bolt, big)
    assert t.names(player=1) == []
    t = Table(["Gray Ogre"], [bolt], [big])
    t.cast(bolt, big)
    assert t.names(player=1) == [big]


def test_its_power_divided_as_it_dies() -> None:
    whale = new(
        "Test Whale",
        "When Test Whale dies, it deals damage equal to its power divided as you choose among any "
        "number of targets.",
        power="4",
        toughness="1",
    )
    t = Table([whale], ["Shock"], ["Hill Giant"])
    t.cast("Shock", whale, OPPONENT)
    assert t.life() == (20, 16)


def test_another_than_the_one_that_stays() -> None:
    """Whoever keeps an indestructible one gives up another. [CR 702.12b]"""
    feast = new(
        "Test Feast",
        "Destroy target creature. Its controller sacrifices another creature.",
        SORCERY,
    )
    rock = new("Test Rock", "Indestructible")
    t = Table([], [feast], [rock, "Hill Giant"])
    t.cast(feast, rock)
    assert t.names(player=1) == [rock]


def test_each_creature_and_who_controls_it() -> None:
    sweep = new(
        "Test Sweep",
        "Test Sweep deals 2 damage to each opponent and each creature they control.",
        SORCERY,
    )
    t = Table(["Gray Ogre"], [sweep], ["Grizzly Bears", "Hill Giant"])
    t.cast(sweep)
    assert t.life() == (20, 18)
    assert (t.names(), t.names(player=1)) == (["Gray Ogre"], ["Hill Giant"])
