"""More doubts about cards, settled: played with what the Oracle text, the rulings, and the rules
say, with three players where it is about each of them."""

import json
from typing import Any

import pytest
from several_players import Several
from test_audit_read11 import game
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


LOSES = "one or more opponents lose life"
TOKENS = "one or more tokens enter"
EXILED = "one or more cards are put into exile"
DISCARD = "one or more players discard one or more cards"
SACRIFICE = "one or more players sacrifice one or more permanents"
COUNTERS = "one or more counters are put on one or more creatures"


def once(what: str) -> str:
    """With this you draw a card for each time that it happens."""
    name = "Test " + "".join(w.title() for w in what.split() if w not in ("one", "or", "more"))
    return new(name, f"Whenever {what}, draw a card.", "Enchantment")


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


def shown(t: Round) -> tuple[int, int]:
    """Who decides, and how many cards of the others in hands and libraries they can see."""
    d = t.game.decision
    assert d
    seen = t.game.observe(d.player).players
    cards = [
        c for i, p in enumerate(seen) if i != d.player for c in [*p.hand, *p.library, *p.shown]
    ]
    return d.player, len(cards)


@pytest.mark.parametrize("card", ["Kamahl's Summons", "Wandering Archaic"])
def test_what_others_reveal_is_seen_later(card: str) -> None:
    """The last one to choose sees none of it yet. [CR 101.4a]"""
    deck = {BEAR: 9} if card == "Kamahl's Summons" else {"Divination": 9}
    t = Round([], [], [], hands=[[card, BEAR, ELF], [GIANT], [ANGEL]], libraries=[deck] * 3)
    there = {c.id for c in t.game.observe(0).players[0].hand if c.name == card}
    d = t.game.decision
    assert d and isinstance(d.kind, T.ChooseOne)
    # The other side of the Archaic is the last way to cast it.
    ways = [i for i, o in enumerate(d.kind.options) if getattr(o, "card", None) in there]
    t.look = lambda: shown(t)
    t.game.submit(T.Choose(ways[-1]))
    for _ in range(200):
        d = t.game.decision
        assert d
        if d.reason == "Priority" and not t.game.observe(0).stack:
            break
        if isinstance(d.kind, T.SelectObjects):
            t.answer([d.kind.candidates[0]], True, False)
        elif d.reason == "Priority":
            t.game.submit(T.Choose(0))
        else:
            t.answer([], True, False)
    chose = [seen for _, reason, seen in t.asked if reason == "ChooseObjects"]
    assert {p for p, _ in chose} == {0, 1, 2} and {n for _, n in chose} == {0}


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
    # Those who lose life lose it at the same time.
    t = Round([once(LOSES)], [], [], [], hands=[[g], [shock], [shock]], libraries=[deck])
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
    assert t.held()[0] == (1 if found else 0)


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


# ---- Who is dealt two of the amounts that a source deals ----


def test_two_amounts_are_one_damage() -> None:
    """Char at oneself is 6 damage: 1 of it is prevented. [CR 120.4b, 615.1]"""
    said = "If a source would deal damage to you, prevent 1 of that damage."
    t = Round([new("Test Armor", said, "Enchantment")], [], hands=[["Char"]])
    t.cast("Char", T.Player(0))
    assert t.lives() == [15, 20]


def test_a_burst_and_a_storm_are_one_damage() -> None:
    """Wildfire Howl deals 1 and 2 damage to the same creature, and so 1 more than 3. [CR 614.5]"""
    rager = new(
        "Test Rager",
        "Whenever this creature is dealt damage, you gain that much life.",
        toughness="9",
    )
    said = "If a source you control would deal damage to a permanent, it deals that much damage plus 1 instead."
    ember = new("Test Kindling", said, "Enchantment")
    t = Round([rager, ember], [], hands=[["Wildfire Howl"]])
    t.cast("Wildfire Howl", rager, kicked=True)
    assert t.the(rager).damage == 4 and t.lives() == [24, 20]


def test_a_creature_that_deals_damage_to_itself() -> None:
    """As Psionic Entity does, with itself as the target."""
    said = "If a source would deal damage to a creature you control, prevent 1 of that damage."
    text = "{T}: This creature deals 2 damage to any target and 3 damage to itself."
    mind = new("Test Mind", text, toughness="9")
    t = Round([new("Test Shell", said, "Enchantment"), mind], [])
    t.activate(mind, t.the(mind).id)
    assert t.the(mind).damage == 4


def test_my_attacker_in_a_hail_storm() -> None:
    """2 damage as an attacking creature and 1 as one of mine, and all of it at the same time."""
    lit, thanks = lifelinked()
    wall = new("Test Sentry", "Vigilance", toughness="9")
    t = Round([lit, thanks, wall, GIANT], [], hands=[["Hail Storm"]])
    while (d := t.game.decision) and d.reason != "Attackers":
        t.game.submit(T.Choose(0))
    t.game.submit(T.Attack({t.the(wall).id: T.Player(1)}))
    while (d := t.game.decision) and d.reason != "Priority":
        t.answer([], True, False)
    t.cast("Hail Storm")
    assert [t.the(n).damage for n in (wall, GIANT)] == [3, 1]
    # 3 + 1 + 1 for me, gained once.
    assert t.lives() == [24, 20] and t.held() == [1, 0]


def test_only_who_can_be_both_is_added_up() -> None:
    both = meaning("~ deals 4 damage to any target and 2 damage to you.", "Instant")
    assert 'If(Is(Slot("them"), [Among(You)]), N(2), N(0))' in both
    for text in (
        "~ deals 3 damage to target creature and 1 damage to you.",
        "~ deals 3 damage to target creature and 1 damage to that creature's controller.",
        "~ deals 2 damage to any target and 1 damage to any other target.",
    ):
        assert "and: [(" in meaning(text, "Instant")


# ---- What isn't shuffled in ----


def test_elixir_counts_what_is_shuffled_in() -> None:
    """The commander goes to the command zone instead: 3 cards, and no life for it. [CR 903.9b]"""
    j = "Jedit Ojanen"
    t = Round(
        [Permanent(j, commander=True), "Elixir"], [], hands=[["Murder"]], graveyards=[[BEAR, ELF]]
    )
    t.cast("Murder", j, yes=False)
    assert j in t.names("graveyard")
    t.activate("Elixir")
    assert t.names("graveyard") == [] and t.lives() == [43, 40]


# ---- For each player, and yet all at once ----


def wait(t: Round) -> None:
    """Until something is on the stack."""
    while not t.game.observe(0).stack:
        d = t.game.decision
        assert d
        t.game.submit(T.Attack({}) if d.reason == "Attackers" else T.Choose(0))


@pytest.mark.parametrize(
    ("card", "with_", "lives"),
    [
        ("Endless Foot Assault", BEAR, [20, 17, 19, 19]),
        ("Shredder, Shadow Master", "", [20, 7, 7, 7]),
    ],
)
def test_a_token_for_each_opponent_to_be_attacked_by(
    card: str, with_: str, lives: list[int]
) -> None:
    """All created at the same time. [CR 508.4, 608.2f]"""
    t = Round([once(TOKENS), card, *([with_] if with_ else [])], [], [], [])
    t.strike({with_ or card: T.Player(1)})
    assert t.held()[0] == 1 and t.lives() == lives


def test_siegebreaker_copies_for_each_opponent() -> None:
    m = "Mardu Siegebreaker"
    t = Round([once(TOKENS), GIANT], [], [], hands=[[m]])
    t.cast(m, GIANT)
    t.strike({m: T.Player(1)})
    assert t.held()[0] == 1 and t.lives() == [20, 13, 17]


@pytest.mark.parametrize(
    ("extra", "each"),
    [([], 2), (["Doubling Season"], 4), (["Chatterfang, Squirrel General"], 4)],
)
def test_two_elementals_to_attack_each_opponent(extra: list[str], each: int) -> None:
    """Furygale Flocking: all created at once, and as many have to attack each opponent."""
    f = "Furygale Flocking"
    t = Round([once(TOKENS), *extra], [], [], hands=[[f]])
    before = {c.id for c in t.cards(player=0)}
    t.cast(f)
    assert t.held()[0] == 1
    while (d := t.game.decision) and d.reason != "Attackers":
        t.game.submit(T.Choose(0))
    assert d and isinstance(d.kind, T.DeclareAttackers)
    made = {c.id for c in t.cards(player=0)} - before
    wants = [d.kind.pairs[i] for (i,), _, _ in d.kind.wants]
    assert {a for a, _ in wants} == made and len(wants) == d.kind.needed == 2 * each
    assert [sum(whom == T.Player(p) for _, whom in wants) for p in (1, 2)] == [each, each]


def test_who_controls_the_fewest_creatures() -> None:
    t = Round([once(TOKENS), "Gor Muldrak, Amphinologist"], [], [])
    wait(t)
    t.settle()
    assert t.held()[0] == 1
    assert [len(b) for b in t.boards()] == [2, 1, 1]


def test_who_controls_the_most_lands() -> None:
    h = "Tectonic Hellion"
    t = Round([once(SACRIFICE), h], [], [])
    t.strike({h: T.Player(1)})
    assert t.held()[0] == 1 and t.lands() == [23, 23, 23]


def test_fractals_get_their_counters_at_once() -> None:
    t = Round([once(COUNTERS), BEAR], [GIANT], [], hands=[["Oversimplify"]])
    t.cast("Oversimplify")
    sizes = [[c.power for c in t.cards(player=p) if c.name == "Fractal Token"] for p in range(3)]
    assert t.held()[0] == 1 and sizes == [[2], [3], []]


def test_a_card_from_each_graveyard() -> None:
    """Kefka and Summon: Esper Valigarmanda exile them at the same time."""
    k, s = "Kefka, Dancing Mad", "Summon: Esper Valigarmanda"
    t = Round(
        [once(EXILED), once("one or more players lose life"), k],
        [],
        [],
        graveyards=[[], [GIANT], [BEAR]],
    )
    wait(t)
    t.settle(GIANT, BEAR)
    assert t.held()[0] == 2 and t.lives() == [20, 16, 18]
    t = Round([once(EXILED)], [], [], hands=[[s]], graveyards=[["Opt"], ["Shock"], ["Divination"]])
    t.cast(s)
    assert t.held()[0] == 1
    assert [t.names("exile", p) for p in range(3)] == [["Opt"], ["Shock"], ["Divination"]]


def test_libraries_are_exiled_at_once() -> None:
    j = "Jace, Reality Sculptor"
    t = Round(
        [once(EXILED), Permanent(j, counters={"loyalty": 25})],
        [],
        [],
        libraries=[FOREST, {BEAR: 3}, {ELF: 5}],
    )
    t.activate(j, nth=2)
    assert t.held()[0] == 1 and [len(t.library(p)) for p in (1, 2)] == [1, 1]


def test_each_mills_as_many_as_they_have() -> None:
    m, f, g = "Maddening Cacophony", "Folio of Fancies", "Mind Grind"
    decks = [FOREST, {BEAR: 7}, {ELF: 4}]
    t = Round([], [], [], hands=[[m]], libraries=decks)
    t.cast(m, kicked=True)
    assert [len(t.library(p)) for p in (1, 2)] == [3, 2]
    t = Round([f], [], [], hands=[[], [BEAR], [ELF] * 3], libraries=decks)
    t.activate(f, nth=1)
    assert [len(t.library(p)) for p in (1, 2)] == [6, 1]
    t = Round([], [], [], hands=[[g]], libraries=[FOREST, {"Mountain": 3}, {ELF: 4}])
    t.cast(g, 2)
    assert [len(t.library(p)) for p in (1, 2)] == [1, 0]


def test_wand_of_wonder_shuffles_the_rest_back() -> None:
    w = "Wand of Wonder"
    t = Round([w], [], [], libraries=[FOREST, {BEAR: 3, "Divination": 1}, {ELF: 3, "Opt": 1}])
    t.activate(w)
    assert [len(t.library(p)) for p in (1, 2)] == [3, 3]
    assert [t.names("exile", p) for p in (1, 2)] == [["Divination"], ["Opt"]]


def test_noble_heritage_gives_all_counters_at_once() -> None:
    n = "Noble Heritage"
    board = [once(COUNTERS), n, Permanent(ANGEL, commander=True)]
    t = Round(board, [BEAR], [ELF], step="Untap")
    wait(t)
    t.settle([ANGEL], [BEAR], [[]])
    assert t.held()[0] == 1 and [t.the(c).power for c in (ANGEL, BEAR, ELF)] == [6, 4, 1]


@pytest.mark.parametrize(("card", "hurt"), [("Zoyowa Lava-Tongue", 3), ("Osseous Sticktwister", 2)])
def test_all_choose_before_anybody_discards_or_sacrifices(card: str, hurt: int) -> None:
    """ "Then all of the actions occur simultaneously": a ruling on Osseous Sticktwister. [CR 101.4]"""
    t = Round(
        [once(DISCARD), card, BEAR],
        [GIANT],
        [],
        [],
        hands=[["Murder"], [], [ELF], [ANGEL]],
        graveyards=[["Shock", "Divination", "Forest", BEAR]],
    )
    t.cast("Murder", BEAR)
    t.look = lambda: (t.held()[1:], t.boards()[1])
    wait(t)
    t.settle([], [t.the(GIANT).id], [], [], yes=(1, 2))
    asked = {str(seen) for _, reason, seen in t.asked if reason == "May"}
    assert asked == {str(([0, 1, 1], [GIANT]))}
    assert t.held() == [1, 0, 0, 1] and t.boards()[1] == []
    assert t.lives()[1:] == [20, 20, 20 - hurt]


def test_a_card_or_life_for_ob_nixilis() -> None:
    o = "Ob Nixilis, the Adversary"
    board = [once(DISCARD), Permanent(o, counters={"loyalty": 3})]
    t = Round(board, [], [], [], [], hands=[[], [BEAR], [ELF], [ANGEL]])
    who: Any = (1, 2, 4)
    t.activate(o, yes=who)
    assert t.held() == [1, 0, 0, 1, 0] and t.lives() == [20, 20, 20, 18, 18]


def test_hands_are_discarded_at_once() -> None:
    t = Round([once(DISCARD)], [], [], hands=[["Snort"], [BEAR], [ELF]])
    t.cast("Snort", yes=(1, 2))
    assert t.held() == [1, 5, 5] and t.lives() == [20, 15, 15]


def test_azra_bladeseeker_and_no_team() -> None:
    a = "Azra Bladeseeker"
    for yes in (True, False):
        t = Round([], [], hands=[[a, BEAR], [ELF]])
        t.cast(a, yes=yes)
        assert t.held() == [1, 1] and t.names("graveyard") == ([BEAR] if yes else [])


def test_vaevictis_puts_all_of_them_there_at_once() -> None:
    v = "Vaevictis Asmadi, the Dire"
    board = [once("one or more creatures enter"), v, BEAR]
    decks = [{ANGEL: 3}, {ANGEL: 3}, {"Shock": 3}]
    t = Round(board, [ELF], [GIANT], libraries=decks)
    t.strike({v: T.Player(1)}, *(t.the(n).id for n in (BEAR, ELF, GIANT)))
    assert t.held()[0] == 1 and [b.count(ANGEL) for b in t.boards()] == [1, 1, 0]


def test_copies_of_several_at_once() -> None:
    """ "The tokens see each other enter the battlefield": a ruling on Twinflame."""
    t = Round([once(TOKENS), BEAR, ELF], [], hands=[["Twinflame"]])
    t.cast("Twinflame", BEAR, ELF)
    assert t.held()[0] == 1 and [t.names().count(n) for n in (BEAR, ELF)] == [2, 2]


def test_braids_makes_them_lose_life_at_once() -> None:
    """And then a card for each of them. [CR 608.2f]"""
    b = "Braids, Arisen Nightmare"
    t = Round([once(LOSES), b, BEAR], [], [])
    wait(t)
    t.settle(t.the(BEAR).id)
    assert t.held()[0] == 2 + 1 and t.lives() == [20, 18, 18]


def test_mohiam_makes_them_lose_life_at_once() -> None:
    m = "Mohiam, Imperial Truthsayer"
    t = Round([once(LOSES), m], [], [], libraries=[FOREST, {GIANT: 3}, {BEAR: 3}])
    wait(t)
    t.settle(T.Player(1), T.Player(2))
    assert t.held()[0] == 1 and t.lives() == [20, 16, 18]


def test_smugglers_share_of_two() -> None:
    said = (
        "Each opponent searches their library for up to two basic land cards, puts them onto the "
        "battlefield, then shuffles."
    )
    gift = new("Test Estates", said, "Sorcery")
    t = Round([once(TOKENS), "Smuggler's Share"], [], [], hands=[[gift]])
    t.cast(gift, [], ["Forest"] * 2, ["Forest"] * 2)
    wait(t)
    t.settle()
    assert t.held()[0] == 1 and t.names().count("Treasure Token") == 2


@pytest.mark.parametrize("way", ["left", "right"])
def test_aminatou_and_what_makes_lands(way: str) -> None:
    """What is a nonland permanent is known before anybody gains control of it. The next
    player in turn order sits to the left. [CR 101.4, 608.2f]"""
    a = "Aminatou, the Fateshifter"
    grove = new(
        "Test Grove",
        "Creatures you control are Forest lands in addition to their other types.",
        "Enchantment",
    )
    board = [Permanent(a, counters={"loyalty": 7}), BEAR]
    there: list[list[Any]] = [[grove], []] if way == "left" else [[], [grove]]
    t = Round(board, *there, lands=["Plains"])

    def answer(picks: Any, yes: Any, kicked: bool) -> None:
        d = t.game.decision
        if d and isinstance(d.kind, T.ChooseName):
            t.game.submit(T.Choose(d.kind.names.index(way)))
        else:
            Round.answer(t, picks, yes, kicked)

    t.answer = answer  # type: ignore[method-assign]
    t.activate(a, nth=2)
    assert grove in t.names() and BEAR in t.names(player=2 if way == "left" else 1)


def test_whirlwind_denial_waits_for_all() -> None:
    """ "Then all spells and abilities that weren't paid for are countered at the same time": a ruling."""
    w, shock = "Whirlwind Denial", "Shock"
    t = Round([], [], [], hands=[[w], [shock], [shock]])
    for p in (1, 2):
        while (d := t.game.decision) and d.player != p:
            t.game.submit(T.Choose(0))
        t.game.submit(T.Choose(t.options(T.Cast, shock)[0]))
        while (d := t.game.decision) and d.reason != "Priority":
            t.answer([T.Player(0)], True, False)
    while (d := t.game.decision) and d.player != 0:
        t.game.submit(T.Choose(0))
    t.look = lambda: len(t.game.observe(0).stack)
    t.asked.clear()
    t.cast(w, yes=(2,))
    assert [(p, n) for p, reason, n in t.asked if reason == "MayPay"] == [(1, 3), (2, 3)]
    assert t.lives() == [18, 20, 20]


def test_all_of_them_are_known_before_control_changes() -> None:
    found = meaning(
        "At the beginning of your end step, each player gains control of all creatures they own."
    )
    first, _, then = found.partition("ForEach(")
    assert "Note(what: All([Type(Creature)])" in first and "Type(Creature)" not in then


def test_each_exiles_one_card_after_the_other() -> None:
    """ "That player exiles those cards one at a time": a ruling on Laelia, the Blade Reforged. So it
    makes no difference that one player is done before the next one begins."""
    e = "Etali, Primal Conqueror"
    decks = [{"Forest": 2, BEAR: 1}, {"Divination": 3}]
    t = Round([once(EXILED)], [], hands=[[e]], libraries=decks)
    t.cast(e, [[]])
    assert t.held()[0] == len(t.game.observe(0).exile) > 1


@pytest.mark.parametrize(
    "text",
    [
        "Each player who controls the most creatures investigates.",
        "Each opponent may investigate. Each opponent who doesn't loses 1 life.",
    ],
)
def test_several_who_investigate(text: str) -> None:
    """Until the engine creates their Clues at the same time: Kambal, Profiteering Mayor saw the
    first one only. [CR 608.2f, 701.16a]"""
    refused(text, "Sorcery")


# ---- Piles ----


def piles_seen(t: Several) -> list[list[int]]:
    """How many cards are in each pile, as far as those can tell who choose one from now on."""
    sizes: list[list[int]] = []

    def note(d: Any, options: list[str]) -> None:
        if d["reason"] == "ChoosePile":
            sizes.append([len(p) for p in t.whole.observe(d["decider"]).piles])

    t.note = note  # type: ignore[method-assign]
    return sizes


@pytest.mark.parametrize("who", [1, 2])
def test_whichever_opponent_you_choose_sees_the_piles(who: int) -> None:
    """You make the piles and say who chooses, with nothing in between: "An opponent chooses one of
    those piles", "the pile of an opponent's choice". [CR 608.2c, 608.2d, 700.3]"""
    t = game(h0="Steam Augury", l0="Shock; Hill Giant; Squire; Ornithopter; Island")
    seen = piles_seen(t)
    t.cast("Steam Augury", f"0:p{who}", "0:Shock", "0:Squire", f"{who}:Pile 1")
    assert (t.names("hand"), seen) == (["Shock", "Squire"], [[2, 3]])
    t = game(h0="Death or Glory", g0="Hill Giant; Squire")
    seen = piles_seen(t)
    t.cast("Death or Glory", f"0:p{who}", "0:Squire", f"{who}:Pile 2")
    assert (t.names(), t.names("exile"), seen) == (["Squire"], ["Hill Giant"], [[1, 1]])


def test_an_opponent_who_separates_is_chosen_first() -> None:
    t = game(h0="Fact or Fiction", l0="Shock; Hill Giant; Squire; Ornithopter; Island")
    t.cast("Fact or Fiction", "0:p2", "2:Shock", "2:Squire", "0:Pile 1")
    assert t.names("hand") == ["Shock", "Squire"]


@pytest.mark.parametrize(
    "text",
    [
        "Each opponent separates the creatures they control into two piles. For each opponent, you choose one of "
        "their piles. Each opponent sacrifices the creatures in their chosen pile.",
        "Each player separates all nontoken lands they control into two piles. For each player, one of their "
        "piles is chosen by one of their opponents of their choice. Destroy all lands in the chosen piles. Tap "
        "all lands in the other piles.",
    ],
)
def test_all_separate_before_the_first_pile_is_chosen(text: str) -> None:
    """Until `Piles` can be done in two steps: the second player knew which of the first one's piles
    was chosen before they made theirs. [CR 608.2c, 101.4]"""
    refused(text, "Sorcery")
