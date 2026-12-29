"""What somebody is told while they choose modes and targets: which one, for what, and whose it is."""

from __future__ import annotations

from typing import Any

import pytest

import mtg_sim
from mtg_playtest.decks import Imported
from mtg_playtest.oracle import Texts
from mtg_playtest.session import Session
from mtg_playtest.wording import how_many_modes, targets_said, wanted_text

Json = Any
SAYS = {
    "Prey Upon": "Target creature you control fights target creature you don't control. "
    "(Each deals damage equal to its power to the other.)",
    "Kolaghan's Command": "Choose two —\n"
    "• Return target creature card from your graveyard to your hand.\n"
    "• Target player discards a card.\n• Destroy target artifact.\n"
    "• Kolaghan's Command deals 2 damage to any target.",
    "Electrolyze": "Electrolyze deals 2 damage divided as you choose among one or two targets.\n"
    "Draw a card.",
    "Bonesplitter": "Equipped creature gets +2/+0.\nEquip {1}",
}


def session(card: str, *, hand: bool = True, texts: dict[str, str] = SAYS) -> Session:
    known = Texts.__new__(Texts)
    known._texts, known.cards, known.state = texts, {}, "ready"
    mine = [
        *["Swamp", "Mountain", "Island", "Forest"] * 3,
        "Grizzly Bears",
        "Serra Angel",
        *([] if hand else [card]),
    ]
    me = mtg_sim.Side(
        mine,
        hand=[card] if hand else [],
        graveyard=["Raging Goblin", "Llanowar Elves"],
        library={"Wastes": 30},
    )
    other = mtg_sim.Side(
        ["Grizzly Bears", "Hill Giant", "Sol Ring", "Howling Mine"], library={"Wastes": 30}
    )
    at = mtg_sim.Position([me, other], active=0, step="PrecombatMain", ordered=True)
    s = Session(Imported(), seed=1, position=at, texts=known)
    click(s, card)
    return s


def question(s: Session) -> Json:
    return s.view(0)["question"]


def click(s: Session, text: str, detail: str | None = None) -> None:
    found = [
        i
        for i, o in enumerate(question(s)["options"])
        if text in o["text"] and (detail is None or o["detail"] == detail)
    ]
    s.pick(0, found[0])


def marked(subject: Json) -> str:
    start, end = subject["mark"]
    return str(subject["text"][start:end])


# [CR 601.2c]
def test_which_of_two_targets_is_chosen() -> None:
    s = session("Prey Upon")
    q = question(s)
    assert q["text"] == "Choose target creature you control (1 of 2)"
    assert marked(q["subject"]) == "Target creature you control"
    assert [(o["text"], o["detail"]) for o in q["options"]] == [
        ("Choose Grizzly Bears", "yours, 2/2"),
        ("Choose Serra Angel", "yours, 4/4"),
    ]
    click(s, "Grizzly Bears")
    q = question(s)
    assert q["text"] == "Choose target creature you don't control (2 of 2)"
    assert marked(q["subject"]) == "target creature you don't control"
    assert q["subject"]["chosen"] == ["Target creature you control: Grizzly Bears"]
    assert [o["detail"] for o in q["options"]] == ["the opponent's, 2/2", "the opponent's, 3/3"]


# [CR 601.2b, 700.2]
def test_modes_and_their_targets() -> None:
    s = session("Kolaghan's Command")
    assert question(s)["text"] == "Kolaghan's Command: Choose two. Which mode first?"
    click(s, "Return target creature card")
    q = question(s)
    assert q["text"] == "Kolaghan's Command: Choose two. Which mode next?"
    back = "Return target creature card from your graveyard to your hand."
    assert q["subject"]["chosen"] == [back]
    click(s, "Destroy target artifact")
    q = question(s)
    # Only the mode that it is for.
    assert q["text"] == "Choose target creature card from your graveyard (1 of 2)"
    assert q["subject"]["text"] == back
    assert [o["detail"] for o in q["options"]] == ["in your graveyard"] * 2
    click(s, "Raging Goblin")
    q = question(s)
    assert (q["text"], q["subject"]["text"]) == (
        "Choose target artifact (2 of 2)",
        "Destroy target artifact.",
    )


def test_several_for_the_same_word() -> None:
    s = session("Electrolyze")
    q = question(s)
    assert q["text"] == "Choose one or two targets"
    details = {o["text"]: o["detail"] for o in q["options"]}
    assert details["Choose the opponent"] == "20 life"
    click(s, "Grizzly Bears", "the opponent's, 2/2")
    assert question(s)["text"] == "Choose one or two targets. 1 chosen so far"


def test_a_keyword_that_does_not_say_what_it_targets() -> None:
    s = session("Bonesplitter", hand=False)
    assert question(s)["text"] == "Choose target creature you control"


def test_without_the_text_of_the_card() -> None:
    s = session("Prey Upon", texts={})
    q = question(s)
    assert q["text"] == "Choose target creature you control (1 of 2)"
    assert "mark" not in q["subject"]


@pytest.mark.parametrize(
    ("text", "said"),
    [
        ("Destroy target artifact, target creature, and target land.",
         ["target artifact", "target creature", "target land"]),
        ("Target 1/1 creature gets +1/+2 until end of turn.", ["Target 1/1 creature"]),
        ("Tap up to two target creatures.", ["up to two target creatures"]),
        ("Counter target spell that targets a permanent you control.", ["target spell"]),
        ("Whenever this creature becomes the target of a spell, it deals 1 damage to any target.",
         ["any target"]),
        ("Copy target instant or sorcery spell. You may choose new targets for the copy.",
         ["target instant or sorcery spell"]),
        ('Create a token with "{T}: This token deals 1 damage to any target."', []),
    ],
)  # fmt: skip
def test_where_a_text_says_target(text: str, said: list[str]) -> None:
    assert [text[a:b] for a, b in targets_said(text)] == said


def test_targets_from_what_the_engine_knows() -> None:
    def said(*what: Json) -> str:
        return wanted_text({"what": what})

    assert said("AnyTarget") == "any target"
    assert said({"In": "Stack"}, "Spell") == "target spell"
    assert said({"Type": "Creature"}, {"In": "Graveyard"}, {"OwnedBy": "You"}) == (
        "target creature card in your graveyard"
    )
    assert said({"Not": {"Type": "Land"}}, {"ControlledBy": "Opponents"}) == (
        "target nonland permanent an opponent controls"
    )


def test_how_many_modes_a_card_says() -> None:
    modal: Json = {"Spell": {"modes": {"options": []}}}
    assert (
        how_many_modes([modal], "Choose one or both —\n• Draw a card.\n• Scry 1.") == "one or both"
    )
    assert how_many_modes([modal], "Choose one —\n• Draw a card.\n• Scry 1.") is None
