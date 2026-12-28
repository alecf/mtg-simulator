"""Cards that were defined twice, by hand and by the parser: where the two said something else, the
Oracle text decided, and here is what one of them got wrong."""

from typing import Any

import pytest
from test_audit_hand1 import play
from test_audit_settle import BEAR, ELF, GIANT, Round, until_turn
from test_rules_choices import all_printed, new

from mtg_sim import Permanent
from mtg_sim import types as T

LAND = "Not(Type(Land))"


class Steps(Round):
    """Spells can also be put on the stack one by one, with everybody asked."""

    def put(self, name: str, *picks: Any, player: int = 0) -> None:
        """On the stack, and there it stays."""
        for _ in range(9):
            d = self.game.decision
            if d and d.reason == "Priority" and d.player == player:
                break
            self.game.submit(T.Choose(0))
        self.game.submit(T.Choose(self.options(T.Cast, name)[0]))
        left = list(picks)
        while (d := self.game.decision) and d.reason != "Priority":
            self.answer(left, True, False)
        assert not left

    def use(self, name: str, *picks: Any) -> None:
        """Its last ability that can be activated now."""
        self.game.submit(T.Choose(self.options(T.Activate, name)[-1]))
        self.settle(*picks)

    def step(self, *picks: Any) -> None:
        """One answer, or a pass."""
        d = self.game.decision
        assert d
        if d.reason == "Priority":
            self.game.submit(T.Choose(0))
        else:
            self.answer(list(picks), True, False)

    def copied(self, spell: int) -> int:
        """Double Major makes a copy of this creature spell."""
        self.put("Double Major", spell)
        major = set(self.on_the_stack()) - {spell}
        while major & set(self.on_the_stack()):
            self.game.submit(T.Choose(0))
        [copy] = set(self.on_the_stack()) - {spell}
        return copy

    def on_the_stack(self) -> list[int]:
        return [o.id for o in self.game.observe(0).stack]

    def until_attack(self) -> None:
        while (d := self.game.decision) and d.reason != "Attackers":
            self.game.submit(T.Choose(0))

    def send(self, attacks: dict[str, int]) -> None:
        self.until_attack()
        self.game.submit(T.Attack({self.the(n).id: T.Player(p) for n, p in attacks.items()}))


def loyal(name: str, text: str) -> str:
    return new(name, text, "Planeswalker", loyalty="4")


# ---- What the parser got wrong ----


def test_two_cards_whatever_was_sacrificed() -> None:
    """Tevesh Szat, Doom of Fools"""
    n = loyal(
        "Test Doom",
        "+1: You may sacrifice another creature or planeswalker. If you do, draw two cards, then draw another "
        "card if the sacrificed permanent was a commander.",
    )
    for commander, drawn in (False, 2), (True, 3):
        t = Steps([n, Permanent(BEAR, commander=commander)], [])
        t.use(n)
        assert t.held()[0] == drawn


def test_both_tokens_are_sacrificed() -> None:
    """ "You'll sacrifice each of them", say the rulings on Kav Landseeker and Jaxis. [CR 614.1a]"""
    n = new(
        "Test Jaxis",
        "{R}, {T}, Discard a card: Create a token that's a copy of another target creature you control. It gains haste "
        'and "When this token dies, draw a card." Sacrifice it at the beginning of the next end step. Activate only as '
        "a sorcery.",
    )
    t = Steps([n, BEAR, "Doubling Season"], [], hands=[[GIANT]])
    t.use(n, BEAR)
    assert t.names().count(BEAR) == 3
    until_turn(t, 1)
    assert t.names().count(BEAR) == 1

    tasha = "Tasha Yar, Out of Time"
    t = Steps(["Doubling Season", "Mirror Gallery"], [], graveyards=[[tasha]])
    t.use(tasha)
    assert t.names().count(tasha) == 2
    until_turn(t, 1)
    assert tasha not in t.names()

    kav = "Kav Landseeker"
    t = Steps(["Doubling Season"], [], hands=[[kav]])
    t.cast(kav)
    until_turn(t, 1)
    assert t.names().count("Lander Token") == 2
    until_turn(t, 0)
    until_turn(t, 1)
    assert "Lander Token" not in t.names()


def test_as_they_enter() -> None:
    """Dance of the Manse and Ever After. [CR 611.2e]"""
    zombies = new(
        "Test Mourner", "Whenever a Zombie you control enters, you gain 3 life.", "Enchantment"
    )
    t = Steps([zombies], [], hands=[["Ever After"]], graveyards=[[BEAR, GIANT]])
    t.cast("Ever After", BEAR, GIANT)
    assert t.lives() == [26, 20]
    creatures = new(
        "Test Crowd", "Whenever a creature you control enters, you gain 3 life.", "Enchantment"
    )
    n = new(
        "Test Manse",
        "Return up to X target artifact and/or non-Aura enchantment cards each with mana value X or less from your "
        "graveyard to the battlefield. If X is 6 or more, those permanents are 4/4 creatures in addition to their "
        "other types.",
        "Sorcery",
        mana_cost="{X}{W}{U}",
    )
    for x, life in (5, 20), (6, 23):
        t = Steps([creatures], [], hands=[[n]], graveyards=[["Mind Stone"]])
        t.cast(n, x, "Mind Stone")
        assert "Mind Stone" in t.names() and t.lives() == [life, 20]


def test_lands_of_whom_each_attacks() -> None:
    """Mercadia's Downfall [CR 508.5a]"""
    n = new(
        "Test Downfall",
        "Each attacking creature gets +1/+0 until end of turn for each nonbasic land defending player controls.",
        "Instant",
    )
    t = Steps([BEAR, GIANT], ["Wastes", "Adarkar Wastes"], ["Shivan Reef"] * 4, hands=[[n]])
    t.send({BEAR: 1, GIANT: 2})
    t.cast(n)
    assert t.size(BEAR) == (3, 2) and t.size(GIANT) == (7, 3)


def test_each_owner_chooses_before_any_goes() -> None:
    """Aetherspouts: they choose in turn order, then all go at once. [CR 101.4]"""
    n = new(
        "Test Spouts",
        "For each attacking creature, its owner puts it on their choice of the top or bottom of their library.",
        "Instant",
    )
    t = Steps([BEAR, GIANT], [ELF], hands=[[n, "Act of Treason"]])
    t.cast("Act of Treason", ELF)
    t.send({BEAR: 1, GIANT: 1, ELF: 1})
    t.asked, t.look = [], lambda: sum(len(b) for b in t.boards())
    t.cast(n, [BEAR], [ELF])
    chosen = [(p, there) for p, why, there in t.asked if why == "ChooseObjects"]
    assert chosen == [(0, 3), (1, 3)]
    assert t.library(0)[0] == BEAR and t.library(0)[-1] == GIANT and t.library(1)[0] == ELF


def test_the_next_main_phase_can_be_the_first() -> None:
    """Conduit of Storms, in a combat phase before the first main phase. [CR 505.1a]"""
    n = new(
        "Test Conduit",
        "Whenever this creature attacks, add {R} at the beginning of your next main phase this turn.",
    )
    war = new("Test War", "After this phase, there is an additional combat phase.", "Instant")
    t = Steps([n], [], hands=[[war]], step="Upkeep")
    t.cast(war)
    t.send({n: 1})
    while t.game.observe(0).step != "PrecombatMain":
        t.settle()
        if (d := t.game.decision) and d.reason == "Priority":
            t.game.submit(T.Choose(0))
    t.settle()
    assert "Red" in str(t.game.observe(0).players[0].mana)


def test_a_gift_only_for_whom_it_can_enchant() -> None:
    """ "You may attach it to a creature": Gift of Doom can't be given to one with protection from black."""
    n = new(
        "Test Gift",
        "Enchant creature\nMorph {1}\nAs this Aura is turned face up, you may attach it to a creature.",
        "Enchantment — Aura",
        mana_cost="{4}{B}",
    )
    knight = "White Knight"
    t = Steps([Permanent(n, face_down="Cast"), BEAR, knight], [])
    [i] = [
        i
        for i, o in enumerate(t.game.decision.kind.options)  # type: ignore[union-attr]
        if isinstance(o, T.TurnFaceUp)
    ]
    t.game.submit(T.Choose(i))
    while (d := t.game.decision) and not isinstance(d.kind, T.SelectObjects):
        t.answer([], True, False)
    assert d and isinstance(d.kind, T.SelectObjects)
    assert d.kind.candidates == (t.the(BEAR).id,)


def test_no_card_is_not_cast() -> None:
    """Chandra, Torch of Defiance with an empty library."""
    n = loyal(
        "Test Torch",
        "+1: Exile the top card of your library. You may cast that card. If you don't, this planeswalker deals 2 damage "
        "to each opponent.",
    )
    for library in {}, {GIANT: 1}:
        t = Steps([n], [], libraries=[library])
        t.use(n)
        assert t.lives() == [20, 18]


def test_a_copy_of_a_spell_is_no_card() -> None:
    """Syr Konrad, the Grim: a creature spell's copy is countered. [CR 111.7, 707.10a]"""
    n = new(
        "Test Grim",
        "Whenever another creature dies, or a creature card is put into a graveyard from anywhere other than the "
        "battlefield, or a creature card leaves your graveyard, this creature deals 1 damage to each opponent.",
    )
    cards = (n, "Syr Konrad, the Grim")
    for name, copied, life in ((c, f, 20 if f else 19) for c in cards for f in (False, True)):
        t = Steps([name], [], hands=[[BEAR, "Double Major", "Essence Scatter"]])
        t.put(BEAR)
        [spell] = t.on_the_stack()
        if copied:
            spell = t.copied(spell)
        t.put("Essence Scatter", spell)
        t.settle()
        assert t.lives() == [20, life]


def test_a_copy_of_a_spell_is_not_counted() -> None:
    """Dimir Strandcatcher: "three or more cards were put into your graveyard". [CR 111.7]"""
    n = "Dimir Strandcatcher"
    for spells, drawn in ((BEAR, "Essence Scatter"), 0), ((BEAR, "Essence Scatter", "Shock"), 1):
        t = Steps([n], [GIANT], hands=[[*spells, "Double Major"]])
        t.put(BEAR)
        t.put("Essence Scatter", t.copied(*t.on_the_stack()))
        t.settle()
        for _ in spells[2:]:
            t.cast("Shock", GIANT)
        t.to("End")
        assert t.held()[0] == drawn


def test_a_spell_is_no_permanent() -> None:
    """Leyline of Combustion"""
    t = Steps(["Leyline of Combustion"], [], hands=[[BEAR], ["Essence Scatter"]])
    t.put(BEAR)
    t.put("Essence Scatter", *t.on_the_stack(), player=1)
    t.settle()
    assert BEAR not in t.names() and t.lives() == [20, 20]
    t = Steps(["Leyline of Combustion", BEAR], [], hands=[[], ["Lightning Bolt"]])
    t.put("Lightning Bolt", BEAR, player=1)
    t.settle()
    assert t.lives() == [20, 18]


TRICK = "Jwari Disruption"


@pytest.mark.parametrize(
    ("name", "card", "cast"),
    [
        ("Havengul Lich", "Dryad Arbor", False),
        ("Vohar, Vodalian Desecrator", TRICK, False),
        ("Mavinda, Students' Advocate", TRICK, False),
        ("Mission Briefing", TRICK, True),
    ],
)
def test_no_land_is_cast(name: str, card: str, cast: bool) -> None:
    """ "You may cast target card" lets nobody play the land on its back, or a land creature. [CR 305.9, 712.8a]"""
    t = Steps([] if cast else [name], [], hands=[[name] if cast else []], graveyards=[[card]])
    if cast:
        t.cast(name)
    else:
        t.use(name, card)
    d = t.game.decision
    assert d and isinstance(d.kind, T.ChooseOne) and card in t.names("graveyard")
    assert not [o for o in d.kind.options if isinstance(o, T.PlayLand | T.PlayBack)]


@pytest.mark.parametrize(
    "name",
    [
        "Zul Ashur, Lich Lord",
        "Hama, the Bloodbender",
        "Intrepid Paleontologist",
        "Dire Fleet Daredevil",
    ],
)
def test_only_what_is_no_land(name: str) -> None:
    cards, parser = all_printed()
    said = parser.card(cards[name])
    assert LAND in said[said.index("MayPlay") :]


@pytest.mark.parametrize(
    ("name", "said"),
    [
        ("Quest for the Holy Relic", True),
        ("Lynde, Cheerful Tormentor", True),
        ("Maddening Hex", False),
    ],
)
def test_only_what_it_can_be_attached_to(name: str, said: bool) -> None:
    """Nobody can choose what is impossible. What is chosen at random may be. [CR 608.2d]"""
    cards, parser = all_printed()
    assert ("HostFor(" in parser.card(cards[name])) == said


PLAYED = {
    # The Curse has triggered for its first player, who has no Curses by then. [CR 608.2h]
    "Lynde, Cheerful Tormentor": """
        me: Lynde, Cheerful Tormentor; Curse of Thirst (on me)
        me hand: none
        start: opp main
        to my main -> Curse of Thirst; Curse of Thirst
        = me life 20
        = opp life 20
        to opp main
        = me life 20
        = opp life 19""",
    "Nettlevine Blight": """
        me: Hill Giant; Memnite; Nettlevine Blight (on Hill Giant)
        to my end -> Memnite
        = me board Memnite; Nettlevine Blight""",
}


@pytest.mark.parametrize("name", PLAYED)
def test_it_moves_on(name: str) -> None:
    play(PLAYED[name])


def test_what_the_day_turns_is_attached() -> None:
    """[CR 701.27i, 702.145c, 702.145f]"""
    play("""
        me: Curse of Leeches (on me)
        me hand: Memnite
        opp hand: Shock; Shock
        to opp main
        = Leeching Lurker 4/4
        opp cast Shock -> me
        opp cast Shock -> me
        to my main -> opp
        = me board Curse of Leeches
        = me life 16
        cast Memnite
        to opp main
        = opp life 19
        = me life 17""")


def test_a_creature_with_protection_from_equipment() -> None:
    """Stonehewer Giant: the sword goes to who can have it. [CR 608.2d]"""
    n, sword, knight = "Stonehewer Giant", "Bone Saw", "Test Saint"
    new(knight, "Protection from artifacts")
    t = Steps([knight, n], [], libraries=[{sword: 1}])
    t.use(n, sword)
    assert t.size(n) == (5, 4)


def test_only_in_their_next_turn() -> None:
    """Gideon, Battle-Forged: "during its controller's next turn" isn't this turn, if it is theirs."""
    n = new(
        "Test Dare",
        "Target creature an opponent controls attacks during its controller's next turn if able.",
        "Instant",
    )
    t = Steps([], [BEAR], hands=[[n]], step="Upkeep", active=1)
    t.put(n, BEAR)
    t.settle()
    for free in True, False:
        t.until_attack()
        d = t.game.decision
        assert d and d.player == 1
        if free:
            t.game.submit(T.Attack({}))
            until_turn(t, 0)
            until_turn(t, 1)
        else:
            with pytest.raises(ValueError):
                t.game.submit(T.Attack({}))
