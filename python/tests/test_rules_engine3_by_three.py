"""Cards that say "each", "an opponent" or "that player", where two opponents make a difference.

What is expected here was written from the texts and the rules, not from the definitions.
"""

from test_rules_engine3_three import Three


def turn(t: Three, turns: int, step: str = "PrecombatMain", *picks: str) -> None:
    """To this step, so many turns from now."""
    for _ in range(turns - 1):
        t.until("End")
        t.until("Upkeep")
    t.until("End")
    t.until(step, *picks)


def test_brazen_cannonade() -> None:
    """Both opponents, whichever of them was attacked."""
    t = Three("Brazen Cannonade; Memnite", hand=("Shock", "", ""))
    t.attackers()
    t.answer_exactly({"Attack": [[t.the("Memnite")["id"], {"Player": 1}]]}, "attack the left one")
    t.act("me", "cast", "Shock", "Memnite")
    assert t.life() == [20, 18, 18]


def test_cosmos_charger() -> None:
    """On the turn of either opponent, and only for its controller. [CR 702.143a]"""
    t = Three("Cosmos Charger", hand=("Behold the Multiverse", "Behold the Multiverse", ""))
    turn(t, 2)
    assert t.view()["active"] == 2
    t.act("me", "activate", "Behold the Multiverse")
    assert t.cards_in("exile")[0] == ["Behold the Multiverse"]
    t.turn_to(1)
    assert not t.options(1, "activate", "Behold the Multiverse")


def test_dodecapod() -> None:
    """Any opponent makes it enter, not only the next one."""
    t = Three("", hand=("Dodecapod", "", "Mind Rot"))
    turn(t, 2)
    t.act("right", "cast", "Mind Rot", "me")
    assert t.board("me") == ["Dodecapod"]
    assert t.size("Dodecapod") == "5/5"


def test_evelyn() -> None:
    """The top card of all three libraries, one of which may be played."""
    libraries = ("Memnite", "Ornithopter", "Hill Giant; Ornithopter")
    t = Three("", hand=("Evelyn, the Covetous", "", ""), library=libraries)
    t.act("me", "cast", "Evelyn, the Covetous")
    assert t.cards_in("exile") == [["Memnite"], ["Ornithopter"], ["Hill Giant"]]
    t.act("me", "cast", "Hill Giant")
    assert t.board("me") == ["Evelyn, the Covetous", "Hill Giant"]
    assert not t.options(0, "cast", "Ornithopter")


def test_goliath_hatchery() -> None:
    """One opponent with three poison counters is enough, and it needn't be the next one.
    [CR 207.2c]"""
    t = Three("Goliath Hatchery; Tyrranax Rex", hand=("Caress of Phyrexia", "", ""))
    t.act("me", "cast", "Caress of Phyrexia", "right")
    turn(t, 3, "Draw")
    assert len(t.cards_in("hand")[0]) == 5


def test_keeper_of_the_dead() -> None:
    """Only the opponent with two fewer creature cards, and only what that player controls."""
    graveyards = ("Memnite; Memnite", "Memnite", "Shock")
    boards = ("Keeper of the Dead", "Hill Giant", "Gray Ogre")
    t = Three("", board=boards, graveyard=graveyards)
    t.act("me", "activate", "Keeper of the Dead")
    assert [t.board("left"), t.board("right")] == [["Hill Giant"], []]


def test_oath_of_ghouls() -> None:
    """In each upkeep it is that player who chooses, among those with fewer creature cards."""
    graveyards = ("Memnite", "Ornithopter; Hill Giant", "")
    t = Three("Oath of Ghouls", graveyard=graveyards)
    turn(t, 1, "Draw", "right", "yes", "Hill Giant")
    assert t.cards_in("graveyard") == [["Memnite"], ["Ornithopter"], []]
    turn(t, 1, "Draw")
    assert t.cards_in("graveyard") == [["Memnite"], ["Ornithopter"], []]


def test_psychic_purge() -> None:
    """The one who caused it loses the life, not the other opponent."""
    t = Three("", hand=("Psychic Purge", "", "Mind Rot"))
    turn(t, 2)
    t.act("right", "cast", "Mind Rot", "me")
    assert t.life() == [20, 20, 15]


def test_river_song() -> None:
    """The damage is dealt to the opponent who scried."""
    t = Three("River Song", hand=("", "", "Opt"))
    t.act("right", "cast", "Opt")
    assert t.life() == [20, 20, 17]


def test_river_songs_diary() -> None:
    """The spells of every player, each card in its owner's exile. [CR 406.1]"""
    t = Three("River Song's Diary", hand=("Shock", "Shock", "Shock"))
    for who in ("me", "left", "right"):
        t.act(who, "cast", "Shock", "me")
    assert t.cards_in("exile") == [["Shock"]] * 3


def test_sanctum_lurker() -> None:
    """Each opponent loses 1 life, and you gain 1, not 2."""
    t = Three("Sanctum Lurker; Liliana of the Veil")
    pick = t.options(0, "activate", "Liliana of the Veil")
    assert len(pick) == 3
    t.submit({"Choose": pick[2]})
    t.settle([])
    assert t.life() == [21, 19, 19]


def test_search_for_survivors() -> None:
    """Your graveyard, whoever of the two chooses."""
    graveyards = ("Hill Giant", "Memnite", "Ornithopter")
    t = Three("", hand=("Search for Survivors", "", ""), graveyard=graveyards)
    t.act("me", "cast", "Search for Survivors")
    assert t.board("me") == ["Hill Giant"]
    assert t.cards_in("graveyard")[1:] == [["Memnite"], ["Ornithopter"]]


def test_starving_revenant() -> None:
    """One of the two opponents, as you say. [CR 601.2c]"""
    graveyards = ("; ".join(["Memnite"] * 8), "", "")
    t = Three("Starving Revenant", hand=("Opt", "", ""), graveyard=graveyards)
    t.act("me", "cast", "Opt", "none", "right")
    assert t.life() == [21, 20, 19]


def test_widespread_panic() -> None:
    """The one who shuffled puts back a card, and nobody else."""
    hands = ("Shock", "Rampant Growth; Opt", "Shock")
    t = Three("Widespread Panic", hand=hands)
    turn(t, 1)
    t.act("left", "cast", "Rampant Growth", "Wastes", "Opt")
    assert "Opt" not in t.cards_in("hand")[1]
    assert t.cards_in("hand")[0] == t.cards_in("hand")[2] == ["Shock"]
