"""Games with two sides: a person against somebody who plays at random. See docs/TWO_PLAYER.md."""

import json
import random
import re
from collections import Counter
from typing import Any

import pytest

import mtg_sim
from mtg_playtest.decks import Imported, read
from mtg_playtest.opponents import opponents
from mtg_playtest.server import App
from mtg_playtest.session import STOPS, Automations, Session, Stop

Json = Any
MINE = (
    "4 Raging Goblin\n4 Hill Giant\n4 Lightning Bolt\n4 Shock\n4 Prodigal Pyromancer\n20 Mountain"
)


def duel(deck: str = "red-aggro", seed: int = 1, first: Any = "me", mine: str = MINE) -> Session:
    return Session(
        read(mine),
        seats=("human", "random"),
        seed=seed,
        opposing=opponents()[deck].deck(),
        first=first,
    )


#: So that a test begins in the first main phase, also if there is nothing to do there.
MAIN: frozenset[Stop] = frozenset({(True, "PrecombatMain")})


def at(
    mine: mtg_sim.Side, theirs: mtg_sim.Side, seed: int = 1, stops: frozenset[Stop] = MAIN
) -> Session:
    position = mtg_sim.Position([mine, theirs])
    return Session(Imported(), seats=("human", "random"), seed=seed, position=position, stops=stops)


def text(parts: list[Json]) -> str:
    return "".join(p if isinstance(p, str) else p["card"] for p in parts)


def log(view: Json) -> list[str]:
    return [text(x["parts"]) for x in view["duel"]["log"]]


def click(s: Session, wanted: str) -> None:
    said = [o["text"] for o in s.view(0)["question"]["options"]]
    s.pick(0, said.index(wanted))


def settle(s: Session) -> None:
    while s.view(0)["duel"]["waiting"]:
        s.go()


def hidden(s: Session, view: Json) -> None:
    """Nothing is told of the opponent's hand and library that the engine doesn't say this player sees."""
    known = {c["id"] for c in json.loads(s._game.observe(0))["players"][1]["hand"]}
    assert {c["id"] for c in view["players"][1]["hand"]} <= known
    assert not any(re.search(r"^Opponent drew (?!a card$)", x) for x in log(view))
    # Cards are only named once they have been seen somewhere.
    drawn = {c["name"] for z in ("battlefield", "stack", "exile", "command") for c in view[z]}
    drawn |= {c["name"] for p in view["players"] for z in ("hand", "graveyard") for c in p[z]}
    s.__dict__.setdefault("met", set()).update(drawn)
    assert view["duel"]["cards"].keys() <= s.__dict__["met"]


@pytest.mark.parametrize("deck", [*opponents()])
def test_whole_games_against_each_deck(deck: str) -> None:
    mine = opponents()["krenko-commander" if deck == "krenko-commander" else "gruul-stompy"].text
    for seed in range(2):
        s, chance = duel(deck, seed, "random", mine), random.Random(seed)
        for _ in range(3000):
            view = s.view(0)
            hidden(s, view)
            json.dumps(view)
            if view["over"]:
                break
            if view["duel"]["waiting"]:
                assert view["question"] is None and view["duel"]["beat"]
                s.go(rush=chance.random() < 0.3)
            elif view["duel"]["can_end"] and chance.random() < 0.2:
                s.end_turn(0)
            else:
                assert view["question"], "somebody has to be asked"
                if (blocks := view["question"].get("blocks")) and chance.random() < 0.7:
                    s.declare(0, s._blocks(s._decision(), [chance.choice(blocks)["pair"]]))
                    continue
                s.pick(0, chance.randrange(len(view["question"]["options"])))
        assert view["over"] and not view["stopped"]
        assert any("lost the game" in x for x in log(view))


@pytest.mark.parametrize("deck", [*opponents()])
def test_the_decks_of_opponents_can_be_played(deck: str) -> None:
    x = opponents()[deck]
    d = x.deck()
    assert not d.missing and x.name and x.about
    assert d.main.total() + len(d.commanders) == (100 if x.commander else 60)
    assert all(
        n <= 4 or name in {"Plains", "Island", "Swamp", "Mountain", "Forest"}
        for name, n in d.main.items()
    )


def test_skipping_ends_where_watching_does() -> None:
    for seed in range(5):
        watched, skipped = duel(seed=seed), duel(seed=seed)
        for s in (watched, skipped):
            click(s, "No")
        for _ in range(6):
            for s in (watched, skipped):
                if not s.view(0)["duel"]["waiting"] and s._can_end(0):
                    s.end_turn(0)
            settle(watched)
            skipped.go(rush=True)
            a, b = watched.view(0), skipped.view(0)
            a["duel"].pop("beat"), b["duel"].pop("beat")
            a.pop("passed"), b.pop("passed")
            assert a == b


def test_undo_takes_back_what_the_opponent_did() -> None:
    s = duel()
    click(s, "No")
    settle(s)
    before = s.view(0)
    s.end_turn(0)
    s.go()
    assert len(log(s.view(0))) > len(log(before))
    s.undo()
    assert s.view(0) == before
    s.end_turn(0)
    settle(s)
    s.undo()
    assert s.view(0) == before


def test_who_goes_first() -> None:
    for first, active in (("me", 0), ("opponent", 1)):
        s = duel(first=first)
        click(s, "No")
        assert s.view(0)["active"] == active
    begun = {duel(seed=n, first="random")._who_begins() for n in range(20)}
    assert begun == {0, 1}


def test_what_the_opponent_does_is_a_beat_and_a_line() -> None:
    mine = mtg_sim.Side(["Mountain"], library={"Mountain": 30})
    theirs = mtg_sim.Side(["Mountain"] * 3, hand=["Raging Goblin"] * 3, library={"Mountain": 30})
    s, kinds, lines = at(mine, theirs), [], []
    for _ in range(4):
        s.end_turn(0)
        while (view := s.view(0))["duel"]["waiting"]:
            kinds.append(view["duel"]["beat"]["kind"])
            s.go()
        lines = log(view)
    assert {"turn", "spell", "resolve"} <= {*kinds}
    assert "Opponent cast Raging Goblin" in lines and "Opponent drew a card" in lines
    assert view["duel"]["cards"]["Raging Goblin"]["size"] == "1/1"


def test_my_own_spell_and_its_target_are_told() -> None:
    mine = mtg_sim.Side(["Mountain"], hand=["Shock"], library={"Mountain": 30})
    s = at(mine, mtg_sim.Side(["Grizzly Bears"], library={"Wastes": 30}))
    click(s, "Cast Shock")
    click(s, "Choose Grizzly Bears")
    view = s.view(0)
    assert view["duel"]["waiting"] and [c["name"] for c in view["stack"]] == ["Shock"]
    assert log(view)[-1] == "You cast Shock → Grizzly Bears"
    settle(s)
    assert log(s.view(0))[-2:] == ["Shock dealt 2 to Grizzly Bears", "Grizzly Bears died"]


def test_stops() -> None:
    def steps(s: Session) -> list[tuple[int, str]]:
        """Where the game stops, for two turns."""
        out = []
        last = s.view(0)["turns"] + 3
        while (view := s.view(0))["turns"] < last:
            if view["duel"]["waiting"]:
                s.go()
                continue
            assert view["question"]["priority"]
            out.append((view["active"], view["duel"]["step"]))
            click(s, "Pass")
        return out

    def game() -> Session:
        return at(
            mtg_sim.Side(library={"Hill Giant": 30}), mtg_sim.Side(library={"Hill Giant": 30})
        )

    assert steps(game()) == [(0, "PrecombatMain")] * 2  # There is nothing to do anywhere.
    s = game()
    s.set_stop(False, "Upkeep", True)
    s.set_stop(True, "End", True)
    s.set_stop(True, "PrecombatMain", False)
    assert steps(s) == [(0, "PrecombatMain"), (0, "End"), (1, "Upkeep"), (0, "End")]
    with pytest.raises(ValueError):
        s.set_stop(True, "Lunch", True)


def test_without_a_stop_the_game_goes_on_when_nothing_but_mana_can_be_made() -> None:
    def first(*mine: str, hand: tuple[str, ...] = ()) -> Json:
        side = mtg_sim.Side(list(mine), hand=list(hand), library={"Wastes": 30})
        s = at(side, mtg_sim.Side(["Hill Giant"], library={"Wastes": 30}), stops=STOPS)
        settle(s)
        return s.view(0)

    now = at(mtg_sim.Side(), mtg_sim.Side()).view(0)["turns"]
    # A land to play, a spell that can be paid for, and creatures that can attack are asked about.
    view = first("Mountain", hand=("Shock",))
    assert (view["turns"], view["duel"]["step"]) == (now, "PrecombatMain")
    view = first("Mountain", "Hill Giant", hand=("Lava Axe",))
    assert view["turns"] == now and view["question"]["pairs"]
    # Otherwise the turn is over, and the next thing to do is the land that is drawn for the next one, or a block.
    view = first("Mountain", hand=("Lava Axe",))
    assert view["turns"] > now and view["question"]


#: Cards that differ in when one is asked something: lands that go, mana to hold, triggers, instants, and shuffling.
VARIED = {
    **{"Mountain": 5, "Forest": 5, "Island": 4, "Urza's Saga": 3, "Wooded Foothills": 2},
    **{
        "Llanowar Elves": 2,
        "Hill Giant": 2,
        "Raging Goblin": 2,
        "Grizzly Bears": 2,
        "Soul Warden": 1,
    },
    **{
        "Shock": 2,
        "Opt": 2,
        "Giant Growth": 2,
        "Fireball": 1,
        "Counterspell": 1,
        "Serum Visions": 1,
    },
    **{"Prodigal Pyromancer": 2, "Nantuko Husk": 1, "Sol Ring": 1, "Lotus Petal": 1},
}


def asked(rival: Any, seed: int) -> list[Json]:
    """All that a person is asked in their own turns, if they do the same things each time."""
    cards = [c for c, n in VARIED.items() for _ in range(n)]
    random.Random(seed).shuffle(cards)
    mine = mtg_sim.Side(["Mountain", "Forest"], hand=cards[:6], library=dict(Counter(cards[6:])))
    s = Session(
        Imported(),
        seats=("human", rival),
        seed=seed,
        position=mtg_sim.Position([mine, mtg_sim.Side(library={"Wastes": 60})]),
        automations=Automations(random_triggers=False),
    )
    choice, out = random.Random(seed), list[Json]()
    while len(out) < 40 and not (view := s.view(0))["over"]:
        q = view["question"]
        if view["duel"] and view["duel"]["waiting"]:
            s.go()
        elif view["active"] != 0:
            s.pick(0, q["primary"] or 0)
        else:
            options = [o["text"] for o in q["options"]]
            mana = view["players"][0]["mana"]
            out.append((view["turn"], view["step"], q["text"], sorted(options), q["doomed"], mana))
            s.pick(0, options.index(choice.choice(sorted(options))))
    return out


@pytest.mark.parametrize("seed", [6, 12, 25])
def test_against_somebody_one_is_asked_the_same_as_alone(seed: int) -> None:
    alone = asked("idle", seed)
    assert len(alone) > 20
    assert asked("random", seed) == alone


# It is sacrificed once its last chapter has left the stack. [CR 714.4]
def test_urzas_saga_can_be_tapped_before_it_goes() -> None:
    mine = mtg_sim.Side(["Forest"], hand=["Urza's Saga"], library={"Forest": 20, "Sol Ring": 10})
    s = at(mine, mtg_sim.Side(library={"Wastes": 30}), stops=STOPS)
    settle(s)
    click(s, "Play Urza's Saga")
    settle(s)
    while not (view := s.view(0))["question"]["doomed"]:
        s.pick(0, view["question"]["primary"] or 0)
        settle(s)
    assert view["question"]["doomed"] == ["Urza's Saga"] and len(view["stack"]) == 1
    mana = [o["text"].startswith("Urza's Saga — {T}: Add") for o in view["question"]["options"]]
    s.pick(0, mana.index(True))
    settle(s)
    click(s, "Pass")
    settle(s)
    assert "Choose Sol Ring" in [o["text"] for o in s.view(0)["question"]["options"]]
    assert s.view(0)["players"][0]["mana"] == ["C"]


def test_an_instant_stops_the_opponents_turn_but_not_after_passing_all_of_it() -> None:
    def game() -> Session:
        mine = mtg_sim.Side(["Mountain"], hand=["Shock"], library={"Wastes": 30})
        return at(mine, mtg_sim.Side(library={"Wastes": 30}))

    s = game()
    s.end_turn(0)
    settle(s)
    view = s.view(0)
    assert (view["active"], view["duel"]["step"]) == (1, "End")
    assert view["question"]["passing"] == "Pass"
    s.end_turn(0)
    settle(s)
    assert s.view(0)["active"] == 0


def test_ending_the_turn_attacks_with_nothing() -> None:
    s = at(
        mtg_sim.Side(["Hill Giant"], library={"Wastes": 30}), mtg_sim.Side(library={"Wastes": 30})
    )
    s.end_turn(0)
    settle(s)
    view = s.view(0)
    assert view["players"][1]["life"] == 20 and not any("attacked" in x for x in log(view))


# ---- Every setting does what it does for one player ----


def test_attacking_with_everything() -> None:
    def game() -> Session:
        mine = mtg_sim.Side(["Hill Giant"] * 2, library={"Wastes": 30})
        s = at(mine, mtg_sim.Side(library={"Wastes": 30}))
        s.configure(attack_all=True)
        return s

    s = game()
    click(s, "Pass")
    settle(s)
    assert s.view(0)["players"][1]["life"] == 14
    # Also in a turn that is ended at once.
    s = game()
    s.end_turn(0)
    settle(s)
    assert s.view(0)["players"][1]["life"] == 14


def test_stopping_at_every_step_but_not_in_a_turn_that_is_ended() -> None:
    side = mtg_sim.Side(library={"Wastes": 30})
    s = at(side, side)
    s.configure(stop_always=True)
    steps = []
    while s.view(0)["active"] == 0:
        steps.append(s.view(0)["duel"]["step"])
        click(s, "Pass")
        settle(s)
    assert steps[:2] == ["PrecombatMain", "BeginCombat"] and steps[-1] == "End"
    # The opponent's as well.
    assert s.view(0)["duel"]["step"] == "Upkeep"
    s = at(side, side)
    s.configure(stop_always=True)
    s.end_turn(0)
    settle(s)
    assert s.view(0)["active"] == 1


def test_paying_by_hand() -> None:
    mine = mtg_sim.Side(["Mountain", "Mountain"], hand=["Shock"], library={"Wastes": 30})
    for autotap in (True, False):
        s = at(mine, mtg_sim.Side(library={"Wastes": 30}))
        s.configure(autotap=autotap)
        click(s, "Cast Shock")
        click(s, "Choose the opponent")
        settle(s)
        tapped = sum(c["tapped"] for c in s.view(0)["battlefield"])
        assert tapped == (1 if autotap else 0), autotap


def test_the_order_of_triggered_abilities() -> None:
    soul = ["Soul Warden", "Soul's Attendant"]
    mine = mtg_sim.Side(["Plains"] * 2 + soul, hand=["Grizzly Bears", "Savannah Lions"])
    for by_chance in (True, False):
        s = at(mine, mtg_sim.Side(library={"Wastes": 30}))
        s.configure(random_triggers=by_chance)
        click(s, "Cast Savannah Lions")
        settle(s)
        while (q := s.view(0)["question"]) and q["priority"] and s.view(0)["stack"]:
            click(s, "Pass")
            settle(s)
        assert bool(q and q["order"]) != by_chance


def test_the_same_shuffle_is_the_same_game() -> None:
    s = duel(first="random", seed=4)
    before = s.view(0)
    s.restart(same_shuffle=True)
    again = s.view(0)
    names = [[c["name"] for c in v["players"][0]["hand"]] for v in (before, again)]
    assert names[0] == names[1] and before["active"] == again["active"]


@pytest.mark.parametrize("opponent", ["copy", "list"])
@pytest.mark.parametrize("oldest", [True, False])
def test_which_printings_are_shown(opponent: str, oldest: bool) -> None:
    asked: list[Json] = []

    def get(url: str, data: Any) -> bytes:
        asked.append(json.dumps(data) + url)
        raise OSError("offline")

    app = App(get=get)
    deck = "4 Lightning Bolt (M10) 146\n36 Mountain (M10) 242"
    app.handle(
        "new",
        {
            "deck": deck,
            "players": 2,
            "opponent": opponent,
            "opponent_deck": "40 Forest (M10) 246",
            "images": True,
            "oldest": oldest,
        },
    )
    assert app.images
    printings = [p for p in app.images.wanted.values() if p]
    assert bool(printings) != oldest
    if not oldest:
        assert len(printings) == (2 if opponent == "copy" else 3)
    # What isn't in either list isn't fetched.
    assert "Wastes" not in app.images.wanted


def attacked(*mine: str) -> Session:
    """A game in which the opponent has just attacked with two creatures."""
    for seed in range(200):
        me = mtg_sim.Side([*mine], library={"Colossal Dreadmaw": 30})
        them = mtg_sim.Side(["Raging Goblin", "Hill Giant"], library={"Colossal Dreadmaw": 30})
        s = at(me, them, seed)
        s.end_turn(0)
        settle(s)
        view = s.view(0)
        if "blocks" in view["question"] and len(view["combat"]) == 2:
            return s
    raise AssertionError("they never attack with both")


def test_blocks_are_declared_at_once_and_in_any_order() -> None:
    s = attacked("Hill Giant", "Grizzly Bears", "Serra Angel")
    q = s.view(0)["question"]
    assert len(q["blocks"]) == 6 and q["must"] == []
    pairs = {b["text"]: b["pair"] for b in q["blocks"]}
    assert "Grizzly Bears blocks Raging Goblin" in pairs
    s.declare(0, [pairs["Serra Angel blocks Hill Giant"], pairs["Grizzly Bears blocks Hill Giant"]])
    settle(s)
    lines = log(s.view(0))
    assert "Serra Angel blocked Hill Giant" in lines and "Grizzly Bears blocked Hill Giant" in lines
    s = attacked("Hill Giant")
    s.declare(0, [])
    settle(s)
    assert s.view(0)["players"][0]["life"] == 16


def test_the_engine_says_which_blocks_are_legal() -> None:
    s = attacked("Hill Giant")
    before = s.view(0)
    with pytest.raises(ValueError, match="Hill Giant can't block like this"):
        # One creature can't block both.
        s.declare(0, [b["pair"] for b in before["question"]["blocks"]])
    assert s.view(0) == before


def test_what_has_died_is_still_named() -> None:
    mine = mtg_sim.Side(["Mountain"], hand=["Shock"], library={"Hill Giant": 30})
    s = at(mine, mtg_sim.Side(["Goblin Arsonist"], library={"Hill Giant": 30}))
    click(s, "Cast Shock")
    click(s, "Choose Goblin Arsonist")
    settle(s)
    lines = log(s.view(0))
    assert any(x.startswith("Goblin Arsonist triggered") for x in lines), lines


def test_no_answer_while_something_is_shown() -> None:
    s = duel()
    click(s, "No")
    settle(s)
    s.end_turn(0)
    assert s.view(0)["duel"]["waiting"] and s.view(0)["question"] is None
    with pytest.raises(ValueError):
        s.pick(0, 0)
    with pytest.raises(ValueError):
        s.end_turn(0)


def test_the_server() -> None:
    app = App()
    listed = app.handle("opponents", {})["opponents"]
    assert {x["id"] for x in listed} == opponents().keys()
    new = {"deck": MINE, "players": 2, "first": "me"}
    game = app.handle("new", {**new, "opponent": "elves"})["game"]
    assert game["duel"]["decks"] == ("40 cards", opponents()["elves"].name)
    assert game["players"][1]["library_size"] == 53
    game = app.handle("new", {**new, "opponent": "list", "opponent_deck": "40 Forest"})["game"]
    assert game["players"][1]["library_size"] == 33
    wrong = app.handle("new", {**new, "opponent": "list", "opponent_deck": "40 Forest\n1 Forst"})
    assert "Forst" in wrong["missing"]
    for other in ("krenko-commander", "nobody"):
        with pytest.raises(ValueError):
            app.handle("new", {**new, "opponent": other})
    for _ in range(5):
        assert app.handle("new", {**new, "opponent": "any"})["game"]["duel"]
    app.handle("stop", {"mine": False, "step": "End", "on": True})
    assert [False, "End"] in map(list, app.handle("new", new)["game"]["duel"]["stops"])
    assert app.handle("new", {"deck": MINE})["game"]["duel"] is None
