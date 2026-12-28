"""Lines of single cards, in play.

What is expected here was written from the text and the rules, not from the definitions.
"""

from __future__ import annotations

import json
from typing import Any

import pytest
from test_keywords_given import PARSER, new
from test_library import OPPONENT, Table
from test_rules_instructions_in_play import (
    ANGEL,
    BEARS,
    ELVES,
    GIANT,
    INSTANT,
    SHOCK,
    SOL,
    SORCERY,
    Tail,
)

from mtg_cards.rules.lines import CLAUSES, LINES
from mtg_sim import types as T

PARSER.subtypes |= {"Cave", "Dinosaur", "Equipment", "Fungus", "Mite", "Myr", "Phyrexian", "Shark"}
PARSER.subtypes |= {"Treasure", "Vampire"}


HIDDEN = "the only one"


class Lines(Tail):
    """A table where a number says how many counters to move, and which cost is paid can be chosen."""

    way: Any = None

    def answer(self, picks: list[Any], yes: bool, kicked: bool) -> None:
        d = self.game.decision
        assert d
        if isinstance(d.kind, T.ChooseOne):
            options = d.kind.options
            if isinstance(options[0], T.CounterOn) and picks and isinstance(picks[0], int):
                picks[0] -= 1
                if picks[0] < 0:
                    picks.pop(0)
                    self.game.submit(T.Choose(options.index(T.DoneChoosing())))
                else:
                    self.game.submit(T.Choose(0))
                return
            for i, o in enumerate(options):
                if self.way and isinstance(o, self.way):
                    self.game.submit(T.Choose(i))
                    return
        if d.reason == "CastNow" and picks and picks[0] == HIDDEN:
            assert isinstance(d.kind, T.SelectObjects)
            picks[0] = d.kind.candidates[0]  # It has no name while it is face down.
        super().answer(picks, yes, kicked)

    def abilities(self, name: str) -> list[Any]:
        seen = json.loads(self.game._game.observe(0))["battlefield"]
        [found] = [o["chars"]["abilities"] for o in seen if o["chars"]["name"] == name]
        return list(found)

    def mana(self) -> int:
        return len(self.game.observe(0).players[0].mana)


def line(start: str) -> str:
    """The only line, or part of an effect, that begins like this."""
    found = [k for k in LINES if k.startswith(start)]
    found += [k[0].upper() + k[1:] + "." for k in CLAUSES if k.startswith(start)]
    [text] = dict.fromkeys(found)
    return text


def one(
    name: str, start: str, types: str = "Creature — Bear", before: str = "", **more: str
) -> str:
    return new(f"Test {name}", before + line(start), types, **more)


def tokens(t: Table, player: int = 0) -> list[Any]:
    return [c for c in t.cards(player=player) if c.token]


# ---- What enters, dies, and leaves ----


def test_konrad() -> None:
    konrad = one("Konrad", "Whenever another creature dies, or a creature card is put")
    mill = new("Test Two Milled", "Target player mills two cards.", SORCERY)
    raise_ = new(
        "Test Raised", "Return target creature card from your graveyard to your hand.", SORCERY
    )
    t = Lines([konrad, BEARS], hand=[SHOCK, mill, raise_], library={GIANT: 30})
    t.cast(SHOCK, BEARS)
    assert t.life()[1] == 19
    t.cast(mill, T.Player(0))
    assert t.life()[1] == 17
    t.cast(raise_, BEARS)
    assert t.life()[1] == 16


@pytest.mark.parametrize("gives", [True, False])
def test_braids(gives: bool) -> None:
    braids = one("Braids", "At the beginning of your end step, you may sacrifice an artifact")
    t = Lines([braids, SOL], theirs=[BEARS, "Mind Stone"])
    t.to("End", SOL, *(["Mind Stone"] if gives else []))
    # They can't give the bears for an artifact.
    assert t.names(player=1) == ([BEARS] if gives else [BEARS, "Mind Stone"])
    assert (t.life()[1], t.drawn()) == ((20, 0) if gives else (18, 1))


def test_spelunking() -> None:
    text = "When ~ enters, draw a card, then you may put a land card"
    spelunking = one("Spelunking", text, "Enchantment")
    cave = new("Test Cave", "{T}: Add {C}.", "Land — Cave")
    for land, life in ((cave, 24), ("Forest", 20)):
        t = Lines(hand=[spelunking, land])
        t.cast(spelunking, land)
        assert t.life()[0] == life


# [CR 603.4]
def test_kodama() -> None:
    kodama = one("Kodama", "Whenever another permanent you control enters, if it wasn't put")
    t = Lines([kodama], hand=[BEARS, ELVES, ELVES, GIANT])
    t.cast(BEARS, ELVES)
    # The elves don't bring others, and the giant costs too much.
    assert t.names() == sorted([kodama, BEARS, ELVES])
    t.cast(GIANT, ELVES)
    assert t.names() == sorted([kodama, BEARS, ELVES, ELVES, GIANT])


def test_claim_jumper() -> None:
    jumper = one("Jumper", "When ~ enters, if an opponent controls more lands than you, you may")
    t = Lines(hand=[jumper], theirs=["Forest"] * 3)
    t.cast(jumper, "Plains", "Plains")
    lands = [c for c in t.cards() if "Land" in c.types]
    assert len(lands) == 27 and sum(c.tapped for c in lands) >= 2
    t = Lines(hand=[jumper], theirs=["Forest"])
    t.cast(jumper, "Plains")
    assert len([c for c in t.cards() if "Land" in c.types]) == 26
    t = Lines(hand=[jumper])
    t.cast(jumper)
    assert len([c for c in t.cards() if "Land" in c.types]) == 25


# ---- Libraries ----


@pytest.mark.parametrize(("size", "wins"), [(2, True), (3, False)])
def test_oracle(size: int, wins: bool) -> None:
    oracle = one("Oracle", "When ~ enters, look at the top X cards", mana_cost="{U}{U}")
    t = Lines(hand=[oracle], library={"Forest": size})
    t.cast(oracle)
    assert (t.game.decision is None) == wins


def test_open_the_way() -> None:
    way = new(
        "Test Way",
        "\n".join((line("X can't be"), line("reveal cards from the top of your"))),
        SORCERY,
        mana_cost="{X}{G}{G}",
    )
    t = Lines(hand=[way], library={"Forest": 5, SHOCK: 9})
    lands = len(t.cards())
    t.game.submit(T.Choose(t.options(T.Cast, way)[0]))
    assert t.game.decision and isinstance(t.game.decision.kind, T.AskNumber)
    assert t.game.decision.kind.max == 2
    t.settle(2)
    assert len(t.cards()) == lands + 2


def test_pact() -> None:
    pact = one("Pact", "exile the top card of your library. You may put", INSTANT)
    t = Lines(hand=[pact], library={BEARS: 9})
    t.cast(pact, yes=False)
    # The second bears end it.
    assert t.names("exile") == [BEARS] * 2 and t.names("hand") == []
    t = Lines(hand=[pact], library={SHOCK: 1, BEARS: 1, GIANT: 1})
    t.cast(pact, yes=False)
    assert t.names("exile") == sorted([SHOCK, BEARS, GIANT])
    t = Lines(hand=[pact], library={BEARS: 9})
    t.cast(pact)
    assert t.names("hand") == [BEARS] and t.names("exile") == []


@pytest.mark.parametrize("bargains", [True, False])
def test_beseech(bargains: bool) -> None:
    beseech = one(
        "Beseech", "search your library for a card, exile it face down", SORCERY, "Bargain\n"
    )
    t = Lines([SOL], hand=[beseech], library={"Forest": 9, GIANT: 1})
    t.cast(beseech, GIANT, *([HIDDEN] if bargains else []), kicked=bargains)
    assert t.names("hand") == ([] if bargains else [GIANT])
    assert (GIANT in t.names()) == bargains


# ---- Spells ----


def test_loyalty() -> None:
    promise = one("Promise", "each player puts a vow counter", SORCERY)
    t = Lines([BEARS, ELVES], hand=[promise], theirs=[GIANT, ANGEL])
    t.cast(promise, BEARS, GIANT)
    assert t.names() == [BEARS] and t.names(player=1) == [GIANT]
    assert dict(t.the(GIANT).counters) == {"vow": 1}
    # The giant can't attack, so nobody is asked about it.
    turn = t.game.observe(0).turn
    while t.game.observe(0).turn < turn + 2:
        d = t.game.decision
        assert d
        if d.reason == "Attackers" and d.player == 1:
            assert isinstance(d.kind, T.DeclareAttackers) and not d.kind.pairs
        t.answer([], True, False) if d.reason != "Priority" else t.game.submit(T.Choose(0))


def test_agni_kai() -> None:
    kai = one("Kai", "target creature you control fights", INSTANT)
    t = Lines(["Colossal Dreadmaw"], hand=[kai], theirs=[BEARS])
    t.cast(kai, "Colossal Dreadmaw", BEARS)
    assert t.names(player=1) == []
    assert t.game.observe(0).players[0].mana == ("Red",) * 4


# ---- Abilities ----


def test_dauthi() -> None:
    walker = one(
        "Walker",
        "{T}, Sacrifice ~: Choose an exiled card",
        before=(
            "If a card would be put into an opponent's graveyard from anywhere, instead exile it with a "
            "void counter on it.\n"
        ),
    )
    t = Lines([walker], hand=[SHOCK], theirs=[BEARS])
    t.cast(SHOCK, BEARS)
    assert t.names("exile", 1) == [BEARS]
    t.activate(walker)
    d = t.game.decision
    assert d and isinstance(d.kind, T.ChooseOne)
    [exiled] = [c.id for c in t.cards("exile", 1)]
    [i] = [i for i, o in enumerate(d.kind.options) if getattr(o, "card", None) == exiled]
    before = sum(c.tapped for c in t.cards())
    t.game.submit(T.Choose(i))
    t.settle()
    assert t.names() == [BEARS] and sum(c.tapped for c in t.cards()) == before


def test_grounds() -> None:
    grounds = one("Grounds", "{1}, {T}: Move a counter from target permanent", "Land")
    grow = new("Test Grow", "Put two +1/+1 counters on target creature.", SORCERY)
    t = Lines([grounds, BEARS, ELVES], hand=[grow])
    t.cast(grow, BEARS)
    t.activate(grounds, BEARS, ELVES)
    assert (t.size(BEARS), t.size(ELVES)) == ((3, 3), (2, 2))


def test_conduit() -> None:
    conduit = one("Conduit", "{T}: Choose target nonland permanent card", "Artifact")
    t = Lines([conduit], hand=[ELVES], graveyard=[BEARS])
    t.activate(conduit, BEARS, BEARS)
    assert t.names() == sorted([conduit, BEARS]) and not t.options(T.Cast, ELVES)
    t = Lines([conduit], hand=[ELVES], graveyard=[BEARS])
    t.cast(ELVES)
    t.activate(conduit, BEARS)
    assert t.names("graveyard") == [BEARS]


def test_chainer() -> None:
    chainer = one("Chainer", "Discard a card: You may cast a creature spell")
    haste = one("Chainer Hastes", "Whenever a nontoken creature you control enters, if you didn't")
    t = Lines([chainer, haste], hand=[SHOCK, ELVES], graveyard=[BEARS, GIANT])
    t.activate(chainer, SHOCK)
    d = t.game.decision
    assert d and isinstance(d.kind, T.ChooseOne)
    t.cast(BEARS)
    assert "Haste" in t.keywords(BEARS)
    assert not t.options(T.Cast, GIANT)  # Only one.
    t.cast(ELVES)
    assert "Haste" not in t.keywords(ELVES)


def test_shark() -> None:
    shark = new(
        "Test Typhoon",
        "Cycling {X}{1}{U}\nWhen you cycle this card, create an X/X blue Shark creature token with flying.",
        "Enchantment",
    )
    t = Lines(hand=[shark])
    t.activate(shark, 3)
    [made] = tokens(t)
    assert (made.power, made.toughness, t.drawn()) == (3, 3, 1)


def test_soul_stone() -> None:
    stone = new(
        "Test Stone",
        "{B}: Harness ~.\n∞ — At the beginning of your upkeep, you gain 1 life.",
        "Artifact",
    )
    for harness in (True, False):
        t = Lines([stone])
        if harness:
            t.activate(stone)
        for _ in range(2):
            t.to("End")
            t.to("Upkeep")
        assert t.life()[0] == (21 if harness else 20)


def test_cauldron() -> None:
    cauldron = new(
        "Test Cauldron",
        "Creatures you control with +1/+1 counters on them have all activated abilities of all "
        "creature cards exiled with ~.\n" + line("{T}: Exile target card from a graveyard. When"),
        "Artifact",
    )
    t = Lines([cauldron, BEARS], graveyard=[ELVES])
    t.activate(cauldron, ELVES, BEARS)
    assert t.size(BEARS) == (3, 3) and t.options(T.Activate, BEARS)
    t = Lines([cauldron, BEARS], graveyard=[SHOCK])
    t.activate(cauldron, SHOCK)
    assert t.size(BEARS) == (2, 2)


# ---- Combat ----


def test_battlesphere() -> None:
    sphere = one("Sphere", "Whenever ~ attacks, you may tap X untapped Myr")
    t = Lines([sphere, "Darksteel Myr", "Darksteel Myr"])
    t.attack(sphere, picks=["Darksteel Myr", "Darksteel Myr"])
    assert t.life()[1] == 20 - 2 - 4


def test_celebrant() -> None:
    celebrant = one("Celebrant", "If ~ hasn't been exerted this turn")
    t = Lines([celebrant, BEARS])
    combats, before = 0, t.life()[1]
    while t.game.observe(0).step != "PostcombatMain":
        d = t.game.decision
        assert d
        if d.reason == "Attackers":
            combats += 1
            t.game.submit(
                T.Attack(
                    {
                        t.the(BEARS).id: OPPONENT,
                        **({t.the(celebrant).id: OPPONENT} if combats == 1 else {}),
                    }
                )
            )
        elif d.reason == "Priority":
            t.game.submit(T.Choose(0))
        else:
            t.answer([], True, True)
    assert combats == 2 and t.life()[1] == before - 6


def test_pairs() -> None:
    pairs = one("Pairs", "Whenever an opponent attacks you with two or more", "Enchantment")
    draw = new("Test Three Cards", "Target player draws three cards.", SORCERY)
    t = Lines([pairs], hand=[draw])
    t.cast(draw, OPPONENT)
    assert t.drawn() == 1


# ---- Colors, mana, and other choices ----


def test_storm() -> None:
    storm = one(
        "Thousand Storm",
        "Whenever you cast an instant or sorcery spell, copy it for",
        "Enchantment",
    )
    t = Lines([storm], hand=[SHOCK, SHOCK, SHOCK])
    for spells, life in ((1, 18), (2, 14), (3, 8)):
        t.cast(SHOCK, *[OPPONENT] * spells)
        assert t.life()[1] == life


def test_baral() -> None:
    baral = one("Baral", "Whenever a spell or ability you control counters")
    t = Lines([baral], hand=["Counterspell", SHOCK, GIANT])
    t.start(SHOCK, OPPONENT)
    t.cast("Counterspell", SHOCK, GIANT)
    assert t.life()[1] == 20 and t.drawn() == 1 and GIANT in t.names("graveyard")
