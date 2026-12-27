"""What several players do: they choose one after the other, and then it happens all at once.

What is expected here was written from the text and the rules, not from the definitions.
"""

import re
from collections.abc import Callable
from typing import Any

import pytest
from test_library import Table
from test_rules_unless import meaning, new

import mtg_sim.types as T
from mtg_cards import Refused

SEEN = "Whenever another creature dies, you gain 1 life."


def watched(t: Table, name: str, answer: Callable[[Any], Any]) -> list[tuple[int, Any]]:
    """Cast it, answer each question with this, and list who was asked and what they saw: how many
    cards are in each hand, and whose creatures there are."""
    seen: list[tuple[int, Any]] = []
    t.game.submit(T.Choose(t.options(T.Cast, name)[0]))
    while (d := t.game.decision) and (d.reason != "Priority" or t.game.observe(0).stack):
        if d.reason == "Priority":
            t.game.submit(T.Choose(0))
        elif isinstance(d.kind, T.SelectObjects | T.AskYesNo):
            creatures = [n for p in (0, 1) for n in t.names(player=p)]
            view = t.game.observe(d.player).players
            seen.append((d.player, ([p.hand_size for p in view], creatures)))
            t.game.submit(answer(d.kind))
        else:
            t.answer([], True, False)
    return seen


# ---- Together ----


def test_what_dies_together_is_seen() -> None:
    """[CR 101.4]: the creature that sees others die dies with the other player's."""
    name = new(
        "Test Halving", "Each player sacrifices half the creatures they control, rounded up."
    )
    watcher = new("Test Mourner", SEEN, "Creature — Human")
    t = Table([watcher], [name], theirs=["Runeclaw Bear"])
    t.cast(name)
    assert t.names() == [] and t.names(player=1) == []
    assert t.life() == (21, 20)


def test_what_is_offered_is_done_together() -> None:
    name = new(
        "Test Toll", "Each player may sacrifice a creature. Each player who does draws a card."
    )
    watcher = new("Test Mourner", SEEN, "Creature — Human")
    t = Table([watcher], [name], theirs=["Runeclaw Bear"])
    t.cast(name)
    assert (t.life(), t.drawn(), t.drawn(1)) == ((21, 20), 1, 1)
    # Who doesn't want to keeps the creature and gets nothing.
    t = Table([watcher], [name], theirs=["Runeclaw Bear"])
    t.cast(name, yes=False)
    assert t.names() == [watcher] and t.names(player=1) == ["Runeclaw Bear"]
    assert (t.life(), t.drawn(), t.drawn(1)) == ((20, 20), 0, 0)


def test_nobody_has_discarded_when_the_next_one_chooses() -> None:
    """Flux: what each discards is chosen first, and then all discard, and then all draw."""
    name = new("Test Flux", "Each player discards any number of cards, then draws that many cards.")
    t = Table([], [name, "Forest", "Forest"], their_hand=["Plains"] * 3)
    seen = watched(t, name, lambda k: T.Select(k.candidates[:2]))
    # Each is asked for the cards, and then for their order in the graveyard. [CR 404.3]
    assert seen == [(p, ([2, 3], [])) for p in (0, 1, 0, 1)]
    assert (t.drawn(), t.drawn(1)) == (2, 2)
    assert (len(t.cards("graveyard")), len(t.cards("graveyard", 1))) == (3, 2)


@pytest.mark.parametrize(
    ("theirs", "hand", "picks", "yes", "left"),
    [
        (["Runeclaw Bear"], ["Forest"], ["Runeclaw Bear"], True, (20, 0, 1)),
        (["Runeclaw Bear"], ["Forest"], ["Forest"], True, (20, 1, 0)),
        (["Runeclaw Bear"], ["Forest"], [], False, (17, 1, 1)),
        # With nothing to give there is no choice.
        ([], [], [], True, (17, 0, 0)),
    ],
)
def test_one_or_the_other_or_pay_for_it(
    theirs: list[str], hand: list[str], picks: list[str], yes: bool, left: tuple[int, int, int]
) -> None:
    """Perforating Artist."""
    name = new(
        "Test Artist",
        "Each opponent loses 3 life unless that player sacrifices a nonland permanent of their "
        "choice or discards a card.",
    )
    t = Table([], [name], theirs=theirs, their_hand=hand)
    t.cast(name, *picks, yes=yes)
    now = t.game.observe(1).players[1]
    assert (now.life, len(t.names(player=1)), now.hand_size) == left


def test_if_no_one_does() -> None:
    name = new("Test Dare", "Any player may sacrifice a creature. If no one does, you gain 5 life.")
    for yes, life in (True, 20), (False, 25):
        t = Table([], [name], theirs=["Runeclaw Bear"])
        t.cast(name, yes=yes)
        assert t.life() == (life, 20)


def test_those_who_pay_do_it_together() -> None:
    """Prowling Pangolin: the creature that sees others die is given up first, but not before the
    other player has given up theirs."""
    name = new(
        "Test Pangolin", "Any player may sacrifice a creature. If a player does, draw a card."
    )
    watcher = new("Test Mourner", SEEN, "Creature — Human")
    t = Table([watcher], [name], theirs=["Runeclaw Bear"])
    t.cast(name)
    assert t.names() == [] and t.names(player=1) == []
    assert (t.life(), t.drawn()) == ((21, 20), 1)


def test_exiled_from_a_graveyard() -> None:
    """Carrion Rats."""
    name = new(
        "Test Carrion",
        "Any player may exile a card from their graveyard. If a player does, you gain 4 life.",
    )
    for graveyard, yes, now in (["Forest"], True, 24), (["Forest"], False, 20), ([], True, 20):
        t = Table([], [name], graveyard=graveyard)
        t.cast(name, yes=yes)
        assert t.life() == (now, 20)
        assert len(t.cards("exile")) == (now == 24)


def test_who_took_the_counters() -> None:
    """Orzhov Advokist: only who has put them there can't attack."""
    name = new(
        "Test Offering",
        "Each player may put two +1/+1 counters on a creature they control. If a player does, "
        "creatures that player controls can't attack you or planeswalkers you control until your "
        "next turn.",
    )
    for yes, size in (True, (4, 4)), (False, (2, 2)):
        t = Table([], [name], theirs=["Runeclaw Bear"])
        t.cast(name, yes=yes)
        assert t.size("Runeclaw Bear") == size
        may_attack = False
        for _ in range(60):
            d, view = t.game.decision, t.game.observe(0)
            if d is None or view.active == 1 and view.step in ("PostcombatMain", "End"):
                break
            if isinstance(d.kind, T.DeclareAttackers) and d.player == 1:
                may_attack = bool(d.kind.pairs)
            t.game.submit(T.Choose(0)) if d.reason == "Priority" else t.answer([], True, False)
        assert may_attack is not yes


@pytest.mark.parametrize(
    "text",
    [
        "Each player loses life equal to the number of cards in their hand.",
        "Each player reveals the top card of their library, loses life equal to that card's mana "
        "value, then puts it into their hand.",
        "Test Card deals damage to each player equal to the number of nonbasic lands that player "
        "controls.",
    ],
)
def test_all_lose_life_at_once(text: str) -> None:
    """Duskmantle Seer: one loss of life for all, of a different size for each."""
    ron = meaning(text)
    assert re.search(r"LoseLife\(who: Players|Damage\(to: Players", ron) and "ForEach" not in ron


def test_another_amount_for_each() -> None:
    name = new(
        "Test Storm",
        "Test Storm deals damage to each player equal to the number of creatures they control.",
    )
    t = Table(["Runeclaw Bear"], [name], theirs=["Runeclaw Bear", "Centaur Courser"])
    t.cast(name)
    assert t.life() == (19, 18)


def test_counters_come_together() -> None:
    """Orzhov Advokist: the second player chooses before the first one's creature has grown."""
    name = new(
        "Test Advokist",
        "Each player chooses a creature they control and puts a +1/+1 counter on it.",
    )
    t = Table(["Runeclaw Bear"], [name], theirs=["Centaur Courser"])
    t.cast(name)
    assert (t.size("Runeclaw Bear"), t.size("Centaur Courser")) == ((3, 3), (4, 4))
    ron = meaning("Each player chooses a creature they control and puts a +1/+1 counter on it.")
    assert ron.count("PutCounters") == 1 and ron.index("PutCounters") > ron.index("Note(")


def test_who_cant() -> None:
    """Only who had nothing to sacrifice loses life, and after all have sacrificed."""
    name = new("Test Cant", "Each player sacrifices a creature. If they can't, they lose 3 life.")
    t = Table([], [name], theirs=["Runeclaw Bear"])
    t.cast(name)
    assert (t.names(player=1), t.life()) == ([], (17, 20))


# ---- Who can't draw ----


@pytest.mark.parametrize("stopped", [False, True])
def test_who_cant_draw_isnt_asked(stopped: bool) -> None:
    """[CR 121.3]: who can't draw can't choose to, and so isn't one of those who did."""
    name = new(
        "Test Offer", "Each opponent may draw a card. For each opponent who does, you gain 2 life."
    )
    stop = new("Test Silence", "Players can't draw cards.", "Enchantment")
    t = Table([stop] if stopped else [], [name])
    seen = watched(t, name, lambda k: T.YesNo(True))
    assert [p for p, _ in seen] == ([] if stopped else [1])
    assert (t.drawn(1), t.life()[0]) == ((0, 20) if stopped else (1, 22))


def test_only_who_really_drew() -> None:
    """Kwain, Itinerant Meddler."""
    name = new(
        "Test Kwain",
        "Each player may draw a card, then each player who drew a card this way gains 1 life.",
    )
    stop = new("Test Silence", "Players can't draw cards.", "Enchantment")
    for mine, yes, life in ([], True, (21, 21)), ([], False, (20, 20)), ([stop], True, (20, 20)):
        t = Table(mine, [name])
        t.cast(name, yes=yes)
        assert t.life() == life


# ---- Two, or none ----


@pytest.mark.parametrize(
    ("hand", "yes", "put"),
    [
        (["Runeclaw Bear", "Centaur Courser"], True, 2),
        (["Runeclaw Bear", "Centaur Courser"], False, 0),
    ],
)
def test_two_or_none(hand: list[str], yes: bool, put: int) -> None:
    """[CR 608.2d]: "you may" is about both of them; one of two isn't offered."""
    name = new("Test Pair", "You may put two creature cards from your hand onto the battlefield.")
    t = Table([], [name, *hand])

    def answer(k: Any) -> Any:
        if isinstance(k, T.AskYesNo):
            return T.YesNo(yes)
        assert (k.min, k.max) == (2, 2)
        return T.Select(k.candidates[:2])

    watched(t, name, answer)
    assert len(t.names()) == put


# ---- This way ----


def test_all_that_were_discarded() -> None:
    name = new("Test Tally", "Discard two cards. You gain 1 life for each card discarded this way.")
    t = Table([], [name, "Forest", "Forest", "Forest"])
    t.cast(name)
    assert t.life() == (22, 20)


@pytest.mark.parametrize(
    "text",
    [
        # Those of both, and not only of the last one.
        "Discard a card. Each player discards a card. "
        "You gain 1 life for each card discarded this way.",
        # Another number for each of them, all at once.
        "Each player creates a 1/1 green Cat creature token for each untapped Forest they control.",
        "Each opponent mills cards equal to the number of cards in their hand.",
        # Two can choose the same one, which then gets two counters.
        "Each player chooses a nonland permanent and puts a doom counter on it.",
        # Who scries?
        "Each opponent may sacrifice a creature and scry 2.",
    ],
)
def test_what_is_refused(text: str) -> None:
    with pytest.raises(Refused):
        meaning(text)


# ---- One quality or the other ----


def test_black_or_artifact() -> None:
    """Soldevi Adnate: a creature that is black, or an artifact, or both."""
    name = new("Test Adnate", "Destroy target black or artifact creature.")
    t = Table([], [name], theirs=["Runeclaw Bear", "Ornithopter", "Vampire Nighthawk"])
    t.game.submit(T.Choose(t.options(T.Cast, name)[0]))
    offered: list[str] = []
    while (d := t.game.decision) and not offered:
        if isinstance(d.kind, T.SelectObjects):
            offered = sorted(c.name for c in t.cards(player=1) if c.id in d.kind.candidates)
        else:
            t.answer([], True, False)
    assert offered == ["Ornithopter", "Vampire Nighthawk"]


# ---- Written as one after the other ----


@pytest.mark.parametrize(
    ("text", "life"),
    [
        ("Each player's life total becomes the number of creatures they control.", (1, 2)),
        ("Each opponent loses half their life, rounded up.", (20, 10)),
    ],
)
def test_life_of_all_at_once(text: str, life: tuple[int, int]) -> None:
    name = new(f"Test {text[5:20]}", text)
    assert "ForEach" not in meaning(text)
    t = Table(["Runeclaw Bear"], [name], theirs=["Runeclaw Bear", "Centaur Courser"])
    t.cast(name)
    assert t.life() == life


def test_all_have_chosen_what_they_discard() -> None:
    """Pox Plague: the second player doesn't see yet what the first one's hand has lost."""
    name = new(
        "Test Pox",
        "Each player loses half their life, then discards half the cards in their hand, then "
        "sacrifices half the permanents they control of their choice. Round down each time.",
    )
    t = Table([], [name, *["Forest"] * 4], their_hand=["Plains"] * 5)
    seen = watched(t, name, lambda k: T.Select(k.candidates[: k.min]))
    assert seen[:2] == [(0, ([4, 5], [])), (1, ([4, 5], []))]
    assert (len(t.cards("hand")), len(t.cards("hand", 1))) == (2, 3)
    assert t.life() == (10, 10)


def test_done_once_whoever_wants_it() -> None:
    """Distant Memories."""
    name = new(
        "Test Memories",
        "Search your library for a card, exile it, then shuffle. Any opponent may have you put "
        "that card into your hand. If no player does, you draw three cards.",
    )
    for yes, hand, exiled in (True, 1, 0), (False, 3, 1):
        t = Table([], [name])
        t.cast(name, "Forest", yes=yes)
        assert (len(t.cards("hand")), len(t.cards("exile"))) == (hand, exiled)


def test_a_card_for_each_who_wants_it() -> None:
    """Development, for which each of the times counts by itself."""
    name = new(
        "Test Development",
        "Create a 3/1 red Goblin creature token unless any opponent has you draw a card. "
        "Repeat this process two more times.",
    )
    for yes, drawn, tokens in (True, 3, 0), (False, 0, 3):
        t = Table([], [name])
        t.cast(name, yes=yes)
        assert (t.drawn(), len(t.names())) == (drawn, tokens)
    # Nobody can have you draw a card if you can't.
    t = Table([new("Test Silence", "Players can't draw cards.", "Enchantment")], [name])
    t.cast(name)
    assert len(t.names()) == 4
    # Only the first time.
    t, asked = Table([], [name]), []

    def first(k: Any) -> Any:
        asked.append(k)
        return T.YesNo(len(asked) == 1)

    watched(t, name, first)
    assert (len(asked), t.drawn(), len(t.names())) == (3, 1, 2)


def test_all_sacrifice_at_once() -> None:
    """Pox: the creature that sees others die is given up together with the other player's."""
    name = new(
        "Test Plague",
        "Each player loses a third of their life, then discards a third of the cards in their "
        "hand, then sacrifices a third of the creatures they control of their choice, then "
        "sacrifices a third of the lands they control of their choice. Round up each time.",
    )
    watcher = new("Test Mourner", SEEN, "Creature — Human")
    t = Table([watcher], [name, "Forest"], theirs=["Runeclaw Bear"])
    t.cast(name)
    assert t.names() == [] and t.names(player=1) == []
    assert t.life() == (20 - 7 + 1, 20 - 7)
    assert t.cards("hand") == []
    lands = [len(t.cards(player=p)) for p in (0, 1)]
    assert lands == [16, 16]
