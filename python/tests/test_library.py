"""The cards that the parser made for good (`mtg_sim.library`), in play.

What is expected here was written from the text of the cards, not from their definitions.
"""

import json
from collections.abc import Sequence
from typing import Any

import pytest

from mtg_sim import Game, Position, Side, _native, conspiracy_names, library, simulate
from mtg_sim import types as T

BASICS = ("Plains", "Island", "Swamp", "Mountain", "Forest")
#: Enough mana for anything.
LANDS = [name for name in BASICS for _ in range(5)]
LIBRARY = dict.fromkeys(BASICS, 8)
OPPONENT = T.Player(1)


class Table:
    """A game from a position, in which the first player does what a test says."""

    def __init__(
        self,
        mine: Sequence[str] = (),
        hand: Sequence[str] = (),
        theirs: Sequence[str] = (),
        *,
        graveyard: Sequence[str] = (),
        their_hand: Sequence[str] = (),
        library: Any = LIBRARY,
        step: Any = "PrecombatMain",
        active: int = 0,
    ) -> None:
        me = Side([*LANDS, *mine], hand=hand, graveyard=graveyard, library=library)
        them = Side([*LANDS, *theirs], hand=their_hand, library=LIBRARY)
        position = Position([me, them], active=active, step=step, turn=5)
        self.game = Game(position, auto_forced=False, check_invariants=True)

    # ---- What there is ----

    def cards(self, zone: str = "battlefield", player: int = 0) -> list[Any]:
        view = self.game.observe(player)
        if zone in ("hand", "graveyard"):
            return list(getattr(view.players[player], zone))
        found = getattr(view, zone)
        return [c for c in found if (c.owner if zone == "exile" else c.controller) == player]

    def names(self, zone: str = "battlefield", player: int = 0) -> list[str]:
        return sorted(c.name for c in self.cards(zone, player) if c.name not in BASICS)

    def the(self, name: str) -> Any:
        [card] = [c for p in (0, 1) for c in self.cards(player=p) if c.name == name]
        return card

    def size(self, name: str) -> tuple[int, int]:
        card = self.the(name)
        return card.power, card.toughness

    def keywords(self, name: str) -> set[str]:
        seen = json.loads(self.game._game.observe(0))["battlefield"]
        [abilities] = [o["chars"]["abilities"] for o in seen if o["chars"]["name"] == name]
        return {a["Keyword"] for a in abilities if "Keyword" in a}

    def life(self) -> tuple[int, int]:
        mine, theirs = self.game.observe(0).players
        return mine.life, theirs.life

    def drawn(self, player: int = 0) -> int:
        """How many cards have left the library."""
        return sum(LIBRARY.values()) - self.game.observe(0).players[player].library_size

    # ---- What is done ----

    def options(self, kind: type, name: str) -> list[int]:
        """The numbers of the options of this kind for what has this name."""
        d = self.game.decision
        assert d and isinstance(d.kind, T.ChooseOne) and d.reason == "Priority", d
        view = self.game.observe(d.player)
        known = [*view.battlefield, *view.players[d.player].hand, *view.players[d.player].graveyard]
        ids = {c.id for c in known if c.name == name}
        found = enumerate(d.kind.options)
        return [
            i
            for i, o in found
            if isinstance(o, kind) and getattr(o, "source", getattr(o, "card", None)) in ids
        ]

    def answer(self, picks: list[Any], yes: bool, kicked: bool) -> None:
        """Answer a question that comes up on the way."""
        d = self.game.decision
        assert d
        k = d.kind
        names = {
            c.id: c.name
            for p in (0, 1)
            for z in ("battlefield", "graveyard", "exile", "hand")
            for c in self.cards(z, p)
        }
        names |= {c.id: c.name for c in self.game.observe(d.player).stack}
        names |= {
            c.id: c.name for c in self.game.observe(d.player).players[d.player].library.values()
        }
        if d.reason in ("ManaAbilities", "SpendMana"):
            options = json.loads(d._json)["kind"]["Choose"]["options"]
            advice = self.game._game.payment_advice()
            i = options.index(json.loads(advice)) if advice else 0
            self.game.submit(T.Choose(i))
        elif isinstance(k, T.SelectObjects):
            chosen: list[Any] = []
            while picks and len(chosen) < k.max:
                like = [
                    c
                    for c in k.candidates
                    if c not in chosen and (c == picks[0] or names.get(c) == picks[0])
                ]
                if not like:
                    break
                chosen.append(like[0])
                picks.pop(0)
            chosen += [c for c in k.candidates if c not in chosen][: max(0, k.min - len(chosen))]
            self.game.submit(T.Select(tuple(chosen)))
        elif isinstance(k, T.AskYesNo):
            self.game.submit(T.YesNo(yes))
        elif d.reason == "Attackers":
            self.game.submit(T.Attack({}))
        elif d.reason == "Blockers":
            self.game.submit(T.Block({}))
        elif isinstance(k, T.ChooseOne) and any(
            isinstance(o, T.PayOptionalCost) for o in k.options
        ):
            wanted = T.PayOptionalCost if kicked else T.DoneChoosing
            i = next((i for i, o in enumerate(k.options) if isinstance(o, wanted)), 0)
            self.game.submit(T.Choose(i))
        else:
            self.game.submit(self.game.suggest())

    def settle(self, *picks: Any, yes: bool = True, kicked: bool = False) -> None:
        """Until nothing is left on the stack. `picks` are chosen when they can be, in this order."""
        left = list(picks)
        for _ in range(400):
            d = self.game.decision
            if d is None:
                break
            if d.reason != "Priority":
                self.answer(left, yes, kicked)
            elif not self.game.observe(0).stack:
                break
            else:
                self.game.submit(T.Choose(0))  # Pass.
        assert not left, f"never chosen: {left}"

    def do(self, kind: type, name: str, *picks: Any, nth: int = 0, **how: bool) -> None:
        self.game.submit(T.Choose(self.options(kind, name)[nth]))
        self.settle(*picks, **how)

    def cast(self, name: str, *picks: Any, **how: bool) -> None:
        self.do(T.Cast, name, *picks, **how)

    def activate(self, name: str, *picks: Any, nth: int = 0, **how: bool) -> None:
        self.do(T.Activate, name, *picks, nth=nth, **how)

    def land(self, name: str, *picks: Any, **how: bool) -> None:
        self.do(T.PlayLand, name, *picks, **how)

    def to(self, step: str, *picks: Any, yes: bool = True) -> None:
        """Pass until this step begins, and let happen what does so then."""
        left = list(picks)
        for _ in range(400):
            view, d = self.game.observe(0), self.game.decision
            assert d
            if view.step == step and d.reason == "Priority" and not view.stack:
                assert not left, f"never chosen: {left}"
                return
            if d.reason == "Priority":
                self.game.submit(T.Choose(0))
            else:
                self.answer(left, yes, False)
        raise AssertionError(f"{step} never comes")

    def attack(self, *names: str, picks: Sequence[Any] = ()) -> None:
        """Attack the opponent, who doesn't block, until combat is over."""
        done, left = False, list(picks)
        while not (done and self.game.observe(0).step == "PostcombatMain"):
            d = self.game.decision
            assert d
            if d.reason == "Attackers":
                self.game.submit(T.Attack({self.the(n).id: OPPONENT for n in names}))
                done = True
            elif d.reason == "Priority":
                self.game.submit(T.Choose(0))
            else:
                self.answer(left, True, False)


# ---- The library as a whole ----


def test_every_card_is_there() -> None:
    kept = library.read(library.PATH)
    assert len(kept) > 11_000
    assert kept.keys() <= set(_native.names_of_all())


@pytest.mark.parametrize("part", range(4))
def test_random_games(part: int) -> None:
    """Some hundred cards, others in each part, with everything that the engine checks about itself.
    All of those in `cards/` are in one of them."""
    own = library.cards.keys() - set(conspiracy_names())  # Those are for sideboards.
    names = sorted(own)[part * 97 :: 293] + sorted(library.written)[part::4]
    deck = dict.fromkeys(names, 1) | dict.fromkeys(BASICS, 6)
    for outcome in simulate(
        [deck, deck],
        games=6,
        seed=part,
        agents="Random",
        check_invariants=True,
        decision_limit=4000,
    ):
        assert outcome.aborted in (None, "DecisionLimit")


# ---- Keywords ----


def test_flying_and_reach() -> None:
    # Restoration Angel flies, so of these only the one with reach can block it.
    t = Table(["Restoration Angel"], theirs=["Runeclaw Bear", "Tel-Jilad Archers"])
    while t.game.decision and t.game.decision.reason != "Blockers":
        d = t.game.decision
        attack = T.Attack({t.the("Restoration Angel").id: OPPONENT})
        t.game.submit(attack if d.reason == "Attackers" else T.Choose(0))
    assert t.game.decision and isinstance(t.game.decision.kind, T.DeclareBlockers)
    assert {b for b, _ in t.game.decision.kind.pairs} == {t.the("Tel-Jilad Archers").id}


def test_persist() -> None:
    t = Table(["Kitchen Finks"], ["Doom Blade"])
    t.cast("Doom Blade", "Kitchen Finks")
    assert t.the("Kitchen Finks").counters == {"-1/-1": 1}
    assert t.life() == (22, 20)


def test_defender_and_transform() -> None:
    t = Table(["Ulvenwald Captive"])
    assert "Defender" in t.keywords("Ulvenwald Captive")
    t.activate("Ulvenwald Captive", nth=0)
    assert t.names() == ["Ulvenwald Abomination"]
    assert t.size("Ulvenwald Abomination") == (4, 6)
    assert "Defender" not in t.keywords("Ulvenwald Abomination")


def test_kicker() -> None:
    for kicked, cards in ((False, 0), (True, 2)):
        t = Table(hand=["Dismantling Blow"], theirs=["Mind Stone"])
        t.cast("Dismantling Blow", "Mind Stone", kicked=kicked)
        assert t.names("graveyard", 1) == ["Mind Stone"]
        assert t.drawn() == cards


# ---- What happens when something enters, attacks, or dies ----


def test_blink() -> None:
    t = Table(["Kitchen Finks"], ["Restoration Angel"])
    t.cast("Restoration Angel", "Kitchen Finks")
    assert t.life() == (22, 20)
    t = Table(["Kitchen Finks"], ["Restoration Angel"])
    t.cast("Restoration Angel", "Kitchen Finks", yes=False)
    assert t.life() == (20, 20)


def test_blink_each_turn() -> None:
    t = Table(["Conjurer's Closet", "Kitchen Finks"])
    t.to("End", "Kitchen Finks")
    assert t.life() == (22, 20)


def test_exiled_until_it_leaves() -> None:
    t = Table(hand=["Banishing Light", "Disenchant"], theirs=["Runeclaw Bear"])
    t.cast("Banishing Light", "Runeclaw Bear")
    assert (t.names("exile", 1), t.names(player=1)) == (["Runeclaw Bear"], [])
    t.cast("Disenchant", "Banishing Light")
    assert (t.names("exile", 1), t.names(player=1)) == ([], ["Runeclaw Bear"])


def test_returning_a_card() -> None:
    t = Table(hand=["Eternal Witness"], graveyard=["Duress", "Ponder"])
    t.cast("Eternal Witness", "Ponder")
    assert (t.names("hand"), t.names("graveyard")) == (["Ponder"], ["Duress"])


def test_landfall_gives_the_ability_to_the_creature() -> None:
    """ "It gains flying" is about the creature, not the land."""
    t = Table(["Fearless Fledgling"], ["Forest"])
    assert "Flying" not in t.keywords("Fearless Fledgling")
    t.land("Forest")
    assert t.size("Fearless Fledgling") == (2, 2)
    assert "Flying" in t.keywords("Fearless Fledgling")
    t.to("Upkeep")
    assert t.size("Fearless Fledgling") == (2, 2)
    assert "Flying" not in t.keywords("Fearless Fledgling")


def test_a_land_that_returns_one() -> None:
    t = Table(hand=["Azorius Chancery"])
    t.land("Azorius Chancery", "Swamp")
    assert t.the("Azorius Chancery").tapped
    assert [c.name for c in t.cards("hand")] == ["Swamp"]


def test_paying_when_something_enters() -> None:
    # Only for creatures with power 2 or less.
    for creature, cards in (("Runeclaw Bear", 1), ("Centaur Courser", 0)):
        t = Table(["Mentor of the Meek"], [creature])
        t.cast(creature)
        assert t.drawn() == cards
    t = Table(["Mentor of the Meek"], ["Runeclaw Bear"])
    t.cast("Runeclaw Bear", yes=False)
    assert t.drawn() == 0


def test_when_a_creature_dies() -> None:
    t = Table(["Zulaport Cutthroat", "Runeclaw Bear"], ["Doom Blade"], ["Centaur Courser"])
    t.cast("Doom Blade", "Runeclaw Bear")
    assert t.life() == (21, 19)
    t = Table(["Zulaport Cutthroat"], ["Doom Blade"], ["Centaur Courser"])
    t.cast("Doom Blade", "Centaur Courser")
    assert t.life() == (20, 20)


def test_tokens_that_enter_attacking() -> None:
    t = Table(["Militia's Pride", "Runeclaw Bear"])
    t.attack("Runeclaw Bear")
    assert t.life() == (20, 17)
    [token] = [c for c in t.cards() if c.token]
    assert (token.power, token.toughness, token.tapped) == (1, 1, True)
    assert token.subtypes == ("Kithkin", "Soldier") and token.colors == {"White"}


def test_entering_and_attacking() -> None:
    library = dict.fromkeys(["Wasteland", "Strip Mine"], 2) | {"Runeclaw Bear": 20}
    t = Table(["Primeval Titan"], library=library)
    t.attack("Primeval Titan", picks=["Wasteland", "Strip Mine"])
    assert t.life() == (20, 14)
    assert len([c for c in t.cards() if "Land" in c.types]) == len(LANDS) + 2
    assert {"Wasteland", "Strip Mine"} <= set(t.names())


# ---- Whenever somebody casts something ----


def test_casting_instants_and_sorceries() -> None:
    t = Table(["Young Pyromancer"], ["Ponder", "Runeclaw Bear"])
    t.cast("Ponder")
    t.cast("Runeclaw Bear")
    assert [(c.power, c.toughness, c.colors) for c in t.cards() if c.token] == [(1, 1, {"Red"})]


def test_an_opponent_casts() -> None:
    kambal = "Kambal, Consul of Allocation"
    t = Table(["Tel-Jilad Archers"], ["Ponder"], [kambal])
    t.cast("Ponder")
    assert t.life() == (18, 22)
    t = Table([kambal], ["Ponder"])
    t.cast("Ponder")
    assert t.life() == (20, 20)


def test_countering() -> None:
    """Swan Song gives the bird to whoever cast the spell."""
    t = Table(hand=["Ponder", "Swan Song"])
    t.game.submit(T.Choose(t.options(T.Cast, "Ponder")[0]))
    while not t.game.decision or t.game.decision.reason != "Priority":
        t.answer([], True, False)
    t.cast("Swan Song", "Ponder")
    assert t.names("graveyard") == ["Ponder", "Swan Song"] and t.drawn() == 0
    [bird] = [c for c in t.cards() if c.token]
    assert (bird.name, bird.power, bird.toughness, bird.colors) == ("Bird Token", 2, 2, {"Blue"})


def test_countering_unless_they_pay() -> None:
    for pays, cards in ((True, 1), (False, 0)):
        t = Table(hand=["Ponder", "Spell Pierce"])
        t.game.submit(T.Choose(t.options(T.Cast, "Ponder")[0]))
        while not t.game.decision or t.game.decision.reason != "Priority":
            t.answer([], True, False)
        t.cast("Spell Pierce", "Ponder", yes=pays)
        assert t.drawn() == cards


# ---- Spells with several parts ----


def test_two_lands_to_different_places() -> None:
    t = Table(hand=["Cultivate"])
    t.cast("Cultivate", "Island", "Swamp", "Swamp")  # The last is which goes to the battlefield.
    lands = [c for c in t.cards() if "Land" in c.types]
    assert len(lands) == len(LANDS) + 1
    assert [c.name for c in t.cards("hand")] == ["Island"] and t.drawn() == 2
    assert [c.name for c in lands if c.tapped].count("Swamp") >= 1


def test_choosing_from_a_hand() -> None:
    hand = ["Runeclaw Bear", "Doom Blade", "Forest"]
    t = Table(hand=["Duress"], their_hand=hand)
    t.cast("Duress", OPPONENT)
    assert t.names("graveyard", 1) == ["Doom Blade"]
    assert len(t.cards("hand", 1)) == 2


def test_any_number_of_modes() -> None:
    theirs = ["Mind Stone", "Runeclaw Bear", "Banishing Light"]
    t = Table(hand=["Casualties of War"], theirs=theirs)
    t.game.submit(T.Choose(t.options(T.Cast, "Casualties of War")[0]))
    for mode in (T.ChooseMode(0), T.ChooseMode(2), T.DoneChoosing()):
        d = t.game.decision
        assert d and d.reason == "Mode" and isinstance(d.kind, T.ChooseOne)
        t.game.submit(T.Choose(d.kind.options.index(mode)))
    t.settle("Mind Stone", "Banishing Light")
    assert t.names("graveyard", 1) == ["Banishing Light", "Mind Stone"]
    assert t.names(player=1) == ["Runeclaw Bear"]


def test_looking_at_the_top() -> None:
    """Augur of Bolas takes an instant or sorcery, and the rest goes to the bottom."""
    t = Table(hand=["Augur of Bolas"], library={"Ponder": 30})
    t.cast("Augur of Bolas", "Ponder")
    assert t.names("hand") == ["Ponder"]
    t = Table(hand=["Augur of Bolas"], library={"Runeclaw Bear": 30})
    t.cast("Augur of Bolas")
    assert t.names("hand") == []


# ---- What is so all the time ----


def test_counting() -> None:
    t = Table(["Auriok Sunchaser", "Mind Stone", "Mind Stone"], ["Cranial Plating"])
    assert t.size("Auriok Sunchaser") == (1, 1) and not t.keywords("Auriok Sunchaser")
    t.cast("Cranial Plating")
    assert t.size("Auriok Sunchaser") == (3, 3) and t.keywords("Auriok Sunchaser") == {"Flying"}
    # Three artifacts, and +1/+0 for each.
    t.activate("Cranial Plating", "Auriok Sunchaser", nth=0)
    assert t.size("Auriok Sunchaser") == (6, 3)


def test_lords() -> None:
    t = Table(["Goblin Chieftain", "Goblin Piker", "Runeclaw Bear"], theirs=["Goblin Roughrider"])
    assert t.size("Goblin Chieftain") == (2, 2)
    assert t.size("Goblin Piker") == (3, 2) and "Haste" in t.keywords("Goblin Piker")
    assert t.size("Runeclaw Bear") == (2, 2)
    assert t.size("Goblin Roughrider") == (3, 2) and not t.keywords("Goblin Roughrider")


# ---- Activated abilities ----


def test_a_planeswalker() -> None:
    t = Table(["Sarkhan Vol", "Runeclaw Bear"], theirs=["Centaur Courser"])
    t.activate("Sarkhan Vol", nth=0)
    assert t.the("Sarkhan Vol").loyalty == 5
    assert t.size("Runeclaw Bear") == (3, 3) and "Haste" in t.keywords("Runeclaw Bear")
    assert t.options(T.Activate, "Sarkhan Vol") == []
    t = Table(["Sarkhan Vol"], theirs=["Centaur Courser"])
    t.activate("Sarkhan Vol", "Centaur Courser", nth=1)
    assert t.the("Sarkhan Vol").loyalty == 2
    assert "Centaur Courser" in t.names() and "Haste" in t.keywords("Centaur Courser")
    t.attack("Centaur Courser")
    t.to("Upkeep")
    assert t.life() == (20, 17) and "Centaur Courser" in t.names(player=1)


def test_from_the_graveyard_after_attacking() -> None:
    t = Table(["Runeclaw Bear"], graveyard=["Bloodsoaked Champion"])
    assert t.options(T.Activate, "Bloodsoaked Champion") == []
    t.attack("Runeclaw Bear")
    t.activate("Bloodsoaked Champion")
    assert "Bloodsoaked Champion" in t.names()


def test_sacrifice_and_return_as_a_cost() -> None:
    t = Table(["Recurring Nightmare", "Runeclaw Bear"], graveyard=["Centaur Courser"])
    t.activate("Recurring Nightmare", "Centaur Courser")
    assert (t.names(), t.names("hand")) == (["Centaur Courser"], ["Recurring Nightmare"])
    assert t.names("graveyard") == ["Runeclaw Bear"]


def test_a_condition_for_an_ability() -> None:
    few, many = ["Bloodline Keeper"], ["Bloodline Keeper", *["Vampire Nighthawk"] * 4]
    assert len(Table(few).options(T.Activate, "Bloodline Keeper")) == 1
    t = Table(many)
    assert len(t.options(T.Activate, "Bloodline Keeper")) == 2
    t.activate("Bloodline Keeper", nth=1)
    sizes = [(c.power, c.toughness) for c in t.cards() if c.name == "Vampire Nighthawk"]
    assert t.size("Lord of Lineage") == (5, 5) and sizes == [(4, 5)] * 4


def next_upkeep(t: Table) -> None:
    t.to("End")
    t.to("Upkeep")


def test_werewolves() -> None:
    t = Table(["Reckless Waif"], ["Shock", "Shock", "Shock"])
    t.cast("Shock", OPPONENT)
    next_upkeep(t)
    assert t.size("Reckless Waif") == (1, 1)
    # Nobody casts anything in the opponent's turn.
    next_upkeep(t)
    assert t.size("Merciless Predator") == (3, 2)
    # One spell isn't enough to turn it back, two are.
    t.to("PrecombatMain")
    t.cast("Shock", OPPONENT)
    next_upkeep(t)
    assert "Merciless Predator" in t.names()
    t = Table(["Reckless Waif"], ["Shock", "Shock"])
    next_upkeep(t)
    next_upkeep(t)
    assert "Merciless Predator" in t.names()
    t.cast("Shock", OPPONENT)
    t.cast("Shock", OPPONENT)
    next_upkeep(t)
    assert "Reckless Waif" in t.names()


def test_an_aura_that_two_spells_end() -> None:
    t = Table(["Grizzly Bears"], ["Call of the Full Moon", "Shock"])
    t.cast("Call of the Full Moon", "Grizzly Bears")
    assert t.size("Grizzly Bears") == (5, 4)
    next_upkeep(t)
    assert "Call of the Full Moon" in t.names()
    t = Table(["Grizzly Bears"], ["Call of the Full Moon", "Shock"])
    t.cast("Call of the Full Moon", "Grizzly Bears")
    t.cast("Shock", OPPONENT)
    next_upkeep(t)
    assert t.names() == ["Grizzly Bears"]


def test_life_lost_last_turn() -> None:
    t = Table(["Feast on the Fallen", "Grizzly Bears", "First Response"], ["Shock"])
    t.cast("Shock", OPPONENT)
    next_upkeep(t)
    assert t.size("Grizzly Bears") == (3, 3)
    # Not for the turn before that, nor for what somebody else has lost.
    next_upkeep(t)
    assert t.size("Grizzly Bears") == (3, 3)
    assert "Soldier Token" not in t.names()
    t = Table(["Feast on the Fallen", "Grizzly Bears", "First Response"], ["Shock"])
    t.cast("Shock", T.Player(0))
    next_upkeep(t)
    assert t.size("Grizzly Bears") == (2, 2)
    assert "Soldier Token" in t.names()


def test_day_and_night() -> None:
    t = Table(hand=["Brimstone Vandal", "Shock", "Shock"])
    assert t.game.observe(0).time is None
    # It becomes day, but it wasn't night: nothing triggers.
    t.cast("Brimstone Vandal")
    assert (t.game.observe(0).time, t.life()) == ("Day", (20, 20))
    # I have cast a spell in my turn, and the opponent none in theirs.
    next_upkeep(t)
    assert (t.game.observe(0).time, t.life()) == ("Day", (20, 20))
    next_upkeep(t)
    assert (t.game.observe(0).time, t.life()) == ("Night", (20, 19))
    t.cast("Shock", OPPONENT)
    t.cast("Shock", OPPONENT)
    next_upkeep(t)
    assert (t.game.observe(0).time, t.life()) == ("Day", (20, 14))


def test_more_at_night() -> None:
    hand = ["Brimstone Vandal", "Olivia's Midnight Ambush", "Olivia's Midnight Ambush"]
    t = Table(hand=hand, theirs=["Colossal Dreadmaw"])
    t.cast("Brimstone Vandal")
    t.cast("Olivia's Midnight Ambush", "Colossal Dreadmaw")
    assert t.size("Colossal Dreadmaw") == (4, 4)
    next_upkeep(t)
    next_upkeep(t)
    assert t.game.observe(0).time == "Night"
    t.cast("Olivia's Midnight Ambush", "Colossal Dreadmaw")
    assert "Colossal Dreadmaw" not in t.names(player=1)


def test_cheaper_at_night() -> None:
    t = Table(hand=["Brimstone Vandal", "Moonrager's Slash", "Moonrager's Slash"])

    def lands_for_it() -> int:
        before = sum(c.tapped for c in t.cards())
        t.cast("Moonrager's Slash", OPPONENT)
        return sum(c.tapped for c in t.cards()) - before

    t.cast("Brimstone Vandal")
    assert lands_for_it() == 3
    next_upkeep(t)
    next_upkeep(t)
    assert lands_for_it() == 1


def test_airbending_a_creature() -> None:
    t = Table(hand=["Aang, Swift Savior"], theirs=["Colossal Dreadmaw"])
    t.cast("Aang, Swift Savior", "Colossal Dreadmaw")
    assert t.names(player=1) == []
    assert t.names("exile", 1) == ["Colossal Dreadmaw"]


def test_waterbending_to_transform() -> None:
    t = Table(["Aang, Swift Savior", "Grizzly Bears"])
    t.activate("Aang, Swift Savior")
    assert "Aang and La, Ocean's Fury" in t.names()
