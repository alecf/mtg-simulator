"""Rare wordings of events and conditions."""

from typing import Any

import pytest
from test_keywords_given import card, new
from test_library import OPPONENT, Table
from test_rules_events_milled_and_attacked import can_attack
from test_rules_triggers import fight

from mtg_cards import Parser, Refused
from mtg_sim import types as T

PARSER = Parser(["Aura", "Bear", "Elf", "Goblin", "Human", "Soldier", "Warrior", "Zombie", "Otter"])


@pytest.mark.parametrize(
    ("event", "expected"),
    [
        (
            "Whenever another nontoken Elf or Goblin you control dies",
            'what: [OneOf([Subtype("Elf"), Subtype("Goblin")]), Not(Token), ControlledBy(You), Other]',
        ),
        (
            "Whenever another Warrior your team controls enters",
            "ControlledBy(Each([You, All([Teammate])])), Other]",
        ),
        (
            "Whenever you attack the player who has the initiative",
            "AttacksWith(who: You, whom: [Player, Holds(Initiative)])",
        ),
        (
            "Whenever you cast a multicolored instant or sorcery spell",
            "what: [OneOf([Type(Instant), Type(Sorcery)]), Multicolored]",
        ),
        (
            "Whenever you cast a noncreature or Otter spell",
            'what: [OneOf([Not(Type(Creature)), Subtype("Otter")])]',
        ),
    ],
)
def test_events(event: str, expected: str) -> None:
    assert expected in PARSER.card(card(f"{event}, you gain 1 life."))


@pytest.mark.parametrize(
    "text",
    [
        # No name has been chosen.
        "Whenever an opponent casts a spell with the chosen name, draw a card.",
        # How many of them, and who?
        "Whenever one or more creatures you control deal combat damage to one or more players, "
        "those players each discard a card.",
        # Which of the two is meant isn't said by either event alone.
        "Whenever this creature attacks, destroy the blocking creature.",
        "Whenever an opponent discards a card or mills one or more cards, you gain that much life.",
    ],
)
def test_what_is_refused(text: str) -> None:
    with pytest.raises(Refused):
        PARSER.card(card(text))


def test_hits_for_one_event() -> None:
    """[CR 603.2c]"""
    name = new(
        "Test Grafter",
        "Whenever one or more creatures you control deal combat damage to one or more players, draw a "
        "card.",
        "Enchantment",
    )
    t = Table([name, "Runeclaw Bear", "Goblin Piker"], theirs=["Hill Giant"])
    fight(t, ["Runeclaw Bear", "Goblin Piker"], [])
    assert t.drawn() == 1
    t = Table([name, "Runeclaw Bear"], theirs=["Hill Giant"])
    fight(t, ["Runeclaw Bear"], [("Hill Giant", "Runeclaw Bear")])
    assert t.drawn() == 0


def test_power_equal_to_toughness() -> None:
    name = new(
        "Test Matrix",
        "Whenever a creature you control with power equal to its toughness enters, draw a card.",
        "Artifact",
    )
    t = Table([name], ["Runeclaw Bear", "Goblin Piker"])
    t.cast("Goblin Piker")
    assert t.drawn() == 0
    t.cast("Runeclaw Bear")
    assert t.drawn() == 1


def test_a_weaker_one() -> None:
    """Whichever of them blocks. [CR 509.3a, 509.3d]"""
    name = new(
        "Test Quarter",
        "Whenever a creature becomes blocked by a creature with lesser power, destroy the blocking "
        "creature.\nWhenever a creature blocks a creature with lesser power, destroy the attacking "
        "creature.",
        "Enchantment",
    )
    t = Table([name, "Hill Giant"], theirs=["Runeclaw Bear"])
    fight(t, ["Hill Giant"], [("Runeclaw Bear", "Hill Giant")])
    assert t.names(player=1) == [] and t.the("Hill Giant").damage == 0
    t = Table([name, "Runeclaw Bear"], theirs=["Hill Giant"])
    fight(t, ["Runeclaw Bear"], [("Hill Giant", "Runeclaw Bear")])
    assert t.names() == [name] and t.the("Hill Giant").damage == 0
    t = Table([name, "Runeclaw Bear"], theirs=["Goblin Piker"])
    fight(t, ["Runeclaw Bear"], [("Goblin Piker", "Runeclaw Bear")])
    assert t.names() == [name]  # They have the same power, and kill each other.


def test_all_of_them_attack() -> None:
    name = new(
        "Test Mob",
        "Whenever all non-Wall creatures you control attack, you gain 1 life.",
        "Enchantment",
    )
    t = Table([name, "Runeclaw Bear", "Goblin Piker", "Wall of Stone"])
    t.attack("Runeclaw Bear")
    assert t.life()[0] == 20
    t = Table([name, "Runeclaw Bear", "Goblin Piker", "Wall of Stone"])
    t.attack("Runeclaw Bear", "Goblin Piker")
    assert t.life()[0] == 21


def test_damage_to_its_owner() -> None:
    name = new(
        "Test Prince",
        "Whenever a creature deals combat damage to its owner, draw a card.",
        "Enchantment",
    )
    new("Test Grasp", "Gain control of target creature.", "Sorcery")
    t = Table([name, "Runeclaw Bear"])
    t.attack("Runeclaw Bear")
    assert t.drawn() == 0
    new("Test Haste", "Creatures you control have haste.", "Enchantment")
    t = Table([name, "Test Haste"], ["Test Grasp"], ["Runeclaw Bear"])
    t.cast("Test Grasp", "Runeclaw Bear")
    t.attack("Runeclaw Bear")
    assert t.drawn() == 1


class Naming(Table):
    """Its first pick is a name, when one is asked for."""

    def answer(self, picks: list[Any], yes: bool = True, kicked: bool = False) -> None:
        d = self.game.decision
        assert d
        k = d.kind
        if isinstance(k, T.ChooseName):
            self.game.submit(T.Choose(k.names.index(picks.pop(0))))
        else:
            super().answer(picks, yes, kicked)


def test_a_spell_with_the_chosen_name() -> None:
    name = new(
        "Test Silencer",
        "As this creature enters, choose a nonland card name.\nWhenever you cast a spell with the chosen "
        "name, you gain 1 life.",
    )
    t = Naming(hand=[name, "Runeclaw Bear", "Goblin Piker"])
    t.cast(name, "Goblin Piker")
    t.cast("Runeclaw Bear")
    assert t.life()[0] == 20
    t.cast("Goblin Piker")
    assert t.life()[0] == 21


# [CR 601.2h]
@pytest.mark.parametrize(("cost", "drawn"), [("{R}{R}{R}", 1), ("{W}{U}{B}", 0)])
def test_three_mana_of_one_color(cost: str, drawn: int) -> None:
    name = new(
        f"Test Servant {drawn}",
        "Adamant — When this creature enters, if at least three mana of the same color was spent to "
        "cast it, draw a card.",
        mana_cost=cost,
    )
    t = Table(hand=[name])
    t.cast(name)
    assert t.names() == [name] and t.drawn() == drawn


def test_put_into_a_hand_from_a_graveyard() -> None:
    """[CR 603.6]"""
    name = new(
        "Test Brownscale",
        "When this card is put into your hand from your graveyard, you gain 2 life.",
    )
    new("Test Recall", "Return target card from your graveyard to your hand.", "Sorcery")
    t = Table(hand=["Test Recall", "Test Recall"], graveyard=[name, "Goblin Piker"])
    t.cast("Test Recall", "Goblin Piker")
    assert t.life()[0] == 20
    t.cast("Test Recall", name)
    assert t.life()[0] == 22


def test_each_for_another_thing() -> None:
    name = new(
        "Test Tek",
        "This creature gets +0/+2 as long as you control an artifact, has flying as long as you control "
        "an enchantment, and has trample as long as you control a planeswalker.",
    )
    new("Test Stone", "", "Artifact")
    new("Test Oath", "", "Enchantment")
    for others, size, words in (
        ([], (2, 2), set()),
        (["Test Stone"], (2, 4), set()),
        (["Test Oath"], (2, 2), {"Flying"}),
        (["Test Stone", "Test Oath"], (2, 4), {"Flying"}),
    ):  # fmt: skip
        t = Table([name, *others])
        assert t.size(name) == size and set(map(str, t.keywords(name))) == words


def test_the_most_common_color() -> None:
    name = new(
        "Test Djinn",
        "This creature gets -2/-2 as long as red is the most common color among all permanents or is "
        "tied for most common.",
        power="5", toughness="5", mana_cost="{3}{R}",
    )  # fmt: skip
    assert t_size([name], name) == (3, 3)
    assert t_size([name, "Runeclaw Bear"], name) == (3, 3)
    assert t_size([name, "Runeclaw Bear", "Grizzly Bears"], name) == (5, 5)


def t_size(there: list[str], name: str) -> tuple[int, int]:
    return Table(there).size(name)


def test_a_poisoned_player() -> None:
    name = new("Test Throat", "This creature can't attack unless defending player is poisoned.")
    new("Test Venom", "Target player gets a poison counter.", "Sorcery")
    assert not can_attack(Table([name]), name)
    t = Table([name], ["Test Venom"])
    t.cast("Test Venom", OPPONENT)
    assert can_attack(t, name)


def test_those_that_fought_it() -> None:
    """At the end of this combat, whichever of them blocked. [CR 511.2]"""
    new(
        "Test Gaze",
        "Choose target creature. At this turn's next end of combat, destroy all creatures that blocked "
        "or were blocked by it this turn.",
        "Sorcery",
    )
    t = Table(["Hill Giant"], ["Test Gaze"], ["Wall of Stone", "Goblin Piker"])
    t.cast("Test Gaze", "Hill Giant")
    fight(t, ["Hill Giant"], [("Wall of Stone", "Hill Giant")])
    assert t.names(player=1) == ["Goblin Piker"] and t.names() == ["Hill Giant"]


def test_exerting() -> None:
    """Whichever creature it is. [CR 701.43a]"""
    name = new("Test Survivors", "Whenever you exert a creature, you gain 1 life.", "Enchantment")
    runner = new("Test Runner", "You may exert this creature as it attacks.")
    t = Table([name, runner, "Runeclaw Bear"])
    t.attack("Runeclaw Bear")
    assert t.life()[0] == 20
    t = Table([name, runner])
    t.attack(runner)
    assert t.life()[0] == 21


def test_four_permanent_types() -> None:
    name = new(
        "Test Door",
        "{T}: Draw a card. Activate only if there are four or more permanent types among cards in your "
        "graveyard.",
        "Artifact",
    )
    three = ["Runeclaw Bear", "Plains", "Test Tomb", "Shock"]
    new("Test Tomb", "", "Artifact")
    new("Test Shrine", "", "Enchantment")
    assert not Table([name], graveyard=three).options(T.Activate, name)
    assert Table([name], graveyard=[*three, "Test Shrine"]).options(T.Activate, name)


def test_from_your_graveyard() -> None:
    name = new(
        "Test Vessel",
        "When this creature enters, if it entered from your graveyard or you cast it from your "
        "graveyard, you gain 1 life.",
    )
    new(
        "Test Raise",
        "Return target creature card from your graveyard to the battlefield.",
        "Sorcery",
    )
    t = Table(hand=[name])
    t.cast(name)
    assert t.life()[0] == 20
    t = Table(hand=["Test Raise"], graveyard=[name])
    t.cast("Test Raise", name)
    assert t.life()[0] == 21


def test_first_strike_against_goblins() -> None:
    """[CR 702.7b]"""
    name = new(
        "Test Dagger",
        "This creature has first strike as long as it's blocking or blocked by a Goblin or Elf.",
    )
    t = Table([name], theirs=["Goblin Piker"])
    fight(t, [name], [("Goblin Piker", name)])
    assert t.names() == [name] and t.names(player=1) == []
    t = Table([name], theirs=["Runeclaw Bear"])
    fight(t, [name], [("Runeclaw Bear", name)])
    assert t.names() == [] == t.names(player=1)


# ---- Whole cards ----


def test_an_ore_that_runs_out() -> None:
    """The land is gone by then, but whose it was is known. [CR 608.2h]"""
    name = new(
        "Test Mine",
        "Enchant land\nThis Aura enters with two ore counters on it.\nAt the beginning of your upkeep and "
        "whenever enchanted land becomes tapped, remove an ore counter from this Aura.\nWhen the last "
        "ore counter is removed from this Aura, destroy enchanted land and this Aura deals 2 damage to "
        "that land's controller.",
        "Enchantment — Aura",
        mana_cost="{0}",
    )
    new("Test Tower", "", "Land")
    new("Test Twist", "Tap target land.", "Sorcery")
    new("Test Unwind", "Untap target land.", "Sorcery")
    t = Table(hand=[name, "Test Twist", "Test Unwind", "Test Twist"], theirs=["Test Tower"])
    t.cast(name, "Test Tower")
    t.cast("Test Twist", "Test Tower")
    assert t.names(player=1) == ["Test Tower"]
    t.cast("Test Unwind", "Test Tower")
    t.cast("Test Twist", "Test Tower")
    assert t.names(player=1) == [] == t.names()
    assert t.life() == (20, 18)


def test_a_source_that_is_no_creature() -> None:
    name = new(
        "Test Tamanoa",
        "Whenever a noncreature source you control deals damage, you gain that much life.",
    )
    t = Table([name, "Runeclaw Bear"], ["Shock"])
    t.cast("Shock", OPPONENT)
    assert t.life() == (22, 18)
    t.attack("Runeclaw Bear")
    assert t.life() == (22, 16)


def test_in_the_graveyard_or_on_the_battlefield() -> None:
    name = new(
        "Test Angel",
        "At the beginning of your upkeep, if this creature is in your graveyard or on the battlefield, "
        "you gain 1 life.",
    )
    for where, life in ({"mine": [name]}, 21), ({"graveyard": [name]}, 21), ({"hand": [name]}, 20):
        t = Table(active=1, step="End", **where)
        t.to("Draw")
        assert t.life()[0] == life


def test_both_do_all_of_it() -> None:
    name = new(
        "Test Bargain", "You and target opponent each draw a card and lose 1 life.", "Sorcery"
    )
    t = Table(hand=[name])
    t.cast(name, OPPONENT)
    assert t.life() == (19, 19) and t.drawn(0) == t.drawn(1) == 1


def test_counted_together() -> None:
    """One ability, whichever of the two happens."""
    both = "Whenever an enchantment you control enters and whenever this creature attacks, "
    for effect in (
        "draw a card. This ability triggers only once each turn.",
        "draw a card if this is the first time this ability has resolved this turn.",
    ):
        assert "when: AnyOf([" in PARSER.card(card(both + effect))


def test_only_the_last_is_said_to_need_it() -> None:
    made = PARSER.card(
        card(
            "Enchant creature\nEnchanted creature gets +2/+2 and can't be blocked unless you control "
            "a Goblin.",
            "Enchantment — Aura",
        )
    )
    assert "Boost(power: N(2), toughness: N(2))])" in made and made.count("only_if") == 1
