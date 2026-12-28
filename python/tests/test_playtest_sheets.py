"""The layouts of cards, and random cards in games, as the playtester shows them."""

import json
import random
import re
from collections import Counter
from typing import Any

import pytest
from every_card import APART, CARDS, TEXTS, session

from mtg_playtest.decks import Imported
from mtg_playtest.session import Session, label, state
from mtg_playtest.wording import DEFEATED, given
from mtg_sim import Permanent


@pytest.mark.parametrize("seed", range(12))
def test_random_games_with_any_cards_can_be_watched(seed: int) -> None:
    """On the stack too, and with everything that is asked."""
    rng = random.Random(seed)
    names = [n for n in CARDS if not APART & set(CARDS[n]["types"])]
    deck = Counter(dict.fromkeys(rng.sample(names, 40), 1))
    deck.update(dict.fromkeys(("Plains", "Island", "Swamp", "Mountain", "Forest"), 6))
    try:
        s = Session(Imported(main=deck), seed=seed, texts=TEXTS)
    except ValueError as e:
        pytest.skip(str(e))
    for _ in range(300):
        view = s.view(0)
        for c in [*view["stack"], *view["battlefield"], *view["exile"]]:
            assert c["name"], c
        q = view["question"]
        if q is None:
            break
        # The word alone: there is a Spawn of Knull.
        assert all(o["text"] and not re.search(r"\bnull\b", o["text"]) for o in q["options"])
        s.pick(0, rng.randrange(len(q["options"])))


# ---- Layouts ----


def on_battlefield(name: str, **more: Any) -> tuple[Any, list[str]]:
    s = session([Permanent(name, **more)])
    v = s.view(0)
    options = v["question"]["options"] if v["question"] else []
    return v["battlefield"][0], [o["text"] for o in options]


def in_hand(name: str) -> tuple[Any, list[str]]:
    lands = [Permanent(n) for n in ("Island", "Swamp", "Mountain", "Forest", "Plains") * 3]
    v = session(lands, [name]).view(0)
    return v["players"][0]["hand"][0], [o["text"] for o in v["question"]["options"]]


def test_halves_have_costs_of_their_own() -> None:
    c, options = in_hand("Assault")
    assert (c["name"], c["cost"]) == ("Assault // Battery", "{R} // {3}{G}")
    assert {"Cast Assault {R}", "Cast Battery {3}{G}"} <= set(options)


def test_what_else_a_card_can_be_cast_or_played_as() -> None:
    assert "Play Akoum Teeth" in in_hand("Akoum Warrior")[1]
    assert "Cast Bone Offering {2}{B}" in in_hand("Altar of Bhaal")[1]
    assert "Cast Claim Territory {2}{G}" in in_hand("Bloomvine Regent")[1]


def test_a_room_says_which_doors_are_open() -> None:
    """[CR 709.5]"""
    c, options = on_battlefield("Bottomless Pool")
    assert c["name"] == "Bottomless Pool // Locker Room"
    assert c["state"] == ["both doors locked"]
    s = session([*map(Permanent, ["Island"] * 6), Permanent("Bottomless Pool")])
    unlock = [o["text"] for o in s.view(0)["question"]["options"] if "nlock" in o["text"]]
    assert unlock == ["Unlock Bottomless Pool {U}", "Unlock Locker Room {4}{U}"]


def test_the_level_of_a_class() -> None:
    """[CR 716.2]"""
    s = session([*map(Permanent, ["Island"] * 9), Permanent("Wizard Class")])

    def shown() -> Any:
        return next(c for c in s.view(0)["battlefield"] if c["name"] == "Wizard Class")

    assert shown()["state"] == ["level 1"]
    for wish in ("{2}{U}: Level 2", "{4}{U}: Level 3"):
        options = s.view(0)["question"]["options"]
        s.pick(0, next(i for i, o in enumerate(options) if o["text"].endswith(wish)))
        for _ in range(30):
            q = s.view(0)["question"]
            if shown()["state"] == [f"level {wish[-1]}"] or q is None:
                break
            s.pick(0, 0)
        assert shown()["state"] == [f"level {wish[-1]}"]


def test_only_keywords_that_were_given_are_told_beside_the_text() -> None:
    of = {n: CARDS[n]["abilities"] for n in ("Anaconda", "Serra Angel", "Ascent of the Worthy")}
    assert given(of["Anaconda"], "Swampwalk") == []
    assert given(of["Anaconda"], "Haste") == ["Swampwalk"]
    assert given(of["Serra Angel"], "Vigilance") == ["Flying"]
    assert given(of["Ascent of the Worthy"], "") == []


def test_a_changeling_is_everything() -> None:
    assert in_hand("Avian Changeling")[0]["type"] == "Creature — every creature type"


def test_a_siege_says_what_happens_when_it_is_defeated() -> None:
    """[CR 310.11b]"""
    c, _ = on_battlefield("Invasion of Zendikar")
    assert c["counters"] == {"defense": 3} and c["protector"] == 1
    assert DEFEATED.startswith("When")


def test_what_no_picture_shows() -> None:
    o = {
        "chars": {"subtypes": [], "designations": ["Monstrous", "Saddled"], "abilities": []},
        "prepared": True,
        "sector": "Alpha",
        "names": ["Shock"],
        "dice": [[6, 4]],
    }
    assert state(o) == [
        "prepared", "monstrous", "saddled", "alpha sector", "named Shock", "rolled 4",
    ]  # fmt: skip


def test_choosing_a_kind_of_counter() -> None:
    pick = {"Choose": {"Counter": {"on": 7, "kind": 1}}}
    base = json.loads(session([Permanent("Grizzly Bears")])._game.observe(0))["battlefield"][0]
    cards = {7: base | {"counters": {"oil": 1, "+1/+1": 2}}}
    assert label(pick, cards, 0)["text"] == "Oil counter from Grizzly Bears"
