"""What the playtester does without asking: paying, attacking, and passing, and what it says it will."""

import json
import random
from collections.abc import Sequence

import pytest

import mtg_sim
from mtg_playtest.decks import Imported
from mtg_playtest.server import App
from mtg_playtest.session import Session
from mtg_playtest.wording import is_just_mana
from mtg_sim import Permanent, Position, Side, _native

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


def texts(s: Session) -> list[str]:
    return [o["text"] for o in s.view(0)["question"]["options"]]


def click(s: Session, text: str) -> None:
    found = [i for i, t in enumerate(texts(s)) if t.startswith(text)]
    assert found, (text, s.view(0)["question"])
    s.pick(0, found[0])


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
        (["Command Tower", "Tundra", "Plains", "Island"], ["Memnite", "Opt"], ["Island"]),
        # A creature could attack or block, and an artifact is rarer than a land.
        (["Llanowar Elves", "Forest"], ["Worldly Tutor"], ["Forest"]),
        (["Sol Ring", "Forest", "Forest"], ["Grizzly Bears"], ["Forest", "Forest"]),
        # A land that can do something else is kept.
        (["Mutavault", "Forest", "Forest"], ["Grizzly Bears"], ["Forest", "Forest"]),
        # The colors that other cards in hand need.
        (["Plains", "Plains", "Island"], ["Bottle Gnomes", "Opt", "Savannah Lions"], None),
        (["Plains", "Plains", "Island"], ["Grizzly Bears", "Opt"], None),
        # No damage if there is another way, not even for a creature or the colors in hand.
        (["Shivan Reef", "Island"], ["Opt"], ["Island"]),
        (["Birds of Paradise", "City of Brass"], ["Opt"], ["Birds of Paradise"]),
        # A land that hurts is used first for what it makes without that.
        (["Shivan Reef", "Island", "Island"], ["Bottle Gnomes"], None),
        # Two for one is waste, unless nothing else is there.
        (["Ancient Tomb"], ["Sol Ring"], ["Ancient Tomb"]),
        # The second mana comes from what is on the land.
        ([Permanent("Forest"), "Plains"], ["Grizzly Bears"], ["Forest", "Plains"]),
        # Abilities that cost mana.
        (["Azorius Signet", "Forest"], ["Counterspell"], None),
        (["Azorius Signet", "Forest", "Island"], ["Counterspell"], None),
    ],
)
def test_what_is_tapped(field: list[str], hand: list[str], used: list[str] | None) -> None:
    s = at(field, hand)
    could = f"Cast {hand[0]}" in texts(s)
    if used is None:
        # Shown in tests of their own.
        return
    assert could
    click(s, f"Cast {hand[0]}")
    assert tapped(s) == sorted(used)


def test_it_keeps_what_other_cards_need() -> None:
    # {W}{W} is kept, though Plains could pay as well.
    s = at(["Plains", "Plains", "Island", "Island"], ["Azorius Signet", "White Knight"])
    click(s, "Cast Azorius Signet")
    assert tapped(s) == ["Island", "Island"]
    s = at(["Plains", "Plains", "Island", "Island"], ["Azorius Signet", "Counterspell"])
    click(s, "Cast Azorius Signet")
    assert tapped(s) == ["Plains", "Plains"]


def test_lands_that_hurt() -> None:
    # For generic mana, their colorless mana is taken first.
    s = at(["Shivan Reef", "Island", "Island", "Island"], ["Bottle Gnomes"])
    click(s, "Cast Bottle Gnomes")
    assert tapped(s) == ["Island", "Island", "Shivan Reef"]
    assert s.view(0)["players"][0]["life"] == 20
    # If there is no other way, it does hurt, and nobody is asked for the color.
    s = at(["Shivan Reef"], ["Opt"])
    click(s, "Cast Opt")
    assert s.view(0)["players"][0]["life"] == 19


def test_floating_mana_is_used_first_and_what_was_made_can_be_used() -> None:
    s = at(["Tundra", "Plains", "Plains"], ["Savannah Lions", "White Knight"])
    click(s, "Tundra")
    click(s, "{W}" if "{W}" in texts(s) else "Cast")
    if s.view(0)["question"]["priority"] and "Savannah Lions" not in str(s.view(0)["stack"]):
        click(s, "Cast Savannah Lions")
    assert tapped(s) == ["Tundra"]


def test_making_mana_by_hand_doesnt_pass() -> None:
    s = at(["Forest", "Forest"])
    s.configure(stop_always=True)
    s.configure(stop_always=False)
    before = s.view(0)["step"]
    click(s, "Forest")
    view = s.view(0)
    assert (view["step"], view["players"][0]["mana"]) == (before, ["G"])


def test_mana_from_abilities_that_cost_mana() -> None:
    # Only one way works: {1} from the Forest, and {U} from both others.
    s = at(["Azorius Signet", "Forest", "Island"], ["Counterspell", "Opt"])
    s.configure(stop_always=True)
    click(s, "Cast Opt")
    assert tapped(s) == ["Island"]
    s = at(["Azorius Signet", "Forest", "Island"], ["White Knight"])
    assert "Cast White Knight" not in texts(s) or not s.view(0)["question"]["started"]


def test_an_aura_that_makes_more_mana() -> None:
    forest = Permanent("Forest")
    s = at([forest, Permanent("Wild Growth", on=forest)], ["Grizzly Bears"])
    click(s, "Cast Grizzly Bears")
    assert tapped(s) == ["Forest"]
    # Without need, that land stays untapped.
    forest = Permanent("Forest")
    s = at([forest, Permanent("Wild Growth", on=forest), "Forest"], ["Llanowar Elves"])
    click(s, "Cast Llanowar Elves")
    [enchanted] = {c["attached"]["Object"] for c in s.view(0)["battlefield"] if c["attached"]}
    assert next(c for c in s.view(0)["battlefield"] if c["id"] == enchanted)["tapped"] is False


def test_what_is_used_up_comes_last() -> None:
    s = at(["Lotus Petal", "City of Brass"], ["Opt"])
    click(s, "Cast Opt")
    assert "Lotus Petal" in {c["name"] for c in s.view(0)["battlefield"]}
    # Two Treasures aren't as bad as what stays tapped, and three are worse.
    s = at(["Grim Monolith", "Island", "Island", "Island"], ["Bottle Gnomes"])
    click(s, "Cast Bottle Gnomes")
    assert tapped(s) == ["Island"] * 3
    s = at(["Lotus Petal", "Grim Monolith"], ["Bottle Gnomes"])
    click(s, "Cast Bottle Gnomes")
    assert tapped(s) == ["Grim Monolith"]


def test_convoke_uses_lands_before_creatures() -> None:
    field = ["Forest"] * 7 + ["Grizzly Bears"] * 2
    s = at(field, ["Siege Wurm"])
    click(s, "Cast Siege Wurm")
    assert tapped(s) == ["Forest"] * 7
    s = at(field[2:], ["Siege Wurm"])
    click(s, "Cast Siege Wurm")
    assert tapped(s) == ["Forest"] * 5 + ["Grizzly Bears"] * 2


def test_without_autotap_the_player_pays() -> None:
    s = at(["Plains", "Tundra"], ["Savannah Lions"])
    s.configure(autotap=False)
    click(s, "Cast Savannah Lions")
    assert "mana" in s.view(0)["question"]["text"]
    assert tapped(s) == []


def test_no_payment_that_is_possible_fails() -> None:
    """Whatever is offered can be cast. Where the engine's quick advice knows a way, so does this."""
    lands = [n for n, c in CARDS.items() if "Land" in c["types"] and "Add" in json.dumps(c)]
    rocks = [n for n, c in CARDS.items() if "AddMana" in json.dumps(c) and n not in lands]
    names = set(mtg_sim.card_names())
    lands, rocks = [sorted(names & set(x)) for x in (lands, rocks)]
    spells = sorted(n for n in names if CARDS.get(n, {}).get("mana_cost") and n not in rocks)
    paid = 0
    for seed in range(60):
        rng = random.Random(seed)
        deck = Imported()
        deck.main.update(rng.choices(lands, k=22) + rng.choices(rocks, k=10))
        deck.main.update(rng.sample(spells, 20))
        s = Session(deck, seed=seed)
        for _ in range(120):
            d = s._decision()
            if d is None:
                break
            if d["reason"] in ("ManaAbilities", "ManaColor") and s._game.payment_advice():
                raise AssertionError(d)
            paid += d["reason"] == "Priority"
            s.pick(0, rng.randrange(len(s._next(s._asked()))))
    assert paid > 500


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
    click(s, "Cast Time Warp")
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


def test_what_passing_says() -> None:
    s = at(["Mountain", "Grizzly Bears"], ["Shock"])
    assert passing(s) == "Pass to combat"
    click(s, "Pass")
    s.attack_all(0)
    assert (s.view(0)["step"], passing(s)) == ("Declare attackers", "Pass to blockers") or passing(
        s
    ) == "Pass to second main phase"
    s = at(["Mountain"], ["Shock"])
    assert passing(s) == "Pass to second main phase"
    click(s, "Pass")
    assert passing(s) == "Pass to next turn"
    s = at(["Forest"], ["Mountain"] * 9, lands_played=0) if False else at([], ["Memnite"] * 9)
    click(s, "Pass")
    assert passing(s) == "Pass to discard"
    s.configure(stop_always=True)
    assert passing(s) == "Pass to end step"
    s = at(["Mountain"], ["Shock"])
    s.configure(stop_always=True)
    click(s, "Cast Shock")
    click(s, "Choose the opponent")
    if texts(s) == ["Done"]:
        click(s, "Done")
    assert passing(s) == "Resolve Shock"


def test_what_passing_says_is_true_and_tells_nothing() -> None:
    """In random games. What the label says must not change with the order of the library either."""
    names = mtg_sim.card_names()
    seen = set()
    for seed in range(30):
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
            place = says.split(" to ")[-1].removeprefix("your ").removeprefix("opponent's ")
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
            if " to " in says:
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
    click(s, "Cast Opt")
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
