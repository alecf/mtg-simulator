"""What was wrong on cards that the parser had made, found by reading them against their text and
playing them. What is expected was written from their text and the rules."""

from test_audit_read1 import Three, play
from test_library import LANDS, LIBRARY

from mtg_sim import Game, Position, Side
from mtg_sim import types as T

# ---- Cards that leave themselves out ----


def test_a_dying_card_is_not_another_card_in_the_graveyard() -> None:
    play("""
me: Resplendent Marshal; Serra Angel
opp hand: Doom Blade
opp cast Doom Blade -> Resplendent Marshal
= Serra Angel 4/4
= me graveyard Resplendent Marshal""")


def test_another_card_in_the_graveyard_is_exiled_as_it_dies() -> None:
    play("""
me: Resplendent Marshal; Serra Angel
me graveyard: Restoration Angel
opp hand: Doom Blade
opp cast Doom Blade -> Resplendent Marshal; yes
= Serra Angel 5/5
= me exile Restoration Angel""")


def test_a_treefolk_that_leaves_does_not_return_itself() -> None:
    play("""
me: Deadwood Treefolk
opp hand: Murder
opp cast Murder -> Deadwood Treefolk
= me hand none
= me graveyard Deadwood Treefolk""")


# ---- Cards that went elsewhere ----


# [CR 701.17c]
def test_milled_cards_are_found_in_exile() -> None:
    play("""
me: Rest in Peace
me hand: Cache Grab
me library: Hill Giant; Shock; Shock; Shock
cast Cache Grab -> Hill Giant
= me hand Hill Giant""")


# [CR 701.17c]
def test_a_milled_spell_is_cast_from_exile() -> None:
    play("""
me: The Ur-Sphinx; Rest in Peace
me library: Shock
opp library: Hill Giant
attack The Ur-Sphinx -> Hill Giant
to end
= me board has Hill Giant""")


def test_what_was_not_cast_goes_to_the_bottom() -> None:
    play("""
me hand: Invasion of Alara
me library: Island; Shock; Hill Giant; Forest
cast Invasion of Alara -> none; Shock
= me hand Shock
= me exile none""")


# [CR 303.4i]
def test_an_aura_that_can_not_enchant_it_does_not_enter() -> None:
    play("""
me graveyard: Evershrike
me hand: Wild Growth
activate Evershrike -> 3; Wild Growth
= me exile Evershrike
= me hand Wild Growth""")


def test_an_aura_that_enchants_it_keeps_it() -> None:
    play("""
me graveyard: Evershrike
me hand: Rancor
activate Evershrike -> 3; Rancor
= Evershrike 6/4""")


# ---- Who and what is meant ----


def test_one_color_is_chosen_for_you_and_yours() -> None:
    play("""
me hand: Faith's Shield
me: Hill Giant
me life: 5
opp hand: Shock
cast Faith's Shield -> Hill Giant; red
= opp cast Shock targets opp""")


def test_a_spell_that_targets_only_a_spell_draws() -> None:
    play("""
me: Shiko and Narset, Unified
me hand: Opt; Counterspell
opp hand: Shock
cast Opt
opp cast Shock -> me ...
cast Counterspell -> Shock ...
resolve
= me hand 2 Wastes""")


def test_it_becomes_a_copy_of_the_creature_it_exiled() -> None:
    play("""
me: Hill Giant
me hand: The Master, Formed Anew
cast The Master, Formed Anew -> yes; Hill Giant; Hill Giant
= me board Hill Giant""")


def test_the_next_creature_gets_as_many_counters_as_there_are() -> None:
    play("""
me hand: Communal Brewing; Hill Giant
cast Communal Brewing -> opp
= Communal Brewing ingredient 2
cast Hill Giant
= Hill Giant 5/5""")


def test_it_returns_under_the_chosen_opponents_control() -> None:
    play("""
me: Plague Reaver
me hand: Shock; Opt
activate Plague Reaver
to opp draw
= me graveyard Shock; Opt
= opp board has Plague Reaver""")


class Gambit(Three):
    """Each opponent has a creature, and is asked for it."""

    def __init__(self) -> None:
        sides = [Side(LANDS, hand=["Decoy Gambit"], library=LIBRARY)]
        sides += [Side([*LANDS, "Hill Giant"], library=LIBRARY) for _ in range(2)]
        position = Position(sides, active=2, step="PrecombatMain", turn=6)
        self.game = Game(position, auto_forced=False, check_invariants=True)
        self.asked = []
        self.run("Decoy Gambit")


def test_each_opponent_decides_for_their_own_creature() -> None:
    asked = [p for p, kind in Gambit().asked if isinstance(kind, T.AskYesNo)]
    assert sorted(asked) == [1, 2]
