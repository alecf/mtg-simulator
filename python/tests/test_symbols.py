"""The symbols in costs and texts, without asking Scryfall."""

import urllib.error
from pathlib import Path
from typing import Any

import pytest

from mtg_playtest.symbols import BACK_SOURCE, SOURCE, Symbols


def test_a_symbol_is_fetched_once_and_kept(tmp_path: Path) -> None:
    asked: list[str] = []

    def get(url: str, data: Any) -> bytes:
        asked.append(url)
        return b"<svg/>"

    symbols = Symbols(get, tmp_path / "new")
    assert [symbols.read("/symbols/WU.svg") for _ in range(2)] == [b"<svg/>"] * 2
    assert asked == [SOURCE + "WU.svg"]
    # Also for the next start.
    assert Symbols(get, tmp_path / "new").read("/symbols/WU.svg") == b"<svg/>"
    assert len(asked) == 1
    assert [p.name for p in (tmp_path / "new").iterdir()] == ["WU.svg"]


@pytest.mark.parametrize("path", ["/", "/symbols/../x.svg", "/symbols/t.svg", "/symbols/T.svg?a"])
def test_other_addresses_ask_for_nothing(path: str, tmp_path: Path) -> None:
    assert Symbols(lambda *_: pytest.fail("it asked"), tmp_path).read(path) is None


def test_without_a_connection_it_is_not_asked_for_again_and_again(tmp_path: Path) -> None:
    asked: list[str] = []

    def get(url: str, data: Any) -> bytes:
        asked.append(url)
        raise urllib.error.URLError("offline")

    symbols = Symbols(get, tmp_path)
    assert [symbols.read("/symbols/T.svg") for _ in range(3)] == [None] * 3
    assert len(asked) == 1 and list(tmp_path.iterdir()) == []


def test_the_back_of_a_card_is_kept_like_a_symbol(tmp_path: Path) -> None:
    asked: list[str] = []

    def get(url: str, data: Any) -> bytes:
        asked.append(url)
        return b"\xff\xd8 a picture"

    assert Symbols(get, tmp_path).read("/symbols/back.jpg") == b"\xff\xd8 a picture"
    assert Symbols(get, tmp_path).read("/symbols/back.jpg") == b"\xff\xd8 a picture"
    assert asked == [BACK_SOURCE]
    # A page that says that something is wrong is no picture.
    assert Symbols(lambda *_: b"<html>", tmp_path / "b").read("/symbols/back.jpg") is None
