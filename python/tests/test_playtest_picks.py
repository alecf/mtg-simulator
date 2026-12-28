"""What the page needs quickly: whole answers at once instead of pick by pick, and the log in parts."""

import json
import random
from typing import Any

import pytest

import mtg_sim
from mtg_playtest.decks import Imported
from mtg_playtest.session import Session, bound
from mtg_sim import Position, Side, _native


def attacking(*cards: str) -> Session:
    """Somebody who chooses attackers, against a player with a planeswalker."""
    walker = mtg_sim.Permanent("Chandra, Torch of Defiance")
    sides = [Side(list(cards), library={"Mountain": 9}), Side([walker], library={"Mountain": 9})]
    s = Session(Imported(), seed=1, position=Position(sides))
    while not (q := s.view(0)["question"])["attack"]:
        s.pick(0, [o["text"] for o in q["options"]].index("Pass"))
    return s


def step_by_step(d: str, wish: list[Any] | None) -> tuple[list[int], list[Any], Any]:
    """The same as `attacks`, by asking for each pick."""

    def rank(pick: Any) -> int:
        [(kind, v)] = pick.items()
        if wish is not None:
            return 2 if kind == "Attack" and v in wish else 1 if kind == "Skip" else 0
        return 0 if kind != "Attack" else 2 if "Player" in v[1] else 1

    picks: list[int] = []
    taken = []
    while "Done" not in (step := json.loads(_native.next_picks(d, picks))):
        ranks = [rank(p) for p in step["Pick"]]
        picks.append(ranks.index(max(ranks)))
        taken.append(step["Pick"][picks[-1]])
    return picks, taken, step


@pytest.mark.parametrize(
    "cards",
    [
        ["Grizzly Bears"] * 5 + ["Hill Giant"],
        # One has to attack, and one can't alone.
        ["Juggernaut", "Mogg Flunkies", "Grizzly Bears"],
    ],
)
def test_attacks_at_once_are_those_of_single_picks(cards: list[str]) -> None:
    s = attacking(*cards)
    d = json.dumps(s._decision())
    pairs = s._decision()["kind"]["Attack"]["pairs"]
    r = random.Random(1)
    wishes = [None, [], pairs, *([p for p in pairs if r.random() < 0.5] for _ in range(20))]
    for wish in wishes:
        picks, taken, done = step_by_step(d, wish)
        said = None if wish is None else json.dumps(wish)
        assert json.loads(_native.attacks(d, [], said)) == done
        assert json.loads(_native.picked(d, picks)) == taken
        for n in range(len(picks)):
            assert json.loads(_native.attacks(d, picks[:n], said)) == done


def test_picks_that_are_not_offered() -> None:
    d = json.dumps(attacking("Grizzly Bears")._decision())
    for picks, bad in (([9], 0), ([0, 0, 0], 1)):
        for ask in (_native.next_picks, _native.picked, _native.attacks):
            with pytest.raises(ValueError, match=f"pick {bad} is out of range"):
                ask(d, picks)


def test_the_log_can_be_taken() -> None:
    decks = [{"Mountain": 20}] * 2
    game = mtg_sim.Game(decks, first=0, record_log=True)._game
    first = game.log()
    copy = game.copy()
    assert json.loads(first)
    assert game.take_log() == first
    assert (game.log(), game.take_log()) == ("[]", "[]")
    # A copy keeps its own, and the game is the same in all else.
    assert copy.log() == first
    assert copy.state_hash() == game.state_hash()
    # From here on it says only what is new.
    for g in (game, copy):
        g.submit('{"YesNo": false}')
    assert json.loads(copy.log()) == json.loads(first) + json.loads(game.log())
    assert json.loads(game.log())


def test_what_tells_permanents_apart_is_what_the_saved_game_says() -> None:
    field = ["Mountain"] * 6 + ["Grizzly Bears"] * 3 + ["Rootwalla", "Figure of Destiny"]
    hand = ["Panic Attack", "Giant Growth", "Raise the Alarm", "Lightning Bolt"]
    sides = [
        Side([*field, "Plains", "Forest"], hand=hand, library={"Mountain": 20}) for _ in range(2)
    ]
    found = 0
    for seed in range(4):
        r = random.Random(seed)
        s = Session(Imported(), seed=seed, position=Position(sides), seats=("human", "human"))
        for _ in range(60):
            if (d := s._decision()) is None:
                break
            q = s.view(d["player"])["question"]
            s.pick(d["player"], r.randrange(len(q["options"])))
            saved = json.loads(s._game.save())
            there = set(saved["battlefield"])
            known = (o for o in saved["objects"] if o and o["id"] in there)
            saved["objects"] = [o for o in known if o["face_down"] is None]
            ties = bound(json.loads(s._game.ties()))
            assert ties == bound(saved)
            found += bool(ties)
    assert found
