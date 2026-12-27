"""The last planeswalkers: Tezzeret, Betrayer of Flesh; Teferi, Who Slows the Sunset; and Valki with Tibalt
on the back, from Oracle text to play.

What is expected here was written from the texts and the rules, not from the definitions.
"""

from typing import Any

import pytest

import mtg_sim
from mtg_cards import Parser, Refused
from mtg_playtest import script
from mtg_sim import _native

PARSER = Parser(["God", "Human", "Warlock", "Tezzeret", "Teferi", "Tibalt", "Vehicle"])


def walker(name: str, cost: str, kind: str, loyalty: str, text: str) -> dict[str, Any]:
    return {
        "name": name,
        "layout": "normal",
        "mana_cost": cost,
        "type_line": f"Legendary Planeswalker — {kind}",
        "oracle_text": text,
        "loyalty": loyalty,
    }


def front(text: str) -> dict[str, Any]:
    """Valki, with this on the back."""
    faces = [
        {
            "name": "Test Valki",
            "mana_cost": "{1}{B}",
            "type_line": "Legendary Creature — God",
            "oracle_text": "When Test Valki enters, each opponent reveals their hand. For each opponent, "
            "exile a creature card they revealed this way until Test Valki leaves the battlefield.\n"
            "{X}: Choose a creature card exiled with Test Valki with mana value X. Test Valki becomes "
            "a copy of that card.",
            "power": "2",
            "toughness": "1",
        },
        walker("Test Tibalt", "{5}{B}{R}", "Tibalt", "5", text),
    ]
    return {
        "name": "Test Valki // Test Tibalt",
        "layout": "modal_dfc",
        "type_line": "Legendary Creature — God // Legendary Planeswalker — Tibalt",
        "card_faces": faces,
    }


TIBALT = (
    'As Test Tibalt enters, you get an emblem with "You may play cards exiled with Test Tibalt, and you may '
    'spend mana as though it were mana of any color to cast those spells."\n'
    "+2: Exile the top card of each player's library.\n"
    "−3: Exile target artifact or creature.\n"
    "−8: Exile all graveyards. Add {R}{R}{R}."
)
CARDS = [
    walker(
        "Test Tezzeret",
        "{2}{U}{U}",
        "Tezzeret",
        "4",
        "The first activated ability of an artifact you activate each turn costs {2} less to activate.\n"
        "+1: Draw two cards. Then discard two cards unless you discard an artifact card.\n"
        "−2: Target artifact becomes an artifact creature. If it isn't a Vehicle, it has base power and "
        "toughness 4/4.\n"
        '−6: You get an emblem with "Whenever an artifact you control becomes tapped, draw a card."',
    ),
    walker(
        "Test Teferi",
        "{2}{W}{U}",
        "Teferi",
        "4",
        "+1: Choose up to one target artifact, up to one target creature, and up to one target land. Untap "
        "the chosen permanents you control. Tap the chosen permanents you don't control. You gain 2 life.\n"
        "−2: Look at the top three cards of your library. Put one of them into your hand and the rest on "
        "the bottom of your library in any order.\n"
        '−7: You get an emblem with "Untap all permanents you control during each opponent\'s untap step" '
        'and "You draw a card during each opponent\'s draw step."',
    ),
    front(TIBALT),
    {
        "name": "Test Summoner",
        "layout": "normal",
        "mana_cost": "{2}{U}{B}",
        "type_line": "Creature — Human Warlock",
        "oracle_text": "When Test Summoner enters, if you cast it, target opponent reveals their hand. You "
        "choose a nonland card from it. Exile that card.\nThreshold — As long as there are seven or more "
        "cards in your graveyard, you may cast the exiled card, and mana of any type can be spent to cast "
        "that spell.",
        "power": "4",
        "toughness": "2",
    },
    {
        "name": "Test Copter",
        "layout": "normal",
        "mana_cost": "{2}",
        "type_line": "Artifact — Vehicle",
        "oracle_text": "Crew 1",
        "power": "3",
        "toughness": "3",
    },
]


def play(lines: str) -> None:
    """A test like those of single cards."""
    if "Test Tezzeret" not in mtg_sim.card_names():
        _native.add_cards(f"[{', '.join(PARSER.card(c) for c in CARDS)}]")
    (test,) = script.tests_in(f"- a test\n{lines}")
    assert script.run(test) is None


# ---- Tezzeret ----


def test_the_first_ability_costs_less() -> None:
    play(
        """
        me: Test Tezzeret; Icy Manipulator; Rod of Ruin
        me lands: 4 Wastes
        opp: Hill Giant
        activate Rod of Ruin -> opp
        = opp life 19
        = me untapped 3
        activate Icy Manipulator -> Hill Giant
        = Hill Giant tapped
        = me untapped 2
        """
    )


def test_a_mana_ability_can_be_the_first() -> None:
    play(
        """
        me: Test Tezzeret; Mox Pearl; Rod of Ruin
        me lands: 1 Wastes
        = me can activate Rod of Ruin
        activate Mox Pearl
        = me cant activate Rod of Ruin
        """
    )


def test_only_abilities_of_artifacts_count() -> None:
    play(
        """
        me: Test Tezzeret; Prodigal Sorcerer; Rod of Ruin
        me lands: 1 Wastes
        activate Prodigal Sorcerer -> opp
        activate Rod of Ruin -> opp
        = opp life 18
        """
    )


def test_opponents_pay_everything() -> None:
    play(
        """
        me: Test Tezzeret
        opp: Rod of Ruin
        opp lands: 2 Wastes
        start: opp main
        = opp cant activate Rod of Ruin
        """
    )


def test_one_artifact_or_two_cards() -> None:
    play(
        """
        me: Test Tezzeret
        me hand: Sol Ring; Shock
        me library: Opt; Lava Spike
        activate Test Tezzeret #1 -> yes
        = me hand Lava Spike; Opt; Shock
        = me graveyard Sol Ring
        = Test Tezzeret loyalty 5
        """
    )
    play(
        """
        me: Test Tezzeret
        me hand: Hill Giant; Shock
        me library: Opt; Lava Spike
        activate Test Tezzeret #1 -> Shock; Opt
        = me hand Hill Giant; Lava Spike
        """
    )


def test_an_artifact_comes_to_life() -> None:
    play(
        """
        me: Test Tezzeret; Icy Manipulator
        activate Test Tezzeret #2 -> Icy Manipulator
        = Icy Manipulator 4/4
        = Icy Manipulator is artifact
        = Icy Manipulator is creature
        = Test Tezzeret loyalty 2
        to opp main
        = Icy Manipulator 4/4
        """
    )
    play(
        """
        me: Test Tezzeret; Test Copter
        activate Test Tezzeret #2 -> Test Copter
        = Test Copter is creature
        = Test Copter 3/3
        """
    )


def test_cards_for_tapped_artifacts() -> None:
    play(
        """
        me: Test Tezzeret (loyalty 6); Icy Manipulator; Hill Giant
        me library: Opt; Shock
        opp: Rod of Ruin; Craw Wurm
        activate Test Tezzeret #3
        = me hand none
        activate Icy Manipulator -> Rod of Ruin
        = Rod of Ruin tapped
        = me hand Opt
        attack Hill Giant
        = me hand Opt
        """
    )


# ---- Teferi ----


def test_mine_untap_and_theirs_tap() -> None:
    play(
        """
        me: Test Teferi; Icy Manipulator (tapped)
        me lands: 1 Island
        opp: Hill Giant; Craw Wurm
        opp lands: 1 Forest
        activate Test Teferi #1 -> Icy Manipulator; Hill Giant; Forest
        = Icy Manipulator untapped
        = Hill Giant tapped
        = Craw Wurm untapped
        = opp untapped 0
        = me life 22
        = Test Teferi loyalty 5
        """
    )
    play(
        """
        me: Test Teferi; Hill Giant (tapped)
        opp: Icy Manipulator
        activate Test Teferi #1 -> Icy Manipulator; Hill Giant; none
        = Icy Manipulator tapped
        = Hill Giant untapped
        """
    )


def test_none_of_them() -> None:
    play(
        """
        me: Test Teferi; Hill Giant (tapped)
        activate Test Teferi #1 -> none; none
        = Hill Giant tapped
        = me life 22
        """
    )


def test_one_of_three_cards() -> None:
    play(
        """
        me: Test Teferi
        me library: Shock; Opt; Lava Spike; Hill Giant
        activate Test Teferi #2 -> Opt
        = me hand Opt
        = me top Hill Giant
        = me library 33
        = Test Teferi loyalty 2
        """
    )


def test_in_the_steps_of_opponents() -> None:
    play(
        """
        me: Test Teferi (loyalty 7); Icy Manipulator (tapped); Hill Giant (tapped)
        me library: Shock; Opt; Lava Spike
        opp: Craw Wurm
        activate Test Teferi #3
        = Hill Giant tapped
        to opp upkeep
        = Hill Giant untapped
        = Icy Manipulator untapped
        = me hand none
        to opp main
        = me hand Shock
        to my main
        = me hand Opt; Shock
        """
    )


# ---- Valki ----


def test_a_creature_is_taken_and_given_back() -> None:
    play(
        """
        me hand: Test Valki; Shock
        opp hand: Hill Giant; Shock; Opt
        cast Test Valki
        = opp hand Opt; Shock
        = opp exile Hill Giant
        = me saw Opt
        cast Shock -> Test Valki
        = opp hand Hill Giant; Opt; Shock
        """
    )
    play(
        """
        me hand: Test Valki
        opp hand: Shock
        cast Test Valki
        = opp hand Shock
        """
    )


def test_the_shape_of_what_was_taken() -> None:
    play(
        """
        me hand: Test Valki
        opp hand: Hill Giant; Craw Wurm
        opp exile: Serra Angel
        cast Test Valki -> Hill Giant
        activate Test Valki -> 5
        = Test Valki 2/1
        activate Test Valki -> 4
        = Hill Giant 3/3
        = opp exile Hill Giant; Serra Angel
        = opp hand Craw Wurm
        """
    )


# ---- Tibalt ----


def test_the_top_cards_can_be_played() -> None:
    play(
        """
        me hand: Test Valki
        me lands: 7 Swamp; 3 Mountain
        me library: Lava Spike; Shock
        opp library: Craw Wurm; Opt
        opp exile: Serra Angel
        cast Test Tibalt
        = Test Tibalt loyalty 5
        = me cant cast Serra Angel
        activate Test Tibalt #1
        = Test Tibalt loyalty 7
        = me exile Lava Spike
        = opp exile Craw Wurm; Serra Angel
        = me can cast Lava Spike
        to my main
        = me cant cast Serra Angel
        = opp cant cast Craw Wurm
        cast Craw Wurm
        = me board has Craw Wurm
        = me untapped 4
        """
    )


def test_what_he_exiled_stays_playable_without_him() -> None:
    play(
        """
        me hand: Test Valki; Shock; Shock
        opp: Hill Giant
        cast Test Tibalt
        activate Test Tibalt #2 -> Hill Giant
        = Test Tibalt loyalty 2
        = opp exile Hill Giant
        cast Shock -> Test Tibalt
        = me board none
        cast Hill Giant
        = me board Hill Giant
        """
    )


def test_all_graveyards() -> None:
    play(
        """
        me hand: Test Valki
        me graveyard: Opt
        opp graveyard: Lava Spike
        opp: Hill Giant
        me lands: 7 Swamp; 3 Mountain
        cast Test Tibalt
        activate Test Tibalt #1
        to my main
        activate Test Tibalt #1
        = Test Tibalt loyalty 9
        = me cant cast Lava Spike
        to my main
        activate Test Tibalt #3
        = Test Tibalt loyalty 1
        = me graveyard none
        = opp graveyard none
        = me can cast Opt
        cast Lava Spike -> opp
        = opp life 17
        = me untapped 10
        """
    )


# ---- What the parser refuses ----


@pytest.mark.parametrize(
    "text",
    [
        'As Test Tibalt enters, you get an emblem with "You may play cards exiled with it."',
        'As Test Tibalt enters, you get an emblem with "Test Tibalt can\'t be countered."',
        TIBALT.replace("+2: Exile the top card of each player's library.\n", "")
        .replace("−3: Exile target artifact or creature.\n", "")
        .replace("Exile all graveyards. ", ""),
    ],
)
def test_an_emblem_that_knows_nothing(text: str) -> None:
    with pytest.raises(Refused):
        PARSER.card(front(text))


# ---- Another card that lets you cast what it exiled ----


def test_a_card_from_a_hand_with_any_mana() -> None:
    """The card is on the stack by the time it is paid for. [CR 601.2a, 601.2h]"""
    play(
        """
        me hand: Test Summoner
        me lands: 3 Swamp; 4 Island
        me graveyard: Opt; Opt; Opt; Opt; Opt; Opt; Opt
        opp hand: Lava Spike
        cast Test Summoner -> opp
        to my main
        cast Lava Spike -> opp
        = opp life 17
        = me untapped 6
        """
    )
