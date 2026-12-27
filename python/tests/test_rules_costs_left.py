"""The last wordings about costs: what special actions cost, life that is only for mana abilities, damage
divided evenly, counters of any kinds from one permanent, warp from a graveyard, and lands that could
produce something.

What is expected here was written from the texts and the rules, not from the definitions.
"""

import pytest

import mtg_sim
from mtg_cards import Parser, Refused
from mtg_playtest import script
from mtg_sim import _native

PARSER = Parser(["Bear", "Dragon", "Druid", "Drix", "Fox", "Glimmer", "Forest", "Warlock"])


def card(name: str, cost: str, types: str, text: str, size: str = "") -> dict[str, str]:
    more = {"power": size[0], "toughness": size[-1]} if size else {}
    named = {"name": name, "layout": "normal", "mana_cost": cost, "type_line": types}
    return named | {"oracle_text": text} | more


CARDS = [
    card(
        "Test Sylex",
        "{3}",
        "Legendary Artifact",
        "Test Sylex enters tapped.\nPlayers can't pay life to cast spells or to activate abilities that "
        "aren't mana abilities.\n{X}, {T}, Exile Test Sylex: Destroy each nonland permanent with mana value "
        "X or less. Activate only as a sorcery.",
    ),
    card(
        "Test Refinery",
        "{2}",
        "Artifact",
        "{2}, {T}, Remove X counters from an artifact or creature you control: Choose one. Activate only as a "
        "sorcery.\n• Put X charge counters on target artifact.\n• Put X +1/+1 counters on target creature.",
    ),
    card(
        "Test Charmaw",
        "{3}{R}{R}",
        "Creature — Dragon",
        "This spell costs {1} less to cast for each land your opponents control that could produce {C}.\n"
        "Flying\nWhen this creature enters, destroy target nonbasic land an opponent controls.",
        "4/4",
    ),
    card(
        "Test Doc",
        "{G}{U}",
        "Legendary Creature — Bear Druid",
        "Spells you cast from your graveyard or from exile cost {2} less to cast.\nPlotting cards from your "
        "hand costs {2} less.",
        "2/3",
    ),
    card(
        "Test Glimmer",
        "{W}{U}",
        "Enchantment Creature — Fox Glimmer",
        "Enchantment spells you cast cost {1} less to cast.\nUnlock costs you pay cost {1} less.",
        "2/3",
    ),
    card(
        "Test Fireball",
        "{X}{R}",
        "Sorcery",
        "This spell costs {1} more to cast for each target beyond the first.\nTest Fireball deals X damage "
        "divided evenly, rounded down, among any number of targets.",
    ),
    card(
        "Test Culler",
        "{B}{B}",
        "Creature — Drix Warlock",
        "Haste\nYou may cast this card from your graveyard using its warp ability.\nWarp—{B}, Pay 2 life. (You "
        "may cast this card from your hand or graveyard for its warp cost. If you do, exile this creature at "
        "the beginning of the next end step, then you may cast it from exile on a later turn.)",
        "2/2",
    ),
    card("Test Bleeder", "{0}", "Artifact", "Pay 2 life: Draw a card."),
]


def play(lines: str) -> None:
    """A test like those of single cards."""
    if "Test Sylex" not in mtg_sim.card_names():
        _native.add_cards(f"[{', '.join(PARSER.card(c) for c in CARDS)}]")
    (test,) = script.tests_in(f"- a test\n{lines}")
    assert script.run(test) is None


@pytest.mark.parametrize(
    "text",
    [
        "Plotting cards from your graveyard costs {2} less.",
        "Players can't pay life to activate abilities that aren't mana abilities.",
        "Unlock costs you pay cost {1} more.",
        "{T}: Test Card deals 4 damage divided evenly among any number of targets.",
    ],
)
def test_nearly_the_same_is_refused(text: str) -> None:
    with pytest.raises(Refused):
        PARSER.card(card("Test Card", "{1}", "Artifact", text))


def test_life_is_for_mana_abilities_only() -> None:
    play("me: Test Bleeder\nactivate Test Bleeder\n= me life 18")
    play("me: Test Bleeder; Test Sylex\n= me cant activate Test Bleeder")


@pytest.mark.parametrize(
    ("lands", "can"), [("", "cant"), ("; opp lands", "can")], ids=["no colorless", "colorless"]
)
def test_lands_that_could_produce_colorless(lands: str, can: str) -> None:
    theirs = "2 Wastes" if lands else "2 Forest"
    play(
        f"me lands: 3 Mountain\nopp lands: {theirs}\nme hand: Test Charmaw\n= me {can} cast Test Charmaw"
    )


def test_divided_evenly() -> None:
    """Five among two is two for each, and the second target costs one more."""
    play(
        """
        me hand: Test Fireball
        me lands: 7 Mountain
        opp: Hill Giant
        cast Test Fireball -> 5; Hill Giant; opp
        = opp life 18
        = Hill Giant damage 2
        = me untapped 0
        """
    )


def test_counters_of_any_kinds() -> None:
    play(
        """
        me: Test Refinery; Hill Giant (+1/+1 2) (charge 1); Memnite (charge 1)
        me lands: 2 Wastes
        activate Test Refinery -> mode 2; 3; Memnite
        = Memnite 4/4
        = Hill Giant 3/3
        """
    )


def test_warp_from_the_graveyard() -> None:
    play(
        """
        me graveyard: Test Culler
        me lands: Swamp
        cast Test Culler
        = me life 18
        = me board Test Culler
        to opp upkeep
        = me exile Test Culler
        """
    )
    # Not for its mana cost.
    play("me graveyard: Test Culler\nme lands: 2 Swamp\nme life: 1\n= me cant cast Test Culler")
