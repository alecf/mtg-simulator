"""What is said right after something else: of what was destroyed, copied, tapped or made.

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from test_library import OPPONENT, Table
from test_rules_permanents_and_tokens import PARSER, card, meaning, new

from mtg_cards import Refused
from mtg_sim import types as T

GOBLINS = "Create two 1/1 red Goblin creature tokens."


# ---- Destroyed this way ----


def test_if_an_artifact_is_destroyed_this_way() -> None:
    name = new("Test Smash", "Destroy target artifact or land. If an artifact is destroyed this way, you "
               "gain 3 life.")  # fmt: skip
    for what, life in (("Ornithopter", 23), ("Drifting Meadow", 20)):
        t = Table(hand=[name], theirs=[what])
        t.cast(name, what)
        assert (t.life()[0], t.names(player=1)) == (life, [])


def test_what_can_not_be_destroyed_was_not() -> None:
    """[CR 701.8b]"""
    name = new("Test Smash", "Destroy target artifact or land. If an artifact is destroyed this way, you "
               "gain 3 life.")  # fmt: skip
    t = Table(hand=[name], theirs=["Darksteel Ingot"])
    t.cast(name, "Darksteel Ingot")
    assert (t.life()[0], t.names(player=1)) == (20, ["Darksteel Ingot"])


def test_count_of_what_went_to_the_graveyard() -> None:
    """Tokens go there, too, and what can't be destroyed doesn't. [CR 111.7]"""
    make = new("Test Two", GOBLINS)
    wrath = new("Test Toll", "Destroy all creatures. You gain life equal to the number of creatures put "
                "into a graveyard this way.")  # fmt: skip
    t = Table(["Hill Giant"], [make, wrath], ["Darksteel Myr", "Runeclaw Bear"])
    t.cast(make)
    t.cast(wrath)
    assert (t.life()[0], t.names(), t.names(player=1)) == (24, [], ["Darksteel Myr"])


def test_one_card_comes_back_and_tokens_do_not() -> None:
    make = new("Test Two", GOBLINS)
    raise_ = new("Test Seasons", "Destroy all creatures, then return a creature card put into a graveyard "
                 "this way to the battlefield under your control.")  # fmt: skip
    t = Table(hand=[make, raise_], theirs=["Hill Giant"])
    t.cast(make)
    t.cast(raise_)
    assert (t.names(), t.names(player=1)) == (["Hill Giant"], [])
    t = Table(hand=[make, raise_])
    t.cast(make)
    t.cast(raise_)
    assert t.names() == []


def test_each_controller_gets_one_for_their_own() -> None:
    name = new("Test Terrastodon", "Destroy up to three target noncreature permanents. For each permanent "
               "put into a graveyard this way, its controller creates a 3/3 green Elephant creature "
               "token.")  # fmt: skip
    t = Table(["Mox Pearl"], [name], ["Mox Jet", "Darksteel Ingot"])
    t.cast(name, "Mox Pearl", "Mox Jet", "Darksteel Ingot")
    assert t.names() == ["Elephant Token"]
    assert t.names(player=1) == ["Darksteel Ingot", "Elephant Token"]


def test_all_others_than_those_made() -> None:
    name = new("Test Hour", f"{GOBLINS} Then destroy all other creatures.")
    t = Table(["Hill Giant"], [name], ["Runeclaw Bear"])
    t.cast(name)
    assert (t.names(), t.names(player=1)) == (["Goblin Token"] * 2, [])


# ---- What players have for a while ----


def test_you_gain_hexproof() -> None:
    """[CR 702.11c]"""
    hex_ = new("Test Veil", "You gain hexproof until end of turn.", "Instant")
    for cast in (True, False):
        t = Table(hand=[hex_], their_hand=["Lava Spike"], step="Upkeep", active=1)
        if cast:
            t.game.submit(T.Choose(0))
            t.cast(hex_)
        t.to("PrecombatMain")
        d = t.game.decision
        assert d and d.player == 1 and isinstance(d.kind, T.ChooseOne)
        t.game.submit(T.Choose(t.options(T.Cast, "Lava Spike")[0]))
        seen = t.game.decision
        assert seen
        if isinstance(seen.kind, T.SelectObjects):
            players = [c for c in seen.kind.candidates if isinstance(c, T.Player)]
            assert (T.Player(0) in players) != cast
            assert OPPONENT in players


# ---- Tapped for it ----


def test_tapped_this_way() -> None:
    name = new("Test Tide", "Tap any number of untapped creatures you control. You gain 2 life for each "
               "creature tapped this way.")  # fmt: skip
    for picks, life in ((["Hill Giant", "Runeclaw Bear"], 24), ([], 20)):
        t = Table(["Hill Giant", "Runeclaw Bear"], [name])
        t.cast(name, *picks)
        assert t.life()[0] == life
        assert sum(t.the(n).tapped for n in ("Hill Giant", "Runeclaw Bear")) == len(picks)


# ---- One time for several things ----


def test_the_time_is_said_once() -> None:
    name = new("Test Might", "Until end of turn, target creature gets +2/+2 and gains flying.")
    t = Table(["Hill Giant"], [name])
    t.cast(name, "Hill Giant")
    assert (t.size("Hill Giant"), t.keywords("Hill Giant")) == ((5, 5), {"Flying"})
    t.to("Upkeep")
    assert (t.size("Hill Giant"), t.keywords("Hill Giant")) == ((3, 3), set())


def test_one_after_another() -> None:
    name = new("Test Steal", "Until end of turn, target creature gets -1/-1, up to one other target "
               "creature gets +1/+1.")  # fmt: skip
    t = Table(["Hill Giant"], [name], ["Runeclaw Bear"])
    t.cast(name, "Runeclaw Bear", "Hill Giant")
    assert (t.size("Runeclaw Bear"), t.size("Hill Giant")) == ((1, 1), (4, 4))


def test_others_than_the_target() -> None:
    name = new("Test Rally", "Put a +1/+1 counter on target creature you control. Other creatures you "
               "control get +2/+0 until end of turn.")  # fmt: skip
    t = Table(["Hill Giant", "Runeclaw Bear"], [name], ["Ornithopter"])
    t.cast(name, "Hill Giant")
    sizes = [t.size(n) for n in ("Hill Giant", "Runeclaw Bear", "Ornithopter")]
    assert sizes == [(4, 4), (4, 2), (0, 2)]


# ---- Tokens ----


def test_populate_and_haste() -> None:
    """Nothing happens without a creature token. [CR 701.36a]"""
    make = new("Test Maker", "Create a 1/1 red Goblin creature token.")
    name = new("Test Grow", "Populate. The token created this way gains haste.")
    t = Table(["Hill Giant"], [make, name])
    t.cast(make)
    t.cast(name)
    assert t.names() == ["Goblin Token", "Goblin Token", "Hill Giant"]
    t = Table(["Hill Giant"], [name])
    t.cast(name)
    assert t.names() == ["Hill Giant"]


def test_more_of_those_tokens() -> None:
    name = new("Test Swarm", "Create a 1/1 green Squirrel creature token. If you control an artifact, "
               "instead create three of those tokens.")  # fmt: skip
    for mine, n in (([], 1), (["Ornithopter"], 3)):
        t = Table(mine, [name])
        t.cast(name)
        assert t.names().count("Squirrel Token") == n


def test_copy_of_one_you_choose() -> None:
    name = new("Test Mirror", "Create a token that's a copy of a creature you control.")
    t = Table(["Hill Giant", "Runeclaw Bear"], [name], ["Ornithopter"])
    t.cast(name, "Hill Giant")
    assert t.names() == ["Hill Giant", "Hill Giant", "Runeclaw Bear"]
    t = Table(hand=[name], theirs=["Ornithopter"])
    t.cast(name)
    assert t.names() == []


def test_those_tokens_attack() -> None:
    name = new("Test Bully", "For each opponent, create a 1/1 red Goblin creature token that's tapped and "
               "attacking that player.")  # fmt: skip
    assert "combat: AttackingPlayers(Opponents)" in meaning(
        "For each opponent, create a 1/1 red Goblin creature token that's tapped and attacking that "
        "player."
    )
    t = Table(hand=[name])
    t.cast(name)
    # Nothing attacks when it isn't combat. [CR 508.4]
    assert (t.names(), t.the("Goblin Token").tapped) == (["Goblin Token"], True)


# ---- Copies of cards ----


def test_the_copy_is_cast() -> None:
    """The card stays in exile. [CR 707.12]"""
    name = new("Test Echo", "Exile target instant card from your graveyard. Copy it. You may cast the copy "
               "without paying its mana cost.")  # fmt: skip
    for yes, life in ((True, 17), (False, 20)):
        t = Table(hand=[name], graveyard=["Lightning Bolt"])
        t.cast(name, "Lightning Bolt", *(["Lightning Bolt", OPPONENT] if yes else []))
        assert t.life()[1] == life
        assert t.names("exile") == ["Lightning Bolt"]


# ---- Time ----


def test_suspended_for_a_while() -> None:
    """[CR 702.62a]"""
    name = new("Test Delay", "Exile target creature with two time counters on it. If it doesn't have "
               "suspend, it gains suspend.")  # fmt: skip
    t = Table(hand=[name], theirs=["Hill Giant"])
    t.cast(name, "Hill Giant")
    [gone] = t.cards("exile", 1)
    assert gone.counters["time"] == 2


def test_if_it_is_that() -> None:
    name = new("Test Boon", "Put a +1/+1 counter on target permanent if it's a creature.")
    for what, n in (("Hill Giant", 1), ("Mox Jet", 0)):
        t = Table([what], [name])
        t.cast(name, what)
        assert t.the(what).counters.get("+1/+1", 0) == n


# ---- Face down ----


def test_manifest_twice() -> None:
    """One at a time. [CR 701.40e]"""
    name = new("Test Scout", "Manifest the top two cards of your library.")
    t = Table(hand=[name])
    t.cast(name)
    down = [c for c in t.cards() if c.power == 2 and c.toughness == 2]
    assert (len(down), t.drawn()) == (2, 2)


# ---- One of several kinds ----


def test_one_of_these() -> None:
    name = new("Test Kin", "Tap target creature. If it's a Bear, Giant, or Rat, draw a card.")
    for who, n in (("Hill Giant", 1), ("Runeclaw Bear", 1), ("Ornithopter", 0)):
        t = Table(hand=[name], theirs=[who])
        t.cast(name, who)
        assert t.drawn() == n


def test_as_much_as_a_target_has() -> None:
    name = new("Test Return", "Draw cards equal to the power of target creature you control.")
    t = Table(["Hill Giant"], [name])
    t.cast(name, "Hill Giant")
    assert t.drawn() == 3


def test_a_blink_with_all_targets_sacrificed_later() -> None:
    name = new("Test Frenzy", "Any number of target creatures you control get +2/+0 until end of turn. "
               "Sacrifice them at the beginning of the next end step.")  # fmt: skip
    t = Table(["Hill Giant", "Runeclaw Bear"], [name])
    t.cast(name, "Hill Giant")
    assert t.size("Hill Giant") == (5, 3)
    t.to("End")
    assert t.names() == ["Runeclaw Bear"]


# ---- Refused ----


@pytest.mark.parametrize(
    ("text", "types"),
    [
        # Which of them became that?
        ("Destroy two target creatures. If a creature is destroyed this way, untap it.", "Sorcery"),
        # Nothing was put there.
        ("Draw a card for each creature put into a graveyard this way.", "Sorcery"),
        # Other than which?
        ("Destroy all other creatures.", "Sorcery"),
        ("Draw a card for each creature tapped this way.", "Sorcery"),
        ("Until end of turn, target creature gets +1/+1 and target player gains 1 life.", "Sorcery"),
    ],
)  # fmt: skip
def test_not_clear_enough(text: str, types: str) -> None:
    with pytest.raises(Refused):
        PARSER.card(card(text, types))
