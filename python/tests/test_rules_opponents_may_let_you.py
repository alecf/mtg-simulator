"""What opponents may let you do, halves, who is ahead of all others, what is returned later or marked with
counters, and what is attached or copied, as cards that are played a lot say it.

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from test_library import OPPONENT, Table
from test_rules_choices import Chooser, Mode
from test_rules_countering import announce
from test_rules_permanents_and_tokens import PARSER, card, new

from mtg_cards import Refused

MURDER = "Destroy target creature."


# ---- What they may let you do ----


def test_they_let_you_or_pay_for_it() -> None:
    name = new("Pop Hulk", "Target opponent may have you draw three cards. If the player doesn't, you mill three "
               "cards, then Pop Hulk deals damage to that player equal to the total mana value of those cards.")  # fmt: skip
    t = Table(hand=[name])
    t.cast(name, OPPONENT, yes=True)
    assert (t.drawn(), len(t.names("graveyard")), t.life()) == (3, 1, (20, 20))
    t = Table(hand=[name], library={"Runeclaw Bear": 30})
    t.cast(name, OPPONENT, yes=False)
    assert (t.names("graveyard"), t.life()) == ([name, *["Runeclaw Bear"] * 3], (20, 14))


def test_tapped_or_a_token() -> None:
    name = new("Pop Conqueror", "Whenever a creature an opponent controls enters untapped, they may tap that permanent. "
               "If they don't, you create a 1/1 white Vampire creature token with lifelink.", "Creature — Vampire")  # fmt: skip
    give = new("Pop Gift", "Target opponent creates a 1/1 green Insect creature token.")
    for yes, mine, tapped in ((True, 1, True), (False, 2, False)):
        t = Table([name], [give])
        t.cast(give, OPPONENT, yes=yes)
        assert (len(t.names()), t.cards(player=1)[-1].tapped) == (mine, tapped)


# ---- Halves ----


def test_in_half() -> None:
    """A 3/3 becomes two 2/2s of whoever controlled it, also if you did it."""
    name = new("Pop Saw", "Destroy target creature. If that creature dies this way, its controller creates two tokens "
               "that are copies of that creature, except their power is half that creature's power and their toughness "
               "is half that creature's toughness. Round up each time.")  # fmt: skip
    t = Table(hand=[name], theirs=["Hill Giant"])
    t.cast(name, "Hill Giant")
    assert t.names(player=1) == ["Hill Giant", "Hill Giant"]
    assert [(c.power, c.toughness) for c in t.cards(player=1) if c.name == "Hill Giant"] == [
        (2, 2),
        (2, 2),
    ]
    shield = new("Pop Shield", "Target creature gains indestructible until end of turn.")
    t = Table(hand=[name, shield], theirs=["Hill Giant"])
    t.cast(shield, "Hill Giant")
    t.cast(name, "Hill Giant")
    assert (t.names(player=1), t.size("Hill Giant")) == (["Hill Giant"], (3, 3))


def test_half_of_everything() -> None:
    name = new("Pop Abyss", "Target player draws cards equal to half the number of cards in their library and loses "
               "half their life. Round up each time.")  # fmt: skip
    t = Table(hand=[name])
    before = t.game.observe(0).players[1].library_size
    t.cast(name, OPPONENT)
    assert (t.drawn(1), t.life()) == ((before + 1) // 2, (20, 10))


# ---- One each ----


def test_a_beast_for_each() -> None:
    name = new("Pop Predation", "For each creature your opponents control, create a 4/4 green Phyrexian Beast creature "
               "token. Each of those tokens fights a different one of those creatures.")  # fmt: skip
    t = Table(["Runeclaw Bear"], [name], ["Hill Giant", "Runeclaw Bear"])
    t.cast(name)
    beasts = [c.damage for c in t.cards() if "Beast" in c.name]
    assert (sorted(beasts), t.names(player=1)) == ([2, 3], [])
    t = Table(["Runeclaw Bear"], [name])
    t.cast(name)
    assert t.names() == ["Runeclaw Bear"]


# ---- Copies and what is copied ----


def test_copied_and_returned() -> None:
    name = new("Pop Reversal", "Copy target instant or sorcery spell, then return it to its owner's hand. You may choose "
               "new targets for the copy.", "Instant")  # fmt: skip
    gain = new("Pop Gain", "You gain 4 life.", "Instant")
    t = Table(hand=[name, gain])
    announce(t, gain)
    t.cast(name, gain)
    assert (t.life(), gain in t.names("hand")) == ((24, 20), True)  # Only the copy resolves.


def test_all_become_like_it() -> None:
    name = new("Pop Engineer", "You may choose a token you control. If you do, each other token you control becomes a "
               "copy of that token.")  # fmt: skip
    make = new(
        "Pop Makers",
        "Create a 4/4 green Beast creature token and two 1/1 green Insect creature tokens.",
    )
    t = Table(["Hill Giant"], [make, name])
    t.cast(make)
    t.cast(name, "Beast Token")
    assert sorted(t.names()) == ["Beast Token"] * 3 + ["Hill Giant"]


# ---- Later ----


def test_it_comes_back_and_you_gain() -> None:
    name = new("Pop Shepherd", "Exile up to one target nonland permanent. At the beginning of the next end step, return "
               "that card to the battlefield under its owner's control. If it entered under your control, you gain 3 "
               "life.")  # fmt: skip
    for mine, theirs, life in ((["Hill Giant"], [], 23), ([], ["Hill Giant"], 20)):
        t = Table(mine, [name], theirs)
        t.cast(name, "Hill Giant")
        assert "Hill Giant" not in t.names() + t.names(player=1)
        t.to("End")
        assert (t.names(), t.names(player=1), t.life()[0]) == (mine, theirs, life)


def test_one_life_less() -> None:
    name = new("Pop Familiar", "This creature enters with two revival counters on it if you cast it.\nWhen this creature dies, if it had "
               "a revival counter on it, return it to the battlefield with one fewer revival counter on it at the "
               "beginning of the next end step.", "Creature — Cat")  # fmt: skip
    kill = new("Pop Murder", MURDER)
    t = Table(hand=[name, kill, kill, kill])
    t.cast(name)
    t.cast(kill, name)
    assert t.names() == []
    t.to("End")
    assert (t.names(), dict(t.the(name).counters)) == ([name], {"revival": 1})


# ---- Attached ----


def test_everything_on_one() -> None:
    name = new("Pop Ardenn", "{0}: You may attach any number of Auras and Equipment you control to target permanent or "
               "player.", "Creature — Kor")  # fmt: skip
    sword = new("Pop Sword", "Equipped creature gets +2/+0.\nEquip {5}", "Artifact — Equipment")
    axe = new("Pop Axe", "Equipped creature gets +0/+3.\nEquip {5}", "Artifact — Equipment")
    t = Table([name, "Hill Giant", sword, axe])
    t.activate(name, "Hill Giant", sword, axe)
    assert t.size("Hill Giant") == (5, 6)
    t = Table([name, "Hill Giant", sword])
    t.activate(name, OPPONENT, sword)
    assert (t.size("Hill Giant"), t.names()) == ((3, 3), sorted([name, "Hill Giant", sword]))


def test_laid_down() -> None:
    name = new("Pop Akiri", "{0}: You may unattach an Equipment from a creature you control. If you do, tap that creature "
               "and it gains indestructible until end of turn.", "Creature — Kor")  # fmt: skip
    sword = new("Pop Blade", "Equipped creature gets +2/+0.\nEquip {0}", "Artifact — Equipment")
    t = Table([name, "Hill Giant", sword])
    t.activate(sword, "Hill Giant")
    t.activate(name, sword)
    assert (t.size("Hill Giant"), t.the("Hill Giant").tapped) == ((3, 3), True)
    assert "Indestructible" in t.keywords("Hill Giant")
    t = Table([name, "Hill Giant", sword])
    t.activate(name)
    assert not t.the("Hill Giant").tapped


# ---- Marked ----


def test_doubled_where_one_was_put() -> None:
    name = new("Pop Fangs", "Put a +1/+1 counter on target creature you control, then double the number of +1/+1 counters "
               "on each creature that had a +1/+1 counter put on it this way.")  # fmt: skip
    t = Table(["Hill Giant", "Runeclaw Bear"], [name])
    t.cast(name, "Hill Giant")
    assert (t.size("Hill Giant"), t.size("Runeclaw Bear")) == ((5, 5), (2, 2))


def test_no_land_for_as_long() -> None:
    name = new("Pop Ultima", "Put a blight counter on target land. For as long as that land has a blight counter on it, it "
               "loses all land types and abilities and has \"{T}: Add {C}.\"")  # fmt: skip
    clean = new("Pop Clean", "Remove a blight counter from target permanent.")
    t = Table(["Drifting Meadow"], [name, clean])
    t.cast(name, "Drifting Meadow")
    assert "Cycling" not in t.keywords("Drifting Meadow")
    t.cast(clean, "Drifting Meadow")
    assert not dict(t.the("Drifting Meadow").counters)


def test_shares_a_type() -> None:
    name = new("Pop Curio", "Whenever a nonartifact permanent you control enters, you may return another permanent you "
               "control that shares a permanent type with it to its owner's hand.", "Artifact")  # fmt: skip
    t = Table([name, "Hill Giant"], ["Runeclaw Bear"])
    t.cast("Runeclaw Bear", "Hill Giant")
    assert t.names() == sorted([name, "Runeclaw Bear"])
    t = Table([name], ["Runeclaw Bear"])
    t.cast("Runeclaw Bear")
    assert t.names() == sorted([name, "Runeclaw Bear"])


# ---- Players ----


def test_you_have_the_strongest() -> None:
    name = new("Pop Triumph", "Draw a card if you control the creature with the greatest power or tied for the greatest "
               "power.")  # fmt: skip
    for mine, theirs, drawn in (
        (["Hill Giant"], ["Hill Giant"], 1),
        (["Runeclaw Bear"], ["Hill Giant"], 0),
        ([], [], 0),
    ):
        t = Table(mine, [name], theirs)
        t.cast(name)
        assert t.drawn() == drawn


def test_a_duel() -> None:
    name = new("Pop Duel", "You and target opponent each reveal the top card of your library. You each lose life equal to "
               "the mana value of the card revealed by the other player. You each put the card you revealed into your "
               "hand.")  # fmt: skip
    t = Table(hand=[name], library={"Runeclaw Bear": 30})
    t.cast(name, OPPONENT)
    # The opponent's library has only lands.
    assert ([len(t.cards("hand", p)) for p in (0, 1)], t.life()) == ([1, 1], (20, 18))


def test_two_of_theirs_or_two_cards() -> None:
    name = new("Pop Patron", "Target opponent may sacrifice two nonland, nontoken permanents of their choice. If they "
               "don't, you draw two cards.")  # fmt: skip
    t = Table(hand=[name], theirs=["Hill Giant", "Runeclaw Bear"])
    t.cast(name, OPPONENT, yes=True)
    assert (t.names(player=1), t.drawn()) == ([], 0)
    t = Table(hand=[name], theirs=["Hill Giant"])
    t.cast(name, OPPONENT, yes=True)
    assert (t.names(player=1), t.drawn()) == (["Hill Giant"], 2)


def test_fame_or_fortune() -> None:
    name = new("Pop Spotlight", "Each opponent chooses fame or fortune. For each player who chose fame, gain control of a "
               "creature that player controls until end of turn. Untap those creatures and they gain haste until end of "
               "turn. For each player who chose fortune, you draw a card and create a Treasure token.")  # fmt: skip
    t = Chooser(hand=[name], theirs=["Hill Giant"])
    t.cast(name, Mode(0))
    assert (t.names(), t.keywords("Hill Giant"), t.drawn()) == (["Hill Giant"], {"Haste"}, 0)
    t = Chooser(hand=[name], theirs=["Hill Giant"])
    t.cast(name, Mode(1))
    assert (t.names(), t.names(player=1), t.drawn()) == (["Treasure Token"], ["Hill Giant"], 1)


def test_lands_from_exile() -> None:
    name = new("Pop Sower", "Target opponent exiles the top four cards of their library, then you may put any number of "
               "land cards that player owns from exile onto the battlefield under your control.")  # fmt: skip
    t = Table(hand=[name])
    t.cast(name, OPPONENT)
    assert (len(t.cards("exile", 1)), [c for c in t.cards() if c.owner == 1]) == (4, [])


# ---- What has to be refused ----


@pytest.mark.parametrize(
    "text, types",
    [
        # Who would that be?
        ("Draw a card if that player has more life than each other player.", "Sorcery"),
        # What fights which?
        ("Create a 4/4 green Beast creature token. Each of those tokens fights a different one of those creatures.",
         "Sorcery"),
        # Nothing has died.
        ("When this creature enters, return it to the battlefield with one fewer revival counter on it at the beginning "
         "of the next end step.", "Creature — Cat"),
    ],
)  # fmt: skip
def test_not_clear_enough(text: str, types: str) -> None:
    with pytest.raises(Refused):
        PARSER.card(card(text, types))
