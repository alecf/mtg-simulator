"""Cards that move between zones: rarer wordings, and choices that are judged together.

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from combat_texts import meaning, new, refused

from mtg_playtest import script


def play(lines: str) -> None:
    """One game in the language of the cards' tests."""
    (test,) = script.tests_in("- game\n" + lines)
    assert script.run(test) is None


# ---- Several that have to fit together ----


def test_all_from_one_graveyard() -> None:
    """[CR 601.2c, 608.2b]"""
    name = new("Test Feast", "Exile up to two target cards from a single graveyard.", "Instant")
    play(f"""
      me hand: {name}
      me graveyard: Shock
      opp graveyard: Memnite; Hill Giant
      cast {name} -> Memnite; Hill Giant
      = opp graveyard none
      = me graveyard has Shock
    """)
    assert "together: [SamePlayer]" in meaning(
        "{T}: Exile up to three target cards from a single graveyard."
    )


def test_total_mana_value() -> None:
    name = new(
        "Test March",
        "Return any number of target creature cards with total mana value 4 or less from your "
        "graveyard to the battlefield.",
        "Sorcery",
    )
    play(f"""
      me hand: {name}
      me graveyard: Runeclaw Bear; Grizzly Bears; Hill Giant
      cast {name} -> Runeclaw Bear; Grizzly Bears
      = me board Grizzly Bears; Runeclaw Bear
      = me graveyard Hill Giant; {name}
    """)
    # Nothing at all is any number as well.
    play(f"""
      me hand: {name}
      me graveyard: Hill Giant
      cast {name}
      = me board none
    """)


def test_search_for_different_names() -> None:
    ron = meaning(
        "Search your library for up to two creature cards with different names, reveal them, put "
        "them into your hand, then shuffle.",
        "Sorcery",
    )
    for said in ("max: N(2)", "together: [DifferentNames]", "reveal: true"):
        assert said in ron
    ron = meaning(
        "Search your library for any number of creature cards with total mana value 6 or less, put "
        "them onto the battlefield, then shuffle.",
        "Sorcery",
    )
    assert "together: [Total(ManaValue, Le, N(6))]" in ron
    # One card can't differ from itself.
    refused(
        "Search your library for a creature card with different names, put it into your hand, then "
        "shuffle.",
        "Sorcery",
    )


def test_a_search_in_parts() -> None:
    """[CR 701.23h]"""
    name = new(
        "Test Convergence",
        "Search your library for a red card, a green card, and an artifact card. Reveal those "
        "cards, put them into your hand, then shuffle.",
        "Sorcery",
    )
    play(f"""
      me hand: {name}
      me library: Shock; Runeclaw Bear; Memnite
      cast {name} -> Shock; Runeclaw Bear; Memnite
      = me hand Shock; Runeclaw Bear; Memnite
    """)


# ---- Cards that were discarded ----


def test_exile_what_you_discarded() -> None:
    """[CR 400.7]"""
    name = new(
        "Test Construct",
        "Whenever you discard a card, you may exile that card from your graveyard. If you do, you "
        "may play that card this turn.",
        "Artifact Creature — Bear",
    )
    out = new("Test Rummage", "Discard a card.", "Sorcery")
    play(f"""
      me: {name}
      me hand: {out}; Memnite; Island
      cast {out} -> Memnite; yes
      = me exile Memnite
      = me can cast Memnite
      cast Memnite
      = me board Memnite; {name}
    """)
    play(f"""
      me: {name}
      me hand: {out}; Memnite; Island
      cast {out} -> Memnite; no
      = me exile none
      = me graveyard Memnite; {out}
      = me cant cast Memnite
    """)
    refused("Whenever an opponent discards a card, exile that card from your graveyard.")


# ---- Casting from a graveyard ----


def test_cast_a_target_from_a_graveyard() -> None:
    """[CR 608.2g, 614.6]"""
    name = new(
        "Test Diver",
        "When ~ enters, you may cast target instant or sorcery card from your graveyard. If that "
        "spell would be put into a graveyard, exile it instead.",
    )
    play(f"""
      me hand: {name}
      me graveyard: Shock
      cast {name} -> Shock; Shock; opp
      = opp life 18
      = me exile Shock
      = me graveyard none
    """)
    play(f"""
      me hand: {name}
      me graveyard: Shock
      cast {name} -> Shock
      = opp life 20
      = me graveyard Shock
    """)


# ---- Whole zones ----


def test_exchange_hand_and_graveyard() -> None:
    name = new("Test Infinity", "Exchange your hand and graveyard.\nExile ~.", "Instant")
    play(f"""
      me hand: {name}; Shock; Memnite
      me graveyard: Hill Giant
      cast {name}
      = me hand Hill Giant
      = me graveyard Shock; Memnite
      = me exile {name}
    """)


def test_those_who_shuffle_draw() -> None:
    name = new(
        "Test Worlds",
        "Each player may shuffle their hand and graveyard into their library. Each player who does "
        "draws three cards.",
        "Sorcery",
    )
    play(f"""
      me hand: {name}; Shock
      opp hand: Memnite
      opp graveyard: Hill Giant
      cast {name} -> yes; no
      = me library 28
      = opp hand Memnite
      = opp graveyard Hill Giant
    """)


# ---- What stays exiled ----


def test_cast_what_is_held() -> None:
    """[CR 610.3]"""
    name = new(
        "Test Taker",
        "When ~ enters, exile another target creature or artifact until ~ leaves the battlefield. "
        "You may cast that card for as long as it remains exiled, and mana of any type can be "
        "spent to cast that spell.",
    )
    play(f"""
      me hand: {name}; Shock
      opp: Hill Giant
      cast {name} -> Hill Giant
      = opp exile Hill Giant
      = me can cast Hill Giant
      cast Hill Giant
      = me board Hill Giant; {name}
    """)
    # With mana of any type. [CR 400.7h, 609.4b]
    play(f"""
      me hand: {name}
      me lands: 7 Forest
      opp: Hill Giant
      cast {name} -> Hill Giant
      cast Hill Giant
      = me board Hill Giant; {name}
      = me untapped 1
    """)
    # It comes back to its owner, and then there is nothing to cast.
    play(f"""
      me hand: {name}; Shock
      opp: Hill Giant
      cast {name} -> Hill Giant
      cast Shock -> {name}
      = opp board Hill Giant
      = me cant cast Hill Giant
    """)


def test_its_owner_may_play_it_for_more() -> None:
    name = new(
        "Test Partition",
        "Exile target nonland permanent. For as long as that card remains exiled, its owner may "
        "play it. A spell cast by an opponent this way costs {2} more to cast.",
        "Instant",
    )
    play(f"""
      me hand: {name}
      opp: Hill Giant
      cast {name} -> Hill Giant
      = me cant cast Hill Giant
      to opp main
      opp cast Hill Giant
      = opp board Hill Giant
      = opp untapped 14
    """)
    # Your own costs what it always does.
    play(f"""
      me: Hill Giant
      me hand: {name}
      cast {name} -> Hill Giant
      cast Hill Giant
      = me board Hill Giant
      = me untapped 14
    """)


def test_as_long_as_you_control_it() -> None:
    """[CR 611.2b]"""
    name = new(
        "Test Sergeant",
        "When ~ enters, exile the top card of your library. You may play that card for as long as "
        "you control ~.",
    )
    play(f"""
      me hand: {name}; Shock
      me library: Memnite
      cast {name}
      = me can cast Memnite
      cast Shock -> {name}
      = me cant cast Memnite
      = me exile Memnite
    """)


# ---- Into a library ----


def test_the_owner_puts_it_second_or_last() -> None:
    name = new(
        "Test Cleansing",
        "The owner of target nonland permanent puts it into their library second from the top or on "
        "the bottom.",
        "Sorcery",
    )
    for answer, left in (("yes", "Memnite"), ("no", "Wastes")):
        play(f"""
          me hand: {name}
          opp: Memnite
          opp library: Shock; Island
          cast {name} -> Memnite; {answer}
          = opp top Shock
          to opp main
          = opp hand Shock
          = opp top {left if answer == "yes" else "Island"}
        """)


def test_the_top_creature_card() -> None:
    """[CR 404.2]"""
    name = new(
        "Test Grave",
        "Return the top creature card of your graveyard to the battlefield. That creature gains "
        "haste until end of turn. Exile it at the beginning of the next end step.",
        "Instant",
    )
    play(f"""
      me hand: {name}
      me graveyard: Memnite; Shock
      cast {name}
      = me board Memnite
      = Memnite has haste
      to end
      resolve
      = me exile Memnite
    """)
    play(f"""
      me hand: {name}
      me graveyard: Shock
      cast {name}
      = me board none
    """)


# ---- Sweep, and creatures that would die ----


def test_sweep() -> None:
    name = new(
        "Test Sweep",
        "Return any number of Mountains you control to their owner's hand. ~ deals damage to target "
        "creature equal to twice the number of Mountains returned this way.",
        "Sorcery",
    )
    play(f"""
      me hand: {name}
      me lands: 3 Mountain; Forest
      opp: Hill Giant
      cast {name} -> Hill Giant; Mountain; Mountain
      = me hand 2 Mountain
      = opp board none
    """)
    play(f"""
      me hand: {name}
      me lands: 3 Mountain; Forest
      opp: Hill Giant
      cast {name} -> Hill Giant
      = me hand none
      = opp board Hill Giant
    """)
    refused(
        "Return any number of Mountains you control to their owner's hand. Draw a card for each "
        "Forest returned this way.",
        "Sorcery",
    )


def test_exiled_instead_of_dying() -> None:
    """[CR 614.1a]"""
    name = new(
        "Test Eclipse",
        "All creatures get -2/-2 until end of turn. If a creature an opponent controls would die "
        "this turn, exile it instead.",
        "Sorcery",
    )
    play(f"""
      me: Runeclaw Bear
      me hand: {name}
      opp: Memnite; Hill Giant
      cast {name}
      = opp exile Memnite
      = opp board Hill Giant
      = me graveyard Runeclaw Bear; {name}
    """)


def test_lands_that_stay_tapped() -> None:
    """[CR 611.2c]"""
    name = new(
        "Test Reckoning",
        "You gain 1 life. Lands you control don't untap during your next untap step.",
        "Sorcery",
    )
    play(f"""
      me hand: {name}
      cast {name}
      = me untapped 18
      to opp main
      to my main
      = me untapped 18
    """)


# ---- X that is said later, and what is counted ----


def test_mana_values_in_a_graveyard() -> None:
    name = new(
        "Test Infiltrator",
        "As long as there are three or more mana values among cards in your graveyard, ~ gets "
        "+2/+2.",
    )
    play(f"""
      me: {name}
      me graveyard: Memnite; Shock; Runeclaw Bear
      = {name} 4/4
    """)
    play(f"""
      me: {name}
      me graveyard: Memnite; Shock; Shock; Shock
      = {name} 2/2
    """)


def test_counters_that_were_removed() -> None:
    name = new(
        "Test Bottle",
        "{T}, Remove all charge counters from ~: You gain 2 life for each charge counter removed "
        "this way.",
        "Artifact",
    )
    play(f"""
      me: {name} (charge 3)
      activate {name}
      = me life 26
    """)


def test_draws_but_the_first() -> None:
    """[CR 504.1]"""
    name = new(
        "Test Watcher",
        "Whenever an opponent draws a card except the first one they draw in each of their draw "
        "steps, you gain 1 life.",
    )
    gift = new("Test Gift", "Target player draws two cards.", "Instant")
    play(f"""
      me: {name}
      me hand: {gift}
      to opp main
      = me life 20
      cast {gift} -> opp
      = me life 22
    """)


@pytest.mark.parametrize(
    "text",
    [
        # Whose hand it would be isn't clear with two of them.
        "Return two target permanents to their owners' hands. Then that player discards a card.",
        "Remove a charge counter from ~: You gain 2 life for each charge counter returned this way.",
    ],
)
def test_what_is_not_clear(text: str) -> None:
    refused(text, "Artifact" if text.startswith("Remove") else "Sorcery")


def test_what_was_exiled_with_it_for_any_mana() -> None:
    """[CR 607.2a, 609.4b]"""
    name = new(
        "Test Thief",
        "Whenever ~ deals combat damage to a player, exile the top card of that player's library "
        "face down. You may look at it for as long as it remains exiled.\nYou may play cards "
        "exiled with ~, and you may spend mana as though it were "
        "mana of any color to cast those spells.",
    )
    play(f"""
      me: {name}
      me lands: 4 Forest
      opp library: Shock
      attack {name}
      cast Shock -> opp
      = opp life 16
      = me untapped 3
    """)
