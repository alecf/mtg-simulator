"""Cards that move between libraries, hands, graveyards, and exile, from Oracle text.

What is expected here was written from the text and the rules, not from the definitions.
"""

import re
from collections.abc import Sequence
from typing import Any

import pytest
from test_library import LANDS, OPPONENT, Table

import mtg_sim
from mtg_cards import Parser, Refused
from mtg_sim import Game, Position, Side, _native
from mtg_sim import types as T

PARSER = Parser(
    [
        "Aura",
        "Equipment",
        "Bear",
        "Dragon",
        "Forest",
        "Goblin",
        "Island",
        "Mountain",
        "Plains",
        "Swamp",
        "Zombie",
    ]
)
REST = ["Island"] * 20


def card(text: str, types: str = "Sorcery", **more: str) -> dict[str, Any]:
    c = {"name": "Test Card", "layout": "normal", "mana_cost": "{1}{G}", "type_line": types}
    if "Creature" in types:
        c |= {"power": "2", "toughness": "2"}
    return c | {"oracle_text": text} | more


def meaning(text: str, types: str = "Sorcery") -> str:
    ron = PARSER.card(card(text, types))
    _native.read_cards(f"[{ron}]")
    return ron


def new(name: str, text: str, types: str = "Sorcery", **more: str) -> str:
    """The engine gets this card, once."""
    if name not in mtg_sim.card_names():
        _native.add_cards(f"[{PARSER.card(card(text, types, name=name, **more))}]")
    return name


def deck(top: Sequence[str]) -> str:
    """In this order from the top, and Islands below."""
    return "\n".join(f"1 {name}" for name in [*top, *REST])


class Known(Table):
    """A table where the first cards of the libraries are known."""

    def __init__(
        self,
        top: Sequence[str] = (),
        hand: Sequence[str] = (),
        mine: Sequence[str] = (),
        theirs: Sequence[str] = (),
        *,
        their_top: Sequence[str] = (),
        their_hand: Sequence[str] = (),
        graveyard: Sequence[str] = (),
        their_graveyard: Sequence[str] = (),
    ) -> None:
        me = Side([*LANDS, *mine], hand=hand, graveyard=graveyard, library=deck(top))
        them = Side(
            [*LANDS, *theirs],
            hand=their_hand,
            graveyard=their_graveyard,
            library=deck(their_top),
        )
        position = Position([me, them], step="PrecombatMain", turn=5, ordered=True)
        self.game = Game(position, auto_forced=False, check_invariants=True)

    def size_of(self, player: int = 0) -> int:
        return self.game.observe(0).players[player].library_size

    #: Which word is chosen, where one is, and whether a search finds all that it can.
    word = 0
    all_of_them = False

    def answer(self, picks: list[Any], yes: bool, kicked: bool) -> None:
        d = self.game.decision
        if d and d.reason == "ChooseWord":
            self.game.submit(T.Choose(self.word))
        elif (
            d and d.reason == "Search" and self.all_of_them and isinstance(d.kind, T.SelectObjects)
        ):
            self.game.submit(T.Select(d.kind.candidates[: d.kind.max]))
        else:
            super().answer(picks, yes, kicked)


def look(n: int) -> str:
    """A card that shows the top of a library by drawing it."""
    words = {1: "a card", 2: "two cards", 3: "three cards", 4: "four cards"}
    return new(f"Test Look {n}", f"Target player draws {words[n]}.", "Instant")


# ---- Where cards go in a library: one grammar for all of them ----


@pytest.mark.parametrize(
    ("where", "expected"),
    [
        ("on top of its owner's library", "to: Library)"),
        ("on the bottom of its owner's library", "to: Library, bottom: true)"),
        ("into its owner's library second from the top", "to: Library, nth: 2)"),
        ("into its owner's library third from the top", "to: Library, nth: 3)"),
        ("into its owner's library just beneath the top card of that library", "nth: 2)"),
        (
            "on your choice of the top or bottom of its owner's library",
            "May(then: [Move(what: Target(0), to: Library)], "
            "or_else: [Move(what: Target(0), to: Library, bottom: true)])",
        ),
    ],
)
def test_one_place_for_all(where: str, expected: str) -> None:
    assert expected in meaning(f"Put target creature {where}.")
    assert expected.replace("Target(0)", "This") in meaning(
        f"When this creature dies, put it {where}.", "Creature — Bear"
    ).replace("Now(This)", "This")


@pytest.mark.parametrize(
    ("where", "found"),
    [
        ("into its owner's library second from the top", ["Island", "Runeclaw Bear"]),
        ("into its owner's library third from the top", ["Island", "Island", "Runeclaw Bear"]),
        ("on top of its owner's library", ["Runeclaw Bear", "Island"]),
    ],
)
def test_tucked(where: str, found: list[str]) -> None:
    name = new(f"Test Tuck {where}", f"Put target creature {where}.")
    see = look(len(found))
    t = Known([], [name, see], theirs=["Runeclaw Bear"])
    t.cast(name, "Runeclaw Bear")
    assert t.names(player=1) == [] and t.size_of(1) == len(REST) + 1
    t.cast(see, OPPONENT)
    assert sorted(c.name for c in t.cards("hand", 1)) == sorted(found)


def test_its_owner_shuffles() -> None:
    name = new("Test Chaos", "The owner of target permanent shuffles it into their library.")
    t = Known([], [name], theirs=["Runeclaw Bear"])
    t.cast(name, "Runeclaw Bear")
    assert t.names(player=1) == [] and t.size_of(1) == len(REST) + 1 and t.size_of() == len(REST)


# ---- Looking at the top cards ----


def test_some_into_the_hand_and_the_rest_below() -> None:
    name = new(
        "Test Dig",
        "Look at the top three cards of your library. You may reveal a creature card from among "
        "them and put it into your hand. Put the rest on the bottom of your library in a random "
        "order.",
    )
    t = Known(["Lightning Bolt", "Runeclaw Bear", "Shock"], [name, look(1)])
    t.cast(name, "Runeclaw Bear")
    assert t.names("hand") == ["Runeclaw Bear", "Test Look 1"]
    t.cast("Test Look 1", T.Player(0))
    assert t.names("hand") == ["Runeclaw Bear"]  # And an Island.
    # Without a creature card there is nothing to take.
    t = Known(["Lightning Bolt", "Shock", "Shock"], [name])
    t.cast(name)
    assert t.names("hand") == [] and t.size_of() == len(REST) + 3


# [CR 701.20d] What is put back on top is another object by then, so it isn't of "the rest".
@pytest.mark.parametrize(
    ("rest", "graveyard"),
    [
        ("into your graveyard", ["Lightning Bolt", "Shock"]),
        ("on the bottom of your library in a random order", []),
    ],
)
def test_one_back_on_top_and_the_rest_elsewhere(rest: str, graveyard: list[str]) -> None:
    name = new(
        f"Test Atlas {rest}",
        "Look at the top three cards of your library. You may put a creature card from among them "
        f"on top of your library. Put the rest {rest}.",
    )
    t = Known(["Lightning Bolt", "Runeclaw Bear", "Shock"], [name, look(1)])
    t.cast(name, "Runeclaw Bear")
    assert t.names("graveyard") == sorted([*graveyard, name])
    assert t.size_of() == len(REST) + 3 - len(graveyard)
    t.cast("Test Look 1", T.Player(0))
    assert t.names("hand") == ["Runeclaw Bear"]


def test_all_lands_revealed_and_the_rest_into_the_graveyard() -> None:
    name = new(
        "Test Harvest",
        "Reveal the top four cards of your library. Put all land cards revealed this way into your "
        "hand and the rest into your graveyard.",
    )
    t = Known(["Forest", "Shock", "Swamp", "Shock"], [name])
    t.cast(name)
    assert sorted(c.name for c in t.cards("hand")) == ["Forest", "Swamp"]
    assert t.names("graveyard") == ["Shock", "Shock", name]


def test_until_a_land_is_revealed() -> None:
    text = (
        "You may reveal cards from the top of your library until you reveal a land card. If you do, "
        "put that card onto the battlefield and put all other cards revealed this way into your "
        "graveyard."
    )
    name = new("Test Until", text)
    t = Known(["Shock", "Shock", "Island"], [name])
    n = len(t.cards())
    t.cast(name)
    assert len(t.cards()) == n + 1 and t.names("graveyard") == ["Shock", "Shock", name]
    t = Known(["Shock", "Shock"], [name])
    t.cast(name, yes=False)
    assert t.names("graveyard") == [name] and t.size_of() == len(REST) + 2


# ---- Searching ----


def test_search_for_several_and_split_them() -> None:
    name = new(
        "Test Voyage",
        "Search your library for up to two basic land cards, reveal those cards, put one onto the "
        "battlefield tapped and the other into your hand, then shuffle.",
    )
    t = Known(["Shock", "Forest", "Swamp"], [name])
    n = len(t.cards())
    t.cast(name, "Forest", "Swamp", "Forest")
    assert len(t.cards()) == n + 1 and [c.name for c in t.cards("hand")] == ["Swamp"]
    assert sum(c.tapped and c.name == "Forest" for c in t.cards()) >= 1


def test_the_card_found_stays_on_top() -> None:
    name = new(
        "Test Tutor",
        "Search your library for a creature card, reveal it, then shuffle and put that card on top.",
    )
    t = Known(["Shock", "Shock", "Runeclaw Bear"], [name, look(1)])
    t.cast(name, "Runeclaw Bear")
    t.cast("Test Look 1", T.Player(0))
    assert t.names("hand") == ["Runeclaw Bear"]


def test_different_names() -> None:
    name = new(
        "Test Names",
        "Search your library for up to two creature cards with different names, reveal them, put "
        "them into your hand, then shuffle.",
    )
    t = Known(["Runeclaw Bear", "Runeclaw Bear"], [name])
    t.cast(name, "Runeclaw Bear")
    assert t.names("hand") == ["Runeclaw Bear"]


# ---- Playing what was exiled ----


def test_play_the_exiled_card_this_turn_or_not_at_all() -> None:
    name = new(
        "Test Impulse", "Exile the top card of your library. You may play that card this turn."
    )
    t = Known(["Shock"], [name])
    assert t.options(T.Cast, "Shock") == []
    t.cast(name)
    assert t.names("exile") == ["Shock"]
    view = t.game.observe(0)
    [shock] = [c for c in view.exile if c.name == "Shock"]
    d = t.game.decision
    assert d and isinstance(d.kind, T.ChooseOne)
    assert any(getattr(o, "card", None) == shock.id for o in d.kind.options)
    t.to("Upkeep")
    d = t.game.decision
    assert d and isinstance(d.kind, T.ChooseOne)
    assert not any(getattr(o, "card", None) == shock.id for o in d.kind.options)


def test_only_a_spell_can_be_cast() -> None:
    assert "Not(Type(Land))" in meaning(
        "Exile the top card of your library. You may cast that card this turn."
    )
    assert "Not(Type(Land))" not in meaning(
        "Exile the top card of your library. You may play that card this turn."
    )


# ---- Hands ----


def test_you_choose_what_they_discard() -> None:
    name = new(
        "Test Duress",
        "Target opponent reveals their hand. You choose a nonland card from it and exile that card.",
    )
    t = Known([], [name], their_hand=["Forest", "Shock", "Runeclaw Bear"])
    t.cast(name, OPPONENT, "Runeclaw Bear")
    assert t.names("exile", 1) == ["Runeclaw Bear"] and t.names("hand", 1) == ["Shock"]
    t = Known([], [name], their_hand=["Forest"])
    t.cast(name, OPPONENT)
    assert t.names("exile", 1) == [] and len(t.cards("hand", 1)) == 1


def test_two_cards_back_on_top() -> None:
    name = new(
        "Test Storm",
        "Draw three cards, then put two cards from your hand on top of your library in any order.",
    )
    t = Known(["Shock", "Forest", "Runeclaw Bear"], [name, look(1)])
    t.cast(name, "Runeclaw Bear", "Shock")
    assert [c.name for c in t.cards("hand") if c.name != "Test Look 1"] == ["Forest"]
    # The last one that was put there is on top.
    t.cast("Test Look 1", T.Player(0))
    assert t.names("hand") == ["Shock"]


def test_a_card_in_the_next_upkeep() -> None:
    name = new("Test Trip", "Draw a card at the beginning of the next turn's upkeep.", "Instant")
    t = Known([], [name])
    t.cast(name)
    assert t.size_of() == len(REST)
    t.to("Draw")
    assert t.size_of() == len(REST) - 1


def test_if_you_do_in_a_condition() -> None:
    """What was done inside of "if ..., you may" is still known in the next sentence."""
    name = new(
        "Test Loot",
        "If you control a creature, you may draw a card. If you do, discard a card.",
    )
    t = Known(["Shock"], [name, "Runeclaw Bear"], ["Goblin Piker"])
    t.cast(name, "Shock")
    assert t.names("hand") == ["Runeclaw Bear"] and "Shock" in t.names("graveyard")
    t = Known(["Shock"], [name, "Runeclaw Bear"])
    t.cast(name)
    assert t.names("hand") == ["Runeclaw Bear"] and t.size_of() == len(REST) + 1


# ---- Graveyards ----


def test_at_random_from_the_graveyard() -> None:
    name = new("Test Memoir", "Return an instant card at random from your graveyard to your hand.")
    t = Known([], [name], graveyard=["Shock", "Runeclaw Bear"])
    t.cast(name)
    assert t.names("hand") == ["Shock"]


def test_all_of_a_kind() -> None:
    name = new(
        "Test Dawn",
        "Return all creature cards with power 2 or less from your graveyard to your hand.",
    )
    t = Known([], [name], graveyard=["Runeclaw Bear", "Centaur Courser", "Shock"])
    t.cast(name)
    assert t.names("hand") == ["Runeclaw Bear"]


# ---- What isn't understood ----


@pytest.mark.parametrize(
    "text",
    [
        # Which cards are "them"?
        "Destroy target creature. Put the rest on the bottom of your library.",
        "Put them into your hand.",
        "Draw a card, then you may play the exiled card this turn.",
        # The search would never have been done.
        "Search your library for a basic land card, reveal it, then shuffle and put that card on "
        "top. If you control a Dragon, put that card onto the battlefield tapped instead.",
        # Where these would go isn't one place.
        "Put target creature into its owner's library somewhere in the middle.",
        "Look at the top three cards of your library. Put one with the best art into your hand.",
    ],
)
def test_refused(text: str) -> None:
    with pytest.raises(Refused):
        meaning(text)


# ---- Permanent permission, and what is known of hidden cards ----


def test_the_top_card_is_seen_and_may_be_cast() -> None:
    """[CR 401.5, 601.3]"""
    name = new(
        "Test Oracle",
        "You may look at the top card of your library any time.\n"
        "You may cast creature spells from the top of your library.",
        "Enchantment",
    )

    def can_cast(t: Known) -> bool:
        view, d = t.game.observe(0), t.game.decision
        assert d and isinstance(d.kind, T.ChooseOne)
        ids = {c.id for c in view.players[0].library.values()}
        return any(isinstance(o, T.Cast) and o.card in ids for o in d.kind.options)

    t = Known(["Runeclaw Bear", "Shock"], mine=[name])
    assert [c.name for c in t.game.observe(0).players[0].library.values()] == ["Runeclaw Bear"]
    assert not t.game.observe(1).players[0].library
    assert can_cast(t)
    # Shock isn't a creature spell.
    assert not can_cast(Known(["Shock"], mine=[name]))


def test_lands_from_the_graveyard() -> None:
    name = new("Test Crucible", "You may play lands from your graveyard.", "Artifact")
    t = Known([], mine=[name], graveyard=["Forest", "Shock"])
    assert t.options(T.PlayLand, "Forest") and not t.options(T.Cast, "Shock")
    t = Known([], graveyard=["Forest"])
    assert not t.options(T.PlayLand, "Forest")


def test_returns_itself_only_from_the_graveyard() -> None:
    """[CR 113.6m]"""
    name = new(
        "Test Phoenix",
        "Whenever a land you control enters, you may return this card from your graveyard to the "
        "battlefield.",
        "Creature — Zombie",
    )
    t = Known([], hand=["Forest"], graveyard=[name])
    t.land("Forest")
    assert name in t.names() and t.names("graveyard") == []
    t = Known([], hand=["Forest", name])
    t.land("Forest")
    assert t.names("hand") == [name]


# ---- Cards exiled by a permanent ----


def test_the_exiled_cards_come_back() -> None:
    """[CR 607.2a]"""
    name = new(
        "Test Sanctum",
        "{2}: Exile target creature you control.\n"
        "{1}, Sacrifice this artifact: Return all cards exiled with this artifact to the "
        "battlefield under your control.",
        "Artifact",
    )
    t = Known([], mine=[name, "Runeclaw Bear", "Goblin Piker"])
    t.activate(name, "Runeclaw Bear")
    assert t.names("exile") == ["Runeclaw Bear"] and t.names() == ["Goblin Piker", name]
    t.activate(name, nth=1)
    assert t.names() == ["Goblin Piker", "Runeclaw Bear"] and t.names("exile") == []


def test_the_exiled_card_goes_back_to_its_hand() -> None:
    name = new(
        "Test Fiend",
        "When this creature enters, target opponent reveals their hand and you choose a nonland "
        "card from it. Exile that card.\n"
        "When this creature leaves the battlefield, return the exiled card to its owner's hand.",
        "Creature — Zombie",
    )
    t = Known([], [name, "Shock"], their_hand=["Runeclaw Bear", "Forest"])
    t.cast(name, OPPONENT)
    assert t.names("exile", 1) == ["Runeclaw Bear"] and t.names("hand", 1) == []
    t.cast("Shock", t.the(name).id)
    assert t.names("exile", 1) == [] and t.names("hand", 1) == ["Runeclaw Bear"]


def test_two_exiling_abilities_are_not_told_apart() -> None:
    with pytest.raises(Refused):
        meaning(
            "When this creature enters, exile target creature.\n"
            "When this creature dies, exile target artifact.\n"
            "{2}: Return the exiled card to its owner's hand.",
            "Creature — Zombie",
        )


# ---- Whoever does it ----


@pytest.mark.parametrize("top", [True, False])
def test_the_owner_chooses_top_or_bottom(top: bool) -> None:
    name = new(
        "Test Voyage Home",
        "Target creature's owner puts it on their choice of the top or bottom of their library.",
    )
    t = Known([], [name, look(1)], theirs=["Runeclaw Bear"])
    t.cast(name, "Runeclaw Bear", yes=top)
    assert t.names(player=1) == [] and t.size_of(1) == len(REST) + 1
    t.cast("Test Look 1", OPPONENT)
    assert t.names("hand", 1) == (["Runeclaw Bear"] if top else [])


def test_all_choose_before_anything_enters() -> None:
    """[CR 101.4]"""
    name = new(
        "Test Tell",
        "Each player may put a creature card from their hand onto the battlefield.",
    )
    t = Known([], [name, "Runeclaw Bear"], their_hand=["Goblin Piker", "Shock"])
    t.cast(name, "Runeclaw Bear", "Goblin Piker")
    assert t.names() == ["Runeclaw Bear"] and t.names(player=1) == ["Goblin Piker"]
    t = Known([], [name, "Shock"], their_hand=["Goblin Piker"])
    t.cast(name)  # Nobody wants to.
    assert t.names() == t.names(player=1) == []


def test_each_player_decides_about_all_of_it() -> None:
    name = new("Test Technique", "Each player may discard their hand and draw two cards.")
    t = Known(["Shock", "Shock"], [name, "Runeclaw Bear"], their_hand=["Goblin Piker"])
    t.cast(name, yes=False)
    assert t.names("hand") == ["Runeclaw Bear"] and t.names("hand", 1) == ["Goblin Piker"]
    t = Known(["Shock", "Shock"], [name, "Runeclaw Bear"], their_hand=["Goblin Piker"])
    t.cast(name)
    assert t.names("hand") == ["Shock", "Shock"] and len(t.cards("hand", 1)) == 2
    assert t.names("graveyard", 1) == ["Goblin Piker"]


def test_a_permanent_that_nobody_targets() -> None:
    name = new(
        "Test Skaab",
        "When this creature enters, return another creature you control to its owner's hand.",
        "Creature — Zombie",
    )
    t = Known([], [name], ["Runeclaw Bear"], ["Goblin Piker"])
    t.cast(name)
    assert t.names() == [name] and t.names("hand") == ["Runeclaw Bear"]
    t = Known([], [name], theirs=["Goblin Piker"])
    t.cast(name)
    assert t.names() == [name] and t.names(player=1) == ["Goblin Piker"]


# ---- Cast from the graveyard, and exiled afterwards ----


def test_cast_from_the_graveyard_and_exiled() -> None:
    """[CR 614.6]"""
    name = new(
        "Test Gearhulk",
        "You may cast target instant or sorcery card from your graveyard without paying its mana "
        "cost. If that spell would be put into your graveyard, exile it instead.",
    )
    t = Known([], [name], graveyard=["Shock", "Runeclaw Bear"])
    t.cast(name, "Shock", "Shock", OPPONENT)
    assert t.life()[1] == 18 and t.names("exile") == ["Shock"]
    assert t.names("graveyard") == ["Runeclaw Bear", name]
    t = Known([], [name], graveyard=["Shock"])
    t.cast(name, "Shock", yes=False)
    assert t.life()[1] == 20 and t.names("exile") == []


# ---- Names ----


def test_the_chosen_name() -> None:
    """[CR 201.4]"""
    ron = meaning(
        "As this enchantment enters, choose a nonland card name.\n"
        "Spells with the chosen name can't be cast.",
        "Enchantment",
    )
    assert "CardNames([Not(Type(Land))])" in ron
    assert 'Cant(what: Use(Spells(what: [Chosen("name")])))' in ron
    # Without a name that was chosen there is none.
    with pytest.raises(Refused):
        meaning("Target player discards all cards with that name.")


# ---- Who does what ----


def test_who_shuffles_did_search() -> None:
    ron = meaning(
        "When this creature enters, you may search your library for a Forest card, reveal it, "
        "put it into your hand, then shuffle.",
        "Creature — Bear",
    )
    assert "Shuffle()])]))])" in ron and ron.count("Shuffle") == 1
    name = new(
        "Test Courier",
        "Search your library for a Dragon card, reveal it, put it into your hand, then shuffle. "
        "If you don't put a card into your hand this way, draw a card.",
    )
    t = Known(["Shock"], [name])
    t.cast(name)
    assert t.size_of() == len(REST)


def test_a_new_paragraph_is_about_you() -> None:
    name = new("Test Ravel", "Target opponent discards a card.\nDraw a card.")
    t = Known(["Runeclaw Bear"], [name], their_hand=["Shock"])
    t.cast(name, OPPONENT)
    assert t.names("hand") == ["Runeclaw Bear"] and t.size_of(1) == len(REST)


def test_all_that_comes_when_you_do() -> None:
    """[CR 603.12] The player is a target once the creature is gone; the name comes as that resolves."""
    found = meaning(
        "You may sacrifice a creature. When you do, choose a nonland card name, then target "
        "player reveals their hand and discards all cards with that name.",
    )
    assert "then: [Reflexive(body: (targets: [(what: [Player])], effects: [ChooseWord(" in found
    those = 'All([In(Hand), OwnedBy(Target(0)), Chosen("name")])'
    assert f"Discard(who: Target(0), these: {those})" in found


def test_one_back_on_top_and_the_rest_away() -> None:
    sentences = (
        "Look at the top three cards of your library. You may put one of those cards back on top "
        "of your library. Put the rest into your graveyard."
    )
    t = Known(["Shock", "Opt", "Runeclaw Bear"], [new("Test Plunder", sentences), look(1)])
    t.cast("Test Plunder", "Opt")
    assert t.names("graveyard") == ["Runeclaw Bear", "Shock", "Test Plunder"]
    t.cast("Test Look 1", T.Player(0))
    assert t.names("hand") == ["Opt"]
    # In one sentence, and below it.
    one = "Look at the top two cards of your library. Put one of them on top of your library and "
    t = Known(["Shock", "Opt"], [new("Test Atlas", one + "the rest on the bottom."), look(2)])
    t.cast("Test Atlas", "Opt")
    assert t.size_of() == len(REST) + 2
    t.cast("Test Look 2", T.Player(0))
    assert t.names("hand") == ["Opt"] and len(t.cards("hand")) == 2


# ---- What is known of the card that was looked at ----


def test_if_it_is_a_land_card() -> None:
    name = new(
        "Test Botanist",
        "Look at the top card of your library. If it's a creature card, you may reveal it and put "
        "it into your hand. If you don't put the card into your hand, you may put it into your "
        "graveyard.",
    )
    t = Known(["Runeclaw Bear"], [name])
    t.cast(name)
    assert t.names("hand") == ["Runeclaw Bear"] and t.names("graveyard") == [name]
    t = Known(["Shock"], [name])
    t.cast(name)
    assert t.names("hand") == [] and t.names("graveyard") == ["Shock", name]
    t = Known(["Runeclaw Bear"], [name])
    t.cast(name, yes=False)
    assert t.names("hand") == [] and t.size_of() == len(REST) + 1


def test_if_it_is_one_and_otherwise() -> None:
    name = new(
        "Test Familiar",
        "Reveal the top card of your library. If it's an artifact card, put it into your hand. "
        "Otherwise, put it into your graveyard.",
    )
    t = Known(["Sol Ring"], [name])
    t.cast(name)
    assert t.names("hand") == ["Sol Ring"]
    t = Known(["Shock"], [name])
    t.cast(name)
    assert t.names("hand") == [] and t.names("graveyard") == ["Shock", name]


def test_if_no_card_was_put_into_the_hand() -> None:
    name = new(
        "Test Prancer",
        "Look at the top two cards of your library. You may reveal a creature card from among them "
        "and put it into your hand. Put the rest on the bottom of your library in a random order. "
        "If you didn't put a card into your hand this way, you gain 4 life.",
    )
    t = Known(["Shock", "Runeclaw Bear"], [name])
    t.cast(name, "Runeclaw Bear")
    assert t.names("hand") == ["Runeclaw Bear"] and t.life()[0] == 20
    t = Known(["Shock", "Shock"], [name])
    t.cast(name)
    assert t.names("hand") == [] and t.life()[0] == 24
    # Without such a card before it, nothing says what it is about.
    with pytest.raises(Refused):
        meaning("If you didn't put a card into your hand this way, you gain 4 life.")


# ---- As many as were discarded ----


def test_draw_as_many_as_were_discarded() -> None:
    name = new("Test Winds", "Discard any number of cards, then draw that many cards.")
    t = Known(["Opt", "Runeclaw Bear"], [name, "Shock", "Sol Ring"])
    t.cast(name, "Shock")
    assert t.names("hand") == ["Opt", "Sol Ring"]
    t = Known(["Opt"], [name, "Shock"])
    t.cast(name)
    assert t.names("hand") == ["Shock"] and t.size_of() == len(REST) + 1


def test_each_draws_as_many_as_they_discarded() -> None:
    text = "Each player discards their hand, then draws "
    name = new("Test Psyche", text + "that many cards.")
    t = Known(["Opt", "Opt"], [name, "Shock"], their_top=["Opt", "Opt"], their_hand=["Shock"] * 2)
    t.cast(name)
    assert len(t.cards("hand")) == 1 and len(t.cards("hand", 1)) == 2
    most = "cards equal to the greatest number of cards a player discarded this way."
    name = new("Test Fall", text + most)
    t = Known([], [name, "Shock"], their_hand=["Shock"] * 3)
    t.cast(name)
    assert len(t.cards("hand")) == 3 and len(t.cards("hand", 1)) == 3
    # Another number for each of them, all at once. [CR 101.4, 608.2e]
    more = "Each player discards their hand, then creates that many Treasure tokens."
    name = new("Test Hoard", more)
    t = Known([], [name, "Shock"], their_hand=["Shock"] * 3)
    t.cast(name)
    made = [sum("Treasure" in n for n in t.names(player=p)) for p in (0, 1)]
    assert made == [1, 3] and not t.cards("hand") and not t.cards("hand", 1)


def test_when_a_spell_card_is_cycled() -> None:
    name = new(
        "Test Tethers",
        "Draw two cards.\nCycling {1}\nWhen you cycle this card, you gain 2 life.",
        "Instant",
    )
    t = Known(["Opt"], [name])
    t.activate(name)
    assert t.life()[0] == 22 and len(t.cards("hand")) == 1
    t = Known(["Opt"], [name])
    t.cast(name)
    assert t.life()[0] == 20 and len(t.cards("hand")) == 2


def test_hand_and_graveyard_shuffled_in() -> None:
    name = new(
        "Test Twister",
        "Each player shuffles their hand and graveyard into their library, then draws seven cards.",
    )
    t = Known([], [name, "Shock"], their_graveyard=["Opt"] * 3)
    t.cast(name)
    assert len(t.cards("hand")) == 7 and t.names("graveyard") == [name]
    assert t.names("graveyard", 1) == [] and t.size_of(1) == len(REST) + 3 - 7


def test_from_hand_or_graveyard() -> None:
    name = new(
        "Test Slayer",
        "You may put a creature card from your hand or graveyard onto the battlefield.",
    )
    for where in (
        {"hand": [name, "Runeclaw Bear"]},
        {"hand": [name], "graveyard": ["Runeclaw Bear"]},
    ):
        t = Known(**where)
        t.cast(name, "Runeclaw Bear")
        assert "Runeclaw Bear" in t.names("battlefield")


def test_the_rest_after_casting_one() -> None:
    name = new(
        "Test Hierophant",
        "Look at the top three cards of your library. You may cast a creature spell from among "
        "them without paying its mana cost. Put the rest into your graveyard.",
    )
    t = Known(["Shock", "Runeclaw Bear", "Opt"], [name])
    t.cast(name, "Runeclaw Bear")
    assert "Runeclaw Bear" in t.names("battlefield")
    assert t.names("graveyard") == ["Opt", "Shock", name] and t.size_of() == len(REST)
    t = Known(["Shock", "Runeclaw Bear", "Opt"], [name])
    t.cast(name, yes=False)
    assert t.names("graveyard")[-1] == name and t.size_of() == len(REST)


# ---- Later, and what has been moved since ----

KILL = ("Test Kill", "Destroy target creature.", "Instant")


def test_back_to_the_hand_at_the_end() -> None:
    """[CR 603.7c]"""
    name = new(
        "Test Deploy",
        "You may put a creature card from your hand onto the battlefield. At the beginning of the "
        "next end step, return that creature to your hand.",
    )
    t = Known([], [name, "Runeclaw Bear"])
    t.cast(name, "Runeclaw Bear")
    assert t.names() == ["Runeclaw Bear"]
    t.to("End")
    assert t.names() == [] and t.names("hand") == ["Runeclaw Bear"]
    # It is another object if it has died before.
    kill = new(*KILL)
    t = Known([], [name, "Runeclaw Bear", kill])
    t.cast(name, "Runeclaw Bear")
    t.cast(kill, "Runeclaw Bear")
    t.to("End")
    assert t.names("hand") == [] and "Runeclaw Bear" in t.names("graveyard")


def test_those_that_are_left_are_exiled() -> None:
    name = new(
        "Test Rally",
        "Return each creature card from your graveyard to the battlefield. Exile those creatures "
        "at the beginning of the next end step.",
    )
    kill = new(*KILL)
    t = Known([], [name, kill], graveyard=["Runeclaw Bear", "Goblin Piker"])
    t.cast(name)
    t.cast(kill, "Goblin Piker")
    t.to("End")
    assert t.names("exile") == ["Runeclaw Bear"] and "Goblin Piker" in t.names("graveyard")


def test_returns_what_died_later() -> None:
    name = new(
        "Test Rose",
        "Whenever another creature you control dies, return that card to the battlefield under "
        "your control at the beginning of the next end step.",
        "Enchantment",
    )
    kill = new(*KILL)
    t = Known([], [kill], [name, "Runeclaw Bear"])
    t.cast(kill, "Runeclaw Bear")
    assert t.names() == [name]
    t.to("End")
    assert t.names() == ["Runeclaw Bear", name]


def test_an_aura_returns_itself_or_what_it_enchanted() -> None:
    """[CR 400.7f]"""
    kill = new(*KILL)
    when = "Enchant creature\nWhen enchanted creature dies, "
    aura = new("Test Rancor", when + "return this card to its owner's hand.", "Enchantment — Aura")
    t = Known([], [aura, kill], ["Runeclaw Bear"])
    t.cast(aura, "Runeclaw Bear")
    t.cast(kill, "Runeclaw Bear")
    assert t.names("hand") == [aura]
    aura = new(
        "Test Demise",
        when + "return that card to the battlefield under your control.",
        "Enchantment — Aura",
    )
    t = Known([], [aura, kill], [], ["Runeclaw Bear"])
    t.cast(aura, "Runeclaw Bear")
    t.cast(kill, "Runeclaw Bear")
    assert t.names() == ["Runeclaw Bear"] and t.names(player=1) == []


def test_exiles_itself_and_returns() -> None:
    name = new(
        "Test Skitter",
        "Whenever another creature enters, exile this creature. Return this creature to the "
        "battlefield under its owner's control at the beginning of the next end step.",
        "Creature",
    )
    t = Known([], ["Runeclaw Bear"], [name])
    t.cast("Runeclaw Bear")
    assert t.names("exile") == [name]
    t.to("End")
    assert name in t.names()


def test_your_next_upkeep_is_not_theirs() -> None:
    name = new(
        "Test Titan",
        "When this creature dies, return it to the battlefield at the beginning of your next upkeep.",
        "Creature",
    )
    kill = new(*KILL)
    t = Known([], [kill], [name])
    t.cast(kill, name)
    t.to("End")
    t.to("Draw")
    assert t.names() == []
    t.to("End")
    t.to("Draw")
    assert t.names() == [name]


def test_what_is_done_to_a_card_that_was_moved() -> None:
    """It is another object by then. [CR 400.7]"""
    name = new(
        "Test Race",
        "You may put an artifact card from your hand onto the battlefield. That artifact gains haste.",
    )
    t = Known([], [name, "Memnite"])
    t.cast(name, "Memnite")
    assert t.keywords("Memnite") == {"Haste"}
    name = new(
        "Test Iteration",
        "Look at the top three cards of your library. Put one of them into your hand, put one of "
        "them on the bottom of your library, and exile one of them. You may play the exiled card "
        "this turn.",
    )
    t = Known(["Shock", "Runeclaw Bear", "Forest"], [name])
    t.cast(name, "Shock", "Runeclaw Bear", "Forest")
    d = t.game.decision
    assert d and isinstance(d.kind, T.ChooseOne)
    assert any(isinstance(o, T.PlayLand) for o in d.kind.options)


def test_when_you_do_is_about_then() -> None:
    ron = meaning(
        "When this creature enters, put a creature card from your hand onto the battlefield. At "
        "the beginning of the next end step, put it on the bottom of your library. When you do, "
        "draw a card.",
        "Creature",
    )
    assert ron.index("Delayed(") < ron.index("to: Library") < ron.index("Reflexive(")
    assert "Draw(" in ron[ron.index("Reflexive(") :]


def test_what_you_may_do_later_is_decided_then() -> None:
    ron = meaning(
        "Whenever another creature dies, you may return it to its owner's hand at the beginning "
        "of the next end step.",
        "Creature",
    )
    assert re.search(r"Delayed\(ability: .*effects: \[May\(then: \[Move\(what: Slot", ron)


def test_when_you_discard_a_card_like_that() -> None:
    """[CR 603.12]"""
    name = new(
        "Test Frye",
        "Discard a card. When you discard a creature card this way, target creature gets +2/+2 "
        "until end of turn.",
    )
    t = Known([], [name, "Runeclaw Bear"], ["Memnite"])
    t.cast(name, "Memnite")
    assert t.size("Memnite") == (3, 3)
    t = Known([], [name, "Shock"], ["Memnite"])
    t.cast(name)
    assert t.size("Memnite") == (1, 1)


# ---- Searches of several zones ----


def test_library_and_or_graveyard() -> None:
    name = new(
        "Test Finder",
        "Search your library and/or graveyard for a card named Runeclaw Bear, reveal it, and put "
        "it into your hand. If you search your library this way, shuffle.",
    )
    for top, graveyard in ((["Runeclaw Bear"], []), ([], ["Runeclaw Bear"])):
        for word, where in enumerate(("library", "graveyard")):
            t = Known(top, [name], graveyard=graveyard)
            t.word, t.all_of_them = word, True
            t.cast(name)
            found = bool(top) if where == "library" else bool(graveyard)
            assert t.names("hand") == (["Runeclaw Bear"] if found else [])


def test_all_cards_with_the_name_of_a_countered_spell() -> None:
    name = new(
        "Test Bore",
        "Counter target spell. Search its controller's graveyard, hand, and library for all cards "
        "with the same name as that spell and exile them. Then that player shuffles.",
        "Instant",
    )
    t = Known(
        ["Shock"],
        [name],
        their_top=["Shock", "Runeclaw Bear"],
        their_hand=["Shock", "Shock"],
        their_graveyard=["Memnite"],
    )
    t.game.submit(T.Choose(0))
    theirs = t.options(T.Cast, "Shock")
    t.game.submit(T.Choose(theirs[0]))
    while (d := t.game.decision) and d.reason != "Priority":
        t.answer([OPPONENT], True, False)
    t.game.submit(T.Choose(0))
    t.all_of_them = True
    t.cast(name)
    assert t.names("exile", 1) == ["Shock"] * 3 and t.names("exile") == []
    assert t.names("graveyard", 1) == ["Memnite"] and t.life() == (20, 20)


def test_more_if_something_is_so() -> None:
    """What was found is spoken of in either case."""
    name = new(
        "Test Triumph",
        "Search your library for up to two basic Forest cards. If you control a creature, instead "
        "search your library for up to three land cards. Reveal those cards, put them into your "
        "hand, then shuffle.",
    )
    for mine, n in (([], 1), (["Memnite"], 3)):
        t = Known(["Forest", "Mountain", "Plains"], [name], mine)
        t.cast(name, *["Forest", "Mountain", "Plains"][:n])
        assert len(t.cards("hand")) == n


# ---- Hands, wishes, and the next draw ----


def test_a_new_hand_as_large_as_the_old() -> None:
    name = new(
        "Test Whirlpool",
        "Each player shuffles the cards from their hand into their library, then draws that many "
        "cards.",
    )
    t = Known([], [name, "Shock"], their_hand=["Shock", "Shock", "Shock"])
    t.cast(name)
    assert (len(t.cards("hand")), len(t.cards("hand", 1))) == (1, 3)
    assert (t.size_of(), t.size_of(1)) == (len(REST), len(REST))


def test_one_of_those_that_were_drawn_is_discarded() -> None:
    name = new("Test Sift", "Draw two cards, then discard one of them.")
    t = Known(["Memnite", "Forest"], [name, "Shock"])
    t.cast(name, "Memnite")
    assert sorted(c.name for c in t.cards("hand")) == ["Forest", "Shock"]
    assert t.names("graveyard") == ["Memnite", name]
    # Not a card that was in the hand before.
    t = Known(["Memnite", "Forest"], [name, "Shock"])
    with pytest.raises(AssertionError):
        t.cast(name, "Shock")


def test_a_card_from_outside_the_game() -> None:
    """[CR 400.11]"""
    ron = meaning(
        "You may reveal an instant card you own from outside the game and put it into your hand."
    )
    assert "Choose(from: [In(Outside), OwnedBy(You), Type(Instant)], min: N(0)" in ron
    assert ron.index("Reveal(") < ron.index("to: Hand")
    assert "min: N(0)" not in meaning(
        "Put a creature card you own from outside the game into your hand."
    )


def test_instead_of_the_next_draw() -> None:
    """[CR 614.11]"""
    name = new(
        "Test Words",
        "The next time you would draw a card this turn, you gain 3 life instead.",
        "Instant",
    )
    t = Known([], [name, look(2)])
    t.cast(name)
    t.cast(look(2), T.Player(0))
    assert t.life() == (23, 20) and len(t.cards("hand")) == 1


def test_whose_it_was() -> None:
    """[CR 608.2h]"""
    name = new(
        "Test Cleansing",
        "Destroy target creature. If you controlled that permanent, draw a card.",
    )
    for mine, theirs, n in ((["Memnite"], [], 1), ([], ["Memnite"], 0)):
        t = Known([], [name], mine, theirs)
        t.cast(name, "Memnite")
        assert len(t.cards("hand")) == n and t.names() + t.names(player=1) == []


def test_as_many_as_are_missing() -> None:
    name = new(
        "Test Monument",
        "At the beginning of your end step, if you have fewer than three cards in hand, draw "
        "cards equal to the difference.",
        "Enchantment",
    )
    for hand, n in ((["Shock"], 3), (["Shock"] * 4, 4)):
        t = Known([], hand, [name])
        t.to("End")
        assert len(t.cards("hand")) == n


def test_the_turn_ends() -> None:
    """[CR 725.1]"""
    name = new("Test Stop", "End the turn.", "Instant")
    t = Known([], [name, "Shock"])
    t.cast(name)
    # The spell is exiled as it resolves.
    assert t.names("exile") == [name] and t.game.observe(0).step in ("Cleanup", "Upkeep")


def test_for_each_card_discarded() -> None:
    name = new(
        "Test Outburst",
        "Discard any number of cards, then draw a card for each card discarded this way.",
    )
    t = Known([], [name, "Shock", "Memnite"])
    t.cast(name, "Shock", "Memnite")
    assert [c.name for c in t.cards("hand")] == ["Island", "Island"]


def test_one_or_two_targets() -> None:
    name = new(
        "Test Pair", "Return one or two target creature cards from your graveyard to your hand."
    )
    t = Known([], [name], graveyard=["Memnite", "Runeclaw Bear", "Shock"])
    t.cast(name, "Memnite", "Runeclaw Bear")
    assert sorted(t.names("hand")) == ["Memnite", "Runeclaw Bear"]
    assert not Known([], [name], graveyard=["Shock"]).options(T.Cast, name)


def test_back_with_a_counter() -> None:
    """[CR 122.1h]"""
    name = new(
        "Test Finality",
        "{2}: Return this card from your graveyard to the battlefield tapped with a finality "
        "counter on it.",
        "Creature — Bear",
    )
    t = Known([], [], graveyard=[name])
    t.activate(name)
    assert t.the(name).tapped
    shot = new("Test Shot", "Destroy target creature.", "Instant")
    t = Known([], [shot], graveyard=[name])
    t.activate(name)
    t.cast(shot, name)
    assert t.names("exile") == [name]


def test_if_it_stays_where_it_is() -> None:
    name = new(
        "Test Explore",
        "Look at the top card of your library. If it's a land card, you may put it onto the "
        "battlefield. If you don't put the card onto the battlefield, put it into your hand.",
    )
    t = Known(["Shock"], [name])
    t.cast(name)
    assert t.names("hand") == ["Shock"]
    t = Known(["Forest"], [name])
    n = len(t.cards())
    t.cast(name, yes=False)
    assert [c.name for c in t.cards("hand")] == ["Forest"] and len(t.cards()) == n
    t = Known(["Forest"], [name])
    t.cast(name)
    assert t.cards("hand") == [] and len(t.cards()) == n + 1


# ---- What is said of a card right after ----


def test_if_it_is_not_cast() -> None:
    name = new(
        "Test Torch",
        "Exile the top card of your library. You may cast that card. If you don't, Test Torch "
        "deals 2 damage to each opponent.",
    )
    t = Known(["Memnite"], [name])
    t.cast(name, "Memnite")
    assert t.names() == ["Memnite"] and t.life() == (20, 20)
    t = Known(["Memnite"], [name])
    t.cast(name, yes=False)
    assert t.names() == [] and t.names("exile") == ["Memnite"] and t.life() == (20, 18)
    # A land can't be cast.
    t = Known(["Forest"], [name])
    t.cast(name)
    assert len(t.cards("exile")) == 1 and t.life() == (20, 18)


def test_cast_if_it_costs_little() -> None:
    name = new(
        "Test Breach",
        "Exile cards from the top of your library until you exile a nonland card. You may cast it "
        "without paying its mana cost if that spell's mana value is 2 or less. If you don't, put "
        "that card into your hand.",
    )
    t = Known(["Forest", "Runeclaw Bear"], [name])
    t.cast(name, "Runeclaw Bear")
    assert t.names() == ["Runeclaw Bear"] and t.names("hand") == []
    t = Known(["Forest", "Hill Giant"], [name])
    t.cast(name)
    assert t.names() == [] and t.names("hand") == ["Hill Giant"]
    assert [c.name for c in t.cards("exile")] == ["Forest"]


def test_its_controller_may_search() -> None:
    name = new(
        "Test Trophy",
        "Destroy target creature. Its controller may search their library for a basic land card, "
        "put it onto the battlefield, then shuffle.",
    )
    for yes in (True, False):
        t = Known([], [name], theirs=["Memnite"])
        n = len(t.cards(player=1))
        t.all_of_them = True
        t.cast(name, "Memnite", yes=yes)
        # One less creature, and perhaps one more land, which is theirs.
        assert len(t.cards(player=1)) == n - 1 + yes
        assert t.names(player=1) == [] and t.size_of() == len(REST)


def test_each_player_exiles_until() -> None:
    name = new(
        "Test Etali",
        "Each player exiles cards from the top of their library until they exile a nonland card. "
        "You may cast any number of spells from among the nonland cards exiled this way without "
        "paying their mana costs.",
    )
    t = Known(["Forest", "Memnite"], [name], their_top=["Runeclaw Bear", "Shock"])
    t.cast(name, "Memnite", "Runeclaw Bear")
    assert t.names() == ["Memnite", "Runeclaw Bear"]
    assert t.size_of(1) == len(REST) + 1 and t.size_of() == len(REST)


def test_away_for_good() -> None:
    """[CR 614.6]"""
    name = new(
        "Test Encore",
        "Return target creature card from your graveyard to the battlefield. If that creature "
        "would leave the battlefield, exile it instead of putting it anywhere else.",
    )
    shot = new("Test Shot", "Destroy target creature.", "Instant")
    t = Known([], [name, shot], graveyard=["Memnite"])
    t.cast(name, "Memnite")
    t.cast(shot, "Memnite")
    assert t.names("exile") == ["Memnite"] and t.names("graveyard") == [name, shot]


def test_only_an_enchantment() -> None:
    """[CR 205.1a]"""
    name = new(
        "Test Enduring",
        "When this creature dies, if it was a creature, return it to the battlefield under its "
        "owner's control. It's an enchantment.",
        "Enchantment Creature — Bear",
    )
    shot = new("Test Shot", "Destroy target creature.", "Instant")
    t = Known([], [shot, shot], [name])
    t.cast(shot, name)
    assert t.the(name).types == {"Enchantment"}
    assert not t.options(T.Cast, shot)


def test_when_it_is_sacrificed() -> None:
    """[CR 603.12]"""
    name = new(
        "Test Overlook",
        "When this land enters, sacrifice it. When you do, search your library for a basic Swamp, "
        "Mountain, or Forest card, put it onto the battlefield tapped, then shuffle and you gain 1 "
        "life.",
        "Land",
        mana_cost="",
    )
    t = Known(["Swamp"], [name])
    n = len(t.cards())
    t.all_of_them = True
    t.land(name)
    assert t.names("graveyard") == [name] and len(t.cards()) == n + 1 and t.life() == (21, 20)


def test_put_where_it_belongs() -> None:
    name = new(
        "Test Charm",
        "Search your library for a creature or land card and reveal it. Put it onto the "
        "battlefield tapped if it's a land card. Otherwise, put it into your hand. Then shuffle.",
    )
    for card_, there in (("Swamp", True), ("Memnite", False)):
        t = Known([card_], [name])
        n = len(t.cards())
        t.cast(name, card_)
        assert len(t.cards()) == n + there and len(t.cards("hand")) == (not there)
    # It is still the same card once the library has been shuffled.
    name = new(
        "Test Inventor",
        "Search your library for an artifact card, reveal it, then shuffle. Put that card into "
        "your hand if you control a creature. Otherwise, put that card on top of your library.",
    )
    t = Known(["Shock", "Memnite", "Shock"], [name], ["Runeclaw Bear"])
    t.cast(name, "Memnite")
    assert t.names("hand") == ["Memnite"]
    t = Known(["Shock", "Memnite", "Shock"], [name, look(1)])
    t.cast(name, "Memnite")
    t.cast(look(1), T.Player(0))
    assert t.names("hand") == ["Memnite"]


def test_each_mills_as_many_as_they_have() -> None:
    """Another number for each of them, all at once. [CR 101.4, 608.2e]"""
    text = "Each player mills cards equal to the number of cards in their hand."
    name = new("Test Flood", text)
    t = Known([], [name, "Shock"], their_hand=["Shock"] * 3)
    before = t.size_of(), t.size_of(1)
    t.cast(name)
    assert (before[0] - t.size_of(), before[1] - t.size_of(1)) == (1, 3)


def test_a_card_that_the_effect_finds() -> None:
    """ "That card" isn't what the cost was paid with."""
    ron = meaning(
        "Sacrifice a creature: Exile the top card of your library. You may play that card this "
        "turn.",
        "Artifact",
    )
    assert 'MayPlay(what: Slot("it"))' in ron
    with pytest.raises(Refused):
        meaning("Sacrifice a creature: Exile that card.", "Artifact")
