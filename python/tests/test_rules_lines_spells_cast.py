"""More lines of single cards, in play.

What is expected here was written from the text and the rules, not from the definitions.
"""

from __future__ import annotations

from typing import Any

import pytest
from test_keywords_given import PARSER, new
from test_library import OPPONENT
from test_rules_choices import Mode, refused
from test_rules_instructions_in_play import ANGEL, BEARS, ELVES, GIANT, INSTANT, SHOCK, SOL, SORCERY
from test_rules_lines import Lines, line, one, tokens

from mtg_sim import types as T

PARSER.subtypes |= {"Assassin", "Aura", "Beast", "Eldrazi", "Forest", "Gnome", "Horror"}
PARSER.subtypes |= {
    "Liliana",
    "Mercenary",
    "Robot",
    "Rogue",
    "Soldier",
    "Spawn",
    "Spirit",
    "Squirrel",
    "Cat",
}

DREADMAW, GROWTH = "Colossal Dreadmaw", "Giant Growth"
ME = T.Player(0)


def around(t: Lines, step: str, *picks: Any, yes: bool = True) -> None:
    """Until this step of your next turn."""
    turn = t.game.observe(0).turn
    left = list(picks)
    for _ in range(600):
        view, d = t.game.observe(0), t.game.decision
        assert d
        if (
            view.turn >= turn + 2
            and view.step == step
            and d.reason == "Priority"
            and not view.stack
        ):
            assert not left, left
            return
        if d.reason == "Priority":
            t.game.submit(T.Choose(0))
        else:
            t.answer(left, yes, False)
    raise AssertionError(step)


# ---- Combat ----


def test_dragonhawk() -> None:
    hawk = one("Hawk", "Whenever ~ enters or attacks, exile the top X cards")
    t = Lines([DREADMAW], hand=[hawk], library={SHOCK: 30})
    t.cast(hawk)
    assert t.names("exile") == [SHOCK]
    t.to("End")
    assert t.life()[1] == 18


def test_nashi() -> None:
    nashi = one("Nashi", "Whenever ~ deals combat damage to a player, exile the top card of each")
    t = Lines([nashi], library={GIANT: 30})
    t.attack(nashi)
    [giant] = t.cards("exile")
    d = t.game.decision
    assert d and isinstance(d.kind, T.ChooseOne)
    [i] = [i for i, o in enumerate(d.kind.options) if getattr(o, "card", None) == giant.id]
    before = t.life()[0]
    t.game.submit(T.Choose(i))
    t.settle()
    assert GIANT in t.names() and t.life()[0] == before - 4


def test_gonti() -> None:
    gonti = one(
        "Gonti",
        "Whenever a creature deals combat damage to one of your opponents, its controller looks",
    )
    t = Lines([gonti])
    t.attack(gonti)
    assert t.game.observe(0).players[1].library_size == 39 and len(t.cards("exile", 1)) == 1


# ---- Whole turns ----


def test_chain_veil() -> None:
    veil = new(
        "Test Veil",
        line("At the beginning of your end step, if you didn't activate")
        + "\n"
        + line("{4}, {T}: For each planeswalker"),
        "Artifact",
    )
    onyx = new(
        "Test Chained Walker",
        "+1: You gain 1 life.",
        "Legendary Planeswalker — Liliana",
        loyalty="3",
    )
    t = Lines([veil])
    t.to("End")
    assert t.life()[0] == 18
    t = Lines([veil], hand=[onyx])
    t.cast(onyx)
    t.activate(onyx)
    assert not t.options(T.Activate, onyx)
    t.activate(veil)
    t.activate(onyx)
    assert not t.options(T.Activate, onyx) and t.life()[0] == 22
    t.to("End")
    assert t.life()[0] == 22


def test_tombs() -> None:
    tombs = new(
        "Test Tombs",
        line("At the beginning of your upkeep, put two eon")
        + "\n"
        + line("If you would draw a card while your library has no"),
        "Enchantment",
    )
    draw = new("Test One Card", "Draw a card.", SORCERY)
    t = Lines([tombs], hand=[draw, draw], graveyard=[BEARS], library={})
    t.cast(draw)
    assert BEARS in t.names() and t.game.decision
    t.cast(draw)
    assert t.game.decision is None
    t = Lines([tombs])
    around(t, "Upkeep")
    assert len(t.cards("graveyard")) == 2


# ---- Damage and life ----


def test_noncombat() -> None:
    niv = one(
        "Niv", "Whenever a source you control deals noncombat damage to an opponent, you draw"
    )
    burns = one(
        "Incinerator", "Whenever a source you control deals noncombat damage to an opponent, ~"
    )
    t = Lines([niv, burns], hand=[SHOCK], theirs=[BEARS])
    t.cast(SHOCK, OPPONENT, BEARS)
    assert t.drawn() == 2 and t.names(player=1) == []
    t.attack(niv)
    assert t.drawn() == 2


@pytest.mark.parametrize(("given", "life", "left"), [([], 17, [SHOCK]), ([SHOCK], 20, [])])
def test_onyx(given: list[str], life: int, left: list[str]) -> None:
    walker = one(
        "Onyx Late",
        "−8: Each opponent may discard a card",
        "Legendary Planeswalker — Liliana",
        loyalty="9",
    )
    t = Lines(hand=[walker], their_hand=[SHOCK])
    t.cast(walker)
    t.activate(walker, *given)
    # Seven times: one of them may be with the only card.
    assert t.life()[1] == (20 - 21 if not given else 20 - 18) and t.names("hand", 1) == left


def test_onyx_takes_the_greatest() -> None:
    walker = one(
        "Onyx Soon",
        "−3: Each opponent sacrifices a creature with the greatest",
        "Legendary Planeswalker — Liliana",
        loyalty="5",
    )
    t = Lines([DREADMAW], hand=[walker], theirs=[BEARS, GIANT])
    t.cast(walker)
    t.activate(walker)
    assert t.names(player=1) == [BEARS] and DREADMAW in t.names()


def test_sower() -> None:
    sower = new(
        "Test Sower",
        line("As ~ enters, choose two players")
        + "\n"
        + line("Whenever damage is dealt to one of the chosen"),
        "Creature — Bear",
    )
    t = Lines(hand=[sower, SHOCK])
    t.cast(sower)
    t.cast(SHOCK, OPPONENT)
    # Losing life isn't damage, so it ends there.
    assert t.life() == (18, 18)


# ---- Cards from elsewhere ----


def test_sunforger() -> None:
    forger = one(
        "Forger", "{R}{W}, Unattach ~: Search your library", "Artifact — Equipment", "Equip {1}\n"
    )
    t = Lines([forger, BEARS], library={SHOCK: 1, GROWTH: 9})
    assert not t.options(T.Activate, forger) or len(t.options(T.Activate, forger)) == 1
    t.activate(forger, BEARS)
    t.activate(forger, SHOCK, OPPONENT, nth=len(t.options(T.Activate, forger)) - 1)
    assert t.life()[1] == 18


@pytest.mark.parametrize(("top", "there"), [(GIANT, True), (SHOCK, False)])
def test_eladamri(top: str, there: bool) -> None:
    eladamri = one("Eladamri", "{G}, {T}, Tap two untapped creatures you control")
    t = Lines([eladamri, BEARS, ELVES], library={top: 30})
    t.activate(eladamri, Mode(1))
    assert (GIANT in t.names()) == there


def test_eladamri_from_hand() -> None:
    t = Lines(["Test Eladamri", BEARS, ELVES], hand=[ANGEL])
    t.activate("Test Eladamri", Mode(0), ANGEL)
    assert ANGEL in t.names() and t.names("hand") == []


@pytest.mark.parametrize(("top", "life"), [(SHOCK, 18), (GIANT, 20)])
def test_powerbalance(top: str, life: int) -> None:
    balance = one(
        "Power",
        "Whenever an opponent casts a spell, you may reveal the top card of your library. If you do, you",
        "Enchantment",
    )
    t = Lines([balance], their_hand=[SHOCK], library={top: 9}, active=1)
    while t.game.decision and t.game.decision.player != 1:
        t.game.submit(T.Choose(0))
    t.cast(SHOCK, OPPONENT, SHOCK, OPPONENT) if top == SHOCK else t.cast(SHOCK, OPPONENT)
    assert t.life()[1] == life - 2


def test_light_paws() -> None:
    paws = one("Paws", "Whenever an Aura you control enters, if you cast it")
    holy = new(
        "Test Holy",
        "Enchant creature\nEnchanted creature gets +1/+2.",
        "Enchantment — Aura",
        mana_cost="{W}{W}",
    )
    small = new(
        "Test Small",
        "Enchant creature\nEnchanted creature gets +2/+0.",
        "Enchantment — Aura",
        mana_cost="{W}",
    )
    t = Lines([paws], hand=[holy], library={small: 1, holy: 5})
    t.cast(holy, paws, small)
    assert t.size(paws) == (5, 4)


def test_manse() -> None:
    manse = one(
        "Manse", "return up to X target artifact and/or non-Aura", SORCERY, mana_cost="{X}{W}{U}"
    )
    for x, size in ((1, None), (6, (4, 4))):
        t = Lines(hand=[manse], graveyard=[SOL, "Mind Stone"])
        t.cast(manse, x, SOL)
        assert SOL in t.names() and "Mind Stone" in t.names("graveyard")
        assert (t.size(SOL) if size else None) == size


def test_ghost_vacuum() -> None:
    vacuum = new(
        "Test Vacuum",
        "{T}: Exile target card from a graveyard.\n"
        + line("{6}, {T}, Sacrifice ~: Put each creature card exiled"),
        "Artifact",
    )
    t = Lines([vacuum], graveyard=[DREADMAW])
    t.activate(vacuum, DREADMAW)
    around(t, "PrecombatMain")
    t.activate(vacuum, nth=len(t.options(T.Activate, vacuum)) - 1)
    maw = t.the(DREADMAW)
    assert (maw.power, maw.toughness, dict(maw.counters)) == (1, 1, {"flying": 1})
    assert "Spirit" in maw.subtypes and "Dinosaur" in maw.subtypes


def test_daredevil() -> None:
    devil = one("Devil", "When ~ enters, exile target instant or sorcery card from an opponent's")
    t = Lines(hand=[devil, SHOCK], their_hand=[GROWTH], theirs=[BEARS])
    t.start(SHOCK, BEARS)
    t.game.submit(T.Choose(0))  # The opponent can answer.
    d = t.game.decision
    assert d and d.player == 1
    t.cast(GROWTH, BEARS)
    t.cast(devil, GROWTH)
    [exiled] = t.cards("exile", 1)
    d = t.game.decision
    assert d and isinstance(d.kind, T.ChooseOne)
    [i] = [i for i, o in enumerate(d.kind.options) if getattr(o, "card", None) == exiled.id]
    t.game.submit(T.Choose(i))
    t.settle(devil)
    assert t.size(devil) == (5, 5) and t.names("exile", 1) == [GROWTH]


# ---- Counters, colors, tokens ----


def test_zellix() -> None:
    zellix = one("Zellix", "Whenever a player mills one or more creature cards")
    mill = new("Test Two Milled", "Target player mills two cards.", SORCERY)
    t = Lines([zellix], hand=[mill], library={BEARS: 9})
    t.cast(mill, ME)
    assert len(tokens(t)) == 1


def test_satoru() -> None:
    satoru = one("Satoru", "Whenever ~ and/or one or more other nontoken creatures")
    raise_ = new(
        "Test Raising",
        "Return target creature card from your graveyard to the battlefield.",
        SORCERY,
    )
    t = Lines([satoru], hand=[ELVES, raise_], graveyard=[BEARS])
    t.cast(ELVES)
    assert t.drawn() == 0
    t.cast(raise_, BEARS)
    assert t.drawn() == 1


def test_yuna() -> None:
    yuna = one("Yuna", "Whenever another permanent you control is put into a graveyard")
    grow = new("Test Grow", "Put two +1/+1 counters on target creature.", SORCERY)
    kill = new("Test Killing", "Destroy target creature.", INSTANT)
    t = Lines([yuna, BEARS, ELVES], hand=[grow, kill, kill])
    t.cast(kill, ELVES)
    t.cast(grow, BEARS)
    t.cast(kill, BEARS, yuna)
    assert t.size(yuna) == (4, 4)


def test_moved_counters() -> None:
    tidus = one("Tidus", "At the beginning of combat on your turn, you may move a counter")
    grow = new("Test Grow", "Put two +1/+1 counters on target creature.", SORCERY)
    t = Lines([tidus, BEARS, ELVES], hand=[grow])
    t.cast(grow, BEARS)
    t.to("BeginCombat", BEARS, ELVES)
    assert (t.size(BEARS), t.size(ELVES)) == ((3, 3), (2, 2))


def test_rejuvenator() -> None:
    rejuvenator = one("Rejuvenator", "When ~ dies, search your library for up to X basic")
    kill = new("Test Killing", "Destroy target creature.", INSTANT)
    t = Lines([rejuvenator], hand=[kill, GROWTH], library={"Forest": 9})
    lands = len([c for c in t.cards() if "Land" in c.types])
    t.cast(GROWTH, rejuvenator)
    t.cast(kill, rejuvenator, *["Forest"] * 5)
    assert len([c for c in t.cards() if "Land" in c.types]) == lands + 5


def test_gogo() -> None:
    gogo = one("Gogo", "At the beginning of combat on your turn, you may have ~ become a copy")
    t = Lines([gogo, GIANT])
    t.to("BeginCombat")
    sizes = sorted((c.name, c.power) for c in t.cards() if "Creature" in c.types)
    assert sizes == [("Gogo, Mysterious Mime", 5), (GIANT, 5)]


def test_unsealing() -> None:
    unsealing = one(
        "Unsealing", "Whenever you cast a creature spell with mana value 4, 5, or 6", "Enchantment"
    )
    t = Lines([unsealing], hand=[BEARS, GIANT])
    t.cast(BEARS)
    assert tokens(t) == []
    t.cast(GIANT)
    assert len(tokens(t)) == 2


def test_smithy() -> None:
    smithy = one(
        "Smithy",
        "Whenever you cast an artifact or creature spell using mana",
        "Land",
        "{T}: Add {C}{C}.\n",
    )
    t = Lines([smithy], hand=[SOL, SOL])
    t.cast(SOL)
    paid = len(tokens(t))  # Whatever its cost was paid with.
    if not t.the(smithy).tapped:
        t.activate(smithy)
        t.cast(SOL)
        paid = 1
    [made] = tokens(t)
    assert paid == 1 and (made.power, made.toughness) == (1 + t.names().count(SOL),) * 2


@pytest.mark.parametrize(
    "text",
    [
        "At the beginning of your end step, target opponent may sacrifice two nonland permanents of the choice of nobody. If they don't, you draw two cards.",
        "Whenever ~ and/or one or more other nontoken creatures you control enter, if none of them were cast, draw a card for some reason.",
    ],
)
def test_refused(text: str) -> None:
    refused(text)
