"""Wordings that the engine had no words for until lately (`mtg_cards.rules.keyword_costs_and_walks`).

What is expected here was written from the text and the rules, not from the definitions.
"""

import json
from typing import Any

import pytest
from test_library import OPPONENT, Table

import mtg_sim
from mtg_cards import Parser, Refused
from mtg_sim import _native
from mtg_sim import types as T

SUBTYPES = ["Bear", "Forest", "Human", "Island", "Mountain", "Pilot", "Plains", "Swamp", "Turtle"]
PARSER = Parser([*SUBTYPES, "Vehicle"])


def card(text: str, types: str, **more: str) -> dict[str, Any]:
    c = {"name": "Test Card", "layout": "normal", "mana_cost": "{0}", "type_line": types}
    if "Creature" in types:
        c |= {"power": "1", "toughness": "1"}
    if "Land" in types:
        c["mana_cost"] = ""
    return c | {"oracle_text": text} | more


def new(name: str, text: str, types: str = "Creature — Human", **more: str) -> str:
    """The engine gets this card, once."""
    if name not in mtg_sim.card_names():
        _native.add_cards(f"[{PARSER.card(card(text, types, name=name, **more))}]")
    return name


def number(t: Table, n: int) -> tuple[int, int]:
    """Choose this number, once it is asked for, and say between which ones it had to be."""
    d = t.game.decision
    assert d and isinstance(d.kind, T.AskNumber), d
    t.game.submit(T.Number(n))
    return d.kind.min, d.kind.max


@pytest.mark.parametrize(
    ("text", "types"),
    [
        # Nothing here has an X.
        ("{1}: Draw a card. X can't be 0.", "Artifact"),
        ("Draw a card. X can't be 0.", "Sorcery"),
        ("Creatures with islandwalk can be blocked as though they didn't have swampwalk.", "Artifact"),
        ("~ crews Vehicles as though its power were greater.", "Creature — Human"),
        ("{T}: Add X mana in any combination of {G} and/or {W}.", "Artifact"),
        ("Add X mana in any combination of {G} and/or {G}.", "Sorcery"),
    ],
)  # fmt: skip
def test_what_is_refused(text: str, types: str) -> None:
    with pytest.raises(Refused):
        PARSER.card(card(text, types))


# ---- X ----


def test_storage_land() -> None:
    text = (
        "This land enters with three storage counters on it.\n{1}, Remove X storage counters from "
        "this land: Add X mana in any combination of {G} and/or {W}."
    )
    name = new("Test Reach", text, "Land")
    t = Table([], [name])
    t.land(name)
    t.game.submit(T.Choose(t.options(T.Activate, name)[0]))
    # There are three counters, and one mana pays for it.
    assert number(t, 2) == (0, 3)
    t.settle()
    assert t.the(name).counters == {"storage": 1}


def test_x_cannot_be_zero() -> None:
    name = new("Test Pump", "{X}: You gain X life. X can't be 0.", "Artifact")
    t = Table([name])
    t.game.submit(T.Choose(t.options(T.Activate, name)[0]))
    assert number(t, 2)[0] == 1
    t.settle()
    assert t.life() == (22, 20)


def test_a_spell_whose_x_cannot_be_zero() -> None:
    name = new("Test Grind", "You gain X life. X can't be 0.", "Sorcery", mana_cost="{X}")
    t = Table([], [name])
    t.game.submit(T.Choose(t.options(T.Cast, name)[0]))
    assert number(t, 1)[0] == 1
    t.settle()
    assert t.life() == (21, 20)


def test_kicked_for_at_least_one() -> None:
    text = (
        "Kicker {X}. X can't be 0.\nWhen this creature enters, if it was kicked, you gain X life."
    )
    name = new("Test Skydiver", text)
    t = Table([], [name])
    t.cast(name)
    assert t.life() == (20, 20)


def test_counters_that_are_all_removed() -> None:
    text = (
        "This artifact enters with three elixir counters on it.\n{T}, Remove all elixir counters "
        "from this artifact: You gain 2 life for each elixir counter removed this way."
    )
    name = new("Test Bottle", text, "Artifact")
    t = Table([], [name])
    t.cast(name)
    t.activate(name)
    assert t.life() == (26, 20)


# ---- As though ----


@pytest.mark.parametrize(("crews", "can"), [("crews Vehicles", True), ("crews", False)])
def test_a_strong_pilot(crews: str, can: bool) -> None:
    says = f"This creature {crews} as though its power were 2 greater." if can else "Vigilance"
    pilot = new(f"Test Pilot {can}", says)
    ship = new("Test Ship", "Crew 3", "Artifact — Vehicle", power="4", toughness="4")
    t = Table([pilot, ship])
    assert bool(t.options(T.Activate, ship)) == can


def test_a_pilot_token() -> None:
    text = (
        "Create a 1/1 colorless Pilot creature token with "
        '"This token saddles Mounts and crews Vehicles as though its power were 2 greater."'
    )
    name = new("Test Recruiting", text, "Sorcery")
    ship = new("Test Ship", "Crew 3", "Artifact — Vehicle", power="4", toughness="4")
    t = Table([ship], [name])
    t.cast(name)
    t.activate(ship)
    assert t.the("Pilot Token").tapped


# ---- Landwalk ----


@pytest.mark.parametrize(("walk", "blocked"), [("Islandwalk", True), ("Forestwalk", False)])
def test_one_landwalk_that_does_not_help(walk: str, blocked: bool) -> None:
    text = "Creatures with islandwalk can be blocked as though they didn't have islandwalk."
    wall, walker = new("Test Undertow", text, "Enchantment"), new(f"Test {walk}", walk)
    # Both players have one land of each kind.
    t = Table([wall, walker], theirs=["Grizzly Bears"])
    seen = False
    while t.game.decision and t.game.observe(0).step != "PostcombatMain":
        d = t.game.decision
        if d.reason == "Attackers":
            t.game.submit(T.Attack({t.the(walker).id: OPPONENT}))
        elif d.reason == "Blockers":
            seen = bool(d.kind.pairs)  # type: ignore[union-attr]
            t.game.submit(T.Block({}))
        else:
            t.game.submit(T.Choose(0))
    assert seen == blocked


def test_losing_one_landwalk() -> None:
    hag = new("Test Hag", "{T}: Target creature loses forestwalk until end of turn.")
    both = new("Test Wanderer", "Forestwalk, islandwalk")
    t = Table([hag, both])
    t.activate(hag, t.the(both).id)
    seen = json.loads(t.game._game.observe(0))["battlefield"]
    [has] = [o["chars"]["abilities"] for o in seen if o["chars"]["name"] == both]
    assert "Island" in str(has) and "Forest" not in str(has)


# ---- Free changes of type ----


def test_an_idol_that_wakes_up_for_nothing() -> None:
    text = "{0}: This artifact becomes a 3/3 Turtle artifact creature until end of turn."
    name = new("Test Idol", text, "Artifact")
    t = Table([name])
    for _ in range(30):
        t.activate(name)
    assert t.size(name) == (3, 3)


# ---- Flashback costs ----


@pytest.mark.parametrize(("stone", "lands"), [(True, 1), (False, 3)])
def test_flashback_for_less(stone: bool, lands: int) -> None:
    text = (
        "Flashback costs you pay cost {2} less. Flashback costs your opponents pay cost {2} more."
    )
    name = new("Test Stone", text, "Artifact")
    spell = new("Test Echo", "You gain 3 life.\nFlashback {3}", "Sorcery")
    t = Table([name] if stone else [], graveyard=[spell])
    t.cast(spell)
    assert t.life() == (23, 20) and t.names("exile") == [spell]
    assert sum(c.tapped for c in t.cards()) == lands
