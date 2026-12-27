"""What a target is like, whose "its" is, and other words that few cards have.

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from combat_texts import meaning, new, refused
from test_library import OPPONENT, Table
from test_rules_combat_moves import swing, until

from mtg_sim import types as T

SPELL = "Instant"
SORCERY = "Sorcery"
ENCHANTMENT = "Enchantment"
AURA = "Enchantment — Aura"
ME = T.Player(0)


@pytest.mark.parametrize(
    ("text", "types", "expected"),
    [
        (
            "Counter target spell if its controller is poisoned.",
            SPELL,
            'If(cond: Is(Controller(Target(0)), [CounterCount("poison", Ge, N(1))]), then: '
            "[Counter(Target(0))])",
        ),
        (
            "Counter target spell if you control more creatures than that spell's controller.",
            SPELL,
            "Compare(Count(All([Type(Creature), ControlledBy(You)])), Gt, Count(All([Type(Creature), "
            "ControlledBy(Controller(Target(0)))])))",
        ),
        (
            "Counter target spell cast from a graveyard.",
            SPELL,
            "(what: [In(Stack), Spell, CastFrom(Graveyard)])",
        ),
        (
            "As ~ enters, choose a card name.\n{U}: Counter target spell with the chosen name.",
            ENCHANTMENT,
            '(what: [In(Stack), Spell, Chosen("name")])',
        ),
        (
            "Destroy each creature that isn't all colors.",
            SORCERY,
            "Not(AllOf([Color(White), Color(Blue), Color(Black), Color(Red), Color(Green)]))",
        ),
        (
            "Whenever you attack, each opponent loses life equal to the number of creatures "
            "attacking them.",
            ENCHANTMENT,
            'LoseLife(who: Slot("each"), amount: Count(All([Type(Creature), '
            'AttackingWhom(Slot("each"))])))',
        ),
        (
            "At the beginning of your end step, investigate for each opponent who lost life this "
            "turn.",
            ENCHANTMENT,
            "Act(act: Investigate, count: Count(All([Opponent, Happened(when: LosesLife(who: "
            "Players), to: Player)])))",
        ),
    ],
)
def test_words(text: str, types: str, expected: str) -> None:
    assert expected in meaning(text, types)


@pytest.mark.parametrize(
    ("text", "types"),
    [
        # Nothing says that there is only one.
        ("At the beginning of your upkeep, the player with the most life gains control of ~.",
         "Creature"),
        # Each of them has another number.
        ("Destroy target creature with total power and toughness 5 or less.", SPELL),
        # Nobody attacks.
        ("When ~ enters, that attacking player may draw a card.", ENCHANTMENT),
        # Those that were lands can still be regenerated.
        ("Destroy all lands or all creatures. Creatures destroyed this way can't be regenerated.",
         SORCERY),
    ],
)  # fmt: skip
def test_refused(text: str, types: str) -> None:
    refused(text, types)


def test_no_other_is_stronger() -> None:
    glamer = new(
        "Few Glamer", "Destroy target creature if no other creature has greater power.", SPELL
    )
    t = Table(["Gray Ogre"], [glamer, glamer], ["Hill Giant", "Runeclaw Bear"])
    # It can be the target, and nothing happens.
    t.cast(glamer, "Runeclaw Bear")
    assert t.names(player=1) == ["Hill Giant", "Runeclaw Bear"]
    t.cast(glamer, "Hill Giant")
    assert t.names(player=1) == ["Runeclaw Bear"]


def test_another_of_that_name() -> None:
    winnow = new(
        "Few Winnow",
        "Destroy target nonland permanent if another permanent with the same name is on the "
        "battlefield.\nDraw a card.",
        SPELL,
    )
    t = Table(["Hill Giant"], [winnow, winnow], ["Hill Giant", "Gray Ogre"])
    t.cast(winnow, "Gray Ogre")
    assert (t.names(player=1), t.drawn()) == (["Gray Ogre", "Hill Giant"], 1)
    t.cast(winnow, "Hill Giant")
    assert len(t.names() + t.names(player=1)) == 2
    assert t.drawn() == 2


def test_the_same_mana_value() -> None:
    praetor = new(
        "Few Praetor",
        "{0}, Sacrifice a creature: Destroy each creature with the same mana value as the "
        "sacrificed creature.",
        ENCHANTMENT,
    )
    t = Table([praetor, "Gray Ogre"], [], ["Gray Ogre", "Hill Giant", "Runeclaw Bear"])
    t.activate(praetor)
    assert (t.names(), t.names(player=1)) == ([praetor], ["Hill Giant", "Runeclaw Bear"])


def test_the_sacrificed_goblin() -> None:
    raid = new(
        "Few Raid",
        "Sacrifice a Goblin: Few Raid deals damage equal to the sacrificed creature's power to each "
        "opponent.",
        ENCHANTMENT,
    )
    goblin = new("Few Goblin", "Haste", "Creature — Goblin", power="4", toughness="1")
    t = Table([raid, goblin, "Hill Giant"])
    t.activate(raid)
    assert (t.life(), t.names()) == ((20, 16), [raid, "Hill Giant"])


def test_its_mana_value() -> None:
    arbiter = new(
        "Few Arbiter", "Whenever you cast a spell, you lose life equal to its mana value."
    )
    t = Table([arbiter], ["Hill Giant"])
    t.cast("Hill Giant")
    assert t.life() == (16, 20)
    tyrant = new(
        "Few Tyrant",
        "When Few Tyrant enters, destroy target creature an opponent controls. You lose life equal "
        "to its mana value.",
        mana_cost="{G}",
    )
    t = Table([], [tyrant], ["Gray Ogre"])
    t.cast(tyrant, "Gray Ogre")
    assert (t.life(), t.names(player=1)) == ((17, 20), [])


def test_only_if_one_has_most() -> None:
    ogre = new(
        "Few Ogre",
        "At the beginning of your upkeep, if a player has more life than each other player, the "
        "player with the most life gains control of Few Ogre.",
    )
    t = Table([], ["Shock"], [ogre])
    t.to("Upkeep")
    assert t.names(player=1) == [ogre]
    t = Table([], ["Shock"], [ogre])
    t.cast("Shock", OPPONENT)
    t.to("Upkeep")
    assert (t.names(), t.names(player=1)) == ([ogre], [])


def test_one_kind_or_the_other() -> None:
    reign = new(
        "Few Reign",
        "Destroy all green creatures or all red creatures. They can't be regenerated.",
        SORCERY,
    )
    for yes, left in ((True, ["Hill Giant"]), (False, ["Runeclaw Bear"])):
        t = Table(["Runeclaw Bear", "Hill Giant"], [reign])
        t.cast(reign, yes=yes)
        assert t.names() == left


def test_of_the_color_you_choose() -> None:
    greevil = new("Few Greevil", "Destroy all creatures of the color of your choice.", SORCERY)
    t = Table(["Runeclaw Bear", "Hill Giant"], [greevil])
    t.cast(greevil)
    # Whichever color it was, one of the two at most.
    assert len(t.names()) >= 1


def test_unless_it_attacked() -> None:
    grudge = new(
        "Few Grudge",
        "Enchant creature\nAt the beginning of the end step of enchanted creature's controller, "
        "destroy that creature if it didn't attack this turn.",
        AURA,
    )
    t = Table(["Hill Giant"], [grudge])
    t.cast(grudge, "Hill Giant")
    swing(t, "Hill Giant")
    t.to("End")
    assert t.names() == [grudge, "Hill Giant"]
    t = Table(["Hill Giant"], [grudge])
    t.cast(grudge, "Hill Giant")
    t.to("End")
    assert t.names() == []


def test_the_attacker_may() -> None:
    chaos = new(
        "Few Curse",
        "Enchant player\nWhenever a player attacks enchanted player with one or more creatures, that "
        "attacking player may discard a card. If the player does, they draw a card.",
        AURA,
    )
    t = Table(["Hill Giant"], [chaos, "Shock"])
    t.cast(chaos, OPPONENT)
    swing(t, "Hill Giant")
    t.to("PostcombatMain")
    assert (t.names("graveyard"), t.drawn()) == (["Shock"], 1)
    # Whoever attacks another player, or doesn't attack, isn't asked.
    t = Table(["Hill Giant"], [chaos, "Shock"])
    t.cast(chaos, ME)
    swing(t, "Hill Giant")
    t.to("PostcombatMain")
    assert (t.names("graveyard"), t.drawn()) == ([], 0)


def test_for_each_other_attacker() -> None:
    marton = new(
        "Few Lord",
        "Whenever Few Lord attacks, other attacking creatures get +1/+1 until end of turn for each "
        "attacking creature other than Few Lord.",
    )
    t = Table([marton, "Hill Giant", "Gray Ogre", "Runeclaw Bear"])
    swing(t, marton, "Hill Giant", "Gray Ogre")
    t.to("PostcombatMain")
    # 2, 3 + 2 and 2 + 2.
    assert t.life() == (20, 9)
    assert t.size("Runeclaw Bear") == (2, 2)


def test_as_many_tokens_as_attack() -> None:
    worf = new(
        "Few Ferengi",
        "Whenever Few Ferengi attacks, for each attacking non-Elf creature, create a tapped and "
        "attacking 1/1 green Elf creature token with flying.",
    )
    t = Table([worf, "Hill Giant", "Gray Ogre"])
    swing(t, worf, "Hill Giant")
    until(t, "Priority")
    t.to("PostcombatMain")
    assert t.life() == (20, 13)
