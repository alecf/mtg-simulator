"""Mistakes that were found by reading cards against their text, part 8: each kind once."""

import pytest
from test_rules_choices import printed

from mtg_playtest import script


def play(lines: str) -> None:
    """One game in the language of the cards' tests."""
    (test,) = script.tests_in("- game\n" + lines)
    assert script.run(test) is None


# ---- Attacked this turn, but not in this combat ----


# Six mana, of which the attack has saved one. [CR 601.2f]
@pytest.mark.parametrize("spell, lands", [("Own the Day", 5), ("Fast Forward", 4)])
def test_an_attack_counts_after_the_combat(spell: str, lands: int) -> None:
    play(f"""
    me: Memnite
    me hand: {spell}
    me lands: {lands} Mountain
    attack Memnite
    cast {spell}
    = me graveyard {spell}
    """)


# ---- Several that deal damage ----


# It is dealt damage once, by both of them. [CR 603.2c, 608.2c]
def test_several_creatures_deal_their_damage_at_once() -> None:
    play("""
    me: Memnite; Grizzly Bears
    me hand: Band Together
    opp: Fungusaur (+1/+1 4)
    cast Band Together -> Memnite; Grizzly Bears; Fungusaur
    = Fungusaur +1/+1 5
    """)


# What tramples over deals damage to two at once: that is one event. [CR 603.2c]
def test_what_one_creature_deals_to_several_is_dealt_once() -> None:
    play("""
    me: Hidetsugu Consumes All (transformed)
    opp: Memnite
    attack Vessel of the All-Consuming | Memnite blocks Vessel of the All-Consuming
    = Vessel of the All-Consuming +1/+1 1
    """)


# ---- Who crewed it ----


# [CR 608.2i, 702.122c]
def test_a_creature_that_crewed_and_has_died_counts() -> None:
    play("""
    me: Luxurious Locomotive; Grizzly Bears
    me hand: Shock
    activate Luxurious Locomotive -> Grizzly Bears
    cast Shock -> Grizzly Bears
    attack Luxurious Locomotive
    = me count Treasure 1
    """)


# ---- An artifact and a land ----


# [CR 701.21a]
def test_an_artifact_land_is_not_sacrificed_as_both() -> None:
    (test,) = script.tests_in("""- game
    me hand: Structural Collapse
    opp: Darksteel Citadel
    cast Structural Collapse -> opp; Darksteel Citadel; Darksteel Citadel
    = opp graveyard Darksteel Citadel
    """)
    assert "never asked for: Darksteel Citadel" in (script.run(test) or "")


# ---- The card that was exiled ----


# X is about the card in the graveyard, not about the Symbiote. [CR 608.2h]
def test_the_exiled_card_is_not_what_the_second_ability_targets() -> None:
    play("""
    me: Venom, Deadly Devourer
    opp graveyard: Wall of Stone
    activate Venom, Deadly Devourer -> Wall of Stone; Venom, Deadly Devourer
    = Venom, Deadly Devourer 12/12
    """)


# ---- Exiled by the other face ----


# What Jacob Hauken exiled is still exiled with this permanent. [CR 607.1b, 712.15]
def test_the_back_can_use_what_the_front_exiled() -> None:
    play("""
    me: Jacob Hauken, Inspector
    me hand: Craw Wurm
    me lands: 3 Island; 3 Forest
    activate Jacob Hauken, Inspector -> Craw Wurm; yes
    cast Craw Wurm
    = me board has Craw Wurm
    """)


# ---- A token that has become two ----


# [CR 614.1a]
def test_both_copies_are_sacrificed() -> None:
    play("""
    me: Sun-Blessed Guardian (transformed); Doubling Season
    attack Furnace-Blessed Conqueror
    = me count Furnace-Blessed Conqueror 3
    to end
    = me count Furnace-Blessed Conqueror 1
    """)


# ---- Distributed ----


# Each creature gets its counters at once, so there is one more for each of them. [CR 122.6, 614.1a]
def test_counters_are_distributed_at_once() -> None:
    play("""
    me: Vastwood Hydra (+1/+1 3); Memnite; Hill Giant; Hardened Scales
    me hand: Murder
    cast Murder -> Vastwood Hydra; yes; Memnite; 2; Hill Giant
    = Memnite +1/+1 3
    = Hill Giant +1/+1 2
    """)


# ---- Kicked ----


# Multikicker is a kicker, and so is each of two. [CR 702.33c, 702.33d]
@pytest.mark.parametrize(
    "how, buried",
    [
        ("Wolfbriar Elemental -> kicked 2", "Island"),
        ("Wolfbriar Elemental", "none"),
        ("Kavu Titan -> kicked 2", "Island"),
        ("Thornscape Battlemage -> kicked 2; opp", "Island"),
    ],
)
def test_every_kicked_spell_counts(how: str, buried: str) -> None:
    printed("Coralhelm Chronicler")
    play(f"""
    me: Coralhelm Chronicler
    me hand: {how.split(" -> ")[0]}
    me library: 5 Island
    cast {how}
    = me graveyard {buried}
    """)


# ---- Mana of any type ----


# [CR 609.4b]
@pytest.mark.parametrize(
    "mine, theirs, doing",
    [
        ("me hand: Heartless Conscription", "opp", "cast Heartless Conscription"),
        (
            "me hand: Black Cat, Cunning Thief",
            "opp library",
            "cast Black Cat, Cunning Thief -> opp; Craw Wurm; Memnite",
        ),
        ("me: Tinybones, Bauble Burglar", "opp hand", "activate Tinybones, Bauble Burglar"),
    ],
)
def test_any_mana_is_good_for_the_exiled_cards(mine: str, theirs: str, doing: str) -> None:
    play(f"""
    {mine}
    me lands: 16 Swamp
    {theirs}: Craw Wurm; Memnite
    {doing}
    cast Craw Wurm
    = me board has Craw Wurm
    """)


# ---- Planeswalkers that come later ----


# What it changes is what may be done, so later ones count as well. [CR 606.3, 611.2c]
def test_the_chain_veil_is_good_for_later_planeswalkers() -> None:
    play("""
    me: The Chain Veil
    me hand: Chandra, Pyromaster
    activate The Chain Veil
    cast Chandra, Pyromaster
    activate Chandra, Pyromaster -> opp
    activate Chandra, Pyromaster -> opp
    = opp life 18
    """)
