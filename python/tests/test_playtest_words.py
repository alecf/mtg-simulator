"""What the playtester calls the words and modes that a player chooses from."""

import pytest

import mtg_sim
from mtg_playtest.decks import Imported
from mtg_playtest.oracle import Texts
from mtg_playtest.session import Session

TEXTS = Texts()
LANDS = ["Island", "Island", "Island", "Island", "Plains"]


def asked(question: str, mine: list[str], *clicks: str, theirs: str = "Wastes") -> list[list[str]]:
    """The options of each question like this one that player 0 gets after these clicks."""
    sides = [
        mtg_sim.Side([*LANDS, *mine[:-1]], hand=[mine[-1]], library={"Swamp": 30}),
        mtg_sim.Side([theirs], library={"Wastes": 30}),
    ]
    s = Session(Imported(), seed=1, position=mtg_sim.Position(sides), texts=TEXTS)
    s.configure(autotap=True)
    left, found = [*clicks], []
    for _ in range(60):
        view = s.view(0)
        if not (q := view["question"]):
            if (q := s.view(1)["question"]) is None:
                break
            says = [o["text"] for o in q["options"]]
            s.pick(1, says.index("Pass") if "Pass" in says else 0)
            continue
        says = [o["text"] for o in q["options"]]
        if question in q["text"]:
            found.append(says)
        at = next((i for i, t in enumerate(says) if left and t.startswith(left[0])), None)
        if at is not None:
            left.pop(0)
        elif found and "Pass" in says and not view["stack"]:
            break
        s.pick(0, at if at is not None else says.index("Pass") if "Pass" in says else 0)
    assert not left, left
    return found


def test_two_choices_of_words() -> None:
    """[CR 608.2d]"""
    got = asked("Choose a word", ["Turnabout"], "Cast Turnabout", "Land", "Untap")
    assert got == [["Artifact", "Creature", "Land"], ["Tap", "Untap"]]


def test_words_for_what_returns() -> None:
    """It isn't on the battlefield yet while they are chosen. [CR 614.12a]"""
    got = asked("Choose a word", ["Denry Klin, Editor in Chief", "Cloudshift"], "Cast Cloudshift")
    assert got == [["+1/+1", "First strike", "Vigilance"]]


@pytest.mark.skipif(not TEXTS.cards, reason="without the texts of the cards")
def test_modes_of_what_follows() -> None:
    """An ability that triggers when something was done has modes of its own. [CR 603.12, 700.2]"""
    mine = ["Gorbag of Minas Morgul", "Island"]
    got = asked("Choose a mode", mine, "Gorbag of Minas Morgul attacks", "Yes")
    assert [("raw a card" in a, "Treasure" in b) for a, b in got] == [(True, True)], got
