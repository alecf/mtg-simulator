"""More doubts about cards, settled: played with what the Oracle text, the rulings, and the rules
say, with three players where it is about each of them."""

import json
from typing import Any

import pytest
from test_audit_settle import ANGEL, BEAR, ELF, FOREST, GIANT, Round
from test_rules_choices import meaning, new, refused

from mtg_sim import Permanent
from mtg_sim import types as T


class Ways(Round):
    """`way` is how an additional cost is paid that can be paid in several ways."""

    way = 0

    def answer(self, picks: Any, yes: Any, kicked: bool) -> None:
        d = self.game.decision
        if d and d.reason == "HowToPay":
            self.game.submit(T.Choose(self.way))
        else:
            super().answer(picks, yes, kicked)

    def from_exile(self, kind: type, name: str, owner: int = 0) -> list[int]:
        """The options of this kind for a card in exile."""
        d = self.game.decision
        assert d and isinstance(d.kind, T.ChooseOne)
        there = [c for c in self.game.observe(0).exile if c.owner == owner]
        ids = {c.id for c in there if name in (c.name, c.face and c.face.name)}
        found = enumerate(d.kind.options)
        return [i for i, o in found if isinstance(o, kind) and getattr(o, "card", None) in ids]


# ---- Mana that is only for some things ----


@pytest.mark.parametrize(
    ("board", "lands"), [("Rootcoil Creeper", 1), ("Lord of the Forsaken", 1), (ELF, 3)]
)
def test_mana_for_a_flashback(board: str, lands: int) -> None:
    """Think Twice costs {2}{U} from the graveyard. [CR 106.6, 601.2g]"""
    think = "Think Twice"
    t = Round([board], [], lands=["Island"] * lands, graveyards=[[think]])
    t.cast(think)
    assert t.names("exile") == [think] and t.held() == [1, 0]


@pytest.mark.parametrize("board", ["Rootcoil Creeper", "Lord of the Forsaken"])
def test_not_for_a_spell_from_a_hand(board: str) -> None:
    """Divination costs {2}{U}, and the Creeper adds one mana for anything."""
    t = Round([board], [], lands=["Island"], hands=[["Divination"]])
    assert not t.options(T.Cast, "Divination")


def test_mana_for_anything_but_a_hand() -> None:
    k, think = "Karolina Dean, Runaway", "Think Twice"
    for where, castable in ("graveyards", True), ("hands", False):
        t = Round([k], [], lands=[], step="Upkeep", **{where: [[think]]})  # type: ignore[arg-type]
        t.to("PrecombatMain")
        assert bool(t.options(T.Cast, think)) == castable


def test_abilities_of_artifacts_are_of_permanents() -> None:
    """ "The mana produced by the last activated ability can't be spent to activate abilities of artifact
    cards in other zones, such as cycling": a ruling on Power Depot. [CR 109.2, 109.2c]"""
    ball = new(
        "Test Ball", "{1}, Sacrifice this artifact: You gain 3 life.\nCycling {1}", "Artifact"
    )
    t = Round(["Renowned Weaponsmith", ball], [], lands=[], hands=[[ball]])
    [there] = t.options(T.Activate, ball)
    t.game.submit(T.Choose(there))
    t.settle()
    assert t.lives() == [23, 20] and t.names("hand") == [ball]
    # Any mana will do for cycling.
    t = Round([ball], [], lands=["Island"], hands=[[ball]])
    assert len(t.options(T.Activate, ball)) == 2


@pytest.mark.parametrize(
    ("said", "means"),
    [
        ("Dragons", '[In(Battlefield), Subtype("Dragon")]'),
        ("colorless Eldrazi", '[In(Battlefield), Subtype("Eldrazi"), Colorless]'),
        ("Dragon sources", '[Subtype("Dragon")]'),
    ],
)
def test_whose_abilities(said: str, means: str) -> None:
    text = f"{{T}}: Add {{C}}{{C}}. Spend this mana only to activate abilities of {said}."
    if "Eldrazi" in said:  # The test's parser doesn't know this type.
        text, means = text.replace("Eldrazi", "Dragons"), means.replace("Eldrazi", "Dragon")
    assert f"only: [Activate({means})]" in meaning(text)


def test_cycling_an_artifact_is_none_of_one() -> None:
    """Kurkesh, Onakke Ancient."""
    k = "Kurkesh, Onakke Ancient"
    ball = new("Test Orb", "{1}, {T}: You gain 3 life.\nCycling {1}", "Artifact")
    t = Round([k], [], hands=[[ball]])
    t.activate(ball)
    assert not any(reason in ("May", "MayPay") for _, reason, _ in t.asked)
    t = Round([k, ball], [])
    t.activate(ball)
    assert t.lives() == [26, 20]


# ---- All at once, or one after another ----


def lifelinked() -> tuple[str, str]:
    """With these you draw a card for each time that a sorcery deals damage."""
    lit = new("Test Lit", "Instant and sorcery spells you control have lifelink.", "Enchantment")
    return lit, new("Test Thanks", "Whenever you gain life, draw a card.", "Enchantment")


@pytest.mark.parametrize("card", ["Winds of Change", "Whirlpool Warrior", "Molten Psyche"])
def test_all_shuffle_before_anybody_draws(card: str) -> None:
    """With Notion Thief, one player draws all the cards: as many as the others had, and as many as
    that player had before. [CR 101.4, 608.2c]"""
    glad = new("Test Glad", "Whenever you draw a card, you gain 1 life.", "Enchantment")
    mine, there = [BEAR, ELF], card == "Whirlpool Warrior"
    hands = [mine if there else [card, *mine], [GIANT], [ANGEL] * 3]
    t = Round([card] if there else [], ["Notion Thief", glad], [], hands=hands)
    (t.activate if there else t.cast)(card)
    assert t.held() == [0, 6, 0] and t.lives()[1] == 26
    t = Round([card] if there else [], [], [], hands=hands)
    (t.activate if there else t.cast)(card)
    assert t.held() == [2, 1, 3]


def test_molten_psyche_deals_it_at_once() -> None:
    """As much to each opponent as they drew this turn. [CR 120.3, 608.2f]"""
    lit, thanks = lifelinked()
    hands = [["Molten Psyche"], [GIANT], [ANGEL] * 3]
    t = Round([lit, thanks, *["Ornithopter"] * 3], [], [], hands=hands)
    t.cast("Molten Psyche")
    assert t.lives() == [24, 19, 17] and t.held() == [1, 1, 3]


@pytest.mark.parametrize("card", ["Whirlpool Rider", "Winds of Change", "Credit Voucher"])
def test_a_commander_that_is_not_shuffled_in(card: str) -> None:
    """It goes to the command zone instead, so one card fewer is drawn. [CR 903.9b]"""
    j, u, v = "Jedit Ojanen", "Unsummon", "Credit Voucher"
    there = [card] if card == v else []
    hand = [u, BEAR, ELF, *([] if there else [card])]
    t = Round([Permanent(j, commander=True), *there], [], hands=[hand])
    t.cast(u, j, yes=False)
    if there:
        ids = [c.id for c in t.game.observe(0).players[0].hand]
        t.activate(v, *ids)
    else:
        t.cast(card)
    assert t.held()[0] == 2


def test_nobody_sees_what_is_revealed_before_choosing() -> None:
    """Kamahl's Summons. [CR 101.4a]"""
    k = "Kamahl's Summons"
    t = Round([], [], [], hands=[[k, BEAR, ELF], [GIANT, "Shock"], [ANGEL]])
    [angel] = t.game.observe(2).players[2].hand
    t.cast(k, [BEAR, ELF], [], [angel.id])
    assert t.boards() == [["Bear Token"] * 2, [], ["Bear Token"]] and t.held() == [2, 2, 1]
    loop, _, after = meaning(
        "Each player may reveal any number of creature cards from their hand. Then each player creates a "
        "2/2 green Bear creature token for each card they revealed this way.",
        "Sorcery",
    ).partition("Reveal(")
    assert "Choose(" in loop and "Choose(" not in after


def test_lands_of_all_at_once() -> None:
    """Scholarship Sponsor: nobody has one yet when the last one chooses."""
    s = "Scholarship Sponsor"
    once = new("Test Once", "Whenever one or more lands enter, you gain 1 life.", "Enchantment")
    t = Round([once], ["Forest"] * 2, ["Forest"] * 3, hands=[[s]])
    t.look = lambda: sum(t.lands())
    t.cast(s, ["Forest"] * 3, ["Forest"], [])
    seen = [(p, n) for p, reason, n in t.asked if reason == "Search"]
    assert seen == [(0, 80), (1, 80)] and t.lands() == [28, 28, 28]
    assert [sum(c.tapped for c in t.cards(player=p)) for p in (1, 2)] == [1, 0]
    assert t.lives() == [21, 20, 20]


def test_fewer_lands_than_allowed() -> None:
    s = "Scholarship Sponsor"
    t = Round([], ["Forest"] * 2, hands=[[s]])
    t.cast(s, [[]])
    assert t.lands() == [25, 27]


@pytest.mark.parametrize("found", [True, False])
def test_a_reminder_for_each_who_cast_it(found: bool) -> None:
    g, shock = "Grim Reminder", "Shock"
    deck = {**FOREST, shock: 1}
    t = Round([], [], [], [], hands=[[g], [shock], [shock]], libraries=[deck])
    for p in (1, 2):
        while t.game.decision.player != p:  # type: ignore[union-attr]
            t.game.submit(T.Choose(0))
        t.game.submit(T.Choose(t.options(T.Cast, shock)[0]))
        while t.game.decision.reason != "Priority":  # type: ignore[union-attr]
            t.answer([T.Player(0)], True, False)
    t.settle()
    picks: list[Any] = [shock] if found else [[]]
    t.cast(g, *picks)
    assert t.lives() == ([16, 14, 14, 20] if found else [16, 20, 20, 20])


def test_chekov_takes_a_land_of_each() -> None:
    """You choose one for each opponent who has exiled any, and may play them for good."""
    e = "Ensign Pavel Chekov"
    decks = [FOREST, {"Swamp": 20}, {GIANT: 20}]
    t = Ways([], [], [], hands=[[e]], libraries=decks, lands=["Island"] * 4 + ["Plains"])
    t.cast(e)
    exiled = [len(t.cards("exile", p)) for p in range(3)]
    assert exiled == [0, 2, 2]  # Two different names, however many Islands.
    [play] = t.from_exile(T.PlayLand, "Swamp", 1)
    assert not t.from_exile(T.Cast, GIANT, 2)
    t.game.submit(T.Choose(play))
    assert t.lands() == [6, 5, 5]


def test_one_creature_of_all_is_assimilated() -> None:
    g = "Gift of Perfection"
    decks = [FOREST, {GIANT: 20}, {ANGEL: 20}]
    t = Round([], [], [], hands=[[g]], libraries=decks)
    state = json.loads(t.game.save())
    t.cast(g, state["players"][2]["library"][-1])
    assert t.boards() == [[ANGEL], [], []] and t.size(ANGEL) == (5, 5)
    assert [len(t.library(p)) for p in (1, 2)] == [20, 19]


def test_the_chosen_one_is_not_among_the_others() -> None:
    """With Grafdigger's Cage it stays on top of the library."""
    g = "Gift of Perfection"
    decks = [FOREST, {GIANT: 1, "Forest": 15}]
    for seed in range(1, 5):
        t = Round(["Grafdigger's Cage"], [], hands=[[g]], libraries=decks, seed=seed)
        before = t.library(1).index(GIANT)
        t.cast(g)
        assert GIANT not in t.names() and t.library(1)[0] == GIANT, before


# ---- Lethal Throwdown ----


@pytest.mark.parametrize(("way", "drawn"), [(0, 0), (1, 1)])
def test_a_modified_creature_sacrificed_as_any(way: int, drawn: int) -> None:
    """ "The modified creature" is the one of the second cost."""
    c, worn = "Lethal Throwdown", "Holy Strength"
    t = Ways([BEAR], [GIANT], hands=[[worn, c]])
    t.cast(worn, BEAR)
    t.way = way
    t.cast(c, GIANT)
    assert t.boards() == [[], []] and t.held() == [drawn, 0]


# ---- Apple of Eden, Isu Relic ----


def apple(theirs: str, *hand: str) -> Ways:
    a = "Apple of Eden, Isu Relic"
    t = Ways([a], [], [], hands=[hand, [theirs]])
    t.activate(a, T.Player(1))
    assert t.lives() == [16, 20, 20] and t.held() == [len(hand), 0, 0]
    return t


def test_only_what_is_cast_this_way() -> None:
    t = apple("Shock", "Memory Plunder")
    assert not t.game.observe(2).exile[0].face  # It is face down for others.
    [cast] = t.from_exile(T.Cast, "Shock", 1)
    t.game.submit(T.Choose(cast))
    t.settle(T.Player(1))
    assert t.lives() == [16, 18, 20] and t.held() == [1, 1, 0]
    # The same card again, from the graveyard.
    t.cast("Memory Plunder", "Shock", "Shock", T.Player(1))
    assert t.lives() == [16, 16, 20] and t.held() == [0, 1, 0]


def test_a_land_this_way() -> None:
    t = apple("Forest")
    [play] = t.from_exile(T.PlayLand, "Forest", 1)
    t.game.submit(T.Choose(play))
    t.settle()
    assert t.lands() == [26, 25, 25] and t.held() == [0, 1, 0]


def test_what_is_not_played_goes_back() -> None:
    t = apple(GIANT)
    t.to("End")
    assert t.held() == [0, 1, 0] and t.names("hand", 1) == [GIANT]


# ---- Spelljack ----


@pytest.mark.parametrize("land", [True, False])
def test_either_side_of_a_countered_card_is_played(land: bool) -> None:
    """ "You may play it": also the land on its back. [CR 701.18b, 712.8]"""
    b, s = "Bala Ged Recovery", "Spelljack"
    t = Ways([], [], hands=[[b, s]], graveyards=[[BEAR]])
    t.game.submit(T.Choose(t.options(T.Cast, b)[0]))
    while t.game.decision.reason != "Priority":  # type: ignore[union-attr]
        t.answer([BEAR], True, False)
    t.cast(s, b)
    assert t.names("exile") == [b] and t.names("graveyard") == [BEAR, s]
    [play] = t.from_exile(T.PlayBack if land else T.Cast, b)
    t.game.submit(T.Choose(play))
    t.settle(*([] if land else [BEAR]))
    assert t.names() == (["Bala Ged Sanctuary"] if land else [])
    assert t.names("hand") == ([] if land else [BEAR])


# ---- Several damages in one sentence ----


def test_an_additional_damage_is_part_of_it() -> None:
    """Kaervek's Hex: each creature is dealt damage once, one or two. [CR 120.4, 616.1]"""
    more = new(
        "Test Ember",
        "If a source you control would deal damage to a permanent, it deals that much damage plus 1 instead.",
        "Enchantment",
    )
    wide = {"power": "0", "toughness": "8"}
    green = new("Test Green", "Defender", mana_cost="{G}", **wide)
    red = new("Test Red", "Defender", mana_cost="{R}", **wide)
    black = new("Test Black", "Defender", mana_cost="{B}", **wide)
    both = new("Test Both", "Defender", mana_cost="{B}{G}", **wide)
    walls = [green, red, black, both]
    for board, taken in ([], [2, 1, 0, 1]), ([more], [3, 2, 0, 2]):
        t = Round([*board, *walls], [], hands=[["Kaervek's Hex"]])
        t.cast("Kaervek's Hex")
        assert [t.the(w).damage for w in walls] == taken


def test_x_and_one_more() -> None:
    """Tropical Storm deals X to those with flying, and 1 more to those that are blue."""
    s, bird, fish = "Tropical Storm", "Wind Drake", "Coral Merfolk"
    t = Round([ANGEL, GIANT, bird, fish], [], hands=[[s]])
    t.cast(s, 3)
    assert t.names() == [GIANT, ANGEL]
    assert t.the(ANGEL).damage == 3 and t.the(GIANT).damage == 0


def test_cone_of_flame() -> None:
    """One event: whoever has lifelink gains once. Its three targets are different."""
    c = "Cone of Flame"
    t = Round([*lifelinked()], [ELF, BEAR, GIANT], hands=[[c]])
    t.cast(c, ELF, BEAR, GIANT)
    assert t.boards()[1] == [] and t.lives() == [26, 20] and t.held() == [1, 0]


# ---- Mindstorm Crown ----


def test_a_hand_as_the_turn_began() -> None:
    """With a second upkeep it isn't the hand as this triggers. [needs/settle2.md 1]"""
    refused(
        "At the beginning of your upkeep, draw a card if you had no cards in hand at the beginning of this "
        "turn. If you had a card in hand, ~ deals 1 damage to you.",
        "Artifact",
    )
