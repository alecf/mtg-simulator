"""Cards that never come to an end, or make more than there is memory for, are stopped and named."""

import json
import re
from pathlib import Path

import pytest

from mtg_playtest import batch, script
from mtg_playtest.decks import Imported
from mtg_playtest.session import Session
from mtg_sim import Position, Side, _native, library
from mtg_sim.library import Written

SPELL = '(name: "{}", mana_cost: "{{R}}", types: [Sorcery], abilities: [Spell(effects: [{}])])'
#: Without the `Remember` it goes on for ever, once the number is 1.
VAULT = (
    'Remember(slot: "again", value: N(1)), Process(does: [Remember(slot: "again", value: N(0)), '
    'GainLife(who: You, amount: N(1))], again: Compare(Stored("again"), Eq, N(1)))'
)
FOR_EVER = VAULT.replace('does: [Remember(slot: "again", value: N(0)), ', "does: [")
TOKENS = (
    'Create(count: N({}), token: New(types: [Creature], subtypes: ["Elf"], power: N(1), '
    "toughness: N(1)))"
)
_native.add_cards(
    f"[{SPELL.format('Going On', FOR_EVER)}, {SPELL.format('Too Many', TOKENS.format(2 * 10**9))},"
    f" {SPELL.format('Quite Many', TOKENS.format(500))}]"
)


@pytest.mark.parametrize("name, why", [("Going On", "never ends"), ("Too Many", "far too much")])
def test_a_card_test_fails_and_says_why(name: str, why: str) -> None:
    [test] = script.tests_in(f"- it ends\nme hand: {name}\ncast {name}\n= me life 21")
    said = script.run(test)
    assert said is not None and why in said and f"with {name} on the stack" in said


def test_being_stopped_is_noticed() -> None:
    w = Written("Vault", "", SPELL.format("Vault", VAULT))
    w = Written("Vault", "", w.ron, tests="- once\nme hand: Vault\ncast Vault\n= me life 21")
    assert batch.failing(w, w.ron, "Vault 0") is None
    assert "never ends" in (batch.failing(w, SPELL.format("Vault", FOR_EVER), "Vault 1") or "")


@pytest.mark.parametrize("name", ["Going On", "Too Many"])
def test_the_page_says_so(name: str) -> None:
    at = Position([Side(["Mountain"], hand=[name], library={"Mountain": 9}), Side([])])
    s = Session(Imported(), seed=1, position=at)
    s.configure(stop_always=True, autotap=True)
    while not (view := s.view(0))["over"]:
        options = [o["text"] for o in view["question"]["options"]]
        assert view["stopped"] is None
        s.pick(0, options.index(f"Cast {name}" if f"Cast {name}" in options else "Pass"))
    assert name in view["stopped"]
    assert view["winners"] == []
    s.undo()
    assert s.view(0)["stopped"] is None


def test_many_are_no_reason_to_stop() -> None:
    [test] = script.tests_in(
        "- many\nme hand: Quite Many\ncast Quite Many\n= me life 20\nto opp upkeep"
    )
    assert script.run(test) is None


def test_random_games_say_which_limit() -> None:
    from mtg_sim import simulate

    at = Position([Side(["Mountain"], hand=["Going On"], library={"Mountain": 9}), Side([])])
    out = simulate(at, games=8, seed=1, agents="Random", threads=1, step_limit=5000)
    stopped = {json.dumps(o.aborted) for o in out.outcomes if not o.winners}
    assert stopped <= {'"StepLimit"'} and stopped


def test_any_number_is_not_a_million() -> None:
    """So many answers took the page seconds."""
    side = Side(["Plains"] * 3, hand=["Sanctum Prelate"], library={"Plains": 9})
    s = Session(Imported(), seed=1, position=Position([side, Side([])]))
    s.configure(stop_always=True, autotap=True)
    for _ in range(9):
        options = [o["text"] for o in s.view(0)["question"]["options"]]
        if len(options) > 100:
            break
        there = [i for i, o in enumerate(options) if o.startswith("Cast Sanctum Prelate")]
        s.pick(0, there[0] if there else options.index("Pass"))
    assert len(options) == 10_000


def test_no_card_offers_a_million_numbers() -> None:
    folder = Path(library.__file__).parent
    files = [folder / "library.ron", *(folder / "cards").rglob("*.card")]
    wide = re.compile(r"ChooseNumber\([^)]*(?:\([^)]*\)[^)]*)*?max: N\(\d{5,}\)")
    assert not [m[0] for f in files for m in wide.finditer(f.read_text(encoding="utf-8"))]
