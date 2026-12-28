"""What the playtester does without asking: paying, attacking, and passing, and what it says it will."""

import json
import random
from collections.abc import Sequence

import pytest

import mtg_sim
from mtg_playtest import script, session
from mtg_playtest.decks import Imported
from mtg_playtest.server import App
from mtg_playtest.session import PAYING, Session
from mtg_playtest.wording import is_just_mana
from mtg_sim import Permanent, Position, Side, _native

#: How many random games are played for one test.
GAMES = 20
CARDS = {c["name"]: c for c in json.loads(_native.definitions())}


def at(
    field: Sequence[Permanent | str] = (),
    hand: Sequence[str] = (),
    other: Sequence[Permanent | str] = (),
    library: Sequence[str] = ("Wastes",) * 9,
    **more: object,
) -> Session:
    """In your main phase on turn 3 of a player who went first, with the library in this order."""
    sides = [
        Side(field, hand=hand, library=dict.fromkeys(library, library.count(library[0]))),
        Side(other, library={"Wastes": 30}),
    ]
    return Session(Imported(), seed=1, position=Position(sides, **more))  # type: ignore[arg-type]


def paying(field: Sequence[Permanent | str], hand: Sequence[str]) -> Session:
    """Where there is something to do all the time, so that no turns go by after paying."""
    return at([*field, "Lion's Eye Diamond"], hand)


def texts(s: Session) -> list[str]:
    return [o["text"] for o in s.view(0)["question"]["options"]]


def click(s: Session, text: str) -> None:
    found = [i for i, t in enumerate(texts(s)) if t.startswith(text)]
    assert found, (text, s.view(0)["question"])
    s.pick(0, found[0])


def cast(s: Session, name: str) -> None:
    click(s, f"Cast {name}")


def tapped(s: Session) -> list[str]:
    return sorted(c["name"] for c in s.view(0)["battlefield"] if c["tapped"])


def passing(s: Session) -> str:
    said: str = s.view(0)["question"]["passing"]
    return said


# ---- Paying ----


@pytest.mark.parametrize(
    ("field", "hand", "used"),
    [
        # What makes only one color before what makes several.
        (["Tundra", "Plains"], ["Savannah Lions"], ["Plains"]),
        (["Command Tower", "Tundra", "Plains", "Island"], ["Sol Ring", "Opt"], ["Plains"]),
        # A creature could attack or block, and an artifact is rarer than a land.
        (["Llanowar Elves", "Forest"], ["Worldly Tutor"], ["Forest"]),
        (["Sol Ring", "Forest", "Forest"], ["Grizzly Bears"], ["Forest", "Forest"]),
        # A land that can do something else is kept.
        (["Mutavault", "Forest", "Forest"], ["Grizzly Bears"], ["Forest", "Forest"]),
        # No damage if there is another way, not even for a creature or the colors in hand.
        (["Shivan Reef", "Island"], ["Opt"], ["Island"]),
        (["Birds of Paradise", "City of Brass"], ["Opt"], ["Birds of Paradise"]),
        # Two for one is waste, unless nothing else is there.
        (["Ancient Tomb"], ["Sol Ring"], ["Ancient Tomb"]),
    ],
)
def test_what_is_tapped(field: list[str], hand: list[str], used: list[str]) -> None:
    s = paying(field, hand)
    could = f"Cast {hand[0]}" in texts(s)
    assert could
    cast(s, hand[0])
    assert tapped(s) == sorted(used)


def test_it_keeps_what_other_cards_need() -> None:
    # {W}{W} is kept, though Plains could pay as well.
    s = paying(["Plains", "Plains", "Island", "Island"], ["Azorius Signet", "White Knight"])
    cast(s, "Azorius Signet")
    assert tapped(s) == ["Island", "Island"]
    s = paying(["Plains", "Plains", "Island", "Island"], ["Azorius Signet", "Counterspell"])
    cast(s, "Azorius Signet")
    assert tapped(s) == ["Plains", "Plains"]


def test_lands_that_hurt() -> None:
    # For generic mana, their colorless mana is taken first.
    s = paying(["Shivan Reef", "Island", "Island", "Island"], ["Bottle Gnomes"])
    cast(s, "Bottle Gnomes")
    assert tapped(s) == ["Island", "Island", "Shivan Reef"]
    assert s.view(0)["players"][0]["life"] == 20
    # If there is no other way, it does hurt, and nobody is asked for the color.
    s = paying(["Shivan Reef"], ["Opt"])
    cast(s, "Opt")
    assert s.view(0)["players"][0]["life"] == 19


def test_floating_mana_is_used_first_and_what_was_made_can_be_used() -> None:
    s = paying(["Tundra", "Plains", "Plains"], ["Savannah Lions", "White Knight"])
    click(s, "Tundra — {T}: Add {W}")
    cast(s, "Savannah Lions")
    assert tapped(s) == ["Tundra"]


def test_making_mana_by_hand_doesnt_pass() -> None:
    s = at(["Forest", "Forest"], ["Grizzly Bears"])
    before = s.view(0)["step"]
    click(s, "Forest")
    view = s.view(0)
    assert (view["step"], view["players"][0]["mana"]) == (before, ["G"])


def test_choosing_the_color_of_mana_doesnt_pass() -> None:
    s = at(["City of Brass", "Forest"], ["Shock"])
    click(s, "City of Brass")
    # Also if another one is chosen after all.
    for color in ("W", "U"):
        click(s, f"{{{color}}}")
        view = s.view(0)
        assert (view["turn"], view["players"][0]["mana"]) == (3, [color])
        s.undo()
    # Where nothing at all can be done with it, the game goes on, and it isn't waited for later.
    s = at(["Forest"], ["Forest"], library=["Forest"] * 9)
    click(s, "Forest")
    assert s.view(0)["step"] != "Upkeep"


def test_mana_from_abilities_that_cost_mana() -> None:
    # Only one way works: {1} from the Forest, and {U} from both others.
    s = paying(["Azorius Signet", "Forest", "Island"], ["Counterspell", "Opt"])
    s.configure(stop_always=True)
    cast(s, "Opt")
    assert tapped(s) == ["Island"]
    s = paying(["Azorius Signet", "Forest", "Island"], ["White Knight"])
    assert "Cast White Knight" not in texts(s) or not s.view(0)["question"]["started"]


def test_an_aura_that_makes_more_mana() -> None:
    forest = Permanent("Forest")
    s = paying([forest, Permanent("Wild Growth", on=forest)], ["Grizzly Bears"])
    cast(s, "Grizzly Bears")
    assert tapped(s) == ["Forest"]
    # Without need, that land stays untapped.
    forest = Permanent("Forest")
    s = paying([forest, Permanent("Wild Growth", on=forest), "Forest"], ["Llanowar Elves"])
    cast(s, "Llanowar Elves")
    [enchanted] = {c["attached"]["Object"] for c in s.view(0)["battlefield"] if c["attached"]}
    assert next(c for c in s.view(0)["battlefield"] if c["id"] == enchanted)["tapped"] is False


def test_what_is_used_up_comes_last() -> None:
    s = paying(["Lotus Petal", "City of Brass"], ["Opt"])
    cast(s, "Opt")
    assert "Lotus Petal" in {c["name"] for c in s.view(0)["battlefield"]}
    # Two Treasures aren't as bad as what stays tapped, and three are worse.
    s = paying(["Grim Monolith", "Island", "Island", "Island"], ["Bottle Gnomes"])
    cast(s, "Bottle Gnomes")
    assert tapped(s) == ["Island"] * 3
    s = paying(["Lotus Petal", "Grim Monolith"], ["Bottle Gnomes"])
    cast(s, "Bottle Gnomes")
    assert tapped(s) == ["Grim Monolith"]


def test_convoke_uses_lands_before_creatures() -> None:
    field = ["Forest"] * 7 + ["Grizzly Bears"] * 2
    s = paying(field, ["Siege Wurm"])
    cast(s, "Siege Wurm")
    assert tapped(s) == ["Forest"] * 7
    s = paying(field[2:], ["Siege Wurm"])
    cast(s, "Siege Wurm")
    assert tapped(s) == ["Forest"] * 5 + ["Grizzly Bears"] * 2


def test_hybrid_mana_is_settled_but_life_is_asked_about() -> None:
    s = paying(["Island", "Plains"], ["Judge's Familiar", "Opt"])
    cast(s, "Judge's Familiar")
    assert tapped(s) == ["Plains"]
    # Also in the cost of what makes the mana.
    s = paying(["Graven Cairns", "Swamp"], ["Hunted Horror"])
    cast(s, "Hunted Horror")
    s = paying(["Island"], ["Gitaxian Probe"])
    cast(s, "Gitaxian Probe")
    assert "symbol" in s.view(0)["question"]["text"]


def test_without_autotap_the_player_pays() -> None:
    s = paying(["Plains", "Tundra"], ["Savannah Lions"])
    s.configure(autotap=False)
    cast(s, "Savannah Lions")
    assert "mana" in s.view(0)["question"]["text"]
    assert tapped(s) == []


def can_be_paid(game: _native.Game) -> bool | None:
    """Whether any answers at all lead to what is on the stack having been paid for: `None` if there
    are too many to try."""
    me = json.loads(game.decision() or "")["decider"]
    top = json.loads(game.observe(me))["stack"][-1]["id"]
    left, seen, todo = 1500, set(), [game]
    while todo:
        game = todo.pop()
        now = game.decision() or ""
        view = json.loads(game.observe(me))
        tapped = [o["id"] for o in view["battlefield"] if o["tapped"]]
        if (key := (now, str(view["players"][me]["mana"]), str(tapped))) in seen:
            continue
        seen.add(key)
        for i, _ in enumerate(json.loads(now)["kind"]["Choose"]["options"]):
            if i == json.loads(now)["kind"]["Choose"]["reverses"]:
                continue
            if (left := left - 1) < 0:
                return None
            after = game.copy()
            after.submit(json.dumps({"Choose": i}))
            d = json.loads(after.decision() or "null")
            if d and d["reason"] in PAYING:
                todo.append(after)
            # Other questions, such as what to sacrifice, are for the player.
            elif d and d["reason"] == "Priority":
                stack = json.loads(after.observe(me))["stack"]
                if any(o["id"] == top for o in stack):
                    return True
    return False


def test_filters_that_pay_for_each_other() -> None:
    """The Labyrinth's mana is for the Bog, the Bog's for the Elf, and the Elf makes the red."""
    lands = ["Ugin's Labyrinth", "Viridescent Bog", "Thriving Heath", "Gemstone Caverns"]
    # The last one isn't needed: with it there is something to do after paying.
    lands += ["Duskmantle, House of Shadow"]
    s = at(["Island", *lands, "Nomadic Elf"], ["Narset of the Ancient Way"])
    click(s, "Island")
    cast(s, "Narset of the Ancient Way")
    d = s._decision()
    assert d and d["reason"] not in PAYING


def test_no_payment_that_is_possible_fails() -> None:
    """In random games with odd lands, whoever pays automatically is only asked if nothing helps."""
    lands = [n for n, c in CARDS.items() if "Land" in c["types"] and "Add" in json.dumps(c)]
    rocks = [n for n, c in CARDS.items() if "AddMana" in json.dumps(c) and n not in lands]
    names = set(mtg_sim.card_names())
    lands, rocks = [sorted(names & set(x)) for x in (lands, rocks)]
    spells = sorted(n for n in names if CARDS.get(n, {}).get("mana_cost") and n not in rocks)
    turns = asked = 0
    missed = []
    for seed in range(20, 20 + GAMES):
        rng = random.Random(seed)
        deck = Imported()
        deck.main.update(rng.choices(lands, k=22) + rng.choices(rocks, k=10))
        deck.main.update(rng.sample(spells, 20))
        s = Session(deck, seed=seed)
        for _ in range(120):
            d = s._decision()
            if d is None:
                break
            if d["reason"] == "ManaAbilities" and s.view(0)["stack"]:
                asked += 1
                if can_be_paid(s._game):
                    missed.append((seed, s.view(0)["question"], s.view(0)["stack"]))
            turns += d["reason"] == "Priority"
            s.pick(0, rng.randrange(len(s._next(s._asked()))))
    assert turns > 500 and asked
    assert not missed


def test_what_was_not_paid_for_is_undone() -> None:
    """And the page says so. [CR 734.1]"""
    s = at(["Savannah", "Forest"], ["Watchwolf"])
    s.configure(autotap=False)
    before = s.view(0)
    click(s, "Cast Watchwolf")
    # With green mana from the only source of white mana, it can't be paid for any more.
    click(s, "Savannah — {T}: Add {G}")
    while "Pass" not in texts(s):
        assert not s.view(0)["failed"]
        click(s, "Undo" if texts(s)[0].startswith("Undo") else "Forest")
    after = s.view(0)
    assert after["failed"]
    assert [after["stack"], texts(s)] == [[], [o["text"] for o in before["question"]["options"]]]
    s.configure(autotap=True)
    click(s, "Cast Watchwolf")
    assert not s.view(0)["failed"]


@pytest.mark.parametrize("sold", ["Memnite", "Chief Engineer"])
def test_convoke_until_what_gives_it_is_sacrificed(sold: str) -> None:
    """The ruling on Party Thrasher: the spell doesn't have convoke when its costs are paid.
    [CR 601.2h, 611.3a]"""
    field = ["Chief Engineer", "Memnite", "Ornithopter", "Phyrexian Altar", "Phyrexian Walker"]
    s = at(field, ["Darksteel Ingot"])
    s.configure(autotap=False)
    click(s, "Cast Darksteel Ingot")
    click(s, "Phyrexian Altar")
    click(s, f"Choose {sold}")
    click(s, "{R}")
    # Others can pay the {2} left by being tapped only if it still has convoke. If not, two have
    # to be sacrificed as well.
    assert ("Pay" in texts(s)) == (sold == "Memnite")
    while "Pass" not in texts(s):
        click(s, "Pay" if "Pay" in texts(s) else texts(s)[0])
    names = [c["name"] for c in s.view(0)["battlefield"]]
    assert "Darksteel Ingot" in names
    # Of the four creatures.
    assert len(names) - 2 == (3 if sold == "Memnite" else 1)


# ---- Attacking ----


def test_attacking_without_being_asked() -> None:
    s = at(["Grizzly Bears", "Savannah Lions", "Forest"], ["Llanowar Elves"])
    s.configure(attack_all=True)
    assert passing(s) == "Attack with everything, then pass to second main phase"
    before = s.view(0)
    click(s, "Pass")
    view = s.view(0)
    assert (view["step"], view["players"][1]["life"]) == ("Postcombat main", 16)
    s.undo()
    assert s.view(0) == before
    s.configure(attack_all=False)
    assert passing(s) == "Pass to combat"
    click(s, "Pass")
    assert s.view(0)["question"]["attack"]


def test_undo_goes_through_every_way_to_attack() -> None:
    s = at(["Grizzly Bears", "Savannah Lions", "Mountain"], ["Shock"])
    start = s.view(0)
    click(s, "Pass")
    asked = s.view(0)
    assert asked["question"]["attack"]
    [bears] = [c["id"] for c in asked["battlefield"] if c["name"] == "Grizzly Bears"]
    s.declare(0, [[bears, {"Player": 1}]])
    assert len(s.view(0)["combat"]) == 1
    s.undo()
    assert s.view(0) == asked
    s.attack_all(0)
    assert len(s.view(0)["combat"]) == 2
    s.undo()
    s.undo()
    assert s.view(0) == start
    # Without a question, it goes back to what was asked before.
    s.configure(attack_all=True)
    start = s.view(0)
    assert passing(s) == "Attack with everything"
    click(s, "Pass")
    assert (s.view(0)["step"], len(s.view(0)["combat"])) == ("Declare attackers", 2)
    s.undo()
    assert s.view(0) == start
    # What is being asked already stays a question.
    s.configure(attack_all=False)
    click(s, "Pass")
    s.configure(attack_all=True)
    assert s.view(0)["question"]["attack"]


def test_attacking_that_costs_too_much_is_asked_once_more() -> None:
    s = at(["Grizzly Bears", "Savannah Lions", "Forest"], ["Llanowar Elves"], ["Propaganda"])
    s.configure(attack_all=True)
    click(s, "Pass")
    for _ in range(20):
        view = s.view(0)
        if view["step"] != "Declare attackers":
            break
        s.pick(0, len(view["question"]["options"]) - 1)
    assert s.view(0)["step"] != "Declare attackers"


# ---- Passing ----


def test_the_turn_is_counted_as_players_do() -> None:
    s = at(["Island"] * 5, ["Time Warp"], turn=5)
    assert (s.view(0)["turn"], s.view(0)["turns"]) == (3, 5)
    s.configure(stop_always=True)
    before = s.view(0)
    cast(s, "Time Warp")
    while s.view(0)["turns"] == 5:
        s.pick(0, s.view(0)["question"]["primary"] or 0)
    view = s.view(0)
    assert (view["turn"], view["extra_turn"], view["active"]) == (3, True, 0)
    while s.view(0)["active"] == 0:
        s.pick(0, s.view(0)["question"]["primary"] or 0)
    view = s.view(0)
    assert (view["turn"], view["extra_turn"], view["turns"]) == (3, False, 7)
    while s.view(0)["active"] == 1:
        s.pick(0, s.view(0)["question"]["primary"] or 0)
    assert s.view(0)["turn"] == 4
    while s.view(0) != before:
        s.undo()
    s = at(["Island"], active=1, turn=6, step="Upkeep")
    s.configure(stop_always=True)
    assert s.view(0)["turn"] in (3, 4)


def test_somebody_is_asked_after_very_many_answers(monkeypatch: pytest.MonkeyPatch) -> None:
    # Not the opponent, whom nobody could answer for: the page would wait forever.
    for limit in range(1, 20):
        monkeypatch.setattr(session, "AT_ONCE", limit)
        s = at(["Island"])
        for _ in range(6):
            question = s.view(0)["question"]
            assert question, limit
            s.pick(0, question["primary"] or 0)


def test_what_passing_says() -> None:
    s = at(["Mountain", "Grizzly Bears"], ["Shock"])
    assert passing(s) == "Pass to combat"
    click(s, "Pass")
    s.attack_all(0)
    assert (s.view(0)["step"], passing(s)) == ("Declare attackers", "Pass to blockers")
    s = at(["Mountain"], ["Shock"])
    assert passing(s) == "Pass to second main phase"
    click(s, "Pass")
    assert passing(s) == "Pass to next turn"
    s = at([], ["Memnite"] * 9)
    click(s, "Pass")
    assert passing(s) == "Pass to discard"
    s = paying(["Mountain"], ["Shock"])
    cast(s, "Shock")
    click(s, "Choose the opponent")
    if texts(s) == ["Done"]:
        click(s, "Done")
    assert passing(s) == "Resolve Shock"


def test_what_passing_says_is_true_and_tells_nothing() -> None:
    """In random games. What the label says must not change with the order of the library either."""
    names = mtg_sim.card_names()
    seen = set()
    for seed in range(GAMES):
        rng = random.Random(seed)
        deck = Imported()
        deck.main.update(rng.sample(names, 30))
        deck.main.update({b: 7 for b in ("Plains", "Island", "Swamp", "Mountain", "Forest")})
        s = Session(deck, seed=seed)
        s.configure(stop_always=seed % 3 == 0, attack_all=seed % 2 == 0)
        for _ in range(150):
            view = s.view(0)
            q = view["question"]
            if q is None:
                break
            choice = rng.randrange(len(q["options"]))
            if q["priority"] and rng.random() < 0.5:
                choice = q["primary"]
            says = q["passing"]
            s.pick(0, choice)
            after = s.view(0)
            if not q["priority"] or choice != q["primary"] or after["question"] is None:
                continue
            seen.add(says)
            now = after["step"].lower()
            place = says.removeprefix("Pass to ").removeprefix("your ").removeprefix("opponent's ")
            same = after["turns"] == view["turns"]
            words = {
                "next turn": not same,
                "discard": "Discard" in after["question"]["text"],
                "main phase": now == "precombat main",
                "second main phase": now == "postcombat main",
                "combat": now in ("begin combat", "declare attackers"),
                "attacks": now == "declare attackers",
                "blockers": now == "declare blockers",
                "damage": now == "combat damage",
                "end of combat": now == "end combat",
                "end step": now == "end",
                "end of turn": now == "cleanup",
            }
            if says.startswith("Pass to"):
                assert words.get(place, now == place), (seed, says, now, view["step"])
                if place != "next turn":
                    assert same == ("your" not in says and "opponent's" not in says), (seed, says)
    assert {"Pass to combat", "Pass to second main phase", "Pass to next turn"} <= seen


def test_labels_know_nothing_of_the_library() -> None:
    said = set()
    for library in (["Shock"] * 9, ["Wastes"] * 9):
        s = at(["Mountain", "Mountain"], ["Shock"], library=library)
        click(s, "Pass")
        said.add(passing(s))
    assert said == {"Pass to next turn"}


# ---- Mana abilities ----


@pytest.mark.parametrize(
    ("name", "just"),
    [
        ("Llanowar Elves", True),
        ("Ancient Tomb", True),
        ("Gemstone Mine", True),
        ("Elvish Spirit Guide", True),
        ("Azorius Signet", True),
        ("Lion's Eye Diamond", False),
        ("Phyrexian Altar", False),
    ],
)
def test_which_abilities_are_only_for_mana(name: str, just: bool) -> None:
    found = [a for a in CARDS[name]["abilities"] if "Activated" in a and "AddMana" in json.dumps(a)]
    assert found and all(is_just_mana(a) == just for a in found)


def test_lions_eye_diamond_is_asked_about() -> None:
    s = at(["Lion's Eye Diamond", "Island", "Lotus Petal"], ["Opt"])
    q = s.view(0)["question"]
    mana = {o["text"].split(" — ")[0]: o["mana"] for o in q["options"] if " — " in o["text"]}
    assert mana == {"Lion's Eye Diamond": False, "Island": True, "Lotus Petal": True}
    # In every step where one is usually asked, and while a spell waits.
    steps = []
    s = at(["Lion's Eye Diamond"])
    while s.view(0)["turns"] == 5:
        steps.append(s.view(0)["step"])
        click(s, "Pass")
    assert steps == ["Precombat main", "Postcombat main"]
    s = at(["Lion's Eye Diamond", "Island"], ["Opt"])
    cast(s, "Opt")
    assert passing(s) == "Resolve Opt"
    click(s, "Lion's Eye Diamond")
    for _ in range(3):
        if "{B}" in texts(s):
            click(s, "{B}")
    assert s.view(0)["players"][0]["mana"] == ["B"] * 3


# ---- Settings ----


def test_settings_stay_for_the_next_deck() -> None:
    app = App()
    deck = "30 Mountain\n30 Raging Goblin"
    usual = app.handle("new", {"deck": deck})["game"]["automations"]
    assert usual == {
        "autotap": True,
        "attack_all": False,
        "random_triggers": True,
        "stop_always": False,
        "show_mana": False,
    }
    app.handle("settings", {"attack_all": True})
    changed = {**usual, "attack_all": True}
    assert app.handle("restart", {})["game"]["automations"] == changed
    assert app.handle("new", {"deck": deck})["game"]["automations"] == changed
    # What the page remembers counts, except for what isn't a setting.
    told = {"show_mana": True, "attack_all": False, "seed": True}
    game = app.handle("new", {"deck": deck, "automations": told})["game"]
    assert game["automations"] == {**usual, "show_mana": True}
    with pytest.raises(ValueError):
        app.handle("settings", {"seed": True})


def test_what_cards_are_tested_with_is_asked() -> None:
    """The scripts of cards' tests say which mana is made, though people aren't asked for it."""
    lines = """- game
        me: Birds of Paradise
        me lands: none
        me hand: Raging Goblin
        cast Raging Goblin -> {R}
        = Birds of Paradise tapped"""
    (test,) = script.tests_in(lines)
    assert script.run(test) is None
    s = at(["Birds of Paradise"], ["Raging Goblin"])
    cast(s, "Raging Goblin")
    assert tapped(s) == ["Birds of Paradise"]
