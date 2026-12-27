"""Meld pairs, cards with two faces, and conspiracies, from their Oracle text.

What is expected here was written from the text and the rules, not from the definitions.
"""

import json
from typing import Any

import pytest
from test_library import Table

import mtg_sim
from mtg_cards import Parser, Refused
from mtg_sim import _native

PARSER = Parser(
    [
        "Angel",
        "Aura",
        "Bear",
        "Equipment",
        "Forest",
        "Gideon",
        "Horror",
        "Human",
        "Rat",
        "Saga",
        "Spirit",
        "Vehicle",
    ]
)

Json = dict[str, Any]


def card(name: str, text: str, types: str = "Creature — Bear", **more: Any) -> Json:
    c = {"name": name, "layout": "normal", "type_line": types, "oracle_text": text}
    if "Land" not in types:
        c["mana_cost"] = "{1}{G}"
    if "Creature" in types:
        c |= {"power": "2", "toughness": "2"}
    return c | more


def two(layout: str, front: Json, back: Json) -> Json:
    back.pop("mana_cost", None)
    names = f"{front['name']} // {back['name']}"
    return {"name": names, "layout": layout, "card_faces": [front, back]}


def add(*cards: Json) -> None:
    """The engine gets these, once."""
    known = {*mtg_sim.card_names(), *mtg_sim.conspiracy_names()}
    new = [PARSER.card(c) for c in cards if c["name"].split(" // ")[0] not in known]
    if new:
        _native.add_cards(f"[{', '.join(new)}]")


def kind(d: mtg_sim.Decision) -> Any:
    """What is asked, whatever kind of question it is."""
    return d.kind


def refused(c: Json) -> bool:
    try:
        PARSER.card(c)
    except Refused:
        return True
    return False


# ---- Meld ----

WHOLE = card(
    "Whole Horror", "Trample", "Creature — Horror", power="7", toughness="7", layout="meld"
)
WHOLE.pop("mana_cost")


def pair(text: str, first: str = "Half Rat", second: str = "Half, Bear") -> tuple[Json, Json]:
    one = card(first, text, "Creature — Rat", layout="meld", meld={"with": second, "into": WHOLE})
    other = card(second, "Vigilance", layout="meld", meld={"with": first, "into": None})
    return one, other


def test_meld() -> None:
    add(
        *pair(
            "{1}: If you both own and control this creature and a creature named Half, Bear, exile "
            "them, then meld them into Whole Horror."
        )
    )
    # [CR 701.42a]
    t = Table(["Half Rat", "Half, Bear"])
    t.activate("Half Rat")
    assert t.names() == ["Whole Horror"]
    assert t.size("Whole Horror") == (7, 7)
    # The other one isn't there, or is an opponent's.
    t = Table(["Half Rat"], theirs=["Half, Bear"])
    t.activate("Half Rat")
    assert (t.names(), t.names(player=1)) == (["Half Rat"], ["Half, Bear"])


def test_meld_and_attack() -> None:
    add(
        *pair(
            "Whenever you attack, you gain 1 life. If Fighter Rat and a creature named Fighter, Bear "
            "are attacking, and you both own and control them, exile them, then meld them into Whole "
            "Horror. It enters tapped and attacking.",
            "Fighter Rat",
            "Fighter, Bear",
        )
    )
    t = Table(["Fighter Rat", "Fighter, Bear"])
    t.attack("Fighter Rat", "Fighter, Bear")
    assert t.names() == ["Whole Horror"]
    assert t.life() == (21, 13)
    t = Table(["Fighter Rat", "Fighter, Bear"])
    t.attack("Fighter Rat")
    assert t.names() == ["Fighter Rat", "Fighter, Bear"]
    assert t.life() == (21, 18)


def test_meld_needs_the_right_name() -> None:
    one, _ = pair(
        "{1}: If you both own and control this creature and a creature named Somebody, exile them, "
        "then meld them into Whole Horror."
    )
    assert refused(one)
    del one["meld"]
    assert refused(one)


# ---- Two faces ----


def test_three_life_or_tapped() -> None:
    back = card(
        "Quiet Mire",
        "As this land enters, you may pay 3 life. If you don't, it enters tapped.\n{T}: Add {B}.",
        "Land",
    )
    add(two("modal_dfc", card("Mire Bear", "Vigilance"), back))
    for pays, life in ((True, 17), (False, 20)):
        t = Table(hand=["Mire Bear"])
        play = t.options(mtg_sim.types.PlayLand, "Mire Bear") or t.options(
            mtg_sim.types.PlayBack, "Mire Bear"
        )
        t.game.submit(mtg_sim.types.Choose(play[0]))
        t.settle(yes=pays)
        assert t.the("Quiet Mire").tapped is not pays
        assert t.life()[0] == life


def test_counters_until_it_transforms() -> None:
    front = card(
        "Waiting Egg",
        "{1}: Put a hatchling counter on this creature. Then if there are two or more hatchling "
        "counters on it, remove all of them and transform it.",
    )
    add(two("transform", front, card("Hatched Bear", "Trample", power="5", toughness="5")))
    t = Table(["Waiting Egg"])
    t.activate("Waiting Egg")
    assert t.the("Waiting Egg").counters == {"hatchling": 1}
    t.activate("Waiting Egg")
    assert t.names() == ["Hatched Bear"]
    assert not t.the("Hatched Bear").counters


def test_it_is_not_the_token() -> None:
    front = card(
        "Invited Guests",
        "At the beginning of your end step, create a 1/1 white Human creature token. Then if this "
        "enchantment has one or more invitation counters on it, transform it.\n"
        "{1}: Put an invitation counter on this enchantment.",
        "Enchantment",
    )
    add(two("transform", front, card("Loud Feast", "You have hexproof.", "Enchantment")))
    t = Table(["Invited Guests"])
    t.to("End")
    assert t.names() == ["Human Token", "Invited Guests"]
    t = Table(["Invited Guests"])
    t.activate("Invited Guests")
    t.to("End")
    assert t.names() == ["Human Token", "Loud Feast"]


def test_it_dies_and_is_a_land() -> None:
    front = card(
        "Mortal God",
        "When Mortal God dies, return it to the battlefield tapped and transformed under its "
        "owner's control with two time counters on it.\n{1}, Sacrifice another creature: Draw a "
        "card.\n{2}: This creature gets -2/-2 until end of turn.",
    )
    add(two("transform", front, card("God's Temple", "{T}: Add {W}.", "Land")))
    t = Table(["Mortal God"])
    t.activate("Mortal God")
    assert t.names() == ["God's Temple"]
    temple = t.the("God's Temple")
    assert (temple.tapped, temple.counters) == (True, {"time": 2})


def test_it_transforms_at_the_next_upkeep() -> None:
    front = card(
        "Late Bear",
        "{1}, Sacrifice another creature: Draw a card.\nWhen another creature you control dies, "
        "transform Late Bear at the beginning of the next upkeep.",
    )
    add(two("transform", front, card("Early Bear", "Trample")))
    t = Table(["Late Bear", "Runeclaw Bear"])
    t.activate("Late Bear")
    t.to("End")
    assert t.names() == ["Late Bear"]
    t.to("Upkeep")
    assert t.names() == ["Early Bear"]


def test_it_may_transform() -> None:
    front = card("Shy Bear", "When Shy Bear deals combat damage to a player, you may transform it.")
    add(two("transform", front, card("Proud Bear", "Trample")))
    t = Table(["Shy Bear"])
    t.attack("Shy Bear")
    assert t.names() == ["Proud Bear"]


@pytest.mark.parametrize(
    "text",
    [
        # Which one is it?
        "When this creature enters, exile target creature. Transform it.",
        "When this creature dies, transform it.",
        # Whose counters?
        "{1}: Remove those counters and transform this creature.",
    ],
)
def test_refused(text: str) -> None:
    assert refused(two("transform", card("Odd Bear", text), card("Even Bear", "Trample")))


# ---- Conspiracies ----


def test_conspiracies() -> None:
    types = {"types": "Conspiracy", "mana_cost": ""}
    hidden = card(
        "Hidden Plan",
        "Hidden agenda (Reminder.)\nCreatures you control with the chosen name have haste.",
        **types,
    )
    assert json.loads(_native.read_cards(f"[{PARSER.card(hidden)}]"))
    assert "HiddenAgenda(), " in PARSER.card(hidden)
    assert 'ControlledBy(You), Chosen("name")]' in PARSER.card(hidden)
    # A card that names nothing can't speak of the chosen name.
    assert refused(card("Nobody", "Creatures you control with the chosen name have haste."))
