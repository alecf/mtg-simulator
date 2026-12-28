"""Still more lines of single cards, in play.

What is expected here was written from the text and the rules, not from the definitions.
"""

from __future__ import annotations

from typing import Any

import pytest
from test_keywords_given import PARSER, new
from test_library import LANDS, LIBRARY, OPPONENT
from test_rules_choices import Mode
from test_rules_instructions_in_play import ANGEL, BEARS, ELVES, GIANT, INSTANT, SHOCK, SOL, SORCERY
from test_rules_lines import Lines, line, one, tokens

from mtg_sim import Game, Permanent, Position, Side
from mtg_sim import types as T

PARSER.subtypes |= {
    "Aura",
    "Beast",
    "Cat",
    "Dragon",
    "Equipment",
    "Forest",
    "Fractal",
    "Human",
    "Insect",
    "Jace",
}
PARSER.subtypes |= {
    "Lesson",
    "Liliana",
    "Rogue",
    "Town",
    "Treasure",
    "Vampire",
    "Werewolf",
    "Wolf",
    "Zombie",
    "Plains",
}
PARSER.subtypes |= {"Island", "Swamp", "Mountain", "Elf"}

ME = T.Player(0)
FOREST, STONE, GROWTH = "Forest", "Mind Stone", "Giant Growth"
KILL = new("Test Killing", "Destroy target creature.", INSTANT)
GROW = new("Test Grow", "Put two +1/+1 counters on target creature.", SORCERY)
RAISE = new(
    "Test Raising", "Return target creature card from your graveyard to the battlefield.", SORCERY
)
DRAW = new("Test One Card", "Draw a card.", SORCERY)
WALKER = "Legendary Planeswalker — Liliana"


def lands(t: Lines, player: int = 0) -> int:
    return len([c for c in t.cards(player=player) if "Land" in c.types])


def play(t: Lines, card: int, *picks: Any, yes: bool = True) -> None:
    """Cast or play this card, wherever it is."""
    d = t.game.decision
    assert d and isinstance(d.kind, T.ChooseOne)
    [i] = [
        i
        for i, o in enumerate(d.kind.options)
        if isinstance(o, (T.Cast, T.PlayLand)) and getattr(o, "card", None) == card
    ]
    t.game.submit(T.Choose(i))
    t.settle(*picks, yes=yes)


def offered(t: Lines, card: int) -> bool:
    d = t.game.decision
    assert d and isinstance(d.kind, T.ChooseOne)
    return any(getattr(o, "card", None) == card for o in d.kind.options)


def around(t: Lines, step: str, *picks: Any, turns: int = 2, yes: bool = True) -> None:
    """Until this step so many turns from now."""
    turn, left = t.game.observe(0).turn, list(picks)
    for _ in range(600):
        view, d = t.game.observe(0), t.game.decision
        assert d
        if (
            view.turn >= turn + turns
            and view.step == step
            and d.reason == "Priority"
            and not view.stack
        ):
            assert not left, left
            return
        if d.reason == "Priority":
            t.game.submit(T.Choose(0))
        else:
            t.answer(left, yes, False)
    raise AssertionError(step)


# ---- Mana, lands, and costs ----


def test_boseiju() -> None:
    boseiju = one(
        "Boseiju",
        "{1}{G}, Discard this card: Destroy target artifact",
        "Legendary Land",
        "{T}: Add {G}.\n",
    )
    t = Lines(hand=[boseiju], theirs=[SOL])
    there = lands(t, 1)
    t.activate(boseiju, SOL, FOREST)
    assert t.names(player=1) == [] and lands(t, 1) == there + 1
    assert t.names("graveyard") == [boseiju]


def test_boseiju_costs_less() -> None:
    chief = new("Test Chief", "", "Legendary Creature — Bear")
    t = Lines([chief], hand=["Test Boseiju"], theirs=[SOL])
    before = sum(c.tapped for c in t.cards())
    t.activate("Test Boseiju", SOL, FOREST)
    assert sum(c.tapped for c in t.cards()) == before + 1


def test_beacon() -> None:
    beacon = one("Beacon", "{1}, {T}: Add two mana of different colors", "Land")
    t = Lines([beacon])
    t.activate(beacon)
    mana = [getattr(m, "kind", m) for m in t.game.observe(0).players[0].mana]
    assert len(mana) == 2 and mana[0] != mana[1]


def test_multiverse() -> None:
    multiverse = one(
        "Multiverse",
        "Once during each of your turns, you may cast a spell from your hand",
        "Enchantment",
    )
    t = Lines([multiverse], hand=[GIANT, ANGEL])
    t.way = T.PayAlternativeCost
    t.cast(GIANT)
    assert not any(c.tapped for c in t.cards())
    t.cast(ANGEL)
    assert any(c.tapped for c in t.cards())


# ---- Turns ----


def test_second_sun() -> None:
    sphinx = one("Sphinx", "At the beginning of each of your postcombat main phases")
    t = Lines([sphinx, SOL])
    t.activate(SOL)
    turn = t.game.observe(0).turn
    t.to("End")
    assert t.game.observe(0).turn == turn and t.drawn() == 1 and not t.the(SOL).tapped


def test_bumi() -> None:
    bumi = one("Bumi", "Whenever ~ deals combat damage to a player, untap all lands")
    t = Lines([bumi, BEARS])
    combats: list[int] = []
    while t.game.observe(0).step != "End":
        d = t.game.decision
        assert d
        if d.reason == "Attackers":
            assert isinstance(d.kind, T.DeclareAttackers)
            combats.append(len(d.kind.pairs))
            t.game.submit(T.Attack({} if len(combats) > 1 else {t.the(bumi).id: OPPONENT}))
        elif d.reason == "Priority":
            t.game.submit(T.Choose(0))
        else:
            t.answer([], True, False)
    # Nothing but land creatures could attack in the second one.
    assert combats[0] > 0 and sum(combats[1:]) == 0


# ---- What enters and leaves ----


def test_celes() -> None:
    celes = one("Celes", "Whenever one or more other creatures you control enter, if one or more")
    t = Lines([celes], hand=[ELVES, RAISE], graveyard=[BEARS])
    t.cast(ELVES)
    assert t.size(celes) == (2, 2)
    t.cast(RAISE, BEARS)
    assert (t.size(celes), t.size(BEARS), t.size(ELVES)) == ((3, 3), (3, 3), (2, 2))


def test_yedora() -> None:
    yedora = one("Yedora", "Whenever another nontoken creature you control dies, you may return it")
    t = Lines([yedora, GIANT], hand=[KILL])
    before = lands(t)
    t.cast(KILL, GIANT)
    assert lands(t) == before + 1 and t.names("graveyard") == [KILL]
    [forest] = [c for c in t.cards() if "Forest" in c.subtypes and c.face_down]
    assert set(forest.types) == {"Land"}


def test_rose_room() -> None:
    treasurer = one(
        "Treasurer", "Whenever another creature you control enters, create a Treasure token if"
    )
    t = Lines([treasurer], hand=[ELVES, ELVES, ELVES])
    t.cast(ELVES)
    t.cast(ELVES)
    assert len(tokens(t)) == 2
    t.cast(ELVES, 3, OPPONENT)
    assert len(tokens(t)) == 2 and t.life()[1] == 17


def test_another_round() -> None:
    comes = new("Test Comes", "When ~ enters, you gain 1 life.", "Creature — Bear")
    again = one(
        "Round",
        "exile any number of creatures you control, then return",
        SORCERY,
        mana_cost="{X}{W}",
    )
    t = Lines([comes], hand=[again])
    t.cast(again, 2, comes, comes, comes)
    assert t.life()[0] == 23


def test_cosmic() -> None:
    cosmic = one("Cosmic", "if a permanent you control would be put into a graveyard", INSTANT)
    t = Lines([BEARS], hand=[cosmic, KILL], theirs=[GIANT])
    t.cast(cosmic)
    t.cast(KILL, BEARS)
    assert t.names("exile") == [BEARS]
    t.to("End")
    assert t.names() == [BEARS]


def test_flood() -> None:
    flood = one("Flood", "return all nonland permanents to their owners' hands", SORCERY)
    for mine, there in (([BEARS, ELVES, SOL, STONE], [GIANT]), ([BEARS, ELVES, SOL], [])):
        t = Lines(mine, hand=[flood, GIANT], theirs=[ANGEL])
        t.cast(flood, *there)
        assert t.names() == there and t.names(player=1) == []


def test_grave_betrayal() -> None:
    betrayal = one(
        "Betrayal", "Whenever a creature you don't control dies, return it", "Enchantment"
    )
    t = Lines([betrayal], hand=[KILL], theirs=[GIANT])
    t.cast(KILL, GIANT)
    t.to("End")
    giant = t.the(GIANT)
    assert t.names() == sorted([betrayal, GIANT]) and (giant.power, giant.toughness) == (4, 4)
    assert {"Zombie", "Giant"} <= set(giant.subtypes) and set(giant.colors) == {"Red", "Black"}


def test_faerie_artisans() -> None:
    artisans = one("Artisans", "Whenever a nontoken creature an opponent controls enters")
    t = Lines([artisans], their_hand=[ELVES, ELVES], active=1)
    while t.game.decision and t.game.decision.player != 1:
        t.game.submit(T.Choose(0))
    for _ in range(2):
        t.cast(ELVES)
        [made] = tokens(t)
        assert "Artifact" in made.types


def test_ajanis_chosen() -> None:
    chosen = one("Chosen", "Whenever an enchantment you control enters, create a 2/2 white Cat")
    holy = new(
        "Test Holy", "Enchant creature\nEnchanted creature gets +1/+2.", "Enchantment — Aura"
    )
    t = Lines([chosen], hand=[holy])
    t.cast(holy, chosen)
    [cat] = tokens(t)
    assert (cat.power, cat.toughness) == (3, 4) and t.size(chosen) == (2, 2)


def test_uchuulon() -> None:
    ooze = one("Ooze", "At the beginning of your end step, exile up to one target creature card")
    for theirs, made in (([BEARS], 1), ([], 0)):
        t = Lines([ooze], hand=[KILL], theirs=theirs)
        if theirs:
            t.cast(KILL, BEARS)
        t.to("End", *theirs)
        assert len(tokens(t)) == made


# ---- Exile and what may be played ----


def test_tinybones() -> None:
    bones = new(
        "Test Bones",
        line("Whenever an opponent discards a card, exile it")
        + "\n"
        + line("During your turn, you may play cards you don't own"),
        "Creature — Rogue",
    )
    rot = new("Test Rot", "Target player discards a card.", SORCERY)
    t = Lines([bones], hand=[rot], their_hand=[GIANT])
    t.cast(rot, OPPONENT)
    [giant] = t.cards("exile", 1)
    play(t, giant.id)
    assert GIANT in t.names()


def test_valgavoth() -> None:
    eater = new(
        "Test Eater",
        line("If a card you didn't control would be put")
        + "\n"
        + line("During your turn, you may play cards exiled with ~. If"),
        "Creature — Bear",
    )
    t = Lines([eater], hand=[KILL, SHOCK], theirs=[GIANT])
    t.cast(KILL, GIANT)
    assert t.names("graveyard") == [KILL]
    [giant] = t.cards("exile", 1)
    play(t, giant.id)
    assert GIANT in t.names() and t.life()[0] == 16
    around(t, "Upkeep", turns=1)
    assert not t.cards("exile", 1)


def test_gwenom() -> None:
    gwenom = one("Gwenom", "Whenever ~ attacks, until end of turn, you may look at the top")
    t = Lines([gwenom], library={ELVES: 9})
    t.attack(gwenom)
    top = next(iter(t.game.observe(0).players[0].library.values()))
    play(t, top.id)
    assert ELVES in t.names() and t.life()[0] == 19


def test_capstone() -> None:
    capstone = one(
        "Capstone",
        "exile cards from the top of your library until you exile cards with total",
        SORCERY,
    )
    t = Lines(hand=[capstone], library={BEARS: 9})
    t.cast(capstone, BEARS, BEARS)
    assert t.names() == [BEARS, BEARS] and t.names("exile") == []
    t = Lines(hand=[capstone], library={SOL: 1})
    t.cast(capstone, SOL)
    assert t.names() == [SOL]


def test_laughter() -> None:
    start = "each opponent exiles cards from the top of their library until that player"
    laughter = one("Laughter", start, SORCERY)
    up = new("Test Atop", "Put target creature on top of its owner's library.", INSTANT)
    big = new("Test Twenty", "Trample", "Creature — Bear", mana_cost="{20}")
    t = Lines(hand=[laughter, up], theirs=[big])
    t.cast(up, big)
    t.cast(laughter)
    assert t.names("exile", 1) == [big]
    t = Lines(hand=[laughter])
    t.cast(laughter)
    # Lands have no mana value.
    assert t.game.observe(0).players[1].library_size == 0


def test_courage() -> None:
    courage = one(
        "Courage",
        "Whenever a source you control deals noncombat damage to an opponent, you may exile",
        "Enchantment",
    )
    t = Lines([courage], hand=[SHOCK], library={ELVES: 9})
    t.cast(SHOCK, OPPONENT)
    first, _ = t.cards("exile")
    play(t, first.id)
    assert ELVES in t.names()


def test_vivien() -> None:
    vivien = one(
        "Vivien",
        "−2: Look at the top three cards of your library. Exile one face down",
        WALKER,
        loyalty="4",
    )
    for name in (BEARS, SHOCK):
        t = Lines(hand=[vivien], library={name: 9})
        t.cast(vivien)
        t.activate(vivien)
        [card] = t.cards("exile")
        assert offered(t, card.id) == (name == BEARS)


def test_elder_brain() -> None:
    brain = one("Brain", "Whenever ~ attacks a player, exile all cards from that player's hand")
    t = Lines([brain], their_hand=[ELVES, SHOCK])
    t.attack(brain)
    assert t.names("exile", 1) == sorted([ELVES, SHOCK]) and len(t.cards("hand", 1)) == 2
    [elves] = [c for c in t.cards("exile", 1) if c.name == ELVES]
    play(t, elves.id)
    assert ELVES in t.names()


def test_surge() -> None:
    surge = one(
        "Surge", "exile target instant or sorcery card from your graveyard. Creatures", SORCERY
    )
    t = Lines([BEARS], hand=[surge], graveyard=[SHOCK])
    t.cast(surge, SHOCK)
    assert t.size(BEARS) == (3, 2)
    t.attack(BEARS, picks=[SHOCK, OPPONENT])
    assert t.life()[1] == 15


def test_kindred_summons() -> None:
    summons = one("Summons", "choose a creature type. Reveal cards from the top", INSTANT)
    t = Lines([ELVES, ELVES], hand=[summons], library={BEARS: 3, ELVES: 3})
    t.cast(summons, "Elf")
    assert t.names().count(ELVES) == 4 and BEARS not in t.names()
    assert t.game.observe(0).players[0].library_size == 4


# ---- Combat, damage, control ----


def test_emrakul_is_safe() -> None:
    emrakul = one(
        "Emrakul",
        "Flying, protection from spells and from permanents that were cast",
        "Creature — Eldrazi",
    )
    pings = new("Test Pings", "{T}: ~ deals 1 damage to target creature.", "Artifact")
    old = new("Test Old Pings", "{T}: ~ deals 1 damage to target creature.", "Artifact")
    t = Lines([emrakul, old, BEARS], hand=[SHOCK, pings])
    t.cast(SHOCK, BEARS)
    t.cast(pings)
    assert not t.options(T.Activate, pings) and t.options(T.Activate, old)


def test_not_of_this_world() -> None:
    world = new(
        "Test World",
        line("counter target spell or ability that targets a permanent"),
        INSTANT,
        mana_cost="{7}",
    )
    big = new("Test Big", "Trample", "Creature — Bear", power="8", toughness="8")
    t = Lines([big, BEARS], hand=[world, SHOCK])
    t.start(SHOCK, big)
    tapped = sum(c.tapped for c in t.cards())
    t.cast(world, SHOCK)
    assert sum(c.tapped for c in t.cards()) == tapped and t.pile(SHOCK) == 1
    t = Lines([big, BEARS], hand=[world, SHOCK])
    t.start(SHOCK, BEARS)
    tapped = sum(c.tapped for c in t.cards())
    t.cast(world, SHOCK)
    assert sum(c.tapped for c in t.cards()) == tapped + 7 and BEARS in t.names()


def test_ur_dragon() -> None:
    dragon = one(
        "Ur", "Whenever one or more Dragons you control attack, draw that many", "Creature — Dragon"
    )
    other = new("Test Other Dragon", "Flying", "Creature — Dragon")
    t = Lines([dragon, other], hand=[GIANT])
    t.attack(dragon, other, picks=[GIANT])
    assert t.drawn() == 2 and GIANT in t.names()


def test_tamiyo() -> None:
    tamiyo = one(
        "Tamiyo", "+1: Choose up to two target creatures. Until your next turn", WALKER, loyalty="4"
    )
    t = Lines([BEARS, GIANT, ELVES], hand=[tamiyo])
    t.cast(tamiyo)
    t.activate(tamiyo, BEARS, GIANT)
    t.attack(BEARS, GIANT, ELVES)
    assert t.drawn() == 2


def test_neheb() -> None:
    neheb = one(
        "Neheb", "Whenever ~ deals combat damage to a player or planeswalker, you may discard"
    )
    t = Lines([neheb], hand=[BEARS, GIANT, SOL])
    t.attack(neheb, picks=[BEARS, GIANT])
    assert t.drawn() == 2 and t.mana() == 2
    t.to("End")
    assert t.mana() == 2


def test_sorin_takes() -> None:
    sorin = one(
        "Sorin", "−6: Gain control of target creature. It becomes a Vampire", WALKER, loyalty="7"
    )
    for mine, counters in (([], {}), ([ANGEL], {"lifelink": 1})):
        t = Lines(mine, hand=[sorin], theirs=[GIANT])
        t.cast(sorin)
        t.activate(sorin, GIANT)
        giant = t.the(GIANT)
        assert GIANT in t.names() and {"Giant", "Vampire"} <= set(giant.subtypes)
        assert dict(giant.counters) == counters


def test_sorin_raises() -> None:
    sorin = one(
        "Lord", "−6: Destroy up to three target creatures and/or other", WALKER, loyalty="7"
    )
    t = Lines(hand=[sorin], theirs=[GIANT, BEARS, "Darksteel Myr"])
    t.cast(sorin)
    t.activate(sorin, GIANT, BEARS, "Darksteel Myr")
    assert t.names() == sorted([sorin, GIANT, BEARS]) and t.names(player=1) == ["Darksteel Myr"]


def test_hope() -> None:
    hope = one(
        "Hope", "Sacrifice ~: Until your next turn, target player who was dealt combat damage"
    )
    t = Lines([hope], their_hand=[SHOCK, ELVES])
    assert not t.options(T.Activate, hope)
    t.attack(hope)
    t.activate(hope, OPPONENT)
    while not (
        t.game.observe(0).step == "PrecombatMain"
        and t.game.decision
        and t.game.decision.player == 1
        and t.game.observe(0).active == 1
    ):
        d = t.game.decision
        assert d
        t.game.submit(T.Choose(0)) if d.reason == "Priority" else t.answer([], True, False)
    assert not t.options(T.Cast, SHOCK) and t.options(T.Cast, ELVES)


def test_solemnity() -> None:
    solemnity = one("Solemn", "Counters can't be put on artifacts, creatures", "Enchantment")
    t = Lines([solemnity, BEARS], hand=[GROW])
    t.cast(GROW, BEARS)
    assert t.size(BEARS) == (2, 2)


def test_cloud() -> None:
    cloud = one("Cloud", "Whenever ~ attacks, draw a card for each equipped attacking")
    blade = new("Test Blade", "Equipped creature gets +5/+5.\nEquip {1}", "Artifact — Equipment")
    t = Lines([cloud, blade, BEARS])
    t.activate(blade, cloud)
    t.attack(cloud, BEARS)
    assert t.drawn() == 1 and len(tokens(t)) == 2


def test_shay() -> None:
    shay = one("Shay", "{1}: Permanents your opponents control lose hexproof")
    t = Lines([shay], hand=[KILL], theirs=["Darksteel Myr"])
    t.activate(shay)
    t.cast(KILL, "Darksteel Myr")
    assert t.names(player=1) == []


def test_swashbuckler() -> None:
    buckler = one("Buckler", "Whenever you attack, you may sacrifice one or more Treasures")
    chest = new("Test Chest", "Create two Treasure tokens.", SORCERY)
    t = Lines([buckler, BEARS], hand=[chest])
    t.cast(chest)
    ids = [c.id for c in tokens(t)]
    t.attack(buckler, BEARS, picks=[*ids, buckler, BEARS])
    assert t.life()[1] == 12


def test_kharn() -> None:
    kharn = new(
        "Test Kharn",
        line("When you lose control of ~, draw two")
        + "\n"
        + line("If damage would be dealt to ~, prevent"),
        "Creature — Bear",
    )
    t = Lines([kharn], hand=[SHOCK])
    t.cast(SHOCK, kharn)
    assert t.names(player=1) == [kharn] and t.drawn() == 2 and t.drawn(1) == 0


def test_pyre() -> None:
    pyre = one(
        "Pyre",
        "{2}, {T}, Sacrifice a creature: Search your library for a creature card",
        "Artifact",
    )
    three = new("Test Three", "Trample", "Creature — Elf", mana_cost="{1}{G}")
    t = Lines([pyre, ELVES], library={three: 1, BEARS: 9})
    t.activate(pyre, three)
    assert t.names() == sorted([pyre, three])


def test_jeska() -> None:
    jeska = one("Jeska", "0: Choose target creature. Until your next turn", WALKER, loyalty="3")
    t = Lines([BEARS, ELVES], hand=[jeska])
    t.cast(jeska)
    t.activate(jeska, BEARS)
    t.attack(BEARS, ELVES)
    assert t.life()[1] == 20 - 6 - 1


def test_assault_suit() -> None:
    suit = one(
        "Suit",
        "At the beginning of each opponent's upkeep, you may have that player gain control of equipped",
        "Artifact — Equipment",
        "Equip {1}\n",
    )
    t = Lines([suit, BEARS])
    t.activate(suit, BEARS)
    turn = t.game.observe(0).turn
    t.to("Upkeep")
    assert t.game.observe(0).turn == turn + 1 and t.names(player=1) == [BEARS]
    around(t, "Upkeep", turns=1)
    assert BEARS in t.names()


@pytest.mark.parametrize("gives", [True, False])
def test_slicer(gives: bool) -> None:
    PARSER.subtypes.add("Robot")
    slicer = one(
        "Slicer",
        "At the beginning of each opponent's upkeep, you may have that player gain control of ~",
        "Artifact Creature — Robot",
    )
    t = Lines([slicer])
    t.to("Upkeep", yes=gives)
    assert t.names(player=1) == ([slicer] if gives else [])


def test_spirit_dragons() -> None:
    call = one(
        "Call",
        "At the beginning of your upkeep, for each color, put a +1/+1 counter on a Dragon",
        "Enchantment",
    )
    dragons = [
        new(f"Test {c} Dragon", "Flying", "Creature — Dragon", mana_cost=f"{{{c}}}")
        for c in "WUBRG"
    ]
    for n, over in ((5, True), (4, False)):
        t = Lines([call, *dragons[:n]])
        won = False
        for _ in range(300):
            d = t.game.decision
            if d is None:
                won = True
                break
            if t.game.observe(0).turn >= 7 and t.game.observe(0).step == "PrecombatMain":
                break
            t.game.submit(T.Choose(0)) if d.reason == "Priority" else t.answer([], True, False)
        assert won == over


def test_calendar() -> None:
    calendar = one("Calendar", "Whenever you untap one or more permanents during", "Artifact")
    t = Lines([calendar, SOL])
    t.activate(SOL)
    around(t, "Upkeep")
    assert dict(t.the(calendar).counters) == {"time": 1}


def test_moonmist() -> None:
    mist = one("Mist", "transform all Humans. Prevent all combat damage", INSTANT)
    wolf = new("Test Wolf", "Trample", "Creature — Wolf")
    t = Lines([wolf, BEARS], hand=[mist])
    t.cast(mist)
    t.attack(wolf, BEARS)
    assert t.life()[1] == 18


def test_bulwark() -> None:
    bulwark = new(
        "Test Bulwark",
        "Defender\n{2}: Until end of turn, target creature with defender gains haste, can attack as though it didn't "
        "have defender, and assigns combat damage equal to its toughness rather than its power. Activate only as a "
        "sorcery.",
        "Creature — Bear",
        power="0",
        toughness="4",
    )
    t = Lines([bulwark])
    t.activate(bulwark, bulwark)
    t.attack(bulwark)
    assert t.life()[1] == 16


# ---- Counters and counting ----


def test_toph() -> None:
    toph = one("Toph", "Whenever you cast a spell, earthbend 1. If that spell is a Lesson")
    lesson = new("Test Lesson", "You gain 1 life.", "Sorcery — Lesson")
    for spell, size in ((lesson, 2), (DRAW, 1)):
        t = Lines([toph], hand=[spell])
        t.cast(spell)
        [land] = [c for c in t.cards() if {"Land", "Creature"} <= set(c.types)]
        assert (land.power, land.toughness) == (size, size)


def test_grist() -> None:
    grist = one("Grist", "+1: Create a 1/1 black and green Insect", WALKER, loyalty="3")
    for name, counters in ((KILL, {}), ("Dark Ritual", {"deathtouch": 1})):
        if name == KILL:
            name = SHOCK
        t = Lines(hand=[grist], library={name: 9})
        t.cast(grist)
        t.activate(grist)
        [insect] = tokens(t)
        assert dict(insect.counters) == counters and len(t.cards("graveyard")) == 2


def test_role_model() -> None:
    model = one("Model", "At the beginning of your second main phase, if ~ is tapped, put a flying")
    t = Lines([model])
    t.attack(model)
    t.settle(Mode(1))
    assert dict(t.the(model).counters) == {"lifelink": 1}


def test_hornbeetle() -> None:
    beetle = one(
        "Beetle",
        "At the beginning of your end step, create a 1/1 green Insect creature token for each",
    )
    t = Lines([beetle, BEARS], hand=[GROW, GROW])
    t.cast(GROW, BEARS)
    t.cast(GROW, beetle)
    t.to("End")
    assert len(tokens(t)) == 4


def test_cream() -> None:
    cream = one(
        "Cream", "Whenever a creature you control enters, you may look at the top X", "Enchantment"
    )
    t = Lines([cream], hand=[GIANT, DRAW], library={SHOCK: 1, SOL: 1, FOREST: 1})
    t.cast(GIANT, SOL)
    t.cast(DRAW)
    assert t.names("hand") == [SOL]


def test_fingers() -> None:
    fingers = one(
        "Fingers",
        "When you cast this spell, reveal cards from the top of your library until",
        mana_cost="{X}{B}",
    )
    t = Lines(hand=[fingers], library={BEARS: 5, SHOCK: 5})
    t.cast(fingers, 3)
    assert t.names("graveyard") == [BEARS] * 3 and t.game.observe(0).players[0].library_size == 7


def test_stampede() -> None:
    stampede = one("Stampede", "starting with you, each player votes for wild or free", SORCERY)
    t = Lines(hand=[stampede, SOL], library={BEARS: 5, SHOCK: 5})
    t.cast(stampede, Mode(0), Mode(1), SOL)
    assert t.names() == sorted([BEARS, SOL])


def test_psyche() -> None:
    psyche = new(
        "Test Psyche",
        "Each player shuffles the cards from their hand into their library, then draws that many cards.\n"
        + line("if you control three or more artifacts"),
        SORCERY,
    )
    for mine, life in (([SOL, STONE, "Darksteel Myr"], 18), ([SOL], 20)):
        t = Lines(mine, hand=[psyche, SHOCK], their_hand=[BEARS, GIANT])
        t.cast(psyche)
        assert len(t.cards("hand")) == 1 and len(t.cards("hand", 1)) == 2 and t.life()[1] == life


def test_wandering() -> None:
    wandering = one("Wandering", "search your library for a basic land card or Town card", INSTANT)
    t = Lines([BEARS], hand=[wandering], library={FOREST: 5})
    before = lands(t)
    t.cast(wandering, FOREST, BEARS)
    assert lands(t) == before + 1 and t.size(BEARS) == (3, 3)


def test_farmer() -> None:
    farmer = one("Farmer", "{T}: Put target land card in a graveyard that was milled this turn")
    mill = new("Test Two Milled", "Target player mills two cards.", SORCERY)
    t = Lines([farmer], hand=[mill], graveyard=[FOREST], library={"Plains": 9})
    assert not t.options(T.Activate, farmer)
    before = lands(t)
    t.cast(mill, ME)
    t.activate(farmer)
    assert lands(t) == before + 1 and len(t.cards("graveyard")) == 3


def test_ring() -> None:
    ring = new("Test Ring One", line("the Ring tempts you, then each player mills cards"), SORCERY)
    t = Lines([GIANT], hand=[ring])
    t.cast(ring, GIANT)
    assert len(t.cards("graveyard")) == 4 and len(t.cards("graveyard", 1)) == 3


def test_nelly() -> None:
    nelly = one(
        "Nelly",
        "Whenever one or more creatures an opponent controls deal combat damage to one or more",
    )
    t = Lines([nelly], theirs=[BEARS])
    done = False
    while not (done and t.game.observe(0).step == "PostcombatMain"):
        d = t.game.decision
        assert d
        if d.reason == "Attackers" and d.player == 1:
            t.game.submit(T.Attack({t.the(BEARS).id: ME}))
            done = True
        elif d.reason == "Priority":
            t.game.submit(T.Choose(0))
        else:
            t.answer([], True, False)
    assert t.drawn() == 0  # You aren't one of your opponents.


def test_hall() -> None:
    hall = one(
        "Hall", "{5}: ~ becomes a copy of target creature you control", "Land", "{T}: Add {C}.\n"
    )
    chief = new("Test Chief", "", "Legendary Creature — Bear")
    t = Lines([hall, chief])
    t.activate(hall, chief)
    assert t.names() == [chief, chief]


def test_goblins_shadow() -> None:
    shadow = new(
        "Test Shadow Goblin",
        "Whenever you play a land or cast a spell from anywhere other than your hand, Test Shadow "
        "Goblin deals 1 damage to each opponent.",
        "Enchantment",
    )
    back = new(
        "Test Back", "You may play lands and cast spells from your graveyard.", "Enchantment"
    )
    t = Lines([shadow, back], hand=[ELVES], graveyard=[BEARS, FOREST])
    t.cast(ELVES)
    assert t.life()[1] == 20
    t.cast(BEARS)
    t.land(FOREST)
    assert t.life()[1] == 18


def test_flamerush() -> None:
    rider = one(
        "Rider", "Whenever ~ attacks, create a token that's a copy of another target attacking"
    )
    t = Lines([rider, GIANT])
    t.attack(rider, GIANT)
    assert t.life()[1] == 20 - 2 - 3 - 3 and tokens(t) == []


def test_deekah() -> None:
    deekah = new(
        "Test Deekah",
        "Whenever you cast an instant or sorcery spell, "
        + line("create a 0/0 green and blue Fractal")[0].lower()
        + line("create a 0/0 green and blue Fractal")[1:],
        "Creature — Bear",
    )
    t = Lines([deekah], hand=["Divination"])
    t.cast("Divination")
    [made] = tokens(t)
    assert (made.power, made.toughness) == (3, 3)


# ---- With a commander, and more of what came before ----


class Led(Lines):
    """A game with a commander on the battlefield."""

    def __init__(self, leader: str, *mine: str, hand: Any = (), theirs: Any = ()) -> None:
        me = Side([*LANDS, Permanent(leader, commander=True), *mine], hand=hand, library=LIBRARY)
        them = Side([*LANDS, *theirs], library=LIBRARY)
        position = Position([me, them], step="PrecombatMain", turn=5)
        self.game = Game(
            position, seed=1, auto_forced=False, check_invariants=True, commander="Commander"
        )


LEADER = "Isamaru, Hound of Konda"


@pytest.mark.parametrize(("name", "counters"), [(LEADER, {"+1/+1": 1}), (ELVES, {})])
def test_opal_palace(name: str, counters: dict[str, int]) -> None:
    palace = one("Palace", "{1}, {T}: Add one mana of any color in your commander's color", "Land")
    hand = [KILL] if name == LEADER else [ELVES]
    t = Led(LEADER, palace, hand=hand)
    if name == LEADER:
        t.cast(KILL, LEADER, LEADER)
    t.activate(palace)
    d = t.game.decision
    assert d and isinstance(d.kind, T.ChooseOne)
    casts = [o for o in d.kind.options if isinstance(o, T.Cast)]
    if name == LEADER:
        play(t, casts[0].card)
        assert dict(t.the(LEADER).counters) == counters
    else:
        t.cast(ELVES)
        assert dict(t.the(ELVES).counters) == counters


def test_strike_leader() -> None:
    ainok = one("Ainok", "Whenever you attack with ~ and/or your commander")
    t = Led(LEADER, ainok, BEARS)
    t.attack(LEADER)
    assert len(tokens(t)) == 1 and t.life()[1] == 40 - 2 - 1
    t = Led(LEADER, ainok, BEARS)
    t.attack(BEARS)
    assert tokens(t) == []


def test_commanders_plate() -> None:
    plate = one(
        "Plate",
        "Equipped creature gets +3/+3 and has protection from each",
        "Artifact — Equipment",
        "Equip {1}\n",
        mana_cost="{1}",
    )
    red = new("Test Red Kill", "Destroy target creature.", INSTANT, mana_cost="{R}")
    white = new("Test White Kill", "Destroy target creature.", INSTANT, mana_cost="{W}")
    for spell, there in ((red, True), (white, False)):
        t = Led(LEADER, plate, hand=[spell], theirs=[BEARS])
        t.activate(plate, LEADER)
        assert t.size(LEADER) == (5, 5)
        d = t.game.decision
        assert d and isinstance(d.kind, T.ChooseOne)
        t.game.submit(T.Choose(t.options(T.Cast, spell)[0]))
        picked = t.the(LEADER).id
        d = t.game.decision
        assert d
        targets = getattr(d.kind, "candidates", ())
        assert (picked in targets) != there


def test_eternal_wanderer() -> None:
    text = "−4: For each player, choose a creature that player controls. Each player sacrifices"
    wanderer = one("Wanderer", text, WALKER, loyalty="5")
    t = Lines([BEARS, ELVES], hand=[wanderer], theirs=[GIANT, ANGEL, SOL])
    t.cast(wanderer)
    t.activate(wanderer, ELVES, GIANT)
    assert t.names() == sorted([wanderer, ELVES]) and t.names(player=1) == sorted([GIANT, SOL])


def test_alexios() -> None:
    alexios = one(
        "Alexios", "At the beginning of each player's upkeep, that player gains control of ~"
    )
    t = Lines([alexios])
    t.to("Upkeep")
    assert t.names(player=1) == [alexios] and t.size(alexios) == (3, 3)
    around(t, "Upkeep", turns=1)
    assert t.names() == [alexios] and t.size(alexios) == (4, 4)


def test_carpet() -> None:
    carpet = one(
        "Carpet",
        "At the beginning of each of your main phases, if you haven't added mana",
        "Enchantment",
    )
    t = Lines([carpet])
    around(t, "PrecombatMain")
    # They have five Islands.
    assert t.mana() == 5
    t.to("PostcombatMain")
    assert t.mana() == 0


def test_moraug() -> None:
    moraug = one("Moraug", "Whenever a land you control enters, if it's your main phase, there's")
    t = Lines([moraug, BEARS], hand=[FOREST])
    t.attack(BEARS)
    t.land(FOREST)
    # An additional one after this phase, with the bears untapped.
    while t.game.observe(0).step != "End":
        d = t.game.decision
        assert d
        if d.reason == "Attackers":
            t.game.submit(T.Attack({t.the(BEARS).id: OPPONENT}))
        elif d.reason == "Priority":
            t.game.submit(T.Choose(0))
        else:
            t.answer([], True, False)
    assert t.life()[1] == 16


def test_jaxis() -> None:
    jaxis = one("Jaxis", "{R}, {T}, Discard a card: Create a token that's a copy of another")
    t = Lines([jaxis, GIANT], hand=[SOL])
    t.activate(jaxis)
    [copy] = tokens(t)
    assert copy.name == GIANT
    t.to("End")
    assert tokens(t) == [] and t.drawn() == 1


def test_mutational_advantage() -> None:
    advantage = one(
        "Advantage", "permanents you control with counters on them gain hexproof", INSTANT
    )
    t = Lines([BEARS, GIANT], hand=[GROW, advantage, KILL])
    t.cast(GROW, BEARS)
    t.cast(advantage)
    assert t.size(BEARS) == (4, 4) and {"Hexproof", "Indestructible"} <= t.keywords(BEARS)
    assert not {"Hexproof", "Indestructible"} & t.keywords(GIANT)
    t.cast(KILL, BEARS)
    assert BEARS in t.names()


def test_tecutlan() -> None:
    rift = one(
        "Rift",
        "Whenever you cast a permanent spell using mana produced by ~",
        "Land",
        "{T}: Add {R}.\n",
    )
    dear = new("Test Dear", "Trample", "Creature — Bear", mana_cost="{R}{R}{R}{R}{R}{R}")
    t = Lines([rift], hand=[dear, ELVES], library={GIANT: 9})
    t.activate(rift)
    t.cast(dear, GIANT)
    assert t.names() == sorted([rift, dear, GIANT])
    t.cast(ELVES)
    assert t.names() == sorted([rift, dear, GIANT, ELVES])
