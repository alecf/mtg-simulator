"""Conditions about numbers, and what is left of costs (`mtg_cards.rules.conditions_counted`,
`players_gain_and_pay`), from Oracle text and in play."""

from contextlib import suppress
from typing import Any

import pytest
from test_library import LIBRARY, OPPONENT, Table
from test_rules_costs import Poor, meaning, new
from test_rules_costs_pay import play

from mtg_cards import Refused
from mtg_sim import Game, Position, Side
from mtg_sim import types as T

# ---- Conditions ----


def test_what_it_is_that_is_asked_about() -> None:
    text = (
        "Test Blade deals 1 damage to target creature. If that creature is an artifact, destroy it."
    )
    name = new("Test Blade", text, "Sorcery", mana_cost="{R}")
    for theirs, left in (("Ornithopter of Paradise", []), ("Hill Giant", ["Hill Giant"])):
        t = Table([], [name], [theirs])
        t.cast(name, theirs)
        assert t.names(player=1) == left


def test_mana_value_of_what_was_countered() -> None:
    text = "Counter target spell. If that spell's mana value was 2 or less, draw a card."
    name = new("Test Imperfection", text, "Instant", mana_cost="{B}")
    for theirs, left in (("Grizzly Bears", 1), ("Hill Giant", 0)):
        play(f"""
          me hand: {name}
          me lands: 1 Swamp
          me library: Wastes
          opp hand: {theirs}
          opp lands: 3 Forest; 1 Mountain
          to opp main
          opp cast {theirs} ...
          cast {name} -> {theirs}
          = me hand {"Wastes" if left else "none"}
          = opp graveyard {theirs}
        """)


def test_a_player_alone_lost_so_much() -> None:
    text = "If an opponent lost 3 or more life this turn, draw a card."
    name = new("Test Ascension", text, "Sorcery", mana_cost="{B}")
    for hand, drawn in (([name], 0), (["Lightning Bolt", name], 1)):
        t = Table([], hand)
        if len(hand) == 2:
            t.cast("Lightning Bolt", OPPONENT)
        t.cast(name)
        assert t.drawn() == drawn


def test_so_many_mana_values() -> None:
    """[CR 202.3] Two cards of the same mana value are one of them."""
    text = "If there are three or more mana values among cards in your graveyard, draw a card."
    name = new("Test Indulgence", text, "Sorcery", mana_cost="{B}")
    for there, drawn in (
        (["Grizzly Bears", "Bear Cub", "Hill Giant"], 0),
        (["Grizzly Bears", "Lightning Bolt", "Hill Giant"], 1),
    ):
        t = Poor(["Swamp"], [name], graveyard=there)
        t.cast(name)
        assert t.drawn() == drawn


def test_of_one_name() -> None:
    text = "{T}: Draw a card. Activate only if you control three or more lands with the same name."
    atlas = new("Test Atlas", text, "Artifact")
    for lands, can in ((["Forest"] * 3, True), (["Forest", "Forest", "Island"], False)):
        t = Poor([atlas, *lands])
        assert can == bool(t.options(T.Activate, atlas)), lands


def test_four_times_this_turn() -> None:
    text = (
        "{R}: Test Whelp gets +1/+0 until end of turn. If this ability has been activated four or "
        "more times this turn, sacrifice Test Whelp."
    )
    whelp = new("Test Whelp", text, "Creature", power="2", toughness="3")
    t = Poor([whelp, *["Mountain"] * 4])
    for n in range(3):
        t.activate(whelp)
        assert t.size(whelp) == (3 + n, 3)
    t.activate(whelp)
    assert whelp not in t.names()


def test_the_next_spell_has_convoke() -> None:
    wand = new(
        "Test Wand", "{T}: The next creature spell you cast this turn has convoke.", "Artifact"
    )
    t = Poor([wand, "Memnite", "Memnite", "Forest"], ["Bear Cub", "Runeclaw Bear"])
    assert not t.can_cast("Bear Cub")
    t.activate(wand)
    t.cast("Bear Cub")
    assert "Bear Cub" in t.names() and not t.can_cast("Runeclaw Bear")


# ---- What an opponent did ----


def test_trapped() -> None:
    text = (
        "If an opponent had three or more cards put into their graveyard from anywhere this turn, "
        "you may pay {0} rather than pay this spell's mana cost.\nDraw a card."
    )
    trap = new("Test Trap", text, "Instant", mana_cost="{5}{B}")
    mill = new("Test Mill", "Target player mills three cards.", "Sorcery", mana_cost="{U}")
    for who, can in ((OPPONENT, True), (0, False)):
        t = Poor(["Island"], [mill, trap])
        assert not t.can_cast(trap)
        if who == OPPONENT:
            t.cast(mill, OPPONENT)
            assert t.can_cast(trap) == can


# ---- What you have for a time ----


def test_you_and_yours_have_hexproof() -> None:
    text = "You and permanents you control gain hexproof until end of turn."
    m = meaning(text, "Instant")
    assert "PlayersHave" in m and "All([ControlledBy(You)])" in m


def test_untapped_in_their_untap_step() -> None:
    """[CR 502.3]"""
    text = "Untap all artifacts you control during each other player's untap step."
    assert "AlsoUntaps([Type(Artifact), ControlledBy(You)])" in meaning(text, "Artifact")


def test_flashback_for_less_only_with_flashback() -> None:
    text = (
        "Draw a card.\nFlashback {6}{G}. This spell costs {X} less to cast this way, where X is the "
        "number of creatures you control."
    )
    name = new("Test Visions", text, "Sorcery", mana_cost="{3}{G}")
    bears = ["Memnite"] * 5
    # From the hand it costs four, whatever there is.
    assert not Poor(["Forest"] * 2 + bears, [name]).can_cast(name)
    assert Poor(["Forest"] * 2 + bears, graveyard=[name]).can_cast(name)
    assert not Poor(["Forest"] * 2, graveyard=[name]).can_cast(name)


def test_cast_by_paying_something_else() -> None:
    text = (
        "Exile cards from the top of your library until you exile a nonland card. You may cast that "
        "card by paying life equal to its mana value rather than paying its mana cost."
    )
    name = new("Test Mindrender", text, "Sorcery", mana_cost="{B}")
    t = Poor(["Swamp"], [name])
    me, them = Side(["Swamp"], hand=[name], library={"Hill Giant": 20}), Side(library=LIBRARY)
    t.game = Game(Position([me, them], turn=5), auto_forced=False, check_invariants=True)
    t.cast(name, "Hill Giant")
    assert (t.names(), t.life()[0]) == (["Hill Giant"], 16)


def test_whose_noun_it_is() -> None:
    """Only the last word of several colors is followed by it, but it is said of each."""
    text = "Exile target red, white, or black creature card from your graveyard."
    assert "[Type(Creature), OneOf([Color(Red), Color(White), Color(Black)]), " in meaning(
        text, "Sorcery"
    )
    text = "Destroy target artifact or nonbasic land."
    assert "[OneOf([Type(Artifact), AllOf([Type(Land), Not(Supertype(Basic))])])]" in meaning(
        text, "Sorcery"
    )


def test_asked_as_the_turn_ends() -> None:
    text = (
        "{T}: Untap target creature. Sacrifice it at the beginning of the next end step if it has "
        "mana value 3 or less."
    )
    said = meaning(text, "Creature")
    assert (
        "when: Step(step: End, whose: Players), body: (effects: [If(cond: Compare(ManaValue("
        in said
    )


def test_the_token_that_was_made_is_attached() -> None:
    text = (
        "When ~ enters, create a 1/1 white Soldier creature token. When you do, attach it to target "
        "creature you control."
    )
    assert 'Attach(what: Slot("made"), to: Target(0))' in meaning(text, "Creature")


def test_only_with_this_mana_cost() -> None:
    text = "Search your library for an artifact card with mana cost {0} or {1}, reveal it, put it into your hand, then shuffle."  # fmt: skip
    assert 'CostIs(["{0}", "{1}"])' in meaning(text, "Sorcery")


@pytest.mark.parametrize(
    "text",
    [
        "{R}: Test No gets +1/+0 until end of turn. If this ability has been activated four or more "
        "times this turn, sacrifice Test No.\n{T}: Draw a card.",
        "Whenever an opponent draws a card, if ~ is tapped, it deals 1 damage to that creature.",
    ],
)
def test_still_refused(text: str) -> None:
    with pytest.raises(Refused):
        meaning(text.replace("Test No", "Test Card"))


class Wordy(Table):
    """A table where a word is chosen as it is among the picks."""

    def answer(self, picks: list[Any], yes: bool, kicked: bool) -> None:
        d = self.game.decision
        assert d
        if d.reason == "ChooseWord" and isinstance(d.kind, T.ChooseOne):
            self.game.submit(T.Choose(d.kind.options.index(T.ChooseWord(str(picks.pop(0))))))
        else:
            super().answer(picks, yes, kicked)


def test_protection_of_your_choice() -> None:
    """[CR 702.16b, 702.16k]"""
    you = new("Test Tiger", "You gain protection from the color of your choice until end of turn.",
              "Sorcery", mana_cost="{W}")  # fmt: skip
    for color, life in (("Red", 20), ("Blue", 17)):
        t = Wordy([], [you, "Lightning Bolt"])
        t.cast(you, color)
        if color == "Red":
            with pytest.raises(AssertionError):
                t.cast("Lightning Bolt", T.Player(0))
        else:
            t.cast("Lightning Bolt", T.Player(0))
        assert t.life()[0] == life


def test_protection_from_a_card_type() -> None:
    text = "Target creature gains protection from the card type of your choice until end of turn."
    it = new("Test Pippin", text, "Sorcery", mana_cost="{W}")
    for kind, left in (("Instant", True), ("Sorcery", False)):
        t = Wordy(["Grizzly Bears"], [it, "Lightning Bolt"])
        t.cast(it, "Grizzly Bears", kind)
        d = t.game.decision
        assert d
        with suppress(AssertionError):  # It can't be chosen.
            t.cast("Lightning Bolt", "Grizzly Bears")
        assert ("Grizzly Bears" in t.names()) == left


def test_protection_from_colored_spells() -> None:
    name = new("Test Emrakul", "Protection from spells that are one or more colors")
    red = new("Test Pinger", "{T}: Test Pinger deals 2 damage to target creature.", mana_cost="{R}")
    t = Table([name, red], ["Lightning Bolt"])
    t.activate(red, name)
    assert name not in t.names(), "it is an ability and no spell"
    t = Table([name], ["Lightning Bolt"])
    with pytest.raises(AssertionError):
        t.cast("Lightning Bolt", name)
    assert name in t.names()
