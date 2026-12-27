"""Mistakes that were found by reading cards against their text, part 3: each kind once."""

import pytest
from combat_texts import meaning, refused

from mtg_playtest import script


def play(lines: str) -> None:
    """One game in the language of the cards' tests."""
    (test,) = script.tests_in("- game\n" + lines)
    assert script.run(test) is None


# ---- A token that has become two ----


# "That token" is all of them when something has doubled it. [CR 614.1a]
@pytest.mark.parametrize("doubled", [False, True])
def test_all_that_were_made_are_sacrificed(doubled: bool) -> None:
    doubling = "; Doubling Season" if doubled else ""
    warriors = 2 if doubled else 1
    play(f"""
    me: War Effort; Hill Giant{doubling}
    attack Hill Giant
    = me count Warrior {warriors}
    to end
    = me count Warrior 0
    = me board has Hill Giant
    """)


@pytest.mark.parametrize(
    "text",
    [
        "When ~ enters, create a 1/1 red Goblin creature token. Sacrifice it at the beginning of the next end step.",
        "When ~ enters, create a 1/1 red Goblin creature token. Sacrifice that token at end of combat.",
        "When ~ enters, create two 1/1 red Goblin creature tokens. Sacrifice them at the beginning of the next end step.",
    ],
)
def test_the_token_is_as_many_as_there_are(text: str) -> None:
    assert "count: N(1000)" in meaning(text)


# ---- Milled, but not into the graveyard ----


# [CR 701.17c]
@pytest.mark.parametrize("resting", ["", "Rest in Peace"])
def test_a_milled_card_is_found_in_exile(resting: str) -> None:
    play(f"""
    me: {resting or "Memnite"}
    me hand: Wasteful Harvest
    me library: Shock; Hill Giant; Shock; Shock; Shock
    cast Wasteful Harvest -> Hill Giant
    = me hand Hill Giant
    """)


def test_only_what_was_put_into_a_graveyard() -> None:
    """Where the text says so, as Stitcher Geralf does."""
    text = (
        "When ~ enters, mill three cards. Return a creature card from your graveyard to your hand."
    )
    assert "In(Exile)" not in meaning(text)


# ---- What has convoked it, and is gone ----


# [CR 608.2i]
def test_what_convoked_it_and_left() -> None:
    play("""
    me lands: 3 Plains
    me: Hill Giant; Craw Wurm
    me hand: Knight-Errant of Eos
    me library: Grizzly Bears; Memnite
    opp hand: Murder
    cast Knight-Errant of Eos ...
    opp cast Murder -> Hill Giant ...
    resolve -> Grizzly Bears
    = me hand Grizzly Bears
    """)
    # The engine counts only those that are there still for a static ability.
    refused("~ enters with two +1/+1 counters on it for each creature that convoked it.")


# ---- An Aura that comes back ----


# [CR 400.7f, 603.6e]
@pytest.mark.parametrize("void", [False, True])
def test_the_aura_comes_back_only_from_the_graveyard(void: bool) -> None:
    play(f"""
    opp: Hill Giant; {"Leyline of the Void" if void else "Memnite"}
    me hand: Angelic Destiny; Murder
    cast Angelic Destiny -> Hill Giant
    cast Murder -> Hill Giant
    = me hand {"none" if void else "Angelic Destiny"}
    """)


# ---- How many have done something ----


# One source is one, however often it deals damage. [CR 608.2i]
def test_three_sources_and_one_source_three_times() -> None:
    play("""
    me: Case of the Burning Masks
    me hand: Pyroclasm
    opp: Hill Giant; Craw Wurm; Gray Ogre
    cast Pyroclasm
    to end
    = me cant activate Case of the Burning Masks
    """)
    play("""
    me: Case of the Burning Masks
    me hand: Shock; Lightning Bolt; Lava Spike
    cast Shock -> opp
    cast Lightning Bolt -> opp
    cast Lava Spike -> opp
    to end
    = me can activate Case of the Burning Masks
    """)


# ---- Everybody discards, and then everybody draws ----


# [CR 101.4]
def test_all_have_discarded_before_anybody_draws() -> None:
    found = meaning(
        "When ~ enters, each player discards any number of cards, then draws that many cards."
    )
    choose, discard, draw = (found.index(x) for x in ("Choose(", "Discard(who: Players", "Draw("))
    assert choose < discard < draw
    play("""
    me hand: Flux; Shock; Memnite
    opp hand: Hill Giant; Shock
    me library: Gray Ogre; Craw Wurm; Opt
    opp library: Swords to Plowshares; Giant Growth
    cast Flux -> Shock; Memnite; Hill Giant
    = me hand Gray Ogre; Craw Wurm; Opt
    = opp hand Shock; Swords to Plowshares
    """)
