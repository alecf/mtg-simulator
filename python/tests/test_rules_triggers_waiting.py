"""What is left for later, and what something is as it is put onto the battlefield. [CR 603.7, 611.2e]"""

import pytest
from test_keywords_given import meaning, new
from test_library import Table

from mtg_cards import Refused
from mtg_cards.rules.triggers_moved import renamed

BEAR, GIANT = "Runeclaw Bear", "Hill Giant"
BEAR_CARD = "Creature — Bear"


@pytest.fixture(autouse=True)
def spells() -> None:
    new("Waiting Doom", "Destroy target creature.", "Instant")
    new("Waiting Token Maker", "Create a 2/2 green Bear creature token.", "Instant")


def end_step(t: Table) -> None:
    t.to("End")


def test_put_there_as_something_more() -> None:
    """[CR 611.2e] It keeps what it was, and its colors."""
    name = new(
        "Waiting Riser",
        "Put target creature card from a graveyard onto the battlefield under your control. That creature is a black "
        "Goblin in addition to its other colors and types.",
        "Sorcery",
    )
    doom = new("Waiting Goblin Doom", "Destroy target Goblin.", "Instant")
    t = Table([], [name, doom], graveyard=[BEAR])
    t.cast(name, BEAR)
    assert t.names() == [BEAR]
    assert set(t.the(BEAR).colors) == {"Black", "Green"}
    t.cast(doom, BEAR)
    assert t.names() == []


def test_changed_only_while_it_is_there() -> None:
    assert 'being: [Subtypes(types: ["Bear"], keep: true)]' in meaning(
        "Return each creature card from your graveyard to the battlefield with a finality counter on it. Those creatures "
        "are Bears in addition to their other types.",
        "Sorcery",
    )
    with pytest.raises(Refused):
        meaning(
            "Return target creature card from your graveyard to the battlefield. It's a Bear in addition to its other "
            "types until end of turn.",
            "Sorcery",
        )


def test_dies_this_way() -> None:
    """[CR 700.4]"""
    name = new(
        "Waiting Purge",
        "Destroy target creature. If that creature dies this way, ~ deals damage equal to the creature's power to the "
        "creature's controller.",
        "Instant",
    )
    t = Table([], [name], [GIANT])
    t.cast(name, GIANT)
    assert t.life() == (20, 17) and t.names(player=1) == []
    rock = new("Waiting Rock", "Indestructible", BEAR_CARD, power="3", toughness="3")
    t = Table([], [name], [rock])
    t.cast(name, rock)
    assert t.life() == (20, 20) and t.names(player=1) == [rock]
    void = new("Waiting Void", "If a creature would die, exile it instead.", "Enchantment")
    t = Table([void], [name], [GIANT])
    t.cast(name, GIANT)
    assert t.life() == (20, 20) and t.names(player=1) == []


def test_a_token_as_big_as_what_died() -> None:
    name = new(
        "Waiting Blood Chief",
        "{T}: Destroy target creature. If that creature dies this way, create a black Goblin creature token. Its power "
        "is equal to that creature's power and its toughness is equal to that creature's toughness.",
        BEAR_CARD,
    )
    t = Table([name], [], [GIANT])
    t.activate(name, GIANT)
    [made] = [c for c in t.cards() if "Goblin" in c.subtypes]
    assert (made.power, made.toughness) == (3, 3)


def test_back_and_yours() -> None:
    text = (
        "{T}: Exile up to one other target nonland permanent. At the beginning of the next end step, return that card to "
        "the battlefield under its owner's control. If it entered under your control, put a +1/+1 counter on ~."
    )
    name = new("Waiting Shepherd", text, BEAR_CARD)
    t = Table([name, BEAR], [], [GIANT])
    t.activate(name, BEAR)
    assert t.names() == [name]
    end_step(t)
    assert sorted(t.names()) == sorted([name, BEAR]) and t.size(name) == (3, 3)
    t = Table([name], [], [GIANT])
    t.activate(name, GIANT)
    end_step(t)
    assert t.names(player=1) == [GIANT] and t.size(name) == (2, 2)


def test_back_unless_paid() -> None:
    name = new(
        "Waiting Death from Above",
        "{T}: Exile up to one other target creature. At the beginning of the next end step, you may pay {1}. If you "
        "don't, return that card to the battlefield under its owner's control.",
        BEAR_CARD,
    )
    for paid in (False, True):
        t = Table([name], [], [GIANT])
        t.activate(name, GIANT)
        assert t.names(player=1) == []
        t.to("End", yes=paid)
        assert t.names(player=1) == ([] if paid else [GIANT])


def test_only_while_that_is_still_there() -> None:
    name = new(
        "Waiting Caretaker",
        "Whenever a creature with power 2 or less is put into your graveyard from the battlefield, you may return that "
        "card to the battlefield at the beginning of the next end step if ~ is still on the battlefield.",
        BEAR_CARD,
        toughness="3",
        power="3",
    )
    t = Table([name, BEAR], ["Waiting Doom", "Waiting Doom"])
    t.cast("Waiting Doom", BEAR)
    end_step(t)
    assert sorted(t.names()) == sorted([name, BEAR])
    t = Table([name, BEAR], ["Waiting Doom", "Waiting Doom"])
    t.cast("Waiting Doom", BEAR)
    t.cast("Waiting Doom", name)
    end_step(t)
    assert t.names() == []


def test_as_long_as_another_is_there() -> None:
    """[CR 603.4]"""
    name = new(
        "Waiting Lifeline",
        "Whenever a creature dies, if another creature is on the battlefield, return the first card to the battlefield "
        "under its owner's control at the beginning of the next end step.",
        "Artifact",
    )
    t = Table([name, BEAR], ["Waiting Doom"], [GIANT])
    t.cast("Waiting Doom", GIANT)
    end_step(t)
    assert t.names(player=1) == [GIANT]
    t = Table([name], ["Waiting Doom"], [GIANT])
    t.cast("Waiting Doom", GIANT)
    end_step(t)
    assert t.names(player=1) == []


def test_returned_and_all_sacrificed() -> None:
    name = new(
        "Waiting Wake",
        "Return any number of target creature cards from your graveyard to the battlefield. Sacrifice those creatures at "
        "the beginning of the next end step.",
        "Sorcery",
    )
    t = Table([], [name], graveyard=[BEAR, GIANT])
    t.cast(name, BEAR, GIANT)
    assert sorted(t.names()) == sorted([BEAR, GIANT])
    end_step(t)
    assert t.names() == []


def test_jar() -> None:
    name = new(
        "Waiting Jar",
        "{T}, Sacrifice ~: Each player exiles all cards from their hand face down and draws two cards. At the beginning "
        "of the next end step, each player discards their hand and returns to their hand each card they exiled this way.",
        "Artifact",
    )
    t = Table([name], [BEAR])
    t.activate(name)
    assert len(t.cards("hand")) == 2 and t.names("hand") == []
    end_step(t)
    assert (
        t.names("hand") == [BEAR] and len(t.cards("hand")) == 1 and len(t.cards("graveyard")) == 3
    )


def test_the_next_main_phase() -> None:
    name = new(
        "Waiting Stampede",
        "At the beginning of the next main phase this turn, draw a card for each player who was dealt combat damage this "
        "turn.",
        "Sorcery",
    )
    t = Table([BEAR], [name])
    t.cast(name)
    t.attack(BEAR)
    t.settle()
    assert t.drawn() == 1 and t.life() == (20, 18)


def test_a_copy_with_more() -> None:
    name = new(
        "Waiting Troublemaker",
        "{T}: Create a token that's a copy of another target creature you control. It gains haste and \"When this token "
        'dies, draw a card." Sacrifice it at the beginning of the next end step.',
        BEAR_CARD,
    )
    t = Table([name, GIANT])
    t.activate(name, GIANT)
    assert t.names().count(GIANT) == 2 and t.drawn() == 0
    end_step(t)
    assert t.names().count(GIANT) == 1 and t.drawn() == 1


def test_on_the_battlefield_attached_to_you() -> None:
    assert "attached: You)" in meaning(
        "Whenever an enchantment is put into your graveyard from the battlefield, return it to the battlefield attached "
        "to you at the beginning of the next end step.",
        BEAR_CARD,
    )


MOVED = "Triggered(when: Attacks(what: [This]), body: (effects: [{}]))"


def test_who_controlled_what_is_in_exile_now() -> None:
    """[CR 108.4] Nothing there has a controller, so that is about what it was; the rest is about the card."""
    move = 'Move(what: Slot("it"), to: Exile{})'
    power = 'Highest(Power, Those(Slot("it"), [ControlledBy(You)]))'
    many = 'GainLife(who: You, amount: Count(Those(Slot("{}"), [Type(Creature)])))'
    alone = MOVED.format(f"{move.format('')}, GainLife(who: You, amount: {power})")
    assert renamed(alone) == alone
    before = MOVED.format(
        f"{move.format('')}, GainLife(who: You, amount: {power}), {many.format('it')}"
    )
    assert renamed(before) == MOVED.format(
        f"{move.format(', slot: "it there"')}, GainLife(who: You, amount: {power}), "
        + many.format("it there")
    )


def test_what_stayed_where_it_was() -> None:
    """[CR 400.7] It may have been left in the library, and then it is still the card that was seen."""
    may = 'May(then: [Move(what: Slot("it"), to: Battlefield{})])'
    left = 'Move(what: Those(Slot("it"), [In(Library)]), to: Library, bottom: true)'
    found = MOVED.format(f"{may.format('')}, {left}")
    assert renamed(found) == found
    # But this is about what was put there.
    here = 'Untap(Those(Slot("{}"), [In(Battlefield)]))'
    assert renamed(MOVED.format(f"{may.format('')}, {here.format('it')}")) == MOVED.format(
        f"{may.format(', slot: "it there"')}, {here.format('it there')}"
    )
