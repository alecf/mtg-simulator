"""Whether something was done: "if you do", "when you do", "if you don't", "if ... this way".

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from test_keywords_given import card
from test_library import Table

import mtg_sim
from mtg_cards import Parser, Refused
from mtg_sim import _native

PARSER = Parser(["Angel", "Aura", "Bear", "Equipment", "Forest", "Goblin", "Human", "Soldier"])


def new(name: str, text: str, types: str = "Sorcery", **more: str) -> str:
    if name not in mtg_sim.card_names():
        _native.add_cards(f"[{PARSER.card(card(text, types, name=name, **more))}]")
    return name


def meaning(text: str, types: str = "Sorcery") -> str:
    ron = PARSER.card(card(text, types))
    _native.read_cards(f"[{ron}]")
    return ron


UPKEEP = "At the beginning of your upkeep, "


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "You may sacrifice a creature. If you do, you gain life equal to that creature's "
            "toughness.",
            'MayPay(cost: [Sacrifice(what: [Type(Creature)], slot: "sacrificed")], '
            'then: [GainLife(who: You, amount: Toughness(Slot("sacrificed")))])',
        ),
        # Targets are chosen only once it has been done. [CR 603.12]
        (
            "You may sacrifice another creature. When you do, target opponent loses life equal to "
            "the sacrificed creature's power.",
            "then: [Reflexive(body: (targets: [(what: [Opponent])], effects: "
            '[LoseLife(who: Target(0), amount: Power(Slot("sacrificed")))]))]',
        ),
        # But with "if you do" as this goes on the stack.
        (
            "You may pay {2}. If you do, tap target creature.",
            "body: (targets: [(what: [Type(Creature)])], effects: "
            '[MayPay(cost: [Mana("{2}")], then: [Tap(Target(0))])])',
        ),
        (
            "Sacrifice a creature. If you do, draw a card. Otherwise, you lose 2 life.",
            "MayPay(must: true, cost: [Sacrifice(what: [Type(Creature)])], "
            "then: [Draw(who: You)], or_else: [LoseLife(who: You, amount: N(2))])",
        ),
        (
            "You may draw a card. If you do, discard a card.",
            "May(then: [Draw(who: You), Discard(who: You)])",
        ),
        # What comes after that happens in any case.
        (
            "You may pay {2}. If you do, draw a card. Each opponent loses 1 life.",
            'MayPay(cost: [Mana("{2}")], then: [Draw(who: You)]), LoseLife(who: Opponents',
        ),
        # It may be gone by then, so that nothing is exiled.
        (
            "You may exile target creature card from a graveyard. If you do, you gain 1 life.",
            'May(then: [Move(what: Target(0), to: Exile, slot: "then 2"), '
            'If(cond: Compare(Count(Slot("then 2")), Ge, N(1)), then: [GainLife(',
        ),
        # Without that, it doesn't trigger at all. [CR 603.4]
        (
            "Mill a card. When you do, if you control a Forest, tap target creature.",
            'then: [If(cond: Exists([Subtype("Forest"), ControlledBy(You)]), then: [Reflexive(',
        ),
        (
            "Mill two cards. If a Goblin card was milled this way, draw a card.",
            'Mill(who: You, count: N(2), slot: "then 1"), '
            'If(cond: Compare(Count(Those(Slot("then 1"), [Subtype("Goblin")])), Ge, N(1)), then: '
            "[Draw(who: You)])",
        ),
    ],
)
def test_its_meaning(text: str, expected: str) -> None:
    assert expected in meaning(UPKEEP + text[0].lower() + text[1:], "Enchantment")


@pytest.mark.parametrize(
    "text",
    [
        # Which creature.
        "Whenever a creature attacks, you may sacrifice a creature. If you do, that creature gets "
        "+1/+1 until end of turn.",
        # The card in the graveyard isn't a creature.
        UPKEEP + "you may discard a card. If you do, untap that creature.",
        # Nothing was sacrificed.
        UPKEEP + "you may pay {2}. If you do, draw cards equal to the sacrificed creature's power.",
        # Several were.
        UPKEEP + "you may sacrifice two creatures. If you do, you gain life equal to that "
        "creature's toughness.",
        # Nobody knows whether the damage could be dealt.
        UPKEEP + "you may tap target creature. If you do, draw a card.",
        # Targets for only one of two.
        UPKEEP + "you may pay {2}. If you do, draw a card. If you don't, tap target creature.",
        # X, and nothing that it is for.
        UPKEEP + "you may pay {X}. If you do, draw a card.",
        # Nothing of that kind happens.
        UPKEEP + "draw a card. If a creature card was milled this way, you gain 1 life.",
    ],
)
def test_what_is_refused(text: str) -> None:
    with pytest.raises(Refused):
        meaning(text, "Enchantment")


def test_the_sacrificed_creature() -> None:
    name = new(
        "Test Altar",
        "You may sacrifice a creature. If you do, draw cards equal to the sacrificed creature's "
        "power. If you don't, you lose 2 life.",
    )
    t = Table(["Centaur Courser"], [name])
    t.cast(name)
    assert (t.names(), t.drawn(), t.life()) == ([], 3, (20, 20))
    t = Table(["Centaur Courser"], [name])
    t.cast(name, yes=False)
    assert (t.names(), t.drawn(), t.life()) == (["Centaur Courser"], 0, (18, 20))
    # Who has none can't. [CR 118.3]
    t = Table([], [name])
    t.cast(name)
    assert (t.drawn(), t.life()) == (0, (18, 20))


def test_when_you_do() -> None:
    name = new("Test Rite", "You may sacrifice a creature. When you do, destroy target creature.")
    t = Table(["Runeclaw Bear"], [name], theirs=["Centaur Courser"])
    t.cast(name)
    assert t.names() == [] and t.names(player=1) == []
    # Nothing was done, so there is nothing to choose a target for.
    t = Table(["Runeclaw Bear"], [name], theirs=["Centaur Courser"])
    t.cast(name, yes=False)
    assert t.names() == ["Runeclaw Bear"] and t.names(player=1) == ["Centaur Courser"]


def test_it_has_to_have_been_exiled() -> None:
    """The target of a spell that has another one may be gone, and then this wasn't done."""
    name = new(
        "Test Rites",
        "Exile up to one target creature card from a graveyard. If you do, draw a card.",
    )
    t = Table([], [name], graveyard=["Runeclaw Bear"])
    t.cast(name, "Runeclaw Bear")
    assert (t.names("exile"), t.drawn()) == (["Runeclaw Bear"], 1)
    t = Table([], [name])
    t.cast(name)
    assert t.drawn() == 0


def test_milled_this_way() -> None:
    name = new(
        "Test Mulch", "Mill a card. If a creature card was milled this way, you gain 3 life."
    )
    for library, life in ({"Runeclaw Bear": 5}, 23), ({"Forest": 5}, 20):
        t = Table([], [name], library=library)
        t.cast(name)
        assert t.life() == (life, 20)


def test_power_of_what_has_left() -> None:
    """Sandbender Scavengers: the power that it had on the battlefield. [CR 608.2h]"""
    name = new(
        "Test Scavengers",
        "When this creature dies, you may exile it. When you do, return target creature card with "
        "mana value less than or equal to this creature's power from your graveyard to the "
        "battlefield.",
        "Creature — Bear",
        power="1",
        toughness="1",
    )
    strike = new(
        "Test Strike", "Target creature gets +1/+0 until end of turn. Destroy target creature."
    )
    t = Table([name], [strike], graveyard=["Runeclaw Bear", "Centaur Courser"])
    t.cast(strike, name, name, "Runeclaw Bear")
    # Two is enough for the Bear, and not for the Courser.
    assert t.names() == ["Runeclaw Bear"] and t.names("exile") == [name]
