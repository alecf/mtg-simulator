"""The playtester: decklists, the session, and the server."""

import json
import random
import re
import sys
import threading
import typing
import urllib.error
import urllib.request
from typing import Any

import pytest

import mtg_sim
from mtg_playtest.decks import Imported, read
from mtg_playtest.server import App, make_server
from mtg_playtest.session import QUESTIONS, Seat, Session, label
from mtg_playtest.wording import is_just_mana
from mtg_sim import Position, Side, _native
from mtg_sim.types import Player

BURN = "20 Mountain\n4 Raging Goblin\n8 Lightning Bolt\n8 Hill Giant"


def test_lists_as_sites_write_them() -> None:
    deck = read(
        "About\nName Burn\n\nCommander\n1 Tarmogoyf (TSR) 235\n\nDeck\n4x Lightning Bolt (M10) 146 *F*\n"
        "2 shock [Removal]\nForest\n1 Lightnin Bolt\n\nSideboard\n3 Counterspell"
    )
    assert deck.main == {"Lightning Bolt": 4, "Shock": 2, "Forest": 1}
    assert deck.commanders == ["Tarmogoyf"]
    # The nearest name comes first.
    assert deck.missing.keys() == {"Lightnin Bolt"}
    assert deck.missing["Lightnin Bolt"][0] == "Lightning Bolt"


def click(s: Session, text: str) -> None:
    options = [o["text"] for o in s.view(0)["question"]["options"]]
    s.pick(0, options.index(text))


def start(deck: str, seed: int = 1) -> Session:
    s = Session(read(deck), seed=seed)
    assert s.view(0)["question"]["mulligan"]
    click(s, "No")  # No mulligan.
    return s


def test_a_blank_line_ends_the_commanders() -> None:
    deck = read("Commander\n\n1 Krenko, Mob Boss\n\n99 Mountain")
    assert (deck.commanders, dict(deck.main)) == (["Krenko, Mob Boss"], {"Mountain": 99})


def test_casting_pays_by_itself_and_can_be_undone() -> None:
    s = start("40 Mountain\n0 Shock\n20 Raging Goblin", seed=3)
    before = s.view(0)
    click(s, "Play Mountain")
    click(s, "Cast Raging Goblin")
    after = s.view(0)
    assert sorted((c["name"], c["tapped"]) for c in after["battlefield"]) == [
        ("Mountain", True),
        ("Raging Goblin", False),
    ]
    s.undo()
    s.undo()
    assert s.view(0) == before


def test_attacking_with_everything() -> None:
    s = start("20 Mountain\n40 Raging Goblin", seed=3)
    with pytest.raises(ValueError):
        s.attack_all(0)
    while s.view(0)["turn"] < 5 or not s.view(0)["question"]["attack"]:
        texts = [o["text"] for o in s.view(0)["question"]["options"]]
        wanted = ("Play Mountain", "Cast Raging Goblin", "Leave out Raging Goblin", "Pass")
        click(s, next(w for w in wanted if w in texts))
    before = s.view(0)
    mine = [c["id"] for c in before["battlefield"] if c["name"] == "Raging Goblin"]
    assert len(mine) > 2
    s.attack_all(0)
    after = s.view(0)
    assert after["players"][1]["life"] == before["players"][1]["life"] - len(mine)
    s.undo()
    assert s.view(0) == before
    # Whoever was left out before stays out.
    s.pick(0, 0)
    s.attack_all(0)
    assert s.view(0)["players"][1]["life"] == before["players"][1]["life"] - len(mine) + 1


def test_restarting_with_the_same_shuffle() -> None:
    s = Session(read(BURN), seed=5)
    names = [c["name"] for c in s.view(0)["players"][0]["hand"]]
    click(s, "No")
    s.restart(same_shuffle=True)
    assert [c["name"] for c in s.view(0)["players"][0]["hand"]] == names


def test_passing_stops_in_each_of_your_turns() -> None:
    s = start("60 Island")
    for turn in (1, 2, 3):
        view = s.view(0)
        assert (view["turn"], view["step"]) == (turn, "Precombat main")
        click(s, "Pass")
        while s.view(0)["turn"] == turn:  # Discarding, later on.
            s.pick(0, 0)


def test_no_stops_just_to_make_mana() -> None:
    # Only the first land can be played in a turn, and nothing can be cast with it.
    s = start("30 Shivan Reef\n30 Counterspell", seed=2)
    turns = set()
    for _ in range(40):
        view = s.view(0)
        if view["over"]:
            break
        texts = [o["text"] for o in view["question"]["options"]]
        if view["question"]["priority"]:
            assert any(t.startswith(("Play ", "Cast ")) for t in texts), texts
            turns.add(view["turn"])
        s.pick(0, next((i for i, t in enumerate(texts) if t.startswith("Play ")), 0))
    assert len(turns) > 3
    s = start("30 Shivan Reef\n30 Counterspell", seed=2)
    s.configure(stop_always=True, autotap=True)
    click(s, "Play Shivan Reef")
    assert s.view(0)["turn"] == 1


@pytest.mark.parametrize(
    ("name", "expected"),
    [("Shivan Reef", True), ("Lotus Petal", True), ("Ashnod's Altar", False), ("Shock", False)],
)
def test_what_is_just_for_mana(name: str, expected: bool) -> None:
    [found] = [c for c in json.loads(_native.definitions()) if c["name"] == name]
    assert all(is_just_mana(a) == expected for a in found["abilities"])


def test_cards_go_back_only_once_a_hand_is_kept() -> None:
    s = Session(read(BURN), seed=5)
    hands = []
    for n in range(1, 4):
        click(s, "Yes")
        view = s.view(0)
        assert view["question"]["mulligan"] and f"put {n} card" in view["question"]["text"]
        hands.append([c["id"] for c in view["players"][0]["hand"]])
        assert len(hands[-1]) == 7
    assert len(set(map(tuple, hands))) == 3
    before = s.view(0)
    click(s, "No")
    assert "bottom" in s.view(0)["question"]["text"]
    s.undo()
    assert s.view(0) == before
    click(s, "No")
    for _ in range(3):
        s.pick(0, 0)
    after = s.view(0)
    assert (after["turn"], after["players"][0]["hand_size"]) == (1, 4)
    assert not after["question"]["mulligan"]


KRENKO = "Commander\n1 Krenko, Mob Boss\n\nDeck\n59 Mountain"


@pytest.mark.parametrize(("deck", "life", "cards"), [(BURN, 20, 40), (KRENKO, 40, 60)])
def test_how_a_game_starts(deck: str, life: int, cards: int) -> None:
    # What is beside the deck doesn't count.
    s = Session(read(deck + "\n\nSideboard\n3 Shock"), seed=5)
    click(s, "No")
    o = json.loads(s._game.observe(0))
    assert [p["life"] for p in o["players"]] == [life, life]
    zones = [p["library_size"] + p["hand_size"] for p in o["players"]]
    assert [zones[0] + len(s.deck.commanders), zones[1]] == [cards, cards]


def test_a_commander_deck_alone_starts_as_in_multiplayer() -> None:
    s = Session(read(KRENKO), seed=5)
    question = s.view(0)["question"]
    assert question["mulligan"] and "free" in question["text"]
    click(s, "Yes")
    question = s.view(0)["question"]
    assert question["mulligan"] and question["text"] == "Take a mulligan?"
    click(s, "Yes")
    assert "put 1 card back" in s.view(0)["question"]["text"]
    s.undo()
    click(s, "No")
    # The first player draws, too.
    after = s.view(0)
    assert (after["turn"], after["players"][0]["hand_size"]) == (1, 8)


@pytest.mark.parametrize(
    ("deck", "seats"), [(BURN, ("human", "idle")), (KRENKO, ("human", "human"))]
)
def test_other_games_start_by_the_rules_for_two(deck: str, seats: tuple[Seat, ...]) -> None:
    s = Session(read(deck), seats=seats, seed=5)
    assert "free" not in s.view(0)["question"]["text"]
    before = s._game.copy()
    s.pick(0, 0)
    if "human" in seats[1:]:
        s.pick(1, 1)
    assert "put 1 card back" in s.view(0)["question"]["text"]
    s._game, s._declared = before, {}
    for player in (0, 1)[: seats.count("human")]:
        s.pick(player, 1)
    after = s.view(0)
    assert (after["turn"], after["players"][0]["hand_size"]) == (1, 7)


def test_mulligans_down_to_nothing_and_with_serum_powder() -> None:
    s = Session(read(BURN), seed=5)
    for _ in range(7):
        click(s, "Yes")
    # All seven have to go, and there is no eighth mulligan.
    assert "bottom" in s.view(0)["question"]["text"]
    s = Session(read("60 Serum Powder"), seed=5)
    click(s, "Done")
    click(s, "Yes")
    assert "bottom" in s.view(0)["question"]["text"]
    # Two people declare one after the other.
    s = Session(read(BURN), seats=("human", "human"), seed=1)
    for player in (0, 1, 0, 1):
        s.pick(player, 0)
    assert s.view(0)["question"]["mulligan"] and s.view(1)["question"] is None


def triggers(*, randomly: bool) -> Session:
    """Two different abilities trigger at the same time when a creature enters."""
    side = mtg_sim.Side(
        hand=["Raging Goblin"],
        battlefield=["Mountain", "Soul Warden", "Impact Tremors", "Soul's Attendant"],
        library={"Mountain": 9},
    )
    s = Session(
        Imported(), seed=1, position=mtg_sim.Position([side, mtg_sim.Side(library={"Wastes": 9})])
    )
    s.configure(stop_always=False, autotap=True, random_triggers=randomly)
    click(s, "Cast Raging Goblin")
    return s


def test_ordering_triggered_abilities() -> None:
    assert not (triggers(randomly=True).view(0)["question"] or {"order": False})["order"]
    s = triggers(randomly=False)
    before = s.view(0)
    assert before["question"]["order"]
    s.order_randomly(0)
    assert not s.view(0)["question"]["order"]
    with pytest.raises(ValueError):
        s.order_randomly(0)
    s.undo()
    assert s.view(0) == before


def test_nothing_hidden_is_sent() -> None:
    s = Session(read(BURN), seats=("human", "human"), seed=1)
    text = json.dumps(s.view(0))
    assert s.view(0)["players"][1]["hand"] == []
    assert s.view(1)["question"] is None
    assert str(s.seed) not in text.split() and "seed" not in text
    with pytest.raises(ValueError):
        s.pick(1, 0)


def test_random_games_with_all_cards_never_get_stuck() -> None:
    names = mtg_sim.card_names()
    finished = 0
    for seed in range(40):
        rng = random.Random(seed)
        deck = Imported()
        deck.main.update(rng.sample(names, 35))
        deck.main.update({b: 5 for b in ("Plains", "Island", "Swamp", "Mountain", "Forest")})
        s = Session(deck, seed=seed)
        s.configure(stop_always=seed % 4 == 0, autotap=seed % 3 != 0, random_triggers=seed % 2 == 0)
        for _ in range(600):
            view = s.view(0)
            if view["over"]:
                finished += 1
                break
            assert view["question"]["options"], view["question"]
            json.dumps(view)
            s.pick(0, rng.randrange(len(view["question"]["options"])))
    assert finished > 0


def test_an_error_in_the_engine_changes_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    s = Session(read(BURN), seed=1)
    s.pick(0, 1)
    before = s.view(0)

    def broken(self: Session) -> None:
        raise RuntimeError("a panic")

    with monkeypatch.context() as m:
        m.setattr(Session, "_advance", broken)
        with pytest.raises(RuntimeError):
            s.pick(0, before["question"]["primary"])
    assert s.view(0) == before


def test_an_older_page_answers_nothing() -> None:
    app = App()
    old = app.handle("new", {"deck": BURN})
    new = app.handle("pick", {"index": 1, "now": old["now"]})
    # Another tab still shows the first question.
    for action in ("pick", "undo"):
        assert app.handle(action, {"index": 0, "now": old["now"]}) == new
    assert app.handle("undo", {"now": new["now"]})["game"] == old["game"]
    assert app.handle("settings", {"show_mana": True, "now": old["now"]})["game"]


def test_the_click_after_an_error_counts() -> None:
    app = App()
    shown = app.handle("new", {"deck": BURN})
    with pytest.raises(ValueError):
        app.handle("pick", {"index": 99, "now": shown["now"]})
    after = app.handle("pick", {"index": 1, "now": shown["now"]})
    assert after["game"] != shown["game"]


def test_the_server() -> None:
    server = make_server(0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}"

    def post(action: str, **data: object) -> dict[str, object]:
        headers = {"Content-Type": "application/json"}
        r = urllib.request.Request(f"{url}/api/{action}", json.dumps(data).encode(), headers)
        with urllib.request.urlopen(r) as answer:
            out: dict[str, object] = json.load(answer)
            return out

    try:
        assert b"Playtest" in urllib.request.urlopen(url).read()
        assert post("state") == {"game": None}
        assert post("new", deck="4 No Such Card")["missing"] == {"No Such Card": []}
        assert post("new", deck=BURN)["game"]
        assert post("pick", index=1)["game"]
        # Whatever goes wrong, the page gets to know it.
        for index in ("x", float("inf")):
            with pytest.raises(urllib.error.HTTPError) as e:
                post("pick", index=index)
            assert json.load(e.value)["error"]
    finally:
        server.shutdown()
        server.server_close()


# ---- What is beside the deck ----


def test_an_address_without_what_asks_moxfield(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "mtg_playtest.moxfield", None)
    with pytest.raises(ValueError, match="bookmark"):
        App().handle("moxfield", {"url": "https://moxfield.com/decks/x"})


def test_a_companion_and_a_sideboard() -> None:
    # Some sites write the companion twice.
    deck = read(
        "Companion\n1 Umori, the Collector\n\nDeck\n30 Hill Giant\n30 Mountain\n\n"
        "Sideboard\n1 Umori, the Collector\n2 Shock\n1 No Such Card\n\nMaybeboard\n1 Opt"
    )
    assert deck.side == {"Umori, the Collector": 1, "Shock": 2}
    assert (deck.left_out, deck.missing) == (["No Such Card"], {})
    s = Session(deck, seed=1)
    question = s.view(0)["question"]
    assert question["text"] == "Do you reveal a companion?"
    # It can be looked at before that is answered, but not by the other player.
    assert "Umori, the Collector" in [c["name"] for c in s.view(0)["players"][0]["sideboard"]]
    assert "Umori" not in str(s.view(1))
    click(s, "Choose Umori, the Collector")
    assert s.view(0)["question"]["mulligan"]
    s.undo()
    assert s.view(0)["question"] == question


def test_a_commander_deck_has_only_a_companion() -> None:
    deck = read(
        "Commander\n1 Krenko, Mob Boss\n\nCompanion\n1 Umori, the Collector\n\n"
        "Deck\n99 Mountain\n\nSideboard\n1 Shock"
    )
    assert deck.side == {"Umori, the Collector": 1}


def test_conspiracies() -> None:
    s = Session(
        read("40 Mountain\n20 Hill Giant\n1 Backup Plan\nSB: 1 Muzzio's Preparations"), seed=1
    )
    assert s.view(0)["question"]["text"] == "Which conspiracies do you use?"
    click(s, "Choose Backup Plan")
    click(s, "Choose Muzzio's Preparations")
    assert s.view(0)["question"]["text"] == "Muzzio's Preparations: Choose a card name"
    click(s, "Hill Giant")
    # There was an error here, so that the game couldn't go on.
    question = s.view(0)["question"]
    assert question["text"] == "Which opening hand do you keep?"
    assert all(o["text"].count(",") == 6 for o in question["options"])
    s.pick(0, 0)
    click(s, "No")
    [mine] = [c for c in s.view(0)["command"] if c["name"] == "Muzzio's Preparations"]
    assert mine["state"] == ["face down", "named Hill Giant"]
    seen = str(s.view(1))
    assert "Muzzio" not in seen and "Hill Giant" not in seen
    click(s, "Turn Muzzio's Preparations face up")
    assert "named Hill Giant" in str(s.view(1))


def test_what_was_noted_in_a_draft() -> None:
    cards = "20 Lurking Automaton\n4 Regicide\n36 Forest"
    deck = read(cards + "\n\nDraft notes\nlurking automaton: 3\nRegicide: red, Green")
    assert deck.notes == {"Lurking Automaton": [3], "Regicide": ["Red", "Green"]}
    app = App()
    # Without them, the page says so.
    [remark] = app.handle("new", {"deck": cards})["remarks"]
    assert "Lurking Automaton, Regicide" in remark and "Draft notes" in remark
    assert app.handle("new", {"deck": cards + "\nDraft notes\nRegicide: Red\nLurking Automaton: 0"})[
        "remarks"
    ] == []  # fmt: skip
    tracker = "20 Cogwork Tracker\n40 Wastes"
    [remark] = app.handle("new", {"deck": tracker})["remarks"]
    assert "“opponent”" in remark
    deck = read(tracker + "\nDraft notes\nCogwork Tracker: opponent")
    s = Session(deck, ("human", "human"))
    seen = mtg_sim.types.observation_from_json(json.loads(s._game.observe(0)))
    assert [p.notes[0][1] for p in seen.players] == [Player(1), Player(0)]
    with pytest.raises(ValueError, match="Cogwork Tracker: opponent"):
        read(tracker + "\nDraft notes\nCogwork Tracker: 2")
    with pytest.raises(ValueError, match="Hill Giant: 3"):
        read(cards + "\nDraft notes\nHill Giant: 3")


# ---- What is asked ----


def test_every_question_is_in_plain_words() -> None:
    worked_out = {"ChooseObjects"}
    assert set(typing.get_args(mtg_sim.types.Reason)) == QUESTIONS.keys() | worked_out


#: One of each kind, as the engine writes them.
CHOICES: list[Any] = [
    "Pass", "Pay", "Done", "AllModes", "NormalCost", "PayLife",
    *({k: 5} for k in (
        "PlayLand", "PlayBack", "Cast", "Instead", "Splice", "Object", "Undo", "Keep",
    )),
    *({k: 0} for k in (
        "Player", "Mode", "EndEffect", "AlternativeCost", "OptionalCost", "PayGeneric", "PayWith",
        "PayPart", "Sticker", "Pile",
    )),
    *({k: {"obj": 5, "ability": 0}} for k in (
        "Activate", "Special", "OpeningHand", "Ignore", "Because",
    )),
    {"CastAs": {"card": 5, "form": "Bestowed"}}, {"CastAs": {"card": 5, "form": {"Side": 1}}},
    {"TurnFaceUp": {"obj": 5, "way": 0}}, {"Door": {"obj": 5, "half": 0}},
    {"Spend": {"kind": "Red", "source": 5, "snow": False, "special": False}},
    {"Offer": {"effect": 0, "rule": 0}}, {"RollPlanarDie": {"cost": 1}},
    {"Hand": {"from": 0, "to": 7}}, {"CastWith": {"by": 0, "cost": 1}}, {"PayMana": "Red"},
    {"AfterRoll": {"obj": 5, "ability": 0, "die": 0, "result": 3, "change": 1}},
    {"Reroll": {"die": 0, "result": 3}}, {"IgnoreRoll": {"die": 0, "result": 3}},
    {"ExchangeRoll": {
        "obj": 5, "ability": 0, "die": 0, "result": 3, "power": True, "number": 2,
    }},
    {"IgnoreFace": {"die": 0, "face": "Chaos"}}, {"Sector": "Alpha"}, {"ToZone": "Graveyard"},
    {"Counter": {"on": 5, "kind": 0}}, {"Reduce": {"source": 5, "ability": 0}},
    {"Replace": {"source": 5, "nth": 0, "on": None}}, {"Trigger": {"source": 5, "waiting": 0}},
    {"Mana": "Red"}, {"Word": {"Color": "Red"}}, {"LifeTotal": {"player": 0, "of": 1}},
    {"ChangeTarget": {"part": 0, "target": 0, "nth": 0}},
]  # fmt: skip


def test_no_choice_is_in_the_words_of_the_engine() -> None:
    kinds = {type(mtg_sim.types._choice(c)) for c in CHOICES}
    assert kinds == set(typing.get_args(mtg_sim.types.Choice)), "one is missing here"
    for c in CHOICES:
        said = str(label({"Choose": c}, {}, 0)["text"])
        assert not re.search(r'["\[\]_]|\{\w\w|[a-z][A-Z]|None|True|False', said), said


def test_choices_in_plain_words() -> None:
    def said(choice: object) -> str:
        return str(label({"Choose": choice}, {}, 0)["text"])

    assert said({"RollPlanarDie": {"cost": 0}}) == "Roll the planar die"
    assert said({"RollPlanarDie": {"cost": 2}}) == "Roll the planar die for {2}"
    assert said({"IgnoreFace": {"die": 0, "face": "Chaos"}}) == "Ignore the chaos"
    assert said({"LifeTotal": {"player": 0, "of": 1}}) == "You get the opponent's life total"


def test_names_are_sent_as_they_are_sought() -> None:
    """There are tens of thousands of them, and every card can be named."""
    app = App()
    side = Side(["Island"] * 2, hand=["Pithing Needle"], library="20 Shock")
    s = Session(
        Imported(), ("human", "human"), position=Position([side, Side([], library="20 Shock")])
    )
    app.session = s
    while s._decision()["reason"] != "ChooseWord":
        texts = [o["text"] for o in s.view(0)["question"]["options"]]
        s.pick(0, next((i for i, t in enumerate(texts) if "Pithing Needle" in t), 0))
    out = app.handle("state", {})
    first = out["game"]["question"]
    assert len(first["options"]) == 60 and first["found"] > 30_000
    assert len(json.dumps(out)) < 20_000
    found = app.handle("state", {"sought": " bolt"})["game"]["question"]
    texts = [o["text"].lower() for o in found["options"]]
    begin = [t.startswith("bolt") for t in texts]
    # Those that begin with it are first.
    assert all("bolt" in t for t in texts) and any(begin) and begin == sorted(begin, reverse=True)
    exact = app.handle("state", {"sought": "Lightning Bolt"})["game"]["question"]
    assert [o["text"] for o in exact["options"]] == ["Lightning Bolt"] and exact["found"] == 1
    assert not app.handle("state", {"sought": "no such name"})["game"]["question"]["options"]
    # Where it is among all of them is what picks it.
    app.handle("pick", {"index": exact["places"][0], "now": app.now})
    assert "Lightning Bolt" in json.dumps(json.loads(s._game.observe(0))["battlefield"])
