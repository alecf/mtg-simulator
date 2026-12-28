"""Doubts about cards, settled: played with what the Oracle text and the rules say, most
of them with three or four players."""

import json
from collections.abc import Sequence
from typing import Any

import pytest
from test_library import BASICS, LANDS
from test_rules_choices import Chooser, Mode, meaning, names_in, new, printed

import mtg_sim
from mtg_playtest.script import card_index
from mtg_sim import DeckWithSideboard, Game, Permanent, Position, Side
from mtg_sim import types as T

BEAR, GIANT, ELF, ANGEL = "Runeclaw Bear", "Hill Giant", "Llanowar Elves", "Serra Angel"
FOREST = {"Forest": 20}


class Round(Chooser):
    """A game of as many players as there are boards, in which the first one acts. Everybody has lands
    for anything. `yes` can be the players who say yes, and `picks` a list for each player."""

    def __init__(
        self,
        *boards: Sequence[Any],
        hands: Sequence[Sequence[str]] = (),
        graveyards: Sequence[Sequence[str]] = (),
        libraries: Sequence[Any] = (),
        lives: Sequence[int] = (),
        step: Any = "PrecombatMain",
        active: int = 0,
        lands: Sequence[str] = LANDS,
        seed: int = 1,
        ordered: bool = False,
    ) -> None:
        for name in names_in((boards, hands, graveyards)):
            printed(name)

        def nth(of: Sequence[Any], i: int, other: Any) -> Any:
            return of[i] if i < len(of) else other

        sides = [
            Side(
                [*lands, *board],
                hand=nth(hands, i, ()),
                graveyard=nth(graveyards, i, ()),
                library=nth(libraries, i, FOREST),
                life=nth(lives, i, None),
            )
            for i, board in enumerate(boards)
        ]
        self.n = len(boards)
        position = Position(sides, active=active, step=step, turn=9, ordered=ordered)
        led = any(isinstance(p, Permanent) and p.commander for board in boards for p in board)
        self.game = Game(
            position,
            seed=seed,
            auto_forced=False,
            check_invariants=True,
            commander="Commander" if led else None,
        )
        #: Who was asked what, and what `look` saw then.
        self.asked: list[tuple[int, str, Any]] = []
        self.look: Any = lambda: None

    def cast(self, name: str, *picks: Any, **how: Any) -> None:
        super().cast(name, *picks, **how)

    def lives(self) -> list[int]:
        return [p.life for p in self.game.observe(0).players]

    def held(self) -> list[int]:
        return [p.hand_size for p in self.game.observe(0).players]

    def boards(self) -> list[list[str]]:
        return [self.names(player=p) for p in range(self.n)]

    def lands(self) -> list[int]:
        return [sum(c.name in BASICS for c in self.cards(player=p)) for p in range(self.n)]

    def library(self, player: int = 0) -> list[str]:
        """From the top, as nobody can see it."""
        state = json.loads(self.game.save())
        cards = {o["id"]: o for o in state["objects"]}
        order = reversed(state["players"][player]["library"])
        return [state["cards"][card_index(cards[i])]["def"]["name"] for i in order]

    def the(self, name: str) -> Any:
        [card] = [c for p in range(self.n) for c in self.cards(player=p) if c.name == name]
        return card

    def answer(self, picks: Any, yes: Any, kicked: bool) -> None:
        d = self.game.decision
        assert d
        self.asked.append((d.player, str(d.reason), self.look()))
        mine = picks[d.player] if picks and isinstance(picks[0], list) else picks
        says = yes if isinstance(yes, bool) else d.player in yes
        if mine and isinstance(mine[0], bool) and isinstance(d.kind, T.AskYesNo):
            says = mine.pop(0)
        if isinstance(d.kind, T.SelectObjects) and mine and mine[0] == []:
            mine.pop(0)
            self.game.submit(T.Select(()))
            return
        # The others' cards have names, too.
        if isinstance(d.kind, T.SelectObjects) and mine and isinstance(mine[0], str):
            zones = ("battlefield", "graveyard", "exile")
            known = {c.id: c.name for z in zones for p in range(self.n) for c in self.cards(z, p)}
            if found := [c for c in d.kind.candidates if known.get(c) == mine[0]]:
                mine[0] = found[0]
        super().answer(mine, says, kicked)

    def settle(self, *picks: Any, yes: Any = True, kicked: bool = False) -> None:
        left = [list(p) if isinstance(p, tuple) else p for p in picks]
        for _ in range(900):
            d = self.game.decision
            if d is None:
                break
            if d.reason != "Priority":
                self.answer(left, yes, kicked)
            elif not self.game.observe(0).stack:
                break
            else:
                self.game.submit(T.Choose(0))
        assert not any(left), f"never chosen: {left}"

    def strike(self, attacks: dict[str, Any], *picks: Any, yes: Any = True) -> None:
        """Attack with these whom it says, unblocked, until combat is over."""
        left, done = [list(p) if isinstance(p, tuple) else p for p in picks], False
        for _ in range(900):
            d = self.game.decision
            if d is None or done and self.game.observe(0).step == "PostcombatMain":
                break
            if d.reason == "Attackers":
                self.game.submit(T.Attack({self.the(n).id: whom for n, whom in attacks.items()}))
                done = True
            elif d.reason == "Priority":
                self.game.submit(T.Choose(0))
            else:
                self.answer(left, yes, False)
        assert done and not any(left), f"never chosen: {left}"


# ---- What `choices` knew to be wrong ----

EZIO = "Ezio, Blade of Vengeance"


@pytest.mark.parametrize(
    ("where", "found", "shuffled"), [(0, False, True), (1, True, False), (2, True, True)]
)
def test_only_a_library_that_was_searched_is_shuffled(
    where: int, found: bool, shuffled: bool
) -> None:
    """Auditore Ambush: "If they search their library this way, they shuffle"."""
    deck = {**dict.fromkeys(BASICS, 6), BEAR: 4}
    sides = {"graveyards": [[], [EZIO]], "libraries": [FOREST, deck], "ordered": True}
    t = Round([], [GIANT], [], hands=[["Auditore Ambush"]], **sides)  # type: ignore[arg-type]
    before = t.library(1)
    t.cast("Auditore Ambush", Mode(1), T.Player(1), Mode(where))
    assert t.names("hand", 1) == ([EZIO] if found else [])
    assert sorted(t.library(1)) == sorted(before) and (t.library(1) != before) == shuffled


@pytest.mark.parametrize("kept", ["Leonin Arbiter", "Grizzly Bears"])
def test_a_library_that_cant_be_searched_is_not_offered(kept: str) -> None:
    """Auditore Ambush has a target player search: they can't choose their library either, if
    nobody can search. [CR 101.2, 608.2d]"""
    deck = {**dict.fromkeys(BASICS, 6), EZIO: 1}
    sides = {"graveyards": [[], [EZIO]], "libraries": [FOREST, deck], "ordered": True}
    t = Round([], [GIANT, kept], hands=[["Auditore Ambush"]], **sides)  # type: ignore[arg-type]
    before = t.library(1)
    # With the Arbiter there is nothing to choose.
    where = [] if kept == "Leonin Arbiter" else [Mode(0), EZIO]
    t.cast("Auditore Ambush", Mode(1), T.Player(1), *where)
    assert t.names("hand", 1) == [EZIO]
    assert (t.names("graveyard", 1) == []) == (t.library(1) == before) == (not where)


def test_ajani_in_the_graveyard_only() -> None:
    a, w = "Ajani's Aid", "Ajani, Valiant Protector"
    deck = {**dict.fromkeys(BASICS, 6), w: 1}
    for where, there, shuffled in ((1, 1, False), (0, 0, True)):
        t = Round([], [], hands=[[a]], graveyards=[[w]], libraries=[deck], ordered=True)
        before = t.library()
        t.cast(a, Mode(where), *([] if there else [w]))  # It has to be found in a graveyard.
        assert t.names("hand") == [w] and len(t.names("graveyard")) == 1 - there
        assert (t.library() != before) == shuffled


@pytest.mark.parametrize("where", ["hand", "graveyard and library"])
def test_a_glass_and_a_cap(where: str) -> None:
    a, glass, cap = "Agency Outfitter", "Magnifying Glass", "Thinking Cap"
    words = ["graveyard", "hand", "library", "graveyard and hand", "graveyard and library"]
    deck = {**dict.fromkeys(BASICS, 6), cap: 1}
    t = Round([], [], hands=[[a, glass]], graveyards=[[glass]], libraries=[deck], ordered=True)
    before = t.library()
    more = [cap] if "library" in where else []
    t.cast(a, Mode(words.index(where)), *(more or [glass]))
    assert t.names() == sorted([a, glass, *more])
    assert t.names("hand") == ([] if where == "hand" else [glass])
    assert (t.library() != before) == ("library" in where)


@pytest.mark.parametrize("seed", range(1, 9))
def test_a_dog_rolls_for_each_player_attacked(seed: int) -> None:
    """Iron Mastiff does what the highest roll says."""
    m = "Iron Mastiff"
    t = Round([m, BEAR, ELF], [], [], [], seed=seed)
    t.strike({m: T.Player(1), BEAR: T.Player(2), ELF: T.Player(3)})
    # What the attackers deal in combat, and then the dog's power to one of these.
    results = {1: [16, 16, 18, 19], 10: [20, 12, 18, 19], 20: [20, 12, 14, 15]}
    log = str(t.game._game.log())
    assert t.lives() in results.values(), log


def test_everybody_searches_at_once() -> None:
    """Nobody has a land yet when the last one chooses. [CR 701.23i]"""
    t = Round([], [], [], hands=[["Collective Voyage"]])
    t.look = lambda: sum(t.lands())
    some = ["Forest", "Forest"]
    t.cast("Collective Voyage", [1, *some], [1, *some], [*some], yes=(0, 1))
    seen = [(p, n) for p, reason, n in t.asked if reason == "Search"]
    assert seen == [(0, 75), (1, 75), (2, 75)] and t.lands() == [27, 27, 27]


def test_fractals_of_three() -> None:
    t = Round([BEAR, GIANT], [ANGEL], [], hands=[["Oversimplify"]])
    t.cast("Oversimplify")
    # Who had nothing gets a 0/0, which dies.
    assert t.boards() == [["Fractal Token"], ["Fractal Token"], []]
    made = [[c.power for c in t.cards(player=p) if c.name == "Fractal Token"] for p in (0, 1)]
    assert made == [[5], [4]]


def test_both_choose_before_either_goes() -> None:
    """Eumidian Wastewaker: the defending player doesn't see a permanent gone. [CR 101.4]"""
    e = "Eumidian Wastewaker"
    t = Round([e, GIANT], [], [BEAR], hands=[["Forest"], [], [ELF]])
    t.look = lambda: (t.names(), t.held())
    t.strike({e: T.Player(2)}, GIANT, BEAR)
    assert (2, "ChooseObjects", ([e, GIANT], [1, 0, 1])) in t.asked
    assert t.boards() == [[e], [], []] and t.held() == [1, 0, 1]


def test_a_land_from_a_hand_and_one_from_the_battlefield() -> None:
    e = "Eumidian Wastewaker"
    t = Round([e], [], [], hands=[["Plains"], [ELF]])
    [theirs] = [c.id for c in t.cards(player=1) if c.name == "Island"][:1]
    mine = t.game.observe(0).players[0].hand[0].id
    t.strike({e: T.Player(1)}, mine, theirs)
    assert t.held() == [2, 1, 0] and t.lands() == [25, 24, 25]
    assert not any(p == 2 for p, _, _ in t.asked)


def test_who_cannot_draw_is_not_offered_it() -> None:
    """Wheel of Potential. [CR 121.3]"""
    w = "Wheel of Potential"
    t = Round([], [], [], hands=[[w, BEAR], [GIANT], [ELF]])
    t.cast(w, 3, yes=(0, 2))
    assert t.held() == [3, 1, 3]
    assert [p for p, reason, _ in t.asked if reason == "May"] == [0, 1, 2]
    t = Round(["Omen Machine"], [], [], hands=[[w, BEAR], [GIANT], [ELF]])
    t.cast(w, 3)
    assert t.held() == [1, 1, 1] and not any(reason == "May" for _, reason, _ in t.asked)


def test_a_beam_that_could_have_no_target() -> None:
    """Beamsplitter Mage triggers only "if you control one or more other creatures that spell could
    target". Smite can't target a creature with power 5."""
    b, wurm = "Beamsplitter Mage", "Siege Wurm"
    small = new("Test Smite", "Tap target creature with power 2 or less.", "Instant")
    for others, tapped in ([BEAR, wurm], [b, BEAR]), ([wurm], [b]):
        t = Round([b, *others], [], hands=[[small]])
        t.cast(small, b)
        t.settle()
        assert sorted(c.name for c in t.cards() if c.tapped and c.name in (b, *others)) == tapped


def test_a_friend_discards_and_draws_one_more() -> None:
    """Khorvath's Fury. Foes are dealt as much as they hold."""
    k = "Khorvath's Fury"
    t = Round([], [], [], [], hands=[[k, BEAR, ELF], [GIANT] * 3, [ANGEL] * 4, []])
    t.cast(k, Mode(0), Mode(1), Mode(0), Mode(1))
    assert t.held() == [3, 3, 5, 0] and t.lives() == [20, 17, 20, 20]
    assert [len(t.names("graveyard", p)) for p in range(4)] == [3, 0, 4, 0]


# ---- What the others doubted ----


@pytest.mark.parametrize("killed", [False, True])
def test_a_creature_that_has_left_again_is_copied(killed: bool) -> None:
    """Twilight Diviner makes the copy from what was last known of it. [CR 608.2h]"""
    d = "Twilight Diviner"
    t = Round([d, BEAR], [], hands=[["Zombify", "Lightning Bolt"]], graveyards=[[GIANT]])
    t.game.submit(T.Choose(t.options(T.Cast, "Zombify")[0]))
    left = [GIANT]
    while t.game.decision and t.game.decision.reason != "Priority":
        t.answer(left, True, False)
    while GIANT not in t.names():
        t.game.submit(T.Choose(0))
    assert t.game.observe(0).stack  # The Diviner's ability waits.
    t.cast("Lightning Bolt", GIANT) if killed else t.settle()
    assert t.names() == sorted([d, BEAR, GIANT] + ([] if killed else [GIANT]))


@pytest.mark.parametrize(("first", "copy"), [(True, "Grizzly Bears"), (False, ELF)])
def test_either_of_two_is_copied_though_one_has_left(first: bool, copy: str) -> None:
    d, bears = "Twilight Diviner", "Grizzly Bears"
    t = Round([d], [], hands=[["Rally the Ancestors", "Lightning Bolt"]], graveyards=[[bears, ELF]])
    t.game.submit(T.Choose(t.options(T.Cast, "Rally the Ancestors")[0]))
    while t.game.decision and t.game.decision.reason != "Priority":
        t.answer([2], True, False)
    while bears not in t.names():
        t.game.submit(T.Choose(0))
    t.cast("Lightning Bolt", ELF, first)
    assert t.names() == sorted([d, bears, copy])


@pytest.mark.parametrize(("sphere", "lands"), [(False, 1), (True, 2)])
def test_only_the_named_cost_gets_cheaper(sphere: bool, lands: int) -> None:
    """What Sphere of Resistance adds isn't part of the flashback cost. [CR 118.7a]"""
    less = (
        "Flashback costs you pay cost {2} less. Flashback costs your opponents pay cost {2} more."
    )
    stone = new("Test Cheap Echoes", less, "Artifact")
    spell = new("Test Green Echo", "You gain 3 life.\nFlashback {G}", "Sorcery")
    more = new("Test Dear Spells", "Spells cost {1} more to cast.", "Artifact")
    t = Round([stone, *([more] if sphere else [])], [], graveyards=[[spell]])
    t.cast(spell)
    assert t.lives() == [23, 20] and sum(c.tapped for c in t.cards()) == lands


def test_blitz_for_less_each_time() -> None:
    """Henzie "Toolbox" Torre."""
    text = (
        "Blitz costs you pay cost {1} less for each time you've cast your commander from the command "
        "zone this game."
    )
    less = 'by: Less(mana: "{1}"), times: CommanderCasts'
    assert f'CostChange(of: Spells(cast_by: You, paid: "Blitz"), {less})' in meaning(text)


@pytest.mark.parametrize("moved", [False, True])
def test_the_creature_that_was_enchanted_attacks(moved: bool) -> None:
    """Nettling Curse has chosen it as the ability resolves. [CR 608.2h]"""
    giant = Permanent(GIANT)
    aura = Permanent("Nettling Curse", on=giant)
    t = Round([giant, BEAR, aura], [], hands=[["Inventory Management"]])
    t.activate("Nettling Curse")
    if moved:
        t.cast("Inventory Management", BEAR)
    while t.game.decision and t.game.decision.reason != "Attackers":
        t.game.submit(T.Choose(0))
    d = t.game.decision
    assert d and d.allows(T.Attack({t.the(GIANT).id: T.Player(1)}))
    assert not d.allows(T.Attack({t.the(BEAR).id: T.Player(1)}))


@pytest.mark.parametrize("peace", [False, True])
def test_what_was_really_destroyed_this_way(peace: bool) -> None:
    """Rampage of the Clans: an indestructible permanent and one that regenerates weren't destroyed.
    A token, a commander, and what is exiled instead of being put into a graveyard were."""
    r, relic, jar = "Rampage of the Clans", "Darksteel Relic", "Welding Jar"
    mine = [relic, jar, "Mind Stone", *["Rest in Peace"] * peace]
    boss = Permanent("Traxos, Scourge of Kroog", commander=True)
    t = Round(mine, [boss, "Sol Ring"], [ANGEL], hands=[["Strike It Rich", r]])
    t.cast("Strike It Rich")
    t.activate(jar, "Mind Stone")
    t.cast(r)
    centaur = "Centaur Token"
    assert t.names() == sorted([relic, "Mind Stone", *[centaur] * (1 + peace)])
    assert t.boards()[1:] == [[centaur] * 2, [ANGEL]]


def test_what_regenerates_was_not_destroyed_this_way() -> None:
    """Fumigate. It is tapped as it regenerates, which isn't what is counted. [CR 701.19a]"""
    skeletons, f = "Drudge Skeletons", "Fumigate"
    t = Round([skeletons, BEAR], ["Darksteel Myr", GIANT], hands=[[f]])
    t.activate(skeletons)
    t.cast(f)
    assert t.lives() == [22, 20] and t.boards() == [[skeletons], ["Darksteel Myr"]]


def test_what_was_really_exiled_this_way() -> None:
    m = "Martyr's Cry"
    boss = Permanent("Isamaru, Hound of Konda", commander=True)
    t = Round([ANGEL, BEAR], [boss], [], hands=[["Raise the Alarm", m]])
    t.cast("Raise the Alarm")
    t.cast(m)
    assert t.held() == [3, 1, 0] and t.boards() == [[BEAR], [], []]


def test_a_land_that_was_no_creature_any_more() -> None:
    """What was destroyed is as it was, whatever goes at the same time. [CR 608.2h]"""
    text = "Destroy all creatures and enchantments. You gain 1 life for each creature destroyed this way."
    name = new("Test Reset", text, "Sorcery")
    t = Round(
        ["Nature's Revolt", BEAR], [], hands=[[name]], lands=["Darksteel Citadel", *["Forest"] * 6]
    )
    t.cast(name)
    assert t.lives() == [20 + 7 + 6, 20]  # The other player has six Forests, too.


def until_turn(t: Round, player: int, step: str = "Upkeep") -> None:
    for _ in range(900):
        d, view = t.game.decision, t.game.observe(0)
        assert d
        if d.reason != "Priority":
            t.answer([], True, False)
        elif (view.active, view.step) == (player, step) and not view.stack:
            return
        else:
            t.game.submit(T.Choose(0))
    raise AssertionError("never")


@pytest.mark.parametrize("name", ["Pollen Lullaby", "Icebreaker Kraken"])
def test_what_arrives_later_stays_tapped_too(name: str) -> None:
    """Not untapping isn't a characteristic of these creatures: it is about all that the player has by
    then. [CR 611.2c]"""
    snow = ["Snow-Covered Island"] * 12
    given = Permanent(BEAR, tapped=True)
    t = Round(
        [*snow, given],
        [Permanent(GIANT, tapped=True)],
        hands=[[name, "Harmless Offering"]],
        libraries=[{ANGEL: 40}, {"Forest": 40}],
    )
    t.cast(name, *[T.Player(1)] * (name != "Pollen Lullaby"))
    t.cast("Harmless Offering", T.Player(1), BEAR)
    for tapped in (True, False):
        until_turn(t, 1)
        there = {c.name: c.tapped for c in t.cards(player=1) if c.name in (GIANT, BEAR)}
        assert there == {GIANT: tapped, BEAR: tapped}
        until_turn(t, 0)


def test_every_zone_is_adapted() -> None:
    """Arcane Adaptation: "The same is true for creature spells you control and creature cards you own
    that aren't on the battlefield"."""
    a, caller = "Arcane Adaptation", "Wirewood Herald"
    # The Herald finds an Elf card, which a Giant is now.
    t = Round([caller], [BEAR], hands=[[a, "Lightning Bolt"]], libraries=[{"Forest": 9, GIANT: 1}])
    t.cast(a, "Elf")
    assert "Elf" in t.the(caller).subtypes and "Elf" not in t.the(BEAR).subtypes
    t.cast("Lightning Bolt", caller, GIANT)
    assert t.names("hand") == [GIANT]


def test_an_ooze_counts_the_others() -> None:
    """Printlifter Ooze counts itself among those that the token finds there."""
    ooze = "Printlifter Ooze"
    t = Round([Permanent(ooze, face_down="Cloaked"), BEAR], [GIANT])
    d = t.game.decision
    assert d and isinstance(d.kind, T.ChooseOne)
    way = [i for i, o in enumerate(d.kind.options) if isinstance(o, T.TurnFaceUp)][0]
    t.game.submit(T.Choose(way))
    t.settle()
    [token] = [c for c in t.cards() if c.name == "Ooze Token"]
    assert token.counters == {"+1/+1": 2} and (token.power, token.toughness) == (2, 2)


def test_only_the_next_exhaust_ability_is_copied() -> None:
    """Pit Automaton, and no other ability before it."""
    pit, seeker, pinger = "Pit Automaton", "Skyserpent Seeker", "Prodigal Sorcerer"
    expert = "Afterburner Expert"  # Exhaust, too: two +1/+1 counters.
    t = Round([pit, seeker, pinger, expert], [], libraries=[{"Forest": 30}])
    t.activate(pit)
    t.activate(pinger, T.Player(1))
    assert t.lives() == [20, 19]
    t.activate(seeker)
    assert t.lands()[0] == 25 + 4 and t.the(seeker).counters == {"+1/+1": 2}
    t.activate(expert)
    assert t.the(expert).counters == {"+1/+1": 2}


@pytest.mark.parametrize("mode", ["not the bearer", "the bearer", "the bearer, who died"])
def test_a_wraith_for_who_bears_the_ring(mode: str) -> None:
    """Sauron, the Necromancer asks as combat ends whether he is the Ring-bearer, or was as he left
    the battlefield. [CR 608.2h]"""
    s = "Sauron, the Necromancer"
    t = Round([s, ELF], [], hands=[["Birthday Escape", "Terminate"]], graveyards=[[GIANT]])
    if "not" not in mode:
        t.cast("Birthday Escape", s)
    t.strike({s: T.Player(1)}, GIANT)
    assert t.lives() == [20, 20 - 4 - 3] and t.the(GIANT).tapped
    if "died" in mode:
        t.cast("Terminate", s)
    until_turn(t, 1)
    assert t.names() == sorted([ELF, *[s] * ("died" not in mode), *[GIANT] * ("not" not in mode)])


@pytest.mark.parametrize(
    ("party", "drawn"),
    [((BEAR, GIANT), 1), (("Soul Warden", "Fugitive Wizard", "Elvish Warrior"), 3)],
)
def test_a_thief_hits_two_players(party: tuple[str, ...], drawn: int) -> None:
    d = "The Destined Thief"
    t = Round([d, *party], [], [], hands=[[ANGEL]])
    t.strike({d: T.Player(1), party[0]: T.Player(1), party[1]: T.Player(2)})
    assert len(t.library()) == 20 - drawn
    # "Then discard a card. If you have a full party, instead draw three cards."
    assert t.held()[0] + len(t.names("graveyard")) == 1 + drawn


def hold(t: Round, step: str, player: int, attack: Sequence[str] = ()) -> None:
    """Until this player may act in this step. The attackers go for the first player."""
    for _ in range(900):
        d, view = t.game.decision, t.game.observe(0)
        assert d
        if d.reason == "Attackers":
            t.game.submit(T.Attack({t.the(n).id: T.Player(0) for n in attack}))
        elif d.reason != "Priority":
            t.answer([], True, False)
        elif view.step == step and d.player == player and not view.stack:
            return
        else:
            t.game.submit(T.Choose(0))
    raise AssertionError("never")


@pytest.mark.parametrize(("picks", "lives"), [((), [15, 20, 20]), ((GIANT, BEAR), [20, 20, 15])])
def test_attackers_are_sent_to_another(picks: tuple[str, ...], lives: list[int]) -> None:
    n = "Tuvok, Chief Tactical Officer"
    t = Round([], [GIANT, BEAR], [], hands=[[n]], active=1)
    hold(t, "DeclareAttackers", 0, [GIANT, BEAR])
    t.cast(n, *picks)
    until_turn(t, 2)
    assert t.lives() == lives


def test_a_counselor_lets_them_cast() -> None:
    n = "Cmdr. Troi, Outgoing Empath"
    for cast in (True, False):
        t = Round([n], [], [], hands=[[], ["Lava Spike", GIANT], []], active=1)
        hold(t, "PrecombatMain", 0)
        two, three = T.Player(1), T.Player(2)
        # The copy goes to who has cast it.
        t.activate(n, two, *(["Lava Spike", three, two] if cast else []))
        assert t.lives() == ([20, 17, 17] if cast else [20, 20, 20])
        assert t.held() == ([0, 1, 0] if cast else [1, 2, 0])


def test_after_a_six() -> None:
    e = "Eelectrocute"
    die = new("Test Die", "Roll a six-sided die. You gain life equal to the result.", "Sorcery")
    rolled = set()
    for seed in range(1, 30):
        t = Round([], [], hands=[[die]], graveyards=[[e]], seed=seed)
        assert not t.options(T.Cast, e)
        t.cast(die)
        result = t.lives()[0] - 20
        rolled.add(result)
        assert bool(t.options(T.Cast, e)) == (result == 6)
        if result == 6:
            t.cast(e, T.Player(1))
            assert t.lives()[1] == 18 and t.names("exile") == [e]
    assert 6 in rolled and len(rolled) > 2


@pytest.mark.parametrize("mine", [True, False])
def test_a_battle_and_who_protects_it(mine: bool) -> None:
    """A Siege that you cast is protected by an opponent, and theirs by you. [CR 310.8a]"""
    b, tracker = "Invasion of Zendikar", "Portent Tracker"
    demon = "Etched Host Doombringer"
    t = Round([tracker], [], hands=[[demon, b], [b]], active=0 if mine else 1)
    t.cast(b, yes=False)
    if not mine:
        until_turn(t, 0, "PrecombatMain")
    t.activate(tracker, b, nth=1)
    assert t.the(b).counters == {"defense": 2 if mine else 4}
    t.cast(demon, Mode(1), b)
    assert b not in t.names() if mine else t.the(b).counters == {"defense": 7}


def test_a_commander_that_comes_back_cheaper() -> None:
    """Myth Unbound: {1} less for each time, and a card as it goes back to the command zone."""
    i, removal = "Isamaru, Hound of Konda", "Terminate"
    for myth, paid, held in ([], [1, 3, 5], [2, 1, 0]), (["Myth Unbound"], [1, 2, 3], [3, 3, 3]):
        t = Round([Permanent(i, commander=True), *myth], [], hands=[[removal] * 3])
        for cost, cards in zip(paid, held, strict=True):
            t.cast(removal, i, i)
            assert t.held()[0] == cards
            before = sum(c.tapped for c in t.cards())
            there = {c.id for c in t.game.observe(0).command if c.name == i}
            d = t.game.decision
            assert d and isinstance(d.kind, T.ChooseOne)
            options = list(enumerate(d.kind.options))
            [n] = [n for n, o in options if isinstance(o, T.Cast) and o.card in there]
            t.game.submit(T.Choose(n))
            t.settle()
            assert sum(c.tapped for c in t.cards()) == before + cost


# ---- Stickers and Attractions ----


class Fair(Round):
    """Everything that is offered is taken: a sticker, a copy to cast."""

    def answer(self, picks: Any, yes: Any, kicked: bool) -> None:
        d = self.game.decision
        assert d
        if d.reason in ("StickerOn", "CastNow") and isinstance(d.kind, T.SelectObjects):
            self.asked.append((d.player, str(d.reason), None))
            self.game.submit(T.Select(d.kind.candidates[-1:]))
        else:
            super().answer(picks, yes, kicked)

    def word(self) -> str:
        """What is on the name sticker that was put on something."""
        [word] = [s.word for s in self.game.observe(0).players[0].stickers if s.on is not None]
        assert word
        return word


def fair(main: dict[str, int]) -> DeckWithSideboard:
    attractions = dict.fromkeys(mtg_sim.attraction_names(), 1)
    return DeckWithSideboard(main, "", attractions, mtg_sim.sticker_sheet_names()[:3])


@pytest.mark.parametrize(
    "name",
    [
        "_____ Bird Gets the Worm",
        "_____-o-saurus",
        "Wizards of the _____",
        "_____ _____ _____ Trespasser",
        "Make a _____ Splash",
        "Sword-Swallowing Seraph",
    ],
)
def test_a_name_sticker(name: str) -> None:
    guests = ["Croakid Amphibonaut", "Grabby Tabby", "Scared Stiff", "Sanguine Sipper"]
    mine = ["Goblin Airbrusher", "Wee Champion", *guests]
    pie = "A Good Day to Pie"
    libraries = [fair({"Forest": 20})]
    t = Fair(mine, [GIANT], hands=[[name]], graveyards=[[pie]], libraries=libraries)
    splash = "Splash" in name
    t.cast(name, *[GIANT] * splash)
    word = t.word()
    vowels = len(set("aeiouy") & set(word.lower()))
    assert vowels and "u" in word.lower()
    # Whatever it is on, one sticker was put there.
    assert t.names().count("Treasure Token") == 1 and t.the("Wee Champion").power == 1
    assert (pie in t.names("graveyard")) == splash  # That isn't a creature.
    gained = vowels if "Bird" in name else 0
    assert t.lives() == [20 + gained, 20]
    [it] = [c for c in t.cards() if word in c.name]
    assert it.counters == ({"+1/+1": vowels} if "saurus" in name else {})
    seen = "Wizards" in name
    assert t.held()[0] == seen + (not splash) and len(t.library()) == 20 - seen
    assert t.the(GIANT).tapped == splash
    if "Trespasser" in name:
        t.activate(it.name)
        assert t.the(it.name).power == 2 + 1


@pytest.mark.parametrize("sticker", [True, False])
def test_guests_like_stickers(sticker: bool) -> None:
    """Lifelink, vigilance, menace, and flying, while something of yours is stickered."""
    frog, cat, coward = "Croakid Amphibonaut", "Grabby Tabby", "Scared Stiff"
    sipper = "Sanguine Sipper"
    seraph = "Sword-Swallowing Seraph"
    libraries = [fair({"Forest": 20})]
    t = Fair([sipper, cat, frog, coward], [GIANT], hands=[[seraph]], libraries=libraries)
    if sticker:
        t.cast(seraph)
    them = [t.the(n).id for n in (sipper, cat, frog, coward)]
    blocker = t.the(GIANT).id
    while t.game.decision and t.game.decision.reason != "Attackers":
        t.game.submit(T.Choose(0))
    t.game.submit(T.Attack(dict.fromkeys(them, T.Player(1))))
    while t.game.decision and t.game.decision.reason != "Blockers":
        t.game.submit(T.Choose(0))
    d = t.game.decision
    assert d and t.the(cat).tapped == (not sticker)
    allowed = [d.allows(T.Block({blocker: (one,)})) for one in them]
    assert allowed == ([True, True, False, False] if sticker else [True] * 4)
    t.game.submit(T.Block({}))
    until_turn(t, 1)
    assert t.lives() == [20 + 3 * sticker, 20 - 3 - 4 - 4 - 3]


def test_a_trick_at_an_attraction() -> None:
    """Myra the Magnificent: a copy each time that the Attraction is visited."""
    m, bolt = "Myra the Magnificent", "Lightning Bolt"
    t = Fair([m], [], hands=[[bolt]], libraries=[fair({"Forest": 30})])
    t.cast(bolt, T.Player(1))
    t.activate(m, 1, bolt)
    [fun] = [c for c in t.cards() if "Attraction" in c.subtypes]
    assert fun.counters == {"midway": 1} and t.names("exile") == [bolt]
    visits = 0
    for _ in range(6):
        until_turn(t, 1)
        t.asked = []
        until_turn(t, 0, "PrecombatMain")
        visits += any(reason == "CastNow" for _, reason, _ in t.asked)
    assert visits and sum(t.lives()) == 40 - 3 - 3 * visits


@pytest.mark.parametrize("left", [2, 3])
def test_life_is_paid_with_cards_only_if_there_are_as_many(left: int) -> None:
    """Ashiok, Wicked Manipulator, and only his controller. The Symbol costs 3 life."""
    a, symbol = "Ashiok, Wicked Manipulator", "Unspeakable Symbol"
    ashiok = Permanent(a, counters={"loyalty": 5})
    libraries = [{"Forest": left}, {"Forest": 9}]
    t = Round([ashiok, symbol, BEAR], [symbol, GIANT], libraries=libraries)
    t.activate(symbol, BEAR)
    assert t.the(BEAR).counters == {"+1/+1": 1}
    assert t.lives()[0] == (20 if left == 3 else 17)
    assert len(t.library()) == (0 if left == 3 else 2)
    hold(t, "PrecombatMain", 1)
    t.activate(symbol, GIANT)
    assert t.lives()[1] == 17 and len(t.library(1)) == 9


def test_a_pinata_bursts() -> None:
    robo, removal = "Robo-Piñata", "Terminate"
    libraries = [fair({"Forest": 20})]
    t = Fair([robo], [], hands=[[removal]], libraries=libraries)
    t.cast(removal, robo, Mode(0))
    assert t.game.observe(0).players[0].counters == {"ticket": 2}
    t = Fair([robo, "Wee Champion"], [], hands=[[removal]], libraries=libraries)
    t.cast(removal, robo, Mode(1))
    champion = t.the("Wee Champion")
    assert champion.power == 1
    assert [s.on for s in t.game.observe(0).players[0].stickers if s.on] == [champion.id]


# Cards of games with several players, as they were played.


def test_everybody_returns_their_own() -> None:
    """Patriarch's Bidding: all of any chosen type, each under its owner's control [CR 110.2a]."""
    n = "Patriarch's Bidding"
    yards = [[BEAR, ANGEL], [ELF, BEAR, GIANT], [ANGEL, "Memnite"]]
    t = Round([], [], [], hands=[[n]], graveyards=yards)
    t.cast(n, ["Bear"], ["Elf"], ["Angel"])
    assert t.boards() == [[BEAR, ANGEL], [ELF, BEAR], [ANGEL]]
    assert [t.names("graveyard", p) for p in range(3)] == [[n], [GIANT], ["Memnite"]]


def test_the_dead_live_and_the_living_die() -> None:
    n = "Living Death"
    yards = [[ANGEL], [], [ELF], [BEAR]]
    t = Round([BEAR], [GIANT, "Memnite"], [], [ELF], hands=[[n]], graveyards=yards)
    t.cast(n)
    assert t.boards() == [[ANGEL], [], [ELF], [BEAR]]
    assert [len(t.names("graveyard", p)) for p in range(4)] == [2, 2, 0, 1]


def test_new_hands_for_four() -> None:
    hands = [[BEAR], [BEAR] * 4, [], [GIANT]]
    for name, held in (
        ("Windfall", [4] * 4),
        ("Wheel of Fortune", [7] * 4),
        ("Dark Deal", [0, 3, 0, 0]),
    ):
        t = Round([], [], [], [], hands=[[name, *hands[0]], *hands[1:]])
        t.cast(name)
        assert t.held() == held, name


def test_the_highest_number_hurts() -> None:
    """Wheel of Misfortune: who chose the lowest number keeps their hand."""
    n = "Wheel of Misfortune"
    for numbers, lives, held in (
        ((3, 0, 5, 5), [20, 20, 15, 15], [7, 1, 7, 7]),
        ((2, 2, 2, 2), [18] * 4, [1, 1, 0, 2]),
    ):
        t = Round([], [], [], [], hands=[[n, BEAR], [ELF], [], [GIANT] * 2])
        t.cast(n, *[[x] for x in numbers])
        assert (t.lives(), t.held()) == (lives, held)


def test_everybody_votes() -> None:
    choice, worth = "Tyrant's Choice", "Magister of Worth"
    t = Round([], [GIANT], [BEAR], hands=[[choice]])
    t.cast(choice, [Mode(0)], [Mode(0)], [Mode(1)])
    assert t.boards() == [[], [], []] and t.lives() == [20] * 3
    for mine, boards in ((0, [[BEAR, ELF, worth], [BEAR, GIANT], [ELF]]), (1, [[worth], [], []])):
        t = Round([BEAR], [GIANT], [ELF], hands=[[worth]], graveyards=[[ELF], [BEAR]])
        t.cast(worth, [Mode(mine)], [Mode(0)], [Mode(1)])
        assert [sorted(b) for b in t.boards()] == [sorted(b) for b in boards]


@pytest.mark.parametrize("name", ["Grave Pact", "Dictate of Erebos"])
def test_each_other_player_sacrifices(name: str) -> None:
    t = Round([name, BEAR], [GIANT, ELF], [ELF], [], hands=[["Lightning Bolt"]])
    t.cast("Lightning Bolt", BEAR)
    assert [len(b) for b in t.boards()] == [1, 1, 0, 0]


def test_each_opponent_loses_life() -> None:
    for name, spell, lives in (
        ("Impact Tremors", "Raise the Alarm", [20, 18, 18, 18]),
        ("Zulaport Cutthroat", "Damnation", [22, 18, 18, 18]),
        ("Syr Konrad, the Grim", "Damnation", [20, 18, 18, 18]),
    ):
        t = Round([name, BEAR], [ELF], [], [], hands=[[spell]])
        t.cast(spell)
        assert t.lives() == lives, name


def test_attack_somebody_else() -> None:
    """Kardur, Doomscourge: until his controller's next turn."""
    n = "Kardur, Doomscourge"
    t = Round([], [GIANT], [BEAR], [], hands=[[n]])
    t.cast(n)
    while not ((d := t.game.decision) and d.reason == "Attackers" and d.player == 1):
        if d and d.reason == "Priority":
            t.game.submit(T.Choose(0))
        else:
            t.answer([], True, False)
    giant = t.the(GIANT).id
    assert not d.allows(T.Attack({}))
    allowed = [d.allows(T.Attack({giant: T.Player(p)})) for p in (0, 2, 3)]
    assert allowed == [False, True, True]


def test_offers_are_taken_by_some() -> None:
    """Tempt with Vengeance and Tempt with Discovery."""
    n = "Tempt with Vengeance"
    t = Round([], [], [], [], hands=[[n]])
    t.cast(n, 2, yes=(2, 3))
    assert [len(b) for b in t.boards()] == [6, 0, 2, 2]
    n = "Tempt with Discovery"
    t = Round([], [], [], [], hands=[[n]])
    before = t.lands()
    f = "Forest"
    t.cast(n, [f] * 3, [f], [], [f], yes=(1, 3))
    assert [b - a for a, b in zip(before, t.lands(), strict=True)] == [3, 1, 0, 1]


def test_exiled_from_each_opponent_until_it_leaves() -> None:
    n = "Grasp of Fate"
    boards = [[], [GIANT, ELF], [BEAR], ["Sol Ring"]]
    t = Round(*boards, hands=[[n, "Disenchant"]])
    t.cast(n, GIANT, BEAR, "Sol Ring")
    assert t.boards() == [[n], [ELF], [], []]
    t.cast("Disenchant", n)
    assert [sorted(b) for b in t.boards()] == [sorted(b) for b in boards]


@pytest.mark.parametrize("there", [True, False])
def test_what_was_really_returned_this_way(there: bool) -> None:
    """Flood of Tears, with three permanents and a commander. A token isn't counted, either."""
    flood = "Flood of Tears"
    boss = Permanent("Isamaru, Hound of Konda", commander=True)
    t = Round([boss, BEAR, ELF, "Sol Ring"], [GIANT], hands=[["Raise the Alarm", flood, ANGEL]])
    t.cast("Raise the Alarm")
    t.cast(flood, *([False, ANGEL] if there else [True]))
    assert t.boards() == [[ANGEL] if there else [], []]
    assert not there or t.asked[-1][1] == "ChooseObjects"


# ---- Cards written by hand: doubled tokens, cards that were milled into exile, who has left ----


@pytest.mark.parametrize(
    ("name", "loyalty", "nth", "aim", "tokens"),
    [
        ("Chandra, Acolyte of Flame", 4, 1, "", 4),
        ("Chandra, Flamecaller", 4, 0, "", 4),
        ("Jaxis, the Troublemaker", 0, 0, BEAR, 2),
        ("Nahiri, the Unforgiving", 5, 2, BEAR, 2),
        ("Saheeli, the Gifted", 8, 2, "", 2),
        ("Twinflame", 0, 0, BEAR, 2),
    ],
)
def test_all_of_the_doubled_tokens_go(
    name: str, loyalty: int, nth: int, aim: str, tokens: int
) -> None:
    there = Permanent(name, counters={"loyalty": loyalty}) if loyalty else name
    spell = name == "Twinflame"
    others = ["Doubling Season", "Sol Ring", *([] if "Nahiri" in name else [BEAR])]
    t = Round(
        others if spell else [there, *others],
        [],
        hands=[[name if spell else "Forest"]],
        graveyards=[[BEAR]],
    )
    before = t.names()
    picks = [aim] if aim else []
    if spell:
        t.cast(name, *picks)
    else:
        t.activate(name, *picks, nth=nth)
    assert len(t.names()) == len(before) + tokens
    until_turn(t, 1)
    assert t.names() == before


def test_what_was_milled_into_exile() -> None:
    """Combustible Gearhulk and Liliana, with Rest in Peace. [CR 701.17c]"""
    rest, corpse, hulk = "Rest in Peace", "Walking Corpse", "Combustible Gearhulk"
    t = Round([rest], [], hands=[[hulk]], libraries=[{BEAR: 9}])
    t.cast(hulk, T.Player(1), yes=False)
    assert t.lives() == [20, 14] and t.names("exile") == [BEAR] * 3
    n = "Liliana, Untouched by Death"
    t = Round([rest, Permanent(n, counters={"loyalty": 4})], [], libraries=[{corpse: 9}])
    t.activate(n)
    assert t.lives() == [22, 18] and t.names("exile") == [corpse] * 3


def test_who_convoked_and_died_connives() -> None:
    """Lethal Scheme, at a creature that convoked it. [CR 701.50b]"""
    n = "Lethal Scheme"
    t = Round([ELF, BEAR], [], hands=[[n, "Forest"]], lands=["Swamp", "Swamp"])
    t.game.submit(T.Choose(t.options(T.Cast, n)[0]))
    aim = [BEAR]
    while (d := t.game.decision) and not (d.reason == "Priority" and t.game.observe(0).stack):
        t.answer(aim, True, True)
    assert t.the(BEAR).tapped and t.the(ELF).tapped
    t.asked = []
    t.settle()
    assert t.names() == [ELF]
    assert [reason for _, reason, _ in t.asked].count("Discard") == 2


# ---- The defending player ----


def attack(t: Round, who: dict[str, int]) -> None:
    """These attack these players, and the attacking player has priority then."""
    while (d := t.game.decision) and d.reason != "Attackers":
        t.game.submit(T.Choose(0)) if d.reason == "Priority" else t.answer([], True, False)
    t.game.submit(T.Attack({t.the(n).id: T.Player(p) for n, p in who.items()}))
    while (d := t.game.decision) and d.reason != "Priority":
        t.answer([], True, False)


def test_each_attacker_has_its_own_defending_player() -> None:
    """[CR 508.5, 508.5a]"""
    t = Round(["Brutal Hordechief", BEAR, GIANT], [], [], [])
    t.strike({BEAR: T.Player(1), GIANT: T.Player(3)})
    assert t.lives() == [22, 20 - 2 - 1, 20, 20 - 3 - 1]
    bear, n = Permanent(BEAR), "Captain America's Shield"
    t = Round([bear, Permanent(n, on=bear), GIANT], [ELF], [ANGEL], [])
    t.strike({BEAR: T.Player(2), GIANT: T.Player(1)})
    assert t.the(ANGEL).tapped and not t.the(ELF).tapped
    n = "Ancient Hellkite"
    t = Round([n, BEAR], [ELF], [ANGEL])
    attack(t, {n: 2, BEAR: 1})
    t.activate(n)
    assert t.the(ANGEL).damage == 1 and t.the(ELF).damage == 0
    t = Round(["Within Range", BEAR, GIANT, ELF], [], [], [])
    t.strike({BEAR: T.Player(1), GIANT: T.Player(1), ELF: T.Player(2)})
    assert t.lives() == [20, 20 - 2 - 3 - 2, 20 - 1 - 1, 20]


def test_who_defends_when_the_attacker_has_died() -> None:
    n, bolt = "Brutal Hordechief", "Lightning Bolt"
    t = Round([n, BEAR], [], [], hands=[[bolt]])
    attack(t, {BEAR: 2})
    t.cast(bolt, BEAR)
    t.settle()
    assert t.lives() == [21, 20, 19]


@pytest.mark.parametrize(("player", "blocks"), [(1, False), (2, True)])
def test_can_be_blocked_by_who_has_no_enchantment(player: int, blocks: bool) -> None:
    n = "Bubbling Beebles"
    t = Round([n], ["Rest in Peace", BEAR], [GIANT])
    attack(t, {n: player})
    while (d := t.game.decision) and d.reason != "Blockers":
        t.game.submit(T.Choose(0))
    assert d and d.player == player
    blocker = t.the(BEAR if player == 1 else GIANT).id
    assert d.allows(T.Block({blocker: (t.the(n).id,)})) == blocks


def test_any_defending_player() -> None:
    """For what isn't about an attacking creature, any one of them. [CR 508.5a]"""
    sleigh, guard, yare = "Arcum's Sleigh", "Kjeldoran Guard", "Yare"
    snow = "Snow-Covered Island"
    for boards, sleds, guards in (([[], []], 0, 1), ([[], [snow]], 1, 1), ([[snow], [snow]], 1, 0)):
        t = Round([sleigh, guard, BEAR], *boards)
        assert not t.options(T.Activate, sleigh) and not t.options(T.Activate, guard)
        attack(t, {BEAR: 1})
        assert len(t.options(T.Activate, sleigh)) == sleds
        assert len(t.options(T.Activate, guard)) == guards
    t = Round([BEAR], [], [GIANT], hands=[[yare]])
    attack(t, {BEAR: 1})
    t.cast(yare, GIANT)
    assert t.the(GIANT).power == 6


def test_a_prowler_that_blocked_isnt_worth_a_card() -> None:
    n, bolt = "Guildsworn Prowler", "Lightning Bolt"
    t = Round([n], [GIANT], hands=[[bolt]])
    t.cast(bolt, n)
    assert t.held() == [1, 0]
    for active, cards in ((0, 1), (1, 0)):  # Blocked, and blocking.
        t = Round([n], [GIANT], active=active)
        mine, theirs = t.the(n).id, t.the(GIANT).id
        at, by = (theirs, mine) if active else (mine, theirs)
        while n in t.names() or t.game.observe(0).stack:
            d = t.game.decision
            assert d and t.game.observe(0).step != "End"
            if d.reason == "Attackers":
                t.game.submit(T.Attack({at: T.Player(1 - active)}))
            elif d.reason == "Blockers":
                t.game.submit(T.Block({by: (at,)}))
            else:
                t.game.submit(T.Choose(0))
        assert t.held()[0] == cards and not t.names(player=1)


def test_an_elf_that_is_no_creature() -> None:
    """As Wellgabber Apothecary."""
    text = "{1}{W}: Prevent all damage that would be dealt to target tapped Elf or Goblin creature this turn."
    both = [f'AllOf([Type(Creature), Subtype("{kind}")])' for kind in ("Elf", "Goblin")]
    assert f"(what: [OneOf([{', '.join(both)}]), Tapped])" in meaning(text)


@pytest.mark.parametrize("more", [0, 1])
def test_thirteen_permanents(more: int) -> None:
    n = "Stensia Uprising"
    t = Round([n], [], lands=["Mountain"] * (11 + more))
    until_turn(t, 1)  # Somebody is the target.
    assert sum(t.lives()) == (40 if more else 33) and (n in t.names()) == bool(more)


def test_a_snail_is_worth_its_power() -> None:
    n, rat = "Wick, the Whorled Mind", "Typhoid Rats"
    t = Round([], [], [], hands=[[n, rat]])
    t.cast(n)
    t.cast(rat)
    assert t.the("Snail Token").counters == {"+1/+1": 1}
    t.activate(n)
    assert t.lives() == [20, 18, 18] and t.held()[0] == 2


# ---- What several players do at once ----


@pytest.mark.parametrize(
    ("name", "each"),
    [("Browbeat", 5), ("Vexing Devil", 4), ("Longhorn Firebeast", 5), ("Book Burning", 6)],
)
def test_everybody_decides_before_anybody_is_hurt(name: str, each: int) -> None:
    """ "Any player may have it deal damage to them": in turn, and then to all of them. [CR 101.4]"""
    t = Round([], [], [], hands=[[name]])
    t.look = t.lives
    if name == "Browbeat":
        t.cast(name, T.Player(0), yes=(1, 2))
    else:
        t.cast(name, yes=(1, 2))
    asked = [(p, lives) for p, reason, lives in t.asked if reason == "May"]
    assert [a for a in asked if a[0]] == [(1, [20] * 3), (2, [20] * 3)]
    assert t.lives() == [20, 20 - each, 20 - each] and t.held() == [0, 0, 0] and not t.names()


def test_nobody_takes_five() -> None:
    t = Round([], [], [], hands=[["Browbeat"]])
    t.cast("Browbeat", T.Player(0), yes=())
    assert t.lives() == [20, 20, 20] and t.held() == [3, 0, 0]


def test_a_viper_asks_once_for_each_counter() -> None:
    v = "Rottenmouth Viper"
    t = Round([Permanent(v, counters={"blight": 1})], [BEAR], [], [], hands=[[], [], [ELF] * 3])
    t.strike({v: T.Player(1)}, [], [BEAR], [], [])
    # The second counter, so twice: a bear and then 4 life, after which the snake deals 6.
    assert t.the(v).counters == {"blight": 2}
    assert t.lives() == [20, 10, 12, 12] and t.boards() == [[v], [], [], []]


def test_life_lost_by_each_as_they_stand() -> None:
    t = Round([], [BEAR], [], [], hands=[["Skull Storm"]], lives=[20, 20, 15, 20])
    t.cast("Skull Storm")
    assert t.lives() == [20, 20, 7, 10] and t.boards() == [[], [], [], []]
    t = Round(["Outpace Oblivion"], [], [])
    t.activate("Outpace Oblivion")
    assert t.lives() == [18, 18, 18]
    g = "Gul Dukat, Colonial Prefect"
    t = Round([g], [], [], hands=[["Lightning Bolt", "Shock"]])
    t.cast("Lightning Bolt", T.Player(1))
    t.cast("Shock", T.Player(2))
    until_turn(t, 1)
    assert t.lives() == [25, 14, 16]


def test_each_mills_or_creates_a_number_of_their_own() -> None:
    """Half of each one's own library, and as many tokens as each one's own creatures. [CR 608.2e]"""
    a, b = "Singularity Rupture", "The Phasing of Zhalfir"
    libraries = [{"Forest": 9}, {"Forest": 20}, {"Forest": 30}]
    t = Round([BEAR], [GIANT], [], hands=[[a]], libraries=libraries)
    t.cast(a, T.Player(0), T.Player(1))
    assert [p.library_size for p in t.game.observe(0).players] == [5, 10, 30]
    assert t.boards() == [[], [], []]
    t = Round([BEAR], [GIANT, ELF], [], hands=[[b]])
    t.cast(b, 3)
    assert t.boards() == [["Phyrexian Token"], ["Phyrexian Token"] * 2, []]


# ---- What `read8` doubted ----


@pytest.mark.parametrize("dead", [True, False])
def test_orvar_copies_one_that_has_died(dead: bool) -> None:
    """One of the two targets is still there, so the "if" is still true, and the other one is copied
    as it last was. [CR 603.4, 608.2h]"""
    o = "Orvar, the All-Form"
    t = Round([o, BEAR, GIANT], [], hands=[["Symbiosis", "Terminate"]])
    bear, giant = t.the(BEAR).id, t.the(GIANT).id
    for name, targets in (("Symbiosis", [bear, giant]), ("Terminate", [bear])):
        t.game.submit(T.Choose(t.options(T.Cast, name)[0]))
        while (d := t.game.decision) and d.reason != "Priority":
            t.answer(targets, True, False)
    # The copy that Terminate made is a bear in any case.
    t.settle(yes=dead)
    assert t.names() == sorted([o, GIANT, BEAR, BEAR if dead else GIANT])


@pytest.mark.parametrize("times", [1, 2, 3])
def test_a_palace_counts_this_time_too(times: int) -> None:
    """Nothing else makes white mana."""
    boss, n = "Isamaru, Hound of Konda", "Opal Palace"
    lands = ["Swamp", "Mountain"] * 9 + [n] * 9
    t = Round([Permanent(boss, commander=True)], [], hands=[["Terminate"] * 3], lands=lands)
    for i in range(times):
        t.cast("Terminate", boss, boss)
        from_palace(t, boss, n)
        assert t.the(boss).counters == {"+1/+1": i + 1}


def from_palace(t: Round, boss: str, n: str) -> None:
    """Cast this commander with the mana of an Opal Palace."""
    here = {c.id for c in t.cards() if c.name == n and not c.tapped}
    led = {c.id for c in t.game.observe(0).command if c.name == boss}
    makes = option(t, lambda o: isinstance(o, T.Activate) and o.source in here and o.ability == 1)
    t.game.submit(T.Choose(makes))
    while (d := t.game.decision) and d.reason != "Priority":
        t.answer(["White"], True, False)
    t.game.submit(T.Choose(option(t, lambda o: isinstance(o, T.Cast) and o.card in led)))
    t.settle()


def option(t: Round, fits: Any) -> int:
    d = t.game.decision
    assert d and isinstance(d.kind, T.ChooseOne)
    return next(i for i, o in enumerate(d.kind.options) if fits(o))


def acting(t: Round, step: str, active: int) -> None:
    """Until the first player may act in this step of that player's turn."""
    for _ in range(900):
        d, seen = t.game.decision, t.game.observe(0)
        assert d
        if d.reason != "Priority":
            t.answer([], True, False)
        elif d.player == 0 and (seen.step, seen.active) == (step, active) and not seen.stack:
            return
        else:
            t.game.submit(T.Choose(0))
    raise AssertionError(step)


def test_creature_spells_but_no_land_creatures() -> None:
    """ "You may cast a creature spell from your graveyard" doesn't let a land be played. [CR 305.9]"""
    arbor = "Dryad Arbor"

    def offered(t: Round) -> list[int]:
        return [
            len(t.options(T.Cast, BEAR)),
            *(len(t.options(k, arbor)) for k in (T.Cast, T.PlayLand)),
        ]

    t = Round(["Kotis, Sibsig Champion"], [], graveyards=[[arbor, BEAR, *[GIANT] * 4]])
    assert offered(t) == [1, 0, 0]
    t = Round(["Chainer, Nightmare Adept"], [], hands=[["Shock"]], graveyards=[[arbor, BEAR]])
    t.activate("Chainer, Nightmare Adept")
    assert offered(t) == [1, 0, 0]
    t = Round(["Tarrian's Journal"], [], graveyards=[[arbor, BEAR]])
    t.activate("Tarrian's Journal")
    acting(t, "Upkeep", 1)
    acting(t, "PrecombatMain", 0)
    t.activate("The Tomb of Aclazotz")
    assert offered(t) == [1, 0, 0]
    t.cast(BEAR)
    assert t.the(BEAR).counters == {"finality": 1} and "Vampire" in t.the(BEAR).subtypes


def test_a_bandit_steals_the_top_card() -> None:
    """The first spell in each opponent's turn, whoever it is aimed at."""
    b, me, them = "Blightwing Bandit", ["Lightning Bolt", "Shock", "Shock"], [{ANGEL: 9}, {ELF: 9}]
    t = Round([b], [], [], hands=[me], libraries=[FOREST, *them], lands=["Mountain"] * 8)

    def gone() -> list[int]:
        return [len(t.cards("exile", p)) for p in range(3)]

    t.cast("Shock", T.Player(2))
    assert gone() == [0, 0, 0]
    for name in ("Lightning Bolt", "Shock"):
        acting(t, "Upkeep", 1)
        t.cast(name, T.Player(2))
        assert gone() == [0, 1, 0]
    acting(t, "PrecombatMain", 0)
    [card] = t.cards("exile", 1)
    t.game.submit(T.Choose(option(t, lambda o: isinstance(o, T.Cast) and o.card == card.id)))
    t.settle()
    assert t.names() == [b, ANGEL]  # With red mana only.


@pytest.mark.parametrize(
    ("more", "pays", "left"), [((), True, 2), ((), False, 1), (("Doubling Season",), False, 1)]
)
def test_satyas_tokens_go_unless_paid_for(more: Sequence[str], pays: bool, left: int) -> None:
    s = "Satya, Aetherflux Genius"
    t = Round([s, ELF, *more], [])
    t.strike({s: T.Player(1)}, ELF)
    assert t.names().count(ELF) == (3 if more else 2)
    for _ in range(900):
        d = t.game.decision
        if t.game.observe(0).active:
            break
        assert d
        if d.reason == "Priority":
            t.game.submit(T.Choose(0))
        else:
            t.answer([], pays, False)
    assert t.names().count(ELF) == left
    assert t.game.observe(0).players[0].counters == {"energy": 1 if pays else 2}


# ---- What one source deals to several at the same time ----

GRAND, PRIEST = "Soulfire Grand Master", "Marauding Blight-Priest"
YOU, THEM, THIRD = T.Player(0), T.Player(1), T.Player(2)


@pytest.mark.parametrize(
    ("name", "picks", "lives", "dealt"),
    [
        ("Char", [THEM], [20 - 2 + 6, 15, 19], {}),
        ("Burn the Accursed", [ANGEL], [27, 17, 19], None),
        ("Cunning Strike", [ANGEL, THIRD], [24, 19, 17], {ANGEL: 2}),
        ("Boulder Dash", [THIRD, ANGEL], [23, 19, 17], {ANGEL: 1}),
        ("Cone of Flame", [THEM, THIRD, ANGEL], [26, 18, 17], {ANGEL: 3}),
        ("Radiating Lightning", [THEM], [25, 16, 19], {ANGEL: 1, GIANT: 1}),
        ("Chandra's Fury", [THEM], [26, 15, 19], {ANGEL: 1, GIANT: 1}),
        ("Reckless Rage", [GIANT, PRIEST], [26, 19, 19], None),
        ("Self-Destruct", [PRIEST, ANGEL], [20, 20, 20], None),
    ],
)
def test_damage_in_one_sentence_is_one_event(
    name: str, picks: list[Any], lives: list[int], dealt: dict[str, int] | None
) -> None:
    """All of it is gained at once, so the priest triggers once. [CR 120.3f]"""
    t = Round([GRAND, PRIEST], [ANGEL, GIANT], [], hands=[[name]])
    t.cast(name, *picks)
    assert t.lives() == lives
    for card, damage in (dealt or {}).items():
        assert t.the(card).damage == damage


def test_an_ability_deals_to_two() -> None:
    """Also one that a card gives, and one that hurts what deals it."""
    for name, target, life in (("Fireslinger", THEM, 21), ("Psionic Sliver", THEM, 25)):
        t = Round([name, PRIEST], [], [], hands=[["Lifelink"]])
        t.cast("Lifelink", name)
        t.activate(name, target)
        # One damage to you and two gained, or five gained.
        assert t.lives() == [life, 18 if name == "Fireslinger" else 17, 19]
        assert (name in t.names()) == (name == "Fireslinger")


def test_a_green_creature_is_dealt_two() -> None:
    """Kaervek's Hex: "and an additional 1 damage to each green creature"."""
    t = Round([GRAND, PRIEST], [ANGEL], ["Craw Wurm"], hands=[["Kaervek's Hex"]])
    t.cast("Kaervek's Hex")
    assert t.the("Craw Wurm").damage == 2 and t.the(ANGEL).damage == 1
    assert t.the(PRIEST).damage == 0 and t.lives() == [24, 19, 19]


def test_all_that_a_spike_hits_is_exiled() -> None:
    n = "Serpentine Spike"
    t = Round([GRAND, PRIEST], [BEAR, GIANT, ANGEL], [], hands=[[n]])
    t.cast(n, BEAR, GIANT, ANGEL)
    assert t.lives() == [29, 19, 19] and t.names(player=1) == []
    assert t.names("exile", 1) == sorted([BEAR, GIANT, ANGEL])


def test_a_fire_shared_with_the_controller() -> None:
    n = "Liquid Fire"
    t = Round([GRAND, PRIEST], [ANGEL], [], hands=[[n]])
    t.cast(n, Mode(2), ANGEL)
    assert t.lives() == [25, 16, 19] and t.the(ANGEL).damage == 2


def test_two_sentences_are_two_events() -> None:
    text = "~ deals 2 damage to any target. ~ deals 1 damage to you."
    assert "and: [" not in meaning(text, "Sorcery")
    assert "[Among(You)]), N(1), N(0))" in meaning(
        "~ deals 2 damage to any target and 1 damage to you.", "Sorcery"
    )


@pytest.mark.parametrize(
    ("lands", "gained", "hurt"),
    [(["Mountain"] * 3, 9, 0), (["Forest"] * 3, 3, 3), (["Mountain", "Forest", "Forest"], 12, 3)],
)
def test_a_spout_of_two_colors_is_one_event(lands: list[str], gained: int, hurt: int) -> None:
    """Three creatures without flying, among them the priest, and an angel."""
    t = Round([GRAND, PRIEST], [ANGEL, ELF], [], hands=[["Firespout"]], lands=lands)
    t.cast("Firespout")
    assert t.lives() == [20 + gained, 19, 19] and t.the(ANGEL).damage == hurt
    assert t.names(player=1) == ([ELF, ANGEL] if gained == 3 else [ANGEL])
