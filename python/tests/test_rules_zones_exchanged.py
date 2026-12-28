"""What was put into a graveyard this turn, everybody who chooses or pays, who has the most and the fewest,
and counters that go from several or onto several.

What is expected here was written from the text and the rules, not from the definitions.
"""

from typing import Any

import pytest
from test_library import Table
from test_rules_choices import Chooser
from test_rules_permanents_and_tokens import PARSER, card, meaning, new

from mtg_cards import Refused
from mtg_sim import types as T

WRATH = "Destroy all creatures."


# ---- Put there this turn ----


def test_only_what_died_this_turn() -> None:
    """Not what was there before, nor what was discarded; nor a creature that was somebody else's."""
    back = new("Few Reward", "Return to the battlefield all permanent cards in your graveyard that were put "
               "there from the battlefield this turn.")  # fmt: skip
    wrath, loot = new("Few Wrath", WRATH), new("Few Loot", "Discard a card.")
    t = Table(
        ["Hill Giant"],
        [back, wrath, loot, "Ornithopter"],
        ["Runeclaw Bear"],
        graveyard=["Llanowar Elves"],
    )
    t.cast(loot, "Ornithopter")
    t.cast(wrath)
    t.cast(back)
    assert (t.names(), t.names(player=1)) == (["Hill Giant"], [])
    assert {"Llanowar Elves", "Ornithopter"} <= set(t.names("graveyard"))


def test_from_anywhere_this_turn() -> None:
    back = new("Few Garna", "Return to your hand all creature cards in your graveyard that were put there from "
               "anywhere this turn.")  # fmt: skip
    loot = new("Few Loot", "Discard a card.")
    t = Table(hand=[back, loot, "Ornithopter"], graveyard=["Llanowar Elves"])
    t.cast(loot, "Ornithopter")
    t.cast(back)
    assert (t.names("hand"), t.names("graveyard")) == (
        ["Ornithopter"],
        sorted(["Llanowar Elves", back, loot]),
    )


def test_everybody_gets_theirs_back() -> None:
    name = new("Few Sunrise", "Each player returns to the battlefield all artifact, creature, enchantment, and "
               "land cards in their graveyard that were put there from the battlefield this turn.")  # fmt: skip
    wrath = new("Few Wrath", WRATH)
    t = Table(["Hill Giant"], [name, wrath], ["Runeclaw Bear"], graveyard=["Ornithopter"])
    t.cast(wrath)
    t.cast(name)
    assert (t.names(), t.names(player=1)) == (["Hill Giant"], ["Runeclaw Bear"])


def test_no_target_that_was_there_before() -> None:
    name = new("Few Grim", "Choose target creature card in a graveyard that was put there from the battlefield "
               "this turn. Put that card onto the battlefield under your control.")  # fmt: skip
    wrath = new("Few Wrath", WRATH)
    t = Table(hand=[name, wrath], theirs=["Runeclaw Bear"], graveyard=["Hill Giant"])
    assert t.options(T.Cast, name) == []
    t.cast(wrath)
    t.cast(name, "Runeclaw Bear")
    assert t.names() == ["Runeclaw Bear"]


# ---- Balance ----


BALANCE = (
    "Each player chooses a number of lands they control equal to the number of lands controlled by the player who "
    "controls the fewest, then sacrifices the rest. Players discard cards and sacrifice creatures the same way."
)


def test_balance() -> None:
    """The first player has a land more, a card more in hand, and a creature less."""
    name = new("Few Balance", BALANCE)
    t = Table(["Hill Giant", "Drifting Meadow"], [name, "Ornithopter", "Shock"], ["Runeclaw Bear", "Llanowar Elves"],
              their_hand=["Shock"])  # fmt: skip
    lands = [len([c for c in t.cards(player=p) if "Land" in str(c.types)]) for p in (0, 1)]
    assert lands[0] == lands[1] + 1
    t.cast(name)
    after = [len([c for c in t.cards(player=p) if "Land" in str(c.types)]) for p in (0, 1)]
    assert after == [lands[1], lands[1]]
    assert [len(t.cards("hand", p)) for p in (0, 1)] == [1, 1]
    assert (t.names(), len(t.names(player=1))) == (["Hill Giant"], 1)


# ---- The most and the fewest ----


def test_the_most_with_a_tie() -> None:
    name = new("Few Census", "Each player who controls the most creatures draws a card.")
    for mine, theirs, drawn in (
        (["Hill Giant"], [], (1, 0)),
        (["Hill Giant"], ["Runeclaw Bear"], (1, 1)),
    ):
        t = Table(mine, [name], theirs)
        t.cast(name)
        assert (t.drawn(0), t.drawn(1)) == drawn


def test_the_fewest() -> None:
    name = new("Few Gor", "Each player who controls the fewest creatures creates a 4/3 blue Salamander Warrior "
               "creature token.")  # fmt: skip
    t = Table(["Hill Giant"], [name])
    t.cast(name)
    assert (len(t.names()), len(t.names(player=1))) == (1, 1)


def test_the_mammoth_stays_where_it_went() -> None:
    """Whoever has the most as it resolves, whatever becomes of that later. [CR 611.2c]"""
    name = new("Few Mammoth", "{0}: The player who controls the most creatures gains control of this creature. "
               "Activate only if a player controls more creatures than each other player.",
               "Creature — Elephant")  # fmt: skip
    wrath = new("Few Plague", "Destroy all creatures with power 1 or less.")
    t = Table([name], [wrath], ["Llanowar Elves", "Ornithopter", "Llanowar Elves"])
    t.activate(name)
    assert t.the(name).controller == 1
    t.cast(wrath)
    assert (t.the(name).controller, t.names(player=1)) == (1, [name])


# ---- Paying, or else ----


def test_x_life_for_each_creature() -> None:
    name = new("Few Wave", "For each creature, its controller sacrifices it unless they pay X life.", "Sorcery",
               mana_cost="{X}")  # fmt: skip
    for yes, life, left in ((True, (18, 18), 1), (False, (20, 20), 0)):
        t = Chooser(["Hill Giant"], [name], ["Runeclaw Bear"])
        t.cast(name, 2, yes=yes)
        assert (t.life(), len(t.names()), len(t.names(player=1))) == (life, left, left)


def test_who_did_not_is_hit() -> None:
    name = new("Few Zoyowa", "Each opponent may discard a card or sacrifice a permanent of their choice. "
               "Few Zoyowa deals 3 damage to each opponent who didn't.")  # fmt: skip
    for yes, life in ((True, 20), (False, 17)):
        t = Table(hand=[name], their_hand=["Shock"])
        t.cast(name, yes=yes)
        assert t.life() == (20, life)


# ---- Counters ----


def test_onto_several() -> None:
    name = new("Few Ancient", "{0}: Move any number of +1/+1 counters from this creature onto other creatures.",
               "Creature — Elemental")  # fmt: skip
    grow = new("Few Growth", "Put three +1/+1 counters on target creature.")
    t = Chooser([name, "Hill Giant"], [grow], ["Runeclaw Bear"])
    t.cast(grow, name)
    t.activate(name, 1, 2)
    assert (t.size(name), t.size("Hill Giant"), t.size("Runeclaw Bear")) in (
        ((2, 2), (4, 4), (4, 4)),
        ((2, 2), (5, 5), (3, 3)),
    )


def test_from_several() -> None:
    name = new("Few Marauder", "When this creature enters, move any number of +1/+1 counters from other "
               "permanents you control onto this creature.", "Creature — Vampire")  # fmt: skip
    grow = new("Few Growth", "Put three +1/+1 counters on target creature.")
    t = Chooser(["Hill Giant"], [name, grow])
    t.cast(grow, "Hill Giant")
    t.cast(name, 2)
    assert (t.size(name), t.size("Hill Giant")) == ((4, 4), (4, 4))


def test_as_many_as_were_removed() -> None:
    name = new("Few Ants", "{T}, Remove any number of +1/+1 counters from this creature: Create that many 1/1 green "
               "Insect creature tokens.", "Creature — Human")  # fmt: skip
    grow = new("Few Growth", "Put three +1/+1 counters on target creature.")
    t = Chooser([name], [grow])
    t.cast(grow, name)
    t.activate(name, 2)
    assert (t.size(name), t.names().count("Insect Token")) == ((3, 3), 2)


def test_two_on_the_same_one() -> None:
    name = new("Few Dweller", "Return up to two target creature cards from your graveyard to the battlefield. Put a "
               "deathtouch counter on either of them. Then put a menace counter on either of them.")  # fmt: skip
    t = Table(hand=[name], graveyard=["Hill Giant", "Runeclaw Bear"])
    t.cast(name, "Hill Giant", "Runeclaw Bear", "Hill Giant", "Hill Giant")
    assert ({"Deathtouch", "Menace"} <= t.keywords("Hill Giant"), t.keywords("Runeclaw Bear")) == (
        True,
        set(),
    )
    t = Table(hand=[name], graveyard=["Hill Giant"])
    t.cast(name)
    assert t.names() == []


# ---- Others ----


def test_all_the_others_copy() -> None:
    name = new("Few Mind", "Whenever a player casts an instant or sorcery spell, each other player copies that "
               "spell. Each of those players may choose new targets for their copy.", "Enchantment")  # fmt: skip
    gain = new("Few Gain", "You gain 4 life.")
    t = Table([name], [gain])
    t.cast(gain)
    assert t.life() == (24, 24)


def test_dies_this_turn_or_not() -> None:
    name = new("Few Tek", "{T}: Choose another target artifact creature you control. When that creature dies this "
               "turn, return it to the battlefield tapped under your control.", "Artifact Creature — Robot")  # fmt: skip
    kill = new("Few Murder", "Destroy target creature.")
    t = Table([name, "Ornithopter"], [kill])
    t.activate(name, "Ornithopter")
    t.cast(kill, "Ornithopter")
    assert (sorted(t.names()), t.the("Ornithopter").tapped) == (sorted([name, "Ornithopter"]), True)
    t = Table([name, "Ornithopter"], [kill])
    t.cast(kill, "Ornithopter")
    assert t.names() == [name]


class Gatherer(Table):
    """Who gives what has these names, when there have to be enough together."""

    def answer(self, picks: list[Any], yes: bool, kicked: bool) -> None:
        d = self.game.decision
        if d and isinstance(d.kind, T.GatherObjects):
            given = {c.id for c in self.cards() if c.name in ("Hill Giant", "Runeclaw Bear")}
            self.game.submit(T.Select(tuple(c for c in d.kind.candidates if c in given)))
        else:
            super().answer(picks, yes, kicked)


def test_unless_as_strong() -> None:
    name = new("Few Nought", "When this creature enters, sacrifice it unless you sacrifice any number of creatures "
               "with total power 4 or greater.", "Artifact Creature — Construct", power="3")  # fmt: skip
    t: Table = Gatherer(["Hill Giant", "Runeclaw Bear"], [name])
    t.cast(name)
    assert t.names() == [name]
    t = Table(["Hill Giant", "Runeclaw Bear"], [name])
    t.cast(name, yes=False)
    assert t.names() == ["Hill Giant", "Runeclaw Bear"]


def test_zones_that_are_exchanged() -> None:
    name = new("Few Harness", "Exchange your hand and graveyard.")
    t = Table(hand=[name, "Shock"], graveyard=["Hill Giant", "Ornithopter"])
    t.cast(name)
    assert (t.names("hand"), t.names("graveyard")) == (
        ["Hill Giant", "Ornithopter"],
        sorted(["Shock", name]),
    )


def test_as_many_as_were_looked_at() -> None:
    name = new("Few Wise", "Whenever you scry, this creature gets +1/+1 until end of turn for each card looked at "
               "while scrying this way.", "Creature — Elf")  # fmt: skip
    scry = new("Few Glimpse", "Scry 3.")
    t = Table([name], [scry])
    t.cast(scry)
    assert t.size(name) == (5, 5)


def test_everybody_draws_one_less() -> None:
    name = new("Few Deal", "Each player discards all the cards in their hand, then draws that many cards minus "
               "one.")  # fmt: skip
    t = Table(hand=[name, "Shock", "Hill Giant", "Ornithopter"], their_hand=["Shock"])
    t.cast(name)
    assert ([t.drawn(0), t.drawn(1)], [len(t.cards("hand", p)) for p in (0, 1)]) == ([2, 0], [2, 0])
    assert t.names("graveyard", 1) == ["Shock"]


def test_hit_and_tapped() -> None:
    name = new("Few Maw", "When this creature enters, it deals 1 damage to each creature with flying your opponents "
               "control. Tap those creatures.", "Creature — Dragon")  # fmt: skip
    t = Table(["Ornithopter"], [name], ["Ornithopter", "Hill Giant"])
    t.cast(name)
    [mine] = [c for c in t.cards() if c.name == "Ornithopter"]
    [theirs] = [c for c in t.cards(player=1) if c.name == "Ornithopter"]
    assert (mine.tapped, theirs.tapped, t.the("Hill Giant").tapped) == (False, True, False)


# ---- What has to be refused ----


@pytest.mark.parametrize(
    "text, types",
    [
        # Two that are tied for it both have the most.
        ("The player who controls the most creatures gains control of this creature.", "Creature — Bear"),
        # Which ones?
        ("Put a flying counter on either of them. Then put a menace counter on either of them.", "Sorcery"),
        # "That player" is nobody who has been mentioned.
        ("When this creature enters, that player sacrifices a permanent of their choice.", "Creature — Bear"),
    ],
)  # fmt: skip
def test_not_clear_enough(text: str, types: str) -> None:
    with pytest.raises(Refused):
        PARSER.card(card(text, types))


def test_colors_and_size_together() -> None:
    said = meaning("Discard a card: This creature gets +1/+1 and becomes the color of your choice until end of "
                   "turn.", "Creature — Dog")  # fmt: skip
    assert "ChosenColor" in said
    assert "Boost(power: N(1), toughness: N(1))" in said
