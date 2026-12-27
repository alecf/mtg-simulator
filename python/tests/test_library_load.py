"""Reading `library.ron`: each card is read when it is needed, and all of them after a change."""

import json
from pathlib import Path

import pytest

from mtg_sim import _native, library


def bear(name: str, more: str = "") -> str:
    return f'(name: "{name}", mana_cost: "{{1}}{{G}}", types: [Creature], power: 2, toughness: 2{more})'


@pytest.fixture
def cache(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    return tmp_path / "cache" / "mtg-playtest" / "checked"


def test_what_was_read_once_is_marked(cache: Path, tmp_path: Path) -> None:
    file = tmp_path / "some.ron"
    file.write_text(f"// About it\n[\n{bear('Lazy Bear')},\n{bear('Lazier Bear')},\n]\n")
    library.load(file)
    assert library.cards["Lazy Bear"] == bear("Lazy Bear")
    assert [p.name for p in cache.iterdir()] == [library.mark(file.read_text()).name]
    before = _native.how_many()
    library.load(file)  # They are there already.
    assert _native.how_many() == before
    known = json.loads(_native.definition_with("Lazier Bear") or "")
    assert (known["name"], known["power"]) == ("Lazier Bear", 2)


def test_a_card_that_cannot_be_read_leaves_no_mark(cache: Path, tmp_path: Path) -> None:
    file = tmp_path / "some.ron"
    file.write_text(f"[\n{bear('Right Bear')},\n{bear('Wrong Bear', ', strength: 3')},\n]\n")
    with pytest.warns(UserWarning, match=r"Wrong Bear in some.ron can't be used.*strength"):
        library.load(file)
    assert "Right Bear" in library.cards and "Wrong Bear" not in library.cards
    assert "Wrong Bear" not in _native.names_of_all()
    assert not cache.exists()


def test_checked_cards_are_the_same() -> None:
    odd = bear("The Lazy Double", ', same_as: "Lazy Original"')
    text = f"[\n{bear('Lazy Original')},\n{odd},\n]"
    added, wrong = _native.add_library(text, True)
    assert (added, wrong) == (
        {"Lazy Original": bear("Lazy Original"), "The Lazy Double": odd},
        [],
    )
    lazy = json.loads(_native.definition_with("Lazy Original") or "")
    own = json.loads(_native.read_cards(f"[{bear('Lazy Original')}]"))
    assert own[0] == lazy
    assert _native.definition_with("Nobody's Bear") is None
    # A second one with the same name isn't taken.
    assert _native.add_library(text, True) == ({}, [])


def test_another_face_is_found() -> None:
    assert (found := _native.definition_with("Perfected Form")) is not None
    assert json.loads(found)["name"] == "Aberrant Researcher"
