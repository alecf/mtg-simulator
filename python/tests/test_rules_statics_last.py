"""Static abilities of one card or a few, in play.

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from test_keywords_given import PARSER, meaning, new
from test_library import OPPONENT, Table
from test_rules_statics import AURA

from mtg_cards import Refused
from mtg_sim import types as T

BEARS, ELVES, GIANT, SHOCK = "Grizzly Bears", "Llanowar Elves", "Hill Giant", "Shock"
PARSER.subtypes |= {"Dinosaur", "Equipment", "Giant", "Gorgon", "Lesson", "Merfolk", "Saproling"}
SOL = "Sol Ring"
FILLED = [SHOCK, BEARS, SOL, "Forest"]  # Four card types.


def can_cast(t: Table, name: str) -> bool:
    return bool(t.options(T.Cast, name))


# ---- How they enter ----


# [CR 702.138c]
@pytest.mark.parametrize("where", ["hand", "graveyard"])
def test_what_happens_as_it_escaped(where: str) -> None:
    spawn = new(
        "Test Spawned",
        "Escape—{1}{G}, Exile a card from your graveyard.\nThis creature escapes with two +1/+1 "
        "counters on it. When it enters this way, each opponent sacrifices a creature of their choice.",
    )
    there = {"hand": [spawn]} if where == "hand" else {"graveyard": [spawn, SHOCK]}
    t = Table(theirs=[GIANT], **there)  # type: ignore[arg-type]
    if where == "hand":
        t.cast(spawn)
    else:
        view = t.game.observe(0)
        card = next(c for c in view.players[0].graveyard if c.name == spawn)
        d = t.game.decision
        assert d and isinstance(d.kind, T.ChooseOne)
        i = next(i for i, o in enumerate(d.kind.options) if getattr(o, "card", None) == card.id)
        t.game.submit(T.Choose(i))
        t.settle()
    escaped = where == "graveyard"
    assert t.size(spawn) == ((4, 4) if escaped else (2, 2))
    assert t.names(player=1) == ([] if escaped else [GIANT])


# [CR 708.2a]
def test_all_others_face_down() -> None:
    dream = new(
        "Test Dreamer 2", "As this creature enters, turn all other nontoken creatures face down."
    )
    t = Table([BEARS, SOL], hand=[dream], theirs=["Serra Angel"])
    t.cast(dream)
    down = [c for p in (0, 1) for c in t.cards(player=p) if c.face_down]
    assert len(down) == 2
    assert {(c.power, c.toughness) for c in down} == {(2, 2)}
    assert t.the(dream) and t.the(SOL)


def test_historic_ones_become_large() -> None:
    dinos = new(
        "Test Dinosaurs",
        "As a historic permanent you control enters, it becomes a 7/7 Dinosaur creature in addition "
        "to its other types.",
    )
    t = Table([dinos], hand=[SOL, BEARS])
    t.cast(SOL)
    t.cast(BEARS)
    assert (t.size(SOL), t.size(BEARS)) == ((7, 7), (2, 2))
    assert {"Artifact", "Creature"} <= set(t.the(SOL).types)
    t = Table(theirs=[dinos], hand=[SOL])
    t.cast(SOL)
    assert "Creature" not in t.the(SOL).types


# ---- Copies ----


# [CR 707.9e]
@pytest.mark.parametrize("mine", [True, False])
def test_a_copy_of_your_own_is_shielded(mine: bool) -> None:
    spy = new(
        "Test Spy 2",
        "You may have this creature enter as a copy of any creature on the battlefield, except it "
        "enters with a shield counter on it if you control that creature.",
    )
    t = Table([GIANT] if mine else [], hand=[spy], theirs=[] if mine else [GIANT])
    t.cast(spy, GIANT)
    [counters] = [dict(c.counters) for c in t.cards() if c.name == GIANT][-1:]
    assert counters == ({"shield": 1} if mine else {})


# [CR 702.63a, 707.2]
@pytest.mark.parametrize("of", ["bears", "vanishing"])
def test_a_copy_that_vanishes(of: str) -> None:
    double = new(
        "Test Double 2",
        "You may have this creature enter as a copy of any creature on the battlefield, except it "
        "has vanishing 3 if that creature doesn't have vanishing.",
    )
    brief = new("Test Brief", "Vanishing 1")
    whom = BEARS if of == "bears" else brief
    t = Table(theirs=[whom], hand=[double])
    t.cast(double, whom)
    [copy] = t.cards()[-1:]
    assert copy.name == whom
    assert dict(copy.counters) == {"time": 3 if of == "bears" else 1}


# [CR 707.9f]
@pytest.mark.parametrize("of", [BEARS, SOL])
def test_a_copy_with_more_if_it_is_a_creature(of: str) -> None:
    frost = new(
        "Test Frost 2",
        "You may have this creature enter as a copy of a permanent you control, except it's "
        "legendary and snow in addition to its other types and, if it's a creature, it enters with "
        "two additional +1/+1 counters on it and has changeling.",
    )
    t = Table([of], hand=[frost])
    t.cast(frost, of)
    [copy] = [c for c in t.cards() if c.name == of and "Snow" in c.supertypes]
    assert "Legendary" in copy.supertypes
    assert dict(copy.counters) == ({"+1/+1": 2} if of == BEARS else {})


# ---- What they are, and have ----


def test_both_are_both() -> None:
    life = new(
        "Test Limb",
        "All Forests and all Saprolings are 1/1 green Saproling creatures and Forest lands in "
        "addition to their other types.",
        "Enchantment",
    )
    fungus = new("Test Fungus", "Create a 2/2 white Saproling creature token.", "Sorcery")
    t = Table([life], hand=[fungus])
    t.cast(fungus)
    found = [c for c in t.cards() if "Saproling" in c.subtypes]
    assert len(found) == 6  # With five Forests.
    assert {(c.power, c.toughness) for c in found} == {(1, 1)}
    assert all({"Creature", "Land"} <= set(c.types) and "Forest" in c.subtypes for c in found)


# [CR 607.2a]
def test_as_much_as_was_exiled() -> None:
    eater = new(
        "Test Ingester",
        "Imprint — When this creature enters, you may exile target nontoken creature.\nThis creature "
        "gets +X/+Y, where X is the exiled creature card's power and Y is its toughness.",
    )
    t = Table(hand=[eater], theirs=["Serra Angel"])
    t.cast(eater, "Serra Angel")
    assert t.size(eater) == (6, 6)
    t = Table(hand=[eater], theirs=["Serra Angel"])
    t.cast(eater, "Serra Angel", yes=False)
    assert t.size(eater) == (2, 2)


# [CR 702.85a]
@pytest.mark.parametrize(("shocks", "names"), [(1, 2), (0, 1)])
def test_cascade_up_to_what_they_lost(shocks: int, names: int) -> None:
    chaos = new(
        "Test Despoiler",
        "During your turn, spells you cast from your hand with mana value X or less have cascade, "
        "where X is the total amount of life your opponents have lost this turn.",
    )
    t = Table([chaos], hand=[SHOCK, BEARS], library={ELVES: 20})
    for _ in range(shocks):
        t.cast(SHOCK, OPPONENT)
    t.cast(BEARS, *([ELVES] if names == 2 else []))
    assert t.names() == sorted([chaos, BEARS, ELVES][: names + 1])


# [CR 603.2d]
@pytest.mark.parametrize(("worn", "life"), [(True, 24), (False, 21)])
def test_twice_while_it_is_equipped(worn: bool, life: int) -> None:
    cloud = new(
        "Test Mercenary",
        "Whenever you cast a noncreature spell, you gain 1 life.\nAs long as this creature is "
        "equipped, if a triggered ability of this creature or an Equipment attached to it triggers, "
        "that ability triggers an additional time.",
    )
    blade = new(
        "Test Blade 7",
        "Whenever you cast a noncreature spell, you gain 1 life.\nEquip {1}",
        "Artifact — Equipment",
    )
    t = Table([cloud, blade] if worn else [cloud], hand=[SHOCK])
    if worn:
        t.activate(blade, cloud)
    t.cast(SHOCK, OPPONENT)
    assert t.life() == (life, 18)


# [CR 402.2]
def test_a_hand_that_shrinks() -> None:
    winter = new(
        "Test Guide 7",
        "As long as there are four or more card types among cards in your graveyard, each opponent's "
        "maximum hand size is equal to seven minus the number of those card types.",
    )
    for graveyard, kept in ((FILLED, 3), (FILLED[:3], 5)):
        t = Table(theirs=[], hand=[], graveyard=graveyard, mine=[winter], their_hand=[SHOCK] * 4)
        t.to("End")
        t.to("Upkeep")
        t.to("End")
        assert t.game.observe(0).active == 1
        t.to("PrecombatMain")
        assert len(t.cards("hand", 1)) == kept


# ---- From elsewhere ----


def test_only_of_a_type_that_was_exiled() -> None:
    lamp = new(
        "Test Illuminator",
        "When this creature enters, exile target card from a graveyard.\nYou may look at the top card "
        "of your library any time.\nOnce each turn, you may cast a spell from the top of your library "
        "if it shares a card type with a card exiled with this creature.",
    )
    for card, can in ((GIANT, True), (SHOCK, False)):
        t = Table(hand=[lamp], graveyard=[card], library={BEARS: 20})
        t.cast(lamp, card)
        d = t.game.decision
        assert d and isinstance(d.kind, T.ChooseOne)
        assert any(isinstance(o, T.Cast) for o in d.kind.options) == can


# [CR 400.7b]
def test_it_comes_attached() -> None:
    galea = new(
        "Test Kindler",
        "You may look at the top card of your library any time.\nYou may cast Aura and Equipment "
        "spells from the top of your library. When you cast an Equipment spell this way, it gains "
        '"When this Equipment enters, attach it to target creature you control."',
    )
    axe = new("Test Hatchet", "Equipped creature gets +1/+0.\nEquip {5}", "Artifact — Equipment")
    t = Table([galea], library={axe: 20})
    d = t.game.decision
    assert d and isinstance(d.kind, T.ChooseOne)
    i = next(i for i, o in enumerate(d.kind.options) if isinstance(o, T.Cast))
    t.game.submit(T.Choose(i))
    t.settle(galea)
    assert t.size(galea) == (3, 2)
    t = Table([galea], hand=[axe])
    t.cast(axe)
    assert t.size(galea) == (2, 2)


@pytest.mark.parametrize(("first", "size"), [(None, 0), (SHOCK, 4), (ELVES, 0)])
def test_after_another_red_spell(first: str | None, size: int) -> None:
    hothead = new(
        "Test Hothead",
        "This creature enters with two -1/-1 counters on it unless you've cast another red spell this turn.",
        mana_cost="{R}",
        power="4",
        toughness="4",
    )
    t = Table(hand=[hothead, *([first] if first else [])])
    if first:
        t.cast(first, *([OPPONENT] if first == SHOCK else []))
    t.cast(hothead)
    assert t.size(hothead) == ((4, 4) if size else (2, 2))


# [CR 611.2a]
def test_as_large_as_was_paid() -> None:
    plasm = new("Test Plasm", "{X}: This creature has base power and toughness X/X.")
    t = Table([plasm])
    t.game.submit(T.Choose(t.options(T.Activate, plasm)[0]))
    while t.game.decision and t.game.decision.reason != "Priority":
        d = t.game.decision
        t.game.submit(T.Number(5) if isinstance(d.kind, T.AskNumber) else t.game.suggest())
    t.settle()
    assert t.size(plasm) == (5, 5)


# [CR 708.8]
def test_an_aura_that_was_a_creature() -> None:
    gift = new(
        "Test Gift 2",
        "Enchant creature\nEnchanted creature gets +3/+3.\nMorph {1}\nAs this Aura is turned face up, "
        "you may attach it to a creature.",
        AURA,
    )
    t = Table([BEARS], hand=[gift])
    d = t.game.decision
    assert d and isinstance(d.kind, T.ChooseOne)
    card = t.cards("hand")[0].id
    i = next(i for i, o in enumerate(d.kind.options) if isinstance(o, T.CastAs) and o.card == card)
    t.game.submit(T.Choose(i))
    t.settle()
    d = t.game.decision
    assert d and isinstance(d.kind, T.ChooseOne)
    i = next(i for i, o in enumerate(d.kind.options) if type(o).__name__ == "TurnFaceUp")
    t.game.submit(T.Choose(i))
    t.settle(BEARS)
    assert t.size(BEARS) == (5, 5)


# ---- What stays refused ----


@pytest.mark.parametrize(
    "text",
    [
        "{T}: You gain 1 life if you've cast another red spell this turn.",
        "This spell has cascade as long as there are four or more card types among cards in your graveyard.",
        "As a wonderful permanent you control enters, it becomes a 7/7 Dinosaur creature in addition to its other types.",
        "Creatures you control are the chosen type in addition to their other creature types. The same is true for everything.",
        "You may have this creature enter as a copy of any creature on the battlefield, except it has "
        "vanishing 3 if that creature doesn't have flying.",
        "This creature gets +X/+Y, where X is the exiled creature card's power and Y is its toughness.",
        "As this creature is turned face up, you may attach it to a dream.",
    ],
)
def test_last_what_stays_refused(text: str) -> None:
    with pytest.raises(Refused):
        meaning(text)
