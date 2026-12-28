"""What triggers on what the same spell or ability has just done. [CR 603.12]"""

import pytest
from test_keywords_given import meaning, new
from test_library import OPPONENT, Table

from mtg_cards import Refused
from mtg_sim import types as T

BEAR, GIANT, PIKER, ELVES = "Runeclaw Bear", "Hill Giant", "Goblin Piker", "Llanowar Elves"
BEAR_CARD = "Creature — Bear"


@pytest.fixture(autouse=True)
def spells() -> None:
    new("Reflex Doom", "Destroy target creature.", "Instant")
    new("Reflex Relic", "{T}: Add {C}.", "Artifact", mana_cost="{3}")
    new("Reflex Trinket", "{T}: Add {C}.", "Artifact", mana_cost="{1}")
    new("Reflex Grave", "Return target creature card from your graveyard to the battlefield.", "Sorcery")  # fmt: skip


def test_counters_were_put() -> None:
    name = new(
        "Reflex Hulk",
        "{T}: Put a +1/+1 counter on ~. When you do, ~ deals damage equal to the number of +1/+1 counters on it to "
        "any target.",
    )
    t = Table([name])
    t.activate(name, OPPONENT)
    assert t.size(name) == (3, 3) and t.life() == (20, 19)


def test_excess_damage_this_way() -> None:
    """[CR 120.10] As much as it is more than lethal."""
    name = new(
        "Reflex Inferno",
        "~ deals 5 damage to target creature or planeswalker. When it deals excess damage this way, destroy target "
        "artifact or enchantment an opponent controls with mana value less than or equal to that amount of excess "
        "damage.",
        "Instant",
    )
    both = ["Reflex Relic", "Reflex Trinket"]
    t = Table([], [name], [BEAR, *both])  # Three more than lethal.
    t.cast(name, BEAR, "Reflex Relic")
    assert t.names(player=1) == ["Reflex Trinket"]
    t = Table([], [name], [GIANT, *both])  # Only two more, so the other one it has to be.
    t.cast(name, GIANT)
    assert t.names(player=1) == ["Reflex Relic"]


def test_excess_in_a_fight() -> None:
    """Only what this fight deals counts, not what was dealt before."""
    name = new(
        "Reflex Rampage",
        "Target creature you control gets +1/+0 until end of turn. It fights target creature an opponent controls. "
        "When excess damage is dealt to the creature an opponent controls this way, destroy up to one target "
        "noncreature artifact with mana value 3 or less.",
        "Sorcery",
    )
    t = Table([BEAR], [name], [ELVES, "Reflex Relic"])
    t.cast(name, BEAR, ELVES, "Reflex Relic")
    assert t.names(player=1) == []
    t = Table([BEAR], [name], [GIANT, "Reflex Relic"])  # Three to a 3/3: not more than lethal.
    t.cast(name, BEAR, GIANT)
    assert t.names(player=1) == ["Reflex Relic"]


def test_sacrificed_and_thrown() -> None:
    name = new(
        "Reflex Friends",
        "{T}: Sacrifice a creature. When you do, ~ deals X damage to any target, where X is that creature's power. "
        "If the sacrificed creature was a Goblin, draw X cards.",
        "Artifact",
    )
    for victim, life, cards in ((PIKER, 18, 2), (GIANT, 17, 0)):
        t = Table([name, victim])
        t.activate(name, OPPONENT)
        assert t.life() == (20, life) and t.drawn() == cards
    t = Table([name])
    t.activate(name)
    assert t.life() == (20, 20)


def test_discarded_as_many_as_targets() -> None:
    name = new(
        "Reflex Miasma",
        "When this creature enters, you may discard any number of cards. When you do, up to that many target "
        "creatures each get -2/-2 until end of turn.",
    )
    t = Table([], [name, "Island", "Swamp"], [BEAR, ELVES, GIANT])
    t.cast(name, "Island", "Swamp", BEAR, ELVES)
    assert t.names(player=1) == [GIANT]
    t = Table([], [name, "Island"], [BEAR])
    t.cast(name)
    assert t.names(player=1) == [BEAR]


def test_not_with_this_ability() -> None:
    """[CR 603.4] What it puts there itself doesn't make it trigger."""
    name = new(
        "Reflex Kodama",
        "Whenever another permanent you control enters, if it wasn't put onto the battlefield with this ability, you "
        "may put a permanent card with equal or lesser mana value from your hand onto the battlefield.",
    )
    t = Table([name], [GIANT, BEAR, ELVES])
    t.cast(GIANT, BEAR)
    assert t.names() == [GIANT, name, BEAR] and t.names("hand") == [ELVES]
    t.cast(ELVES)  # It has triggered again, with nothing to put there.
    assert t.names("hand") == []


def test_for_nothing() -> None:
    name = new(
        "Reflex Ninja",
        "Whenever ~ and/or one or more other nontoken creatures you control enter, if none of them were cast or no "
        "mana was spent to cast them, draw a card.",
    )
    t = Table([name], [BEAR, "Reflex Grave"], graveyard=[GIANT])
    t.cast(BEAR)
    assert t.drawn() == 0
    t.cast("Reflex Grave", GIANT)
    assert t.drawn() == 1


def test_copied_from_the_graveyard() -> None:
    name = new(
        "Reflex Diviner",
        "Whenever one or more other creatures you control enter, if they entered or were cast from a graveyard, "
        "create a token that's a copy of one of them. This ability triggers only once each turn.",
    )
    t = Table([name], [BEAR, "Reflex Grave"], graveyard=[GIANT])
    t.cast(BEAR)
    assert t.names().count(BEAR) == 1
    t.cast("Reflex Grave", GIANT)
    assert t.names().count(GIANT) == 2


def test_dealt_damage_by_a_goblin() -> None:
    """[CR 608.2i, 603.10a]"""
    name = new(
        "Reflex Shelob",
        "Whenever another creature dealt damage this turn by a Goblin you controlled dies, draw a card.",
    )
    new("Reflex Brawl", "Target creature you control fights target creature you don't control.", "Sorcery")  # fmt: skip
    for mine, cards in ((PIKER, 1), (ELVES, 0)):
        t = Table([name, mine], ["Reflex Brawl", "Reflex Doom"], [GIANT])
        t.cast("Reflex Brawl", mine, GIANT)
        assert t.drawn() == 0
        t.cast("Reflex Doom", GIANT)
        assert t.drawn() == cards


def test_the_greatest_of_theirs() -> None:
    name = new(
        "Reflex Hunter",
        "Whenever a creature an opponent controls with the greatest power among creatures that player controls dies, "
        "draw a card.",
    )
    for victim, cards in ((GIANT, 1), (BEAR, 0)):
        t = Table([name], ["Reflex Doom"], [BEAR, GIANT])
        t.cast("Reflex Doom", victim)
        assert t.drawn() == cards


def test_attacked_with_so_many() -> None:
    name = new(
        "Reflex Navigator",
        "As long as you attacked with two or more Goblins this turn, ~ gets +1/+0.",
    )
    new("Reflex Goblin", "Haste", "Creature — Goblin")
    t = Table([name, PIKER, "Reflex Goblin"])
    t.attack(PIKER, "Reflex Goblin")
    assert t.size(name) == (3, 2)
    t = Table([name, PIKER, BEAR])
    t.attack(PIKER, BEAR)
    assert t.size(name) == (2, 2)


def test_a_prime_number() -> None:
    name = new(
        "Reflex Scholar",
        "At the beginning of your end step, if a land entered the battlefield under your control this turn and you "
        "control a prime number of lands, draw a card.",
    )
    t = Table([name], ["Island"])  # 26 of them are no such number.
    t.land("Island")
    t.to("End")
    assert t.drawn() == 0
    many = Table([name, *["Island"] * 3], ["Island"])
    many.land("Island")
    many.to("End")
    assert many.drawn() == 1
    none = Table([name, *["Island"] * 4])
    none.to("End")
    assert none.drawn() == 0


def test_a_lesser_one() -> None:
    name = new(
        "Reflex Rebirth",
        "Choose target creature. When that creature dies this turn, return a creature card from its owner's "
        "graveyard to the battlefield under the control of that creature's owner.",
        "Instant",
    )
    t = Table([], [name, "Reflex Doom"], [GIANT])
    t.cast(name, GIANT)
    t.cast("Reflex Doom", GIANT)
    assert t.names(player=1) == [GIANT]


def test_dies_under_your_control() -> None:
    name = new(
        "Reflex Measures",
        "Target creature gets +1/-1 until end of turn. When it dies under your control this turn, draw two cards.",
        "Instant",
    )
    for mine, theirs, cards in (([BEAR], [], 2), ([], [BEAR], 0)):
        t = Table(mine, [name, "Reflex Doom"], theirs)
        t.cast(name, BEAR)
        t.cast("Reflex Doom", BEAR)
        assert t.drawn() == cards


def test_sacrificed_when_it_has_left() -> None:
    name = new(
        "Reflex Guard",
        "{T}: Target creature gets +1/+1 until end of turn. When that creature leaves the battlefield this turn, "
        "sacrifice this creature.",
    )
    t = Table([name, BEAR, GIANT], ["Reflex Doom", "Reflex Doom"])
    t.activate(name, BEAR)
    t.cast("Reflex Doom", GIANT)
    assert name in t.names()
    t.cast("Reflex Doom", BEAR)
    assert t.names() == []


def test_a_fight_and_a_reward() -> None:
    name = new(
        "Reflex Feed",
        "Choose target creature an opponent controls. When that creature dies this turn, you gain 3 life. Target "
        "creature you control fights that creature.",
        "Sorcery",
    )
    t = Table([GIANT], [name], [BEAR])
    t.cast(name, BEAR, GIANT)
    assert t.life() == (23, 20) and t.names(player=1) == []
    t = Table([ELVES], [name], [GIANT])
    t.cast(name, GIANT, ELVES)
    assert t.life() == (20, 20) and t.names() == []


def test_exiled_this_way() -> None:
    name = new(
        "Reflex Cauldron",
        "{T}: Exile target card from a graveyard. When a creature card is exiled this way, put a +1/+1 counter on "
        "target creature you control.",
        "Artifact",
    )
    for card, power in ((GIANT, 3), ("Island", 2)):
        t = Table([name, BEAR], graveyard=[card])
        t.activate(name, card)
        assert t.size(BEAR)[0] == power and t.names("graveyard") == []


def test_revealed_this_way() -> None:
    name = new(
        "Reflex Blast",
        "Reveal cards from the top of your library until you reveal a nonland card. Put the revealed cards on the "
        "bottom of your library in a random order. When you reveal a nonland card this way, ~ deals damage equal to "
        "that card's mana value to any target.",
        "Instant",
    )
    t = Table([], [name], library={GIANT: 3})
    t.cast(name, OPPONENT)
    assert t.life() == (20, 16)
    t = Table([], [name], library={"Island": 3})
    t.cast(name)
    assert t.life() == (20, 20)


def test_put_there_this_way() -> None:
    name = new(
        "Reflex Invocation",
        "Look at the top seven cards of your library. You may put a creature card from among them onto the "
        "battlefield. Put the rest on the bottom of your library in a random order. When a creature is put onto the "
        "battlefield this way, it deals damage equal to its power to target creature an opponent controls.",
        "Sorcery",
    )
    t = Table([], [name], [BEAR], library={GIANT: 8})
    t.cast(name, GIANT, BEAR)
    assert t.names() == [GIANT] and t.names(player=1) == []


def test_given_away() -> None:
    name = new(
        "Reflex Robot",
        "{T}: Target opponent gains control of ~. When they do, you draw two cards and put a quest counter on ~.",
    )
    t = Table([name])
    t.activate(name)
    assert t.names(player=1) == [name] and t.drawn() == 2


def test_power_that_becomes_so_much() -> None:
    name = new(
        "Reflex Dragon",
        "{R}: ~ gets +1/+0 until end of turn. When its power becomes 4 this way, it deals 4 damage to any target.",
    )
    t = Table([name])
    t.activate(name)
    assert t.life() == (20, 20)
    t.activate(name, OPPONENT)
    assert t.life() == (20, 16)
    t.activate(name)
    assert t.life() == (20, 16)


def test_for_the_second_time() -> None:
    """[CR 603.7h]"""
    name = new(
        "Reflex Avenger",
        "Whenever another creature dies, put a +1/+1 counter on ~. When this ability resolves for the second time "
        "this turn, ~ fights up to one target creature you don't control.",
    )
    t = Table([name, ELVES], ["Reflex Doom", "Reflex Doom"], [PIKER, BEAR])
    t.cast("Reflex Doom", ELVES)
    assert t.names(player=1) == [PIKER, BEAR]
    t.cast("Reflex Doom", PIKER, BEAR)
    assert t.names(player=1) == []


def test_copied_once_or_twice() -> None:
    """[CR 707.10]"""
    name = new(
        "Reflex Fable",
        "When you cast this spell from your hand, copy it if you control an artifact, then copy it if you control an "
        "enchantment. You may choose new targets for the copies.\nYou gain 3 life.",
        "Sorcery",
    )
    for mine, life in (([], 23), (["Reflex Relic"], 26)):
        t = Table(mine, [name])
        t.cast(name)
        assert t.life()[0] == life


def test_the_next_of_three_kinds() -> None:
    name = new(
        "Reflex Reverberation",
        "When you next cast an instant spell, cast a sorcery spell, or activate a loyalty ability this turn, copy "
        "that spell or ability twice. You may choose new targets for the copies.",
        "Instant",
    )
    new("Reflex Walker", "+1: You gain 1 life.\n−1: Draw a card.", "Legendary Planeswalker", loyalty="3")  # fmt: skip
    new("Reflex Balm", "You gain 2 life.", "Sorcery")
    t = Table(["Reflex Walker"], [name, "Reflex Balm"])
    t.cast(name)
    t.activate("Reflex Walker")
    assert t.life()[0] == 23
    t.cast("Reflex Balm")  # Only the next one.
    assert t.life()[0] == 25
    t = Table([], [name, "Reflex Balm"])
    t.cast(name)
    t.cast("Reflex Balm")
    assert t.life()[0] == 26


def test_one_counter_from_another() -> None:
    name = new("Reflex Slith", "{T}: You may remove a counter from another target permanent or opponent.")  # fmt: skip
    counted = new("Reflex Counted", "This creature enters with two +1/+1 counters on it.")
    t = Table([name], [counted])
    t.cast(counted)
    t.activate(name, counted)
    assert t.size(counted) == (3, 3)


def test_lesser_than_the_spell() -> None:
    name = new(
        "Reflex Codex",
        "{T}: When you next cast a spell this turn, exile cards from the top of your library until you exile an "
        "instant or sorcery card with lesser mana value. Until end of turn, you may cast that card without paying "
        "its mana cost. Put each other card exiled this way on the bottom of your library in a random order.",
        "Artifact",
    )
    new("Reflex Cheap", "You gain 5 life.", "Sorcery", mana_cost="{1}")
    t = Table([name], [GIANT], library={"Reflex Cheap": 1, "Island": 10})
    t.activate(name)
    t.cast(GIANT)
    assert t.names("exile") == ["Reflex Cheap"]
    d = t.game.decision
    assert d and isinstance(d.kind, T.ChooseOne)
    [free] = [i for i, o in enumerate(d.kind.options) if isinstance(o, T.Cast)]
    t.game.submit(T.Choose(free))
    t.settle()
    assert t.life()[0] == 25


def test_it_goes_down_with_the_barge() -> None:
    name = new(
        "Reflex Barge",
        "{3}: Target creature gains flying until end of turn. When this artifact leaves the battlefield this turn, "
        "destroy that creature. A creature destroyed this way can't be regenerated.",
        "Artifact",
    )
    new("Reflex Smash", "Destroy target artifact.", "Instant")
    t = Table([name], ["Reflex Smash"], [BEAR, GIANT])
    t.activate(name, BEAR)
    t.cast("Reflex Smash", name)
    assert t.names(player=1) == [GIANT]


@pytest.mark.parametrize(
    "text",
    [
        "{T}: Destroy target creature with lesser mana value.",
        "{T}: If they entered or were cast from a graveyard, draw a card.",
    ],
)
def test_what_is_refused(text: str) -> None:
    with pytest.raises(Refused):
        meaning(text, BEAR_CARD)


def test_regenerated_this_way() -> None:
    """[CR 701.19a] The counter only once the shield has been used."""
    name = new(
        "Reflex Golem",
        "{1}: Regenerate this creature. When it regenerates this way, put a -1/-1 counter on it.",
        toughness="4",
        power="4",
    )
    new("Reflex End", "Destroy target creature. It can't be regenerated.", "Instant")
    t = Table([name], ["Reflex Doom", "Reflex End"])
    t.activate(name)
    assert t.size(name) == (4, 4)
    t.cast("Reflex Doom", name)
    assert t.size(name) == (3, 3) and t.the(name).tapped
    t.activate(name)
    t.cast("Reflex End", name)
    assert t.names() == []


def test_played_this_way() -> None:
    name = new(
        "Reflex Mountain",
        "{2}{R}: Exile the top card of your library. You may play that card this turn. When you play a card this "
        "way, ~ deals 2 damage to each player.",
        "Enchantment",
    )
    new("Reflex Cheap", "You gain 5 life.", "Sorcery", mana_cost="{1}")
    for top, life in (("Reflex Cheap", (23, 18)), ("Island", (18, 18))):
        t = Table([name], [BEAR], library={top: 2})
        t.activate(name)
        t.cast(BEAR)
        assert t.life() == (20, 20)
        d = t.game.decision
        assert d and isinstance(d.kind, T.ChooseOne)
        [play] = [i for i, o in enumerate(d.kind.options) if isinstance(o, (T.Cast, T.PlayLand))]
        t.game.submit(T.Choose(play))
        t.settle()
        assert t.life() == life


def test_only_from_the_graveyard_that_it_was_in() -> None:
    """[CR 400.7]"""
    name = new(
        "Waiting Amalgam",
        "Whenever a creature enters, if it entered from your graveyard or you cast it from your graveyard, return this "
        "card from your graveyard to the battlefield tapped at the beginning of the next end step.",
        BEAR_CARD,
    )
    back = new(
        "Waiting Return",
        "Return target creature card from your graveyard to the battlefield.",
        "Instant",
    )
    out = new("Waiting Exile", "Exile target card from a graveyard.", "Instant")
    t = Table([], [back, out], graveyard=[name, BEAR])
    t.cast(back, BEAR)
    t.to("End")
    assert sorted(t.names()) == sorted([name, BEAR])
    t = Table([], [back, out], graveyard=[name, BEAR])
    t.cast(back, BEAR)
    t.cast(out, name)
    t.to("End")
    assert t.names() == [BEAR] and t.names("exile") == [name]
