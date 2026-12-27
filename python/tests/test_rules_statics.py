"""Static abilities, what defines a card's characteristics, and how things enter.

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from test_keywords_given import meaning, new
from test_library import OPPONENT, Table

from mtg_cards import Refused
from mtg_sim import types as T

STAR = {"power": "*", "toughness": "*"}


def wording(text: str, types: str = "Creature — Bear", **more: str) -> str:
    """What a card of this text means, or why it is refused."""
    from test_keywords_given import PARSER, card

    return PARSER.card(card(text, types, **more))


# ---- Power and toughness that an ability defines ----


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "This creature's power and toughness are each equal to the number of creatures you "
            "control.",
            "Count(All([Type(Creature), ControlledBy(You)]))",
        ),
        (
            "This creature's power and toughness are each equal to twice the number of Bears on "
            "the battlefield.",
            'Times(N(2), Count(All([Subtype("Bear")])))',
        ),
        (
            "This creature's power and toughness are each equal to your life total.",
            "Life(You)",
        ),
    ],
)
def test_what_defines_power_and_toughness(text: str, expected: str) -> None:
    assert expected in wording(text, **STAR)


def test_a_star_that_nothing_defines() -> None:
    with pytest.raises(Refused):
        wording("Flying", **STAR)


# [CR 208.2a]
def test_power_that_changes_with_the_board() -> None:
    text = (
        "This creature's power and toughness are each equal to the number of creatures you control."
    )
    crowd = new("Test Crowd", text, **STAR)
    bear, bolt = "Grizzly Bears", "Lightning Bolt"
    t = Table([crowd, bear], hand=[bear, bolt], theirs=[bear])
    assert t.size(crowd) == (2, 2)
    t.cast(bear)
    assert t.size(crowd) == (3, 3)


# [CR 208.2a, 107.1]
def test_toughness_that_is_one_more() -> None:
    text = (
        "This creature's power is equal to the number of card types among cards in all graveyards "
        "and its toughness is equal to that number plus 1."
    )
    lurker = new("Test Lurker", text, power="*", toughness="1+*")
    t = Table([lurker], graveyard=["Lightning Bolt", "Shock", "Forest"])
    assert t.size(lurker) == (2, 3)


# ---- How things enter ----


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "This creature enters tapped unless you control an Island.",
            'Not(Exists([Subtype("Island"), ControlledBy(You)]))',
        ),
        (
            "This creature enters with X +1/+1 counters on it, where X is the greatest power "
            "among other creatures you control.",
            "Highest(Power, All([Type(Creature), Other, ControlledBy(You)]))",
        ),
        (
            "Each other creature you control enters with an additional +1/+1 counter on it.",
            "Replace(would: Enter(what: [Type(Creature), Other, ControlledBy(You)])",
        ),
        (
            "You may have this creature enter as a copy of any creature on the battlefield, "
            "except it's 7/7.",
            "Base(power: N(7), toughness: N(7))",
        ),
    ],
)
def test_ways_to_enter(text: str, expected: str) -> None:
    assert expected in meaning(text)


@pytest.mark.parametrize(
    "text",
    [
        "This creature enters with a +1/+1 counter on it for each time it was admired.",
        "This creature enters tapped if you were late.",
        "As this creature enters, choose a favorite color.",
        "You may have this creature enter as a copy of any creature on the battlefield, except "
        "it's shy.",
        "Creatures your opponents control enter tapped and confused.",
        "As this creature enters, you may reveal a Bear card from your hand. If you do, it enters "
        "tapped.",
    ],
)
def test_ways_to_enter_that_are_not_known(text: str) -> None:
    with pytest.raises(Refused):
        meaning(text)


# [CR 614.12]
def test_what_only_others_enter_with() -> None:
    chief = new(
        "Test Chief", "Each other Bear you control enters with an additional +1/+1 counter on it."
    )
    t = Table(hand=[chief, "Grizzly Bears", "Llanowar Elves"])
    t.cast(chief)
    t.cast("Grizzly Bears")
    t.cast("Llanowar Elves")
    assert t.size(chief) == (2, 2)
    assert t.size("Grizzly Bears") == (3, 3)
    assert t.size("Llanowar Elves") == (1, 1)


# [CR 614.12]
def test_tapped_only_for_the_opponents() -> None:
    warden = new("Test Warden", "Creatures your opponents control enter tapped.")
    t = Table([warden], hand=["Grizzly Bears"])
    t.cast("Grizzly Bears")
    assert not t.the("Grizzly Bears").tapped
    t = Table(hand=["Grizzly Bears"], theirs=[warden])
    t.cast("Grizzly Bears")
    assert t.the("Grizzly Bears").tapped


SNARL = (
    "As this land enters, you may reveal an Island or Swamp card from your hand. If you don't, "
    "this land enters tapped.\n{T}: Add {U}."
)


@pytest.mark.parametrize(
    ("other", "yes", "tapped"),
    [("Island", True, False), ("Island", False, True), ("Forest", True, True)],
)
def test_a_card_to_reveal(other: str, yes: bool, tapped: bool) -> None:
    snarl = new("Test Snarl", SNARL, "Land", mana_cost="")
    t = Table(hand=[snarl, other])
    t.land(snarl, yes=yes)
    assert t.the(snarl).tapped == tapped


# [CR 614.1c]
def test_counters_if_something_is_so() -> None:
    hungry = new(
        "Test Hungry",
        "This creature enters with two +1/+1 counters on it if a creature died this turn.",
    )
    t = Table(hand=[hungry], theirs=["Llanowar Elves"])
    t.cast(hungry)
    assert t.size(hungry) == (2, 2)
    t = Table(hand=[hungry, "Shock"], theirs=["Llanowar Elves"])
    t.cast("Shock", t.the("Llanowar Elves").id)
    t.cast(hungry)
    assert t.size(hungry) == (4, 4)


# [CR 707.9b, 707.9d]
def test_a_copy_except_for_something() -> None:
    big = new(
        "Test Big Copy",
        "You may have this creature enter as a copy of a creature you control, except it's 7/7 "
        "and it has flying.",
    )
    t = Table(["Llanowar Elves"], hand=[big], theirs=["Grizzly Bears"])
    t.cast(big, t.the("Llanowar Elves").id)
    elves = [c for c in t.cards() if c.name == "Llanowar Elves"]
    assert sorted((c.power, c.toughness) for c in elves) == [(1, 1), (7, 7)]


# ---- What is chosen as something enters ----


def choosing(t: Table, name: str, word: str) -> None:
    """Cast the card and choose this word (or the number of a word that it names) as it enters."""
    t.game.submit(T.Choose(t.options(T.Cast, name)[0]))
    for _ in range(50):
        d = t.game.decision
        assert d
        if d.reason == "Priority":
            if not t.game.observe(0).stack:
                return
            t.game.submit(T.Choose(0))
            continue
        options = list(getattr(d.kind, "options", ()))
        named = [i for i, o in enumerate(options) if word in str(o)]
        if named and d.reason not in ("ManaAbilities", "SpendMana"):
            t.game.submit(T.Choose(named[0]))
        else:
            t.answer([], True, False)


# [CR 607.2d]
def test_an_anchor_word() -> None:
    siege = new(
        "Test Siege",
        "As this enchantment enters, choose Khans or Dragons.\n"
        "• Khans — Creatures you control get +1/+1.\n"
        "• Dragons — Creatures you control have flying.",
        "Enchantment",
    )
    t = Table(["Grizzly Bears"], hand=[siege])
    choosing(t, siege, "index=0")
    assert t.size("Grizzly Bears") == (3, 3)
    assert "Flying" not in t.keywords("Grizzly Bears")
    t = Table(["Grizzly Bears"], hand=[siege])
    choosing(t, siege, "index=1")
    assert t.size("Grizzly Bears") == (2, 2)
    assert "Flying" in t.keywords("Grizzly Bears")


# [CR 607.2d]
def test_creatures_of_the_chosen_type() -> None:
    banner = new(
        "Test Banner",
        "As this artifact enters, choose a creature type.\n"
        "Creatures you control of the chosen type get +1/+1.",
        "Artifact",
    )
    t = Table(["Grizzly Bears", "Llanowar Elves"], hand=[banner])
    choosing(t, banner, "Bear")
    assert t.size("Grizzly Bears") == (3, 3)
    assert t.size("Llanowar Elves") == (1, 1)


# [CR 607.2d]
def test_the_chosen_player() -> None:
    spy = new(
        "Test Spy",
        "As this creature enters, choose an opponent.\nThis creature's power and toughness are "
        "each equal to the number of cards in the chosen player's hand.",
        **STAR,
    )
    t = Table(hand=[spy, "Shock"], their_hand=["Forest"] * 3)
    t.cast(spy)
    assert t.size(spy) == (3, 3)
    t.cast("Shock", OPPONENT)
    assert t.size(spy) == (3, 3)
