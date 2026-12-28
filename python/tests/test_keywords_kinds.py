"""Sagas, Classes, Cases, Rooms, levelers, and other kinds of cards, from their Oracle text.

What is expected in play was written from the text of the cards, not from their definitions.
"""

import json
from collections.abc import Sequence
from typing import Any

import pytest
from test_library import OPPONENT, Table

from mtg_cards import Parser, Refused
from mtg_sim import _native
from mtg_sim import types as T

SUBTYPES = [
    "Assembly-Worker", "Aura", "Bear", "Beast", "Bird", "Case", "Class", "Construct", "Devil",
    "Elemental", "Equipment", "Faerie", "Forest", "Goblin", "Golem", "Harpy", "Human", "Insect",
    "Monk", "Plains", "Rat", "Rogue", "Room", "Saga", "Siege", "Spacecraft", "Spirit", "Treefolk",
    "Warrior", "Wizard",
]  # fmt: skip
PARSER = Parser(SUBTYPES)
REMINDER = "(As this Saga enters and after your draw step, add a lore counter.)\n"
RETURNS = "Exile this Saga, then return it to the battlefield transformed under your control."


def card(text: str, types: str = "Creature — Bear", **more: Any) -> dict[str, Any]:
    c = {"name": "Test Card", "layout": "normal", "mana_cost": "{1}{G}", "type_line": types}
    if "Creature" in types or "Spacecraft" in types:
        c |= {"power": "2", "toughness": "2"}
    return c | {"oracle_text": text} | more


def two(layout: str, *faces: dict[str, Any]) -> dict[str, Any]:
    name = " // ".join(f["name"] for f in faces)
    types = " // ".join(f["type_line"] for f in faces)
    return {"name": name, "layout": layout, "type_line": types, "card_faces": list(faces)}


def abilities(c: dict[str, Any]) -> Any:
    return json.loads(_native.read_cards(f"[{PARSER.card(c)}]"))[0]["abilities"]


def written(ron: str) -> Any:
    text = f'[(name: "Test Card", types: [Creature], power: 2, toughness: 2, abilities: [{ron}])]'
    return json.loads(_native.read_cards(text))[0]["abilities"]


def add(name: str, text: str, types: str = "Creature — Bear", **more: Any) -> str:
    """Add a card like this, unless a test has already."""
    return add_card(card(text, types, name=name, **more))


def add_card(c: dict[str, Any]) -> str:
    name = c["card_faces"][0]["name"] if "card_faces" in c else c["name"]
    if name not in _native.names_of_all():
        _native.add_cards(f"[{PARSER.card(c)}]")
    return str(name)


def way(t: Table, kind: str, number: int | None = None) -> int:
    """Which option is of this kind, and about this half of the card."""
    d = t.game.decision
    assert d and isinstance(d.kind, T.ChooseOne)
    return next(
        i
        for i, o in enumerate(d.kind.options)
        if type(o).__name__ == kind and (number is None or f"number={number}" in str(o))
    )


def take(t: Table, option: int, *picks: Any, **how: bool) -> None:
    t.game.submit(T.Choose(option))
    t.settle(*picks, **how)


def my_turn(t: Table, *picks: Any) -> None:
    """Until the main phase of my next turn."""
    t.to("Upkeep")
    if t.game.observe(0).active != 0:
        t.to("Draw")
        t.to("Upkeep")
    t.to("PrecombatMain", *picks)


CHAPTER = "Named(word: Chapter, n: N({}), ability: Spell(effects: [{}]))"
DRAW = "Draw(who: You)"


@pytest.mark.parametrize(
    ("c", "ron"),
    [
        (
            card(REMINDER + "I, II — Draw a card.\nIII — You gain 2 life.", "Enchantment — Saga")
            | {"layout": "saga"},
            ", ".join(
                CHAPTER.format(n, effect)
                for n, effect in ((1, DRAW), (2, DRAW), (3, "GainLife(who: You, amount: N(2))"))
            ),
        ),
        (
            card("Read ahead (Reminder.)\nI — Draw a card.", "Enchantment — Saga", layout="saga"),
            f"Keyword(ReadAhead), {CHAPTER.format(1, DRAW)}",
        ),
        (
            card("(Reminder.)\nFlying\n{1}{U}: Level 2\nTrample", "Enchantment — Class")
            | {"layout": "class"},
            'Keyword(Flying), Named(word: ClassLevel, n: N(2), cost: [Mana("{1}{U}")]),'
            " Static(what: [This], only_if: Compare(Level(This), Ge, N(2)),"
            " does: [Gain([Keyword(Trample)])])",
        ),
        (
            card("Level up {W} (Reminder.)\nLEVEL 2-6\n3/3\nFirst strike\nLEVEL 7+\n4/4")
            | {"layout": "leveler"},
            'Named(word: LevelUp, cost: [Mana("{W}")]), Static(what: [This],'
            ' only_if: AllOf([Compare(Counters("level", This), Ge, N(2)),'
            ' Compare(Counters("level", This), Le, N(6))]),'
            " does: [Base(power: N(3), toughness: N(3)), Gain([Keyword(FirstStrike)])]),"
            ' Static(what: [This], only_if: Compare(Counters("level", This), Ge, N(7)),'
            " does: [Base(power: N(4), toughness: N(4))])",
        ),
        (
            card("Station (Reminder.)\n3+ | Flying", "Artifact — Spacecraft"),
            "Keyword(Station), Static(what: [This],"
            ' only_if: Compare(Counters("charge", This), Ge, N(3)),'
            " does: [CardTypes(types: [Creature], keep: true), Base(power: N(2), toughness: N(2)),"
            " Gain([Keyword(Flying)])])",
        ),
        (
            card("{1}{U}: This land becomes a 2/1 blue Faerie creature with flying until end of"
                 " turn. It's still a land.", "Land"),
            'Activated(cost: [Mana("{1}{U}")], body: (effects: [Lasting(what: This, does: ['
            'CardTypes(types: [Creature], keep: true), Subtypes(types: ["Faerie"], keep: true),'
            " Colors(colors: [Blue]), Base(power: N(2), toughness: N(1)),"
            " Gain([Keyword(Flying)])])]))",
        ),
        (
            # It loses the creature types that it had. [CR 205.1b]
            card("{1}: This artifact becomes a 3/1 Devil artifact creature until end of turn.",
                 "Artifact"),
            'Activated(cost: [Mana("{1}")], body: (effects: [Lasting(what: This, does: ['
            'CardTypes(types: [Artifact, Creature], keep: true), Subtypes(types: ["Devil"]),'
            " Base(power: N(3), toughness: N(1))])]))",
        ),
        (
            card("Create two tokens that are copies of target creature you control. Sacrifice them"
                 " at the beginning of the next end step.", "Sorcery"),
            "Spell(targets: [(what: [Type(Creature), ControlledBy(You)])], effects: ["
            'Create(count: N(2), token: CopyOf(of: Target(0)), slot: "it"),'
            " Delayed(ability: (when: Step(step: End, whose: Players), body: (effects: ["
            'Sacrifice(who: You, what: [Among(Slot("it"))], count: N(1000))])))])',
        ),
    ],
)  # fmt: skip
def test_kinds(c: dict[str, Any], ron: str) -> None:
    assert abilities(c) == written(ron)


@pytest.mark.parametrize(
    "c",
    [
        card("I — Draw a card.\nII — Win somehow.", "Enchantment — Saga", layout="saga"),
        card("Flying\nLevel 2\nTrample", "Enchantment — Class", layout="class"),
        # Its defense isn't part of the text.
        card("When this Siege enters, draw a card.", "Battle — Siege"),
        card("Flying", "Enchantment — Case", layout="meld"),
        # "Its": of the creature that was sacrificed.
        card("Sacrifice this creature: Exile target creature. Copy that card."),
        # Whether it is still that if it is cast again isn't clear.
        card("Whenever this creature mutates, put a counter on it for each time it has mutated."),
        # Later, more could be targeted.
        card("Target creature gains flying. Whenever a creature dies this turn, draw a card. Win.")
        | {"type_line": "Instant"},
    ],
)
def test_refused_kinds(c: dict[str, Any]) -> None:
    with pytest.raises(Refused):
        PARSER.card(c)


# ---- Prototypes ----


def proxy() -> str:
    return add(
        "Test Proxy",
        "Prototype {1}{U}{U} — 2/1 (Reminder.)\n"
        "When this creature enters, if you cast it, exile target instant or sorcery card with mana"
        " value less than or equal to this creature's power from your graveyard. Copy that card."
        " You may cast the copy without paying its mana cost.",
        "Artifact Creature — Wizard",
        layout="prototype", mana_cost="{7}", power="4", toughness="3",
    )  # fmt: skip


SPELLS = ["Divination", "Ponder"]


def test_a_copy_of_a_card_in_the_graveyard() -> None:
    # Full size: Divination costs 3, which isn't more than 4.
    t = Table(hand=[proxy()], graveyard=SPELLS)
    t.cast("Test Proxy", "Divination", "Divination")
    assert t.size("Test Proxy") == (4, 3)
    assert t.drawn() == 2
    assert (t.names("exile"), t.names("graveyard")) == (["Divination"], ["Ponder"])
    # The copy needn't be cast, and the card stays in exile.
    t = Table(hand=[proxy()], graveyard=SPELLS)
    t.cast("Test Proxy", "Divination")
    assert (t.drawn(), t.names("exile")) == (0, ["Divination"])


def test_a_prototype_sees_its_own_power() -> None:
    t = Table(hand=[proxy()], graveyard=SPELLS)
    # With power 2 it can't reach Divination, so what is chosen without being asked for is Ponder.
    take(t, way(t, "CastAs"), "Ponder", "Ponder")
    assert t.size("Test Proxy") == (2, 1)
    assert t.drawn() == 1
    assert (t.names("exile"), t.names("graveyard")) == (["Ponder"], ["Divination"])
    t = Table(hand=[proxy()], graveyard=["Divination"])
    take(t, way(t, "CastAs"))
    assert (t.names("exile"), t.names("graveyard")) == ([], ["Divination"])


def test_only_if_you_cast_it() -> None:
    t = Table(hand=["Zombify"], graveyard=[proxy(), *SPELLS])
    t.cast("Zombify", "Test Proxy")
    assert t.size("Test Proxy") == (4, 3)
    assert t.names("exile") == []


@pytest.mark.parametrize(("prototyped", "size"), [(False, 8), (True, 3)])
def test_a_land_as_big_as_this(prototyped: bool, size: int) -> None:
    add(
        "Test Woodcaller",
        "Prototype {2}{G}{G} — 3/3 (Reminder.)\nWhen this creature enters, if you cast it, untap"
        " target land you control. It becomes a Treefolk creature with haste and base power and"
        " toughness equal to this creature's power and toughness. It's still a land.",
        "Artifact Creature — Construct",
        layout="prototype", mana_cost="{10}", power="8", toughness="8",
    )  # fmt: skip
    t = Table(hand=["Test Woodcaller", "Giant Growth"])
    take(t, way(t, "CastAs" if prototyped else "Cast"), "Forest")
    t.cast("Giant Growth", "Test Woodcaller")
    # It stays as big as the Woodcaller was.
    assert t.size("Test Woodcaller") == (size + 3, size + 3)
    [forest] = [c for c in t.cards() if c.name == "Forest" and c.power is not None]
    assert (forest.power, forest.toughness, forest.tapped) == (size, size, False)
    assert forest.types == {"Land", "Creature"}


@pytest.mark.parametrize(("prototyped", "size"), [(False, (7, 7)), (True, (3, 3))])
def test_a_copy_with_its_own_size(prototyped: bool, size: tuple[int, int]) -> None:
    add(
        "Test Metamorph",
        "Prototype {2}{U}{U} — 3/3 (Reminder.)\nYou may have this creature enter as a copy of an"
        " artifact or creature you control, except it's an artifact creature in addition to its"
        " other types, and its power and toughness are equal to this creature's power and"
        " toughness.",
        "Artifact Creature — Construct",
        layout="prototype", mana_cost="{9}", power="7", toughness="7",
    )  # fmt: skip
    t = Table(["Sol Ring"], ["Test Metamorph"])
    take(t, way(t, "CastAs" if prototyped else "Cast"), "Sol Ring")
    assert t.names() == ["Sol Ring", "Sol Ring"]
    [copy] = [c for c in t.cards() if c.name == "Sol Ring" and c.power is not None]
    assert ((copy.power, copy.toughness), copy.types) == (size, {"Artifact", "Creature"})


def test_tokens_that_are_prototyped_too() -> None:
    add(
        "Test Battalion",
        "Prototype {3}{R}{R} — 2/2 (Reminder.)\nTrample, haste\nWhen this creature enters, if you"
        " cast it, create two tokens that are copies of it.",
        "Artifact Creature — Construct",
        layout="prototype", mana_cost="{9}", power="4", toughness="4",
    )  # fmt: skip
    for kind, power in (("Cast", 4), ("CastAs", 2)):
        t = Table(hand=["Test Battalion"])
        take(t, way(t, kind))
        assert [c.power for c in t.cards() if c.name == "Test Battalion"] == [power] * 3


def test_a_sacrificed_creature_is_remembered() -> None:
    add(
        "Test Amalgam",
        "{3}, Sacrifice this creature: Create an X/X colorless Golem artifact creature token, where"
        " X is three times this creature's power.",
    )
    t = Table(["Test Amalgam", "Glorious Anthem"])
    t.activate("Test Amalgam")
    assert t.size("Golem Token") == (10, 10)


def test_a_choice_of_keywords() -> None:
    add(
        "Test Seraph",
        "At the beginning of combat on your turn, target creature you control gains your choice of"
        " flying, vigilance, or lifelink until end of turn.",
    )
    t = Table(["Test Seraph"], step="Upkeep")
    while (d := t.game.decision) and d.reason != "Attackers":
        t.game.submit(T.Choose(2) if d.reason == "ChooseWord" else t.game.suggest())
    assert t.keywords("Test Seraph") == {"Lifelink"}


def test_ward_as_big_as_this() -> None:
    add("Test Gorger", "Ward—Pay life equal to this creature's power.", power="5", toughness="5")
    t = Table(hand=["Lightning Bolt"], theirs=["Test Gorger"])
    t.cast("Lightning Bolt", "Test Gorger")
    assert t.life() == (15, 20)
    assert t.the("Test Gorger").damage == 3


# ---- Sagas ----


def test_a_saga_that_becomes_a_creature() -> None:
    lose = "Each opponent loses 1 life and you gain 1 life."
    front = card(f"{REMINDER}I, II — {lose}\nIII — {RETURNS}", "Enchantment — Saga")
    back = card("Menace", "Enchantment Creature — Rat Rogue", name="Test Captain", mana_cost="")
    back["color_indicator"] = ["B"]
    add_card(two("transform", front | {"name": "Test Raid"}, back))
    t = Table(hand=["Test Raid"])
    t.cast("Test Raid")
    assert t.life() == (21, 19)
    my_turn(t)
    assert t.life() == (22, 18)
    my_turn(t)
    assert (t.names(), t.size("Test Captain")) == (["Test Captain"], (2, 2))
    my_turn(t)
    assert (t.names(), t.life()) == (["Test Captain"], (22, 18))


def test_a_saga_that_is_a_creature() -> None:
    add(
        "Test Garuda",
        REMINDER + "I — Draw a card.\nII, III — Another target creature you control gets +1/+0 and"
        " gains flying until end of turn.\nFlying",
        "Enchantment Creature — Saga Harpy",
        layout="saga",
    )
    t = Table(["Runeclaw Bear"], ["Test Garuda"])
    t.cast("Test Garuda")
    assert (t.size("Test Garuda"), t.keywords("Test Garuda")) == ((2, 2), {"Flying"})
    my_turn(t, "Runeclaw Bear")
    assert (t.size("Runeclaw Bear"), t.keywords("Runeclaw Bear")) == ((3, 2), {"Flying"})
    my_turn(t, "Runeclaw Bear")
    assert (t.names(), t.names("graveyard")) == (["Runeclaw Bear"], ["Test Garuda"])


def test_whenever_this_turn() -> None:
    add(
        "Test Time",
        REMINDER + "I — Whenever a creature you control enters this turn, put a +1/+1 counter on it"
        " and it gains haste until end of turn.\nII — Draw a card.",
        "Enchantment — Saga",
        layout="saga",
    )
    t = Table(hand=["Test Time", "Runeclaw Bear", "Centaur Courser"])
    t.cast("Test Time")
    t.cast("Runeclaw Bear")
    assert (t.size("Runeclaw Bear"), t.keywords("Runeclaw Bear")) == ((3, 3), {"Haste"})
    my_turn(t)
    t.cast("Centaur Courser")
    assert t.size("Centaur Courser") == (3, 3)


# ---- Classes, Cases, levelers ----


def test_the_levels_of_a_class() -> None:
    add(
        "Test Class",
        "(Reminder.)\nYou have no maximum hand size.\n{U}: Level 2\nWhen this Class becomes level"
        " 2, draw two cards.\n{U}: Level 3\nWhenever you draw a card, put a +1/+1 counter on"
        " target creature you control.",
        "Enchantment — Class",
        layout="class",
    )
    t = Table(["Test Class", "Runeclaw Bear"], ["Divination"])
    t.activate("Test Class")
    assert (t.drawn(), t.size("Runeclaw Bear")) == (2, (2, 2))
    t.activate("Test Class")
    assert (t.drawn(), t.size("Runeclaw Bear")) == (2, (2, 2))
    t.cast("Divination", "Runeclaw Bear", "Runeclaw Bear")
    assert (t.drawn(), t.size("Runeclaw Bear")) == (4, (4, 4))


@pytest.mark.parametrize(("others", "solved"), [([], False), (["Colossal Dreadmaw"], True)])
def test_a_case(others: Sequence[str], solved: bool) -> None:
    add(
        "Test Case",
        "When this Case enters, draw a card.\nTo solve — Creatures you control have total power 8"
        " or greater. (Reminder.)\nSolved — Whenever you attack, put a +1/+1 counter on target"
        " attacking creature.",
        "Enchantment — Case",
        layout="case",
    )
    t = Table(["Runeclaw Bear", *others], ["Test Case"])
    t.cast("Test Case")
    assert t.drawn() == 1
    my_turn(t)
    t.attack("Runeclaw Bear", picks=["Runeclaw Bear"] if solved else [])
    assert t.life() == (20, 17 if solved else 18)


def test_a_leveler() -> None:
    add(
        "Test Student",
        "Level up {W} (Reminder.)\nLEVEL 2-3\n3/3\nFirst strike\nLEVEL 4+\n4/4\nDouble strike",
        layout="leveler", power="1", toughness="1",
    )  # fmt: skip
    t = Table(["Test Student"])
    seen = []
    for _ in range(4):
        t.activate("Test Student")
        seen.append((t.size("Test Student"), t.keywords("Test Student")))
    assert seen == [
        ((1, 1), set()),
        ((3, 3), {"FirstStrike"}),
        ((3, 3), {"FirstStrike"}),
        ((4, 4), {"DoubleStrike"}),
    ]


# ---- Rooms, Spacecraft, and cards with two sets of characteristics ----


def test_a_room() -> None:
    left = card("When you unlock this door, draw a card.", "Enchantment — Room", mana_cost="{G}")
    right = card("When you unlock this door, tap up to one target creature and put two stun"
                 " counters on it.", "Enchantment — Room", mana_cost="{R}")  # fmt: skip
    add_card(two("split", left | {"name": "Test Gym"}, right | {"name": "Test Locker"}))
    t = Table(hand=["Test Gym"], theirs=["Runeclaw Bear"])
    take(t, way(t, "CastAs", 1))
    assert (t.drawn(), t.the("Runeclaw Bear").tapped) == (1, False)
    take(t, way(t, "Door"), "Runeclaw Bear")
    assert t.drawn() == 1
    assert t.the("Runeclaw Bear").tapped
    assert t.the("Runeclaw Bear").counters == {"stun": 2}


def test_a_spacecraft() -> None:
    add(
        "Test Gunship",
        "Station (Reminder.)\n6+ | Flying\nWhenever this Spacecraft attacks, draw a card.",
        "Artifact — Spacecraft",
    )
    t = Table(["Test Gunship", "Centaur Courser", "Craw Wurm"])
    assert t.the("Test Gunship").power is None
    t.activate("Test Gunship", "Centaur Courser")
    assert (t.the("Test Gunship").power, t.the("Test Gunship").counters) == (None, {"charge": 3})
    t.activate("Test Gunship")  # Only the Craw Wurm is left.
    assert t.size("Test Gunship") == (2, 2)
    assert t.the("Test Gunship").types == {"Artifact", "Creature"}
    t.attack("Test Gunship")
    assert (t.drawn(), t.life()) == (1, (20, 18))


def test_a_card_that_flips() -> None:
    top = card(
        "{T}: You may put a land card from your hand onto the battlefield. If you control ten or"
        " more lands, flip this creature.",
        name="Test Gardener",
    )
    bottom = card(
        "Trample", "Legendary Creature — Human Monk", name="Test Weaver", mana_cost=""
    ) | {"power": "3", "toughness": "3"}
    add_card(two("flip", top, bottom) | {"mana_cost": "{1}{G}", "power": "2", "toughness": "2"})
    t = Table(["Test Gardener"], ["Forest"])
    t.activate("Test Gardener", "Forest")
    assert (t.names(), t.size("Test Weaver")) == (["Test Weaver"], (3, 3))
    assert (t.cards("hand"), t.the("Test Weaver").tapped) == ([], True)


def test_a_creature_that_mutates() -> None:
    add(
        "Test Vulpikeet",
        "Mutate {2}{W} (Reminder.)\nFlying\nWhenever this creature mutates, put a +1/+1 counter on"
        " it.",
        layout="mutate",
    )
    t = Table(["Centaur Courser"], ["Test Vulpikeet"])
    t.game.submit(T.Choose(t.options(T.Cast, "Test Vulpikeet")[0]))
    while (d := t.game.decision) and d.reason != "WhichCost":
        t.game.submit(t.game.suggest())
    take(t, way(t, "PayAlternativeCost"), "Centaur Courser")
    [merged] = [c for c in t.cards() if c.power is not None]
    assert merged.counters == {"+1/+1": 1}
    assert "Flying" in t.keywords(merged.name)


def test_a_creature_that_is_prepared() -> None:
    top = card("This creature enters prepared. (Reminder.)", name="Test Eater")
    spell = card("Draw a card.", "Sorcery", name="Test Bite", mana_cost="{B}")
    add_card(two("prepare", top, spell) | {"power": "2", "toughness": "2"})
    t = Table(hand=["Test Eater"])
    t.cast("Test Eater")
    assert t.the("Test Eater").prepared
    take(t, way(t, "Cast"))
    assert (t.drawn(), t.the("Test Eater").prepared) == (1, False)


# ---- What these cards often say ----


def test_all_that_were_made_are_sacrificed() -> None:
    add(
        "Test Revolt",
        "Create three 1/1 red Goblin creature tokens with haste. Sacrifice those tokens at the"
        " beginning of the next end step.",
        "Sorcery",
    )
    t = Table(hand=["Test Revolt"])
    t.cast("Test Revolt")
    assert len(t.names()) == 3
    t.to("End")
    assert t.names() == []


def test_away_until_the_end_step() -> None:
    add(
        "Test Getaway",
        "Exile up to one target creature. Return it to the battlefield under its owner's control"
        " at the beginning of the next end step.\nTest Getaway deals 4 damage to each creature.",
        "Sorcery",
    )
    t = Table(["Kitchen Finks"], ["Test Getaway"], ["Runeclaw Bear"])
    t.cast("Test Getaway", "Kitchen Finks")
    assert (t.names(), t.names(player=1)) == ([], [])
    t.to("End")
    assert (t.names(), t.life()) == (["Kitchen Finks"], (22, 20))


def test_the_condition_says_what_it_is() -> None:
    """The counter is for this object, not for the creature that died."""
    add(
        "Test Sarcophagus",
        "Whenever a creature dies, if this artifact isn't a creature, put a charge counter on it.",
        "Artifact",
    )
    t = Table(["Test Sarcophagus"], ["Doom Blade"], ["Runeclaw Bear"])
    t.cast("Doom Blade", "Runeclaw Bear")
    assert t.the("Test Sarcophagus").counters == {"charge": 1}


def test_artifacts_that_become_creatures() -> None:
    """Those that weren't creatures, though they are now."""
    add(
        "Test Awakener",
        "When this creature enters, each noncreature artifact you control becomes a 4/4 artifact"
        " creature until end of turn.",
    )
    t = Table(["Sol Ring"], ["Test Awakener"])
    t.cast("Test Awakener")
    assert t.size("Sol Ring") == (4, 4)
    my_turn(t)
    assert t.the("Sol Ring").power is None


def test_the_next_spell_is_copied() -> None:
    add(
        "Test Iteration",
        "When you next cast an instant or sorcery spell this turn, copy that spell. You may choose"
        " new targets for the copy.",
        "Instant",
    )
    t = Table(hand=["Test Iteration", "Divination", "Divination"])
    t.cast("Test Iteration")
    t.cast("Divination")
    assert t.drawn() == 4
    t.cast("Divination")
    assert t.drawn() == 6


def test_it_stays_tapped() -> None:
    add(
        "Test Hookmaster",
        "When this creature enters, tap target creature an opponent controls. That creature doesn't"
        " untap during its controller's next untap step.",
    )
    t = Table(hand=["Test Hookmaster"], theirs=["Runeclaw Bear"])
    t.cast("Test Hookmaster", "Runeclaw Bear")
    t.to("Upkeep")
    assert (t.game.observe(0).active, t.the("Runeclaw Bear").tapped) == (OPPONENT.number, True)
    my_turn(t)
    t.to("Upkeep")
    assert (t.game.observe(0).active, t.the("Runeclaw Bear").tapped) == (OPPONENT.number, False)
