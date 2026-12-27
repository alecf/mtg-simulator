"""Players by what is so of them, what is done to each of several targets and their players, and what
enters attacking "that player".

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from test_keywords_given import card
from test_library import OPPONENT, Table

import mtg_sim
from mtg_cards import Parser, Refused
from mtg_sim import _native
from mtg_sim import types as T

PARSER = Parser(["Angel", "Bear", "Boar", "Demon", "Dragon", "Goblin"])


def new(name: str, text: str, types: str = "Sorcery", **more: str) -> str:
    if name not in mtg_sim.card_names():
        if "Creature" in types:
            more = {"power": "2", "toughness": "2"} | more
        _native.add_cards(f"[{PARSER.card(card(text, types, name=name, **more))}]")
    return name


def meaning(text: str, types: str = "Sorcery") -> str:
    more = {"power": "2", "toughness": "2"} if "Creature" in types else {}
    ron = PARSER.card(card(text, types, **more))
    _native.read_cards(f"[{ron}]")
    return ron


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "Draw a card for each opponent who controls fewer creatures than you.",
            "Count(All([Opponent, Controls([Type(Creature)], Lt, Count(All([Type(Creature), ControlledBy(You)])))]))",
        ),
        (
            "Draw a card for each opponent who has more cards in hand than you.",
            "Count(All([Opponent, HasCards(Hand, Gt, HandSize(You))]))",
        ),
        (
            "Draw a card for each opponent that was dealt combat damage this turn.",
            "Happened(when: Damage(source: [], to: [Player], combat_only: true), to: Other)",
        ),
        (
            "Creatures attacking your opponents and/or planeswalkers they control get +2/+0 until end "
            "of turn.",
            "AttackingWhom(Each([Opponents, All([Type(Planeswalker), ControlledBy(Opponents)])]))",
        ),
        (
            "Each opponent with three or more poison counters loses 3 life.",
            'LoseLife(who: All([Opponent, CounterCount("poison", Ge, N(3))]), amount: N(3))',
        ),
        (
            "Each player who doesn't control a creature draws a card.",
            "Draw(who: All([Player, Controls([Type(Creature)], Eq, N(0))]))",
        ),
        (
            "Create X Treasure tokens, where X is the number of players who control at least two more "
            "lands than you.",
            "Controls([Type(Land)], Ge, Sum([Count(All([Type(Land), ControlledBy(You)])), N(2)]))",
        ),
    ],
)
def test_which_players(text: str, expected: str) -> None:
    assert expected in meaning(text)


def test_who_lost_life_this_turn() -> None:
    hurt = new("Test Sting", "Target opponent loses 1 life.")
    name = new("Test Count", "Draw a card for each opponent who lost life this turn.")
    t = Table([], [name, hurt])
    t.cast(name)
    assert t.drawn() == 0
    t = Table([], [name, hurt])
    t.cast(hurt, OPPONENT)
    t.cast(name)
    assert t.drawn() == 1


def test_only_they_can_be_targets() -> None:
    hurt = new("Test Sting", "Target opponent loses 1 life.")
    name = new("Test Again", "Target player who lost life this turn loses 5 life.")
    t = Table([], [name, hurt])
    assert not t.options(T.Cast, name)
    t.cast(hurt, OPPONENT)
    t.cast(name)
    assert t.life() == (20, 14)


def test_for_each_who_has_less_life() -> None:
    name = new(
        "Test Unclean",
        "Each opponent loses 2 life. Then for each opponent who has less life than you, create a 1/1 "
        "black Demon creature token.",
    )
    pay = new("Test Cost", "You lose 5 life.")
    t = Table([], [name])
    t.cast(name)
    assert t.names() == ["Demon Token"]
    t = Table([], [name, pay])
    t.cast(pay)
    t.cast(name)
    assert t.names() == []


# ---- What attacks that player ----


def test_tokens_attacking_that_player() -> None:
    name = new(
        "Test Surfer",
        "Whenever this creature attacks, for each opponent, you create a 2/2 green Boar creature "
        "token that's tapped and attacking that opponent.",
        "Creature — Bear",
    )
    t = Table([name])
    t.attack(name)
    assert t.life() == (20, 16) and t.names() == ["Boar Token", name]


def test_the_eight_cards_are_yours_to_see() -> None:
    """Nobody else looks at them, whomever this is about."""
    text = (
        "Whenever this creature attacks a player, look at the top eight cards of your library. You "
        "may put a creature card from among them onto the battlefield tapped and attacking that "
        "player. Put the rest on the bottom of your library in a random order."
    )
    ron = meaning(text, "Creature — Bear")
    assert "to: You)" in ron and 'Reveal(what: Slot("it"), to: Triggering' not in ron


def test_each_of_them_has_to_be_a_creature() -> None:
    ron = meaning(
        "Put an Angel, Demon, or Dragon creature card from your hand onto the battlefield."
    )
    assert ron.count("Type(Creature)") == 3


def test_one_from_the_hand_attacks_that_opponent() -> None:
    name = new(
        "Test Kaalia",
        "Whenever this creature attacks an opponent, you may put a Bear creature card from your hand "
        "onto the battlefield tapped and attacking that opponent.",
        "Creature — Demon",
    )
    t = Table([name], ["Runeclaw Bear", "Hill Giant"])
    t.attack(name, picks=["Runeclaw Bear"])
    assert t.life() == (20, 16) and t.names() == ["Runeclaw Bear", name]
    t = Table([name], ["Hill Giant"])
    t.attack(name)
    assert t.life() == (20, 18) and t.names("hand") == ["Hill Giant"]


# ---- Each with its player ----


def test_its_power_as_it_was() -> None:
    """Not the power of the card in exile. [CR 608.2h]"""
    name = new(
        "Test Primordial",
        "When this creature enters, for each opponent, exile up to one target creature that player "
        "controls and that player gains life equal to its power.",
        "Creature — Bear",
    )
    t = Table([], [name, "Giant Growth"], ["Runeclaw Bear"])
    t.cast("Giant Growth", "Runeclaw Bear")
    t.cast(name, "Runeclaw Bear")
    assert t.life() == (20, 25) and t.names(player=1) == []


def test_its_toughness_as_it_was() -> None:
    name = new(
        "Test Exiler",
        "When this creature enters, exile target creature. You gain life equal to its toughness.",
        "Creature — Bear",
    )
    t = Table(["Runeclaw Bear"], [name, "Giant Growth"])
    t.cast("Giant Growth", "Runeclaw Bear")
    t.cast(name, "Runeclaw Bear")
    assert t.life() == (25, 20)


def test_those_players_sacrifice_those_permanents() -> None:
    name = new(
        "Test Asmadi",
        "For each player, choose target nonland permanent that player controls. Those players "
        "sacrifice those permanents.",
    )
    t = Table(["Runeclaw Bear"], [name], ["Hill Giant", "Centaur Courser"])
    t.cast(name, "Runeclaw Bear", "Hill Giant")
    assert t.names() == [] and t.names(player=1) == ["Centaur Courser"]


def test_only_if_yours_was_destroyed() -> None:
    name = new(
        "Test Junker",
        "For each player, destroy up to one target creature that player controls. If a creature you "
        "controlled was destroyed this way, draw two cards.",
    )
    t = Table(["Runeclaw Bear"], [name], ["Hill Giant"])
    t.cast(name, "Runeclaw Bear", "Hill Giant")
    assert (t.names(), t.names(player=1), t.drawn()) == ([], [], 2)
    t = Table(["Runeclaw Bear"], [name], ["Hill Giant"])
    t.cast(name, "Hill Giant")
    assert (t.names(), t.names(player=1), t.drawn()) == (["Runeclaw Bear"], [], 0)


def test_one_from_each_graveyard() -> None:
    kill = new("Test Kill", "Destroy target creature.")
    name = new(
        "Test Breach",
        "For each player, choose a creature card in that player's graveyard. Put those cards onto "
        "the battlefield under your control.",
    )
    t = Table([], [kill, name], ["Hill Giant"], graveyard=["Runeclaw Bear", "Giant Growth"])
    t.cast(kill, "Hill Giant")
    t.cast(name)
    assert t.names() == ["Hill Giant", "Runeclaw Bear"]
    assert t.names("graveyard") == sorted(["Giant Growth", kill, name])


# ---- Tempting offers ----


@pytest.mark.parametrize("wants", [True, False])
def test_an_offer_of_copies(wants: bool) -> None:
    name = new(
        "Test Reflections",
        "Choose target creature you control. Create a token that's a copy of that creature. Each "
        "opponent may create a token that's a copy of that creature. For each opponent who does, "
        "create a token that's a copy of that creature.",
    )
    t = Table(["Runeclaw Bear"], [name])
    t.cast(name, "Runeclaw Bear", yes=wants)
    assert t.names() == ["Runeclaw Bear"] * (3 if wants else 2)
    assert t.names(player=1) == ["Runeclaw Bear"] * wants


def test_an_offer_nobody_can_take() -> None:
    """Without a creature card there is nothing that they could return."""
    name = new(
        "Test Immortality",
        "Return a creature card from your graveyard to the battlefield. Each opponent may return a "
        "creature card from their graveyard to the battlefield. For each opponent who does, return a "
        "creature card from your graveyard to the battlefield.",
    )
    kill = new("Test Kill", "Destroy target creature.")
    dead = ["Runeclaw Bear", "Centaur Courser"]
    t = Table([], [name], graveyard=dead)
    t.cast(name)
    assert len(t.names()) == 1
    t = Table([], [name, kill], ["Hill Giant"], graveyard=dead)
    t.cast(kill, "Hill Giant")
    t.cast(name, "Runeclaw Bear", "Hill Giant")
    assert t.names() == sorted(dead) and t.names(player=1) == ["Hill Giant"]


@pytest.mark.parametrize(("wants", "mine", "theirs"), [(True, 2, 1), (False, 1, 0)])
def test_an_offer_of_lands(wants: bool, mine: int, theirs: int) -> None:
    name = new(
        "Test Discovery",
        "Search your library for a land card and put it onto the battlefield. Each opponent may "
        "search their library for a land card and put it onto the battlefield. For each opponent who "
        "searches a library this way, search your library for a land card and put it onto the "
        "battlefield. Then each player who searched a library this way shuffles.",
    )
    t = Table([], [name])
    t.cast(name, *["Forest"] * (mine + theirs), yes=wants)
    assert (len(t.cards()), len(t.cards(player=1))) == (25 + mine, 25 + theirs)


# ---- Friends and foes ----


def test_friends_and_foes() -> None:
    ron = meaning(
        "For each player, choose friend or foe. Each friend returns a creature card from their "
        "graveyard to their hand. Each foe sacrifices a creature of their choice."
    )
    assert 'Sacrifice(who: Slot("foes"), what: [Type(Creature)])' in ron
    assert 'ForEach(what: Slot("friends")' in ron


# ---- What "it" is ----


def test_any_target_may_be_a_creature() -> None:
    name = new(
        "Test Carbon",
        "Test Carbon deals 3 damage to any target. If it's a creature, it can't be regenerated this "
        "turn, and if it would die this turn, exile it instead.",
    )
    t = Table([], [name], ["Runeclaw Bear"])
    t.cast(name, "Runeclaw Bear")
    assert t.names("exile", 1) == ["Runeclaw Bear"] and t.names("graveyard", 1) == []
    # A planeswalker that it kills isn't exiled.
    walker = new("Test Walker", "+1: You gain 1 life.", "Legendary Planeswalker", loyalty="3")
    t = Table([], [name], [walker])
    t.cast(name, walker)
    assert t.names("graveyard", 1) == [walker] and t.names("exile", 1) == []
    t = Table([], [name], ["Runeclaw Bear"])
    t.cast(name, OPPONENT)
    assert t.life()[1] == 17 and t.names(player=1) == ["Runeclaw Bear"]


def test_it_is_the_card_that_was_cycled() -> None:
    more = {"power": "2", "toughness": "2"}
    ron = PARSER.card(
        card(
            "When you cycle this card, you may have it deal 1 damage to any target.",
            "Creature — Goblin",
            **more,
        )
    )
    assert "May(then: [Damage(to: Target(0), amount: N(1))])" in ron
    ron = PARSER.card(
        card(
            "When you cycle this card, put two +1/+1 counters on target creature. It gains trample "
            "until end of turn.",
            "Creature — Goblin",
            **more,
        )
    )
    assert "Lasting(what: Target(0), does: [Gain([Keyword(Trample)])]" in ron


def test_whose_power_is_greater() -> None:
    """Greater than that of the one that can't be blocked, whoever says so."""
    more = "Power(Gt, Power(Target(0))"
    assert more in meaning(
        "Target creature can't be blocked by creatures with greater power this turn."
    )
    ron = meaning(
        "Whenever a creature you control attacks, it can't be blocked by creatures with greater power "
        "this combat.",
        "Enchantment",
    )
    assert "Power(Gt, Power(Triggering))" in ron
    ron = meaning(
        "Test Card can't be blocked by creatures with greater power.", "Creature — Goblin"
    )
    assert "Power(Gt, Power(This))" in ron
    with pytest.raises(Refused):
        meaning(
            "Creatures you control can't be blocked by creatures with greater power.", "Artifact"
        )


@pytest.mark.parametrize(
    "text",
    [
        # It is only asked as the ability is activated.
        "Choose target opponent who has more life than you do as you activate this ability. That "
        "player loses 1 life.",
        "Draw a card for each opponent who controls a creature that attacked this way.",
        "Each opponent who controls another creature loses 1 life.",
        # Whose power?
        "Destroy target creature with lesser power.",
        "Create a 2/2 green Boar creature token that's tapped and attacking that player.",
        "Draw a card. If a creature was destroyed this way, draw a card.",
        # The spell or its target?
        "Test Card deals 3 damage to any target. Exile it.",
    ],
)
def test_refused(text: str) -> None:
    with pytest.raises(Refused):
        PARSER.card(card(text, "Sorcery"))
