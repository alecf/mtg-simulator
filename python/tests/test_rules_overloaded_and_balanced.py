"""What follows about "each ... this way" when a spell is overloaded, what everybody does with hands and creatures,
and what stays only for as long as something is so.

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from test_keywords_spells import INSTEAD, play
from test_library import OPPONENT, Table
from test_rules_permanents_and_tokens import PARSER, card, new

from mtg_cards import Refused
from mtg_sim import types as T

BEAR, COURSER, GIANT = "Runeclaw Bear", "Centaur Courser", "Hill Giant"
MURDER = "Destroy target creature."


# ---- Overloaded ----


@pytest.mark.parametrize("wide", [False, True])
def test_exiled_for_lands(wide: bool) -> None:
    name = new("Wide Winds", "Exile target creature you don't control. For each creature exiled this way, its controller "
               "searches their library for a basic land card. Those players put those cards onto the battlefield tapped, "
               "then shuffle.\nOverload {4}{W}{W}", mana_cost="{1}{W}")  # fmt: skip
    t = Table([GIANT], [name], [BEAR, COURSER])
    before = len(t.cards(player=1))
    if wide:
        play(t, name, "Island", "Island", ways=[INSTEAD])
        assert (BEAR in t.names(player=1), COURSER in t.names(player=1)) == (False, False)
        assert len(t.cards(player=1)) == before
    else:
        play(t, name, BEAR, "Island", ways=[T.PayNormalCost])
        assert (BEAR in t.names(player=1), COURSER in t.names(player=1)) == (False, True)
        assert len(t.cards(player=1)) == before
    lands = [c for c in t.cards(player=1) if c.tapped]
    assert len(lands) == (2 if wide else 1)
    assert GIANT in t.names()


def test_nobody_looks_for_what_was_not_exiled() -> None:
    name = "Wide Winds"
    new(name, "", mana_cost="{1}{W}")
    t = Table([GIANT], [name])
    before = len(t.cards(player=1))
    play(t, name)
    assert (len(t.cards(player=1)), GIANT in t.names()) == (before, True)


@pytest.mark.parametrize("wide", [False, True])
def test_copies_of_each(wide: bool) -> None:
    name = new("Wide March", "Choose target artifact creature you control. For each creature chosen this way, create a "
               "token that's a copy of it.\nOverload {6}{U}", mana_cost="{2}{U}")  # fmt: skip
    one, two = "Ornithopter", "Memnite"
    t = Table([one, two, BEAR], [name])
    play(t, name, *([] if wide else [two]), ways=[INSTEAD if wide else T.PayNormalCost])
    counts = [t.names().count(n) for n in (one, two, BEAR)]
    assert counts == ([2, 2, 1] if wide else [1, 2, 1])


@pytest.mark.parametrize("wide", [False, True])
def test_risen_artifacts(wide: bool) -> None:
    name = new("Wide Rise", "Target noncreature artifact you control becomes a 0/0 artifact creature. Put four +1/+1 "
               "counters on each artifact that became a creature this way.\nOverload {4}{U}{U}", mana_cost="{1}{U}")  # fmt: skip
    t = Table(["Mind Stone", "Sol Ring", "Ornithopter"], [name])
    play(t, name, *([] if wide else ["Sol Ring"]), ways=[INSTEAD if wide else T.PayNormalCost])
    assert t.size("Sol Ring") == (4, 4)
    assert t.size("Ornithopter") == (0, 2)
    assert ("Creature" in str(t.the("Mind Stone"))) == wide
    if wide:
        assert t.size("Mind Stone") == (4, 4)


@pytest.mark.parametrize("wide", [False, True])
def test_mastery(wide: bool) -> None:
    gain = new("Wide Gain", "You gain 3 life.")
    hit = new("Wide Hit", "Wide Hit deals 2 damage to target opponent.")
    name = new("Wide Mastery", "Exile target card that's an instant or sorcery from your graveyard. For each card exiled "
               "this way, copy it, and you may cast the copy without paying its mana cost. Exile Wide Mastery.\n"
               "Overload {5}{R}{R}{R}", mana_cost="{3}{R}")  # fmt: skip
    t = Table(hand=[name], graveyard=[gain, hit, BEAR])
    if wide:
        play(t, name, gain, hit, OPPONENT, ways=[INSTEAD])
        assert (t.life(), t.names("graveyard")) == ((23, 18), [BEAR])
    else:
        play(t, name, gain, gain, ways=[T.PayNormalCost])
        assert (t.life(), sorted(t.names("graveyard"))) == ((23, 20), sorted([hit, BEAR]))
    assert name in t.names("exile") and gain in t.names("exile")


# ---- Everybody ----


def test_new_hands() -> None:
    name = new("Wide Change", "Each player shuffles the cards from their hand into their library, then draws that many "
               "cards.")  # fmt: skip
    t = Table(hand=[name, BEAR, BEAR], their_hand=[GIANT])
    t.cast(name)
    assert [len(t.cards("hand", p)) for p in (0, 1)] == [2, 1]


def test_irencrag() -> None:
    name = new("Wide Crag", "{T}: Add {C}.\nWhenever a legendary creature you control enters, you may have Wide Crag "
               "become a legendary Equipment artifact named Everflame, Heroes' Legacy. If you do, it gains equip {3} and "
               "\"Equipped creature gets +3/+3\" and loses all other abilities.", "Artifact", mana_cost="{2}")  # fmt: skip
    hero = new("Wide Hero", "", "Legendary Creature — Bear", mana_cost="{G}")
    for yes in (True, False):
        t = Table([name], [hero])
        t.cast(hero, yes=yes)
        if yes:
            t.activate("Everflame, Heroes' Legacy", hero)
            assert t.size(hero) == (5, 5)
        else:
            assert name in t.names() and t.options(T.Activate, name)


def test_balanced() -> None:
    name = new("Wide Balance", "Whenever an opponent casts a spell, you may reveal the top card of your library. If you "
               "do, counter that spell if it has the same mana value as the revealed card.", "Enchantment")  # fmt: skip
    for library, countered in ((COURSER, True), (BEAR, False)):
        t = Table([name], their_hand=[COURSER], library={library: 30}, active=1)
        t.cast(COURSER)
        assert (COURSER in t.names(player=1)) != countered


def test_still_refused() -> None:
    for text in (
        "Destroy target creature. Its controller loses 2 life.\nOverload {5}",
        "Target creature gets +X/+0 until end of turn, where X is its power.\nOverload {2}",
    ):
        with pytest.raises(Refused):
            PARSER.card(card(text, "Sorcery"))


# ---- Cards in exile, combats, and numbers ----


def test_vat() -> None:
    vat = new("Wide Vat", "Whenever a nontoken creature dies, you may exile that card. If you do, return each other card "
              "exiled with Wide Vat to its owner's graveyard.\n{3}, {T}: Create a token that's a copy of a card exiled "
              "with Wide Vat. It gains haste. Exile it at the beginning of the next end step.", "Artifact")  # fmt: skip
    kill = new("Wide Murder", MURDER, mana_cost="{B}")
    t = Table([vat, BEAR, COURSER], [kill, kill])
    t.cast(kill, BEAR)
    t.cast(kill, COURSER)
    assert (t.names("exile"), BEAR in t.names("graveyard")) == ([COURSER], True)
    t.activate(vat)
    assert ("Haste" in t.keywords(COURSER), t.the(COURSER).token) == (True, True)
    t.to("End")
    assert COURSER not in t.names()
    t = Table([vat])
    t.activate(vat)
    assert t.names() == [vat]


def test_until_nine() -> None:
    name = new("Wide Sting", "If target player has fewer than nine poison counters, they get a number of poison counters "
               "equal to the difference.")  # fmt: skip
    two = new("Wide Poison", "Target player gets two poison counters.")
    t = Table(hand=[two, name, name])
    t.cast(two, OPPONENT)
    for _ in range(2):
        t.cast(name, OPPONENT)
        assert t.game.observe(0).players[1].counters == {"poison": 9}


def test_lazav() -> None:
    name = new("Wide Lazav", "When Wide Lazav enters, exile target creature card from a graveyard, then investigate.\n"
               "Whenever you sacrifice a Clue, you may have Wide Lazav become a copy of a creature card exiled with it "
               "until end of turn.", "Creature — Rogue", mana_cost="{1}{U}")  # fmt: skip
    t = Table(hand=[name], graveyard=[COURSER])
    t.cast(name, COURSER)
    t.activate("Clue Token")
    assert (name in t.names(), t.size(COURSER)) == (False, (3, 3))
