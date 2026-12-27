"""Cards that ask what has happened this turn, made from their Oracle text."""

import json
from collections.abc import Sequence
from typing import Any

import pytest

from mtg_cards import Parser, Refused
from mtg_sim import Game, Position, Side, _native
from mtg_sim import types as T

PARSER = Parser(["Bear"])
CREATURE = 'name: "Test Card", types: [Creature], power: 2, toughness: 2'

DIED = "Moves(what: [Type(Creature)], from: Battlefield, to: Graveyard)"
ENTERED = "Moves(what: [Type(Land), ControlledBy(You)], to: Battlefield)"
END = "At the beginning of your end step, "
DRAW = "body: (effects: [Draw(who: You)])"


def card(text: str, types: str = "Creature — Bear") -> dict[str, Any]:
    c = {"name": "Test Card", "layout": "normal", "mana_cost": "{1}{G}", "type_line": types}
    if types.startswith("Creature"):
        c |= {"power": "2", "toughness": "2"}
    return c | {"oracle_text": text}


def read(ron: str) -> Any:
    return json.loads(_native.read_cards(f"[{ron}]"))[0]["abilities"]


def abilities(c: dict[str, Any]) -> Any:
    return read(PARSER.card(c))


def written(ron: str) -> Any:
    return read(f"({CREATURE}, abilities: [{ron}])")


@pytest.mark.parametrize(
    ("asks", "ron"),
    [
        ("a creature died", f"Happened(when: {DIED})"),
        ("three or more creatures died", f"Compare(HowOften(when: {DIED}), Ge, N(3))"),
        ("you gained life", "Happened(when: GainsLife(who: You))"),
        ("you gained 3 or more life", "Compare(HowMuch(when: GainsLife(who: You)), Ge, N(3))"),
        ("an opponent lost life", "Happened(when: LosesLife(who: Opponents))"),
        # One opponent alone has to have lost that much.
        (
            "an opponent lost 3 or more life",
            'Compare(Most(of: Opponents, each: LifeLost(Slot("it"))), Ge, N(3))',
        ),
        ("you've drawn two or more cards", "Compare(HowOften(when: Draws(who: You)), Ge, N(2))"),
        (
            "you've cast a noncreature spell",
            "Happened(when: Casts(who: You, what: [Not(Type(Creature))]))",
        ),
        (
            "a permanent left the battlefield under your control",
            "Happened(when: Moves(what: [ControlledBy(You)], from: Battlefield))",
        ),
        (
            "you had a land enter the battlefield under your control",
            f"Happened(when: {ENTERED})",
        ),
    ],
)
def test_what_is_asked(asks: str, ron: str) -> None:
    made = abilities(card(f"{END}if {asks} this turn, draw a card."))
    step = "Step(step: End, whose: You)"
    assert made == written(f"Triggered(when: {step}, only_if: {ron}, {DRAW})")


def test_what_it_happened_to() -> None:
    text = "Destroy target creature that was dealt damage this turn."
    what = "[Type(Creature), Happened(when: Damage(source: []), to: Other)]"
    spell = f"Spell(targets: [(what: {what})], effects: [Destroy(Target(0))])"
    assert abilities(card(text, "Instant")) == written(spell)


def test_something_else_instead() -> None:
    text = "You gain 4 life.\nMorbid — If a creature died this turn, you gain 8 life instead."
    life = "GainLife(who: You, amount: N({}))"
    then = f"then: [{life.format(8)}], or_else: [{life.format(4)}]"
    spell = f"Spell(effects: [If(cond: Happened(when: {DIED}), {then})])"
    assert abilities(card(text, "Instant")) == written(spell)


def test_one_opponent_alone_has_to_have_lost_that_much() -> None:
    ron = PARSER.card(card(f"{END}if an opponent lost 3 or more life this turn, draw a card."))
    assert 'only_if: Compare(Most(of: Opponents, each: LifeLost(Slot("it"))), Ge, N(3))' in ron


@pytest.mark.parametrize(
    "text",
    [
        # This creature isn't the spell it was, so that would count as another one.
        "When this creature enters, if you've cast another spell this turn, draw a card.",
        # Not the same thing with another number.
        "Draw a card. If a creature died this turn, you gain 8 life instead.",
    ],
)
def test_refusing_what_is_unclear(text: str) -> None:
    with pytest.raises(Refused):
        PARSER.card(card(text))


# ---- The cards of the library in play. What is expected was written from their texts. ----

BASICS = ("Plains", "Island", "Swamp", "Mountain", "Forest")
LANDS = [name for name in BASICS for _ in range(5)]
LIBRARY = dict.fromkeys(BASICS, 12)


class Table:
    """The first player's main phase, with enough mana for anything."""

    def __init__(
        self,
        hand: Sequence[str],
        mine: Sequence[str] = (),
        theirs: Sequence[str] = (),
        **zones: Any,
    ) -> None:
        me = Side([*LANDS, *mine], hand=hand, library=LIBRARY, **zones)
        them = Side([*LANDS, *theirs], library=LIBRARY)
        position = Position([me, them], step="PrecombatMain", turn=5)
        self.game = Game(position, auto_forced=False, check_invariants=True)

    def named(self, name: str, player: int | None = None) -> list[Any]:
        """The permanents of this name."""
        found = [c for c in self.game.observe(0).battlefield if c.name == name]
        return [c for c in found if player in (None, c.controller)]

    def size(self, name: str) -> tuple[int, int]:
        [card] = self.named(name)
        return card.power, card.toughness

    def life(self) -> tuple[int, int]:
        mine, theirs = self.game.observe(0).players
        return mine.life, theirs.life

    def hand(self) -> int:
        return len(self.game.observe(0).players[0].hand)

    def mana_spent(self) -> int:
        return sum(c.tapped for c in self.game.observe(0).battlefield if c.name in BASICS)

    def options(self, kind: type, name: str) -> list[int]:
        d, view = self.game.decision, self.game.observe(0)
        assert d and isinstance(d.kind, T.ChooseOne) and d.reason == "Priority", d
        mine = view.players[0]
        ids = {c.id for c in (*view.battlefield, *mine.hand, *mine.graveyard) if c.name == name}
        return [
            i
            for i, o in enumerate(d.kind.options)
            if isinstance(o, kind) and getattr(o, "source", getattr(o, "card", None)) in ids
        ]

    def answer(self, picks: list[Any], attack: Sequence[str], kicked: bool) -> None:
        d = self.game.decision
        assert d
        k = d.kind
        if d.reason in ("ManaAbilities", "SpendMana"):
            options = json.loads(d._json)["kind"]["Choose"]["options"]
            advice = self.game._game.payment_advice()
            self.game.submit(T.Choose(options.index(json.loads(advice)) if advice else 0))
        elif d.reason == "Attackers":
            ids = [c.id for name in attack for c in self.named(name, 0)]
            self.game.submit(T.Attack({i: T.Player(1) for i in ids}))
        elif d.reason == "Blockers":
            self.game.submit(T.Block({}))
        elif isinstance(k, T.SelectObjects) and picks:
            pick = picks.pop(0)
            names: dict[Any, str] = {c.id: c.name for c in self.game.observe(0).battlefield}
            found = [c for c in k.candidates if pick in (c, names.get(c))]
            assert found, f"{pick} can't be chosen"
            self.game.submit(T.Select((found[0],)))
        elif isinstance(k, T.ChooseOne) and any(
            isinstance(o, T.PayOptionalCost) for o in k.options
        ):
            wanted = T.PayOptionalCost if kicked else T.DoneChoosing
            ways = [i for i, o in enumerate(k.options) if isinstance(o, wanted)]
            self.game.submit(T.Choose(ways[0]))
        else:
            self.game.submit(self.game.suggest())

    def do(self, kind: type, name: str, *picks: Any, kicked: bool = False) -> None:
        """Do this, and let everything on the stack happen."""
        self.game.submit(T.Choose(self.options(kind, name)[0]))
        self.wait(picks, (), kicked, lambda view: not view.stack)

    def to(self, step: str, *picks: Any, attack: Sequence[str] = ()) -> None:
        self.wait(picks, attack, False, lambda view: view.step == step and not view.stack)

    def wait(self, picks: Sequence[Any], attack: Sequence[str], kicked: bool, done: Any) -> None:
        left = list(picks)
        for _ in range(600):
            d = self.game.decision
            assert d, "the game is over"
            if d.reason != "Priority":
                self.answer(left, attack, kicked)
            elif done(self.game.observe(0)):
                assert not left, f"never chosen: {left}"
                return
            else:
                self.game.submit(T.Choose(0))  # Pass.
        raise AssertionError("it never comes to that")


THEM = T.Player(1)


@pytest.mark.parametrize("died", [False, True])
def test_more_if_a_creature_died(died: bool) -> None:
    t = Table(["Life Goes On", "Doom Blade"], theirs=["Runeclaw Bear"])
    if died:
        t.do(T.Cast, "Doom Blade", "Runeclaw Bear")
    t.do(T.Cast, "Life Goes On")
    assert t.life() == (28 if died else 24, 20)


@pytest.mark.parametrize("died", [False, True])
def test_cheaper_if_a_creature_died(died: bool) -> None:
    # Bone Picker costs {3}{B}, and {3} less if a creature died.
    t = Table(["Bone Picker", "Doom Blade"], theirs=["Runeclaw Bear"])
    if died:
        t.do(T.Cast, "Doom Blade", "Runeclaw Bear")
    before = t.mana_spent()
    t.do(T.Cast, "Bone Picker")
    assert t.mana_spent() - before == (1 if died else 4)


def test_only_what_was_dealt_damage() -> None:
    t = Table(["Fatal Blow", "Lightning Bolt"], theirs=["Colossal Dreadmaw", "Runeclaw Bear"])
    assert not t.options(T.Cast, "Fatal Blow")
    t.do(T.Cast, "Lightning Bolt", "Colossal Dreadmaw")
    t.do(T.Cast, "Fatal Blow")  # There is only one target.
    assert (t.named("Colossal Dreadmaw"), len(t.named("Runeclaw Bear"))) == ([], 1)


@pytest.mark.parametrize(("spells", "angels"), [(1, 0), (2, 1)])
def test_life_gained_is_added_up(spells: int, angels: int) -> None:
    # Angelic Accord asks for 4 life, and Revitalize gives 3.
    t = Table(["Revitalize"] * spells, ["Angelic Accord"])
    for _ in range(spells):
        t.do(T.Cast, "Revitalize")
    t.to("End")
    assert len(t.named("Angel Token")) == angels
    # On the opponent's turn, that was last turn.
    t.to("Upkeep")
    t.to("End")
    assert len(t.named("Angel Token")) == angels


@pytest.mark.parametrize("left", [False, True])
def test_a_permanent_left(left: bool) -> None:
    t = Table(["Airdrop Aeronauts", "Disenchant"], ["Mind Stone"], ["Sol Ring"])
    # The opponent's doesn't count.
    t.do(T.Cast, "Disenchant", "Mind Stone" if left else "Sol Ring")
    t.do(T.Cast, "Airdrop Aeronauts")
    assert t.life() == (25 if left else 20, 20)


def test_two_nonland_permanents_entered() -> None:
    t = Table(["Forest", "Runeclaw Bear", "Mind Stone"], ["Grand Ball Guest"])
    t.do(T.PlayLand, "Forest")
    t.do(T.Cast, "Runeclaw Bear")
    assert t.size("Grand Ball Guest") == (2, 2)
    t.do(T.Cast, "Mind Stone")
    assert t.size("Grand Ball Guest") == (3, 3)
    t.to("Upkeep")
    assert t.size("Grand Ball Guest") == (2, 2)


def test_a_land_entered() -> None:
    t = Table(["Groundswell", "Groundswell", "Forest"], ["Runeclaw Bear"])
    t.do(T.Cast, "Groundswell", "Runeclaw Bear")
    assert t.size("Runeclaw Bear") == (4, 4)
    t.do(T.PlayLand, "Forest")
    t.do(T.Cast, "Groundswell", "Runeclaw Bear")
    assert t.size("Runeclaw Bear") == (8, 8)


@pytest.mark.parametrize("kicked", [False, True])
def test_kicked_instead(kicked: bool) -> None:
    t = Table(["Might of Murasa"], ["Runeclaw Bear"])
    t.do(T.Cast, "Might of Murasa", "Runeclaw Bear", kicked=kicked)
    assert t.size("Runeclaw Bear") == ((7, 7) if kicked else (5, 5))


def test_other_spells() -> None:
    """Not this one, and not the creature."""
    t = Table(["Lightning Bolt", "Runeclaw Bear", "Lock and Load"])
    t.do(T.Cast, "Lightning Bolt", THEM)
    t.do(T.Cast, "Runeclaw Bear")
    t.do(T.Cast, "Lock and Load")
    assert t.hand() == 2


def test_each_that_died() -> None:
    """All of them, whoever had them, and this one too."""
    zubera = "Floating-Dream Zubera"
    t = Table(["Day of Judgment"], [zubera, "Runeclaw Bear"], [zubera])
    t.do(T.Cast, "Day of Judgment")
    view = t.game.observe(0)
    assert [p.library_size for p in view.players] == [58, 58]


def test_a_dead_attacker_counts() -> None:
    # Witchstalker Frenzy costs {3}{R}, and {1} less for each creature that attacked.
    t = Table(["Doom Blade", "Witchstalker Frenzy"], ["Runeclaw Bear", "Centaur Courser"])
    t.to("PostcombatMain", attack=["Runeclaw Bear", "Centaur Courser"])
    t.do(T.Cast, "Doom Blade", "Runeclaw Bear")
    before = t.mana_spent()
    t.do(T.Cast, "Witchstalker Frenzy", "Centaur Courser")
    assert t.mana_spent() - before == 2


@pytest.mark.parametrize("cards", [0, 7])
def test_all_of_it_instead(cards: int) -> None:
    t = Table(["Rancid Earth"], graveyard=["Runeclaw Bear"] * cards)
    [theirs, *_] = t.named("Forest", 1)
    t.do(T.Cast, "Rancid Earth", theirs.id)
    assert len(t.named("Forest", 1)) == 4
    assert t.life() == ((19, 19) if cards else (20, 20))
