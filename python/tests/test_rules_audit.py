"""Mistakes that were found by reading cards against their text: each kind once, so that no rule
makes it again."""

import pytest
from combat_texts import meaning, new

from mtg_playtest import script


def play(lines: str) -> None:
    """One game in the language of the cards' tests."""
    (test,) = script.tests_in("- game\n" + lines)
    assert script.run(test) is None


# ---- Damage that is dealt at once ----


@pytest.mark.parametrize(
    ("text", "whole"),
    [
        (
            "If damage would be dealt to ~, prevent that damage. Remove a +1/+1 counter from ~.",
            True,
        ),
        ("If noncombat damage would be dealt to ~, prevent that damage.", True),
        (
            "{W}: The next time damage would be dealt to ~ this turn, that damage is dealt to any "
            "target instead.",
            True,
        ),
        # Each source for itself.
        ("If a source would deal damage to ~, prevent 1 of that damage.", False),
        ("Prevent all damage that would be dealt to ~.", False),
    ],
)
def test_damage_that_is_dealt_at_once(text: str, whole: bool) -> None:
    assert ("whole: true" in meaning(text)) == whole


def test_two_blockers_take_one_counter() -> None:
    name = new(
        "Test Phantom",
        "~ enters with two +1/+1 counters on it.\n"
        "If damage would be dealt to ~, prevent that damage. Remove a +1/+1 counter from ~.",
    )
    play(f"""
      me: {name} (+1/+1 2)
      opp: Hill Giant; Gray Ogre
      attack {name} | Hill Giant blocks {name}; Gray Ogre blocks {name}
      = {name} +1/+1 1
    """)


# ---- What {X} is ----


@pytest.mark.parametrize(
    ("x", "value"),
    [
        ("the number of creatures you control", "Count(All([Type(Creature), ControlledBy(You)]))"),
        ("~'s power", "Power(This)"),
    ],
)
def test_unless_they_pay_x(x: str, value: str) -> None:
    ron = meaning(
        f"Sacrifice ~: Counter target spell unless its controller pays {{X}}, where X is {x}."
    )
    assert f"cost: [Generic({value})]" in ron
    assert "{X}" not in ron


def test_x_is_what_the_text_says() -> None:
    name = new(
        "Test Rebuff",
        "Counter target spell unless its controller pays {X}, where X is the number of creatures "
        "you control.",
        "Instant",
    )
    # With one land left the opponent can't pay for two creatures, with two left it can.
    for lands, life, answer in ((2, 20, ""), (3, 18, "; yes")):
        play(f"""
          me: Hill Giant; Gray Ogre
          me hand: {name}
          opp hand: Shock
          opp lands: {lands} Mountain
          opp cast Shock -> me ...
          cast {name} -> Shock{answer}
          = me life {life}
        """)


# ---- "Until end of turn, A and B" ----


@pytest.mark.parametrize(
    ("time", "until"),
    [("Until end of turn", ""), ("Until your next turn", ", until: NextTurn(You)")],
)
def test_the_time_is_for_all_of_the_sentence(time: str, until: str) -> None:
    ron = meaning(
        f"{time}, creatures you control get +1/+0 and lands you control gain hexproof.", "Sorcery"
    )
    assert "Forever" not in ron
    assert f"does: [Gain([Keyword(Hexproof)])]{until})" in ron
