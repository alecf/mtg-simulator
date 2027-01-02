"""Games against the bots in the playtester."""

import json
import random

import pytest
from test_playtest_duel import MINE, hidden

from mtg_playtest.bots import BOTS, bots
from mtg_playtest.decks import Imported, read
from mtg_playtest.opponents import opponents
from mtg_playtest.server import App
from mtg_playtest.session import Session

THINKING = [b.id for b in bots() if b.make]


def against(
    bot: str, seed: int, deck: str = "gruul-stompy", mine: Imported | None = None
) -> Session:
    return Session(
        mine or read(MINE),
        seats=("human", "bot"),
        seed=seed,
        opposing=opponents()[deck].deck(),
        first="random",
        skill=BOTS[bot].skill(),
    )


def step(s: Session, chance: random.Random) -> None:
    view = s.view(0)
    hidden(s, view)
    if view["duel"]["waiting"]:
        s.go(rush=chance.random() < 0.5)
    else:
        s.pick(0, chance.randrange(len(view["question"]["options"])))


@pytest.mark.parametrize("bot", THINKING)
def test_a_bot_plays_and_can_be_taken_back(bot: str) -> None:
    s, chance = against(bot, 3), random.Random(3)
    acted = 0
    for n in range(40 if bot in ("search", "lookahead", "both") else 200):
        if s.view(0)["over"]:
            break
        step(s, chance)
        if n % 10 == 9 and s.view(0)["can_undo"] and not s.view(0)["over"]:
            # What it does again after an undo is the same, since it remembers no more than before.
            s.undo()
            view = s.view(0)
            if view["duel"]["waiting"] or not view["question"]["options"]:
                continue
            ends = []
            for _ in range(2):
                s.pick(0, 0)
                ends.append(s._game.state_hash())
                s.undo()
            assert ends[0] == ends[1]
        acted = max(acted, len(s.view(0)["players"][1]["graveyard"]) + s.view(0)["turn"])
    assert acted > 1
    # It has a deck and uses it.
    there = json.loads(s._game.observe(0))["battlefield"]
    assert any(c["controller"] == 1 for c in there)


def test_the_page_offers_the_bots_and_starts_a_game_against_one() -> None:
    app = App()
    offered = app.handle("opponents", {})["bots"]
    assert [b["id"] for b in offered] == [b.id for b in bots()]
    new = {"deck": MINE, "players": 2, "opponent": "gruul-stompy"}
    for bot in ("search", "library", "random"):
        assert app.handle("new", {**new, "bot": bot})["game"]["duel"]
        assert app.session and app.session.seats[1] == ("random" if bot == "random" else "bot")
    # Nobody has to choose.
    app.handle("new", new)
    assert app.session and app.session.skill
    with pytest.raises(ValueError, match="doesn't have that bot"):
        app.handle("new", {**new, "bot": "nobody"})


def test_a_bot_with_a_commander_deck() -> None:
    deck = opponents()["krenko-commander"].deck()
    s, chance = against("library", 1, "krenko-commander", deck), random.Random(1)
    for _ in range(60):
        if not s.view(0)["over"]:
            step(s, chance)
