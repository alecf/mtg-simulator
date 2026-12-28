"""Single cards that speak of each player, an opponent or a direction, played by three.

What is expected here was written from the texts and the rules, not from the definitions.
"""

from typing import Any

import pytest

import mtg_sim
from mtg_cards import Parser
from mtg_playtest import script
from mtg_playtest.decks import Imported
from mtg_playtest.session import Session, variant
from mtg_sim import _native

WHO = ("me", "left", "right")
PARSER = Parser(
    [
        "Angel",
        "Beast",
        "Djinn",
        "Eldrazi",
        "Goat",
        "Human",
        "Ogre",
        "Plains",
        "Samurai",
        "Serpent",
        "Spirit",
        "Wall",
    ]
)
LANDS = [land for land in script.BASICS for _ in range(4)]


def new(
    name: str, text: str, types: str, power: str = "2", toughness: str = "2", mana_cost: str = ""
) -> str:
    """The engine gets this card, unless it is a real one that it knows."""
    if name in mtg_sim.card_names():
        return name
    c = {"name": name, "layout": "normal", "type_line": types, "mana_cost": mana_cost}
    c |= {"oracle_text": text}
    if "Creature" in types:
        c |= {"power": power, "toughness": toughness}
    _native.add_cards(f"[{PARSER.card(c)}]")
    return name


class Trio(script.Table):
    """A game of three: me, the player to my left, and the one to my right. [CR 103.1]"""

    def __init__(
        self,
        *boards: str,
        hand: str = "",
        active: int = 0,
        step: Any = "PrecombatMain",
        lands: str = "",
    ) -> None:
        self.asked, self.lines = [], []
        known: dict[str, mtg_sim.Permanent] = {}
        sides = [
            mtg_sim.Side(
                [*(script.listed(lands) if lands else LANDS), *script.permanents(b, known)],
                hand=script.listed(hand) if p == 0 else [],
                library=dict.fromkeys(["Wastes"], 30),
            )
            for p, b in enumerate(boards)
        ]
        position = mtg_sim.Position(sides, active=active, step=step, ordered=True)
        self.session = Session(
            Imported(), ("human",) * 3, seed=1, position=position, stop_always=True, ask_all=True
        )

    def fits(self, wanted: str, pick: Any, cards: dict[int, Any], me: int) -> bool:
        kind, v = variant(pick)
        about = variant(v) if kind in ("Take", "Skip", "Choose") else (kind, v)
        if wanted in WHO or about[0] == "Player":
            return about[0] == "Player" and wanted == WHO[about[1]]
        return super().fits(wanted, pick, cards, me)

    def note(self, d: Any, options: list[str]) -> None:
        self.asked.append(f"{WHO[d['decider']]} {d['reason']}")

    def turn_to(self, player: int) -> None:
        for _ in range(3):
            d = self.decision()
            if d["reason"] == "Priority" and d["decider"] != player:
                self.passes()

    def act(self, player: str, verb: str, name: str, *picks: str) -> None:
        """Do this, and answer all that is asked until the stack is empty."""
        p, left = WHO.index(player), list(picks)
        self.turn_to(p)
        self.submit({"Choose": self.options(p, verb, name)[0]})
        self.settle(left)
        assert not left, f"{self.asked}"

    def until(self, step: str, *picks: str) -> None:
        left = list(picks)
        while self.view()["step"] != step or self.view()["stack"]:
            self.passes() if self.decision()["reason"] == "Priority" else self.answer(left)
        assert not left, f"{self.asked}"

    def attackers(self, *picks: str) -> set[tuple[str, str]]:
        """Which creature may attack which player."""
        left = list(picks)
        while (d := self.decision())["reason"] != "Attackers":
            self.passes() if d["reason"] == "Priority" else self.answer(left)
        assert not left, f"{self.asked}"
        cards = self.cards(d["decider"])
        return {
            (script.name_of(cards[a]), WHO[b["Player"]])
            for a, b in d["kind"]["Attack"]["pairs"]
            if "Player" in b
        }

    def attack_with(self, *who: tuple[str, str], picks: tuple[str, ...] = ()) -> None:
        """Attack, with no blocks, up to the second main phase."""
        while (d := self.decision())["reason"] != "Attackers":
            self.passes() if d["reason"] == "Priority" else self.answer([])
        pairs = [[self.the(a)["id"], {"Player": WHO.index(b)}] for a, b in who]
        self.answer_exactly({"Attack": pairs}, "attack like that")
        self.until("PostcombatMain", *picks)

    def named(self, name: str) -> list[Any]:
        found = [o for p in range(3) for o in self.zone(p, "board")]
        return [o for o in found if script.same(script.name_of(o), name)]

    def board(self, player: str) -> list[str]:
        """All but the basic lands."""
        found = [script.name_of(o) for o in self.zone(WHO.index(player), "board")]
        return sorted(n for n in found if n not in script.BASICS)

    def lands(self) -> list[int]:
        return [sum(script.is_a(o, "land") for o in self.zone(p, "board")) for p in range(3)]

    def life(self) -> list[int]:
        return [p["life"] for p in self.view()["players"]]

    def size(self, name: str) -> str:
        c = self.the(name)["chars"]
        return f"{c['power']}/{c['toughness']}"


@pytest.fixture(scope="module")
def cards() -> None:
    new(
        "Three Rampart",
        "Flying, defender\nAs Three Rampart enters, choose left or right.\nEach player may attack only the nearest "
        "opponent in the chosen direction and planeswalkers controlled by that opponent.",
        "Creature — Wall",
        mana_cost="{U}",
    )
    new(
        "Three Barrier",
        "When this enchantment enters and at the beginning of your upkeep, choose left or right.\n"
        "Each player may attack only the nearest opponent in the last chosen direction and planeswalkers controlled "
        "by that opponent.",
        "Enchantment",
        mana_cost="{W}",
    )


@pytest.mark.usefixtures("cards")
@pytest.mark.parametrize("name", ["Three Rampart", "Three Barrier"])
@pytest.mark.parametrize("way", ["left", "right"])
def test_only_in_one_direction(name: str, way: str) -> None:
    """[CR 508.1c]"""
    t = Trio("Hill Giant", "Hill Giant", "Hill Giant", hand=name)
    n = 1 if way == "left" else 2
    t.act("me", "cast", name, f"mode {n}")
    assert t.attackers() == {("Hill Giant", way)}


@pytest.mark.usefixtures("cards")
def test_the_last_chosen_direction() -> None:
    t = Trio("Hill Giant", "", "", hand="Three Barrier", active=0)
    t.act("me", "cast", "Three Barrier", "mode 1")
    t.until("End")
    turn = t.view()["turn"]
    while t.view()["turn"] < turn + 3:
        t.passes() if t.decision()["reason"] == "Priority" else t.answer([])
    # My upkeep, three turns later.
    assert t.attackers("mode 2") == {("Hill Giant", "right")}


def test_a_copy_of_one_of_them() -> None:
    name = new(
        "Three Anomaly",
        "Devoid\nWhen you cast this spell, for each opponent, choose a creature that player controls. Create a token "
        "that's a copy of one of those creatures, except its power is equal to the total power of those creatures, its "
        "toughness is equal to the total toughness of those creatures, and it's a colorless Eldrazi creature.",
        "Creature — Eldrazi Serpent",
        mana_cost="{U}",
    )
    t = Trio("Memnite", "Hill Giant; Grizzly Bears", "Serra Angel; Craw Wurm", hand=name)
    t.act("me", "cast", name, "Hill Giant", "Serra Angel", "Serra Angel")
    [token] = [o for o in t.zone(0, "board") if o["token"]]
    c = token["chars"]
    assert (c["name"], c["power"], c["toughness"]) == ("Serra Angel", 7, 7)
    assert (c["colors"], c["subtypes"]) == ([], ["Eldrazi"])


def test_a_permanent_to_the_left() -> None:
    """Each player gains control of what the player to their right controlled."""
    name = new(
        "Three Gale",
        "Flying\nWhenever three or more creatures you control with flying attack, each player gains control of a "
        "nonland permanent of your choice controlled by the player to their right.",
        "Creature — Djinn",
        "4",
        "4",
    )
    t = Trio(f"{name}; Air Elemental; Serra Angel; Sol Ring", "Hill Giant", "Craw Wurm")
    attack = ((name, "left"), ("Air Elemental", "left"), ("Serra Angel", "right"))
    t.attack_with(*attack, picks=("Craw Wurm", "Sol Ring", "Hill Giant"))
    assert t.board("me") == sorted([name, "Air Elemental", "Serra Angel", "Craw Wurm"])
    assert (t.board("left"), t.board("right")) == (["Sol Ring"], ["Hill Giant"])


def test_an_opponent_chooses_a_creature() -> None:
    """You choose which opponent does. [CR 601.2c, 602.2b]"""
    name = new(
        "Three Arena",
        "{3}, {T}: Tap target creature you control and target creature of an opponent's choice they control. Those "
        "creatures fight each other.",
        "Land",
    )
    t = Trio(f"{name}; Craw Wurm", "Hill Giant", "Serra Angel; Grizzly Bears")
    t.act("me", "activate", name, "right", "Craw Wurm", "Grizzly Bears")
    assert (t.board("left"), t.board("right")) == (["Hill Giant"], ["Serra Angel"])
    assert "right Targets" in t.asked


def test_any_creature_of_an_opponents_choice() -> None:
    name = new(
        "Three Beauty",
        "{T}: Destroy target creature of your choice, then destroy target creature of an opponent's choice. Activate "
        "only during your turn, before attackers are declared.",
        "Creature — Human",
        "1",
        "1",
    )
    t = Trio(f"{name}; Craw Wurm", "Hill Giant", "Serra Angel")
    t.act("me", "activate", name, "left", "Serra Angel", "Craw Wurm")
    assert (t.board("me"), t.board("left"), t.board("right")) == ([name], ["Hill Giant"], [])


def test_the_defending_player_chooses() -> None:
    name = new(
        "Three Thorn",
        "Whenever this creature attacks, put a +1/+1 counter on target creature of defending player's choice.",
        "Creature — Beast",
        "4",
        "4",
    )
    t = Trio(name, "Hill Giant", "Serra Angel")
    t.attack_with((name, "right"), picks=("Serra Angel",))
    assert "right Targets" in t.asked
    assert (t.size("Serra Angel"), t.life()) == ("5/5", [20, 20, 16])


def test_the_damage_goes_to_a_creature() -> None:
    name = new(
        "Three Pentacle",
        "{3}, {T}: The next time a source of your choice would deal damage to you this turn, that damage is dealt to "
        "target creature of an opponent's choice instead.",
        "Artifact",
    )
    t = Trio(f"{name}; Prodigal Sorcerer; Memnite", "Hill Giant", "Serra Angel")
    t.act("me", "activate", name, "right", "Memnite", "Prodigal Sorcerer")
    t.act("me", "activate", "Prodigal Sorcerer", "me")
    assert (t.life(), t.board("me")) == ([20] * 3, sorted([name, "Prodigal Sorcerer"]))


def test_who_tapped_a_land() -> None:
    """Not the player who didn't, and 2 damage only for a Plains."""
    name = new(
        "Three Waste",
        "At the beginning of each end step, each player who tapped a land for mana this turn sacrifices a land of "
        "their choice. This enchantment deals 2 damage to each player who sacrificed a Plains this way.",
        "Enchantment",
        mana_cost="{W}",
    )
    t = Trio("", "", "", hand=name, lands="2 Plains")
    t.act("me", "cast", name)
    t.until("End")
    while t.view()["step"] == "End":
        t.passes() if t.decision()["reason"] == "Priority" else t.answer([])
    assert (t.lands(), t.life()) == ([1, 2, 2], [18, 20, 20])


def test_three_lands_each() -> None:
    name = new(
        "Three Bombers",
        "When this creature enters, each player sacrifices all lands they control except for three.",
        "Creature — Human",
        "3",
        "3",
        mana_cost="{R}",
    )
    t = Trio("", "", "", hand=name)
    t.act("me", "cast", name)
    assert t.lands() == [3, 3, 3]


def test_the_owner_draws_and_the_others_lose() -> None:
    name = new(
        "Three Goat",
        "{1}: Draw a card. Gain control of this creature and put a -1/-1 counter on it. Only your opponents may activate "
        "this ability and only as a sorcery.\nWhen this creature dies, if it had one or more -1/-1 counters on it, its "
        "owner draws that many cards and each other player loses that much life.",
        "Creature — Goat",
        "0",
        "2",
        mana_cost="{B}",
    )
    t = Trio("", "", name, active=0)
    t.act("me", "activate", name)
    assert (t.board("me"), len(t.zone(0, "hand"))) == ([name], 1)
    # Mine now, so that I can't, and the owner can, in their own turn.
    assert not t.options(0, "activate", name)
    t.until("Upkeep")
    t.until("PrecombatMain")
    t.act("left", "activate", name)
    assert (t.board("me"), t.board("left"), t.board("right")) == ([], [], [])
    assert (t.life(), len(t.zone(2, "hand"))) == ([18, 18, 20], 2)


def test_each_other_opponent() -> None:
    name = new(
        "Kosei, Penitent Warlord",
        'As long as Kosei is enchanted, equipped, and has a counter on it, Kosei has "Whenever Kosei deals combat '
        'damage to an opponent, you draw that many cards and Kosei deals that much damage to each other opponent."',
        "Legendary Creature — Ogre Samurai",
        "0",
        "5",
    )
    on = f"(on {name})"
    t = Trio(f"{name} (+1/+1 1); Holy Strength {on}; Bonesplitter {on}", "", "")
    t.attack_with((name, "left"))
    assert (t.life(), len(t.zone(0, "hand"))) == ([20, 16, 16], 4)


def test_who_attacks_the_chosen_player() -> None:
    name = new(
        "Three Wisp",
        "Flying\nAt the beginning of combat on your turn, choose an opponent.\n"
        "Creatures attacking the last chosen player get +1/+0.",
        "Creature — Spirit",
        "1",
        "3",
    )
    t = Trio(f"{name}; Hill Giant", "", "")
    t.until("BeginCombat", "right")
    t.attack_with((name, "left"), ("Hill Giant", "right"))
    assert t.life() == [20, 19, 16]


def test_each_upkeep_a_creature_or_five_life() -> None:
    name = new(
        "Three Tombs",
        "At the beginning of each player's upkeep, that player may sacrifice a creature of their choice. If that player "
        "doesn't, they lose 5 life and you sacrifice this enchantment.",
        "Enchantment",
    )
    t = Trio(name, "Hill Giant", "Craw Wurm", step="End")
    t.until("Draw", "yes")
    assert (t.board("me"), t.board("left"), t.life()) == ([name], [], [20] * 3)
    t.until("End")
    t.until("Draw", "no")
    assert (t.board("me"), t.board("right"), t.life()) == ([], ["Craw Wurm"], [20, 20, 15])
