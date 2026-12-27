"""What happens when lands are tapped for mana: more of it, other mana, and what triggers then.

What is expected here was written from the text and the rules, not from the definitions.
"""

from typing import Any

import pytest
from test_keywords_given import card
from test_library import Table

import mtg_sim
from mtg_cards import Parser, Refused
from mtg_sim import _native
from mtg_sim import types as T

PARSER = Parser(["Aura", "Elf", "Forest", "Island", "Mountain", "Plains", "Spirit", "Swamp"])


def new(name: str, text: str, types: str = "Enchantment", **more: str) -> str:
    if name not in mtg_sim.card_names():
        _native.add_cards(f"[{PARSER.card(card(text, types, name=name, **more))}]")
    return name


def tap(t: Table, source: int, ability: int = 0) -> tuple[str, ...]:
    """Taps this for mana, and gives all the mana that is there then."""
    d = t.game.decision
    assert d and isinstance(d.kind, T.ChooseOne)
    player = d.player
    ways = [i for i, o in enumerate(d.kind.options)
            if isinstance(o, T.Activate) and o.source == source]  # fmt: skip
    t.game.submit(T.Choose(ways[ability]))
    t.settle()
    return tuple(sorted(t.game.observe(player).players[player].mana))


def color(t: Table, word: str) -> None:
    """Plays on until a color is chosen, and chooses this one."""
    for _ in range(100):
        d = t.game.decision
        assert d
        if d.reason == "ChooseWord":
            assert isinstance(d.kind, T.ChooseOne)
            t.game.submit(T.Choose(d.kind.options.index(T.ChooseWord(word))))
            return
        if d.reason == "Priority":
            t.game.submit(T.Choose(0))
        else:
            t.answer([], True, False)
    raise AssertionError("no color was chosen")


def forests(t: Table) -> list[int]:
    return [c.id for c in t.cards() if c.name == "Forest" and not c.tapped]


SPRAWL = (
    "Enchant Forest\nAs this Aura enters, choose a color.\nWhenever enchanted Forest is tapped for "
    "mana, its controller adds an additional one mana of the chosen color."
)


def test_utopia_sprawl() -> None:
    """[CR 605.1b, 605.4a]: it doesn't use the stack, so both mana are there at once."""
    name = new("Test Sprawl", SPRAWL, "Enchantment — Aura", mana_cost="{G}")
    t = Table([], [name])
    enchanted = forests(t)[-1]
    # Nothing but a Forest can be enchanted.
    d = t.game.decision
    t.game.submit(T.Choose(t.options(T.Cast, name)[0]))
    d = t.game.decision
    assert d and isinstance(d.kind, T.SelectObjects)
    theirs = {c.id for c in t.cards(player=1) if c.name == "Forest"}
    assert set(d.kind.candidates) == {*forests(t), *theirs}
    t.game.submit(T.Select((enchanted,)))
    color(t, "Blue")
    t.settle()
    assert t.names() == [name]
    assert enchanted in forests(t), "another one paid for it"
    assert tap(t, enchanted) == ("Blue", "Green")
    assert not t.game.observe(0).stack
    # Another Forest makes as much as ever.
    assert tap(t, forests(t)[0]) == ("Blue", "Green", "Green")


def lands(t: Table, name: str, player: int = 0) -> int:
    found: int = next(c.id for c in t.cards(player=player) if c.name == name and not c.tapped)
    return found


def test_the_same_type_for_everybody() -> None:
    name = new(
        "Test Flare",
        "Whenever a player taps a land for mana, that player adds one mana of any type that land "
        "produced.",
    )
    t = Table([name], active=1)
    d = t.game.decision
    assert d and d.player == 1
    assert tap(t, lands(t, "Island", 1)) == ("Blue", "Blue")


def test_only_who_it_is_about() -> None:
    name = new("Test Ghast", "Whenever you tap a Swamp for mana, add an additional {B}.")
    t = Table([name])
    assert tap(t, lands(t, "Swamp")) == ("Black", "Black")
    assert tap(t, lands(t, "Island")) == ("Black", "Black", "Blue")
    t = Table([name], active=1)
    assert tap(t, lands(t, "Swamp", 1)) == ("Black",)


def test_until_end_of_turn() -> None:
    name = new(
        "Test Tide",
        "Until end of turn, whenever a player taps an Island for mana, that player adds an "
        "additional {U}.",
        "Instant",
        mana_cost="{G}",
    )
    t = Table([], [name])
    t.cast(name)
    assert tap(t, lands(t, "Island")) == ("Blue", "Blue")
    assert tap(t, lands(t, "Swamp")) == ("Black", "Blue", "Blue")
    t.to("Upkeep")
    player = t.game.decision.player if t.game.decision else 0
    assert tap(t, lands(t, "Island", player)) == ("Blue",)


def test_as_much_and_other_mana() -> None:
    three = new(
        "Test Bloom",
        "If you tap a permanent for mana, it produces three times as much of that mana instead.",
    )
    t = Table([three])
    assert tap(t, lands(t, "Plains")) == ("White",) * 3
    black = new(
        "Test Darkness",
        "If a land is tapped for mana, it produces {B} instead of any other type and amount.",
    )
    t = Table([black])
    assert tap(t, lands(t, "Plains")) == ("Black",)
    twist = new(
        "Test Twist",
        "If tapped for mana, Plains produce {R}, and Forests produce {B} instead of any other type.",
    )
    t = Table([twist])
    assert tap(t, lands(t, "Plains")) == ("Red",)
    assert tap(t, lands(t, "Island")) == ("Blue", "Red")


def test_a_target_makes_it_no_mana_ability() -> None:
    """[CR 605.1b]: what triggers then goes on the stack."""
    name = new(
        "Test Orchard",
        "{T}: Add one mana of any color.\nWhenever you tap this land for mana, target opponent "
        "creates a 1/1 colorless Spirit creature token.",
        "Land",
        mana_cost="",
    )
    t = Table([name])
    tap(t, t.the(name).id)
    assert t.names(player=1) == ["Spirit Token"]
    tap(t, lands(t, "Forest"))
    assert t.names(player=1) == ["Spirit Token"]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "Whenever you tap a permanent for {C}, add an additional {C}.",
            "TappedForMana(what: [ControlledBy(You)], kind: Some(Colorless)), "
            "body: (effects: [AddMana([Colorless])])",
        ),
        (
            "Whenever a player taps a Mountain, Forest, or Plains for mana, that player adds one "
            "mana of any type that land produced.",
            'OneOf([Subtype("Mountain"), Subtype("Forest"), Subtype("Plains")])',
        ),
        (
            "Whenever a Forest is tapped for mana, its controller adds an additional {G} for each "
            "Elf on the battlefield.",
            "AddManaOf(who: Controller(Triggering), choices: These([Green]), "
            'count: Count(All([Subtype("Elf")])))',
        ),
    ],
)  # fmt: skip
def test_its_meaning(text: str, expected: str) -> None:
    ron: Any = PARSER.card(card(text, "Enchantment"))
    _native.read_cards(f"[{ron}]")
    assert expected in ron


@pytest.mark.parametrize(
    "text",
    [
        # No color has been chosen.
        "Whenever you tap a land for mana, add an additional one mana of the chosen color.",
        # Nothing was tapped, or not a land.
        "Whenever you gain life, add one mana of any type that land produced.",
        "Whenever you tap a creature for mana, add one mana of any type that land produced.",
        "If a land is tapped for mana, it produces one mana of a color of your choice instead of "
        "any other type.",
    ],
)
def test_what_is_refused(text: str) -> None:
    with pytest.raises(Refused):
        PARSER.card(card(text, "Enchantment"))
