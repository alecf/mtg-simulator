"""Mistakes that were found by reading cards against their text: each kind once, so that no rule
makes it again."""

import pytest
from combat_texts import meaning, new, refused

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


# ---- What each player chooses ----


def test_each_player_chooses_a_card_of_their_own() -> None:
    name = new(
        "Test Exhume",
        "Each player puts a creature card from their graveyard onto the battlefield.",
        "Sorcery",
    )
    play(f"""
      me hand: {name}
      me graveyard: Hill Giant; Shock
      opp graveyard: Gray Ogre; Runeclaw Bear
      cast {name} -> Hill Giant; Gray Ogre
      = me board Hill Giant
      = opp board Gray Ogre
    """)


def test_each_player_may_do_all_of_it() -> None:
    name = new(
        "Test Windfall", "Each player may discard their hand and draw seven cards.", "Sorcery"
    )
    play(f"""
      me hand: {name}; Shock
      opp hand: 2 Shock
      cast {name} -> no; yes
      = me hand Shock
      = opp hand 7 Wastes
    """)


@pytest.mark.parametrize(
    "text",
    [
        "Each player may draw up to three cards.",
        "Each opponent may sacrifice a creature and scry 2.",
    ],
)
def test_the_engine_asks_only_one_player(text: str) -> None:
    refused(text, "Sorcery")


# ---- "Its" and "the rest" ----


def test_its_own_power_is_not_that_of_the_card() -> None:
    ron = meaning(
        "Each creature you control with toughness greater than its power assigns combat damage "
        "equal to its toughness rather than its power."
    )
    assert "TougherThanStrong" in ron
    assert "Power(This)" not in ron


def test_a_card_that_was_not_cast_is_one_of_the_rest() -> None:
    name = new(
        "Test Keeper",
        "Reveal cards from the top of your library until you reveal a nonland card with mana value "
        "3 or less. You may cast that card without paying its mana cost. Put all revealed cards "
        "not cast this way on the bottom of your library in a random order.",
        "Sorcery",
    )
    play(f"""
      me hand: {name}
      me library: Island; Gray Ogre; Hill Giant
      cast {name}
      = me top Hill Giant
      = me library 33
    """)


def test_everybody_shuffles_what_they_own() -> None:
    ron = meaning("{T}: Shuffle ~ and target creature into their owners' libraries.")
    assert "Shuffle(who: Each([Owner(This), Owner(Target(0))]))" in ron


# ---- Who and what is meant ----


def test_another_player_is_somebody() -> None:
    name = new(
        "Test Well", "At the beginning of each other player's draw step, that player draws a card."
    )
    play(f"""
      me: {name}
      to opp main
      = opp hand 2 Wastes
      to my main
      = me hand Wastes
    """)


def test_mana_of_any_type_for_a_card_that_became_a_spell() -> None:
    name = new(
        "Test Thief",
        "Exile the top card of target opponent's library. You may cast that card for as long as it "
        "remains exiled, and mana of any type can be spent to cast that spell.",
        "Sorcery",
    )
    play(f"""
      me hand: {name}
      me lands: 4 Swamp; 3 Island; 1 Plains; 1 Forest
      opp library: Hill Giant
      cast {name}
      cast Hill Giant
      = me board Hill Giant
    """)
