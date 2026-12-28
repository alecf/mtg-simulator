"""Modes, words, votes, dice, and coins, from Oracle text.

What is expected here was written from the text and the rules, not from the definitions.
"""

import functools
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

import pytest
from test_library import LANDS, LIBRARY, Table

import mtg_sim
from mtg_cards import Parser, Refused
from mtg_cards.parse import all_subtypes
from mtg_playtest.oracle import Texts
from mtg_playtest.translate import engine_name
from mtg_sim import Game, Position, Side, _native
from mtg_sim import types as T

PARSER = Parser(
    ["Aura", "Bear", "Dragon", "Elf", "Equipment", "Forest", "Goblin", "Human", "Island", "Saga", "Siege",
     "Soldier", "Spirit", "Swamp", "Warrior", "Zombie"]
)  # fmt: skip


def card(text: str, types: str = "Creature — Bear", **more: str) -> dict[str, Any]:
    c = {"name": "Test Card", "layout": "normal", "mana_cost": "{1}{G}", "type_line": types}
    if "Creature" in types:
        c |= {"power": "2", "toughness": "2"}
    return c | {"oracle_text": text} | more


def meaning(text: str, types: str = "Creature — Bear") -> str:
    ron = PARSER.card(card(text, types))
    _native.read_cards(f"[{ron}]")
    return ron


def new(name: str, text: str, types: str = "Creature — Bear", **more: str) -> str:
    """The engine gets this card, once."""
    if name not in mtg_sim.card_names():
        _native.add_cards(f"[{PARSER.card(card(text, types, name=name, **more))}]")
    return name


@functools.cache
def all_printed() -> tuple[dict[str, Any], Parser]:
    cards = Texts().cards.values()
    return {engine_name(c): c for c in cards}, Parser(all_subtypes(cards))


@functools.cache
def printed(name: str) -> None:
    """A card that the parser has only just learnt to read isn't in the library yet: the engine gets
    it as the parser reads it now."""
    if name in mtg_sim.card_names():
        return
    cards, parser = all_printed()
    if name in cards:
        _native.add_cards(f"[{parser.card(cards[name])}]")


def names_in(where: Any) -> Iterable[str]:
    if isinstance(where, str):
        yield where
    elif isinstance(where, Iterable):
        for part in where:
            yield from names_in(part)


@dataclass(frozen=True)
class Mode:
    """Which mode to choose, counted from 0."""

    index: int


class Chooser(Table):
    """A table where modes (`Mode`), words, and numbers can be among the picks, too."""

    def __init__(self, *args: Any, seed: int = 0, their_life: int = 20, **how: Any) -> None:
        for name in names_in((args, how.values())):
            printed(name)
        if not seed:
            super().__init__(*args, **how)
            return
        mine, hand, theirs = [*args, (), (), ()][:3]
        me = Side([*LANDS, *mine], hand=hand, library=LIBRARY)
        them = Side([*LANDS, *theirs], library=LIBRARY, life=their_life)
        position = Position([me, them], step="PrecombatMain", turn=5)
        self.game = Game(position, seed=seed, auto_forced=False, check_invariants=True)

    def answer(self, picks: list[Any], yes: bool, kicked: bool) -> None:
        d = self.game.decision
        assert d
        k, first = d.kind, picks[0] if picks else None
        if isinstance(k, T.ChooseOne) and any(isinstance(o, T.ChooseMode) for o in k.options):
            want = T.ChooseMode(first.index) if isinstance(first, Mode) else T.DoneChoosing()
            if isinstance(first, Mode):
                picks.pop(0)
            assert want in k.options, (want, k.options)
            self.game.submit(T.Choose(k.options.index(want)))
        elif isinstance(k, T.ChooseOne) and T.ChooseWord(str(first)) in k.options:
            self.game.submit(T.Choose(k.options.index(T.ChooseWord(str(picks.pop(0))))))
        elif isinstance(k, T.ChooseName) and isinstance(first, Mode):
            self.game.submit(T.Choose(picks.pop(0).index))  # The words of the card's own.
        elif isinstance(k, T.ChooseName) and first in k.names:
            self.game.submit(T.Choose(k.names.index(picks.pop(0))))
        elif isinstance(k, T.AskNumber) and isinstance(first, int):
            self.game.submit(T.Number(picks.pop(0)))
        else:
            super().answer(picks, yes, kicked)


def refused(text: str, types: str = "Creature — Bear") -> None:
    with pytest.raises(Refused):
        PARSER.card(card(text, types))


# ---- Modes ----


@pytest.mark.parametrize(
    ("head", "limits"),
    [
        ("Choose one —", ""),
        ("Choose two —", "min: 2, max: 2, "),
        ("Choose up to one —", "min: 0, "),
        ("Choose up to two —", "min: 0, max: 2, "),
        ("Choose one or more —", "max: 3, "),
        ("Choose any number —", "min: 0, max: 3, "),
        ("Choose three. You may choose the same mode more than once.", "min: 3, max: 3, repeat: true, "),
        ("Choose up to four. You may choose the same mode more than once.", "min: 0, max: 4, repeat: true, "),
        ("An opponent chooses one —", "by: Opponents, "),
    ],
)  # fmt: skip
def test_how_many_modes(head: str, limits: str) -> None:
    text = f"{head}\n• You gain 2 life.\n• Draw a card.\n• Scry 2."
    assert f"Spell(modes: ({limits}options: [" in meaning(text, "Sorcery")


@pytest.mark.parametrize("head", ["Choose four —", "Choose one or both —", "Choose X —"])
def test_modes_that_cannot_be_chosen_like_that(head: str) -> None:
    refused(f"{head}\n• You gain 2 life.\n• Draw a card.\n• Scry 2.", "Sorcery")


def test_modes_of_a_triggered_ability() -> None:
    name = new(
        "Test Channeler",
        "When this creature enters, choose one —\n• You gain 3 life.\n"
        "• Return another target creature to its owner's hand.",
    )
    t = Chooser(["Runeclaw Bear"], [name, name])
    t.cast(name, Mode(0))
    assert t.life() == (23, 20) and t.names() == ["Runeclaw Bear", name]
    t.cast(name, Mode(1), "Runeclaw Bear")
    assert t.life() == (23, 20) and t.names() == [name, name]


def test_modes_of_a_triggered_ability_after_an_if() -> None:
    name = new(
        "Test Warden",
        "At the beginning of your end step, if you gained life this turn, choose one —\n"
        "• You gain 1 life.\n• Draw a card.",
    )
    new("Test Potion", "You gain 3 life.", "Sorcery")
    t = Chooser([name], ["Test Potion"])
    t.cast("Test Potion")
    t.to("End", Mode(1))
    assert t.life() == (23, 20) and t.drawn() == 1
    t = Chooser([name])
    t.to("End")
    assert t.drawn() == 0


def test_modes_of_an_ability_that_says_when() -> None:
    name = new(
        "Test Amplifier",
        "{1}: Choose one. Activate only as a sorcery and only once each turn.\n"
        "• You gain 2 life.\n• This creature gets +1/+1 until end of turn.",
    )
    assert "sorcery_speed: true, per_turn: 1, body: (modes: " in meaning(
        "{1}: Choose one. Activate only as a sorcery and only once each turn.\n"
        "• You gain 2 life.\n• Scry 1."
    )
    t = Chooser([name])
    t.activate(name, Mode(1))
    assert t.size(name) == (3, 3) and t.options(T.Activate, name) == []


# ---- Types and colors ----


def test_a_type_chosen_as_it_enters() -> None:
    name = new(
        "Test Banner",
        "As this artifact enters, choose a creature type.\n"
        "Creatures you control of the chosen type get +1/+1.\n"
        "Whenever you cast a spell of the chosen type, you gain 1 life.",
        "Artifact",
    )
    t = Chooser(["Runeclaw Bear", "Llanowar Elves"], [name, "Runeclaw Bear", "Elvish Visionary"])
    t.cast(name, "Elf")
    assert t.size("Llanowar Elves") == (2, 2) and t.size("Runeclaw Bear") == (2, 2)
    t.cast("Runeclaw Bear")
    assert t.life() == (20, 20)
    t.cast("Elvish Visionary")
    assert t.life() == (21, 20) and t.size("Elvish Visionary") == (2, 2)


def test_a_color_chosen_as_it_enters() -> None:
    text = (
        "This land enters tapped. As it enters, choose a color other than blue.\n"
        "{T}: Add one mana of the chosen color."
    )
    ron = meaning(text, "Land")
    assert "These([Color(White), Color(Black), Color(Red), Color(Green)])" in ron
    assert "does: [Tapped]" in ron and 'AddManaOf(choices: Chosen("color"))' in ron
    refused(text.replace("than blue", "than teal"), "Land")


def test_a_basic_land_type_and_life() -> None:
    name = new(
        "Test Passage",
        "As this land enters, choose a basic land type. Then you may pay 2 life. If you don't, "
        "it enters tapped.\nThis land is the chosen type.",
        "Land",
        mana_cost="",
    )
    for yes in (True, False):
        t = Chooser([], [name])
        t.land(name, "Island", yes=yes)
        assert t.life() == (18 if yes else 20, 20) and t.the(name).tapped != yes
        assert "Island" in t.the(name).subtypes


def test_a_type_chosen_by_a_spell() -> None:
    name = new(
        "Test Dominance",
        "Choose a creature type. Destroy all creatures that aren't of the chosen type.",
        "Sorcery",
    )
    t = Chooser(["Runeclaw Bear"], [name], ["Llanowar Elves"])
    t.cast(name, "Bear")
    assert t.names() == ["Runeclaw Bear"] and t.names(player=1) == []


def test_mana_of_that_color() -> None:
    ron = meaning(
        "{T}: Choose a color. Add an amount of mana of that color equal to the number of "
        "creatures you control.",
        "Artifact",
    )
    assert 'AddManaOf(choices: Chosen("color"), count: Count(' in ron


@pytest.mark.parametrize(
    ("said", "means"),
    [
        ("cast creature spells", "[Cast([Type(Creature)])]"),
        ("cast an artifact spell or activate an ability", "[Cast([Type(Artifact)]), Activate([])]"),
        (
            "cast Elf spells or activate abilities of Elf sources",
            '[Cast([Subtype("Elf")]), Activate([Subtype("Elf")])]',
        ),
        ("activate abilities of land sources", "[Activate([Type(Land)])]"),
    ],
)
def test_what_mana_is_for(said: str, means: str) -> None:
    text = f"{{T}}: Add {{C}}{{C}}. Spend this mana only to {said}."
    assert f"These([Colorless]), count: N(2), only: {means})" in meaning(text)


def test_a_spell_that_cannot_be_countered_because_of_its_mana() -> None:
    text = "{T}: Add one mana of any color. Spend this mana only to cast a creature spell"
    assert "BeCountered([Among(Triggering)])" in meaning(
        f"{text}, and that spell can't be countered."
    )
    refused("{T}: Add {C}. Spend this mana only to activate abilities, and that spell can't be countered.")  # fmt: skip


@pytest.mark.parametrize(
    ("text", "types"),
    [
        # Nothing has been chosen, or not that.
        ("Creatures you control of the chosen type get +1/+1.", "Enchantment"),
        ("Destroy all creatures of the chosen type.", "Sorcery"),
        ("As this artifact enters, choose a color.\nCreatures of the chosen type get +1/+1.", "Artifact"),
        ("As this artifact enters, choose a creature type.\n{T}: Destroy target creature of that type.", "Artifact"),
        # What has the ability hasn't chosen anything.
        (
            'As this enchantment enters, choose a color.\nCreatures you control have "{T}: Add one '
            'mana of the chosen color."',
            "Enchantment",
        ),
    ],
)  # fmt: skip
def test_what_has_not_been_chosen(text: str, types: str) -> None:
    refused(text, types)


# ---- Coins and dice ----


def play(name: str, text: str, types: str, *picks: Any, seed: int, **how: Any) -> Chooser:
    """The spell or ability of a card that is new, in a game with this seed."""
    new(name, text, types)
    if types == "Sorcery":
        t = Chooser([], [name], seed=seed)
        t.cast(name, *picks, **how)
    else:
        t = Chooser([name], seed=seed)
        t.activate(name, *picks, **how)
    return t


def test_a_coin_that_is_won_or_lost() -> None:
    text = (
        "Flip a coin. If you win the flip, you gain 3 life. If you lose the flip, you lose 2 life."
    )
    lives = {play("Test Coin", text, "Sorcery", seed=s).life()[0] for s in range(1, 13)}
    assert lives == {23, 18}


def test_a_coin_that_is_not_flipped() -> None:
    text = "{1}: You may flip a coin. If you win the flip, you gain 3 life. If you lose the flip, you lose 2 life."
    assert play("Test May Coin", text, "Artifact", seed=1, yes=False).life() == (20, 20)
    lives = {play("Test May Coin", text, "Artifact", seed=s).life()[0] for s in range(1, 13)}
    assert lives == {23, 18}


def test_coins_until_one_is_lost() -> None:
    text = "Flip a coin until you lose a flip. You gain 2 life for each flip you won."
    lives = {play("Test Streak", text, "Sorcery", seed=s).life()[0] for s in range(1, 25)}
    assert 20 in lives and 22 in lives and all(n % 2 == 0 for n in lives)


def test_the_flips_that_are_lost() -> None:
    text = "Flip three coins. You gain 10 life for each flip you win. You lose 1 life for each flip you lose."
    for s in range(1, 9):
        life = play("Test Three", text, "Sorcery", seed=s).life()[0]
        assert life in (17, 28, 39, 50)


def test_a_results_table() -> None:
    text = "Roll a d20.\n1—9 | You gain 1 life.\n10—19 | You gain 2 life.\n20 | You gain 5 life."
    assert "(from: 20, to: 20, does: [GainLife(who: You, amount: N(5))])" in meaning(
        text, "Sorcery"
    )
    lives = {play("Test Table", text, "Sorcery", seed=s).life()[0] for s in range(1, 30)}
    assert {21, 22} <= lives <= {21, 22, 25}
    assert "(from: 15, does: [" in meaning(
        "Roll a d20 and add the number of cards in your hand.\n1—14 | Scry 1.\n15+ | Scry 2.",
        "Sorcery",
    )


def test_a_results_table_of_an_ability() -> None:
    ron = meaning(
        "Lucky — Whenever this creature attacks, roll a d20.\n1—9 | This creature gains reach until "
        "end of turn.\n10—20 | Draw a card.\nVigilance"
    )
    assert "Triggered(when: Attacks(what: [This]), body: (effects: [RollDice(" in ron
    assert ron.count("from: ") == 2 and "Keyword(Vigilance)" in ron


def test_the_result() -> None:
    lives = {
        play("Test Die", "{T}: Roll a six-sided die. You gain life equal to the result.", "Artifact", seed=s).life()[0]
        for s in range(1, 25)
    }  # fmt: skip
    assert lives <= set(range(21, 27)) and len(lives) > 3
    for s in range(1, 13):
        t = play(
            "Test Low", "Roll a six-sided die. If the result is 3 or less, you lose 10 life.", "Sorcery", seed=s
        )  # fmt: skip
        assert t.life()[0] in (10, 20)


def test_what_happens_when_it_was_rolled() -> None:
    ron = meaning(
        "Whenever this creature attacks, roll a d20. When you do, target player loses X life, where "
        "X is the result."
    )
    assert "Reflexive(body: (targets: [(what: [Player])]" in ron


def test_the_result_that_is_chosen() -> None:
    name = "Test Endeavor"
    text = (
        "Roll two d8 and choose one result. You gain life equal to that result. Then you lose life "
        "equal to the other result."
    )
    for s in (1, 2, 3):
        one = play(name, text, "Sorcery", Mode(0), seed=s).life()[0]
        other = play(name, text, "Sorcery", Mode(1), seed=s).life()[0]
        assert one - 20 == 20 - other


@pytest.mark.parametrize(
    "text",
    [
        "If you win the flip, draw a card.",
        "Flip a coin. If the result is 3 or less, draw a card.",
        "Flip a coin until you lose a flip. You lose 1 life for each flip you lose.",
        "Flip two coins. If you win the flip, draw a card.",
        "Draw a card.\n1—9 | Draw a card.\n10—20 | Scry 1.",
        "You gain life equal to the result.",
    ],
)
def test_chance_that_means_nothing(text: str) -> None:
    refused(text, "Sorcery")


# ---- Votes, clashes, piles, and offers ----


def test_a_vote() -> None:
    name = new(
        "Test Council",
        "Will of the council — Starting with you, each player votes for grace or doom. If grace gets "
        "more votes, you gain 5 life. If doom gets more votes or the vote is tied, you lose 5 life.",
        "Sorcery",
    )
    for mine, theirs, life in ((0, 0, 25), (0, 1, 15), (1, 1, 15)):
        t = Chooser([], [name])
        t.cast(name, Mode(mine), Mode(theirs))
        assert t.life() == (life, 20)


def test_something_for_each_vote() -> None:
    name = new(
        "Test Dilemma",
        "Starting with you, each player votes for sprout or harvest. Create a 1/1 green Elf creature "
        "token for each sprout vote. For each harvest vote, you gain 3 life.",
        "Sorcery",
    )
    t = Chooser([], [name])
    t.cast(name, Mode(0), Mode(1))
    assert t.names() == ["Elf Token"] and t.life() == (23, 20)
    refused("You gain 3 life for each harvest vote.", "Sorcery")
    refused(
        "Starting with you, each player votes for a, b, or c. If a gets more votes, draw a card.",
        "Sorcery",
    )


def test_a_clash() -> None:
    name = new("Test Clash", "Clash with an opponent. If you win, you gain 3 life.", "Sorcery")
    ron = meaning("Clash with an opponent. If you win, you gain 3 life.", "Sorcery")
    assert 'If(cond: Is(You, [Among(Slot("won"))]), then: [GainLife(' in ron
    t = Chooser([], [name])
    t.cast(name)
    assert t.life() == (20, 20)  # Only lands are in the libraries.
    refused("Draw a card. If you win, you gain 3 life.", "Sorcery")


def test_a_spell_that_comes_back() -> None:
    name = new("Test Back", "You gain 1 life. Flip a coin. If you win the flip, return Test Back to its owner's hand.", "Sorcery")  # fmt: skip
    where = set()
    for s in range(1, 13):
        t = Chooser([], [name], seed=s)
        t.cast(name)
        where.add((name in t.names("hand"), name in t.names("graveyard")))
    assert where == {(True, False), (False, True)}


def test_two_piles() -> None:
    text = (
        "Reveal the top five cards of your library. An opponent separates those cards into two piles. "
        "Put one pile into your hand and the other into your graveyard."
    )
    name = new("Test Piles", text, "Sorcery")
    t = Chooser([], [name])
    t.cast(name)
    assert len(t.cards("hand")) + len(t.cards("graveyard")) == 6 and t.drawn() == 5
    refused(text.replace("Reveal", "Look at"), "Sorcery")


def test_a_villainous_choice() -> None:
    ron = meaning(
        "Each opponent faces a villainous choice — That player loses 2 life, or you draw a card.",
        "Sorcery",
    )
    assert (
        'VillainousChoice(who: Opponents, slot: "they", options: '
        '[[LoseLife(who: Slot("they"), amount: N(2))], [Draw(who: You)]])'
    ) in ron


def test_an_offer() -> None:
    name = new(
        "Test Offer",
        "Draw a card. Then each opponent may draw a card and gain 1 life. For each opponent who does, "
        "you draw a card and you gain 2 life.",
        "Sorcery",
    )
    for yes, life, drawn in ((True, (22, 21), (2, 1)), (False, (20, 20), (1, 0))):
        t = Chooser([], [name])
        t.cast(name, yes=yes)
        assert t.life() == life and (t.drawn(0), t.drawn(1)) == drawn
    refused("Each opponent may draw a card and tap a creature. For each opponent who does, draw a card.", "Sorcery")  # fmt: skip


def test_what_all_pay_for() -> None:
    name = new(
        "Test Forces",
        "Starting with you, each player may pay any amount of mana. Each player draws X cards, where X "
        "is the total amount of mana paid this way.",
        "Sorcery",
    )
    t = Chooser([], [name])
    t.cast(name, 2, 1)
    assert (t.drawn(0), t.drawn(1)) == (3, 3)
    t = Chooser([], [name])
    t.cast(name, yes=False)
    assert (t.drawn(0), t.drawn(1)) == (0, 0)
