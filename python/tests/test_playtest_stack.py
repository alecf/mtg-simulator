"""What is chosen while something is on the stack, and what is seen there."""

from __future__ import annotations

import json
from typing import Any

import pytest

import mtg_sim
from mtg_playtest.decks import Imported
from mtg_playtest.script import _Ordered
from mtg_playtest.session import Session

Json = Any
LANDS = ["Blood Crypt", "Forest", "Taiga", "Mountain", "Island", "Command Tower"]


def session(board: list[Any], hand: list[str], library: list[str]) -> Session:
    me = mtg_sim.Side(board, hand=hand, library=_Ordered([*library, *["Wastes"] * 20]))
    other = mtg_sim.Side(["Hill Giant"], library={"Wastes": 30})
    at = mtg_sim.Position([me, other], active=0, step="PrecombatMain", ordered=True)
    return Session(Imported(), seed=1, position=at)


def options(s: Session) -> list[str]:
    question = s.view(0)["question"]
    return [o["text"] for o in question["options"]] if question else []


def click(s: Session, text: str) -> None:
    s.pick(0, next(i for i, o in enumerate(options(s)) if o.startswith(text)))


def named(zone: list[Json]) -> list[str]:
    return [c["name"] for c in zone]


def test_a_fetch_land_offers_every_land_it_can_find() -> None:
    s = session(["Wooded Foothills"], ["Shock"], LANDS)
    click(s, "Wooded Foothills")
    found = ["Blood Crypt", "Forest", "Mountain", "Taiga"]
    assert sorted(options(s)) == sorted([*(f"Choose {n}" for n in found), "Choose none"])
    click(s, "Choose Taiga")
    assert "Taiga" in named(s.view(0)["battlefield"])


def test_crop_rotation_finds_any_land() -> None:
    s = session(["Forest"], ["Crop Rotation"], LANDS)
    click(s, "Cast Crop Rotation")
    assert {f"Choose {n}" for n in [*LANDS, "Wastes"]} <= set(options(s))
    click(s, "Choose Command Tower")
    assert "Command Tower" in named(s.view(0)["battlefield"])


# [CR 701.25a]
@pytest.mark.parametrize(("answer", "graveyard"), [("Graveyard", True), ("Keep on top", False)])
def test_surveil_asks_first(answer: str, graveyard: bool) -> None:
    s = session(["Mountain", "Dragon's Rage Channeler"], ["Lightning Bolt"], LANDS)
    click(s, "Cast Lightning Bolt")
    # Nothing has left the stack while there is something to choose.
    v = s.view(0)
    assert named(v["stack"]) == ["Lightning Bolt"] and not v["players"][0]["graveyard"]
    assert v["question"]["subject"]["name"] == "Lightning Bolt"
    click(s, "Choose the opponent")
    v = s.view(0)
    assert len(v["stack"]) == 2 and not v["players"][0]["graveyard"]
    assert v["question"]["subject"]["name"] == "Dragon's Rage Channeler"
    assert options(s) == ["Graveyard: Blood Crypt", "Keep on top"]
    click(s, answer)
    v = s.view(0)
    assert ("Blood Crypt" in named(v["players"][0]["graveyard"])) == graveyard
    assert "Lightning Bolt" in named(v["players"][0]["graveyard"]) and not v["stack"]
    # Both were seen to resolve.
    assert "Lightning Bolt" in named(v["passed"])


def test_several_cards_are_put_away_or_kept() -> None:
    s = session(["Island", "Island", "Swamp"], ["Notion Rain"], ["Shock", "Opt", *LANDS])
    click(s, "Cast Notion Rain")
    assert options(s) == ["Graveyard: Opt", "Graveyard: Shock", "Keep on top"]
    click(s, "Graveyard: Opt")
    assert options(s) == ["Graveyard: Shock", "Done"]
    click(s, "Done")
    mine = s.view(0)["players"][0]
    assert "Shock" in named(mine["hand"]) and "Opt" in named(mine["graveyard"])


def test_a_sorcery_stays_while_a_spell_is_chosen() -> None:
    board = [*["Forest"] * 6, "Hill Giant"]
    s = session(board, ["Rishkar's Expertise", "Shock", "Llanowar Elves"], ["Forest"] * 9)
    click(s, "Cast Rishkar's Expertise")
    assert options(s) == ["Choose Shock", "Choose Llanowar Elves", "Choose none"]
    v = s.view(0)
    assert named(v["stack"]) == ["Rishkar's Expertise"] and not v["players"][0]["graveyard"]


# It is sacrificed once its last chapter has left the stack. [CR 714.4]
def test_what_is_about_to_go_can_be_used_first() -> None:
    s = session(["Forest"], ["Urza's Saga"], [*["Forest"] * 9, "Sol Ring"])
    click(s, "Play Urza's Saga")
    for _ in range(12):
        v = s.view(0)
        if v["question"]["doomed"]:
            break
        s.pick(0, v["question"]["primary"] or 0)
    assert v["question"]["doomed"] == ["Urza's Saga"] and len(v["stack"]) == 1
    click(s, "Urza's Saga — {T}: Add")
    v = s.view(0)
    assert v["players"][0]["mana"] == ["C"] and not v["question"]["doomed"]
    click(s, "Pass")
    click(s, "Choose Sol Ring")
    v = s.view(0)
    assert v["players"][0]["mana"] == ["C"] and "Sol Ring" in named(v["battlefield"])
    assert "Urza's Saga" in named(v["players"][0]["graveyard"])


def test_nothing_hidden_is_told() -> None:
    s = session(["Wooded Foothills"], ["Shock"], LANDS)
    assert "Taiga" not in json.dumps(s.view(0))
