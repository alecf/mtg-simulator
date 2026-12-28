"""What cards say: read from Scryfall's data, and shown with what the engine knows."""

import gzip
import json
from pathlib import Path
from typing import Any

import pytest

from mtg_playtest.decks import read
from mtg_playtest.oracle import Texts, read_bulk, texts_from
from mtg_playtest.session import Session

SHOCK = "Shock deals 2 damage to any target."
CARDS: list[dict[str, object]] = [
    {"name": "Shock", "layout": "normal", "oracle_text": SHOCK},
    {"name": "Shock // Shock", "layout": "art_series", "card_faces": [{"name": "Shock"}]},
    {"name": "Shock", "layout": "token", "oracle_text": "Not this one."},
    {
        "name": "Fire // Ice",
        "layout": "split",
        "card_faces": [
            {"name": "Fire", "mana_cost": "{1}{R}", "oracle_text": "Burn."},
            {"name": "Ice", "mana_cost": "{1}{U}", "oracle_text": "Tap."},
        ],
    },
    {"name": "Ice", "layout": "normal", "oracle_text": "A card of its own."},
    {"name": "Hill Giant", "layout": "normal", "oracle_text": ""},
]


def lines() -> list[bytes]:
    return [json.dumps({"legalities": {"vintage": "legal"}, **c}).encode() for c in CARDS]


def test_texts_of_cards_and_their_faces() -> None:
    texts = texts_from(lines())
    assert texts["Shock"] == SHOCK
    assert texts["Fire // Ice"] == "Fire {1}{R}\nBurn.\n\nIce {1}{U}\nTap."
    assert texts["Fire"] == "Burn.\n\nIce {1}{U}\nTap."
    # A card comes before a part of another one with the same name.
    assert texts["Ice"] == "A card of its own."
    assert texts["Hill Giant"] == ""


def test_texts_are_kept_and_survive_being_offline(tmp_path: Path) -> None:
    bulk = tmp_path / "bulk.jsonl.gz"
    bulk.write_bytes(gzip.compress(b"\n".join(lines())))
    index = tmp_path / "index.json"
    index.write_text(
        json.dumps({"data": [{"type": "oracle_cards", "jsonl_download_uri": bulk.as_uri()}]})
    )
    kept = tmp_path / "cache" / "oracle.json"
    texts = Texts(kept, index.as_uri())
    assert (texts.state, texts.of("Shock")) == ("missing", None)
    texts.update()
    assert (texts.state, texts.of("Shock")) == ("ready", SHOCK)
    # The engine tells versions of a card apart that share a name.
    assert texts.of("Shock (A B)") == SHOCK
    assert texts.of("Hill Giant") == ""

    offline = Texts(kept, (tmp_path / "gone").as_uri())
    assert offline.of("Shock") == SHOCK
    offline.update(max_age=-1)
    assert (offline.state, offline.of("Shock")) == ("ready", SHOCK)

    kept.write_text("{broken")
    broken = Texts(kept, (tmp_path / "gone").as_uri())
    broken.update()
    assert (broken.state, broken.of("Shock")) == ("failed", None)


def test_texts_are_shown_also_if_they_cant_be_kept(tmp_path: Path) -> None:
    bulk = tmp_path / "bulk.jsonl.gz"
    bulk.write_bytes(gzip.compress(b"\n".join(lines())))
    index = tmp_path / "index.json"
    index.write_text(
        json.dumps({"data": [{"type": "oracle_cards", "jsonl_download_uri": bulk.as_uri()}]})
    )
    kept = tmp_path / "oracle.json"
    kept.mkdir()  # So it can't be replaced.
    texts = Texts(kept, index.as_uri())
    texts.update()
    assert (texts.state, texts.of("Shock")) == ("ready", SHOCK)
    assert not list(tmp_path.glob("oracle.*[0-9]"))


def test_what_an_older_version_kept_is_fetched_again_once(tmp_path: Path) -> None:
    kept = tmp_path / "oracle.json"
    old = read_bulk(lines())
    del old["frame"]
    kept.write_text(json.dumps(old))
    bulk, index = tmp_path / "bulk.jsonl.gz", tmp_path / "index.json"
    siege: dict[str, Any] = {
        "name": "A // B",
        "layout": "transform",
        "card_faces": [{"name": "A", "defense": "5"}],
    }
    siege |= {"legalities": {"vintage": "legal"}}
    bulk.write_bytes(gzip.compress(json.dumps(siege).encode()))
    index.write_text(
        json.dumps({"data": [{"type": "oracle_cards", "jsonl_download_uri": bulk.as_uri()}]})
    )
    texts = Texts(kept, index.as_uri())
    assert (texts.outdated, texts.of("Shock")) == (True, SHOCK)
    texts.update()
    assert not texts.outdated
    assert texts.cards["A // B"]["card_faces"][0]["defense"] == "5"
    # Now it is recent and has everything.
    index.unlink()
    again = Texts(kept, index.as_uri())
    again.update()
    assert (again.state, again.outdated) == ("ready", False)


@pytest.fixture
def texts(tmp_path: Path) -> Texts:
    kept = tmp_path / "oracle.json"
    kept.write_text(json.dumps(read_bulk(lines())))
    return Texts(kept)


def test_cards_say_what_they_do(texts: Texts) -> None:
    s = Session(read("4 Shock\n4 Hill Giant\n4 Lava Spike"), seed=1, texts=texts)
    hand = {c["name"]: c for c in s.view(0)["players"][0]["hand"]}
    assert set(hand) == {"Shock", "Hill Giant", "Lava Spike"}
    assert hand["Shock"]["text"] == SHOCK
    assert not hand["Shock"]["unknown"]
    # It has no abilities, so nothing is missing.
    assert (hand["Hill Giant"]["text"], hand["Hill Giant"]["unknown"]) == ("", False)
    # It does something, and the page has to say that it can't tell what.
    assert (hand["Lava Spike"]["text"], hand["Lava Spike"]["unknown"]) == ("", True)
