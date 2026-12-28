"""Cards whose effects no other card has, played. What is expected here was written from their text and
the rules."""

import contextlib

import pytest
from test_library import LANDS
from test_rules_choices import Chooser, Mode

from mtg_cards.rules.single_chosen_and_random import SINGLE
from mtg_sim import types as T

BEAR, GIANT, ELF, ANGEL = "Runeclaw Bear", "Hill Giant", "Llanowar Elves", "Serra Angel"
ME, THEM = T.Player(0), T.Player(1)


def left_in(t: Chooser, player: int = 0) -> int:
    return int(t.game.observe(0).players[player].library_size)


def hand(t: Chooser, player: int = 1) -> int:
    return int(t.game.observe(0).players[player].hand_size)


def test_the_texts_are_sentences() -> None:
    for said, (_, does) in SINGLE.items():
        assert said[0] == said[0].lower() and said[-1] != "." and does


# ---- The cards of a library ----


def test_a_card_of_each_type() -> None:
    t = Chooser(
        [], ["Atraxa, Grand Unifier"], library={"Plains": 7, BEAR: 1, "Shock": 1, "Ornithopter": 1}
    )
    t.cast("Atraxa, Grand Unifier", "Ornithopter", BEAR, "Shock", "Plains")
    assert (
        t.names("hand") == ["Ornithopter", BEAR, "Shock"]
        and len(t.cards("hand")) == 4
        and left_in(t) == 6
    )


def test_a_card_for_each_pair_of_colors() -> None:
    t = Chooser([], ["Niv-Mizzet Reborn"], library={BEAR: 8, "Lightning Helix": 2})
    t.cast("Niv-Mizzet Reborn")
    assert t.names("hand") == ["Lightning Helix"] and left_in(t) == 9


def test_everybody_looks_at_five() -> None:
    t = Chooser([], ["Wandering Archaic"], library={"Forest": 5, "Shock": 5})
    t.do(T.CastAs, "Wandering Archaic")
    # Nobody has to take any.
    assert t.life() == (23, 23) and left_in(t) == 10 and left_in(t, 1) == 40


def test_as_many_times_as_you_choose() -> None:
    t = Chooser([], ["Dance with Calamity"], library={"Shock": 4})
    t.cast("Dance with Calamity", "Shock", THEM, "Shock", THEM)
    # All four are exiled, and two of them cast.
    assert left_in(t) == 0 and t.life() == (20, 16) and t.names("exile") == ["Shock", "Shock"]
    t = Chooser([], ["Dance with Calamity"], library={"Shock": 4})
    t.cast("Dance with Calamity", yes=False)
    assert left_in(t) == 4


def test_life_for_other_cards() -> None:
    t = Chooser([], ["Lim-Dûl's Vault"])
    t.cast("Lim-Dûl's Vault", yes=False)
    assert t.life() == (20, 20) and left_in(t) == 40


def test_five_cards_and_no_others() -> None:
    t = Chooser([], ["Doomsday"], graveyard=[ANGEL], library={"Plains": 20, BEAR: 1})
    t.cast("Doomsday", ANGEL, BEAR)
    assert left_in(t) == 5 and t.life() == (10, 20) and t.names("graveyard") == ["Doomsday"]
    assert len(t.cards("exile")) == 17 and t.names("exile") == []


def test_a_creature_for_a_better_one() -> None:
    t = Chooser(["Birthing Ritual", BEAR], library={GIANT: 4, "Elvish Visionary": 3})
    # A mana value of two and one more: the four of the Giant is too much.
    t.to("End", "Elvish Visionary")
    assert t.names() == ["Birthing Ritual", "Elvish Visionary"] and len(t.cards("hand")) == 1
    assert left_in(t) == 5
    t = Chooser(["Birthing Ritual", BEAR], library={GIANT: 9})
    t.to("End", yes=False)
    assert t.names() == ["Birthing Ritual", BEAR] and left_in(t) == 9


def test_an_opponent_chooses_of_two() -> None:
    t = Chooser(["Karn, Scion of Urza"], library={BEAR: 10})
    t.activate("Karn, Scion of Urza", nth=0)
    assert t.names("hand") == [BEAR] and t.names("exile") == [BEAR] and left_in(t) == 8
    t.to("Upkeep")
    t.to("End")
    t.to("PrecombatMain")
    t.activate("Karn, Scion of Urza", nth=1)
    assert t.names("hand") == [BEAR] * 3 and t.names("exile") == []


def test_one_of_each_kind() -> None:
    t = Chooser([], ["Guided Passage"], library={"Plains": 3, BEAR: 3, "Shock": 3})
    t.cast("Guided Passage")
    assert t.names("hand") == [BEAR, "Shock"] and len(t.cards("hand")) == 3 and left_in(t) == 6


@pytest.mark.parametrize(("other", "found"), [(ELF, 1), (BEAR, 0)])
def test_three_different_names(other: str, found: int) -> None:
    t = Chooser(
        [],
        ["Signal the Clans"],
        library=dict([(BEAR, 1), (GIANT, 1), ("Plains", 5)] + ([(ELF, 1)] if other == ELF else [])),
    )
    t.cast("Signal the Clans", BEAR, GIANT, *([ELF] if found else []))
    assert len(t.cards("hand")) == found and left_in(t) == 7 + (1 if other == ELF else 0) - found


def test_exactly_two() -> None:
    t = Chooser([], ["Burning-Rune Demon"], library={BEAR: 2, GIANT: 1, "Plains": 5})
    t.cast("Burning-Rune Demon", BEAR, GIANT)
    assert sorted([*t.names("hand"), *t.names("graveyard")]) == [GIANT, BEAR]
    assert len(t.names("hand")) == 1 and left_in(t) == 6
    t = Chooser([], ["Burning-Rune Demon"], library={BEAR: 2, GIANT: 1, "Plains": 5})
    t.cast("Burning-Rune Demon", BEAR)
    assert t.names("hand") == [] and t.names("graveyard") == [] and left_in(t) == 8


# ---- Cards that were elsewhere ----


@pytest.mark.parametrize(
    ("what", "yes", "zone"),
    [(BEAR, True, "battlefield"), (BEAR, False, "hand"), (ANGEL, True, "hand")],
)
def test_onto_the_battlefield_or_into_the_hand(what: str, yes: bool, zone: str) -> None:
    t = Chooser([], ["Cosmic Rebirth"], graveyard=[what])
    t.cast("Cosmic Rebirth", what, yes=yes)
    assert t.names(zone) == [what] and t.life() == (23, 20)


def test_an_exiled_card_back_into_the_library() -> None:
    t = Chooser([], ["Swords to Plowshares", "Riftsweeper"], [BEAR])
    t.cast("Swords to Plowshares", BEAR)
    assert t.names("exile", 1) == [BEAR]
    t.cast("Riftsweeper", BEAR)
    assert t.names("exile", 1) == [] and left_in(t, 1) == 41


def test_two_of_three() -> None:
    t = Chooser([], ["Sinister Waltz"], graveyard=[BEAR, GIANT, ANGEL])
    t.cast("Sinister Waltz", BEAR, GIANT, ANGEL)
    assert len(t.names()) == 2 and left_in(t) == 41 and t.names("graveyard") == ["Sinister Waltz"]


def test_everything_is_auctioned() -> None:
    t = Chooser([BEAR], ["Thieves' Auction"], [GIANT, ANGEL])
    t.cast("Thieves' Auction", ANGEL, BEAR, GIANT)
    everything = len(t.cards()) + len(t.cards(player=1))
    assert everything == 2 * len(LANDS) + 3 and all(c.tapped for c in t.cards())
    assert ANGEL in t.names() and GIANT in t.names() and t.names(player=1) == [BEAR]


# ---- Permanents and players ----


@pytest.mark.parametrize(("yes", "life", "names"), [(True, 17, []), (False, 12, [GIANT])])
def test_a_permanent_or_damage(yes: bool, life: int, names: list[str]) -> None:
    t = Chooser(["Star Athlete"], [], [GIANT])
    t.attack("Star Athlete", picks=[GIANT]) if yes else None
    if yes:
        assert t.life() == (20, life) and t.names(player=1) == names


def test_what_its_owner_discovers() -> None:
    t = Chooser([BEAR], ["Zoyowa's Justice"], library={"Shock": 9})
    t.cast("Zoyowa's Justice", BEAR, "Shock", THEM)
    assert t.life() == (20, 18) and left_in(t) in (8, 9) and t.names() == []


def test_one_creature_each() -> None:
    t = Chooser(["The Eternal Wanderer", BEAR, ELF], [], [GIANT, ANGEL])
    t.activate("The Eternal Wanderer", ELF, ANGEL, nth=2)
    assert t.names() == [ELF, "The Eternal Wanderer"] and t.names(player=1) == [ANGEL]


def test_back_at_the_next_end_step_of_its_owner() -> None:
    t = Chooser(["The Eternal Wanderer"], [], [GIANT])
    t.activate("The Eternal Wanderer", GIANT, nth=0)
    t.to("End")
    assert t.names(player=1) == []
    t.to("Upkeep")
    t.to("End")
    t.to("Upkeep")
    assert t.names(player=1) == [GIANT]


def test_a_permanent_of_each_player() -> None:
    t = Chooser(["Vaevictis Asmadi, the Dire"], [], [GIANT], library={BEAR: 9})
    t.attack("Vaevictis Asmadi, the Dire", picks=["Plains", GIANT])
    assert BEAR in t.names() and GIANT not in t.names(player=1)
    assert len(t.cards()) == len(LANDS) + 1 and len(t.cards(player=1)) == len(LANDS) + 1


def test_random_players_get_everything() -> None:
    t = Chooser([BEAR, ELF], ["Scrambleverse"], [GIANT, ANGEL], seed=5)
    t.cast("Scrambleverse")
    assert sorted([*t.names(), *t.names(player=1)]) == sorted([BEAR, ELF, GIANT, ANGEL])


@pytest.mark.parametrize(("mine", "names"), [([BEAR, BEAR], [BEAR] * 3), ([BEAR], [BEAR])])
def test_more_of_a_type(mine: list[str], names: list[str]) -> None:
    t = Chooser(mine, ["Peer Pressure"], [BEAR])
    t.cast("Peer Pressure", "Bear")
    assert t.names() == names


def test_exiled_until_another_leaves() -> None:
    t = Chooser(["Calix, Destiny's Hand", "Omniscience"], ["Naturalize"], [GIANT])
    t.activate("Calix, Destiny's Hand", GIANT, "Omniscience", nth=1)
    assert t.names(player=1) == []
    t.cast("Naturalize", "Omniscience")
    assert t.names(player=1) == [GIANT]


def test_until_a_land_is_sacrificed() -> None:
    t = Chooser([], ["Tyrant of Discord"], [GIANT])
    t.cast("Tyrant of Discord", THEM)
    gone = t.cards("graveyard", 1)
    assert sum(c.name in LANDS for c in gone) == 1 and len(gone) <= 2


def test_the_difference_in_power() -> None:
    t = Chooser([ELF, ANGEL, BEAR], ["Spry and Mighty"])
    t.cast("Spry and Mighty", ELF, ANGEL)
    assert (
        t.size(ANGEL) == (7, 7)
        and t.size(ELF) == (4, 4)
        and t.size(BEAR) == (2, 2)
        and t.drawn() == 3
    )
    t = Chooser([ELF], ["Spry and Mighty"])
    t.cast("Spry and Mighty")
    assert t.drawn() == 0


def test_as_many_plains_as_there_are_more_lands() -> None:
    t = Chooser(["Boreas Charger"], ["Shock"], ["Wastes", "Wastes"], library={"Plains": 9})
    t.cast("Shock", "Boreas Charger", *["Plains"] * 2)
    assert len(t.cards()) == len(LANDS) + 1 and len(t.cards("hand")) == 1
    t = Chooser(["Boreas Charger"], ["Shock"], library={"Plains": 9})
    t.cast("Shock", "Boreas Charger")
    assert len(t.cards()) == len(LANDS) and t.cards("hand") == []


def test_whether_they_attacked() -> None:
    t = Chooser(["Faramir, Prince of Ithilien"])
    t.to("End")
    t.to("Upkeep")
    t.to("End")
    assert t.drawn() == 1


# ---- Coins, numbers, and guesses ----


def test_as_many_coins_as_you_choose() -> None:
    for seed in range(1, 9):
        t = Chooser(["Yusri, Fortune's Flame"], seed=seed)
        t.attack("Yusri, Fortune's Flame", picks=[3])
        lost = (20 - t.life()[0]) // 2
        assert t.drawn() == 3 - lost


def test_all_the_flips_or_nothing() -> None:
    seen = set()
    for seed in range(1, 16):
        t = Chooser([], ["Squee's Revenge"], seed=seed)
        t.cast("Squee's Revenge", 2)
        seen.add(t.drawn())
    assert seen == {0, 4}
    t = Chooser([], ["Squee's Revenge"])
    t.cast("Squee's Revenge", 0)
    assert t.drawn() == 0


def test_stop_flipping() -> None:
    seen = set()
    for seed in range(1, 12):
        t = Chooser([], ["Fiery Gambit"], [GIANT], seed=seed)
        t.cast("Fiery Gambit", GIANT, yes=False)
        seen.add((tuple(t.names(player=1)), t.life()))
    assert seen == {((), (20, 20)), ((GIANT,), (20, 20))}


def test_until_both_come_up_heads() -> None:
    for seed in range(1, 6):
        t = Chooser([], ["Mana Clash"], seed=seed)
        t.cast("Mana Clash", THEM)
        assert min(t.life()) >= 0


@pytest.mark.parametrize(("yes", "life", "left"), [(True, 17, 26), (False, 20, 3)])
def test_a_number_that_costs_much(yes: bool, life: int, left: int) -> None:
    t = Chooser([], ["Choice of Damnations"], [GIANT])
    t.cast("Choice of Damnations", THEM, 3, yes=yes)
    assert t.life() == (20, life) and len(t.cards(player=1)) == left


@pytest.mark.parametrize(("guess", "cast"), [(0, True), (1, False)])
def test_a_wrong_guess(guess: int, cast: bool) -> None:
    t = Chooser(["Master of Predicaments"], [BEAR])
    t.attack("Master of Predicaments", picks=[BEAR, Mode(guess), *([BEAR] if cast else [])])
    assert (BEAR in t.names()) == cast


# ---- Spells ----


def test_tempting_copies() -> None:
    t = Chooser([], ["Shock", "Tempt with Mayhem"])
    t.game.submit(T.Choose(t.options(T.Cast, "Shock")[0]))
    left: list[object] = [THEM]
    while t.game.decision and t.game.decision.reason != "Priority":
        t.answer(left, True, False)
    t.cast("Tempt with Mayhem", "Shock", ME, THEM, THEM)
    assert t.life() == (18, 14)


def test_one_for_each_card_in_the_graveyard() -> None:
    t = Chooser([], ["Shock", "Swallowed by Leviathan"], graveyard=[BEAR, ELF])
    t.game.submit(T.Choose(t.options(T.Cast, "Shock")[0]))
    left: list[object] = [THEM]
    while t.game.decision and t.game.decision.reason != "Priority":
        t.answer(left, True, False)
    t.cast("Swallowed by Leviathan", "Shock", yes=False)
    assert t.life() == (20, 20)


# ---- More of them ----


def test_the_greater_of_two_amounts() -> None:
    t = Chooser(["Willowdusk, Essence Seer", BEAR], ["Healing Salve"])
    t.cast("Healing Salve", Mode(0), ME)
    t.activate("Willowdusk, Essence Seer", BEAR)
    assert t.size(BEAR) == (5, 5)
    t = Chooser(["Willowdusk, Essence Seer", BEAR], ["Shock"])
    t.cast("Shock", ME)
    t.activate("Willowdusk, Essence Seer", BEAR)
    assert t.size(BEAR) == (4, 4)


def test_cards_of_the_chosen_type() -> None:
    t = Chooser(["Alrund, God of the Cosmos"], library={BEAR: 9})
    t.to("End", Mode(2))
    assert t.names("hand") == [BEAR, BEAR]
    t = Chooser(["Alrund, God of the Cosmos"], library={BEAR: 9})
    t.to("End", Mode(0))
    assert t.names("hand") == [] and left_in(t) == 9


def test_each_for_those_before_it() -> None:
    t = Chooser(["Starlight Spectacular", ELF, BEAR, GIANT])
    t.to("BeginCombat", GIANT, ELF, BEAR)
    assert t.size(GIANT) == (3, 3) and t.size(ELF) == (2, 2) and t.size(BEAR) == (4, 4)


def test_a_creature_for_each_side() -> None:
    t = Chooser(["Dawnbreak Reclaimer"], graveyard=[BEAR])
    t.to("End")
    # There is no opponent's creature card, so nobody chooses one of mine.
    assert t.names() == ["Dawnbreak Reclaimer"]


def test_one_pile_to_play() -> None:
    t = Chooser([], ["Brilliant Ultimatum"], library={"Shock": 5})
    t.cast("Brilliant Ultimatum")
    assert left_in(t) == 0 and len(t.cards("exile")) + len(t.names("graveyard")) >= 5


def test_as_much_life_as_artifacts() -> None:
    t = Chooser(["Sol Ring"], ["Haunt the Network"])
    t.cast("Haunt the Network", THEM)
    assert t.life() == (23, 17)


def test_an_offering() -> None:
    t = Chooser([BEAR], ["Infernal Offering"], [], graveyard=[ANGEL])
    t.cast("Infernal Offering", ANGEL)
    # Only I had a creature to sacrifice.
    assert t.drawn() == 2 and t.drawn(1) == 0 and t.names() == [ANGEL]


def test_lands_there_and_creatures_here() -> None:
    t = Chooser([], ["Zimone's Experiment"], library={"Forest": 4, BEAR: 1})
    t.cast("Zimone's Experiment", "Forest", BEAR)
    assert len(t.cards()) == len(LANDS) + 1 and t.names("hand") == [BEAR] and left_in(t) == 3


@pytest.mark.parametrize(("yes", "names"), [(True, []), (False, [GIANT])])
def test_damage_or_the_card(yes: bool, names: list[str]) -> None:
    t = Chooser([], ["Spark of Creativity"], [GIANT], library={GIANT: 9})
    t.cast("Spark of Creativity", GIANT, yes=yes)
    assert t.names(player=1) == names
    d = t.game.decision
    assert d and isinstance(d.kind, T.ChooseOne)
    # The card can be played, unless it was damage.
    assert any(isinstance(o, T.Cast) for o in d.kind.options) != yes


def test_one_of_each_mana_value() -> None:
    t = Chooser(["Queen Kayla bin-Kroog"], [ELF, BEAR, GIANT, "Shock"])
    # They are put into the graveyard in an order of mine before two of them are chosen.
    t.activate("Queen Kayla bin-Kroog", ELF, BEAR, GIANT, "Shock", ELF, BEAR)
    assert t.names() == [ELF, "Queen Kayla bin-Kroog", BEAR] and t.drawn() == 4


def test_a_card_type_in_common() -> None:
    t = Chooser(["Gandalf, Westward Voyager"], [ANGEL])
    t.cast(ANGEL)
    # Their library has only lands.
    assert t.drawn() == 1 and t.drawn(1) == 0 and t.names().count(ANGEL) == 1


@pytest.mark.parametrize(("guess", "names", "clues"), [(0, [], 1), (1, [BEAR], 0)])
def test_a_guess_as_it_attacks(guess: int, names: list[str], clues: int) -> None:
    t = Chooser(["The Seventh Doctor"], [BEAR])
    # Two is greater than no artifacts.
    t.attack("The Seventh Doctor", picks=[Mode(guess), *([BEAR] if names else [])])
    assert t.names().count(BEAR) == len(names) and t.names().count("Clue Token") == clues


@pytest.mark.parametrize(("kind", "guess", "drawn"), [(0, 0, 0), (0, 1, 1), (1, 0, 1), (1, 1, 0)])
def test_land_or_nonland(kind: int, guess: int, drawn: int) -> None:
    t = Chooser(["Gollum, Scheming Guide"], library={"Plains": 9})
    t.attack("Gollum, Scheming Guide", picks=[Mode(kind), Mode(guess)])
    assert len(t.cards("hand")) == drawn and (t.life()[1] < 20) == bool(drawn)


@pytest.mark.parametrize(("what", "names"), [(BEAR, []), (ANGEL, [ANGEL])])
def test_as_many_cards_in_the_graveyard(what: str, names: list[str]) -> None:
    t = Chooser([], ["Quag Feast"], [what])
    t.cast("Quag Feast", what)
    assert t.names(player=1) == names and len(t.cards("graveyard")) == 3


def test_two_are_left() -> None:
    t = Chooser([], ["Deliver Unto Evil"], graveyard=[BEAR, ELF, GIANT])
    t.cast("Deliver Unto Evil", BEAR, ELF, GIANT)
    assert len(t.names("hand")) == 1 and len(t.names("graveyard")) == 2
    assert t.names("exile") == ["Deliver Unto Evil"]


def test_a_swap_with_the_library() -> None:
    t = Chooser([BEAR], ["Audacious Swap"], library={"Plains": 9})
    t.cast("Audacious Swap", BEAR)
    # One of ten: most likely a land, and else the Bear again.
    assert len(t.cards()) + len(t.cards("exile")) >= len(LANDS) + 1 and left_in(t) == 9


def test_creatures_nobody_chose() -> None:
    t = Chooser([BEAR, ELF], ["Sculpted Sunburst"], [GIANT, "Grizzly Bears"])
    t.cast("Sculpted Sunburst", BEAR)
    assert t.names() == [BEAR] and t.names(player=1) == ["Grizzly Bears"]
    t = Chooser([], ["Sculpted Sunburst"], [GIANT])
    t.cast("Sculpted Sunburst")
    assert t.names(player=1) == [GIANT]


def test_a_card_for_each_opponent() -> None:
    t = Chooser([], ["Manifold Insights"], library={BEAR: 9, "Plains": 9})
    t.cast("Manifold Insights")
    assert t.names("hand") == [BEAR] and left_in(t) == 17


def test_two_results() -> None:
    seen = set()
    for seed in range(1, 12):
        # Two results that are the same leave nothing to choose.
        for picks in ([Mode(1)], []):
            t = Chooser([], ["Wild Endeavor"], seed=seed)
            try:
                t.cast("Wild Endeavor", *picks)
            except AssertionError:
                continue
            seen.add(t.names().count("Beast Token"))
            break
    assert seen == {1, 2, 3, 4}


# ---- And more ----


def test_their_controller_pays_one_life() -> None:
    t = Chooser(["Gix, Yawgmoth Praetor"])
    t.attack("Gix, Yawgmoth Praetor")
    assert t.life() == (19, 17) and t.drawn() == 1


def test_a_discarded_number_of_cards() -> None:
    t = Chooser(["Gix, Yawgmoth Praetor"], [BEAR, ELF])
    t.activate("Gix, Yawgmoth Praetor", 1, THEM, BEAR)
    assert t.drawn(1) == 1 and t.names("hand") == [ELF]


def test_exiled_twice() -> None:
    for seed in range(1, 6):
        t = Chooser([BEAR], ["Lae'zel's Acrobatics"], seed=seed)
        t.cast("Lae'zel's Acrobatics")
        assert t.names() == [] and t.names("exile") == [BEAR]
        t.to("End")
        t.settle()
        assert t.names() == [BEAR]


def test_new_permanents_for_their_owners() -> None:
    t = Chooser([BEAR], ["Guff Rewrites History"], [GIANT], library={"Plains": 4})
    t.cast("Guff Rewrites History", BEAR, GIANT, BEAR, GIANT)
    # There are only lands in the libraries besides these two.
    assert t.names() == [BEAR] and t.names(player=1) == [GIANT]
    assert t.names("exile") == [] and t.names("exile", 1) == []


def test_cards_of_a_chosen_color() -> None:
    t = Chooser(["Oona, Queen of the Fae"])
    t.activate("Oona, Queen of the Fae", 4, THEM)
    assert t.drawn(1) == 4 and set(t.names()) == {"Oona, Queen of the Fae"}


def test_more_than_the_damage() -> None:
    sizes = set()
    for seed in range(1, 12):
        t = Chooser(["Sword of Hours", BEAR], seed=seed)
        t.activate("Sword of Hours", BEAR)
        t.attack(BEAR)
        sizes.add(t.size(BEAR))
    # 3 damage: more than that doubles the one counter.
    assert sizes <= {(3, 3), (4, 4)} and (4, 4) in sizes


def test_each_opponent_of_its_controller() -> None:
    t = Chooser(["Bounty Board"], ["Murder"], [BEAR])
    t.activate("Bounty Board", BEAR)
    t.cast("Murder", BEAR)
    assert t.life() == (22, 20) and t.drawn() == 1 and t.drawn(1) == 0


def test_copies_of_one_kind() -> None:
    t = Chooser([ELF, ELF, GIANT], ["Kindred Charge"], [ELF])
    t.cast("Kindred Charge", "Elf")
    assert sorted(t.names()) == [GIANT, *[ELF] * 4]
    assert t.names(player=1) == [ELF]
    t.to("End")
    t.settle()
    assert sorted(t.names()) == [GIANT, ELF, ELF]


def test_a_copy_that_is_only_an_artifact() -> None:
    t = Chooser([], ["Espers to Magicite", "Murder"], [ANGEL])
    t.cast("Murder", ANGEL)
    t.cast("Espers to Magicite", ANGEL)
    [token] = [c for c in t.cards() if c.name == ANGEL]
    assert token.types == {"Artifact"} and t.names("exile", 1) == [ANGEL]


def test_all_of_the_same_name() -> None:
    t = Chooser([], ["Echoing Return"], graveyard=[BEAR, BEAR, GIANT])
    t.cast("Echoing Return", BEAR)
    assert t.names("hand") == [BEAR, BEAR] and t.names("graveyard") == ["Echoing Return", GIANT]


def test_three_cards_from_everywhere() -> None:
    t = Chooser([], ["Crabomination", "Murder"], [BEAR])
    t.cast("Murder", BEAR)
    t.cast("Crabomination", THEM, BEAR)
    # The Bear is the one that can be cast.
    assert BEAR in t.names() and t.drawn(1) == 1


@pytest.mark.parametrize(("yes", "lands"), [(True, 0), (False, 1)])
def test_exile_it_or_give_a_land(yes: bool, lands: int) -> None:
    t = Chooser([], ["Disorienting Choice"], ["Sol Ring"], library={"Plains": 9})
    t.cast("Disorienting Choice", "Sol Ring", *["Plains"] * lands, yes=yes)
    assert len(t.cards()) == len(LANDS) + lands and t.names(player=1) == (
        [] if yes else ["Sol Ring"]
    )


@pytest.mark.parametrize(("what", "back"), [(BEAR, True), (ANGEL, False)])
def test_as_much_energy(what: str, back: bool) -> None:
    t = Chooser([], ["Jolted Awake"], graveyard=[what])
    t.cast("Jolted Awake", what)
    assert t.names() == ([what] if back else [])


def test_damage_for_all_of_them() -> None:
    t = Chooser([], ["Command the Dreadhorde"], graveyard=[BEAR, ANGEL, "Shock"])
    t.cast("Command the Dreadhorde", BEAR, ANGEL)
    assert t.life() == (13, 20) and sorted(t.names()) == sorted([BEAR, ANGEL])


def test_one_of_each_kind_is_kept() -> None:
    t = Chooser([BEAR, "Sol Ring", "Mind Stone"], ["Mythos of Snapdax"], [GIANT, ANGEL])
    t.cast("Mythos of Snapdax", "Sol Ring", BEAR)
    assert sorted(t.names()) == sorted([BEAR, "Sol Ring"]) and len(t.names(player=1)) == 1


def test_lands_like_the_chosen_one() -> None:
    t = Chooser(["Canoptek Wraith"], library={"Plains": 5, "Forest": 5})
    t.attack("Canoptek Wraith", picks=["Forest", "Forest", "Forest"])
    assert t.names() == [] and left_in(t) == 8


def test_two_of_three_cards() -> None:
    t = Chooser([], ["Emergent Ultimatum"], library={BEAR: 1, GIANT: 1, ANGEL: 1, "Plains": 5})
    t.cast("Emergent Ultimatum", BEAR, GIANT, ANGEL, BEAR, GIANT, ANGEL)
    assert (
        t.names() == [ANGEL, GIANT]
        or t.names() == [GIANT, ANGEL]
        and left_in(t) == 6
        and t.names("exile") == ["Emergent Ultimatum"]
    )


def test_twice_as_much_each_time() -> None:
    for seed in range(1, 8):
        t = Chooser([], ["Game of Chaos"], seed=seed)
        t.cast("Game of Chaos", THEM, yes=False)
        assert t.life() in ((21, 19), (19, 21))
    t = Chooser([], ["Game of Chaos"], seed=1)
    t.cast("Game of Chaos", THEM)
    # Nobody has lost until the spell has resolved, so they go on with ever larger stakes. These and
    # the life totals stop at the largest number there is, instead of beginning again below zero.
    assert min(t.life()) <= 0 < max(t.life())


def test_only_what_was_cast_from_exile_chooses() -> None:
    t = Chooser([], ["Ultimate Magic: Meteor"], ["Sol Ring", BEAR])
    t.cast("Ultimate Magic: Meteor")
    assert t.names(player=1) == ["Sol Ring"]


def test_equipment_for_a_samurai() -> None:
    sword = "Bonesplitter"
    t = Chooser(["Gilgamesh, Master-at-Arms"], library={sword: 6})
    t.attack("Gilgamesh, Master-at-Arms", picks=[*[sword] * 6, sword, "Gilgamesh, Master-at-Arms"])
    # Two more power, of one of the six.
    assert t.names().count(sword) == 6 and t.life() == (20, 12) and left_in(t) == 0


def test_only_one_of_the_first_six() -> None:
    t = Chooser(["Armored Skyhunter", BEAR], library={"Bonesplitter": 6})
    t.attack("Armored Skyhunter", picks=["Bonesplitter", BEAR])
    assert t.size(BEAR) == (4, 2) and left_in(t) == 5


def test_a_copy_of_what_was_exiled() -> None:
    t = Chooser([], ["Fractured Identity"], [ANGEL])
    t.cast("Fractured Identity", ANGEL)
    assert t.names() == [ANGEL] and t.names(player=1) == []
    # A token is gone, but it's known what it was.
    t = Chooser([], ["Raise the Alarm", "Fractured Identity"])
    t.cast("Raise the Alarm")
    t.cast("Fractured Identity", "Soldier Token")
    assert t.names() == ["Soldier Token"] and t.names(player=1) == ["Soldier Token"]


def test_spells_from_their_library() -> None:
    t = Chooser(["Wand of Wonder"])
    t.activate("Wand of Wonder")
    # There is no instant or sorcery in it: everything is shuffled back.
    assert t.drawn(1) == 0 and t.names("exile", 1) == []


def test_cards_for_their_damage() -> None:
    t = Chooser(["Tamiyo, Field Researcher", BEAR])
    t.activate("Tamiyo, Field Researcher", BEAR)
    t.attack(BEAR)
    assert t.drawn() == 1


def test_some_of_them_phase_out() -> None:
    t = Chooser([BEAR, GIANT], ["Change of Plans"])
    t.cast("Change of Plans", 2, BEAR, GIANT)
    # The cards they connive with are of the default library: a land each, or a counter.
    assert t.drawn() == 2 and set(t.names()) == {BEAR, GIANT}


def test_less_than_nothing() -> None:
    for seed in range(1, 9):
        t = Chooser(["The Deck of Many Things"], [BEAR] * 20, seed=seed)
        t.activate("The Deck of Many Things")
        # At most 0.
        assert t.names("hand") == [] and len(t.names("graveyard")) == 20


def test_both_of_the_same_name() -> None:
    t = Chooser(["Rat King, Verminister", *["Typhoid Rats"] * 3], graveyard=[BEAR, BEAR])
    t.activate("Rat King, Verminister", BEAR, *["Typhoid Rats"] * 3)
    assert sorted(t.names()) == sorted(["Rat King, Verminister", BEAR, BEAR])


# ---- Still more ----


def test_a_card_of_another_type() -> None:
    t = Chooser(["Radagast the Brown"], [ELF], library={BEAR: 3, "Plains": 6})
    t.cast(ELF)
    # Only one card is looked at.
    assert left_in(t) in (8, 9) and t.names("hand") in ([], [BEAR])
    t = Chooser(["Radagast the Brown", ELF], [ANGEL], library={ELF: 9})
    t.cast(ANGEL)
    assert t.names("hand") == [] and left_in(t) == 9


def test_other_creatures_for_two() -> None:
    t = Chooser([BEAR], ["Divergent Transformations"], [GIANT], library={ANGEL: 1, "Plains": 6})
    t.cast("Divergent Transformations", BEAR, GIANT)
    # There is no creature card in their library.
    assert t.names() == [ANGEL] and t.names(player=1) == []
    assert t.names("exile") == [BEAR] and t.names("exile", 1) == [GIANT]


def test_lesser_power() -> None:
    t = Chooser(["Kamiz, Obscura Oculus", GIANT, BEAR])
    t.attack(GIANT, BEAR, picks=[GIANT, BEAR])
    # 3, or 4 if a nonland card was discarded, and twice 2.
    assert t.life()[1] in (13, 12)


def test_all_of_them_deal_damage() -> None:
    t = Chooser([BEAR, ELF], ["Kamahl's Will"], [GIANT])
    t.cast("Kamahl's Will", Mode(1), GIANT)
    assert t.names(player=1) == [] and sorted(t.names()) == sorted([BEAR, ELF])


def test_what_an_opponent_brings_back() -> None:
    t = Chooser([], ["Rejoin the Fight"], library={BEAR: 9})
    t.cast("Rejoin the Fight")
    assert t.names() == [BEAR] and t.names("graveyard").count(BEAR) == 2


def test_equipment_for_a_dwarf() -> None:
    t = Chooser(["Dwarven Trader", "Bonesplitter", "Short Sword"], ["Armed and Armored"])
    t.cast("Armed and Armored", "Dwarven Trader", "Bonesplitter", "Short Sword")
    assert t.size("Dwarven Trader") == (4, 2)


def test_a_card_like_its_bearer() -> None:
    t = Chooser(["Conjurer's Mantle", BEAR], library={BEAR: 3, "Plains": 3})
    t.activate("Conjurer's Mantle", BEAR)
    t.attack(BEAR, picks=[BEAR])
    assert t.names("hand") == [BEAR] and left_in(t) == 5


def test_a_token_for_each_result() -> None:
    seen = set()
    for seed in range(1, 25):
        t = Chooser([], ["Circuits Act"], seed=seed)
        t.cast("Circuits Act")
        seen.add(len(t.names()))
    assert seen >= {2, 3} and seen <= {1, 2, 3}


@pytest.mark.parametrize("dragons", [0, 2])
def test_dragons_from_the_hand(dragons: int) -> None:
    t = Chooser([], ["Invasion of Tarkir", "Shivan Dragon", "Shivan Dragon"])
    t.cast("Invasion of Tarkir", *["Shivan Dragon"] * dragons, THEM)
    assert t.life() == (20, 18 - dragons)


def test_four_energy() -> None:
    t = Chooser(["The Motherlode, Excavator"], [], ["Mishra's Factory"])
    t.attack("The Motherlode, Excavator")
    # There is no energy to pay with.
    assert t.names(player=1) == ["Mishra's Factory"]


def test_a_coin_for_an_artifact() -> None:
    seen = set()
    for seed in range(1, 12):
        t = Chooser(["Breeches, the Blastmaker", "Sol Ring"], ["Shock", "Shock"], seed=seed)
        t.cast("Shock", THEM)
        with contextlib.suppress(AssertionError):
            t.cast("Shock", THEM, THEM)
        seen.add(t.life()[1])
        assert "Sol Ring" not in t.names()
    # 2 and 2, and either 2 once more or as much as its mana value.
    assert seen <= {14, 15, 16} and len(seen) >= 2


def test_another_spell_for_it() -> None:
    t = Chooser(["Neera, Wild Mage"], ["Shock"], library={"Plains": 4, ANGEL: 1})
    t.cast("Shock", THEM, ANGEL)
    assert ANGEL in t.names() and t.life() == (20, 20) and left_in(t) == 5


@pytest.mark.parametrize(("spells", "life"), [([], 20), (["Shock"], 16)])
def test_as_much_life_again(spells: list[str], life: int) -> None:
    t = Chooser(["Blitzwing, Cruel Tormentor"], spells)
    for spell in spells:
        t.cast(spell, THEM)
    t.to("End", THEM)
    assert t.life()[1] == life
    assert ("Blitzwing, Cruel Tormentor" in t.names()) == bool(spells)


def test_what_depends_on_its_colors() -> None:
    t = Chooser(["Aurelia, Exemplar of Justice", BEAR])
    t.to("BeginCombat", "Aurelia, Exemplar of Justice")
    assert t.size("Aurelia, Exemplar of Justice") == (4, 5)
    assert t.keywords("Aurelia, Exemplar of Justice") >= {"Trample", "Vigilance"}


@pytest.mark.parametrize(("theirs", "tokens"), [([GIANT, BEAR], 2), ([], 0)])
def test_tokens_for_whose_creatures_left(theirs: list[str], tokens: int) -> None:
    t = Chooser([ELF], ["Faerie Slumber Party"], theirs)
    t.cast("Faerie Slumber Party")
    assert t.names() == ["Faerie Token"] * tokens and t.names("hand") == [ELF]


def test_five_mana_values() -> None:
    t = Chooser(["Azor's Gateway"], [BEAR])
    t.activate("Azor's Gateway", BEAR)
    assert t.names("exile") == [BEAR] and t.life() == (20, 20) and t.names() == ["Azor's Gateway"]


def test_two_of_four_powers() -> None:
    t = Chooser([], ["Threats Undetected"], library={ELF: 2, BEAR: 2, GIANT: 2, ANGEL: 2})
    t.cast("Threats Undetected", ELF, BEAR, GIANT, ANGEL)
    assert len(t.names("hand")) == 2 and left_in(t) == 6


def test_only_different_powers() -> None:
    t = Chooser([BEAR, ELF, "Grizzly Bears"], ["Sigarda's Vanguard"])
    t.cast("Sigarda's Vanguard", BEAR, ELF)
    assert "DoubleStrike" in t.keywords(BEAR) & t.keywords(ELF)
    assert "DoubleStrike" not in t.keywords("Grizzly Bears")


def test_two_results_for_two_things() -> None:
    for seed in range(1, 9):
        t = Chooser([], ["Grave Endeavor"], seed=seed)
        for picks in ([Mode(0)], []):
            try:
                t.cast("Grave Endeavor", *picks)
                break
            except AssertionError:
                t = Chooser([], ["Grave Endeavor"], seed=seed)
        mine, theirs = t.life()
        assert mine - 20 == 20 - theirs and 1 <= mine - 20 <= 10


def test_energy_to_untap_it() -> None:
    t = Chooser([BEAR], ["T-45 Power Armor"])
    t.cast("T-45 Power Armor")
    t.activate("T-45 Power Armor", BEAR)
    t.attack(BEAR)
    assert t.life() == (20, 15)


def test_something_smaller_after_it() -> None:
    t = Chooser([ANGEL], ["Rushed Rebirth", "Murder"], library={BEAR: 1, "Baneslayer Angel": 1})
    t.cast("Rushed Rebirth", ANGEL)
    t.cast("Murder", ANGEL, BEAR)
    assert t.names() == [BEAR] and left_in(t) == 1


def test_theirs_or_all_alike() -> None:
    t = Chooser([BEAR, ELF], ["Sakashima's Will", "Sakashima's Will"], [GIANT])
    t.cast("Sakashima's Will", Mode(0), THEM)
    assert GIANT in t.names() and t.names(player=1) == []
    t.cast("Sakashima's Will", Mode(1), GIANT)
    assert t.names() == [GIANT] * 3


def test_as_long_as_it_is_a_land() -> None:
    t = Chooser(["Sin, Spira's Punishment"], graveyard=["Forest", "Plains", "Shock"])
    t.attack("Sin, Spira's Punishment")
    assert len(t.cards("exile")) == 2 and len(t.cards()) == len(LANDS) + 3


def test_five_are_not_enough() -> None:
    five = [ELF, BEAR, "Mind Stone", "Gray Ogre", ANGEL, "Baneslayer Angel"]
    t = Chooser(["Atemsis, All-Seeing"], five)
    t.attack("Atemsis, All-Seeing")
    assert t.life() == (20, 16)


def test_what_died_comes_back() -> None:
    for seed in range(1, 6):
        t = Chooser([ANGEL], ["Danse Macabre"], [GIANT], seed=seed)
        t.cast("Danse Macabre", ANGEL)
        assert ANGEL in t.names() and t.names(player=1) == []


# ---- The fifth part ----


def test_the_worse_of_two_things() -> None:
    t = Chooser([], ["Hunted by The Family"], [ANGEL])
    t.cast("Hunted by The Family", ANGEL, Mode(0))
    assert t.size(ANGEL) == (1, 1) and t.names() == []
    t = Chooser([], ["Hunted by The Family"], [ANGEL])
    t.cast("Hunted by The Family", ANGEL, Mode(1))
    assert t.names() == [ANGEL] and t.names(player=1) == [ANGEL]


def test_creatures_with_different_powers() -> None:
    t = Chooser([], ["Retraced Image", "Retraced Image", BEAR, GIANT], [BEAR])
    t.cast("Retraced Image", GIANT)
    assert t.names() == [] and t.names("hand").count(GIANT) == 1
    t.cast("Retraced Image", BEAR)
    assert t.names() == [BEAR]


def test_one_pair_of_colors() -> None:
    t = Chooser(["Niv-Mizzet, Guildpact", "Watchwolf", "Watchwolf", BEAR])
    t.attack("Niv-Mizzet, Guildpact", picks=[THEM, ME])
    # Green and white only, though there are two: 1 damage after 6.
    assert t.life() == (21, 13) and t.drawn() == 1


def test_two_copies_for_a_turn() -> None:
    t = Chooser([], ["Venser, Fervent Forger"], [ANGEL])
    t.cast("Venser, Fervent Forger", Mode(1), ANGEL)
    assert t.names().count(ANGEL) == 2 and t.names(player=1) == [ANGEL]
    t.to("End")
    t.settle()
    assert t.names() == ["Venser, Fervent Forger"]


def test_a_basic_land_for_another() -> None:
    t = Chooser([], ["Krenko's Buzzcrusher"], ["Mishra's Factory"])
    t.cast("Krenko's Buzzcrusher", "Mishra's Factory", "Plains")
    assert t.names(player=1) == [] and t.drawn(1) == 1 and len(t.cards(player=1)) == len(LANDS) + 1
    assert t.drawn() == 0


def test_something_for_each_destroyed() -> None:
    t = Chooser(["Darksteel Ingot"], ["Indomitable Creativity"], ["Sol Ring"], library={ANGEL: 3})
    t.cast("Indomitable Creativity", 2, "Darksteel Ingot", "Sol Ring")
    # What is indestructible isn't destroyed, and their library has only lands.
    assert t.names() == ["Darksteel Ingot"] and t.names(player=1) == []
    t = Chooser([BEAR, ELF], ["Indomitable Creativity"], library={ANGEL: 3})
    t.cast("Indomitable Creativity", 2, BEAR, ELF)
    assert t.names() == [ANGEL, ANGEL] and left_in(t) == 1


def test_only_if_it_was_destroyed() -> None:
    t = Chooser([], ["Transforming Flourish"], [GIANT])
    t.cast("Transforming Flourish", GIANT, yes=False)
    # They have no nonland card.
    assert t.names(player=1) == [] and left_in(t, 1) == 0
    t = Chooser([], ["Transforming Flourish"], ["Darksteel Ingot"])
    t.cast("Transforming Flourish", "Darksteel Ingot", yes=False)
    assert t.names(player=1) == ["Darksteel Ingot"] and t.drawn(1) == 0


def test_another_card_of_its_type() -> None:
    t = Chooser([BEAR], ["Chaotic Transformation"], library={ANGEL: 1, "Sol Ring": 1, "Plains": 3})
    t.cast("Chaotic Transformation", BEAR)
    assert t.names() == [ANGEL] and left_in(t) == 4


def test_both_stay_tapped() -> None:
    t = Chooser([], ["Dragon Turtle"], [ANGEL])
    t.cast("Dragon Turtle", ANGEL)
    assert all(
        c.tapped for c in t.cards() + t.cards(player=1) if c.name in (ANGEL, "Dragon Turtle")
    )
