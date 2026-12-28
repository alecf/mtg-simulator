"""Lines of single cards that are played less, in play.

What is expected here was written from the text and the rules, not from the definitions.
"""

from __future__ import annotations

import pytest
from test_keywords_given import PARSER, new
from test_library import OPPONENT
from test_rules_instructions_in_play import ANGEL, BEARS, ELVES, GIANT, INSTANT, SHOCK, SOL, SORCERY
from test_rules_lines import Lines, line, one, tokens
from test_rules_lines_spells_and_combat import (
    FOREST,
    GROW,
    KILL,
    LEADER,
    WALKER,
    Led,
    around,
    lands,
    play,
)

import mtg_cards.rules.lines_library_and_exile  # noqa: F401
from mtg_sim import types as T

PARSER.subtypes |= {
    "Chandra",
    "Demigod",
    "Elemental",
    "Equipment",
    "God",
    "Jace",
    "Nissa",
    "Rogue",
    "Spirit",
}
PARSER.subtypes |= {"Treasure", "Zombie"}

BIG = new("Test Seven", "Trample", "Creature — Bear", power="7", toughness="7")
BLADE = new("Test Fifth Blade", "Equipped creature gets +0/+1.\nEquip {1}", "Artifact — Equipment")


def test_unsealing() -> None:
    four = new("Test Power Four", "Trample", "Creature — Bear", power="4", toughness="4")
    unsealing = new(
        "Test Power Unsealing",
        line("Whenever you cast a creature spell with power 4, 5, or 6")
        + "\n"
        + line("Whenever you cast a creature spell with power 7 or greater"),
        "Enchantment",
    )
    t = Lines([unsealing, ELVES], hand=[ELVES, four, BIG], theirs=[GIANT])
    t.cast(ELVES)
    assert t.life()[1] == 20
    t.cast(four, OPPONENT)
    assert t.life()[1] == 16 and t.names(player=1) == [GIANT]
    t.cast(BIG)
    assert t.life()[1] == 12 and t.names(player=1) == [] and ELVES in t.names()


def test_ruxa() -> None:
    ruxa = one(
        "Ruxa", "Whenever ~ enters or attacks, return target creature card with no abilities"
    )
    t = Lines(hand=[ruxa], graveyard=[ELVES, BEARS])
    t.cast(ruxa)
    assert t.names("hand") == [BEARS] and t.names("graveyard") == [ELVES]


@pytest.mark.parametrize(("types", "life"), [("Legendary Enchantment", 21), ("Enchantment", 20)])
def test_altar(types: str, life: int) -> None:
    altar = one("Altar", "{T}: Add one mana of any color. If you control a God", "Artifact")
    other = new(f"Test {types}", "You have hexproof.", types)
    t = Lines([altar, other])
    t.activate(altar)
    assert t.life()[0] == life and t.mana() == 1


def test_froghemoth() -> None:
    frog = one(
        "Frog", "Whenever ~ deals combat damage to a player, exile up to that many", power="3"
    )
    shocked = new("Test Discarded", "Target player discards two cards.", SORCERY)
    t = Lines([frog], hand=[KILL, shocked], theirs=[BEARS], their_hand=[SHOCK, ELVES])
    t.cast(KILL, BEARS)
    t.cast(shocked, OPPONENT)
    t.attack(frog, picks=[BEARS, SHOCK])
    assert t.names("exile", 1) == sorted([BEARS, SHOCK]) and t.names("graveyard", 1) == [ELVES]
    assert dict(t.the(frog).counters) == {"+1/+1": 1} and t.life()[0] == 21


def test_undead_alchemist() -> None:
    alchemist = one(
        "Alchemist", "Whenever a creature card is put into an opponent's graveyard from their"
    )
    mill = new("Test Six Milled", "Target player mills a card.", SORCERY)
    t = Lines([alchemist], hand=[mill, KILL], library={BEARS: 9}, theirs=[BEARS])
    t.cast(mill, T.Player(0))
    t.cast(KILL, BEARS)
    assert tokens(t) == [] and t.names("graveyard", 1) == [BEARS]
    # On top of their library first.
    up = new("Test Upwards", "Put target creature on top of its owner's library.", INSTANT)
    t = Lines([alchemist], hand=[mill, up], theirs=[BEARS])
    t.cast(up, BEARS)
    t.cast(mill, OPPONENT)
    assert t.names("exile", 1) == [BEARS] and len(tokens(t)) == 1


@pytest.mark.parametrize(("name", "castable"), [("Shock", True), (BEARS, False)])
def test_chandra(name: str, castable: bool) -> None:
    chandra = one(
        "Chandra", "+1: Exile the top card of your library. If it's red", WALKER, loyalty="3"
    )
    t = Lines(hand=[chandra], library={name: 9})
    t.cast(chandra)
    t.activate(chandra)
    [card] = t.cards("exile")
    d = t.game.decision
    assert d and isinstance(d.kind, T.ChooseOne)
    assert (T.Cast(card.id) in d.kind.options) == castable
    if castable:
        play(t, card.id, OPPONENT)
        assert t.life()[1] == 18


def test_koll() -> None:
    koll = one("Koll", "Whenever another nontoken creature you control dies, if it was enchanted")
    t = Lines([koll, BLADE, BEARS, GIANT], hand=[KILL, KILL])
    t.activate(BLADE, BEARS)
    t.cast(KILL, BEARS)
    t.cast(KILL, GIANT)
    assert t.names("hand") == [BEARS] and GIANT in t.names("graveyard")


def test_memory_jar() -> None:
    jar = one("Jar", "{T}, Sacrifice ~: Each player exiles all cards from their hand", "Artifact")
    t = Lines([jar], hand=[BEARS, SHOCK], their_hand=[GIANT])
    t.activate(jar)
    assert (len(t.cards("hand")), len(t.cards("hand", 1))) == (7, 7)
    assert (len(t.cards("exile")), len(t.cards("exile", 1))) == (2, 1)
    t.to("End")
    assert t.names("hand") == sorted([BEARS, SHOCK]) and len(t.cards("hand", 1)) == 1
    assert t.cards("exile") == t.cards("exile", 1) == []


def test_double_down() -> None:
    double = one("Double", "Whenever you cast an outlaw spell, copy that spell", "Enchantment")
    rogue = new("Test Rogue", "Trample", "Creature — Rogue")
    t = Lines([double], hand=[rogue, BEARS])
    t.cast(BEARS)
    assert tokens(t) == []
    t.cast(rogue)
    [copy] = tokens(t)
    assert copy.name == rogue


def test_lost_in_the_maze() -> None:
    maze = one("Maze", "When ~ enters, tap X target creatures", "Enchantment", mana_cost="{X}{U}")
    t = Lines([BEARS], hand=[maze], theirs=[GIANT, ANGEL])
    t.cast(maze, 2, BEARS, GIANT)
    assert t.the(BEARS).tapped and t.the(GIANT).tapped and not t.the(ANGEL).tapped
    assert not t.the(BEARS).counters and dict(t.the(GIANT).counters) == {"stun": 1}


def test_black_cat() -> None:
    cat = one("Cat", "When ~ enters, look at the top nine cards of target opponent's library")
    t = Lines(hand=[cat])
    before = lands(t)
    t.cast(cat)
    exiled = t.cards("exile", 1)
    assert len(exiled) == 2 and t.game.observe(0).players[1].library_size == 38
    play(t, exiled[0].id)
    assert lands(t) == before + 1


def test_bandit() -> None:
    bandit = one("Bandit", "Whenever you cast your first spell during each opponent's turn")
    t = Lines([bandit], hand=[SHOCK, SHOCK, SHOCK])
    t.cast(SHOCK, OPPONENT)
    assert not t.cards("exile", 1)
    t.to("Upkeep")
    if t.game.decision and t.game.decision.player == 1:
        t.game.submit(T.Choose(0))
    t.cast(SHOCK, OPPONENT)
    assert len(t.cards("exile", 1)) == 1
    if t.game.decision and t.game.decision.player == 1:
        t.game.submit(T.Choose(0))
    t.cast(SHOCK, OPPONENT)
    assert len(t.cards("exile", 1)) == 1


@pytest.mark.parametrize("pays", [True, False])
def test_vraska(pays: bool) -> None:
    text = line("Whenever a nontoken creature an opponent controls dies, you may pay {1}")
    vraska = new(
        "Test Vraska", text.replace("Sacrifice ~", "Sacrifice this artifact"), "Creature — Bear"
    )
    t = Lines([vraska], hand=[KILL], theirs=[ANGEL])
    t.cast(KILL, ANGEL, yes=pays)
    assert (ANGEL in t.names()) == pays
    if pays:
        angel = t.the(ANGEL)
        assert set(angel.types) == {"Artifact"} and angel.subtypes == ("Treasure",) and angel.tapped


@pytest.mark.parametrize("kicked", [True, False])
def test_jace(kicked: bool) -> None:
    jace = new(
        "Test Jace",
        "Kicker {2}\n"
        + line("When ~ enters, if ~ was kicked, create a token")
        + "\n"
        + line("0: Draw a card and reveal it"),
        "Legendary Planeswalker — Jace",
        loyalty="4",
    )
    t = Lines(hand=[jace], library={BEARS: 9})
    t.cast(jace, kicked=kicked)
    loyal = sorted(c.counters["loyalty"] for c in t.cards() if c.name == jace)
    assert loyal == ([1, 4] if kicked else [4])
    if not kicked:
        t.activate(jace)
        assert t.the(jace).counters["loyalty"] == 2 and t.names("hand") == [BEARS]


def test_nissa() -> None:
    nissa = new(
        "Test Nissa",
        line("+1: Untap target land you control. You may have it become")
        + "\n"
        + line("−5: You may put a creature card with mana value less than or equal"),
        "Legendary Planeswalker — Nissa",
        loyalty="6",
    )
    t = Lines(hand=[nissa], graveyard=[ANGEL])
    t.cast(nissa)
    t.activate(nissa, ANGEL, nth=1)
    assert dict(t.the(ANGEL).counters) == {"+1/+1": 2}
    t = Lines(hand=[nissa])
    t.cast(nissa)
    t.activate(nissa, FOREST)
    [land] = [c for c in t.cards() if "Creature" in c.types]
    assert (land.power, land.toughness, land.tapped) == (3, 3, False) and "Land" in land.types


def test_whisperwood() -> None:
    wood = new(
        "Test Wood",
        line("At the beginning of your end step, manifest the top")
        + "\n"
        + line("Sacrifice ~: Until end of turn, face-up").replace("When ~", "When this creature"),
        "Creature — Elemental",
    )
    t = Lines([wood, BEARS], hand=[KILL])
    t.activate(wood)
    t.cast(KILL, BEARS)
    [made] = [c for c in t.cards() if c.face_down]
    assert (made.power, made.toughness) == (2, 2)
    t = Lines([wood])
    t.to("End")
    assert len([c for c in t.cards() if c.face_down]) == 1


def test_reyhan() -> None:
    reyhan = one("Reyhan", "Whenever a creature you control dies or is put into the command zone")
    for home in (True, False):
        t = Led(LEADER, reyhan, BEARS, hand=[GROW, KILL])
        t.cast(GROW, LEADER)
        t.cast(KILL, LEADER, *([LEADER] if home else []), BEARS)
        # It died, whether or not it then went to the command zone from the graveyard.
        assert t.size(BEARS) == (4, 4)


def test_obeka() -> None:
    obeka = one("Obeka", "Whenever ~ deals combat damage to a player, you get that many additional")
    gains = new("Test Gains", "At the beginning of your upkeep, you gain 1 life.", "Enchantment")
    t = Lines([obeka, gains])
    t.attack(obeka)
    t.to("End")
    assert t.life()[0] == 22


def test_stiltzkin() -> None:
    moogle = one("Moogle", "{2}, {T}: Target opponent gains control of another target permanent")
    t = Lines([moogle, SOL])
    t.activate(moogle, OPPONENT, SOL)
    assert t.names(player=1) == [SOL] and t.drawn() == 1


def test_mind_grind() -> None:
    grind = one(
        "Grind",
        "each opponent reveals cards from the top of their library until they reveal X",
        SORCERY,
        mana_cost="{X}{U}",
    )
    t = Lines(hand=[grind])
    t.cast(grind, 3)
    assert len(t.cards("graveyard", 1)) == 3


def test_conscription() -> None:
    conscription = one(
        "Conscription", "exile all creatures. For each card exiled this way", SORCERY
    )
    t = Lines([BEARS], hand=[conscription], theirs=[ANGEL])
    t.cast(conscription)
    [angel] = t.cards("exile", 1)
    around(t, "PrecombatMain")
    play(t, angel.id)
    assert t.names() == [ANGEL] and t.names("exile") == sorted([BEARS, conscription])


def test_epic_experiment() -> None:
    epic = one(
        "Epic",
        "exile the top X cards of your library. You may cast instant",
        SORCERY,
        mana_cost="{X}{U}",
    )
    t = Lines(hand=[epic], library={SHOCK: 9})
    t.cast(epic, 2, SHOCK, OPPONENT, SHOCK, OPPONENT)
    assert t.life()[1] == 16 and t.names("exile") == []
    t = Lines(hand=[epic], library={BEARS: 9})
    t.cast(epic, 2)
    assert t.names("graveyard") == sorted([BEARS, BEARS, epic])


def test_contingency() -> None:
    bane = one(
        "Bane", "counter target spell. If that spell targets a commander you control", INSTANT
    )
    for target, drawn in ((LEADER, 1), (BEARS, 0)):
        t = Led(LEADER, BEARS, hand=[bane, SHOCK])
        t.start(SHOCK, target)
        t.cast(bane, SHOCK)
        assert target in t.names() and len(t.cards("hand")) == drawn


# ---- What was refused before there were words for it ----


def test_those_that_were_goaded_cannot_block() -> None:
    text = (
        "When ~ enters, goad all creatures your opponents control. Until your next turn, those "
        "creatures can't block."
    )
    goads = new("Test Goads", text, "Creature — Bear")
    later = new("Test Flashy", "Flash", "Creature — Bear")
    t = Lines([ELVES], hand=[goads], theirs=[GIANT], their_hand=[later])
    t.cast(goads)
    t.game.submit(T.Choose(0))
    t.cast(later)  # It wasn't there.
    while t.game.decision and t.game.decision.reason != "Blockers":
        if t.game.decision.reason == "Attackers":
            t.game.submit(T.Attack({t.the(ELVES).id: OPPONENT}))
        else:
            t.game.submit(T.Choose(0))
    d = t.game.decision
    assert d and isinstance(d.kind, T.DeclareBlockers)
    assert {blocker for blocker, _ in d.kind.pairs} == {t.the(later).id}


def test_the_last_turn() -> None:
    text = "Take an extra turn after this one. At the beginning of that turn's end step, you lose the game."
    last = new("Test Last Turn", text, SORCERY)
    t = Lines(hand=[last])
    turn = t.game.observe(0).turn
    t.cast(last)
    seen = set()
    while t.game.decision:
        view = t.game.observe(0)
        seen.add((view.turn - turn, view.step))
        d = t.game.decision
        t.game.submit(T.Choose(0)) if d.reason == "Priority" else t.answer([], True, False)
    # Not at the end of this turn, and the opponent has none.
    assert (0, "End") in seen and (1, "End") in seen and (2, "Upkeep") not in seen


def test_less_for_each_target() -> None:
    cheap = new(
        "Test Per Target", "Spells you cast cost {1} less to cast for each target.", "Artifact"
    )
    two = new("Test Two Down", "Destroy two target creatures.", INSTANT, mana_cost="{4}")
    none = new("Test None Down", "You gain 1 life.", INSTANT, mana_cost="{4}")
    for spell, targets, paid in ((two, [BEARS, GIANT], 2), (none, [], 4)):
        t = Lines([cheap], hand=[spell], theirs=[BEARS, GIANT])
        t.cast(spell, *targets)
        assert sum(c.tapped for c in t.cards()) == paid
