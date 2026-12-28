"""What was wrong in definitions that the parser made, read against their text (tenth part), and cards
that say what each of several players does, played by three.

What is expected here was written from the text and the rules, not from the definitions.
"""

from collections.abc import Callable, Sequence
from typing import Any

import pytest
from test_keywords_given import PARSER, card, new

from mtg_sim import Game, Position, Side
from mtg_sim import types as T

BASICS = ("Plains", "Island", "Swamp", "Mountain", "Forest")
ONE, TWO = T.Player(1), T.Player(2)


class Many:
    """A game of any number of players, each with their cards: `b` on the battlefield, `h` in the hand,
    `g` in the graveyard, and `l` on top of the library. Who is in `no` may do something and doesn't."""

    def __init__(self, *sides: dict[str, list[str]], active: int = 0, step: Any = "Main") -> None:
        lands = [n for n in BASICS for _ in range(4)]
        first: Any = "PrecombatMain" if step == "Main" else step
        all_ = [
            Side(
                [*lands, *s.get("b", [])],
                hand=s.get("h", []),
                graveyard=s.get("g", []),
                library={n: s.get("l", []).count(n) for n in dict.fromkeys(s.get("l", []))}
                | {"Wastes": 20},
            )
            for s in sides
        ]
        position = Position(all_, active=active, step=first, turn=9, ordered=True)
        self.game = Game(position, auto_forced=False, check_invariants=True)
        self.no: set[int] = set()
        self.picks: list[Any] = []
        self.attacks: dict[str, T.Player] = {}
        self.asked: list[T.SelectObjects] = []
        self.count = len(sides)

    def names(self) -> dict[int, str]:
        out: dict[int, str] = {}
        for p in range(self.count):
            seen = self.game.observe(p)
            theirs = [c for q in seen.players for c in (*q.hand, *q.graveyard, *q.library.values())]
            for c in (*seen.battlefield, *seen.stack, *seen.exile, *theirs):
                out.setdefault(c.id, c.name.removesuffix(" Token"))
        return out

    def answer(self) -> None:
        d = self.game.decision
        assert d
        k, names = d.kind, self.names()
        if d.reason == "Priority":
            self.game.submit(T.Choose(0))
        elif d.reason == "Attackers":
            ids = {n: i for i, n in names.items() if i in getattr(k, "options", ())}
            self.game.submit(T.Attack({ids[n]: whom for n, whom in self.attacks.items()}))
            self.attacks = {}
        elif isinstance(k, T.SelectObjects):
            self.asked.append(k)
            chosen: list[Any] = []
            while self.picks and len(chosen) < k.max:
                want = self.picks[0]
                found = [
                    c
                    for c in k.candidates
                    if c not in chosen
                    and (c == want or isinstance(c, int) and names.get(c) == want)
                ]
                if want is not None and not found:
                    break
                self.picks.pop(0)
                if want is None:
                    break
                chosen.append(found[0])
            chosen += [c for c in k.candidates if c not in chosen][: max(0, k.min - len(chosen))]
            self.game.submit(T.Select(tuple(chosen)))
        elif isinstance(k, T.AskYesNo):
            self.game.submit(T.YesNo(d.player not in self.no))
        else:
            self.game.submit(self.game.suggest())

    def settle(self, *picks: Any) -> None:
        """`None` among what is chosen: no more of these."""
        self.picks += picks
        while (d := self.game.decision) and (d.reason != "Priority" or self.game.observe(0).stack):
            self.answer()
        assert self.picks == []

    def do(self, kind: type, name: str, *picks: Any, by: int = 0) -> None:
        while (d := self.game.decision) and (d.reason != "Priority" or d.player != by):
            self.answer()
        assert d and isinstance(d.kind, T.ChooseOne)
        names = self.names()
        found = [
            i
            for i, o in enumerate(d.kind.options)
            if isinstance(o, kind)
            and names.get(getattr(o, "card", getattr(o, "source", None)) or -1) == name
        ]
        self.game.submit(T.Choose(found[0]))
        self.settle(*picks)

    def cast(self, name: str, *picks: Any, by: int = 0) -> None:
        self.do(T.Cast, name, *picks, by=by)

    def to(self, step: str, *picks: Any, active: int = 0) -> None:
        self.picks += picks
        begun = self.game.observe(0)
        while True:
            seen = self.game.observe(0)
            there = seen.step == step and seen.active == active and not seen.stack
            d = self.game.decision
            assert d
            if (
                there
                and d.reason == "Priority"
                and (seen.step, seen.turn) != (begun.step, begun.turn)
            ):
                break
            self.answer()
        assert self.picks == []

    def life(self) -> list[int]:
        return [p.life for p in self.game.observe(0).players]

    def bf(self, p: int) -> list[str]:
        """What they control, but for the lands."""
        seen = self.game.observe(p).battlefield
        mine = [c.name.removesuffix(" Token") for c in seen if c.controller == p]
        return sorted(n for n in mine if n not in BASICS)

    def hand(self, p: int) -> list[str]:
        return sorted(c.name for c in self.game.observe(p).players[p].hand)

    def gy(self, p: int) -> list[str]:
        return sorted(c.name for c in self.game.observe(p).players[p].graveyard)

    def exile(self, p: int) -> list[str]:
        return sorted(c.name for c in self.game.observe(p).exile if c.owner == p)


def each(what: Callable[[int], Any], players: Sequence[int] = (0, 1, 2)) -> list[Any]:
    return [what(p) for p in players]


# ---- What was wrong ----


def test_fewer_are_found_in_a_graveyard() -> None:
    """ "Any number of", said of a zone that everybody can see, too. [CR 701.23b]"""
    text = (
        "Choose a nonland card name. Search target player's graveyard, hand, and library for any number "
        "of cards with that name and exile them. Then that player shuffles."
    )
    for number in ("any number of", "up to four"):
        assert "up_to: true" in PARSER.card(card(text.replace("any number of", number), "Sorcery"))
    # All of them are as many as there are.
    text = (
        "Counter target spell. Search its controller's graveyard, hand, and library for all cards with "
        "the same name as that spell and exile them. Then that player shuffles."
    )
    assert "up_to: true" not in PARSER.card(card(text, "Instant"))
    end = new(
        "Test Extraction",
        "Choose target card in a graveyard other than a basic land card. Search its owner's graveyard, "
        "hand, and library for any number of cards with the same name as that card and exile them. Then "
        "that player shuffles.",
        "Instant",
    )
    t = Many({"h": [end]}, {"g": ["Shock", "Shock"]})
    t.cast(end, "Shock", None)
    assert t.gy(1) == ["Shock", "Shock"]


def test_the_same_player_or_planeswalker() -> None:
    """[CR 508.1b]"""
    text = (
        "Whenever this creature attacks, another target creature attacking the same player or planeswalker "
        "gains flying until end of turn."
    )
    # And so not one that attacks the same battle.
    assert "OneOf([Player, Type(Planeswalker)])" in PARSER.card(card(text))
    ship = new("Test Ship", text)
    t = Many({"b": [ship, "Runeclaw Bear", "Hill Giant"]}, {}, {})
    t.attacks = {ship: ONE, "Runeclaw Bear": TWO, "Hill Giant": ONE}
    t.to("DeclareBlockers")
    names = t.names()
    assert [[names[c] for c in k.candidates if isinstance(c, int)] for k in t.asked] == [
        ["Hill Giant"]
    ]


def test_only_the_return_is_for_later() -> None:
    blessing = new(
        "Test Blessing",
        "You gain 5 life.\nWhen a spell or ability an opponent controls causes you to discard this card, you gain 2 life, "
        "and you return this card from your graveyard to your hand at the beginning of the next end step.",
        "Instant",
    )
    t = Many({"h": [blessing, "Opt"]}, {"h": ["Mind Rot"]}, active=1)
    t.cast("Mind Rot", T.Player(0), by=1)
    assert (t.life(), t.gy(0)) == ([22, 20], ["Opt", blessing])
    t.to("End", active=1)
    assert (t.life(), t.hand(0)) == ([22, 20], [blessing])


def test_they_sacrifice_to_prevent_it_at_once() -> None:
    """The first player's Deathgreeter sees the other's creature die with it. [CR 101.4]"""
    mauler = new(
        "Test Mauler",
        "At the beginning of your end step, each player loses 4 life unless they sacrifice a nontoken "
        "creature of their choice.",
        "Enchantment",
    )
    t = Many({"b": [mauler]}, {"b": ["Deathgreeter"]}, {"b": ["Hill Giant"]})
    t.to("End")
    assert (t.life(), t.gy(2)) == ([16, 21, 20], ["Hill Giant"])


@pytest.mark.parametrize(
    "text",
    [
        "At the beginning of each end step, each player sacrifices a permanent of their choice unless "
        "they discard a card.",
        "When this enchantment enters, each opponent discards two cards unless they discard a nonland card.",
        "When this enchantment enters, any number of target players each discard a card.",
    ],
)
def test_nobody_discards_before_another(text: str) -> None:
    """[CR 101.4]"""
    ron = PARSER.card(card(text, "Enchantment"))
    assert "Discard(who: Slot(" not in ron
    assert "cost: [Discard(" not in ron


def test_what_was_milled_is_played_from_exile() -> None:
    """[CR 701.17c]"""
    ark = new("Test Ark", "{T}: Mill a card. You may play that card this turn.", "Artifact")
    for resting in ([], ["Rest in Peace"]):
        t = Many({"b": [ark, *resting], "l": ["Shock"]}, {}, {})
        t.do(T.Activate, ark)
        t.cast("Shock", ONE)
        assert t.life() == [20, 18, 20]


def test_one_of_the_cards_that_all_have_milled() -> None:
    thief = new(
        "Test Thief",
        "Whenever this creature attacks, each player mills a card. If a land card was milled this way, "
        "create a Treasure token. Until end of turn, you may cast a spell from among those cards.",
    )
    t = Many({"b": [thief], "l": ["Opt"]}, {"l": ["Shock"]}, {"l": ["Forest"]})
    t.attacks = {thief: ONE}
    t.to("PostcombatMain")
    assert t.bf(0) == [thief, "Treasure"]
    t.cast("Shock", TWO)
    assert t.life() == [20, 18, 18]
    d = t.game.decision
    assert d and isinstance(d.kind, T.ChooseOne)
    assert not [o for o in d.kind.options if isinstance(o, T.Cast)]


@pytest.mark.parametrize("void", [False, True])
def test_the_plague_comes_back_only_from_the_graveyard(void: bool) -> None:
    plague = new(
        "Test Plague",
        "Enchant creature\nWhen enchanted creature leaves the battlefield, that creature's controller "
        "returns this Aura from its owner's graveyard to the battlefield.",
        "Enchantment — Aura",
    )
    t = Many(
        {"h": [plague, "Unsummon"], "b": ["Rest in Peace"] if void else []},
        {"b": ["Runeclaw Bear"]},
        {"b": ["Hill Giant"]},
    )
    t.cast(plague, "Runeclaw Bear")
    t.cast("Unsummon", "Runeclaw Bear")
    assert t.bf(1) == ([] if void else [plague])


def test_they_all_choose_before_you_draw() -> None:
    """As its ruling says. Who has no target can't choose."""
    gambit = new(
        "Test Gambit",
        "For each opponent, choose up to one target creature that player controls, then return that "
        "creature to its owner's hand unless its controller has you draw a card.",
        "Instant",
    )
    t = Many({"h": [gambit]}, {"b": ["Runeclaw Bear"]}, {"b": ["Hill Giant"]}, {"b": ["Memnite"]})
    t.no = {1}
    t.cast(gambit, "Runeclaw Bear", "Hill Giant", None)
    assert t.hand(0) == ["Wastes"]
    assert (t.hand(1), t.bf(2), t.bf(3)) == (["Runeclaw Bear"], ["Hill Giant"], ["Memnite"])


def test_you_may_for_each_graveyard() -> None:
    narfi = new(
        "Test Betrayal",
        "Each player mills four cards. Then you may exile a creature or planeswalker card from each "
        "graveyard.",
        "Sorcery",
    )
    t = Many({"h": [narfi], "g": ["Memnite"]}, {"g": ["Hill Giant"]}, {"g": ["Craw Wurm"]})
    t.cast(narfi, None, "Hill Giant", None)
    assert each(t.exile) == [[], ["Hill Giant"], []]


def test_all_lands_that_they_found_enter_at_once() -> None:
    winds = PARSER.card(
        card(
            "Exile all creatures you don't control. For each creature exiled this way, its controller "
            "searches their library for a basic land card. Those players put those cards onto the "
            "battlefield tapped, then shuffle.",
            "Sorcery",
        )
    )
    # One search for all of them, and one move with all that they found. [CR 101.4, 608.2]
    assert winds.count("Search(") == 1
    assert winds.count("to: Battlefield") == 1
    assert (
        'Move(what: Slot("found"), to: Battlefield, under: Owner, tapped: true, put_by: Owner(Slot("it")))'
        in winds
    )


def test_basic_land_types_are_those_of_lands() -> None:
    """Not of the player, who has none. [CR 305.6]"""
    mask = new(
        "Test Mask",
        "At the beginning of each player's upkeep, if there are four or more basic land types among lands "
        "that player controls, this artifact deals 3 damage to that player.",
        "Artifact",
    )
    pilot = new(
        "Test Pilot",
        "Whenever this creature deals combat damage to a player, if there are five basic land types among "
        "lands you control, draw a card.",
    )
    t = Many({"b": [mask, pilot]}, {}, {})
    t.attacks = {pilot: TWO}
    t.to("PostcombatMain")
    assert t.hand(0) == ["Wastes"]
    t.to("Draw", active=1)
    assert t.life() == [20, 17, 18]


# ---- Played by three ----


def test_the_great_aurora() -> None:
    """Tokens are counted, although they aren't in the library then."""
    t = Many({"h": ["The Great Aurora", "Raise the Alarm", "Opt"]}, {"b": ["Memnite"]}, {})
    t.cast("Raise the Alarm")
    t.cast("The Great Aurora")
    assert each(lambda p: len(t.hand(p))) == [20 + 2 + 1, 21, 20]
    assert t.exile(0) == ["The Great Aurora"]


def test_step_between_worlds() -> None:
    side = {"h": ["Opt"], "g": ["Duress"]}
    t = Many({"h": ["Step Between Worlds"]}, side, side)
    t.no = {2}
    t.cast("Step Between Worlds")
    assert each(lambda p: len(t.hand(p))) == [7, 7, 1]
    assert each(t.gy) == [[], [], ["Duress"]]


def test_the_horus_heresy() -> None:
    t = Many(
        {"h": ["The Horus Heresy"], "b": ["Memnite"]},
        {"b": ["Runeclaw Bear", "Isamaru, Hound of Konda"]},
        {"b": ["Hill Giant", "Craw Wurm"]},
    )
    t.cast("The Horus Heresy", "Runeclaw Bear", "Craw Wurm")
    assert t.bf(0) == ["Craw Wurm", "Memnite", "Runeclaw Bear", "The Horus Heresy"]
    t.to("PrecombatMain")
    assert len(t.hand(0)) == 1 + 2
    t.to("PrecombatMain", "Memnite", "Isamaru, Hound of Konda", "Hill Giant")
    assert each(t.bf) == [[], ["Runeclaw Bear"], ["Craw Wurm"]]


def test_deadly_tempest() -> None:
    t = Many(
        {"h": ["Deadly Tempest"], "b": ["Memnite", "Runeclaw Bear"]},
        {"b": ["Hill Giant", "Darksteel Myr"]},
        {},
    )
    t.cast("Deadly Tempest")
    assert t.life() == [18, 19, 20]


def test_those_who_cannot_discard() -> None:
    t = Many({"h": ["Cruel Grimnarch", "Skullslither Worm"]}, {"h": ["Opt"]}, {})
    t.cast("Cruel Grimnarch")
    assert t.life() == [24, 20, 20]
    t.cast("Skullslither Worm")
    (worm,) = [c for c in t.game.observe(0).battlefield if c.name == "Skullslither Worm"]
    assert worm.counters == {"+1/+1": 4}


def test_prowling_pangolin() -> None:
    """Who has one creature can't sacrifice two."""
    t = Many({"h": ["Prowling Pangolin"]}, {"b": ["Memnite"]}, {"b": ["Hill Giant", "Craw Wurm"]})
    t.no = {0}
    t.cast("Prowling Pangolin")
    assert each(t.bf) == [[], ["Memnite"], []]


def test_desecration_demon_gets_one_counter() -> None:
    t = Many({"b": ["Desecration Demon"]}, {"b": ["Memnite"]}, {"b": ["Hill Giant"]})
    t.to("BeginCombat")
    (demon,) = [c for c in t.game.observe(0).battlefield if c.name == "Desecration Demon"]
    assert (demon.counters, demon.tapped) == ({"+1/+1": 1}, True)
    assert (t.bf(1), t.bf(2)) == ([], [])


def test_orzhov_advokist() -> None:
    """Only who takes the counters can't attack you."""
    for who, there in ((1, 0), (2, 1)):
        t = Many(
            {"b": ["Orzhov Advokist"]},
            {"b": ["Memnite"]},
            {"b": ["Memnite"]},
            active=2,
            step="PostcombatMain",
        )
        t.no = {2}
        t.to("Draw")
        t.to("BeginCombat", active=who)
        d = t.game.decision
        while d and d.reason != "Attackers":
            t.answer()
            d = t.game.decision
        assert d and isinstance(d.kind, T.DeclareAttackers)
        (whom,) = d.kind.options.values()
        assert (T.Player(0) in whom) == bool(there)


def test_azor_the_lawbringer() -> None:
    """During their own next turns, and not during each other's."""
    t = Many({"h": ["Azor, the Lawbringer"]}, {"h": ["Shock"]}, {"h": ["Shock"]})
    t.cast("Azor, the Lawbringer")
    t.to("PrecombatMain", active=1)
    with pytest.raises(IndexError):
        t.cast("Shock", T.Player(0), by=1)
    t.to("PrecombatMain", active=2)
    t.cast("Shock", T.Player(0), by=1)
    assert t.life() == [18, 20, 20]


def test_grave_consequences() -> None:
    t = Many({"h": ["Grave Consequences"], "g": ["Opt"]}, {"g": ["Opt", "Shock"]}, {"g": ["Opt"]})
    t.no = {2}
    t.cast("Grave Consequences", "Opt", None)
    # The first exiled theirs, and the spell itself is still on the stack.
    assert t.life() == [20, 18, 19]


def test_mog() -> None:
    t = Many({"b": ["Mog, Moogle Warrior"], "h": ["Memnite"]}, {"h": ["Opt"]}, {"h": ["Shock"]})
    t.no = {2}
    t.to("End")
    assert each(t.hand) == [["Wastes"], ["Wastes"], ["Shock"]]
    moogles = [c for c in t.game.observe(0).battlefield if c.controller == 0 and c.counters]
    assert sorted(c.name for c in moogles) == ["Mog, Moogle Warrior", "Moogle Token"]


def test_distant_memories() -> None:
    for no, mine in (({1}, ["Black Lotus"]), ({1, 2}, ["Wastes"] * 3)):
        t = Many({"h": ["Distant Memories"], "l": ["Black Lotus"]}, {}, {})
        t.no = no
        t.cast("Distant Memories", "Black Lotus")
        assert t.hand(0) == mine
