"""Planeswalkers with words of their own, from Oracle text to play.

What is expected here was written from the text and the rules, not from the definitions.
"""

from collections import Counter

import pytest
from test_rules_walkers_until_next_turn import WALKER, card, meaning

import mtg_sim
from mtg_cards import Parser, Refused
from mtg_sim import Game, Permanent, Position, Side, _native
from mtg_sim import types as T

ROLLS = (
    "0: Roll a six-sided die.\n"
    "1 or 2 \u2014 [+2], then create two 1/1 green Squirrel creature tokens. They gain haste until "
    "end of turn.\n"
    "3 \u2014 [\u22121], then return a card with mana value 2 or less from your graveyard to your hand.\n"
    "4 or 5 \u2014 Test Roller deals damage equal to the number of loyalty counters on him to a "
    "creature or player, then [\u22122].\n"
    "6 \u2014 [+1], and you may activate Test Roller's loyalty ability two more times this turn."
)


def rolled(seed: int) -> tuple[str, int]:
    """What came of one activation with 5 loyalty, and how often it can be activated in all."""
    name = "Test Roller"
    if name not in mtg_sim.card_names():
        ron = Parser(["Jace", "Squirrel"]).card(card(name, ROLLS, WALKER))
        _native.add_cards(f"[{ron}]")
    walker = Permanent(name, counters={"loyalty": 5})
    sides = [
        Side([walker], graveyard=["Shock", "Craw Wurm"], library={"Wastes": 9}),
        Side(library={"Wastes": 9}),
    ]
    game = Game(
        Position(sides, active=0, step="PrecombatMain", turn=4), seed=seed, auto_forced=False
    )

    def activate() -> bool:
        d = game.decision
        assert d and isinstance(d.kind, T.ChooseOne)
        found = [i for i, o in enumerate(d.kind.options) if isinstance(o, T.Activate)]
        if not found:
            return False
        game.submit(T.Choose(found[0]))
        while (d := game.decision) and (d.reason != "Priority" or game.observe(0).stack):
            if d.reason == "Priority":
                game.submit(T.Choose(0))
                continue
            # The other player is listed last, and there is only one card.
            assert isinstance(d.kind, T.SelectObjects)
            game.submit(T.Select(d.kind.candidates[-1:]))
        return True

    assert activate()
    v = game.observe(0)
    squirrels = [c for c in v.battlefield if c.name != name]
    [comet] = [c for c in v.battlefield if c.name == name]
    me, opp = v.players
    hand = sorted(c.name for c in me.hand)
    what = (
        f"loyalty {comet.counters['loyalty']}, {len(squirrels)} made, hand {hand}, life {opp.life}"
    )
    times = 1
    while times < 9 and activate():
        times += 1
    return what, times


def test_each_result_of_a_roll() -> None:
    found = Counter(rolled(seed)[0] for seed in range(80))
    assert set(found) == {
        "loyalty 7, 2 made, hand [], life 20",
        "loyalty 4, 0 made, hand ['Shock'], life 20",
        "loyalty 3, 0 made, hand [], life 15",
        "loyalty 6, 0 made, hand [], life 20",
    }


def test_two_more_times_after_a_six() -> None:
    """[CR 606.3] Another six gives two more again."""
    seeds = [rolled(seed) for seed in range(80)]
    six = [times for what, times in seeds if what.startswith("loyalty 6")]
    assert {times for what, times in seeds if not what.startswith("loyalty 6")} == {1}
    assert six and min(six) == 3


@pytest.mark.parametrize(
    "text",
    [
        'As Test Card enters, you get an emblem with "Creatures you control fight Test Card."',
        "0: Roll a six-sided die.\n1 or 2 \u2014 [+2], then juggle.",
    ],
)
def test_refused(text: str) -> None:
    with pytest.raises(Refused):
        meaning(text)
