"""What mana came from, what a spell targets, what is lent for a turn, and cards exiled with either face,
from their Oracle text.

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from test_library import OPPONENT, Table
from test_rules_faces_and_melding import add, card, kind, refused, two

from mtg_sim import types as T

add(
    card("Small Cub", ""),
    card("Kill Call", "Destroy target creature.", "Sorcery"),
    card("Aim Call", "Up to two target creatures get +0/+3 until end of turn.", "Sorcery"),
    card("Tin Cub", "", "Artifact Creature — Bear"),
)


@pytest.mark.parametrize("own", [True, False])
def test_mana_that_a_land_produced(own: bool) -> None:
    text = (
        "{T}: Add {G}.\nWhenever you cast a permanent spell using mana produced by Glow Pool, up to one other target "
        "permanent you control becomes a copy of that spell until end of turn."
    )
    add(card("Glow Pool", text, "Legendary Artifact Land"))
    t = Table(["Glow Pool", "Tin Cub"], ["Small Cub"])
    if own:
        t.game.submit(T.Choose(t.options(T.Activate, "Glow Pool")[0]))
        t.cast("Small Cub", "Tin Cub")
        assert t.names() == ["Glow Pool", "Small Cub", "Small Cub"]
        t.to("Upkeep")
        assert t.names() == ["Glow Pool", "Small Cub", "Tin Cub"]
    else:
        # Paid for with a Forest.
        d = t.game.decision
        assert d and isinstance(d.kind, T.ChooseOne)
        forests = {c.id for c in t.cards() if c.name == "Forest"}
        for _ in range(2):
            d = t.game.decision
            assert d and isinstance(d.kind, T.ChooseOne)
            i = next(
                i
                for i, o in enumerate(kind(d).options)
                if isinstance(o, T.Activate) and o.source in forests
            )
            t.game.submit(T.Choose(i))
        t.cast("Small Cub")
        assert t.names() == ["Glow Pool", "Small Cub", "Tin Cub"]


def test_excess_damage_goes_on() -> None:
    text = (
        "Whenever a creature or planeswalker an opponent controls is dealt excess noncombat damage, Storm Cub deals "
        "damage equal to the excess to any target other than that permanent."
    )
    add(
        card("Storm Cub", text),
        card("Five Call", "Five Call deals 5 damage to target creature.", "Sorcery"),
    )
    t = Table(["Storm Cub"], ["Five Call"], ["Small Cub"])
    t.cast("Five Call", "Small Cub", OPPONENT)
    assert t.life() == (20, 17)
    t = Table(["Storm Cub", "Small Cub"], ["Five Call"])
    t.cast("Five Call", "Small Cub")
    assert t.life() == (20, 20)


@pytest.mark.parametrize("lend", [True, False])
def test_lent_to_whose_turn_it_is(lend: bool) -> None:
    text = (
        "At the beginning of each opponent's upkeep, you may have that player gain control of Lent Cub until end of turn. If "
        "you do, untap Lent Cub, goad it, and it can't be sacrificed this turn. If you don't, convert it."
    )
    toll = card("Toll Cub", "Sacrifice a Bear: You gain 1 life.")
    add(two("transform", card("Lent Cub", text), card("Lent Bear", "")), toll)
    t = Table(["Lent Cub"], theirs=["Toll Cub"])
    t.to("Upkeep", yes=lend)
    if not lend:
        assert t.names() == ["Lent Bear"]
        return
    assert (t.names(), t.names(player=1)) == ([], ["Lent Cub", "Toll Cub"])
    t.to("Draw")
    # It has to attack, and not whoever goaded it if there were somebody else. [CR 701.15b]
    while t.game.decision and t.game.decision.player == 0:
        t.game.submit(T.Choose(0))
    t.do(T.Activate, "Toll Cub")
    assert t.names(player=1) == ["Lent Cub"]
    assert t.options(T.Activate, "Lent Cub") == []
    while t.game.observe(0).active != 0:
        t.game.submit(t.game.suggest())
    assert t.names() == ["Lent Cub"]


@pytest.mark.parametrize(
    ("hand", "treasures"),
    [(["Small Cub", "Tin Cub", "Aim Call", "Forest"], 3), (["Small Cub", "Dear Cub"], 0)],
)
def test_cards_with_the_same_mana_value(hand: list[str], treasures: int) -> None:
    text = (
        "Reveal up to five nonland cards from your hand. For each of those cards that has the same mana value as another card "
        "revealed this way, create a Treasure token."
    )
    add(card("Gamble Call", text, "Sorcery"), card("Dear Cub", "", mana_cost="{4}{G}"))
    t = Table(hand=["Gamble Call", *hand])
    t.cast("Gamble Call", *(n for n in hand if n != "Forest"))
    assert t.names().count("Treasure Token") == treasures, t.names()


@pytest.mark.parametrize(
    ("targets", "counters"), [(["Aim Cub", "Small Cub"], 2), (["Small Cub"], 1), ([], 0)]
)
def test_as_many_as_it_targets(targets: list[str], counters: int) -> None:
    text = "Whenever you cast a spell that targets one or more creatures or Vehicles you control, put that many +1/+1 counters on Aim Cub."
    add(card("Aim Cub", text))
    t = Table(["Aim Cub", "Small Cub"], ["Aim Call"], ["Tin Cub"])
    t.cast("Aim Call", *targets, *(["Tin Cub"] if len(targets) < 2 else []))
    assert t.the("Aim Cub").counters == ({"+1/+1": counters} if counters else {})


def test_an_emblem_with_a_chosen_type() -> None:
    text = (
        '{1}: Choose a creature type. You get an emblem with "Creatures you control of the chosen type get +3/+3 and have '
        'vigilance and hexproof."'
    )
    add(card("Tribe Stone", text, "Artifact"), card("One Rat", "", "Creature — Rat"))
    t = Table(["Tribe Stone", "Small Cub", "One Rat"])
    t.game.submit(T.Choose(t.options(T.Activate, "Tribe Stone")[0]))
    for _ in range(50):
        d = t.game.decision
        assert d
        if d.reason == "ChooseWord":
            t.game.submit(T.Choose(kind(d).options.index(T.ChooseWord("Rat"))))
        elif d.reason == "Priority" and not t.game.observe(0).stack:
            break
        elif d.reason == "Priority":
            t.game.submit(T.Choose(0))
        else:
            t.answer([], True, False)
    assert (t.size("One Rat"), t.size("Small Cub")) == ((5, 5), (2, 2))
    assert t.keywords("One Rat") == {"Vigilance", "Hexproof"}


def test_two_kinds_with_the_same_ability() -> None:
    add(
        card(
            "Band Cub", "Other nontoken artifact creatures and Vehicles you control have trample."
        ),
        card("Old Cart", "Crew 1", "Artifact — Vehicle", power="2", toughness="2"),
    )
    t = Table(["Band Cub", "Tin Cub", "Old Cart", "Small Cub"])
    assert "Trample" in t.keywords("Tin Cub") and "Trample" in t.keywords("Old Cart")
    assert not t.keywords("Small Cub") and not t.keywords("Band Cub")


def test_double_faced() -> None:
    add(
        card(
            "Two Watch",
            "Whenever Two Watch or another double-faced artifact you control enters, you gain 1 life.",
        ),
        two(
            "transform",
            card("Turn Cub", "", "Artifact Creature — Bear"),
            card("Turn Bear", "", "Artifact Creature — Bear"),
        ),
        card(
            "Turn Stone",
            "{T}: Transform up to one other target double-faced artifact you control.",
            "Artifact",
        ),
    )
    t = Table(["Two Watch", "Turn Stone"], ["Tin Cub", "Turn Cub"])
    t.cast("Tin Cub")
    assert t.life()[0] == 20
    t.cast("Turn Cub")
    assert t.life()[0] == 21
    t.activate("Turn Stone", "Turn Cub")
    assert t.names() == ["Tin Cub", "Turn Bear", "Turn Stone", "Two Watch"]


def test_exiled_as_a_payment_with_it() -> None:
    text = (
        "{1}: You may exile a creature card from your graveyard. If you do, you gain X life, where X is the number of creature "
        "cards exiled with this creature."
    )
    add(card("Creep Cub", text))
    t = Table(["Creep Cub"], graveyard=["Small Cub", "Small Cub", "Aim Call"])
    t.activate("Creep Cub", "Small Cub")
    assert t.life()[0] == 21
    t.activate("Creep Cub")
    assert t.life()[0] == 23
    t.activate("Creep Cub")
    assert t.life()[0] == 23


def test_the_back_knows_what_the_front_exiled() -> None:
    # [CR 712.15]
    front = "{1}: Exile target creature. Then if there are two or more cards exiled with Dusk Hall, transform it."
    back = "{2}: Put a creature card exiled with this permanent onto the battlefield under your control."
    add(two("transform", card("Dusk Hall", front, "Enchantment"), card("Dusk Tomb", back, "Land")))
    t = Table(["Dusk Hall"], theirs=["Small Cub", "Tin Cub"])
    t.activate("Dusk Hall", "Small Cub")
    assert t.names() == ["Dusk Hall"]
    t.activate("Dusk Hall", "Tin Cub")
    assert t.names() == ["Dusk Tomb"]
    t.activate("Dusk Tomb", "Tin Cub")
    assert t.names() == ["Dusk Tomb", "Tin Cub"]


@pytest.mark.parametrize(
    "text",
    [
        "{1}, Exile a card from your graveyard: You gain 1 life.\n{2}: Return a card exiled with this creature to its owner's hand.",
        "Whenever you cast a spell, put that many +1/+1 counters on this creature.",
        "Whenever a creature is dealt damage, Unclear Cub deals damage equal to the excess to any target other than that permanent.",
        "{T}: Return a card exiled with this creature to its owner's hand.",
    ],
)
def test_what_stays_refused(text: str) -> None:
    assert refused(card("Unclear Cub", text))
    # The front doesn't exile anything with it.
    assert refused(two("transform", card("Unclear Cub", ""), card("Unclear Bear", text)))
