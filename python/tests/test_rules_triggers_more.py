"""Rarer events and conditions, copies made as a spell is cast, and what waits for something to end."""

import pytest
from test_keywords_given import card, meaning, new
from test_library import OPPONENT, Table
from test_rules_triggers import fight

from mtg_cards import Parser, Refused
from mtg_sim import types as T

PARSER = Parser(
    ["Bear", "Elf", "Goblin", "Human", "Island", "Soldier", "Knight", "Wall", "Warrior"]
)
WALKERS = "[Type(Planeswalker), ControlledBy(You)]"


@pytest.mark.parametrize(
    ("event", "expected"),
    [
        ("When you play another land", "when: PlaysLand(who: You, what: [Other]), body"),
        (
            "Whenever you sacrifice a Blood token",
            'Sacrifices(who: You, what: [Subtype("Blood"), Token])',
        ),
        ("Whenever damage that would be dealt to you is prevented", "Prevented(to: [Among(You)])"),
        (
            "Whenever an opponent attacks one or more planeswalkers you control",
            f"AttacksWith(who: Opponents, what: [AttackingWhom(All({WALKERS}))])",
        ),
        (
            "Whenever an opponent attacks a planeswalker you control",
            f"AttacksWith(who: Opponents, whom: {WALKERS})",
        ),
        (
            "Whenever combat damage is dealt to you",
            "Damage(source: [], to: [Among(You)], combat_only: true), together: true",
        ),
        ("At the beginning of the monarch's end step", "whose: All([Player, Holds(Monarch)])"),
    ],
)
def test_events(event: str, expected: str) -> None:
    text = f"{event}, you gain 1 life."
    assert expected in PARSER.card(card(text))
    meaning(text)  # The engine can read it.


@pytest.mark.parametrize(
    "text",
    [
        # Either of them could be "that creature".
        "Whenever a creature you control deals damage to a creature, destroy that creature.",
        # Which of the two events was it?
        "When you cast this spell and whenever this creature attacks, untap that creature.",
        "When this creature leaves the battlefield, draw a card. When it's untapped, it dies.",
        # It would be a target of a later ability.
        "{T}: Create a Treasure token. When this creature leaves the battlefield, destroy target creature.",
    ],
)
def test_what_is_refused(text: str) -> None:
    with pytest.raises(Refused):
        PARSER.card(card(text))


def can_attack(t: Table, name: str) -> bool:
    """Whether it could in this turn's combat."""
    one = t.the(name).id
    while (d := t.game.decision) and t.game.observe(0).step != "PostcombatMain":
        if d.reason == "Attackers":
            assert isinstance(d.kind, T.DeclareAttackers)
            return one in d.kind.options
        t.game.submit(T.Choose(0))
    return False


# ---- Events ----


def test_two_events_with_one_effect() -> None:
    name = new(
        "Test Vanguard",
        "When you cast this spell and whenever this creature attacks, you gain 1 life.",
    )
    t = Table(hand=[name])
    t.cast(name)
    assert t.life() == (21, 20)
    t = Table([name])
    t.attack(name)
    assert t.life() == (21, 18)


def test_that_many_attack() -> None:
    name = new(
        "Test Warlord", "Whenever one or more creatures you control attack, you gain that much life.",
        "Enchantment",
    )  # fmt: skip
    t = Table([name, "Runeclaw Bear", "Goblin Piker"])
    t.attack("Runeclaw Bear", "Goblin Piker")
    assert t.life()[0] == 22


def test_that_many_are_discarded() -> None:
    name = new(
        "Test Shark",
        "Whenever you discard one or more cards, put that many +1/+1 counters on this creature.",
    )
    new("Test Loss", "Discard two cards.", "Sorcery")
    t = Table([name], ["Test Loss", "Goblin Piker", "Runeclaw Bear"])
    t.cast("Test Loss")
    assert t.size(name) == (4, 4)


def test_played_from_exile() -> None:
    """Also a land; and not what is played from the hand."""
    name = new("Test Prosper", "Whenever you play a card from exile, you gain 1 life.")
    new(
        "Test Impulse",
        "Exile the top card of your library. You may play that card this turn.",
        "Sorcery",
    )
    for top, life in (("Island", 21), ("Runeclaw Bear", 21)):
        t = Table([name], ["Test Impulse", "Goblin Piker"], library={top: 30})
        t.cast("Goblin Piker")
        assert t.life()[0] == 20
        t.cast("Test Impulse")
        d = t.game.decision
        assert d and isinstance(d.kind, T.ChooseOne)
        [exiled] = t.cards("exile")
        kind = T.PlayLand if top == "Island" else T.Cast
        [i] = [i for i, o in enumerate(d.kind.options)
               if isinstance(o, kind) and getattr(o, "card", None) == exiled.id]  # fmt: skip
        t.game.submit(T.Choose(i))
        t.settle()
        assert t.life()[0] == life
    t = Table([name], ["Island"])
    t.land("Island")
    assert t.life()[0] == 20


def test_what_wasnt_cast() -> None:
    name = new(
        "Test Vanisher",
        "Whenever another nontoken creature you control enters, if it wasn't cast, you gain 1 life.",
    )
    new(
        "Test Rise",
        "Return target creature card from your graveyard to the battlefield.",
        "Sorcery",
    )
    t = Table([name], ["Test Rise", "Goblin Piker"], graveyard=["Runeclaw Bear"])
    t.cast("Goblin Piker")
    assert t.life()[0] == 20
    t.cast("Test Rise", "Runeclaw Bear")
    assert t.life()[0] == 21


def test_a_name_that_is_new() -> None:
    name = new(
        "Test Project",
        "Whenever a nontoken creature you control enters, if it doesn't have the same name as another "
        "creature you control or a creature card in your graveyard, draw a card.",
        "Enchantment",
    )
    t = Table(
        [name], ["Runeclaw Bear", "Runeclaw Bear", "Goblin Piker"], graveyard=["Goblin Piker"]
    )
    t.cast("Goblin Piker")
    assert t.drawn() == 0
    t.cast("Runeclaw Bear")
    assert t.drawn() == 1
    t.cast("Runeclaw Bear")
    assert t.drawn() == 1


def test_another_land() -> None:
    name = new("Test Traitors", "When you play another land, sacrifice this land.", "Land")
    t = Table(hand=[name])
    t.land(name)
    assert t.names() == [name]
    t = Table([name], ["Island"])
    t.land("Island")
    assert t.names() == []


# ---- Which one it is ----


def test_the_other_creature() -> None:
    name = new(
        "Test Poison",
        "Enchant creature\nWhenever enchanted creature blocks or becomes blocked by a creature, "
        "destroy the other creature at end of combat.",
        "Enchantment — Aura",
    )
    t = Table(["Runeclaw Bear"], [name], ["Hill Giant", "Goblin Piker"])
    t.cast(name, "Runeclaw Bear")
    fight(t, ["Runeclaw Bear"], [("Hill Giant", "Runeclaw Bear")])
    assert t.names(player=1) == ["Goblin Piker"]


# ---- Until something ends ----


# [CR 603.7c]
def test_back_as_this_leaves() -> None:
    name = new(
        "Test Gate",
        "Whenever another creature enters, exile that creature. Return that card to the battlefield "
        "under its owner's control when this creature leaves the battlefield.",
    )
    t = Table([name], ["Runeclaw Bear", "Unsummon"])
    t.cast("Runeclaw Bear")
    assert t.names() == [name] and t.names("exile") == ["Runeclaw Bear"]
    t.cast("Unsummon", name)
    assert t.names() == ["Runeclaw Bear"]


def test_what_is_given_back_is_tapped() -> None:
    new(
        "Test Command",
        "Untap target creature an opponent controls and gain control of it until end of turn. That "
        "creature gains haste until end of turn. When you lose control of the creature, tap it.",
        "Instant",
    )
    t = Table(hand=["Test Command"], theirs=["Hill Giant"])
    t.cast("Test Command", "Hill Giant")
    assert t.names() == ["Hill Giant"] and not t.the("Hill Giant").tapped
    t.to("Upkeep")
    assert t.names(player=1) == ["Hill Giant"]


# [CR 514.3a]
def test_until_the_next_cleanup_step() -> None:
    new(
        "Test Knights",
        "Create three 1/1 red Goblin creature tokens. Exile them at the beginning of the next "
        "cleanup step.",
        "Instant",
    )
    t = Table(hand=["Test Knights"])
    t.cast("Test Knights")
    t.to("End")
    assert len(t.names()) == 3
    t.to("Upkeep")
    assert t.names() == []


# ---- Copies as it is cast ----


# [CR 707.10]
def test_a_copy_for_each_other_one() -> None:
    name = new(
        "Test Show",
        "When you cast this spell, copy it for each other instant and sorcery spell you've cast this "
        "turn. You may choose new targets for the copies.\nTarget creature gets +1/+1 until end of "
        "turn.",
        "Instant",
    )
    t = Table(["Runeclaw Bear"], [name, name, "Lightning Bolt", "Goblin Piker"])
    t.cast("Goblin Piker")
    t.cast(name, "Runeclaw Bear")
    assert t.size("Runeclaw Bear") == (3, 3)
    t.cast("Lightning Bolt", OPPONENT)
    t.cast(name, "Runeclaw Bear", "Runeclaw Bear", "Runeclaw Bear")
    assert t.size("Runeclaw Bear") == (6, 6)


def test_a_copy_if_something_is_so() -> None:
    name = new(
        "Test Favor",
        "Infusion — When you cast this spell, copy it if you gained life this turn.\n~ deals 1 "
        "damage to each opponent.",
        "Sorcery",
    )
    t = Table(hand=[name, "Lightning Helix", name])
    t.cast(name)
    assert t.life() == (20, 19)
    t.cast("Lightning Helix", OPPONENT)
    t.cast(name)
    assert t.life() == (23, 14)


# ---- Conditions ----


def test_the_only_one_in_the_graveyard() -> None:
    name = new(
        "Test Spirit",
        "At the beginning of your upkeep, if this card is the only creature card in your graveyard, "
        "you may return this card to the battlefield.",
    )
    for others, there in (([], [name]), (["Runeclaw Bear"], [])):
        t = Table(graveyard=[name, *others], active=1)
        t.to("PostcombatMain")
        t.to("Upkeep")
        t.to("Draw")
        assert t.names() == there


def test_more_creatures_than_they_have() -> None:
    name = new(
        "Test Toady",
        "This creature can't attack unless you control more creatures than defending player.",
    )
    assert can_attack(Table([name]), name)
    assert not can_attack(Table([name], theirs=["Hill Giant"]), name)


def test_so_much_damage_this_turn() -> None:
    name = new(
        "Test Zubera", "When this creature dies, if 4 or more damage was dealt to it this turn, draw a card.",
        toughness="4",
    )  # fmt: skip
    t = Table([name], ["Lightning Bolt", "Lightning Bolt", "Doom Blade"])
    t.cast("Lightning Bolt", name)
    t.cast("Lightning Bolt", name)
    assert t.names() == [] and t.drawn() == 1
    t = Table([name], ["Lightning Bolt", "Doom Blade"])
    t.cast("Lightning Bolt", name)
    t.cast("Doom Blade", name)
    assert t.names() == [] and t.drawn() == 0
