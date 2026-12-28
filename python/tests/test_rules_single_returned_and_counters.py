"""More effects that one card has, played. What is expected was written from their text and the rules."""

from dataclasses import dataclass
from typing import Any

import pytest
from test_rules_choices import Chooser, Mode, new, refused
from test_rules_single_mass_effects import Finder, against, hand

from mtg_sim import types as T

BEAR, GIANT, ELF, ANGEL = "Runeclaw Bear", "Hill Giant", "Llanowar Elves", "Serra Angel"
ME, THEM = T.Player(0), T.Player(1)


@dataclass(frozen=True)
class Some:
    """So many of the cards to choose from, whichever they are."""

    many: int


class Taker(Finder):
    """Takes cards whose names only the engine knows."""

    def answer(self, picks: list[Any], yes: bool, kicked: bool) -> None:
        d = self.game.decision
        asked = d and d.reason in ("CastNow", "ChooseObjects") and picks
        if d and asked and isinstance(d.kind, T.SelectObjects) and isinstance(picks[0], Some):
            self.game.submit(T.Select(tuple(d.kind.candidates[: picks.pop(0).many])))
        else:
            super().answer(picks, yes, kicked)


def taking(library: dict[str, int], held: str, **how: list[str]) -> Taker:
    t = against(library, [], [held], **how)
    t.__class__ = Taker
    assert isinstance(t, Taker)
    return t


def counters(t: Chooser, name: str) -> dict[str, int]:
    return dict(t.the(name).counters)


def my_next(t: Chooser, step: str) -> None:
    """To this step of my next turn."""
    for s in ("End", "Upkeep", "End", "Upkeep"):
        t.to(s)
    if step != "Upkeep":
        t.to(step)


# ---- Counters ----


def test_from_the_land() -> None:
    t = Chooser([], ["Black Panther, Wakandan King", BEAR])
    t.cast("Black Panther, Wakandan King", "Forest")
    t.activate("Black Panther, Wakandan King", "Forest", "Black Panther, Wakandan King")
    assert counters(t, "Black Panther, Wakandan King") == {"+1/+1": 1}
    assert t.life() == (21, 20) and t.drawn() == 1
    t.activate("Black Panther, Wakandan King", "Forest", "Black Panther, Wakandan King")
    assert t.life() == (21, 20) and t.drawn() == 1


def test_oozes() -> None:
    t = Chooser([BEAR, ELF], ["Printlifter Ooze"])
    t.do(T.CastAs, "Printlifter Ooze")
    d = t.game.decision
    assert d and isinstance(d.kind, T.ChooseOne)
    (up,) = [i for i, o in enumerate(d.kind.options) if isinstance(o, T.TurnFaceUp)]
    t.game.submit(T.Choose(up))
    t.settle()
    # Other than the token: the Bear, the Elf, and the Ooze that was turned face up.
    assert t.size("Ooze Token") == (3, 3) and "Trample" in t.keywords("Ooze Token")


@pytest.mark.parametrize(("attack", "size"), [(True, (2, 2)), (False, (3, 3))])
def test_peaceful(attack: bool, size: tuple[int, int]) -> None:
    t = Chooser(["The Fifth Doctor", BEAR])
    if attack:
        t.attack(BEAR)
    t.to("End")
    assert t.size(BEAR) == size and t.size("The Fifth Doctor") == (3, 3)
    assert t.the(BEAR).tapped == attack


def test_what_the_dead_leave_her() -> None:
    t = Finder(["Augusta, Order Returned"], [], graveyard=[BEAR])
    t.attack("Augusta, Order Returned")
    assert counters(t, "Augusta, Order Returned") == {"+1/+1": 1}
    t = Finder(["Augusta, Order Returned"], [], graveyard=["Island"])
    t.attack("Augusta, Order Returned")
    assert counters(t, "Augusta, Order Returned") == {} and t.names("graveyard") == []


def test_a_land_awakens() -> None:
    t = Chooser(["Wasteland"], ["Awakening of Vitu-Ghazi"])
    t.cast("Awakening of Vitu-Ghazi", "Wasteland")
    land = t.the("Vitu-Ghazi")
    assert (land.power, land.toughness) == (9, 9) and set(land.types) == {"Land", "Creature"}
    assert "Haste" in t.keywords("Vitu-Ghazi")


def test_fury() -> None:
    t = Chooser(["Craw Wurm"], ["Ent's Fury"], [ANGEL])
    t.cast("Ent's Fury", "Craw Wurm", ANGEL)
    assert t.size("Craw Wurm") == (8, 6) and t.names(player=1) == []
    t = Chooser([GIANT], ["Ent's Fury"], ["Wall of Air"])
    t.cast("Ent's Fury", GIANT, "Wall of Air")
    assert t.size(GIANT) == (4, 4) and t.names(player=1) == ["Wall of Air"]


def test_what_it_adapts_to() -> None:
    t = Chooser([], ["Super-Adaptoid"], [ANGEL])
    t.cast("Super-Adaptoid", ANGEL)
    assert counters(t, "Super-Adaptoid") == {"flying": 1, "vigilance": 1}


def test_what_the_dead_could_do() -> None:
    t = Chooser(["Bleeding Effect", BEAR], graveyard=[ANGEL, "Shock"])
    t.to("BeginCombat")
    assert t.keywords(BEAR) == {"Flying", "Vigilance"}


def test_three_quests() -> None:
    t = Chooser([BEAR], ["Overseer of Vault 76", ELF, ELF])
    for name in ("Overseer of Vault 76", ELF, ELF):
        t.cast(name)
    assert counters(t, "Overseer of Vault 76") == {"quest": 3}
    t.to("BeginCombat")
    assert counters(t, "Overseer of Vault 76") == {"+1/+1": 1} and t.size(BEAR) == (3, 3)
    assert "Vigilance" in t.keywords(BEAR)


# ---- Tokens ----


def test_wicked_rats() -> None:
    t = Chooser([BEAR], ["Twisted Sewer-Witch"])
    t.cast("Twisted Sewer-Witch")
    assert t.size("Rat Token") == (2, 2) and t.size(BEAR) == (2, 2)


@pytest.mark.parametrize("yes", [True, False])
def test_a_gift_of_tea(yes: bool) -> None:
    t = Chooser(["Iroh, Tea Master", BEAR])
    t.to("BeginCombat", THEM, BEAR, yes=yes)
    assert (t.names(player=1) == [BEAR]) == yes and ("Ally Token" in t.names()) == yes
    if yes:
        assert t.size("Ally Token") == (2, 2)


def test_a_warform() -> None:
    t = Chooser(["Mishra, Eminent One", "Ornithopter", "Bonesplitter"])
    t.to("BeginCombat", "Bonesplitter")
    made = t.the("Mishra's Warform")
    assert (made.power, made.toughness) == (4, 4) and "Haste" in t.keywords("Mishra's Warform")
    assert set(made.subtypes) == {"Equipment", "Construct"}
    t.to("End")
    assert "Mishra's Warform" not in t.names()


def test_one_for_you_too() -> None:
    t = Chooser(["Lucy MacLean, Positively Armed"], ["Raise the Alarm"])
    t.cast("Raise the Alarm")
    assert len(t.names(player=1)) == 1 and t.drawn() == 1  # Only once each turn.
    t = Chooser(["Lucy MacLean, Positively Armed"], ["Raise the Alarm"])
    t.cast("Raise the Alarm", yes=False)
    assert t.names(player=1) == [] and t.drawn() == 0


def test_an_inkling_with_something() -> None:
    t = Chooser(["Forum Filibuster"], graveyard=["Bonesplitter", BEAR])
    for s in ("End", "Upkeep", "End"):
        t.to(s)
    t.to("Upkeep", "Bonesplitter")
    assert t.size("Inkling Token") == (4, 1) and t.names("graveyard") == [BEAR]


def test_birds_for_spells() -> None:
    t = Chooser(["Dovescape"], ["Divination", BEAR])
    t.cast("Divination")
    t.cast(BEAR)
    assert t.names().count("Bird Token") == 3 and t.drawn() == 0 and BEAR in t.names()


def test_goblins_from_the_dead() -> None:
    t = Chooser([], ["Mogg Infestation"], [BEAR, GIANT, "Darksteel Colossus"])
    t.cast("Mogg Infestation", THEM)
    assert t.names(player=1) == ["Darksteel Colossus"] + ["Goblin Token"] * 4


# ---- What comes back, and as what ----


@pytest.mark.parametrize(("card", "more"), [(BEAR, 0), ("Sensational Spider-Man", 1)])
def test_an_avenger(card: str, more: int) -> None:
    t = Chooser(["Winter Soldier, Reborn Avenger"], graveyard=[card, ANGEL])
    t.attack("Winter Soldier, Reborn Avenger", picks=[card])
    assert t.names("graveyard") == [ANGEL] and len(counters(t, card)) == more


def test_a_cynic() -> None:
    dead = [ANGEL, "Shock", "Divination", "Bonesplitter"]
    t = Chooser(["Winter, Cynical Opportunist"], graveyard=dead)
    t.to("End", *dead, ANGEL)
    assert counters(t, ANGEL) == {"finality": 1} and len(t.names("exile")) == 3
    t = Chooser(["Winter, Cynical Opportunist"], graveyard=dead)
    t.to("End", ANGEL, "Shock")
    assert set(t.names("graveyard")) == set(dead)


@pytest.mark.parametrize(("name", "back"), [("Kitsune Blademaster", True), (BEAR, False)])
def test_only_a_samurai(name: str, back: bool) -> None:
    t = Chooser([name, "Oathkeeper, Takeno's Daisho"], ["Doom Blade"])
    t.activate("Oathkeeper, Takeno's Daisho", name)
    t.cast("Doom Blade", name)
    assert (name in t.names()) == back


def test_face_down_and_up_again() -> None:
    t = Chooser(["Yarus, Roar of the Old Gods", "Goblin Bombardment"], ["Battering Craghorn"])
    t.do(T.CastAs, "Battering Craghorn")
    (it,) = [c.id for c in t.cards() if c.face_down]
    t.activate("Goblin Bombardment", THEM, it)
    assert "Battering Craghorn" in t.names() and t.life() == (20, 19)


def test_a_cyberman() -> None:
    t = Chooser(["Missy", BEAR], ["Shock"])
    t.cast("Shock", BEAR)
    (made,) = [c for c in t.cards() if c.face_down]
    assert (made.power, made.toughness, made.tapped) == (2, 2, True)
    assert set(made.types) == {"Artifact", "Creature"} and made.subtypes == ("Cyberman",)


def test_he_was_no_spirit() -> None:
    t = Chooser(["Fang, Roku's Companion"], ["Doom Blade", "Murder"])
    t.cast("Doom Blade", "Fang, Roku's Companion")
    assert set(t.the("Fang, Roku's Companion").subtypes) == {"Dragon", "Spirit"}
    t.cast("Murder", "Fang, Roku's Companion")
    assert t.names() == [] and "Fang, Roku's Companion" in t.names("graveyard")


def test_bullies() -> None:
    t = Chooser(["The Beamtown Bullies"], graveyard=[BEAR])
    assert not t.options(T.Activate, "The Beamtown Bullies")
    t = Chooser(["Zuko, Conflicted"], library={BEAR: 20})
    t.to("BeginCombat", Mode(3))
    assert t.names(player=1) == ["Zuko, Conflicted"] and t.life() == (18, 20)


def test_a_ritual() -> None:
    t = Chooser([], ["Druidic Ritual"], graveyard=[BEAR, "Wasteland", GIANT])
    t.cast("Druidic Ritual", GIANT, "Wasteland", yes=False)
    assert set(t.names("hand")) == {GIANT, "Wasteland"}


def test_nobody_knows_which() -> None:
    t = Chooser([ANGEL], ["Become Anonymous"], library={GIANT: 20})
    t.cast("Become Anonymous", ANGEL)
    made = [c for c in t.cards() if c.face_down]
    assert len(made) == 3 and all(c.tapped and (c.power, c.toughness) == (2, 2) for c in made)
    assert t.names("exile") == []


# ---- Libraries ----


def test_a_champion_and_a_demon() -> None:
    t = Chooser(["Aspiring Champion"], library={"Shock": 3, "Grinning Demon": 1})
    t.attack("Aspiring Champion")
    assert t.names() == ["Grinning Demon"] and t.life() == (20, 20 - 3 - 6)
    t = Chooser(["Aspiring Champion"], library={BEAR: 9})
    t.attack("Aspiring Champion")
    assert t.names() == [BEAR] and t.life() == (20, 17)


@pytest.mark.parametrize(
    ("top", "yes", "there"), [(BEAR, True, True), (BEAR, False, False), ("Shock", True, False)]
)
def test_the_mother_ship(top: str, yes: bool, there: bool) -> None:
    t = Chooser(["N'Yami-Class Mother Ship", ANGEL], library={top: 20})
    t.activate("N'Yami-Class Mother Ship")
    done = False
    while not (done and t.game.observe(0).step == "PostcombatMain"):
        d = t.game.decision
        assert d
        if d.reason == "Attackers":
            t.game.submit(T.Attack({t.the("N'Yami-Class Mother Ship").id: THEM}))
            done = True
        elif d.reason == "Priority":
            t.game.submit(T.Choose(0))
        else:
            t.answer([], yes, False)
    assert (top in t.names()) == there and (top in t.names("hand")) != there


def test_a_drifter() -> None:
    t = Chooser(["Vesuvan Drifter"], library={GIANT: 20})
    t.to("BeginCombat")
    assert t.names() == [GIANT] and "Flying" in t.keywords(GIANT)
    t = Chooser(["Vesuvan Drifter"], library={"Shock": 20})
    t.to("BeginCombat")
    assert t.names() == ["Vesuvan Drifter"]


@pytest.mark.parametrize("pile", [0, 1])
def test_a_performance(pile: int) -> None:
    t = Chooser([], ["Abstract Performance"], library={BEAR: 20})
    t.__class__ = Taker
    t.cast("Abstract Performance", Mode(pile), Some(1))
    assert t.names() == [BEAR] and t.names("hand") == [BEAR] * 3
    assert t.names("graveyard").count(BEAR) == 4 and t.names("exile") == []


@pytest.mark.parametrize(("dead", "lost"), [([], 2), (["Opt", "Opt"], 4)])
def test_a_talent(dead: list[str], lost: int) -> None:
    t = taking({"Shock": 20}, "Talent of the Telepath", graveyard=dead)
    t.cast("Talent of the Telepath", Some(1), THEM, *([Some(1), THEM] if dead else []))
    assert t.life() == (20, 20 - lost) and len(t.names("graveyard", 1)) == 7


@pytest.mark.parametrize(("mine", "two"), [(ANGEL, True), (BEAR, False)])
def test_what_nobody_has_seen(mine: str, two: bool) -> None:
    t = Chooser([mine], ["See the Unwritten"], library={GIANT: 20})
    t.cast("See the Unwritten", *[GIANT] * (1 + two))
    assert t.names().count(GIANT) == 1 + two and t.names("graveyard").count(GIANT) == 7 - two


def test_machinations() -> None:
    t = taking({BEAR: 20}, "Dimir Machinations")
    t.cast("Dimir Machinations", THEM, Some(2))
    assert t.names("exile", 1) == [BEAR] * 2 and t.drawn(1) == 40 - 20 + 2


def test_an_instrument() -> None:
    t = Finder(["Instrument of the Bards"], library={"Ornithopter": 5, BEAR: 5})
    t.activate("Instrument of the Bards")
    assert t.names("hand") == ["Ornithopter"] and "Treasure Token" not in t.names()


def test_foresight() -> None:
    t = Finder([], ["Firemind's Foresight"], library={"Shock": 2, "Doom Blade": 2, "Murder": 2})
    t.cast("Firemind's Foresight")
    assert set(t.names("hand")) == {"Shock", "Doom Blade", "Murder"}


# ---- Others ----


def test_a_chopper() -> None:
    t = Chooser([], ["Foot Chopper"])
    t.cast("Foot Chopper")
    assert t.keywords("Ninja Token") == {"Flying"}
    for s in ("End", "Upkeep", "End", "Upkeep"):
        t.to(s)
    before = t.drawn()
    t.to("PrecombatMain")
    drawn = t.drawn() - before
    t.attack("Ninja Token")
    assert t.names() == ["Foot Chopper"] and t.drawn() == before + drawn + 1


def test_desperate() -> None:
    t = Chooser([BEAR], ["Desperate Measures", "Shock"])
    t.cast("Desperate Measures", BEAR)
    assert t.drawn() == 0
    t.cast("Shock", BEAR)
    assert t.drawn() == 2
    t = Chooser([], ["Desperate Measures"], [ELF])
    t.cast("Desperate Measures", ELF)
    assert t.names(player=1) == [] and t.drawn() == 0  # It died, but not under my control.


def test_a_loremaster() -> None:
    t = Chooser(["Academy Loremaster"], [BEAR])
    for s in ("End", "Upkeep", "End", "Upkeep"):
        t.to(s)
    t.to("PrecombatMain")
    assert t.drawn() == 2
    t.cast(BEAR)
    assert len([c for c in t.cards() if c.tapped]) == 4


def test_raptors() -> None:
    t = Chooser(["Labyrinth Raptor"], [], [BEAR, GIANT, ELF])
    done = False
    while not (done and t.game.observe(0).step == "PostcombatMain"):
        d = t.game.decision
        assert d
        if d.reason == "Attackers":
            t.game.submit(T.Attack({t.the("Labyrinth Raptor").id: THEM}))
            done = True
        elif d.reason == "Blockers":
            rat = t.the("Labyrinth Raptor").id
            t.game.submit(T.Block({t.the(BEAR).id: (rat,), t.the(GIANT).id: (rat,)}))
        elif d.reason == "Priority":
            t.game.submit(T.Choose(0))
        else:
            t.answer([], True, False)
    left = set(t.names(player=1))
    assert ELF in left and len(left) == 2


def test_an_unexpected_request() -> None:
    t = Chooser(["Bonesplitter"], ["Unexpected Request"], [GIANT])
    t.cast("Unexpected Request", GIANT, "Bonesplitter")
    assert t.size(GIANT) == (5, 3) and GIANT in t.names()
    t.to("End")
    assert t.size(GIANT) == (3, 3)


def test_annihilation() -> None:
    name = new(
        "Test Annihilation",
        "Exile all artifacts, creatures, and lands from the battlefield, all cards from all "
        "graveyards, and all cards from all hands.",
        "Sorcery",
    )
    t = Chooser([BEAR, "Glorious Anthem"], [name, ELF], [GIANT], graveyard=["Shock"])
    t.cast(name)
    assert t.names() == ["Glorious Anthem"] and t.cards(player=1) == [] and hand(t, 0) == 0
    assert t.names("graveyard") == [name]


def test_switched() -> None:
    t = Chooser(["Inversion Behemoth", "Wall of Air", GIANT])
    t.to("BeginCombat", "Wall of Air")
    assert t.size("Wall of Air") == (5, 1) and t.size(GIANT) == (3, 3)


def test_the_armory() -> None:
    t = Chooser(["Alacrian Armory", "Bounding Felidar", BEAR])
    t.to("BeginCombat", "Bounding Felidar")
    t.attack("Bounding Felidar")
    assert t.size(BEAR) == (3, 4)
    t = Chooser(["Alacrian Armory", "N'Yami-Class Mother Ship"])
    t.to("BeginCombat", "N'Yami-Class Mother Ship")
    assert set(t.the("N'Yami-Class Mother Ship").types) == {"Artifact", "Creature"}


def test_what_they_have_in_black() -> None:
    t = Chooser([], ["Reap"], ["Black Knight", "Hypnotic Specter", BEAR], graveyard=[BEAR] * 3)
    t.cast("Reap", THEM, BEAR, BEAR)
    assert t.names("hand") == [BEAR] * 2
    t = Chooser([], ["Reap"], [BEAR], graveyard=[BEAR])
    t.cast("Reap", THEM)
    assert t.names("hand") == []


def test_first_strike_is_lost() -> None:
    t = Chooser(["Urborg", "Black Knight", BEAR])
    t.activate("Urborg", "Black Knight", Mode(0), nth=0)
    assert "FirstStrike" not in t.keywords("Black Knight")


@pytest.mark.parametrize(
    ("land", "picks", "blocks"),
    [(None, [], 0), ("Hammerheim", [], 1), ("Urborg", [Mode(1)], 1), ("Urborg", [Mode(0)], 0)],
)
def test_landwalk_is_lost(land: str | None, picks: list[Any], blocks: int) -> None:
    t = Chooser([land or "Wasteland", "Bog Wraith"], [], [GIANT])
    if land:
        t.activate(land, "Bog Wraith", *picks, nth=0)
    wraith = t.the("Bog Wraith").id
    while (d := t.game.decision) and d.reason != "Blockers":
        t.game.submit(T.Attack({wraith: THEM}) if d.reason == "Attackers" else T.Choose(0))
    assert d and isinstance(d.kind, T.DeclareBlockers) and len(d.kind.pairs) == blocks


def test_two_skeletons() -> None:
    t = Chooser(["Ozox, the Clattering King"], ["Doom Blade", "Murder", "Shock"])
    t.cast("Murder", "Ozox, the Clattering King")
    assert t.names() == ["Jumblebones"] and t.size("Jumblebones") == (2, 1)
    t.cast("Shock", "Jumblebones")
    assert "Ozox, the Clattering King" in t.names("hand")


def test_curses_watch() -> None:
    t = Chooser([], ["Curse of Surveillance"])
    t.cast("Curse of Surveillance", THEM)
    t.to("End")
    t.to("Upkeep", ME)
    assert t.drawn() == 1 and t.drawn(1) == 0


@pytest.mark.parametrize(
    "text",
    [
        "{T}: Target creature loses first strike or vigilance until end of turn.",
        "{T}: Defending player sacrifices a creature of their choice that isn't blocking it.",
    ],
)
def test_nearly_the_same(text: str) -> None:
    refused(text)
