"""How the page lays out the battlefield, and what it needs to know for that.

The layout itself is a function that needs only Node. What the page makes of it is looked at in
Chrome through Playwright. Without them, those tests are skipped."""

import itertools
import json
import random
import shutil
import subprocess
import time
from collections import Counter
from collections.abc import Sequence
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from test_playtest_duel import at, attacked, duel, log

import mtg_playtest
import mtg_sim
from mtg_playtest.decks import Imported, read
from mtg_playtest.server import App
from mtg_playtest.session import Session, bound, likeness, say
from mtg_playtest.wording import Told
from mtg_sim import Permanent

PAGE = (Path(mtg_playtest.__file__).parent / "index.html").read_text(encoding="utf-8")
Json = Any


def session(
    mine: Sequence[Permanent | str], theirs: Sequence[Permanent | str], *hand: str
) -> Session:
    sides = [
        mtg_sim.Side(mine, hand=hand, library={"Mountain": 30}),
        mtg_sim.Side(theirs, library={"Wastes": 30}),
    ]
    s = Session(Imported(), seed=1, position=mtg_sim.Position(sides))
    s.configure(stop_always=True, autotap=True)
    return s


def click(s: Session, text: str) -> None:
    options = [o["text"] for o in s.view(0)["question"]["options"]]
    s.pick(0, options.index(text))


def to_attackers(s: Session) -> None:
    while not s.view(0)["question"]["attack"]:
        click(s, "Pass")


# ---- What the page is told ----


def test_what_is_the_same_in_every_way_is_alike() -> None:
    giants: list[Permanent | str] = [
        "Hill Giant",
        "Hill Giant",
        Permanent("Hill Giant", tapped=True),
        Permanent("Hill Giant", counters={"+1/+1": 1}),
        Permanent("Hill Giant", damage=1),
    ]
    like = [c["like"] for c in session(giants, ["Hill Giant"]).view(0)["battlefield"]]
    assert like[0] == like[1]
    assert len(set(like)) == 5  # Another player's isn't like them either.


def test_what_is_face_down_is_what_it_is_now() -> None:
    # Its owner sees which card it is, but it is a 2/2 creature without a color. [CR 708.2]
    s = session(["Island"] * 3, [], "Willbender")
    click(s, "Cast Willbender face down for {3} (Morph {1}{U})")
    while s.view(0)["stack"]:
        click(s, "Pass")
    [mine] = [c for c in s.view(0)["battlefield"] if "Land" not in c["types"]]
    assert mine["name"] == "Willbender" and mine["state"] == ["face down"]
    assert (mine["size"], mine["colors"], mine["type"]) == ("2/2", [], "Creature")
    [theirs] = [c for c in s.view(1)["battlefield"] if "Land" not in c["types"]]
    assert "Willbender" not in str(theirs)


def tokens_after(*texts: str, there: Sequence[str] = ()) -> list[int]:
    """How many tokens are in each pile, after two Soldiers and then this."""
    lands = ["Plains"] * 9 + ["Mountain"] * 4 + ["Swamp"] * 2 + ["Forest"] * 2 + ["Island"] * 3
    cards = [t.removeprefix("Cast ") for t in texts if t.startswith("Cast ")]
    s = session([*lands, *there], ["Hill Giant"], "Raise the Alarm", *cards)
    for text in ("Cast Raise the Alarm", "Pass", *texts):
        click(s, text)
    return sorted(Counter(c["like"] for c in s.view(0)["battlefield"] if c["token"]).values())


@pytest.mark.parametrize(
    ("texts", "piles"),
    [
        ((), [2]),
        (("Cast Raise the Alarm", "Pass"), [4]),
        (("Cast Glorious Anthem", "Pass", "Cast Raise the Alarm", "Pass"), [4]),
        # Whatever made them.
        (("Cast Captain's Call", "Pass"), [5]),
        (("Cast Giant Growth", "Choose Soldier Token", "Pass"), [1, 1]),
        (("Cast Battlegrowth", "Choose Soldier Token", "Pass"), [1, 1]),
        # One of them can't block, which its characteristics don't show.
        (("Cast Panic Attack", "Choose Soldier Token", "Done", "Pass"), [1, 1]),
        (("Cast Cackling Counterpart", "Choose Soldier Token", "Pass"), [3]),
    ],
)  # fmt: skip
def test_which_tokens_are_in_one_pile(texts: tuple[str, ...], piles: list[int]) -> None:
    assert tokens_after(*texts) == piles


def test_tokens_with_different_pictures_are_in_different_piles() -> None:
    s = session(["Plains"] * 9, [], "Raise the Alarm", "Captain's Call")
    for text in ("Cast Raise the Alarm", "Pass", "Cast Captain's Call", "Pass"):
        click(s, text)
    token = next(o for o in json.loads(s._game.observe(0))["battlefield"] if o["token"])
    same = [likeness({**token, "id": i, "maker": m}, "1.jpg", False) for i, m in enumerate("ab")]
    assert same[0] == same[1]
    assert likeness(token, "2.jpg", False) not in same


def test_what_is_sacrificed_later_is_not_like_the_others() -> None:
    now: Json = {"lasting": [], "delayed": [], "objects": []}
    assert bound(now) == {}
    ability = {"body": {"effects": [{"Sacrifice": {"what": [{"Among": {"Slot": "it"}}]}}]}}
    slots = {"it": [{"Object": 7}], "other": [{"Object": 8}]}
    now["delayed"] = [{"ability": ability, "slots": slots, "controller": 0}]
    assert list(bound(now)) == [7]


def test_options_have_names() -> None:
    # The first said "Mode 1", and the other `Door: a card {"half": 0}`.
    s = session(["Swamp", "Swamp", "Restricted Office"], [], "Boot Nipper")
    said = [o["text"] for o in s.view(0)["question"]["options"]]
    assert "Unlock Restricted Office {2}{W}{W}" not in said, "it can't be paid for"
    click(s, "Cast Boot Nipper")
    while (question := s.view(0)["question"])["priority"]:
        click(s, "Pass")
    assert [o["text"] for o in question["options"]] == ["Deathtouch", "Lifelink"]
    s = session(["Plains"] * 4 + ["Restricted Office"], [])
    said = [o["text"] for o in s.view(0)["question"]["options"]]
    assert "Unlock Restricted Office {2}{W}{W}" in said


def test_what_is_in_a_pile() -> None:
    s = session(["Island"] * 7, [], "Sphinx of Uthuun")
    click(s, "Cast Sphinx of Uthuun")
    while (question := s.view(0)["question"]) is None or question["priority"]:
        if question:
            click(s, "Pass")
        else:
            s.pick(1, 0)
    said = [o["text"] for o in question["options"]]
    assert [t.split(":")[0] for t in said] == ["Pile 1", "Pile 2"]
    assert sum(t.count("Mountain") for t in said) == 5


def test_declaring_attackers_in_any_order() -> None:
    s = session(["Hill Giant"] * 3 + ["Raging Goblin", "Mountain"], [])
    to_attackers(s)
    question = s.view(0)["question"]
    pairs = [p["pair"] for p in question["pairs"]]
    assert len(pairs) == 4 and question["must"] == [] and question["picked"] == []
    assert question["pairs"][0]["text"] == "Hill Giant attacks the opponent"
    before = s.view(0)
    s.declare(0, [pairs[3], pairs[1]])
    after = s.view(0)
    assert sorted(a["card"] for a in after["combat"]) == [pairs[1][0], pairs[3][0]]
    s.undo()
    assert s.view(0) == before
    with pytest.raises(ValueError, match="can't attack"):
        s.declare(0, [[pairs[0][0], {"Player": 0}]])
    assert s.view(0) == before
    s.declare(0, [])
    assert s.view(0)["combat"] == []


def test_a_hundred_attackers_take_no_time() -> None:
    s = session(["Grizzly Bears"] * 150, [])
    start = time.process_time()
    to_attackers(s)
    s.declare(0, [p["pair"] for p in s.view(0)["question"]["pairs"]][:140])
    assert len(s.view(0)["combat"]) == 140
    s.undo()
    s.attack_all(0)
    assert len(s.view(0)["combat"]) == 150
    assert time.process_time() - start < 1.5


def test_who_must_attack_is_known() -> None:
    s = session(["Juggernaut", "Hill Giant"], [])
    to_attackers(s)
    question = s.view(0)["question"]
    [must] = question["must"]
    assert must == question["pairs"][0]["pair"]
    with pytest.raises(ValueError, match="Juggernaut has to attack"):
        s.declare(0, [])


def test_what_has_been_picked_so_far() -> None:
    s = session(["Hill Giant", "Raging Goblin"], [])
    to_attackers(s)
    click(s, "Hill Giant attacks the opponent")
    giant = s.view(0)["battlefield"][0]["id"]
    assert s.view(0)["question"]["picked"] == [{"kind": "attack", "what": {"Object": giant}}]


# ---- The layout ----

CHECK = """
const { cases } = JSON.parse(require("fs").readFileSync(0, "utf8"));
console.log(JSON.stringify(cases.map(([sides, w, h]) => arrange(sides, w, h))));
"""


def layouts(cases: list[Json]) -> list[Json]:
    node = shutil.which("node")
    if node is None:
        pytest.skip("needs Node")
    code = PAGE.split("/* arrange:begin */")[1].split("/* arrange:end */")[0]
    done = subprocess.run(
        [node, "-e", code + CHECK],
        input=json.dumps({"cases": cases}),
        capture_output=True,
        text=True,
        check=True,
    )
    out: list[Json] = json.loads(done.stdout)
    return out


def side(*counts: int, scale: float = 1, rng: random.Random | None = None) -> Json:
    """Creatures, others, and lands."""

    def unit() -> Json:
        behind = rng.choice([0, 0, 0, 0, 0, 1, 2, 6]) if rng else 0
        return {"behind": behind, "more": rng.randrange(3) if rng and not behind else 0}

    rows = [
        {"scale": 0.8 if i == 2 else 1, "back": i > 0, "units": [unit() for _ in range(n)]}
        for i, n in enumerate(counts)
        if n
    ]
    return {"scale": scale, "rows": rows}


def test_nothing_leaves_its_field_and_no_rows_meet() -> None:
    rng = random.Random(5)
    sizes = [(970, 458), (970, 340), (1250, 640), (1610, 750), (2250, 1010), (700, 300)]
    cases: list[Json] = []
    for _ in range(300):
        n = rng.choice([1, 4, 12, 30])
        theirs = side(*(rng.randrange(n + 1) for _ in range(3)), scale=0.88, rng=rng)
        mine = side(*(rng.randrange(n + 1) for _ in range(3)), rng=rng)
        cases.append([[theirs, mine] if theirs["rows"] else [mine], *rng.choice(sizes)])
    for (sides, width, height), places in zip(cases, layouts(cases), strict=True):
        assert places[0]["top"] == 0
        end = 0
        for given, field in zip(sides, places, strict=True):
            assert field["top"] >= end
            end = field["top"] + field["height"]
            assert end <= height + 0.01
            for row, units in zip(given["rows"], field["rows"], strict=True):
                assert len(row["units"]) == len(units["units"])
                for u in units["units"]:
                    # With room for the edges that shine, and for what is turned. In the
                    # worst case there is less of it, as of everything.
                    edge = 10 if u["w"] >= 40 * given["scale"] else 1
                    assert u["x"] >= edge and u["x"] + u["width"] <= width - edge
                    assert u["y"] >= edge and u["y"] + u["height"] <= field["height"] - edge
            for i, a in enumerate(field["rows"]):
                for b in field["rows"][i + 1 :]:
                    apart = max(
                        b["top"] - a["top"] - a["height"],
                        a["top"] - b["top"] - b["height"],
                        b["x"] - a["x"] - a["width"],
                        a["x"] - b["x"] - b["width"],
                    )
                    assert apart >= (14 if a["units"][0]["w"] >= 40 else 2)


def test_cards_get_smaller_before_they_cover_each_other() -> None:
    counts = [1, 6, 9, 12, 20, 40, 60]
    cases = [[[side(n, n // 3, n // 2)], 970, 458] for n in counts]
    shown = [
        (u["w"], min(x["seen"] / x["w"] for r in field["rows"] for x in r["units"]))
        for [field] in layouts(cases)
        for u in field["rows"][0]["units"][:1]
    ]
    assert shown[0][0] == 126
    for w, seen in shown:
        assert seen >= 0.98 or w <= 84
        assert w >= 40 and seen >= 0.5
    assert [w for w, _ in shown] == sorted((w for w, _ in shown), reverse=True)


def between_two(
    mine: Sequence[Permanent | str], theirs: Sequence[Permanent | str], *hand: str, **library: int
) -> Session:
    """Like `session`, but both players are asked."""
    sides = [
        mtg_sim.Side(mine, hand=hand, library=library or {"Mountain": 30}),
        mtg_sim.Side(theirs, hand=["Shock"], library={"Craw Wurm": 30}),
    ]
    s = Session(Imported(), ("human", "human"), seed=1, position=mtg_sim.Position(sides))
    s.configure(stop_always=True)
    return s


def asked(s: Session) -> int:
    return next(p for p in (0, 1) if s.view(p)["question"])


def resolve(s: Session) -> None:
    """Everybody passes until something else is asked, or the stack is empty."""
    while s.view(0)["stack"] and s.view(asked(s))["question"]["priority"]:
        answer(s, "Pass")


def answer(s: Session, text: str) -> None:
    """By whoever is asked."""
    me = asked(s)
    options = [o["text"] for o in s.view(me)["question"]["options"]]
    s.pick(me, options.index(text))


def test_who_asks_while_something_resolves() -> None:
    s = between_two(["Psychic Battle", "Mountain"], ["Hill Giant"], "Lightning Bolt")
    answer(s, "Cast Lightning Bolt")
    answer(s, "Choose Hill Giant")
    resolve(s)
    # Theirs is better, and everybody sees what was revealed.
    question = s.view(1)["question"]
    assert question["text"] == "Psychic Battle: Do you want to do this?"
    for player in (0, 1):
        assert [c["name"] for c in s.view(player)["players"][1]["library"]] == ["Craw Wurm"]


def test_a_card_cast_through_the_mask() -> None:
    s = between_two(["Illusionary Mask"] + ["Forest"] * 6, ["Mountain"], "Colossal Dreadmaw")
    mask = next(o["text"] for o in s.view(0)["question"]["options"] if "Mask" in o["text"])
    answer(s, mask)
    answer(s, "6")
    resolve(s)
    assert s.view(0)["question"]["text"] == "Illusionary Mask: Cast this now?"
    answer(s, "Choose Colossal Dreadmaw")
    for on in ("stack", "battlefield"):
        assert "Colossal Dreadmaw" in [c["name"] for c in s.view(0)[on]]
        assert "Face-down card" in [c["name"] for c in s.view(1)[on]]
        assert "Dreadmaw" not in str(s.view(1))
        resolve(s)


def test_the_source_of_an_ability_that_is_gone() -> None:
    s = between_two(["Mogg Fanatic", "Mogg Fanatic"], ["Hill Giant"])
    fanatic = next(o["text"] for o in s.view(0)["question"]["options"] if "Fanatic" in o["text"])
    answer(s, fanatic)
    answer(s, "Choose Hill Giant")
    assert [c["from"] for c in s.view(0)["stack"]] == ["Mogg Fanatic"]
    assert s.view(0)["question"]["passing"] == "Let Mogg Fanatic's ability resolve"


def test_what_a_face_down_creature_is_given_and_its_name() -> None:
    bender = Permanent("Willbender", face_down="Cast")
    aura = Permanent("Presence of Gond", on=bender)
    s = between_two([bender, aura], ["Mountain"])
    [create] = [o["text"] for o in s.view(0)["question"]["options"] if "Will" in o["text"]]
    # By the text of the Aura if that is known, and else with its name.
    assert "{T}: Create" in create and "Morph" not in create
    if s.texts is None:
        assert create.endswith("(from Presence of Gond)")
    answer(s, create)
    assert asked(s) == 1 and "Willbender" not in str(s.view(1))
    assert s.view(1)["question"]["passing"] == "Let Face-down card's ability resolve"
    answer(s, "Cast Shock")
    assert "Willbender" not in str(s.view(1))
    answer(s, "Choose Face-down card")
    # Everybody sees what it was as it dies. [CR 708.9]
    assert "Willbender" in [c["name"] for c in s.view(1)["players"][0]["graveyard"]]


def test_what_is_given_is_said_as_by_what_gives_it() -> None:
    [given] = json.loads(mtg_sim._native.definition_with("Presence of Gond") or "")["abilities"][1][
        "Static"
    ]["does"]
    cards = {1: {"face": None, "chars": {"name": "Presence of Gond"}}}
    said = 'Enchant creature\nEnchanted creature has "{T}: Create a 1/1 token."'
    texts: Any = SimpleNamespace(of=lambda _: said)
    told = Told(given["Gain"])
    assert say(told, 0, cards, texts) == "{T}: Create a 1/1 token."
    assert say(told, 0, cards, None) == "{T}: Create (from Presence of Gond)"


def test_which_target_is_changed() -> None:
    s = between_two(["Mountain"] * 2, ["Spellskite", "Hill Giant", "Craw Wurm"], "Arc Trail")
    for a in ("Cast Arc Trail", "Choose Hill Giant", "Choose Craw Wurm"):
        answer(s, a)
    skite = next(o["text"] for o in s.view(1)["question"]["options"] if "Spellskite" in o["text"])
    answer(s, skite)
    resolve(s)
    changes = [f"Change the target that is now {n}" for n in ("Hill Giant", "Craw Wurm")]
    assert [o["text"] for o in s.view(1)["question"]["options"]] == changes


def test_a_target_that_is_gone() -> None:
    s = between_two(["Mountain"] * 3, ["Memnite", "Mountain"], "Lightning Bolt", "Shock")
    for a in ("Cast Lightning Bolt", "Choose Memnite", "Cast Shock", "Choose Memnite"):
        answer(s, a)
    answer(s, "Pass")
    answer(s, "Pass")
    for player in (0, 1):
        assert [c["at"] for c in s.view(player)["stack"]] == [["Memnite"]]


def test_whose_vote_it_is() -> None:
    mine = ["Island"] * 3 + ["Mountain"] * 3
    s = between_two(mine, [], "Illusion of Choice", "Truth or Consequences")
    answer(s, "Cast Illusion of Choice")
    resolve(s)
    answer(s, "Cast Truth or Consequences")
    resolve(s)
    said = []
    for _ in range(2):
        said.append(s.view(0)["question"]["text"].removeprefix("Truth or Consequences: "))
        answer(s, "Truth")
    assert said == ["What do you vote for?", "What does the opponent vote for? You choose it"]


def test_words_for_what_is_just_entering() -> None:
    s = between_two(["Denry Klin, Editor in Chief", "Plains"], [], "Cloudshift")
    answer(s, "Cast Cloudshift")
    resolve(s)
    assert s.view(0)["question"]["text"] == "Denry Klin, Editor in Chief: Choose a word"


def test_a_conspiracy_that_asks_before_the_game() -> None:
    s = Session(read("40 Forest\n1 Emissary's Ploy"), seed=1)
    answer(s, "Choose Emissary's Ploy")
    while s.view(0)["question"]["text"].startswith("Which consp"):
        answer(s, "Done")
    assert s.view(0)["question"]["text"] == "Emissary's Ploy: Choose a number"


#: How a face-down creature can leave, by the card that does it: each time all see what it was.
LEAVES = ["Shock", "Unsummon", "Swords to Plowshares", "Test Oubliette"]


def hidden_target(name: str, owner: int, *hand: str) -> Session:
    """Player 2 targets a face-down creature of player `owner`. The next one has these cards."""
    thief = 1 - owner
    lands = [land for land in ("Island", "Mountain", "Plains") for _ in range(5)]
    sides = [mtg_sim.Side([], library={"Wastes": 30})] * 3
    # Everybody has a land left, or else they wouldn't be asked before something resolves.
    down = Permanent(name, face_down="Cast")
    sides[owner] = mtg_sim.Side([down, "Forest"], library={"Wastes": 30})
    sides[thief] = mtg_sim.Side(lands, hand=hand, library={"Wastes": 30})
    sides[2] = mtg_sim.Side(["Mountain"] * 2, hand=["Lightning Bolt"], library={"Wastes": 30})
    at = mtg_sim.Position(sides, active=2)
    s = Session(Imported(), ("human",) * 3, seed=1, position=at)
    s.configure(stop_always=True, autotap=True)
    act(s, 2, "Cast Lightning Bolt", "Choose Face-down card")
    return s


def act(s: Session, player: int, *texts: str) -> None:
    """This player does this next. The others pass until then."""
    for text in texts:
        for _ in range(20):
            who = next(p for p in range(3) if s.view(p)["question"])
            says = [o["text"] for o in s.view(who)["question"]["options"]]
            if who == player and text in says:
                s.pick(who, says.index(text))
                break
            s.pick(who, says.index("Pass"))
        else:
            raise AssertionError(f"{text} can't be done")


def settle(s: Session, left: int) -> None:
    """Everybody passes until only so much is on the stack."""
    while len(s.view(2)["stack"]) > left:
        who = next(p for p in range(3) if s.view(p)["question"])
        s.pick(who, [o["text"] for o in s.view(who)["question"]["options"]].index("Pass"))


@pytest.mark.parametrize("stolen", [False, True])
@pytest.mark.parametrize("owner", [0, 1])
@pytest.mark.parametrize("leaves", LEAVES)
def test_a_face_down_target_is_secret_until_it_leaves(
    leaves: str, owner: int, stolen: bool
) -> None:
    """In all that is sent to each player, not only in what the page shows. [CR 708.5, 708.9]"""
    if "Test Oubliette" not in mtg_sim._native.names_of_all():
        exile = "Move(what: Target(0), to: Exile, face_down: ())"
        spell = f"Spell(targets: [(what: [Type(Creature)])], effects: [{exile}])"
        mtg_sim._native.add_cards(
            f'[(name: "Test Oubliette", mana_cost: "{{U}}", types: [Instant], abilities: [{spell}])]'
        )
    thief, names = 1 - owner, ("Willbender", "Exalted Angel")
    games = [hidden_target(n, owner, "Ray of Command", leaves) for n in names]

    def knows(*players: int) -> None:
        for name, s in zip(names, games, strict=True):
            seen = [p for p in range(3) if name in json.dumps(s.view(p))]
            assert seen == [*players], name
        # Nor does anything else tell one from the other, such as an order, a digest, or a number.
        for p in {0, 1, 2} - {*players}:
            assert games[0].view(p) == games[1].view(p)

    knows(owner)
    if stolen:
        for s in games:
            act(s, thief, "Cast Ray of Command")
            settle(s, 1)
        # Whoever controls it may look at it, and its owner still knows what it is.
        knows(0, 1)
    for name, s in zip(names, games, strict=True):
        act(s, thief, f"Cast {leaves}")
        if not s.view(thief)["question"]["priority"]:  # It isn't asked if there is only one.
            act(s, thief, f"Choose {name if stolen else 'Face-down card'}")
    knows(*([0, 1] if stolen else [owner]))
    for name, s in zip(names, games, strict=True):
        settle(s, 1)
        assert not [c for c in s.view(2)["battlefield"] if c["name"] == "Face-down card"]
        # All have seen it now, but what was the target had no name.
        for p in range(3):
            assert name in json.dumps(s.view(p))
            assert [c["at"] for c in s.view(p)["stack"]] == [["Face-down card"]]


@pytest.mark.parametrize("owner", [0, 1])
def test_a_face_down_target_whose_controller_leaves(owner: int) -> None:
    """It goes back to its owner, and stays a secret. If its owner leaves, all see what it was.
    [CR 708.9, 800.4a]"""
    for leaver in (1 - owner, owner):
        s = hidden_target("Willbender", owner, "Ray of Command")
        act(s, 1 - owner, "Cast Ray of Command")
        settle(s, 1)
        s._game.concede(leaver)
        s._advance()
        assert [c["at"] for c in s.view(2)["stack"]] == [["Face-down card"]]
        there = [c["controller"] for c in s.view(2)["battlefield"] if c["name"] == "Face-down card"]
        assert there == ([owner] if leaver != owner else [])
        if leaver != owner:
            assert "Willbender" in json.dumps(s.view(owner))
            assert "Willbender" not in json.dumps(s.view(2))


def test_blockers_in_piles() -> None:
    s = between_two(
        ["Forest", "Hill Giant", "Craw Wurm"], ["Hill Giant", "Storm Crow"], "Camouflage"
    )
    to_attackers(s)
    s.attack_all(0)
    answer(s, "Cast Camouflage")
    while s.view(asked(s))["question"]["priority"]:
        answer(s, "Pass")
    question = s.view(1)["question"]
    assert question["text"].startswith("Camouflage: Put blockers into piles")
    said = ["Leave out Hill Giant", "Put Hill Giant into pile 1", "Put Hill Giant into pile 2"]
    assert [o["text"] for o in question["options"]] == said
    answer(s, "Put Hill Giant into pile 2")
    assert s.view(1)["question"]["options"][2]["text"] == "Put Storm Crow into pile 2 (1 there)"


def test_a_secret_vote_stays_secret() -> None:
    s = between_two(["Island", "Mountain"] * 3, [], "Truth or Consequences")
    answer(s, "Cast Truth or Consequences")
    resolve(s)
    assert s.view(0)["question"]["text"] == "Truth or Consequences: What do you vote for?"
    seen = []
    for vote in ("Truth", "Consequences"):
        answer(s, vote)
        seen.append(s.view(1))
        s.undo()
    assert seen[0] == seen[1]


def test_an_ability_that_triggers_later_says_what_its_card_says() -> None:
    text = "When this enters, at the beginning of your next upkeep, draw a card."
    later = {"when": {"Step": {"step": "Upkeep"}}, "body": {"effects": ["Draw"]}}
    now = {"when": "Enters", "body": {"effects": [{"Delayed": {"ability": later}}]}}
    told = Told([{"Keyword": "Flying"}])
    told.abilities, told.lines = [{"Triggered": now}], [text]
    assert told.within({"Triggered": later}) == 0
    assert told.within({"Triggered": {**later, "when": "Enters"}}) is None


# ---- The page ----


@pytest.fixture(scope="module")
def browser() -> Any:
    api = pytest.importorskip("playwright.sync_api")
    with api.sync_playwright() as p:
        try:
            chrome = p.chromium.launch(channel="chrome")
        except api.Error:
            pytest.skip("needs Chrome")
        yield chrome
        chrome.close()


class Shown:
    """The page, showing a session or something made up, without a server."""

    def __init__(self, browser: Any, width: int = 1280, height: int = 720) -> None:
        self.app, self.view = App(), None
        self.page = browser.new_page(viewport={"width": width, "height": height})
        self.errors: list[str] = []
        self.page.on("pageerror", lambda e: self.errors.append(str(e)))
        self.page.route("**/*", self.answer)

    def answer(self, route: Any) -> None:
        path = route.request.url.removeprefix("http://localhost/")
        if not path.startswith("api/"):
            route.fulfill(body=PAGE, content_type="text/html")
        elif self.view is not None:
            route.fulfill(json={"game": self.view, "translated": []})
        else:
            try:
                out = self.app.handle(path.removeprefix("api/"), route.request.post_data_json)
                route.fulfill(json=out)
            except ValueError as e:
                route.fulfill(status=400, json={"error": str(e)})

    def show(self, what: Session | Json) -> None:
        self.app.session, self.view = (what, None) if isinstance(what, Session) else (None, what)
        self.page.goto("http://localhost/")
        self.page.wait_for_selector("#game:not([hidden])")

    def check(self) -> None:
        """No card leaves its field, and what is in the bands of lands is only lands."""
        wrong = self.page.evaluate("""() => {
          const wrong = [], box = e => e.getBoundingClientRect();
          for (const f of document.querySelectorAll(".field:not([hidden])")) {
            const b = box(f);
            for (const c of f.querySelectorAll(".card, .layer, .many-of")) {
              const r = box(c);
              if (r.left < b.left || r.right > b.right || r.top < b.top || r.bottom > b.bottom)
                wrong.push(["out", c.textContent]);
            }
            for (const band of f.querySelectorAll(".band")) for (const u of f.querySelectorAll(".unit")) {
              const l = box(band), r = box(u);
              const meet = r.left < l.right && r.right > l.left && r.top < l.bottom && r.bottom > l.top;
              if (meet !== u.classList.contains("on-land")) wrong.push(["band", u.textContent]);
            }
          }
          const e = document.documentElement;
          if (e.scrollHeight > innerHeight || e.scrollWidth > innerWidth) wrong.push("scrolls");
          return wrong;
        }""")
        assert not wrong and not self.errors


def crowd(view: Json, n: int, who: int, seed: int) -> None:
    """Adds this many tokens of three kinds, and permanents that differ."""
    rng = random.Random(seed)
    first = view["battlefield"][0]
    for i in range(n):
        kind = rng.choice([["Creature"], ["Artifact"], ["Land"], ["Creature", "Land"]])
        token = rng.random() < 0.5
        view["battlefield"].append(
            {
                **first,
                "id": 10_000 * (who + 1) + i,
                "name": f"Thing {i % 3 if token else i}",
                "like": str((who, i % 3)) if token else f"{who} {i}",
                "types": ["Creature"] if token else kind,
                "token": token,
                "controller": who,
                "tapped": not token and rng.random() < 0.4,
                "size": "2/2",
                "counters": {"+1/+1": 2} if rng.random() < 0.3 and not token else {},
            }
        )


@pytest.mark.parametrize("size", [(1280, 720), (1512, 860), (2560, 1300)])
def test_any_board_fits(browser: Any, size: tuple[int, int]) -> None:
    shown = Shown(browser, *size)
    for n, m in [(0, 0), (9, 0), (24, 12), (60, 0), (60, 60)]:
        view = session(["Hill Giant"], ["Hill Giant"]).view(0)
        crowd(view, n, 0, n)
        crowd(view, m, 1, m + 1)
        shown.show(view)
        shown.check()
    shown.page.set_viewport_size({"width": 1100, "height": 640})
    shown.page.wait_for_timeout(100)
    shown.check()


def test_attacking_with_some_of_a_stack(browser: Any) -> None:
    # Many of them, so that they are in a stack although they are cards.
    s = session(["Mountain"] + ["Hill Giant"] * 60, [])
    to_attackers(s)
    shown = Shown(browser)
    shown.show(s)
    page = shown.page
    assert page.locator(".unit:not(.on-land)").count() == 1
    page.locator(".unit:not(.on-land) .card").click()
    page.locator(".unit:not(.on-land) .card:not(.attacking)").click()
    assert page.locator(".many-of").all_inner_texts() == ["×2", "×58"]
    page.locator(".unit:not(.on-land) .card.attacking").click()
    assert page.locator(".unit:not(.on-land)").count() == 2
    page.locator(".unit:not(.on-land) .card:not(.attacking)").click(modifiers=["Shift"])
    assert page.locator(".many-of").all_inner_texts() == ["×60"]
    page.keyboard.press("z")
    assert page.locator(".attacking").count() == 0
    for _ in range(3):
        page.locator(".unit:not(.on-land) .card:not(.attacking)").click()
    page.keyboard.press(" ")
    page.wait_for_function("game.combat.length === 3")
    assert page.locator(".unit.forward .many-of").all_inner_texts() == ["×3"]
    shown.check()


def token_pile(browser: Any, *more: str) -> tuple[Session, Shown]:
    """Four Soldiers in one pile."""
    s = session(["Plains"] * 5 + list(more), [], "Raise the Alarm", "Raise the Alarm")
    for text in ("Cast Raise the Alarm", "Pass") * 2:
        click(s, text)
    return s, Shown(browser)


@pytest.mark.parametrize(
    ("source", "left"), [("Ashnod's Altar", ["×3"]), ("Springleaf Drum", ["", "×3"])]
)
def test_paying_with_one_of_a_pile_of_tokens(browser: Any, source: str, left: list[str]) -> None:
    s, shown = token_pile(browser, source)
    options = [o["text"] for o in s.view(0)["question"]["options"]]
    s.pick(0, next(i for i, o in enumerate(options) if o.startswith(source)))
    shown.show(s)
    pile = shown.page.locator(".unit:has(.card[aria-label*=Soldier])")
    assert pile.locator(".many-of").all_inner_texts() == ["×4"]
    pile.locator(".card").click()
    # The one that was sacrificed is gone, the one that was tapped stands beside the others.
    shown.page.wait_for_function("!game.question.text.includes('pay with')")
    assert pile.count() == len(left)
    assert pile.locator(".many-of").all_inner_texts() == ["×3"]
    shown.check()


def test_blocking_attackers_that_are_the_same_with_some_of_a_pile(browser: Any) -> None:
    sides = [mtg_sim.Side(["Plains"] * 5, hand=["Raise the Alarm"] * 2, library={"Wastes": 30}),
             mtg_sim.Side(["Hill Giant"] * 2, library={"Wastes": 30})]  # fmt: skip
    position = mtg_sim.Position(sides, active=1, step="Upkeep")
    s = Session(Imported(), ("human", "human"), seed=1, position=position, stop_always=True)
    casts = 0
    while (d := s._decision())["reason"] != "Blockers":
        me = d["decider"]
        q = s.view(me)["question"]
        options = [o["text"] for o in q["options"]]
        if q["attack"]:
            s.declare(1, [p["pair"] for p in q["pairs"]])
        elif me == 0 and "Cast Raise the Alarm" in options and casts < 2:
            casts += 1
            s.pick(me, options.index("Cast Raise the Alarm"))
        else:
            s.pick(me, options.index("Pass"))
    shown = Shown(browser)
    shown.show(s)
    page = shown.page
    free = page.locator("#mine .unit:not(.on-land) .card:not(.blocking)")
    free.click()
    page.wait_for_function("game.question.picked.length === 1")
    free.click()
    # Now the Giants aren't the same anymore.
    texts = page.locator("#options button").all_inner_texts()
    assert "Soldier Token blocks Hill Giant (blocked by 1)" in texts
    page.get_by_role("button", name="Soldier Token blocks Hill Giant", exact=True).last.click()
    page.wait_for_function("game.question.picked.length === 2")
    # Those that block different ones aren't in one pile either.
    assert page.locator("#mine .card.blocking").count() == 2
    assert page.locator("#mine .many-of:not(.on-land *)").all_inner_texts() == ["×2"]
    assert len({p["attacker"] for p in s.view(0)["question"]["picked"]}) == 2
    shown.check()


def test_players_and_targets(browser: Any) -> None:
    s = session(["Mountain"] * 4 + ["Hill Giant"], ["Hill Giant"], "Shock", "Shock")
    shown = Shown(browser)
    shown.show(s)
    page = shown.page
    assert page.locator("#me .can").count() == 0
    page.locator("#hand .card").first.click()
    page.locator("#me .player.can").click()
    page.wait_for_selector("#me .player.targeted")
    page.locator("#hand .card").first.click()
    page.locator("#theirs .card.can").click()
    page.wait_for_selector("#theirs .card.targeted")
    assert page.locator("#mine .card.targeted").count() == 0
    assert not shown.errors


def test_the_list_has_both_of_two_that_differ_in_what_is_on_them(browser: Any) -> None:
    bear = Permanent("Grizzly Bears")
    s = session(["Mountain", bear, Permanent("Pacifism", on=bear), "Grizzly Bears"], [], "Shock")
    shown = Shown(browser)
    shown.show(s)
    shown.page.locator("#hand .card").first.click()
    bears = shown.page.locator("#options button", has_text="Choose Grizzly Bears")
    bears.first.wait_for()
    assert bears.count() == 2


def test_changing_the_deck_while_pictures_are_fetched(browser: Any) -> None:
    view = session(["Hill Giant"], []).view(0)
    shown = Shown(browser)
    shown.show(view | {"images": "loading"})
    shown.page.locator("#lift").click()
    shown.page.locator("#leave").click()
    shown.page.wait_for_timeout(1500)
    assert shown.page.locator("#setup").is_visible()


def test_keys_work_with_caps_lock(browser: Any) -> None:
    s = session(["Mountain"], [], "Shock")
    shown = Shown(browser)
    shown.show(s)
    shown.page.keyboard.press(" ")
    shown.page.wait_for_function("game.can_undo")
    shown.page.keyboard.press("Z")
    shown.page.wait_for_function("!game.can_undo")


def test_auras_are_behind_what_they_are_on(browser: Any) -> None:
    giant = Permanent("Hill Giant")
    shown = Shown(browser)
    shown.show(session([giant, Permanent("Bonesplitter", on=giant), "Bonesplitter"], []))
    first = shown.page.locator(".unit").first
    assert first.locator(".plate").all_inner_texts() == ["Bonesplitter", "Hill Giant"]
    assert shown.page.locator(".unit").count() == 2


# ---- What isn't a card of its own ----


def test_whose_the_monarch_is() -> None:
    s = session(["Plains"] * 4, [], "Palace Sentinels")
    assert s.view(0)["markers"] == []
    click(s, "Cast Palace Sentinels")
    while not s.view(0)["markers"]:
        click(s, "Pass")
    assert s.view(0)["markers"] == [
        {"name": "The Monarch", "player": 0, "count": None, "image": None}
    ]


def test_signs_are_beside_their_player_and_can_be_enlarged(browser: Any) -> None:
    names = ["The Monarch", "The Initiative", "City's Blessing", "The Ring", "Max Speed"]
    view = session(["Hill Giant"], ["Hill Giant"]).view(0)
    shown = Shown(browser)
    shown.show(view)
    before = shown.page.locator("#board").bounding_box()
    view["markers"] = [
        {"name": n, "player": p, "count": 4 if n in names[3:] else None, "image": None}
        for n in names
        for p in (0, 1)
    ] + [{"name": "Night", "player": None, "count": None, "image": None}]
    crowd(view, 60, 0, 1)
    shown.show(view)
    page = shown.page
    assert page.locator("#board").bounding_box() == before
    assert page.locator("#me .sign").count() == page.locator("#opponents .sign").count() == 5
    # Between the fields, over the edges where no card is.
    covered = page.evaluate("""() => {
      const t = document.querySelector("#time .sign").getBoundingClientRect();
      return [...document.querySelectorAll(".unit")].some(u => {
        const r = u.getBoundingClientRect();
        return r.left < t.right && r.right > t.left && r.top < t.bottom && r.bottom > t.top;
      });
    }""")
    assert not covered
    page.locator("#me .sign").last.click(delay=600)
    assert "Max Speed" in page.locator("#preview").inner_text()
    shown.check()


def test_the_picture_of_another_token_has_the_right_name(browser: Any) -> None:
    view = session(["Hill Giant"], []).view(0)
    view["battlefield"][0] |= {"name": "Kelp", "stand_in": True, "token": True, "size": "0/1"}
    view["battlefield"][0]["image"] = "data:image/gif;base64,R0lGODlhAQABAAAAACw="
    shown = Shown(browser)
    shown.show(view)
    card = shown.page.locator("#mine .card")
    assert "Kelp" in card.inner_text() and "0/1" in card.inner_text()
    card.click(delay=600)
    assert "Kelp" in shown.page.locator("#preview .name").inner_text()


def test_finding_one_of_many_names(browser: Any) -> None:
    s = Session(read("60 Mountain\nSideboard\n1 Muzzio's Preparations"), seed=1)
    click(s, "Choose Muzzio's Preparations")
    shown = Shown(browser)
    shown.show(s)
    page = shown.page
    # Not a button for each card that there is, nor all names sent for it.
    assert page.locator("#options button").count() == 60
    assert page.evaluate("game.question.options.length") == 60
    assert "more" in page.locator("#options .hint").inner_text()
    page.locator("#find").click()
    # What is typed there are no shortcuts.
    page.keyboard.type("zurgo bell")
    page.wait_for_function("game.question.options.length === 1")
    assert page.locator("#options button").all_inner_texts() == ["Zurgo Bellstriker"]
    page.locator("#options button").click()
    page.wait_for_function("game.question.mulligan")
    assert not page.locator("#find").is_visible()
    shown.check()


def test_cards_seen_in_libraries(browser: Any) -> None:
    s = between_two(["Forest"] * 3, ["Hill Giant"], "Cultivate", "Shock", Forest=9, Shock=9)
    answer(s, "Cast Cultivate")
    resolve(s)
    shown = Shown(browser, 1280, 800)
    shown.show(s)
    page = shown.page
    page.locator(".pile[title='Library']").click()
    assert page.locator("#viewer .card").count() == 18
    # Each of the basic lands can be taken at once.
    assert page.locator("#viewer .card.can").count() == 9
    page.locator("#viewer .card.can").first.click()
    page.wait_for_function("game.question.started")
    # Every pile that there can be at once is inside the window.
    view = s.view(0)
    there = view["battlefield"][:1]
    for p in view["players"]:
        p |= {"library": there, "graveyard": there, "hand": there}
    view |= {"exile": there, "command": there, "phased_out": there}
    page.keyboard.press("Escape")
    shown.show(view)
    assert page.locator(".pile").count() == 8
    shown.check()
    right = page.evaluate(
        "Math.max(...[...document.querySelectorAll('.pile')].map(p => p.getBoundingClientRect().right))"
    )
    assert right <= page.evaluate("document.getElementById('side').getBoundingClientRect().left")


# ---- What moves ----


def zone(s: Session, player: int, name: str) -> Json:
    view = s.view(player)
    return view[name] if name in view else view["players"][0][name]


def test_a_card_is_followed_through_its_zones() -> None:
    # [CR 400.7] It is a new object each time.
    s = session(["Mountain"], [], "Lava Spike")
    [card] = zone(s, 0, "hand")
    click(s, "Cast Lava Spike")
    [spell] = zone(s, 0, "stack")
    before = s.view(0)
    assert before["trail"][spell["id"]] == {"was": [card["id"]], "from": None}
    # The other player saw only that it came from a hand.
    assert s.view(1)["trail"][spell["id"]] == {"was": [], "from": "hand"}
    click(s, "Choose the opponent")
    [spike] = zone(s, 0, "graveyard")
    trail = {"was": [spell["id"], card["id"]], "from": None}
    assert s.view(0)["trail"][spike["id"]] == trail
    assert s.view(1)["trail"][spike["id"]] == {"was": [spell["id"]], "from": "hand"}
    s.undo()
    assert s.view(0) == before


def test_where_a_card_went_that_cannot_be_seen_any_more() -> None:
    s = session(["Island"], ["Hill Giant"], "Unsummon")
    giant = zone(s, 0, "battlefield")[-1]["id"]
    click(s, "Cast Unsummon")
    if s.view(0)["question"]["targets"]:
        click(s, "Choose Hill Giant")
    assert s.view(0)["gone"] == {giant: "hand"}


def test_a_drawn_card_says_only_that_it_was_drawn() -> None:
    s = session(["Hill Giant"], [])
    while not zone(s, 0, "hand"):
        question = s.view(0)["question"]
        s.pick(0 if question else 1, 0)
    [card] = zone(s, 0, "hand")
    assert s.view(0)["trail"][card["id"]] == {"was": [], "from": "library"}
    assert card["id"] not in s.view(1)["trail"] and s.view(1)["gone"] == {}


def test_a_card_is_followed_after_casting_it_was_undone() -> None:
    # Then it is the same object as before. [CR 734.1]
    s = session(["Savannah", "Forest"], [], "Watchwolf")
    s.configure(autotap=False)
    [card] = zone(s, 0, "hand")
    click(s, "Cast Watchwolf")
    click(s, "Savannah — {T}: Add {G}")
    while not (view := s.view(0))["failed"]:
        options = [o["text"] for o in view["question"]["options"]]
        click(s, next(t for t in options if t.startswith(("Undo", "Forest"))))
    assert zone(s, 0, "hand")[0]["id"] == card["id"]
    s.configure(autotap=True)
    click(s, "Cast Watchwolf")
    # It has resolved, as there was nothing else to do.
    wolf = zone(s, 0, "battlefield")[-1]["id"]
    assert s.view(0)["trail"][wolf]["was"][-1] == card["id"]


#: Holds everything that moves where it starts.
HOLD = """() => {
  const animate = Element.prototype.animate;
  window.held = [];
  Element.prototype.animate = function (...how) {
    const a = animate.apply(this, how);
    a.pause(); held.push(a);
    return a;
  };
}"""


def middle(page: Any, selector: str, text: str) -> list[float]:
    box = page.locator(selector, has_text=text).first.bounding_box()
    return [box["x"] + box["width"] / 2, box["y"] + box["height"] / 2]


def test_a_card_starts_from_where_it_was(browser: Any) -> None:
    shown = Shown(browser)
    shown.show(session(["Mountain"] * 2 + ["Hill Giant"], ["Hill Giant"], "Shock", "Opt"))
    page = shown.page
    page.evaluate(HOLD)
    hand = middle(page, "#hand .card", "Shock")
    page.evaluate("draw()")
    assert page.evaluate("held.length") == 0, "nothing has changed"
    page.locator("#options button", has_text="Cast Shock").click()
    page.wait_for_function("game.stack.length > 0")
    # On the stack, the card itself is on its way.
    assert middle(page, "#zones .card.flying", "Shock") == pytest.approx(hand, abs=3)
    # Two more states come while it is on its way.
    page.evaluate("held.forEach(a => a.currentTime = 60)")
    halfway = middle(page, "#zones .card.flying", "Shock")
    assert halfway != pytest.approx(hand, abs=3)
    page.evaluate("held.length = 0")
    page.locator("#options button", has_text="Choose the opponent").click()
    page.wait_for_function("game.question.priority")
    page.keyboard.press(" ")
    page.wait_for_function("game.stack.length === 0")
    assert middle(page, "#piles .card", "Shock") == pytest.approx(halfway, abs=3)
    assert page.locator("#air > *").count() == 0
    page.evaluate("held.forEach(a => a.finish())")
    page.wait_for_function("!document.querySelector('.flying')")
    shown.check()


def test_playing_the_last_card_does_not_stop_what_moves(browser: Any) -> None:
    # The battlefield was drawn a second time, since the empty hand was a little lower.
    shown = Shown(browser)
    shown.show(session(["Mountain", "Hill Giant"], [], "Mountain"))
    page = shown.page
    page.evaluate(HOLD)
    page.evaluate("window.first = null; new MutationObserver(() => first ??= $('mine').firstChild)"
                  ".observe($('mine'), { childList: true })")  # fmt: skip
    page.locator("#options button", has_text="Play Mountain").click()
    page.wait_for_function("held.length > 0")
    page.evaluate("new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")
    assert page.evaluate("first === $('mine').firstChild")


def test_a_card_goes_to_the_other_side_above_both(browser: Any) -> None:
    s = session(["Mountain"] * 3, ["Hill Giant"], "Act of Treason", "Opt")
    shown = Shown(browser)
    shown.show(s)
    page = shown.page
    page.evaluate(HOLD)
    giant = middle(page, "#theirs .unit", "Hill Giant")
    click(s, "Cast Act of Treason")
    if s.view(0)["question"]["targets"]:
        click(s, "Choose Hill Giant")
    while zone(s, 0, "stack"):
        click(s, "Pass")
    page.evaluate("fetch('/api/state', { method: 'POST', body: '{}' }).then(r => r.json())"
                  ".then(out => { game = out.game; draw(); })")  # fmt: skip
    assert middle(page, "#mine .unit.flying", "Hill Giant") == pytest.approx(giant, abs=3)


def test_what_is_taken_back_is_simply_there(browser: Any) -> None:
    shown = Shown(browser)
    shown.show(session(["Mountain", "Hill Giant"], [], "Shock"))
    page = shown.page
    page.locator("#options button", has_text="Cast Shock").click()
    page.wait_for_function("game.stack.length > 0")
    page.evaluate(HOLD)
    page.keyboard.press("z")
    page.wait_for_function("game.stack.length === 0")
    assert page.evaluate("held.length") == 0 and page.locator("#air > *").count() == 0


def test_nothing_moves_for_those_who_do_not_want_it(browser: Any) -> None:
    shown = Shown(browser)
    shown.page.emulate_media(reduced_motion="reduce")
    shown.show(session(["Mountain"] * 2 + ["Hill Giant"], [], "Shock"))
    page = shown.page
    page.evaluate(HOLD)
    page.locator("#options button", has_text="Cast Shock").click()
    page.wait_for_function("game.stack.length > 0")
    page.locator("#hand").hover()
    assert page.evaluate("held.length + document.getAnimations().length") == 0


# ---- The library, the command zone, and the pictures ----


def library(card: str, *mine: Permanent | str) -> Session:
    """A game in which the library has only this card."""
    sides = [
        mtg_sim.Side(mine, library={card: 30}),
        mtg_sim.Side([], library={"Wastes": 30}),
    ]
    return Session(Imported(), seed=1, position=mtg_sim.Position(sides))


def to_main(s: Session) -> None:
    while s.view(0)["step"] != "Precombat main":
        click(s, "Pass")


def test_the_order_of_the_zones_and_a_library_face_down(browser: Any) -> None:
    view = session(["Forest"], [], "Shock").view(0)
    view["command"] = view["battlefield"][:1]
    size = view["players"][0]["library_size"]
    shown = Shown(browser)
    shown.show(view)
    titles = shown.page.locator(".pile").evaluate_all("all => all.map(p => p.title)")
    assert titles == ["Library", "Graveyard", "Exile", "Command"]
    pile = shown.page.locator(".pile[title='Library']")
    assert pile.locator(".back").count() == 1 and pile.locator(".card").count() == 0
    assert pile.is_disabled() and pile.inner_text().strip() == f"Library {size}"
    # A card that is known further down isn't shown as the one on top.
    view["players"][0] |= {"library": view["battlefield"][:1], "top_known": False}
    shown.show(view)
    assert pile.locator(".back").count() == 1 and pile.locator(".card").count() == 0
    pile.click()
    assert shown.page.locator("#viewed").inner_text().startswith(f"Library (1 known of {size})")
    assert shown.errors == []


def test_a_click_plays_the_only_known_card_of_the_library(browser: Any) -> None:
    s = library("Forest", "Courser of Kruphix")
    to_main(s)
    assert s.view(0)["players"][0]["top_known"]
    shown = Shown(browser)
    shown.show(s)
    page = shown.page
    pile = page.locator(".pile[title='Library']")
    assert pile.locator(".card").count() == 1 and pile.locator(".back").count() == 0
    pile.click()
    page.wait_for_function("game.battlefield.some(c => c.name === 'Forest')")
    assert not page.locator("#viewer").is_visible()
    assert shown.errors == []


def test_with_more_known_cards_the_library_is_shown(browser: Any) -> None:
    s = library("Forest", "Courser of Kruphix")
    to_main(s)
    view = s.view(0)
    [top] = view["players"][0]["library"]
    view["players"][0]["library"] = [{**top, "id": 90000 + i} for i in range(4)] + [top]
    shown = Shown(browser)
    shown.show(view)
    page = shown.page
    page.locator(".pile[title='Library']").click()
    assert page.locator("#viewer .card").count() == 5
    assert page.locator("#viewer .card.can").count() == 1
    assert page.locator("#viewer .card").first.evaluate("e => e.classList.contains('can')")


def test_a_click_casts_a_commander_that_is_alone(browser: Any) -> None:
    deck = read("Commander\n1 Krenko, Mob Boss\n\nDeck\n59 Mountain")
    s = Session(deck, seed=1)
    click(s, "No")
    shown = Shown(browser)
    page = shown.page
    shown.show(s)
    pile = page.locator(".pile[title='Command']")
    # It can't be cast yet, so the zone is shown.
    pile.click()
    assert page.locator("#viewer .card").count() == 1
    view = s.view(0)
    view["question"]["options"].append(
        {**view["question"]["options"][0], "card": view["command"][0]["id"], "text": "Cast"}
    )
    shown.show(view)
    picked: list[str] = []
    page.on("request", lambda r: picked.append(r.url))
    pile.click()
    page.wait_for_timeout(100)
    assert any(url.endswith("/api/pick") for url in picked)
    assert not page.locator("#viewer").is_visible()


def test_a_new_game_waits_for_its_pictures(browser: Any) -> None:
    view = session(["Forest"], [], "Shock").view(0)
    shown = Shown(browser)
    page = shown.page
    shown.show({**view, "images": "loading", "images_here": [3, 12]})
    curtain = page.locator("#curtain")
    assert curtain.is_visible() and "3 of 12" in curtain.inner_text()
    # What is typed there doesn't reach the game, but ends the waiting.
    picked: list[str] = []
    page.on("request", lambda r: picked.append(r.url))
    page.keyboard.press("r")
    page.keyboard.press(" ")
    page.wait_for_function("getComputedStyle($('curtain')).visibility === 'hidden'")
    assert not any(url.endswith(("/api/pick", "/api/restart")) for url in picked)
    # It isn't there again until the next game, and goes by itself when all are here.
    page.wait_for_timeout(1200)
    assert not curtain.is_visible()
    loading: Json = {**view, "images": "loading", "images_here": [0, 0]}
    shown.show(loading)
    assert "Finding" in curtain.inner_text()
    # The page asks again by itself.
    loading |= {"images": "ready", "images_here": [12, 12]}
    page.wait_for_function("getComputedStyle($('curtain')).visibility === 'hidden'")
    assert shown.errors == []


def test_resting_the_mouse_on_a_card_in_any_zone_enlarges_it(browser: Any) -> None:
    view = session(["Forest"], ["Hill Giant"], "Shock").view(0)
    land = view["battlefield"][:1]
    view |= {"exile": land, "command": land}
    view["players"][0] |= {"graveyard": land, "library": land, "top_known": True}
    shown = Shown(browser)
    shown.show(view)
    page = shown.page
    places = [f".pile[title='{t}'] .card" for t in ("Library", "Graveyard", "Exile", "Command")]

    def rests(selector: str) -> None:
        page.locator(selector).first.hover()
        page.wait_for_timeout(1600)
        assert not page.locator("#preview").is_visible(), selector
        page.wait_for_timeout(700)
        assert page.locator("#preview .card").is_visible(), selector
        page.mouse.move(2, 2)
        assert not page.locator("#preview").is_visible(), selector

    for place in [*places, "#hand .card", "#mine .unit", "#theirs .unit"]:
        rests(place)
    page.locator(".pile[title='Exile']").click()
    rests("#viewer .card")


def test_symbols_are_drawn_wherever_they_are_written(browser: Any) -> None:
    view = session(["Forest"], [], "Shock").view(0)
    view["question"] |= {
        "text": "Pay {2}{W/U}?",
        "subject": {"id": 1, "name": "A", "text": "{T}: B"},
    }
    options = view["question"]["options"]
    options.append({**options[0], "card": None, "text": "Pay {G/U/P}"})
    shown = Shown(browser)
    svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 9 9"><circle r="9"/></svg>'
    asked: list[str] = []

    def draws(route: Any) -> None:
        asked.append(route.request.url.rsplit("/", 1)[1])
        if asked[-1] == "GUP.svg":
            route.abort()
        else:
            route.fulfill(body=svg, content_type="image/svg+xml")

    shown.page.route("**/symbols/*", draws)
    shown.show(view)
    page = shown.page
    page.wait_for_function("document.querySelectorAll('#question .sym.drawn').length === 2")
    assert {"2.svg", "WU.svg", "T.svg", "R.svg"} <= set(asked)
    assert page.locator("#question .sym").nth(1).get_attribute("aria-label") == "white or blue"
    assert page.locator("#subject .sym").count() == 1
    assert page.locator("#hand .cost .sym").count() == 1
    # Without its picture, its sign is there.
    missing = page.locator("#options .sym")
    page.wait_for_function("!document.querySelector('#options .sym img')")
    assert missing.inner_text() == "G/U/P"
    assert "{" not in page.locator("#game").inner_text()


# ---- Two sides ----


def at_two(
    mine: Sequence[Permanent | str], theirs: Sequence[Permanent | str], *hand: str
) -> Session:
    return at(
        mtg_sim.Side(mine, hand=hand, library={"Mountain": 30}),
        mtg_sim.Side(theirs, library={"Wastes": 30}),
    )


def duelling(browser: Any, s: Session, width: int = 1280, height: int = 720) -> Shown:
    shown = Shown(browser, width, height)
    shown.show(s)
    shown.page.wait_for_function("!game.duel.waiting")
    return shown


def test_a_game_against_a_bot_is_chosen_at_the_bottom(browser: Any) -> None:
    shown = Shown(browser)
    page = shown.page
    page.goto("http://localhost/")
    page.wait_for_selector("#setup:not([hidden])")
    assert page.locator("#versus").is_hidden()
    page.locator("#deck").fill("30 Mountain\n30 Hill Giant")
    page.locator("#images").uncheck()
    page.locator("#players label").nth(1).click()
    assert page.locator("#versus").is_visible()
    page.locator("#start").click()
    page.wait_for_selector("body.duel #backs .back")
    page.wait_for_function("!game.duel.waiting && game.question")
    # Of their hand, there is only how many cards it has.
    assert page.locator("#backs .back").count() == page.evaluate(
        "game.players[1 - game.me].hand_size ?? 7"
    )
    assert page.evaluate("game.players[1 - game.me].hand.length") == 0
    shown.check()


def test_blockers_are_clicked_in_any_order(browser: Any) -> None:
    s = attacked("Hill Giant", "Serra Angel")
    shown = duelling(browser, s)
    page = shown.page
    main = page.locator("#options button.main")
    mine, theirs = page.locator("#mine .unit"), page.locator("#theirs .unit")
    assert "No blocks" in main.inner_text()
    for name in ("Serra Angel", "Hill Giant"):
        mine.filter(has_text=name).locator(".card").click()
        theirs.filter(has_text="Hill Giant").locator(".card").click()
    assert "Block with 2" in main.inner_text()
    assert page.locator("#arrows .block").count() >= 2
    # One more click takes a blocker back.
    mine.filter(has_text="Hill Giant").locator(".card").click()
    assert "Block with 1" in main.inner_text()
    # A key that comes right after a question was meant for what was there before.
    page.wait_for_function("!tooSoon()")
    page.keyboard.press(" ")
    page.wait_for_function("!game.question?.blocks")
    assert any("Serra Angel blocked Hill Giant" in x for x in log(s.view(0)))
    assert not shown.errors


@pytest.mark.parametrize("there", [True, False])
def test_backs_are_those_of_real_cards(browser: Any, there: bool) -> None:
    view = duel().view(0)
    view["images"] = "ready"
    shown = Shown(browser)
    svg = '<svg xmlns="http://www.w3.org/2000/svg" width="5" height="7"/>'

    def answer(route: Any) -> None:
        if there:
            route.fulfill(body=svg, content_type="image/svg+xml")
        else:
            route.abort()

    shown.page.route("**/symbols/back.jpg", answer)
    with shown.page.expect_event(
        "requestfinished" if there else "requestfailed", lambda r: "back.jpg" in r.url
    ):
        shown.show(view)
    page = shown.page
    if there:
        page.wait_for_selector("body.backed")
    image = page.locator("#backs .back").first.evaluate("e => getComputedStyle(e).backgroundImage")
    assert ("back.jpg" in image) == there and ("gradient" in image) != there
    # Without images, nothing is asked for.
    shown.show(view | {"images": "off"})
    assert page.locator("body.backed").count() == 0


def test_two_players_have_two_tabs(browser: Any) -> None:
    s = at_two(["Mountain", "Hill Giant"], [], "Shock")
    shown = duelling(browser, s)
    page = shown.page
    gui, told = page.locator("#tab-gui"), page.locator("#tab-log")
    assert page.locator("#options").is_visible() and page.locator("#log").is_hidden()
    # As for one player, all that can be done is in the list, and there is no bar of phases.
    assert page.locator("#options button", has_text="Cast Shock").count() == 1
    assert page.locator("#ribbon").count() == 0
    told.click()
    assert page.locator("#log").is_visible() and page.locator("#options").is_hidden()
    # It says that there is a question on the other one.
    assert "asks" in (gui.get_attribute("class") or "")
    gui.click()
    assert page.locator("#options").is_visible()
    shown.show(session(["Mountain"], [], "Shock"))
    assert page.locator("#tabs").is_hidden() and page.locator("#options").is_visible()
    assert not shown.errors


def test_stops_and_settings_with_two_players(browser: Any) -> None:
    s = at_two(["Mountain", "Hill Giant"], [], "Shock")
    shown = duelling(browser, s)
    page = shown.page
    mana = page.locator("#options button", has_text="Add")
    assert mana.count() == 0
    page.locator("#automate").click()
    page.locator("[name=show_mana]").check()
    page.wait_for_function("game.automations.show_mana")
    assert mana.count() == 1
    page.locator("#automations summary").click()
    page.get_by_label("Stop at Upkeep in the opponent's turn").check()
    page.wait_for_function("game.duel.stops.length === 2")
    assert (False, "Upkeep") in s.stops
    # All of it is in the window.
    top = page.locator("#automations").evaluate("e => e.getBoundingClientRect().top")
    assert top >= 0
    page.locator("#animate").uncheck()
    assert page.locator("body.still").count() == 1
    assert not shown.errors


@pytest.mark.parametrize("two", [False, True])
def test_lands_lie_over_each_other_until_there_are_many(browser: Any, two: bool) -> None:
    make = at_two if two else session
    shown = Shown(browser)
    # The tapped one is no other pile, and other lands are apart.
    few: list[Permanent | str] = [
        "Mountain",
        "Forest",
        Permanent("Mountain", tapped=True),
        "Mountain",
        "Mountain",
    ]
    shown.show(make(few, []))
    lands = shown.page.locator("#mine .unit.on-land")
    assert lands.count() == 5 and shown.page.locator("#mine .many-of").count() == 0
    at = lands.evaluate_all(
        "us => us.map(u => [parseFloat(u.style.left), parseFloat(u.style.width)])"
    )
    gaps = [b[0] - a[0] - a[1] for a, b in itertools.pairwise(at)]
    assert all(g < 0 for g in gaps[:3]) and gaps[3] > 0
    shown.check()
    shown.show(make(["Mountain"] * 5 + ["Forest"], []))
    assert shown.page.locator("#mine .many-of").all_inner_texts() == ["×5"]
    assert lands.count() == 2
    shown.check()
