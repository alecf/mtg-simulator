"""Cards written by hand that said something else than the parser, and were wrong: played, with what the
Oracle text and the rules say should happen."""

import pytest
from test_audit_hand1 import play
from test_audit_settle import BEAR, GIANT
from test_audit_twice1 import Steps

from mtg_sim import Permanent
from mtg_sim import types as T

PLAYS = {
    # "If a creature dealt damage this way would die this turn": it is no creature any more.
    "Anger of the Gods": """
        me hand: Anger of the Gods; Song of the Dryads; Stone Rain
        opp: Craw Wurm
        cast Anger of the Gods
        cast Song of the Dryads -> Craw Wurm
        cast Stone Rain -> Craw Wurm
        = opp graveyard Craw Wurm""",
    # A land creature is played, not cast. [CR 305.9]
    "Garruk's Horde": """
        me: Garruk's Horde
        me library: Dryad Arbor
        = me cant play Dryad Arbor""",
    "Vizier of the Menagerie": """
        me: Vizier of the Menagerie
        me library: Dryad Arbor
        = me cant play Dryad Arbor""",
    # "To another creature": one that it can be attached to. [CR 303.4d, 701.3a]
    "Crown of the Ages": """
        me: Crown of the Ages; Hill Giant; Holy Strength (on Hill Giant); Black Knight; Memnite
        activate Crown of the Ages -> Holy Strength
        = Memnite 2/3""",
    # A creature is a permanent, not a spell. [CR 109.2]
    "Venerated Rotpriest": """
        me: Venerated Rotpriest
        me hand: Hill Giant
        opp hand: Essence Scatter
        cast Hill Giant ...
        opp cast Essence Scatter -> Hill Giant
        = opp poison 0""",
    # "An instant or sorcery spell" and "spells with mana value X or less" are about the spell. [CR 601.3e]
    "Omnispell Adept": """
        me: Omnispell Adept
        me hand: Bonecrusher Giant
        activate Omnispell Adept -> Bonecrusher Giant; opp
        = opp life 18""",
    "Villainous Wealth": """
        me hand: Villainous Wealth
        opp library: Bonecrusher Giant
        cast Villainous Wealth -> 2; opp; Bonecrusher Giant; opp
        = opp life 18""",
    # The Aura is found where it went after its creature, not where something else sent it. [CR 400.7f]
    "Gift of Immortality": """
        opp: Runeclaw Bear; Leyline of the Void
        me hand: Gift of Immortality; Murder
        cast Gift of Immortality -> Runeclaw Bear
        cast Murder -> Runeclaw Bear
        = opp board Leyline of the Void; Runeclaw Bear
        to my end
        = me board none
        = me exile Gift of Immortality; Murder""",
    # All of the damage at the same time. [CR 608.2]
    "Arc Trail": """
        me: The Red Terror
        me hand: Arc Trail
        opp: Hill Giant
        cast Arc Trail -> opp; Hill Giant
        = Hill Giant damage 1
        = The Red Terror +1/+1 1""",
    # A token is no card. [CR 111.7]
    "Titania, Voice of Gaea": """
        me: Titania, Voice of Gaea; Kiki-Jiki, Mirror Breaker; Dryad Arbor
        activate Kiki-Jiki, Mirror Breaker -> Dryad Arbor
        = me count Dryad Arbor 2
        to opp main
        = me count Dryad Arbor 1
        = me life 20""",
    # It has been a target before in this turn, though it had no such ability then.
    "Flowerfoot Swordmaster": """
        me: Humility; Flowerfoot Swordmaster
        me hand: 2 Giant Growth; Disenchant
        cast Giant Growth -> Flowerfoot Swordmaster
        cast Disenchant -> Humility
        cast Giant Growth -> Flowerfoot Swordmaster
        = Flowerfoot Swordmaster 7/8""",
    "Kaheera, the Orphanguard": """
        me: Kaheera, the Orphanguard
        = Kaheera, the Orphanguard has vigilance""",
    # Each of the two tokens. [CR 614.1a]
    "Kiki-Jiki, Mirror Breaker": """
        me: Kiki-Jiki, Mirror Breaker; Hill Giant; Doubling Season
        activate Kiki-Jiki, Mirror Breaker -> Hill Giant
        = me count Hill Giant 3
        to opp main
        = me count Hill Giant 1""",
    "Ashling, the Limitless": """
        me: Ashling, the Limitless; Doubling Season; Air Elemental; Viscera Seer
        activate Viscera Seer -> Air Elemental
        = me count Air Elemental 2
        to opp main -> no
        = me count Air Elemental 0""",
    # "It's still a land" keeps all other types, and an "artifact creature" all other types. [CR 205.1b]
    "Svogthos, the Restless Tomb": """
        me: Svogthos, the Restless Tomb; Nissa of Shadowed Boughs (loyalty 4)
        me graveyard: Memnite
        activate Nissa of Shadowed Boughs #1 -> Svogthos, the Restless Tomb; yes
        activate Svogthos, the Restless Tomb #1
        = Svogthos, the Restless Tomb is Zombie
        = Svogthos, the Restless Tomb is Elemental""",
    "Chimeric Staff": """
        me: Chimeric Staff; Enchanted Evening
        activate Chimeric Staff -> 2
        = Chimeric Staff 2/2
        = Chimeric Staff is Enchantment""",
    # The milled card is found in exile, too. [CR 701.17c]
    "Seed of Hope": """
        me: Rest in Peace
        me hand: Seed of Hope
        me library: Hill Giant; Shock
        cast Seed of Hope -> Hill Giant
        = me hand Hill Giant""",
}


@pytest.mark.parametrize("name", PLAYS)
def test_play(name: str) -> None:
    play(PLAYS[name])


def test_support_on_a_permanent_is_for_others() -> None:
    """Together Forever, when it is a creature itself. [CR 701.41a]"""
    n = "Together Forever"
    t = Steps(["Opalescence", BEAR], [], hands=[[n]])
    t.put(n)
    while (d := t.game.decision) and d.reason != "Targets":
        t.game.submit(T.Choose(0))
    assert d and n in t.names()
    assert str(t.the(BEAR).id) in str(d.kind) and str(t.the(n).id) not in str(d.kind)


def test_zombies_all_at_once() -> None:
    """Acererak the Archlich: all have chosen before anybody sacrifices, says a ruling. [CR 101.4]"""
    n = "Acererak the Archlich"
    t = Steps([n], [BEAR], [GIANT], [])
    t.look = lambda: sum(len(b) for b in t.boards())
    t.send({n: 1})
    t.settle(yes=[1, 2])
    assert {there for p, _, there in t.asked if p in (1, 2)} == {3}
    assert t.boards() == [sorted([n, "Zombie Token"]), [], [], []]


def test_a_copy_of_a_lhurgoyf_is_no_card() -> None:
    """Disa the Restless doesn't even trigger. [CR 111.7]"""
    goyf = "Tarmogoyf"
    for copied, back in (False, True), (True, False):
        t = Steps(["Disa the Restless"], [], hands=[[goyf, "Double Major", "Essence Scatter"]])
        t.put(goyf)
        [card] = t.on_the_stack()
        spell = t.copied(card) if copied else card
        t.put("Essence Scatter", spell)
        while spell in t.on_the_stack():
            t.game.submit(T.Choose(0))
        assert bool(set(t.on_the_stack()) - {card}) == back


# ---- With something in response ----


def test_shrines_are_counted_again() -> None:
    """Go-Shintai of Hidden Cruelty: with one Shrine less, the target isn't legal any more. [CR 608.2b]"""
    n, honden = "Go-Shintai of Hidden Cruelty", "Honden of Cleansing Fire"
    for gone in False, True:
        t = Steps([n, honden], [BEAR], hands=[["Disenchant"]])
        while "Targets" not in [why for _, why, _ in t.asked]:
            t.step(BEAR)
        if gone:
            t.put("Disenchant", honden)
        t.settle()
        assert (BEAR in t.names(player=1)) == gone


def test_only_who_attacks_still() -> None:
    """Curse of Opulence: nobody attacks as it resolves, so only its controller gets Gold, says a ruling."""
    n = "Curse of Opulence"
    for killed in False, True:
        t = Steps([Permanent(n, on=0)], [BEAR], hands=[["Shock"]], active=1)
        t.send({BEAR: 0})
        if killed:
            t.put("Shock", BEAR)
        t.settle()
        gold = [b.count("Gold Token") for b in t.boards()]
        assert gold == [1, 0 if killed else 1]


def test_it_has_to_attack_still() -> None:
    """Scourge of the Throne, removed from combat in response, says a ruling."""
    n = "Scourge of the Throne"
    for back in False, True:
        t = Steps([n, GIANT, "Reconnaissance"], [])
        t.send({n: 1, GIANT: 1})
        while len(t.on_the_stack()) < 2:  # Dethrone, too.
            t.step()
        if back:
            t.game.submit(T.Choose(t.options(T.Activate, "Reconnaissance")[-1]))
            left = [n]
            while (d := t.game.decision) and d.reason != "Priority":
                t.answer(left, True, False)
        while t.on_the_stack():
            t.step()
        assert t.the(GIANT).tapped == back
