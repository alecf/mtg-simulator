"""Single cards with a rule of their own, played by three wherever that can matter.

What is expected here was written from the text and the rules, not from the definitions.
"""

import json
from typing import Any

import pytest
from several_players import LANDS, Several, side


class Paying(Several):
    """Who pays as soon as that's possible, so that no more is tapped than what is needed."""

    def answer(self, picks: list[str]) -> None:
        d = self.decision()
        if d["reason"] == "ManaAbilities" and "Pay" in d["kind"]["Choose"]["options"]:
            pay = d["kind"]["Choose"]["options"].index("Pay")
            if d["kind"]["Choose"]["reverses"] != pay:
                self.submit({"Choose": pay})
                return
        super().answer(picks)


def game(*boards: str, step: str = "main", active: int = 0, n: int = 3, **more: Any) -> Several:
    """These boards, and with a zone and the number of a player, what they have there: `h1="Shock"`
    is in the hand of the second one. So for `g`raveyard, `l`ibrary, e`x`ile, li`f`e, and l`a`nds."""
    zones = {"h": "hand", "g": "graveyard", "l": "library", "x": "exile", "f": "life", "a": "lands"}
    sides: list[dict[str, Any]] = [{} for _ in range(n)]
    for key, what in more.items():
        sides[int(key[1])][zones[key[0]]] = what
    there = [*boards, *[""] * (n - len(boards))]
    all_ = [side(b, **s) for b, s in zip(there, sides, strict=True)]
    return Paying(*all_, step=step, active=active)


def can(t: Several, verb: str, name: str, who: int = 0) -> bool:
    """Whether they could do that now, if they get the chance."""
    for _ in t.players:
        d = t.decision()
        if d["decider"] == who:
            break
        t.passes()
    return bool(t.options(who, verb, name))


def tap(t: Several, *names: str, by: int = 0) -> None:
    """For mana, before it is needed: what pays is picked as it comes in these tests."""
    for name in names:
        t.activate(name, by=by, nth=1 if name == "Elfhame Druid" else 0)


def counters(t: Several, name: str) -> dict[str, int]:
    found: dict[str, int] = t.the(name)["counters"]
    return found


def dead(t: Several, *players: int) -> list[list[str]]:
    return [t.names("graveyard", p) for p in players or t.players]


# ---- Damage to several, at once ----


@pytest.mark.parametrize(
    ("spell", "picks", "life", "died"),
    [
        ("Chandra's Outrage", ["Serra Angel"], [20, 18, 20], ["Serra Angel"]),
        ("First Volley", ["Llanowar Elves"], [20, 19, 20], ["Llanowar Elves"]),
        ("Unleash Shell", ["Serra Angel"], [20, 18, 20], ["Serra Angel"]),
        ("Unleash Shell", ["Jace Beleren"], [20, 18, 20], ["Jace Beleren"]),
        ("Hungry Flames", ["Hill Giant", "p2"], [20, 20, 18], ["Hill Giant"]),
        ("Hungry Flames", ["Hill Giant", "Jace Beleren"], [20] * 3, ["Hill Giant"]),
        ("Lunge", ["Llanowar Elves", "p2"], [20, 20, 18], ["Llanowar Elves"]),
        ("Lunge", ["Hill Giant", "p0"], [18, 20, 20], []),
        ("Punish the Enemy", ["p2", "Hill Giant"], [20, 20, 17], ["Hill Giant"]),
        ("Shower of Sparks", ["Llanowar Elves", "p2"], [20, 20, 19], ["Llanowar Elves"]),
        ("Psionic Blast", ["p2"], [18, 20, 16], []),
        ("Orcish Cannonade", ["Llanowar Elves"], [17, 20, 20], ["Llanowar Elves"]),
        ("Neonate's Rush", ["Llanowar Elves"], [20, 19, 20], ["Llanowar Elves"]),
        ("Forge Devil", ["Llanowar Elves"], [19, 20, 20], ["Llanowar Elves"]),
        ("Shocker, Unshakable", ["Llanowar Elves"], [20, 18, 20], ["Llanowar Elves"]),
        ("Rakdos Firewheeler", ["p2", "Llanowar Elves"], [20, 20, 18], ["Llanowar Elves"]),
        ("Rakdos Firewheeler", ["p2"], [20, 20, 18], []),
        ("Burning Sun's Avatar", ["p2", "Hill Giant"], [20, 20, 17], ["Hill Giant"]),
        ("Burning Sun's Avatar", ["Jace Beleren"], [20, 20, 20], ["Jace Beleren"]),
        ("Daredevil's Billy Club", ["p2"], [19, 20, 18], []),
        # One creature can be meant twice: 2 and 1 are dealt to the Giant.
        ("Seismic Wave", ["Hill Giant", "p1"], [20] * 3, ["Hill Giant", "Llanowar Elves"]),
        ("Seismic Wave", ["p2", "p1"], [20, 20, 18], ["Llanowar Elves"]),
    ],
)
def test_damage_of_a_spell(spell: str, picks: list[str], life: list[int], died: list[str]) -> None:
    theirs = "Serra Angel; Llanowar Elves; Hill Giant; Jace Beleren (loyalty 3); Ornithopter"
    t = game("", theirs, "Squire; Hill Giant", h0=spell)
    t.cast(spell, *picks)
    assert (t.life(), dead(t, 1, 2)) == (life, [sorted(died), []])


@pytest.mark.parametrize(
    ("creature", "life"),
    [
        ("Goblin Artillery", [17, 20, 18]),
        ("Orcish Artillery", [17, 20, 18]),
        ("Orcish Cannoneers", [17, 20, 18]),
        ("Brothers of Fire", [19, 20, 19]),
        ("Psionic Entity", [20, 20, 18]),
        ("Reckless Embermage", [20, 20, 19]),
        ("Shadow Guildmage", [19, 20, 19]),
    ],
)
def test_damage_of_a_creature(creature: str, life: list[int]) -> None:
    t = game(creature)
    t.activate(creature, "p2", nth=1 if creature == "Shadow Guildmage" else 0)
    assert t.life() == life
    # Psionic Entity has a toughness of 2.
    assert t.names() == ([] if creature == "Psionic Entity" else [creature])
    if t.names():
        assert t.the(creature)["damage"] == (creature == "Reckless Embermage")


def test_banshee() -> None:
    """Half of 5 is 2 for them and 3 for me."""
    t = game("Banshee")
    t.activate("Banshee", "5", "p2")
    assert t.life() == [17, 20, 18]
    t = game("Banshee")
    t.activate("Banshee", "1", "p2")
    assert t.life() == [19, 20, 20]


@pytest.mark.parametrize("spell", ["Conduct Electricity", "Trick Shot"])
def test_and_to_a_token(spell: str) -> None:
    t = game("", "Serra Angel; Squire", h0=f"Dragon Fodder; {spell}")
    t.cast("Dragon Fodder")
    t.cast(spell, "Serra Angel", "Goblin")
    assert (t.names(), dead(t, 1)) == (["Goblin"], [["Serra Angel"]])
    # Squire is no token.
    t = game("", "Serra Angel; Squire", h0=spell)
    t.cast(spell, "Serra Angel")
    assert (t.names(player=1), "Squire" in str(t.asked[1:])) == (["Squire"], False)


def test_dagger_caster() -> None:
    t = game("Llanowar Elves", "Llanowar Elves; Squire", "Hill Giant", h0="Dagger Caster")
    t.cast("Dagger Caster")
    assert (t.life(), dead(t)) == ([20, 19, 19], [[], ["Llanowar Elves"], []])


def declared(t: Several, whom: dict[str, str]) -> None:
    """Until these attack, and what that triggers has happened."""
    while (d := t.decision())["reason"] != "Attackers":
        t.passes() if d["reason"] == "Priority" else t.answer([])
    pairs = []
    used: list[int] = []
    for name, at in whom.items():
        used.append(t.free(name, used)["id"])
        pairs.append([used[-1], {"Player": int(at[1])}])
    t.answer_exactly({"Attack": pairs}, "attack like that")
    t.settle([])


def test_hail_storm() -> None:
    """My own creature that attacks is dealt 3: 2 and 1. What doesn't attack is only hit if mine."""
    t = game("Hill Giant; Squire; Llanowar Elves", "Llanowar Elves", h0="Hail Storm")
    declared(t, {"Hill Giant": "p1"})
    t.cast("Hail Storm")
    assert (t.life(), dead(t)) == (
        [19, 20, 20],
        [["Hail Storm", "Hill Giant", "Llanowar Elves"], [], []],
    )
    t = game("Llanowar Elves", "Runeclaw Bear; Squire", h0="Hail Storm", active=1)
    declared(t, {"Runeclaw Bear": "p2"})
    t.cast("Hail Storm")
    assert dead(t) == [["Hail Storm", "Llanowar Elves"], ["Runeclaw Bear"], []]


@pytest.mark.parametrize("spell", ["Heavy Fog", "Deep Wood", "Rally the Troops"])
def test_only_if_you_were_attacked(spell: str) -> None:
    for whom, now in (("p0", True), ("p2", False)):
        t = game("Squire (tapped)", "Hill Giant; Runeclaw Bear", h0=spell, active=1)
        assert not can(t, "cast", spell)
        declared(t, {"Hill Giant": whom, "Runeclaw Bear": "p2"})
        assert can(t, "cast", spell) == now
        if now:
            t.cast(spell)
            t.attacks({})
            stopped = spell != "Rally the Troops"
            assert t.life() == [20 if stopped else 17, 20, 18]
            assert t.the("Squire")["tapped"] == stopped


def test_incite_rebellion() -> None:
    board = "Hill Giant; Squire"
    t = game("Llanowar Elves", board, h0="Incite Rebellion")
    t.cast("Incite Rebellion")
    assert t.life() == [19, 18, 20]
    assert dead(t) == [["Incite Rebellion", "Llanowar Elves"], ["Squire"], []]


def test_attackers_with_damage() -> None:
    t = game("Fathom Fleet Swordjack; Ornithopter; Mind Stone", "Mind Stone")
    power = t.size("Fathom Fleet Swordjack")[0]
    t.attacks({"Fathom Fleet Swordjack": "p2"})
    assert t.life() == [20, 20, 18 - power]
    t = game("Hill Giant; Mage Slayer (on Hill Giant); Runeclaw Bear")
    t.attacks({"Hill Giant": "p2", "Runeclaw Bear": "p1"})
    assert t.life() == [20, 18, 14]
    t = game("Hill Giant; Mage Slayer (on Hill Giant)", "Jace Beleren (loyalty 4); Serra Angel")
    t.attacks({"Hill Giant": "Jace Beleren"}, blocks={"Serra Angel": "Hill Giant"})
    assert (t.life(), counters(t, "Jace Beleren")) == ([20] * 3, {"loyalty": 1})


def test_equal_to_the_lands() -> None:
    lands: list[list[str]] = [["Forest"] * 4 + ["Mountain"], ["Mishra's Factory"] * 3, ["Island"]]
    more: dict[str, Any] = {f"a{i}": x for i, x in enumerate(lands)}
    t = game(h0="Acidic Soil", **more)
    t.cast("Acidic Soil")
    assert t.life() == [15, 17, 19]
    t = game(h0="Price of Progress", **more)
    t.cast("Price of Progress")
    assert t.life() == [20, 14, 20]
    more["a0"] = LANDS
    t = game(h0="Treacherous Terrain", **more)
    t.cast("Treacherous Terrain")
    assert t.life() == [20, 17, 19]
    t = game(h0="Sunspine Lynx", **more)
    t.cast("Sunspine Lynx")
    assert t.life() == [20, 17, 20]
    t = game("Sunspine Lynx", h0="Dawnglow Infusion")
    t.cast("Dawnglow Infusion", "2")
    assert t.life() == [20] * 3


@pytest.mark.parametrize("spell", ["Solar Blaze", "Wave of Reckoning"])
def test_each_to_itself(spell: str) -> None:
    t = game("Hill Giant; Squire", "Serra Angel; Ornithopter", "Vampire Nighthawk", h0=spell)
    t.cast(spell)
    assert dead(t) == [["Hill Giant", spell], ["Serra Angel"], ["Vampire Nighthawk"]]
    # Its own lifelink.
    assert t.life() == [20, 20, 22]


def test_to_each_player_for_what_they_have() -> None:
    t = game("Serra Angel", "Ornithopter; Wind Drake; Hill Giant", h0="Wing Storm")
    t.cast("Wing Storm")
    assert t.life() == [18, 16, 20]
    t = game("Heartless Hidetsugu", f0=21, f1=7, f2=1)
    t.activate("Heartless Hidetsugu")
    assert t.life() == [11, 4, 1]
    t = game("Stormbreath Dragon", h0="Shock", h1="3 Island", h2="Shock")
    t.activate("Stormbreath Dragon")
    assert (t.life(), t.size("Stormbreath Dragon")) == ([20, 17, 19], (7, 7))
    # It becomes monstrous only once.
    t.until("main", active=0)
    before = t.life()
    t.activate("Stormbreath Dragon")
    assert t.life() == before


@pytest.mark.parametrize("mode", [1, 2])
def test_putrid_warrior(mode: int) -> None:
    t = game("Putrid Warrior", f0=10)
    t.attacks({"Putrid Warrior": "p1"}, f"mode {mode}")
    assert t.life() == ([9, 17, 19] if mode == 1 else [11, 19, 21])


@pytest.mark.parametrize("card", ["Wrathful Raptors", "Wrathful Red Dragon"])
def test_it_deals_that_much(card: str) -> None:
    t = game(card, h0="Lightning Bolt; Shock", h1="Shock")
    t.cast("Shock", card, "p2")
    assert t.life() == [20, 20, 18]
    t.cast("Lightning Bolt", "p1")
    assert t.life() == [20, 17, 18]


def test_bellowing_fiend() -> None:
    t = game("Bellowing Fiend", "Wind Drake")
    t.attacks({"Bellowing Fiend": "p2"})
    assert t.life()[:2] == [20, 20]
    t = game("Bellowing Fiend", "", "Wind Drake")
    t.attacks({"Bellowing Fiend": "p2"}, blocks={"Wind Drake": "Bellowing Fiend"})
    assert t.life() == [17, 20, 17]


def test_assembled_alphas() -> None:
    """For each creature that blocks it."""
    t = game("Assembled Alphas", "Serra Angel; Hill Giant")
    t.attacks(
        {"Assembled Alphas": "p1"},
        blocks={"Serra Angel": "Assembled Alphas", "Hill Giant": "Assembled Alphas"},
    )
    assert (t.life(), "Hill Giant" in dead(t, 1)[0]) == ([20, 14, 20], True)
    t = game("Assembled Alphas")
    power = t.size("Assembled Alphas")[0]
    t.attacks({"Assembled Alphas": "p1"})
    assert t.life() == [20, 20 - power, 20]


# ---- Auras that fight ----


@pytest.mark.parametrize("aura", ["Pitiless Fists", "Meltstrider's Resolve", "Warbriar Blessing"])
def test_auras_that_fight(aura: str) -> None:
    t = game("Hill Giant", "Runeclaw Bear", "Squire", h0=aura)
    # Only a creature that I control can be enchanted.
    t.cast(aura, "Hill Giant", "Runeclaw Bear")
    assert (dead(t), t.names()) == ([[], ["Runeclaw Bear"], []], sorted(["Hill Giant", aura]))
    assert t.the("Hill Giant")["damage"] == 2
    t = game("Hill Giant", "Runeclaw Bear", h0=aura)
    t.cast(aura, "Hill Giant")
    assert (dead(t, 1), t.the("Hill Giant")["damage"]) == ([[]], 0)


def test_not_blocked_by_two() -> None:
    block = {"Runeclaw Bear": "Hill Giant", "Squire": "Hill Giant"}
    t = game("Hill Giant; Meltstrider's Resolve (on Hill Giant)", "Runeclaw Bear; Squire")
    t.attacks({"Hill Giant": "p1"}, blocks=block)
    assert dead(t, 1) == [[]]  # Two can't, and so nobody did.
    t = game("Hill Giant; Meltstrider's Resolve (on Hill Giant)", "Runeclaw Bear; Squire")
    t.attacks({"Hill Giant": "p1"}, blocks={"Runeclaw Bear": "Hill Giant"})
    assert dead(t, 1) == [["Runeclaw Bear"]]


# ---- Mana for some things only ----


@pytest.mark.parametrize(
    ("source", "lands", "yes", "no"),
    [
        ("Hargilde, Kindly Runechanter", "", "Vulshok Morningstar", "Eldrazi Mimic"),
        ("Dalakos, Crafter of Wonders", "", "Vulshok Morningstar", "Eldrazi Mimic"),
        ("Smokebraider", "", "Smokebraider", "Goblin Piker"),
        ("Vedalken Engineer", "", "Vulshok Morningstar", "Eldrazi Mimic"),
        ("Eldrazi Temple", "", "Eldrazi Mimic", "Vulshok Morningstar"),
        ("Crucible of the Spirit Dragon (storage 2)", "", "Dragon Hatchling", "Goblin Piker"),
        ("Gallifrey Council Chamber", "Plains", "Xenosquirrels", "Walking Corpse"),
        ("Shaman of Forgotten Ways", "", "Goblin Piker", "Vulshok Morningstar"),
        ("Myr Reservoir", "", "Iron Myr", "Vulshok Morningstar"),
        ("Avengers Tower", "Plains", "Shang-Chi, Master of Kung Fu", "Runeclaw Bear"),
        ("Unblinking Observer", "Island", "Divination", "Coral Merfolk"),
        ("Volshe Tideturner", "2 Island", "Divination", "Wind Drake"),
        ("Creeping Peeper", "Forest", "Fertile Ground", "Runeclaw Bear"),
        ("Oath of Nissa", "3 Plains", "Jace Beleren", "Cancel"),
        ("Soldevi Machinist", "", "", "Vulshok Morningstar"),
        ("Vhal, Candlekeep Researcher", "", "", "Vulshok Morningstar"),
        ("Heartwood Crafter", "Island", "", "Vulshok Morningstar"),
    ],
)
def test_mana_for_some_spells(source: str, lands: str, yes: str, no: str) -> None:
    hand = "; ".join(filter(None, [yes, no]))
    some: list[str] = []
    for part in filter(None, lands.split("; ")):
        n, _, name = part.rpartition(" ")
        some += [name] * int(n or 1)
    t = game(source + "; Mind Stone (tapped)", h0=hand, a0=some)
    if yes:
        if yes == "Divination":
            assert can(t, "cast", yes) == (source == "Volshe Tideturner")
        else:
            assert can(t, "cast", yes)
    assert not can(t, "cast", no)


@pytest.mark.parametrize(
    "source",
    ["Soldevi Machinist", "Vhal, Candlekeep Researcher", "Hargilde, Kindly Runechanter"],
)
def test_mana_for_abilities_of_artifacts(source: str) -> None:
    """To equip, but not to do what a creature can."""
    t = game(source + "; Vulshok Morningstar; Hill Giant", a0=[])
    t.activate("Vulshok Morningstar", "Hill Giant")
    assert t.size("Hill Giant") == (5, 5)
    t = game(source + "; Banshee", a0=[])
    # Vhal's may pay for all but spells from the hand.
    if source.startswith("Vhal"):
        t.activate("Banshee", "3", "p1")
        assert t.life() == [18, 19, 20]
    else:
        t.activate("Banshee", "p1")
        assert t.life() == [20, 20, 20]


def test_slobad() -> None:
    t = game("Slobad, Iron Goblin; Mind Stone", h0="Vulshok Morningstar; Goblin Piker", a0=[])
    assert not can(t, "cast", "Goblin Piker")
    t.cast("Vulshok Morningstar")
    assert (t.names(), dead(t, 0)) == (
        ["Slobad, Iron Goblin", "Vulshok Morningstar"],
        [["Mind Stone"]],
    )


KICKED = "Optional cost 2"


def test_mana_for_kicked_spells() -> None:
    """A creature with a kicker of {4}: with six lands and the Druid it can only be cast kicked."""
    more: dict[str, Any] = {"h0": "Gnarlid Colony; Runeclaw Bear"}
    t = game("Elfhame Druid", a0=["Forest"] * 3, **more)
    tap(t, "Elfhame Druid")
    t.cast("Gnarlid Colony", KICKED)
    assert counters(t, "Gnarlid Colony") == {"+1/+1": 2}
    # With one land, its first ability gives the other mana. The two of its second one can't be spent.
    t = game("Elfhame Druid", a0=[], h0="Runeclaw Bear")
    assert not can(t, "cast", "Runeclaw Bear")
    t = game("Volshe Tideturner", a0=["Island"] * 6, h0="Academy Drake; Wind Drake")
    t.cast("Academy Drake", KICKED)
    assert counters(t, "Academy Drake") == {"+1/+1": 2}
    t = game("Volshe Tideturner", a0=["Island"] * 2, h0="Academy Drake")
    assert not can(t, "cast", "Academy Drake")
    # Kicked twice is kicked. {G} for the creature has to come from elsewhere if it isn't.
    t = game("Elfhame Druid", a0=["Forest"] * 4, h0="Gnarlid Pack")
    tap(t, "Elfhame Druid")
    t.cast("Gnarlid Pack", *[KICKED] * 2)
    assert counters(t, "Gnarlid Pack") == {"+1/+1": 2}


def test_web_watch() -> None:
    more: dict[str, Any] = {"h0": "Interdimensional Web Watch; Vulshok Morningstar"}
    more["l0"] = "Mind Stone; Island; Shock"
    t = game(a0=["Mountain"] * 4, **more)
    t.cast("Interdimensional Web Watch")
    assert not can(t, "cast", "Vulshok Morningstar")
    t.cast("Mind Stone")
    t.until("main", active=1)
    t.until("main", active=0)
    # Until the end of my next turn. The land is played like any other.
    t.land("Island")
    t = game(a0=["Mountain"] * 4, **more)
    t.cast("Interdimensional Web Watch")
    t.until("main", active=0)
    t.until("main", active=1)
    t.until("main", active=0)
    assert not can(t, "cast", "Mind Stone")


def test_mmmenon() -> None:
    t = game("Mm'menon, the Right Hand; Ornithopter; Sol Ring", l0="Mind Stone; Shock", a0=[])
    t.cast("Mind Stone")
    assert not can(t, "cast", "Shock")
    t = game("Mm'menon, the Right Hand; Ornithopter; Ornithopter", h0="Mind Stone", a0=[])
    assert not can(t, "cast", "Mind Stone")


def test_the_ringhart_crest() -> None:
    for name, may in (
        ("Runeclaw Bear", True),
        ("Tyrox, Saurid Tyrant", True),
        ("Goblin Piker", False),
    ):
        t = game(h0=f"Kolvori, God of Kinship; {name}", a0=["Forest", "Mountain", "Mountain"])
        t.cast("The Ringhart Crest", "Bear")
        assert can(t, "cast", name) == may


def test_kolvori() -> None:
    library = "Shock; Isamaru, Hound of Konda; Hill Giant"
    t = game(
        "Kolvori, God of Kinship; Isamaru, Hound of Konda", l0=library, h0="Tyrox, Saurid Tyrant"
    )
    assert t.size("Kolvori, God of Kinship") == (2, 4)
    t.activate("Kolvori, God of Kinship", "Isamaru, Hound of Konda")
    assert "Isamaru, Hound of Konda" in t.names("hand")
    assert "Hill Giant" not in t.asked[-1]
    t.cast("Tyrox, Saurid Tyrant")
    assert t.size("Kolvori, God of Kinship") == (6, 6)


# ---- Piles ----


def test_steam_augury() -> None:
    """I make the piles, and the opponent I choose picks the one for my hand."""
    library = "Shock; Hill Giant; Squire; Ornithopter; Island"
    t = game(h0="Steam Augury", l0=library)
    t.cast("Steam Augury", "0:Shock", "0:Squire", "0:p2", "2:Pile 2")
    assert t.names("hand") == ["Hill Giant", "Ornithopter"]
    assert dead(t, 0) == [["Shock", "Squire", "Steam Augury"]]


def test_other_piles() -> None:
    five = "Shock; Hill Giant; Squire; Ornithopter; Mind Stone"
    # X plus one cards.
    t = game(h0="Epiphany at the Drownyard", l0=five, a0=["Island"] * 4)
    t.cast("Epiphany at the Drownyard", "3", "0:Shock", "0:p1", "1:Pile 1")
    assert t.names("hand") == ["Shock"]
    assert dead(t, 0) == [["Epiphany at the Drownyard", "Hill Giant", "Ornithopter", "Squire"]]
    # One card of the pile that's chosen, and all others go to the bottom.
    t = game(h0="Truth or Tale", l0=five)
    before = t.sizes("library")[0]
    t.cast("Truth or Tale", "0:Shock", "0:Squire", "0:p2", "2:Pile 1", "0:Squire")
    assert (t.names("hand"), dead(t, 0)) == (["Squire"], [["Truth or Tale"]])
    assert t.sizes("library")[0] == before - 1
    # Permanent cards only: Shock can't be a target.
    t = game(h0="Split the Spoils", g0="Shock; Hill Giant; Squire", g1="Ornithopter")
    t.cast("Split the Spoils", "Hill Giant", "Squire", "0:Squire", "0:p2", "2:Pile 2")
    assert (t.names("hand"), dead(t, 0)) == (
        ["Hill Giant"],
        [["Shock", "Split the Spoils", "Squire"]],
    )
    # The pile the opponent takes is exiled here.
    t = game(h0="Death or Glory", g0="Shock; Hill Giant; Squire; Mind Stone", g1="Ornithopter")
    t.cast("Death or Glory", "0:Squire", "0:p2", "2:Pile 1")
    assert (t.names(), t.names("exile")) == (["Hill Giant"], ["Squire"])
    assert dead(t, 0, 1) == [["Death or Glory", "Mind Stone", "Shock"], ["Ornithopter"]]


def test_all_separate_before_a_pile_is_chosen() -> None:
    """[CR 101.4, 608.2c]"""
    t = game("", "Hill Giant; Squire", "Ornithopter; Grizzly Bears", h0="Make an Example")
    picks = ["1:Hill Giant", "2:Ornithopter", "0:Pile 1", "0:Pile 2"]
    t.cast("Make an Example", *picks)
    assert (t.names(player=1), t.names(player=2)) == (["Squire"], ["Ornithopter"])


def test_bend_or_break() -> None:
    """Each says which opponent chooses, when all have separated theirs."""
    lands = {
        "a0": [*["Mountain"] * 4, "Forest"],
        "a1": ["Forest", "Swamp"],
        "a2": ["Island", "Plains"],
    }
    t = game("Squire", h0="Bend or Break", **lands)
    picks = ["0:Forest", "1:Forest", "2:Island"]
    picks += ["0:p2", "2:Pile 1", "1:p0", "0:Pile 2", "2:p0", "0:Pile 1"]
    t.cast("Bend or Break", *picks)
    left = [[(c["chars"]["name"], c["tapped"]) for c in t.zone(p, "board")] for p in t.players]
    assert [x for x in left[0] if x[0] != "Squire"] == [("Mountain", True)] * 4
    assert left[1:] == [[("Forest", True)], [("Plains", True)]]


def test_clues_of_several_players() -> None:
    """All of them are created at the same time. [CR 608.2f, 701.16a]"""
    # Those who control the most creatures: not me. Kambal copies "each of them", but only once a turn.
    kambal = "Kambal, Profiteering Mayor"
    t = game(kambal, "Hill Giant; Squire", "Ornithopter; Grizzly Bears", h0="No Witnesses")
    t.cast("No Witnesses")
    assert [t.names(player=p) for p in t.players] == [["Clue", "Clue"], ["Clue"], ["Clue"]]


def test_wernog() -> None:
    t = game(h0="Wernog, Rider's Chaplain")
    before = t.life()
    t.cast("Wernog, Rider's Chaplain", "1:yes", "2:no")
    assert [a - b for a, b in zip(before, t.life(), strict=True)] == [0, 0, 1]
    assert t.names() == ["Clue", "Clue", "Wernog, Rider's Chaplain"]
    assert (t.names(player=1), t.names(player=2)) == (["Clue"], [])


@pytest.mark.parametrize("pile", ["up", "down"])
@pytest.mark.parametrize(("spell", "n"), [("Curator of Destinies", 5), ("Riddles in the Dark", 4)])
def test_piles_face_up_and_down(spell: str, n: int, pile: str) -> None:
    cards = ["Shock", "Hill Giant", "Squire", "Ornithopter", "Mind Stone"][:n]
    t = game(h0=spell, l0="; ".join(cards))
    t.cast(spell, "0:Shock", "0:Squire", "0:p2", f"2:face-{pile} pile")
    up = ["Shock", "Squire"]
    down = sorted(set(cards) - set(up))
    hand, rest = (up, down) if pile == "up" else (down, up)
    assert t.names("hand") == hand
    gone = [spell] if n == 4 else []
    assert dead(t, 0) == [sorted(rest + gone)]


def test_hypergenesis() -> None:
    t = game(
        "Omniscience",
        h0="Hypergenesis; Hill Giant; Shock",
        h1="Squire; Ornithopter; Mountain",
        h2="Serra Angel; Lightning Bolt",
    )
    picks = ["0:Hill Giant", "1:Squire", "2:Serra Angel", "1:Ornithopter", "1:Mountain"]
    t.cast("Hypergenesis", *picks)
    assert [t.names("board", p) for p in range(3)] == [
        ["Hill Giant", "Omniscience"],
        ["Ornithopter", "Squire"],
        ["Serra Angel"],
    ]
    assert t.names("hand", 2) == ["Lightning Bolt"]
    # Nobody puts one: it ends after one round.
    t = game("Omniscience", h0="Hypergenesis", h1="Squire")
    t.cast("Hypergenesis", "none")
    assert t.names("hand", 1) == ["Squire"]


def test_unsubstantiate() -> None:
    t = game(h0="Unsubstantiate", h1="Hill Giant", active=1)
    t.cast("Hill Giant", by=1, hold=True)
    t.cast("Unsubstantiate", "Hill Giant")
    assert (t.names("hand", 1), t.names("board", 1)) == (["Hill Giant"], [])
    t = game("", "Hill Giant; Mind Stone", h0="Unsubstantiate")
    t.cast("Unsubstantiate", "Hill Giant")
    assert "Mind Stone" not in t.asked[0]
    assert (t.names("hand", 1), t.names("board", 1)) == (["Hill Giant"], ["Mind Stone"])


def test_vulturous_zombie() -> None:
    """Spells, creatures and discarded cards of opponents, but no tokens and nothing of mine."""
    t = game(
        "Vulturous Zombie; Squire", "Hill Giant", h0="Doom Blade; Shock", h2="Shock; Dragon Fodder"
    )
    t.cast("Shock", "Squire")
    assert counters(t, "Vulturous Zombie") == {}
    t.cast("Doom Blade", "Hill Giant")
    assert counters(t, "Vulturous Zombie") == {"+1/+1": 1}
    t.until("main", active=1)
    t.cast("Shock", "p0", by=2)
    assert counters(t, "Vulturous Zombie") == {"+1/+1": 2}


def test_orochi_soul_reaver() -> None:
    """Once for each player that was dealt damage."""
    t = game(
        "Orochi Soul-Reaver; Hill Giant; Serra Angel", l0="Shock", l1="Squire", l2="Ornithopter"
    )
    t.attacks({"Hill Giant": "p1", "Orochi Soul-Reaver": "p1", "Serra Angel": "p2"})
    assert t.names().count("Treasure") == 2
    assert t.sizes("library") == [21, 20, 20]
    assert len(t.names()) == 7
    t = game("Orochi Soul-Reaver; Hill Giant", "Hill Giant")
    t.attacks({"p0 Hill Giant": "p1"}, blocks={"p1 Hill Giant": "p0 Hill Giant"})
    assert "Treasure" not in t.names()


def test_counters_are_removed() -> None:
    theirs = "Hill Giant (+1/+1 2) (-1/-1 0); Jace Beleren (loyalty 3); Mind Stone (charge 2)"
    t = game("", theirs, h0="Mabel, Bitter Recluse")
    t.cast("Mabel, Bitter Recluse", "Jace Beleren", *["Jace Beleren"] * 2)
    assert "Mind Stone" not in t.asked[0]
    assert counters(t, "Jace Beleren") == {"loyalty": 1}
    t = game("", theirs, h0="Render Inert; Render Inert")
    t.cast("Render Inert", "Jace Beleren", *["Jace Beleren"] * 3)
    assert "Jace Beleren" in dead(t, 1)[0]
    t.cast("Render Inert", "Mind Stone", "Mind Stone")
    assert counters(t, "Mind Stone") == {"charge": 1}
    t = game("Spinal Parasite (+1/+1 5)", theirs)
    t.activate("Spinal Parasite", "Hill Giant")
    assert (counters(t, "Spinal Parasite"), counters(t, "Hill Giant")) == (
        {"+1/+1": 3},
        {"+1/+1": 1},
    )
    t.activate("Spinal Parasite", "Jace Beleren")
    assert counters(t, "Jace Beleren") == {"loyalty": 2}
    assert not can(t, "activate", "Spinal Parasite")


def test_join_forces() -> None:
    mountains, theirs = ["Mountain"] * 4, (["Forest", "Swamp"], ["Island", "Plains"])
    mine = [*mountains, "Forest"]
    t = game("Squire", h0="Bend or Break", a0=mine, a1=theirs[0], a2=theirs[1])
    picks = ["0:Forest", "1:Forest", "2:Island"]
    picks += ["0:p2", "2:Pile 1", "1:p0", "0:Pile 2", "2:p0", "0:Pile 1"]
    t.cast("Bend or Break", *picks)
    left = [[(c["chars"]["name"], c["tapped"]) for c in t.zone(p, "board")] for p in t.players]
    assert [x for x in left[0] if x[0] != "Squire"] == [("Mountain", True)] * 4
    assert left[1:] == [[("Forest", True)], [("Plains", True)]]


def test_clues_of_several_players() -> None:
    """All of them are created at the same time. [CR 608.2f, 701.16a]"""
    # Those who control the most creatures: not me. Kambal copies "each of them", but only once a turn.
    kambal = "Kambal, Profiteering Mayor"
    t = game(kambal, "Hill Giant; Squire", "Ornithopter; Grizzly Bears", h0="No Witnesses")
    t.cast("No Witnesses")
    assert [t.names(player=p) for p in t.players] == [["Clue", "Clue"], ["Clue"], ["Clue"]]


def test_wernog() -> None:
    t = game(h0="Wernog, Rider's Chaplain")
    before = t.life()
    t.cast("Wernog, Rider's Chaplain", "1:yes", "2:no")
    assert [a - b for a, b in zip(before, t.life(), strict=True)] == [0, 0, 1]
    assert t.names() == ["Clue", "Clue", "Wernog, Rider's Chaplain"]
    assert (t.names(player=1), t.names(player=2)) == (["Clue"], [])


@pytest.mark.parametrize("pile", ["up", "down"])
@pytest.mark.parametrize(("spell", "n"), [("Curator of Destinies", 5), ("Riddles in the Dark", 4)])
def test_piles_face_up_and_down(spell: str, n: int, pile: str) -> None:
    cards = ["Shock", "Hill Giant", "Squire", "Ornithopter", "Mind Stone"][:n]
    t = game(h0=spell, l0="; ".join(cards))
    t.cast(spell, "0:Shock", "0:Squire", "0:p2", f"2:face-{pile} pile")
    up = ["Shock", "Squire"]
    down = sorted(set(cards) - set(up))
    hand, rest = (up, down) if pile == "up" else (down, up)
    assert t.names("hand") == hand
    gone = [spell] if n == 4 else []
    assert dead(t, 0) == [sorted(rest + gone)]


def test_hypergenesis() -> None:
    t = game(
        "Omniscience",
        h0="Hypergenesis; Hill Giant; Shock",
        h1="Squire; Ornithopter; Mountain",
        h2="Serra Angel; Lightning Bolt",
    )
    picks = ["0:Hill Giant", "1:Squire", "2:Serra Angel", "1:Ornithopter", "1:Mountain"]
    t.cast("Hypergenesis", *picks)
    assert [t.names("board", p) for p in range(3)] == [
        ["Hill Giant", "Omniscience"],
        ["Ornithopter", "Squire"],
        ["Serra Angel"],
    ]
    assert t.names("hand", 2) == ["Lightning Bolt"]
    # Nobody puts one: it ends after one round.
    t = game("Omniscience", h0="Hypergenesis", h1="Squire")
    t.cast("Hypergenesis", "none")
    assert t.names("hand", 1) == ["Squire"]


def test_unsubstantiate() -> None:
    t = game(h0="Unsubstantiate", h1="Hill Giant", active=1)
    t.cast("Hill Giant", by=1, hold=True)
    t.cast("Unsubstantiate", "Hill Giant")
    assert (t.names("hand", 1), t.names("board", 1)) == (["Hill Giant"], [])
    t = game("", "Hill Giant; Mind Stone", h0="Unsubstantiate")
    t.cast("Unsubstantiate", "Hill Giant")
    assert "Mind Stone" not in t.asked[0]
    assert (t.names("hand", 1), t.names("board", 1)) == (["Hill Giant"], ["Mind Stone"])


def test_vulturous_zombie() -> None:
    """Spells, creatures and discarded cards of opponents, but no tokens and nothing of mine."""
    t = game(
        "Vulturous Zombie; Squire", "Hill Giant", h0="Doom Blade; Shock", h2="Shock; Dragon Fodder"
    )
    t.cast("Shock", "Squire")
    assert counters(t, "Vulturous Zombie") == {}
    t.cast("Doom Blade", "Hill Giant")
    assert counters(t, "Vulturous Zombie") == {"+1/+1": 1}
    t.until("main", active=1)
    t.cast("Shock", "p0", by=2)
    assert counters(t, "Vulturous Zombie") == {"+1/+1": 2}


def test_orochi_soul_reaver() -> None:
    """Once for each player that was dealt damage."""
    t = game(
        "Orochi Soul-Reaver; Hill Giant; Serra Angel", l0="Shock", l1="Squire", l2="Ornithopter"
    )
    t.attacks({"Hill Giant": "p1", "Orochi Soul-Reaver": "p1", "Serra Angel": "p2"})
    assert t.names().count("Treasure") == 2
    assert t.sizes("library") == [21, 20, 20]
    assert len(t.names()) == 7
    t = game("Orochi Soul-Reaver; Hill Giant", "Hill Giant")
    t.attacks({"p0 Hill Giant": "p1"}, blocks={"p1 Hill Giant": "p0 Hill Giant"})
    assert "Treasure" not in t.names()


def test_counters_are_removed() -> None:
    theirs = "Hill Giant (+1/+1 2) (-1/-1 0); Jace Beleren (loyalty 3); Mind Stone (charge 2)"
    t = game("", theirs, h0="Mabel, Bitter Recluse")
    t.cast("Mabel, Bitter Recluse", "Jace Beleren", *["Jace Beleren"] * 2)
    assert "Mind Stone" not in t.asked[0]
    assert counters(t, "Jace Beleren") == {"loyalty": 1}
    t = game("", theirs, h0="Render Inert; Render Inert")
    t.cast("Render Inert", "Jace Beleren", *["Jace Beleren"] * 3)
    assert "Jace Beleren" in dead(t, 1)[0]
    t.cast("Render Inert", "Mind Stone", "Mind Stone")
    assert counters(t, "Mind Stone") == {"charge": 1}
    t = game("Spinal Parasite (+1/+1 5)", theirs)
    t.activate("Spinal Parasite", "Hill Giant")
    assert (counters(t, "Spinal Parasite"), counters(t, "Hill Giant")) == (
        {"+1/+1": 3},
        {"+1/+1": 1},
    )
    t.activate("Spinal Parasite", "Jace Beleren")
    assert counters(t, "Jace Beleren") == {"loyalty": 2}
    assert not can(t, "activate", "Spinal Parasite")


def test_join_forces() -> None:
    lands: dict[str, Any] = {"a0": ["Forest"] * 3, "a1": ["Forest"] * 2, "a2": ["Forest"]}
    t = game("Mana-Charged Dragon", **lands)
    t.attacks({"Mana-Charged Dragon": "p1"}, "0:yes", "0:2", "1:no", "2:yes", "2:1")
    assert t.life() == [20, 12, 20]
    some: dict[str, Any] = {"a0": ["Swamp"] * 4, "a1": ["Forest"] * 2, "a2": ["Forest"] * 2}
    t = game(h0="Shared Trauma", **some)
    before = t.sizes("library")
    t.cast("Shared Trauma", "0:yes", "0:1", "1:no", "2:yes", "2:2")
    assert t.sizes("library") == [n - 3 for n in before]
    t = game(h0="Minds Aglow", **{**some, "a0": ["Island"]})
    t.cast("Minds Aglow", "1:yes", "1:2", "2:yes", "2:1")
    assert t.sizes("hand") == [3, 3, 3]
    t = game(h0="Minds Aglow", **{**some, "a0": ["Island"]})
    t.cast("Minds Aglow", "1:no", "2:no")
    assert t.sizes("hand") == [0, 0, 0]


def test_eunuchs_intrigues() -> None:
    for blocker, life in (("Squire", 20), ("p1 Hill Giant", 17)):
        t = game("Hill Giant", "Squire; Hill Giant", "Squire", h0="Eunuchs' Intrigues")
        t.cast("Eunuchs' Intrigues", "p1", "1:Squire")
        t.attacks(
            {"p0 Hill Giant": "p1"},
            blocks={blocker if blocker != "Squire" else "p1 Squire": "p0 Hill Giant"},
        )
        assert t.life() == [20, life, 20]


def test_sea_troll() -> None:
    """Only once it blocked or was blocked by something blue."""
    for blocker, may in (("Coral Merfolk", True), ("Hill Giant", False)):
        t = game("Sea Troll", blocker, a0=["Island"] * 3)
        assert not can(t, "activate", "Sea Troll")
        t.attacks({"Sea Troll": "p1"}, blocks={blocker: "Sea Troll"})
        assert can(t, "activate", "Sea Troll") == (may and "Sea Troll" in t.names())
        t = game("Sea Troll", blocker, a0=["Island"] * 3, active=1)
        t.attacks({blocker: "p0"}, blocks={"Sea Troll": blocker})
        assert can(t, "activate", "Sea Troll") == (may and "Sea Troll" in t.names())


def test_saving_grace() -> None:
    t = game("Serra Angel; Hill Giant", "Hill Giant; Squire", h0="Saving Grace", active=1)
    t.cast("Saving Grace", "Serra Angel")
    assert t.size("Serra Angel") == (4, 7)
    t.attacks({"p1 Hill Giant": "p0", "Squire": "p2"})
    assert (t.life(), t.the("Serra Angel")["damage"]) == ([20, 20, 19], 3)
    t = game("Serra Angel; Hill Giant", h0="Saving Grace", h2="Shock; Lightning Bolt", active=1)
    t.cast("Saving Grace", "Serra Angel")
    t.cast("Shock", "Hill Giant", by=2)
    assert (t.the("Hill Giant")["damage"], t.the("Serra Angel")["damage"]) == (0, 2)
    # This turn only.
    t.until("main", active=2)
    t.cast("Lightning Bolt", "p0", by=2)
    assert t.life() == [17, 20, 20]


def test_bronze_horse() -> None:
    t = game("Bronze Horse; Squire", h1="Lightning Bolt; Pyroclasm", h0="Shock", active=1)
    t.cast("Lightning Bolt", "Bronze Horse", by=1)
    assert t.the("Bronze Horse")["damage"] == 0
    t.cast("Pyroclasm", by=1)
    assert t.the("Bronze Horse")["damage"] == 2
    # Without another creature, now that the Squire is dead.
    t.cast("Shock", "Bronze Horse")
    assert t.names() == []


def test_solid_footing() -> None:
    # 4/4 with vigilance, and a 1/2 without.
    t = game("Squire; Solid Footing (on Squire); Vigilant Drake; Solid Footing (on Vigilant Drake)")
    t.attacks({"Squire": "p1", "Vigilant Drake": "p2"})
    assert t.life() == [20, 18, 16]


def test_mana_breach() -> None:
    t = game(
        "Mana Breach", h1="Ornithopter; Shock", active=1, a1=["Mountain", "Forest"], a0=["Island"]
    )
    t.cast("Ornithopter", "1:Forest", by=1)
    assert t.sizes("hand") == [0, 2, 0]
    t.cast("Shock", "p0", by=1)
    assert t.names("board", 1) == ["Ornithopter"]
    assert t.sizes("hand") == [0, 2, 0]


def test_returned_each_upkeep() -> None:
    t = game("Sunken Hope; Squire", "Hill Giant; Ornithopter; Mind Stone", "Serra Angel")
    t.until("draw", "1:Ornithopter", active=1)
    assert "Mind Stone" not in t.asked[-1]
    assert [t.names("board", p) for p in range(3)] == [
        ["Squire", "Sunken Hope"],
        ["Hill Giant", "Mind Stone"],
        ["Serra Angel"],
    ]
    t.until("draw", active=2)
    assert (t.names("board", 2), t.names()) == ([], ["Squire", "Sunken Hope"])


@pytest.mark.parametrize("artifact", ["Umbilicus", "Blood Clock"])
def test_two_life_or_a_permanent(artifact: str) -> None:
    t = game(artifact, "Hill Giant", "Squire")
    t.until("draw", "1:yes", active=1)
    assert (t.life(), t.names("board", 1)) == ([20, 18, 20], ["Hill Giant"])
    t.until("draw", "2:no", "2:Squire", active=2)
    assert (t.life(), t.names("board", 2)) == ([20, 18, 20], [])
    t.until("draw", "0:no", f"0:{artifact}", active=0)
    assert artifact in t.names("hand", 0)


def test_keeper_of_tresserhorn() -> None:
    t = game("Keeper of Tresserhorn", "", "Hill Giant")
    t.attacks({"Keeper of Tresserhorn": "p1"})
    assert t.life() == [20, 18, 20]
    t = game("Keeper of Tresserhorn", "", "Hill Giant")
    t.attacks({"Keeper of Tresserhorn": "p2"}, blocks={"Hill Giant": "Keeper of Tresserhorn"})
    assert (t.life(), dead(t, 2)) == ([20, 20, 20], [["Hill Giant"]])


@pytest.mark.parametrize(("pirate", "n"), [("Rishadan Cutpurse", 1), ("Rishadan Footpad", 2)])
def test_rishadan(pirate: str, n: int) -> None:
    more: dict[str, Any] = {"h0": pirate, "a1": ["Forest"] * n, "a2": ["Forest"] * (n - 1)}
    t = game("Squire", "Hill Giant", "Mind Stone (tapped); Ornithopter", **more)
    t.cast(pirate, "1:yes", "2:Ornithopter")
    assert dead(t) == [[], [], ["Ornithopter"]]
    assert "Squire" in t.names()


def test_bakis_curse() -> None:
    board = "Serra Angel; Pacifism (on Serra Angel); Holy Strength (on Serra Angel); Hill Giant"
    t = game(
        board,
        "Squire; Holy Strength (on Squire); Bonesplitter (on Squire)",
        "Ornithopter",
        h0="Baki's Curse",
    )
    t.cast("Baki's Curse")
    assert t.the("Serra Angel")["damage"] == 4
    assert (t.the("Hill Giant")["damage"], t.the("Squire")["damage"]) == (0, 2)
    assert t.names("board", 2) == ["Ornithopter"]


def test_way_of_the_warlord() -> None:
    t = game(
        "Way of the Warlord; Jace Beleren (loyalty 5)",
        "Hill Giant; Squire",
        "Jace Beleren (loyalty 5)",
    )
    t.activate("Jace Beleren", "Squire", "p2", nth=2)
    assert (dead(t, 1), t.life()) == ([["Squire"]], [20, 20, 18])
    assert len(t.options(0, "activate", "Jace Beleren")) == 0
    t.until("main", active=2)
    assert len(t.options(2, "activate", "Jace Beleren")) == 2


def test_fighter_class() -> None:
    lands = ["Mountain"] * 2 + ["Plains"] * 2 + ["Wastes"] * 6
    t = game(h0="Fighter Class", l0="Shock; Bonesplitter; Mind Stone", a0=lands)
    t.cast("Fighter Class", "Bonesplitter")
    assert t.names("hand") == ["Bonesplitter"]
    # Level 3 can't come before level 2.
    assert len(t.options(0, "activate", "Fighter Class")) == 1
    lands = ["Mountain"] * 4 + ["Plains"] * 5
    board = "Fighter Class; Greatsword; Hill Giant"
    t = game(board, "Squire; Serra Angel", "Ornithopter", a0=lands)
    t.activate("Fighter Class")
    t.activate("Fighter Class")
    assert not can(t, "activate", "Fighter Class")
    # One land is left, and to equip costs {2} less than {3}.
    t.activate("Greatsword", "Hill Giant")
    assert t.size("Hill Giant") == (6, 3)
    t.attacks({"Hill Giant": "p1"}, "Squire")
    assert (dead(t, 1), t.life()) == ([["Squire"]], [20, 20, 20])


def test_tickets() -> None:
    t = game("Ticket Turbotubes", a0=["Wastes"] * 3)
    tap(t, *["Wastes"] * 3)
    t.activate("Ticket Turbotubes")
    assert t.view()["players"][0]["counters"] == {"ticket": 1}


@pytest.mark.parametrize(
    "name", ["Carnival Carnivore", "Chicken Troupe", "Glitterflitter", "Minotaur de Force"]
)
def test_performers(name: str) -> None:
    t = game("", "Squire", h0=name)
    t.cast(name)
    assert t.view()["players"][0]["counters"] == {"ticket": 1}


# ---- Each player, counted for each ----


def test_fraying_omnipotence() -> None:
    more: dict[str, Any] = {"f0": 7, "h1": "Shock; Divination; Mind Stone", "h2": "Shock"}
    t = game(
        "Squire", "Hill Giant; Squire; Ornithopter", "Mind Stone", h0="Fraying Omnipotence", **more
    )
    t.cast("Fraying Omnipotence", "1:Shock", "1:Divination", "1:Squire", "1:Ornithopter")
    assert t.life() == [3, 10, 10]
    assert dead(t, 1, 2) == [["Divination", "Ornithopter", "Shock", "Squire"], ["Shock"]]
    assert (t.names(), t.names("board", 2)) == ([], ["Mind Stone"])


def test_biorhythm() -> None:
    t = game(
        "Squire; Mind Stone", "Hill Giant; Squire; Ornithopter", "Mishra's Factory", h0="Biorhythm"
    )
    t.cast("Biorhythm")
    players = t.view()["players"]
    assert [p["life"] for p in players[:2]] == [1, 3]
    assert (players[0]["lost"], players[2]["lost"] is None) == (None, False)


def test_balancing_act() -> None:
    more: dict[str, Any] = {"a0": ["Plains"] * 4, "a1": [], "a2": [], "h1": "Shock; Divination"}
    t = game(
        "Mind Stone",
        "Hill Giant; Squire",
        "Serra Angel",
        h0="Balancing Act; Shock",
        h2="Shock",
        **more,
    )
    t.cast("Balancing Act", "0:Mind Stone", "1:Squire", "1:Shock")
    assert [t.names("board", p) for p in range(3)] == [["Mind Stone"], ["Squire"], ["Serra Angel"]]
    assert t.sizes("board") == [1, 1, 1]
    assert [t.names("hand", p) for p in range(3)] == [["Shock"], ["Divination"], ["Shock"]]


def balanced(t: Several) -> None:
    assert [
        len([o for o in t.zone(p, "board") if "Land" in o["chars"]["types"]]) for p in range(3)
    ] == [1] * 3
    boards = [[n for n in t.names("board", p) if n != "Omniscience"] for p in range(3)]
    assert boards == [["Mind Stone"], ["Squire"], ["Serra Angel"]]
    assert t.sizes("hand") == [0, 0, 0]


def test_magus_of_the_balance_and_restore_balance() -> None:
    more: dict[str, Any] = {"a1": ["Forest"], "a2": ["Forest"] * 2, "h1": "Shock; Divination"}
    t = game(
        "Magus of the Balance; Mind Stone; Runeclaw Bear",
        "Squire",
        "Serra Angel",
        a0=["Plains"] * 5,
        **more,
    )
    # Itself is sacrificed as a cost: mine is the fewest number of creatures then, with the others.
    t.activate("Magus of the Balance", "0:Plains")
    assert t.names() == ["Mind Stone", "Runeclaw Bear"]
    assert t.sizes("board") == [3, 2, 2]
    t = game(
        "Omniscience; Mind Stone",
        "Squire; Hill Giant",
        "Serra Angel",
        h0="Restore Balance",
        **more,
        a0=["Forest"],
    )
    t.cast("Restore Balance")
    # I have no creature.
    assert [t.names("board", p) for p in range(3)] == [["Mind Stone", "Omniscience"], [], []]
    assert t.sizes("hand") == [0, 0, 0]


def test_blim() -> None:
    """The player it damaged gets a permanent. All count what they control and don't own."""
    board = "Blim, Comedic Genius; Squire"
    t = game(board, "Mind Stone", h0="Shock", h1="Shock; Divination", h2="Shock")
    t.attacks({"Blim, Comedic Genius": "p1"}, "Squire", "1:Shock")
    assert t.names("board", 1) == ["Mind Stone", "Squire"]
    assert t.life() == [20, 15, 20]
    assert dead(t) == [[], ["Shock"], []]


def test_xorn() -> None:
    t = game("Xorn", "Hill Giant", h0="Seize the Spoils; Shock; Dragon Fodder")
    t.cast("Seize the Spoils", "Shock")
    assert t.names().count("Treasure") == 2
    t.cast("Dragon Fodder")
    assert t.names().count("Goblin") == 2


def test_mind_bomb() -> None:
    t = game(h0="Mind Bomb; Squire", h1="Shock; Squire; Mind Stone; Divination", h2="Shock")
    t.cast("Mind Bomb", "0:Squire", "1:Shock", "1:Squire", "1:Mind Stone")
    assert t.life() == [18, 20, 17]
    assert t.sizes("hand") == [0, 1, 1]


# ---- Copies ----


def test_hulkling() -> None:
    t = game(
        "Hulkling, Young Avenger", "Hill Giant", "Vampire Nighthawk", h0="Shock; Squire; Shock"
    )
    t.cast("Squire")
    assert t.size("Hulkling, Young Avenger") == (4, 4)
    t.cast("Shock", "p1", "Vampire Nighthawk")
    assert t.size("Hulkling, Young Avenger") == (4, 4)
    now = json.dumps(t.the("Hulkling, Young Avenger")["chars"])
    assert "Lifelink" in now
    assert "Flying" in now
    t.cast("Shock", "p1", "Hill Giant")
    now = json.dumps(t.the("Hulkling, Young Avenger")["chars"])
    assert "Lifelink" not in now
    t.until("upkeep", active=1)
    assert t.the("Hulkling, Young Avenger")["chars"]["subtypes"] == ["Kree", "Skrull", "Hero"]


def test_shameless_charlatan() -> None:
    mine = side("Shameless Charlatan; Squire (commander); Ornithopter")
    t = Paying(mine, side("Hill Giant"), side(), commander="Commander")
    t.activate("Squire", "Hill Giant")
    assert t.names() == ["Hill Giant", "Ornithopter", "Shameless Charlatan"]
    assert not can(t, "activate", "Ornithopter")


def test_tilonallis_skinshifter() -> None:
    board = "Tilonalli's Skinshifter; Serra Angel; Isamaru, Hound of Konda; Hill Giant"
    t = game(board)
    t.attacks(
        {"Tilonalli's Skinshifter": "p1", "Serra Angel": "p2", "Isamaru, Hound of Konda": "p2"},
        "Serra Angel",
    )
    assert "Isamaru" not in t.asked[0]
    assert "Hill Giant" not in t.asked[0]
    assert t.life() == [20, 16, 14]
    t.until("upkeep", active=1)
    assert "Tilonalli's Skinshifter" in t.names()


def test_cephalid_facetaker() -> None:
    t = game("Cephalid Facetaker", "Serra Angel; Wall of Air")
    t.attacks({"Serra Angel": "p1"}, "Serra Angel", "yes")
    assert t.life() == [20, 19, 20]
    t.until("upkeep", active=1)
    assert t.names() == ["Cephalid Facetaker"]


def test_cryptoplasm() -> None:
    """It stays a copy, and can become another at the next upkeep."""
    t = game("Cryptoplasm", "Hill Giant; Serra Angel", active=2)
    t.until("draw", "Hill Giant", "yes", active=0)
    assert t.names() == ["Hill Giant"]
    t.until("draw", "Serra Angel", "yes", active=0)
    assert t.names() == ["Serra Angel"]
    t.until("draw", "Hill Giant", "no", active=0)
    assert t.names() == ["Serra Angel"]


def test_sunfrill_imitator() -> None:
    t = game("Sunfrill Imitator; Gigantosaurus; Hill Giant", "Raptor Companion")
    t.attacks({"Sunfrill Imitator": "p1"}, "Gigantosaurus", "yes")
    assert "Raptor" not in t.asked[0]
    assert "Hill Giant" not in t.asked[0]
    assert (t.life(), t.size("Sunfrill Imitator")) == ([20, 10, 20], (10, 10))
    t.until("main", active=0)
    assert t.size("Sunfrill Imitator") == (10, 10)


# ---- Manifest ----


def test_manifest_when_one_dies() -> None:
    board = "Guardian of the Forgotten; Hill Giant (+1/+1 1); Squire"
    t = game(
        board, "Ornithopter (+1/+1 1)", h0="Shock; Lightning Bolt; Shock; Shock", l0="Squire; Shock"
    )
    t.cast("Shock", "Squire")
    t.cast("Shock", "Ornithopter")
    # Neither one that wasn't modified, nor one of theirs.
    assert t.sizes("library")[0] == 22
    before = len(t.names())
    t.cast("Lightning Bolt", "Hill Giant")
    t.cast("Shock", "Hill Giant")
    assert len(t.names()) == before
    assert t.sizes("library")[0] == 21


def test_other_manifests() -> None:
    t = game("Qarsi High Priest; Squire", h0="", l0="Hill Giant")
    t.activate("Qarsi High Priest")
    assert (len(t.names()), t.sizes("library")[0], dead(t, 0)) == (2, 20, [["Squire"]])
    assert not can(t, "activate", "Qarsi High Priest")
    t = game(
        "Sultai Emissary; Squire",
        "Hill Giant; Soul-Strike Technique (on Hill Giant)",
        h0="Shock; Shock; Murder",
        l0="Ornithopter",
        l1="Squire",
    )
    t.cast("Shock", "Squire")
    assert t.sizes("library") == [21, 21, 20]
    t.cast("Shock", "Sultai Emissary")
    assert t.sizes("library") == [20, 21, 20]
    assert t.size("Hill Giant") == (4, 4)
    t.cast("Murder", "Hill Giant")
    assert t.sizes("library") == [20, 20, 20]
    assert dead(t, 1) == [["Hill Giant", "Soul-Strike Technique"]]


def test_polukranos() -> None:
    lands = ["Forest"] * 7
    t = game(
        "Polukranos, World Eater; Ornithopter", "Hill Giant; Squire", "Runeclaw Bear", a0=lands
    )
    t.activate("Polukranos, World Eater", "3", "Hill Giant", "Runeclaw Bear", "1 to Hill Giant")
    assert "Ornithopter" not in "".join(t.asked)
    assert t.the("Polukranos, World Eater")["damage"] == 5
    assert counters(t, "Polukranos, World Eater") == {"+1/+1": 3}
    assert dead(t, 2) == [["Runeclaw Bear"]]


# ---- A card cast from a graveyard, that's exiled afterwards ----


@pytest.mark.parametrize(
    ("card", "mine", "theirs", "yes", "no"),
    [
        ("Daring Waverider", "Shock; Time Warp", "Divination", "Shock", "Time Warp"),
        ("Goblin Dark-Dwellers", "Shock; Wrath of God", "Divination", "Shock", "Wrath of God"),
        ("Impulsivity", "Mind Stone", "Shock", "Shock", "Mind Stone"),
        ("Quistis Trepe", "Mind Stone", "Shock", "Shock", "Mind Stone"),
        ("Spectral Arcanist", "Divination", "Shock", "Shock", "Divination"),
        (
            "Victor Timely, Wily Tycoon",
            "Mind Stone; Time Warp; Squire",
            "Shock",
            "Mind Stone",
            "Time Warp",
        ),
    ],
)
def test_enters_and_casts(card: str, mine: str, theirs: str, yes: str, no: str) -> None:
    lands = ["Mountain"] * 8 if card in ("Impulsivity", "Goblin Dark-Dwellers") else LANDS
    t = game(h0=card, g0=mine, g2=theirs, a0=[*lands])
    picks = [yes] if card == "Spectral Arcanist" else [yes, yes]
    t.cast(card, *picks, *(["p1"] if yes == "Shock" else []))
    assert no not in "".join(t.asked)
    exile = [t.names("exile", p) for p in range(3)]
    if yes == "Shock":
        assert t.life() == [20, 18, 20]
        assert exile == ([["Shock"], [], []] if "Shock" in mine else [[], [], ["Shock"]])
    else:
        assert (exile, t.names()) == ([[], [], []], ["Mind Stone", card])


@pytest.mark.parametrize("card", ["Dreadhorde Arcanist", "The Dawning Archaic"])
def test_attacks_and_casts(card: str) -> None:
    t = game(card, g0="Shock; Divination", g1="Lightning Bolt")
    power = t.size(card)[0]
    t.attacks({card: "p2"}, "Shock", "Shock", "p1")
    assert (t.life(), t.names("exile")) == ([20, 18, 20 - power], ["Shock"])
    assert ("Divination" in "".join(t.asked)) == (power > 2)
    # It may stay where it is.
    t = game(card, g0="Shock")
    t.attacks({card: "p2"}, "Shock")
    assert dead(t, 0) == [["Shock"]]


@pytest.mark.parametrize(
    "card", ["Deluxe Dragster", "Wrexial, the Risen Deep", "Efreet Flamepainter"]
)
def test_hits_and_casts(card: str) -> None:
    t = game(f"{card}; Hill Giant", g0="Shock", g1="Shock", g2="Shock; Squire")
    if card == "Deluxe Dragster":
        t.activate(card, "Hill Giant")
    t.attacks({card: "p2"}, "Shock", "Shock", "p1")
    assert t.life()[1] == 18
    whose = 0 if card == "Efreet Flamepainter" else 2
    assert [t.names("exile", p) for p in range(3)] == [
        ["Shock"] if p == whose else [] for p in range(3)
    ]


def test_tinybones_the_pickpocket() -> None:
    lands = ["Swamp"] * 4
    t = game(
        "Tinybones, the Pickpocket",
        g0="Hill Giant",
        g1="Runeclaw Bear; Shock; Forest",
        g2="Squire",
        a0=lands,
    )
    t.attacks({"Tinybones, the Pickpocket": "p1"}, "Runeclaw Bear", "Runeclaw Bear")
    assert t.names() == ["Runeclaw Bear", "Tinybones, the Pickpocket"]
    assert not {"Shock", "Forest", "Squire", "Hill Giant"} & set(
        "; ".join(t.asked[:1]).replace(": ", "; ").split("; ")
    )


def test_toshiro_umezawa() -> None:
    t = game(
        "Toshiro Umezawa; Squire",
        "Hill Giant",
        h0="Doom Blade; Shock",
        g0="Lightning Bolt; Divination",
    )
    t.cast("Shock", "Squire")
    assert t.life() == [20, 20, 20]
    t.cast("Doom Blade", "Hill Giant", "Lightning Bolt", "Lightning Bolt", "p2")
    assert "Divination" not in "".join(t.asked)
    assert (t.life(), t.names("exile")) == ([20, 20, 17], ["Lightning Bolt"])


def test_silas_renn() -> None:
    t = game(
        "Silas Renn, Seeker Adept", "Hill Giant", g0="Mind Stone; Sol Ring; Shock", h0="Ornithopter"
    )
    t.attacks({"Silas Renn, Seeker Adept": "p2"}, "Mind Stone")
    assert "Shock" not in t.asked[0]
    assert not can(t, "cast", "Sol Ring")
    t.cast("Mind Stone")
    assert "Mind Stone" in t.names()
    t = game("Silas Renn, Seeker Adept", g0="Mind Stone")
    t.attacks({"Silas Renn, Seeker Adept": "p2"}, "Mind Stone")
    t.until("main", active=0)
    assert not can(t, "cast", "Mind Stone")


# ---- Hands and libraries ----


def test_blessed_reincarnation() -> None:
    t = game(
        "Ornithopter",
        "Hill Giant",
        "Squire",
        h0="Blessed Reincarnation",
        l1="Shock; Serra Angel; Squire",
    )
    t.cast("Blessed Reincarnation", "Hill Giant")
    assert "Ornithopter" not in t.asked[0]
    assert (t.names("board", 1), t.names("exile", 1)) == (["Serra Angel"], ["Hill Giant"])
    assert t.sizes("library")[1] == 22
    # With rebound, again at my next upkeep.
    t.until("draw", "Blessed Reincarnation", "Serra Angel", active=0)
    assert t.names("board", 1) == ["Squire"]
    assert dead(t, 0) == [["Blessed Reincarnation"]]


def test_repopulate() -> None:
    t = game(h0="Repopulate", g1="Hill Giant; Shock; Squire", g2="Ornithopter")
    before = t.sizes("library")[1]
    t.cast("Repopulate", "p1")
    assert dead(t, 1, 2) == [["Shock"], ["Ornithopter"]]
    assert t.sizes("library")[1] == before + 2


@pytest.mark.parametrize(
    ("card", "board", "graveyard", "n"),
    [
        ("Acquisitions Expert", "Elvish Mystic", "", 1),
        ("Acquisitions Expert", "Disciple of Phenax", "", 2),
        ("Disciple of Phenax", "Squire", "", 2),
        ("Bala Ged Thief", "Squire", "", 1),
        ("Klaw, Sonic Subjugator", "", "Hill Giant; Squire; Shock", 3),
    ],
)
def test_reveals_as_many(card: str, board: str, graveyard: str, n: int) -> None:
    """They choose what they reveal, and I choose one of those."""
    cards = ["Shock", "Divination", "Mind Stone", "Hill Giant"]
    t = game(board, h0=card, g0=graveyard, h1="; ".join(cards), h2="Shock")
    t.cast(card, "p1", *[f"1:{c}" for c in cards[:n]], "0:" + cards[n - 1])
    assert dead(t, 1, 2) == [[cards[n - 1]], []]
    assert all(c not in t.asked[-1] for c in cards[n:])


def test_laquatuss_creativity() -> None:
    t = game(
        h0="Laquatus's Creativity", h2="Shock; Squire", l2="Hill Giant; Ornithopter; Mind Stone"
    )
    t.cast("Laquatus's Creativity", "p2", "2:Shock", "2:Hill Giant")
    assert (t.names("hand", 2), dead(t, 2)) == (
        ["Ornithopter", "Squire"],
        [["Hill Giant", "Shock"]],
    )


@pytest.mark.parametrize("creature", ["Dauthi Mindripper", "Mindstab Thrull"])
def test_sacrificed_for_three_cards(creature: str) -> None:
    """The defending player is known although it has left the battlefield."""
    hands: dict[str, Any] = {
        "h1": "Shock; Squire; Shock; Squire",
        "h2": "Shock; Squire; Shock; Squire",
    }
    for whom in (1, 2):
        t = game(creature, **hands)
        t.attacks({creature: f"p{whom}"}, "yes")
        assert t.sizes("hand") == [0, 1 if whom == 1 else 4, 1 if whom == 2 else 4]
        assert (t.life(), dead(t, 0)) == ([20, 20, 20], [[creature]])
    t = game(creature, **hands)
    t.attacks({creature: "p2"}, "no")
    assert t.life()[2] < 20
    assert t.sizes("hand") == [0, 4, 4]


@pytest.mark.parametrize(
    ("creature", "blocked", "not_blocked"),
    [
        ("Abyssal Nightstalker", 0, 1),
        ("Alley Grifters", 1, 0),
        ("Slate Street Ruffian", 1, 0),
        ("Shrieking Specter", 1, 1),
    ],
)
def test_defending_player_discards(creature: str, blocked: int, not_blocked: int) -> None:
    for blocks, n in (({"Wind Drake": creature}, blocked), ({}, not_blocked)):
        t = game(creature, "Wind Drake", "Wind Drake", h1="Shock", h2="Shock; Squire")
        t.attacks({creature: "p2"}, blocks={"p2 " + k: v for k, v in blocks.items()})
        assert t.sizes("hand") == [0, 1, 2 - n]


def test_the_flame_of_keld() -> None:
    """Its third chapter also counts for spells, on whatever they deal damage to."""
    more: dict[str, Any] = {"h0": "Lightning Bolt; Shock", "h1": "Shock", "l0": "Squire"}
    t = game(
        "The Flame of Keld (lore 2); Goblin Piker; Wind Drake", "Serra Angel", step="upkeep", **more
    )
    t.until("main", active=0)
    t.cast("Lightning Bolt", "p1")
    assert t.life() == [20, 15, 20]
    t.cast("Shock", "Serra Angel")
    assert dead(t, 1) == [["Serra Angel"]]
    t.cast("Shock", "p2", by=1)
    assert t.life() == [20, 15, 18]
    t.attacks({"Goblin Piker": "p2", "Wind Drake": "p1"})
    assert t.life() == [20, 13, 14]
    t = game(h0="The Flame of Keld; Shock; Squire")
    t.cast("The Flame of Keld")
    assert (t.names("hand"), dead(t, 0)) == ([], [["Shock", "Squire"]])


def test_blizzard_specter() -> None:
    t = game("Blizzard Specter", "", "Squire; Mind Stone", h2="Shock")
    t.attacks({"Blizzard Specter": "p2"}, "mode 1", "2:Mind Stone")
    assert t.names("hand", 2) == ["Mind Stone", "Shock"]
    t = game("Blizzard Specter", "", "Squire; Mind Stone", h2="Shock")
    t.attacks({"Blizzard Specter": "p2"}, "mode 2")
    assert dead(t, 2) == [["Shock"]]


def test_frantic_search() -> None:
    t = game(h0="Frantic Search; Squire", l0="Shock; Ornithopter", a0=["Island"] * 3)
    t.cast("Frantic Search", "Squire", "Shock", "Island", "Island", "Island")
    assert t.names("hand") == ["Ornithopter"]
    assert not any(o["tapped"] for o in t.zone(0, "board"))


# ---- Cards drawn ----


def test_zhang_liao_and_fungal_shambler() -> None:
    t = game("Zhang Liao, Hero of Hefei", h1="Shock", h2="Shock")
    t.attacks({"Zhang Liao, Hero of Hefei": "p2"})
    assert t.sizes("hand") == [0, 1, 0]
    t = game("Fungal Shambler", "Squire", h1="Shock", h2="Shock")
    t.attacks({"Fungal Shambler": "p1"}, blocks={"Squire": "Fungal Shambler"})
    assert t.sizes("hand") == [1, 0, 1]


def test_the_modern_age() -> None:
    t = game(h0="The Modern Age; Squire", l0="Shock; Hill Giant; Ornithopter; Mind Stone; Shock")
    t.cast("The Modern Age", "Shock")
    # Drawn: Hill Giant for the turn, and Ornithopter.
    t.until("main", "Squire", active=0)
    t.until("main", active=0)
    assert "Vector Glider" in t.names()
    assert dead(t, 0) == [["Shock", "Squire"]]


def test_canoptek_spyder() -> None:
    t = game(
        "Canoptek Spyder", h0="Ornithopter; Mind Stone; Smuggler's Copter; Squire", h1="Ornithopter"
    )
    for name, n in (("Mind Stone", 3), ("Squire", 2), ("Ornithopter", 2), ("Smuggler's Copter", 2)):
        t.cast(name)
        assert t.sizes("hand")[0] == n


def test_tymna() -> None:
    board = "Tymna the Weaver; Hill Giant; Squire"
    t = game(board, "", "Ornithopter")
    t.attacks({"Tymna the Weaver": "p1", "Hill Giant": "p2", "Squire": "p1"}, "yes")
    # Two opponents, however many creatures; 2 gained from lifelink.
    assert (t.life(), t.sizes("hand")) == ([20, 17, 17], [2, 0, 0])
    t = game(board, "", "Ornithopter")
    t.attacks({"Hill Giant": "p2"}, blocks={"Ornithopter": "Hill Giant"})
    assert (t.life(), t.sizes("hand")) == ([20, 20, 20], [0, 0, 0])


def test_curse_of_verbosity() -> None:
    t = game("Hill Giant", "Squire; Hill Giant", h0="Curse of Verbosity")
    t.cast("Curse of Verbosity", "p2")
    t.until("main", active=1)
    before = t.sizes("hand")
    t.attacks({"Squire": "p2", "p1 Hill Giant": "p2"})
    assert [a - b for a, b in zip(t.sizes("hand"), before, strict=True)] == [1, 1, 0]
    # I attack that player, and draw one only: I'm not an opponent of myself.
    t.until("main", active=0)
    before = t.sizes("hand")
    t.attacks({"Hill Giant": "p2"})
    assert [a - b for a, b in zip(t.sizes("hand"), before, strict=True)] == [1, 0, 0]


def test_tippy_toe() -> None:
    t = game("Tippy-Toe, Terrific Partner", h0="Dragon Fodder; Healing Salve", h1="Dragon Fodder")
    t.cast("Dragon Fodder")
    assert (t.names().count("Food"), t.names().count("Goblin")) == (1, 2)
    t.until("upkeep", active=1)
    assert t.sizes("hand")[0] == 1
    t = game("Tippy-Toe, Terrific Partner", h0="Healing Salve")
    t.cast("Healing Salve", "mode 1", "p0")
    t.until("upkeep", active=1)
    assert t.sizes("hand")[0] == 1


def test_kili() -> None:
    board = "Kíli the Resourceful; Squire; Mind Stone; Ornithopter"
    t = game(board, h0="Bonesplitter; Greatsword", h1="Bonesplitter", a0=["Mountain"] * 4)
    t.cast("Bonesplitter")
    assert t.sizes("hand")[0] == 2
    t.cast("Greatsword")
    assert t.sizes("hand")[0] == 1


def test_secrets_of_the_dead() -> None:
    t = game("Secrets of the Dead", h0="Shock", g0="Think Twice; Faithless Looting", l0="Squire")
    t.cast("Shock", "p1")
    assert t.sizes("hand")[0] == 0
    t.cast("Think Twice")
    assert t.sizes("hand")[0] == 2


# ---- Played from elsewhere ----


def test_bolass_citadel() -> None:
    t = game("Bolas's Citadel", l0="Hill Giant; Forest; Shock; Squire", a0=[])
    t.cast("Hill Giant")
    assert (t.life()[0], t.names()) == (16, ["Bolas's Citadel", "Hill Giant"])
    t.land("Forest")
    t.cast("Shock", "p1")
    assert t.life() == [15, 18, 20]
    assert not can(t, "activate", "Bolas's Citadel")
    t = game("Bolas's Citadel; " + "; ".join(["Ornithopter"] * 10), a0=[])
    t.activate("Bolas's Citadel")
    # It can be one of the ten itself; then one Ornithopter stays.
    assert (t.life(), len(t.names())) == ([20, 10, 10], 1)
    # Too little life.
    t = game("Bolas's Citadel", l0="Hill Giant", a0=[], f0=3)
    assert not can(t, "cast", "Hill Giant")


def test_forgotten_cellar() -> None:
    t = game("Squire", h0="Walk-In Closet; Shock", g0="Shock; Forest; Ornithopter")
    t.cast("Forgotten Cellar")
    assert not can(t, "play", "Forest")
    t.cast("Ornithopter")
    t.cast("Shock", "Squire")
    t.cast("Shock", "p1")
    assert dead(t, 0) == [[]]
    assert t.names("exile") == ["Shock", "Shock", "Squire"]
    t = game(h0="Walk-In Closet", g0="Shock; Forest")
    t.cast("Walk-In Closet")
    assert not can(t, "cast", "Shock")
    t.land("Forest")


@pytest.mark.parametrize(
    ("card", "may", "may_not"),
    [
        ("Benjamin Sisko, Besieged", ["Hill Giant"], ["Shock", "Mind Stone"]),
        ("Glarb, Calamity's Augur", ["Hill Giant", "Wrath of God"], ["Squire", "Shock"]),
        ("Precognition Field", ["Shock", "Wrath of God"], ["Squire", "Mind Stone"]),
    ],
)
def test_from_the_top(card: str, may: list[str], may_not: list[str]) -> None:
    for name in [*may, *may_not]:
        t = game(card, l0=name + "; Forest")
        assert can(t, "cast", name) == (name in may)
    t = game(card, l0="Forest")
    assert can(t, "play", "Forest") == (card != "Precognition Field")
    t = game(card, l0="Squire; Forest", l1="Hill Giant; Shock")
    assert not can(t, "cast", "Hill Giant")


def test_nightveil_specter() -> None:
    t = game("Nightveil Specter", l1="Forest", l2="Shock; Squire")
    t.attacks({"Nightveil Specter": "p1"})
    t.land("Forest")
    t.until("main", active=0)
    t.attacks({"Nightveil Specter": "p2"})
    t.cast("Squire")
    assert t.names() == ["Nightveil Specter", "Squire"]
    # Only those exiled with it.
    t = game("Nightveil Specter", x1="Squire")
    assert not can(t, "cast", "Squire")


def test_kheru_mind_eater() -> None:
    t = game("Kheru Mind-Eater", "Squire", h1="Hill Giant; Shock", h2="Forest")
    t.attacks({"Kheru Mind-Eater": "p1"}, "1:Shock")
    assert (t.names("hand", 1), t.sizes("exile")) == (["Hill Giant"], [0, 1, 0])
    t.cast("Shock", "p2")
    assert t.life()[2] == 18
    t.until("main", active=0)
    t.attacks({"Kheru Mind-Eater": "p2"}, "Forest")
    t.land("Forest")


def test_psychic_theft() -> None:
    t = game(h0="Psychic Theft", h2="Shock; Divination; Squire")
    t.cast("Psychic Theft", "p2", "Shock")
    assert "Squire" not in t.asked[-1]
    t.cast("Shock", "p1")
    t.until("upkeep", active=1)
    assert (t.life(), dead(t, 2)) == ([20, 18, 20], [["Shock"]])
    t = game(h0="Psychic Theft", h2="Shock; Divination; Squire")
    t.cast("Psychic Theft", "p2", "Shock")
    t.until("upkeep", active=1)
    assert t.names("hand", 2) == ["Divination", "Shock", "Squire"]


def test_hellcarver_demon() -> None:
    library = "Shock; Squire; Forest; Hill Giant; Divination; Mind Stone; Serra Angel"
    t = game("Hellcarver Demon; Ornithopter", h0="Shock; Island", l0=library)
    t.attacks({"Hellcarver Demon": "p1"}, "Squire", "Shock", "p2")
    assert t.sizes("board")[0] == 2
    assert t.names() == ["Hellcarver Demon", "Squire"]
    assert "Shock" in dead(t, 0)[0]
    assert t.names("exile") == ["Divination", "Hill Giant", "Mind Stone"]
    assert t.life() == [20, 14, 18]


def test_fevered_suspicion() -> None:
    t = game(h0="Fevered Suspicion", l1="Forest; Squire; Shock", l2="Shock; Mind Stone")
    t.cast("Fevered Suspicion", "Squire", "Shock", "p1")
    assert (t.names(), t.life()) == (["Squire"], [20, 18, 20])
    # Each its own cards only down to the first one that's no land.
    assert t.sizes("library") == [20, 21, 21]
    # The next time there are only lands.
    t.until("draw", "Fevered Suspicion", active=0)
    assert t.sizes("library") == [19, 0, 0]


def test_wildfire_devils() -> None:
    t = game(h0="Wildfire Devils", g0="Shock; Squire", g1="Shock", g2="Shock")
    t.cast("Wildfire Devils", "Shock", "Shock", "p1")
    assert (t.life(), sum(t.sizes("exile"))) == ([20, 18, 20], 1)
    t = game(h0="Wildfire Devils", g0="Squire", g1="Squire", g2="Squire")
    t.cast("Wildfire Devils")
    assert t.sizes("exile") == [0, 0, 0]


def test_oblivion_sower() -> None:
    """On being cast, and also lands exiled before, by whatever. One that they don't own stays."""
    t = game(
        h0="Oblivion Sower", l1="Forest; Shock; Island; Squire; Swamp", x1="Plains", x2="Mountain"
    )
    t.cast("Oblivion Sower", "p1", "Forest", "Plains", "Island", hold=False)
    assert t.sizes("library")[1] == 21
    assert t.names("exile", 1) == ["Shock", "Squire"]
    assert t.sizes("exile") == [0, 2, 1]
    assert t.sizes("board")[0] == len(LANDS) + 4


# ---- More cards exiled ----


def test_strategic_betrayal() -> None:
    t = game(
        "Squire",
        "Hill Giant; Squire; Mind Stone",
        g1="Shock; Divination",
        g2="Shock",
        h0="Strategic Betrayal",
    )
    t.cast("Strategic Betrayal", "p1", "1:Squire")
    assert t.names("exile", 1) == ["Divination", "Shock", "Squire"]
    assert dead(t, 1, 2) == [[], ["Shock"]]
    # Without a creature, the graveyard still is.
    t = game("", "Mind Stone", g1="Shock", h0="Strategic Betrayal")
    t.cast("Strategic Betrayal", "p1")
    assert t.names("exile", 1) == ["Shock"]


def test_identity_crisis() -> None:
    t = game("", h0="Identity Crisis", h2="Shock; Squire", g2="Forest; Mind Stone", h1="Shock")
    t.cast("Identity Crisis", "p2")
    assert (t.sizes("exile"), t.sizes("hand")) == ([0, 0, 4], [0, 1, 0])


def test_deicide() -> None:
    god = "Heliod, God of the Sun"
    more: dict[str, Any] = {"h1": f"{god}; Shock", "l1": f"Squire; {god}", "g1": god, "h2": god}
    t = game("", f"{god}; Pacifism (on {god})", h0="Deicide", **more)
    t.cast("Deicide", god, god, god, god)
    assert t.names("exile", 1) == [god] * 4
    assert (t.names("hand", 1), t.names("hand", 2)) == (["Shock"], [god])
    t = game("", f"{god}; Mana Breach", h0="Deicide", h1="Mana Breach")
    t.cast("Deicide", "Mana Breach")
    assert t.names("exile", 1) == ["Mana Breach"]


@pytest.mark.parametrize("spell", ["Blot Out", "End of the Hunt"])
def test_greatest_mana_value(spell: str) -> None:
    t = game(
        "Serra Angel", "Jace Beleren; Squire; Gray Ogre; Bolas's Citadel", "Serra Angel", h0=spell
    )
    t.cast(spell, "p1", "1:Gray Ogre")
    assert "Squire" not in t.asked[-1]
    assert t.names("exile", 1) == ["Gray Ogre"]


def test_each_exiles_from_the_hand() -> None:
    more: dict[str, Any] = {"h1": "Shock; Squire; Mind Stone", "h2": "Squire"}
    t = game("Ornithopter", h0="Mind Swords; Shock; Divination; Squire", a0=["Swamp"], **more)
    t.cast("Mind Swords", "0:Shock", "0:Squire", "1:Shock", "1:Mind Stone")
    assert t.names("exile") == ["Shock", "Squire"]
    assert (t.names("exile", 1), t.names("exile", 2)) == (["Mind Stone", "Shock"], ["Squire"])
    t = game("Ornithopter", h0="Mind Swords", a0=["Mountain"] * 1)
    assert not can(t, "cast", "Mind Swords")
    t = game(h0="Yarok's Fenlurker; Shock", **more)
    t.cast("Yarok's Fenlurker", "1:Shock")
    assert t.sizes("exile") == [0, 1, 1]
    t = game("Squire", h0="Mindleech Ghoul", **more)
    t.cast("Mindleech Ghoul", "Squire", "1:Shock")
    assert (t.sizes("exile"), dead(t, 0)) == ([0, 1, 1], [["Squire"]])
    t = game("Squire", h0="Mindleech Ghoul", **more)
    t.cast("Mindleech Ghoul", "no")
    assert t.sizes("exile") == [0, 0, 0]


def test_cards_of_libraries_exiled() -> None:
    t = game("Raven Guild Master", l1="Squire")
    t.attacks({"Raven Guild Master": "p2"})
    assert (t.sizes("exile"), t.sizes("library")) == ([0, 0, 10], [20, 21, 10])
    t = game("Fathom Feeder")
    t.activate("Fathom Feeder")
    assert (t.sizes("exile"), t.sizes("hand")) == ([0, 1, 1], [1, 0, 0])
    t = game("Thought Harvester", h0="Mind Stone; Shock", h1="Mind Stone")
    t.cast("Mind Stone", "p2")
    t.cast("Shock", "p1")
    assert t.sizes("exile") == [0, 0, 1]


def test_sire_of_stagnation() -> None:
    t = game("Sire of Stagnation", h0="Forest", h2="Forest", l2="Squire; Shock; Mind Stone")
    t.land("Forest")
    assert t.sizes("exile") == [0, 0, 0]
    t.until("main", active=2)
    t.land("Forest", by=2)
    # The Squire was drawn for the turn.
    assert (t.names("exile", 2), t.sizes("hand")[0]) == (["Mind Stone", "Shock"], 2)


def test_gloom_surgeon() -> None:
    t = game("Gloom Surgeon", "Hill Giant; Squire", h1="Shock", active=1)
    t.attacks({"Hill Giant": "p0"}, blocks={"Gloom Surgeon": "Hill Giant"})
    assert (t.names(), t.sizes("exile")) == (["Gloom Surgeon"], [3, 0, 0])
    t.cast("Shock", "Gloom Surgeon", by=1)
    assert (t.names(), t.sizes("exile")) == ([], [3, 0, 0])


def test_circu() -> None:
    more: dict[str, Any] = {
        "h1": "Shock; Squire",
        "h2": "Shock",
        "l1": "Shock; Squire",
        "a1": LANDS,
        "a2": LANDS,
    }
    t = game("Circu, Dimir Lobotomist", h0="Wind Drake; Shock; Shock; Doom Blade", **more)
    t.cast("Shock", "p1")
    assert t.sizes("exile") == [0, 0, 0]
    t.cast("Wind Drake", "p1")
    assert t.names("exile", 1) == ["Shock"]
    # It says my opponents.
    t.cast("Shock", "p1")
    assert not can(t, "cast", "Shock", who=1)
    assert not can(t, "cast", "Shock", who=2)
    t.until("main", active=1)
    assert can(t, "cast", "Squire", who=1)
    t = game("Circu, Dimir Lobotomist", h0="Wind Drake; Shock", x1="Shock", **more)
    t.cast("Wind Drake", "p2")
    assert can(t, "cast", "Shock", who=1)


# ---- What was in doubt when reading ----


def test_kellan_the_kid() -> None:
    hand = "Runeclaw Bear; Mind Stone; Hill Giant; Shock; Forest"
    t = game("Kellan, the Kid", h0=hand, g0="Think Twice")
    t.cast("Think Twice", "Mind Stone")
    assert "Hill Giant" not in t.asked[0]
    assert "Shock" not in t.asked[0]
    assert not any("ChooseObjects" in a for a in t.asked)
    t = game("Kellan, the Kid", h0=hand, g0="Think Twice")
    before = t.sizes("board")[0]
    t.cast("Think Twice", "none", "Forest")
    assert t.sizes("board")[0] == before + 1
    t = game("Kellan, the Kid", h0="Think Twice; Mind Stone")
    t.cast("Think Twice")
    assert t.asked == []


def test_celestial_gatekeeper() -> None:
    """It can be a target itself, but is exiled before that."""
    cleric = "Qarsi High Priest"
    t = game("Celestial Gatekeeper", h0="Shock; Shock", g0=f"{cleric}; Hill Giant; Ornithopter")
    t.cast("Shock", "Celestial Gatekeeper", "Celestial Gatekeeper", cleric)
    assert "Hill Giant" not in t.asked[-1]
    assert t.names("exile") == ["Celestial Gatekeeper"]
    assert t.names() == [cleric]


def test_asgardian_inspiration() -> None:
    more: dict[str, Any] = {"g0": "Asgardian Inspiration", "h0": "Shock; Lightning Bolt; Shock"}
    more["a0"] = ["Mountain"] * 6
    t = game("Hill Giant", **more)
    t.cast("Shock", "p0")
    assert t.asked[1:] == []
    t.attacks({"Hill Giant": "p1"})
    assert dead(t, 0) == [["Asgardian Inspiration", "Shock"]]
    t.cast("Lightning Bolt", "p2", "yes")
    assert "Asgardian Inspiration" in t.names("hand")
    t = game("Hill Giant", h0="Asgardian Inspiration", l0="Squire", h1="Shock")
    t.cast("Asgardian Inspiration")
    t.cast("Squire")
    t = game("Hill Giant", **more, h1="Shock")
    t.cast("Shock", "p2", by=1)
    assert dead(t, 0) == [["Asgardian Inspiration"]]


def test_dream_halls() -> None:
    t = game(
        "Dream Halls",
        h0="Serra Angel; Squire; Hill Giant",
        h1="Shock; Hill Giant; Squire",
        a0=[],
        a1=[],
    )
    t.cast("Serra Angel")
    assert dead(t, 0) == [["Squire"]]
    # Nothing white is left, and a colorless card shares none.
    assert not can(t, "cast", "Hill Giant")
    t.cast("Shock", "p2", by=1)
    assert (t.life(), dead(t, 1)) == ([20, 20, 18], [["Hill Giant", "Shock"]])
    t = game("Dream Halls", h0="Mind Stone; Ornithopter; Sol Ring", a0=[])
    assert not can(t, "cast", "Mind Stone")


def test_holy_avenger() -> None:
    t = game("Hill Giant; Holy Avenger (on Hill Giant)", h0="Holy Strength; Pacifism; Mind Stone")
    t.attacks({"Hill Giant": "p1"}, "Holy Strength", "none")
    assert t.size("Hill Giant") == (4, 5)
    assert t.names() == ["Hill Giant", "Holy Avenger", "Holy Strength"]
    assert "Mind Stone" not in "".join(t.asked)
    # Three, and then four with the Aura.
    assert t.life() == [20, 13, 20]


def test_cosmic_intervention() -> None:
    t = game(
        "Hill Giant; Squire; Mind Stone", "Ornithopter", h0="Cosmic Intervention; Pyroclasm; Shock"
    )
    t.cast("Cosmic Intervention")
    t.cast("Pyroclasm")
    assert (t.names("exile"), dead(t, 1)) == (["Squire"], [["Ornithopter"]])
    t.cast("Shock", "Hill Giant")
    assert t.names("exile") == ["Hill Giant", "Squire"]
    t.until("upkeep", active=1)
    assert t.names() == ["Hill Giant", "Mind Stone", "Squire"]
    # This turn only.
    t = game("Squire", h0="Cosmic Intervention", h1="Shock")
    t.cast("Cosmic Intervention")
    t.until("main", active=1)
    t.cast("Shock", "Squire", by=1)
    t.until("main", active=2)
    assert "Squire" in dead(t, 0)[0]


def test_back_for_seconds() -> None:
    grave = "Hill Giant; Serra Angel; Squire; Shock"
    t = game("Mind Stone; Squire", h0="Back for Seconds", g0=grave)
    t.cast("Back for Seconds", KICKED, "Hill Giant", "Serra Angel", "Hill Giant")
    assert (t.names(), t.names("hand")) == (["Hill Giant", "Squire"], ["Serra Angel"])
    # Serra Angel costs too much.
    assert "Serra Angel" not in t.asked[-1]
    t = game("Squire", h0="Back for Seconds", g0=grave)
    t.cast("Back for Seconds", "Hill Giant", "Serra Angel")
    assert (t.names(), t.names("hand")) == (["Squire"], ["Hill Giant", "Serra Angel"])
    assert "Shock" not in "".join(t.asked)


def test_exterminator_magmarch() -> None:
    board = "Exterminator Magmarch; Squire"
    t = game(board, "Hill Giant", "Runeclaw Bear; Mind Stone; Squire", h0="Lightning Bolt")
    t.cast("Lightning Bolt", "Hill Giant", "Runeclaw Bear")
    assert dead(t, 1, 2) == [["Hill Giant"], ["Runeclaw Bear"]]
    assert "Mind Stone" not in t.asked[-1]
    # Nobody else has one it could target.
    t = game(board, "Hill Giant", "Mind Stone", h0="Lightning Bolt; Shock; Shock")
    t.cast("Lightning Bolt", "Hill Giant")
    assert (dead(t, 1), t.names("board", 2)) == ([["Hill Giant"]], ["Mind Stone"])
    # At a player, or at something of mine.
    t = game(board, "Hill Giant", "Runeclaw Bear", h0="Lightning Bolt; Shock")
    t.cast("Lightning Bolt", "p1")
    t.cast("Shock", "Squire")
    assert dead(t, 1, 2) == [[], []]


def test_oversimplify() -> None:
    t = game("Hill Giant; Serra Angel", "Squire", "Mind Stone", h0="Oversimplify")
    t.cast("Oversimplify")
    assert t.sizes("exile") == [2, 1, 0]
    assert t.names("board", 1) == ["Fractal"]
    assert [[o["counters"] for o in t.zone(p, "board") if o["token"]] for p in range(3)] == [
        [{"+1/+1": 7}],
        [{"+1/+1": 1}],
        [],
    ]


def test_ian_malcolm() -> None:
    t = game(
        "Ian Malcolm, Chaotician",
        h0="Divination",
        l0="Shock; Squire; Hill Giant",
        h1="Divination",
        l1="Ornithopter; Mind Stone; Shock; Mountain",
    )
    t.cast("Divination")
    assert t.names("exile") == ["Hill Giant"]
    # Mine, so I can't, and others only during their own turn.
    assert not can(t, "cast", "Hill Giant")
    assert not can(t, "cast", "Hill Giant", who=1)
    t.until("main", active=1)
    assert can(t, "cast", "Hill Giant", who=1)
    t.cast("Hill Giant", by=1)
    assert t.names("board", 1) == ["Hill Giant"]


def test_whirlpool_drake() -> None:
    t = game(h0="Whirlpool Drake; Shock; Squire", l0="Mind Stone")
    t.cast("Whirlpool Drake")
    assert (t.sizes("hand")[0], t.sizes("library")[0]) == (2, 21)
    t = game("Whirlpool Drake", h0="Shock")
    t.cast("Shock", "Whirlpool Drake")
    assert t.sizes("hand")[0] == 0


# ---- Each player may ----


def test_each_player_may_put_one() -> None:
    hands: dict[str, Any] = {
        "h1": "Hill Giant; Shock; Isamaru, Hound of Konda",
        "h2": "Mind Stone; Squire",
    }
    t = game(h0="Show and Tell; Serra Angel; Lightning Bolt", **hands)
    t.cast("Show and Tell", "0:Serra Angel", "1:Hill Giant", "2:Mind Stone")
    assert [t.names("board", p) for p in range(3)] == [
        ["Serra Angel"],
        ["Hill Giant"],
        ["Mind Stone"],
    ]
    assert "Shock" not in "".join(t.asked)
    t = game(h0="Hunted Wumpus; Squire", **hands)
    t.cast("Hunted Wumpus", "1:Hill Giant", "2:Squire")
    assert [t.names("board", p) for p in range(3)] == [
        ["Hunted Wumpus"],
        ["Hill Giant"],
        ["Squire"],
    ]
    t = game(h0="Iwamori of the Open Fist", **hands)
    t.cast("Iwamori of the Open Fist", "Isamaru, Hound of Konda")
    assert "Hill Giant" not in "".join(t.asked)
    assert [len(t.names("board", p)) for p in range(3)] == [1, 1, 0]
    t = game(h0="Tempting Wurm", **hands)
    t.cast("Tempting Wurm", "1:Hill Giant", "1:Isamaru, Hound of Konda", "2:Mind Stone", "2:Squire")
    assert t.sizes("hand") == [0, 1, 0]
    t = game(h0="Enslaved Horror", g0="Squire", g1="Hill Giant; Shock; Squire", g2="Squire")
    t.cast("Enslaved Horror", "1:Hill Giant", "2:Squire")
    assert [t.names("board", p) for p in range(3)] == [
        ["Enslaved Horror"],
        ["Hill Giant"],
        ["Squire"],
    ]


def test_shivan_wumpus() -> None:
    t = game(h0="Shivan Wumpus")
    before = t.sizes("board")
    t.cast("Shivan Wumpus", "0:no", "1:yes", "2:no")
    after = t.sizes("board")
    assert (t.names(), before[1] - after[1], before[2] - after[2]) == ([], 1, 0)
    assert t.sizes("library")[0] == 21
    t = game(h0="Shivan Wumpus")
    t.cast("Shivan Wumpus", "0:no", "1:no", "2:no")
    assert t.names() == ["Shivan Wumpus"]


def test_curfew_and_augermage() -> None:
    t = game("Squire; Mind Stone", "Hill Giant; Ornithopter", "Serra Angel", h0="Curfew")
    t.cast("Curfew", "1:Ornithopter")
    assert [t.names("hand", p) for p in range(3)] == [["Squire"], ["Ornithopter"], ["Serra Angel"]]
    t = game(
        "Sadistic Augermage",
        h0="Shock; Lightning Bolt; Squire",
        h1="Shock; Hill Giant",
        h2="Squire",
    )
    t.cast("Shock", "Sadistic Augermage", "0:Squire", "1:Hill Giant")
    assert [t.names("hand", p) for p in range(3)] == [["Lightning Bolt"], ["Shock"], []]
    assert t.sizes("library") == [21, 21, 21]


@pytest.mark.parametrize("card", ["Raphael's Technique", "Ruin Grinder", "Variable Chaser"])
def test_each_may_discard_and_draw_seven(card: str) -> None:
    hands: dict[str, Any] = {"h1": "Shock; Squire", "h2": "Shock; Squire"}
    picks = ["0:yes", "1:no", "2:yes"]
    if card == "Ruin Grinder":
        t = game(card, h0="Murder; Shock", **hands)
        t.cast("Murder", card, *picks)
    elif card == "Variable Chaser":
        t = game(card, h0="Shock", **hands)
        t = game(h0=f"{card}; Shock", **hands, a0=["Island"] * 9)
        t.cast(card)
        t.cast("Arc of Fortune", *picks)
    else:
        t = game(h0=f"{card}; Shock", **hands)
        t.cast(card, *picks)
    assert (t.sizes("hand"), dead(t, 1, 2)) == ([7, 2, 7], [[], ["Shock", "Squire"]])


def test_indentured_djinn() -> None:
    t = game(h0="Indentured Djinn")
    t.cast("Indentured Djinn", "1:3", "2:0")
    assert t.sizes("hand") == [0, 3, 0]


def test_tales_of_the_ancestors() -> None:
    t = game(h0="Tales of the Ancestors; Shock", h1="Shock; Squire; Shock; Squire", h2="")
    t.cast("Tales of the Ancestors")
    assert t.sizes("hand") == [4, 4, 4]


# ---- Spells or permanents ----


@pytest.mark.parametrize("card", ["Swat Away", "Sudden Setback"])
def test_top_or_bottom(card: str) -> None:
    for choice, on_top in (("yes", True), ("no", False)):
        t = game("", "Hill Giant", h0=card, l1="Squire")
        t.cast(card, "Hill Giant", f"1:{choice}")
        assert t.sizes("library")[1] == 22
        t.until("main", active=1)
        assert t.names("hand", 1) == (["Hill Giant"] if on_top else ["Squire"])
    t = game(h0=card, h1="Hill Giant", active=1)
    t.cast("Hill Giant", by=1, hold=True)
    t.cast(card, "Hill Giant", "1:yes")
    assert (t.names("board", 1), t.names("hand", 1), t.sizes("library")[1]) == ([], [], 21)


def test_swat_away_costs_less() -> None:
    """Only while a creature attacks me."""
    for whom in ("p0", "p2"):
        t = game("", "Hill Giant", h0="Swat Away", a0=["Island"] * 3, active=1)
        assert not can(t, "cast", "Swat Away")
        t = game("", "Hill Giant", h0="Swat Away", a0=["Island"] * 3, active=1)
        declared(t, {"Hill Giant": whom})
        assert can(t, "cast", "Swat Away") == (whom == "p0")


def test_venser_shaper_savant() -> None:
    t = game("", "Forest", h0="Venser, Shaper Savant", h1="Hill Giant", active=1)
    t.cast("Hill Giant", by=1, hold=True)
    t.cast("Venser, Shaper Savant", "Hill Giant")
    assert (t.names("board", 1), t.names("hand", 1)) == ([], ["Hill Giant"])


def test_builders_bane() -> None:
    t = game("Mind Stone", "Sol Ring; Ornithopter", "Darksteel Ingot; Squire", h0="Builder's Bane")
    t.cast("Builder's Bane", "4", "Mind Stone", "Sol Ring", "Ornithopter", "Darksteel Ingot")
    assert t.life() == [19, 18, 20]


def test_friendly_fire() -> None:
    t = game("", "Serra Angel", h0="Friendly Fire", h1="Hill Giant", h2="Shock")
    t.cast("Friendly Fire", "Serra Angel")
    assert (t.life(), t.names("board", 1)) == ([20, 16, 20], [])
    t = game("", "Serra Angel", h0="Friendly Fire", h2="Shock")
    t.cast("Friendly Fire", "Serra Angel")
    assert (t.life(), t.names("board", 1)) == ([20, 20, 20], ["Serra Angel"])


def test_ravenous_trap() -> None:
    more: dict[str, Any] = {"h0": "Ravenous Trap", "a0": [], "g1": "Squire"}
    t = game("", "Squire; Ornithopter; Llanowar Elves", h2="Pyroclasm", active=2, **more)
    t.cast("Pyroclasm", by=2)
    t.cast("Ravenous Trap", "p1")
    assert (dead(t, 1), t.sizes("exile")) == ([[]], [0, 4, 0])
    # Three in all, but two of one opponent.
    t = game("", "Squire; Ornithopter", "Llanowar Elves", h2="Pyroclasm", active=2, **more)
    t.cast("Pyroclasm", by=2)
    assert not can(t, "cast", "Ravenous Trap")


def test_lightning_phoenix() -> None:
    t = game(g0="Lightning Phoenix", h0="Lightning Bolt", a0=["Mountain"] * 2)
    t.cast("Lightning Bolt", "p2")
    t.until("upkeep", "yes", active=1)
    assert t.names() == ["Lightning Phoenix"]
    t = game(g0="Lightning Phoenix", h0="Shock; Shock", a0=["Mountain"] * 3)
    t.cast("Shock", "p2")
    t.cast("Shock", "p1")
    t.until("upkeep", active=1)
    assert t.names() == []


def test_councils_deliberation() -> None:
    more: dict[str, Any] = {"g0": "Council's Deliberation", "h0": "Preordain"}
    t = game(**more, a0=["Island"] * 2)
    t.cast("Preordain", "yes")
    assert (t.sizes("hand")[0], t.names("exile")) == (2, ["Council's Deliberation"])
    t = game("Sol Ring", g0="Council's Deliberation", h0="Magma Jet", a0=["Mountain"] * 3)
    t.cast("Magma Jet", "p1")
    assert t.names("exile") == []


# ---- A card chosen from a hand ----


@pytest.mark.parametrize(
    ("card", "picks", "discarded", "not_offered"),
    [
        ("Extortion", ["p1", "Shock", "Cancel"], ["Cancel", "Shock"], []),
        ("Inquisition of Kozilek", ["p1", "Shock"], ["Shock"], ["Forest", "Serra Angel"]),
        ("Mind Warp", ["2", "p1", "Serra Angel", "Shock"], ["Serra Angel", "Shock"], []),
        ("Venarian Glimmer", ["1", "p1", "Shock"], ["Shock"], ["Forest", "Serra Angel", "Cancel"]),
        ("Trapfinder's Trick", ["p1"], ["Archive Trap"], []),
        ("Persecute", ["p1", "u"], ["Archive Trap", "Cancel"], []),
        ("Sirocco", ["p1", "1:yes", "1:no"], [], []),
    ],
)
def test_from_their_hand(
    card: str, picks: list[str], discarded: list[str], not_offered: list[str]
) -> None:
    hand = "Shock; Forest; Serra Angel; Cancel; Archive Trap"
    t = game(h0=card, h1=hand, h2="Shock; Archive Trap; Cancel")
    t.cast(card, *picks)
    asked = t.asked[-1].split(": ", 1)[1].split("; ")
    assert not set(not_offered) & set(asked)
    if card == "Sirocco":
        # One for each: paid for once, and once not.
        assert (t.life(), len(dead(t, 1)[0])) == ([20, 16, 20], 1)
    else:
        assert dead(t, 1, 2) == [discarded, []]


def test_other_cards_from_a_hand() -> None:
    hand = "Shock; Hill Giant; Divination"
    t = game(h0="Abandon Hope; Squire; Ornithopter; Mind Stone", h1=hand)
    t.cast("Abandon Hope", "2", "p1", "Squire", "Ornithopter", "Shock", "Divination")
    assert dead(t, 0, 1) == [["Abandon Hope", "Ornithopter", "Squire"], ["Divination", "Shock"]]
    t = game("Seer's Vision; Thrull Surgeon", h1=hand, h2="Shock")
    t.activate("Seer's Vision", "p1", "Hill Giant")
    t.activate("Thrull Surgeon", "p1", "Shock")
    assert (dead(t, 1), t.names()) == ([["Hill Giant", "Shock"]], [])
    t = game("Seer's Vision; Thrull Surgeon", h1=hand, active=1)
    assert not can(t, "activate", "Seer's Vision")
    # A creature card at random.
    for active, may in ((0, True), (1, False)):
        t = game("Rag Man", h1=hand, a0=["Swamp"] * 3, active=active)
        assert can(t, "activate", "Rag Man") == may
    t = game("Rag Man", h1=hand, a0=["Swamp"] * 3)
    t.activate("Rag Man", "p1")
    assert dead(t, 1) == [["Hill Giant"]]


def test_leshracs_sigil() -> None:
    more: dict[str, Any] = {"h1": "Llanowar Elves; Shock; Squire", "a0": ["Swamp"] * 4, "active": 1}
    t = game("Leshrac's Sigil", **more)
    t.cast("Llanowar Elves", "0:yes", "0:Squire", by=1)
    assert dead(t, 1) == [["Squire"]]
    t.cast("Shock", "p0", by=1)
    assert len([a for a in t.asked if "MayPay" in a]) == 1
    assert can(t, "activate", "Leshrac's Sigil")
    t.activate("Leshrac's Sigil")
    assert t.names("hand") == ["Leshrac's Sigil"]


def test_wandering_eye() -> None:
    t = game("", "Wandering Eye", h0="Shock", h2="Squire")
    assert all(len(t.view(p)["players"][q]["hand"]) for p in range(3) for q in (0, 2))
    t = game("", "Seer's Vision", h0="Shock", h1="Mind Stone", h2="Squire")
    seen = [
        [len([c for c in t.view(p)["players"][q]["hand"] if c]) for q in range(3)] for p in (1, 2)
    ]
    assert seen == [[1, 1, 1], [1, 0, 1]]


def test_pulling_teeth_and_hellhole_rats() -> None:
    for top, n in (("Serra Angel", 2), ("Forest", 1)):
        t = game(h0="Pulling Teeth", l0=top, l1="Squire", l2="Squire", h2="Shock; Shock; Shock")
        t.cast("Pulling Teeth", "p2", "p1")
        assert t.sizes("hand") == [0, 0, 3 - n]
    t = game(h0="Hellhole Rats", h2="Serra Angel")
    t.cast("Hellhole Rats", "p2")
    assert (t.life(), dead(t, 2)) == ([20, 20, 15], [["Serra Angel"]])
    t = game(h0="Hellhole Rats", h1="Serra Angel")
    t.cast("Hellhole Rats", "p2")
    assert (t.life(), dead(t, 1)) == ([20, 20, 20], [[]])


def test_cabal_conditioning_and_hunters_feast() -> None:
    t = game(
        "Hill Giant; Squire",
        "Serra Angel",
        h0="Cabal Conditioning",
        h1="Shock; Shock",
        h2="; ".join(["Shock"] * 5),
    )
    t.cast("Cabal Conditioning", "p1", "p2")
    assert t.sizes("hand") == [0, 0, 1]
    t = game(h0="Hunters' Feast")
    t.cast("Hunters' Feast", "p0", "p2")
    assert t.life() == [26, 20, 26]


def test_borrowed_knowledge() -> None:
    more: dict[str, Any] = {
        "h0": "Borrowed Knowledge; Shock; Squire",
        "h2": "; ".join(["Shock"] * 5),
    }
    for mode, picks, n in (("mode 1", ["p2"], 5), ("mode 2", [], 2)):
        t = game(**more)
        t.cast("Borrowed Knowledge", mode, *picks)
        assert (t.sizes("hand")[0], len(dead(t, 0)[0])) == (n, 3)


def test_mind_roots() -> None:
    t = game(h0="Mind Roots", h1="Forest; Shock; Squire", h2="Forest")
    t.cast("Mind Roots", "p1", "1:Forest", "1:Shock", "0:Forest")
    assert (t.sizes("board"), dead(t, 1)) == ([len(LANDS) + 1, *t.sizes("board")[1:]], [["Shock"]])
    assert t.names("hand", 1) == ["Squire"]


def test_doomsday_specter() -> None:
    t = game("Wind Drake; Hill Giant", "Wind Drake", h0="Doomsday Specter")
    t.cast("Doomsday Specter", "Wind Drake")
    assert "Hill Giant" not in t.asked[-1]
    assert t.names("hand") == ["Wind Drake"]
    t = game("Doomsday Specter", h2="Shock; Squire")
    t.attacks({"Doomsday Specter": "p2"}, "0:Squire")
    assert t.names("hand", 2) == ["Shock"]


# ---- A name chosen ----


@pytest.mark.parametrize(
    "card",
    [
        "Lost Legacy",
        "Unmoored Ego",
        "Infinite Obliteration",
        "Memoricide",
        "Slaughter Games",
        "Stain the Mind",
    ],
)
def test_all_of_a_name(card: str) -> None:
    more: dict[str, Any] = {
        "h1": "Squire; Squire; Shock",
        "g1": "Squire; Shock",
        "l1": "Shock; Squire; Squire",
    }
    t = game("Squire", "Squire", h0=card, h2="Squire", **more)
    n = 4 if card == "Unmoored Ego" else 5
    t.cast(card, "p1", "Squire", *["Squire"] * n)
    assert (t.sizes("exile"), t.names("board", 1), t.names("hand", 2)) == (
        [0, n, 0],
        ["Squire"],
        ["Squire"],
    )
    # Whoever draws for them has a card for each from the hand.
    drawn = 2 if card in ("Lost Legacy", "Unmoored Ego") else 0
    if n == 5:
        assert t.sizes("hand")[1] == 1 + drawn


def test_dispossess() -> None:
    t = game("", h0="Dispossess", h1="Mind Stone; Shock", l1="Mind Stone", g1="Mind Stone")
    t.cast("Dispossess", "p1", "Mind Stone", *["Mind Stone"] * 3)
    assert t.names("exile", 1) == ["Mind Stone"] * 3


# ---- Four cards, two of them for me ----


def test_two_of_four() -> None:
    lands = "Forest; Island; Swamp; Mountain; Plains; Shock"
    four = ["0:Forest", "0:Island", "0:Swamp", "0:Mountain"]
    t = game(h0="Realms Uncharted", l0=lands)
    t.cast("Realms Uncharted", *four, "p2", "2:Forest", "2:Swamp")
    assert (t.sizes("hand"), t.sizes("graveyard")) == ([2, 0, 0], [3, 0, 0])
    t = game(h0="Elemental Teachings", l0=lands)
    before = t.sizes("board")[0]
    t.cast("Elemental Teachings", *four, "p2", "2:Forest", "2:Swamp")
    assert (t.sizes("board")[0], t.sizes("graveyard")) == (before + 2, [3, 0, 0])
    t = game(h0="Gifts Ungiven", l0="Shock; Squire; Mind Stone; Forest; Shock")
    t.cast(
        "Gifts Ungiven",
        "p1",
        "0:Shock",
        "0:Squire",
        "0:Mind Stone",
        "0:Forest",
        "1:Shock",
        "1:Squire",
    )
    assert t.names("hand") == ["Mind Stone"]
    assert (t.sizes("hand")[0], dead(t, 0)) == (2, [["Gifts Ungiven", "Shock", "Squire"]])


# ---- The top cards of a library ----


@pytest.mark.parametrize(
    ("card", "board", "yes", "no"),
    [
        ("Adventure Awaits", "", "Hill Giant", "Shock"),
        ("Rosecot Knight", "", "Mind Stone", "Shock"),
        ("Acclaimed Contender", "Rosecot Knight", "Bonesplitter", "Mind Stone"),
        ("Sandstalker Moloch", "", "", "Mind Stone"),
        ("Oath of Nissa", "", "Jace Beleren", "Shock"),
    ],
)
def test_one_of_the_top_cards(card: str, board: str, yes: str, no: str) -> None:
    t = game(board, h0=card, l0="; ".join(filter(None, [yes, no])))
    t.cast(card, *([yes] if yes else []))
    assert t.names("hand") == ([yes] if yes else [])
    assert no not in "".join(t.asked)
    if card == "Rosecot Knight":
        assert counters(t, card) == {}
    # Without one of those: a card is drawn, or it gets a counter.
    t = game(board, h0=card, l0=no)
    t.cast(card)
    if card == "Adventure Awaits":
        assert t.sizes("hand")[0] == 1
    if card == "Rosecot Knight":
        assert counters(t, card) == {"+1/+1": 1}


def test_sandstalker_moloch() -> None:
    for spell, may in (("Doom Blade", True), ("Shock", False)):
        t = game("Hill Giant", h0="Sandstalker Moloch", l0="Mind Stone; Shock", h1=spell)
        t.cast(spell, "Hill Giant", by=1)
        t.cast("Sandstalker Moloch", *(["Mind Stone"] if may else []))
        assert t.names("hand") == (["Mind Stone"] if may else [])


def test_acclaimed_contender_alone() -> None:
    t = game("Hill Giant", "Rosecot Knight", h0="Acclaimed Contender", l0="Bonesplitter")
    t.cast("Acclaimed Contender")
    assert t.asked == []


def test_other_top_cards() -> None:
    t = game("Stoneforge Acolyte; Hill Giant", l0="Bonesplitter; Mind Stone")
    assert not can(t, "activate", "Stoneforge Acolyte")
    t = game("Stoneforge Acolyte; Bala Ged Thief (sick)", l0="Bonesplitter; Mind Stone")
    t.activate("Stoneforge Acolyte", "Bonesplitter")
    assert "Mind Stone" not in t.asked[-1]
    assert (t.names("hand"), t.the("Bala Ged Thief")["tapped"]) == (["Bonesplitter"], True)
    t = game("Definitely Not a Turtle", h0="Shock", l0="Hill Giant; Forest")
    t.cast("Shock", "Definitely Not a Turtle", "Forest")
    assert "Hill Giant" not in t.asked[-1]
    assert t.sizes("hand")[0] == 1
    t = game("Icon of Ancestry", h0="Icon of Ancestry", l0="Hill Giant; Goblin Piker")
    t.cast("Icon of Ancestry", "Goblin")
    t = game(
        "Goblin Piker; Hill Giant",
        h0="Icon of Ancestry",
        l0="Hill Giant; Goblin Piker",
        a0=["Wastes"] * 6,
    )
    t.cast("Icon of Ancestry", "Goblin")
    t.activate("Icon of Ancestry", "Goblin Piker")
    assert "Hill Giant" not in t.asked[-1]
    assert (t.size("Goblin Piker"), t.size("Hill Giant")) == ((3, 2), (3, 3))


def test_heroes_podium() -> None:
    board = "Heroes' Podium; Isamaru, Hound of Konda; Tyrox, Saurid Tyrant; Hill Giant"
    t = game(
        board, "Shang-Chi, Master of Kung Fu", l0="Hill Giant; Circu, Dimir Lobotomist; Squire"
    )
    assert (t.size("Isamaru, Hound of Konda"), t.size("Tyrox, Saurid Tyrant")) == ((3, 3), (5, 2))
    assert (t.size("Hill Giant"), t.size("Shang-Chi, Master of Kung Fu")) == ((3, 3), (2, 2))
    t.activate("Heroes' Podium", "2", "Circu, Dimir Lobotomist")
    assert t.names("hand") == ["Circu, Dimir Lobotomist"]


def test_search_for_dagger() -> None:
    mine = side(
        "Search for Dagger; Isamaru, Hound of Konda (commander); Hill Giant",
        library="Tyrox, Saurid Tyrant; Squire",
    )
    t = Paying(mine, side(), side(), commander="Commander")
    t.attacks({"Hill Giant": "p1"})
    assert t.asked == []
    t = Paying(mine, side(), side(), commander="Commander")
    t.attacks({"Isamaru, Hound of Konda": "p1"}, "Tyrox, Saurid Tyrant")
    assert "Squire" not in t.asked[-1]
    assert t.names("hand") == ["Tyrox, Saurid Tyrant"]


def test_put_onto_the_battlefield_from_the_top() -> None:
    t = game("Kinnan, Bonder Prodigy", l0="Glory Seeker; Hill Giant; Shock")
    t.activate("Kinnan, Bonder Prodigy", "Hill Giant")
    assert "Glory Seeker" not in t.asked[-1]
    assert t.names() == ["Hill Giant", "Kinnan, Bonder Prodigy"]
    t = game(h0="Ureni of the Unwritten", l0="Dragon Hatchling; Hill Giant; Shivan Dragon")
    t.cast("Ureni of the Unwritten", "Shivan Dragon")
    assert "Hill Giant" not in t.asked[-1]
    assert t.names() == ["Shivan Dragon", "Ureni of the Unwritten"]
    t = game(h0="Michelangelo's Technique", l0="Serra Angel; Squire; Hill Giant; Shock")
    t.cast("Michelangelo's Technique", "Hill Giant", "Squire")
    assert t.names() == ["Hill Giant", "Squire"]
    t = game(
        "Smelting Vat; Bonesplitter; Mind Stone",
        l0="Mind Stone; Bonesplitter; Ornithopter; Sol Ring; Shock",
    )
    t.activate("Smelting Vat", "Mind Stone", "Bonesplitter", "Sol Ring")
    assert "Ornithopter" not in t.asked[-1]
    assert t.names() == ["Bonesplitter", "Bonesplitter", "Smelting Vat", "Sol Ring"]


# ---- Permission to play ----


def test_author_of_shadows() -> None:
    t = game(
        h0="Author of Shadows", g0="Shock", g1="Hill Giant; Forest", g2="Shock", a0=["Swamp"] * 9
    )
    t.cast("Author of Shadows", "Hill Giant")
    assert t.sizes("exile") == [0, 2, 1]
    assert not can(t, "cast", "Shock")
    t.cast("Hill Giant")
    assert t.names() == ["Author of Shadows", "Hill Giant"]


def test_shadow_of_the_enemy() -> None:
    t = game(h0="Shadow of the Enemy", g2="Hill Giant; Shock; Squire", a0=["Swamp"] * 12)
    t.cast("Shadow of the Enemy", "p2")
    assert (t.names("exile", 2), dead(t, 2)) == (["Hill Giant", "Squire"], [["Shock"]])
    t.cast("Hill Giant")
    t.until("main", active=0)
    t.cast("Squire")


@pytest.mark.parametrize(
    "card", ["Gonti, Canny Acquisitor", "Dream-Thief's Bandana", "Rogue Class"]
)
def test_the_top_card_of_their_library(card: str) -> None:
    lands = ["Wastes"] * 6 if card != "Rogue Class" else ["Island"] * 5 + ["Swamp"] * 5
    board = "Hill Giant; Squire; " + card + (" (on Hill Giant)" if "Bandana" in card else "")
    t = game(board, l1="Goblin Piker; Shock", l2="Runeclaw Bear", a0=lands)
    t.attacks({"Hill Giant": "p1", "Squire": "p2"})
    assert t.sizes("exile") == [0, 1, 0 if "Bandana" in card else 1]
    if card == "Rogue Class":
        assert not can(t, "cast", "Goblin Piker")
        t.until("main", active=0)
        t.activate(card)
        t.until("main", active=0)
        t.activate(card)
        t.until("main", active=0)
        assert "Menace" in json.dumps(t.the("Squire")["chars"])
    t.cast("Goblin Piker")
    assert "Goblin Piker" in t.names()


def test_gonti_costs_less() -> None:
    t = game(
        "Gonti, Canny Acquisitor; Hill Giant", l1="Goblin Piker", h0="Goblin Piker", a0=["Mountain"]
    )
    t.attacks({"Hill Giant": "p1"})
    # {1} less, and only for those that aren't mine: the one in my hand stays there.
    t.cast("Goblin Piker")
    assert (t.names("hand"), t.sizes("exile")) == (["Goblin Piker"], [0, 0, 0])


def test_fallen_shinobi_and_minds_desire() -> None:
    t = game("Fallen Shinobi", l2="Hill Giant; Forest", a0=[])
    t.attacks({"Fallen Shinobi": "p2"})
    t.cast("Hill Giant")
    t.land("Forest")
    t = game("Fallen Shinobi", l2="Hill Giant; Shock", a0=[])
    t.attacks({"Fallen Shinobi": "p2"})
    t.until("main", active=0)
    assert not can(t, "cast", "Hill Giant")
    t = game("Omniscience", h0="Mind's Desire; Ornithopter; Sol Ring")
    t.cast("Ornithopter")
    t.cast("Sol Ring")
    t.cast("Mind's Desire")
    # Twice before: three in all.
    assert t.sizes("exile") == [3, 0, 0]


def test_thada_adel() -> None:
    t = game("Thada Adel, Acquisitor", l1="Mind Stone; Shock", l2="Sol Ring")
    t.attacks({"Thada Adel, Acquisitor": "p1"}, "Mind Stone")
    t.cast("Mind Stone")
    t = game("Thada Adel, Acquisitor", l1="Mind Stone; Shock")
    t.attacks({"Thada Adel, Acquisitor": "p1"}, "Mind Stone")
    t.until("main", active=0)
    assert not can(t, "cast", "Mind Stone")


def test_praetors_grasp() -> None:
    t = game(h0="Praetor's Grasp", l2="Hill Giant; Mind Stone")
    t.cast("Praetor's Grasp", "p2", "Mind Stone")
    t.until("main", active=0)
    t.cast("Mind Stone")
    assert t.names() == ["Mind Stone"]


def test_thranduils_decree() -> None:
    t = game(
        h0="Thranduil's Decree; Thranduil's Decree",
        h1="Hill Giant; Divination",
        active=1,
        a0=["Island"] * 6,
    )
    t.cast("Hill Giant", by=1, hold=True)
    t.cast("Thranduil's Decree", "Hill Giant")
    assert t.names("exile", 1) == ["Hill Giant"]
    assert not can(t, "cast", "Hill Giant")
    t.until("main", active=0)
    t.cast("Hill Giant")
    assert t.names() == ["Hill Giant"]
    t = game(h0="Thranduil's Decree", h1="Divination", active=1)
    t.cast("Divination", by=1, hold=True)
    t.cast("Thranduil's Decree", "Divination")
    assert (t.sizes("exile"), dead(t, 1)) == ([0, 0, 0], [["Divination"]])


def test_rashmi() -> None:
    t = game("Rashmi, Eternities Crafter", h0="Hill Giant; Squire", l0="Shock; Mind Stone")
    t.cast("Hill Giant", "Shock", "p2")
    assert (t.life()[2], t.names("hand")) == (18, ["Squire"])
    t.cast("Squire")
    assert t.names("hand") == []
    t = game("Rashmi, Eternities Crafter", h0="Squire", l0="Hill Giant")
    t.cast("Squire")
    assert (t.names("hand"), t.asked) == (["Hill Giant"], [])
    t = game("Rashmi, Eternities Crafter", h0="Hill Giant", l0="Shock")
    t.cast("Hill Giant", "none")
    assert t.names("hand") == ["Shock"]


def test_birgi() -> None:
    t = game("Birgi, God of Storytelling", h0="Ornithopter; Shock", a0=[])
    t.cast("Ornithopter")
    t.until("main2")
    t.cast("Shock", "p1")
    t = game("Birgi, God of Storytelling", h0="Ornithopter; Shock", a0=[])
    t.cast("Ornithopter")
    t.until("upkeep", active=1)
    assert not can(t, "cast", "Shock")
    t = game(
        h0="Birgi, God of Storytelling; Shock; Squire",
        l0="Mind Stone; Forest; Shock",
        a0=["Mountain"] * 7,
    )
    t.cast("Harnfel, Horn of Bounty")
    t.activate("Harnfel, Horn of Bounty", "Squire")
    t.cast("Mind Stone")
    t.land("Forest")


def test_tersa_lightshatter() -> None:
    t = game(h0="Tersa Lightshatter; Shock; Squire; Mind Stone")
    t.cast("Tersa Lightshatter", "Shock", "Squire")
    assert (t.sizes("hand")[0], dead(t, 0)) == (3, [["Shock", "Squire"]])
    for n in (6, 7):
        t = game("Tersa Lightshatter", g0="; ".join(["Ornithopter"] * n))
        t.attacks({"Tersa Lightshatter": "p1"})
        assert t.sizes("exile")[0] == (n == 7)
        if n == 7:
            t.cast("Ornithopter")


def test_planeswalkers_mischief() -> None:
    t = game("Planeswalker's Mischief", h1="Shock")
    t.activate("Planeswalker's Mischief", "p1")
    t.cast("Shock", "p2")
    t.until("upkeep", active=1)
    assert (t.life(), dead(t, 1)) == ([20, 20, 18], [["Shock"]])
    t = game("Planeswalker's Mischief", h1="Shock")
    t.activate("Planeswalker's Mischief", "p1")
    t.until("upkeep", active=1)
    assert t.names("hand", 1) == ["Shock"]
    t = game("Planeswalker's Mischief", h1="Squire")
    t.activate("Planeswalker's Mischief", "p1")
    assert t.names("hand", 1) == ["Squire"]


def test_make_your_own_luck() -> None:
    t = game(h0="Make Your Own Luck", l0="Hill Giant; Forest; Shock")
    t.cast("Make Your Own Luck", "Hill Giant")
    assert (t.names("exile"), t.sizes("hand")[0]) == (["Hill Giant"], 2)
    assert not can(t, "cast", "Hill Giant")
    t.until("main", active=0)
    t.cast("Hill Giant")
    assert t.names() == ["Hill Giant"]


# ---- Exiled and back ----


def test_ghoulish_impetus() -> None:
    t = game(
        "",
        "Hill Giant; Ghoulish Impetus (on Hill Giant)",
        "Squire",
        h0="Lightning Bolt; Shock",
        active=0,
    )
    assert t.size("Hill Giant") == (4, 4)
    t.cast("Lightning Bolt", "Hill Giant")
    t.cast("Shock", "Hill Giant")
    assert dead(t, 1) == [["Ghoulish Impetus", "Hill Giant"]]
    t.until("upkeep", active=1)
    assert t.names("board", 1) == ["Ghoulish Impetus"]


def test_ignorant_bliss() -> None:
    t = game(h0="Ignorant Bliss; Shock; Squire")
    t.cast("Ignorant Bliss")
    assert (t.sizes("hand")[0], t.sizes("exile")[0]) == (0, 2)
    t.until("upkeep", active=1)
    assert (t.sizes("hand")[0], t.sizes("exile")[0]) == (3, 0)


def test_knowledge_vault() -> None:
    t = game("Knowledge Vault", h0="Shock", l0="Squire; Mind Stone; Hill Giant")
    t.activate("Knowledge Vault", nth=0)
    t.until("main", active=0)
    # Drawn meanwhile: Mind Stone.
    t.activate("Knowledge Vault", nth=0)
    assert t.sizes("exile")[0] == 2
    t.activate("Knowledge Vault")
    assert t.names("hand") == ["Hill Giant", "Squire"]
    assert dead(t, 0) == [["Knowledge Vault", "Mind Stone", "Shock"]]
    t = game("Knowledge Vault", h0="Shock; Disenchant", l0="Squire")
    t.activate("Knowledge Vault", nth=0)
    t.cast("Disenchant", "Knowledge Vault")
    assert dead(t, 0) == [["Disenchant", "Knowledge Vault", "Squire"]]


def test_bottled_cloister() -> None:
    t = game("Bottled Cloister", h0="Shock; Squire")
    t.until("main", active=1)
    assert (t.sizes("hand")[0], t.sizes("exile")[0]) == (0, 2)
    t.until("draw", active=0)
    # Two back, one from it, and one for the turn.
    assert (t.sizes("hand")[0], t.sizes("exile")[0]) == (4, 0)


def test_connecting_the_dots() -> None:
    t = game("Connecting the Dots; Hill Giant; Squire", h0="Shock", l0="Ornithopter; Mind Stone")
    t.attacks({"Hill Giant": "p1", "Squire": "p2"})
    assert t.sizes("exile")[0] == 2
    t.activate("Connecting the Dots")
    assert t.names("hand") == ["Mind Stone", "Ornithopter"]
    assert dead(t, 0) == [["Connecting the Dots", "Shock"]]


def test_mirris_guile() -> None:
    t = game("Mirri's Guile", l0="Shock; Squire; Ornithopter; Mind Stone", active=2)
    t.until("draw", "yes", "Ornithopter", "Squire", "Shock", active=0)
    drawn = t.names("hand")
    t.until("draw", "no", active=0)
    assert (len(drawn), len(t.names("hand"))) == (1, 2)
    assert set(t.names("hand")) in ({"Ornithopter", "Squire"}, {"Shock", "Squire"})


def test_omenpath_journey() -> None:
    t = game(h0="Omenpath Journey", l0="Forest; Forest; Island; Shock")
    t.cast("Omenpath Journey", "Forest", "Island")
    n, before = t.sizes("exile")[0], t.sizes("board")[0]
    assert n in (2, 3)
    t.until("upkeep", active=1)
    assert (t.sizes("exile")[0], t.sizes("board")[0]) == (n - 1, before + 1)


def test_demonic_bargain_and_behold_the_beyond() -> None:
    t = game(h0="Demonic Bargain", l0="Shock")
    t.cast("Demonic Bargain")
    assert (t.sizes("exile")[0], t.sizes("hand")[0], t.sizes("library")[0]) == (13, 1, 7)
    t = game(h0="Behold the Beyond; Mind Stone", l0="Shock; Squire; Hill Giant; Ornithopter")
    t.cast("Behold the Beyond", "Shock", "Squire", "Ornithopter")
    assert t.names("hand") == ["Ornithopter", "Shock", "Squire"]
    assert dead(t, 0) == [["Behold the Beyond", "Mind Stone"]]


def test_nissas_encouragement() -> None:
    behemoth = "Brambleweft Behemoth"
    t = game(
        h0="Nissa's Encouragement",
        l0=f"Forest; Shock; {behemoth}",
        g0="Nissa, Genesis Mage; Forest",
    )
    t.cast("Nissa's Encouragement", "Forest", behemoth)
    assert (t.names("hand"), t.sizes("hand")[0]) == ([behemoth, "Nissa, Genesis Mage"], 3)


# ---- The rest ----


def test_ultimate_nullification() -> None:
    more: dict[str, Any] = {"h0": "Ultimate Nullification", "g1": "Shock", "g2": "Squire"}
    t = game("Isamaru, Hound of Konda; Hill Giant", "Squire; Mind Stone", **more)
    t.cast("Ultimate Nullification")
    assert (t.sizes("exile"), t.sizes("graveyard")) == ([2, 2, 1], [0, 0, 0])
    assert t.sizes("library")[0] == 21
    t = game("Hill Giant", **more)
    assert not can(t, "cast", "Ultimate Nullification")


def test_grey_host_reinforcements() -> None:
    t = game(h0="Grey Host Reinforcements", g1="Hill Giant; Shock; Squire", g2="Squire")
    t.cast("Grey Host Reinforcements", "p1")
    assert (counters(t, "Grey Host Reinforcements"), t.sizes("exile")) == ({"+1/+1": 2}, [0, 3, 0])


def test_wojek_investigator() -> None:
    for h1, h2, n in (("Shock; Shock", "Shock", 2), ("Shock; Shock", "", 1), ("Shock", "", 0)):
        # The third player draws one first.
        t = game("Wojek Investigator", h0="Shock", h1=h1, h2=h2, step="upkeep", active=2)
        t.until("draw", active=0)
        assert t.names().count("Clue") == n


def test_sophina() -> None:
    t = game("Sophina, Spearsage Deserter; Hill Giant; Squire", h0="Dragon Fodder")
    t.attacks({"Sophina, Spearsage Deserter": "p1", "Hill Giant": "p2"})
    assert t.names().count("Clue") == 2


def test_thran_spider_and_hired_torturer() -> None:
    t = game(h0="Thran Spider", h2="Shock")
    t.cast("Thran Spider", "p2")
    assert [t.names("board", p).count("Powerstone") for p in range(3)] == [1, 0, 1]
    t = game("Hired Torturer", h2="Shock")
    t.activate("Hired Torturer", "p2")
    assert (t.life(), t.names("hand", 2)) == ([20, 20, 18], ["Shock"])
    t = game("Merfolk Spy", h2="Shock")
    t.attacks({"Merfolk Spy": "p2"})
    assert (t.life(), t.names("hand", 2)) == ([20, 20, 19], ["Shock"])


def test_archaeomancers_map() -> None:
    more: dict[str, Any] = {"h0": "Forest; Shock", "h2": "Island", "active": 2}
    for lands, yes in ((2, True), (3, False)):
        t = game(
            "Archaeomancer's Map",
            **more,
            a0=["Forest"] * lands,
            a1=["Forest"] * 9,
            a2=["Forest"] * 2,
        )
        t.land("Island", *(["0:Forest"] if yes else []), by=2)
        assert t.sizes("board")[0] == lands + 1 + yes
        assert ("Shock" not in "".join(t.asked), len(t.asked) > 0) == (True, yes)


def test_stonehewer_giant() -> None:
    t = game("Stonehewer Giant; Squire", "Hill Giant", l0="Bonesplitter; Mind Stone")
    t.activate("Stonehewer Giant", "Bonesplitter", "Squire")
    assert "Hill Giant" not in t.asked[-1]
    assert t.size("Squire") == (3, 2)


def test_boseiju_reaches_skyward() -> None:
    t = game(h0="Boseiju Reaches Skyward", l0="Forest; Forest; Forest; Shock", g0="Island; Squire")
    t.cast("Boseiju Reaches Skyward", "Forest", "Forest")
    assert t.sizes("hand")[0] == 2
    t.until("main", "Island", active=0)
    assert (t.sizes("graveyard")[0], t.sizes("library")[0]) == (1, 22)
    t.until("main", active=0)
    assert t.size("Branch of Boseiju") == (len(LANDS), len(LANDS))


def test_creeping_renaissance() -> None:
    t = game(
        h0="Creeping Renaissance", g0="Mind Stone; Ornithopter; Squire; Forest; Shock", g1="Squire"
    )
    t.cast("Creeping Renaissance", "artifact")
    assert (t.names("hand"), dead(t, 1)) == (["Mind Stone", "Ornithopter"], [["Squire"]])
    assert t.names("graveyard") == ["Creeping Renaissance", "Shock", "Squire"]


def test_see_the_truth() -> None:
    t = game(h0="See the Truth", l0="Shock; Squire; Mind Stone")
    t.cast("See the Truth", "Squire")
    assert (t.names("hand"), t.sizes("library")[0]) == (["Squire"], 22)
    t = game(
        h0="Goblin Dark-Dwellers",
        g0="See the Truth",
        l0="Shock; Squire; Mind Stone",
        a0=["Mountain"] * 5,
    )
    t.cast("Goblin Dark-Dwellers", "See the Truth", "See the Truth")
    assert t.names("hand") == ["Mind Stone", "Shock", "Squire"]


def test_flare_of_cultivation() -> None:
    t = game(
        "Llanowar Elves; Hill Giant", h0="Flare of Cultivation", l0="Forest; Island; Shock", a0=[]
    )
    t.cast("Flare of Cultivation", "Forest", "Island", "Island")
    assert dead(t, 0) == [["Flare of Cultivation", "Llanowar Elves"]]
    assert (t.sizes("hand")[0], t.sizes("board")[0]) == (1, 2)
    t = game("Hill Giant", h0="Flare of Cultivation", l0="Forest", a0=[])
    assert not can(t, "cast", "Flare of Cultivation")


def test_redemption_choir() -> None:
    more: dict[str, Any] = {"h0": "Redemption Choir", "g0": "Squire; Shock; Serra Angel"}
    # Powers 1, 3 and that of the Choir itself.
    for board, yes in (("Squire; Serra Angel", True), ("Squire; Squire", False)):
        t = game(board, **more)
        t.cast("Redemption Choir", *(["Squire"] if yes else []))
        assert len(t.names()) == (4 if yes else 3)
        assert "Shock" not in "".join(t.asked)


def test_mills_and_takes_one() -> None:
    library = "Shock; Hill Giant; Picklock Prankster; Mind Stone; Divination"
    t = game(h0="Most Decrepit Old Bird", l0=library)
    t.cast("Speak Secrets", "Shock")
    assert "Hill Giant" not in t.asked[-1]
    assert dead(t, 0) == [["Hill Giant", "Mind Stone", "Picklock Prankster"]]
    t = game(h0="Picklock Prankster", l0=library)
    t.cast("Free the Fae", "Picklock Prankster")
    assert "Shock" in t.asked[-1]
    assert dead(t, 0) == [["Hill Giant", "Mind Stone", "Shock"]]
    t = game(
        h0="Vastlands Scavenger",
        l0=library + "; Squire; Forest",
        g0="Serra Angel",
        a0=["Forest"] * 9,
    )
    t.cast("Vastlands Scavenger")
    t.cast("Bind to Life", "Hill Giant")
    assert "Serra Angel" not in t.asked[-1]
    assert t.names() == ["Hill Giant", "Vastlands Scavenger"]
    six, seven = (
        game("Most Decrepit Old Bird", g0="; ".join(["Shock"] * n)).size("Most Decrepit Old Bird")
        for n in (6, 7)
    )
    assert seven == (six[0] + 1, six[1] + 1)


def test_drakuseth() -> None:
    t = game("Drakuseth, Maw of Flames", "Hill Giant; Serra Angel", "Squire")
    t.attacks({"Drakuseth, Maw of Flames": "p2"}, "Serra Angel", "Hill Giant", "p2")
    assert dead(t, 1) == [["Hill Giant", "Serra Angel"]]
    assert t.life() == [20, 20, 10]
    t = game("Drakuseth, Maw of Flames", "Hill Giant")
    t.attacks({"Drakuseth, Maw of Flames": "p2"}, "p1", "none")
    assert t.life() == [20, 16, 13]


def test_fire_and_brimstone() -> None:
    t = game("", "Squire", "Hill Giant", h0="Fire and Brimstone", active=1)
    assert not can(t, "cast", "Fire and Brimstone")
    t = game("", "Squire", "Hill Giant", h0="Fire and Brimstone", active=1)
    t.attacks({"Squire": "p2"})
    t.cast("Fire and Brimstone")
    # The only one who attacked.
    assert t.life() == [16, 16, 19]


def test_the_second_target_only() -> None:
    """What one of two targets is dealt doesn't depend on the other. [CR 608.2b]"""
    t = game("", "Hill Giant", h0="Hungry Flames; Lightning Bolt")
    t.cast("Hungry Flames", "Hill Giant", "p2", hold=True)
    t.cast("Lightning Bolt", "Hill Giant")
    assert t.life() == [20, 20, 18]


def test_belbes_portal() -> None:
    lands = ["Mountain"] * 8
    t = game(h0="Belbe's Portal; Hill Giant; Squire", a0=lands)
    t.cast("Belbe's Portal", "Giant")
    t.activate("Belbe's Portal", "Hill Giant")
    assert "Squire" not in t.asked[-1]
    assert t.names() == ["Belbe's Portal", "Hill Giant"]


def test_dr_eggman() -> None:
    """Each opponent chooses, and one after the other."""
    more: dict[str, Any] = {
        "h0": "Mind Stone; Smuggler's Copter; Foundry Inspector",
        "h1": "Shock",
        "h2": "Shock",
    }
    t = game("Dr. Eggman", **more)
    t.until("upkeep", "1:mode 1", "2:mode 2", "0:Smuggler's Copter", active=1)
    assert (t.sizes("hand"), dead(t, 1)) == ([3, 0, 1], [["Shock"]])
    assert t.names() == ["Dr. Eggman", "Smuggler's Copter"]
    assert "Mind Stone" not in t.asked[-1]


def test_sefris() -> None:
    t = game("Sefris of the Hidden Ways; Squire; Squire", h0="Pyroclasm; Shock; Ornithopter")
    t.cast("Pyroclasm")
    assert t.view()["players"][0]["room"] is not None
    first = t.view()["players"][0]["room"]
    t.cast("Ornithopter")
    t.cast("Shock", "Ornithopter")
    assert t.view()["players"][0]["room"] == first
    t = game("Sefris of the Hidden Ways", "Squire", h0="Shock")
    t.cast("Shock", "Squire")
    assert t.view()["players"][0]["room"] is None


def test_arcane_investigator() -> None:
    """Often enough for both rows. One card each time, and none is lost."""
    t = game("Arcane Investigator", l0="Squire; Mind Stone; Ornithopter", a0=["Island"] * 48)
    looks = []
    for n in range(1, 9):
        before = len(t.asked)
        t.activate("Arcane Investigator")
        looks.append(any("ChooseObjects" in a for a in t.asked[before:]))
        assert (t.sizes("hand")[0], t.sizes("library")[0]) == (n, 23 - n)
    assert set(looks) == {True, False}


def test_tazri() -> None:
    t = game(h0="Tazri, Beacon of Unity", a0=["Plains"] * 3)
    assert not can(t, "cast", "Tazri, Beacon of Unity")
    board = "Acclaimed Contender; Arcane Investigator; Thada Adel, Acquisitor"
    t = game(board, h0="Tazri, Beacon of Unity", a0=["Plains"] * 3)
    t.cast("Tazri, Beacon of Unity")
    t = game(
        "Tazri, Beacon of Unity",
        l0="Soul Warden; Hill Giant; Sultai Emissary; Bala Ged Thief",
        a0=["Plains"] * 8,
    )
    t.activate("Tazri, Beacon of Unity", "Soul Warden", "Bala Ged Thief")
    assert "Hill Giant" not in t.asked[-1]
    assert t.names("hand") == ["Bala Ged Thief", "Soul Warden"]


def test_sigarda() -> None:
    library = "Glory Seeker; Hill Giant; Shock"
    t = game("Sigarda, Champion of Light; Glory Seeker; Llanowar Elves", l0=library)
    assert t.size("Glory Seeker") == (3, 3)
    t.attacks({"Sigarda, Champion of Light": "p1"}, "Glory Seeker")
    assert "Hill Giant" not in t.asked[-1]
    assert t.names("hand") == ["Glory Seeker"]
    # Two different powers only.
    t = game("Sigarda, Champion of Light; Llanowar Elves; Llanowar Elves", l0=library)
    t.attacks({"Sigarda, Champion of Light": "p1"})
    assert t.asked == []


def test_starfleet_academy() -> None:
    lands = ["Wastes"] * 5
    t = game(
        "Starfleet Academy; Hill Giant; Llanowar Elves (sick)",
        a0=lands,
        h0="Lightning Bolt; Shock; Shock; Shock",
    )
    # Giant, Elf and Druid: three red mana.
    t.activate("Starfleet Academy", "r", nth=1)
    for _ in range(3):
        t.cast("Shock", "p1")
    assert not can(t, "cast", "Lightning Bolt")


def test_blightsteel_colossus() -> None:
    t = game("Blightsteel Colossus", h1="Shock", h0="Mind Bomb; Blightsteel Colossus")
    before = t.sizes("library")[0]
    t.cast("Mind Bomb", "0:Blightsteel Colossus")
    assert (t.sizes("library")[0], dead(t, 0)) == (before + 1, [["Mind Bomb"]])
    t = game("Blightsteel Colossus")
    t.attacks({"Blightsteel Colossus": "p2"})
    assert (t.life(), t.view()["players"][2]["lost"] is None) == ([20, 20, 20], False)


def test_advancing_the_spirit() -> None:
    t = game(
        "Serpent Specialist; She-Hulk, Jade Defender", h0="Advancing the Spirit", a0=["Wastes"] * 2
    )
    assert not can(t, "activate", "Serpent Specialist")
    t = game("Advancing the Spirit; Serpent Specialist; She-Hulk, Jade Defender", a0=[])
    t.activate("She-Hulk, Jade Defender")
    assert not can(t, "activate", "Serpent Specialist")
    t = game("Advancing the Spirit; Serpent Specialist", a0=[], active=1)
    assert not can(t, "activate", "Serpent Specialist")
