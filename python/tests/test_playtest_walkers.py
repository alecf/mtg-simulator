"""Planeswalkers in the playtester: what its page says about them, and what it lets a player do.

What is expected was written from the rules and the texts of the cards."""

import json
from collections.abc import Sequence
from typing import Any

import pytest

import mtg_sim
from mtg_playtest.decks import Imported
from mtg_playtest.oracle import Texts
from mtg_playtest.session import Session
from mtg_playtest.wording import LOYALTY, Told, cost_said, emblem_text, emblems, variant
from mtg_sim import Permanent, _native

Json = Any
TEXTS = Texts()
AJANI, GARRUK, KOTH = "Ajani Resolute", "Garruk Relentless", "Koth of the Hammer"


def session(
    mine: Sequence[Permanent | str], theirs: Sequence[Permanent | str] = (), *hand: str
) -> Session:
    sides = [
        mtg_sim.Side(mine, hand=hand, library={"Mountain": 30}),
        mtg_sim.Side(theirs, library={"Wastes": 30}),
    ]
    position = mtg_sim.Position(sides)
    return Session(Imported(), seed=1, position=position, texts=TEXTS, stop_always=True)


def walker(name: str, loyalty: int) -> Permanent:
    return Permanent(name, counters={"loyalty": loyalty})


def options(s: Session) -> list[str]:
    return [o["text"] for o in s.view(0)["question"]["options"]]


def click(s: Session, start: str) -> None:
    """The only option that begins like this."""
    [i] = [i for i, t in enumerate(options(s)) if t.startswith(start)]
    s.pick(0, i)


def resolve(s: Session) -> None:
    while s.view(0)["stack"]:
        click(s, "Pass")


def names(s: Session, zone: str = "battlefield") -> list[str]:
    return sorted(c["name"] for c in s.view(0)[zone])


def loyalty(s: Session, name: str) -> int:
    [c] = [c for c in s.view(0)["battlefield"] if c["name"] == name]
    return int(c["counters"].get("loyalty", 0))


def faces(j: Json) -> list[Json]:
    """The faces of this card that are planeswalkers."""
    others = [
        x for v in (j.get("other") or {}).values() for x in (v if isinstance(v, list) else [v])
    ]
    every = [j, *(x for x in others if isinstance(x, dict) and "name" in x)]
    return [f for f in every if "Planeswalker" in f["types"]]


# ---- What is said ----


@pytest.mark.skipif(not TEXTS.cards, reason="without the texts of the cards")
def test_every_loyalty_ability_is_called_what_the_card_says() -> None:
    seen = 0
    for c in json.loads(_native.definitions()):
        for f in faces(c):
            text = TEXTS.of(f["name"])
            if not text:
                continue  # A card of the tests.
            told = Told(f["abilities"], text)
            for i in told.own():
                kind, v = variant(f["abilities"][i])
                if kind != "Activated" or "Loyalty" not in [variant(k)[0] for k in v["cost"]]:
                    continue
                line = told.lines[i]
                assert line is not None, (f["name"], told.say(i))
                assert LOYALTY.fullmatch(cost_said(line) or ""), (f["name"], line)
                assert line in text
                seen += 1
            for made in emblems(f["abilities"]):
                said = emblem_text(made, f["abilities"], text)
                for line in said.split("\n"):
                    assert line.replace('"', "'").rstrip(".") in text.replace('"', "'"), f["name"]
    assert seen > 300


def test_loyalty_costs_without_the_text() -> None:
    card = """(name: "X", types: [Planeswalker], loyalty: 3, abilities: [
        Activated(cost: [Loyalty(N(1))], body: (effects: [Draw(who: You)])),
        Activated(cost: [Loyalty(N(0))], body: (effects: [Draw(who: You)])),
        Activated(cost: [Loyalty(N(-2))], body: (effects: [Draw(who: You)])),
        Activated(cost: [Loyalty(Times(-1, X))], body: (effects: [Draw(who: You)])),
    ])"""
    name = "Test Loyalty Costs"
    if name not in mtg_sim.card_names():
        _native.add_cards(f"[{card.replace(chr(34) + 'X' + chr(34), chr(34) + name + chr(34))}]")
    s = session([walker(name, 3)])
    found = [t.removeprefix(f"{name} — ") for t in options(s) if t.startswith(name)]
    assert found == ["+1: Draw", "0: Draw", "−2: Draw", "−X: Draw"]


# ---- What can be done ----


@pytest.mark.skipif(not TEXTS.cards, reason="without the texts of the cards")
def test_one_loyalty_ability_each_turn_at_the_time_of_a_sorcery() -> None:
    s = session([walker(KOTH, 3), "Mountain"])
    assert [t for t in options(s) if t.startswith(KOTH)]
    # [CR 606.4]
    assert not [t for t in options(s) if t.startswith(f"{KOTH} — −5")]
    click(s, f"{KOTH} — +1")
    while s.view(0)["question"]["targets"]:
        s.pick(0, 0)
    # The cost is paid, and nothing more can be done while it is on the stack. [CR 606.3]
    assert loyalty(s, KOTH) == 4
    assert not [t for t in options(s) if t.startswith(KOTH)]
    resolve(s)
    assert not [t for t in options(s) if t.startswith(KOTH)]


@pytest.mark.skipif(not TEXTS.cards, reason="without the texts of the cards")
def test_an_emblem_says_what_it_does() -> None:
    s = session([walker(KOTH, 5), "Mountain"])
    click(s, f"{KOTH} — −5")
    resolve(s)
    # At no loyalty it is put into the graveyard. [CR 704.5i]
    assert names(s) == ["Mountain"]
    assert [c["name"] for c in s.view(0)["players"][0]["graveyard"]] == [KOTH]
    [emblem] = s.view(0)["command"]
    assert emblem["name"] == f"Emblem ({KOTH})"
    assert (
        emblem["text"]
        == 'Mountains you control have "{T}: This land deals 1 damage to any target."'
    )
    assert not emblem["unknown"]


@pytest.mark.skipif(not TEXTS.cards, reason="without the texts of the cards")
def test_the_button_of_an_emblem_says_what_the_emblem_says() -> None:
    karn = "Karn, Living Legacy"
    s = session([walker(karn, 7), "Mind Stone"])
    click(s, f"{karn} — −7")
    resolve(s)
    [emblem] = s.view(0)["command"]
    said = "Tap an untapped artifact you control: This emblem deals 1 damage to any target."
    assert emblem["text"] == said
    button = f"Emblem ({karn}) — {said}"
    assert button in options(s)
    click(s, button)
    # It is there while its target is chosen. [CR 602.2a]
    assert [c["ability"] for c in s.view(0)["stack"]] == [said]


def test_damage_to_a_planeswalker() -> None:
    s = session(["Mountain"], [walker(KOTH, 4)], "Lightning Bolt")
    click(s, "Cast Lightning Bolt")
    click(s, f"Choose {KOTH}")
    resolve(s)
    assert loyalty(s, KOTH) == 1


def test_attacking_a_planeswalker() -> None:
    s = session(["Hill Giant", "Hill Giant"], [walker(KOTH, 4)])
    while not s.view(0)["question"]["attack"]:
        click(s, "Pass")
    pairs = {p["text"]: p["pair"] for p in s.view(0)["question"]["pairs"]}
    assert set(pairs) == {"Hill Giant attacks the opponent", f"Hill Giant attacks {KOTH}"}
    whom = pairs[f"Hill Giant attacks {KOTH}"][1]
    giants = [c["id"] for c in s.view(0)["battlefield"] if c["name"] == "Hill Giant"]
    s.declare(0, [[giants[0], whom], [giants[1], {"Player": 1}]])
    while s.view(0)["combat"]:
        click(s, "Pass")
    assert loyalty(s, KOTH) == 1 and s.view(0)["players"][1]["life"] == 17


def test_the_legend_rule() -> None:
    s = session([walker(KOTH, 3), *["Mountain"] * 4], [walker(KOTH, 3)], KOTH)
    click(s, f"Cast {KOTH}")
    while names(s).count(KOTH) != 2:
        s.pick(0, 0)
    [mine] = [c for c in s.view(0)["battlefield"] if c["name"] == KOTH and c["controller"] == 0]
    assert mine["counters"]["loyalty"] == 3


@pytest.mark.parametrize(("answer", "after"), [("Choose", 4), ("Leave out", 3)])
def test_proliferating_loyalty(answer: str, after: int) -> None:
    s = session([walker(KOTH, 3), "Contagion Clasp", *["Mountain"] * 4])
    click(s, "Contagion Clasp — {4}")
    click(s, f"{answer} {KOTH}")
    resolve(s)
    assert loyalty(s, KOTH) == after


def test_which_counter_pays() -> None:
    name = "Test Counter Eater"
    if name not in mtg_sim.card_names():
        _native.add_cards(
            f"""[(name: "{name}", types: [Artifact], abilities: [Activated(
                cost: [RemoveCounters(from: [Type(Creature), ControlledBy(You)])],
                body: (effects: [Draw(who: You)]))])]"""
        )
    s = session([name, Permanent("Hill Giant", counters={"+1/+1": 1, "flying": 1})])
    click(s, name)
    assert options(s) == [
        "+1/+1 counter from Hill Giant",
        "Flying counter from Hill Giant",
    ]
    s.pick(0, 1)
    [giant] = [c for c in s.view(0)["battlefield"] if c["name"] == "Hill Giant"]
    assert giant["counters"] == {"+1/+1": 1}


def test_what_another_effect_lets_one_pay_instead() -> None:
    """Chandra, Flame's Catalyst: "Until end of turn, you may cast spells from your hand without
    paying their mana costs." [CR 118.9]"""
    mine = mtg_sim.Side(
        [walker("Chandra, Flame's Catalyst", 9), *["Mountain"] * 4], library={"Hill Giant": 30}
    )
    position = mtg_sim.Position([mine, mtg_sim.Side([], library={"Wastes": 30})])
    s = Session(Imported(), seed=1, position=position, texts=TEXTS, stop_always=True)
    click(s, "Chandra, Flame's Catalyst — −8")
    resolve(s)
    s.pick(0, next(i for i, t in enumerate(options(s)) if "Hill Giant" in t))
    click(s, "Another cost")
    resolve(s)
    assert "Hill Giant" in names(s)
    assert not any(c["tapped"] for c in s.view(0)["battlefield"])
