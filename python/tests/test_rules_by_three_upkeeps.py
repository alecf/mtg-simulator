"""More single cards that speak of each player or an opponent, played by three.

What is expected here was written from the texts and the rules, not from the definitions.
"""

import test_rules_lines_counters_and_coins as three
import test_rules_lines_damage_and_lands as four
from test_rules_by_three_directions import Trio

import mtg_sim
from mtg_cards import Parser
from mtg_sim import _native

PARSER = Parser([*three.KINDS, *four.KINDS])


def trio(*boards: str, hand: str = "", **more: str | int) -> Trio:
    """A table of three. The engine gets the cards that it doesn't know."""
    said = "\n".join([*boards, hand])
    for name, (types, cost, size, text) in (three.CARDS | four.CARDS).items():
        if name in said and name not in mtg_sim.card_names():
            power, _, toughness = size.partition("/")
            c = {"name": name, "layout": "normal", "type_line": types, "mana_cost": cost}
            c |= {"oracle_text": text}
            c |= {"power": power, "toughness": toughness} if toughness else {}
            _native.add_cards(f"[{PARSER.card(c)}]")
    return Trio(*boards, hand=hand, **more)  # type: ignore[arg-type]


def test_cyclone() -> None:
    t = trio("Cyclone (wind 1); Hill Giant", "Memnite", "Craw Wurm", step="Upkeep")
    t.until("PrecombatMain")
    assert t.life() == [18, 18, 18]
    assert (t.board("left"), t.board("right")) == ([], ["Craw Wurm"])


def test_monsoon() -> None:
    """Only the player whose end step it is."""
    t = trio("Monsoon", "", "", active=1)
    t.until("End")
    assert t.life() == [20, 16, 20]


def test_worms_of_the_earth() -> None:
    """Any player: here the one to the left gives up two lands."""
    t = trio("Worms of the Earth", "", "", step="Upkeep")
    t.until("PrecombatMain", "no", "no", "yes", "no", "no")
    assert t.board("me") == []
    assert (t.lands(), t.life()) == ([20, 18, 20], [20, 20, 20])


def test_worms_of_the_earth_in_anothers_upkeep() -> None:
    t = trio("Worms of the Earth", "", "", step="Upkeep", active=2)
    t.until("PrecombatMain", "no", "yes")
    assert t.board("me") == []
    assert t.life() == [20, 20, 15]


def test_rhystic_circle() -> None:
    t = trio("Rhystic Circle", "", "")
    t.act("me", "activate", "Rhystic Circle", "no", "no", "yes")
    untapped = [sum(not o["tapped"] for o in t.zone(p, "board")) for p in range(3)]
    assert untapped == [20, 20, 19]  # With the Circle.


def test_rhystic_lightning() -> None:
    """The controller of that permanent pays, nobody else."""
    t = trio("", "", "Craw Wurm", hand="Rhystic Lightning")
    t.act("me", "cast", "Rhystic Lightning", "Craw Wurm", "yes")
    assert t.the("Craw Wurm")["damage"] == 2
    assert "right MayPay" in t.asked
    assert "left MayPay" not in t.asked


def test_ley_line() -> None:
    t = trio("Ley Line", "Hill Giant", "Craw Wurm", step="Upkeep", active=1)
    t.until("PrecombatMain", "Craw Wurm", "yes")
    assert t.size("Craw Wurm") == "7/5"
    assert "left Targets" in t.asked


def test_demonic_hordes() -> None:
    t = trio("Demonic Hordes; Maze of Ith", "", "", step="Upkeep", lands="2 Swamp")
    t.until("PrecombatMain", "right", "Maze of Ith")
    assert t.board("me") == ["Demonic Hordes"]
    assert t.the("Demonic Hordes")["tapped"]
    assert "right ChooseObjects" in t.asked


def test_even_the_odds() -> None:
    """Fewer than EACH opponent."""
    t = trio("Memnite", "Hill Giant; Craw Wurm", "Hill Giant", hand="Even the Odds")
    assert t.options(0, "cast", "Even the Odds") == []
    t = trio("", "Hill Giant; Craw Wurm", "Hill Giant", hand="Even the Odds")
    t.act("me", "cast", "Even the Odds")
    assert t.board("me") == ["Soldier"] * 3


def test_call_to_arms() -> None:
    """Only the permanents of the opponent who was chosen are counted."""
    t = trio(
        "Serra Angel", "Goblin Piker", "Grizzly Bears; Craw Wurm; Goblin Piker", hand="Call to Arms"
    )
    t.act("me", "cast", "Call to Arms", "red", "left")
    assert t.size("Serra Angel") == "5/5"
    t = trio(
        "Serra Angel", "Goblin Piker", "Grizzly Bears; Craw Wurm; Goblin Piker", hand="Call to Arms"
    )
    t.act("me", "cast", "Call to Arms", "red", "right")
    assert t.board("me") == ["Serra Angel"]


def test_rogue_skycaptain() -> None:
    t = trio("Rogue Skycaptain (wage 1)", "", "", step="Upkeep", lands="3 Wastes")
    t.until("PrecombatMain", "right")
    assert "Rogue Skycaptain" in t.board("right")


def test_keeper_of_the_beasts() -> None:
    """Only the one with more creatures can be chosen."""
    t = trio("Keeper of the Beasts", "Hill Giant", "Hill Giant; Craw Wurm")
    t.act("me", "activate", "Keeper of the Beasts")
    assert t.board("me") == ["Beast", "Keeper of the Beasts"]
    t = trio("Keeper of the Beasts", "Hill Giant", "")
    assert t.options(0, "activate", "Keeper of the Beasts") == []


def test_skulking_killer() -> None:
    """What the other opponent has doesn't matter."""
    t = trio("", "Craw Wurm", "Hill Giant; Memnite", hand="Skulking Killer")
    t.act("me", "cast", "Skulking Killer", "Craw Wurm")
    assert t.size("Craw Wurm") == "4/2"


def test_shambling_swarm() -> None:
    t = trio("Shambling Swarm", "Craw Wurm", "Hill Giant", hand="Murder")
    t.act("me", "cast", "Murder", "Shambling Swarm", "Craw Wurm", "Hill Giant", "2 to Craw Wurm")
    assert (t.size("Craw Wurm"), t.size("Hill Giant")) == ("4/2", "2/2")
    t.until("Upkeep")
    assert (t.size("Craw Wurm"), t.size("Hill Giant")) == ("6/4", "3/3")


def test_waiting_in_the_weeds() -> None:
    t = trio("", "", "", hand="Waiting in the Weeds", lands="8 Forest")
    t.act("me", "cast", "Waiting in the Weeds")
    assert [t.board(p).count("Cat") for p in ("me", "left", "right")] == [5, 8, 8]


def test_angry_mob() -> None:
    """The Swamps of all opponents, during its controller's turn."""
    t = trio("Angry Mob", "", "")
    assert t.size("Angry Mob") == "10/10"
    t = trio("Angry Mob", "", "", active=1)
    assert t.size("Angry Mob") == "2/2"


def test_turf_war() -> None:
    t = trio("Hill Giant; Maze of Ith", "Karn's Bastion", "Mishra's Factory", hand="Turf War")
    t.act("me", "cast", "Turf War", "Maze of Ith", "Karn's Bastion", "Mishra's Factory")
    t.attack_with(("Hill Giant", "right"))
    assert t.board("me") == ["Hill Giant", "Maze of Ith", "Mishra's Factory", "Turf War"]
    assert t.board("left") == ["Karn's Bastion"]


def test_death_match() -> None:
    """The controller of the creature that entered chooses the target."""
    t = trio("", "Death Match; Memnite", "Hill Giant", hand="Grizzly Bears")
    t.act("me", "cast", "Grizzly Bears", "Hill Giant", "yes")
    assert t.board("right") == []
    assert "me Targets" in t.asked
