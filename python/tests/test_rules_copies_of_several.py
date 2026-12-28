"""Copies of each, tokens as large as something, conditions that compare two numbers, tokens that come
with others, and other sentences that a few cards have.

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from test_library import OPPONENT, Table
from test_rules_permanents_and_tokens import PARSER, card, meaning, new

from mtg_cards import Refused
from mtg_sim import types as T

ME = T.Player(0)

# ---- Copies of each ----


def test_a_copy_of_each() -> None:
    name = new("Test Mirrors", "For each creature you control, create a token that's a copy of it.")
    t = Table(["Hill Giant", "Runeclaw Bear"], [name], ["Ornithopter"])
    t.cast(name)
    assert sorted(t.names()) == ["Hill Giant"] * 2 + ["Runeclaw Bear"] * 2
    t = Table(hand=[name], theirs=["Ornithopter"])
    t.cast(name)
    assert t.names() == []


def test_the_copies_are_sacrificed_later() -> None:
    name = new("Test Mirage", "For each creature you control, create a token that's a copy of it. At the "
               "beginning of the next end step, sacrifice those tokens.")  # fmt: skip
    t = Table(["Hill Giant"], [name])
    t.cast(name)
    assert t.names() == ["Hill Giant"] * 2
    t.to("End")
    t.settle()
    assert t.names() == ["Hill Giant"]


# ---- As large as that ----


def test_a_token_as_large_as_a_number() -> None:
    """Counted before there is the token. [CR 608.2h]"""
    name = new("Test Growth", "Create a green Ooze creature token with base power and toughness each equal to "
               "the number of creatures you control.")  # fmt: skip
    t = Table(["Hill Giant", "Runeclaw Bear", "Ornithopter"], [name])
    t.cast(name)
    assert t.size("Ooze Token") == (3, 3)
    t = Table(hand=[name])
    t.cast(name)
    assert t.names() == []  # 0/0. [CR 704.5f]


# ---- Several that you choose ----


def test_exiled_until_this_leaves() -> None:
    name = new("Test Keeper", "When this creature enters, exile any number of other creatures you control "
               "until this creature leaves the battlefield.", "Creature — Human")  # fmt: skip
    kill = new("Test Murder", "Destroy target creature.")
    t = Table(["Hill Giant", "Runeclaw Bear"], [name, kill])
    t.cast(name, "Hill Giant")
    assert sorted(t.names()) == ["Runeclaw Bear", name]
    t.cast(kill, name)
    assert sorted(t.names()) == ["Hill Giant", "Runeclaw Bear"]


def test_sweep() -> None:
    name = new("Test Sweep", "Sweep — Return any number of creatures you control to their owner's hand. "
               "Target creature gets +1/+1 until end of turn for each creature returned this way.")  # fmt: skip
    for back in (2, 0):
        t = Table(["Ornithopter", "Runeclaw Bear"], [name], ["Hill Giant"])
        t.cast(name, "Hill Giant", *["Ornithopter", "Runeclaw Bear"][:back])
        assert t.size("Hill Giant") == (3 + back, 3 + back)
        assert len(t.names("hand")) == back


def test_as_much_as_the_card_that_was_exiled() -> None:
    """Not as much as its own mana value."""
    text = ("At the beginning of combat on your turn, exile the top card of your library. This creature gets "
            "+X/+0 until end of turn, where X is that card's mana value.")  # fmt: skip
    said = meaning(text, "Creature — Goblin")
    assert 'Note(what: Slot("it"), slot: "it before")' in said
    assert 'Boost(power: ManaValue(Slot("it before")))' in said


# ---- If it is like that ----


def test_only_if_the_target_is_small() -> None:
    """Anything can be the target, but not everything dies. [CR 608.2c]"""
    name = new("Test Demise", "Destroy target creature if its power is less than or equal to the number of "
               "creatures you control.")  # fmt: skip
    for what, left in (("Runeclaw Bear", []), ("Hill Giant", ["Hill Giant"])):
        t = Table(["Ornithopter", "Ornithopter"], [name], [what])
        t.cast(name, what)
        assert t.names(player=1) == left


def test_what_it_was_is_known_after_it_left() -> None:
    """[CR 608.2h]"""
    name = new(
        "Test Fracture",
        "Destroy target creature. If that creature was green or white, draw a card.",
    )
    size = new(
        "Test Ashes", "Exile target creature. If it had power 3 or greater, you gain 3 life."
    )
    for what, cards in (("Runeclaw Bear", 1), ("Hill Giant", 0)):
        t = Table(hand=[name], theirs=[what])
        t.cast(name, what)
        assert (t.drawn(), t.names(player=1)) == (cards, [])
    for what, life in (("Runeclaw Bear", 20), ("Hill Giant", 23)):
        t = Table(hand=[size], theirs=[what])
        t.cast(size, what)
        assert t.life()[0] == life


def test_that_land_is_the_one_that_entered() -> None:
    name = new("Test Koth", "Whenever a land you control enters, put a +1/+1 counter on this creature. If that "
               "land is a Mountain, you gain 2 life.", "Creature — Goblin", power="1", toughness="1")  # fmt: skip
    for land, life in (("Mountain", 22), ("Forest", 20)):
        t = Table([name], [land])
        t.land(land)
        t.settle()
        assert (t.size(name), t.life()[0]) == ((2, 2), life)


def test_whose_power_is_greater() -> None:
    """Compared after the first counter."""
    name = new("Test Lord", "Whenever another creature you control enters, put a +1/+1 counter on this creature. "
               "Then if that creature's power is greater than this creature's power, put another +1/+1 counter "
               "on this creature.", "Creature — Giant", power="1", toughness="1")  # fmt: skip
    for what, size in (("Hill Giant", 3), ("Runeclaw Bear", 2)):
        t = Table([name], [what])
        t.cast(what)
        assert t.size(name) == (size, size)


def test_life_beside_what_it_was_at_first() -> None:
    name = new("Test Elixir", "Draw a card if your life total is greater than your starting life total. "
               "Otherwise, you gain 2 life.")  # fmt: skip
    gain = new("Test Gain", "You gain 1 life.")
    t = Table(hand=[name])
    t.cast(name)
    assert (t.life()[0], t.drawn()) == (22, 0)
    t = Table(hand=[gain, name])
    t.cast(gain)
    t.cast(name)
    assert (t.life()[0], t.drawn()) == (21, 1)


def test_up_to_that_many_targets() -> None:
    feast = new("Test Feast", "Whenever you gain life, choose up to that many target creatures you control. "
                "Put a +1/+1 counter on each of them.", "Enchantment")  # fmt: skip
    gain = new("Test Two Life", "You gain 2 life.")
    t = Table([feast, "Hill Giant", "Runeclaw Bear", "Ornithopter"], [gain])
    t.cast(gain, "Hill Giant", "Runeclaw Bear")
    assert (t.size("Hill Giant"), t.size("Runeclaw Bear")) == ((4, 4), (3, 3))
    assert t.size("Ornithopter") == (0, 2)
    said = meaning("Whenever you gain life, choose up to that many target creatures you control. Put a "
                   "+1/+1 counter on each of them.", "Enchantment")  # fmt: skip
    assert "min: N(0), max: TriggeringAmount" in said


# ---- One target, two sentences ----


def test_one_target_is_one() -> None:
    said = meaning(
        "Target creature gains haste until end of turn and can't be blocked this turn.", "Sorcery"
    )
    assert said.count("what: [Type(Creature)]") == 1
    assert "Target(1)" not in said


def test_they_fight_after_a_counter() -> None:
    """[CR 701.14a]"""
    name = new("Test Clash", "Choose target creature you control and target creature you don't control. Put a "
               "+1/+1 counter on the creature you control. Then those creatures fight each other.")  # fmt: skip
    t = Table(["Hill Giant"], [name], ["Hill Giant"])
    t.cast(name)
    assert (t.names(), t.names(player=1)) == (["Hill Giant"], [])


def test_you_put_it_there() -> None:
    name = new("Test Drain", "At the beginning of each opponent's upkeep, they lose 1 life and you put a -1/-1 "
               "counter on up to one target creature they control.", "Enchantment")  # fmt: skip
    t = Table([name], theirs=["Hill Giant"])
    t.to("Upkeep", "Hill Giant")
    assert (t.life(), t.size("Hill Giant")) == ((20, 19), (2, 2))


# ---- What was just made ----


def test_the_token_is_attached_and_not_this() -> None:
    name = new("Test Smith", 'When this creature enters, create a colorless Equipment artifact token named Axe '
               'with "Equipped creature gets +1/+0" and equip {2}. When you do, attach it to target creature '
               'you control.', "Creature — Dwarf")  # fmt: skip
    t = Table(["Hill Giant"], [name])
    t.cast(name, "Hill Giant")
    assert t.size("Hill Giant") == (4, 3)


# ---- Tokens that come with others ----


def test_a_food_with_other_tokens() -> None:
    """Only one, however many there are; and none if no tokens are made. [CR 701.7b]"""
    took = new("Test Took", "If one or more tokens would be created under your control, those tokens plus an "
               "additional Food token are created instead.", "Enchantment")  # fmt: skip
    make = new("Test Two", "Create two 1/1 red Goblin creature tokens.")
    t = Table([took], [make])
    t.cast(make)
    assert sorted(t.names()) == sorted([took, "Food Token", "Goblin Token", "Goblin Token"])


def test_twice_as_many_tokens() -> None:
    twice = new("Test Lights", "If one or more tokens would be created under your control, twice that many of "
                "those tokens are created instead.", "Enchantment")  # fmt: skip
    make = new("Test Two", "Create two 1/1 red Goblin creature tokens.")
    t = Table([twice], [make])
    t.cast(make)
    assert t.names().count("Goblin Token") == 4
    t = Table(
        [twice], [new("Test Theirs", "Target opponent creates a 1/1 red Goblin creature token.")]
    )
    t.cast("Test Theirs", OPPONENT)
    assert t.names(player=1) == ["Goblin Token"]


# ---- Until then, whenever ----


def test_until_your_next_turn_whenever() -> None:
    """[CR 603.7b]"""
    name = new("Test Watch", "Until your next turn, whenever a creature dies, you gain 1 life.")
    kill = new("Test Murder", "Destroy target creature.")
    t = Table(hand=[name, kill, kill], theirs=["Hill Giant", "Runeclaw Bear"])
    t.cast(name)
    t.cast(kill, "Hill Giant")
    t.cast(kill, "Runeclaw Bear")
    assert t.life()[0] == 22
    t = Table(hand=[name, kill], theirs=["Hill Giant"])
    t.cast(name)
    t.to("Upkeep")  # Theirs.
    t.to("End")
    t.to("Upkeep")  # Yours again.
    t.to("PrecombatMain")
    t.cast(kill, "Hill Giant")
    assert t.life()[0] == 20


def test_asked_at_the_end_step() -> None:
    """Not when the delayed ability is made."""
    said = meaning("Untap target creature. Sacrifice it at the beginning of the next end step if it has mana "
                   "value 3 or less.", "Sorcery")  # fmt: skip
    assert 'Note(what: Target(0), slot: "it"), Delayed(' in said
    assert '(effects: [If(cond: Compare(ManaValue(Slot("it")), Le, N(3))' in said


# ---- What has to be refused ----


@pytest.mark.parametrize(
    "text, types",
    [
        # The one that died, or this one?
        ("Whenever another creature dies, put a +1/+1 counter on this creature. If it was a Goblin, draw a "
         "card.", "Creature — Goblin"),
        # Whose power?
        ("Destroy target creature and target land if its mana value is 3 or less.", "Sorcery"),
        # "That creature" is none of several.
        ("Whenever one or more creatures enter, put a +1/+1 counter on this creature. If that creature is a "
         "Goblin, draw a card.", "Creature — Goblin"),
        # As many as what?
        ("Choose up to that many target creatures. Put a +1/+1 counter on each of them.", "Sorcery"),
    ],
)  # fmt: skip
def test_not_clear_enough(text: str, types: str) -> None:
    with pytest.raises(Refused):
        PARSER.card(card(text, types))
