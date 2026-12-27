"""Until your next turn, loyalty abilities at other times and of other planeswalkers, and what is
possible although it isn't the time for it: from Oracle text to play.

What is expected here was written from the text and the rules, not from the definitions.
"""

from typing import Any

import pytest

import mtg_sim
from mtg_cards import Parser, Refused
from mtg_playtest import script
from mtg_sim import Game, Permanent, Position, Side, _native
from mtg_sim import types as T

PARSER = Parser(["Human", "Jace", "Nightmare"])
WALKER = "Legendary Planeswalker — Jace"


def card(name: str, text: str, types: str) -> dict[str, Any]:
    c = {"name": name, "layout": "normal", "mana_cost": "{1}{G}", "type_line": types}
    if "Creature" in types:
        c |= {"power": "2", "toughness": "2"}
    if "Planeswalker" in types:
        c["loyalty"] = "4"
    return c | {"oracle_text": text}


def meaning(text: str, types: str = WALKER) -> str:
    ron = PARSER.card(card("Test Card", text, types))
    _native.read_cards(f"[{ron}]")
    return ron


def play(cards: dict[str, tuple[str, str]], lines: str) -> None:
    """A test like those of single cards, with cards of its own: their types and texts."""
    for name, (types, text) in cards.items():
        if name not in mtg_sim.card_names():
            _native.add_cards(f"[{PARSER.card(card(name, text, types))}]")
    (test,) = script.tests_in(f"- a test\n{lines}")
    assert script.run(test) is None


# ---- Until your next turn ----

WEAKENING = {
    "Test Weakener": (
        WALKER,
        "+1: Until your next turn, whenever a creature attacks you or a planeswalker you control, "
        "it gets -1/-0 until end of turn.",
    )
}


def test_attackers_until_the_next_turn() -> None:
    play(
        WEAKENING,
        """
        me: Test Weakener (loyalty 4); Hill Giant
        opp: Craw Wurm; Runeclaw Bear
        activate Test Weakener
        attack Hill Giant
        = opp life 17
        to opp main
        opp attack Craw Wurm; Runeclaw Bear at Test Weakener
        = me life 15
        = Test Weakener loyalty 4
        to my main
        to opp main
        opp attack Craw Wurm
        = me life 9
        """,
    )


def test_what_damages_it() -> None:
    cards = {
        "Test Petrifier": (
            WALKER,
            "+1: Until your next turn, whenever a creature deals combat damage to Test Petrifier, "
            "destroy that creature.",
        )
    }
    play(
        cards,
        """
        me: Test Petrifier (loyalty 6)
        opp: Hill Giant; Runeclaw Bear
        activate Test Petrifier
        to opp main
        opp attack Hill Giant at Test Petrifier; Runeclaw Bear
        = Test Petrifier loyalty 4
        = opp graveyard Hill Giant
        = opp board Runeclaw Bear
        """,
    )


def test_every_time_until_then() -> None:
    cards = {
        "Test Stillness": (
            "Sorcery",
            "Until your next turn, whenever a creature becomes tapped, destroy it.",
        )
    }
    play(
        cards,
        """
        me hand: Test Stillness
        me: Hill Giant
        opp: Runeclaw Bear; Craw Wurm
        cast Test Stillness
        attack Hill Giant
        = me board none
        to opp main
        opp attack Runeclaw Bear
        = opp graveyard Runeclaw Bear
        to my main
        to opp main
        opp attack Craw Wurm
        = opp board Craw Wurm
        """,
    )


# ---- Loyalty abilities ----


def test_loyalty_at_any_time() -> None:
    text = (
        "You may activate loyalty abilities of Test Master on any player's turn any time you could "
        "cast an instant.\n+1: You gain 1 life."
    )
    play(
        {"Test Master": (WALKER, text), "Test Other": (WALKER, "+1: You gain 5 life.")},
        """
        me: Test Master (loyalty 4); Test Other (loyalty 4)
        activate Test Master
        = me cant activate Test Master
        to opp main
        = me cant activate Test Other
        me activate Test Master
        = me life 22
        = Test Master loyalty 6
        = me cant activate Test Master
        """,
    )


def test_as_an_instant_only_as_it_enters() -> None:
    text = (
        "Flash\nAs long as Test Empress entered this turn, you may activate Test Empress's loyalty "
        "abilities any time you could cast an instant.\n+1: You gain 1 life."
    )
    play(
        {"Test Empress": (WALKER, text)},
        """
        me hand: Test Empress
        to opp upkeep
        me cast Test Empress
        me activate Test Empress
        = me life 21
        to my main
        to opp main
        = me cant activate Test Empress
        """,
    )


def test_loyalty_abilities_of_others() -> None:
    cards = {
        "Test Dragon": (
            WALKER,
            "Test Dragon has all loyalty abilities of all other planeswalkers on the battlefield.\n"
            "+1: You gain 1 life.",
        ),
        "Test Lender": (WALKER, "+3: You gain 7 life."),
        "Test Sage": (
            WALKER,
            "Each other planeswalker you control has the loyalty abilities of Test Sage.\n"
            "+2: You gain 2 life.",
        ),
    }
    play(
        cards,
        """
        me: Test Dragon (loyalty 4)
        opp: Test Lender (loyalty 4)
        activate Test Dragon #2
        = me life 27
        = Test Dragon loyalty 7
        = Test Lender loyalty 4
        """,
    )
    play(
        cards,
        """
        me: Test Sage (loyalty 4); Test Lender (loyalty 4)
        activate Test Lender #2
        = me life 22
        = Test Lender loyalty 6
        = me cant activate Test Sage #2
        """,
    )


def test_counters_removed() -> None:
    cards = {
        "Test Burner": (
            WALKER,
            "Whenever one or more loyalty counters are removed from Test Burner, Test Burner deals "
            "that much damage to target opponent or planeswalker.\n+1: You gain 1 life.\n"
            "−3: Draw a card.",
        )
    }
    play(
        cards,
        """
        me: Test Burner (loyalty 6)
        opp: Hill Giant
        activate Test Burner #2 -> opp
        = opp life 17
        to opp main
        opp attack Hill Giant at Test Burner -> opp
        = opp life 14
        """,
    )
    play(
        cards,
        """
        me: Test Burner (loyalty 6)
        activate Test Burner #1
        = opp life 20
        """,
    )


# ---- Other times ----


def test_abilities_as_though_with_haste() -> None:
    cards = {
        "Test Brawler": (
            WALKER,
            "You may activate abilities of creatures you control as though those creatures had "
            "haste.",
        )
    }
    play(
        cards,
        """
        me: Test Brawler (loyalty 4); Prodigal Pyromancer (sick); Hill Giant (sick)
        = me can activate Prodigal Pyromancer
        = me cant attack Hill Giant
        """,
    )
    play(
        cards,
        """
        me: Prodigal Pyromancer (sick)
        opp: Test Brawler (loyalty 4)
        = me cant activate Prodigal Pyromancer
        """,
    )


def test_untapped_in_other_steps() -> None:
    cards = {
        "Test Muse": (
            "Enchantment",
            "Untap all creatures you control during each other player's untap step.",
        )
    }
    play(
        cards,
        """
        me: Test Muse; Hill Giant (tapped); Mind Stone (tapped)
        opp: Craw Wurm (tapped)
        to opp upkeep
        = Hill Giant untapped
        = Mind Stone tapped
        = Craw Wurm untapped
        """,
    )


def test_not_in_the_first_turns() -> None:
    """What a test shows first is the third turn of `me`."""
    text = "You can't cast this spell during your first, second, or third turns of the game."
    play(
        {"Test Latecomer": ("Creature — Human", text.replace("this spell", "Test Latecomer"))},
        """
        me hand: Test Latecomer
        = me cant cast Test Latecomer
        to my main
        = me can cast Test Latecomer
        """,
    )


def test_opponents_cause_nothing() -> None:
    cards = {
        "Test Archive": (
            WALKER,
            "Spells and abilities your opponents control can't cause you to discard cards or "
            "sacrifice permanents.",
        )
    }
    play(
        cards,
        """
        me: Test Archive (loyalty 4); Hill Giant
        me hand: Shock; Opt
        opp hand: Mind Rot; Diabolic Edict
        to opp main
        opp cast Mind Rot -> me
        = me hand Shock; Opt
        opp cast Diabolic Edict -> me
        = me board Test Archive; Hill Giant
        """,
    )
    play(
        cards,
        """
        me: Test Archive (loyalty 4)
        me hand: Mind Rot; Shock; Opt
        cast Mind Rot -> me
        = me graveyard Mind Rot; Shock; Opt
        """,
    )


def test_one_of_the_cards_it_exiled() -> None:
    """[CR 607.2a] Only a card that it exiled itself, and with exactly that mana value."""
    cards = {
        "Test Dreamer": (
            WALKER,
            "+2: Exile the top three cards of target opponent's library.\n"
            "\u2212X: Put a creature card with mana value X exiled with Test Dreamer onto the "
            "battlefield under your control. That creature is a Nightmare in addition to its "
            "other types.",
        )
    }
    setup = """
        me: Test Dreamer (loyalty 4)
        opp library: Hill Giant; Craw Wurm; Shock
        opp exile: Serra Angel
        activate Test Dreamer #1 -> opp
        to my main
    """
    play(
        cards,
        f"""{setup}
        activate Test Dreamer #2 -> 4
        = Test Dreamer loyalty 2
        = opp exile Serra Angel; Craw Wurm; Shock
        = me board Test Dreamer; Hill Giant
        = Hill Giant is Nightmare
        = Hill Giant is Giant
        """,
    )
    play(
        cards,
        f"""{setup}
        activate Test Dreamer #2 -> 5
        = Test Dreamer loyalty 1
        = me board Test Dreamer
        """,
    )


# ---- Left and right ----


def with_three(name: str, loyalty: int, nth: int, way: int, creatures: list[str]) -> Game:
    """The first of three players activates this ability of theirs, and chooses 0, left, or 1."""
    walker = Permanent(name, counters={"loyalty": loyalty})
    boards: list[list[Permanent | str]] = [[walker, creatures[0]], [creatures[1]], [creatures[2]]]
    sides = [Side(board, library={"Wastes": 9}) for board in boards]
    game = Game(Position(sides, active=0, step="PrecombatMain", turn=4), auto_forced=False)
    d = game.decision
    assert d and isinstance(d.kind, T.ChooseOne)
    found = [i for i, o in enumerate(d.kind.options) if isinstance(o, T.Activate)]
    game.submit(T.Choose(found[nth]))
    chosen = False
    while (d := game.decision) and (d.reason != "Priority" or game.observe(0).stack):
        game.submit(T.Choose(0 if d.reason == "Priority" else way))
        chosen |= d.reason == "ChooseWord"
    assert chosen
    return game


@pytest.mark.parametrize(("way", "whose"), [(0, [2, 0, 1]), (1, [1, 2, 0])])
def test_control_goes_round(way: int, whose: list[int]) -> None:
    """The player to the left is the next in turn order. [CR 101.4, 103.1]"""
    creatures = ["Hill Giant", "Craw Wurm", "Serra Angel"]
    game = with_three("Aminatou, the Fateshifter", 7, 2, way, creatures)
    seen = {c.name: c.controller for c in game.observe(0).battlefield}
    assert [seen[c] for c in creatures] == whose


@pytest.mark.parametrize("way", [0, 1])
def test_attacks_in_one_direction(way: int) -> None:
    creatures = ["Hill Giant", "Craw Wurm", "Serra Angel"]
    game = with_three("Teyo, Geometric Tactician", 5, 1, way, creatures)
    for player in (0, 1):
        while (d := game.decision) and d.reason != "Attackers":
            game.submit(T.Choose(0))
        assert d and d.player == player and isinstance(d.kind, T.DeclareAttackers)
        of = {c.id: c.controller for c in game.observe(0).battlefield}
        whom = {e.number if isinstance(e, T.Player) else of[e] for _, e in d.kind.pairs}
        assert whom == {(player + (1, 2)[way]) % 3}
        game.submit(T.Attack({}))


# ---- What stays refused ----


@pytest.mark.parametrize(
    "text",
    [
        "Spells and abilities your opponents control can't cause you to lose life.",
        "+1: Until your next turn, whenever a creature attacks, it juggles.",
        # What was targeted before the trigger event is another thing than what it is about.
        "+1: Target creature gets +1/+1 until end of turn. Until your next turn, whenever it "
        "attacks, you gain 1 life.",
    ],
)
def test_refused(text: str) -> None:
    with pytest.raises(Refused):
        meaning(text)
