"""Wordings that few cards share, from their Oracle text: cards that are played for a time, the greatest
of theirs, copies of one that is chosen, and what else happens to targets.

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from test_library import OPPONENT, Table, next_upkeep
from test_rules_sheets import add, card, kind, refused

from mtg_sim import types as T

add(
    card("Small Cub", ""),
    card("Big Cub", "", mana_cost="{5}{G}", power="5", toughness="5"),
    card("Tough Cub", "", power="1", toughness="6"),
    card("Tapping Cub", "{T}: You gain 1 life."),
    card("Plain Spell", "You gain 1 life.", "Sorcery"),
    card("Plain Relic", "", "Artifact", power=None, toughness=None),
    card("Plain Aura", "Enchant creature", "Enchantment — Aura", power=None, toughness=None),
)

SMALL = {"Small Cub": 30}


def spell(name: str, text: str, types: str = "Sorcery") -> str:
    add(card(name, text, types))
    return name


def test_each_exiles_until_a_nonland_card() -> None:
    text = (
        "Each player exiles cards from the top of their library until they exile a nonland card. You "
        "may cast any number of spells from among the nonland cards exiled this way without paying "
        "their mana costs."
    )
    t = Table(hand=[spell("Primal Call", text)], library=SMALL)
    t.cast("Primal Call", "Small Cub")
    assert t.names() == ["Small Cub"]
    # Theirs are exiled as well, and what isn't cast stays there.
    assert t.names("exile") == []
    assert len(t.cards("exile", 1)) >= 1


@pytest.mark.parametrize(("name", "counters"), [("Small Cub", {"+1/+1": 3}), ("Big Cub", {})])
def test_enters_with_counters_if_it_is_small(name: str, counters: dict[str, int]) -> None:
    text = (
        "Look at the top seven cards of your library. You may put a creature card from among them onto "
        "the battlefield. If that card has mana value 3 or less, it enters with three additional +1/+1 "
        "counters on it. Put the rest on the bottom of your library in a random order."
    )
    t = Table(hand=[spell("Wood Call", text)], library={name: 30})
    t.cast("Wood Call", name)
    assert t.the(name).counters == counters


def test_spells_from_among_them_for_a_turn() -> None:
    text = (
        "Exile the top two cards of your library. You may cast instant and sorcery spells from among "
        "them this turn without paying their mana costs."
    )
    for top, castable in (("Plain Spell", True), ("Small Cub", False)):
        t = Table(hand=[spell("Storm Call", text)], library={top: 30})
        t.cast("Storm Call")
        d = t.game.decision
        assert d
        assert any(isinstance(o, T.Cast) for o in kind(d).options) == castable


def test_as_long_as_you_have_it() -> None:
    text = "When Keeper Cub enters, exile the top card of your library. You may play that card for as long as you control Keeper Cub."
    add(card("Keeper Cub", text), card("Death Call", "Destroy target creature.", "Sorcery"))
    t = Table(hand=["Keeper Cub", "Death Call"], library=SMALL)
    t.cast("Keeper Cub")
    d = t.game.decision
    assert d
    [exiled] = t.cards("exile")
    assert any(isinstance(o, T.Cast) and o.card == exiled.id for o in kind(d).options)
    t.cast("Death Call", "Keeper Cub")
    d = t.game.decision
    assert d
    assert not any(isinstance(o, T.Cast) and o.card == exiled.id for o in kind(d).options)


def test_what_they_had_not_to_discard() -> None:
    one = "Each opponent discards a card. Each opponent who can't loses 3 life."
    both = "Each opponent discards two cards. Each opponent who can't loses 3 life."
    for name, text, cards, life in (
        ("Empty Call", one, 1, 20),
        ("Empty Call", one, 0, 17),
        ("Bare Call", both, 2, 20),
        ("Bare Call", both, 1, 17),
        ("Bare Call", both, 0, 17),
    ):
        t = Table(hand=[spell(name, text)], their_hand=["Small Cub"] * cards)
        t.cast(name)
        assert (t.names("hand", 1), t.life()[1]) == ([], life)


def test_a_copy_of_one_you_have() -> None:
    """It isn't a target, so hexproof and the like don't matter, nor whether there is one."""
    text = "Create a token that's a copy of a creature you control."
    t = Table(["Small Cub", "Big Cub"], hand=[spell("Twin Call", text)])
    t.cast("Twin Call", "Big Cub")
    assert t.names() == ["Big Cub", "Big Cub", "Small Cub"]
    t = Table(hand=["Twin Call"], theirs=["Small Cub"])
    t.cast("Twin Call")
    assert t.names() == []


def test_copies_of_tokens_with_different_names() -> None:
    text = "Choose any number of creatures you control with different names. For each of them, create a token that's a copy of it."
    t = Table(["Small Cub", "Small Cub", "Big Cub"], hand=[spell("Gard Call", text)])
    t.cast("Gard Call", "Small Cub", "Big Cub")
    assert t.names() == ["Big Cub", "Big Cub", "Small Cub", "Small Cub", "Small Cub"]


@pytest.mark.parametrize(("top", "to"), [("Plain Relic", "battlefield"), ("Plain Spell", "hand")])
def test_onto_the_battlefield_or_to_the_hand(top: str, to: str) -> None:
    text = (
        "Look at the top card of your library. If it's a permanent card, you may put it onto the "
        "battlefield. If you don't put it onto the battlefield, put it into your hand."
    )
    t = Table(hand=[spell("Ship Call", text)], library={top: 30})
    t.cast("Ship Call")
    assert t.names(to) == [top]
    t = Table(hand=["Ship Call"], library={top: 30})
    t.cast("Ship Call", yes=False)
    assert t.names("hand") == [top]


def test_of_the_chosen_type() -> None:
    text = (
        "Choose a card type, then reveal the top two cards of your library. Put all cards of the chosen "
        "type revealed this way into your hand and the rest on the bottom of your library in any order."
    )
    t = Table(hand=[spell("Sky Call", text)], library=SMALL)
    t.game.submit(T.Choose(t.options(T.Cast, "Sky Call")[0]))
    while (d := t.game.decision) and d.reason in ("Priority", "ManaAbilities", "SpendMana"):
        t.game.submit(T.Choose(0)) if d.reason == "Priority" else t.answer([], True, False)
    assert d
    words = [str(o) for o in kind(d).options]
    [creature] = [i for i, w in enumerate(words) if "Creature" in w]
    t.game.submit(T.Choose(creature))
    t.settle()
    assert t.names("hand") == ["Small Cub", "Small Cub"]


def test_no_life_for_the_same_mana_value() -> None:
    text = "Whenever you cast a spell, your opponents can't cast spells with the same mana value as that spell until your next turn."
    add(
        card("Break Cub", text),
        card("Flash Cub", "Flash", mana_cost="{G}"),
        card("Flash Bear", "Flash", mana_cost="{1}{G}"),
        card("One Call", "You gain 1 life.", "Instant", mana_cost="{G}"),
    )
    t = Table(["Break Cub"], hand=["One Call"], their_hand=["Flash Cub", "Flash Bear"])
    t.cast("One Call")
    t.game.submit(T.Choose(0))
    assert t.game.decision and t.game.decision.player == 1
    assert t.options(T.Cast, "Flash Cub") == []
    assert t.options(T.Cast, "Flash Bear") != []


def test_until_combat_ends() -> None:
    text = (
        "Whenever you attack, target creature gains deathtouch until end of turn. Whenever that creature "
        "deals combat damage to a player this combat, you gain 5 life."
    )
    add(card("Fang Cub", text))
    for target, life in (("Small Cub", 25), ("Big Cub", 20)):
        t = Table(["Fang Cub", "Small Cub", "Big Cub"])
        t.attack("Small Cub", picks=[target])
        assert t.life()[0] == life


def test_it_cannot_phase_in() -> None:
    text = "When Far Cub enters, another target nonland permanent phases out. It can't phase in for as long as you control Far Cub."
    add(card("Far Cub", text), card("Death Call", "Destroy target creature.", "Sorcery"))
    t = Table(hand=["Far Cub", "Death Call"], theirs=["Small Cub"])
    t.cast("Far Cub", "Small Cub")
    next_upkeep(t)
    assert t.names(player=1) == []
    next_upkeep(t)
    t.to("PrecombatMain")
    t.cast("Death Call", "Far Cub")
    next_upkeep(t)
    assert t.names(player=1) == ["Small Cub"]


# ---- The greatest of theirs ----


def test_the_greatest_power_of_theirs() -> None:
    text = "Exile a creature with the greatest power among creatures target opponent controls."
    t = Table(["Big Cub"], [spell("Fall Call", text)], ["Small Cub", "Tough Cub"])
    t.cast("Fall Call")
    assert (t.names(), t.names(player=1)) == (["Big Cub"], ["Tough Cub"])


def test_they_give_up_the_greatest() -> None:
    text = "Target player sacrifices a creature with the greatest power among creatures they control. You gain life equal to its power."
    t = Table([], [spell("Eat Call", text)], ["Small Cub", "Big Cub"])
    t.cast("Eat Call", OPPONENT)
    assert (t.names(player=1), t.life()[0]) == (["Small Cub"], 25)


def test_each_returns_the_greatest() -> None:
    text = "Each opponent returns a nonland permanent they control with the greatest mana value among permanents they control to its owner's hand."
    t = Table(["Big Cub"], [spell("Back Call", text)], ["Small Cub", "Big Cub"])
    t.cast("Back Call")
    assert (t.names(), t.names(player=1)) == (["Big Cub"], ["Small Cub"])
    assert t.names("hand", 1) == ["Big Cub"]


# ---- What else happens to targets ----


def test_unused_while_it_stays_tapped() -> None:
    text = "Tap target creature. Its activated abilities can't be activated for as long as it remains tapped."
    t = Table(["Tapping Cub"], [spell("Net Call", text)])
    t.cast("Net Call", "Tapping Cub")
    assert t.the("Tapping Cub").tapped
    next_upkeep(t)
    next_upkeep(t)
    assert not t.the("Tapping Cub").tapped
    assert t.options(T.Activate, "Tapping Cub") != []


def test_a_hit_that_cannot_block() -> None:
    text = "Ember Call deals 1 damage to any target. A creature dealt damage this way can't block this turn."
    for target, blocks in (("Small Cub", False), (OPPONENT, True)):
        t = Table(["Big Cub"], [spell("Ember Call", text)], ["Small Cub"])
        t.cast("Ember Call", target)
        seen = False
        while (d := t.game.decision) and t.game.observe(0).step != "PostcombatMain":
            if d.reason == "Attackers":
                t.game.submit(T.Attack({t.the("Big Cub").id: OPPONENT}))
            elif d.reason == "Blockers":
                seen |= bool(kind(d).pairs)
                t.game.submit(T.Block({}))
            else:
                t.game.submit(T.Choose(0))
        assert seen == blocks


def test_each_of_up_to_one() -> None:
    text = "Fire Call deals 2 damage to each of up to one target creature, up to one target player, and/or up to one target planeswalker."
    t = Table([], [spell("Fire Call", text)], ["Small Cub"])
    t.cast("Fire Call", "Small Cub", OPPONENT)
    assert (t.names(player=1), t.life()) == ([], (20, 18))


def test_for_each_other_attacker() -> None:
    text = "Attacking creatures you control get +1/+0 until end of turn for each other attacking creature."
    add(card("Run Cub", f"Whenever you attack, {text[0].lower()}{text[1:]}", power="1"))
    t = Table(["Run Cub", "Small Cub", "Big Cub"])
    t.attack("Run Cub", "Small Cub", "Big Cub")
    # 1 + 2 + 5, and two more for each of the three.
    assert t.life()[1] == 20 - 8 - 6


def test_one_of_each_player() -> None:
    text = (
        "When Junk Cub enters, for each player, destroy up to one target creature that player controls. If a "
        "creature you controlled was destroyed this way, put two +1/+1 counters on Junk Cub."
    )
    add(card("Junk Cub", text))
    t = Table(["Small Cub"], ["Junk Cub"], ["Big Cub"])
    t.cast("Junk Cub", "Small Cub", "Big Cub")
    assert (t.names(), t.names(player=1)) == (["Junk Cub"], [])
    assert t.the("Junk Cub").counters == {"+1/+1": 2}
    t = Table([], ["Junk Cub"], ["Big Cub"])
    t.cast("Junk Cub", "Big Cub")
    assert (t.names(player=1), t.the("Junk Cub").counters) == ([], {})


def test_not_what_was_milled() -> None:
    text = "Mill a card. Put two +1/+1 counters on target creature. It gains trample until end of turn."
    t = Table(["Small Cub"], [spell("Pack Call", text)], library={"Tough Cub": 30})
    t.cast("Pack Call", "Small Cub")
    assert t.size("Small Cub") == (4, 4)
    assert "Trample" in t.keywords("Small Cub")


def test_taken_from_an_opponent() -> None:
    """Tergrid: discarded, and in a graveyard then."""
    text = "Whenever an opponent sacrifices a nontoken permanent or discards a permanent card, you may put that card from a graveyard onto the battlefield under your control."
    add(card("Fright Cub", text), card("Drop Call", "Target opponent discards a card.", "Sorcery"))
    add(card("Edict Call", "Target opponent sacrifices a creature of their choice.", "Sorcery"))
    t = Table(["Fright Cub"], ["Drop Call"], their_hand=["Small Cub"])
    t.cast("Drop Call")
    assert t.names() == ["Fright Cub", "Small Cub"]
    t = Table(["Fright Cub"], ["Drop Call"], their_hand=["Plain Spell"])
    t.cast("Drop Call")
    assert (t.names(), t.names("graveyard", 1)) == (["Fright Cub"], ["Plain Spell"])
    t = Table(["Fright Cub"], ["Edict Call"], ["Big Cub"])
    t.cast("Edict Call")
    assert t.names() == ["Big Cub", "Fright Cub"]


def test_an_aura_and_an_equipment() -> None:
    text = "Search your library for an Aura card and/or an artifact card, reveal them, put them into your hand, then shuffle."
    t = Table(hand=[spell("Forge Call", text)], library={"Plain Aura": 5, "Plain Relic": 5})
    t.cast("Forge Call", "Plain Aura", "Plain Relic")
    assert t.names("hand") == ["Plain Aura", "Plain Relic"]
    t = Table(hand=["Forge Call"], library={"Plain Aura": 5})
    with pytest.raises(AssertionError, match="never chosen"):
        t.cast("Forge Call", "Plain Aura", "Plain Aura")


def test_one_more_token() -> None:
    add(
        card(
            "Proof Cub",
            "If one or more tokens would be created under your control, those tokens plus a Food token are created instead.",
        )
    )
    text = "Create two 1/1 green Bear creature tokens."
    t = Table(["Proof Cub"], [spell("Host Call", text)])
    t.cast("Host Call")
    assert t.names() == ["Bear Token", "Bear Token", "Food Token", "Proof Cub"]


def test_once_for_all_that_a_spell_hits() -> None:
    """[CR 603.2c]"""
    add(
        card(
            "Flame Cub",
            "Whenever a spell you control deals damage, put a flame counter on Flame Cub.",
        )
    )
    text = "Wide Call deals 1 damage to each creature."
    t = Table(["Flame Cub", "Tough Cub"], [spell("Wide Call", text)], ["Big Cub"])
    t.cast("Wide Call")
    assert t.the("Flame Cub").counters == {"flame": 1}


def test_what_stays_refused() -> None:
    for text in (
        # Who chooses, and among whose?
        "Exile a creature with the greatest power among creatures.",
        "Create a token that's a copy of a creature.",
        "Look at the top card of your library. If it's a permanent card, you may put it onto the battlefield. If you don't put it onto the battlefield, scry 1.",
        "Target creature gets +1/+0 until end of turn. Its activated abilities can't be activated.",
        "Convert Unclear Cub.\nOther spells can't be countered this turn.",
    ):
        assert refused(card("Unclear Cub", text, "Sorcery")), text
